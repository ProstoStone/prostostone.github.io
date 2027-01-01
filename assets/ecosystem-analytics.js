/* Shared analytics for prostostone.github.io. Collection stays off until the consent UI is approved and published. */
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
  let started = false, tag;
  // The key stores only the visitor's choice and its expiry, never a visitor identifier.
  function readConsent() {
    try {
      const record = JSON.parse(localStorage.getItem(KEY) || 'null');
      if (record && CHOICES.has(record.choice) && Number.isFinite(record.at) && record.at <= Date.now() && Date.now() - record.at < MAX_AGE) return record.choice;
    } catch (_) {}
    return null;
  }
  function remember(choice) {
    try { localStorage.setItem(KEY, JSON.stringify({choice, at: Date.now()})); } catch (_) {}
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
    started = false;
    if (tag) { tag.remove(); tag = undefined; }
  }
  function start() {
    const choice = readConsent();
    if (!COLLECTION_ENABLED || started || choice !== 'visits' && choice !== 'visits-and-replay' ||
        navigator.globalPrivacyControl === true || navigator.doNotTrack === '1' || unsafePage()) return false;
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
    started = true;
    document.head.appendChild(tag);
    return true;
  }
  function setConsent(choice) {
    if (!CHOICES.has(choice)) return false;
    const wasStarted = started;
    remember(choice);
    stop();
    // Reload after an active opt-out / preference change to unload all vendor code.
    // The stored choice is respected on the next page, including across projects.
    if (wasStarted) { location.reload(); return true; }
    start();
    return true;
  }
  function event(name) {
    if (!started || window[STOP] || unsafePage() || !EVENTS.has(name)) return false;
    window.ym(ID, 'reachGoal', name);
    return true;
  }
  window[STOP] = true;
  window.ecosystemAnalytics = Object.freeze({readConsent, setConsent, event, get collectionEnabled(){return COLLECTION_ENABLED;}});
  window.addEventListener('storage', e => {
    if (e.key !== KEY && e.key !== null) return;
    if (started) { stop(); location.reload(); } else start();
  });
  document.addEventListener('mf-search-privacy-ready', start);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, {once:true});
  else start();
})();
