/* Shared contextual portal return: one fixed control, independent of site layout. */
(function(){
  'use strict';
  var origin=location.origin;
  // Shared first-party analytics loader. The loader itself enforces consent and launch state.
  if(origin==='https://prostostone.github.io'&&!window.ecosystemAnalytics&&!document.getElementById('mf-ecosystem-analytics-loader')){
    var analytics=document.createElement('script');analytics.id='mf-ecosystem-analytics-loader';analytics.src='/assets/ecosystem-analytics.js';analytics.async=true;document.head.appendChild(analytics);
  }
  var project=/^\/(?:Monophenomenalism|map|yavlenie|second-reading|Justresearch|objections|mapobjections|workspace|search)(?:\/|$)/;
  var portal=/^\/(?:index\.html|en\/?|en\/index\.html)?$/;
  var alias=/^\/projects\/(?:index\.html)?$/;
  var isPortal=portal.test(location.pathname);
  var isSearch=/^\/search(?:\/(?:index\.html)?)?$/.test(location.pathname);
  var entryHash=location.hash;
  function localURL(value){
    if(!value)return null;
    try{var u=new URL(value);return u.origin===origin?u:null;}catch(e){return null;}
  }
  var prior=localURL(document.referrer);
  var destination=null;
  if(isPortal){
    if(prior&&project.test(prior.pathname))destination=prior;
    try{
      var saved=sessionStorage.getItem('mf-portal-return');
      sessionStorage.removeItem('mf-portal-return');
      if(!destination&&saved&&prior&&alias.test(prior.pathname)){
        var record=JSON.parse(saved);
        var candidate=localURL(record.url);
        if(candidate&&project.test(candidate.pathname)&&Date.now()-record.at<30000&&Date.now()>=record.at)destination=candidate;
      }
    }catch(e){}
    if(!destination)return;
  }else if(!project.test(location.pathname)||!prior||!(portal.test(prior.pathname)||alias.test(prior.pathname)))return;
  if(document.getElementById('mf-portal-return'))return;

  var link=document.createElement('a');
  link.id='mf-portal-return';
  link.className='mf-portal-return';
  function language(){
    var english=location.hash==='#en'||/^en\b/i.test(document.documentElement.lang)||new URL(location.href).searchParams.get('lang')==='en'||/\/en\//.test(location.pathname)||/_en-\d+\.html$/.test(location.pathname);
    link.lang=english?'en':'ru';
    link.setAttribute('aria-label',isPortal?(english?'Back to previous project':'Назад к предыдущему проекту'):(english?'Back to all projects':'Назад ко всем проектам'));
    if(isPortal)link.href=destination.href;
    else if(isSearch&&portal.test(prior.pathname))link.href=prior.href;
    else if(prior.searchParams.get('q')){
      // Same-origin referrers retain the query (but omit fragments).
      // The history path below still restores the original entry exactly.
      var searched=new URL(origin+(portal.test(prior.pathname)&&/^\/en(?:\/|$)/.test(prior.pathname)?'/en/':english?'/en/':'/'));
      searched.search=prior.search;
      searched.hash='';
      link.href=searched.href;
    }else link.href=origin+(portal.test(prior.pathname)&&/^\/en(?:\/|$)/.test(prior.pathname)?'/en/':english?'/en/':'/');
  }
  link.innerHTML='<svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true" focusable="false"><path d="M15 5l-7 7 7 7" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  language();

  var css=document.createElement('style');css.id='mf-portal-return-style';
  css.textContent='html body>a#mf-portal-return.mf-portal-return{all:initial!important;box-sizing:border-box!important;position:fixed!important;top:auto!important;right:auto!important;left:calc(32px + env(safe-area-inset-left, 0px))!important;bottom:calc(32px + env(safe-area-inset-bottom, 0px))!important;z-index:2147483647!important;display:grid!important;place-items:center!important;width:44px!important;height:44px!important;min-width:44px!important;min-height:44px!important;max-width:44px!important;max-height:44px!important;padding:0!important;margin:0!important;border-radius:50%!important;border:1px solid rgba(225,225,225,.32)!important;background:rgba(70,70,70,.25)!important;-webkit-backdrop-filter:blur(10px) saturate(100%)!important;backdrop-filter:blur(10px) saturate(100%)!important;color:#fff!important;box-shadow:0 2px 10px #0005!important;cursor:pointer!important;text-decoration:none!important;touch-action:manipulation!important;opacity:1!important;visibility:visible!important;pointer-events:auto!important}html body>a#mf-portal-return.mf-portal-return svg{display:block!important;width:22px!important;height:22px!important;max-width:none!important;margin:0!important;padding:0!important;color:inherit!important;filter:drop-shadow(0 1px 1px #000b) drop-shadow(0 0 1px #0008)!important;overflow:visible!important}html body>a#mf-portal-return.mf-portal-return:hover{background:rgba(70,70,70,.39)!important}html body>a#mf-portal-return.mf-portal-return:focus-visible{outline:2px solid #fff!important;outline-offset:3px!important;box-shadow:0 0 0 6px #484848,0 2px 10px #0005!important}';
  document.head.appendChild(css);
  document.body.appendChild(link);
  link.addEventListener('click',function(e){
    if(e.button===0&&!e.metaKey&&!e.ctrlKey&&!e.shiftKey&&!e.altKey&&history.length>1&&!(isSearch&&location.hash!==entryHash)){
      e.preventDefault();history.back();
    }
  });
  if(isPortal){
    addEventListener('mf-portal-language-change',language);
    addEventListener('hashchange',language);
    addEventListener('popstate',language);
  }else{
    if(isSearch&&typeof MutationObserver==='function'){
      new MutationObserver(language).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
    }
    if(location.pathname.startsWith('/map/')){
      var meditation=document.getElementById('meditate');
      if(meditation)meditation.addEventListener('click',function(){link.remove();},{once:true});
    }
    if(/^\/objections(?:\/|$)/.test(location.pathname)){
      function syncDepth(){link.hidden=(history.state&&history.state.mfCatalogDepth||0)>=3;}
      addEventListener('mf-catalog-step',syncDepth);
      addEventListener('popstate',syncDepth);
      syncDepth();
      css.textContent+='html body>a#mf-portal-return.mf-portal-return[hidden]{display:none!important}';
      return;
    }
    if(/^\/mapobjections(?:\/|$)/.test(location.pathname)){
      addEventListener('mf-mapobjections-step',function(){link.remove();},{once:true});
    }
    var startHash=location.hash;
    addEventListener('hashchange',function(){
      if(location.hash!==startHash&&!(isSearch&&location.hash==='#top'))link.remove();
    });
  }
})();
