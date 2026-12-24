/* Shared contextual portal return. Loaded only as site navigation, never changes articles. */
(function(){
  'use strict';
  var origin=location.origin;
  var prior;
  try{prior=new URL(document.referrer);}catch(e){return;}
  if(prior.origin!==origin||!['/','/index.html','/projects/','/projects/index.html'].includes(prior.pathname))return;
  var project=/^\/(?:Monophenomenalism|map|yavlenie|second-reading|Justresearch)(?:\/|$)/;
  if(!project.test(location.pathname)||document.getElementById('mf-portal-return'))return;

  var english= location.hash==='#en'||/^en\b/i.test(document.documentElement.lang)||new URL(location.href).searchParams.get('lang')==='en'||/\/en\//.test(location.pathname)||/_en-\d+\.html$/.test(location.pathname);
  var link=document.createElement('a');
  link.id='mf-portal-return';
  link.className='mf-portal-return';
  link.href=origin+'/'+(english?'#en':'');
  link.lang=english?'en':'ru';
  link.setAttribute('aria-label',english?'Back to all projects':'Назад ко всем проектам');
  link.textContent=english?'← Back':'← Назад';

  // Default markup is intentionally compact and inherits the current site's color.
  var css=document.createElement('style');css.id='mf-portal-return-style';
  css.textContent='.mf-portal-return{box-sizing:border-box;display:inline-flex!important;align-items:center;justify-content:center;flex:none;gap:.35em;width:auto!important;min-height:36px;padding:5px 10px!important;border:1px solid currentColor!important;border-radius:7px!important;font:600 13px/1.1 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif!important;white-space:nowrap;text-decoration:none!important;letter-spacing:normal!important;text-transform:none!important;color:inherit;opacity:.94;background:transparent;cursor:pointer}.mf-portal-return:hover{opacity:1}.mf-portal-return:focus-visible{outline:2px solid currentColor;outline-offset:3px}.mf-portal-return--floating{position:fixed!important;z-index:90;top:var(--mf-portal-return-top,64px);inset-inline-start:max(10px,env(safe-area-inset-left));background:var(--mf-portal-return-bg,#17212d)!important;color:var(--mf-portal-return-fg,#e4effa)!important;border-color:var(--mf-portal-return-border,#63768a)!important;box-shadow:0 2px 9px #0002}';
  document.head.appendChild(css);
  var mount=document.querySelector('[data-portal-return-anchor]');
  var minWidth=mount?Number(mount.getAttribute('data-portal-return-min-width')||0):0;
  var fineOnly=mount&&mount.hasAttribute('data-portal-return-fine-pointer');
  var responsive=Boolean(mount&&(minWidth||fineOnly));
  var mapPage=location.pathname.startsWith('/map/');
  function canMount(){
    return Boolean(mount&&(!minWidth||innerWidth>=minWidth)&&(!fineOnly||!matchMedia('(pointer:coarse)').matches));
  }
  function updateFloatingPosition(){
    var header=document.querySelector('header');
    var headerBottom=header?header.getBoundingClientRect().bottom:0;
    var top=(headerBottom>=16&&headerBottom<Math.min(160,innerHeight/3))?Math.round(headerBottom+8):12;
    // The map's filter legend sits immediately below its fixed header.
    // Keep the return control below the actual visible row, not over the filters.
    if(location.pathname.startsWith('/map/')){
      var legend=document.getElementById('legend');
      if(legend){
        var box=legend.getBoundingClientRect();
        if(box.height>0&&box.bottom<innerHeight*0.45)top=Math.max(top,Math.ceil(box.bottom+8));
      }
    }
    link.style.setProperty('--mf-portal-return-top',top+'px');
  }
  function dock(){
    if(!document.body)return;
    link.classList.add('mf-portal-return--floating');
    updateFloatingPosition();
    var color=getComputedStyle(document.body).color;
    var nums=color.match(/[\d.]+/g)||[];
    var light=nums.length>=3&&(.2126*Number(nums[0])+.7152*Number(nums[1])+.0722*Number(nums[2])<128);
    if(light){
      link.style.setProperty('--mf-portal-return-bg','#ffffff');
      link.style.setProperty('--mf-portal-return-fg','#263545');
      link.style.setProperty('--mf-portal-return-border','#8e9ba8');
    }
    document.body.appendChild(link);
    if(mapPage)requestAnimationFrame(updateFloatingPosition);
  }
  function insertInline(){
    link.classList.remove('mf-portal-return--floating');
    mount.insertBefore(link,mount.firstChild);
    requestAnimationFrame(function(){
      if(!link.isConnected||link.parentElement!==mount)return;
      var rect=link.getBoundingClientRect();
      if(rect.width<1||rect.height<1||rect.left<0||rect.right>innerWidth+1||
          (responsive&&mount.scrollWidth>mount.clientWidth+1))dock();
    });
  }
  if(canMount())insertInline();else dock();
  if(mapPage||responsive){
    addEventListener('resize',function(){
      if(!link.isConnected)return;
      if(responsive){
        if(canMount()&&link.parentElement!==mount)insertInline();
        else if(!canMount()&&link.parentElement===mount)dock();
      }
      if(link.classList.contains('mf-portal-return--floating'))updateFloatingPosition();
    },{passive:true});
  }
  if(mapPage){
    var filters=document.getElementById('legend');
    if(filters&&typeof ResizeObserver==='function'){
      var observer=new ResizeObserver(function(){
        if(!link.isConnected){observer.disconnect();return;}
        if(link.classList.contains('mf-portal-return--floating'))updateFloatingPosition();
      });
      observer.observe(filters);
    }
  }

  // In the usual same-tab transition, preserve the portal's exact history entry.
  // A new-tab or no-history fallback still opens the correct language of the portal.
  link.addEventListener('click',function(e){
    if(e.button===0&&!e.metaKey&&!e.ctrlKey&&!e.shiftKey&&!e.altKey&&history.length>1){
      e.preventDefault();history.back();
    }
  });
  // Another document will not have the root as referrer. Within-document routes
  // similarly stop showing the first-entry shortcut after moving to another section.
  if(location.pathname.startsWith('/map/')){
    var meditation=document.getElementById('meditate');
    if(meditation)meditation.addEventListener('click',function(){link.remove();},{once:true});
  }
  var startHash=location.hash;
  addEventListener('hashchange',function(){
    if(location.hash!==startHash){link.remove();}
  });
})();
