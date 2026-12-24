"""Dependency-free local-demo server. NOT a production streaming origin.
Private media, SQLite sessions, CSRF validation and demo-only entitlements.
"""
from __future__ import annotations
import base64, hashlib, hmac, ipaddress, json, math, mimetypes, os, re, secrets, sqlite3, threading, time
from collections import defaultdict, deque
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit
from .database import connect, initialize, password_hash, password_valid, audit
from .storylab import generate_outline, ProviderError

ROOT=Path(__file__).resolve().parents[1]
GENRES={'Mystery','Romance','Drama','Thriller','Fantasy'}
LANGUAGES={'English','Hindi','Hinglish'}
POSTERS={'voice-note','promotion','flat302','tomorrow','platform','envelope','table','alibi'}
RATE_LOCK=threading.Lock(); RATE_BUCKETS=defaultdict(deque)
MAX_UPLOAD=150*1024*1024

class APIError(Exception):
    def __init__(self,status,message):self.status=status;self.message=message

def clean_text(value, name, limit=300, minimum=0):
    if not isinstance(value,str):raise APIError(400,f'{name} must be text.')
    value=value.strip()
    if not minimum<=len(value)<=limit:raise APIError(400,f'{name} must contain {minimum}-{limit} characters.')
    return value

def safe_float(value,name):
    if isinstance(value,bool):raise APIError(400,f'{name} must be a number.')
    try:x=float(value)
    except (TypeError,ValueError):raise APIError(400,f'{name} must be a number.')
    if not math.isfinite(x):raise APIError(400,f'{name} must be finite.')
    return x

def bool_field(data,key,default=False):
    val=data.get(key,default)
    if not isinstance(val,bool):raise APIError(400,f'{key} must be true or false.')
    return val

def public_user(row):
    return {k:row[k] for k in ('id','name','email','role')} if row else None

def series_dict(row):
    obj=dict(row)
    obj['tags']=json.loads(obj['tags']);obj['cast']=json.loads(obj['cast'])
    obj['poster_url']='/assets/'+obj['poster']+'.jpg'
    obj['featured']=bool(obj['featured'])
    return obj

def episode_dict(row,allowed=False,progress=None):
    obj={k:row[k] for k in ('id','series_id','number','title','description','duration','status')}
    obj['free']=bool(row['free']);obj['locked']=not (row['free'] or allowed)
    obj['has_media']=bool(row['media_file']);obj['has_captions']=bool(row['caption_file'])
    obj['rights_confirmed']=bool(row['rights_confirmed'])
    obj['progress']=progress
    return obj

class DemoServer(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address=True
    def __init__(self,host,port,db_path):
        self.db_path=Path(db_path)
        initialize(self.db_path,ROOT)
        self.signing_key=secrets.token_bytes(32)
        self.bind_host=host
        self.secure_cookie=os.getenv('COOKIE_SECURE','0')=='1'
        self.started_at=time.time()
        super().__init__((host,port),Handler)

class Handler(BaseHTTPRequestHandler):
    server_version='KathaLoopDemo/1.0'
    protocol_version='HTTP/1.1'
    def setup(self):
        super().setup();self.connection.settimeout(90)
    def log_message(self,fmt,*args):
        # Never log query strings: those can contain media bearer tokens.
        if os.getenv('KATHALOOP_QUIET')!='1':
            print(f'{self.log_date_time_string()} {self.command} {urlsplit(self.path).path}',flush=True)
    def do_GET(self):self.handle_request()
    def do_HEAD(self):self.handle_request()
    def do_POST(self):self.handle_request()
    def do_PUT(self):self.handle_request()
    def do_PATCH(self):self.handle_request()
    def do_DELETE(self):self.handle_request()

    def handle_request(self):
        self.cookies_out=[];self._session_checked=False;self._session=None;self._user=None;self._raw_session=None
        self.db=None
        try:
            self.check_host()
            self.db=connect(self.server.db_path)
            self.parsed=urlsplit(self.path);self.route=unquote(self.parsed.path);self.query=parse_qs(self.parsed.query)
            if self.command in ('POST','PUT','PATCH','DELETE'):
                self.check_csrf()
            self.dispatch()
            self.db.commit()
        except APIError as exc:
            if self.db:self.db.rollback()
            self.json_response({'error':exc.message},exc.status)
        except sqlite3.IntegrityError:
            if self.db:self.db.rollback()
            self.json_response({'error':'This record already exists or references an invalid record.'},409)
        except (BrokenPipeError,ConnectionResetError,TimeoutError):
            if self.db:self.db.rollback()
            self.close_connection=True
        except Exception as exc:
            if self.db:self.db.rollback()
            import traceback;traceback.print_exc()
            self.json_response({'error':'The local server encountered an error. Check its terminal for details.'},500)
        finally:
            if self.db:self.db.close()
  
    def check_host(self):
        host = self.headers.get('Host', '').strip()

        try:
            parsed_host = urlsplit('//' + host)
            hostname = (parsed_host.hostname or '').lower()
            port = parsed_host.port
        except ValueError:
            hostname = ''
            port = None

        # Explicitly trusted public domains configured by deployment.
        configured_hosts = {
            item.strip().lower()
            for item in os.getenv('KATHALOOP_ALLOWED_HOSTS', '').split(',')
            if item.strip()
        }
    
        if hostname in configured_hosts:
            return
    
        expected_port = self.server.server_port
    
        local_hosts = {
            'localhost',
            '127.0.0.1',
            '::1'
        }
    
        if hostname in local_hosts and (
            port is None or port == expected_port
        ):
            return
    
        # Preserve local LAN testing.
        if self.server.bind_host == '0.0.0.0':
            try:
                if (
                    port == expected_port
                    and ipaddress.ip_address(hostname).is_private
                ):
                    return
            except ValueError:
                pass
    
        raise APIError(
            400,
            'Unrecognized Host header. Check KATHALOOP_ALLOWED_HOSTS.'
        )

    def check_csrf(self):
        origin=self.headers.get('Origin')
        if origin:
            parsed=urlsplit(origin)
            if parsed.netloc!=self.headers.get('Host') or parsed.scheme not in ('http','https'):
                raise APIError(403,'Cross-origin writes are not allowed.')
        if self.headers.get('Sec-Fetch-Site')=='cross-site':raise APIError(403,'Cross-site writes are not allowed.')
        session=self.session(create=False)
        token=self.headers.get('X-CSRF-Token','')
        if not session or not token or not hmac.compare_digest(token,session['csrf']):
            raise APIError(403,'Session expired or missing security token. Refresh the page and try again.')

    def session(self,create=False):
        if self._session_checked:
            if not self._session and create:self.new_session(None)
            return self._session
        self._session_checked=True
        cookie=SimpleCookie()
        try:cookie.load(self.headers.get('Cookie',''))
        except Exception:cookie=SimpleCookie()
        raw=cookie['katha_session'].value if 'katha_session' in cookie else ''
        if re.fullmatch(r'[A-Za-z0-9_-]{30,100}',raw):
            row=self.db.execute('SELECT * FROM sessions WHERE token_hash=? AND expires_at>?',
                                (hashlib.sha256(raw.encode()).hexdigest(),time.time())).fetchone()
            if row:
                self._session=dict(row);self._raw_session=raw
                if row['user_id']:self._user=self.db.execute('SELECT * FROM users WHERE id=?',(row['user_id'],)).fetchone()
        if not self._session and create:self.new_session(None)
        return self._session

    def new_session(self,user_id):
        raw=secrets.token_urlsafe(32);token_hash=hashlib.sha256(raw.encode()).hexdigest();csrf=secrets.token_urlsafe(32)
        expires=time.time()+43200
        self.db.execute('DELETE FROM sessions WHERE expires_at<?',(time.time(),))
        self.db.execute('INSERT INTO sessions VALUES(?,?,?,?)',(token_hash,user_id,csrf,expires))
        self._raw_session=raw;self._session={'token_hash':token_hash,'user_id':user_id,'csrf':csrf,'expires_at':expires};self._session_checked=True
        self._user=self.db.execute('SELECT * FROM users WHERE id=?',(user_id,)).fetchone() if user_id else None
        cookie=f'katha_session={raw}; HttpOnly; SameSite=Lax; Path=/; Max-Age=43200'
        if self.server.secure_cookie:cookie+='; Secure'
        self.cookies_out.append(cookie)

    def require_user(self,admin=False):
        self.session()
        if not self._user:raise APIError(401,'Sign in to continue.')
        if admin and self._user['role']!='admin':raise APIError(403,'Studio administrator access is required.')
        return self._user

    def rate_limit(self,bucket,limit,window):
        key=(self.client_address[0],bucket);now=time.time()
        with RATE_LOCK:
            q=RATE_BUCKETS[key]
            while q and q[0]<now-window:q.popleft()
            if len(q)>=limit:raise APIError(429,'Too many attempts. Wait a little before trying again.')
            q.append(now)

    def read_json(self,limit=1024*1024):
        if self.headers.get('Transfer-Encoding'):raise APIError(400,'Chunked request bodies are not supported.')
        if self.headers.get_content_type()!='application/json':raise APIError(415,'Send application/json.')
        try:length=int(self.headers.get('Content-Length','0'))
        except ValueError:raise APIError(400,'Invalid Content-Length.')
        if length<=0 or length>limit:raise APIError(413,'Request body is empty or too large.')
        try:data=json.loads(self.rfile.read(length))
        except (ValueError,UnicodeError):raise APIError(400,'Invalid JSON.')
        if not isinstance(data,dict):raise APIError(400,'Expected a JSON object.')
        return data

    def headers_common(self):
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','same-origin')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Permissions-Policy','camera=(), microphone=(), geolocation=()')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'")
        for cookie in self.cookies_out:self.send_header('Set-Cookie',cookie)
        self.cookies_out=[]

    def json_response(self,data,status=200):
        payload=json.dumps(data,ensure_ascii=False,allow_nan=False).encode('utf-8')
        if status<400 and self.db:self.db.commit()
        self.send_response(status);self.headers_common()
        self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(payload)))
        self.send_header('Cache-Control','no-store')
        if status>=400:
            self.send_header('Connection','close');self.close_connection=True
        self.end_headers()
        if self.command!='HEAD':self.wfile.write(payload)

    def entitled(self,series_id):
        self.session()
        if self._user and self._user['role']=='admin':return True
        return bool(self._user and self.db.execute('SELECT 1 FROM entitlements WHERE user_id=? AND series_id=?',
                    (self._user['id'],series_id)).fetchone())

    def episode(self,eid,admin=False):
        row=self.db.execute('SELECT * FROM episodes WHERE id=?',(eid,)).fetchone()
        if not row:raise APIError(404,'Episode not found.')
        series=self.db.execute('SELECT * FROM series WHERE id=?',(row['series_id'],)).fetchone()
        if not admin and (row['status']!='published' or series['status']!='published'):
            raise APIError(404,'This episode is not published.')
        return row,series

    def access_episode(self,eid):
        row,series=self.episode(eid)
        if not row['free'] and not self.entitled(series['id']):raise APIError(402,'This episode needs a series pass. Use the clearly labelled demo unlock.')
        if not row['media_file']:raise APIError(409,'No video has been uploaded for this episode.')
        return row,series

    def catalogue(self,admin=False):
        sql="SELECT s.*, (SELECT count(*) FROM episodes e WHERE e.series_id=s.id AND e.status='published') episode_count FROM series s"
        if not admin:sql+=" WHERE s.status IN ('published','coming_soon')"
        sql+=' ORDER BY s.featured DESC,s.created_at ASC,s.rowid ASC'
        items=[series_dict(r) for r in self.db.execute(sql)]
        search=self.query.get('q',[''])[0].strip().casefold()
        genre=self.query.get('genre',[''])[0];language=self.query.get('language',[''])[0]
        if search:items=[s for s in items if search in (' '.join([s['title'],s['synopsis'],*s['tags']])).casefold()]
        if genre:items=[s for s in items if s['genre']==genre]
        if language:items=[s for s in items if s['language']==language]
        return items

    def detail(self,sid,admin=False):
        row=self.db.execute('SELECT * FROM series WHERE id=?',(sid,)).fetchone()
        if not row or (not admin and row['status'] not in ('published','coming_soon')):raise APIError(404,'Series not found.')
        self.session();allowed=self.entitled(sid);params=[sid]
        sql='SELECT * FROM episodes WHERE series_id=?'
        if not admin:sql+=" AND status='published'"
        rows=self.db.execute(sql+' ORDER BY number',params).fetchall()
        prog={}
        if self._user:
            prog={p['episode_id']:dict(p)for p in self.db.execute('SELECT * FROM progress WHERE user_id=?',(self._user['id'],))}
        obj=series_dict(row);obj['episodes']=[episode_dict(e,allowed,prog.get(e['id'])) for e in rows];obj['unlocked']=allowed
        return obj

    def dispatch(self):
        r=self.route;m=self.command
        if r=='/api/health' and m in ('GET','HEAD'):
            return self.json_response({'ok':True,'app':'KathaLoop','version':'1.0.0','mode':'local-demo'})
        if r=='/api/session' and m=='GET':
            s=self.session(create=True)
            return self.json_response({'user':public_user(self._user),'csrf':s['csrf'],
               'ai_configured':bool(os.getenv('OPENAI_API_KEY') and os.getenv('OPENAI_MODEL'))})
        if r=='/api/auth/register' and m=='POST':
            self.rate_limit('register',8,600);d=self.read_json()
            name=clean_text(d.get('name'),'Name',60,2);email=clean_text(d.get('email'),'Email',254,5).lower()
            password=clean_text(d.get('password'),'Password',128,8)
            if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):raise APIError(400,'Enter a valid email address.')
            if self.db.execute('SELECT 1 FROM users WHERE email=?',(email,)).fetchone():raise APIError(409,'An account with this email already exists.')
            uid=secrets.token_hex(12)
            self.db.execute('INSERT INTO users VALUES(?,?,?,?,?,?)',(uid,name,email,password_hash(password),'viewer',time.time()))
            self.db.execute('DELETE FROM sessions WHERE token_hash=?',(self._session['token_hash'],));self.new_session(uid)
            return self.json_response({'user':public_user(self._user),'csrf':self._session['csrf']},201)
        if r=='/api/auth/login' and m=='POST':
            self.rate_limit('login',25,600);d=self.read_json()
            email=clean_text(d.get('email'),'Email',254,3).lower();password=clean_text(d.get('password'),'Password',128,1)
            user=self.db.execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
            if not user or not password_valid(password,user['password_hash']):raise APIError(401,'Email or password is incorrect.')
            self.db.execute('DELETE FROM sessions WHERE token_hash=?',(self._session['token_hash'],));self.new_session(user['id'])
            return self.json_response({'user':public_user(self._user),'csrf':self._session['csrf']})
        if r=='/api/auth/logout' and m=='POST':
            self.read_json();self.db.execute('DELETE FROM sessions WHERE token_hash=?',(self._session['token_hash'],));self.new_session(None)
            return self.json_response({'user':None,'csrf':self._session['csrf']})
        if r=='/api/catalog' and m=='GET':return self.json_response({'series':self.catalogue()})
        if r=='/api/recommendations' and m=='GET':
            u=self.current_user();cat=self.catalogue()
            if not u:return self.json_response({'series':cat[:5]})
            lib=self.db.user_library(u['id']);liked_ids=set(lib['watchlist'])|{p['series_id'] for p in lib['progress']}
            fav_genres={s['genre'] for s in cat if s['id'] in liked_ids}
            scored=sorted(cat,key=lambda s:(s['id'] not in liked_ids,s['genre'] in fav_genres,s['status']=='published'),reverse=True)
            return self.json_response({'series':scored[:5]})
        match=re.fullmatch(r'/api/series/([\w-]+)',r)
        if match and m=='GET':return self.json_response(self.detail(match[1]))
        match=re.fullmatch(r'/api/episodes/([\w-]+)',r)
        if match and m=='GET':
            row,series=self.episode(match[1]);detail=self.detail(series['id'])
            return self.json_response({'episode':next(e for e in detail['episodes']if e['id']==row['id']),'series':detail})
        if r=='/api/library' and m=='GET':
            self.require_user();uid=self._user['id']
            ids=[x['series_id']for x in self.db.execute('SELECT series_id FROM watchlist WHERE user_id=? ORDER BY created_at DESC',(uid,))]
            progress=[]
            for row in self.db.execute('''SELECT p.*,e.series_id,e.title,e.number,e.duration,s.title series_title,s.poster,s.status series_status,e.status episode_status
                     FROM progress p JOIN episodes e ON e.id=p.episode_id JOIN series s ON s.id=e.series_id
                     WHERE p.user_id=? ORDER BY p.updated_at DESC''',(uid,)):
                if row['series_status']=='published' and row['episode_status']=='published':progress.append(dict(row))
            passes=[dict(x)for x in self.db.execute('SELECT series_id,source,created_at FROM entitlements WHERE user_id=?',(uid,))]
            return self.json_response({'watchlist':ids,'progress':progress,'passes':passes})
        match=re.fullmatch(r'/api/watchlist/([\w-]+)',r)
        if match and m=='PUT':
            self.require_user();d=self.read_json();saved=bool_field(d,'saved');sid=match[1];self.detail(sid)
            if saved:self.db.execute('INSERT OR IGNORE INTO watchlist VALUES(?,?,?)',(self._user['id'],sid,time.time()))
            else:self.db.execute('DELETE FROM watchlist WHERE user_id=? AND series_id=?',(self._user['id'],sid))
            return self.json_response({'saved':saved,'series_id':sid})
        match=re.fullmatch(r'/api/playback/([\w-]+)',r)
        if match and m=='POST':
            self.read_json();row,series=self.access_episode(match[1]);self.session(create=True)
            exp=int(time.time())+900
            payload=json.dumps({'e':row['id'],'s':self._session['token_hash'],'x':exp},separators=(',',':')).encode()
            token=base64.urlsafe_b64encode(payload).decode().rstrip('=')
            signature=hmac.new(self.server.signing_key,token.encode(),hashlib.sha256).hexdigest()
            token+='.'+signature
            self.db.execute('INSERT INTO playback_events(user_id,episode_id,event,created_at) VALUES(?,?,?,?)',
                            (self._user['id'] if self._user else None,row['id'],'playback_authorized',time.time()))
            return self.json_response({'url':'/media/'+row['id']+'?token='+token,'expires_at':exp,
                                      'captions':'/captions/'+row['id']+'?token='+token if row['caption_file'] else None})
        match=re.fullmatch(r'/(media|captions)/([\w-]+)',r)
        if match and m in ('GET','HEAD'):
            self.verify_media_token(match[2]);row,_=self.access_episode(match[2])
            filename=row['media_file'] if match[1]=='media' else row['caption_file']
            if not filename:raise APIError(404,'Asset not found.')
            path=(ROOT/'media'/filename).resolve()
            if not path.is_relative_to((ROOT/'media').resolve()):raise APIError(403,'Invalid asset path.')
            return self.serve_file(path,private=True)
        match=re.fullmatch(r'/api/progress/([\w-]+)',r)
        if match and m=='PUT':
            self.require_user();d=self.read_json();row,_=self.access_episode(match[1])
            position=max(0,min(row['duration'],safe_float(d.get('position'),'Position')))
            client_time=int(safe_float(d.get('client_time',time.time()*1000),'Client timestamp'))
            if client_time>time.time()*1000+60000:raise APIError(400,'Client clock is too far ahead.')
            completed=int(row['duration']>0 and position>=row['duration']*.94)
            self.db.execute('''INSERT INTO progress VALUES(?,?,?,?,?,?) ON CONFLICT(user_id,episode_id)
                 DO UPDATE SET position=excluded.position,completed=excluded.completed,client_time=excluded.client_time,updated_at=excluded.updated_at
                 WHERE excluded.client_time>=progress.client_time''',
                 (self._user['id'],row['id'],position,completed,client_time,time.time()))
            return self.json_response({'saved':True,'position':position,'completed':bool(completed)})
        if r=='/api/demo/unlock' and m=='POST':
            self.require_user();d=self.read_json();sid=clean_text(d.get('series_id'),'Series ID',80,1)
            series=self.detail(sid)
            if series['status']!='published':raise APIError(409,'Only a published series can be unlocked.')
            self.db.execute('INSERT OR IGNORE INTO entitlements VALUES(?,?,?,?)',(self._user['id'],sid,'demo-no-payment',time.time()))
            audit(self.db,self._user['id'],'demo_unlock',sid)
            return self.json_response({'unlocked':True,'charged':False,'notice':'Demo access granted. No payment was collected.'})
        if r=='/api/me/history' and m=='DELETE':
            self.require_user();self.read_json();self.db.execute('DELETE FROM progress WHERE user_id=?',(self._user['id'],))
            return self.json_response({'cleared':True})
        if r=='/api/me/passes' and m=='DELETE':
            self.require_user();self.read_json();self.db.execute('DELETE FROM entitlements WHERE user_id=?',(self._user['id'],))
            return self.json_response({'cleared':True})
        if r=='/api/me/account' and m=='DELETE':
            user=self.require_user();d=self.read_json()
            if user['role']=='admin':raise APIError(409,'The demo administrator cannot delete their account here.')
            if not password_valid(clean_text(d.get('password'),'Password',128,1),user['password_hash']):raise APIError(401,'Password is incorrect.')
            self.db.execute('DELETE FROM users WHERE id=?',(user['id'],));self.new_session(None)
            return self.json_response({'deleted':True,'user':None,'csrf':self._session['csrf']})
        if r.startswith('/api/admin/') or r.startswith('/api/studio/'):
            self.require_user(admin=True);return self.admin_dispatch()
        if r.startswith('/api/') or r.startswith('/media/') or r.startswith('/captions/'):
            raise APIError(404,'Endpoint not found.')
        if m not in ('GET','HEAD'):raise APIError(405,'Method not allowed.')
        relative=r.lstrip('/') or 'index.html';path=(ROOT/'frontend'/relative).resolve()
        if not path.is_relative_to((ROOT/'frontend').resolve()) or any(p.startswith('.') for p in Path(relative).parts):
            raise APIError(403,'Access denied.')
        return self.serve_file(path)

    def verify_media_token(self,eid):
        session=self.session();token=self.query.get('token',[''])[0]
        try:
            payload,sig=token.split('.')
            expected=hmac.new(self.server.signing_key,payload.encode(),hashlib.sha256).hexdigest()
            if not hmac.compare_digest(expected,sig):raise ValueError()
            data=json.loads(base64.urlsafe_b64decode(payload+'='*((4-len(payload)%4)%4)))
            if not session or data.get('e')!=eid or data.get('s')!=session['token_hash'] or data.get('x',0)<time.time():raise ValueError()
        except (ValueError,TypeError,KeyError):raise APIError(403,'Playback authorization expired or does not belong to this session. Reopen the episode.')

    def serve_file(self,path,private=False):
        if not path.is_file():raise APIError(404,'File not found.')
        size=path.stat().st_size;start=0;end=size-1;partial=False
        range_header=self.headers.get('Range')
        if range_header:
            match=re.fullmatch(r'bytes=(\d*)-(\d*)',range_header)
            if not match or (not match[1] and not match[2]):return self.range_error(size)
            if not match[1]:
                suffix=int(match[2])
                if suffix<=0:return self.range_error(size)
                start=max(0,size-suffix)
            else:
                start=int(match[1]);end=min(int(match[2]),size-1) if match[2] else size-1
            if start>=size or start>end:return self.range_error(size)
            partial=True
        content_type={'.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8',
          '.html':'text/html; charset=utf-8','.svg':'image/svg+xml','.vtt':'text/vtt; charset=utf-8',
          '.mp4':'video/mp4','.webmanifest':'application/manifest+json'}.get(path.suffix,mimetypes.guess_type(str(path))[0] or 'application/octet-stream')
        self.send_response(206 if partial else 200);self.headers_common()
        self.send_header('Content-Type',content_type);self.send_header('Accept-Ranges','bytes')
        length=max(0,end-start+1);self.send_header('Content-Length',str(length))
        self.send_header('Cache-Control','private, no-store' if private else 'no-cache')
        if partial:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
        self.end_headers()
        if self.command=='HEAD':return
        with path.open('rb') as f:
            f.seek(start);remaining=length
            while remaining:
                block=f.read(min(65536,remaining))
                if not block:break
                self.wfile.write(block);remaining-=len(block)

    def range_error(self,size):
        self.send_response(416);self.headers_common();self.send_header('Content-Range',f'bytes */{size}')
        self.send_header('Content-Length','0');self.end_headers()

    def admin_dispatch(self):
        r=self.route;m=self.command;uid=self._user['id']
        if r=='/api/admin/stats' and m=='GET':
            count=lambda sql:self.db.execute(sql).fetchone()[0]
            return self.json_response({'users':count('SELECT count(*) FROM users'),
              'published_series':count("SELECT count(*) FROM series WHERE status='published'"),
              'published_episodes':count("SELECT count(*) FROM episodes WHERE status='published'"),
              'playback_authorizations':count('SELECT count(*) FROM playback_events'),
              'saved_shows':count('SELECT count(*) FROM watchlist'),
              'demo_passes':count('SELECT count(*) FROM entitlements'),
              'projects':count('SELECT count(*) FROM projects')})
        if r=='/api/admin/catalog' and m=='GET':return self.json_response({'series':self.catalogue(admin=True)})
        match=re.fullmatch(r'/api/admin/series/([\w-]+)',r)
        if match and m=='GET':return self.json_response(self.detail(match[1],admin=True))
        if r=='/api/admin/series' and m=='POST':
            d=self.read_json();title=clean_text(d.get('title'),'Title',100,2)
            sid=re.sub(r'[^a-z0-9]+','-',title.lower()).strip('-')[:50] or 'series'
            sid+='-'+secrets.token_hex(3)
            genre=d.get('genre','Drama');lang=d.get('language','English');poster=d.get('poster','voice-note')
            if genre not in GENRES or lang not in LANGUAGES or poster not in POSTERS:raise APIError(400,'Choose a supported genre, language and poster.')
            synopsis=clean_text(d.get('synopsis',''),'Synopsis',4000,10)
            tagline=clean_text(d.get('tagline',''),'Tagline',200)
            self.db.execute('''INSERT INTO series VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                (sid,title,'AN ORIGINAL STORY',genre,lang,'#fa3564',poster,'draft',tagline,synopsis,'[]','13+','Uploaded video','[]',0,time.time()))
            audit(self.db,uid,'create_series',sid)
            return self.json_response(self.detail(sid,admin=True),201)
        if match and m=='PATCH':
            sid=match[1];self.detail(sid,admin=True);d=self.read_json();updates={}
            for key,limit in [('title',100),('synopsis',4000),('tagline',200)]:
                if key in d:updates[key]=clean_text(d[key],key,limit,2 if key=='title' else 0)
            for key,choices in [('genre',GENRES),('language',LANGUAGES),('poster',POSTERS),('status',{'draft','coming_soon','published'})]:
                if key in d:
                    if d[key] not in choices:raise APIError(400,f'Invalid {key}.')
                    updates[key]=d[key]
            if updates.get('status')=='published':
                if not self.db.execute("SELECT 1 FROM episodes WHERE series_id=? AND status='published' AND media_file IS NOT NULL",(sid,)).fetchone():
                    raise APIError(409,'Publish at least one reviewed episode before publishing the series.')
            if not updates:raise APIError(400,'No editable fields supplied.')
            self.db.execute('UPDATE series SET '+','.join(k+'=?'for k in updates)+' WHERE id=?',list(updates.values())+[sid])
            audit(self.db,uid,'edit_series',sid);return self.json_response(self.detail(sid,admin=True))
        match=re.fullmatch(r'/api/admin/series/([\w-]+)/episodes',r)
        if match and m=='POST':
            sid=match[1];self.detail(sid,admin=True);d=self.read_json();title=clean_text(d.get('title'),'Title',150,2)
            number=int(self.db.execute('SELECT coalesce(max(number),0)+1 FROM episodes WHERE series_id=?',(sid,)).fetchone()[0])
            eid='ep-'+secrets.token_hex(8)
            self.db.execute('INSERT INTO episodes VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                (eid,sid,number,title,clean_text(d.get('description',''),'Description',1500),0,int(bool_field(d,'free',True)),'draft',None,None,0,time.time()))
            audit(self.db,uid,'create_episode',eid);row,_=self.episode(eid,admin=True)
            return self.json_response(episode_dict(row,True),201)
        match=re.fullmatch(r'/api/admin/episodes/([\w-]+)',r)
        if match and m=='PATCH':
            row,_=self.episode(match[1],admin=True);d=self.read_json();updates={}
            for key,limit in [('title',150),('description',1500)]:
                if key in d:updates[key]=clean_text(d[key],key,limit,2 if key=='title' else 0)
            for key in ('free','rights_confirmed'):
                if key in d:updates[key]=int(bool_field(d,key))
            if 'status' in d:
                if d['status'] not in ('draft','published'):raise APIError(400,'Invalid status.')
                if d['status']=='published':
                    rights=updates.get('rights_confirmed',row['rights_confirmed'])
                    if not row['media_file'] or not (ROOT/'media'/row['media_file']).is_file() or not rights:
                        raise APIError(409,'Upload a video and confirm rights before publishing.')
                updates['status']=d['status']
            if not updates:raise APIError(400,'No editable fields supplied.')
            if updates.get('rights_confirmed')==0:updates['status']='draft'
            self.db.execute('UPDATE episodes SET '+','.join(k+'=?'for k in updates)+' WHERE id=?',list(updates.values())+[row['id']])
            self.reconcile_series_publication(row['series_id'])
            audit(self.db,uid,'edit_episode',row['id']);row,_=self.episode(row['id'],admin=True)
            return self.json_response(episode_dict(row,True))
        match=re.fullmatch(r'/api/admin/episodes/([\w]+(?:-[\w]+)*)/(media|captions)',r)
        if match and m=='PUT':return self.upload_asset(match[1],match[2])
        if r=='/api/studio/generate' and m=='POST':
            self.rate_limit('generate',12,600);d=self.read_json()
            title=clean_text(d.get('title'),'Title',120,2);premise=clean_text(d.get('premise'),'Premise',3000,15)
            genre=d.get('genre','Mystery');language=d.get('language','English');mode=d.get('mode','template')
            if genre not in GENRES or language not in LANGUAGES or mode not in ('template','live'):raise APIError(400,'Invalid generation settings.')
            try:doc=generate_outline(title,premise,genre,language,mode)
            except ProviderError as exc:raise APIError(502,str(exc))
            audit(self.db,uid,'generate_'+mode,'outline');return self.json_response(doc)
        if r=='/api/studio/projects' and m=='POST':
            d=self.read_json();title=clean_text(d.get('title'),'Title',120,2);doc=d.get('document')
            if not isinstance(doc,dict):raise APIError(400,'A JSON document is required.')
            mode='live' if doc.get('mode')=='live' else 'template';pid=secrets.token_hex(12)
            self.db.execute('INSERT INTO projects VALUES(?,?,?,?,?,?)',(pid,uid,title,mode,json.dumps(doc),time.time()))
            return self.json_response({'saved':True,'id':pid},201)
        if r=='/api/studio/projects' and m=='GET':
            rows=[dict(x)for x in self.db.execute('SELECT * FROM projects WHERE user_id=? ORDER BY created_at DESC',(uid,))]
            for item in rows:item['document']=json.loads(item['document'])
            return self.json_response({'projects':rows})
        raise APIError(404,'Studio endpoint not found.')

    def reconcile_series_publication(self,sid):
        # Never leave a publicly playable story with no published episodes.
        ready=self.db.execute("SELECT 1 FROM episodes WHERE series_id=? AND status='published'",(sid,)).fetchone()
        if not ready:self.db.execute("UPDATE series SET status='draft' WHERE id=? AND status='published'",(sid,))

    def upload_asset(self,eid,kind):
        row,_=self.episode(eid,admin=True)
        if self.headers.get('Transfer-Encoding'):raise APIError(400,'Chunked uploads are not supported.')
        try:length=int(self.headers.get('Content-Length','0'))
        except ValueError:raise APIError(400,'Invalid upload length.')
        limit=MAX_UPLOAD if kind=='media' else 256*1024
        if length<=0 or length>limit:raise APIError(413,f'Upload must be between 1 byte and {limit//1024//1024 or 1} MB.')
        if kind=='media':
            if self.headers.get_content_type() not in ('video/mp4','application/octet-stream'):raise APIError(415,'Upload an H.264/AAC MP4 file.')
            duration=safe_float(self.headers.get('X-Video-Duration'),'Duration')
            if not 0.1<=duration<=1800:raise APIError(400,'Provide a browser-detected duration between 0.1 and 1800 seconds.')
            prefix=self.rfile.read(min(32,length))
            if len(prefix)<12 or prefix[4:8]!=b'ftyp':raise APIError(415,'This file does not have an MP4 file signature.')
            folder=ROOT/'media/uploads';folder.mkdir(exist_ok=True)
            filename=secrets.token_hex(16)+'.mp4';dest=folder/filename;remaining=length-len(prefix)
            try:
                with dest.open('wb') as f:
                    f.write(prefix)
                    while remaining:
                        block=self.rfile.read(min(65536,remaining))
                        if not block:raise APIError(400,'Upload was interrupted.')
                        f.write(block);remaining-=len(block)
                self.db.execute("UPDATE episodes SET media_file=?,duration=?,status='draft',rights_confirmed=0,caption_file=NULL WHERE id=?",('uploads/'+filename,duration,eid))
            except Exception:
                dest.unlink(missing_ok=True);raise
        else:
            raw=self.rfile.read(length)
            try:text=raw.decode('utf-8-sig')
            except UnicodeError:raise APIError(400,'Captions must be a UTF-8 WebVTT file.')
            if not text.startswith('WEBVTT') or '-->' not in text:raise APIError(400,'This does not look like a timed WebVTT file.')
            folder=ROOT/'media/captions';folder.mkdir(exist_ok=True)
            name=secrets.token_hex(16)+'.vtt';(folder/name).write_text(text,encoding='utf-8')
            self.db.execute("UPDATE episodes SET caption_file=?,status='draft' WHERE id=?",('captions/'+name,eid))
        self.reconcile_series_publication(row['series_id'])
        audit(self.db,self._user['id'],'upload_'+kind,eid)
        return self.json_response({'uploaded':True,'notice':'Upload saved as draft. Review and publish the episode again.'})
