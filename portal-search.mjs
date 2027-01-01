import {mountConfiguredSearch} from '/search/app.mjs?v=private-query-v1';

const panel=document.getElementById('portal-search');
const input=panel.querySelector('#query');
const close=panel.querySelector('#portal-search-close');
const clear=panel.querySelector('#portal-search-clear');
const backdrop=document.createElement('div');
backdrop.id='portal-search-backdrop';
backdrop.hidden=true;
backdrop.setAttribute('aria-hidden','true');
document.body.append(backdrop);
const slots={ru:document.querySelector('[data-search-slot="ru"]'),en:document.querySelector('[data-search-slot="en"]')};
const inerted=new Set();
let opened=false,suppressFocus=false,controller;
const portalLang=()=>location.hash==='#en'||(location.hash!=='#ru'&&/^\/en(?:\/index\.html|\/)?$/.test(location.pathname))?'en':'ru';
const singleSlot=!(slots.ru&&slots.en);

function updateControls(){
  const lang=portalLang(),english=lang==='en';
  close.setAttribute('aria-label',english?'Close search':'Закрыть поиск');
  clear.setAttribute('aria-label',english?'Clear search':'Очистить поиск');
  clear.textContent=english?'Clear':'Очистить';
  close.hidden=!opened;
  clear.hidden=!opened||!input.value.trim();
}
function updateHeight(){
  if(!opened)return;
  const r=panel.getBoundingClientRect();
  const vv=window.visualViewport;
  const bottom=vv?vv.height+vv.offsetTop:innerHeight;
  panel.style.setProperty('--portal-search-height',Math.max(80,Math.floor(bottom-r.bottom-20))+'px');
}
function releaseBackground(){
  inerted.forEach(el=>{el.inert=false;});
  inerted.clear();
}
function restrictBackground(){
  releaseBackground();
  const main=panel.closest('main');
  const current=panel.closest('.language-view')||main;
  const targets=current===main?[...main.children]:[...main.children,...current.children];
  for(const el of targets){
    if(el===current||el===panel.parentElement||el.inert)continue;
    el.inert=true;inerted.add(el);
  }
}
function openSearch(){
  if(opened)return;
  opened=true;
  panel.setAttribute('role','dialog');
  panel.setAttribute('aria-modal','true');
  backdrop.hidden=false;
  document.documentElement.classList.add('portal-search-open');
  restrictBackground();
  if(singleSlot&&(panel.getBoundingClientRect().top<0||panel.getBoundingClientRect().bottom>innerHeight))panel.scrollIntoView({block:'start'});
  updateControls();
  updateHeight();
}
function closeSearch(){
  if(!opened)return;
  opened=false;
  panel.removeAttribute('role');
  panel.removeAttribute('aria-modal');
  backdrop.hidden=true;
  document.documentElement.classList.remove('portal-search-open');
  releaseBackground();
  suppressFocus=true;
  input.focus({preventScroll:true});
  suppressFocus=false;
  updateControls();
}
function relocate(){
  const slot=slots[portalLang()]||slots.ru||slots.en;
  if(panel.parentElement!==slot){
    const wasOpen=opened,hadFocus=panel.contains(document.activeElement);
    slot.append(panel);
    if(wasOpen){restrictBackground();if(hadFocus)input.focus({preventScroll:true});}
  }
  controller?.refreshLanguage();
  updateControls();
  updateHeight();
}
relocate();
controller=mountConfiguredSearch(panel,{baseLanguage:portalLang,documentLanguage:false,onEscape:closeSearch,onRestore:openSearch});
input.addEventListener('focus',()=>{if(!suppressFocus)openSearch();});
input.addEventListener('click',openSearch);
input.addEventListener('input',()=>{openSearch();updateControls();});
input.addEventListener('keydown',e=>{if(!opened&&e.key!=='Tab'&&e.key!=='Escape')openSearch();});
close.addEventListener('click',closeSearch);
clear.addEventListener('click',()=>{controller.clear();updateControls();input.focus();});
backdrop.addEventListener('click',closeSearch);
panel.addEventListener('keydown',e=>{
  if(!opened)return;
  if(e.key==='Escape'){e.preventDefault();closeSearch();return;}
  if(e.key==='Tab'){
    const focusable=[...panel.querySelectorAll('input,button:not([hidden]),a[href]')].filter(el=>el.getClientRects().length);
    const first=focusable[0],last=focusable.at(-1);
    if(e.shiftKey&&document.activeElement===first){e.preventDefault();last?.focus();}
    else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first?.focus();}
  }
});
addEventListener('mf-portal-language-change',relocate);
if(singleSlot)addEventListener('hashchange',()=>{controller?.refreshLanguage();updateControls();updateHeight();});
addEventListener('resize',updateHeight,{passive:true});
addEventListener('scroll',updateHeight,{passive:true});
window.visualViewport?.addEventListener('resize',updateHeight,{passive:true});
window.visualViewport?.addEventListener('scroll',updateHeight,{passive:true});
