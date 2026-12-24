"""Run with: python -m unittest discover -s tests -v
Uses real HTTP against an isolated database. No third-party test packages.
"""
from __future__ import annotations
import http.cookiejar, json, os, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
from pathlib import Path
from contextlib import closing
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
os.environ['KATHALOOP_QUIET']='1'
from app.server import DemoServer, RATE_BUCKETS
from app.database import connect

class Client:
    def __init__(self,base):
        self.base=base;self.jar=http.cookiejar.CookieJar();self.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar));self.csrf=''
    def request(self,path,method='GET',body=None,headers=None,raw=False):
        headers=dict(headers or {})
        if method not in ('GET','HEAD') and 'X-CSRF-Token' not in headers:headers['X-CSRF-Token']=self.csrf
        if body is not None and not isinstance(body,bytes):body=json.dumps(body).encode();headers.setdefault('Content-Type','application/json')
        req=urllib.request.Request(self.base+path,data=body,headers=headers,method=method)
        try:response=self.opener.open(req,timeout=12)
        except urllib.error.HTTPError as err:response=err
        status=response.status;resp_headers=dict(response.headers);data=response.read()
        if not raw and data:
            try:data=json.loads(data)
            except (ValueError,UnicodeError):pass
        if isinstance(data,dict) and 'csrf' in data:self.csrf=data['csrf']
        return status,data,resp_headers
    def session(self):return self.request('/api/session')
    def login(self,admin=False):
        self.session();return self.request('/api/auth/login','POST',{'email':'studio@kathaloop.local' if admin else 'viewer@kathaloop.local','password':'Studio@12345' if admin else 'Demo@12345'})
    def register(self):
        self.session();return self.request('/api/auth/register','POST',{'name':'Test Viewer','email':'test-'+str(time.time_ns())+'@example.test','password':'Password@123','role':'admin'})

class BackendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.db=Path(cls.temp.name)/'tests.sqlite'
        cls.server=DemoServer('127.0.0.1',0,cls.db);cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.base=f'http://localhost:{cls.server.server_port}'
        cls.original_uploads=set((ROOT/'media/uploads').glob('*')) if (ROOT/'media/uploads').exists() else set()
        cls.original_captions=set((ROOT/'media/captions').glob('*'))
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join(3);cls.temp.cleanup()
        for folder,original in [(ROOT/'media/uploads',cls.original_uploads),(ROOT/'media/captions',cls.original_captions)]:
            if folder.exists():
                for path in folder.iterdir():
                    if path not in original:path.unlink()
    def setUp(self):
        RATE_BUCKETS.clear();self.c=Client(self.base);self.c.session()
    def test_01_health_and_catalogue(self):
        self.assertEqual(self.c.request('/api/health')[0],200)
        series=self.c.request('/api/catalog')[1]['series'];self.assertGreaterEqual(len(series),8)
        self.assertEqual(sum(s['status']=='coming_soon' for s in series),5)
        self.assertEqual(len(self.c.request('/api/catalog?q=voice')[1]['series']),1)
    def test_02_registration_does_not_allow_role_escalation(self):
        status,data,_=self.c.register();self.assertEqual(status,201);self.assertEqual(data['user']['role'],'viewer')
        self.assertEqual(self.c.request('/api/admin/stats')[0],403)
    def test_03_login_and_cookie_flags(self):
        status,data,headers=self.c.login();self.assertEqual(status,200)
        self.assertIn('HttpOnly',headers['Set-Cookie']);self.assertIn('SameSite=Lax',headers['Set-Cookie'])
        self.assertNotIn('password',str(data));self.assertEqual(self.c.request('/api/session')[1]['user']['email'],'viewer@kathaloop.local')
    def test_04_invalid_login(self):
        status,_,_=self.c.request('/api/auth/login','POST',{'email':'nobody@example.test','password':'wrong'})
        self.assertEqual(status,401)
    def test_05_csrf_required(self):
        self.assertEqual(self.c.request('/api/auth/login','POST',{'email':'x','password':'x'},headers={'X-CSRF-Token':''})[0],403)
    def test_06_cross_origin_write_rejected(self):
        self.assertEqual(self.c.request('/api/auth/logout','POST',{},headers={'Origin':'https://attacker.invalid'})[0],403)
    def test_07_watchlist_persists_and_is_account_scoped(self):
        self.c.register();self.assertEqual(self.c.request('/api/watchlist/last-voice-note','PUT',{'saved':True})[0],200)
        self.assertIn('last-voice-note',self.c.request('/api/library')[1]['watchlist'])
        other=Client(self.base);other.register();self.assertNotIn('last-voice-note',other.request('/api/library')[1]['watchlist'])
        self.c.request('/api/watchlist/last-voice-note','PUT',{'saved':False});self.assertNotIn('last-voice-note',self.c.request('/api/library')[1]['watchlist'])
    def test_08_direct_media_requires_authorization(self):
        self.assertEqual(self.c.request('/media/voice-01')[0],403)
        self.assertEqual(self.c.request('/media/voice-01.mp4')[0],404)
    def test_09_free_playback_range_and_head(self):
        status,d,_=self.c.request('/api/playback/voice-01','POST',{});self.assertEqual(status,200)
        status,data,h=self.c.request(d['url'],headers={'Range':'bytes=0-99'},raw=True)
        self.assertEqual(status,206);self.assertEqual(len(data),100);self.assertIn('ftyp',str(data[:12]));self.assertTrue(h['Content-Range'].startswith('bytes 0-99/'))
        status,data,h=self.c.request(d['url'],'HEAD',raw=True);self.assertEqual(status,200);self.assertEqual(data,b'');self.assertEqual(h['Content-Type'],'video/mp4')
    def test_10_suffix_range(self):
        d=self.c.request('/api/playback/voice-01','POST',{})[1];status,data,_=self.c.request(d['url'],headers={'Range':'bytes=-50'},raw=True)
        self.assertEqual(status,206);self.assertEqual(data,(ROOT/'media/voice-01.mp4').read_bytes()[-50:])
    def test_11_invalid_ranges(self):
        d=self.c.request('/api/playback/voice-01','POST',{})[1]
        for value in ['bytes=999999999-','bytes=50-20','bytes=-0','bytes=0-1,4-5','bytes=-']:
            self.assertEqual(self.c.request(d['url'],headers={'Range':value})[0],416)
    def test_12_tampered_token(self):
        d=self.c.request('/api/playback/voice-01','POST',{})[1];url=d['url'][:-1]+('a' if d['url'][-1]!='a' else 'b')
        self.assertEqual(self.c.request(url)[0],403)
    def test_13_token_is_session_bound(self):
        d=self.c.request('/api/playback/voice-01','POST',{})[1];other=Client(self.base);other.session()
        self.assertEqual(other.request(d['url'])[0],403)
    def test_14_premium_denied_without_pass(self):
        self.c.register();self.assertEqual(self.c.request('/api/playback/voice-03','POST',{})[0],402)
    def test_15_demo_unlock_idempotent_and_revoke(self):
        self.c.register()
        for _ in range(2):
            status,d,_=self.c.request('/api/demo/unlock','POST',{'series_id':'last-voice-note'});self.assertEqual(status,200);self.assertFalse(d['charged'])
        self.assertEqual(len(self.c.request('/api/library')[1]['passes']),1)
        d=self.c.request('/api/playback/voice-03','POST',{})[1];self.assertEqual(self.c.request(d['url'],'HEAD')[0],200)
        self.c.request('/api/me/passes','DELETE',{});self.assertEqual(self.c.request(d['url'],'HEAD')[0],402)
    def test_16_progress_stale_update_ignored(self):
        self.c.register();ts=int(time.time()*1000)
        self.c.request('/api/progress/voice-01','PUT',{'position':12,'client_time':ts})
        self.c.request('/api/progress/voice-01','PUT',{'position':4,'client_time':ts-1000})
        self.assertEqual(self.c.request('/api/library')[1]['progress'][0]['position'],12)
    def test_17_progress_requires_access_and_finite_numbers(self):
        self.c.register();self.assertEqual(self.c.request('/api/progress/voice-03','PUT',{'position':10})[0],402)
        self.assertEqual(self.c.request('/api/progress/voice-01','PUT',{'position':float('nan')})[0],400)
    def test_18_captions_are_available_and_protected(self):
        d=self.c.request('/api/playback/voice-01','POST',{})[1]
        status,text,h=self.c.request(d['captions'],raw=True);self.assertEqual(status,200);self.assertTrue(text.startswith(b'WEBVTT'));self.assertIn('text/vtt',h['Content-Type'])
        self.assertEqual(self.c.request('/captions/voice-01')[0],403)
    def test_19_admin_role_required(self):
        self.assertEqual(self.c.request('/api/admin/catalog')[0],401)
        self.c.login();self.assertEqual(self.c.request('/api/admin/catalog')[0],403)
        self.c.login(admin=True);self.assertEqual(self.c.request('/api/admin/stats')[0],200)
    def create_draft(self):
        self.c.login(admin=True)
        status,s,_=self.c.request('/api/admin/series','POST',{'title':'Test uploaded story','synopsis':'An original test series with an upload workflow.','genre':'Drama','language':'English'})
        self.assertEqual(status,201)
        status,e,_=self.c.request('/api/admin/series/'+s['id']+'/episodes','POST',{'title':'Pilot test','free':True});self.assertEqual(status,201)
        return s,e
    def test_20_draft_and_publish_constraints(self):
        s,e=self.create_draft();self.assertEqual(self.c.request('/api/series/'+s['id'])[0],404)
        self.assertEqual(self.c.request('/api/admin/series/'+s['id'],'PATCH',{'status':'published'})[0],409)
        self.assertEqual(self.c.request('/api/admin/episodes/'+e['id'],'PATCH',{'status':'published','rights_confirmed':True})[0],409)
    def test_21_upload_publish_and_replacement_invalidation(self):
        s,e=self.create_draft();eid=e['id'];data=(ROOT/'media/voice-01.mp4').read_bytes()
        headers={'Content-Type':'video/mp4','X-Video-Duration':'34.3'}
        self.assertEqual(self.c.request('/api/admin/episodes/'+eid+'/media','PUT',data,headers)[0],200)
        self.assertEqual(self.c.request('/api/admin/episodes/'+eid,'PATCH',{'status':'published'})[0],409)
        self.assertEqual(self.c.request('/api/admin/episodes/'+eid,'PATCH',{'status':'published','rights_confirmed':True})[0],200)
        self.assertEqual(self.c.request('/api/admin/series/'+s['id'],'PATCH',{'status':'published'})[0],200)
        self.assertEqual(self.c.request('/api/series/'+s['id'])[0],200)
        self.c.request('/api/admin/episodes/'+eid+'/media','PUT',data,headers)
        detail=self.c.request('/api/admin/series/'+s['id'])[1]['episodes'][0]
        self.assertEqual(detail['status'],'draft');self.assertFalse(detail['rights_confirmed'])
    def test_22_invalid_upload_and_vtt(self):
        s,e=self.create_draft();base='/api/admin/episodes/'+e['id']
        self.assertEqual(self.c.request(base+'/media','PUT',b'not an mp4 at all',{'Content-Type':'video/mp4','X-Video-Duration':'10'})[0],415)
        self.assertEqual(self.c.request(base+'/captions','PUT',b'not captions',{'Content-Type':'text/vtt'})[0],400)
        self.assertEqual(self.c.request(base+'/captions','PUT',b'WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nHello\n',{'Content-Type':'text/vtt'})[0],200)
    def test_23_offline_studio_is_honest(self):
        self.c.login(admin=True)
        status,d,_=self.c.request('/api/studio/generate','POST',{'title':'A test story','premise':'A daughter finds the hidden truth about her family.','genre':'Mystery','language':'English','mode':'template'})
        self.assertEqual(status,200);self.assertEqual(d['mode'],'template');self.assertIn('No AI model',d['notice']);self.assertEqual(len(d['episodes']),6)
        self.assertEqual(self.c.request('/api/studio/projects','POST',{'title':d['title'],'document':d})[0],201)
        self.assertGreater(len(self.c.request('/api/studio/projects')[1]['projects']),0)
    def test_24_live_mode_requires_configuration(self):
        self.c.login(admin=True)
        oldkey=os.environ.pop('OPENAI_API_KEY',None);oldmodel=os.environ.pop('OPENAI_MODEL',None)
        try:self.assertEqual(self.c.request('/api/studio/generate','POST',{'title':'AI test','premise':'A valid original premise with enough detail.','mode':'live'})[0],502)
        finally:
            if oldkey:os.environ['OPENAI_API_KEY']=oldkey
            if oldmodel:os.environ['OPENAI_MODEL']=oldmodel
    def test_25_account_deletion_and_session_revocation(self):
        self.c.register();d=self.c.request('/api/playback/voice-01','POST',{})[1]
        self.assertEqual(self.c.request('/api/me/account','DELETE',{'password':'Password@123'})[0],200)
        self.assertIsNone(self.c.request('/api/session')[1]['user']);self.assertEqual(self.c.request(d['url'])[0],403)
    def test_26_private_files_not_static(self):
        for path in ['/app/server.py','/data/kathaloop.sqlite3','/config.env','/../run.py','/%2e%2e/run.py']:
            self.assertIn(self.c.request(path)[0],(403,404))
    def test_27_unrecognized_host_rejected(self):
        self.assertEqual(self.c.request('/api/health',headers={'Host':'evil.invalid'})[0],400)
    def test_28_logout_invalidates_media_session(self):
        self.c.login();d=self.c.request('/api/playback/voice-01','POST',{})[1]
        self.c.request('/api/auth/logout','POST',{});self.assertEqual(self.c.request(d['url'])[0],403)
    def test_29_coming_soon_cannot_unlock(self):
        self.c.register();self.assertEqual(self.c.request('/api/demo/unlock','POST',{'series_id':'blue-envelope'})[0],409)
    def test_30_passwords_are_hashed(self):
        with closing(connect(self.db))as db:
            row=db.execute("SELECT password_hash FROM users WHERE email='studio@kathaloop.local'").fetchone()
            self.assertTrue(row['password_hash'].startswith('pbkdf2_sha256$'));self.assertNotIn('Studio@12345',row['password_hash'])

if __name__=='__main__':unittest.main(verbosity=2)
