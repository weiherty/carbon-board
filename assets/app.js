/* Carbon League · 策略成绩看板 — 前端逻辑 */
(function () {
  'use strict';

  var GAMES = ['carbon', 'mr', 'tanks'];

  var GAME_META = {
    carbon: {
      tab: '捕碳', full: '捕碳竞技场', short: 'Carbon',
      scoreLabel: '评分', rankName: '综合 / 轻量 / 极速榜',
      webPath: '/carbon/', apiBase: '/api'
    },
    mr: {
      tab: 'microRTS', full: 'microRTS', short: 'microRTS',
      scoreLabel: '保守分', rankName: '加权总榜',
      webPath: '/microrts/', apiBase: '/api/microrts'
    },
    tanks: {
      tab: '坦克混战', full: '坦克混战', short: 'Tanks',
      scoreLabel: '天梯分', rankName: '综合榜',
      webPath: '/tanks/', apiBase: '/api/tanks'
    }
  };

  /* 官网新版游戏页横幅文案 */
  var GAME_HERO = {
    carbon: { title: '捕碳竞技场', desc: '采集碳源，种植碳树 · 策略评分与排名' },
    mr: { title: 'microRTS', desc: '即时战略 · 采矿建造，调兵作战' },
    tanks: { title: '坦克混战', desc: '预判弹道，突围求生' }
  };

  /* 捕碳展示分换算：与官网 window.CarbonScale 完全同口径（2026-12-01 基准，仅影响展示，不改排名/排序/对局/标准差） */
  var CARBON_SCALE_BASE = 1796054400;
  var CARBON_SCALE_CAP = 1.8;
  var CARBON_SCALE_KEY = 'cl_carbon_display_points_v1';
  // 官网 config.js 同款兜底点（接口不可用时使用），实际优先用 /api/ui/carbon-display.json 返回的校准点
  var CARBON_SCALE_FALLBACK = [[518.3762485516384,42.01415321160971],[1107.1749407013313,76.89854496116823],[1365.8808595324617,160.84211525156798],[1666.7961107395577,305.49108234646064],[1942.651924551814,391.1404986481027],[2152.5403176373443,551.5414091513494]];
  var carbonScalePoints = CARBON_SCALE_FALLBACK.slice();
  var carbonScalePending = null;
  var carbonScaleLastFetch = 0;

  function carbonScalePointsValid(pts) {
    if (!pts || pts.length !== 6) return false;
    for (var i = 0; i < pts.length; i++) {
      var pair = pts[i];
      if (!pair || pair.length !== 2) return false;
      if (!isFinite(pair[0]) || !isFinite(pair[1])) return false;
      if (Math.abs(pair[0]) >= 1e6 || Math.abs(pair[1]) >= 1e6) return false;
      if (i > 0) {
        var width = pair[0] - pts[i - 1][0];
        var slope = 1 + (pair[1] - pts[i - 1][1]) / width;
        if (!(width > 0 && slope >= 0.8 - 1e-9 && slope <= 1.8 + 1e-9)) return false;
      }
    }
    return true;
  }

  function carbonScalePayloadValid(data) {
    return !!(data && data.base === CARBON_SCALE_BASE && data.cap === CARBON_SCALE_CAP && carbonScalePointsValid(data.points));
  }

  try {
    var savedScale = JSON.parse(localStorage.getItem(CARBON_SCALE_KEY) || 'null');
    if (carbonScalePointsValid(savedScale)) carbonScalePoints = savedScale;
  } catch (e) { /* ignore */ }

  function carbonScaleValue(raw) {
    if (raw === null || raw === undefined || !isFinite(raw)) return raw;
    raw = Number(raw);
    var pts = carbonScalePoints;
    var x = pts[0][0], d = pts[0][1];
    if (raw <= x) return raw + d;
    for (var i = 1; i < pts.length; i++) {
      var nx = pts[i][0], nd = pts[i][1];
      if (raw <= nx) return raw + (d + (nd - d) * ((raw - x) / (nx - x)));
      x = nx; d = nd;
    }
    return raw + d;
  }

  function applyCarbonScale(list) {
    if (!list) return;
    for (var i = 0; i < list.length; i++) {
      var s = list[i];
      if (!s || s.game !== 'carbon') continue;
      // ratingRaw 保存原始 rating；兼容旧缓存（旧版 score 直接存原始分）
      if (s.ratingRaw === undefined) s.ratingRaw = s.score;
      s.score = carbonScaleValue(s.ratingRaw);
    }
  }

  function refreshCarbonScale(force) {
    if (carbonScalePending) return carbonScalePending;
    var now = Date.now();
    if (!force && now - carbonScaleLastFetch < 15000) return Promise.resolve();
    carbonScaleLastFetch = now;
    carbonScalePending = api('GET', '/api/ui/carbon-display.json').then(function (data) {
      if (!carbonScalePayloadValid(data)) return;
      carbonScalePoints = [];
      for (var i = 0; i < data.points.length; i++) carbonScalePoints.push([Number(data.points[i][0]), Number(data.points[i][1])]);
      try { localStorage.setItem(CARBON_SCALE_KEY, JSON.stringify(carbonScalePoints)); } catch (e) { /* ignore */ }
      if (state.data && state.data.carbon) {
        applyCarbonScale(state.data.carbon);
        if (state.mode) {
          renderAll();
          if (state.updatedAt) saveCache(state.mode, state.author, { carbon: state.data.carbon, mr: state.data.mr, tanks: state.data.tanks }, state.updatedAt);
        }
      }
    }).catch(function () { /* 保留兜底/上次校准点 */ }).then(function () { carbonScalePending = null; });
    return carbonScalePending;
  }

  /* microRTS 有 4 个独立榜单：加权总榜 + 8×8 / 16×16 / 32×32 分榜，每个榜的 rank 是榜内全站名次 */
  var MR_BOARDS = [
    { key: 'overall', label: '加权总榜', short: '总榜' },
    { key: '8', label: '8×8 榜', short: '8×8' },
    { key: '16', label: '16×16 榜', short: '16×16' },
    { key: '32', label: '32×32 榜', short: '32×32' }
  ];

  /* 坦克混战同样有 4 个独立榜单：综合榜 + 2 / 4 / 6 人榜；mine=1 自带的 rank 只是账号内序号，必须用公开榜按 id 匹配真实名次 */
  var TANK_BOARDS = [
    { key: 'overall', label: '综合榜', short: '综合' },
    { key: '2', label: '2 人榜', short: '2 人' },
    { key: '4', label: '4 人榜', short: '4 人' },
    { key: '6', label: '6 人榜', short: '6 人' }
  ];

  /* 捕碳竞技场 3 个榜单：综合榜（公开榜 strategies 前 200）+ 轻量榜（board=light 分榜前 200）+ 极速榜（官网 /api/speed-board 独立榜） */
  var CARBON_BOARDS = [
    { key: 'all', label: '综合榜', short: '综合' },
    { key: 'light', label: '轻量榜', short: '轻量' },
    { key: 'speed', label: '极速榜', short: '极速' }
  ];
  var CARBON_SPEED_PATH = '/api/speed-board';
  var CARBON_TIMING_PATH = '/api/ui/decision-times/carbon.json';
  var FORTNIGHT_INDEX_PATH = '/api/ui/fortnight/index.json';
  var FORTNIGHT_TRACKS = { heavy: '大模型榜', light: '轻量榜' };

  var ICONS = {
    carbon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3z"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5"/></svg>',
    mr: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="M4 20V9h3V6h2v3h2V6h2v3h2V6h2v3h3v11H4z"/><path d="M10 20v-4h4v4"/></svg>',
    tanks: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M4 15h16l1 3H3l1-3z"/><path d="M6.5 15V9.5h8.5V15"/><path d="M11 9.5V6.5h4l2.5 1.5"/><path d="M7.5 18v1.5M16.5 18v1.5"/></svg>',
    search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2"/></svg>',
    chev: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><path d="M9 5l7 7-7 7"/></svg>',
    close: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>',
    user: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8.2" r="3.6"/><path d="M4.8 20c.7-3.4 3.5-5.4 7.2-5.4s6.5 2 7.2 5.4"/></svg>',
    globe: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="8.2"/><path d="M3.8 12h16.4M12 3.8c2.4 2.2 3.6 5 3.6 8.2s-1.2 6-3.6 8.2c-2.4-2.2-3.6-5-3.6-8.2s1.2-6 3.6-8.2z"/></svg>',
    empty: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4.5 8.5l7.5-4.2 7.5 4.2v7l-7.5 4.2-7.5-4.2z"/><path d="M12 12.5l7.5-4M12 12.5v7M12 12.5L4.5 8.5"/></svg>',
    wifi: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5a12 12 0 0 1 16 0"/><path d="M7 13a8 8 0 0 1 10 0"/><path d="M10 16.3a3.6 3.6 0 0 1 4 0"/><circle cx="12" cy="19.3" r="0.9" fill="currentColor" stroke="none"/><path d="M4 4l16 16"/></svg>',
    sort: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 5v14M7 19l-3-3M7 19l3-3M17 19V5M17 5l-3 3M17 5l3 3"/></svg>',
    quota: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M13 2.5L4.8 13H11l-1 8.5L19.2 11H13l0-8.5z"/></svg>',
    upload: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="M12 16V4"/><path d="M7.5 8.5L12 4l4.5 4.5"/><path d="M4.5 15.5v2.2c0 1.1.9 2 2 2h11c1.1 0 2-.9 2-2v-2.2"/></svg>',
    file: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M7 3.5h6.5L18 8v12.5H7z"/><path d="M13.5 3.5V8H18"/><path d="M9.5 12.5h5M9.5 16h4"/></svg>',
    download: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.8v11.2"/><path d="M7.5 10.6L12 15.1l4.5-4.5"/><path d="M4.5 19.2h15"/></svg>',
    replay: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.4"/><path d="M10 8.4l5.3 3.6-5.3 3.6z" fill="currentColor" stroke="none"/></svg>',
    chart: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.2h16"/><path d="M5.2 15.4l4.3-5 3.4 2.9 5.7-6.3"/></svg>',
    arrowLeft: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.5 5.5L8 12l6.5 6.5"/></svg>'
  };

  /* ---------------- settings / i18n / theme ---------------- */
  var APP_VERSION = 'dev';
  try {
    if (window.Native && typeof window.Native.appVersion === 'function') {
      var nativeAppVersion = String(window.Native.appVersion() || '').replace(/^v/i, '');
      if (nativeAppVersion) APP_VERSION = nativeAppVersion;
    }
  } catch (e) { /* 浏览器预览时没有 Native，保持 dev */ }
  var SETTINGS_KEY = 'cl_settings_v1';

  function readSettings() {
    var out = { lang: 'system', theme: 'system' };
    try {
      var raw = JSON.parse(localStorage.getItem(SETTINGS_KEY) || '{}') || {};
      if (raw.lang === 'system' || raw.lang === 'zh' || raw.lang === 'zh-Hant' || raw.lang === 'en') out.lang = raw.lang;
      if (raw.theme === 'system' || raw.theme === 'light' || raw.theme === 'dark') out.theme = raw.theme;
    } catch (e) { /* ignore */ }
    return out;
  }
  function saveSettings() {
    try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(state.settings)); } catch (e) { /* ignore */ }
  }
  function langFromTag(tag) {
    var t = String(tag || '').toLowerCase();
    if (t.indexOf('zh') !== 0) return 'en';
    return /^zh-(hant|tw|hk|mo)/.test(t) || t.indexOf('hant') >= 0 ? 'zh-Hant' : 'zh';
  }
  function systemLang() {
    var nav = navigator.language || (navigator.languages && navigator.languages[0]) || 'zh-CN';
    var lang = langFromTag(nav);
    if (lang === 'zh' && navigator.languages && navigator.languages.length) {
      for (var i = 0; i < navigator.languages.length; i++) {
        if (langFromTag(navigator.languages[i]) === 'zh-Hant') return 'zh-Hant';
      }
    }
    return lang;
  }
  function resolvedLang() {
    return state.settings.lang === 'system' ? systemLang() : state.settings.lang;
  }
  function systemDark() {
    try { return !!(window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches); }
    catch (e) { return true; }
  }
  function resolvedTheme() {
    if (state.settings.theme === 'light') return 'light';
    if (state.settings.theme === 'dark') return 'dark';
    return systemDark() ? 'dark' : 'light';
  }
  function applyTheme() {
    var theme = resolvedTheme();
    document.documentElement.setAttribute('data-theme', theme);
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', theme === 'dark' ? '#0d0f13' : '#f4f6f9');
    if (window.Native && typeof window.Native.setThemeMode === 'function') {
      try { window.Native.setThemeMode(state.settings.theme); } catch (e) { /* ignore */ }
    }
  }
  function needsLocalize() {
    var lang = resolvedLang();
    return lang === 'en' || lang === 'zh-Hant';
  }
  function applyLanguageAttributes() {
    var lang = resolvedLang();
    currentResolvedLang = lang;
    document.documentElement.setAttribute('lang', lang === 'en' ? 'en' : (lang === 'zh-Hant' ? 'zh-Hant' : 'zh-CN'));
    document.documentElement.setAttribute('data-lang', lang);
    document.title = lang === 'en' ? 'CarbonBoard · Carbon League' : 'CarbonBoard · Carbon League';
  }
  function trText(raw) {
    var lang = resolvedLang();
    if (lang === 'zh') return raw;
    if (window.CarbonI18N && typeof window.CarbonI18N.translate === 'function') return window.CarbonI18N.translate(raw, lang);
    if (lang === 'zh-Hant' && window.CarbonS2T && typeof window.CarbonS2T.convert === 'function') return window.CarbonS2T.convert(raw);
    return raw;
  }

  var i18nObserver = null;
  var localizingDom = false;
  var currentResolvedLang = 'zh';
  var openDetailRef = null;
  var matchState = null;
  var matchSeq = 0;
  var analysisSeq = 0;
  var i18nTextRecords = typeof WeakMap !== 'undefined' ? new WeakMap() : null;
  var i18nAttrRecords = typeof WeakMap !== 'undefined' ? new WeakMap() : null;

  function localizeTextNode(node) {
    var cur = node.nodeValue;
    if (!i18nTextRecords) {
      var direct = trText(cur);
      if (direct !== cur) node.nodeValue = direct;
      return;
    }
    var rec = i18nTextRecords.get(node);
    if (!rec) {
      rec = { raw: cur, out: cur };
      i18nTextRecords.set(node, rec);
    } else if (cur !== rec.out) {
      // 节点被页面重绘改写：以最新内容作为原文
      rec.raw = cur;
      rec.out = cur;
    }
    var next = trText(rec.raw);
    if (next !== cur) node.nodeValue = next;
    rec.out = next;
  }
  function translateAttributes(el) {
    if (!el || el.nodeType !== 1) return;
    var attrs = ['placeholder', 'aria-label', 'title'];
    var map = i18nAttrRecords ? i18nAttrRecords.get(el) : null;
    for (var i = 0; i < attrs.length; i++) {
      var val = el.getAttribute(attrs[i]);
      if (!val) continue;
      if (!i18nAttrRecords) {
        var directNext = trText(val);
        if (directNext !== val) el.setAttribute(attrs[i], directNext);
        continue;
      }
      if (!map) { map = {}; i18nAttrRecords.set(el, map); }
      var rec = map[attrs[i]];
      if (!rec) {
        rec = { raw: val, out: val };
        map[attrs[i]] = rec;
      } else if (val !== rec.out) {
        rec.raw = val;
        rec.out = val;
      }
      var next = trText(rec.raw);
      if (next !== val) el.setAttribute(attrs[i], next);
      rec.out = next;
    }
  }
  function walkLocalize(el) {
    if (!el || el.nodeType !== 1 || el.hasAttribute('data-no-i18n')) return;
    var tag = el.tagName;
    if (tag === 'SCRIPT' || tag === 'STYLE') return;
    translateAttributes(el);
    var child = el.firstChild;
    while (child) {
      if (child.nodeType === 3) {
        localizeTextNode(child);
      } else if (child.nodeType === 1) {
        walkLocalize(child);
      }
      child = child.nextSibling;
    }
  }
  function localizeNode(root) {
    if (!root) return;
    localizingDom = true;
    try {
      if (root.nodeType === 3) {
        localizeTextNode(root);
      } else if (root.nodeType === 1) {
        walkLocalize(root);
      }
    } finally {
      localizingDom = false;
      if (i18nObserver) i18nObserver.takeRecords();
    }
  }
  function localizeAll() {
    localizeNode($('app'));
    localizeNode($('toTop'));
    localizeNode($('sheetContent'));
    localizeNode($('actionDialog'));
    localizeNode($('toast'));
  }
  function installI18nObserver() {
    if (i18nObserver || typeof MutationObserver === 'undefined') return;
    i18nObserver = new MutationObserver(function (muts) {
      if (localizingDom || !needsLocalize()) return;
      localizingDom = true;
      try {
        for (var i = 0; i < muts.length; i++) {
          var m = muts[i];
          if (m.type === 'characterData' && m.target && m.target.nodeType === 3) {
            var val = m.target.nodeValue;
            var next = trText(val);
            if (next !== val) m.target.nodeValue = next;
          } else if (m.type === 'attributes' && m.target && m.target.nodeType === 1) {
            translateAttributes(m.target);
          } else if (m.target) {
            localizeNode(m.target);
          }
        }
      } finally {
        localizingDom = false;
        if (i18nObserver) i18nObserver.takeRecords();
      }
    });
    i18nObserver.observe(document.body, {
      childList: true, subtree: true, characterData: true,
      attributes: true, attributeFilter: ['placeholder', 'aria-label', 'title']
    });
  }
  function refreshOpenSheet() {
    var sh = $('sheet');
    if (!sh || sh.hidden) return;
    var kind = sh.getAttribute('data-sheet-kind');
    var top = sh.scrollTop;
    if (kind === 'settings') openSettingsSheet();
    else if (kind === 'account') openAccountSheet();
    else if (kind === 'detail' && openDetailRef) openDetail(openDetailRef.game, openDetailRef.id);
    else if (kind === 'career' && careerState) paintCareerSheet();
    else if (kind === 'fortnight' && fortnightState) paintFortnightSheet(false);
    else if (kind === 'submit' && submitState) paintSubmitDynamic();
    else if (kind === 'update') paintUpdateUI();
    var nsh = $('sheet');
    if (nsh && kind) nsh.scrollTop = top;
  }
  function applyLanguageChange() {
    applyLanguageAttributes();
    renderAll();
    refreshOpenSheet();
    localizeAll();
  }
  function bindSystemListeners() {
    try {
      var mq = window.matchMedia('(prefers-color-scheme: dark)');
      var onScheme = function () {
        if (state.settings.theme === 'system') applyTheme();
      };
      if (mq.addEventListener) mq.addEventListener('change', onScheme);
      else if (mq.addListener) mq.addListener(onScheme);
    } catch (e) { /* ignore */ }
    window.addEventListener('languagechange', function () {
      if (state.settings.lang === 'system' && resolvedLang() !== currentResolvedLang) applyLanguageChange();
    });
    document.addEventListener('visibilitychange', function () {
      if (!document.hidden && avatarIndexAt && Date.now() - avatarIndexAt > 60000) loadAvatarIndex();
    });
  }
  window.__nativeSystemChange = function () {
    applyTheme();
    if (resolvedLang() !== currentResolvedLang) applyLanguageChange();
  };

  /* ---------------- state ---------------- */
  var state = {
    settings: readSettings(),
    session: null,
    user: null,
    mode: null,            // 'mine' | 'public' | null
    author: '',
    tab: 'carbon',
    sort: 'rank',          // 'rank' | 'score'
    query: '',             // 当前游戏的列表搜索词
    data: { carbon: null, mr: null, tanks: null },
    errors: { carbon: null, mr: null, tanks: null },
    loading: false,
    loadingGames: { carbon: false, mr: false, tanks: false },
    updatedAt: 0,
    fromCache: false,
    bootError: '',
    sessionExpired: false
  };
  var loadSeq = 0;
  var mrSeasonCache = null;
  var toastTimer = null;
  var decisionTimeCache = {};
  var decisionTimePending = {};
  var fortnightIndexCache = null;
  var fortnightDocsCache = {};
  var fortnightState = null;
  var fortnightSeq = 0;
  var toTopRaf = 0;

  /* ---------------- utils ---------------- */
  function $(id) { return document.getElementById(id); }
  function hasOwn(obj, key) { return Object.prototype.hasOwnProperty.call(obj, key); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c];
    });
  }
  function num(v) {
    var n = Number(v);
    return isFinite(n) ? n : 0;
  }
  function numOrNull(v) {
    if (v === null || v === undefined || v === '') return null;
    var n = Number(v);
    return isFinite(n) ? n : null;
  }
  function fmtFixed(v, d) {
    if (v === null || v === undefined || !isFinite(v)) return '—';
    var neg = v < 0;
    var s = Math.abs(Number(v)).toFixed(d);
    var parts = s.split('.');
    parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    var out = parts.join('.');
    if (neg && Number(s) !== 0) out = '-' + out;
    return out;
  }
  function fmtInt(v) { return fmtFixed(v === null || v === undefined ? 0 : v, 0); }
  function fmtSigned(v, d) {
    if (v === null || v === undefined || !isFinite(v)) return '—';
    return (v > 0 ? '+' : '') + fmtFixed(v, d);
  }
  /* 官网 toFixed(1) 同款：不加千分位，用于捕碳展示分/原始分/平均分差 */
  function fmtPlainFixed(v, d) {
    if (v === null || v === undefined || !isFinite(v)) return '—';
    var neg = v < 0;
    var out = Math.abs(Number(v)).toFixed(d);
    if (neg && Number(out) !== 0) out = '-' + out;
    return out;
  }
  function fmtPlainSigned(v, d) {
    if (v === null || v === undefined || !isFinite(v)) return '—';
    return (v > 0 ? '+' : '') + fmtPlainFixed(v, d);
  }
  function fmtPct(x) {
    if (x === null || x === undefined || !isFinite(x)) return '—';
    return (x * 100).toFixed(1) + '%';
  }
  function pad2(n) { return n < 10 ? '0' + n : '' + n; }
  function fmtTimeShort(ts) {
    if (!ts) return '—';
    var d = new Date(ts * 1000);
    return pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()) + ' ' + pad2(d.getHours()) + ':' + pad2(d.getMinutes());
  }
  function fmtTimeFull(ts) {
    if (!ts) return '—';
    var d = new Date(ts * 1000);
    return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()) + ' ' + pad2(d.getHours()) + ':' + pad2(d.getMinutes());
  }
  function clockNow(ms) {
    var d = new Date(ms || Date.now());
    return pad2(d.getHours()) + ':' + pad2(d.getMinutes());
  }
  function firstChar(name) {
    var s = String(name == null ? '' : name).trim();
    if (!s) return '·';
    var code = s.charCodeAt(0);
    return s.charAt(0).toUpperCase();
  }
  function statusText(status) {
    if (!status || status === 'active') return '在线';
    if (status === 'deleted') return '已删除';
    if (status === 'offline' || status === 'inactive' || status === 'disabled' || status === 'suspended') return '已下线';
    return String(status);
  }
  function toast(msg, isErr, rawName) {
    var el = $('toast');
    if (rawName && String(msg).indexOf(rawName) >= 0 && needsLocalize()) {
      var token = '\uE000';
      var tpl = String(msg).split(rawName).join(token);
      el.innerHTML = esc(trText(tpl)).split(esc(token)).join('<span data-no-i18n>' + esc(rawName) + '</span>');
    } else {
      el.textContent = trText(msg);
    }
    el.className = 'toast show' + (isErr ? ' err' : '') + (String(msg).length > 24 ? ' long' : '');
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.className = 'toast'; }, 2400);
  }
  function trHtmlWithNoI18n(text, rawName) {
    if (!rawName || String(text).indexOf(rawName) < 0) return esc(trText(text));
    var token = '\uE000';
    var tpl = String(text).split(rawName).join(token);
    return esc(trText(tpl)).split(esc(token)).join('<span data-no-i18n>' + esc(rawName) + '</span>');
  }

  /* ---------------- native bridge ---------------- */
  var nativeSeq = 0;
  var nativePending = {};

  function hasNative() {
    return typeof window.Native !== 'undefined' && window.Native && typeof window.Native.request === 'function';
  }

  function nativeRequest(method, path, body, csrf) {
    return new Promise(function (resolve, reject) {
      if (!hasNative()) {
        reject(new Error('请在「碳榜」App 内使用网络功能'));
        return;
      }
      var id = 'r' + (++nativeSeq);
      nativePending[id] = { resolve: resolve, reject: reject };
      try {
        window.Native.request(id, method, path, body == null ? '' : body, csrf == null ? '' : csrf);
      } catch (e) {
        delete nativePending[id];
        reject(e);
      }
    });
  }

  window.__nativeDone = function (id) {
    var p = nativePending[id];
    if (!p) return;
    delete nativePending[id];
    try {
      var raw = window.Native.takeResult(id);
      p.resolve(JSON.parse(raw));
    } catch (e) {
      p.reject(new Error('返回数据解析失败'));
    }
  };

  /* ---------------- 策略源码下载桥 ---------------- */
  var strategyDownloadSeq = 0;
  var strategyDownloadWaiters = {};

  window.__nativeStrategyDownloadDone = function (id) {
    var p = strategyDownloadWaiters[id];
    if (!p) return;
    delete strategyDownloadWaiters[id];
    try {
      var raw = (window.Native && typeof window.Native.takeStrategyDownloadResult === 'function')
        ? window.Native.takeStrategyDownloadResult(id)
        : '';
      p.resolve(JSON.parse(raw));
    } catch (e) {
      p.reject(new Error('下载结果解析失败'));
    }
  };

  function nativeStrategyDownload(game, strategyId, name) {
    return new Promise(function (resolve, reject) {
      if (!window.Native || typeof window.Native.downloadStrategySource !== 'function' ||
          typeof window.Native.takeStrategyDownloadResult !== 'function') {
        var err = new Error('请在「碳榜」App 内下载策略源码');
        err.code = 'no_native';
        reject(err);
        return;
      }
      var id = 'd' + (++strategyDownloadSeq);
      strategyDownloadWaiters[id] = { resolve: resolve, reject: reject };
      try {
        window.Native.downloadStrategySource(id, game, strategyId, name == null ? '' : String(name));
      } catch (e) {
        delete strategyDownloadWaiters[id];
        reject(e);
      }
    });
  }

  function api(method, path, bodyObj, csrf) {
    var body = bodyObj === null || bodyObj === undefined ? '' : JSON.stringify(bodyObj);
    return nativeRequest(method, path, body, csrf || '').then(function (res) {
      var data = null;
      if (res && res.body) {
        try { data = JSON.parse(res.body); } catch (e) { data = null; }
      }
      var status = res ? res.status : 0;
      if (status >= 200 && status < 300) return data;
      var msg = (data && data.error) ? data.error : (status === 0 ? '网络连接失败，请检查网络后重试' : '请求失败（HTTP ' + status + '）');
      var err = new Error(msg);
      err.status = status;
      throw err;
    });
  }

  /* ---------------- avatars ---------------- */
  var avatarIndex = {};
  var avatarIndexAt = 0;
  var avatarIndexPending = null;
  var avatarImageCache = {};
  var avatarImagePending = {};
  var avatarImageSeq = 0;
  var avatarImageWaiters = {};

  function nativeImageRequest(path) {
    return new Promise(function (resolve, reject) {
      if (!window.Native || typeof window.Native.image !== 'function') {
        reject(new Error('no image bridge'));
        return;
      }
      var id = 'i' + (++avatarImageSeq);
      avatarImageWaiters[id] = { resolve: resolve, reject: reject };
      try {
        window.Native.image(id, path);
      } catch (e) {
        delete avatarImageWaiters[id];
        reject(e);
      }
    });
  }
  window.__nativeImageDone = function (id) {
    var p = avatarImageWaiters[id];
    if (!p) return;
    delete avatarImageWaiters[id];
    try {
      var data = window.Native.takeImageResult(id);
      p.resolve(data || '');
    } catch (e) {
      p.reject(e);
    }
  };
  function avatarHash(name) {
    if (!name) return '';
    var key = String(name);
    if (hasOwn(avatarIndex, key)) return avatarIndex[key];
    var trimmed = key.trim();
    if (trimmed !== key && hasOwn(avatarIndex, trimmed)) return avatarIndex[trimmed];
    return '';
  }
  function avatarSrcFor(name) {
    var hash = avatarHash(name);
    if (!hash) return '';
    if (hasOwn(avatarImageCache, hash)) return avatarImageCache[hash];
    if (!avatarImagePending[hash]) {
      avatarImagePending[hash] = nativeImageRequest('/avatars/' + hash + '.png').then(function (dataUrl) {
        delete avatarImagePending[hash];
        if (dataUrl && /^data:image\/[a-z0-9.+-]+;base64,/i.test(dataUrl)) {
          avatarImageCache[hash] = dataUrl;
          return dataUrl;
        }
        avatarImageCache[hash] = '';
        return '';
      }).catch(function () {
        delete avatarImagePending[hash];
        avatarImageCache[hash] = '';
        return '';
      }).then(function (src) {
        paintAvatars();
        return src;
      });
    }
    return '';
  }
  function avatarInnerHtml(name, fallback) {
    var src = name ? avatarSrcFor(name) : '';
    if (src) return '<img class="avatar-photo" src="' + src + '" alt="">';
    return '<span class="avatar-initial">' + esc(fallback != null ? fallback : firstChar(name)) + '</span>';
  }
  function avatarSlotHtml(name, cls, fallback) {
    var clean = name == null ? '' : String(name).trim();
    var fb = fallback != null ? String(fallback) : firstChar(clean);
    var attrs = ' class="' + cls + '" data-no-i18n';
    if (clean) attrs += ' data-avatar-name="' + esc(clean) + '" data-avatar-fallback="' + esc(fb) + '"';
    return '<div' + attrs + '>' + avatarInnerHtml(clean, fb) + '</div>';
  }
  function setAvatarInto(el, name, fallback) {
    if (!el) return;
    var clean = name == null ? '' : String(name).trim();
    if (clean) el.setAttribute('data-avatar-name', clean);
    else el.removeAttribute('data-avatar-name');
    var fb = fallback != null ? String(fallback) : firstChar(clean);
    el.setAttribute('data-avatar-fallback', fb);
    var src = clean ? avatarSrcFor(clean) : '';
    var key = src ? ('src:' + (avatarHash(clean) || '') + ':' + src.length) : ('ini:' + fb);
    if (el.__avatarKey === key) return;
    el.__avatarKey = key;
    el.innerHTML = src ? '<img class="avatar-photo" src="' + src + '" alt="">' : '<span class="avatar-initial">' + esc(fb) + '</span>';
  }
  function paintAvatarElement(el) {
    if (!el) return;
    var name = el.getAttribute('data-avatar-name') || '';
    if (!name) return;
    setAvatarInto(el, name, el.getAttribute('data-avatar-fallback') || firstChar(name));
  }
  function paintAvatars(root) {
    var scope = root || document;
    if (!scope || !scope.querySelectorAll) return;
    var nodes = scope.querySelectorAll('[data-avatar-name]');
    for (var i = 0; i < nodes.length; i++) paintAvatarElement(nodes[i]);
  }
  function loadAvatarIndex(force) {
    if (avatarIndexPending) return avatarIndexPending;
    if (!force && avatarIndexAt && Date.now() - avatarIndexAt < 60000) return Promise.resolve(avatarIndex);
    avatarIndexPending = api('GET', '/api/avatars').then(function (data) {
      var raw = (data && data.avatars) || {};
      var clean = {};
      for (var k in raw) {
        if (hasOwn(raw, k) && /^[a-f0-9]{64}$/.test(String(raw[k] || ''))) clean[k] = raw[k];
      }
      avatarIndex = clean;
      avatarIndexAt = Date.now();
      if (force) {
        for (var h in avatarImageCache) {
          if (hasOwn(avatarImageCache, h) && !avatarImageCache[h]) delete avatarImageCache[h];
        }
      }
      avatarIndexPending = null;
      paintAvatars();
      return avatarIndex;
    }).catch(function () {
      avatarIndexPending = null;
      return avatarIndex;
    });
    return avatarIndexPending;
  }

  function refreshSession() {
    return api('GET', '/api/session').then(function (s) {
      state.session = s || {};
      state.user = (s && s.user) ? s.user : null;
      return state.session;
    });
  }
  function ensureFreshSession() {
    if (state.session && state.session.csrf) return Promise.resolve(state.session);
    return refreshSession();
  }
  function doLogin(username, password) {
    return ensureFreshSession().then(function () {
      var csrf = state.session ? state.session.csrf : '';
      return api('POST', '/api/login', { username: username, password: password }, csrf);
    }).then(function () {
      return refreshSession();
    }).then(function (session) {
      loadAvatarIndex(true);
      return session;
    });
  }
  function doLogout() {
    var csrf = state.session ? state.session.csrf : '';
    return api('POST', '/api/logout', {}, csrf).catch(function () { return null; }).then(function () {
      if (window.Native && typeof window.Native.clearSession === 'function') window.Native.clearSession();
      state.session = null;
      state.user = null;
    });
  }

  /* 今日提交额度：/api/session 返回 remaining / daily_limit / used / day / quota_scope(shared) */
  function quotaInfo() {
    if (!state.user || !state.session) return null;
    var s = state.session;
    var limit = numOrNull(s.daily_limit);
    var remaining = numOrNull(s.remaining);
    if (limit === null || remaining === null || limit <= 0) return null;
    limit = Math.floor(limit);
    remaining = Math.max(0, Math.min(limit, Math.floor(remaining)));
    var used = numOrNull(s.used);
    used = used === null ? Math.max(0, limit - remaining) : Math.max(0, Math.min(limit, Math.floor(used)));
    return {
      limit: limit,
      remaining: remaining,
      used: used,
      day: s.day || '',
      scope: s.quota_scope || 'shared'
    };
  }
  function quotaTone(q) {
    if (q.remaining <= 0) return ' empty';
    if (q.remaining <= 2) return ' low';
    return '';
  }
  function quotaPct(q) {
    return Math.max(0, Math.min(100, Math.round(q.remaining / q.limit * 100)));
  }
  function quotaLabelText(q) {
    return q.remaining <= 0 ? '今日提交额度已用完' : '今日剩余提交额度';
  }
  function quotaBarHtml(q, label) {
    return '<div class="quota-track" role="progressbar" aria-label="' + esc(label) + '" aria-valuemin="0" aria-valuemax="' + q.limit + '" aria-valuenow="' + q.remaining + '"><i style="width:' + quotaPct(q) + '%"></i></div>';
  }
  function quotaMainHtml() {
    var q = quotaInfo();
    if (!q) return '';
    var label = quotaLabelText(q);
    return '<div class="quota-main' + quotaTone(q) + '" data-quota-main="1">' +
      '<div class="quota-main-head">' +
        '<span class="quota-label">' + ICONS.quota + label + '</span>' +
        '<span class="quota-figure"><b>' + fmtInt(q.remaining) + '</b><em>/ ' + fmtInt(q.limit) + '</em></span>' +
      '</div>' +
      quotaBarHtml(q, label) +
    '</div>';
  }
  function quotaPanelHtml(submitLine) {
    var q = quotaInfo();
    if (!q) return '';
    var label = quotaLabelText(q);
    return '<div class="quota-panel' + (submitLine ? ' submit-quota-panel' : '') + quotaTone(q) + '" data-quota-panel="1">' +
      '<div class="quota-panel-head">' +
        '<span class="quota-label">' + ICONS.quota + label + '</span>' +
        '<span class="quota-figure"><b>' + fmtInt(q.remaining) + '</b><em>/ ' + fmtInt(q.limit) + '</em></span>' +
      '</div>' +
      quotaBarHtml(q, label) +
      (submitLine
        ? '<div class="submit-quota-line">' + esc(submitLine) + '</div>'
        : '<div class="quota-meta">三游戏共用 · 今日已用 ' + fmtInt(q.used) + ' 次 · 每天 0 点重置</div>') +
    '</div>';
  }

  /* ---------------- data mapping ---------------- */
  var VERDICTS = {
    top: '前排定位完成', focus: '定位完成', low: '低优先级跑榜',
    cap: '已达定位上限', withdrawn: '已退出'
  };

  function carbonPhase(s) {
    if (s.ranking_phase === 'placement') return '定位中 · ' + num(s.games) + ' 局';
    if (s.ranking_phase === 'ladder') return VERDICTS[s.ranking_verdict] || '日常跑榜';
    return '历史 Elo';
  }

  /* 自有策略管理权限 / 开源状态判定：与官网 owned.js、source-access.js 保持一致 */
  function strategyFlags(s) {
    var builtin = !!s.builtin, origin = !!s.origin, archived = !!s.archived;
    return {
      isPublic: s.is_public === true || s.is_public === 1,
      builtin: builtin,
      origin: origin,
      archived: archived,
      editable: !builtin && !origin && !archived
    };
  }

  function isShared(s) {
    return !!(s && /^[0-9a-f]{32}$/.test(String(s.id || '')) && !s.origin && (s.isPublic === true || s.isPublic === 1));
  }

  /* 官网极速榜耗时格式：>=99.95ms 统一显示 <100 ms（官网规则是 >=99.95 显示 "<100"），否则保留 1 位小数 */
  function fmtStepMs(ms) {
    var v = numOrNull(ms);
    if (v === null || !isFinite(v) || v < 0) return '—';
    if (v <= 100 && v >= 99.95) return '<100 ms';
    return v.toFixed(1) + ' ms';
  }

  function positiveRank(v) {
    var n = numOrNull(v);
    return n !== null && n > 0 ? n : null;
  }

  /*
   * 官网极速榜（league.js / /api/speed-board）：
   * 接口已按天梯分排好序并给出每步耗时 stepMs；名次就是行在接口数组中的位置（i+1）。
   * 只有接口失败/结构不对时才标记 available=false。
   */
  function buildCarbonSpeed(speedData) {
    if (!speedData || !Array.isArray(speedData.strategies)) return { available: false, byId: {}, rows: [] };
    var rows = speedData.strategies;
    var byId = {};
    for (var i = 0; i < rows.length; i++) {
      var row = rows[i];
      if (!row || row.id === null || row.id === undefined || row.id === '') continue;
      byId[String(row.id)] = { rank: i + 1, stepMs: numOrNull(row.stepMs), row: row };
    }
    return { available: true, byId: byId, rows: rows };
  }

  /* 决策耗时接口仅用于展示未上极速榜策略的平均每步耗时（官网 league.js showTimes 同口径） */
  function buildCarbonTiming(timingData) {
    var byId = {};
    var overall = timingData && timingData.overall;
    if (!overall || typeof overall !== 'object') return { byId: byId };
    for (var id in overall) {
      if (!hasOwn(overall, id)) continue;
      var entry = overall[id];
      if (!Array.isArray(entry) || entry.length < 3) continue;
      var gameMs = numOrNull(entry[0]);
      var games = numOrNull(entry[1]);
      var stepMs = numOrNull(entry[2]);
      if (gameMs === null || gameMs < 0 || !(games > 0) || stepMs === null || stepMs < 0) continue;
      byId[String(id)] = { gameMs: gameMs, games: games, stepMs: stepMs };
    }
    return { byId: byId };
  }

  /* 单个策略的极速榜与耗时：极速名次/耗时以 /api/speed-board 为准；未上榜策略只借用决策耗时展示 */
  function carbonSpeedInfo(s, speed, timing) {
    if (!speed || !speed.available) return { rank: null, stepMs: null, available: false };
    var id = s && s.id !== null && s.id !== undefined ? String(s.id) : '';
    var hit = id && hasOwn(speed.byId, id) ? speed.byId[id] : null;
    var rank = hit ? positiveRank(hit.rank) : null;
    var stepMs = null;
    if (hit && hit.stepMs !== null && hit.stepMs >= 0) stepMs = hit.stepMs;
    if (rank === null && id && timing && timing.byId && hasOwn(timing.byId, id)) stepMs = timing.byId[id].stepMs;
    return { rank: rank, stepMs: stepMs, available: true };
  }

  function carbonIsLight(s) {
    if (!s) return false;
    if (s.isLight === true) return true;
    return s.board === '轻量榜' || s.board === 'light';
  }

  /* 三榜名次映射：只用新结构 all/light/speed；旧缓存没有 all 字段时不会误把旧大模型榜名次当综合排名 */
  function carbonRanks(s) {
    var out = { all: null, light: null, speed: null };
    if (!s) return out;
    var base = s.ranks || {};
    out.all = positiveRank(base.all);
    out.light = positiveRank(base.light);
    out.speed = positiveRank(base.speed);
    if (out.speed === null) out.speed = positiveRank(s.speedRank);
    return out;
  }

  function mapCarbon(s, ctx) {
    ctx = ctx || {};
    var games = num(s.games), wins = num(s.wins), draws = num(s.draws);
    var losses = Math.max(0, games - wins - draws);
    // 综合榜名次统一取公开榜 strategies 的 rank（官方 owned.js：mine 接口的 rank 只是分榜位置）；
    // 轻量榜只对 board=light 策略展示，mine 模式用分榜位置 rank，公开模式用 board_rank。
    var isLight = s.board === 'light';
    var overallRank = hasOwn(ctx, 'overallRank') ? positiveRank(ctx.overallRank) : positiveRank(s.rank);
    var lightRank = hasOwn(ctx, 'lightRank')
      ? positiveRank(ctx.lightRank)
      : (isLight ? positiveRank(s.board_rank) : null);
    var rating = numOrNull(s.rating), sd = numOrNull(s.rating_sd);
    var avgMargin = (games > 0 && s.margin !== null && s.margin !== undefined) ? num(s.margin) / games : null;
    var phase = carbonPhase(s);
    var flags = strategyFlags(s);
    var speedRank = hasOwn(ctx, 'speedRank') ? positiveRank(ctx.speedRank) : null;
    var speedStepMs = hasOwn(ctx, 'speedStepMs') ? numOrNull(ctx.speedStepMs) : null;
    if (speedStepMs !== null && speedStepMs < 0) speedStepMs = null;
    var speedAvailable = hasOwn(ctx, 'speedAvailable') ? !!ctx.speedAvailable : null;
    var ranks = { all: overallRank, light: lightRank, speed: speedRank };
    return {
      game: 'carbon', id: s.id || '', name: s.name || '未命名策略', author: s.author || '',
      isPublic: flags.isPublic, builtin: flags.builtin, origin: flags.origin, archived: flags.archived, editable: flags.editable,
      created: numOrNull(s.created), description: s.description || '',
      rank: overallRank, board: isLight ? '轻量榜' : '', boardKey: isLight ? 'light' : 'heavy', isLight: isLight, ranks: ranks,
      speedRank: speedRank, speedStepMs: speedStepMs, speedAvailable: speedAvailable,
      score: carbonScaleValue(rating), ratingRaw: rating, sd: sd, scoreLabel: '评分', scoreWord: '',
      altScore: null, altLabel: '',
      games: games, wins: wins, draws: draws, losses: losses,
      winRate: games > 0 ? wins / games : null,
      avgMargin: avgMargin,
      status: s.status || 'active', statusLabel: statusText(s.status),
      pendingRequest: !!s.pending_request,
      phase: phase,
      subs: [],
      metrics: [
        { label: '胜率', value: games > 0 ? fmtPct(wins / games) : '—', tone: '' },
        { label: '对局', value: fmtInt(games), tone: '' },
        { label: '平均分差', value: avgMargin === null ? '—' : fmtPlainSigned(avgMargin, 1), tone: avgMargin === null ? '' : (avgMargin >= 0 ? 'pos' : 'neg') }
      ],
      webPath: '/carbon/'
    };
  }

  /* 三榜展示项：综合榜给全站名次+展示分；轻量榜仅轻量策略显示分榜名次+展示分；极速榜给官网极速名次+每步耗时 */
  function carbonBoardRankItems(s) {
    s = s || {};
    var isLight = carbonIsLight(s);
    var ranks = carbonRanks(s);
    var mainScore = s.score === null || s.score === undefined ? '—' : fmtPlainFixed(s.score, 1);
    var stepMs = numOrNull(s.speedStepMs);
    var stepTxt = stepMs !== null && stepMs >= 0 ? fmtStepMs(stepMs) : null;
    var out = [];
    var allRk = ranks.all;
    out.push({
      key: 'all', label: '综合榜', short: '综合', rank: allRk,
      text: allRk !== null ? '#' + allRk : '未上榜',
      sub: mainScore
    });
    var lightRk = ranks.light;
    out.push({
      key: 'light', label: '轻量榜', short: '轻量', rank: lightRk,
      text: isLight ? (lightRk !== null ? '#' + lightRk : '未上榜') : '—',
      sub: isLight ? mainScore : '—'
    });
    var sr = ranks.speed;
    var unavailable = s.speedAvailable === false;
    var speedText = sr !== null ? '#' + sr : (unavailable ? '—' : '未上榜');
    var speedSub;
    if (unavailable) speedSub = '计时暂不可用';
    else if (stepTxt !== null) speedSub = '每步 ' + stepTxt;
    else speedSub = '—';
    out.push({ key: 'speed', label: '极速榜', short: '极速', rank: sr, text: speedText, sub: speedSub });
    return out;
  }

  function mrPhase(s) {
    if (s.status && s.status !== 'active') return statusText(s.status);
    if (s.phase === 'placement' || s.qualified === false) {
      var done = numOrNull(s.placement_done);
      if (done === null) done = num(s.games);
      var total = numOrNull(s.placement_games);
      if (total === null) total = 18;
      return '定级中 · ' + done + '/' + total + ' 场';
    }
    return '已定级';
  }

  function mapMr(s, ranks) {
    ranks = ranks || {};
    var games = num(s.games), wins = num(s.wins), draws = num(s.draws);
    var losses = Math.max(0, games - wins - draws);
    // 主成绩固定取加权总榜口径：overall_* 字段（分榜行里的 score/rating 是该尺寸的成绩，不能当主分）
    var score = numOrNull(s.overall_score !== null && s.overall_score !== undefined ? s.overall_score : s.score);
    var rating = numOrNull(s.overall_rating !== null && s.overall_rating !== undefined ? s.overall_rating : s.rating);
    var sd = numOrNull(s.overall_sd !== null && s.overall_sd !== undefined ? s.overall_sd : s.sd);
    var phase = mrPhase(s);
    var flags = strategyFlags(s);
    var ranked = !(s.status && s.status !== 'active') && s.phase !== 'placement' && s.qualified !== false;
    // 四榜真实名次（由公开榜按策略 id 匹配得到；注意 mine=1 接口自带的 rank 只是账号内部序号，不能用）
    var rk = {
      overall: numOrNull(ranks.overall),
      '8': numOrNull(ranks['8']),
      '16': numOrNull(ranks['16']),
      '32': numOrNull(ranks['32'])
    };
    var subs = [];
    var rt = s.ratings || {};
    [['8', '8×8'], ['16', '16×16'], ['32', '32×32']].forEach(function (p) {
      var r = rt[p[0]];
      if (!r) return;
      subs.push({
        key: p[0],
        label: p[1],
        score: numOrNull(r.score !== null && r.score !== undefined ? r.score : r.rating),
        sd: numOrNull(r.sd),
        games: num(r.games), wins: num(r.wins), draws: num(r.draws),
        rank: rk[p[0]]
      });
    });
    return {
      game: 'mr', id: s.id || s.strategy_id || '', name: s.name || '未命名策略', author: s.author || '',
      isPublic: flags.isPublic, builtin: flags.builtin, origin: flags.origin, archived: flags.archived, editable: flags.editable,
      created: numOrNull(s.created), description: s.description || '',
      rank: rk.overall, ranks: rk, ranked: ranked, board: '',
      score: score, sd: sd, scoreLabel: '保守分', scoreWord: '',
      altScore: rating, altLabel: '估计分',
      games: games, wins: wins, draws: draws, losses: losses,
      winRate: games > 0 ? wins / games : null,
      avgMargin: null,
      status: s.status || 'active', statusLabel: statusText(s.status),
      pendingRequest: !!s.pending_request,
      phase: phase,
      subs: subs,
      metrics: [
        { label: '胜 / 平 / 负', value: wins + ' / ' + draws + ' / ' + losses, tone: '' },
        { label: '胜率', value: games > 0 ? fmtPct(wins / games) : '—', tone: '' },
        { label: '对局', value: fmtInt(games), tone: '' }
      ],
      webPath: '/microrts/'
    };
  }

  /* microRTS 四榜排名展示：返回每个榜的 label/short/rank/text（公开榜只展示前 200 名，榜外显示 200+） */
  function mrBoardRankItems(s) {
    var ranks = s.ranks || {};
    var hasBoard = { overall: s.ranked !== false };
    if (s.subs) {
      for (var i = 0; i < s.subs.length; i++) if (s.subs[i].key) hasBoard[s.subs[i].key] = true;
    }
    var items = [];
    for (var j = 0; j < MR_BOARDS.length; j++) {
      var b = MR_BOARDS[j];
      var r = numOrNull(ranks[b.key]);
      var text;
      if (r !== null && r > 0) text = '#' + r;
      else if (s.ranked !== false && hasBoard[b.key]) text = '200+';
      else text = '—';
      items.push({ key: b.key, label: b.label, short: b.short, rank: r !== null && r > 0 ? r : null, text: text });
    }
    return items;
  }

  function mrOverallRankText(s) {
    if (s.rank !== null && s.rank !== undefined) return '#' + s.rank;
    return s.ranked ? '200+' : '未上榜';
  }

  function mrSubRankText(sub, s) {
    if (sub && sub.rank !== null && sub.rank !== undefined) return '#' + sub.rank;
    return s && s.ranked ? '200+' : '—';
  }

  function tanksActivePhase(s) {
    if (s.phase === 'placement' || s.qualified === false) return '定级中 · ' + num(s.games) + ' 局';
    return '已定级';
  }

  function tanksPhase(s) {
    if (s.status && s.status !== 'active') return statusText(s.status);
    return tanksActivePhase(s);
  }

  function mapTanks(s, ranks) {
    ranks = ranks || {};
    var games = num(s.games), wins = num(s.wins), draws = num(s.draws);
    var losses = Math.max(0, games - wins - draws);
    // 主成绩固定取综合榜口径：overall_* 字段（分榜行里的 rating 是该人数分榜的成绩）
    var score = numOrNull(s.overall_rating !== null && s.overall_rating !== undefined ? s.overall_rating : s.rating);
    var sd = numOrNull(s.overall_sd !== null && s.overall_sd !== undefined ? s.overall_sd : s.sd);
    var avg = numOrNull(s.overall_average_match_score !== null && s.overall_average_match_score !== undefined ? s.overall_average_match_score : s.average_match_score);
    // 四榜真实名次（由四个公开榜按策略 id 匹配得到；mine=1 接口自带的 rank 只是账号内部序号，不能用）
    var rk = {
      overall: numOrNull(ranks.overall),
      '2': numOrNull(ranks['2']),
      '4': numOrNull(ranks['4']),
      '6': numOrNull(ranks['6'])
    };
    var subs = [];
    var rt = s.ratings || {};
    [['2', '2 人'], ['4', '4 人'], ['6', '6 人']].forEach(function (p) {
      var r = rt[p[0]];
      if (!r) return;
      subs.push({
        key: p[0],
        label: p[1],
        score: numOrNull(r.rating !== null && r.rating !== undefined ? r.rating : r.score),
        sd: numOrNull(r.sd),
        games: num(r.games), wins: num(r.wins), draws: num(r.draws),
        rank: rk[p[0]]
      });
    });
    var phase = tanksPhase(s);
    var flags = strategyFlags(s);
    return {
      game: 'tanks', id: s.id || '', name: s.name || '未命名策略', author: s.author || '',
      isPublic: flags.isPublic, builtin: flags.builtin, origin: flags.origin, archived: flags.archived, editable: flags.editable,
      created: numOrNull(s.created), description: s.description || '',
      rank: rk.overall, ranks: rk, board: '',
      score: score, sd: sd, scoreLabel: '天梯分', scoreWord: '',
      altScore: null, altLabel: '',
      games: games, wins: wins, draws: draws, losses: losses,
      winRate: games > 0 ? wins / games : null,
      avgMargin: avg,
      status: s.status || 'active', statusLabel: statusText(s.status),
      pendingRequest: !!s.pending_request,
      activePhase: tanksActivePhase(s),
      phase: phase,
      subs: subs,
      metrics: [
        { label: '单局均分', value: avg === null ? '—' : fmtFixed(avg, 1), tone: '' },
        { label: '对局', value: fmtInt(games), tone: '' },
        { label: '冠军率', value: games > 0 ? fmtPct(wins / games) : '—', tone: '' }
      ],
      webPath: '/tanks/'
    };
  }

  /* 坦克四榜排名展示：返回每个榜的 label/short/rank/text */
  function tankBoardRankItems(s) {
    var ranks = s.ranks || {};
    var items = [];
    for (var j = 0; j < TANK_BOARDS.length; j++) {
      var b = TANK_BOARDS[j];
      var r = numOrNull(ranks[b.key]);
      var ok = r !== null && r > 0;
      items.push({ key: b.key, label: b.label, short: b.short, rank: ok ? r : null, text: ok ? '#' + r : '—' });
    }
    return items;
  }

  function tankOverallRankText(s) {
    if (s.rank !== null && s.rank !== undefined) return '#' + s.rank;
    return '未上榜';
  }

  /* ---------------- 坦克多人局名次统计：/api/tanks/matches?strategy=...&size=4|6 分页聚合 ---------------- */
  var TANK_RANK_STORE_KEY = 'cl_tank_ranks_v1';
  var TANK_RANK_STORE_MAX = 80;
  var TANK_RANK_MAX_PAGES = 120;
  var tankRankMem = null;
  var tankRankPending = {};

  function tankRankKey(s, tr) {
    return [String(s.id || ''), String(tr.key || ''), num(tr.games), num(tr.wins), num(tr.draws)].join('|');
  }

  function loadTankRankStore() {
    if (tankRankMem) return tankRankMem;
    tankRankMem = {};
    try {
      var raw = JSON.parse(localStorage.getItem(TANK_RANK_STORE_KEY) || '{}');
      if (raw && typeof raw === 'object') {
        var keys = Object.keys(raw);
        for (var i = 0; i < keys.length; i++) {
          var item = raw[keys[i]];
          if (item && item.counts && typeof item.counts === 'object' && numOrNull(item.total) !== null) tankRankMem[keys[i]] = item;
        }
      }
    } catch (e) { tankRankMem = {}; }
    return tankRankMem;
  }

  function saveTankRankStore() {
    try {
      var mem = tankRankMem || {};
      var keys = Object.keys(mem);
      keys.sort(function (a, b) { return num(mem[b].ts) - num(mem[a].ts); });
      var out = {};
      for (var i = 0; i < keys.length && i < TANK_RANK_STORE_MAX; i++) out[keys[i]] = mem[keys[i]];
      tankRankMem = out;
      localStorage.setItem(TANK_RANK_STORE_KEY, JSON.stringify(out));
    } catch (e) { /* ignore */ }
  }

  function rememberTankRankStats(key, stats) {
    var mem = loadTankRankStore();
    stats.ts = Date.now();
    mem[key] = stats;
    saveTankRankStore();
  }

  function emptyTankRankCounts(maxRank) {
    var out = {};
    for (var r = 1; r <= maxRank; r++) out[r] = 0;
    return out;
  }

  function fetchTankRankStats(s, tr) {
    var key = tankRankKey(s, tr);
    var mem = loadTankRankStore();
    if (mem[key] && mem[key].total > 0) return Promise.resolve(mem[key]);
    if (tankRankPending[key]) return tankRankPending[key];
    var maxRank = Math.max(0, Math.floor(Number(tr.key) || 0));
    var expected = Math.max(0, num(tr.games));
    var counts = emptyTankRankCounts(maxRank);
    var found = 0, unknown = 0, pages = 0, cursor = '';
    var seen = {};
    var sid = String(s.id || '');

    function finish(truncated) {
      var stats = {
        counts: counts,
        total: found,
        unknown: unknown,
        expected: expected,
        complete: !truncated && found === expected && unknown === 0,
        truncated: !!truncated
      };
      stats.ts = Date.now();
      if (found > 0 && !truncated) rememberTankRankStats(key, stats);
      return stats;
    }

    function nextPage() {
      var path = '/api/tanks/matches?size=' + encodeURIComponent(String(tr.key)) + '&strategy=' + encodeURIComponent(sid);
      if (cursor) path += '&before=' + encodeURIComponent(cursor);
      return api('GET', path).then(function (data) {
        pages++;
        var rows = (data && data.matches) || [];
        for (var i = 0; i < rows.length; i++) {
          var m = rows[i];
          if (!m) continue;
          if (m.id) {
            var mid = String(m.id);
            if (seen[mid]) continue;
            seen[mid] = 1;
          }
          if (m.track !== undefined && m.track !== null && Number(m.track) !== maxRank) continue;
          var standings = (m.result && m.result.standings) || [];
          for (var j = 0; j < standings.length; j++) {
            var st = standings[j];
            if (!st || String(st.id) !== sid) continue;
            var rk = numOrNull(st.rank);
            if (rk !== null && rk >= 1 && rk <= maxRank && Math.floor(rk) === rk) {
              counts[rk] = (counts[rk] || 0) + 1;
              found++;
            } else {
              unknown++;
            }
            break;
          }
        }
        var next = data && data.next_before !== undefined && data.next_before !== null ? String(data.next_before) : '';
        var more = !!(next && next !== cursor && rows.length > 0);
        if (more && pages < TANK_RANK_MAX_PAGES && found < expected) {
          cursor = next;
          return nextPage();
        }
        return finish(more && pages >= TANK_RANK_MAX_PAGES && found < expected);
      });
    }

    var job = nextPage().catch(function (err) {
      delete tankRankPending[key];
      throw err;
    });
    tankRankPending[key] = job;
    job.then(function () { delete tankRankPending[key]; }, function () { delete tankRankPending[key]; });
    return job;
  }

  function tankRankBaseText(tr) {
    var games = num(tr.games);
    var rate = games > 0 ? fmtPct(num(tr.wins) / games) : '';
    return games + ' 局' + (rate ? ' · 冠军率 ' + rate : '');
  }

  function tankRankDistHtml(tr, stats, loading) {
    var max = Math.max(0, Math.floor(Number(tr.key) || 0));
    var html = '<div class="rank-dist' + (loading ? ' loading' : '') + '" style="--rank-cols:' + max + '">';
    for (var r = 1; r <= max; r++) {
      var c = stats && stats.counts ? num(stats.counts[r]) : 0;
      html += '<div class="rank-cell' + (r === 1 ? ' first' : '') + '">' +
        '<span class="rank-cell-k">第 ' + r + ' 名</span>' +
        '<span class="rank-cell-v">' + (loading ? '—' : c + '<small>次</small>') + '</span>' +
      '</div>';
    }
    html += '</div>';
    return html;
  }

  function tankRankLoadingHtml(tr) {
    return '<div class="track-meta"><span>' + esc(tankRankBaseText(tr)) + '</span> · <span class="rank-state">正在统计名次…</span></div>' +
      tankRankDistHtml(tr, null, true);
  }

  function tankRankLoadedHtml(tr, stats) {
    var html = '<div class="track-meta"><span>' + esc(tankRankBaseText(tr)) + '</span>';
    if (!stats.complete) {
      html += ' · <span class="rank-coverage">已收录 ' + stats.total + ' / ' + num(tr.games) + ' 局</span>';
    }
    html += '</div>' + tankRankDistHtml(tr, stats, false);
    return html;
  }

  function tankRankErrorHtml(s, tr, msg) {
    return '<div class="track-meta"><span>' + esc(tankRankBaseText(tr)) + '</span> · <span class="rank-state err">' + esc(msg || '名次统计加载失败') + '</span> ' +
      '<button type="button" class="rank-retry" data-act="retry-tank-ranks" data-id="' + esc(s.id) + '" data-track="' + esc(tr.key) + '">重试</button></div>';
  }

  function tankRankSlotHtml(s, tr) {
    if (num(tr.games) <= 0) return '<div class="track-meta"><span>' + esc(num(tr.games) + ' 局 · 暂无对局') + '</span></div>';
    var mem = loadTankRankStore();
    var cached = mem[tankRankKey(s, tr)];
    if (cached) {
      if (cached.total > 0) return tankRankLoadedHtml(tr, cached);
      return tankRankErrorHtml(s, tr, '历史对局暂未收录');
    }
    return tankRankLoadingHtml(tr);
  }

  function isOpenTankDetail(s) {
    var sh = $('sheet');
    return !!(openDetailRef && openDetailRef.game === 'tanks' && String(openDetailRef.id) === String(s.id) &&
      sh && !sh.hidden && sh.getAttribute('data-sheet-kind') === 'detail');
  }

  function updateTankRankSlot(s, tr, stats, failed) {
    var slots = document.querySelectorAll('#sheet .tank-rank-slot[data-rank-slot="' + tr.key + '"]');
    for (var i = 0; i < slots.length; i++) {
      var slot = slots[i];
      if (slot.getAttribute('data-rank-strategy') !== String(s.id)) continue;
      if (failed) slot.innerHTML = tankRankErrorHtml(s, tr, '名次统计加载失败');
      else if (!stats || stats.total <= 0) slot.innerHTML = tankRankErrorHtml(s, tr, '历史对局暂未收录');
      else slot.innerHTML = tankRankLoadedHtml(tr, stats);
      if (needsLocalize()) localizeNode(slot);
    }
  }

  function runTankRankJob(s, tr) {
    return fetchTankRankStats(s, tr).then(function (stats) {
      if (isOpenTankDetail(s)) updateTankRankSlot(s, tr, stats, false);
      return stats;
    }).catch(function () {
      if (isOpenTankDetail(s)) updateTankRankSlot(s, tr, null, true);
      return null;
    });
  }

  function startTankRankStats(s) {
    if (!s || !s.subs || !s.subs.length) return;
    for (var i = 0; i < s.subs.length; i++) {
      var tr = s.subs[i];
      if (tr.key !== '4' && tr.key !== '6') continue;
      if (num(tr.games) <= 0) continue;
      var mem = loadTankRankStore();
      var cached = mem[tankRankKey(s, tr)];
      if (cached && cached.total > 0) continue;
      runTankRankJob(s, tr);
    }
  }

  function retryTankRankStats(id, track) {
    var s = findStrategy('tanks', id);
    if (!s || !s.subs) return;
    var tr = null;
    for (var i = 0; i < s.subs.length; i++) {
      if (String(s.subs[i].key) === String(track)) { tr = s.subs[i]; break; }
    }
    if (!tr) return;
    var key = tankRankKey(s, tr);
    var mem = loadTankRankStore();
    if (mem[key]) { delete mem[key]; saveTankRankStore(); }
    var slots = document.querySelectorAll('#sheet .tank-rank-slot[data-rank-slot="' + tr.key + '"]');
    for (var j = 0; j < slots.length; j++) {
      if (slots[j].getAttribute('data-rank-strategy') !== String(s.id)) continue;
      slots[j].innerHTML = tankRankLoadingHtml(tr);
      if (needsLocalize()) localizeNode(slots[j]);
    }
    runTankRankJob(s, tr);
  }

  function authorMatch(a, b) {
    return String(a == null ? '' : a).trim().toLowerCase() === String(b == null ? '' : b).trim().toLowerCase();
  }

  function rankVal(s) { return s.rank === null || s.rank === undefined ? 1e9 : s.rank; }
  function scoreVal(s) { return s.score === null || s.score === undefined ? -Infinity : s.score; }

  function sortStrategies(list, sort) {
    var arr = list.slice();
    if (sort === 'score') {
      arr.sort(function (a, b) {
        var d = scoreVal(b) - scoreVal(a);
        if (d !== 0 && isFinite(d)) return d;
        return rankVal(a) - rankVal(b);
      });
    } else {
      arr.sort(function (a, b) {
        var d = rankVal(a) - rankVal(b);
        if (d !== 0) return d;
        var sd = scoreVal(b) - scoreVal(a);
        return isFinite(sd) ? sd : 0;
      });
    }
    return arr;
  }

  function normalizeQuery(q) {
    return String(q == null ? '' : q).trim().toLowerCase();
  }
  function resetListQuery() {
    state.query = '';
    var input = $('listQuery');
    if (input) input.value = '';
  }
  function strategyMatchesQuery(s, q) {
    if (!q) return true;
    var hay = [s && s.name, s && s.author, s && s.description].join(' ').toLowerCase();
    return hay.indexOf(q) >= 0;
  }
  function filterStrategies(list, query) {
    var q = normalizeQuery(query);
    if (!q) return list;
    var out = [];
    for (var i = 0; i < list.length; i++) {
      if (strategyMatchesQuery(list[i], q)) out.push(list[i]);
    }
    return out;
  }

  /* ---------------- fetchers ---------------- */
  function getMrSeason() {
    if (mrSeasonCache) return Promise.resolve(mrSeasonCache);
    return api('GET', '/api/microrts/seasons').then(function (d) {
      var season = '';
      if (d && d.current) season = d.current;
      else if (d && d.seasons && d.seasons.length) season = d.seasons[0].id || '';
      mrSeasonCache = season;
      return season;
    });
  }

  function fetchMr(mode, author) {
    return getMrSeason().then(function (season) {
      var enc = encodeURIComponent(season || '');
      // 1) 拉取四个榜的完整公开榜（Top200），用来按策略 id 匹配每个榜的真实全站名次
      var requests = MR_BOARDS.map(function (b) {
        return api('GET', '/api/microrts/strategies?season=' + enc + '&size=' + encodeURIComponent(b.key)).then(function (d) {
          return { key: b.key, rows: (d && d.strategies) || [] };
        });
      });
      // 2) 我的策略：只需拉一次 overall 的 mine=1（包含全部策略与各尺寸 ratings 分项）
      var mineRequest = mode === 'mine'
        ? api('GET', '/api/microrts/strategies?season=' + enc + '&size=overall&mine=1').then(function (d) { return (d && d.strategies) || []; })
        : Promise.resolve(null);
      requests.push(mineRequest);

      return Promise.all(requests).then(function (results) {
        var mineRows = results.pop();
        var rankMaps = {};
        var publicList = [];
        var publicSeen = {};
        for (var i = 0; i < results.length; i++) {
          var key = results[i].key, rows = results[i].rows, map = {};
          for (var j = 0; j < rows.length; j++) {
            var row = rows[j];
            if (!row) continue;
            var rid = row.id || row.strategy_id;
            if (rid === null || rid === undefined || rid === '') continue;
            rid = String(rid);
            var rk = numOrNull(row.rank);
            if (rk !== null && rk > 0) map[rid] = rk;
            // MR_BOARDS 中 overall 排在第一位：同一策略优先保留总榜行作为基础数据（games/wins/draws 为总榜口径）
            if (!hasOwn(publicSeen, rid)) {
              publicSeen[rid] = 1;
              publicList.push({ id: rid, row: row });
            }
          }
          rankMaps[key] = map;
        }

        function pickRanks(id) {
          var out = {};
          for (var k = 0; k < MR_BOARDS.length; k++) {
            var bk = MR_BOARDS[k].key;
            out[bk] = rankMaps[bk] && hasOwn(rankMaps[bk], id) ? rankMaps[bk][id] : null;
          }
          return out;
        }

        var bases = [];
        var seen = {};
        if (mode === 'mine') {
          var mineList = mineRows || [];
          for (var a = 0; a < mineList.length; a++) {
            var ms = mineList[a];
            if (!ms) continue;
            var mid = String(ms.id || ms.strategy_id || '');
            if (seen[mid]) continue;
            seen[mid] = 1;
            bases.push({ row: ms, ranks: pickRanks(mid) });
          }
        } else {
          // 公开榜查询：四个榜命中该作者的策略取并集，这样只上某个分榜的策略也能显示出来
          for (var b = 0; b < publicList.length; b++) {
            var item = publicList[b];
            if (!authorMatch(item.row.author, author)) continue;
            if (seen[item.id]) continue;
            seen[item.id] = 1;
            bases.push({ row: item.row, ranks: pickRanks(item.id) });
          }
        }
        return bases.map(function (x) { return mapMr(x.row, x.ranks); });
      });
    });
  }

  function fetchTanks(mode, author) {
    // 1) 拉取四个榜的完整公开榜（综合 + 2/4/6 人），按策略 id 匹配每个榜的真实全站名次
    var requests = TANK_BOARDS.map(function (b) {
      return api('GET', '/api/tanks/strategies?size=' + encodeURIComponent(b.key)).then(function (d) {
        return { key: b.key, rows: (d && d.strategies) || [] };
      });
    });
    // 2) 我的策略：只拉一次综合榜 mine=1（自带各人数 ratings 分项；rank 是账号内序号，忽略）
    var mineRequest = mode === 'mine'
      ? api('GET', '/api/tanks/strategies?size=overall&mine=1').then(function (d) { return (d && d.strategies) || []; })
      : Promise.resolve(null);
    requests.push(mineRequest);

    return Promise.all(requests).then(function (results) {
      var mineRows = results.pop();
      var rankMaps = {};
      var publicList = [];
      var publicSeen = {};
      for (var i = 0; i < results.length; i++) {
        var key = results[i].key, rows = results[i].rows, map = {};
        for (var j = 0; j < rows.length; j++) {
          var row = rows[j];
          if (!row) continue;
          var rid = row.id || row.strategy_id;
          if (rid === null || rid === undefined || rid === '') continue;
          rid = String(rid);
          var rk = numOrNull(row.rank);
          if (rk !== null && rk > 0) map[rid] = rk;
          // TANK_BOARDS 中 overall 排在第一位：同一策略优先保留综合榜行作为基础数据
          if (!hasOwn(publicSeen, rid)) {
            publicSeen[rid] = 1;
            publicList.push({ id: rid, row: row });
          }
        }
        rankMaps[key] = map;
      }

      function pickRanks(id) {
        var out = {};
        for (var k = 0; k < TANK_BOARDS.length; k++) {
          var bk = TANK_BOARDS[k].key;
          out[bk] = rankMaps[bk] && hasOwn(rankMaps[bk], id) ? rankMaps[bk][id] : null;
        }
        return out;
      }

      var bases = [];
      var seen = {};
      if (mode === 'mine') {
        var mineList = mineRows || [];
        for (var a = 0; a < mineList.length; a++) {
          var ms = mineList[a];
          if (!ms) continue;
          var mid = String(ms.id || ms.strategy_id || '');
          if (seen[mid]) continue;
          seen[mid] = 1;
          bases.push({ row: ms, ranks: pickRanks(mid) });
        }
      } else {
        // 公开榜查询：四个榜命中该作者的策略取并集，只上某个分榜的策略也能显示
        for (var b = 0; b < publicList.length; b++) {
          var item = publicList[b];
          if (!authorMatch(item.row.author, author)) continue;
          if (seen[item.id]) continue;
          seen[item.id] = 1;
          bases.push({ row: item.row, ranks: pickRanks(item.id) });
        }
      }
      return bases.map(function (x) { return mapTanks(x.row, x.ranks); });
    });
  }

  function fetchCarbon(mode, author) {
    // 捕碳三榜数据源：
    // - /api/leaderboard：strategies=综合榜前 200（带综合 rank），extra=未进综合榜但进入分榜前 200 的行；
    // - /api/mine：我的策略（rank 只是分榜位置，综合名次仍需公开榜 strategies 按 id 匹配）；
    // - /api/speed-board：官网极速榜（已按天梯分排好序，行号即极速名次）；
    // - /api/ui/decision-times/carbon.json：仅用于展示未上极速榜策略的平均每步耗时。
    var mineReq = mode === 'mine' ? api('GET', '/api/mine') : Promise.resolve(null);
    var boardReq = mode === 'mine'
      ? api('GET', '/api/leaderboard').catch(function () { return null; })
      : api('GET', '/api/leaderboard');
    var speedReq = api('GET', CARBON_SPEED_PATH).catch(function () { return null; });
    var timingReq = api('GET', CARBON_TIMING_PATH).catch(function () { return null; });
    return Promise.all([mineReq, boardReq, speedReq, timingReq]).then(function (res) {
      var mineData = res[0], publicData = res[1], speedData = res[2], timingData = res[3];
      var speed = buildCarbonSpeed(speedData);
      var timing = buildCarbonTiming(timingData);
      if (timingData && typeof timingData === 'object') decisionTimeCache.carbon = timingData;

      var merged = {}, overall = {};
      var extra = (publicData && publicData.extra) || [];
      var strat = (publicData && publicData.strategies) || [];
      var i, row, id;
      for (i = 0; i < extra.length; i++) {
        row = extra[i]; if (!row) continue;
        id = row.id !== null && row.id !== undefined ? String(row.id) : '';
        if (id) merged[id] = row;
      }
      for (i = 0; i < strat.length; i++) {
        row = strat[i]; if (!row) continue;
        id = row.id !== null && row.id !== undefined ? String(row.id) : '';
        if (!id) continue;
        merged[id] = row;
        overall[id] = row;
      }

      var out = [], seen = {};
      if (mode === 'mine') {
        var mineRows = (mineData && mineData.strategies) || [];
        for (i = 0; i < mineRows.length; i++) {
          var ms = mineRows[i]; if (!ms) continue;
          id = ms.id !== null && ms.id !== undefined ? String(ms.id) : '';
          var mkey = id || ('carbon:' + i + ':' + (ms.name || ''));
          if (seen[mkey]) continue;
          seen[mkey] = 1;
          var pubRow = id && hasOwn(merged, id) ? merged[id] : null;
          var ovRow = id && hasOwn(overall, id) ? overall[id] : null;
          var overallRank = positiveRank(ms.overallRank);
          if (overallRank === null) overallRank = ovRow ? positiveRank(ovRow.rank) : null;
          var lightRank = null;
          if (ms.board === 'light') {
            lightRank = positiveRank(ms.rank);
            if (lightRank === null && pubRow) lightRank = positiveRank(pubRow.board_rank);
          }
          var minfo = carbonSpeedInfo(ms, speed, timing);
          out.push(mapCarbon(ms, {
            overallRank: overallRank,
            lightRank: lightRank,
            speedRank: minfo.rank,
            speedStepMs: minfo.stepMs,
            speedAvailable: minfo.available
          }));
        }
        return out;
      }

      // 公开榜查询：综合榜（strategies）+ 轻量榜（extra/strategies 中 board=light）+ 极速榜（speed-board）三榜命中该作者的策略取并集
      var raw = [], rawSeen = {};
      function addPublicRow(r) {
        if (!r) return;
        var rid = r.id !== null && r.id !== undefined ? String(r.id) : '';
        if (!rid || rawSeen[rid]) return;
        if (!authorMatch(r.author, author)) return;
        rawSeen[rid] = 1;
        raw.push(r);
      }
      for (i = 0; i < strat.length; i++) addPublicRow(strat[i]);
      for (i = 0; i < extra.length; i++) {
        // extra 里的 heavy 行属于已下线的旧大模型榜，不在综合/轻量榜展示；极速榜行会从 speed-board 单独补入
        if (extra[i] && extra[i].board === 'light') addPublicRow(extra[i]);
      }
      if (speed.available && speed.rows) {
        for (i = 0; i < speed.rows.length; i++) addPublicRow(speed.rows[i]);
      }
      for (i = 0; i < raw.length; i++) {
        var s = raw[i];
        var sOverall = positiveRank(s.rank);
        var sLight = s.board === 'light' ? positiveRank(s.board_rank) : null;
        var sinfo = carbonSpeedInfo(s, speed, timing);
        out.push(mapCarbon(s, {
          overallRank: sOverall,
          lightRank: sLight,
          speedRank: sinfo.rank,
          speedStepMs: sinfo.stepMs,
          speedAvailable: sinfo.available
        }));
      }
      return out;
    });
  }

  function fetchGame(game, mode, author) {
    if (game === 'mr') return fetchMr(mode, author);
    if (game === 'tanks') return fetchTanks(mode, author);
    if (game === 'carbon') return fetchCarbon(mode, author);
    var p = api('GET', '/api/tanks/strategies?size=overall' + (mode === 'mine' ? '&mine=1' : ''));
    return p.then(function (d) {
      var raw = (d && d.strategies) || [];
      var seen = {};
      var out = [];
      for (var i = 0; i < raw.length; i++) {
        var s = raw[i];
        if (!s) continue;
        var key = s.id ? String(s.id) : (game + ':' + i + ':' + (s.name || ''));
        if (seen[key]) continue;
        seen[key] = 1;
        if (mode !== 'mine' && !authorMatch(s.author, author)) continue;
        out.push(mapTanks(s));
      }
      return out;
    });
  }

  /* ---------------- persistence ---------------- */
  var STATE_KEY = 'cl_state_v1';
  function saveState() {
    try {
      localStorage.setItem(STATE_KEY, JSON.stringify({
        mode: state.mode, author: state.author, tab: state.tab, sort: state.sort
      }));
    } catch (e) { /* ignore */ }
  }
  function restoreState() {
    try {
      var raw = localStorage.getItem(STATE_KEY);
      if (!raw) return;
      var o = JSON.parse(raw);
      if (!o) return;
      if (o.mode === 'mine' || o.mode === 'public') state.mode = o.mode;
      if (typeof o.author === 'string') state.author = o.author;
      if (GAMES.indexOf(o.tab) >= 0) state.tab = o.tab;
      if (o.sort === 'rank' || o.sort === 'score') state.sort = o.sort;
    } catch (e) { /* ignore */ }
  }
  function cacheKey(mode, author) {
    return 'cl_cache_v3_' + (mode === 'mine' ? 'mine' : 'pub_' + String(author || '').trim().toLowerCase());
  }
  function saveCache(mode, author, data, ts) {
    try { localStorage.setItem(cacheKey(mode, author), JSON.stringify({ ts: ts, data: data })); } catch (e) { /* ignore */ }
  }
  function readCache(mode, author) {
    try {
      var raw = localStorage.getItem(cacheKey(mode, author));
      if (!raw) return null;
      var o = JSON.parse(raw);
      if (!o || !o.data) return null;
      return o;
    } catch (e) { return null; }
  }

  /* ---------------- loading ---------------- */
  function resetData() {
    state.data = { carbon: null, mr: null, tanks: null };
    state.errors = { carbon: null, mr: null, tanks: null };
    state.loadingGames = { carbon: false, mr: false, tanks: false };
    state.updatedAt = 0;
    state.fromCache = false;
    state.sessionExpired = false;
  }

  function loadData(opts) {
    opts = opts || {};
    if (!state.mode) return Promise.resolve();
    var seq = ++loadSeq;
    var mode = state.mode;
    var author = state.author;
    var hadData = !!(state.data.carbon || state.data.mr || state.data.tanks);

    state.loading = true;
    state.errors = { carbon: null, mr: null, tanks: null };
    state.loadingGames = { carbon: true, mr: true, tanks: true };
    state.sessionExpired = false;

    if (!hadData) {
      var cached = readCache(mode, author);
      if (cached && cached.data) {
        state.data = {
          carbon: cached.data.carbon || null,
          mr: cached.data.mr || null,
          tanks: cached.data.tanks || null
        };
        applyCarbonScale(state.data.carbon);
        state.updatedAt = cached.ts || 0;
        state.fromCache = true;
      }
    }
    refreshCarbonScale();
    updateRefreshUI();
    renderAll();

    var jobs = GAMES.map(function (g) {
      return fetchGame(g, mode, author).then(function (list) {
        if (seq !== loadSeq) return;
        state.data[g] = list;
        state.errors[g] = null;
        state.loadingGames[g] = false;
      }).catch(function (err) {
        if (seq !== loadSeq) return;
        state.errors[g] = err || new Error('加载失败');
        state.loadingGames[g] = false;
        if (mode === 'mine' && err && err.status === 401) state.sessionExpired = true;
      });
    });

    return Promise.all(jobs).then(function () {
      if (seq !== loadSeq) return;
      state.loading = false;
      if (mode === 'mine' && state.sessionExpired) {
        handleSessionExpired();
        return;
      }
      var okCount = 0;
      for (var i = 0; i < GAMES.length; i++) if (!state.errors[GAMES[i]]) okCount++;
      if (okCount > 0) {
        state.updatedAt = Date.now();
        state.fromCache = false;
        saveCache(mode, author, { carbon: state.data.carbon, mr: state.data.mr, tanks: state.data.tanks }, state.updatedAt);
      } else {
        state.fromCache = hadData || !!state.updatedAt;
      }
      renderAll();
      updateRefreshUI();
      if (opts.toast) {
        if (okCount === GAMES.length) toast('已刷新');
        else if (okCount > 0) toast('部分游戏刷新失败，已保留其余结果', true);
        else {
          var firstErr = state.errors.tanks || state.errors.carbon || state.errors.mr;
          var detail = (firstErr && firstErr.message) ? String(firstErr.message) : '';
          detail = detail.replace(/^网络连接失败[：:]\s*/, '');
          toast(detail ? ('刷新失败：' + detail) : '刷新失败，请检查网络后重试', true);
        }
      }
    });
  }

  function refreshAll(opts) {
    var avatarJob = loadAvatarIndex(true);
    var dataJob = loadData(opts);
    if (state.mode !== 'mine' || !state.user) return Promise.all([dataJob, avatarJob]);
    var quotaJob = refreshSession().then(function () {
      if (state.mode !== 'mine') return;
      if (!state.user) {
        handleSessionExpired();
        return;
      }
      renderAll();
      var sh = $('sheet');
      if (sh && !sh.hidden && sh.getAttribute('data-sheet-kind') === 'account') {
        var top = sh.scrollTop;
        openAccountSheet();
        if ($('sheet')) $('sheet').scrollTop = top;
      }
    }).catch(function () { /* 额度刷新失败保留旧值，不打断榜单刷新 */ });
    return Promise.all([dataJob, quotaJob, avatarJob]);
  }

  function handleSessionExpired() {
    state.loading = false;
    state.session = null;
    state.user = null;
    state.sessionExpired = false;
    if (window.Native && typeof window.Native.clearSession === 'function') window.Native.clearSession();
    updateRefreshUI();
    if (state.author) {
      enterPublic(state.author, { silent: true });
      toast('登录已过期，已切换为公开榜查询', true);
    } else {
      state.mode = null;
      saveState();
      resetData();
      renderAll();
      toast('登录已过期，请重新登录', true);
      openAccountSheet('login');
    }
  }

  function enterMine() {
    state.mode = 'mine';
    summaryOpen = false;
    resetListQuery();
    saveState();
    resetData();
    renderAll();
    loadData();
  }

  function enterPublic(author, opts) {
    opts = opts || {};
    state.mode = 'public';
    state.author = String(author || '').trim();
    summaryOpen = false;
    resetListQuery();
    saveState();
    resetData();
    renderAll();
    loadData();
  }

  function updateRefreshUI() {
    var btn = $('refreshBtn');
    if (state.loading) btn.classList.add('spinning');
    else btn.classList.remove('spinning');
  }

  /* ---------------- rendering ---------------- */
  function renderAll() {
    renderHeader();
    renderContext();
    renderTabs();
    renderHero();
    renderSummary();
    renderListHead();
    renderList();
    renderWelcome();
    renderFoot();
    localizeAll();
  }

  function renderHeader() {
    var dot = $('avatarDot'), nameEl = $('avatarName');
    dot.className = 'avatar-dot';
    if (state.user) {
      setAvatarInto(dot, state.user.name, firstChar(state.user.name));
      nameEl.textContent = state.user.name || trText('已登录');
    } else if (state.mode === 'public' && state.author) {
      dot.classList.add('public');
      setAvatarInto(dot, state.author, firstChar(state.author));
      nameEl.textContent = state.author;
    } else {
      dot.classList.add('guest');
      setAvatarInto(dot, '', trText('访'));
      nameEl.textContent = trText('未登录');
    }
    var rb = $('refreshBtn');
    rb.hidden = !state.mode;
  }

  function renderContext() {
    var el = $('contextBar');
    if (!state.mode) { el.innerHTML = ''; return; }
    if (state.mode === 'mine') {
      var uname = state.user ? state.user.name : '我的账号';
      el.innerHTML =
        '<div class="mode-card">' +
          '<div class="mode-row">' +
            '<span class="mode-icon">' + ICONS.user + '</span>' +
            '<div class="mode-text">' +
              '<div class="mode-title">我的策略 · <b data-no-i18n>' + esc(uname) + '</b></div>' +
              '<div class="mode-sub">' + (state.loading ? '正在同步三个游戏的数据…' : '已同步三个游戏的账号数据') + '</div>' +
            '</div>' +
            quotaMainHtml() +
            '<div class="mode-actions">' +
              '<button class="mode-action" type="button" data-ctx="submit">提交</button>' +
              '<button class="mode-action ghost" type="button" data-ctx="career">主页</button>' +
              '<button class="mode-action ghost" type="button" data-ctx="account">切换</button>' +
            '</div>' +
          '</div>' +
        '</div>';
      return;
    }
    var isUser = !!state.user;
    el.innerHTML =
      '<form class="search-card" id="publicSearchForm" autocomplete="off">' +
        '<div class="search-row">' +
          '<div class="search-field">' + ICONS.search +
            '<input id="authorInput" type="text" placeholder="输入作者账号名，查公开榜" value="' + esc(state.author) + '" autocapitalize="off" autocomplete="off" spellcheck="false" enterkeyhint="search">' +
          '</div>' +
          '<button class="search-go" type="submit">查询</button>' +
        '</div>' +
        '<div class="search-foot">' +
          '<span>公开榜仅显示各游戏前 200 名</span>' +
          '<button type="button" data-ctx="' + (isUser ? 'mine' : 'login') + '">' + (isUser ? '返回我的策略' : '登录看全部') + '</button>' +
        '</div>' +
      '</form>';
    var form = $('publicSearchForm');
    if (form) {
      form.addEventListener('submit', function (ev) {
        ev.preventDefault();
        var input = $('authorInput');
        var val = input ? input.value.trim() : '';
        if (!val) { toast('请输入作者账号名', true); if (input) input.focus(); return; }
        if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
        enterPublic(val);
      });
    }
  }

  function renderTabs() {
    var el = $('gameTabs');
    var app = $('app');
    if (!state.mode) {
      el.hidden = true;
      el.innerHTML = '';
      if (app) app.removeAttribute('data-game');
      return;
    }
    el.hidden = false;
    if (app) app.setAttribute('data-game', state.tab);
    var html = '';
    for (var i = 0; i < GAMES.length; i++) {
      var g = GAMES[i], m = GAME_META[g];
      var list = state.data[g];
      var count = list ? String(list.length) : (state.loading ? '·' : '0');
      html += '<button type="button" class="game-tab' + (state.tab === g ? ' active' : '') + '" data-tab="' + g + '" aria-pressed="' + (state.tab === g) + '">' +
        ICONS[g] + '<span class="tab-label">' + esc(m.tab) + '</span><span class="tab-count">' + esc(count) + '</span></button>';
    }
    el.innerHTML = html;
  }

  /* 主界面不再展示 142px 游戏大图，把首屏让给策略卡（欢迎页仍保留 portal 视觉） */
  var summaryOpen = false;

  function renderHero() {
    var el = $('gameHero');
    if (!el) return;
    el.hidden = true;
    el.innerHTML = '';
    el.removeAttribute('data-game');
  }

  function renderSummary() {
    var el = $('summary');
    if (!state.mode) { el.innerHTML = ''; return; }
    var g = state.tab;
    var meta = GAME_META[g];
    var list = state.data[g];
    if (!list) {
      if (state.loading || state.loadingGames[g]) {
        el.innerHTML = '<div class="sk sk-summary"></div>';
      } else {
        el.innerHTML = '';
      }
      return;
    }
    if (!list.length) { el.innerHTML = ''; return; }

    var bestRank = null, bestScore = null, rankedCount = 0, totalGames = 0;
    var boardList = g === 'mr' ? MR_BOARDS : (g === 'tanks' ? TANK_BOARDS : (g === 'carbon' ? CARBON_BOARDS : null));
    var bestByBoard = null, bestBoard = null;
    for (var i = 0; i < list.length; i++) {
      var s = list[i];
      if (s.score !== null && s.score !== undefined) {
        if (!bestScore || s.score > bestScore.score) bestScore = s;
      }
      totalGames += num(s.games);
      if (boardList) {
        // microRTS / 坦克统计 4 个榜；捕碳统计综合/轻量/极速 3 个榜，并取各榜里最高名次作为「最高排名」
        var anyRanked = false;
        var ranksObj = g === 'carbon' ? carbonRanks(s) : (s.ranks || null);
        for (var bi = 0; bi < boardList.length; bi++) {
          var bd = boardList[bi];
          var rk = ranksObj ? numOrNull(ranksObj[bd.key]) : null;
          if (rk !== null && rk > 0) {
            anyRanked = true;
            if (!bestByBoard) bestByBoard = {};
            var curBest = bestByBoard[bd.key];
            if (!curBest || rk < curBest.rank) bestByBoard[bd.key] = { rank: rk, name: s.name };
            if (!bestBoard || rk < bestBoard.rank) bestBoard = { rank: rk, name: s.name, boardLabel: bd.label };
          }
        }
        if (anyRanked) rankedCount++;
      } else if (s.rank !== null && s.rank !== undefined) {
        rankedCount++;
        if (!bestRank || s.rank < bestRank.rank) bestRank = s;
      }
    }
    var rankHtml, bestByBoardHtml = '';
    if (boardList) {
      if (bestBoard) {
        var boardTopCls = bestBoard.rank <= 3 ? ' top' : '';
        rankHtml =
          '<div class="sum-rank' + boardTopCls + '">#' + bestBoard.rank + '</div>' +
          '<span class="sum-sub">' + esc(bestBoard.boardLabel) + ' · ' + esc(bestBoard.name) + '</span>';
        bestByBoardHtml = '<div class="mr-best-grid' + (g === 'carbon' ? ' carbon-best-grid' : '') + '">';
        for (var mb = 0; mb < boardList.length; mb++) {
          var board = boardList[mb];
          var hit = bestByBoard ? bestByBoard[board.key] : null;
          bestByBoardHtml += '<div class="mr-best-cell">' +
            '<span class="mr-best-board">' + esc(board.label) + '</span> ' +
            (hit
              ? '<span class="mr-best-line"><b' + (hit.rank <= 3 ? ' class="top"' : '') + '>#' + hit.rank + '</b> <em data-no-i18n>' + esc(hit.name) + '</em></span>'
              : '<span class="mr-best-line"><b class="none">—</b></span>') +
          '</div>';
        }
        bestByBoardHtml += '</div>';
      } else {
        rankHtml = '<div class="sum-rank none"># —</div><span class="sum-sub">暂无排名</span>';
      }
    } else if (bestRank) {
      var topCls = bestRank.rank <= 3 ? ' top' : '';
      rankHtml =
        '<div class="sum-rank' + topCls + '">#' + bestRank.rank + '</div>' +
        '<span class="sum-sub">' + esc(bestRank.board || meta.rankName) + ' · <span data-no-i18n>' + esc(bestRank.name) + '</span></span>';
    } else {
      rankHtml =
        '<div class="sum-rank none"># —</div>' +
        '<span class="sum-sub">暂无排名</span>';
    }
    var scoreHtml;
    if (bestScore) {
      var sumScoreTxt = g === 'carbon' ? fmtPlainFixed(bestScore.score, 1) : fmtFixed(bestScore.score, 1);
      var sumSdTxt = g === 'carbon' ? fmtPlainFixed(bestScore.sd, 1) : fmtFixed(bestScore.sd, 1);
      scoreHtml =
        '<div class="sum-score">' + sumScoreTxt + (bestScore.sd !== null ? '<small>± ' + sumSdTxt + '</small>' : '') + '</div>' +
        '<span class="sum-sub">' + esc(meta.scoreLabel) + ' · <span data-no-i18n>' + esc(bestScore.name) + '</span></span>';
    } else {
      scoreHtml = '<div class="sum-score">—</div><span class="sum-sub">暂无成绩</span>';
    }
    /* 各榜最佳默认折叠成一行紧凑标签，点开再看完整网格；折叠时 DOM 仍保留完整榜单供测试与读屏访问 */
    var boardsToggleHtml = '';
    if (boardList && bestByBoardHtml) {
      var miniChips = '';
      for (var mc = 0; mc < boardList.length; mc++) {
        var mBoard = boardList[mc];
        var mHit = bestByBoard ? bestByBoard[mBoard.key] : null;
        miniChips += '<span class="sum-mini"><span class="sum-mini-name">' + esc(mBoard.label) + '</span>' +
          (mHit ? '<b>#' + mHit.rank + '</b>' : '<b class="none">—</b>') + '</span>';
      }
      boardsToggleHtml =
        '<button type="button" class="sum-more" id="summaryMore" data-summary-toggle aria-expanded="' + (summaryOpen ? 'true' : 'false') + '" aria-controls="summaryBoards">' +
          '<span class="sum-more-title" aria-hidden="true">各榜</span>' +
          '<span class="sum-more-chips">' + miniChips + '</span>' +
          '<span class="sum-more-caret' + (summaryOpen ? ' open' : '') + '" aria-hidden="true">' + ICONS.chev + '</span>' +
        '</button>' +
        '<div class="sum-more-body' + (summaryOpen ? '' : ' is-collapsed') + '" id="summaryBoards">' + bestByBoardHtml + '</div>';
    }
    el.innerHTML =
      '<div class="summary-card">' +
        '<div class="summary-main">' +
          '<div class="sum-block">' +
            '<span class="sum-label">最高排名</span>' + rankHtml +
          '</div>' +
          '<div class="sum-divider"></div>' +
          '<div class="sum-block right">' +
            '<span class="sum-label">最高' + esc(meta.scoreLabel) + '</span>' + scoreHtml +
          '</div>' +
        '</div>' +
        boardsToggleHtml +
        '<div class="summary-strip">' +
          '<div class="cell"><b>' + fmtInt(list.length) + '</b><span>策略</span></div>' +
          '<div class="cell"><b>' + fmtInt(totalGames) + '</b><span>对局</span></div>' +
          '<div class="cell"><b>' + fmtInt(rankedCount) + '</b><span>上榜</span></div>' +
        '</div>' +
      '</div>';
  }

  function renderListHead() {
    var head = $('listHead');
    if (!state.mode) { head.hidden = true; return; }
    head.hidden = false;
    $('listTitle').textContent = state.mode === 'mine' ? '我的策略' : '公开榜结果';
    var metaText = '';
    var list = state.data[state.tab];
    var q = normalizeQuery(state.query);
    var matched = list ? filterStrategies(list, q).length : 0;
    if (state.loading && !list) metaText = '加载中…';
    else if (list) {
      metaText = q ? '显示 ' + matched + ' / 共 ' + list.length + ' 份' : '共 ' + list.length + ' 份';
      if (state.updatedAt) metaText += ' · 更新于 ' + clockNow(state.updatedAt);
      if (state.fromCache) metaText += ' · 缓存';
      else if (state.errors[state.tab]) metaText += ' · 部分缓存';
    }
    $('listMeta').textContent = metaText;
    var sb = $('sortBtn');
    sb.innerHTML = ICONS.sort + '<span>' + (state.sort === 'rank' ? '排名优先' : '评分优先') + '</span>';
    var search = $('listSearch');
    var input = $('listQuery');
    var clearBtn = $('listQueryClear');
    if (search) search.hidden = !(list && list.length > 0);
    if (input) {
      if (normalizeQuery(input.value) !== q) input.value = state.query || '';
    }
    if (clearBtn) clearBtn.hidden = !q;
  }

  function skeletonCards() {
    var html = '';
    for (var i = 0; i < 3; i++) {
      html +=
        '<div class="sk-card" style="animation-delay:' + (i * 60) + 'ms">' +
          '<div class="sk-row"><div class="sk" style="width:38px;height:25px;border-radius:8px"></div><div class="sk sk-line" style="width:42%;height:15px"></div><div class="sk" style="width:16px;height:16px;margin-left:auto;border-radius:50%"></div></div>' +
          '<div class="sk" style="width:36%;height:30px;margin-top:12px"></div>' +
          '<div class="sk" style="width:100%;height:1px;margin-top:13px"></div>' +
          '<div class="sk-row" style="margin-top:12px"><div class="sk sk-line" style="width:26%"></div><div class="sk sk-line" style="width:26%"></div><div class="sk sk-line" style="width:26%"></div></div>' +
        '</div>';
    }
    return html;
  }

  function stateCard(kind, title, desc, btnLabel, btnAct) {
    var icon = kind === 'error' ? ICONS.wifi : ICONS.empty;
    var cls = kind === 'error' ? ' rose' : '';
    return '<div class="state">' +
      '<div class="state-icon' + cls + '">' + icon + '</div>' +
      '<h3>' + esc(title) + '</h3>' +
      '<p>' + esc(desc) + '</p>' +
      (btnLabel ? '<button type="button" class="btn primary small" data-state-act="' + esc(btnAct) + '">' + esc(btnLabel) + '</button>' : '') +
      '</div>';
  }

  function renderList() {
    var el = $('list');
    if (!state.mode) { el.innerHTML = ''; return; }
    var g = state.tab;
    var meta = GAME_META[g];
    var list = state.data[g];
    var err = state.errors[g];

    if (!list && (state.loading || state.loadingGames[g])) {
      el.innerHTML = skeletonCards();
      return;
    }
    if (!list && err) {
      var desc = err.message || '网络连接失败，请检查网络后重试';
      if (state.bootError && !err.status) desc = '无法连接到官网（117.72.210.134）' + (desc ? '：' + desc : '');
      el.innerHTML = stateCard('error', '加载失败', desc, '重新加载', 'retry');
      return;
    }
    if (!list) { el.innerHTML = ''; return; }
    if (!list.length) {
      if (state.mode === 'mine') {
        el.innerHTML = stateCard('empty', '还没有策略', '这个账号在「' + meta.full + '」还没有提交过策略。提交第一份策略后，成绩会自动出现在这里。', '', '');
      } else {
        el.innerHTML = stateCard('empty', '公开榜里没有找到', '没有找到作者「' + state.author + '」在「' + meta.full + '」的公开策略。公开榜仅展示各游戏前 200 名，可能未上榜或账号名不完全一致。', '换个查询方式', 'account');
      }
      return;
    }
    var sorted = filterStrategies(sortStrategies(list, state.sort), state.query);
    if (!sorted.length) {
      el.innerHTML = stateCard('empty', '没有找到匹配的策略', '没有策略名、作者或说明包含「' + state.query.trim() + '」。', '清除搜索', 'clear-query');
      if (needsLocalize()) localizeNode(el);
      return;
    }
    var html = '';
    for (var i = 0; i < sorted.length; i++) {
      html += cardHtml(sorted[i], i);
    }
    el.innerHTML = html;
  }

  function cardHtml(s, index) {
    var hasRank = s.rank !== null && s.rank !== undefined;
    var rankCls = !hasRank ? 'none' : (s.rank <= 3 ? 'r' + s.rank : '');
    var rankTxt = s.game === 'mr' ? mrOverallRankText(s) : (s.game === 'tanks' ? tankOverallRankText(s) : (hasRank ? '#' + s.rank : '未上榜'));
    var tags = [];
    if (s.status !== 'active') tags.push({ t: s.statusLabel, c: 'rose' });
    else tags.push({ t: s.phase, c: '' });
    var boardTag = s.game === 'carbon' ? (carbonIsLight(s) ? '轻量榜' : '') : s.board;
    if (boardTag) tags.push({ t: boardTag, c: 'sky' });
    if (tags.length > 2) tags = tags.slice(0, 2);
    var tagHtml = '';
    for (var i = 0; i < tags.length; i++) {
      tagHtml += '<span class="tag ' + tags[i].c + '">' + esc(tags[i].t) + '</span>';
    }
    var metrics = '';
    for (var j = 0; j < s.metrics.length; j++) {
      var m = s.metrics[j];
      metrics += '<div class="metric"><span class="metric-label">' + esc(m.label) + '</span><span class="metric-value' + (m.tone ? ' ' + m.tone : '') + '">' + esc(m.value) + '</span></div>';
    }
    var cardRankItems = s.game === 'carbon' ? carbonBoardRankItems(s) : (s.game === 'mr' ? mrBoardRankItems(s) : (s.game === 'tanks' ? tankBoardRankItems(s) : null));
    var subs = '';
    // 三个游戏卡片都不再单列一排分项分：分数与名次合并到下方同一排榜单格里
    if (!cardRankItems && s.subs && s.subs.length) {
      subs = '<div class="card-subs">';
      for (var k = 0; k < s.subs.length; k++) {
        var sub = s.subs[k];
        subs += '<span class="sub-chip">' + esc(sub.label) + '<b>' + (sub.score === null ? '—' : fmtFixed(sub.score, 0)) + '</b></span>';
      }
      subs += '</div>';
    }
    var boardStrip = '';
    if (cardRankItems) {
      var boardScoreByKey = {};
      if (s.game === 'mr' || s.game === 'tanks') {
        boardScoreByKey.overall = s.score;
        if (s.subs) {
          for (var tk = 0; tk < s.subs.length; tk++) {
            if (s.subs[tk].key) boardScoreByKey[s.subs[tk].key] = s.subs[tk].score;
          }
        }
      }
      boardStrip = '<div class="mr-rank-strip board-combined' + (s.game === 'carbon' ? ' carbon-rank-strip' : '') + '">';
      for (var ri = 0; ri < cardRankItems.length; ri++) {
        var it = cardRankItems[ri];
        var cellCls;
        if (s.game === 'carbon') cellCls = it.rank !== null ? (it.rank <= 3 ? ' top' : '') : ' none';
        else cellCls = it.rank !== null ? (it.rank <= 3 ? ' top' : '') : (it.text === '—' || it.text === '200+' ? ' none' : '');
        if (s.game === 'mr' || s.game === 'tanks' || s.game === 'carbon') {
          var bScoreTxt;
          if (s.game === 'carbon') {
            if (it.key === 'speed') {
              var stepV = s.speedAvailable === false ? null : numOrNull(s.speedStepMs);
              bScoreTxt = stepV !== null && stepV >= 0 ? fmtStepMs(stepV) : '—';
            } else {
              bScoreTxt = it.sub || '—';
            }
          } else {
            var bScore = boardScoreByKey[it.key];
            bScoreTxt = (bScore === null || bScore === undefined) ? '—' : fmtFixed(bScore, 1);
          }
          var stripRankTxt = s.game === 'carbon' ? (it.rank !== null ? '#' + it.rank : '—') : it.text;
          boardStrip += '<span class="mr-rank-cell' + cellCls + '">' +
            '<span class="mr-rank-board">' + esc(it.short) + '</span>' +
            '<span class="mr-rank-line">' +
              '<span class="mr-rank-num">' + esc(stripRankTxt) + '</span>' +
              '<span class="mr-rank-score">' + esc(bScoreTxt) + '</span>' +
            '</span>' +
          '</span>';
        } else {
          boardStrip += '<span class="mr-rank-cell' + cellCls + '">' +
            '<span class="mr-rank-board">' + esc(it.short) + '</span>' +
            '<span class="mr-rank-num">' + esc(it.text) + '</span>' +
          '</span>';
        }
      }
      boardStrip += '</div>';
    }
    var delay = Math.min(index, 8) * 26;
    return '<button type="button" class="card" data-game="' + s.game + '" data-id="' + esc(s.id) + '" style="animation-delay:' + delay + 'ms">' +
      '<div class="card-top">' +
        '<span class="rank-pill ' + rankCls + '">' + esc(rankTxt) + '</span>' +
        '<span class="card-name" data-no-i18n>' + esc(s.name) + '</span>' +
        '<span class="status-dot' + (s.status === 'active' ? ' on' : '') + '"></span>' +
        '<span class="card-chev">' + ICONS.chev + '</span>' +
      '</div>' +
      '<div class="card-score-row">' +
        '<span class="card-score">' + (s.score === null ? '—' : (s.game === 'carbon' ? fmtPlainFixed(s.score, 1) : fmtFixed(s.score, 1))) + '</span>' +
        (s.sd !== null ? '<span class="card-sd">± ' + (s.game === 'carbon' ? fmtPlainFixed(s.sd, 1) : fmtFixed(s.sd, 1)) + '</span>' : '') +
        '<span class="card-tags">' + tagHtml + '</span>' +
      '</div>' +
      '<div class="card-metrics">' + metrics + '</div>' +
      subs +
      boardStrip +
    '</button>';
  }

  function renderWelcome() {
    var el = $('welcome');
    if (state.mode) { el.hidden = true; el.innerHTML = ''; return; }
    el.hidden = false;
    el.innerHTML =
      '<div class="welcome">' +
        '<div class="welcome-hero">' +
          '<div class="welcome-kicker">CARBON LEAGUE</div>' +
          '<h2>策略成绩看板<span class="slashes" aria-hidden="true"></span></h2>' +
          '<p>登录 Carbon League 账号，自动汇总捕碳竞技场、microRTS 与坦克混战中的全部策略成绩和真实排名。</p>' +
          '<div class="welcome-actions">' +
            '<button type="button" class="btn primary block" data-welcome-act="login">登录网站账号</button>' +
            '<button type="button" class="btn ghost block" data-welcome-act="public">按作者查公开榜</button>' +
          '</div>' +
          '<div class="welcome-tip">' + (state.bootError ? '当前无法连接官网：' + esc(state.bootError) + '，可点击右上角刷新重试' : '仅用于向 117.72.210.134 官网登录，不保存密码') + '</div>' +
        '</div>' +
        '<div class="welcome-portals">' +
          '<div class="portal portal-carbon">' +
            '<em class="portal-tag">评分榜</em>' +
            '<div class="portal-copy"><b>捕碳竞技场</b><span>采集碳源，种植碳树</span></div>' +
          '</div>' +
          '<div class="portal portal-mr">' +
            '<em class="portal-tag">保守分</em>' +
            '<div class="portal-copy"><b>microRTS</b><span>采矿建造，调兵作战</span></div>' +
          '</div>' +
          '<div class="portal portal-tanks">' +
            '<em class="portal-tag">天梯分</em>' +
            '<div class="portal-copy"><b>坦克混战</b><span>预判弹道，突围求生</span></div>' +
          '</div>' +
        '</div>' +
      '</div>';
  }

  function renderFoot() {
    var el = $('foot');
    el.innerHTML = '<b>Carbon League · 策略成绩看板</b><br>数据来自 117.72.210.134 · 非官方客户端';
  }

  /* ---------------- sheets ---------------- */
  function openSheet(html, game, kind) {
    loadAvatarIndex();
    var sh = $('sheet');
    if (game) sh.setAttribute('data-game', game);
    else sh.removeAttribute('data-game');
    if (kind) sh.setAttribute('data-sheet-kind', kind);
    else sh.removeAttribute('data-sheet-kind');
    $('sheetContent').innerHTML = html;
    $('sheetBackdrop').hidden = false;
    $('sheet').hidden = false;
    $('sheet').scrollTop = 0;
    document.body.classList.add('sheet-open');
    if (needsLocalize()) localizeNode($('sheetContent'));
    updateToTop();
  }
  function closeSheet(force) {
    var sh = $('sheet');
    var kind = sh ? sh.getAttribute('data-sheet-kind') : '';
    if (kind === 'submit' && submitState && submitState.busy && force !== true) return;
    if (kind === 'submit' && submitState) {
      if (submitState.file) clearNativeSubmitFile(submitState.file.handle);
      submitState = null;
    }
    $('sheet').hidden = true;
    $('sheetBackdrop').hidden = true;
    $('sheetContent').innerHTML = '';
    $('sheet').removeAttribute('data-game');
    $('sheet').removeAttribute('data-sheet-kind');
    document.body.classList.remove('sheet-open');
    openDetailRef = null;
    careerSeq++;
    careerState = null;
    fortnightSeq++;
    fortnightState = null;
    matchSeq++;
    analysisSeq++;
    matchState = null;
    updateToTop();
  }

  function findStrategy(game, id) {
    var list = state.data[game];
    if (!list) return null;
    for (var i = 0; i < list.length; i++) {
      if (String(list[i].id) === String(id)) return list[i];
    }
    return null;
  }

  /* ---------------- 平均耗时（官网新版策略详情指标） ---------------- */
  function decisionTimePath(game) {
    return '/api/ui/decision-times/' + (game === 'mr' ? 'microrts' : (game === 'tanks' ? 'tanks' : 'carbon')) + '.json';
  }
  function loadDecisionTimes(game) {
    if (decisionTimeCache[game]) return Promise.resolve(decisionTimeCache[game]);
    if (decisionTimePending[game]) return decisionTimePending[game];
    var req = api('GET', decisionTimePath(game)).then(function (data) {
      if (!data || typeof data !== 'object') throw new Error('耗时数据格式异常');
      decisionTimeCache[game] = data;
      delete decisionTimePending[game];
      return data;
    }, function (err) {
      delete decisionTimePending[game];
      throw err;
    });
    decisionTimePending[game] = req;
    return req;
  }
  function fmtDurationMs(ms) {
    var v = numOrNull(ms);
    if (v === null || !isFinite(v) || v < 0) return '—';
    if (v < 0.01) return '小于 0.01 毫秒';
    if (v < 1000) return v.toFixed(v < 1 ? 2 : 1) + ' 毫秒';
    return (v / 1000).toFixed(2) + ' 秒';
  }
  function paintDetailTiming(game, id) {
    var sh = $('sheet');
    if (!sh || sh.hidden || sh.getAttribute('data-sheet-kind') !== 'detail') return;
    if (!sh.querySelector('[data-detail-timing]')) return;
    function apply(textGame, textStep) {
      if (!openDetailRef || openDetailRef.game !== game || String(openDetailRef.id) !== String(id)) return;
      sh = $('sheet');
      if (!sh || sh.hidden || sh.getAttribute('data-sheet-kind') !== 'detail') return;
      var nodes = sh.querySelectorAll('[data-detail-timing]');
      for (var i = 0; i < nodes.length; i++) {
        var k = nodes[i].getAttribute('data-detail-timing');
        nodes[i].textContent = trText(k === 'step' ? textStep : textGame);
      }
    }
    loadDecisionTimes(game).then(function (data) {
      var group = data.overall || data[Object.keys(data)[0]];
      var entry = group && group[id];
      if (Array.isArray(entry) && isFinite(entry[0]) && entry[0] >= 0 && isFinite(entry[1]) && entry[1] > 0) {
        apply(fmtDurationMs(entry[0]), (entry.length > 2 && isFinite(entry[2]) && entry[2] >= 0) ? fmtDurationMs(entry[2]) : '暂无样本');
      } else {
        apply('暂无样本', '暂无样本');
      }
    }).catch(function () {
      apply('暂不可用', '暂不可用');
    });
  }

  function openDetail(game, id) {
    var s = findStrategy(game, id);
    if (!s) return;
    openDetailRef = { game: game, id: id };
    var meta = GAME_META[game];
    var topCls = (s.rank !== null && s.rank !== undefined && s.rank <= 3) ? ' top' : '';
    var rankTxt = game === 'mr' ? mrOverallRankText(s) : (game === 'tanks' ? tankOverallRankText(s) : (s.rank === null || s.rank === undefined ? '未上榜' : '#' + s.rank));
    var rankSub = game === 'mr' ? '加权总榜' : (game === 'tanks' ? '综合榜' : '综合榜');

    var tags = '';
    if (s.status !== 'active') tags += '<span class="tag rose">' + esc(s.statusLabel) + '</span>';
    else tags += '<span class="tag">' + esc(s.phase) + '</span>';
    var detailBoardTag = game === 'carbon' ? (carbonIsLight(s) ? '轻量榜' : '') : s.board;
    if (detailBoardTag) tags += '<span class="tag sky">' + esc(detailBoardTag) + '</span>';
    if (isShared(s)) tags += '<span class="tag lime">已开源</span>';

    var heroAlt = '';
    if (s.altScore !== null && s.altScore !== undefined) {
      heroAlt = '<div class="lbl2">' + esc(s.altLabel) + ' ' + fmtFixed(s.altScore, 1) + '</div>';
    } else if (s.altLabel && s.avgMargin !== null) {
      heroAlt = '<div class="lbl2">' + esc(s.altLabel) + ' ' + fmtFixed(s.avgMargin, 1) + '</div>';
    }

    var stats = '';
    stats += statBox('对局数', fmtInt(s.games), '');
    stats += statBox('胜 / 平 / 负', s.wins + ' / ' + s.draws + ' / ' + s.losses, '');
    stats += statBox('胜率', fmtPct(s.winRate), '');
    if (game === 'carbon') {
      stats += statBox('平均分差', s.avgMargin === null ? '—' : fmtPlainSigned(s.avgMargin, 1), '');
    } else if (game === 'mr') {
      stats += statBox('估计分', s.altScore === null ? '—' : fmtFixed(s.altScore, 1), '');
    } else {
      stats += statBox('单局均分', s.avgMargin === null ? '—' : fmtFixed(s.avgMargin, 1), '');
    }

    var boardRanks = '';
    var detailBoardList = game === 'carbon' ? CARBON_BOARDS : (game === 'mr' ? MR_BOARDS : (game === 'tanks' ? TANK_BOARDS : null));
    if (detailBoardList) {
      var rankItems = game === 'carbon' ? carbonBoardRankItems(s) : (game === 'mr' ? mrBoardRankItems(s) : tankBoardRankItems(s));
      var scoreByKey = { overall: s.score };
      if (s.subs) {
        for (var bj0 = 0; bj0 < s.subs.length; bj0++) {
          if (s.subs[bj0].key) scoreByKey[s.subs[bj0].key] = s.subs[bj0].score;
        }
      }
      boardRanks = '<div class="section-label">各榜排名</div><div class="mr-board-grid' + (game === 'carbon' ? ' carbon-board-grid' : '') + '">';
      for (var bj = 0; bj < rankItems.length; bj++) {
        var bItem = rankItems[bj];
        var bScore = scoreByKey[bItem.key];
        var bCls = bItem.rank !== null && bItem.rank <= 3 ? ' top' : '';
        var bVal;
        if (game === 'carbon') bVal = bItem.sub || '—';
        else bVal = (bScore === null || bScore === undefined) ? '—' : fmtFixed(bScore, 1);
        boardRanks += '<div class="mr-board-cell' + bCls + '">' +
          '<span class="mr-board-name">' + esc(bItem.label) + '</span>' +
          '<span class="mr-board-rank' + (bItem.rank === null ? ' none' : '') + '">' + esc(bItem.text) + '</span>' +
          '<span class="mr-board-score">' + esc(bVal) + '</span>' +
        '</div>';
      }
      boardRanks += '</div>';
    }

    var tracks = '';
    if (s.subs && s.subs.length) {
      var min = Infinity, max = -Infinity;
      for (var i = 0; i < s.subs.length; i++) {
        if (s.subs[i].score !== null) {
          if (s.subs[i].score < min) min = s.subs[i].score;
          if (s.subs[i].score > max) max = s.subs[i].score;
        }
      }
      tracks += '<div class="section-label">分项成绩</div><div class="track-list">';
      for (var j = 0; j < s.subs.length; j++) {
        var tr = s.subs[j];
        var w = 50;
        if (tr.score !== null && isFinite(min) && max > min) w = 22 + 78 * ((tr.score - min) / (max - min));
        var losses = Math.max(0, tr.games - tr.wins - tr.draws);
        var trRank = '';
        if (game === 'mr' || game === 'tanks') {
          var trRankTxt = game === 'mr' ? mrSubRankText(tr, s) : (tr.rank !== null && tr.rank !== undefined ? '#' + tr.rank : '—');
          trRank = '<span class="track-rank' + (trRankTxt === '—' || trRankTxt === '200+' ? ' none' : '') + '">' + esc(trRankTxt) + '</span>';
        }
        tracks += '<div class="track-row">' +
          '<div class="track-top"><span class="track-name">' + esc(tr.label) + trRank + '</span>' +
          '<span class="track-val">' + (tr.score === null ? '—' : fmtFixed(tr.score, 1)) + (tr.sd !== null ? '<small>± ' + fmtFixed(tr.sd, 1) + '</small>' : '') + '</span></div>' +
          '<div class="track-bar"><i style="width:' + w.toFixed(1) + '%"></i></div>' +
          (game === 'tanks' && (tr.key === '4' || tr.key === '6')
            ? '<div class="tank-rank-slot" data-rank-slot="' + esc(tr.key) + '" data-rank-strategy="' + esc(s.id) + '">' + tankRankSlotHtml(s, tr) + '</div>'
            : '<div class="track-meta">' + tr.games + ' 局 · ' + tr.wins + ' 胜 ' + tr.draws + ' 平 ' + losses + ' 负' + (tr.games > 0 ? ' · 胜率 ' + fmtPct(tr.wins / tr.games) : '') + '</div>') +
        '</div>';
      }
      tracks += '</div>';
    }

    var metaRows = '';
    metaRows += metaRow('当前阶段', s.phase);
    metaRows += metaRow('状态', s.statusLabel);
    if ((game === 'mr' || game === 'tanks') && s.pendingRequest) metaRows += metaRow('追加评测', '已申请，等待处理');
    if (game === 'carbon') {
      var cMetaItems = carbonBoardRankItems(s);
      var cIsLight = carbonIsLight(s);
      for (var ci = 0; ci < cMetaItems.length; ci++) {
        var cIt = cMetaItems[ci];
        var cVal;
        if (cIt.key === 'all') {
          cVal = cIt.rank !== null ? '第 ' + cIt.rank + ' 名' : '未上榜';
        } else if (cIt.key === 'light') {
          if (!cIsLight) cVal = '—';
          else cVal = cIt.rank !== null ? '第 ' + cIt.rank + ' 名' : '未上榜';
        } else if (s.speedAvailable === false) {
          cVal = '计时数据暂不可用';
        } else {
          cVal = cIt.rank !== null ? '第 ' + cIt.rank + ' 名' : '未上榜';
          var cStep = numOrNull(s.speedStepMs);
          if (cStep !== null && cStep >= 0) cVal += ' · 每步 ' + fmtStepMs(cStep);
        }
        metaRows += metaRow(cIt.label, cVal);
      }
      metaRows += metaRow('原始分', fmtPlainFixed(s.ratingRaw, 1));
      metaRows += metaRow('评分口径', '展示分 · 2026-12-01 基准');
    } else if (detailBoardList) {
      var mItems = game === 'mr' ? mrBoardRankItems(s) : tankBoardRankItems(s);
      for (var mi = 0; mi < mItems.length; mi++) {
        var mIt = mItems[mi];
        metaRows += metaRow(mIt.label, mIt.rank !== null ? '第 ' + mIt.rank + ' 名' : (mIt.text === '200+' ? '200 名以外' : '暂无排名'));
      }
    } else {
      metaRows += metaRow('榜单', rankSub + (s.rank !== null && s.rank !== undefined ? ' · 第 ' + s.rank + ' 名' : ' · 未上榜'));
    }
    if (isShared(s)) metaRows += metaRow('开源状态', '已开源 · 可查看和下载源码');
    else if (state.mode === 'mine' && s.editable) metaRows += metaRow('开源状态', '源码私有');
    if (s.id) {
      metaRows += metaRow('平均每局耗时', '<span class="selectable" data-detail-timing="game">—</span>');
      metaRows += metaRow('平均每步耗时', '<span class="selectable" data-detail-timing="step">—</span>');
    }
    metaRows += metaRow('提交时间', fmtTimeFull(s.created));
    if (s.id) metaRows += metaRow('策略 ID', '<span class="selectable">' + esc(s.id) + '</span>');

    var detailAuthorName = s.author || (state.user ? state.user.name : '');
    var downloadLabel = strategyDownloadLabelFor(game, s);
    var downloadBtn = downloadLabel
      ? '<button type="button" class="btn ghost small block detail-download-btn" data-act="download-strategy" data-game="' + esc(game) + '" data-id="' + esc(s.id) + '" data-name="' + esc(s.name || '') + '">' + ICONS.download + '<span>' + esc(trText(downloadLabel)) + '</span></button>'
      : '';
    var descText = (s.description || '').trim();
    var descHtml = descText
      ? '<div class="detail-desc" data-no-i18n>' + esc(descText) + '</div>'
      : '';
    var careerBtn = (s.author && !s.builtin && !s.origin)
      ? '<button type="button" class="btn ghost small block" data-act="career" data-game="' + esc(game) + '" data-id="' + esc(s.id) + '">查看作者主页</button>'
      : '';
    var webBtn = '<button type="button" class="btn ghost small block" data-act="web" data-web="' + esc(s.webPath) + '">在网站上查看 ' + esc(meta.short) + ' ↗</button>';
    var html =
      '<div class="sheet-head">' +
        '<div style="min-width:0">' +
          '<div class="detail-name" data-no-i18n>' + esc(s.name) + '</div>' +
          '<div class="detail-author">' +
            (detailAuthorName ? avatarSlotHtml(detailAuthorName, 'detail-avatar') : '') +
            '<span data-no-i18n>' + esc(detailAuthorName) + '</span> · <span>' + esc(meta.full) + '</span>' +
          '</div>' +
        '</div>' +
        '<button type="button" class="icon-btn sheet-close" data-act="close" aria-label="关闭">' + ICONS.close + '</button>' +
      '</div>' +
      '<div class="detail-hero">' +
        '<div class="detail-score">' +
          '<div class="lbl">' + esc(game === 'carbon' ? '展示分' : s.scoreLabel) + '</div>' +
          '<div class="val">' + (s.score === null ? '—' : (game === 'carbon' ? fmtPlainFixed(s.score, 1) : fmtFixed(s.score, 1))) + (s.sd !== null ? '<small>± ' + (game === 'carbon' ? fmtPlainFixed(s.sd, 1) : fmtFixed(s.sd, 1)) + '</small>' : '') + '</div>' +
          heroAlt +
        '</div>' +
        '<div class="detail-rankbox">' +
          '<div class="rk' + topCls + (s.rank === null || s.rank === undefined ? ' none' : '') + '">' + esc(rankTxt) + '</div>' +
          '<div class="rk-sub">' + esc(rankSub) + '</div>' +
        '</div>' +
      '</div>' +
      '<div class="detail-tags">' + tags + '</div>' +
      descHtml +
      '<div class="section-label">关键数据</div>' +
      '<div class="stat-grid">' + stats + '</div>' +
      '<button type="button" class="match-entry" data-act="matches" data-game="' + esc(game) + '" data-id="' + esc(s.id) + '">' +
        '<span class="match-entry-ico">' + ICONS.replay + '</span>' +
        '<span class="match-entry-txt"><b>对局回放 · 战术分析</b><small>查看最近对局，内置播放回放与关键数据拆解</small></span>' +
        '<span class="match-entry-arrow">' + ICONS.chev + '</span>' +
      '</button>' +
      boardRanks +
      tracks +
      '<div class="section-label">策略信息</div>' +
      '<div class="meta-list">' + metaRows + '</div>' +
      '<div class="detail-actions">' +
        downloadBtn +
        detailManageHtml(game, s) +
        '<div class="detail-links' + (careerBtn ? '' : ' single') + '">' +
          careerBtn +
          webBtn +
        '</div>' +
      '</div>';
    openSheet(html, game, 'detail');
    if (game === 'tanks') startTankRankStats(s);
    paintDetailTiming(game, s.id);
  }

/* ---------------- 对局回放 · 战术分析 ---------------- */
  var TANK_TYPE_NAMES = { cruiser: '巡航型', scout: '轻骑型', sniper: '狙击型', barrage: '弹幕型', heavy: '重装型', assault: '突击型' };

  function sameId(a, b) {
    return a !== null && a !== undefined && b !== null && b !== undefined && String(a) === String(b);
  }
  function matchInt(v) {
    var n = numOrNull(v);
    return n === null ? '—' : fmtInt(n);
  }
  function matchDurationSecText(v) {
    var n = numOrNull(v);
    if (n === null) return '—';
    if (n < 60) return fmtPlainFixed(n, 1) + ' 秒';
    var m = Math.floor(n / 60);
    return m + ' 分 ' + Math.round(n - m * 60) + ' 秒';
  }
  function tankTypeName(type) {
    if (!type) return '—';
    return TANK_TYPE_NAMES[type] || String(type);
  }
  function tankFinishLabel(reason) {
    var map = { last_survivor: '最后生还', elimination: '淘汰结束', timeout: '超时结束', time_limit: '超时结束', draw: '平局', platform_error: '平台错误' };
    return reason ? (map[reason] || String(reason)) : '—';
  }
  function tankCauseLabel(cause) {
    var map = { bullet: '被击毁', collision: '碰撞', zone: '安全区', storm: '风暴', timeout: '超时', self_destruct: '自毁', out_of_bounds: '出界' };
    return cause ? (map[cause] || String(cause)) : '被淘汰';
  }
  function deathCauseLabel(cause) {
    var map = { collision: '碰撞', storm: '风暴', zone: '安全区', bullet: '被击毁', carbon: '碳耗尽', unknown: '原因未知' };
    return cause ? (map[cause] || String(cause)) : '原因未知';
  }
  function mrEndReasonLabel(reason) {
    var map = { elimination: '消灭对手', stalemate: '僵局', draw: '平局', inactivity_draw: '消极平局', timeout: '超时', time_limit: '超时', max_cycles: '达到回合上限', platform_error: '平台错误' };
    return reason ? (map[reason] || String(reason)) : '—';
  }
  function compactNum(v) {
    var n = Number(v) || 0;
    if (Math.abs(n) >= 10000) return (n / 1000).toFixed(0) + 'k';
    if (Math.abs(n) >= 1000) return (n / 1000).toFixed(1) + 'k';
    return String(Math.round(n));
  }
  function defaultTankTrack(s) {
    var best = null, bestGames = -1;
    if (s && Array.isArray(s.subs)) {
      for (var i = 0; i < s.subs.length; i++) {
        var key = String(s.subs[i].key || '');
        if (key !== '2' && key !== '4' && key !== '6') continue;
        var games = Number(s.subs[i].games) || 0;
        if (games > bestGames) { best = key; bestGames = games; }
      }
    }
    return best || '2';
  }
  function tankTrackList(s) {
    var keys = [];
    if (s && Array.isArray(s.subs)) {
      for (var i = 0; i < s.subs.length; i++) {
        var key = String(s.subs[i].key || '');
        if ((key === '2' || key === '4' || key === '6') && keys.indexOf(key) < 0) keys.push(key);
      }
    }
    if (!keys.length) keys.push('2');
    keys.sort(function (a, b) { return Number(a) - Number(b); });
    return keys;
  }

  function carbonRatingFor(m, r, side) {
    var elo = (r && r.elo) || {};
    var before = numOrNull(elo[side + '_before']);
    var after = numOrNull(elo[side + '_after']);
    if (before === null) before = numOrNull(m['rating_' + side + '_before']);
    if (after === null) after = numOrNull(m['rating_' + side + '_after']);
    if (before === null || after === null) return null;
    return { before: before, after: after, delta: after - before };
  }
  function ratingShortText(rating) {
    if (!rating) return '评分未计入';
    return '评分 ' + fmtPlainFixed(rating.before, 1) + ' → ' + fmtPlainFixed(rating.after, 1) + ' (' + fmtPlainSigned(rating.delta, 1) + ')';
  }

  function carbonMatchEntries(m, sid) {
    var out = [];
    if (!m || !Array.isArray(m.result)) return out;
    var focus = sameId(m.a, sid) ? 'a' : (sameId(m.b, sid) ? 'b' : '');
    if (!focus) return out;
    var opp = focus === 'a' ? 'b' : 'a';
    var games = Array.isArray(m.matching_games) && m.matching_games.length ? m.matching_games : m.result.map(function (_, i) { return i + 1; });
    for (var i = 0; i < games.length; i++) {
      var no = Number(games[i]);
      var r = m.result[no - 1];
      if (!r) continue;
      var winner = r.winner;
      var outcome = (winner === 'a' || winner === 'b') ? (winner === focus ? 'win' : 'loss') : 'draw';
      out.push({
        game: 'carbon', match: m, gameNo: no, matchId: m.id, uid: String(m.id) + ':' + no,
        outcome: outcome,
        myName: focus === 'a' ? (m.name_a || '本策略') : (m.name_b || '本策略'),
        oppName: focus === 'a' ? (m.name_b || '对手') : (m.name_a || '对手'),
        myScore: r.scores ? numOrNull(r.scores[focus]) : null,
        oppScore: r.scores ? numOrNull(r.scores[opp]) : null,
        myRating: carbonRatingFor(m, r, focus),
        oppRating: carbonRatingFor(m, r, opp),
        steps: numOrNull(r.steps),
        duration: numOrNull(r.duration_seconds),
        resultEntry: r, dateTs: m.finished || m.created,
        replayAvailable: m.replay_available !== 0 && m.replay_available !== false && !(r.statuses && r.statuses[focus] && r.statuses[focus] !== 'DONE')
      });
    }
    return out;
  }

  function tankMatchEntry(m, sid) {
    if (!m || !m.result) return null;
    var parts = Array.isArray(m.participants) ? m.participants : [];
    var standings = Array.isArray(m.result.standings) ? m.result.standings : [];
    var focus = null;
    for (var i = 0; i < standings.length; i++) if (sameId(standings[i].id, sid)) { focus = standings[i]; break; }
    if (!focus) return null;
    var total = standings.length || parts.length || (Number(m.track) || 2);
    var rank = numOrNull(focus.rank);
    var outcome = (sameId(m.result.winnerId, sid) || rank === 1) ? 'win' : 'loss';
    var myName = focus.name || '本策略';
    var opps = [];
    for (var j = 0; j < standings.length; j++) {
      if (!sameId(standings[j].id, sid)) opps.push(standings[j].name || '选手');
    }
    if (!opps.length) {
      for (var k = 0; k < parts.length; k++) {
        if (!sameId(parts[k].id, sid)) opps.push(parts[k].name || '选手');
      }
    }
    var rating = null;
    if (focus.ratingBefore !== null && focus.ratingBefore !== undefined && focus.ratingAfter !== null && focus.ratingAfter !== undefined) {
      rating = { before: Number(focus.ratingBefore), after: Number(focus.ratingAfter), delta: numOrNull(focus.ratingDelta) };
      if (rating.delta === null) rating.delta = rating.after - rating.before;
    }
    return {
      game: 'tanks', match: m, gameNo: 1, matchId: m.id, uid: String(m.id) + ':1',
      outcome: outcome, rank: rank, total: total, standing: focus,
      myName: myName, oppNames: opps.join('、') || '其他选手', oppCount: Math.max(0, total - 1),
      myRating: rating,
      duration: numOrNull(m.result.time), dateTs: m.finished || m.started || m.created,
      replayAvailable: m.replay_available !== false && m.replay_available !== 0 && m.state !== 'running' && m.result.finishReason !== 'platform_error'
    };
  }

  function mrMatchEntry(m, sid) {
    if (!m || !m.result) return null;
    var focusIsA = sameId(m.a, sid);
    var focusIsB = sameId(m.b, sid);
    if (!focusIsA && !focusIsB) return null;
    var myName = focusIsA ? (m.blue || '本策略') : (m.red || '本策略');
    var oppName = focusIsA ? (m.red || '对手') : (m.blue || '对手');
    var winner = m.result.winner;
    var mySeat = focusIsA ? 0 : 1;
    var outcome = (winner === 0 || winner === 1) ? (winner === mySeat ? 'win' : 'loss') : 'draw';
    var before = numOrNull(focusIsA ? m.rating_a_before : m.rating_b_before);
    var after = numOrNull(focusIsA ? m.rating_a_after : m.rating_b_after);
    var rating = (before !== null && after !== null) ? { before: before, after: after, delta: after - before } : null;
    return {
      game: 'mr', match: m, gameNo: 1, matchId: m.id, uid: String(m.id) + ':1',
      outcome: outcome, focusIsA: focusIsA, mySeat: mySeat,
      myName: myName, oppName: oppName, myRating: rating,
      duration: numOrNull(m.result.elapsedSeconds),
      dateTs: m.finished || m.started || m.created,
      replayAvailable: m.state !== 'running' && m.replay_available !== false && m.replay_available !== 0 && m.result.endReason !== 'platform_error'
    };
  }

  function buildMatchEntries(game, data, sid) {
    var rows = (data && Array.isArray(data.matches)) ? data.matches : [];
    var out = [];
    var ms = matchState;
    for (var i = 0; i < rows.length; i++) {
      var m = rows[i];
      if (!m || !m.result) continue;
      if (game === 'carbon') {
        out = out.concat(carbonMatchEntries(m, sid));
      } else if (game === 'tanks') {
        if (ms && m.track !== undefined && m.track !== null && String(m.track) !== String(ms.track)) continue;
        var te = tankMatchEntry(m, sid);
        if (te) out.push(te);
      } else {
        var me = mrMatchEntry(m, sid);
        if (me) out.push(me);
      }
    }
    return out;
  }

  function matchListPath(ms) {
    var path;
    if (ms.game === 'carbon') {
      path = '/api/matches?strategy=' + encodeURIComponent(ms.sid);
      if (ms.outcome !== 'all') path += '&outcome=' + encodeURIComponent(ms.outcome);
      if (ms.next !== null && ms.next !== undefined && ms.next !== '') path += '&before=' + encodeURIComponent(ms.next);
    } else if (ms.game === 'tanks') {
      path = '/api/tanks/matches?size=' + encodeURIComponent(ms.track) + '&strategy=' + encodeURIComponent(ms.sid);
      if (ms.outcome !== 'all') path += '&outcome=' + encodeURIComponent(ms.outcome);
      if (ms.next !== null && ms.next !== undefined && ms.next !== '') path += '&before=' + encodeURIComponent(ms.next);
    } else {
      path = '/api/microrts/matches?strategy=' + encodeURIComponent(ms.sid);
      if (ms.outcome !== 'all') path += '&outcome=' + encodeURIComponent(ms.outcome);
      if (ms.next !== null && ms.next !== undefined && ms.next !== '') path += '&offset=' + encodeURIComponent(ms.next);
    }
    return path;
  }

  function openMatchesSheet(game, sid) {
    var s = findStrategy(game, sid);
    if (!s) { toast('策略不存在或已刷新，请重试'); return; }
    matchSeq++;
    analysisSeq++;
    openDetailRef = null;
    matchState = {
      game: game, sid: String(sid), name: s.name || '', view: 'list',
      outcome: 'all',
      track: game === 'tanks' ? defaultTankTrack(s) : '',
      tracks: game === 'tanks' ? tankTrackList(s) : null,
      entries: [], next: null, loading: false, loaded: false, error: null,
      loadSeq: 0, current: null,
      analysisLoading: false, analysisError: null, analysis: null
    };
    paintMatchesSheet();
    loadMatches(true);
  }

  function matchOutcomeLabel(game, outcome) {
    if (game === 'tanks') return outcome === 'win' ? '夺冠' : '未夺冠';
    if (outcome === 'win') return '获胜';
    if (outcome === 'loss') return '落败';
    return '平局';
  }

  function matchCardHtml(entry, index) {
    var game = entry.game;
    var badgeCls = entry.outcome === 'win' ? 'win' : (entry.outcome === 'draw' ? 'draw' : 'loss');
    var badgeText = game === 'tanks'
      ? (entry.outcome === 'win' ? '夺冠' : ('第 ' + (entry.rank === null ? '—' : entry.rank) + ' 名'))
      : matchOutcomeLabel(game, entry.outcome);
    var top = '', pair = '', meta = '';
    if (game === 'carbon') {
      var r = entry.resultEntry;
      top = '<span class="match-time">' + esc(fmtTimeShort(entry.dateTs)) + '</span><span>第 ' + entry.gameNo + ' 局</span>' +
        (entry.steps !== null ? '<span>' + matchInt(entry.steps) + ' 回合</span>' : '') +
        (entry.duration !== null ? '<span>' + esc(matchDurationSecText(entry.duration)) + '</span>' : '');
      var myScoreCls = entry.outcome === 'win' ? ' class="win"' : '';
      pair = '<div class="match-side ours"><small>本策略</small><b data-no-i18n>' + esc(entry.myName) + '</b></div>' +
        '<div class="match-score"><b' + myScoreCls + '>' + (entry.myScore === null ? '—' : fmtFixed(entry.myScore, 1)) + '</b><span class="mid">:</span><b>' + (entry.oppScore === null ? '—' : fmtFixed(entry.oppScore, 1)) + '</b></div>' +
        '<div class="match-side right"><small>对手</small><b data-no-i18n>' + esc(entry.oppName) + '</b></div>';
      var bits = [];
      if (entry.myRating) bits.push('评分 ' + fmtPlainFixed(entry.myRating.before, 1) + ' → ' + fmtPlainFixed(entry.myRating.after, 1) + ' (' + fmtPlainSigned(entry.myRating.delta, 1) + ')');
      meta = bits.join(' · ');
    } else if (game === 'tanks') {
      var tm = entry.match;
      top = '<span class="match-time">' + esc(fmtTimeShort(entry.dateTs)) + '</span><span>' + (numOrNull(tm.track) || 2) + ' 人混战</span>' +
        (entry.duration !== null ? '<span>' + esc(matchDurationSecText(entry.duration)) + '</span>' : '');
      pair = '<div class="match-side ours"><small>本策略</small><b data-no-i18n>' + esc(entry.myName) + '</b></div>' +
        '<div class="match-score"><b' + (entry.outcome === 'win' ? ' class="win"' : '') + '>#' + (entry.rank === null ? '—' : entry.rank) + '</b><span class="mid">/</span><b>' + esc(String(entry.total)) + '</b></div>' +
        '<div class="match-side right"><small>其他选手</small><b data-no-i18n>' + esc(entry.oppNames) + '</b></div>';
      var tbits = [];
      if (entry.standing) tbits.push(tankTypeName(entry.standing.tankType));
      if (entry.myRating) tbits.push('评分 ' + fmtPlainFixed(entry.myRating.before, 1) + ' → ' + fmtPlainFixed(entry.myRating.after, 1) + ' (' + fmtPlainSigned(entry.myRating.delta, 1) + ')');
      meta = tbits.join(' · ');
    } else {
      var mm = entry.match;
      var mr = mm.result;
      top = '<span class="match-time">' + esc(fmtTimeShort(entry.dateTs)) + '</span><span data-no-i18n>' + esc(mm.map || '地图') + '</span>' +
        (entry.duration !== null ? '<span>' + esc(matchDurationSecText(entry.duration)) + '</span>' : '');
      pair = '<div class="match-side ours"><small>本策略</small><b data-no-i18n>' + esc(entry.myName) + '</b></div>' +
        '<div class="match-score"><b' + (entry.outcome === 'win' ? ' class="win"' : '') + '>' + esc(matchOutcomeLabel(game, entry.outcome)) + '</b></div>' +
        '<div class="match-side right"><small>对手</small><b data-no-i18n>' + esc(entry.oppName) + '</b></div>';
      var mbits = [];
      if (mr && mr.endReason) mbits.push('结束：' + mrEndReasonLabel(mr.endReason));
      if (entry.myRating) mbits.push('评分 ' + fmtPlainFixed(entry.myRating.before, 1) + ' → ' + fmtPlainFixed(entry.myRating.after, 1) + ' (' + fmtPlainSigned(entry.myRating.delta, 1) + ')');
      else if (mm.rating_excluded) mbits.push('评分未计入');
      meta = mbits.join(' · ');
    }
    var replayBtn;
    if (entry.replayAvailable) {
      replayBtn = '<button type="button" class="btn primary small" data-act="replay" data-index="' + index + '">▶ 看回放</button>';
    } else {
      replayBtn = '<button type="button" class="btn primary small" disabled>暂无回放</button>';
    }
    return '<div class="match-card" data-match-uid="' + esc(entry.uid) + '">' +
      '<div class="match-card-top">' + top + '<span class="match-badge ' + badgeCls + '">' + esc(badgeText) + '</span></div>' +
      '<div class="match-pair">' + pair + '</div>' +
      (meta ? '<div class="match-meta">' + esc(meta) + '</div>' : '') +
      '<div class="match-actions">' +
        '<button type="button" class="btn ghost small" data-act="match-analyze" data-index="' + index + '">' + ICONS.chart + '<span>战术分析</span></button>' +
        replayBtn +
      '</div>' +
    '</div>';
  }

  function matchListBodyHtml() {
    var ms = matchState;
    if (!ms) return '';
    if (ms.loading && !ms.entries.length) {
      return '<div class="fn-loading"><span class="fn-spin"></span>正在读取对局…</div>';
    }
    if (ms.error && !ms.entries.length) {
      return '<div class="fn-state"><h3>对局读取失败</h3><p>' + esc(ms.error) + '</p><button type="button" class="btn ghost small" data-match-retry>重新加载</button></div>';
    }
    if (!ms.entries.length) {
      var emptyText = ms.outcome === 'all' ? '还没有可查看的对局' : '该筛选条件下没有对局';
      if (ms.game === 'tanks' && ms.tracks && ms.tracks.length > 1) emptyText += '，可切换其他赛道看看';
      return '<div class="fn-empty">' + esc(emptyText) + '</div>';
    }
    var html = '';
    for (var i = 0; i < ms.entries.length; i++) html += matchCardHtml(ms.entries[i], i);
    if (ms.error) {
      html += '<div class="an-note">加载更多失败：' + esc(ms.error) + '</div>';
    }
    if (ms.next !== null && ms.next !== undefined && ms.next !== '') {
      html += '<button type="button" class="btn ghost small block match-load-more" data-match-more' + (ms.loading ? ' disabled' : '') + '>' + (ms.loading ? '加载中…' : '加载更多') + '</button>';
    }
    return html;
  }

  function updateMatchListBody() {
    if (!matchState) return;
    var el = $('matchListBody');
    if (!el) return;
    el.innerHTML = matchListBodyHtml();
    if (needsLocalize()) localizeNode(el);
  }

  function paintMatchesSheet() {
    var ms = matchState;
    if (!ms) return;
    var meta = GAME_META[ms.game];
    var isTank = ms.game === 'tanks';
    var outcomes = [{ key: 'all', label: '全部' }];
    if (isTank) {
      outcomes.push({ key: 'win', label: '夺冠' });
      outcomes.push({ key: 'loss', label: '未夺冠' });
    } else {
      outcomes.push({ key: 'win', label: '获胜' });
      outcomes.push({ key: 'loss', label: '落败' });
      outcomes.push({ key: 'draw', label: '平局' });
    }
    var tabs = '';
    for (var i = 0; i < outcomes.length; i++) {
      tabs += '<button type="button" data-match-outcome="' + outcomes[i].key + '" aria-pressed="' + (ms.outcome === outcomes[i].key ? 'true' : 'false') + '">' + outcomes[i].label + '</button>';
    }
    var trackHtml = '';
    if (isTank && ms.tracks && ms.tracks.length > 1) {
      var th = '';
      for (var j = 0; j < ms.tracks.length; j++) {
        th += '<button type="button" data-match-track="' + esc(ms.tracks[j]) + '" aria-pressed="' + (ms.track === ms.tracks[j] ? 'true' : 'false') + '">' + esc(ms.tracks[j]) + ' 人</button>';
      }
      trackHtml = '<div class="fn-tabs match-track-tabs" role="group" aria-label="按赛道筛选">' + th + '</div>';
    }
    var html =
      '<div class="match-screen">' +
        '<div class="sheet-head match-head">' +
          '<button type="button" class="icon-btn match-back-btn" data-act="matches-back" aria-label="返回策略">' + ICONS.arrowLeft + '</button>' +
          '<div class="match-head-main">' +
            '<h2>对局回放 · 分析</h2>' +
            '<div class="sub"><span data-no-i18n>' + esc(ms.name) + '</span> · ' + esc(meta.full) + '</div>' +
          '</div>' +
          '<button type="button" class="icon-btn sheet-close" data-act="close" aria-label="关闭">' + ICONS.close + '</button>' +
        '</div>' +
        '<div class="fn-tabs match-outcome-tabs" role="group" aria-label="按结果筛选">' + tabs + '</div>' +
        trackHtml +
        '<div id="matchListBody" class="match-list-body">' + matchListBodyHtml() + '</div>' +
      '</div>';
    openSheet(html, ms.game, 'matches');
  }

  function loadMatches(reset) {
    var ms = matchState;
    if (!ms) return;
    if (!reset && ms.loading) return;
    if (reset) {
      ms.entries = [];
      ms.next = null;
      ms.error = null;
      ms.loaded = false;
    }
    ms.loading = true;
    ms.error = null;
    var seq = ++ms.loadSeq;
    if (ms.view === 'list') updateMatchListBody();
    var path = matchListPath(ms);
    api('GET', path).then(function (data) {
      if (matchState !== ms || ms.loadSeq !== seq) return;
      var fresh = buildMatchEntries(ms.game, data, ms.sid);
      var seen = {};
      for (var i = 0; i < ms.entries.length; i++) seen[ms.entries[i].uid] = 1;
      for (var j = 0; j < fresh.length; j++) {
        if (seen[fresh[j].uid]) continue;
        seen[fresh[j].uid] = 1;
        ms.entries.push(fresh[j]);
      }
      var nextVal = ms.game === 'mr' ? (data ? data.next_offset : null) : (data ? data.next_before : null);
      if (nextVal !== null && nextVal !== undefined && nextVal !== '' && nextVal !== ms.next) ms.next = nextVal;
      else ms.next = null;
      ms.loaded = true;
      ms.loading = false;
      if (ms.view === 'list') updateMatchListBody();
    }, function (err) {
      if (matchState !== ms || ms.loadSeq !== seq) return;
      ms.loading = false;
      ms.error = (err && err.message) ? err.message : '读取对局失败';
      if (ms.view === 'list') updateMatchListBody();
    });
  }

  function reloadMatchesForFilter() {
    var ms = matchState;
    if (!ms) return;
    ms.next = null;
    ms.entries = [];
    ms.error = null;
    ms.loading = false;
    ms.loadSeq++;
    paintMatchesSheet();
    loadMatches(true);
  }

  function openMatchAnalysis(index) {
    var ms = matchState;
    if (!ms || !ms.entries[index]) return;
    var entry = ms.entries[index];
    ms.current = entry;
    ms.view = 'analysis';
    ms.analysis = null;
    ms.analysisError = null;
    ms.analysisLoading = entry.game === 'carbon';
    var seq = ++analysisSeq;
    paintAnalysisSheet();
    if (entry.game === 'carbon') loadCarbonSummary(entry, seq);
  }

  function backToMatchList() {
    var ms = matchState;
    if (!ms) return;
    analysisSeq++;
    ms.view = 'list';
    ms.current = null;
    ms.analysis = null;
    ms.analysisError = null;
    ms.analysisLoading = false;
    paintMatchesSheet();
  }

  function loadCarbonSummary(entry, seq) {
    var path = '/api/summary/' + encodeURIComponent(entry.matchId) + '/' + entry.gameNo;
    api('GET', path).then(function (data) {
      if (!matchState || matchState.view !== 'analysis' || matchState.current !== entry || seq !== analysisSeq) return;
      matchState.analysisLoading = false;
      matchState.analysis = data;
      paintAnalysisSheet();
    }, function (err) {
      if (!matchState || matchState.view !== 'analysis' || matchState.current !== entry || seq !== analysisSeq) return;
      matchState.analysisLoading = false;
      matchState.analysisError = (err && err.message) ? err.message : '读取分析数据失败';
      paintAnalysisSheet();
    });
  }

  function paintAnalysisSheet() {
    var ms = matchState;
    if (!ms || !ms.current) return;
    var entry = ms.current;
    var meta = GAME_META[ms.game];
    var body = '';
    if (entry.game === 'carbon') {
      if (ms.analysisLoading) body = '<div class="fn-loading"><span class="fn-spin"></span>正在分析对局数据…</div>';
      else if (ms.analysisError) body = carbonFallbackAnalysisHtml(entry, ms.analysisError);
      else if (ms.analysis) body = carbonAnalysisHtml(entry, ms.analysis);
      else body = carbonFallbackAnalysisHtml(entry, '暂无分析数据');
    } else if (entry.game === 'tanks') {
      body = tankAnalysisHtml(entry);
    } else {
      body = mrAnalysisHtml(entry);
    }
    var html =
      '<div class="match-screen">' +
        '<div class="sheet-head match-head">' +
          '<button type="button" class="icon-btn match-back-btn" data-act="match-back-list" aria-label="返回对局列表">' + ICONS.arrowLeft + '</button>' +
          '<div class="match-head-main">' +
            '<h2>战术分析</h2>' +
            '<div class="sub"><span data-no-i18n>' + esc(ms.name) + '</span> · ' + esc(meta.full) + ' · ' + esc(fmtTimeShort(entry.dateTs)) + '</div>' +
          '</div>' +
          '<button type="button" class="icon-btn sheet-close" data-act="close" aria-label="关闭">' + ICONS.close + '</button>' +
        '</div>' +
        body +
      '</div>';
    openSheet(html, ms.game, 'analysis');
  }

  function officialReplayUrl(game, matchId, gameNo, step) {
    var base = 'https://117.72.210.134';
    var n = numOrNull(step);
    var stepQ = (n !== null && n > 0) ? ('&step=' + Math.floor(n)) : '';
    if (game === 'carbon') {
      return base + '/replay/' + encodeURIComponent(matchId) + '/' + encodeURIComponent(gameNo || 1) + '?classic=1&layout=studio-20261208' + stepQ;
    }
    if (game === 'tanks') {
      return base + '/tanks/?watch=' + encodeURIComponent(matchId) + ((n !== null && n > 0) ? ('&step=' + Math.floor(n)) : '');
    }
    return base + '/microrts/replay/' + encodeURIComponent(matchId) + ((n !== null && n > 0) ? ('?step=' + Math.floor(n)) : '');
  }

  function openReplayForEntry(entry, step) {
    if (!entry) return;
    var st = numOrNull(step);
    if (st === null || st < 0) st = 0;
    if (window.Native && typeof window.Native.openReplay === 'function') {
      try {
        window.Native.openReplay(entry.game, entry.matchId, entry.gameNo || 1, Math.floor(st));
        return;
      } catch (e) { /* 回退到浏览器打开 */ }
    }
    var url = officialReplayUrl(entry.game, entry.matchId, entry.gameNo || 1, st);
    if (window.Native && typeof window.Native.openUrl === 'function') {
      window.Native.openUrl(url);
      toast('已在新页面打开回放');
    } else if (window.open) {
      try { window.open(url, '_blank'); } catch (e2) { toast(url); }
    } else {
      toast('回放地址：' + url);
    }
  }

  function replayButtonHtml(entry, step, label, cls) {
    if (!entry.replayAvailable) {
      return '<button type="button" class="btn ' + (cls || 'primary') + ' small block" disabled>本局暂无回放</button>';
    }
    var attr = ' data-act="replay-current" data-step="' + (Number(step) || 0) + '"';
    return '<button type="button" class="btn ' + (cls || 'primary') + ' small block"' + attr + '>' + (label || '▶ 从头观看回放') + '</button>';
  }

  function carbonHeroHtml(entry, hasDetail) {
    var m = entry.match, r = entry.resultEntry;
    var focusSide = sameId(m.a, matchState.sid) ? 'a' : 'b';
    var oppSide = focusSide === 'a' ? 'b' : 'a';
    var outcome = (r.winner === 'a' || r.winner === 'b') ? (r.winner === focusSide ? 'win' : 'loss') : 'draw';
    var outcomeText = outcome === 'win' ? '本策略获胜' : (outcome === 'loss' ? '本策略落败' : '平局');
    var bits = [];
    bits.push('第 ' + entry.gameNo + ' 局');
    if (entry.steps !== null) bits.push(matchInt(entry.steps) + ' 回合');
    if (entry.duration !== null) bits.push(matchDurationSecText(entry.duration));
    bits.push(fmtTimeShort(entry.dateTs));
    var myRating = carbonRatingFor(m, r, focusSide);
    var oppRating = carbonRatingFor(m, r, oppSide);
    return '<div class="an-hero">' +
      '<div class="an-hero-top"><span class="tag">Carbon 捕碳</span><span class="an-outcome ' + outcome + '">' + esc(outcomeText) + '</span></div>' +
      '<div class="an-scoreline">' +
        '<div class="an-team ours"><small>本策略</small><b data-no-i18n>' + esc(entry.myName) + '</b><strong>' + (entry.myScore === null ? '—' : fmtFixed(entry.myScore, 1)) + '</strong><small>' + esc(ratingShortText(myRating)) + '</small></div>' +
        '<div class="an-vs">VS</div>' +
        '<div class="an-team opp"><small>对手</small><b data-no-i18n>' + esc(entry.oppName) + '</b><strong>' + (entry.oppScore === null ? '—' : fmtFixed(entry.oppScore, 1)) + '</strong><small>' + esc(ratingShortText(oppRating)) + '</small></div>' +
      '</div>' +
      '<div class="an-facts">' + esc(bits.join(' · ')) + '</div>' +
      replayButtonHtml(entry, 0, '▶ 从头观看回放', 'primary') +
    '</div>';
  }

  function carbonTimingTableHtml(entry) {
    var m = entry.match, r = entry.resultEntry;
    var focusSide = sameId(m.a, matchState.sid) ? 'a' : 'b';
    var oppSide = focusSide === 'a' ? 'b' : 'a';
    var at = (r && r.action_timing) || {};
    var f = at[focusSide] || {}, o = at[oppSide] || {};
    function avg(x) {
      var calls = numOrNull(x.calls), total = numOrNull(x.total_seconds);
      if (calls === null || total === null || calls <= 0) return null;
      return total * 1000 / calls;
    }
    function totalMs(x) { var t = numOrNull(x.total_seconds); return t === null ? null : t * 1000; }
    var fAvg = avg(f), oAvg = avg(o), fTotal = totalMs(f), oTotal = totalMs(o);
    return '<div class="an-table">' +
      '<div class="an-tr head"><span>行动耗时</span><span>本策略</span><span>对手</span></div>' +
      '<div class="an-tr"><span>决策调用</span><span>' + matchInt(f.calls) + '</span><span>' + matchInt(o.calls) + '</span></div>' +
      '<div class="an-tr"><span>总耗时</span><span>' + (fTotal === null ? '—' : esc(fmtDurationMs(fTotal))) + '</span><span>' + (oTotal === null ? '—' : esc(fmtDurationMs(oTotal))) + '</span></div>' +
      '<div class="an-tr"><span>平均每次</span><span>' + (fAvg === null ? '—' : esc(fmtDurationMs(fAvg))) + '</span><span>' + (oAvg === null ? '—' : esc(fmtDurationMs(oAvg))) + '</span></div>' +
    '</div>';
  }

  function carbonFallbackAnalysisHtml(entry, msg) {
    return '<div class="an-stack">' +
      carbonHeroHtml(entry) +
      '<div class="an-fallback">详细过程数据暂不可用：' + esc(msg) + '。以上为对局结算信息，仍可观看回放。</div>' +
      '<div class="an-card">' +
        '<div class="an-card-head"><h3>结算摘要</h3><span>来自对局列表</span></div>' +
        carbonTimingTableHtml(entry) +
      '</div>' +
    '</div>';
  }

  function carbonChartSvg(points, keyStep) {
    if (!points || points.length < 2) return '';
    var W = 320, H = 150, L = 34, R = 8, T = 10, B = 22;
    var maxV = 0, maxStep = 0;
    for (var i = 0; i < points.length; i++) {
      if (points[i].ours > maxV) maxV = points[i].ours;
      if (points[i].opp > maxV) maxV = points[i].opp;
      if (points[i].step > maxStep) maxStep = points[i].step;
    }
    if (!(maxV > 0)) maxV = 1;
    if (!(maxStep > 0)) maxStep = 1;
    function px(s) { return L + (W - L - R) * (s / maxStep); }
    function py(v) { return T + (H - T - B) * (1 - (v / maxV)); }
    var ptsO = [], ptsP = [];
    for (var j = 0; j < points.length; j++) {
      ptsO.push(px(points[j].step).toFixed(1) + ',' + py(points[j].ours).toFixed(1));
      ptsP.push(px(points[j].step).toFixed(1) + ',' + py(points[j].opp).toFixed(1));
    }
    var grid = '';
    for (var g = 0; g <= 2; g++) {
      var gv = maxV * g / 2;
      var gy = py(gv).toFixed(1);
      grid += '<line class="an-grid" x1="' + L + '" y1="' + gy + '" x2="' + (W - R) + '" y2="' + gy + '"/>' +
        '<text class="an-axis" x="' + (L - 4) + '" y="' + (Number(gy) + 3).toFixed(1) + '" text-anchor="end">' + esc(compactNum(gv)) + '</text>';
    }
    grid += '<text class="an-axis" x="' + L + '" y="' + (H - 4) + '">0</text>' +
      '<text class="an-axis" x="' + (W - R) + '" y="' + (H - 4) + '" text-anchor="end">' + esc(fmtInt(maxStep)) + '</text>';
    var marker = '';
    var mk = numOrNull(keyStep);
    if (mk !== null && mk > 0 && mk <= maxStep) {
      var mx = px(mk).toFixed(1);
      marker = '<line class="an-marker" x1="' + mx + '" y1="' + T + '" x2="' + mx + '" y2="' + (H - B) + '"/>';
    }
    return '<svg class="an-chart" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="资金走势">' +
      grid + marker +
      '<polyline class="an-line opp" points="' + ptsP.join(' ') + '"/>' +
      '<polyline class="an-line ours" points="' + ptsO.join(' ') + '"/>' +
    '</svg>';
  }

  function carbonAnalysisHtml(entry, summary) {
    var m = entry.match, r = entry.resultEntry;
    var focusSide = sameId(m.a, matchState.sid) ? 'a' : 'b';
    var oppSide = focusSide === 'a' ? 'b' : 'a';
    var meta = (summary && summary.metadata) || {};
    var order = (summary && meta.order) || r.order || ['a', 'b'];
    if (!Array.isArray(order) || order.length < 2) order = ['a', 'b'];
    var focusIdx = order.indexOf(focusSide);
    if (focusIdx < 0) focusIdx = 0;
    var oppIdx = order.indexOf(oppSide);
    if (oppIdx < 0 || oppIdx === focusIdx) oppIdx = focusIdx === 0 ? 1 : 0;
    var samples = (summary && Array.isArray(summary.samples)) ? summary.samples : [];
    var events = (summary && Array.isArray(summary.events)) ? summary.events : [];
    var sideNames = [order[0] === 'a' ? entry.myName : entry.oppName, order[1] === 'a' ? entry.myName : entry.oppName];
    var sideOurs = [order[0] === focusSide, order[1] === focusSide];

    function sideState(idx) {
      var st = { cash: null, carried: null, collectors: 0, planters: 0, trees: 0, maxCollectors: 0, maxPlanters: 0, maxTrees: 0 };
      for (var i = 0; i < samples.length; i++) {
        var p = samples[i][1 + idx];
        if (!Array.isArray(p)) continue;
        st.cash = numOrNull(p[0]);
        st.collectors = numOrNull(p[1]) || 0;
        st.planters = numOrNull(p[2]) || 0;
        st.trees = numOrNull(p[3]) || 0;
        st.carried = numOrNull(p[4]);
        if (st.collectors > st.maxCollectors) st.maxCollectors = st.collectors;
        if (st.planters > st.maxPlanters) st.maxPlanters = st.planters;
        if (st.trees > st.maxTrees) st.maxTrees = st.trees;
      }
      return st;
    }
    var stFocus = sideState(focusIdx);
    var stOpp = sideState(oppIdx);

    var counts = {
      depositCount: [0, 0], depositTotal: [0, 0], deathCount: [0, 0], causeCount: [{}, {}],
      recruitCollector: [0, 0], recruitPlanter: [0, 0], plant: [0, 0], seize: [0, 0]
    };
    var topDeposits = [], rawTimeline = [], seizeSeen = 0, plantSeen = [0, 0], deathSeen = 0;
    function addCause(idx, cause) {
      var label = deathCauseLabel(cause);
      counts.causeCount[idx][label] = (counts.causeCount[idx][label] || 0) + 1;
    }
    for (var ei = 0; ei < events.length; ei++) {
      var e = events[ei];
      if (!Array.isArray(e) || e.length < 3) continue;
      var step = numOrNull(e[0]) || 0;
      var kind = e[1];
      var side = numOrNull(e[2]);
      if (side !== 0 && side !== 1) continue;
      var nm = sideNames[side] || '选手';
      if (kind === 'deposit') {
        var amt = numOrNull(e[3]) || 0;
        var credit = (e.length > 5 && (e[5] === 0 || e[5] === 1)) ? e[5] : side;
        counts.depositCount[credit]++;
        counts.depositTotal[credit] += amt;
        topDeposits.push({ step: step, side: credit, amount: amt });
      } else if (kind === 'death') {
        counts.deathCount[side]++;
        var cause = e[6] || 'unknown';
        addCause(side, cause);
        if (deathSeen < 10) {
          deathSeen++;
          rawTimeline.push({ step: step, side: side, html: '<b data-no-i18n>' + esc(nm) + '</b> 的' + esc(e[3] === 'collector' ? '采集员' : (e[3] === 'planter' ? '种植员' : String(e[3] || '单位'))) + esc(deathCauseLabel(cause)) + '阵亡' });
        }
      } else if (kind === 'recruit') {
        if (e[3] === 'collector') counts.recruitCollector[side]++;
        else if (e[3] === 'planter') counts.recruitPlanter[side]++;
      } else if (kind === 'plant') {
        counts.plant[side]++;
        if (plantSeen[side] < 3) {
          plantSeen[side]++;
          rawTimeline.push({ step: step, side: side, html: '<b data-no-i18n>' + esc(nm) + '</b> 种下一棵碳树' });
        }
      } else if (kind === 'seize') {
        counts.seize[side]++;
        if (seizeSeen < 5) {
          seizeSeen++;
          rawTimeline.push({ step: step, side: side, html: '<b data-no-i18n>' + esc(nm) + '</b> 夺取一处地块' });
        }
      }
    }
    topDeposits.sort(function (a, b) { return b.amount - a.amount; });
    for (var ti = 0; ti < topDeposits.length && ti < 3; ti++) {
      var td = topDeposits[ti];
      rawTimeline.push({ step: td.step, side: td.side, html: '<b data-no-i18n>' + esc(sideNames[td.side] || '选手') + '</b> 单次回收 <b>+' + esc(fmtFixed(td.amount, 1)) + '</b> 碳' });
    }
    rawTimeline.sort(function (a, b) { return a.step - b.step; });
    var timeline = rawTimeline.slice(0, 16);

    var swing = null, chartPoints = [];
    var prevDiff = null, prevStep = null;
    for (var si = 0; si < samples.length; si++) {
      var smp = samples[si];
      if (!Array.isArray(smp)) continue;
      var ps = smp[1 + focusIdx], po = smp[1 + oppIdx];
      if (!Array.isArray(ps) || !Array.isArray(po)) continue;
      var stepNo = numOrNull(smp[0]) || 0;
      var fCash = numOrNull(ps[0]), oCash = numOrNull(po[0]);
      if (fCash === null || oCash === null) continue;
      chartPoints.push({ step: stepNo, ours: fCash, opp: oCash });
      var diff = fCash - oCash;
      if (prevDiff !== null) {
        var change = diff - prevDiff;
        if (!swing || Math.abs(change) > Math.abs(swing.change)) {
          swing = { fromStep: prevStep, step: stepNo, before: prevDiff, after: diff, change: change };
        }
      }
      prevDiff = diff;
      prevStep = stepNo;
    }

    function trow(label, a, b) {
      return '<div class="an-tr"><span>' + esc(label) + '</span><span>' + a + '</span><span>' + b + '</span></div>';
    }
    function ntext(v, digits) { return v === null || v === undefined ? '—' : fmtFixed(v, digits); }
    function causeText(idx) {
      var obj = counts.causeCount[idx], parts = [];
      for (var k in obj) if (Object.prototype.hasOwnProperty.call(obj, k)) parts.push(k + ' ' + obj[k] + ' 次');
      return parts.length ? parts.join('、') : '—';
    }

    var chartHtml = carbonChartSvg(chartPoints, swing ? swing.step : null);
    var swingHtml = '';
    if (swing) {
      swingHtml = '<div class="an-swing"><b>第 ' + fmtInt(swing.step) + ' 回合</b>' +
        '<span>资金差（本策略 − 对手）从 ' + esc(fmtSigned(swing.before, 1)) + ' 变为 ' + esc(fmtSigned(swing.after, 1)) + '，单段变化 ' + esc(fmtSigned(swing.change, 1)) + '</span>' +
        '<span>可从这里切进回放，观察双方采集与回收节奏。</span></div>' +
        replayButtonHtml(entry, swing.step, '▶ 从第 ' + fmtInt(swing.step) + ' 回合看回放', 'ghost');
    } else {
      swingHtml = '<div class="an-note">采样点不足，暂时无法计算资金转折。</div>';
    }
    var timelineHtml = '';
    if (timeline.length) {
      timelineHtml = '<div class="an-events">';
      for (var li = 0; li < timeline.length; li++) {
        var item = timeline[li];
        timelineHtml += '<div class="an-event">' +
          '<span class="an-event-step">#' + fmtInt(item.step) + '</span>' +
          '<span class="an-event-text">' + item.html + '</span>' +
          (entry.replayAvailable ? '<button type="button" data-act="replay-current" data-step="' + Math.floor(item.step) + '">看该步</button>' : '') +
        '</div>';
      }
      timelineHtml += '</div>';
    } else {
      timelineHtml = '<div class="an-note">本局没有可展示的关键事件。</div>';
    }
    var incomplete = (summary && (summary.complete === false || (summary.next_events_offset !== null && summary.next_events_offset !== undefined)));
    var chartLegend = '<div class="an-legend"><span><i class="ours"></i>本策略</span><span><i class="opp"></i>对手</span></div>';
    var economyTable = '<div class="an-table">' +
      '<div class="an-tr head"><span>经济与单位</span><span>本策略</span><span>对手</span></div>' +
      trow('累计入账', ntext(counts.depositTotal[focusIdx], 1), ntext(counts.depositTotal[oppIdx], 1)) +
      trow('回收次数', fmtInt(counts.depositCount[focusIdx]), fmtInt(counts.depositCount[oppIdx])) +
      trow('终局资金', ntext(stFocus.cash, 1), ntext(stOpp.cash, 1)) +
      trow('终局在途碳', ntext(stFocus.carried, 1), ntext(stOpp.carried, 1)) +
      trow('采集员峰值', fmtInt(stFocus.maxCollectors), fmtInt(stOpp.maxCollectors)) +
      trow('种植员峰值', fmtInt(stFocus.maxPlanters), fmtInt(stOpp.maxPlanters)) +
      trow('碳树峰值', fmtInt(stFocus.maxTrees), fmtInt(stOpp.maxTrees)) +
      trow('阵亡单位', fmtInt(counts.deathCount[focusIdx]) + '<small class="an-sub">' + esc(causeText(focusIdx)) + '</small>', fmtInt(counts.deathCount[oppIdx]) + '<small class="an-sub">' + esc(causeText(oppIdx)) + '</small>') +
      trow('招募采集员', fmtInt(counts.recruitCollector[focusIdx]), fmtInt(counts.recruitCollector[oppIdx])) +
      trow('招募种植员', fmtInt(counts.recruitPlanter[focusIdx]), fmtInt(counts.recruitPlanter[oppIdx])) +
      trow('种树', fmtInt(counts.plant[focusIdx]), fmtInt(counts.plant[oppIdx])) +
    '</div>';

    return '<div class="an-stack">' +
      carbonHeroHtml(entry, true) +
      '<div class="an-card">' +
        '<div class="an-card-head"><h3>关键转折</h3><span>资金差 · 本策略 − 对手</span></div>' +
        swingHtml +
      '</div>' +
      '<div class="an-card">' +
        '<div class="an-card-head"><h3>资金走势</h3><span>每 10 回合采样</span></div>' +
        (chartHtml || '<div class="an-note">采样点不足，暂时无法绘制走势。</div>') +
        (chartHtml ? chartLegend : '') +
      '</div>' +
      '<div class="an-card">' +
        '<div class="an-card-head"><h3>经济与单位</h3><span>' + esc(entry.myName) + ' vs ' + esc(entry.oppName) + '</span></div>' +
        economyTable +
        (incomplete ? '<div class="an-note">本局事件较多，时间线仅基于已加载的事件片段。</div>' : '') +
      '</div>' +
      '<div class="an-card">' +
        '<div class="an-card-head"><h3>行动耗时</h3><span>来自对局结算</span></div>' +
        carbonTimingTableHtml(entry) +
      '</div>' +
      '<div class="an-card">' +
        '<div class="an-card-head"><h3>关键事件</h3><span>阵亡 · 种树 · 夺取 · 大额回收</span></div>' +
        timelineHtml +
      '</div>' +
    '</div>';
  }

  function tankAnalysisHtml(entry) {
    var m = entry.match, r = m.result || {};
    var sid = matchState.sid;
    var standings = Array.isArray(r.standings) ? r.standings.slice() : [];
    standings.sort(function (a, b) {
      var ra = numOrNull(a.rank), rb = numOrNull(b.rank);
      return (ra === null ? 99 : ra) - (rb === null ? 99 : rb);
    });
    var nameById = {};
    var parts = Array.isArray(m.participants) ? m.participants : [];
    for (var i = 0; i < parts.length; i++) {
      if (parts[i] && parts[i].id !== undefined) nameById[String(parts[i].id)] = parts[i].name || '选手';
    }
    for (var j = 0; j < standings.length; j++) {
      if (standings[j] && standings[j].id !== undefined && standings[j].name) nameById[String(standings[j].id)] = standings[j].name;
    }
    var focus = entry.standing || null;
    var winner = null;
    for (var w = 0; w < standings.length; w++) {
      if (sameId(standings[w].id, r.winnerId) || numOrNull(standings[w].rank) === 1) { winner = standings[w]; break; }
    }
    if (!winner && standings.length) winner = standings[0];
    var focusRank = focus ? numOrNull(focus.rank) : null;
    var outcomeCls = entry.outcome === 'win' ? 'win' : 'loss';
    var factBits = [];
    factBits.push((Number(m.track) || Number(m.size) || (standings.length || 2)) + ' 人混战');
    if (entry.duration !== null) factBits.push('用时 ' + matchDurationSecText(entry.duration));
    if (winner) factBits.push('胜方：' + (winner.name || nameById[String(winner.id)] || '选手'));
    if (r.finishReason) factBits.push('结束：' + tankFinishLabel(r.finishReason));
    if (m.style) factBits.push('风格：' + m.style);
    if (m.seed) factBits.push('种子：' + String(m.seed).slice(0, 12));
    factBits.push(fmtTimeShort(entry.dateTs));
    var rating = entry.myRating;
    var hero =
      '<div class="an-hero">' +
        '<div class="an-hero-top"><span class="tag">坦克混战</span><span class="an-outcome ' + outcomeCls + '">' + (entry.outcome === 'win' ? '夺冠' : '未夺冠') + '</span></div>' +
        '<div class="an-focus-title">' +
          '<span class="big-rank">#' + (focusRank === null ? '—' : focusRank) + '</span>' +
          '<div class="an-focus-main"><b data-no-i18n>' + esc(entry.myName) + '</b><small>' + esc(focus ? tankTypeName(focus.tankType) : '车型未知') + ' · 共 ' + esc(String(entry.total)) + ' 人 · ' + esc(ratingShortText(rating)) + '</small></div>' +
        '</div>' +
        '<div class="an-facts">' + esc(factBits.join(' · ')) + '</div>' +
        replayButtonHtml(entry, 0, '▶ 从头观看回放', 'primary') +
      '</div>';

    var rowsHtml = '';
    for (var k = 0; k < standings.length; k++) {
      var st = standings[k];
      var isOurs = sameId(st.id, sid);
      var rank = numOrNull(st.rank);
      var name = st.name || nameById[String(st.id)] || '选手';
      var tank = tankTypeName(st.tankType);
      var alive = st.alive !== false && (numOrNull(st.hp) === null || numOrNull(st.hp) > 0);
      var stateText;
      if (alive) stateText = '存活';
      else if (st.cause === 'bullet') stateText = '被击毁' + (st.killerId ? '（' + (nameById[String(st.killerId)] || '对手') + '）' : '');
      else if (st.cause) stateText = '淘汰（' + tankCauseLabel(st.cause) + '）';
      else stateText = '被淘汰';
      var pieces = [tank];
      if (st.kills !== undefined && st.kills !== null) pieces.push('击破 ' + matchInt(st.kills));
      if (st.hp !== undefined && st.hp !== null) pieces.push('血量 ' + matchInt(st.hp) + (st.maxHp !== null && st.maxHp !== undefined ? '/' + matchInt(st.maxHp) : ''));
      if (st.survivalTime !== null && st.survivalTime !== undefined) pieces.push('生存 ' + fmtPlainFixed(st.survivalTime, 1) + ' 秒');
      pieces.push(stateText);
      if (st.ratingBefore !== null && st.ratingBefore !== undefined && st.ratingAfter !== null && st.ratingAfter !== undefined) {
        var before = Number(st.ratingBefore), after = Number(st.ratingAfter);
        var delta = st.ratingDelta !== null && st.ratingDelta !== undefined ? Number(st.ratingDelta) : after - before;
        pieces.push('评分 ' + fmtPlainFixed(before, 1) + ' → ' + fmtPlainFixed(after, 1) + ' (' + fmtPlainSigned(delta, 1) + ')');
      }
      if (st.remainingAmmo !== null && st.remainingAmmo !== undefined && !alive) pieces.push('余弹 ' + matchInt(st.remainingAmmo));
      rowsHtml += '<div class="an-standing' + (isOurs ? ' ours' : '') + (rank === 1 ? ' first' : '') + '">' +
        '<div class="an-standing-head">' +
          '<span class="an-rank">#' + (rank === null ? '—' : rank) + '</span>' +
          '<b data-no-i18n>' + esc(name) + '</b>' +
          (isOurs ? '<span class="tag lime">本策略</span>' : '') +
        '</div>' +
        '<div class="an-standing-line">' + esc(pieces.join(' · ')) + '</div>' +
      '</div>';
    }
    if (!rowsHtml) rowsHtml = '<div class="an-note">本局没有选手排名数据。</div>';

    return '<div class="an-stack">' +
      hero +
      '<div class="an-card">' +
        '<div class="an-card-head"><h3>选手名次</h3><span>' + esc(String(standings.length || entry.total)) + ' 人 · 按名次排序</span></div>' +
        rowsHtml +
      '</div>' +
    '</div>';
  }

  function mrAnalysisHtml(entry) {
    var m = entry.match, r = m.result || {};
    var sid = matchState.sid;
    var focusIsA = sameId(m.a, sid);
    var winner = r.winner;
    var outcome = (winner === 0 || winner === 1) ? (((winner === 0 && focusIsA) || (winner === 1 && !focusIsA)) ? 'win' : 'loss') : 'draw';
    var outcomeText = outcome === 'win' ? '本策略获胜' : (outcome === 'loss' ? '本策略落败' : '平局');
    var seatText = focusIsA ? '蓝方（a）' : '红方（b）';
    var winnerName = (winner === 0) ? (m.blue || 'a') : ((winner === 1) ? (m.red || 'b') : '双方');
    var factBits = [];
    factBits.push(m.map || '地图未知');
    factBits.push(matchInt(r.cycles !== undefined && r.cycles !== null ? r.cycles : m.cycles) + ' 回合');
    factBits.push('用时 ' + matchDurationSecText(entry.duration));
    factBits.push('结束：' + mrEndReasonLabel(r.endReason));
    if (winner === 0 || winner === 1) factBits.push('胜方：' + winnerName);
    factBits.push(fmtTimeShort(entry.dateTs));
    var hero =
      '<div class="an-hero">' +
        '<div class="an-hero-top"><span class="tag">microRTS</span><span class="an-outcome ' + outcome + '">' + esc(outcomeText) + '</span></div>' +
        '<div class="an-focus-title">' +
          '<span class="big-rank">' + (outcome === 'win' ? '胜' : (outcome === 'loss' ? '负' : '平')) + '</span>' +
          '<div class="an-focus-main"><b data-no-i18n>' + esc(entry.myName) + '</b><small>' + esc(seatText) + ' · 对手 <span data-no-i18n>' + esc(entry.oppName) + '</span> · ' + esc(ratingShortText(entry.myRating)) + '</small></div>' +
        '</div>' +
        '<div class="an-facts">' + esc(factBits.join(' · ')) + '</div>' +
        replayButtonHtml(entry, 0, '▶ 从头观看回放', 'primary') +
      '</div>';

    var timing = Array.isArray(r.timing) ? r.timing : [];
    var focusIdx = focusIsA ? 0 : 1;
    var oppIdx = focusIsA ? 1 : 0;
    var ft = timing[focusIdx] || {};
    var ot = timing[oppIdx] || {};
    function msText(v) {
      var n = numOrNull(v);
      return n === null ? '—' : fmtDurationMs(n);
    }
    function memText(v) {
      var n = numOrNull(v);
      return n === null ? '—' : fmtPlainFixed(n, 1) + ' MiB';
    }
    function row(label, a, b) {
      return '<div class="an-tr"><span>' + esc(label) + '</span><span>' + a + '</span><span>' + b + '</span></div>';
    }
    var ratingRows = row('评分变化', esc(ratingShortText(entry.myRating)), esc(ratingShortText(oppRatingForMr(m, sid))));
    var timingTable = '<div class="an-table">' +
      '<div class="an-tr head"><span>决策表现</span><span>本策略</span><span>对手</span></div>' +
      row('平均决策耗时（CPU）', esc(msText(ft.cpuAverageMs !== undefined ? ft.cpuAverageMs : ft.averageMs)), esc(msText(ot.cpuAverageMs !== undefined ? ot.cpuAverageMs : ot.averageMs))) +
      row('峰值决策耗时（CPU）', esc(msText(ft.cpuMaxMs !== undefined ? ft.cpuMaxMs : ft.maxMs)), esc(msText(ot.cpuMaxMs !== undefined ? ot.cpuMaxMs : ot.maxMs))) +
      row('平均墙钟耗时', esc(msText(ft.wallAverageMs)), esc(msText(ot.wallAverageMs))) +
      row('峰值墙钟耗时', esc(msText(ft.wallMaxMs)), esc(msText(ot.wallMaxMs))) +
      row('决策调用次数', matchInt(ft.calls), matchInt(ot.calls)) +
      row('峰值内存', esc(memText(ft.peakMemMib)), esc(memText(ot.peakMemMib))) +
      row('失败/超限', esc(ft.failure ? String(ft.failure) : '无'), esc(ot.failure ? String(ot.failure) : '无')) +
    '</div>';

    var infoTable = '<div class="an-table">' +
      '<div class="an-tr head"><span>项目</span><span>本策略</span><span>对手</span></div>' +
      ratingRows +
      row('阵营', focusIsA ? '蓝方（a）' : '红方（b）', focusIsA ? '红方（b）' : '蓝方（a）') +
    '</div>';

    var notes = [];
    if (m.rating_excluded) notes.push('本局评分未计入：' + (m.rating_exclusion_reason || '平台标记为不计分'));
    if (r.timeBasis) notes.push('耗时口径：' + (r.timeBasis === 'container_cpu' ? '容器 CPU 时间' : String(r.timeBasis)));
    if (r.limits && r.limits.time_budget_ms) notes.push('单步时限 ' + fmtDurationMs(Number(r.limits.time_budget_ms)) + ' · 墙钟时限 ' + fmtDurationMs(Number(r.limits.wall_budget_ms || 0)));
    var errs = Array.isArray(r.errors) ? r.errors : [];
    var hasErr = false;
    for (var e = 0; e < errs.length; e++) if (errs[e]) hasErr = true;
    if (hasErr) notes.push('对局过程中存在运行错误，可查看回放了解细节。');

    return '<div class="an-stack">' +
      hero +
      '<div class="an-card">' +
        '<div class="an-card-head"><h3>对局信息</h3><span>来自对局结算</span></div>' +
        infoTable +
      '</div>' +
      '<div class="an-card">' +
        '<div class="an-card-head"><h3>决策效率</h3><span>双方 AI 调用耗时</span></div>' +
        timingTable +
        (notes.length ? '<div class="an-note">' + esc(notes.join('；')) + '</div>' : '') +
      '</div>' +
    '</div>';
  }

  function oppRatingForMr(m, sid) {
    var focusIsA = sameId(m.a, sid);
    var before = numOrNull(focusIsA ? m.rating_b_before : m.rating_a_before);
    var after = numOrNull(focusIsA ? m.rating_b_after : m.rating_a_after);
    if (before === null || after === null) return null;
    return { before: before, after: after, delta: after - before };
  }

  function strategyDownloadLabelFor(game, s) {
    if (!s || !s.id) return '';
    if (state.mode === 'mine' && !s.builtin && !s.origin) return '下载策略源码';
    if (isShared(s)) return '下载公开源码';
    return '';
  }

  var strategyDownloadBusy = {};

  function restoreStrategyDownloadButton(btn, label) {
    if (!btn || !btn.isConnected) return;
    btn.disabled = false;
    btn.innerHTML = ICONS.download + '<span>' + esc(trText(label)) + '</span>';
  }

  function startStrategyDownload(btn, game, sid, name) {
    var key = game + ':' + sid;
    if (strategyDownloadBusy[key]) return;
    var s = findStrategy(game, sid);
    var label = strategyDownloadLabelFor(game, s) || '下载策略源码';
    strategyDownloadBusy[key] = true;
    btn.disabled = true;
    btn.textContent = trText('正在下载…');
    nativeStrategyDownload(game, sid, name).then(function (res) {
      delete strategyDownloadBusy[key];
      restoreStrategyDownloadButton(btn, label);
      if (res && res.ok) {
        toast('已保存到 ' + (res.path || res.filename || ''));
      } else {
        toast((res && res.error) ? res.error : '下载失败，请稍后重试', true);
      }
    }).catch(function (err) {
      delete strategyDownloadBusy[key];
      restoreStrategyDownloadButton(btn, label);
      toast((err && err.message) ? err.message : '下载失败，请稍后重试', true);
    });
  }

  function detailManageHtml(game, s) {
    if (state.mode !== 'mine' || !s.editable) return '';
    var shared = isShared(s);
    var btns = [];
    /* 与官网 owned.js 一致：追加评测仅 microRTS / 坦克参赛中策略可见；上下线仅坦克支持 */
    if (game !== 'carbon' && s.status === 'active') {
      var pending = !!s.pendingRequest;
      btns.push('<button type="button" class="btn ghost small block" data-act="challenge" data-game="' + esc(game) + '" data-id="' + esc(s.id) + '"' + (pending ? ' disabled' : '') + '>' + (pending ? '已申请评测' : '追加评测') + '</button>');
    }
    btns.push('<button type="button" class="btn ' + (shared ? 'ghost' : 'primary') + ' small block" data-act="visibility" data-game="' + esc(game) + '" data-id="' + esc(s.id) + '">' + (shared ? '取消开源' : '开源') + '</button>');
    if (game === 'tanks' && (s.status === 'active' || s.status === 'suspended')) {
      var mode = s.status === 'active' ? 'suspend' : 'resume';
      btns.push('<button type="button" class="btn ghost small block" data-act="' + mode + '" data-game="' + esc(game) + '" data-id="' + esc(s.id) + '">' + (mode === 'suspend' ? '下线' : '恢复参赛') + '</button>');
    }
    btns.push('<button type="button" class="btn danger small block" data-act="delete" data-game="' + esc(game) + '" data-id="' + esc(s.id) + '">删除</button>');
    return '<div class="manage-row' + (btns.length === 3 ? ' cols-3' : (btns.length === 4 ? ' cols-4' : '')) + '">' + btns.join('') + '</div>';
  }

  /* ---------------- 自有策略管理：删除 / 开源 / 追加评测 / 下线与恢复参赛 ---------------- */
  var actionState = null;

  function actionCopy(st) {
    var name = st.name;
    if (st.type === 'delete') {
      return {
        title: '确认删除「' + name + '」？',
        text: '删除后将退出比赛，历史对局保留。提交次数不会返还，策略名不能重用。此操作无法撤销。',
        confirm: '确认删除', cls: 'danger', success: '「' + name + '」已删除'
      };
    }
    if (st.type === 'suspend') {
      return {
        title: '确认下线「' + name + '」？',
        text: '策略将暂停参加后续评测，历史对局保留。',
        confirm: '确认下线', cls: 'danger', success: '「' + name + '」已下线'
      };
    }
    if (st.type === 'resume') {
      return {
        title: '确认恢复参赛「' + name + '」？',
        text: '策略将重新参与评测和排名。',
        confirm: '确认恢复参赛', cls: 'primary', success: '「' + name + '」已恢复参赛'
      };
    }
    if (st.type === 'challenge') {
      return {
        title: '确认追加评测「' + name + '」？',
        text: '将为该策略申请新一轮评测，成功后会占用相应的追加评测额度。',
        confirm: '确认追加评测', cls: 'primary', success: '「' + name + '」已申请追加评测'
      };
    }
    if (st.nextPublic) {
      return {
        title: '确认开源「' + name + '」？',
        text: '开源后，其他人可以查看和下载你的策略源码。请先确认代码中没有密钥或私人信息。',
        confirm: '确认开源', cls: 'primary', success: '「' + name + '」已开源'
      };
    }
    return {
      title: '确认取消开源「' + name + '」？',
      text: '其他人将不能再下载这份源码。已经下载的副本无法收回。',
      confirm: '确认取消开源', cls: 'danger', success: '「' + name + '」已取消开源'
    };
  }

  function actionRequest(game, id, type, nextPublic) {
    var meta = GAME_META[game];
    if (type === 'challenge') return { path: meta.apiBase + '/challenge', body: { id: id } };
    if (type === 'suspend' || type === 'resume') {
      return { path: meta.apiBase + '/strategies/' + encodeURIComponent(id) + '/' + type, body: {} };
    }
    if (type === 'delete') return { path: meta.apiBase + '/strategies/' + encodeURIComponent(id) + '/delete', body: {} };
    return { path: meta.apiBase + '/strategies/' + encodeURIComponent(id) + '/visibility', body: { is_public: !!nextPublic } };
  }

  function setActionError(msg) {
    var el = $('actionDialogError');
    if (el) el.textContent = trText(msg || '');
  }

  function setActionBusy(busy) {
    var cancel = $('actionCancelBtn'), confirm = $('actionConfirmBtn');
    if (cancel) cancel.disabled = !!busy;
    if (confirm) {
      confirm.disabled = !!busy;
      if (busy) confirm.textContent = trText('正在处理…');
      else if (actionState) confirm.textContent = trText(actionCopy(actionState).confirm);
    }
  }

  function openActionDialog(type, game, id) {
    if (state.mode !== 'mine') return;
    var s = findStrategy(game, id);
    if (!s) { toast('策略不存在或已被删除，请刷新列表。', true); return; }
    if (!s.editable) { toast('该策略不可操作，请刷新列表后重试。', true); return; }
    if (type === 'challenge') {
      if (game === 'carbon' || s.status !== 'active') { toast('该策略暂不可追加评测，请刷新列表后重试。', true); return; }
      if (s.pendingRequest) { toast('该策略已有追加评测申请正在处理中。', true); return; }
    }
    if (type === 'suspend' || type === 'resume') {
      if (game !== 'tanks') { toast('该操作暂不支持此游戏。', true); return; }
      if (type === 'suspend' && s.status !== 'active') { toast('只有参赛中的策略可以下线，请刷新列表后重试。', true); return; }
      if (type === 'resume' && s.status !== 'suspended') { toast('只有已下线的策略可以恢复参赛，请刷新列表后重试。', true); return; }
    }
    var st = {
      type: type, game: game, id: id, name: s.name,
      nextPublic: type === 'visibility' ? !isShared(s) : null, busy: false
    };
    actionState = st;
    var copy = actionCopy(st);
    var dlg = $('actionDialog');
    dlg.setAttribute('data-game', game);
    $('actionDialogTitle').innerHTML = trHtmlWithNoI18n(copy.title, st.name);
    $('actionDialogText').textContent = trText(copy.text);
    setActionError('');
    $('actionCancelBtn').disabled = false;
    $('actionConfirmBtn').disabled = false;
    $('actionConfirmBtn').className = 'btn ' + copy.cls + ' small block';
    $('actionConfirmBtn').textContent = trText(copy.confirm);
    $('actionDialogBackdrop').hidden = false;
    dlg.hidden = false;
    if (needsLocalize()) localizeNode(dlg);
  }

  function closeActionDialog(force) {
    if (actionState && actionState.busy && !force) return;
    var dlg = $('actionDialog');
    if (dlg) { dlg.hidden = true; dlg.removeAttribute('data-game'); }
    $('actionDialogBackdrop').hidden = true;
    $('actionDialogTitle').textContent = '';
    $('actionDialogText').textContent = '';
    setActionError('');
    $('actionCancelBtn').disabled = false;
    $('actionConfirmBtn').disabled = false;
    actionState = null;
  }

  function persistMineData() {
    if (state.mode !== 'mine') return;
    state.updatedAt = Date.now();
    saveCache('mine', state.author, { carbon: state.data.carbon, mr: state.data.mr, tanks: state.data.tanks }, state.updatedAt);
  }

  function refreshOpenDetailSheet(game, id) {
    var sh = $('sheet');
    if (!sh || sh.hidden || sh.getAttribute('data-game') !== game) return;
    if (!$('sheetContent').querySelector('[data-act="web"]')) return;
    var top = sh.scrollTop;
    openDetail(game, id);
    sh.scrollTop = top;
  }

  function performAction() {
    if (!actionState || actionState.busy) return;
    var st = actionState;
    var game = st.game, id = st.id, type = st.type, nextPublic = st.nextPublic;
    if (state.mode !== 'mine') { setActionError('请先登录后再操作。'); return; }
    var s = findStrategy(game, id);
    if (!s) { setActionError('策略不存在或已被删除，请刷新列表。'); return; }
    if (!s.editable) { setActionError('该策略不可操作，请先刷新列表确认。'); return; }
    if (type === 'challenge' && (game === 'carbon' || s.status !== 'active' || s.pendingRequest)) {
      setActionError('该策略暂不可追加评测，请先刷新列表确认。'); return;
    }
    if (type === 'suspend' && (game !== 'tanks' || s.status !== 'active')) {
      setActionError('该策略当前状态已变化，请先刷新列表确认。'); return;
    }
    if (type === 'resume' && (game !== 'tanks' || s.status !== 'suspended')) {
      setActionError('该策略当前状态已变化，请先刷新列表确认。'); return;
    }
    var req = actionRequest(game, id, type, nextPublic);
    st.busy = true;
    setActionError('');
    setActionBusy(true);
    ensureFreshSession().then(function () {
      var csrf = state.session && state.session.csrf ? state.session.csrf : '';
      return api('POST', req.path, req.body, csrf);
    }).then(function (res) {
      if (res && res.ok === false) throw new Error(res.error || '操作失败，请稍后重试');
      st.busy = false;
      setActionBusy(false);
      closeActionDialog(true);
      if (type === 'delete') {
        var list = state.data[game] || [];
        for (var i = 0; i < list.length; i++) {
          if (String(list[i].id) === String(id)) { list.splice(i, 1); break; }
        }
        closeSheet();
        persistMineData();
        renderAll();
        toast(actionCopy(st).success, false, st.name);
      } else {
        if (type === 'visibility') {
          s.isPublic = !!nextPublic;
        } else if (type === 'challenge') {
          s.pendingRequest = true;
        } else if (type === 'suspend') {
          s.status = 'suspended';
          s.statusLabel = statusText('suspended');
          s.phase = s.statusLabel;
        } else if (type === 'resume') {
          s.status = 'active';
          s.statusLabel = statusText('active');
          s.phase = s.activePhase || (game === 'tanks' ? '已定级' : s.phase);
        }
        persistMineData();
        renderAll();
        refreshOpenDetailSheet(game, id);
        toast(actionCopy(st).success, false, st.name);
      }
    }).catch(function (err) {
      if (actionState === st) {
        st.busy = false;
        setActionBusy(false);
        if (err && err.status === 404) setActionError('策略不存在或已被删除，请刷新列表。');
        else if (err && (!err.status || err.status === 0)) setActionError('连接中断，请先刷新列表确认结果。');
        else setActionError((err && err.message) ? err.message : '操作失败，请稍后重试');
      }
      if (err && err.status === 401) {
        closeActionDialog(true);
        closeSheet();
        handleSessionExpired();
      }
    });
  }

  function statBox(k, v, sub) {
    return '<div class="stat-box"><span class="k">' + esc(k) + '</span><span class="v">' + esc(v) +
      (sub ? '<small>' + esc(sub) + '</small>' : '') + '</span></div>';
  }
  function metaRow(k, v) {
    return '<div class="meta-row"><span class="k">' + esc(k) + '</span><span class="v">' + v + '</span></div>';
  }

  /* ---------------- 个人主页 / 作者主页 ---------------- */
  var CAREER_TIERS = ['青铜', '黄金', '铂金', '钻石', '王者'];
  var CAREER_THRESHOLDS = [0, 25, 55, 80, 95];
  var CAREER_DAY = 86400;
  var CAREER_WEEK = 7 * CAREER_DAY;
  var careerSeq = 0;
  var careerState = null;

  function careerGameParam(game) { return game === 'mr' ? 'microrts' : (game === 'tanks' ? 'tanks' : 'carbon'); }

  function careerNum(v) {
    if (v === null || v === undefined || v === '') return null;
    var n = Number(v);
    return isFinite(n) ? n : null;
  }

  function careerShown(key, value) {
    var v = careerNum(value);
    if (v === null) return '—';
    if (key === 'rank') return '#' + Math.round(v);
    if (key === 'ahead') return v.toFixed(1) + '%';
    return v.toFixed(1);
  }

  function careerRelativeDay(t) { return Math.floor((Number(t || 0) + 28800) / CAREER_DAY); }
  function careerMonday(t) { return (Math.floor((careerRelativeDay(t) - 4) / 7) * 7 + 4) * CAREER_DAY - 28800; }

  function careerDateObj(t) {
    var n = careerNum(t);
    if (n === null) return null;
    var d = new Date((n + 8 * 3600) * 1000);
    if (isNaN(d.getTime())) return null;
    return { y: d.getUTCFullYear(), m: d.getUTCMonth() + 1, d: d.getUTCDate(), hh: d.getUTCHours(), mm: d.getUTCMinutes() };
  }
  function careerPad2(n) { return n < 10 ? '0' + n : String(n); }
  function careerYmd(t) { var d = careerDateObj(t); return d ? d.y + '-' + careerPad2(d.m) + '-' + careerPad2(d.d) : '—'; }
  function careerMd(t) { var d = careerDateObj(t); return d ? careerPad2(d.m) + '/' + careerPad2(d.d) : '—'; }
  function careerHm(t) { var d = careerDateObj(t); return d ? careerPad2(d.hh) + ':' + careerPad2(d.mm) : '—'; }
  function careerPct(n, total) { return total ? Number((100 * n / total).toFixed(1)) + '%' : '—'; }

  function careerEmblem(tier) {
    var level = (tier === null || tier === undefined || tier === '' || !isFinite(Number(tier))) ? -1 : Number(tier);
    var colors = [
      ['#e5edf3', '#8393a7', '#4a5868'],
      ['#ffdfb0', '#ed9156', '#9a502b'],
      ['#fffbd8', '#ffad20', '#b57923'],
      ['#f5fffd', '#18c5a3', '#50929d'],
      ['#f4feff', '#498aff', '#5079ea'],
      ['#fff9c8', '#a866ff', '#cb7b27']
    ];
    var c = colors[level + 1] || colors[0];
    var crown = level === 4 ? '<path d="M17 15h26l-4 11-9-5-9 5z" fill="' + c[0] + '" stroke="' + c[2] + '" stroke-width="1.4"/>' : '';
    return '<svg class="cr-emblem" viewBox="0 0 60 60" aria-hidden="true">' +
      '<path d="M30 4 52 17 52 43 30 56 8 43 8 17Z" fill="' + c[1] + '" stroke="' + c[2] + '" stroke-width="2"/>' +
      '<path d="M30 9 47 19 47 41 30 51 13 41 13 19Z" fill="' + c[2] + '"/>' +
      '<path d="M30 12 44 20.5 30 16 16 20.5Z" fill="' + c[0] + '" opacity=".82"/>' +
      '<path d="M30 17 41 29 30 43 19 29Z" fill="' + c[0] + '"/>' +
      '<path d="M30 19 38 29 30 29Z" fill="' + c[1] + '"/>' +
      '<path d="M30 23l2.2 4.6 5 .7-3.6 3.5.9 5-4.5-2.4-4.5 2.4.9-5-3.6-3.5 5-.7z" fill="#fff" opacity=".9"/>' +
      crown + '</svg>';
  }

  function careerStandingHtml(d) {
    var div = d.division || null;
    var tier = div && div.tier !== null && div.tier !== undefined && isFinite(Number(div.tier)) ? Number(div.tier) : null;
    var stars = div ? Number(div.stars || 0) : 0;
    var hint;
    if (tier === null) hint = div ? '等待更多账号定段' : '定位后超过 40 局定段';
    else hint = '定段超越 ' + careerShown('ahead', div.ahead) + (tier === 4 ? '' : ' · ' + CAREER_THRESHOLDS[tier + 1] + '% 晋级' + CAREER_TIERS[tier + 1]);
    var starHtml = stars > 0 ? '<span class="cr-stars" aria-label="' + stars + ' 星">' + new Array(stars + 1).join('★') + '<i>' + new Array(Math.max(0, 5 - stars) + 1).join('★') + '</i></span>' : '';
    return '<div class="cr-tier" data-tier="' + (tier === null ? '' : tier) + '">' + careerEmblem(tier) +
      '<div><b>' + (tier === null ? '待定段' : CAREER_TIERS[tier]) + '</b>' + starHtml + '<small>' + esc(hint) + '</small></div></div>';
  }

  var CAREER_GLYPHS = {
    crown: 'M10 21l13 8 9-17 9 17 13-8-6 23H16z M17 48h30',
    climb: 'M9 46l14-25 7 11 9-18 16 32z M23 21l6 10 5-5 5 4 5-6',
    star: 'M32 10l7 15 16 2-12 11 3 16-14-8-14 8 3-16L9 27l16-2z',
    bolt: 'M37 8 14 36h15l-3 20 24-30H34z',
    flame: 'M32 54C11 53 12 32 21 22q1 10 6 9 8-10 4-22c19 13 27 38 1 45Z M32 54q-10-6 1-17 10 11-1 17Z',
    shield: 'M32 9l19 8v12q0 15-19 25Q13 44 13 29V17z M22 30l7 7 13-14',
    swords: 'M13 12l8 2 25 26-6 6-26-25Z M38 48l11-11 M44 44l8 8 M51 12l-8 2-8 9 6 6 9-8Z M23 34l-5 6 6 6 6-6 M26 48 15 37 M20 44l-8 8',
    cup: 'M19 13h26v10q0 17-13 17T19 23z M19 18h-9q0 13 11 13 M45 18h9q0 13-11 13 M32 40v10 M22 51h20',
    leaf: 'M16 45Q5 18 49 13 54 55 16 45Z M11 52l28-27 M25 38v-9 M29 34h10',
    orbit: 'M32 12a20 20 0 1 0 .01 0 M14 32h36 M32 12q-18 20 0 40 18-20 0-40',
    aim: 'M32 15a17 17 0 1 0 .01 0 M32 8v12 M8 32h12 M44 32h12 M32 44v12 M32 28a4 4 0 1 0 .01 0',
    wings: 'M32 49 26 36 15 33 8 18l19 5 5 8 5-8 19-5-7 15-11 3Z M14 25l12 4 M50 25l-12 4'
  };

  function careerJewel(glyph, level) {
    var palettes = [
      ['#a5ffea', '#188074', '#073d36'],
      ['#c4eaff', '#4785dc', '#172c61'],
      ['#ebccff', '#914de6', '#411960'],
      ['#fff3a6', '#ec9136', '#692412']
    ];
    var c = palettes[Number(level) || 0] || palettes[0];
    var inner = glyph === 'hundred'
      ? '<path d="M23 31l-2-8 6 3 5-6 5 6 6-3-2 8z" fill="#fff3ad"/><text x="40" y="55" font-size="21" font-weight="900" fill="#fff9df" text-anchor="middle" font-family="Arial">100</text>'
      : '<path d="' + (CAREER_GLYPHS[glyph] || CAREER_GLYPHS.star) + '" transform="translate(16 15) scale(0.66)" fill="none" stroke="#fffbec" stroke-linecap="round" stroke-linejoin="round" stroke-width="4.2"/>';
    return '<svg class="cr-jewel" viewBox="0 0 80 84" aria-hidden="true">' +
      '<path d="M40 3 69 19 69 54 40 78 11 54 11 19Z" fill="' + c[1] + '"/>' +
      '<path d="M40 10 64 23 64 52 40 71 16 52 16 23Z" fill="' + c[2] + '" stroke="' + c[2] + '" stroke-width="2"/>' +
      '<path d="M40 11 63 24 40 19 17 24Z" fill="' + c[0] + '" opacity=".75"/>' +
      inner +
      '<path d="M20 12l2 6 6 2-6 2-2 6-2-6-6-2 6-2z" fill="#fff"/>' +
    '</svg>';
  }

  function careerBadgeDefs(game, earned, records) {
    earned = earned || {};
    records = records || {};
    var tank = game === 'tanks';
    var all = [
      ['run2_100', '百连胜', '同一策略' + (tank ? '双人局' : '') + '连续赢下 100 局', 'hundred', 3, 'best2', 100],
      ['master', 'AI 驯兽师', '综合榜曾进前三', 'crown', 3],
      ['revenge', '复仇成功', '新版本超过曾击败旧版的对手当时的综合名次，保持 48 小时', 'swords', 2],
      ['upgrade', '脱胎换骨', '比上一份提交的已记录最高分高出至少 300 分', 'wings', 2],
      ['evergreen', '常青树', '连续 3 期双周榜进入前十', 'leaf', 3],
      ['debut', '初出茅庐', '完成定位并打满 41 局', 'shield', 0],
      ['rising', '初露锋芒', '综合榜曾进前 100', 'climb', 0],
      ['elite', '锋芒毕露', '综合榜曾进前十', 'star', 1],
      ['century', '百胜将军', '同一策略累计获胜 100 局', 'cup', 1, 'wins', 100],
      ['upset', '越级挑战', '单挑击败领先自己至少 200 分的对手', 'bolt', 1],
      ['dragon', '屠龙勇士', '单挑击败位列综合榜前十的对手', 'swords', 2],
      ['king', '弑君者', '单挑战胜综合榜第一', 'crown', 3]
    ];
    var runNames = ['势不可挡', '战无不胜', '独孤求败'];
    var runCounts = [10, 20, 50];
    for (var i = 0; i < runCounts.length; i++) {
      all.push(['run2_' + runCounts[i], runNames[i], '同一策略' + (tank ? '双人局' : '') + '连胜 ' + runCounts[i] + ' 局', 'flame', i + 1, 'best2', runCounts[i]]);
    }
    if (game === 'carbon') {
      all.push(['light', '轻量之王', '轻量榜第一', 'leaf', 3]);
      all.push(['speed', '极速之王', '极速榜第一', 'bolt', 3]);
    } else {
      all.push(['triple', tank ? '战场统治者' : '全能指挥官', '同一策略在 ' + (tank ? '2、4、6 人' : '8、16、32 格') + '分榜都进过前三', 'orbit', 3, 'podiums', 3]);
    }
    if (tank) {
      all.push(['survive', '绝境反击', '剩 1 点血夺冠', 'shield', 1]);
      all.push(['ace', '横扫战场', '单局击杀至少 4 辆坦克并夺冠', 'aim', 2]);
      all.push(['garage', '全系精通', '同一策略用六种坦克各夺冠一次', 'star', 3, 'types', 6]);
      var sizes = [4, 6];
      var marks = [3, 5, 10];
      for (var si = 0; si < sizes.length; si++) {
        for (var mi = 0; mi < marks.length; mi++) {
          all.push(['run' + sizes[si] + '_' + marks[mi], (sizes[si] === 4 ? '四人' : '六人') + ' · ' + marks[mi] + ' 连冠', '同一策略在 ' + sizes[si] + ' 人局连续夺冠 ' + marks[mi] + ' 次', 'cup', mi + 1, 'best' + sizes[si], marks[mi]]);
        }
      }
    }
    var list = all.map(function (a) {
      return { id: a[0], title: a[1], rule: a[2], glyph: a[3], level: a[4], recordKey: a[5] || '', goal: a[6] || 0 };
    });
    list.sort(function (a, b) {
      var ea = earned[a.id] ? 1 : 0, eb = earned[b.id] ? 1 : 0;
      if (ea !== eb) return eb - ea;
      if (ea) {
        var a100 = a.id === 'run2_100' ? 1 : 0, b100 = b.id === 'run2_100' ? 1 : 0;
        if (a100 !== b100) return b100 - a100;
      } else {
        var pa = a.recordKey ? (Number(records[a.recordKey]) || 0) / (a.goal || 1) : 0;
        var pb = b.recordKey ? (Number(records[b.recordKey]) || 0) / (b.goal || 1) : 0;
        if (pa !== pb) return pb - pa;
      }
      if (b.level !== a.level) return b.level - a.level;
      return (Number(earned[a.id]) || 0) - (Number(earned[b.id]) || 0);
    });
    return list;
  }

  function careerChartData(d, chart) {
    var key = chart.metric;
    if (key !== 'score' && key !== 'rank' && key !== 'ahead') key = 'score';
    var byVersion = chart.by === 'version' && d.versions && d.versions.length > 0;
    if (byVersion && key === 'ahead') key = 'score';
    var updated = careerNum(d.updated) || Math.floor(Date.now() / 1000);
    var horizon = chart.days ? (careerRelativeDay(updated) - chart.days + 1) * CAREER_DAY - 28800 : 0;
    var rows = [];
    var i, item;
    if (byVersion) {
      for (i = 0; i < d.versions.length; i++) {
        item = d.versions[i];
        if (!item || Number(item.entered) < horizon) continue;
        var v = careerNum(item[key]);
        if (v === null) continue;
        rows.push({ t: Number(item.entered), at: item[key + 'At'], source: item[key + 'Mode'], name: item.name, value: v });
      }
    } else {
      var hist = d.history || [];
      for (i = 0; i < hist.length; i++) {
        item = hist[i];
        if (!item || Number(item.t) < horizon) continue;
        var hv = careerNum(item[key]);
        if (hv === null) continue;
        rows.push({ t: Number(item.t), source: item.source, name: item.name, games: item.games, archive: !!item.archive, value: hv });
      }
      if (rows.length > 1 && rows[rows.length - 1].t - rows[0].t > 7 * CAREER_DAY) {
        var byDay = {};
        var order = [];
        for (i = 0; i < rows.length; i++) {
          var dayKey = careerYmd(rows[i].t);
          if (!byDay[dayKey]) order.push(dayKey);
          byDay[dayKey] = rows[i];
        }
        rows = order.map(function (k) { return byDay[k]; });
      }
    }
    rows.sort(function (a, b) { return a.t - b.t; });
    return { key: key, byVersion: !!byVersion, rows: rows };
  }

  function careerChartParts(d) {
    var chart = careerState.chart;
    var model = careerChartData(d, chart);
    var rows = model.rows, key = model.key, byVersion = model.byVersion;
    if (!rows.length) {
      return {
        svg: '',
        readout: '<span class="cr-muted">' + (key === 'ahead' ? '暂时没有可比较的账号记录' : '此时段没有可用的记录') + '</span>',
        caption: ['可切换至「全部」查看更早记录。']
      };
    }
    var w = 340, h = 186, left = key === 'ahead' ? 56 : 50, right = w - 10, top = 14, bottom = h - 26;
    var values = rows.map(function (r) { return r.value; });
    var lo = Math.min.apply(null, values), hi = Math.max.apply(null, values);
    var span = hi - lo;
    var extra = Math.max(key === 'score' ? 5 : key === 'rank' ? 2 : 3, span * 0.13);
    lo = Math.max(key === 'rank' ? 1 : 0, Math.floor(lo - extra));
    hi = Math.min(key === 'ahead' ? 100 : Infinity, Math.ceil(hi + extra));
    if (key === 'rank') hi = lo + Math.ceil((hi - lo) / 4) * 4;
    if (hi <= lo) hi = lo + (key === 'ahead' ? 1 : 4);
    var start = rows[0].t, end = rows[rows.length - 1].t;
    function atY(v) { return top + (key === 'rank' ? (v - lo) : (hi - v)) / (hi - lo) * (bottom - top); }
    var points = rows.map(function (r, idx) {
      var x = byVersion && rows.length > 1 ? left + idx * (right - left) / (rows.length - 1) : (end === start ? (left + right) / 2 : left + (r.t - start) / (end - start) * (right - left));
      return { r: r, x: x, y: atY(r.value) };
    });
    var grid = '';
    for (var gi = 0; gi < 5; gi++) {
      var gv = lo + (hi - lo) * gi / 4;
      var gy = atY(gv);
      var glabel = key === 'rank' ? '#' + Math.round(gv) : Number(gv.toFixed(1)) + (key === 'ahead' ? '%' : '');
      grid += '<path d="M' + left + ' ' + gy.toFixed(1) + 'H' + right + '" class="cr-grid"/>' +
        '<text x="' + (left - 8) + '" y="' + (gy + 4).toFixed(1) + '" text-anchor="end">' + glabel + '</text>';
    }
    var ticks = points.length === 1 ? 1 : Math.min(points.length, 3);
    var labels = '';
    for (var ti = 0; ti < ticks; ti++) {
      var idx = ticks === 1 ? 0 : Math.round((points.length - 1) * ti / (ticks - 1));
      var lx = ticks === 1 ? (left + right) / 2 : points[idx].x;
      var lt = ticks === 1 ? start : points[idx].r.t;
      var anchor = ticks === 1 ? 'middle' : (ti === 0 ? 'start' : (ti === ticks - 1 ? 'end' : 'middle'));
      labels += '<text x="' + lx.toFixed(1) + '" y="' + (h - 5) + '" text-anchor="' + anchor + '">' + careerMd(lt) + '</text>';
    }
    var dashedAny = false;
    var segments = '';
    for (var si = 1; si < points.length; si++) {
      var a = points[si - 1], b = points[si];
      var gap = careerRelativeDay(b.r.t) - careerRelativeDay(a.r.t);
      var dashed = !byVersion && gap > 1;
      if (dashed) dashedAny = true;
      segments += '<path d="M' + a.x.toFixed(1) + ' ' + a.y.toFixed(1) + 'L' + b.x.toFixed(1) + ' ' + b.y.toFixed(1) + '" class="cr-line"' + (dashed ? ' stroke-dasharray="4 6"' : '') + '/>';
    }
    var hasArchive = false;
    for (var ai = 0; ai < rows.length; ai++) if (rows[ai].archive) hasArchive = true;
    var area = (points.length > 1 && !dashedAny && !hasArchive)
      ? '<path class="cr-wash" d="M' + points[0].x.toFixed(1) + ' ' + bottom + ' ' + points.map(function (p) { return 'L' + p.x.toFixed(1) + ' ' + p.y.toFixed(1); }).join(' ') + ' L' + points[points.length - 1].x.toFixed(1) + ' ' + bottom + 'Z"/>'
      : '';
    var dots = points.map(function (p, idx) {
      var last = idx === points.length - 1;
      var cls = p.r.archive ? 'cr-reference' : 'cr-spot';
      return '<circle cx="' + p.x.toFixed(1) + '" cy="' + p.y.toFixed(1) + '" r="' + (last ? 3.8 : 2.5) + '" class="' + cls + '"/>';
    }).join('');
    var lastRow = rows[rows.length - 1];
    var mode = lastRow.source;
    var extraMode = (!mode || mode === 'live') ? '' : ((mode === 'early' || mode === 'raw') ? ' · 旧计分' : ' · 回算');
    var detail = byVersion ? ('提交 · ' + careerMd(lastRow.at || lastRow.t) + ' 达成') : ((lastRow.games !== null && lastRow.games !== undefined ? lastRow.games + ' 局' : '') + extraMode);
    var displayName = d.public ? trText(byVersion ? '版本' : '综合榜') : (lastRow.name || trText('在榜策略'));
    var readout = '<strong>' + careerShown(key, lastRow.value) + '</strong>' +
      '<time>' + careerMd(lastRow.t) + ' ' + careerHm(lastRow.t) + '</time>' +
      '<b data-no-i18n>' + esc(displayName) + '</b>' +
      '<span>' + esc(detail) + '</span>';
    var captionParts = [points.length + (byVersion ? ' 个版本' : ' 个采样点')];
    var hasReplay = false;
    for (var ri = 0; ri < rows.length; ri++) {
      if (rows[ri].source && rows[ri].source !== 'live') hasReplay = true;
    }
    if (hasReplay) captionParts.push('历史回算仅供参考');
    if (dashedAny) captionParts.push('虚线连接非连续记录');
    return {
      svg: '<svg viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="成长曲线">' +
        '<defs><linearGradient id="crWash" x1="0" x2="0" y1="0" y2="1"><stop stop-color="var(--accent)" stop-opacity=".18"/><stop offset="1" stop-color="var(--accent)" stop-opacity="0"/></linearGradient></defs>' +
        area + grid + labels + segments + dots + '</svg>',
      readout: readout,
      caption: captionParts
    };
  }

  function careerTrendHtml(d) {
    var chart = careerState.chart;
    var versions = d.versions || [];
    var hasVersions = versions.length > 0;
    if (!hasVersions) chart.by = 'day';
    if (chart.by === 'version' && chart.metric === 'ahead') chart.metric = 'score';
    var byVersion = chart.by === 'version';
    var cur = d.current || {};
    var curScore = careerNum(cur.score);
    var recent = null;
    var history = d.history || [];
    var targetDay = careerRelativeDay(d.updated) - 7;
    for (var i = history.length - 1; i >= 0; i--) {
      if (!history[i].archive && careerRelativeDay(history[i].t) === targetDay) { recent = history[i]; break; }
    }
    var delta = curScore !== null && recent && careerNum(recent.score) !== null ? curScore - Number(recent.score) : null;
    var deltaHtml = delta === null ? '' : '<small>近 7 天 ' + (delta > 0 ? '+' : '') + delta.toFixed(1) + '</small>';

    var rangeHtml = [[7, '7 天'], [30, '30 天'], [0, '全部']].map(function (r) {
      return '<button type="button" data-career-act="range" data-value="' + r[0] + '" aria-pressed="' + (chart.days === r[0] ? 'true' : 'false') + '">' + r[1] + '</button>';
    }).join('');
    var metricLabels = { score: byVersion ? '最高分' : '评分', rank: byVersion ? '最好排名' : '综合排名', ahead: '超越比例' };
    var metricKeys = byVersion ? ['score', 'rank'] : ['score', 'rank', 'ahead'];
    var metricHtml = metricKeys.map(function (k) {
      return '<button type="button" data-career-act="metric" data-value="' + k + '" aria-pressed="' + (chart.metric === k ? 'true' : 'false') + '">' + metricLabels[k] + '</button>';
    }).join('');
    var byHtml = hasVersions
      ? '<div class="cr-switch" role="group" aria-label="成长记录">' +
          '<button type="button" data-career-act="by" data-value="day" aria-pressed="' + (!byVersion ? 'true' : 'false') + '">按时间</button>' +
          '<button type="button" data-career-act="by" data-value="version" aria-pressed="' + (byVersion ? 'true' : 'false') + '">按版本</button>' +
        '</div>'
      : '';
    var parts = careerChartParts(d);
    return '<section class="cr-card cr-trend">' +
      '<div class="cr-heading cr-heading-wrap"><h3>成长曲线 ' + deltaHtml + '</h3>' +
        '<div class="cr-switch" role="group" aria-label="时间范围">' + rangeHtml + '</div></div>' +
      '<div class="cr-toggles">' +
        '<div class="cr-switch cr-metric" role="group" aria-label="曲线指标">' + metricHtml + '</div>' +
        byHtml +
      '</div>' +
      '<div class="cr-readout">' + parts.readout + '</div>' +
      (parts.svg ? '<div class="cr-plot">' + parts.svg + '</div>' : '') +
      '<small class="cr-caption">' + (parts.caption || []).map(function (p) { return '<span>' + esc(p) + '</span>'; }).join(' · ') + '</small>' +
    '</section>';
  }

  function careerWallHtml(d) {
    if (!d.badges) {
      return '<section class="cr-card cr-wall"><div class="cr-heading"><h3>成就馆</h3></div><p class="cr-empty">正在更新成就，请稍后再试。</p></section>';
    }
    var earned = d.badges.earned || {}, records = d.badges.records || {};
    var all = careerBadgeDefs(d.game, earned, records);
    var count = 0;
    for (var i = 0; i < all.length; i++) if (earned[all[i].id]) count++;
    var filter = careerState.awards || 'all';
    var matched = all.filter(function (b) {
      if (filter === 'earned') return !!earned[b.id];
      if (filter === 'locked') return !earned[b.id];
      return true;
    });
    var expanded = !!careerState.expanded;
    var visible = (filter === 'all' && !expanded) ? matched.slice(0, 6) : matched;
    var cards = visible.map(function (b) {
      var t = earned[b.id];
      var progress;
      if (t) progress = '获得于 ' + careerYmd(t);
      else if (b.recordKey) progress = Math.min(b.goal, Number(records[b.recordKey]) || 0) + ' / ' + b.goal;
      else progress = '待解锁';
      return '<article class="cr-gem' + (t ? ' earned' : '') + '" data-prize="' + esc(b.id) + '" data-grade="' + b.level + '">' +
        careerJewel(b.glyph, b.level) +
        '<div><b>' + esc(b.title) + '</b><small>' + esc(b.rule) + '</small><time>' + esc(progress) + '</time></div>' +
      '</article>';
    }).join('');
    var emptyText = filter === 'locked' ? '已集齐本游戏的全部徽章。' : '还没有解锁徽章，先完成定位并打满 41 局。';
    var noGems = matched.length ? '' : '<p class="cr-empty cr-no-gems">' + esc(emptyText) + '</p>';
    var filterButtons = [['all', '全部'], ['earned', '已获得'], ['locked', '待解锁']].map(function (it) {
      return '<button type="button" data-career-act="awards" data-value="' + it[0] + '" aria-pressed="' + (filter === it[0] ? 'true' : 'false') + '">' + it[1] + '</button>';
    }).join('');
    var expandBtn = (filter === 'all' && all.length > 6)
      ? '<button type="button" class="cr-link cr-expand-wall" data-career-act="awards-toggle" aria-expanded="' + (expanded ? 'true' : 'false') + '">' + (expanded ? '收起 ↑' : '展开 ↓') + '</button>'
      : '';
    return '<section class="cr-card cr-wall' + (expanded ? ' expanded' : '') + '">' +
      '<div class="cr-heading cr-heading-wrap"><h3>成就馆 <small>' + count + ' / ' + all.length + '</small></h3>' +
        '<div class="cr-wall-tools"><div class="cr-switch" role="group" aria-label="筛选成就">' + filterButtons + '</div>' + expandBtn + '</div></div>' +
      (cards ? '<div class="cr-gems">' + cards + '</div>' : '') + noGems +
      '<details class="cr-more"><summary>成就如何获得？</summary>' +
        '<p>各游戏独立记录。策略完成定位且超过 40 个正式计分局后，计入该策略的对战成就。排名类成就要求上榜时已满足门槛。达成后永久保留。</p>' +
        '<p>连胜按同一策略' + (d.game === 'tanks' ? '、同一人数' : '') + '的连续计分局计算。平局、失败或涉及同组对手的对局中断连胜。百连胜要求连续赢 100 局，百胜将军按累计胜场计算。对手分数和名次取赛前最近一次可用的榜单记录。</p>' +
        '<p>近期战绩取当前已定段策略中分数最高的一份，按从早到晚排列，最多展示 20 局。历史最长连胜保留已下线版本的纪录。</p>' +
        '<p>每 10 分钟更新。历史名次按留存榜单和每日回算记录补发，可能遗漏日内短暂达成的成就。</p>' +
      '</details>' +
    '</section>';
  }

  function careerWeekRange(d) {
    var updated = careerNum(d.updated) || Math.floor(Date.now() / 1000);
    var current = careerMonday(updated);
    var earliest = current;
    var rec = (d.badges && d.badges.records) || {};
    var keys = Object.keys(rec.weekly || {});
    var i;
    for (i = 0; i < keys.length; i++) {
      var v = Number(keys[i]);
      if (isFinite(v) && v < earliest) earliest = v;
    }
    var earned = (d.badges && d.badges.earned) || {};
    var ekeys = Object.keys(earned);
    for (i = 0; i < ekeys.length; i++) {
      var em = careerMonday(Number(earned[ekeys[i]]));
      if (em < earliest) earliest = em;
    }
    var hist = d.history || [];
    for (i = 0; i < hist.length; i++) {
      var hm = careerMonday(hist[i].t);
      if (hm < earliest) earliest = hm;
    }
    return { current: current, earliest: careerMonday(earliest), updated: updated };
  }

  function careerWeekLabel(start, current) {
    var prefix = start === current ? '本周 ' : (start === current - CAREER_WEEK ? '上周 ' : (careerYmd(start).slice(0, 4) !== careerYmd(current).slice(0, 4) ? careerYmd(start).slice(0, 4) + ' ' : ''));
    return prefix + careerMd(start) + ' – ' + careerMd(start + 6 * CAREER_DAY);
  }

  function careerWeekStats(d, start) {
    var end = start + CAREER_WEEK;
    var updated = careerNum(d.updated) || Math.floor(Date.now() / 1000);
    var isNow = careerMonday(updated) === start;
    var rec = (d.badges && d.badges.records) || {};
    var weekly = rec.weekly || {};
    var arr = weekly[start] || weekly[String(start)] || [0, 0, 0];
    var played = Number(arr[0]) || 0, won = Number(arr[1]) || 0, drawn = Number(arr[2]) || 0;
    var earned = (d.badges && d.badges.earned) || {};
    var fresh = [];
    var k;
    for (k in earned) {
      if (!Object.prototype.hasOwnProperty.call(earned, k)) continue;
      var ts = Number(earned[k]);
      if (ts >= start && ts < end) fresh.push([k, ts]);
    }
    fresh.sort(function (a, b) { return b[1] - a[1]; });
    var history = d.history || [];
    var points = [];
    for (var i = 0; i < history.length; i++) {
      var p = history[i];
      if (!p.archive && Number(p.t) >= start - CAREER_DAY && Number(p.t) <= Math.min(end, updated)) points.push(p);
    }
    var before = null, samples = [];
    for (var j = 0; j < points.length; j++) {
      if (Number(points[j].t) <= start) before = points[j];
      else samples.push(points[j]);
    }
    var first = before || samples[0] || null;
    var last = samples.length ? samples[samples.length - 1] : null;
    var canCompare = !!(first && last && Number(first.t) < Number(last.t));
    var rank = canCompare && first.rank !== null && first.rank !== undefined && last.rank !== null && last.rank !== undefined ? Number(first.rank) - Number(last.rank) : null;
    var score = canCompare && first.score !== null && first.score !== undefined && last.score !== null && last.score !== undefined ? Math.round((Number(last.score) - Number(first.score)) * 10) / 10 : null;
    return { current: isNow, first: first, last: last, rank: rank, score: score, played: played, won: won, drawn: drawn, fresh: fresh, short: !before };
  }

  function careerWeekHtml(d) {
    var range = careerWeekRange(d);
    var ws = careerNum(careerState.weekStart);
    if (ws === null) ws = range.current;
    if (ws < range.earliest) ws = range.earliest;
    if (ws > range.current) ws = range.current;
    careerState.weekStart = ws;
    var options = '';
    for (var s = range.current; s >= range.earliest; s -= CAREER_WEEK) {
      options += '<option value="' + s + '"' + (s === ws ? ' selected' : '') + '>' + esc(careerWeekLabel(s, range.current)) + '</option>';
    }
    var data = careerWeekStats(d, ws);
    var tank = d.game === 'tanks';
    var losses = Math.max(0, data.played - data.won - data.drawn);
    var outcomes = data.won + ' ' + (tank ? '冠' : '胜') + (data.drawn ? ' · ' + data.drawn + ' 平' : '') + ' · ' + losses + ' ' + (tank ? '未夺冠' : '负');
    function delta(value, isRank) {
      if (value === null || value === undefined) return '—';
      if (value === 0) return '持平';
      if (value > 0) return (isRank ? '↑ ' : '+') + (isRank ? Math.abs(value) : Math.abs(value).toFixed(1));
      return (isRank ? '↓ ' : '−') + (isRank ? Math.abs(value) : Math.abs(value).toFixed(1));
    }
    function detail(key) {
      if (!data.last || data.last[key] === null || data.last[key] === undefined) return '暂无记录';
      var prefix = data.first && Number(data.first.t) !== Number(data.last.t) && data.first[key] !== null && data.first[key] !== undefined ? careerShown(key, data.first[key]) + ' → ' : '';
      return prefix + careerShown(key, data.last[key]);
    }
    function stat(label, text, note, change) {
      var cls = change > 0 ? ' gain' : (change < 0 ? ' drop' : '');
      return '<div><small>' + esc(label) + '</small><strong class="' + cls.trim() + '">' + esc(text) + '</strong><small>' + esc(note) + '</small></div>';
    }
    var rankValue = data.rank;
    var scoreValue = data.score;
    var statsHtml =
      stat('计分对局', String(data.played), data.played ? outcomes : '暂无对局', 0) +
      stat(tank ? '冠军率' : '胜率', careerPct(data.won, data.played), data.played ? (data.won + ' 场' + (tank ? '夺冠' : '获胜')) : '暂无对局', 0) +
      stat('综合名次', delta(rankValue, true), detail('rank'), rankValue) +
      stat(d.game === 'carbon' ? '展示分变化' : '评分变化', delta(scoreValue, false), detail('score'), scoreValue);
    var earned = (d.badges && d.badges.earned) || {};
    var records = (d.badges && d.badges.records) || {};
    var defs = careerBadgeDefs(d.game, earned, records);
    var titles = {};
    for (var di = 0; di < defs.length; di++) titles[defs[di].id] = defs[di].title;
    var minted = [];
    for (var fi = 0; fi < data.fresh.length; fi++) {
      var title = titles[data.fresh[fi][0]];
      if (title) minted.push(title);
    }
    var asof = [];
    if (data.short && data.last) asof.push('周内首次记录 ' + careerMd(data.first.t) + ' 起');
    if (data.last && Number(data.last.t) < (data.current ? range.updated : ws + CAREER_WEEK) - CAREER_DAY) asof.push('末次记录 ' + careerMd(data.last.t));
    var asofText = asof.join(' · ');
    var earnedHtml = '<div class="cr-earned"><b>新增成就 <em>' + data.fresh.length + '</em></b>' +
      (minted.length ? minted.map(function (n) { return '<span>' + esc(n) + '</span>'; }).join('') : '<small>' + (data.current ? '本周暂无新成就' : '该周暂无新成就') + '</small>') +
      '</div>';
    var prevDisabled = ws <= range.earliest ? ' disabled' : '';
    var nextDisabled = ws >= range.current ? ' disabled' : '';
    return '<section class="cr-card cr-week">' +
      '<div class="cr-heading cr-heading-wrap"><h3>每周战报</h3>' +
        '<div class="cr-week-nav">' +
          '<button type="button" aria-label="前一周" data-career-act="week-prev"' + prevDisabled + '>‹</button>' +
          '<select aria-label="选择战报周次" data-career-week-select>' + options + '</select>' +
          '<button type="button" aria-label="后一周" data-career-act="week-next"' + nextDisabled + '>›</button>' +
        '</div>' +
      '</div>' +
      '<div class="cr-week-stats">' + statsHtml + '</div>' +
      (asofText ? '<small class="cr-asof">' + esc(asofText) + '</small>' : '') +
      earnedHtml +
      '<details class="cr-more"><summary>战报怎么算？</summary>' +
        '<p>北京时间周一零点起算。统计本账号全部策略的正式计分局，同局只计一次，排除纯账号内对战。' + (tank ? '任一参赛策略夺冠即计一冠。' : '') + '</p>' +
        '<p>排名与分数取已定位策略中最高分的记录，与周初可用记录比较。缺少周初记录时从周内首次记录起算。历史名次和分数可能来自按日回算。</p>' +
      '</details>' +
    '</section>';
  }

  function careerGoalData(d, key) {
    var now = d.current ? careerNum(d.current[key]) : null;
    var record = d.best ? careerNum(d.best[key]) : null;
    if (now === null || record === null) return { status: '等待记录', hit: false };
    var gap = Math.max(0, Math.round((key === 'rank' ? now - record : record - now) * 10) / 10);
    return {
      gap: gap,
      hit: gap === 0,
      status: gap === 0 ? '已达最佳' : '还差 ' + (key === 'rank' ? gap + ' 名' : gap.toFixed(1) + (key === 'ahead' ? ' 个百分点' : ' 分'))
    };
  }

  function careerGoalsHtml(d) {
    var rows = ['score', 'rank', 'ahead'].map(function (k) {
      var info = careerGoalData(d, k);
      var label = k === 'score' ? (d.game === 'carbon' ? '展示分' : '评分') : (k === 'rank' ? '综合排名' : '超越比例');
      var now = careerShown(k, d.current ? d.current[k] : null);
      var best = careerShown(k, d.best ? d.best[k] : null);
      return '<div class="cr-goal-row"><div><b>' + esc(label) + '</b><span class="' + (info.hit ? 'reached' : '') + '">' + (info.hit ? '✓ ' : '') + esc(info.status) + '</span></div>' +
        '<div><strong>' + esc(now) + '</strong><small>个人最佳 <b>' + esc(best) + '</b></small></div></div>';
    }).join('');
    return '<aside class="cr-card cr-goals"><h3>超越自己</h3>' + rows + '</aside>';
  }

  function careerHonorMedal(rank) {
    var tier = rank <= 3 ? rank : (rank <= 10 ? 4 : 5);
    return '<svg class="cr-medal" data-place="' + tier + '" viewBox="0 0 52 62" aria-hidden="true">' +
      '<path d="M12 36 7 60l11-6 6 6 3-18 3 18 6-6 10 6-6-24Z" fill="currentColor" opacity=".58"/>' +
      '<path d="M26 1 40 6 50 19 49 33 39 45 26 50 12 45 3 33 2 19 12 6Z" fill="currentColor"/>' +
      '<circle cx="26" cy="25.5" r="19" fill="#161926" opacity=".82"/>' +
      '<circle cx="26" cy="25.5" r="16.5" fill="none" stroke="currentColor" opacity=".38"/>' +
      '<path d="M26 12l4.5 9.2 10 .9-7.4 7 2.2 9.8L26 34.2 16.7 38.9l2.2-9.8-7.4-7 10-.9z" fill="currentColor"/>' +
      '<path d="M6 19 12 7 25 2 40 7 21 6Z" fill="white" opacity=".45"/>' +
    '</svg>';
  }

  function careerHonorsHtml(d) {
    var records = (d.badges && d.badges.records && d.badges.records.honors) || [];
    if (!records.length) {
      return '<section class="cr-card cr-honors"><div class="cr-heading"><h3>个人荣誉墙</h3></div><p class="cr-empty">暂未登上双周榜。每期前 200 名会保留在这里。</p></section>';
    }
    var groups = {};
    var periodOrder = [];
    var bestRank = null;
    for (var i = 0; i < records.length; i++) {
      var row = records[i];
      if (!groups[row.period]) { groups[row.period] = []; periodOrder.push(row.period); }
      groups[row.period].push(row);
      if (bestRank === null || Number(row.rank) < bestRank) bestRank = Number(row.rank);
    }
    periodOrder.sort(function (a, b) { return a < b ? 1 : (a > b ? -1 : 0); });
    var boardLabels = { heavy: '大模型榜', light: '轻量榜', overall: '综合榜' };
    function scoreText(r) {
      var n = careerNum(r.score);
      return (n === null ? '—' : n.toFixed(1)) + (d.game === 'carbon' && r.period < '2026-12-01' ? '（估算）' : '');
    }
    var expanded = !!careerState.honorsExpanded;
    var shownPeriods = expanded ? periodOrder : periodOrder.slice(0, 4);
    var cards = shownPeriods.map(function (period) {
      var group = groups[period].slice().sort(function (a, b) {
        return Number(a.rank) - Number(b.rank) || String(a.board).localeCompare(String(b.board));
      });
      var head = group[0];
      var other = null;
      for (var gi = 0; gi < group.length; gi++) if (group[gi].board !== head.board) { other = group[gi]; break; }
      var rowsHtml = group.map(function (r) {
        var ownName = (!d.public && r.name) ? '<strong data-no-i18n>' + esc(r.name) + '</strong>' : '';
        return '<li><b>#' + Math.round(Number(r.rank)) + '</b><div>' + ownName + '<small>' + esc(boardLabels[r.board] || r.board) + ' · ' + esc(scoreText(r)) + ' 分</small></div></li>';
      }).join('');
      return '<details class="cr-honor"><summary>' +
        '<div class="cr-edition"><time>' + esc(period) + '</time><span>' + group.length + ' 份上榜</span></div>' +
        '<div class="cr-podium">' + careerHonorMedal(Number(head.rank)) + '<div>' +
          '<strong>#' + Math.round(Number(head.rank)) + '</strong><b>' + esc(boardLabels[head.board] || head.board) + '</b>' +
          '<small>' + esc(other ? (boardLabels[other.board] || other.board) + ' #' + Math.round(Number(other.rank)) : scoreText(head) + ' 分') + '</small>' +
        '</div></div>' +
        '<div class="cr-honor-more"><span>查看名次</span><span>收起名次</span></div>' +
      '</summary><ol>' + rowsHtml + '</ol></details>';
    }).join('');
    var toggle = periodOrder.length > 4
      ? '<button type="button" class="cr-link cr-honors-toggle" data-career-act="honors-toggle" aria-expanded="' + (expanded ? 'true' : 'false') + '">' + (expanded ? '收起往期 ↑' : '展开往期 ↓') + '</button>'
      : '';
    return '<section class="cr-card cr-honors">' +
      '<div class="cr-heading"><h3>个人荣誉墙</h3></div>' +
      '<p>上榜 ' + periodOrder.length + ' 期　·　最佳名次 #' + bestRank + '　·　' + records.length + ' 份上榜记录</p>' +
      '<div class="cr-editions">' + cards + '</div>' + toggle +
    '</section>';
  }

  function careerFireSeal() {
    return '<svg class="cr-flame" viewBox="0 0 104 100" aria-hidden="true">' +
      '<path fill="#ffb444" d="M54 10c24 25 1 34 12 38q7-3 8-14c16 20 6 48-21 49-20 0-32-13-28-32 2-8 6-13 12-17-3 9 0 15 4 16C40 36 59 28 54 10Z"/>' +
      '<path fill="#ffe58a" d="M51 83c-17-4-17-19-8-27-1 6 2 8 5 9 6-5 8-13 7-20 18 17 13 35-4 38Z"/>' +
      '<path d="M31 84 52 90 73 84 52 97Z" fill="#ef9b4d"/>' +
    '</svg>';
  }

  function careerStreakHtml(d) {
    if (!d.badges) return '';
    var multi = d.game === 'tanks';
    var rec = d.badges.records || {};
    var track = multi ? (careerState.streakTrack || '2') : '2';
    if (multi && ['2', '4', '6'].indexOf(track) < 0) track = '2';
    var info = (rec.streaks && rec.streaks[track]) || {};
    var wins = Number(rec['best' + track]) || 0;
    var unit = track !== '2' ? '连冠' : '连胜';
    var steps = track !== '2' ? [3, 5, 10] : [10, 20, 50, 100];
    var next = null;
    for (var si = 0; si < steps.length; si++) if (steps[si] > wins) { next = steps[si]; break; }
    function holder(t) {
      if (!t || d.public) return '';
      var arr = d.versions || [];
      for (var i = 0; i < arr.length; i++) if (Number(arr[i].entered) === Number(t)) return arr[i].name || '';
      var subs = d.submissions || [];
      for (var j = 0; j < subs.length; j++) if (Number(subs[j].created) === Number(t)) return subs[j].name || '';
      return '';
    }
    var title = holder(info.holder);
    var current = holder(info.current);
    var dates = '';
    if (info.first && info.last) {
      dates = careerYmd(info.first) === careerYmd(info.last)
        ? careerYmd(info.first) + '　' + careerHm(info.first) + ' – ' + careerHm(info.last)
        : careerYmd(info.first) + ' 至 ' + careerYmd(info.last);
    }
    var recent = String(info.recent || '').split('').filter(function (c) { return c === 'W' || c === 'D' || c === 'L'; });
    function count(k) { var n = 0; for (var i = 0; i < recent.length; i++) if (recent[i] === k) n++; return n; }
    var result = { W: multi ? '夺冠' : '胜', D: '平', L: multi ? '未夺冠' : '负' };
    var played = recent.length;
    var countW = count('W'), countD = count('D'), countL = count('L');
    var recap = countW + ' ' + result.W + '　' + (countD ? countD + ' 平　' : '') + countL + ' ' + result.L;
    var stepsHtml = steps.map(function (n) {
      return '<li class="' + (n <= wins ? 'lit' : '') + '"><i></i>' + n + '</li>';
    }).join('');
    var strip = recent.map(function (v, i) {
      var tip = (i === played - 1 ? '最近一局' : '倒数第 ' + (played - i) + ' 局') + ' · ' + (result[v] || v);
      return '<i data-result="' + esc(v) + '" title="' + esc(tip) + '"></i>';
    }).join('');
    var trackSwitch = multi
      ? '<div class="cr-switch" role="group" aria-label="对战人数">' + [2, 4, 6].map(function (n) {
          return '<button type="button" data-career-act="streak" data-track="' + n + '" aria-pressed="' + (track === String(n) ? 'true' : 'false') + '">' + n + ' 人</button>';
        }).join('') + '</div>'
      : '<small>正式计分局</small>';
    var goal = next ? '下一目标 <b>' + next + ' ' + unit + '</b> · 比纪录多 ' + (next - wins) + ' 局' : '已集齐全部' + unit + '徽章';
    return '<aside class="cr-card cr-form">' +
      '<div class="cr-heading"><h3>连胜纪录</h3>' + trackSwitch + '</div>' +
      '<div class="cr-form-body">' +
        '<div class="cr-record"><div><strong>' + (wins || '—') + '</strong><b>' + unit + '</b></div>' + careerFireSeal() + '</div>' +
        '<div class="cr-holder">' + (title ? '<b data-no-i18n title="' + esc(title) + '">' + esc(title) + '</b>' : '') +
          '<time>' + esc(dates || (wins ? '历史最佳' : '完成定位且超过 40 局后计入')) + '</time></div>' +
        '<ol class="cr-steps" aria-label="' + unit + '里程碑">' + stepsHtml + '</ol>' +
        '<small class="cr-goal">' + goal + '</small>' +
        '<div class="cr-recent">' +
          '<div class="cr-heading"><b>定段最高分策略近况</b><span>' + (played ? '近 ' + played + ' 局' : '') + '</span></div>' +
          (played
            ? (current ? '<small data-no-i18n title="' + esc(current) + '">' + esc(current) + '</small>' : '') +
              '<div class="cr-strip" role="img" aria-label="从早到晚，' + esc(recent.map(function (v) { return result[v]; }).join('，')) + '">' + strip + '</div>' +
              '<div class="cr-heading"><span>' + esc(recap) + '</span><b>' + (multi ? '冠军率' : '胜率') + ' ' + careerPct(countW, played) + '</b></div>'
            : '<p>暂无已定段策略的对局</p>') +
        '</div>' +
      '</div>' +
    '</aside>';
  }

  function careerHighlightsHtml(d) {
    var events = d.breakthroughs || [];
    var captions = { rank: '综合排名升至', score: '最高分刷新至', ahead: '超越玩家达到' };
    var list = events.map(function (e) {
      var name = d.public ? trText('个人纪录') : (e.name || trText('个人纪录'));
      return '<li><time>' + careerMd(e.t) + '</time><b data-no-i18n>' + esc(name) + '</b><span>' + esc(captions[e.metric] || e.metric) + ' <strong>' + careerShown(e.metric, e.value) + '</strong></span></li>';
    }).join('');
    return '<section class="cr-card cr-news"><div class="cr-heading"><h3>最近突破</h3></div>' +
      (list ? '<ol>' + list + '</ol>' : '<p class="cr-empty">首次刷新个人纪录后，突破记录会出现在这里。</p>') +
    '</section>';
  }

  function careerSubmissionsHtml(d) {
    var subs = d.submissions || [];
    if (!subs.length) return '';
    var rows = subs.slice(0, 5).map(function (s) {
      return '<div class="cr-log-row"><time>' + careerMd(s.created) + ' ' + careerHm(s.created) + '</time><b data-no-i18n>' + esc(s.name || '未命名策略') + '</b></div>';
    }).join('');
    return '<section class="cr-card cr-log"><div class="cr-heading"><h3>近期提交</h3></div><div class="cr-log-list">' + rows + '</div></section>';
  }

  function careerRulesHtml(d) {
    var div = d.division || null;
    var levels = CAREER_TIERS.map(function (label, i) {
      return '<div data-tier="' + i + '">' + careerEmblem(i) + '<b>' + label + '</b><small>' + (i ? '≥ ' + CAREER_THRESHOLDS[i] + '%' : '起始段位') + '</small></div>';
    }).join('');
    var paragraphs = '';
    if (div && div.tier !== null && div.tier !== undefined) {
      var divName = d.public ? '已完成定位' : (div.name || d.name || '');
      paragraphs += '<p>定段策略 <b' + (d.public ? ' data-no-i18n' : '') + '>' + esc(divName) + '</b> · ' + (Number(div.games) || 0) + ' 局 · 超越 ' + careerShown('ahead', div.ahead) + ' 的已定段对手。</p>';
    }
    paragraphs += '<p>三个游戏独立定段。每个账号只取已完成定位且超过 40 局的最高分在线策略，按超过的其他定段账号比例划分段位。同分不算超越。</p>';
    paragraphs += '<p>成长曲线取已完成定位的最高分在线策略，不限 40 局。综合排名按全部在榜策略排序，超越比例按参赛账号去重，排除平台示例和自己。两项的统计对象不同。</p>';
    paragraphs += '<p>王者分五个星级。超越比例达到 95%、96%、97%、98%、99%，依次为一至五星。</p>';
    if (!d.public) paragraphs += '<p>按版本查看时，横轴按提交先后排列，纵轴取各版本定位后记录到的最高分或最好排名。两项纪录分别保留，已下线版本也计入。</p>';
    paragraphs += '<p>北京时间每 10 分钟更新。' + careerYmd(d.since) + ' 之前按历史对局和批次回算，名次、超越比例和展示分为估算，可能漏掉日内短暂峰值。' +
      (d.game === 'carbon' ? '11 月前沿用旧计分值，11 月起按当期参照策略估算展示分。部分分数纪录来自实际对局结算。' : (d.game === 'tanks' ? '12 月 23 日调整综合分公式，跨期分数仅供参考。' : '')) + '</p>';
    return '<details class="cr-card cr-rules"><summary>段位和曲线怎么算？</summary>' +
      '<div class="cr-levels">' + levels + '</div>' + paragraphs +
    '</details>';
  }

  function careerOriginLabel(d, key) {
    var p = d.origins && d.origins[key];
    if (!p) return '';
    var name = d.public ? '个人纪录' : (p.name || '个人纪录');
    return name + ' · ' + careerMd(p.t) + (p.source === 'live' ? '' : ' · 回算');
  }

  function careerIdentityHtml(d, st) {
    var game = st.game;
    var meta = GAME_META[game] || GAME_META.carbon;
    var isPublic = !!d.public;
    var name = d.name || (st.self && state.user ? state.user.name : '—');
    var actions = [];
    if (st.fromDetail) actions.push('<button type="button" class="btn ghost small" data-act="career-back">← 返回策略</button>');
    if (isPublic) actions.push('<button type="button" class="btn ghost small" data-act="career-self" data-game="' + esc(game) + '">我的主页</button>');
    else actions.push('<button type="button" class="btn ghost small" data-act="go-mine">我的策略</button>');
    var webPath = meta.webPath + '#player' + (isPublic && st.authorId ? '/author/' + encodeURIComponent(st.authorId) : '');
    actions.push('<button type="button" class="btn ghost small" data-act="web" data-web="' + esc(webPath) + '">官网主页 ↗</button>');
    var header = '<div class="cr-head">' +
      '<div class="cr-account">' + avatarSlotHtml(name, 'cr-avatar') +
        '<div><small>' + esc(meta.full) + ' · ' + (isPublic ? '作者主页' : '个人主页') + '</small><h2 data-no-i18n>' + esc(name) + '</h2></div></div>' +
      careerStandingHtml(d) +
      '<div class="cr-actions">' + actions.join('') + '</div>' +
    '</div>';
    var cur = d.current || {}, best = d.best || {};
    var hasCur = cur.score !== null && cur.score !== undefined;
    var lead = hasCur ? (isPublic ? '当前最佳' : (cur.name || '当前最佳')) : '暂无已定位的在线策略';
    var originScore = careerOriginLabel(d, 'score');
    var originRank = careerOriginLabel(d, 'rank');
    var rankNote = '历史最佳 ' + careerShown('rank', best.rank) + (originRank ? '<br>' + esc(originRank) : '');
    var aheadNote = hasCur && cur.total !== null && cur.total !== undefined ? cur.total + ' 个已定位账号' : '历史最高 ' + careerShown('ahead', best.ahead);
    var metrics = '<div class="cr-metrics">' +
      '<div data-metric="current"><span>' + (d.game === 'carbon' ? '当前展示分' : '当前评分') + '</span><strong>' + careerShown('score', cur.score) + '</strong><small>' + esc(lead) + '</small></div>' +
      '<div data-metric="best"><span>历史最高分</span><strong>' + careerShown('score', best.score) + '</strong><small>' + esc(originScore || '已记录最高分') + '</small></div>' +
      '<div data-metric="rank"><span>综合排名</span><strong>' + careerShown('rank', cur.rank) + '</strong><small>' + rankNote + '</small></div>' +
      '<div data-metric="ahead"><span>超越玩家</span><strong>' + careerShown('ahead', cur.ahead) + '</strong><small>' + esc(aheadNote) + '</small></div>' +
    '</div>';
    return '<section class="cr-card cr-identity">' + header + metrics + '</section>';
  }

  function careerCloseBtn() {
    return '<button type="button" class="icon-btn sheet-close" data-act="close" aria-label="关闭">' + ICONS.close + '</button>';
  }

  function careerErrorHtml(st) {
    var isPublic = !st.self;
    if (st.self && st.status === 401) {
      return '<div class="cr-state cr-error" data-career-error="401">' +
        '<div class="cr-state-icon">' + ICONS.user + '</div>' +
        '<h3>登录后查看自己的主页</h3>' +
        '<p>登录后可查看自己的段位、历史最佳和成长曲线。</p>' +
        '<div class="cr-state-actions">' +
          '<button type="button" class="btn primary small block" data-act="career-login">登录 / 注册</button>' +
          '<button type="button" class="btn ghost small block" data-act="close">关闭</button>' +
        '</div>' +
      '</div>';
    }
    if (isPublic && st.status === 404) {
      return '<div class="cr-state cr-error" data-career-error="404">' +
        '<div class="cr-state-icon">' + ICONS.user + '</div>' +
        '<h3>暂时无法查看作者主页</h3>' +
        '<p>新入榜的作者会在下一轮更新后显示。已下线策略的入口不再有效。</p>' +
        '<div class="cr-state-actions">' +
          (st.fromDetail ? '<button type="button" class="btn primary small block" data-act="career-back">← 返回策略</button>' : '') +
          '<button type="button" class="btn ghost small block" data-act="close">返回榜单</button>' +
        '</div>' +
      '</div>';
    }
    var msg = (st.error && st.error.message) ? st.error.message : '请稍后重试。';
    return '<div class="cr-state cr-error" data-career-error="' + esc(String(st.status || 0)) + '">' +
      '<div class="cr-state-icon">' + ICONS.wifi + '</div>' +
      '<h3>暂时无法加载主页</h3><p>' + esc(msg) + '</p>' +
      '<div class="cr-state-actions">' +
        '<button type="button" class="btn primary small block" data-act="career-retry">重试</button>' +
        (st.fromDetail ? '<button type="button" class="btn ghost small block" data-act="career-back">← 返回策略</button>' : '') +
        '<button type="button" class="btn ghost small block" data-act="close">' + (isPublic ? '返回榜单' : '关闭') + '</button>' +
      '</div>' +
    '</div>';
  }

  function careerSheetHtml(st) {
    var meta = GAME_META[st.game] || GAME_META.carbon;
    var head = '<div class="sheet-head"><div><h2>' + (st.self ? '个人主页' : '作者主页') + '</h2>' +
      '<div class="sub">' + esc(meta.full) + ' · ' + (st.self ? '我的成长记录' : '公开成长记录') + '</div></div>' + careerCloseBtn() + '</div>';
    if (st.loading) {
      return '<div class="cr-wrap">' + head +
        '<div class="cr-state cr-loading"><span class="cr-spinner" aria-hidden="true"></span><p>' + (st.self ? '正在加载个人主页…' : '正在加载作者主页…') + '</p></div>' +
      '</div>';
    }
    if (st.error || !st.data) {
      return '<div class="cr-wrap">' + head + careerErrorHtml(st) + '</div>';
    }
    var d = st.data;
    var hasData = (d.history && d.history.length > 0) || (d.versions && d.versions.length > 0);
    var sections = [careerIdentityHtml(d, st)];
    if (d.badges) {
      if (hasData) sections.push(careerTrendHtml(d));
      sections.push(careerStreakHtml(d));
    } else if (hasData) {
      sections.push(careerTrendHtml(d));
    } else {
      var introTitle = d.public ? '等待首份策略完成定位' : ((d.submissions && d.submissions.length) ? '等待完成定位' : '从第一份策略开始');
      sections.push('<section class="cr-card cr-intro"><h3>' + introTitle + '</h3>' +
        '<p>首个在线策略完成定位后，这里就会记录评分、综合排名和超越比例。</p>' +
        '<button type="button" class="btn primary small" data-act="web" data-web="' + esc(meta.webPath) + '#guide">参赛指南</button>' +
      '</section>');
    }
    if (d.badges) {
      sections.push(careerWeekHtml(d));
      sections.push(careerGoalsHtml(d));
    }
    sections.push(careerWallHtml(d));
    if (d.badges) sections.push(careerHonorsHtml(d));
    if (hasData) sections.push(careerHighlightsHtml(d));
    sections.push(careerSubmissionsHtml(d));
    sections.push(careerRulesHtml(d));
    sections.push('<small class="cr-time">更新于 ' + careerMd(d.updated) + ' ' + careerHm(d.updated) + ' · 北京时间 · ' + (d.public ? '公开主页' : '按版本记录和近期提交仅自己可见') + '</small>');
    return '<div class="cr-wrap">' + head + sections.filter(Boolean).join('') + '</div>';
  }

  function paintCareerSheet() {
    if (!careerState) return;
    var sh = $('sheet');
    var isOpen = sh && !sh.hidden && sh.getAttribute('data-sheet-kind') === 'career';
    var html = careerSheetHtml(careerState);
    if (isOpen) {
      var top = sh.scrollTop;
      $('sheetContent').innerHTML = html;
      sh.scrollTop = top;
      if (needsLocalize()) localizeNode($('sheetContent'));
    } else {
      openSheet(html, careerState.game, 'career');
    }
  }

  function openCareerSheet(game, strategyId, opts) {
    if (game !== 'carbon' && game !== 'mr' && game !== 'tanks') game = state.tab || 'carbon';
    var o = opts || {};
    var authorId = strategyId ? String(strategyId) : '';
    var fromDetail = o.fromDetail && o.fromDetail.game && o.fromDetail.id ? { game: o.fromDetail.game, id: o.fromDetail.id } : null;
    careerState = {
      game: game, authorId: authorId, self: !authorId, data: null, loading: true, error: null, status: 0,
      chart: { metric: 'score', days: 0, by: 'day' },
      weekStart: null, awards: 'all', expanded: false, honorsExpanded: false, streakTrack: '2',
      fromDetail: fromDetail
    };
    var localSeq = ++careerSeq;
    paintCareerSheet();
    var param = careerGameParam(game);
    var path = authorId ? '/api/career/' + param + '/' + encodeURIComponent(authorId) : '/api/me/career/' + param;
    api('GET', path).then(function (data) {
      if (localSeq !== careerSeq || !careerState) return;
      if (!data || data.game !== param || (!!authorId) !== !!data.public) {
        var bad = new Error('个人主页数据格式异常');
        bad.status = 0;
        throw bad;
      }
      careerState.loading = false;
      careerState.data = data;
      careerState.chart.by = (data.history && data.history.length) ? 'day' : ((data.versions && data.versions.length) ? 'version' : 'day');
      careerState.weekStart = careerMonday(careerNum(data.updated) || Math.floor(Date.now() / 1000));
      paintCareerSheet();
    }).catch(function (err) {
      if (localSeq !== careerSeq || !careerState) return;
      careerState.loading = false;
      careerState.error = err || new Error('加载失败');
      careerState.status = (err && err.status) || 0;
      paintCareerSheet();
    });
  }

  function handleCareerControl(el) {
    if (!careerState || !careerState.data) return;
    var act = el.getAttribute('data-career-act');
    var val = el.getAttribute('data-value');
    if (act === 'range') {
      careerState.chart.days = Number(val) || 0;
      paintCareerSheet();
    } else if (act === 'metric') {
      if (val === 'score' || val === 'rank' || val === 'ahead') {
        if (careerState.chart.by === 'version' && val === 'ahead') return;
        careerState.chart.metric = val;
        paintCareerSheet();
      }
    } else if (act === 'by') {
      if (val !== 'day' && val !== 'version') return;
      if (val === 'version' && !(careerState.data.versions && careerState.data.versions.length)) return;
      careerState.chart.by = val;
      if (val === 'version' && careerState.chart.metric === 'ahead') careerState.chart.metric = 'score';
      paintCareerSheet();
    } else if (act === 'awards') {
      if (val === 'all' || val === 'earned' || val === 'locked') {
        careerState.awards = val;
        careerState.expanded = false;
        paintCareerSheet();
      }
    } else if (act === 'awards-toggle') {
      careerState.expanded = !careerState.expanded;
      paintCareerSheet();
    } else if (act === 'honors-toggle') {
      careerState.honorsExpanded = !careerState.honorsExpanded;
      paintCareerSheet();
    } else if (act === 'streak') {
      var track = el.getAttribute('data-track');
      if (track === '2' || track === '4' || track === '6') {
        careerState.streakTrack = track;
        paintCareerSheet();
      }
    } else if (act === 'week-prev' || act === 'week-next') {
      var range = careerWeekRange(careerState.data);
      var nextStart = careerState.weekStart + (act === 'week-prev' ? -CAREER_WEEK : CAREER_WEEK);
      if (nextStart < range.earliest) nextStart = range.earliest;
      if (nextStart > range.current) nextStart = range.current;
      if (nextStart !== careerState.weekStart) {
        careerState.weekStart = nextStart;
        paintCareerSheet();
      }
    }
  }

  /* ---------------- 双周榜归档（官网新版功能） ---------------- */
  function fortnightGameParam(game) { return game === 'mr' ? 'microrts' : (game === 'tanks' ? 'tanks' : 'carbon'); }
  function fortnightBoardLabel(game, board) {
    if (game === 'carbon') return FORTNIGHT_TRACKS[board === 'light' ? 'light' : 'heavy'];
    return '综合榜';
  }
  function fortnightBoardPath(game, board, period) {
    var g = fortnightGameParam(game);
    var p = encodeURIComponent(period);
    if (game === 'carbon') {
      return '/api/ui/fortnight/' + g + '/' + (board === 'light' ? 'light' : 'heavy') + '/' + p + '.json';
    }
    var path = '/api/ui/fortnight/' + g + '/' + p + '.json';
    if (game === 'tanks') path += '?score=p50-p95-v1';
    return path;
  }
  function loadFortnightIndex(force) {
    if (!force && fortnightIndexCache) return Promise.resolve(fortnightIndexCache);
    return api('GET', FORTNIGHT_INDEX_PATH).then(function (data) {
      if (!data || !Array.isArray(data.items)) throw new Error('双周榜归档数据格式异常');
      fortnightIndexCache = data;
      return data;
    });
  }
  function fortnightPeriodsFor(index, game, board) {
    var param = fortnightGameParam(game);
    var out = [], seen = {};
    var items = (index && index.items) || [];
    for (var i = 0; i < items.length; i++) {
      var it = items[i];
      if (!it || it.game !== param || it.status !== 'archived' || !it.period) continue;
      if (game === 'carbon' ? it.board !== board : !!it.board) continue;
      if (seen[it.period]) continue;
      seen[it.period] = true;
      out.push(it.period);
    }
    out.sort(function (a, b) { return a < b ? 1 : (a > b ? -1 : 0); });
    return out;
  }
  function loadFortnightDoc(game, board, period, force) {
    var path = fortnightBoardPath(game, board, period);
    if (!force && fortnightDocsCache[path]) return Promise.resolve(fortnightDocsCache[path]);
    return api('GET', path).then(function (doc) {
      if (!doc || !Array.isArray(doc.rows)) throw new Error('双周榜归档数据格式异常');
      fortnightDocsCache[path] = doc;
      return doc;
    });
  }

  function fortnightSheetHtml() {
    var st = fortnightState;
    var meta = GAME_META[st.game];
    var subText = trText(meta.full) + ' · ' + trText('已冻结归档');
    var head = '<div class="sheet-head"><div><h2>双周榜归档</h2><div class="sub">' + esc(subText) + '</div></div>' +
      '<button type="button" class="icon-btn sheet-close" data-act="close" aria-label="关闭">' + ICONS.close + '</button></div>';
    var tabs = '';
    if (st.game === 'carbon') {
      tabs = '<div class="fn-tabs" role="group" aria-label="双周榜榜单">' +
        '<button type="button" data-fn-act="board" data-value="heavy" aria-pressed="' + (st.board === 'heavy') + '">大模型榜</button>' +
        '<button type="button" data-fn-act="board" data-value="light" aria-pressed="' + (st.board === 'light') + '">轻量榜</button>' +
      '</div>';
    }
    return '<div class="fn-wrap">' + head + tabs + '<div id="fnBody">' + fortnightBodyHtml() + '</div></div>';
  }

  function fortnightBodyHtml() {
    var st = fortnightState;
    if (!st) return '';
    if (st.error) {
      return '<div class="fn-state"><h3>暂时无法读取双周榜</h3><p>请检查网络连接后重试。</p>' +
        '<button type="button" class="btn primary small" data-fn-act="retry">重试</button></div>';
    }
    if (st.empty) {
      return '<div class="fn-state"><h3>暂无双周榜归档</h3><p>官网发布下一期双周榜后会显示在这里。</p></div>';
    }
    var parts = [];
    if (st.periods && st.periods.length) {
      var periodsHtml = '';
      for (var i = 0; i < st.periods.length; i++) {
        var p = st.periods[i];
        periodsHtml += '<button type="button" class="fn-period' + (p === st.period ? ' active' : '') + '" data-fn-act="period" data-value="' + esc(p) + '">' +
          esc(p) + (i === 0 ? '<small>最新</small>' : '') + '</button>';
      }
      parts.push('<div class="fn-periods-wrap"><div class="fn-periods" role="group" aria-label="选择双周榜期次">' + periodsHtml + '</div></div>');
      parts.push('<div class="fn-next">下期归档 ' + esc(st.next || '—') + ' 00:00（北京时间）</div>');
    }
    if (st.loading) {
      parts.push('<div class="fn-loading"><span class="fn-spin" aria-hidden="true"></span><span>正在读取双周榜…</span></div>');
      return parts.join('');
    }
    if (!st.doc) {
      parts.push('<div class="fn-state"><h3>暂无双周榜归档</h3><p>官网发布下一期双周榜后会显示在这里。</p></div>');
      return parts.join('');
    }
    var doc = st.doc;
    var game = st.game;
    var boardLabel = fortnightBoardLabel(game, st.board);
    var estimated = doc.scale === 'estimate';
    var sourceText = doc.source === 'reconstructed' ? '历史回算' : '零点快照';
    var count = numOrNull(doc.count);
    if (count === null) count = (doc.rows || []).length;
    var badges = '<span class="fn-chip frozen">已冻结</span>' + (estimated ? '<span class="fn-chip est">估算展示分</span>' : '');
    parts.push(
      '<div class="fn-card">' +
        '<div class="fn-card-head"><h3><span aria-hidden="true">本期榜单</span><span class="sr-only">' + esc(boardLabel) + '</span></h3><div class="fn-chips">' + badges + '</div></div>' +
        '<p class="fn-note">北京时间 ' + esc(doc.period || st.period) + ' 00:00 · ' + esc(sourceText) + ' · 共 ' + fmtInt(count) + ' 名</p>' +
        '<p class="fn-note fn-note-sub">每期保留前 200 名，归档后名次和分数固定。</p>' +
        '<div class="fn-search"><span class="fn-search-ico" aria-hidden="true">' + ICONS.search + '</span>' +
          '<input id="fnQuery" type="search" placeholder="搜索策略或作者" aria-label="搜索策略或作者" value="' + esc(st.query || '') + '" autocapitalize="off" autocomplete="off" spellcheck="false">' +
          '<button type="button" class="list-search-clear" data-fn-act="fn-clear" aria-label="清除搜索"' + (st.query ? '' : ' hidden') + '><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg></button>' +
        '</div>' +
        '<div class="fn-result-meta" id="fnResultMeta"></div>' +
      '</div>'
    );
    var rows = doc.rows || [];
    var rowsHtml = '';
    for (var j = 0; j < rows.length; j++) {
      var r = rows[j] || {};
      var rank = numOrNull(r.rank);
      var rating = numOrNull(r.rating);
      var topCls = rank === 1 ? ' rank-1' : (rank === 2 ? ' rank-2' : (rank === 3 ? ' rank-3' : ''));
      var searchKey = [r.name, r.author].join(' ').toLowerCase();
      rowsHtml += '<div class="fn-row' + topCls + '" data-fn-row data-search="' + esc(searchKey) + '">' +
        '<span class="fn-rank">' + (rank === null ? '—' : fmtInt(rank)) + '</span>' +
        '<span class="fn-main"><b data-no-i18n>' + esc(r.name || '—') + '</b><small data-no-i18n>' + esc(r.author || '—') + '</small></span>' +
        '<span class="fn-score">' + (rating === null ? '—' : rating.toFixed(1)) + '</span>' +
      '</div>';
    }
    parts.push('<div class="fn-list" id="fnList">' + rowsHtml + '</div>' +
      '<div class="fn-empty" id="fnEmpty" hidden>没有找到匹配的策略或作者。</div>' +
      (estimated ? '<p class="fn-foot-note">估算展示分仅供参考，实际展示分以当前口径为准。</p>' : '') +
      (game === 'tanks' ? '<p class="fn-foot-note">本期按封榜时的分榜数据和新综合分规则重算。</p>' : ''));
    return parts.join('');
  }

  function applyFortnightFilter() {
    if (!fortnightState) return;
    var q = normalizeQuery(fortnightState.query);
    var rows = document.querySelectorAll('#fnList [data-fn-row]');
    var shown = 0;
    for (var i = 0; i < rows.length; i++) {
      var hit = !q || (rows[i].getAttribute('data-search') || '').indexOf(q) >= 0;
      rows[i].hidden = !hit;
      if (hit) shown++;
    }
    var empty = $('fnEmpty');
    if (empty) {
      empty.hidden = shown > 0;
      empty.textContent = trText(q ? '没有找到匹配的策略或作者。' : '暂无上榜记录。');
    }
    var meta = $('fnResultMeta');
    if (meta) meta.textContent = q ? trText('匹配 ' + shown + ' / ' + rows.length + ' 名') : '';
    var clear = document.querySelector('#sheet [data-fn-act="fn-clear"]');
    if (clear) clear.hidden = !q;
  }

  function updateFortnightPeriodHints() {
    var track = document.querySelector('#sheet .fn-periods');
    if (!track || !track.parentNode) return;
    var wrap = track.parentNode;
    if (!wrap.classList || !wrap.classList.contains('fn-periods-wrap')) return;
    var max = track.scrollWidth - track.clientWidth;
    wrap.classList.toggle('can-right', max - track.scrollLeft > 2);
    wrap.classList.toggle('can-left', track.scrollLeft > 2);
  }

  function centerFortnightActivePeriod() {
    var track = document.querySelector('#sheet .fn-periods');
    if (!track) return;
    var active = track.querySelector('.fn-period.active');
    if (!active) { updateFortnightPeriodHints(); return; }
    var tr = track.getBoundingClientRect();
    var ar = active.getBoundingClientRect();
    var desired = track.scrollLeft + (ar.left - tr.left) - (track.clientWidth - active.offsetWidth) / 2;
    var max = Math.max(0, track.scrollWidth - track.clientWidth);
    track.scrollLeft = Math.max(0, Math.min(max, desired));
    updateFortnightPeriodHints();
  }

  function paintFortnightSheet(opening) {
    if (!fortnightState) return;
    var sh = $('sheet');
    var html = fortnightSheetHtml();
    if (!opening && sh && !sh.hidden && sh.getAttribute('data-sheet-kind') === 'fortnight') {
      var top = sh.scrollTop;
      $('sheetContent').innerHTML = html;
      sh.scrollTop = top;
      if (needsLocalize()) localizeNode($('sheetContent'));
      applyFortnightFilter();
    } else {
      openSheet(html, fortnightState.game, 'fortnight');
      applyFortnightFilter();
    }
    if (window.requestAnimationFrame) window.requestAnimationFrame(centerFortnightActivePeriod);
    else setTimeout(centerFortnightActivePeriod, 0);
  }

  function loadFortnightData(force) {
    if (!fortnightState) return;
    var token = ++fortnightSeq;
    var game = fortnightState.game;
    var board = fortnightState.board;
    fortnightState.loading = true;
    fortnightState.error = null;
    fortnightState.empty = false;
    if (!fortnightState.doc) paintFortnightSheet(false);
    loadFortnightIndex(force).then(function (index) {
      if (token !== fortnightSeq || !fortnightState || fortnightState.game !== game || fortnightState.board !== board) return;
      var periods = fortnightPeriodsFor(index, game, board);
      fortnightState.periods = periods;
      fortnightState.next = index.next || '';
      if (!periods.length) {
        fortnightState.loading = false;
        fortnightState.empty = true;
        fortnightState.doc = null;
        paintFortnightSheet(false);
        return;
      }
      if (periods.indexOf(fortnightState.period) < 0) fortnightState.period = periods[0];
      var period = fortnightState.period;
      if (!fortnightState.doc) {
        fortnightState.loading = true;
        paintFortnightSheet(false);
      }
      return loadFortnightDoc(game, board, period, force).then(function (doc) {
        if (token !== fortnightSeq || !fortnightState || fortnightState.game !== game || fortnightState.board !== board || fortnightState.period !== period) return;
        fortnightState.loading = false;
        fortnightState.error = null;
        fortnightState.doc = doc;
        paintFortnightSheet(false);
      });
    }).catch(function (err) {
      if (token !== fortnightSeq || !fortnightState || fortnightState.game !== game || fortnightState.board !== board) return;
      fortnightState.loading = false;
      fortnightState.error = err || new Error('加载失败');
      fortnightState.doc = null;
      paintFortnightSheet(false);
    });
  }

  function openFortnightSheet(game) {
    if (game !== 'carbon' && game !== 'mr' && game !== 'tanks') game = state.tab || 'carbon';
    var keep = !!(fortnightState && fortnightState.game === game && $('sheet').getAttribute('data-sheet-kind') === 'fortnight');
    fortnightState = {
      game: game,
      board: keep ? fortnightState.board : (game === 'carbon' ? 'heavy' : null),
      period: keep ? fortnightState.period : '',
      periods: keep ? fortnightState.periods : [],
      next: keep ? fortnightState.next : '',
      doc: keep ? fortnightState.doc : null,
      loading: true,
      error: null,
      empty: false,
      query: keep ? fortnightState.query : ''
    };
    paintFortnightSheet(true);
    loadFortnightData(false);
  }

  function handleFortnightControl(el) {
    if (!fortnightState) return;
    var act = el.getAttribute('data-fn-act');
    if (act === 'board') {
      var b = el.getAttribute('data-value');
      if ((b !== 'heavy' && b !== 'light') || b === fortnightState.board) return;
      fortnightState.board = b;
      fortnightState.period = '';
      fortnightState.periods = [];
      fortnightState.next = '';
      fortnightState.doc = null;
      fortnightState.query = '';
      loadFortnightData(false);
    } else if (act === 'period') {
      var p = el.getAttribute('data-value');
      if (!p || p === fortnightState.period) return;
      fortnightState.period = p;
      fortnightState.doc = null;
      fortnightState.query = '';
      loadFortnightData(false);
    } else if (act === 'retry') {
      fortnightState.error = null;
      loadFortnightData(true);
    } else if (act === 'fn-clear') {
      fortnightState.query = '';
      var input = $('fnQuery');
      if (input) { input.value = ''; input.focus(); }
      applyFortnightFilter();
    }
  }

  function openAccountSheet(focus) {
    var html = '';
    if (state.user) {
      html +=
        '<div class="sheet-head"><div><h2>账号</h2><div class="sub">Carbon League 共享账号</div></div>' +
        '<button type="button" class="icon-btn sheet-close" data-act="close" aria-label="关闭">' + ICONS.close + '</button></div>' +
        '<div class="account-card">' + avatarSlotHtml(state.user.name, 'avatar-xl') +
        '<div class="who"><b data-no-i18n>' + esc(state.user.name) + '</b><span>已登录 · 三个游戏账号互通</span></div></div>' +
        quotaPanelHtml() +
        '<div class="sheet-actions account-actions">' +
          '<button type="button" class="btn primary small block" data-act="submit-strategy">提交策略</button>' +
          '<button type="button" class="btn ghost small block" data-act="career-self" data-game="' + esc(state.tab || 'carbon') + '">个人主页</button>' +
          '<button type="button" class="btn ghost small block" data-act="go-mine">查看我的策略</button>' +
          '<button type="button" class="btn ghost small block" data-act="refresh">刷新全部数据</button>' +
          '<button type="button" class="btn danger small block" data-act="logout">退出登录</button>' +
        '</div>';
    } else {
      html +=
        '<div class="sheet-head"><div><h2>登录网站账号</h2><div class="sub">登录后查看该账号在三个游戏中的全部策略成绩</div></div>' +
        '<button type="button" class="icon-btn sheet-close" data-act="close" aria-label="关闭">' + ICONS.close + '</button></div>' +
        '<form id="loginForm" autocomplete="off">' +
          '<div class="form-field"><label for="loginUser">用户名</label><input class="text-input" id="loginUser" type="text" placeholder="Carbon League 用户名" autocapitalize="off" autocomplete="username" spellcheck="false" maxlength="64"></div>' +
          '<div class="form-field"><label for="loginPass">密码</label><input class="text-input" id="loginPass" type="password" placeholder="密码" autocomplete="current-password" maxlength="128"></div>' +
          '<p class="form-error" id="loginError"></p>' +
          '<button type="submit" class="btn primary block small" id="loginSubmit">登录并查看我的策略</button>' +
          '<p class="form-hint">仅用于向 117.72.210.134 官网登录，不保存密码；登录状态保存在本机。</p>' +
        '</form>';
    }
    html +=
      '<div class="sheet-divider">按作者名查询公开榜</div>' +
      '<form id="publicForm" autocomplete="off">' +
        '<div class="form-field"><label for="publicInput">作者账号名</label><input class="text-input" id="publicInput" type="text" placeholder="例如 xiaofeiyu_ai" value="' + esc(state.author) + '" autocapitalize="off" autocomplete="off" spellcheck="false" maxlength="64"></div>' +
        '<p class="form-hint">无需登录 · 仅显示各游戏公开榜前 200 名内的策略</p>' +
        '<button type="submit" class="btn ghost block small" style="margin-top:12px">查询公开榜</button>' +
      '</form>';

    openSheet(html, null, 'account');

    var lf = $('loginForm');
    if (lf) {
      lf.addEventListener('submit', function (ev) {
        ev.preventDefault();
        submitLogin();
      });
      if (focus === 'login' || focus === 'account') {
        var lu = $('loginUser');
        if (lu) setTimeout(function () { lu.focus(); }, 80);
      }
    }
    var pf = $('publicForm');
    if (pf) {
      pf.addEventListener('submit', function (ev) {
        ev.preventDefault();
        var inp = $('publicInput');
        var val = inp ? inp.value.trim() : '';
        if (!val) { toast('请输入作者账号名', true); if (inp) inp.focus(); return; }
        if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
        closeSheet();
        enterPublic(val);
      });
      if (focus === 'public') {
        var pi = $('publicInput');
        if (pi) setTimeout(function () { pi.focus(); }, 80);
      }
    }
  }

  /* ---------------- 策略提交 ---------------- */
  var MAX_SUBMIT_SOURCE_BYTES = 10000000;
  var SUBMIT_GAMES = [
    { key: 'carbon', label: '捕碳' },
    { key: 'mr', label: 'microRTS' },
    { key: 'tanks', label: '坦克混战' }
  ];
  /* 与官网 /tanks/src/arena/tank-types.js 保持一致 */
  var TANK_TYPES = [
    { id: 'cruiser', name: '巡航型', maxHp: 4, moveSpeed: 120, turnSpeed: 3, bulletSpeed: 180, maxBullets: 6,
      description: '均衡机动、火力与耐久，适合稳健巡逻和反弹射击。' },
    { id: 'scout', name: '侦察型', maxHp: 3, moveSpeed: 165, turnSpeed: 4.125, bulletSpeed: 220, maxBullets: 5,
      description: '移速最快、弹速偏快，擅长躲弹和抢安全区；血量较低。' },
    { id: 'sniper', name: '狙击型', maxHp: 2, moveSpeed: 105, turnSpeed: 2.625, bulletSpeed: 320, maxBullets: 4,
      description: '弹速快，第三次反弹即消散并回收弹位；机动慢，打空容易缺弹。' },
    { id: 'barrage', name: '弹幕型', maxHp: 3, moveSpeed: 105, turnSpeed: 2.625, bulletSpeed: 145, maxBullets: 9,
      description: '容量最高，擅长封锁通道；移动较慢，需管理自己的弹幕。' },
    { id: 'heavy', name: '重型', maxHp: 6, moveSpeed: 96, turnSpeed: 2.4, bulletSpeed: 128, maxBullets: 5,
      description: '血量最高、弹体最粗，适合争夺路口；转移较慢，需要提前进圈。' },
    { id: 'assault', name: '突击型', maxHp: 4, moveSpeed: 125, turnSpeed: 3.125, bulletSpeed: 195, maxBullets: 5,
      description: '移速与弹速兼备，擅长追击；第四次反弹即消散并回收弹位。' }
  ];
  var TANK_NAME_CHAR_RE;
  try { TANK_NAME_CHAR_RE = new RegExp('^[\\p{L}\\p{N}_ .-]+$', 'u'); }
  catch (e) { TANK_NAME_CHAR_RE = /^[A-Za-z0-9_\-. \u3400-\u9fff]+$/; }

  var submitState = null;
  var submitPickSeq = 0;
  var submitPickWaiters = {};

  function normalizeSubmitGame(game) {
    return (game === 'carbon' || game === 'mr' || game === 'tanks') ? game : 'carbon';
  }
  function submitGameNativeKey(game) {
    return game === 'mr' ? 'microrts' : normalizeSubmitGame(game);
  }
  function normalizeSubmitName(value) {
    var s = value == null ? '' : String(value);
    try { s = s.normalize('NFKC'); } catch (e) { /* ignore */ }
    return s.trim();
  }
  function isHanCodePoint(cp) {
    return cp === 0x3007 || (cp >= 0x3400 && cp <= 0x4dbf) || (cp >= 0x4e00 && cp <= 0x9fff)
      || (cp >= 0xf900 && cp <= 0xfaff) || (cp >= 0x20000 && cp <= 0x2fa1f)
      || (cp >= 0x30000 && cp <= 0x323af);
  }
  function tankNameUnits(text) {
    var s = text == null ? '' : String(text);
    var units = 0;
    for (var i = 0; i < s.length; i++) {
      var cp = s.codePointAt ? s.codePointAt(i) : s.charCodeAt(i);
      if (s.codePointAt && cp > 0xffff) i++;
      units += isHanCodePoint(cp) ? 2 : 1;
    }
    return units;
  }
  function isValidTankName(name) {
    return !!name && TANK_NAME_CHAR_RE.test(name);
  }
  function tankTypeById(id) {
    for (var i = 0; i < TANK_TYPES.length; i++) if (TANK_TYPES[i].id === id) return TANK_TYPES[i];
    return TANK_TYPES[0];
  }
  function isValidTankType(id) {
    for (var i = 0; i < TANK_TYPES.length; i++) if (TANK_TYPES[i].id === id) return true;
    return false;
  }
  function submitCharCount(text) {
    var s = text == null ? '' : String(text);
    var n = 0;
    for (var i = 0; i < s.length; i++) {
      var cp = s.codePointAt ? s.codePointAt(i) : s.charCodeAt(i);
      if (s.codePointAt && cp > 0xffff) i++;
      n++;
    }
    return n;
  }
  function tankSpecText(t) {
    return '移速 ' + t.moveSpeed + ' · 转速 ' + Math.round(t.turnSpeed * 180 / Math.PI) + '°/秒 · 弹速 '
      + t.bulletSpeed + ' · 容量 ' + t.maxBullets + ' 发 · 血量 ' + t.maxHp;
  }

  window.__nativeFileDone = function (id) {
    var p = submitPickWaiters[id];
    if (!p) return;
    delete submitPickWaiters[id];
    try {
      var raw = window.Native.takeStrategyFileResult(id);
      p.resolve(JSON.parse(raw));
    } catch (e) {
      p.reject(new Error('返回数据解析失败'));
    }
  };

  function nativePickStrategyFile() {
    return new Promise(function (resolve, reject) {
      if (!window.Native || typeof window.Native.pickStrategyFile !== 'function' || typeof window.Native.takeStrategyFileResult !== 'function') {
        reject(new Error('请在「碳榜」App 内使用上传功能'));
        return;
      }
      var id = 'p' + (++submitPickSeq);
      submitPickWaiters[id] = { resolve: resolve, reject: reject };
      try {
        window.Native.pickStrategyFile(id);
      } catch (e) {
        delete submitPickWaiters[id];
        reject(e);
      }
    });
  }

  function nativeUploadRequest(invoke) {
    return new Promise(function (resolve, reject) {
      if (!window.Native) {
        reject(new Error('请在「碳榜」App 内使用上传功能'));
        return;
      }
      var id = 'u' + (++nativeSeq);
      nativePending[id] = { resolve: resolve, reject: reject };
      try {
        invoke(id);
      } catch (e) {
        delete nativePending[id];
        reject(e);
      }
    }).then(function (res) {
      var data = null;
      if (res && res.body) {
        try { data = JSON.parse(res.body); } catch (e) { data = null; }
      }
      var status = res ? res.status : 0;
      if (status >= 200 && status < 300 && (!data || data.ok !== false)) return data || { ok: true };
      var msg = (data && data.error) ? data.error : (status === 0 ? '网络连接失败，请检查网络后重试' : '请求失败（HTTP ' + status + '）');
      var err = new Error(msg);
      err.status = status;
      throw err;
    });
  }

  function clearNativeSubmitFile(handle) {
    if (!handle) return;
    try {
      if (window.Native && typeof window.Native.clearStrategyFile === 'function') window.Native.clearStrategyFile(handle);
    } catch (e) { /* ignore */ }
  }

  function formatSubmitFileSize(bytes) {
    var n = Number(bytes) || 0;
    if (n < 1000) return fmtInt(n) + ' B';
    if (n < 1000000) return (n / 1000).toFixed(1) + ' KB';
    return (n / 1000000).toFixed(2) + ' MB';
  }

  function utf8ByteLength(text) {
    var str = text == null ? '' : String(text);
    if (typeof TextEncoder !== 'undefined') {
      try { return new TextEncoder().encode(str).length; } catch (e) { /* fallback */ }
    }
    try { return unescape(encodeURIComponent(str)).length; } catch (e2) { return str.length * 3; }
  }

  function filePickErrorText(code) {
    if (code === 'too_large') return '文件超过 10 MB，请换一个小一点的 .py 文件';
    if (code === 'empty') return '文件内容为空，请选择非空 .py 文件';
    if (code === 'not_py') return '请选择 .py 格式的 Python 策略文件';
    if (code === 'picker_unavailable') return '没有可用的文件选择器，请先在系统中安装文件管理应用';
    if (code === 'busy') return '文件选择器正在打开，请稍候';
    if (code === 'read_failed' || code === 'no_result') return '无法读取所选文件，请重试或换一个文件';
    return '文件选择失败，请重试';
  }

  function openSubmitSheet(game) {
    if (!state.user) { openAccountSheet('login'); return; }
    if (submitState && submitState.file) clearNativeSubmitFile(submitState.file.handle);
    var initialGame = normalizeSubmitGame(game || state.tab);
    submitState = { game: initialGame, mode: 'file', file: null, picking: false, busy: false, error: '' };
    var gameButtons = '';
    for (var gi = 0; gi < SUBMIT_GAMES.length; gi++) {
      var gg = SUBMIT_GAMES[gi];
      gameButtons += '<button type="button" class="submit-game-btn' + (gg.key === initialGame ? ' active' : '') +
        '" data-submit-game="' + gg.key + '" aria-pressed="' + (gg.key === initialGame) + '">' + esc(gg.label) + '</button>';
    }
    var tankOptions = '';
    for (var ti = 0; ti < TANK_TYPES.length; ti++) {
      var tt = TANK_TYPES[ti];
      tankOptions += '<option value="' + tt.id + '">' + esc(tt.name + ' · ' + tt.maxHp + ' 血') + '</option>';
    }
    var q = quotaInfo();
    var quotaLine = q
      ? ('今天还可以提交 ' + fmtInt(q.remaining) + ' 次 · 10 分钟内最多 2 次 · 北京时间零点重置')
      : '每天最多提交 10 次 · 10 分钟内最多 2 次 · 北京时间零点重置';
    var quotaHtml = q
      ? quotaPanelHtml(quotaLine)
      : '<div class="quota-panel submit-quota-panel"><div class="submit-quota-line">' + esc(quotaLine) + '</div></div>';
    var html =
      '<div class="sheet-head">' +
        '<div><h2>提交策略</h2><div class="sub">上传到 Carbon League 官网 · 三个游戏共用额度</div></div>' +
        '<button type="button" class="icon-btn sheet-close" data-act="close" aria-label="关闭">' + ICONS.close + '</button>' +
      '</div>' +
      quotaHtml +
      '<form id="submitForm" class="submit-form" autocomplete="off" novalidate>' +
        '<div class="form-field">' +
          '<label id="submitGameLabel">选择提交的游戏</label>' +
          '<div class="submit-games" role="group" aria-labelledby="submitGameLabel">' + gameButtons + '</div>' +
        '</div>' +
        '<div class="form-field">' +
          '<label for="submitName">策略名称 <span class="label-opt" id="submitNameCountWrap" hidden><span>中文占 2，其余占 1</span> · <output id="submitNameCount">0 / 12</output></span></label>' +
          '<input class="text-input" id="submitName" type="text" maxlength="40" placeholder="例如：GreenCollector-v1" autocapitalize="off" spellcheck="false">' +
        '</div>' +
        '<div class="form-field">' +
          '<label for="submitDesc">策略说明 <span class="label-opt">可选</span></label>' +
          '<input class="text-input" id="submitDesc" type="text" maxlength="200" placeholder="用一句话介绍你的想法" autocapitalize="off" spellcheck="false">' +
        '</div>' +
        '<div class="form-field" id="submitTankField" hidden>' +
          '<label for="submitTankType">初始坦克型号</label>' +
          '<select class="text-input submit-select" id="submitTankType">' + tankOptions + '</select>' +
          '<p class="submit-tank-spec" id="submitTankSpec"></p>' +
          '<p class="submit-tank-desc" id="submitTankDesc"></p>' +
          '<p class="form-hint">初始型号公开，前 1 秒准备期内脚本可换型一次。正式赛请使用最新引擎测试。</p>' +
        '</div>' +
        '<p class="form-hint submit-mr-hint" id="submitMrHint" hidden>入口函数为 agent(observation, configuration)，一次提交参加三个尺寸。</p>' +
        '<label class="submit-public">' +
          '<input type="checkbox" id="submitPublic">' +
          '<span class="submit-public-copy"><b>公开这份策略源码</b><small>默认不公开，公开后所有人可下载</small></span>' +
        '</label>' +
        '<div class="submit-mode" role="group" aria-label="提交方式">' +
          '<button type="button" class="submit-mode-btn active" data-submit-mode="file" aria-pressed="true">上传文件</button>' +
          '<button type="button" class="submit-mode-btn" data-submit-mode="paste" aria-pressed="false">粘贴代码</button>' +
        '</div>' +
        '<div id="submitFilePanel" class="submit-panel"></div>' +
        '<div id="submitPastePanel" class="submit-panel" hidden>' +
          '<label class="submit-paste-label" for="submitCode">完整 Python 策略代码</label>' +
          '<textarea class="text-input code-input" id="submitCode" rows="8" spellcheck="false" autocapitalize="off" autocomplete="off" placeholder="def agent(observation, configuration):&#10;    return {}"></textarea>' +
          '<div class="paste-count" id="submitCodeCount"></div>' +
          '<p class="form-hint" id="submitPasteHint">保留原始缩进，以 submission.py 提交。与上传文件使用相同的大小和运行限制。</p>' +
        '</div>' +
        '<p class="form-error" id="submitError" role="alert"></p>' +
        '<button type="submit" class="btn primary block" id="submitBtn">提交并排队</button>' +
        '<p class="form-hint">提交成功后策略进入评测队列，并消耗 1 次今日额度。请勿上传密钥或隐私信息。</p>' +
      '</form>';
    openSheet(html, null, 'submit');
    var form = $('submitForm');
    if (form) {
      form.addEventListener('submit', function (ev) {
        ev.preventDefault();
        submitStrategy();
      });
    }
    var codeEl = $('submitCode');
    if (codeEl) codeEl.addEventListener('input', updateSubmitPasteCount);
    var nameEl = $('submitName');
    if (nameEl) nameEl.addEventListener('input', updateSubmitNameMeta);
    var tankEl = $('submitTankType');
    if (tankEl) tankEl.addEventListener('change', updateSubmitTankSpec);
    paintSubmitDynamic();
    try {
      if (window.Native && typeof window.Native.prepareStrategyUpload === 'function') window.Native.prepareStrategyUpload();
    } catch (e) { /* ignore */ }
  }

  function setSubmitGame(game) {
    if (!submitState || submitState.busy) return;
    var next = normalizeSubmitGame(game);
    if (next === submitState.game) return;
    submitState.game = next;
    submitState.error = '';
    paintSubmitDynamic();
  }

  function updateSubmitNameMeta() {
    if (!submitState) return;
    var isTank = submitState.game === 'tanks';
    var wrap = $('submitNameCountWrap');
    var countEl = $('submitNameCount');
    var input = $('submitName');
    if (wrap) wrap.hidden = !isTank;
    if (!isTank) return;
    var units = tankNameUnits(normalizeSubmitName(input ? input.value : ''));
    if (countEl) countEl.textContent = units + ' / 12';
    if (wrap) wrap.classList.toggle('negative', units > 12);
  }

  function updateSubmitTankSpec() {
    if (!submitState) return;
    var sel = $('submitTankType');
    var t = tankTypeById(sel ? sel.value : 'cruiser');
    var specEl = $('submitTankSpec');
    if (specEl) specEl.textContent = trText(tankSpecText(t));
    var descEl = $('submitTankDesc');
    if (descEl) descEl.textContent = trText(t.description);
  }

  function paintSubmitGameUi() {
    if (!submitState) return;
    var root = $('sheetContent');
    var btns = root ? root.querySelectorAll('[data-submit-game]') : [];
    for (var i = 0; i < btns.length; i++) {
      var on = btns[i].getAttribute('data-submit-game') === submitState.game;
      btns[i].classList.toggle('active', on);
      btns[i].setAttribute('aria-pressed', on ? 'true' : 'false');
    }
    var tankField = $('submitTankField');
    if (tankField) tankField.hidden = submitState.game !== 'tanks';
    var mrHint = $('submitMrHint');
    if (mrHint) mrHint.hidden = submitState.game !== 'mr';
    var pasteHint = $('submitPasteHint');
    if (pasteHint) pasteHint.textContent = trText(submitState.game === 'mr'
      ? '保留原始缩进，以 agent.py 提交。与上传文件使用相同的大小和运行限制。'
      : '保留原始缩进，以 submission.py 提交。与上传文件使用相同的大小和运行限制。');
    updateSubmitNameMeta();
    updateSubmitTankSpec();
  }

  function paintSubmitDynamic() {
    var sh = $('sheet');
    if (!submitState || !sh || sh.hidden || sh.getAttribute('data-sheet-kind') !== 'submit') return;
    var busy = !!submitState.busy;
    paintSubmitGameUi();
    var filePanel = $('submitFilePanel');
    if (filePanel) {
      if (submitState.file) {
        var f = submitState.file;
        filePanel.innerHTML =
          '<div class="upload-file-card">' +
            '<div class="upload-file-ico">' + ICONS.file + '</div>' +
            '<div class="upload-file-info"><b data-no-i18n>' + esc(f.name) + '</b><small>' + esc(formatSubmitFileSize(f.size)) + ' · ' + esc(trText('已选择')) + '</small></div>' +
            '<div class="upload-file-actions">' +
              '<button type="button" class="btn ghost small" data-submit-act="pick-file"' + ((busy || submitState.picking) ? ' disabled' : '') + '>' + esc(trText('更换')) + '</button>' +
              '<button type="button" class="btn ghost small" data-submit-act="clear-file"' + (busy ? ' disabled' : '') + '>' + esc(trText('移除')) + '</button>' +
            '</div>' +
          '</div>';
      } else {
        filePanel.innerHTML =
          '<button type="button" class="upload-picker" data-submit-act="pick-file"' + ((busy || submitState.picking) ? ' disabled' : '') + '>' +
            ICONS.upload +
            '<span><b>' + esc(trText(submitState.picking ? '正在打开文件选择器…' : '选择 .py 策略文件')) + '</b>' +
            '<small>' + esc(trText('单个 Python 文件 · 最大 10 MB · 支持 PyTorch CPU')) + '</small></span>' +
          '</button>';
      }
    }
    var pastePanel = $('submitPastePanel');
    if (pastePanel) pastePanel.hidden = submitState.mode !== 'paste';
    if (filePanel) filePanel.hidden = submitState.mode !== 'file';
    var modeBtns = $('sheetContent').querySelectorAll('[data-submit-mode]');
    for (var i = 0; i < modeBtns.length; i++) {
      var on = modeBtns[i].getAttribute('data-submit-mode') === submitState.mode;
      modeBtns[i].classList.toggle('active', on);
      modeBtns[i].setAttribute('aria-pressed', on ? 'true' : 'false');
    }
    updateSubmitPasteCount();
    var errEl = $('submitError');
    if (errEl) errEl.textContent = submitState.error ? trText(submitState.error) : '';
    var btn = $('submitBtn');
    if (btn) {
      btn.disabled = busy;
      btn.textContent = trText(busy ? '正在校验并上传…' : '提交并排队');
    }
  }

  function updateSubmitPasteCount() {
    var codeEl = $('submitCode');
    var countEl = $('submitCodeCount');
    if (!codeEl || !countEl) return;
    var bytes = utf8ByteLength(codeEl.value);
    countEl.textContent = trText('UTF-8 ' + fmtInt(bytes) + ' / 10,000,000 字节（10 MB）');
    countEl.classList.toggle('negative', bytes > MAX_SUBMIT_SOURCE_BYTES);
  }

  function setSubmitError(msg, focusId) {
    if (!submitState) return;
    submitState.error = msg || '';
    paintSubmitDynamic();
    if (focusId) {
      var el = $(focusId);
      if (el && el.focus) setTimeout(function () { el.focus(); }, 40);
    }
  }

  function pickStrategyFile() {
    if (!submitState || submitState.busy || submitState.picking) return;
    submitState.picking = true;
    submitState.error = '';
    paintSubmitDynamic();
    nativePickStrategyFile().then(function (res) {
      if (!submitState) {
        if (res && res.ok && res.handle) clearNativeSubmitFile(res.handle);
        return;
      }
      submitState.picking = false;
      if (!res || res.ok !== true) {
        if (res && res.code === 'cancelled') { paintSubmitDynamic(); return; }
        setSubmitError(filePickErrorText(res && res.code));
        return;
      }
      var name = String(res.name || '');
      var size = Number(res.size || 0);
      if (!/\.py$/i.test(name)) {
        clearNativeSubmitFile(res.handle);
        setSubmitError('请选择 .py 格式的 Python 策略文件');
        return;
      }
      if (!(size > 0)) {
        clearNativeSubmitFile(res.handle);
        setSubmitError('文件内容为空，请选择非空 .py 文件');
        return;
      }
      if (size > MAX_SUBMIT_SOURCE_BYTES) {
        clearNativeSubmitFile(res.handle);
        setSubmitError('文件超过 10 MB，请换一个小一点的 .py 文件');
        return;
      }
      if (submitState.file && submitState.file.handle !== res.handle) clearNativeSubmitFile(submitState.file.handle);
      submitState.file = { handle: res.handle, name: name, size: size };
      setSubmitError('');
    }).catch(function (err) {
      if (!submitState) return;
      submitState.picking = false;
      setSubmitError((err && err.message) ? err.message : '文件选择失败，请重试');
    });
  }

  function clearSelectedSubmitFile() {
    if (!submitState || submitState.busy) return;
    if (submitState.file) clearNativeSubmitFile(submitState.file.handle);
    submitState.file = null;
    setSubmitError('');
  }

  function setSubmitMode(mode) {
    if (!submitState || submitState.busy || (mode !== 'file' && mode !== 'paste')) return;
    if (submitState.mode === mode) return;
    submitState.mode = mode;
    setSubmitError('');
  }

  function setSubmitBusy(busy) {
    if (!submitState) return;
    submitState.busy = !!busy;
    var root = $('sheetContent');
    if (root) {
      var controls = root.querySelectorAll('input, textarea, button');
      for (var i = 0; i < controls.length; i++) controls[i].disabled = !!busy;
    }
    paintSubmitDynamic();
  }

  function submitStrategy() {
    if (!submitState || submitState.busy) return;
    if (!state.user) { closeSheet(true); openAccountSheet('login'); return; }
    var game = normalizeSubmitGame(submitState.game);
    var nativeGame = submitGameNativeKey(game);
    var nameEl = $('submitName');
    var descEl = $('submitDesc');
    var pubEl = $('submitPublic');
    var codeEl = $('submitCode');
    var tankEl = $('submitTankType');
    var rawName = nameEl ? nameEl.value : '';
    var name = game === 'tanks' ? normalizeSubmitName(rawName) : rawName.trim();
    var description = descEl ? descEl.value.trim() : '';
    var isPublic = !!(pubEl && pubEl.checked);
    if (submitCharCount(name) < 2) { setSubmitError('策略名称至少需要 2 个字符', 'submitName'); return; }
    if (game === 'tanks') {
      if (!isValidTankName(name)) { setSubmitError('请使用中英文、数字、空格、点、下划线或短横线。', 'submitName'); return; }
      if (tankNameUnits(name) > 12) { setSubmitError('策略名最多 12 个计数单位，中文占 2。', 'submitName'); return; }
    } else if (name.length > 40) {
      setSubmitError('策略名称最多 40 个字符', 'submitName'); return;
    }
    var tankType = '';
    if (game === 'tanks') {
      tankType = tankEl ? tankEl.value : '';
      if (!isValidTankType(tankType)) { setSubmitError('请选择有效的初始坦克型号', 'submitTankType'); return; }
    }
    if (description.length > 200) { setSubmitError('策略说明最多 200 个字符', 'submitDesc'); return; }
    var q = quotaInfo();
    if (q && q.remaining <= 0) { setSubmitError('今日提交额度已用完，北京时间零点重置'); return; }
    var mode = submitState.mode;
    var code = '';
    if (mode === 'file') {
      if (!submitState.file) { setSubmitError('请选择非空 .py 策略文件'); return; }
      if (!/\.py$/i.test(submitState.file.name)) { setSubmitError('请选择 .py 格式的 Python 策略文件'); return; }
      if (!(submitState.file.size > 0)) { setSubmitError('文件内容为空，请选择非空 .py 文件'); return; }
      if (submitState.file.size > MAX_SUBMIT_SOURCE_BYTES) { setSubmitError('文件超过 10 MB，请换一个小一点的 .py 文件'); return; }
    } else {
      code = codeEl ? codeEl.value : '';
      if (!code || !code.trim()) { setSubmitError('请粘贴完整的 Python 策略代码', 'submitCode'); return; }
      if (utf8ByteLength(code) > MAX_SUBMIT_SOURCE_BYTES) { setSubmitError('源码超过 10 MB，请缩小后提交'); return; }
    }
    if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
    var file = submitState.file;
    submitState.error = '';
    setSubmitBusy(true);
    ensureFreshSession().then(function () {
      var csrf = state.session && state.session.csrf ? state.session.csrf : '';
      if (mode === 'file') {
        return nativeUploadRequest(function (id) {
          window.Native.uploadStrategyFile(id, file.handle, name, description, isPublic ? '1' : '0', csrf, nativeGame, tankType);
        });
      }
      return nativeUploadRequest(function (id) {
        window.Native.uploadStrategyPaste(id, code, name, description, isPublic ? '1' : '0', csrf, nativeGame, tankType);
      });
    }).then(function () {
      var submittedName = name;
      var submittedGame = game;
      closeSheet(true);
      toast('提交成功，策略已进入评测队列', false, submittedName);
      refreshSession().catch(function () { return null; }).then(function () {
        state.tab = submittedGame;
        enterMine();
      });
    }).catch(function (err) {
      if (!submitState) return;
      if (err && err.status === 401) {
        closeSheet(true);
        handleSessionExpired();
        return;
      }
      var msg = (err && err.message) ? err.message : '上传失败，请检查网络后重试';
      setSubmitError(msg);
      setSubmitBusy(false);
      try {
        if (window.Native && typeof window.Native.prepareStrategyUpload === 'function') window.Native.prepareStrategyUpload();
      } catch (e) { /* ignore */ }
    });
  }

  /* ---------------- 设置面板 ---------------- */
  function settingOption(setting, value, label, current) {
    return '<button type="button" class="set-opt' + (current === value ? ' active' : '') +
      '" data-setting="' + setting + '" data-value="' + value + '">' + label + '</button>';
  }

  function clearLocalCache() {
    try {
      var keys = [];
      for (var i = 0; i < localStorage.length; i++) {
        var k = localStorage.key(i);
        if (k && (k.indexOf('cl_cache_v3_') === 0 || k === TANK_RANK_STORE_KEY)) keys.push(k);
      }
      for (var j = 0; j < keys.length; j++) localStorage.removeItem(keys[j]);
    } catch (e) { /* ignore */ }
    tankRankMem = {};
  }

  /* ---------------- GitHub 更新 ---------------- */
  var updateState = {
    status: 'idle', // idle | checking | latest | available | downloading | ready | permission_required | install_prompted | error
    info: null,
    progress: -1,
    errorCode: '',
    errorMessage: '',
    retryAction: 'check',
    autoChecked: false,
    skipped: false
  };
  var UPDATE_SKIPPED_KEY = 'cl_skipped_update_v1';
  var updateSeq = 0;
  var updatePending = {};

  function getSkippedUpdateVersion() {
    try { return String(localStorage.getItem(UPDATE_SKIPPED_KEY) || ''); } catch (e) { return ''; }
  }

  function hasUpdateBridge() {
    return typeof window.Native !== 'undefined' && window.Native &&
      typeof window.Native.checkUpdate === 'function' &&
      typeof window.Native.downloadUpdate === 'function' &&
      typeof window.Native.installUpdate === 'function' &&
      typeof window.Native.takeUpdateResult === 'function';
  }

  function nativeUpdateCall(method, onProgress) {
    return new Promise(function (resolve, reject) {
      if (!hasUpdateBridge()) {
        reject({ ok: false, code: 'no_bridge' });
        return;
      }
      var id = 'u' + (++updateSeq);
      updatePending[id] = { resolve: resolve, onProgress: onProgress };
      try {
        if (method === 'checkUpdate') window.Native.checkUpdate(id);
        else if (method === 'downloadUpdate') window.Native.downloadUpdate(id);
        else if (method === 'installUpdate') window.Native.installUpdate(id);
        else throw new Error('unsupported update method');
      } catch (e) {
        delete updatePending[id];
        reject({ ok: false, code: 'no_bridge' });
      }
    });
  }

  window.__nativeUpdateProgress = function (id, pct) {
    var p = updatePending[id];
    if (!p || typeof p.onProgress !== 'function') return;
    var n = Number(pct);
    if (isFinite(n)) p.onProgress(Math.max(0, Math.min(100, Math.round(n))));
  };

  window.__nativeUpdateDone = function (id) {
    var p = updatePending[id];
    if (!p) return;
    delete updatePending[id];
    var raw = '';
    try { raw = window.Native.takeUpdateResult(id); } catch (e) { raw = ''; }
    var result = null;
    try { result = JSON.parse(raw || '{}'); } catch (e) { result = null; }
    if (!result || typeof result !== 'object') result = { ok: false, code: 'parse' };
    p.resolve(result);
  };

  window.__nativeUpdateEvent = function (event) {
    if (event === 'installer') {
      if (updateState.status === 'permission_required' || updateState.status === 'ready') {
        updateState.status = 'install_prompted';
        paintUpdateUI();
      }
    } else if (event === 'install_error') {
      updateState.status = 'error';
      updateState.errorCode = 'install_failed';
      updateState.retryAction = 'install';
      paintUpdateUI();
    }
  };

  function normalizeUpdateError(err) {
    if (err && typeof err === 'object' && err.code) return err;
    return { ok: false, code: 'unknown', message: (err && err.message) ? err.message : '' };
  }

  function fmtUpdateSize(bytes) {
    var n = Number(bytes) || 0;
    if (n <= 0) return '';
    if (n >= 1024 * 1024) return (n / (1024 * 1024)).toFixed(1) + ' MB';
    if (n >= 1024) return Math.max(1, Math.round(n / 1024)) + ' KB';
    return n + ' B';
  }

  function updateProgressPercent() {
    if (updateState.progress < 0) return 0;
    return Math.max(0, Math.min(100, Math.round(updateState.progress)));
  }

  function updateErrorText() {
    var messages = {
      no_bridge: '请在碳榜 App 内检查更新',
      network: '检查更新失败，请检查网络后重试',
      no_asset: '最新版本暂未提供 APK 下载',
      download_failed: '下载更新失败，请检查网络后重试',
      too_large: '安装包超过 120 MB，已取消下载',
      invalid_apk: '下载的安装包校验失败，请重试',
      permission_required: '请在系统设置中允许本应用安装未知应用，返回后自动继续安装',
      settings_unavailable: '无法打开安装权限设置，请在系统设置中允许安装未知应用',
      install_failed: '无法调起系统安装器，请重试',
      no_file: '安装包尚未下载，请重新下载',
      storage: '设备存储不可用，无法下载更新',
      parse: '更新信息解析失败，请稍后重试',
      bad_id: '更新服务异常，请重试',
      no_result: '更新服务异常，请重试',
      unknown: '检查更新失败，请稍后重试'
    };
    if (messages[updateState.errorCode]) return messages[updateState.errorCode];
    if (updateState.errorMessage) return updateState.errorMessage;
    return '检查更新失败，请稍后重试';
  }

  function updateStatusText() {
    var s = updateState.status;
    var info = updateState.info;
    if (s === 'checking') return '正在检查 GitHub 最新版本…';
    if (s === 'downloading') {
      if (!info) return '正在下载更新…';
      if (updateState.progress >= 0) return '正在下载 v' + info.latestVersion + ' · ' + updateProgressPercent() + '%';
      return '正在下载 v' + info.latestVersion + '…';
    }
    if (s === 'latest') return '已是最新版本 v' + APP_VERSION;
    if (s === 'available' && info) {
      var size = fmtUpdateSize(info.apkSize);
      return '发现新版本 v' + info.latestVersion + (size ? ' · ' + size : '');
    }
    if (s === 'ready' && info) return '下载完成，准备安装 v' + info.latestVersion;
    if (s === 'permission_required') return '请在系统设置中允许本应用安装未知应用，返回后自动继续安装';
    if (s === 'install_prompted') return '已调起系统安装器，请按提示完成安装';
    if (s === 'error') return updateErrorText();
    return '当前 v' + APP_VERSION + ' · 从 GitHub Releases 检查更新';
  }

  function updateBusy() {
    return updateState.status === 'checking' || updateState.status === 'downloading';
  }

  function updateButtonValue() {
    var s = updateState.status;
    if (s === 'available') return 'download-update';
    if (s === 'error') {
      if (updateState.retryAction === 'download') return 'download-update';
      if (updateState.retryAction === 'install') return 'install-update';
      return 'check-update';
    }
    if (s === 'ready' || s === 'permission_required' || s === 'install_prompted') return 'install-update';
    return 'check-update';
  }

  function updateSheetButtonText() {
    var s = updateState.status;
    if (s === 'available') return '下载并安装';
    if (s === 'checking') return '检查中…';
    if (s === 'downloading') return '下载中…';
    if (s === 'latest') return '已是最新版本';
    if (s === 'ready') return '安装更新';
    if (s === 'permission_required') return '去授权';
    if (s === 'install_prompted') return '重新安装';
    if (s === 'error') return '重试';
    return '检查更新';
  }

  function updateSheetButtonDisabled() {
    return updateBusy() || updateState.status === 'latest';
  }

  function settingsUpdateButtonText() {
    var s = updateState.status;
    if (s === 'available') return '查看更新';
    if (s === 'checking') return '检查中…';
    if (s === 'downloading') return '下载中…';
    if (s === 'ready') return '安装更新';
    if (s === 'permission_required') return '去授权';
    if (s === 'install_prompted') return '重新安装';
    if (s === 'error') return '重试';
    return '检查更新';
  }

  function settingsUpdateButtonValue() {
    var s = updateState.status;
    if (s === 'available') return 'show-update';
    if (s === 'error') return updateButtonValue();
    if (s === 'ready' || s === 'permission_required' || s === 'install_prompted') return 'install-update';
    return 'check-update';
  }

  function settingsUpdateDisabled() {
    return updateBusy();
  }

  function updateSheetMetaText() {
    var info = updateState.info;
    if (!info) return '';
    var bits = [];
    var size = fmtUpdateSize(info.apkSize);
    if (size) bits.push(size);
    var d = String(info.publishedAt || '').slice(0, 10);
    if (/^\d{4}-\d{2}-\d{2}$/.test(d)) bits.push(d);
    return bits.join(' · ');
  }

  function updateSheetHtml() {
    var info = updateState.info || {};
    var notes = String(info.notes || '').trim();
    var meta = updateSheetMetaText();
    return '<div class="sheet-head">' +
        '<div><h2>发现新版本</h2><div class="sub">GitHub Releases · CarbonBoard v' + esc(info.latestVersion || '') + '</div></div>' +
        '<button type="button" class="icon-btn sheet-close" data-act="close" aria-label="关闭">' + ICONS.close + '</button>' +
      '</div>' +
      '<div class="update-versions">' +
        '<div class="update-ver"><span>当前版本</span><b>v' + esc(APP_VERSION) + '</b></div>' +
        '<div class="update-ver-arrow">→</div>' +
        '<div class="update-ver new"><span>最新版本</span><b>v' + esc(info.latestVersion || '') + '</b></div>' +
      '</div>' +
      '<div class="update-meta" id="updateSheetMeta"' + (meta ? '' : ' hidden') + '>' + esc(meta) + '</div>' +
      (notes ? '<div class="update-notes"><div class="section-label">更新内容</div><p data-no-i18n>' + esc(notes) + '</p></div>' : '') +
      '<div class="update-progress" id="updateSheetProgress"' + (updateState.status === 'downloading' ? '' : ' hidden') + '>' +
        '<div class="update-progress-bar"><i id="updateSheetProgressFill"></i></div>' +
        '<span class="update-progress-text" id="updateSheetProgressText"></span>' +
      '</div>' +
      '<p class="update-sheet-status" id="updateSheetStatus"></p>' +
      '<div class="sheet-actions">' +
        '<button type="button" class="btn primary block" id="updateSheetPrimary" data-setting="action" data-value="' + updateButtonValue() + '">' + esc(updateSheetButtonText()) + '</button>' +
        '<button type="button" class="btn ghost block" data-setting="action" data-value="open-update-page">在 GitHub 查看</button>' +
        '<button type="button" class="btn ghost block" data-setting="action" data-value="skip-update">跳过此版本</button>' +
        '<button type="button" class="btn ghost block" data-act="close">稍后再说</button>' +
      '</div>' +
      '<p class="settings-note">将从 GitHub Releases 下载 APK，下载完成后由系统安装器确认安装；首次可能需要允许本应用安装未知应用。</p>';
  }

  function renderUpdateSheet() {
    if (!updateState.info) return;
    openSheet(updateSheetHtml(), null, 'update');
    paintUpdateUI();
  }

  function setUpdateText(id, text) {
    var el = $(id);
    if (!el) return;
    var next = trText(text);
    if (el.textContent !== next) el.textContent = next;
  }

  function paintUpdateUI() {
    var statusText = updateStatusText();
    setUpdateText('updateStatusText', statusText);
    var sb = $('settingsUpdateBtn');
    if (sb) {
      sb.textContent = trText(settingsUpdateButtonText());
      sb.setAttribute('data-value', settingsUpdateButtonValue());
      sb.disabled = settingsUpdateDisabled();
    }
    var showProgress = updateState.status === 'downloading';
    var wrap = $('updateProgressWrap');
    var fill = $('updateProgressFill');
    if (wrap) wrap.hidden = !showProgress;
    if (fill && showProgress) {
      fill.style.width = (updateState.progress >= 0 ? updateProgressPercent() + '%' : '35%');
    }
    var sh = $('sheet');
    if (sh && !sh.hidden && sh.getAttribute('data-sheet-kind') === 'update') {
      setUpdateText('updateSheetStatus', statusText);
      var pb = $('updateSheetPrimary');
      if (pb) {
        pb.textContent = trText(updateSheetButtonText());
        pb.setAttribute('data-value', updateButtonValue());
        pb.disabled = updateSheetButtonDisabled();
      }
      var sw = $('updateSheetProgress');
      var sf = $('updateSheetProgressFill');
      var st = $('updateSheetProgressText');
      if (sw) sw.hidden = !showProgress;
      if (showProgress) {
        var pct = updateProgressPercent();
        if (sf) sf.style.width = updateState.progress >= 0 ? pct + '%' : '35%';
        if (st) st.textContent = updateState.progress >= 0 ? pct + '%' : '';
      }
    }
  }

  function autoCheckUpdate() {
    if (updateState.autoChecked || updateState.status !== 'idle') return;
    updateState.autoChecked = true;
    if (!hasUpdateBridge()) return;
    checkForUpdate(false);
  }

  function checkForUpdate(showFeedback) {
    if (updateBusy()) return Promise.resolve();
    if (!hasUpdateBridge()) {
      updateState.status = 'error';
      updateState.errorCode = 'no_bridge';
      updateState.retryAction = 'check';
      paintUpdateUI();
      if (showFeedback) toast(updateErrorText(), true);
      return Promise.resolve();
    }
    updateState.status = 'checking';
    updateState.progress = -1;
    updateState.errorCode = '';
    updateState.errorMessage = '';
    updateState.retryAction = 'check';
    paintUpdateUI();
    return nativeUpdateCall('checkUpdate').then(function (res) {
      if (!res || !res.ok) {
        updateState.status = 'error';
        updateState.errorCode = (res && res.code) ? res.code : 'network';
        updateState.errorMessage = (res && res.message) ? res.message : '';
        updateState.retryAction = 'check';
        paintUpdateUI();
        if (showFeedback) toast(updateErrorText(), true);
        return;
      }
      var latestVersion = String(res.latestVersion || '').replace(/^v/i, '');
      if (!latestVersion) {
        updateState.status = 'error';
        updateState.errorCode = 'parse';
        updateState.retryAction = 'check';
        paintUpdateUI();
        if (showFeedback) toast(updateErrorText(), true);
        return;
      }
      updateState.info = {
        currentVersion: res.currentVersion || APP_VERSION,
        latestVersion: latestVersion,
        tagName: res.tagName || ('v' + latestVersion),
        hasUpdate: !!res.hasUpdate,
        apkSize: Number(res.apkSize) || 0,
        htmlUrl: res.htmlUrl || 'https://github.com/weiherty/carbon-board/releases/latest',
        notes: res.notes || '',
        publishedAt: res.publishedAt || ''
      };
      var skipped = getSkippedUpdateVersion() === latestVersion;
      updateState.skipped = skipped;
      var downloadedVersion = String(res.downloadedVersion || '').replace(/^v/i, '');
      var hasDownloaded = !!res.downloaded && downloadedVersion === latestVersion;
      if (updateState.info.hasUpdate && hasDownloaded) {
        updateState.status = 'ready';
        updateState.progress = 100;
        updateState.retryAction = 'install';
        paintUpdateUI();
        if (showFeedback) {
          renderUpdateSheet();
        } else if (!skipped) {
          var shReady = $('sheet');
          if (!shReady || shReady.hidden) renderUpdateSheet();
        }
      } else if (updateState.info.hasUpdate) {
        updateState.status = 'available';
        paintUpdateUI();
        if (showFeedback) {
          renderUpdateSheet();
          toast('发现新版本 v' + latestVersion);
        } else if (!skipped) {
          var sh = $('sheet');
          if (!sh || sh.hidden) renderUpdateSheet();
        }
      } else {
        updateState.status = 'latest';
        paintUpdateUI();
        if (showFeedback) toast('已是最新版本');
      }
    }).catch(function (err) {
      var e = normalizeUpdateError(err);
      updateState.status = 'error';
      updateState.errorCode = e.code || 'network';
      updateState.errorMessage = e.message || '';
      updateState.retryAction = 'check';
      paintUpdateUI();
      if (showFeedback) toast(updateErrorText(), true);
    });
  }

  function startDownloadUpdate() {
    if (updateBusy() || !updateState.info || !updateState.info.hasUpdate) return Promise.resolve();
    if (!hasUpdateBridge()) {
      updateState.status = 'error';
      updateState.errorCode = 'no_bridge';
      updateState.retryAction = 'download';
      paintUpdateUI();
      toast(updateErrorText(), true);
      return Promise.resolve();
    }
    updateState.status = 'downloading';
    updateState.progress = -1;
    updateState.errorCode = '';
    updateState.errorMessage = '';
    updateState.retryAction = 'download';
    paintUpdateUI();
    return nativeUpdateCall('downloadUpdate', function (pct) {
      if (updateState.status !== 'downloading') return;
      updateState.progress = pct;
      paintUpdateUI();
    }).then(function (res) {
      if (!res || !res.ok) {
        updateState.status = 'error';
        updateState.errorCode = (res && res.code) ? res.code : 'download_failed';
        updateState.errorMessage = (res && res.message) ? res.message : '';
        updateState.retryAction = 'download';
        paintUpdateUI();
        toast(updateErrorText(), true);
        return;
      }
      updateState.status = 'ready';
      updateState.progress = 100;
      updateState.retryAction = 'install';
      paintUpdateUI();
      return installDownloadedUpdate();
    }).catch(function (err) {
      var e = normalizeUpdateError(err);
      updateState.status = 'error';
      updateState.errorCode = e.code || 'download_failed';
      updateState.errorMessage = e.message || '';
      updateState.retryAction = 'download';
      paintUpdateUI();
      toast(updateErrorText(), true);
    });
  }

  function installDownloadedUpdate() {
    if (!hasUpdateBridge()) {
      updateState.status = 'error';
      updateState.errorCode = 'no_bridge';
      updateState.retryAction = 'install';
      paintUpdateUI();
      toast(updateErrorText(), true);
      return Promise.resolve();
    }
    return nativeUpdateCall('installUpdate').then(function (res) {
      if (res && res.ok) {
        updateState.status = 'install_prompted';
        updateState.errorCode = '';
        updateState.errorMessage = '';
        paintUpdateUI();
        toast('已调起系统安装器');
        return;
      }
      var code = (res && res.code) ? res.code : 'install_failed';
      if (code === 'permission_required') {
        updateState.status = 'permission_required';
        updateState.errorCode = 'permission_required';
        updateState.errorMessage = '';
        updateState.retryAction = 'install';
        paintUpdateUI();
        toast('请在系统设置中允许安装未知应用');
        return;
      }
      updateState.status = 'error';
      updateState.errorCode = code;
      updateState.errorMessage = (res && res.message) ? res.message : '';
      updateState.retryAction = (code === 'invalid_apk' || code === 'no_file' || code === 'storage') ? 'download' : 'install';
      paintUpdateUI();
      toast(updateErrorText(), true);
    }).catch(function (err) {
      var e = normalizeUpdateError(err);
      updateState.status = 'error';
      updateState.errorCode = e.code || 'install_failed';
      updateState.errorMessage = e.message || '';
      updateState.retryAction = (e.code === 'invalid_apk' || e.code === 'no_file' || e.code === 'storage') ? 'download' : 'install';
      paintUpdateUI();
      toast(updateErrorText(), true);
    });
  }

  function skipCurrentUpdate() {
    var info = updateState.info;
    if (!info || !info.hasUpdate) return;
    var version = info.latestVersion || '';
    try { if (version) localStorage.setItem(UPDATE_SKIPPED_KEY, version); } catch (e) { /* ignore */ }
    updateState.skipped = true;
    closeSheet();
    toast('已跳过此版本');
  }

  function openUpdatePage() {
    var url = (updateState.info && updateState.info.htmlUrl) || 'https://github.com/weiherty/carbon-board/releases/latest';
    if (window.Native && typeof window.Native.openUrl === 'function') {
      window.Native.openUrl(url);
      return;
    }
    try { window.open(url, '_blank'); } catch (e) { /* ignore */ }
  }

  function runUpdateAction(val) {
    if (val === 'show-update') { renderUpdateSheet(); return; }
    if (val === 'check-update') { checkForUpdate(true); return; }
    if (val === 'download-update') { startDownloadUpdate(); return; }
    if (val === 'install-update') { installDownloadedUpdate(); return; }
    if (val === 'open-update-page') { openUpdatePage(); return; }
    if (val === 'skip-update') { skipCurrentUpdate(); return; }
  }

  function openSettingsSheet() {
    var theme = state.settings.theme;
    var lang = state.settings.lang;
    var quotaHtml = quotaPanelHtml();
    var accountHtml;
    if (state.user) {
      accountHtml =
        '<div class="settings-account">' +
          avatarSlotHtml(state.user.name, 'settings-avatar') +
          '<div class="who"><b data-no-i18n>' + esc(state.user.name) + '</b><span>已登录 · 三个游戏账号互通</span></div>' +
          '<button type="button" class="btn ghost small" data-setting="action" data-value="switch-account">切换账号</button>' +
        '</div>' +
        (quotaHtml ? '<div class="settings-quota">' + quotaHtml + '</div>' : '') +
        '<div class="settings-row" style="margin-top:7px">' +
          '<div class="copy"><b>提交策略</b><span>上传 .py 文件或粘贴代码，直接进入评测队列。</span></div>' +
          '<button type="button" class="btn primary small" data-setting="action" data-value="submit">上传</button>' +
        '</div>' +
        '<div class="settings-row">' +
          '<div class="copy"><b>退出登录</b><span>清除本机保存的登录会话，不会删除任何线上策略。</span></div>' +
          '<button type="button" class="btn danger small" data-setting="action" data-value="logout">退出登录</button>' +
        '</div>';
    } else {
      accountHtml =
        '<div class="settings-account">' +
          avatarSlotHtml('', 'settings-avatar', '·') +
          '<div class="who"><b>未登录官网账号</b><span>登录后可同步三个游戏的自有策略成绩。</span></div>' +
          '<button type="button" class="btn primary small" data-setting="action" data-value="login">登录</button>' +
        '</div>';
    }
    var html =
      '<div class="sheet-head">' +
        '<div><h2>设置</h2><div class="sub">语言、外观与数据</div></div>' +
        '<button type="button" class="icon-btn sheet-close" data-act="close" aria-label="关闭">' + ICONS.close + '</button>' +
      '</div>' +
      '<div class="settings-section">' +
        '<div class="section-label">外观</div>' +
        '<div class="settings-options" id="themeOptions">' +
          settingOption('theme', 'system', '跟随系统', theme) +
          settingOption('theme', 'light', '浅色', theme) +
          settingOption('theme', 'dark', '深色', theme) +
        '</div>' +
        '<p class="settings-hint">选择“跟随系统”后，应用会随手机的深色模式自动切换。</p>' +
      '</div>' +
      '<div class="settings-section">' +
        '<div class="section-label">语言</div>' +
        '<div class="settings-options" id="langOptions">' +
          settingOption('lang', 'system', '跟随系统', lang) +
          settingOption('lang', 'zh', '简体中文', lang) +
          settingOption('lang', 'zh-Hant', '繁體中文', lang) +
          settingOption('lang', 'en', 'English', lang) +
        '</div>' +
        '<p class="settings-hint">选择“跟随系统”时，简体中文系统显示简体中文，繁体中文系统显示繁體中文，其他语言显示 English。</p>' +
      '</div>' +
      '<div class="settings-section">' +
        '<div class="section-label">账号与数据</div>' +
        accountHtml +
        '<div class="settings-row" style="margin-top:7px">' +
          '<div class="copy"><b>清除本地缓存</b><span>清除已缓存的成绩数据，下次刷新会重新加载；不会退出登录。</span></div>' +
          '<button type="button" class="btn ghost small" data-setting="action" data-value="clear-cache">清除</button>' +
        '</div>' +
      '</div>' +
      '<div class="settings-section">' +
        '<div class="section-label">关于</div>' +
        '<div class="meta-list">' +
          '<div class="meta-row"><span class="k">版本</span><span class="v settings-version">CarbonBoard v' + APP_VERSION + '</span></div>' +
          '<div class="meta-row"><span class="k">数据来源</span><span class="v">117.72.210.134</span></div>' +
          '<div class="meta-row"><span class="k">客户端类型</span><span class="v">非官方客户端</span></div>' +
        '</div>' +
        '<div class="settings-row update-row" style="margin-top:8px">' +
          '<div class="copy"><b>GitHub 更新</b><span id="updateStatusText">' + esc(updateStatusText()) + '</span></div>' +
          '<button type="button" class="btn primary small" id="settingsUpdateBtn" data-setting="action" data-value="' + settingsUpdateButtonValue() + '"' + (settingsUpdateDisabled() ? ' disabled' : '') + '>' + esc(settingsUpdateButtonText()) + '</button>' +
        '</div>' +
        '<div class="update-progress" id="updateProgressWrap"' + (updateState.status === 'downloading' ? '' : ' hidden') + '>' +
          '<div class="update-progress-bar"><i id="updateProgressFill"></i></div>' +
        '</div>' +
        '<button type="button" class="btn ghost small block" data-setting="action" data-value="open-site">打开官网 ↗</button>' +
        '<p class="settings-note"><b>隐私与数据说明</b><br>本应用仅在本地保存登录会话、设置和成绩缓存，不会上传其他个人数据。成绩与排名数据来自 Carbon League 官网。</p>' +
      '</div>' +
      '<div class="settings-actions">' +
        '<button type="button" class="btn danger small block" data-setting="action" data-value="reset">恢复默认设置</button>' +
        '<p class="settings-note" style="margin-top:0;text-align:center">将会重置语言和外观并清除成绩缓存，但不会退出登录。</p>' +
      '</div>';
    openSheet(html, null, 'settings');
  }

  function handleSettingClick(el) {
    var setting = el.getAttribute('data-setting');
    var val = el.getAttribute('data-value');
    if (setting === 'theme') {
      if (val !== 'system' && val !== 'light' && val !== 'dark') return;
      if (state.settings.theme === val) return;
      state.settings.theme = val;
      saveSettings();
      applyTheme();
      var top = $('sheet').scrollTop;
      openSettingsSheet();
      $('sheet').scrollTop = top;
      return;
    }
    if (setting === 'lang') {
      if (val !== 'system' && val !== 'zh' && val !== 'zh-Hant' && val !== 'en') return;
      if (state.settings.lang === val) return;
      state.settings.lang = val;
      saveSettings();
      applyLanguageChange();
      return;
    }
    if (setting === 'action') {
      if (val === 'switch-account') { openAccountSheet(); return; }
      if (val === 'login') { openAccountSheet('login'); return; }
      if (val === 'submit') { openSubmitSheet(); return; }
      if (val === 'logout') { handleLogout(); return; }
      if (val === 'clear-cache') { clearLocalCache(); toast('缓存已清空，登录状态保留'); return; }
      if (val === 'show-update' || val === 'check-update' || val === 'download-update' || val === 'install-update'
          || val === 'open-update-page' || val === 'skip-update') {
        runUpdateAction(val);
        return;
      }
      if (val === 'open-site') {
        var url = 'https://117.72.210.134/';
        if (window.Native && typeof window.Native.openUrl === 'function') window.Native.openUrl(url);
        else toast(url);
        return;
      }
      if (val === 'reset') {
        state.settings = { lang: 'system', theme: 'system' };
        saveSettings();
        applyTheme();
        clearLocalCache();
        applyLanguageChange();
        toast('已恢复默认设置');
        return;
      }
    }
  }

  function submitLogin() {
    var uEl = $('loginUser'), pEl = $('loginPass'), errEl = $('loginError'), btn = $('loginSubmit');
    if (!uEl || !pEl || !btn) return;
    var username = uEl.value.trim(), password = pEl.value;
    if (!username) { errEl.textContent = '请输入用户名'; uEl.focus(); return; }
    if (!password) { errEl.textContent = '请输入密码'; pEl.focus(); return; }
    if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
    errEl.textContent = '';
    btn.disabled = true;
    btn.textContent = '登录中…';
    doLogin(username, password).then(function () {
      if (!state.user) throw new Error('登录未生效，请重试');
      closeSheet();
      toast('登录成功');
      enterMine();
    }).catch(function (err) {
      errEl.textContent = (err && err.message) ? err.message : '登录失败，请稍后重试';
      btn.disabled = false;
      btn.textContent = '登录并查看我的策略';
    });
  }

  function handleLogout() {
    closeSheet();
    doLogout().then(function () {
      if (state.author) {
        enterPublic(state.author);
      } else {
        state.mode = null;
        saveState();
        resetData();
        renderAll();
      }
      toast('已退出登录');
    });
  }

  /* ---------------- events ---------------- */
  $('refreshBtn').addEventListener('click', function () {
    if (!state.mode) return;
    refreshAll({ toast: true });
  });

  $('accountBtn').addEventListener('click', function () {
    openAccountSheet();
  });

  $('settingsBtn').addEventListener('click', function () {
    openSettingsSheet();
  });

  $('gameTabs').addEventListener('click', function (ev) {
    var btn = ev.target.closest ? ev.target.closest('.game-tab') : null;
    if (!btn) return;
    var tab = btn.getAttribute('data-tab');
    if (!tab || GAMES.indexOf(tab) < 0 || tab === state.tab) return;
    state.tab = tab;
    summaryOpen = false;
    resetListQuery();
    saveState();
    renderTabs();
    renderHero();
    renderSummary();
    renderListHead();
    renderList();
    if (window.scrollY > 300) {
      try { window.scrollTo({ top: 0, behavior: 'smooth' }); } catch (e) { window.scrollTo(0, 0); }
    }
  });

  $('sortBtn').addEventListener('click', function () {
    state.sort = state.sort === 'rank' ? 'score' : 'rank';
    saveState();
    renderListHead();
    renderList();
  });

  $('fortnightBtn').addEventListener('click', function () {
    openFortnightSheet(state.tab || 'carbon');
  });

  $('listQuery').addEventListener('input', function () {
    state.query = this.value || '';
    renderListHead();
    renderList();
  });
  $('listQueryClear').addEventListener('click', function () {
    resetListQuery();
    renderListHead();
    renderList();
    var input = $('listQuery');
    if (input) input.focus();
  });

  $('list').addEventListener('click', function (ev) {
    var t = ev.target;
    var actEl = t.closest ? t.closest('[data-state-act]') : null;
    if (actEl) {
      var act = actEl.getAttribute('data-state-act');
      if (act === 'retry') loadData({ toast: true });
      else if (act === 'account') openAccountSheet('public');
      else if (act === 'clear-query') {
        resetListQuery();
        renderListHead();
        renderList();
      }
      return;
    }
    var card = t.closest ? t.closest('.card') : null;
    if (!card) return;
    openDetail(card.getAttribute('data-game'), card.getAttribute('data-id'));
  });

  $('contextBar').addEventListener('click', function (ev) {
    var t = ev.target;
    var el = t.closest ? t.closest('[data-ctx]') : null;
    if (!el) return;
    var act = el.getAttribute('data-ctx');
    if (act === 'account') openAccountSheet();
    else if (act === 'submit') openSubmitSheet();
    else if (act === 'mine') enterMine();
    else if (act === 'login') openAccountSheet('login');
    else if (act === 'career') openCareerSheet(state.tab || 'carbon', null, { fromDetail: null });
  });

  $('summary').addEventListener('click', function (ev) {
    var toggle = ev.target && ev.target.closest ? ev.target.closest('[data-summary-toggle]') : null;
    if (!toggle) return;
    summaryOpen = !summaryOpen;
    renderSummary();
  });

  $('welcome').addEventListener('click', function (ev) {
    var t = ev.target;
    var el = t.closest ? t.closest('[data-welcome-act]') : null;
    if (!el) return;
    var act = el.getAttribute('data-welcome-act');
    if (act === 'login') openAccountSheet('login');
    else if (act === 'public') openAccountSheet('public');
  });

  $('actionDialogBackdrop').addEventListener('click', function () { closeActionDialog(); });
  $('actionCancelBtn').addEventListener('click', function () { closeActionDialog(); });
  $('actionConfirmBtn').addEventListener('click', performAction);

  $('sheetBackdrop').addEventListener('click', closeSheet);

  $('sheet').addEventListener('click', function (ev) {
    var t = ev.target;
    var submitEl = t.closest ? t.closest('[data-submit-act], [data-submit-mode], [data-submit-game]') : null;
    if (submitEl) {
      var submitAct = submitEl.getAttribute('data-submit-act');
      if (submitAct === 'pick-file') { pickStrategyFile(); return; }
      if (submitAct === 'clear-file') { clearSelectedSubmitFile(); return; }
      var submitMode = submitEl.getAttribute('data-submit-mode');
      if (submitMode) { setSubmitMode(submitMode); return; }
      var submitGame = submitEl.getAttribute('data-submit-game');
      if (submitGame) { setSubmitGame(submitGame); return; }
    }
    var outcomeEl = t.closest ? t.closest('[data-match-outcome]') : null;
    if (outcomeEl && matchState) {
      var nextOutcome = outcomeEl.getAttribute('data-match-outcome') || 'all';
      if (nextOutcome !== matchState.outcome) {
        matchState.outcome = nextOutcome;
        reloadMatchesForFilter();
      }
      return;
    }
    var trackEl = t.closest ? t.closest('[data-match-track]') : null;
    if (trackEl && matchState) {
      var nextTrack = trackEl.getAttribute('data-match-track') || '2';
      if (nextTrack !== matchState.track) {
        matchState.track = nextTrack;
        reloadMatchesForFilter();
      }
      return;
    }
    if (t.closest && t.closest('[data-match-more]') && matchState) {
      loadMatches(false);
      return;
    }
    if (t.closest && t.closest('[data-match-retry]') && matchState) {
      reloadMatchesForFilter();
      return;
    }
    var setEl = t.closest ? t.closest('[data-setting]') : null;
    if (setEl) { handleSettingClick(setEl); return; }
    var fnEl = t.closest ? t.closest('[data-fn-act]') : null;
    if (fnEl) { handleFortnightControl(fnEl); return; }
    var careerEl = t.closest ? t.closest('[data-career-act]') : null;
    if (careerEl) { handleCareerControl(careerEl); return; }
    var el = t.closest ? t.closest('[data-act]') : null;
    if (!el) return;
    var act = el.getAttribute('data-act');
    if (act === 'close') { closeSheet(); return; }
    if (act === 'matches') {
      openMatchesSheet(el.getAttribute('data-game'), el.getAttribute('data-id'));
      return;
    }
    if (act === 'matches-back') {
      var backMs = matchState;
      matchState = null;
      matchSeq++;
      analysisSeq++;
      if (backMs && findStrategy(backMs.game, backMs.sid)) openDetail(backMs.game, backMs.sid);
      else closeSheet();
      return;
    }
    if (act === 'match-analyze') {
      openMatchAnalysis(Number(el.getAttribute('data-index')));
      return;
    }
    if (act === 'match-back-list') {
      backToMatchList();
      return;
    }
    if (act === 'replay') {
      if (matchState) {
        var replayEntry = matchState.entries[Number(el.getAttribute('data-index'))];
        if (replayEntry) openReplayForEntry(replayEntry, 0);
      }
      return;
    }
    if (act === 'replay-current') {
      if (matchState && matchState.current) {
        openReplayForEntry(matchState.current, numOrNull(el.getAttribute('data-step')) || 0);
      }
      return;
    }
    if (act === 'career') {
      openCareerSheet(el.getAttribute('data-game'), el.getAttribute('data-id'), {
        fromDetail: openDetailRef ? { game: openDetailRef.game, id: openDetailRef.id } : null
      });
      return;
    }
    if (act === 'career-self') {
      var cg = el.getAttribute('data-game') || (careerState && careerState.game) || state.tab || 'carbon';
      if (!state.user) { closeSheet(); openAccountSheet('login'); return; }
      var keepFrom = careerState ? careerState.fromDetail : null;
      openCareerSheet(cg, null, { fromDetail: keepFrom });
      return;
    }
    if (act === 'career-back') {
      var fd = careerState && careerState.fromDetail;
      if (fd && findStrategy(fd.game, fd.id)) openDetail(fd.game, fd.id);
      else closeSheet();
      return;
    }
    if (act === 'career-retry') {
      if (careerState) openCareerSheet(careerState.game, careerState.self ? null : careerState.authorId, { fromDetail: careerState.fromDetail });
      return;
    }
    if (act === 'career-login') { closeSheet(); openAccountSheet('login'); return; }
    if (act === 'submit-strategy') { openSubmitSheet(); return; }
    if (act === 'delete' || act === 'visibility' || act === 'challenge' || act === 'suspend' || act === 'resume') {
      if (el.disabled) return;
      openActionDialog(act, el.getAttribute('data-game'), el.getAttribute('data-id'));
      return;
    }
    if (act === 'download-strategy') {
      if (el.disabled) return;
      startStrategyDownload(el, el.getAttribute('data-game'), el.getAttribute('data-id'), el.getAttribute('data-name') || '');
      return;
    }
    if (act === 'web') {
      var path = el.getAttribute('data-web') || '/';
      var url = 'https://117.72.210.134' + path;
      if (window.Native && typeof window.Native.openUrl === 'function') window.Native.openUrl(url);
      else toast(url);
      return;
    }
    if (act === 'retry-tank-ranks') { retryTankRankStats(el.getAttribute('data-id'), el.getAttribute('data-track')); return; }
    if (act === 'go-mine') { closeSheet(); enterMine(); return; }
    if (act === 'refresh') { closeSheet(); refreshAll({ toast: true }); return; }
    if (act === 'logout') { handleLogout(); return; }
  });

  $('sheet').addEventListener('change', function (ev) {
    var sel = ev.target && ev.target.closest ? ev.target.closest('[data-career-week-select]') : null;
    if (!sel || !careerState) return;
    var weekValue = Number(sel.value);
    if (isFinite(weekValue)) {
      careerState.weekStart = weekValue;
      paintCareerSheet();
    }
  });

  $('sheet').addEventListener('input', function (ev) {
    var target = ev.target;
    if (target && target.id === 'fnQuery' && fortnightState) {
      fortnightState.query = target.value || '';
      applyFortnightFilter();
    }
  });

  $('sheet').addEventListener('scroll', function (ev) {
    var target = ev.target;
    if (target && target.classList && target.classList.contains('fn-periods')) updateFortnightPeriodHints();
  }, true);
  window.addEventListener('resize', function () {
    if (fortnightState && !$('sheet').hidden) updateFortnightPeriodHints();
  });

  window.__handleBack = function () {
    if (actionState) {
      if (!actionState.busy) closeActionDialog();
      return true;
    }
    var sh = $('sheet');
    if (sh && !sh.hidden) {
      if (matchState && matchState.view === 'analysis') { backToMatchList(); return true; }
      closeSheet();
      return true;
    }
    return false;
  };

  function updateToTop() {
    var btn = $('toTop');
    if (!btn) return;
    var show = window.scrollY > 480 && !document.body.classList.contains('sheet-open');
    if (show) btn.classList.add('show');
    else btn.classList.remove('show');
  }
  function bindToTop() {
    var btn = $('toTop');
    if (!btn) return;
    window.addEventListener('scroll', function () {
      if (toTopRaf) return;
      toTopRaf = requestAnimationFrame(function () { toTopRaf = 0; updateToTop(); });
    }, { passive: true });
    btn.addEventListener('click', function () {
      btn.classList.remove('show');
      try { window.scrollTo({ top: 0, behavior: 'smooth' }); }
      catch (e) { window.scrollTo(0, 0); }
    });
    updateToTop();
  }

  /* ---------------- boot ---------------- */
  function boot() {
    restoreState();
    applyTheme();
    applyLanguageAttributes();
    installI18nObserver();
    bindSystemListeners();
    bindToTop();
    loadAvatarIndex();
    renderAll();
    refreshCarbonScale(true);
    refreshSession().then(function () {
      state.bootError = '';
      decideMode();
    }).catch(function (err) {
      state.bootError = (err && err.message) ? err.message : '网络连接失败';
      decideMode();
    });
    setTimeout(function () { autoCheckUpdate(); }, 600);
  }

  function decideMode() {
    var savedMode = state.mode;
    if (savedMode === 'mine') {
      state.mode = 'mine';
    } else if (state.author) {
      state.mode = 'public';
    } else if (state.user) {
      state.mode = 'mine';
    } else {
      state.mode = null;
    }
    resetData();
    renderAll();
    if (state.mode) loadData();
  }

  // expose for testing
  window.__app = {
    state: state,
    mapCarbon: mapCarbon, mapMr: mapMr, mapTanks: mapTanks,
    buildCarbonSpeed: buildCarbonSpeed, carbonSpeedInfo: carbonSpeedInfo,
    carbonBoardRankItems: carbonBoardRankItems, formatSpeedMs: fmtStepMs,
    buildCarbonTiming: buildCarbonTiming, carbonSpeedInfo: carbonSpeedInfo, carbonIsLight: carbonIsLight,
    carbonScaleValue: carbonScaleValue,
    refreshCarbonScale: refreshCarbonScale,
    sortStrategies: sortStrategies,
    fetchGame: fetchGame,
    enterPublic: enterPublic, enterMine: enterMine,
    loadData: loadData,
    openDetail: openDetail, openAccountSheet: openAccountSheet,
    openCareerSheet: openCareerSheet, careerGameParam: careerGameParam, careerMonday: careerMonday,
    careerBadgeDefs: careerBadgeDefs, careerWeekStats: careerWeekStats,
    openFortnightSheet: openFortnightSheet, fortnightBoardPath: fortnightBoardPath,
    decisionTimePath: decisionTimePath, fmtDurationMs: fmtDurationMs,
    openActionDialog: openActionDialog, closeActionDialog: closeActionDialog,
    openSettingsSheet: openSettingsSheet,
    updateState: updateState, checkForUpdate: checkForUpdate,
    startDownloadUpdate: startDownloadUpdate, installDownloadedUpdate: installDownloadedUpdate,
    renderUpdateSheet: renderUpdateSheet,
    openSubmitSheet: openSubmitSheet,
    refreshAll: refreshAll,
    quotaInfo: quotaInfo,
    tankRankKey: tankRankKey, fetchTankRankStats: fetchTankRankStats,
    isShared: isShared,
    APP_VERSION: APP_VERSION,
    resolvedLang: resolvedLang, resolvedTheme: resolvedTheme, systemLang: systemLang, langFromTag: langFromTag,
    refreshSession: refreshSession,
    avatarHash: avatarHash, avatarSrcFor: avatarSrcFor, loadAvatarIndex: loadAvatarIndex
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();