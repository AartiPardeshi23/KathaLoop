export const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const paths = {
  play: '<path d="m8 5 11 7-11 7z"/>',
  search: '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4.5 4.5"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  close: '<path d="m6 6 12 12M6 18 18 6"/>',
  right: '<path d="m9 5 7 7-7 7"/>',
  left: '<path d="m15 5-7 7 7 7"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  arrow: '<path d="M5 12h14m-6-6 6 6-6 6"/>',
  back: '<path d="M19 12H5m6-6-6 6 6 6"/>',
  home: '<path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z"/>',
  compass: '<circle cx="12" cy="12" r="9"/><path d="m16 8-3 5-5 3 3-5z"/>',
  bookmark: '<path d="M6 3h12v18l-6-4-6 4z"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21v-2a7 7 0 0 1 14 0v2"/>',
  sparkles: '<path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5zM20 2v4m-2-2h4"/>',
  lock: '<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3M12 14v3"/>',
  unlock: '<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 7.5-2M12 14v3"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7v.1"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  share: '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.5 10.5 7-4M8.5 13.5l7 4"/>',
  film: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 4v16M17 4v16M3 8h4M3 16h4M17 8h4M17 16h4"/>',
  logout: '<path d="M10 4H4v16h6M9 12h12m-4-4 4 4-4 4"/>',
  upload: '<path d="M12 16V3m-5 5 5-5 5 5M4 16v5h16v-5"/>',
  download: '<path d="M12 3v13m-5-5 5 5 5-5M4 17v4h16v-4"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  cc: '<rect x="2" y="5" width="20" height="14" rx="3"/><path d="M10 9H7v6h3m8-6h-3v6h3"/>',
  fullscreen: '<path d="M8 3H3v5m13-5h5v5M3 16v5h5m8 0h5v-5"/>',
  refresh: '<path d="M20 7v5h-5M4 17v-5h5M5.4 7a8 8 0 0 1 13.2-2L20 7M4 17l1.4 2A8 8 0 0 0 19 17"/>',
  mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 6 9 7 9-7"/>',
  trash: '<path d="M3 6h18M8 6V3h8v3M5 6l1 15h12l1-15M10 10v7M14 10v7"/>',
};
export function icon(name, cls = '') { return `<svg class="icon ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths[name] || paths.info}</svg>`; }
export function duration(seconds) { const n=Math.round(seconds||0); return `${Math.floor(n/60)}:${String(n%60).padStart(2,'0')}`; }
export function toast(message, type = 'success') {
  const root=document.querySelector('#toast-root'), el=document.createElement('div');
  el.className=`toast ${type}`; el.innerHTML=`${icon(type==='error'?'info':'check')}<span>${escapeHTML(message)}</span>`;
  root.append(el); setTimeout(()=>el.remove(),4800);
}
let previousFocus=null;
export function modal(content, { wide=false, label='Dialog' } = {}) {
  previousFocus=document.activeElement;
  const root=document.querySelector('#modal-root');
  root.innerHTML=`<div class="modal-overlay"><section class="modal ${wide?'modal-wide':''}" role="dialog" aria-modal="true" aria-label="${escapeHTML(label)}"><button class="icon-button modal-close" data-action="close-modal" aria-label="Close dialog">${icon('close')}</button>${content}</section></div>`;
  document.body.classList.add('modal-open');
  setTimeout(()=>root.querySelector('input,select,textarea,button')?.focus(),30);
}
export function closeModal() {
  document.querySelector('#modal-root').innerHTML=''; document.body.classList.remove('modal-open');
  previousFocus?.focus?.(); previousFocus=null;
}
export function emptyState(title, description, action='') {
  return `<div class="empty-state"><div class="empty-icon">${icon('film')}</div><h2>${escapeHTML(title)}</h2><p>${escapeHTML(description)}</p>${action}</div>`;
}
export function skeleton() { return `<div class="page shell"><div class="skeleton-heading shimmer"></div><div class="poster-grid">${Array.from({length:4},()=>'<div class="skeleton-card shimmer"></div>').join('')}</div></div>`; }
export function failure(error) {
  const isCap = typeof window !== 'undefined' && window.Capacitor?.isNativePlatform?.();
  const currentApi = (typeof localStorage !== 'undefined' && localStorage.getItem('kathaloop_api_base')) || (isCap ? 'http://10.0.2.2:8000' : '');
  const serverBox = isCap ? `<div class="form" style="max-width:360px;margin:20px auto 0;text-align:left"><div class="field"><label for="api-base-input">Server URL (for real phone use LAN IP or tunnel URL)</label><input class="input" id="api-base-input" type="url" value="${escapeHTML(currentApi)}" placeholder="http://192.168.1.10:8000"></div><button class="button secondary full" data-action="save-api-base">Save Server URL &amp; Retry</button></div>` : '';
  return `<div class="page shell">${emptyState('Something interrupted the story.',error.message,`<button class="button primary" data-action="retry">${icon('refresh')}Try again</button>${serverBox}`)}</div>`;
}
export function downloadJSON(document,name='story-outline.json') {
  const link=document.createElement('a');link.href=URL.createObjectURL(new Blob([JSON.stringify(document,null,2)],{type:'application/json'}));
  link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}
document.addEventListener('keydown',event=>{
  const dialog=document.querySelector('[role="dialog"]');if(!dialog)return;
  if(event.key==='Escape'){event.preventDefault();closeModal();}
  if(event.key==='Tab'){
    const focusable=[...dialog.querySelectorAll('button:not([disabled]),a[href],input:not([disabled]),select,textarea,[tabindex="0"]')];
    const first=focusable[0],last=focusable.at(-1);
    if(event.shiftKey&&document.activeElement===first){event.preventDefault();last?.focus();}
    else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first?.focus();}
  }
});
