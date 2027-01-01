/* Analytics paused while a minimal, cookieless replacement is evaluated. No collection or consent UI. */
(function () {
  'use strict';
  if (window.ecosystemAnalytics) return;
  const ID = 116776326;
  const ORIGIN = 'https://prostostone.github.io';
  const KEY = 'mf-analytics-consent-v1';
  const MAX_AGE = 180 * 24 * 60 * 60 * 1000;
  const COLLECTION_ENABLED = false;
  const STOP = 'disableYaCounter' + ID;
  const TAG = 'https://mc.yandex.ru/metrika/tag.js?id=' + ID;
  const CHOICES = new Set(['visits', 'visits-and-replay', 'decline']);
  const EVENTS = new Set(['pdf_download', 'txt_download', 'source_open', 'project_open', 'objection_open', 'meditation_start', 'game_start', 'search_used']);
  let started = false, tag, activeChoice, blockedForPage = false;
  // The key stores only the visitor's choice and its expiry, never a visitor identifier.
  function readConsent() {
    try {
      const record = JSON.parse(localStorage.getItem(KEY) || 'null');
      if (record && CHOICES.has(record.choice) && Number.isFinite(record.at) && record.at <= Date.now() && Date.now() - record.at < MAX_AGE) return record.choice;
    } catch (_) {}
    return null;
  }
  function remember(choice) {
    try {
      localStorage.setItem(KEY, JSON.stringify({choice, at: Date.now()}));
      return readConsent() === choice;
    } catch (_) {
      try { localStorage.removeItem(KEY); } catch (_) {}
      return false;
    }
  }
  function privacySignal() {
    return navigator.globalPrivacyControl === true || ['1','yes'].includes(navigator.doNotTrack) || ['1','yes'].includes(window.doNotTrack);
  }
  function cleanURL(value, externalOriginOnly) {
    try {
      const url = new URL(value);
      if (!['http:', 'https:'].includes(url.protocol)) return '';
      if (externalOriginOnly && url.origin !== ORIGIN) return url.origin + '/';
      return url.origin + url.pathname;
    } catch (_) { return ''; }
  }
  function hasFreeText() {
    return !!document.querySelector('input:not([type]),input[type="text"],input[type="search"],input[type="email"],input[type="password"],input[type="tel"],textarea,[contenteditable="true"]');
  }
  function searchSurface() {
    return /^\/(?:index\.html|en\/?|en\/index\.html)?$/.test(location.pathname) ||
      /^\/search(?:\/|$)/.test(location.pathname) ||
      /^(?:\/Monophenomenalism(?:\/index\.html|\/)?)$/.test(location.pathname);
  }
  function unsafePage() {
    // Old cached search clients and uncleaned legacy question URLs fail closed.
    if (location.origin !== ORIGIN || window.top !== window || !!location.search ||
        /^\/workspace(?:\/|$)/.test(location.pathname)) return true;
    if (searchSurface()) return document.documentElement.dataset.mfSearchPrivacy !== 'history-v1';
    return hasFreeText();
  }
  function replayAllowed(choice) {
    if (choice !== 'visits-and-replay' || searchSurface() || location.hash || hasFreeText()) return false;
    // Only public reading pages, not search or interactive tools.
    return /^\/(?:objections\/(?:en\/)?cr-\d{3}\.html|(?:second-reading|Justresearch)\/(?:en\/)?\d{2}\.html|yavlenie\/(?:en\/)?[^/]+\/(?:[^/]+\/)?|Monophenomenalism\/(?:model|monophenomenalism|working_map)(?:_en)?(?:-\d+)?\.html)$/.test(location.pathname);
  }
  function stop() {
    window[STOP] = true;
    if (started && typeof window.ym === 'function') { try { window.ym(ID, 'destruct'); } catch (_) {} }
    started = false; activeChoice = undefined;
    if (tag) { tag.remove(); tag = undefined; }
  }
  function start() {
    const choice = readConsent();
    if (!COLLECTION_ENABLED || blockedForPage || started || choice !== 'visits' && choice !== 'visits-and-replay' ||
        privacySignal() || unsafePage()) return false;
    window[STOP] = false;
    window.ym = window.ym || function () { (window.ym.a = window.ym.a || []).push(arguments); };
    window.ym.l = Date.now();
    window.ym(ID, 'init', {ssr:true, disableYtm:true, ecommerce:false, trackHash:false,
      trackLinks:false, clickmap:!searchSurface() && !hasFreeText(), webvisor:replayAllowed(choice), accurateTrackBounce:true,
      sendTitle:false, url:cleanURL(location.href, false), referrer:cleanURL(document.referrer, true)});
    tag = document.createElement('script');
    tag.async = true;
    tag.src = TAG;
    tag.referrerPolicy = 'no-referrer';
    tag.dataset.mfAnalyticsTag = '1';
    tag.onerror = stop;
    started = true; activeChoice = choice;
    document.head.appendChild(tag);
    return true;
  }
  function setConsent(choice) {
    if (!CHOICES.has(choice)) return false;
    const wasStarted = started;
    if (readConsent() === choice && !blockedForPage) return true;
    if (!remember(choice)) {
      blockedForPage = true;
      stop();
      return false;
    }
    blockedForPage = false;
    stop();
    // Reload after an active opt-out / preference change to unload all vendor code.
    // The stored choice is respected on the next page, including across projects.
    if (wasStarted) { location.reload(); return true; }
    start();
    return true;
  }
  function event(name) {
    if (!started || window[STOP] || privacySignal() || readConsent() !== activeChoice || unsafePage() || !EVENTS.has(name)) return false;
    window.ym(ID, 'reachGoal', name);
    return true;
  }
  window[STOP] = true;
  window.ecosystemAnalytics = Object.freeze({readConsent, setConsent, event, get collectionEnabled(){return COLLECTION_ENABLED;}});
  window.addEventListener('storage', e => {
    if (e.key !== KEY && e.key !== null) return;
    if (started) { stop(); location.reload(); } else start();
  });
  window.addEventListener('pageshow', e => {
    if (!e.persisted) return;
    if (started && (privacySignal() || readConsent() !== activeChoice || unsafePage())) {
      stop(); location.reload();
    } else start();
  });
  document.addEventListener('mf-search-privacy-ready', start);
  function init() {
    if (COLLECTION_ENABLED) installConsentUI();
    start();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init, {once:true});
  else init();

  // Isolated UI: no dependency on a project's styles, language switch or layout.
  function installConsentUI() {
    if (location.origin !== ORIGIN || window.top !== window || !document.body || document.getElementById('mf-analytics-consent')) return;
    const translations = {
      ru: {
        label: 'Статистика посещений',
        notice: 'Яндекс Метрика использует cookies для статистики посещений.',
        more: 'Подробнее', less: 'Свернуть', decline: 'Отказаться', allow: 'Разрешить',
        details: 'Статистика включает просмотры страниц, сведения об устройстве, примерном регионе и источнике перехода, а на подходящих страницах - карту кликов. Поисковые вопросы не передаются. Выбор сохраняется на всех проектах на 180 дней; его можно изменить в настройках статистики.',
        replay: 'Разрешить запись действий на страницах без полей ввода',
        provider: 'О данных Метрики', settings: 'Настройки статистики',
        blocked: 'Браузер запретил статистику. Данные не отправляются.',
        failed: 'Выбор не сохранился. Статистика на этой странице отключена.'
      },
      en: {
        label: 'Visit statistics',
        notice: 'Yandex Metrica uses cookies for visit statistics.',
        more: 'Details', less: 'Show less', decline: 'Decline', allow: 'Allow',
        details: 'Statistics include page views, device, approximate region and referral information, and click maps on suitable pages. Search questions are not sent. Your choice applies across projects for 180 days and can be changed in analytics settings.',
        replay: 'Allow session replay on pages without text fields',
        provider: 'About Metrica data', settings: 'Analytics settings',
        blocked: 'Your browser blocks analytics. No data is sent.',
        failed: 'Your choice could not be saved. Analytics is off on this page.'
      }
    };
    const host = document.createElement('div');
    if (!host.attachShadow) return;
    host.id = 'mf-analytics-consent';
    document.body.appendChild(host);
    const root = host.attachShadow({mode:'open'});
    const style = document.createElement('style');
    style.textContent = `
      :host{all:initial;color-scheme:dark;font:400 13px/1.45 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
      *{box-sizing:border-box}
      [hidden]{display:none!important}
      .panel{position:fixed;z-index:2147483000;right:max(16px,env(safe-area-inset-right));bottom:max(16px,env(safe-area-inset-bottom));width:min(324px,calc(100vw - 32px));margin:0;padding:12px 14px;border:0;border-radius:12px;background:rgba(0,0,0,.60);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);color:#fff;box-shadow:0 6px 24px #0002;max-height:calc(100vh - 32px);max-height:calc(100dvh - 32px);overflow:auto;font:400 13.5px/1.42 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
      p{margin:0 0 9px;font-weight:350}
      button{font:400 12.5px/1.2 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;cursor:pointer;border:0;border-radius:5px}
      .actions{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:6px}
      .actions button{min-height:30px;padding:5px 7px}
      .decline{background:rgba(255,255,255,.09);color:#fff}.allow{background:#f5f5f5;color:#111}
      .actions button:hover{filter:brightness(.91)}
      .link{color:#fff;background:none;text-decoration:underline;text-underline-offset:2px;min-height:0;padding:0;white-space:nowrap;font-size:12px;font-weight:400}
      .link:hover{color:#ddd}
      button:focus-visible,a:focus-visible,input:focus-visible{outline:2px solid #fff;outline-offset:3px}
      .details,.status{margin:0 0 9px;color:#dedede;font-size:12.5px}
      .details label{display:flex;align-items:flex-start;gap:7px;margin:9px 0}
      input{accent-color:white;margin:3px 0 0}
      .details a{color:white;text-underline-offset:2px}
      @media(max-width:600px){.panel{left:12px;right:12px;bottom:max(12px,env(safe-area-inset-bottom));width:auto;margin:0 auto;max-width:380px;padding:11px 12px}.actions button{min-height:34px}}
      @media(forced-colors:active){.panel,.actions button{border:1px solid CanvasText}}
    `;
    root.append(style);
    const panel = document.createElement('section');
    panel.className = 'panel'; panel.setAttribute('role','region');
    const notice = document.createElement('p'), more = document.createElement('button');
    more.className = 'link'; more.type = 'button'; more.setAttribute('aria-expanded','false');
    const details = document.createElement('div');
    details.className = 'details'; details.hidden = true; details.id = 'mf-details';
    more.setAttribute('aria-controls',details.id);
    const description = document.createElement('div'), label = document.createElement('label');
    const checkbox = document.createElement('input'), replayText = document.createElement('span');
    const provider = document.createElement('a');
    checkbox.type = 'checkbox'; label.append(checkbox,replayText);
    provider.href = 'https://yandex.ru/support/metrica/ru/general/gdpr';
    provider.target = '_blank'; provider.rel = 'noopener noreferrer';
    details.append(description,label,provider);
    const status = document.createElement('p'); status.className = 'status';
    status.hidden = true; status.setAttribute('role','status');
    const actions = document.createElement('div'); actions.className = 'actions';
    const decline = document.createElement('button'), allow = document.createElement('button');
    decline.className = 'decline'; allow.className = 'allow';
    decline.type = allow.type = 'button'; actions.append(decline,allow);
    panel.append(notice,details,status,actions); root.append(panel);
    // Reopen via the existing footer when available. Full-screen tools instead
    // use a quiet centered bottom label, not a second floating card.
    const footer = document.querySelector('footer:not([hidden])');
    const settingsHost = document.createElement('div'); settingsHost.id = 'mf-analytics-settings';
    (footer || document.body).appendChild(settingsHost);
    const settingsRoot = settingsHost.attachShadow({mode:'open'});
    const settingsStyle = document.createElement('style');
    settingsStyle.textContent = `
      :host{all:initial;display:block;flex-basis:100%;grid-column:1/-1;text-align:center;color:inherit}:host([hidden]){display:none!important}
      [hidden]{display:none!important}
      button{border:0;background:none;color:inherit;font:400 11px/1.4 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;padding:4px 8px;cursor:pointer;opacity:.72;text-decoration:underline;text-underline-offset:2px}
      button:focus-visible{outline:2px solid currentColor;outline-offset:2px}
      button:hover,button:focus-visible{opacity:1}
      ${footer?'':'.reopen{position:fixed;z-index:2147482999;left:50%;transform:translateX(-50%);bottom:max(1px,env(safe-area-inset-bottom));padding:2px 6px;font-size:10px;line-height:1.2;color:#fff;background:#0009;border-radius:4px;white-space:nowrap}'}
    `;
    const reopen = document.createElement('button'); reopen.className = 'reopen'; reopen.type = 'button';
    settingsRoot.append(settingsStyle,reopen);
    let choice = readConsent(), error = false, reopened = false;
    function lang() { return /^en(?:-|$)/i.test(document.documentElement.lang) ? 'en' : 'ru'; }
    function translate() {
      const t = translations[lang()];
      panel.setAttribute('aria-label',t.label);
      notice.replaceChildren(document.createTextNode(t.notice+' '),more);
      more.textContent = details.hidden ? t.more : t.less;
      description.textContent = t.details; replayText.textContent = t.replay;
      provider.textContent = t.provider; decline.textContent = t.decline; allow.textContent = t.allow;
      reopen.textContent = t.settings; status.hidden = !error && !privacySignal();
      status.textContent = error ? t.failed : privacySignal() ? t.blocked : '';
    }
    function close() { panel.hidden = true; settingsHost.hidden = false; }
    function open() {
      panel.hidden = false; settingsHost.hidden = true;
      choice = readConsent(); checkbox.checked = choice === 'visits-and-replay';
      details.hidden = true; more.setAttribute('aria-expanded','false'); error = false;
      translate();
    }
    function choose(value) {
      if (!setConsent(value)) { error = true; translate(); return; }
      choice = value; close();
      if (reopened) reopen.focus({preventScroll:true});
      reopened = false;
    }
    more.addEventListener('click',() => {
      details.hidden = !details.hidden;
      more.setAttribute('aria-expanded',String(!details.hidden)); translate();
    });
    decline.addEventListener('click',() => choose('decline'));
    allow.addEventListener('click',() => choose(checkbox.checked ? 'visits-and-replay' : 'visits'));
    reopen.addEventListener('click',() => { reopened = true; open(); more.focus({preventScroll:true}); });
    window.addEventListener('storage',e => {
      if (e.key !== KEY && e.key !== null) return;
      choice = readConsent();
      if (choice || privacySignal()) close(); else open();
    });
    if (choice || privacySignal()) close(); else open();
    translate();
    if (typeof MutationObserver === 'function') new MutationObserver(translate).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
  }
})();

