import {api, initializeSession, setApiBase} from './api.js';
import {escapeHTML as esc, icon, duration, toast, modal, closeModal, emptyState, skeleton, failure} from './ui.js';
import {renderStudio, handleStudioAction, handleStudioSubmit} from './studio.js';

const main=document.querySelector('#main');
const fallbackPreferences=new Map();
function getPreference(key){try{return localStorage.getItem(key);}catch{return fallbackPreferences.get(key)||null;}}
function setPreference(key,value){fallbackPreferences.set(key,value);try{localStorage.setItem(key,value);}catch{/* Storage can be blocked in private or embedded contexts. */}}
const S={user:null,csrf:'',aiConfigured:false,catalog:[],recommendations:[],library:{watchlist:[],progress:[],passes:[]},route:'/',search:'',genre:'',language:'',libraryTab:'saved',heroIndex:0};
let routeVersion=0,playerCleanup=null,afterLogin=null,activeDetail=null,searchTimer=null;
const brand=()=>'<a href="#/" class="brand" aria-label="KathaLoop home"><img src="/assets/logo.svg" alt=""><span>Katha<em>Loop</em></span></a>';
const saved=id=>S.library.watchlist.includes(id);
const genres=['Mystery','Romance','Drama','Thriller','Fantasy'];
const currentPath=()=>location.hash.slice(1).split('?')[0]||'/';
const nav=(path)=>{if(location.hash==='#'+path)route();else location.hash='#'+path;};

function header(){
  const path=currentPath(),active=part=>path===part?'active':'';
  document.querySelector('#header').innerHTML=`<div class="shell header-inner">${brand()}<nav class="desktop-nav" aria-label="Primary navigation"><a class="nav-link ${active('/')}" href="#/">Home</a><a class="nav-link ${active('/discover')}" href="#/discover">Discover</a><a class="nav-link ${active('/library')}" href="#/library">My List</a>${S.user?.role==='admin'?`<a class="nav-link studio-nav ${active('/studio')}" href="#/studio">${icon('sparkles')} &nbsp;Studio</a>`:''}</nav><div class="header-actions"><a href="#/discover" class="icon-button" aria-label="Search stories">${icon('search')}</a>${S.user?`<a href="#/account" class="account-button" aria-label="Your account"><span class="avatar">${esc(S.user.name.charAt(0).toUpperCase())}</span><span class="small account-name">${esc(S.user.name.split(' ')[0])}</span></a>`:`<button class="button primary small" data-action="login">Sign in</button>`}</div></div>`;
  document.querySelector('#mobile-nav').innerHTML=[['/','home','Home'],['/discover','compass','Discover'],['/library','bookmark','My List'],[S.user?.role==='admin'?'/studio':'/account',S.user?.role==='admin'?'sparkles':'user',S.user?.role==='admin'?'Studio':'Account']].map(([href,i,label])=>`<a href="#${href}" class="${active(href)}">${icon(i)}<span>${label}</span></a>`).join('');
}
function footer(){document.querySelector('#footer').innerHTML=`<div class="shell"><div class="footer-main"><div>${brand()}<p>Short stories. Big feelings. Original vertical microdramas crafted for quick, gripping viewing.</p></div><div class="footer-col"><h4>Explore</h4><div class="footer-links"><a href="#/">Home</a><a href="#/discover">Discover</a><a href="#/discover?available=1">Watch Now</a><a href="#/library">My List</a></div></div><div class="footer-col"><h4>Information</h4><div class="footer-links"><a href="#/about">About KathaLoop</a><a href="#/help">Help &amp; Setup</a><a href="#/privacy">Privacy &amp; Credits</a></div></div></div><div class="footer-bottom"><span>&copy; 2026 KathaLoop. All rights reserved.</span><span>Original Microdramas &middot; HD Vertical Streaming</span></div></div>`;}
async function syncLibrary(){S.library=S.user?await api('/api/library'):{watchlist:[],progress:[],passes:[]};}
function card(s){return `<article class="poster-card"><a class="poster-link" href="#/series/${esc(s.id)}" aria-label="${esc(s.title)}"><img src="${esc(s.poster_url)}" alt="Original illustrated poster for ${esc(s.title)}" loading="lazy"><div class="poster-topline"><span class="badge ${s.status==='published'?'accent':'muted'}">${s.status==='published'?(s.episode_count>1?'COMPLETE MINI-STORY':'PILOT'):'COMING SOON'}</span></div><div class="poster-play"><span>${icon(s.status==='published'?'play':'info')}</span></div></a><div class="card-info"><h3><a href="#/series/${esc(s.id)}">${esc(s.title)}</a></h3><p>${esc(s.genre)} &middot; ${esc(s.language)}${s.episode_count?` &middot; ${s.episode_count} ep`:''}</p><button class="icon-button card-save ${saved(s.id)?'saved':''}" data-action="watchlist" data-id="${esc(s.id)}" aria-label="${saved(s.id)?'Remove '+esc(s.title)+' from':'Add '+esc(s.title)+' to'} My List" aria-pressed="${saved(s.id)}">${icon(saved(s.id)?'check':'plus')}</button></div></article>`;}
function row(title,subtitle,items,id){return `<section class="section"><div class="section-heading"><div><h2>${esc(title)}</h2><p>${esc(subtitle)}</p></div><div class="section-arrows"><button class="icon-button" data-action="scroll-row" data-target="${id}" data-dir="-1" aria-label="Previous stories">${icon('left')}</button><button class="icon-button" data-action="scroll-row" data-target="${id}" data-dir="1" aria-label="More stories">${icon('right')}</button></div></div><div class="poster-row" id="${id}">${items.map(card).join('')}</div></section>`;}
function continues(){
  const found=new Set();return S.library.progress.filter(p=>{if(p.completed||p.position<1||found.has(p.series_id))return false;found.add(p.series_id);return true;});
}
function continueCard(p){const percentage=Math.min(100,p.position/p.duration*100);return `<a class="continue-card" href="#/watch/${esc(p.episode_id)}"><img src="/assets/${esc(p.poster)}.jpg" alt=""><div class="continue-copy"><h3>${esc(p.series_title)}</h3><p>Episode ${p.number} &middot; ${esc(p.title)}</p><div class="progress-track"><span style="width:${percentage}%"></span></div><div class="duration-label"><span>${duration(p.position)} watched</span><span>${duration(Math.max(0,p.duration-p.position))} left</span></div></div></a>`;}
function renderHome(){
 const featured=S.catalog.filter(s=>s.status==='published').slice(0,3);
 const heroList=featured.length?featured:S.catalog.slice(0,1);
 const idx=S.heroIndex%heroList.length;
 const hero=heroList[idx]||S.catalog[0];
 const progress=continues();
 const heroTitle=hero.id==='last-voice-note'?'The Last<br><span>Voice Note</span>':esc(hero.title);
 const heroEpCount=hero.episode_count?`${hero.episode_count} short episode${hero.episode_count===1?'':'s'}`:'Pilot';
 const heroWatchId=hero.id==='last-voice-note'?'voice-01':(hero.first_episode_id||'voice-01');
 main.innerHTML=`<section class="hero"><img class="hero-mobile-art" src="${esc(hero.poster_url)}" alt="" aria-hidden="true"><img class="hero-art" src="${hero.id==='last-voice-note'?'/assets/hero.jpg':esc(hero.poster_url)}" alt="Original illustration for ${esc(hero.title)}"><div class="shell hero-content"><div class="hero-copy"><div class="original-line"><span class="mini-k">K</span>KATHALOOP ORIGINAL CONCEPT<span class="badge outline">STORYBOARD DEMO</span></div><h1>${heroTitle}</h1><div class="meta"><span class="badge outline">${esc(hero.rating||'13+')}</span><span>${esc(hero.genre)}</span><span class="dot"></span><span>${heroEpCount}</span><span class="dot"></span><span>${esc(hero.language)}</span><span class="badge outline">CC</span></div><p class="summary">${esc(hero.synopsis)}</p><div class="hero-actions"><a href="#/series/${esc(hero.id)}" class="button primary">${icon('play')}${hero.id==='last-voice-note'?'Start watching':'Explore story'}</a><button class="button secondary" data-action="watchlist" data-id="${esc(hero.id)}">${icon(saved(hero.id)?'check':'plus')}${saved(hero.id)?'In My List':'My List'}</button><a class="icon-button" href="#/series/${esc(hero.id)}" aria-label="Story details">${icon('info')}</a></div><div class="hero-note">${icon('unlock')}First 2 episodes free &middot; Remaining episodes use a no-payment demo pass</div></div></div><div class="shell hero-bottom"><div class="hero-pagination" role="tablist" aria-label="Featured stories">${heroList.map((h,i)=>`<button type="button" class="${i===idx?'active':''}" data-action="hero-slide" data-index="${i}" aria-label="Show ${esc(h.title)}" aria-selected="${i===idx}"></button>`).join('')}</div><div class="hero-corner"><span class="line"></span>SMALL EPISODES. UNFINISHED FEELINGS.</div><span>0${idx+1} / FEATURED STORY</span></div></section><div class="shell"><div class="category-strip" aria-label="Browse genres"><a class="chip active" href="#/discover">${icon('sparkles')}All stories</a>${genres.map(g=>`<a class="chip" href="#/discover?genre=${g}">${g}</a>`).join('')}<a class="chip" href="#/discover?available=1">Watch now</a></div>${progress.length?`<section class="section"><div class="section-heading"><div><h2>Pick up the story</h2><p>Your next chapter is right where you left it.</p></div><a class="text-button" href="#/library?tab=history">Watch history ${icon('right')}</a></div><div class="progress-grid">${progress.slice(0,3).map(continueCard).join('')}</div></section>`:''}${row('Trending Now','Short, gripping stories you can finish in minutes.',S.catalog.filter(s=>s.status==='published'),'ready-row')}${S.recommendations.length?row('Recommended For You','Picked based on your genres and watch history.',S.recommendations,'rec-row'):''}<div class="editorial-banner"><div class="banner-icon">${icon('sparkles')}</div><div class="banner-copy"><div class="eyebrow">FROM AN IDEA TO THE NEXT EPISODE</div><h3>There is a story behind every story.</h3><p>Explore character planning, six-episode outlines and the creator workflow in Story Lab.</p></div><button class="button secondary" data-action="open-studio">Explore the studio ${icon('arrow')}</button></div>${row('Coming Soon','Add upcoming originals to your list.',S.catalog.filter(s=>s.status==='coming_soon'),'coming-row')}<div class="section-heading" style="margin-top:20px"><span class="small muted">Discover your next story by genre or language.</span><a href="#/discover" class="text-button accent">Explore the catalogue ${icon('arrow')}</a></div></div>`;
}
function categoryButtons(){return ['All stories',...genres].map((g,i)=>`<button class="chip ${S.genre===(i?g:'')?'active':''}" data-action="filter-genre" data-genre="${i?g:''}">${g}</button>`).join('');}
function renderDiscover(params){
 S.search=params.get('q')||'';S.genre=params.get('genre')||'';S.language=params.get('language')||'';
 main.innerHTML=`<div class="page shell"><div class="page-head"><div><div class="eyebrow">FIND YOUR NEXT CHAPTER</div><h1>Discover a little more.</h1><p>Search original story concepts, moods and genres.</p></div></div><label class="search-field" for="story-search">${icon('search')}<input id="story-search" type="search" placeholder="Search stories, family secrets, romance..." value="${esc(S.search)}" autocomplete="off" aria-label="Search stories"><span class="badge outline">/</span></label><div class="filter-bar"><div class="category-strip" id="genre-chips">${categoryButtons()}</div><label class="small muted">Language <select class="select-small" id="language-filter" aria-label="Filter by language"><option value="">All languages</option>${['English','Hindi','Hinglish'].map(l=>`<option ${l===S.language?'selected':''}>${l}</option>`).join('')}</select></label></div><div class="results-label" id="results-count"></div><div id="search-results"></div></div>`;
 const search=document.querySelector('#story-search');
 search.addEventListener('input',()=>{S.search=search.value;clearTimeout(searchTimer);searchTimer=setTimeout(updateSearch,200);});
 document.querySelector('#language-filter').addEventListener('change',e=>{S.language=e.target.value;updateSearch();});
 updateSearch(params.get('available')==='1');
}
function updateSearch(available=false){
 if(!document.querySelector('#search-results'))return;
 const q=S.search.toLowerCase().trim();
 const results=S.catalog.filter(s=>(!q||[s.title,s.synopsis,...s.tags].join(' ').toLowerCase().includes(q))&&(!S.genre||s.genre===S.genre)&&(!S.language||s.language===S.language)&&(!available||s.status==='published'));
 document.querySelector('#results-count').textContent=`${results.length} ${results.length===1?'story':'stories'}${S.genre?' in '+S.genre:''}${available?' available to watch':''}`;
 document.querySelector('#genre-chips').innerHTML=categoryButtons();
 document.querySelector('#search-results').innerHTML=results.length?`<div class="poster-grid">${results.map(card).join('')}</div>`:emptyState('No stories found.','Try a different title, language or genre.',`<button class="button secondary" data-action="reset-search">Clear filters</button>`);
 const p=new URLSearchParams();if(q)p.set('q',S.search);if(S.genre)p.set('genre',S.genre);if(S.language)p.set('language',S.language);if(available)p.set('available','1');
 history.replaceState(null,'','#/discover'+(p.size?'?'+p.toString():''));
}
function renderLibrary(params){
 if(!S.user){main.innerHTML=`<div class="page shell">${emptyState('Make room for your next obsession.','Sign in to save stories and pick up where you left off on this local demo.',`<button class="button primary" data-action="login">${icon('user')}Sign in to My List</button>`)}</div>`;return;}
 if(params.get('tab'))S.libraryTab=params.get('tab');
 const list=S.catalog.filter(s=>saved(s.id));const history=S.library.progress;
 main.innerHTML=`<div class="page shell"><div class="page-head"><div><div class="eyebrow">YOUR PERSONAL COLLECTION</div><h1>Stories to come back to.</h1><p>Saved to your account, not just this browser tab.</p></div><a class="button secondary small" href="#/discover">Discover more ${icon('arrow')}</a></div><div class="tabs"><button class="tab ${S.libraryTab==='saved'?'active':''}" data-action="library-tab" data-tab="saved">My List <span class="tab-count">${list.length}</span></button><button class="tab ${S.libraryTab==='history'?'active':''}" data-action="library-tab" data-tab="history">Watch history <span class="tab-count">${history.length}</span></button></div>${S.libraryTab==='history'?(history.length?`<div class="progress-grid">${history.map(continueCard).join('')}</div>`:emptyState('Your story starts here.','Watch an episode while signed in and your progress will appear here.',`<a class="button primary" href="#/watch/voice-01">${icon('play')}Play the first episode</a>`)):(list.length?`<div class="poster-grid">${list.map(card).join('')}</div>`:emptyState('Your list is waiting.','Tap the + beside any story to keep it here.',`<a class="button primary" href="#/discover">${icon('compass')}Explore stories</a>`))}</div>`;
}
function episodeRows(series,current=''){
 return series.episodes.map(e=>`<a class="episode-row ${current===e.id?'current':''}" href="#/watch/${esc(e.id)}"><div class="episode-number">${String(e.number).padStart(2,'0')}</div><div class="episode-text"><h3>${esc(e.title)}</h3><p>${esc(e.description)}</p></div><div class="episode-meta"><span>${duration(e.duration)}</span>${e.progress?.completed?icon('check'):e.locked?icon('lock'):e.free?'<span class="badge green">FREE</span>':icon('play')}</div></a>`).join('');
}
async function renderDetail(id,version){
 const s=await api('/api/series/'+encodeURIComponent(id));if(version!==routeVersion)return;activeDetail=s;
 const progress=S.library.progress.find(p=>p.series_id===s.id&&!p.completed),first=s.episodes[0];
 const ready=s.status==='published'&&first;
 main.innerHTML=`<div class="page shell"><a href="#/discover" class="text-button">${icon('back')}Back to stories</a><div class="detail-layout"><aside class="detail-poster"><img src="${esc(s.poster_url)}" alt="Original poster for ${esc(s.title)}"><p class="small muted" style="margin-top:14px">Original illustrated concept artwork.</p></aside><article class="detail-body"><div class="eyebrow">${esc(s.eyebrow)}</div><h1>${esc(s.title)}</h1><div class="meta"><span class="badge outline">${esc(s.rating)}</span><span>${esc(s.genre)}</span><span class="dot"></span><span>${esc(s.language)}</span><span class="dot"></span><span>${s.episodes.length?s.episodes.length+' episode'+(s.episodes.length===1?'':'s'):'In development'}</span></div><p class="synopsis">${esc(s.synopsis)}</p><div class="tags">${s.tags.map(t=>`<span class="tag">${esc(t)}</span>`).join('')}</div><div class="detail-buttons">${ready?`<a class="button primary" href="#/watch/${esc(progress?.episode_id||first.id)}">${icon('play')}${progress?'Continue watching':'Start watching'}</a>`:'<span class="button subtle">Coming soon</span>'}<button class="button secondary" data-action="watchlist" data-id="${esc(s.id)}">${icon(saved(s.id)?'check':'plus')}${saved(s.id)?'In My List':'My List'}</button><button class="icon-button" data-action="share" data-id="${esc(s.id)}" aria-label="Share story page">${icon('share')}</button></div><div class="notice">${icon('info')}<span>${ready?'These are original animated storyboard samples with synthetic narration, not live-action or AI-generated actors. The bundled clips demonstrate playback, captions and access control.':'This is an original story concept in development. There are no video episodes for this title. Saving it does not subscribe you to notifications.'}</span></div>${s.cast.length?`<p class="small muted" style="margin-top:18px"><strong>Fictional characters:</strong> ${s.cast.map(esc).join(' &middot; ')}</p>`:''}<div class="section-heading" style="margin-top:34px"><div><h2>${ready?'The episodes':'A story still taking shape'}</h2><p>${ready?'A small chapter. A little more of the truth.':'Explore the available stories while this concept develops.'}</p></div>${s.unlocked?'<span class="badge green">ACCESS GRANTED</span>':''}</div>${ready?`<div class="episode-list">${episodeRows(s)}</div>`:`<a href="#/discover?available=1" class="button secondary">Find something to watch ${icon('arrow')}</a>`}</article></div></div>`;
}
async function renderPlayer(id,version){
 const data=await api('/api/episodes/'+encodeURIComponent(id));if(version!==routeVersion)return;
 const {episode:e,series:s}=data;activeDetail=s;const next=s.episodes.find(x=>x.number===e.number+1),previous=s.episodes.find(x=>x.number===e.number-1);
 main.innerHTML=`<div class="page shell player-page"><div class="player-top"><a href="#/series/${esc(s.id)}" class="text-button">${icon('back')}Story details</a><h1>${esc(s.title)}</h1><button class="icon-button" data-action="share" data-id="${esc(s.id)}" aria-label="Share story">${icon('share')}</button></div><div class="player-layout"><div class="player-main"><div class="video-shell" id="video-shell">${e.locked?`<div class="locked-screen"><div class="lock-symbol">${icon('lock')}</div><span class="eyebrow">THE STORY CONTINUES</span><h2>One more chapter?</h2><p>Episode ${e.number} is part of the demo series pass. Unlock the remaining episodes with no payment.</p><button class="button primary" data-action="unlock" data-id="${esc(s.id)}">${icon('unlock')}Unlock in demo</button><p class="small muted" style="margin-top:16px">Sandbox access only. No card. No charge.</p></div>`:`<video id="episode-video" controls playsinline preload="metadata" poster="${esc(s.poster_url)}" aria-label="${esc(s.title)}, episode ${e.number}: ${esc(e.title)}"></video><div class="player-loading" id="player-loading"><span>Preparing your episode...</span></div>`}</div><div class="player-actions">${previous?`<a class="button subtle" href="#/watch/${esc(previous.id)}">${icon('left')}Previous</a>`:'<span></span>'}${next?`<a class="button primary" href="#/watch/${esc(next.id)}">Next episode ${icon('right')}</a>`:`<a class="button secondary" href="#/series/${esc(s.id)}">${s.episodes.length>1?'Season complete':'Pilot complete'} ${icon('check')}</a>`}</div><div class="playback-status" id="playback-status">${e.locked?'Unlock required.':S.user?'Progress saves to your account.':'Sign in to save your watch progress.'}</div><p class="player-caption">KathaLoop Original &middot; HD Vertical Stream</p></div><aside class="player-sidebar"><div class="eyebrow">EPISODE ${String(e.number).padStart(2,'0')} / ${String(s.episodes.length).padStart(2,'0')}</div><h2>${esc(e.title)}</h2><p class="small muted">${esc(e.description)}</p><div class="meta"><span class="badge outline">${esc(s.rating)}</span><span>${duration(e.duration)}</span><span class="dot"></span><span>${esc(s.language)}</span>${e.has_captions?'<span class="badge outline">CC</span>':''}</div><div class="player-settings"><label>${icon('cc')}<select id="caption-select" class="select-small" aria-label="Captions" ${e.locked?'disabled':''}><option value="off">Captions off</option>${e.has_captions?'<option value="on">English CC</option>':''}</select></label><label>Speed <select id="speed-select" class="select-small" aria-label="Playback speed" ${e.locked?'disabled':''}><option value="0.75">0.75x</option><option value="1" selected>1x</option><option value="1.25">1.25x</option><option value="1.5">1.5x</option></select></label><label class="switch-label"><input type="checkbox" id="autoplay-next" ${getPreference('katha_autonext')==='yes'?'checked':''}>Auto next</label></div><div class="section-heading"><div><h3>All episodes</h3></div><button class="text-button accent" data-action="watchlist" data-id="${esc(s.id)}">${icon(saved(s.id)?'check':'plus')}${saved(s.id)?'Saved':'My List'}</button></div><div class="episode-list">${episodeRows(s,e.id)}</div><div class="notice" style="margin-top:22px">${icon('info')}<span>Demo pass = a local account entitlement, not a real payment. The server checks access before sending any video bytes.</span></div></aside></div></div>`;
 document.querySelector('#autoplay-next').addEventListener('change',ev=>setPreference('katha_autonext',ev.target.checked?'yes':'no'));
 if(e.locked)return;
 const video=document.querySelector('#episode-video'),loading=document.querySelector('#player-loading'),status=document.querySelector('#playback-status');
 let stopped=false,lastSaved=0,saving=false,attempted=false;
 const save=async(force=false)=>{
   if(!S.user||!video.duration||video.currentTime<.1||(!force&&Date.now()-lastSaved<4000)||saving)return;
   const position=video.currentTime;lastSaved=Date.now();saving=true;
   try{await api('/api/progress/'+e.id,{method:'PUT',body:{position,client_time:Date.now()},keepalive:true});if(!stopped)status.textContent='Progress saved to your account.';}
   catch(err){if(!stopped)status.textContent='Could not save progress. '+err.message;}
   finally{saving=false;}
 };
 const pagehide=()=>save(true);window.addEventListener('pagehide',pagehide);
 playerCleanup=()=>{stopped=true;save(true);video.pause();video.removeAttribute('src');video.load();window.removeEventListener('pagehide',pagehide);};
 video.addEventListener('loadedmetadata',()=>{
   if(e.progress&&!e.progress.completed&&e.progress.position>1)video.currentTime=Math.min(e.progress.position,Math.max(0,video.duration-1));
 });
 video.addEventListener('canplay',()=>{
   loading.classList.add('hidden');
   if(!attempted){attempted=true;video.play().catch(()=>{status.textContent='Press Play to start. Your browser blocked automatic playback.';});}
 });
 video.addEventListener('waiting',()=>{loading.classList.remove('hidden');loading.innerHTML='<span>Buffering...</span>';});
 video.addEventListener('playing',()=>loading.classList.add('hidden'));
 video.addEventListener('timeupdate',()=>save());video.addEventListener('pause',()=>save(true));
 video.addEventListener('error',()=>{loading.classList.add('hidden');status.textContent='Playback failed. Reload the episode to renew access. Uploaded videos must use a browser-compatible MP4 codec.';});
 video.addEventListener('ended',async()=>{await save(true);if(next&&document.querySelector('#autoplay-next')?.checked)nav('/watch/'+next.id);else status.textContent=next?'Episode complete. Your next chapter is ready.':'You have reached the end. Thanks for watching.';});
 document.querySelector('#caption-select').addEventListener('change',ev=>{for(const track of video.textTracks)track.mode=ev.target.value==='on'?'showing':'disabled';});
 document.querySelector('#speed-select').addEventListener('change',ev=>{video.playbackRate=Number(ev.target.value);});
 try{
  const playback=await api('/api/playback/'+e.id,{method:'POST',body:{}});if(stopped||version!==routeVersion)return;
  video.src=playback.url;
  if(playback.captions){const track=document.createElement('track');track.kind='captions';track.label='English';track.srclang='en';track.src=playback.captions;video.append(track);}
  video.load();
 }catch(err){if(stopped)return;loading.classList.add('hidden');status.textContent=err.message;toast(err.message,'error');}
}
function renderAccount(){
 if(!S.user){main.innerHTML=`<div class="page shell">${emptyState('Every good story needs a place to start.','Create a local account or use a demo login to explore watchlists, saved progress and the creator studio.',`<button class="button primary" data-action="login">${icon('user')}Sign in or create an account</button>`)}</div>`;return;}
 main.innerHTML=`<div class="page shell"><div class="page-head"><div><div class="eyebrow">YOUR KATHALOOP</div><h1>Make yourself at home.</h1><p>Account settings for this local demonstration.</p></div></div><div class="account-layout"><section class="panel"><div class="profile-header"><span class="avatar">${esc(S.user.name.charAt(0))}</span><div><h2>${esc(S.user.name)}</h2><p>${esc(S.user.email)}</p></div></div><div class="account-item"><div><strong>Account role</strong><span>Server-enforced permissions</span></div><span class="badge ${S.user.role==='admin'?'gold':'green'}">${esc(S.user.role.toUpperCase())}</span></div><div class="account-item"><div><strong>Saved stories</strong><span>Available in My List</span></div><strong>${S.library.watchlist.length}</strong></div><div class="account-item"><div><strong>Demo series passes</strong><span>No payment has been collected</span></div><strong>${S.library.passes.length}</strong></div><div class="account-actions"><a href="#/library" class="button secondary small">${icon('bookmark')}My List</a>${S.user.role==='admin'?`<a href="#/studio" class="button primary small">${icon('sparkles')}Open Studio</a>`:''}<button class="button subtle small" data-action="logout">${icon('logout')}Sign out</button></div></section><section class="panel"><h2>Privacy & demo controls</h2><p>Changes affect this account in the local SQLite database.</p><div class="account-item"><div><strong>Clear watch history</strong><span>Remove saved episode progress.</span></div><button class="text-button accent" data-action="clear-history">Clear</button></div><div class="account-item"><div><strong>Reset demo passes</strong><span>Lock premium episodes again for your presentation.</span></div><button class="text-button accent" data-action="reset-passes">Reset</button></div>${S.user.role!=='admin'?`<div class="account-item"><div><strong>Delete this account</strong><span>Delete saved shows, progress and sessions.</span></div><button class="text-button accent" data-action="delete-account">Delete</button></div>`:''}<div class="notice" style="margin-top:20px">${icon('info')}<span>This demo has no email delivery, password recovery service or payment gateway. Do not enter a password you use elsewhere.</span></div></section></div></div>`;
}
function renderInfo(type){
 const content={
  about:`<div class="eyebrow">BUILT TO BE DEMONSTRATED</div><h1>A small app. A complete journey.</h1><p>KathaLoop is an original, local-first microdrama application demo inspired by the general browsing and short-episode patterns of streaming apps. It does not use ReelShort's branding, code, scripts, film footage or poster artwork.</p><h2>What really works</h2><p>Account registration, sign-in, genre and language filters, search, saved shows, episode progress, portrait playback, caption tracks, server-checked access, demo unlocks, administrator uploads and a writing studio. Your data persists in a local SQLite database.</p><h2>What the videos are</h2><p>Eight short MP4s are included: six chapters of The Last Voice Note and two pilot storyboards. They use original illustrated scenes, text and synthetic computer narration. They are not live-action productions or AI-generated actors. The five upcoming concepts have no video episodes.</p><h2>What this demo is not</h2><p>It is not a native app, a paid subscription service, a production CDN, an adaptive HLS platform or DRM. The demo unlock button grants a local entitlement without processing money. The optional AI API requires your own key and a supported model.</p><h2>Story Lab</h2><p>Offline template mode is explicitly labelled and does not call an AI model. Optional live mode sends the title and premise to OpenAI from the server. An AI outline is a draft for human review, never a finished video.</p>`,
  help:`<div class="eyebrow">A DEMO THAT STAYS ON YOUR MACHINE</div><h1>Let's keep the story playing.</h1><h2>Start the app</h2><p>Keep the terminal running and open <code>http://localhost:8000</code>. Do not open index.html directly. Restarting the server keeps your account data; it invalidates temporary playback links, so reopen the episode.</p><h2>Demo accounts</h2><div class="code-block">Viewer: viewer@kathaloop.local / Demo@12345\nStudio: studio@kathaloop.local / Studio@12345</div><p>The sign-in dialog also has one-click demo logins. Known demonstration credentials must not be used on a public production server.</p><h2>No sound or autoplay?</h2><p>Press the Play button and use the video's volume control. Browsers may block autoplay with sound. Select English CC for the separate caption track. The videos already contain story text as part of the animated storyboard.</p><h2>Upload your own episode</h2><p>Sign in as the Studio administrator. Create a story, add an episode, upload a browser-compatible H.264/AAC MP4 under 150 MB, optionally upload WebVTT captions, confirm your rights and publish the episode. Then publish the parent story. No transcoding runs in this local build.</p><h2>Report a problem</h2><p>This package has no live support mailbox. Give the project owner the steps to reproduce, the browser and the error shown in the terminal. For a public launch, add a real support and rights/takedown contact.</p>`,
  privacy:`<div class="eyebrow">TRANSPARENT BY DESIGN</div><h1>Privacy, credits & limits.</h1><h2>Local account data</h2><p>Names, email addresses, salted password hashes, session records, watchlists, playback authorizations and progress are stored in the local SQLite database. Passwords are not stored in plain text. Use fictional demo information rather than personal or production data.</p><h2>Browser storage</h2><p>A same-origin HttpOnly session cookie identifies the session. It is not readable by application JavaScript. Your Auto next preference is stored in browser local storage. The local HTTP build does not set a Secure cookie; HTTPS and production hardening are required before public hosting.</p><h2>External services</h2><p>Normal browsing, playback and the offline writing template make no external calls. Choosing live AI generation sends the story prompt to the configured provider, using a server-side key. No analytics, external fonts or third-party video embeds are loaded.</p><h2>Original content and credits</h2><p>The included story concepts, scripted dialogue and programmatically illustrated poster designs were authored for this demo with AI assistance. Narration was rendered with eSpeak. The build tool uses Pillow and FFmpeg. Those optional tools and font files are not bundled. This is not a claim of exclusive or registered rights in a title or the KathaLoop name.</p><h2>Delete or reset</h2><p>Use Account to clear progress, reset access or delete a viewer account. The development reset utility can remove the entire local database. Uploaded files are not automatically removed when a record changes; inspect the private media uploads folder before sharing your working copy.</p><div class="notice">This page explains the demo's behaviour. It is not a production privacy policy, a license review or legal advice.</div>`
 };
 main.innerHTML=`<div class="page shell"><article class="prose">${content[type]||content.about}<a href="#/" class="button secondary">${icon('back')}Back to stories</a></article></div>`;
}
async function route(){
 const version=++routeVersion;if(playerCleanup){playerCleanup();playerCleanup=null;}
 clearTimeout(searchTimer);const hash=location.hash.slice(1)||'/';const [path,query='']=hash.split('?');const params=new URLSearchParams(query);S.route=path;
 header();main.innerHTML=skeleton();window.scrollTo(0,0);
 try{
  await syncLibrary();S.catalog=(await api('/api/catalog')).series;if(version!==routeVersion)return;
  if(path==='/')renderHome();
  else if(path==='/discover')renderDiscover(params);
  else if(path==='/library')renderLibrary(params);
  else if(path.startsWith('/series/'))await renderDetail(path.split('/')[2],version);
  else if(path.startsWith('/watch/'))await renderPlayer(path.split('/')[2],version);
  else if(path==='/account')renderAccount();
  else if(path==='/studio')await renderStudio(main,S,params,{api,refresh:route,login:showLogin});
  else if(['/about','/help','/privacy'].includes(path))renderInfo(path.slice(1));
  else main.innerHTML=`<div class="page shell">${emptyState('This chapter does not exist.','That page could not be found.',`<a class="button primary" href="#/">Go home</a>`)}</div>`;
  document.title=(path.startsWith('/watch/')?'Now playing':path==='/studio'?'Creator Studio':'Short stories. Big feelings.')+' | KathaLoop';
 }catch(err){if(version===routeVersion)main.innerHTML=failure(err);}
}
function showLogin(mode='login',callback=null){
 if(callback)afterLogin=callback;
 modal(`${brand()}<h2>${mode==='register'?'Your next story starts here.':'Welcome to your next story.'}</h2><p>${mode==='register'?'Create a local demo account. No email is sent.':'Sign in to save stories and keep your place.'}</p><form id="auth-form" class="form" data-mode="${mode}">${mode==='register'?'<div class="field"><label for="auth-name">Name</label><input class="input" id="auth-name" name="name" required minlength="2" maxlength="60" autocomplete="name" placeholder="Your name"></div>':''}<div class="field"><label for="auth-email">Email</label><input class="input" id="auth-email" name="email" type="email" required autocomplete="email" placeholder="you@example.com"></div><div class="field"><label for="auth-password">Password</label><input class="input" id="auth-password" name="password" type="password" required minlength="${mode==='register'?8:1}" maxlength="128" autocomplete="${mode==='register'?'new-password':'current-password'}" placeholder="${mode==='register'?'At least 8 characters':'Your demo password'}"></div><p class="form-error" id="auth-error" role="alert"></p><button class="button primary full" type="submit">${mode==='register'?'Create account':'Sign in'} ${icon('arrow')}</button></form><div class="auth-switch">${mode==='register'?'Already have an account?':'New to KathaLoop?'}<button data-action="auth-switch" data-mode="${mode==='register'?'login':'register'}">${mode==='register'?'Sign in':'Create account'}</button></div><div class="demo-logins"><p>JUST EXPLORING? USE A LOCAL DEMO ACCOUNT</p><div class="demo-login-buttons"><button class="button subtle" data-action="demo-login" data-role="viewer">${icon('user')}Viewer demo</button><button class="button subtle" data-action="demo-login" data-role="studio">${icon('sparkles')}Studio demo</button></div><p style="margin-top:12px">No email recovery. Do not reuse a personal password.</p></div>`,{label:mode==='register'?'Create account':'Sign in'});
}
async function completeLogin(data){
 S.user=data.user;await syncLibrary();header();closeModal();toast('Welcome, '+S.user.name.split(' ')[0]+'.');
 const callback=afterLogin;afterLogin=null;await route();if(callback)await callback();
}
async function changeWatchlist(id){
 if(!S.user){showLogin('login',()=>changeWatchlist(id));return;}
 const value=!saved(id);await api('/api/watchlist/'+encodeURIComponent(id),{method:'PUT',body:{saved:value}});await syncLibrary();
 toast(value?'Added to My List.':'Removed from My List.');
 // Refresh labels in place to avoid interrupting playback or resetting a search field.
 document.querySelectorAll(`[data-action="watchlist"][data-id="${CSS.escape(id)}"]`).forEach(button=>{
  const isCard=button.classList.contains('card-save');button.classList.toggle('saved',value);
  button.setAttribute('aria-pressed',String(value));
  if(isCard){button.innerHTML=icon(value?'check':'plus');const title=S.catalog.find(s=>s.id===id)?.title||'story';button.setAttribute('aria-label',`${value?'Remove '+title+' from':'Add '+title+' to'} My List`);}
  else button.innerHTML=icon(value?'check':'plus')+(value?'In My List':'My List');
 });
 if(currentPath()==='/library')renderLibrary(new URLSearchParams());
}
function unlockModal(id){
 if(!S.user){showLogin('login',()=>unlockModal(id));return;}
 const s=S.catalog.find(x=>x.id===id)||activeDetail;
 modal(`<div class="eyebrow">SANDBOX ACCESS ONLY</div><h2>Keep the story going.</h2><p>Unlock all published episodes of <strong>${esc(s?.title||'this story')}</strong> for your demo account.</p><div class="notice success">${icon('unlock')}<span>No payment gateway is connected. This creates a local entitlement. No card information, billing or real charge is involved.</span></div><div class="form"><button class="button primary full" data-action="confirm-unlock" data-id="${esc(id)}">${icon('check')}Grant demo access - no charge</button><button class="button secondary full" data-action="close-modal">Not now</button></div>`,{label:'Grant demo series access'});
}
async function share(id){const url=location.origin+location.pathname+'#/series/'+id;try{await navigator.clipboard.writeText(url);toast('Story-page link copied. Localhost links work only on your computer.');}catch{modal(`<h2>Share the story page</h2><p>This local address works only where the server is accessible. The private video URL is not shared.</p><input class="input" readonly value="${esc(url)}" aria-label="Story URL">`,{label:'Share story'});}}

document.addEventListener('click',async event=>{
 const el=event.target.closest('[data-action]');if(!el||el.disabled)return;const action=el.dataset.action;
 try{
  if(action.startsWith('studio-')){await handleStudioAction(action,el,S,{refresh:route});return;}
  if(action==='close-modal'){closeModal();afterLogin=null;}
  else if(action==='login')showLogin();
  else if(action==='auth-switch')showLogin(el.dataset.mode);
  else if(action==='demo-login'){
   el.disabled=true;const studio=el.dataset.role==='studio';
   try{await completeLogin(await api('/api/auth/login',{method:'POST',body:{email:studio?'studio@kathaloop.local':'viewer@kathaloop.local',password:studio?'Studio@12345':'Demo@12345'}}));}
   finally{el.disabled=false;}
  }
  else if(action==='logout'){
   if(playerCleanup){playerCleanup();playerCleanup=null;}
   const d=await api('/api/auth/logout',{method:'POST',body:{}});S.user=d.user;await syncLibrary();toast('Signed out.');nav('/');
  }
  else if(action==='watchlist')await changeWatchlist(el.dataset.id);
  else if(action==='open-studio'){
   if(S.user?.role==='admin')nav('/studio');else showLogin('login',()=>{if(S.user?.role==='admin')nav('/studio');else toast('Use the Studio demo account to access the creator tools.','error');});
  }
  else if(action==='scroll-row'){const row=document.getElementById(el.dataset.target);row?.scrollBy({left:row.clientWidth*.8*Number(el.dataset.dir),behavior:'smooth'});}
  else if(action==='filter-genre'){S.genre=el.dataset.genre;updateSearch();}
  else if(action==='reset-search'){S.genre='';S.language='';S.search='';document.querySelector('#story-search').value='';document.querySelector('#language-filter').value='';updateSearch();}
  else if(action==='library-tab'){S.libraryTab=el.dataset.tab;history.replaceState(null,'','#/library?tab='+S.libraryTab);renderLibrary(new URLSearchParams());}
  else if(action==='share')await share(el.dataset.id);
  else if(action==='unlock')unlockModal(el.dataset.id);
  else if(action==='confirm-unlock'){
   el.disabled=true;try{await api('/api/demo/unlock',{method:'POST',body:{series_id:el.dataset.id}});closeModal();toast('Demo access granted. No payment was made.');await route();}finally{el.disabled=false;}
  }
  else if(action==='clear-history')modal(`<h2>Clear watch history?</h2><p>This removes saved episode progress from your account.</p><button class="button danger full" data-action="confirm-clear-history">Clear saved progress</button>`,{label:'Clear watch history'});
  else if(action==='confirm-clear-history'){await api('/api/me/history',{method:'DELETE',body:{}});closeModal();toast('Watch history cleared.');await route();}
  else if(action==='reset-passes'){await api('/api/me/passes',{method:'DELETE',body:{}});toast('Demo passes reset. Admins retain their role-based preview access.');await route();}
  else if(action==='delete-account')modal(`<h2>Delete this local account?</h2><p>This permanently deletes your profile, saved stories, progress and sessions.</p><form id="delete-account-form" class="form"><div class="field"><label for="delete-password">Confirm your password</label><input class="input" id="delete-password" name="password" type="password" required autocomplete="current-password"></div><p class="form-error" id="delete-error"></p><button class="button danger" type="submit">Delete account permanently</button></form>`,{label:'Delete account'});
  else if(action==='retry')await route();
  else if(action==='save-api-base'){const v=document.querySelector('#api-base-input')?.value||'';setApiBase(v);await boot();}
  else if(action==='hero-slide'){S.heroIndex=Number(el.dataset.index)||0;renderHome();}
  else if(action==='scroll-top'){window.scrollTo({top:0,behavior:'smooth'});}
 }catch(err){toast(err.message,'error');}
});
document.addEventListener('submit',async event=>{
 const form=event.target;if(!(form instanceof HTMLFormElement))return;
 if(form.id.startsWith('studio-')){event.preventDefault();await handleStudioSubmit(form,S,{refresh:route});return;}
 if(form.id==='auth-form'){
  event.preventDefault();const button=form.querySelector('[type="submit"]');button.disabled=true;const err=form.querySelector('#auth-error');err.textContent='';
  try{const body=Object.fromEntries(new FormData(form));const data=await api('/api/auth/'+form.dataset.mode,{method:'POST',body});await completeLogin(data);}catch(error){err.textContent=error.message;}finally{button.disabled=false;}
 }
 if(form.id==='delete-account-form'){
  event.preventDefault();const button=form.querySelector('button[type="submit"]');button.disabled=true;
  try{await api('/api/me/account',{method:'DELETE',body:Object.fromEntries(new FormData(form))});S.user=null;closeModal();toast('Local account deleted.');nav('/');}catch(err){form.querySelector('#delete-error').textContent=err.message;}finally{button.disabled=false;}
 }
});
document.addEventListener('keydown',event=>{
 if(event.key==='Escape'&&document.querySelector('[role="dialog"]')){closeModal();return;}
 if(event.key==='/'&&!document.querySelector('[role="dialog"]')&&!['INPUT','TEXTAREA','SELECT'].includes(document.activeElement?.tagName)){
  event.preventDefault();if(currentPath()!=='/discover'){nav('/discover');setTimeout(()=>document.querySelector('#story-search')?.focus(),200);}else document.querySelector('#story-search')?.focus();
 }
});
window.addEventListener('scroll',()=>{
 const hdr=document.querySelector('#header'),topBtn=document.querySelector('#back-to-top');
 if(hdr)hdr.classList.toggle('scrolled',window.scrollY>24);
 if(topBtn)topBtn.classList.toggle('visible',window.scrollY>420);
},{passive:true});
window.addEventListener('hashchange',route);
async function boot(){
 if(!document.querySelector('#back-to-top')){
  const btn=document.createElement('button');btn.id='back-to-top';btn.className='back-to-top';btn.dataset.action='scroll-top';btn.setAttribute('aria-label','Back to top');btn.innerHTML='&#8593;';document.body.append(btn);
 }
 footer();try{const session=await initializeSession();S.user=session.user;S.aiConfigured=session.ai_configured;S.catalog=(await api('/api/catalog')).series;try{S.recommendations=(await api('/api/recommendations')).series;}catch{S.recommendations=[];}await route();}
 catch(err){header();main.innerHTML=failure(err);}
}
await boot();
