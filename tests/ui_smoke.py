"""Optional browser checks; NOT needed to run the app.

Install Playwright separately, start the app, then:
    python tests/ui_smoke.py --base http://localhost:8000
Use --chromium /path/to/chromium for an installed browser.

--offline-bridge is an explicitly non-native-network harness for environments
where browser policy blocks localhost. It inlines the same modules/styles and
uses real HTTP with a CookieJar bridge. Real MP4 bytes are decoded in Chromium.
It does not prove actual browser cookie/CSP/network behaviour on your device.
"""
from __future__ import annotations
import argparse,base64,http.cookiejar,json,re,urllib.error,urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];FRONT=ROOT/'frontend'
parser=argparse.ArgumentParser()
parser.add_argument('--base',default='http://localhost:8000')
parser.add_argument('--chromium')
parser.add_argument('--offline-bridge',action='store_true')
parser.add_argument('--output',type=Path,default=ROOT/'qa-output')
args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
jar=http.cookiejar.CookieJar();opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

def http(path,options=None):
    options=options or {};headers=options.get('headers',{});body=options.get('body')
    if 'body_binary' in options:body=base64.b64decode(options['body_binary'])
    elif isinstance(body,str):body=body.encode()
    req=urllib.request.Request(args.base.rstrip('/')+path,data=body,headers=headers,method=options.get('method','GET'))
    try:resp=opener.open(req,timeout=90)
    except urllib.error.HTTPError as exc:resp=exc
    return resp.status,resp.read(),dict(resp.headers)

def bridge(path,options):
    status,raw,headers=http(path,options)
    if path.startswith('/api/playback/') and status==200:
        obj=json.loads(raw);_,video,_=http(obj['url']);obj['url']='data:video/mp4;base64,'+base64.b64encode(video).decode()
        if obj.get('captions'):
            _,caption,_=http(obj['captions']);obj['captions']='data:text/vtt;base64,'+base64.b64encode(caption).decode()
        raw=json.dumps(obj).encode()
    return {'status':status,'body':raw.decode(),'headers':{'Content-Type':'application/json'}}

def strip(code):
    return re.sub(r'^import .*?;\n','',code,flags=re.M).replace('export ','')

def bundle():
    api=strip((FRONT/'js/api.js').read_text());ui=strip((FRONT/'js/ui.js').read_text());studio=strip((FRONT/'js/studio.js').read_text());app=strip((FRONT/'js/app.js').read_text())
    return '\n'.join([
      'const APIModule=(()=>{'+api+';return {api,initializeSession,uploadFile};})();',
      'const UIModule=(()=>{'+ui+';return {escapeHTML,icon,duration,toast,modal,closeModal,emptyState,skeleton,failure,downloadJSON};})();',
      'const StudioModule=(()=>{const {api,uploadFile}=APIModule;const {escapeHTML:esc,icon,toast,modal,closeModal,emptyState,duration,downloadJSON}=UIModule;'+studio+';return {renderStudio,handleStudioAction,handleStudioSubmit};})();',
      '(async()=>{const {api,initializeSession}=APIModule;const {escapeHTML:esc,icon,duration,toast,modal,closeModal,emptyState,skeleton,failure}=UIModule;const {renderStudio,handleStudioAction,handleStudioSubmit}=StudioModule;'+app+'})();'
    ])

def boot_offline(page):
    assets={}
    for path in (FRONT/'assets').iterdir():
        if path.suffix in ('.jpg','.svg','.png'):
            mime={'.jpg':'image/jpeg','.png':'image/png','.svg':'image/svg+xml'}[path.suffix]
            assets['/assets/'+path.name]='data:'+mime+';base64,'+base64.b64encode(path.read_bytes()).decode()
    html=(FRONT/'index.html').read_text();html=re.sub(r'<link[^>]+>','',html);html=re.sub(r'<script[^>]*>.*?</script>','',html,flags=re.S)
    html=html.replace('</head>','<style>'+(FRONT/'styles.css').read_text()+'</style></head>')
    page.expose_function('bridge',bridge);page.set_content(html)
    page.add_script_tag(content='''
window.fetch=async(input,options={})=>{const r=await window.bridge(String(input),options);return new Response(r.body,{status:r.status,headers:r.headers});};
window.XMLHttpRequest=class {
 constructor(){this.upload={};this.headers={};}
 open(method,path){this.method=method;this.path=path;}
 setRequestHeader(key,value){this.headers[key]=value;}
 async send(blob){try{const bytes=new Uint8Array(await blob.arrayBuffer());let binary='';for(let i=0;i<bytes.length;i+=8192)binary+=String.fromCharCode(...bytes.subarray(i,i+8192));const r=await window.bridge(this.path,{method:this.method,headers:this.headers,body_binary:btoa(binary)});this.status=r.status;this.responseText=r.body;this.upload.onprogress?.({lengthComputable:true,loaded:bytes.length,total:bytes.length});this.onload?.();}catch{this.onerror?.();}}
};
window.KATHA_ASSETS='''+json.dumps(assets)+''';
const fixImages=()=>document.querySelectorAll('img').forEach(img=>{const src=img.getAttribute('src');if(window.KATHA_ASSETS[src])img.src=window.KATHA_ASSETS[src];});
new MutationObserver(fixImages).observe(document,{childList:true,subtree:true});fixImages();
''')
    page.add_script_tag(content=bundle())

results=[]
def check(condition,label):
    assert condition,label
    results.append(label);print('PASS:',label,flush=True)

def screenshot(page,name):
    page.evaluate("document.querySelector('#toast-root').innerHTML=''")
    page.screenshot(path=str(args.output/name),full_page=True)

with sync_playwright()as p:
    options={'headless':True,'args':['--no-sandbox']}
    if args.chromium:options['executable_path']=args.chromium
    browser=p.chromium.launch(**options)
    page=browser.new_page(viewport={'width':1440,'height':1000},device_scale_factor=1)
    page.set_default_timeout(12000)
    errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    if args.offline_bridge:boot_offline(page)
    else:page.goto(args.base,wait_until='networkidle')
    page.wait_for_selector('.hero')
    check(page.locator('.poster-card').count()==8,'Home renders eight original catalogue cards')
    screenshot(page,'home-desktop.png')
    for width in (390,320):
        page.set_viewport_size({'width':width,'height':844});page.wait_for_timeout(100)
        check(page.evaluate('document.documentElement.scrollWidth<=innerWidth'),f'Home has no horizontal page overflow at {width}px')
    page.set_viewport_size({'width':390,'height':844});screenshot(page,'home-mobile.png')
    page.set_viewport_size({'width':1440,'height':1000})
    page.locator('[data-action="login"]').first.click();page.locator('[data-action="demo-login"][data-role="viewer"]').click()
    page.wait_for_selector('.account-button');check(True,'Viewer demo sign-in succeeds')
    # Make repeated runs deterministic through the real protected API.
    page.evaluate('''async()=>{const s=await (await fetch('/api/session')).json();for(const [url,method,body]of [
      ['/api/watchlist/last-voice-note','PUT',{saved:false}],['/api/me/passes','DELETE',{}],['/api/me/history','DELETE',{}]]){
      const r=await fetch(url,{method,headers:{'Content-Type':'application/json','X-CSRF-Token':s.csrf},body:JSON.stringify(body)});if(!r.ok)throw new Error('QA reset failed');}}
    ''')
    page.evaluate("location.hash='#/discover'");page.wait_for_selector('#story-search')
    page.evaluate("location.hash='#/'");page.wait_for_selector('.hero')
    page.locator('.hero [data-action="watchlist"]').click();page.wait_for_timeout(250)
    page.evaluate("location.hash='#/library'");page.wait_for_selector('.tabs')
    check(page.locator('.poster-card').count()==1,'Saved story appears in account watchlist')
    page.evaluate("location.hash='#/discover'");page.wait_for_selector('#story-search')
    page.fill('#story-search','voice');page.wait_for_timeout(300)
    check(page.locator('.poster-card').count()==1,'Search returns the matching story')
    page.fill('#story-search','nothingmatches123');page.wait_for_timeout(300)
    check(page.locator('.poster-card').count()==0 and page.locator('.empty-state').count()==1,'Search empty state works')
    page.evaluate("location.hash='#/series/last-voice-note'");page.wait_for_selector('.episode-list')
    check(page.locator('.episode-row').count()==6,'Story page lists six ordered episodes')
    page.evaluate("location.hash='#/watch/voice-01'");page.wait_for_selector('video')
    page.wait_for_function("document.querySelector('video')?.readyState>=3")
    check(page.evaluate("document.querySelector('video').duration>30 && !document.querySelector('video').error"),'Bundled MP4 decodes with actual audio/video metadata')
    page.evaluate("document.querySelector('video').currentTime=12;document.querySelector('video').pause()")
    page.wait_for_timeout(350);page.select_option('#caption-select','on')
    check(page.evaluate("document.querySelector('video').textTracks[0].mode==='showing'"),'Caption selector enables the separate text track')
    page.select_option('#speed-select','1.25')
    check(page.evaluate("document.querySelector('video').playbackRate===1.25"),'Playback speed control works')
    screenshot(page,'player-desktop.png')
    page.set_viewport_size({'width':390,'height':844});check(page.evaluate('document.documentElement.scrollWidth<=innerWidth'),'Player fits the mobile viewport');screenshot(page,'player-mobile.png')
    page.set_viewport_size({'width':1440,'height':1000})
    page.evaluate("location.hash='#/'");page.wait_for_selector('.hero')
    check(page.locator('.continue-card').count()>=1,'Continue watching appears after saved playback')
    page.evaluate("location.hash='#/watch/voice-01'");page.wait_for_selector('video');page.wait_for_function("document.querySelector('video')?.readyState>=3")
    check(page.evaluate("document.querySelector('video').currentTime>=11"),'Episode resumes near its saved position')
    page.evaluate("location.hash='#/watch/voice-03'");page.wait_for_selector('.locked-screen')
    check(page.locator('video').count()==0,'Locked episode does not create a video element')
    page.locator('[data-action="unlock"]').click();page.locator('[data-action="confirm-unlock"]').click()
    page.wait_for_selector('video');check(True,'Explicit no-payment demo pass unlocks playback')
    page.evaluate("location.hash='#/account'");page.wait_for_selector('[data-action="logout"]');page.locator('[data-action="logout"]').click()
    page.wait_for_selector('[data-action="login"]');page.locator('[data-action="login"]').first.click();page.locator('[data-action="demo-login"][data-role="studio"]').click()
    page.wait_for_selector('.account-button');page.evaluate("location.hash='#/studio'");page.wait_for_selector('.studio-table')
    check(page.locator('.studio-table tbody tr').count()>=8,'Administrator content library renders');screenshot(page,'studio-desktop.png')
    page.evaluate("location.hash='#/studio?tab=lab'");page.wait_for_selector('#studio-outline-form');page.locator('#studio-outline-form button[type="submit"]').click()
    page.wait_for_selector('.outline-episode');check(page.locator('.outline-episode').count()==6,'Story Lab renders six explicitly labelled offline beats')
    page.locator('[data-action="studio-save-outline"]').click();page.wait_for_timeout(150);screenshot(page,'storylab-desktop.png')
    page.set_viewport_size({'width':390,'height':844});check(page.evaluate('document.documentElement.scrollWidth<=innerWidth'),'Story Lab has no horizontal overflow on mobile')
    screenshot(page,'storylab-mobile.png');page.set_viewport_size({'width':1440,'height':1000})
    page.evaluate("location.hash='#/studio?tab=drafts'");page.wait_for_selector('.project-card');check(True,'Saved outline appears in saved projects')
    # Actual create -> upload -> review -> publish UI workflow.
    page.locator('[data-action="studio-create-series"]').click();page.fill('#series-title','Browser QA Story');page.fill('#series-synopsis','An original browser QA upload workflow demonstration.')
    page.locator('#studio-series-form button[type="submit"]').click();page.wait_for_selector('#studio-add-episode-form')
    page.fill('#new-ep-title','The browser-tested pilot');page.locator('#studio-add-episode-form button[type="submit"]').click();page.wait_for_selector('.admin-episode')
    page.locator('input[data-upload-kind="media"]').set_input_files(str(ROOT/'media/promotion-01.mp4'))
    page.wait_for_function("document.querySelector('.admin-episode')?.textContent.includes('MP4 uploaded')")
    page.locator('.rights-check').check();page.locator('[data-action="studio-publish-episode"]').click()
    page.wait_for_function("document.querySelector('.admin-episode .badge')?.textContent==='PUBLISHED'")
    page.select_option('#series-status','published');page.locator('#studio-series-form button[type="submit"]').click()
    page.wait_for_timeout(300)
    check(page.locator('#series-status').input_value()=='published','Create/upload/rights review/publish UI flow succeeds')
    check(not errors,'No uncaught JavaScript errors in the exercised flows')
    browser.close()
print(f'\n{len(results)} browser assertions passed. Mode: '+('offline HTTP bridge (not native-network E2E)' if args.offline_bridge else 'native browser HTTP'),flush=True)
(args.output/'results.json').write_text(json.dumps({'mode':'offline-http-bridge' if args.offline_bridge else 'native-http','passed':len(results),'assertions':results,'javascript_errors':errors},indent=2))
