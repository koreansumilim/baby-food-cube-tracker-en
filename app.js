/* ==========================================================================
   CubeShelf — Baby Food Cube & Freezer Inventory Tracker (US / UK edition)
   - No server · localStorage only · zero external requests
   - FoodSafety.gov storage limit (30 days · 60 days · 14 days) + D-day traffic light
   - oz / tbsp / g cube size units · Purée / Mashed / Finger food (BLW) texture tags
   - FDA Top 9 allergen tracker · 3-day allergy trial · pediatrician summary/CSV
   - Printable freezer labels · JSON backup/restore
   - Cubes taken (stock −1) logged separately from how much baby ate
   ========================================================================== */
(function () {
  'use strict';

  var CFG = window.CUBESHELF_CONFIG || {};
  var STORAGE_KEY = CFG.storageKey || 'cubeshelf.v1.state';

  var CATS = {
    grain: { label: 'Grains', emoji: '🌾' },
    protein: { label: 'Protein', emoji: '🍗' },
    veggie: { label: 'Veggies', emoji: '🥦' },
    fruit: { label: 'Fruit', emoji: '🍎' },
    snack: { label: 'Snacks', emoji: '🍪' }
  };
  var CAT_ORDER = ['grain', 'protein', 'veggie', 'fruit', 'snack'];
  var INTAKE = {
    all: { label: 'Ate all', emoji: '😋' },
    half: { label: 'Half', emoji: '🙂' },
    little: { label: 'A little', emoji: '😐' },
    refused: { label: 'Refused', emoji: '🙅' }
  };
  var INTAKE_KEYS = ['all', 'half', 'little', 'refused'];
  var REACTIONS = {
    none: 'No reaction', rash: 'Rash', redness: 'Redness around mouth',
    diarrhea: 'Diarrhea', vomit: 'Vomiting', other: 'Other'
  };
  var PREFS = { like: 'Loved it', ok: 'Okay', dislike: 'Disliked it' };
  var DISCLAIMER = 'This tool is for organization only and does not replace pediatric medical advice.';

  /* ------------------------------ config-driven tables ------------------------------ */

  var SHELF = CFG.shelfLife || {};
  var SHELF_OPTIONS = (Array.isArray(SHELF.options) && SHELF.options.length) ? SHELF.options : [
    { mode: 'mo1', label: '30 days (1 mo · Best quality)', main: '30 days', sub: '1 mo · Best quality', days: 30, red: 5, amber: 10 },
    { mode: 'mo2', label: '60 days (2 mo · FoodSafety.gov)', main: '60 days', sub: '2 mo · FoodSafety.gov', days: 60, red: 7, amber: 14 },
    { mode: 'd14', label: '14 days (Short)', main: '14 days', sub: 'short storage', days: 14, red: 2, amber: 4 }
  ];
  var SHELF_SOURCE_URL = SHELF.sourceUrl || 'https://www.foodsafety.gov/people-at-risk/children-under-five';

  var UNITS_CFG = CFG.units || {};
  var UNIT_GRAMS = UNITS_CFG.gramsPer || { oz: 30, tbsp: 15, g: 1 };
  var UNITS = (Array.isArray(UNITS_CFG.options) && UNITS_CFG.options.length) ? UNITS_CFG.options : [
    { unit: 'oz', label: 'oz', hint: '1 oz ≈ 30 g' },
    { unit: 'tbsp', label: 'tbsp', hint: '1 tbsp ≈ 15 g' },
    { unit: 'g', label: 'g', hint: 'grams · 1 oz ≈ 30 g' }
  ];
  var DEFAULT_UNIT = UNIT_GRAMS[UNITS_CFG.defaultUnit] ? UNITS_CFG.defaultUnit : 'oz';
  var DEFAULT_CUBE_GRAMS = UNIT_GRAMS[DEFAULT_UNIT] || 30; /* 1 oz */

  var TEXTURES = {};
  (Array.isArray(CFG.textures) && CFG.textures.length ? CFG.textures : [
    { key: 'puree', label: 'Purée', emoji: '🥣' },
    { key: 'mashed', label: 'Mashed', emoji: '🥔' },
    { key: 'finger', label: 'Finger food (BLW)', emoji: '✋' }
  ]).forEach(function (t) { if (t && t.key) TEXTURES[t.key] = t; });

  var ALLERGENS = (Array.isArray(CFG.allergens) && CFG.allergens.length) ? CFG.allergens : [
    { key: 'milk', name: 'Milk', emoji: '🥛' },
    { key: 'egg', name: 'Egg', emoji: '🥚' },
    { key: 'peanut', name: 'Peanut', emoji: '🥜' },
    { key: 'tree_nuts', name: 'Tree nuts', emoji: '🌰' },
    { key: 'soy', name: 'Soy', emoji: '🫘' },
    { key: 'wheat', name: 'Wheat', emoji: '🌾' },
    { key: 'fish', name: 'Fish', emoji: '🐟' },
    { key: 'shellfish', name: 'Shellfish', emoji: '🦐' },
    { key: 'sesame', name: 'Sesame', emoji: '🥯' }
  ];
  var ALLERGEN_STATUS = {
    not_tried: { label: 'Not tried' },
    testing: { label: 'Testing' },
    safe: { label: 'Safe so far' },
    watch: { label: 'Watch' }
  };
  var ALLERGEN_KEYS = ['not_tried', 'testing', 'safe', 'watch'];

  /* ------------------------------ helpers ------------------------------ */

  function $(sel, root) { return (root || document).querySelector(sel); }
  function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function uid() { return Date.now().toString(36) + Math.random().toString(36).slice(2, 8); }
  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function todayISO(base) {
    var d = base instanceof Date ? base : new Date();
    var y = d.getFullYear(), m = d.getMonth() + 1, dd = d.getDate();
    return y + '-' + String(m).padStart(2, '0') + '-' + String(dd).padStart(2, '0');
  }
  function localTime(base) {
    var d = base instanceof Date ? base : new Date();
    return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0');
  }
  function parseISO(iso) {
    var p = String(iso || '').split('-').map(Number);
    return Date.UTC(p[0] || 1970, (p[1] || 1) - 1, p[2] || 1);
  }
  function addDays(iso, n) {
    var dt = new Date(parseISO(iso) + n * 86400000);
    return dt.toISOString().slice(0, 10);
  }
  function diffDays(fromIso, toIso) {
    return Math.round((parseISO(toIso) - parseISO(fromIso)) / 86400000);
  }
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  function fmtMD(iso) {
    var p = String(iso || '').split('-');
    if (p.length < 3) return iso || '';
    return MONTHS[Number(p[1]) - 1] + ' ' + Number(p[2]);
  }
  function fmtLongDate(iso) {
    var p = String(iso || '').split('-');
    if (p.length < 3) return iso || '';
    var wd = WEEKDAYS[new Date(parseISO(iso)).getUTCDay()];
    return wd + ', ' + MONTHS[Number(p[1]) - 1] + ' ' + Number(p[2]);
  }
  function isISO(s) { return typeof s === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(s); }

  function hasShelfMode(mode) {
    return SHELF_OPTIONS.some(function (o) { return o.mode === mode; });
  }
  function defaultShelfMode() {
    return hasShelfMode(SHELF.defaultMode) ? SHELF.defaultMode : SHELF_OPTIONS[0].mode;
  }
  /* v1 stored 'std7' / 'home14'. Map home14 → d14 (14-day short), std7 → new default (30-day). */
  function migrateShelf(v) {
    if (hasShelfMode(v)) return v;
    if (v === 'home14') return hasShelfMode('d14') ? 'd14' : defaultShelfMode();
    if (v === 'std7') return defaultShelfMode();
    return defaultShelfMode();
  }
  function shelfMode() {
    var m = state.settings.shelfLife;
    for (var i = 0; i < SHELF_OPTIONS.length; i++) if (SHELF_OPTIONS[i].mode === m) return SHELF_OPTIONS[i];
    return SHELF_OPTIONS[0];
  }
  function unitOf() {
    var u = state.settings.unit;
    return UNIT_GRAMS[u] ? u : DEFAULT_UNIT;
  }
  function gramsTo(grams, unit) {
    return (Number(grams) || 0) / (UNIT_GRAMS[unit || unitOf()] || 1);
  }
  function gramsFromUnit(value, unit) {
    return Math.round((Number(value) || 0) * (UNIT_GRAMS[unit || unitOf()] || 1) * 10) / 10;
  }
  function fmtAmount(grams, unit) {
    unit = unit || unitOf();
    var per = UNIT_GRAMS[unit] || 1;
    var v = Math.round(((Number(grams) || 0) / per) * 10) / 10;
    var rounded = Math.round(v);
    var s = Math.abs(v - rounded) < 0.049 ? String(rounded) : v.toFixed(1);
    return s + ' ' + unit;
  }
  function amountWithAlt(grams) {
    var u = unitOf();
    if (u === 'g') return fmtAmount(grams, 'g');
    return fmtAmount(grams, u) + ' (' + (Math.round(grams * 10) / 10) + ' g)';
  }
  function defaultAllergens() {
    var out = {};
    ALLERGENS.forEach(function (a) { out[a.key] = { status: 'not_tried', date: '' }; });
    return out;
  }

  /* ------------------------------ state ------------------------------ */

  function defaultState() {
    return {
      version: 2,
      settings: { shelfLife: defaultShelfMode(), unit: DEFAULT_UNIT, babyName: '' },
      items: [], logs: [], pendings: [], tests: [], shopping: [],
      allergens: defaultAllergens()
    };
  }

  function normalize(raw) {
    var base = defaultState();
    if (!raw || typeof raw !== 'object') return base;
    var st = raw.settings && typeof raw.settings === 'object' ? raw.settings : {};
    base.settings.shelfLife = migrateShelf(st.shelfLife);
    base.settings.unit = UNIT_GRAMS[st.unit] ? st.unit : DEFAULT_UNIT;
    base.settings.babyName = typeof st.babyName === 'string' ? st.babyName.slice(0, 12) : '';
    base.items = (Array.isArray(raw.items) ? raw.items : []).filter(function (it) {
      return it && typeof it === 'object' && typeof it.id === 'string' && typeof it.name === 'string' && CATS[it.category];
    }).map(function (it) {
      var total = Math.max(1, parseInt(it.total, 10) || 1);
      var remaining = Math.max(0, Math.min(total, parseInt(it.remaining, 10)));
      if (isNaN(remaining)) remaining = total;
      var grams = Number(it.grams);
      if (!(grams > 0)) grams = DEFAULT_CUBE_GRAMS;
      grams = Math.min(500, Math.round(grams * 10) / 10);
      return {
        id: it.id, name: String(it.name).slice(0, 20), category: it.category,
        kind: it.kind === 'direct' ? 'direct' : 'cube',
        total: total, remaining: remaining,
        frozenDate: isISO(it.frozenDate) ? it.frozenDate : todayISO(),
        shelfDays: it.kind === 'direct' ? (Number(it.shelfDays) || 3) : null,
        memo: typeof it.memo === 'string' ? it.memo.slice(0, 40) : '',
        texture: TEXTURES[it.texture] ? it.texture : '',
        grams: grams,
        createdAt: it.createdAt || new Date().toISOString(),
        consumedAt: it.consumedAt || null,
        deletedAt: it.deletedAt || null,
        deletedRemaining: typeof it.deletedRemaining === 'number' ? it.deletedRemaining : null
      };
    });
    base.logs = (Array.isArray(raw.logs) ? raw.logs : []).filter(function (l) {
      return l && typeof l === 'object' && INTAKE[l.intake];
    }).map(function (l) {
      return {
        id: l.id || uid(), date: isISO(l.date) ? l.date : todayISO(), time: l.time || '',
        takenAt: l.takenAt || '', itemId: l.itemId || '', itemName: String(l.itemName || ''),
        category: CATS[l.category] ? l.category : 'grain',
        takenQty: Math.max(1, parseInt(l.takenQty, 10) || 1), intake: l.intake,
        createdAt: l.createdAt || new Date().toISOString()
      };
    });
    base.pendings = (Array.isArray(raw.pendings) ? raw.pendings : []).filter(function (p) {
      return p && typeof p === 'object' && typeof p.id === 'string';
    }).map(function (p) {
      return {
        id: p.id, itemId: p.itemId || '', itemName: String(p.itemName || ''),
        category: CATS[p.category] ? p.category : 'grain',
        qty: Math.max(1, parseInt(p.qty, 10) || 1),
        date: isISO(p.date) ? p.date : todayISO(), time: p.time || '', takenAt: p.takenAt || ''
      };
    });
    base.tests = (Array.isArray(raw.tests) ? raw.tests : []).filter(function (t) {
      return t && typeof t === 'object' && typeof t.id === 'string' && typeof t.ingredient === 'string';
    }).map(function (t) {
      var days = { '1': blankDay(), '2': blankDay(), '3': blankDay() };
      [1, 2, 3].forEach(function (d) {
        var rec = t.days && t.days[String(d)];
        if (rec && typeof rec === 'object') {
          days[String(d)] = {
            intake: INTAKE[rec.intake] ? rec.intake : '',
            reaction: REACTIONS[rec.reaction] ? rec.reaction : '',
            pref: PREFS[rec.pref] ? rec.pref : '',
            memo: typeof rec.memo === 'string' ? rec.memo.slice(0, 80) : ''
          };
        }
      });
      return {
        id: t.id, ingredient: String(t.ingredient).slice(0, 20),
        startDate: isISO(t.startDate) ? t.startDate : todayISO(),
        days: days, createdAt: t.createdAt || new Date().toISOString()
      };
    });
    base.shopping = (Array.isArray(raw.shopping) ? raw.shopping : []).filter(function (s) {
      return s && typeof s === 'object' && typeof s.text === 'string';
    }).map(function (s) { return { id: s.id || uid(), text: s.text.slice(0, 30), createdAt: s.createdAt || '' }; });
    var algRaw = raw.allergens && typeof raw.allergens === 'object' ? raw.allergens : {};
    ALLERGENS.forEach(function (a) {
      var rec = algRaw[a.key];
      if (rec && typeof rec === 'object') {
        base.allergens[a.key] = {
          status: ALLERGEN_STATUS[rec.status] ? rec.status : 'not_tried',
          date: isISO(rec.date) ? rec.date : ''
        };
      }
    });
    return base;
  }

  function blankDay() { return { intake: '', reaction: '', pref: '', memo: '' }; }

  function seedState() {
    var t = todayISO();
    var now = Date.now();
    function iso(offsetMs) { return new Date(now + offsetMs).toISOString(); }
    function mk(name, category, kind, total, remaining, frozenDate, extra) {
      var it = {
        id: uid(), name: name, category: category, kind: kind, total: total, remaining: remaining,
        frozenDate: frozenDate, shelfDays: kind === 'direct' ? 3 : null, memo: '', texture: '',
        grams: DEFAULT_CUBE_GRAMS, createdAt: iso(0), consumedAt: null, deletedAt: null, deletedRemaining: null
      };
      if (extra) Object.keys(extra).forEach(function (k) { it[k] = extra[k]; });
      return it;
    }
    var items = [
      mk('Sweet potato', 'grain', 'cube', 6, 4, addDays(t, -6), { memo: 'No salt, finely mashed', createdAt: iso(1000), texture: 'puree', grams: 30 }),
      mk('Beef', 'protein', 'cube', 4, 4, addDays(t, -3), { memo: 'Lean beef, thinned', createdAt: iso(2000), texture: 'puree', grams: 30 }),
      mk('Broccoli', 'veggie', 'cube', 5, 4, t, { memo: '15 g steamed florets', createdAt: iso(3000), texture: 'finger', grams: 15 }),
      mk('Apple', 'fruit', 'cube', 3, 1, addDays(t, -1), { memo: '', createdAt: iso(4000), texture: 'mashed', grams: 30 }),
      mk('Banana', 'fruit', 'direct', 2, 2, t, { memo: 'Mashed with a fork', createdAt: iso(5000), texture: 'mashed', grams: 30 })
    ];
    var logs = [
      { id: uid(), date: addDays(t, -1), time: '08:20', takenAt: iso(-86400000), itemId: items[0].id, itemName: 'Sweet potato', category: 'grain', takenQty: 1, intake: 'all', createdAt: iso(-86400000) },
      { id: uid(), date: addDays(t, -1), time: '12:10', takenAt: iso(-86000000), itemId: items[1].id, itemName: 'Beef', category: 'protein', takenQty: 1, intake: 'half', createdAt: iso(-86000000) },
      { id: uid(), date: t, time: '08:05', takenAt: iso(-3600000), itemId: items[3].id, itemName: 'Apple', category: 'fruit', takenQty: 1, intake: 'all', createdAt: iso(-3600000) }
    ];
    var pendings = [
      { id: uid(), itemId: items[2].id, itemName: 'Broccoli', category: 'veggie', qty: 1, date: t, time: '09:10', takenAt: iso(-1800000) }
    ];
    function testDays(records) {
      var out = { '1': blankDay(), '2': blankDay(), '3': blankDay() };
      records.forEach(function (rec, i) { out[String(i + 1)] = rec; });
      return out;
    }
    var tests = [
      {
        id: uid(), ingredient: 'Sweet potato', startDate: addDays(t, -5), createdAt: iso(-432000000),
        days: testDays([
          { intake: 'all', reaction: 'none', pref: 'like', memo: 'Mashed thick and baby loved it' },
          { intake: 'all', reaction: 'none', pref: 'like', memo: '' },
          { intake: 'half', reaction: 'none', pref: 'ok', memo: 'Tried a slightly smaller portion' }
        ])
      },
      {
        id: uid(), ingredient: 'Beef', startDate: addDays(t, -1), createdAt: iso(-86400000),
        days: testDays([
          { intake: 'half', reaction: 'none', pref: 'ok', memo: 'Unsure at first, then ate well' },
          { intake: '', reaction: '', pref: '', memo: '' },
          { intake: '', reaction: '', pref: '', memo: '' }
        ])
      }
    ];
    var allergens = defaultAllergens();
    allergens.milk = { status: 'safe', date: addDays(t, -12) };
    allergens.egg = { status: 'testing', date: addDays(t, -1) };
    return normalize({
      version: 2,
      settings: { shelfLife: defaultShelfMode(), unit: DEFAULT_UNIT, babyName: '' },
      items: items, logs: logs, pendings: pendings, tests: tests, shopping: [], allergens: allergens
    });
  }

  function loadState() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (raw !== null) return normalize(JSON.parse(raw));
    } catch (e) { /* corrupted → seed */ }
    return seedState();
  }
  function saveState() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); } catch (e) { /* storage full/blocked */ }
  }

  var state = loadState();

  /* ------------------------------ ui state ------------------------------ */

  var currentTab = 'freezer';
  var catFilter = 'all';
  var texFilter = 'all';
  var logRange = '7d';
  var addKind = 'cube';
  var addCat = 'grain';
  var addTexture = '';
  var detailItemId = null;
  var dayEdit = { testId: null, day: null };
  var dayPick = { intake: '', reaction: '', pref: '' };
  var toastTimer = null;
  var toastUndoFn = null;

  /* ------------------------------ toast ------------------------------ */

  function toast(msg, opts) {
    opts = opts || {};
    var el = $('#toast'), msgEl = $('#toastMsg'), undoBtn = $('#toastUndo');
    msgEl.textContent = msg;
    toastUndoFn = typeof opts.undo === 'function' ? opts.undo : null;
    undoBtn.hidden = !toastUndoFn;
    el.hidden = false;
    void el.offsetWidth;
    el.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(hideToast, opts.duration || 3000);
  }
  function hideToast() {
    var el = $('#toast');
    el.classList.remove('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      if (!el.classList.contains('show')) el.hidden = true;
    }, 220);
  }

  /* ------------------------------ domain ------------------------------ */

  function activeItems() {
    return state.items.filter(function (i) { return !i.deletedAt && i.remaining > 0; });
  }
  function shelfDaysFor(item) {
    if (item.kind === 'direct') return Number(item.shelfDays) || 3;
    return Number(shelfMode().days) || 30;
  }
  function thresholdsFor(item) {
    if (item.kind === 'direct') return { red: 2, amber: 4 };
    var m = shelfMode();
    return { red: Number(m.red) || 2, amber: Number(m.amber) || 4 };
  }
  function expiryInfo(item, today) {
    var shelf = shelfDaysFor(item);
    var expire = addDays(item.frozenDate, shelf);
    var daysLeft = diffDays(today || todayISO(), expire);
    var th = thresholdsFor(item);
    var level = 'green';
    if (daysLeft <= th.red) level = 'red';
    else if (daysLeft <= th.amber) level = 'orange';
    var badge;
    if (daysLeft < 0) badge = 'D+' + Math.abs(daysLeft) + ' overdue';
    else if (daysLeft === 0) badge = 'D-DAY';
    else badge = 'D-' + daysLeft;
    var levelLabel = level === 'red' ? 'red' : level === 'orange' ? 'amber' : 'plenty';
    return { expire: expire, daysLeft: daysLeft, level: level, badge: badge, levelLabel: levelLabel, shelf: shelf, red: th.red, amber: th.amber };
  }
  function fifoSort(items) {
    return items.slice().sort(function (a, b) {
      if (a.frozenDate !== b.frozenDate) return a.frozenDate < b.frozenDate ? -1 : 1;
      return String(a.createdAt).localeCompare(String(b.createdAt));
    });
  }
  function disposedISO(it) { return it.deletedAt || it.consumedAt || ''; }

  function takeOne(itemId) {
    var it = state.items.filter(function (i) { return i.id === itemId; })[0];
    if (!it || it.deletedAt || it.remaining <= 0) return;
    it.remaining -= 1;
    var isLast = it.remaining === 0;
    if (isLast) it.consumedAt = new Date().toISOString();
    var now = new Date();
    var p = {
      id: uid(), itemId: it.id, itemName: it.name, category: it.category, qty: 1,
      date: todayISO(now), time: localTime(now), takenAt: now.toISOString()
    };
    state.pendings.push(p);
    saveState();
    renderAll();
    toast(isLast ? (it.name + ' — last one taken · moved to Finished') : (it.name + ' · 1 taken'), {
      undo: function () {
        var i = state.pendings.map(function (x) { return x.id; }).indexOf(p.id);
        if (i >= 0) state.pendings.splice(i, 1);
        it.remaining += 1;
        if (isLast) it.consumedAt = null;
        saveState(); renderAll();
      }
    });
  }

  function setPendingIntake(pendingId, intake) {
    if (!INTAKE[intake]) return;
    var idx = -1;
    state.pendings.forEach(function (p, i) { if (p.id === pendingId) idx = i; });
    if (idx < 0) return;
    var p = state.pendings[idx];
    state.pendings.splice(idx, 1);
    state.logs.push({
      id: uid(), date: p.date, time: p.time, takenAt: p.takenAt, itemId: p.itemId,
      itemName: p.itemName, category: p.category, takenQty: p.qty, intake: intake,
      createdAt: new Date().toISOString()
    });
    saveState(); renderAll();
    toast(p.itemName + ' · logged as ' + INTAKE[intake].label);
  }

  function updateLogIntake(logId, intake) {
    if (!INTAKE[intake]) return;
    var log = state.logs.filter(function (l) { return l.id === logId; })[0];
    if (!log) return;
    log.intake = intake;
    saveState(); renderLog(todayISO());
  }

  function deleteItem(id) {
    var it = state.items.filter(function (i) { return i.id === id; })[0];
    if (!it || it.deletedAt) return;
    var prevRemaining = it.remaining, prevConsumedAt = it.consumedAt;
    it.deletedRemaining = it.remaining;
    it.deletedAt = new Date().toISOString();
    var removedPendings = [];
    state.pendings = state.pendings.filter(function (p) {
      if (p.itemId === id) { removedPendings.push(p); return false; }
      return true;
    });
    saveState(); closeAllSheets(); renderAll();
    toast(it.name + ' deleted', {
      undo: function () {
        it.deletedAt = null; it.deletedRemaining = null;
        it.remaining = prevRemaining; it.consumedAt = prevConsumedAt;
        removedPendings.forEach(function (p) { state.pendings.push(p); });
        saveState(); renderAll();
      }
    });
  }

  function restoreItem(id) {
    var it = state.items.filter(function (i) { return i.id === id; })[0];
    if (!it) return;
    if (it.deletedAt) {
      it.deletedAt = null;
      if (it.deletedRemaining != null) it.remaining = it.deletedRemaining;
      it.deletedRemaining = null;
      if (it.remaining <= 0) { it.remaining = 1; it.consumedAt = null; }
    } else if (it.consumedAt) {
      it.consumedAt = null;
      it.remaining = Math.max(1, it.remaining);
    } else {
      return;
    }
    saveState(); renderAll();
    toast(it.name + ' is back in the freezer');
  }

  function addItemFromForm(e) {
    e.preventDefault();
    var nameEl = $('#addName');
    var name = nameEl.value.trim();
    var errEl = $('#addError');
    if (!name) {
      errEl.textContent = 'Please enter a food name.';
      errEl.hidden = false; nameEl.focus(); return;
    }
    errEl.hidden = true;
    var count = parseInt($('#addCount').value, 10);
    if (!count || count < 1) count = 1;
    if (count > 99) count = 99;
    var date = isISO($('#addDate').value) ? $('#addDate').value : todayISO();
    var memo = $('#addMemo').value.trim().slice(0, 40);
    var shelfDays = addKind === 'direct' ? (Number($('#addShelfDays').value) || 3) : null;
    var unit = unitOf();
    var sizeVal = parseFloat($('#addSize').value);
    if (!(sizeVal > 0)) sizeVal = gramsTo(DEFAULT_CUBE_GRAMS, unit);
    var grams = gramsFromUnit(sizeVal, unit);
    if (grams < 1) grams = 1;
    if (grams > 500) grams = 500;
    state.items.push({
      id: uid(), name: name.slice(0, 20), category: addCat, kind: addKind,
      total: count, remaining: count, frozenDate: date, shelfDays: shelfDays, memo: memo,
      texture: addTexture || '', grams: grams,
      createdAt: new Date().toISOString(), consumedAt: null, deletedAt: null, deletedRemaining: null
    });
    saveState(); closeSheet('addSheet'); renderAll();
    toast(addKind === 'cube' ? (name + ' · ' + count + ' cubes added to the freezer') : (name + ' · ' + count + ' added as fresh food'));
  }

  function startTest(e) {
    e.preventDefault();
    var name = $('#testName').value.trim();
    var start = isISO($('#testStart').value) ? $('#testStart').value : todayISO();
    if (!name) { toast('Please enter a food to test.'); $('#testName').focus(); return; }
    state.tests.push({
      id: uid(), ingredient: name.slice(0, 20), startDate: start,
      days: { '1': blankDay(), '2': blankDay(), '3': blankDay() },
      createdAt: new Date().toISOString()
    });
    saveState();
    $('#testName').value = '';
    $('#testStart').value = todayISO();
    renderAll();
    toast(name + ' · 3-day trial started');
  }

  function moveTest(id, dir) {
    var i = -1;
    state.tests.forEach(function (t, idx) { if (t.id === id) i = idx; });
    var j = i + dir;
    if (i < 0 || j < 0 || j >= state.tests.length) return;
    var tmp = state.tests[i]; state.tests[i] = state.tests[j]; state.tests[j] = tmp;
    saveState(); renderTests(todayISO());
    toast('Trial order updated');
  }

  function deleteTest(id) {
    var i = -1;
    state.tests.forEach(function (t, idx) { if (t.id === id) i = idx; });
    if (i < 0) return;
    var removed = state.tests.splice(i, 1)[0];
    saveState(); renderAll();
    toast(removed.ingredient + ' trial deleted', {
      undo: function () { state.tests.splice(i, 0, removed); saveState(); renderAll(); }
    });
  }

  function saveDay() {
    var t = state.tests.filter(function (x) { return x.id === dayEdit.testId; })[0];
    if (!t) return;
    if (!dayPick.intake || !dayPick.reaction) {
      toast('Please choose both intake and reaction.');
      return;
    }
    t.days[String(dayEdit.day)] = {
      intake: dayPick.intake, reaction: dayPick.reaction, pref: dayPick.pref,
      memo: $('#dayMemo').value.trim().slice(0, 80)
    };
    saveState(); closeSheet('daySheet'); renderAll();
    toast(t.ingredient + ' · Day ' + dayEdit.day + ' saved');
  }

  function testStatus(t) {
    var done = 0, alertDay = 0, alertReaction = '';
    [1, 2, 3].forEach(function (d) {
      var rec = t.days[String(d)] || blankDay();
      if (rec.intake && rec.reaction) {
        done++;
        if (rec.reaction !== 'none' && !alertDay) { alertDay = d; alertReaction = rec.reaction; }
      }
    });
    if (alertDay) return { key: 'alert', label: 'Reaction logged', done: done, alertDay: alertDay, alertReaction: alertReaction };
    if (done >= 3) return { key: 'done', label: '3 days complete', done: done };
    return { key: 'progress', label: 'In progress ' + done + '/3 days', done: done };
  }
  function testConclusion(t) {
    var st = testStatus(t);
    if (st.key === 'alert') {
      return { text: 'Day ' + st.alertDay + " logged '" + REACTIONS[st.alertReaction] + "'. Pause this food for now and check with your pediatrician.", cls: 'is-alert' };
    }
    if (st.key === 'done') {
      return { text: 'No reactions over 3 days. You can move on to the next food at your caregiver\'s discretion.', cls: 'is-done' };
    }
    return { text: st.label + ' · Finish each day to see all 3 days together in one place.', cls: '' };
  }

  /* ------------------------------ FDA Top 9 allergens ------------------------------ */

  function allergenByKey(key) {
    return ALLERGENS.filter(function (a) { return a.key === key; })[0] || null;
  }
  function setAllergenStatus(key, status) {
    if (!state.allergens[key] || !ALLERGEN_STATUS[status]) return;
    var rec = state.allergens[key];
    rec.status = status;
    if (status === 'not_tried') rec.date = '';
    else if (!rec.date) rec.date = todayISO();
    saveState(); renderAllergens();
    var a = allergenByKey(key);
    toast((a ? a.name : key) + ' · ' + ALLERGEN_STATUS[status].label + (rec.date ? ' · ' + fmtMD(rec.date) : ''));
  }
  function setAllergenDate(key, value) {
    if (!state.allergens[key]) return;
    var rec = state.allergens[key];
    if (isISO(value)) {
      rec.date = value;
      if (rec.status === 'not_tried') rec.status = 'testing';
    } else {
      rec.date = '';
    }
    saveState(); renderAllergens();
  }

  function addShopping(e) {
    e.preventDefault();
    var input = $('#shopInput');
    var v = input.value.trim();
    if (!v) return;
    state.shopping.push({ id: uid(), text: v.slice(0, 30), createdAt: new Date().toISOString() });
    input.value = '';
    saveState(); renderShare(todayISO());
    toast('Added to shopping list');
  }
  function removeShopping(id) {
    state.shopping = state.shopping.filter(function (s) { return s.id !== id; });
    saveState(); renderShare(todayISO());
  }

  function buildTodayMenuText(today) {
    today = today || todayISO();
    var lines = ['🍼 ' + fmtLongDate(today) + ' · Menu log (CubeShelf)'];
    var baby = state.settings.babyName.trim();
    if (baby) lines.push('Baby: ' + baby);
    var todayLogs = state.logs.filter(function (l) { return l.date === today; })
      .sort(function (a, b) { return String(a.takenAt).localeCompare(String(b.takenAt)); });
    todayLogs.forEach(function (l) {
      lines.push('• ' + (l.time ? l.time + ' ' : '') + l.itemName + ' ×' + l.takenQty + ' — ' + INTAKE[l.intake].label);
    });
    state.pendings.filter(function (p) { return p.date === today; }).forEach(function (p) {
      lines.push('• ' + (p.time ? p.time + ' ' : '') + p.itemName + ' ×' + p.qty + ' — intake not logged');
    });
    if (!todayLogs.length && !state.pendings.some(function (p) { return p.date === today; })) {
      lines.push('• No entries yet today.');
    }
    var urgent = fifoSort(activeItems()).map(function (it) {
      return { it: it, info: expiryInfo(it, today) };
    }).filter(function (x) { return x.info.level === 'red'; });
    if (urgent.length) {
      lines.push('');
      lines.push('🚦 Best used today: ' + urgent.map(function (x) { return x.it.name + ' (' + x.info.badge + ')'; }).join(', '));
    }
    lines.push('');
    lines.push('— CubeShelf');
    return lines.join('\n');
  }

  function buildShoppingText(today) {
    today = today || todayISO();
    var lines = ["🛒 This week's shopping list (CubeShelf)"];
    var need = {};
    state.items.filter(function (it) { return !it.deletedAt; }).forEach(function (it) {
      if (it.remaining <= 1) {
        var note = it.remaining <= 0 ? 'out' : it.remaining + ' left';
        if (!need[it.category]) need[it.category] = [];
        if (need[it.category].indexOf(it.name + ' (' + note + ')') < 0) need[it.category].push(it.name + ' (' + note + ')');
      }
    });
    CAT_ORDER.forEach(function (cat) {
      if (need[cat] && need[cat].length) lines.push(CATS[cat].emoji + ' ' + CATS[cat].label + ': ' + need[cat].join(', '));
    });
    var stockNames = state.items.filter(function (i) { return !i.deletedAt && i.remaining > 0; }).map(function (i) { return i.name; });
    var testNames = state.tests.map(function (t) { return t.ingredient; }).filter(function (n, i, arr) {
      return arr.indexOf(n) === i && stockNames.indexOf(n) < 0;
    });
    if (testNames.length) lines.push('🩺 Foods to introduce: ' + testNames.join(', '));
    if (state.shopping.length) lines.push('📝 Added by hand: ' + state.shopping.map(function (s) { return s.text; }).join(', '));
    if (lines.length === 1) lines.push('• Nothing is running low. Add a note if you need one.');
    lines.push('');
    lines.push('— CubeShelf');
    return lines.join('\n');
  }

  function copyText(text, okMsg) {
    function fallback() {
      var ta = document.createElement('textarea');
      ta.value = text; ta.setAttribute('readonly', '');
      ta.style.position = 'fixed'; ta.style.top = '-1000px'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy'); } catch (e) { /* ignore */ }
      ta.remove();
    }
    try {
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(text).then(function () { toast(okMsg); }, function () { fallback(); toast(okMsg); });
      } else {
        fallback(); toast(okMsg);
      }
    } catch (e) { fallback(); toast(okMsg); }
  }

  function csvCell(v) {
    return '"' + String(v == null ? '' : v).replace(/"/g, '""') + '"';
  }
  function buildAllergyCSV() {
    var header = ['Order', 'Food', 'Start date', 'Final status'];
    [1, 2, 3].forEach(function (d) {
      header.push('Day ' + d + ' date', 'Day ' + d + ' intake', 'Day ' + d + ' reaction', 'Day ' + d + ' preference', 'Day ' + d + ' notes');
    });
    var rows = [header];
    state.tests.forEach(function (t, idx) {
      var st = testStatus(t);
      var finalStatus;
      if (st.key === 'alert') finalStatus = 'Reaction logged: Day ' + st.alertDay + ' ' + REACTIONS[st.alertReaction];
      else if (st.key === 'done') finalStatus = '3 days complete · no reactions';
      else finalStatus = 'In progress (' + st.done + '/3 days)';
      var row = [idx + 1, t.ingredient, t.startDate, finalStatus];
      [1, 2, 3].forEach(function (d) {
        var rec = t.days[String(d)] || blankDay();
        row.push(
          addDays(t.startDate, d - 1),
          rec.intake ? INTAKE[rec.intake].label : '',
          rec.reaction ? REACTIONS[rec.reaction] : '',
          rec.pref ? PREFS[rec.pref] : '',
          rec.memo || ''
        );
      });
      rows.push(row);
    });
    return '\ufeff' + rows.map(function (r) { return r.map(csvCell).join(','); }).join('\r\n');
  }
  function downloadBlob(filename, content, type) {
    var blob = new Blob([content], { type: type || 'text/plain;charset=utf-8' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url; a.download = filename; a.style.display = 'none';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
  }
  function downloadAllergyCSV() {
    if (!state.tests.length) { toast('No allergy trial records to download yet.'); return; }
    downloadBlob('cubeshelf_allergy_trials_' + todayISO() + '.csv', buildAllergyCSV(), 'text/csv;charset=utf-8');
    toast('Allergy trial CSV downloaded');
  }
  function doBackup() {
    var payload = { app: 'cubeshelf', version: 2, exportedAt: new Date().toISOString(), state: state };
    downloadBlob('cubeshelf_backup_' + todayISO() + '.json', JSON.stringify(payload, null, 2), 'application/json');
    toast('JSON backup downloaded');
  }
  function handleRestoreFile(file) {
    if (!file) return;
    var reader = new FileReader();
    reader.onload = function () {
      try {
        var parsed = JSON.parse(String(reader.result));
        var next = parsed && parsed.app === 'cubeshelf' && parsed.state ? parsed.state : (parsed && Array.isArray(parsed.items) ? parsed : null);
        if (!next || !Array.isArray(next.items)) throw new Error('invalid');
        state = normalize(next);
        saveState(); renderAll();
        toast('Backup restored');
      } catch (e) {
        toast('That is not a CubeShelf backup file. Please check the file.');
      }
    };
    reader.onerror = function () { toast("Couldn't read the file."); };
    reader.readAsText(file, 'utf-8');
  }

  function replaceWith(factory, msg) {
    var snapshot = JSON.parse(JSON.stringify(state));
    state = factory();
    saveState(); renderAll();
    toast(msg, {
      undo: function () { state = normalize(snapshot); saveState(); renderAll(); }
    });
  }
  function clearAll() { replaceWith(function () { return defaultState(); }, 'All records cleared'); }
  function reseed() { replaceWith(function () { return seedState(); }, 'Sample data restored'); }

  /* ------------------------------ printable labels ------------------------------ */

  function buildLabelsHTML(today) {
    var items = fifoSort(activeItems());
    var unit = unitOf();
    var html = '';
    items.forEach(function (it) {
      var info = expiryInfo(it, today);
      var tex = it.texture && TEXTURES[it.texture] ? TEXTURES[it.texture].label : '';
      var per = fmtAmount(it.grams, unit);
      var count = it.remaining;
      for (var i = 0; i < count; i++) {
        html += '<div class="label-card" data-label-item="' + esc(it.id) + '">' +
          '<div class="lc-name">' + esc(it.name) + '</div>' +
          '<div class="lc-row"><span>' + (it.kind === 'cube' ? 'Frozen ' : 'Opened ') + esc(fmtMD(it.frozenDate)) + '</span><span>Use by <strong>' + esc(fmtMD(info.expire)) + '</strong></span></div>' +
          '<div class="lc-row"><span>' + esc(per) + (it.kind === 'cube' ? ' cube' : ' portion') + '</span>' +
          (tex ? '<span>' + esc(tex) + '</span>' : '') +
          '<span class="lc-count">' + (i + 1) + '/' + count + '</span></div>' +
          '</div>';
      }
    });
    return html;
  }
  function openPrintLabels() {
    var today = todayISO();
    var items = activeItems();
    if (!items.length) { toast('No cubes in the freezer to label yet.'); return; }
    var count = items.reduce(function (s, i) { return s + i.remaining; }, 0);
    var sheet = $('#labelSheet');
    sheet.innerHTML = '<div class="ls-head">CubeShelf · Freezer labels · ' + esc(fmtLongDate(today)) + ' · ' + count + ' label' + (count === 1 ? '' : 's') + ' · cut along dotted lines</div>' + buildLabelsHTML(today);
    sheet.setAttribute('aria-hidden', 'false');
    document.body.classList.add('label-print');
    try { window.print(); } catch (e) { /* ignore */ }
    toast('Label sheet ready · ' + count + ' label' + (count === 1 ? '' : 's') + ' · use your browser print dialog');
  }
  window.addEventListener('afterprint', function () {
    document.body.classList.remove('label-print');
    var sheet = $('#labelSheet');
    if (sheet) sheet.setAttribute('aria-hidden', 'true');
  });

  /* ------------------------------ render: freezer ------------------------------ */

  function renderStats(today) {
    var active = activeItems();
    var cubes = active.filter(function (i) { return i.kind === 'cube'; }).reduce(function (s, i) { return s + i.remaining; }, 0);
    var cubeGrams = active.filter(function (i) { return i.kind === 'cube'; }).reduce(function (s, i) { return s + (Number(i.grams) || 0) * i.remaining; }, 0);
    var urgent = active.filter(function (i) { return expiryInfo(i, today).level === 'red'; }).length;
    var todayTaken = state.pendings.filter(function (p) { return p.date === today; }).reduce(function (s, p) { return s + p.qty; }, 0);
    $('#statCubes').textContent = String(cubes);
    var wEl = $('#statWeight');
    if (wEl) wEl.textContent = cubes ? ('≈ ' + fmtAmount(cubeGrams)) : 'empty';
    var ul = $('#statUrgentLabel');
    if (ul) ul.textContent = 'Due in ' + shelfMode().red + ' days';
    $('#statUrgent').textContent = String(urgent);
    $('#statToday').textContent = String(todayTaken);
  }

  function renderUnits() {
    var cur = unitOf();
    var seg = $('#unitSeg');
    if (seg) {
      seg.innerHTML = UNITS.map(function (u) {
        var on = u.unit === cur;
        return '<button type="button" class="seg-btn unit-btn' + (on ? ' is-active' : '') + '" data-unit="' + esc(u.unit) + '" aria-pressed="' + on + '" title="' + esc(u.hint || u.label) + '">' + esc(u.label) + '</button>';
      }).join('');
    }
    var hint = $('#unitHint');
    if (hint) {
      var curDef = UNITS.filter(function (u) { return u.unit === cur; })[0];
      hint.textContent = curDef && curDef.hint ? curDef.hint : ('1 ' + cur + ' = ' + UNIT_GRAMS[cur] + ' g');
    }
    updateSizeHint();
  }

  function renderShelf() {
    var cur = state.settings.shelfLife;
    var seg = $('#shelfSeg');
    if (seg) {
      seg.innerHTML = SHELF_OPTIONS.map(function (o) {
        var on = o.mode === cur;
        var full = o.label || ((o.main || o.days + ' days') + ' (' + (o.sub || '') + ')');
        return '<button type="button" class="seg-btn shelf-opt' + (on ? ' is-active' : '') + '" data-shelf="' + esc(o.mode) + '" aria-pressed="' + on + '" aria-label="' + esc(full) + '" title="' + esc(full) + '">' +
          '<span class="so-main">' + esc(o.main || o.label) + '</span>' +
          '<span class="so-sub">' + esc(o.sub || (o.days + ' days')) + '</span></button>';
      }).join('');
    }
    var m = shelfMode();
    var lr = $('#legendRed'), la = $('#legendAmber'), ln = $('#legendNote');
    if (lr) lr.textContent = 'D-' + m.red + ' red';
    if (la) la.textContent = 'D-' + m.amber + ' amber';
    if (ln) ln.textContent = 'FIFO order';
    var src = $('#shelfSource');
    if (src) {
      src.innerHTML = 'Basis: <a href="' + esc(SHELF_SOURCE_URL) + '" target="_blank" rel="noopener">FoodSafety.gov — Children Under Five</a> · 1–2 days fridge · 1–2 months freezer';
    }
    renderUnits();
  }

  function pendingRowHTML(p) {
    var cat = CATS[p.category] ? p.category : 'grain';
    var today = todayISO();
    var when = (p.date === today ? 'Today ' : fmtMD(p.date) + ' ') + (p.time || '');
    return '<div class="pending-row" data-pending-id="' + esc(p.id) + '">' +
      '<div class="pending-info"><span class="cat-dot cat-' + cat + '"></span><strong>' + esc(p.itemName) + '</strong>' +
      '<span class="meta">' + p.qty + ' × · ' + esc(when.trim()) + '</span></div>' +
      '<div class="intake-btns" role="group" aria-label="' + esc(p.itemName) + ' actual intake">' +
      INTAKE_KEYS.map(function (k) {
        return '<button type="button" class="intake-btn intake-' + k + '" data-intake="' + k + '" data-id="' + esc(p.id) + '" aria-label="' + esc(p.itemName) + ' ' + INTAKE[k].label + '">' +
          INTAKE[k].emoji + '<span>' + INTAKE[k].label + '</span></button>';
      }).join('') +
      '</div></div>';
  }

  function renderPending() {
    var today = todayISO();
    var box = $('#pendingBox'), list = $('#pendingList');
    var logBox = $('#logPendingBox'), logList = $('#logPendingList');
    var sorted = state.pendings.slice().sort(function (a, b) { return String(a.takenAt).localeCompare(String(b.takenAt)); });
    if (sorted.length) {
      var html = sorted.map(pendingRowHTML).join('');
      list.innerHTML = html; box.hidden = false;
      logList.innerHTML = html; logBox.hidden = false;
    } else {
      list.innerHTML = ''; box.hidden = true;
      logList.innerHTML = ''; logBox.hidden = true;
    }
  }

  function itemCardHTML(it, today) {
    var info = expiryInfo(it, today);
    var cat = CATS[it.category];
    var pct = it.total > 0 ? Math.round((it.remaining / it.total) * 100) : 0;
    var tex = it.texture && TEXTURES[it.texture] ? TEXTURES[it.texture] : null;
    return '<article class="item-card cat-' + it.category + '" data-item-id="' + esc(it.id) + '" data-kind="' + it.kind + '" data-texture="' + esc(it.texture || '') + '">' +
      '<div class="item-main">' +
        '<div class="item-top">' +
          '<span class="cat-badge">' + cat.emoji + ' ' + cat.label + '</span>' +
          (it.kind === 'direct' ? '<span class="kind-badge">Fresh · not a cube</span>' : '') +
          (tex ? '<span class="tex-badge tex-' + it.texture + '">' + tex.emoji + ' ' + esc(tex.label) + '</span>' : '') +
          '<span class="dday dday-' + info.level + '" data-level="' + info.level + '">' + info.badge + ' · ' + info.levelLabel + '</span>' +
        '</div>' +
        '<h3 class="item-name">' + esc(it.name) + '</h3>' +
        '<div class="item-meta">' +
          '<span>' + (it.kind === 'cube' ? 'Frozen ' : 'Received ') + fmtMD(it.frozenDate) + '</span>' +
          '<span>Use by ' + fmtMD(info.expire) + ' (' + info.shelf + '-day limit)</span>' +
          '<span class="amount-meta"><strong>' + esc(fmtAmount(it.grams)) + '</strong> per ' + (it.kind === 'cube' ? 'cube' : 'portion') + ' · ' + esc(fmtAmount(it.grams * it.remaining)) + ' left</span>' +
          '<span><strong>' + it.remaining + '</strong> of ' + it.total + ' left</span>' +
          (it.memo ? '<span>Note: ' + esc(it.memo) + '</span>' : '') +
        '</div>' +
        '<div class="bar" role="img" aria-label="' + it.remaining + ' of ' + it.total + ' left"><span style="width:' + pct + '%"></span></div>' +
      '</div>' +
      '<div class="item-actions">' +
        '<button type="button" class="btn-take" data-action="take" data-id="' + esc(it.id) + '" aria-label="' + esc(it.name) + ', take 1">−1 ' + (it.kind === 'cube' ? 'Take' : 'Log') + '</button>' +
        '<button type="button" class="btn-more" data-action="detail" data-id="' + esc(it.id) + '" aria-label="' + esc(it.name) + ' details and delete">⋯</button>' +
      '</div>' +
      '</article>';
  }

  function renderFreezer(today) {
    var active = fifoSort(activeItems());
    var filtered = active.filter(function (i) {
      var catOk = catFilter === 'all' || i.category === catFilter;
      var texOk = texFilter === 'all' || i.texture === texFilter;
      return catOk && texOk;
    });
    var list = $('#freezerList'), empty = $('#freezerEmpty');
    list.innerHTML = filtered.map(function (it) { return itemCardHTML(it, today); }).join('');
    if (!filtered.length) {
      empty.hidden = false;
      empty.innerHTML = active.length
        ? 'No foods match these filters right now. Try another category or texture.'
        : 'Freezer is empty. Tap <strong>＋ Add food</strong> to add your first cubes.';
    } else {
      empty.hidden = true;
    }
    $$('#catFilter .mini-chip').forEach(function (b) {
      var on = b.dataset.cat === catFilter;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', String(on));
    });
    $$('#texFilter .mini-chip').forEach(function (b) {
      var on = b.dataset.texFilter === texFilter;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', String(on));
    });
  }

  function renderConsumed(today) {
    var disposed = state.items.filter(function (i) { return i.consumedAt || i.deletedAt; })
      .sort(function (a, b) { return disposedISO(b).localeCompare(disposedISO(a)); });
    var sec = $('#consumedSec'), list = $('#consumedList');
    if (!disposed.length) { sec.hidden = true; list.innerHTML = ''; return; }
    sec.hidden = false;
    list.innerHTML = disposed.map(function (it) {
      var isDeleted = !!it.deletedAt;
      var iso = disposedISO(it);
      var dateStr = iso ? todayISO(new Date(iso)) : today;
      var stateLabel = isDeleted ? 'Deleted' : 'Finished';
      return '<div class="consumed-row" data-item-id="' + esc(it.id) + '">' +
        '<span class="cat-dot cat-' + it.category + '"></span>' +
        '<span class="c-name">' + esc(it.name) + '</span>' +
        '<span class="c-state' + (isDeleted ? ' is-deleted' : '') + '">' + stateLabel + '</span>' +
        '<span class="c-date">' + fmtMD(dateStr) + '</span>' +
        '<button type="button" class="btn-restore" data-restore="' + esc(it.id) + '" aria-label="' + esc(it.name) + ' restore">↩ Restore</button>' +
        '</div>';
    }).join('');
  }

  /* ------------------------------ render: allergen tracker ------------------------------ */

  function allergenRowHTML(a) {
    var rec = state.allergens[a.key] || { status: 'not_tried', date: '' };
    var on = rec.status || 'not_tried';
    return '<div class="alg-row' + (on !== 'not_tried' ? ' is-set' : '') + ' alg-state-' + on + '" data-allergen="' + esc(a.key) + '">' +
      '<div class="alg-top">' +
        '<span class="alg-name"><span class="alg-emoji" aria-hidden="true">' + a.emoji + '</span>' + esc(a.name) + '</span>' +
        '<span class="alg-date-wrap"><span class="alg-date-label" aria-hidden="true">Date</span>' +
        '<input type="date" class="alg-date" data-alg-date="' + esc(a.key) + '" value="' + esc(rec.date || '') + '" aria-label="' + esc(a.name) + ' introduction date"></span>' +
      '</div>' +
      '<div class="alg-opts" role="group" aria-label="' + esc(a.name) + ' status">' +
        ALLERGEN_KEYS.map(function (k) {
          var active = on === k;
          return '<button type="button" class="alg-btn alg-' + k + (active ? ' is-active' : '') + '" data-alg-status="' + k + '" data-alg-key="' + esc(a.key) + '" aria-pressed="' + active + '">' + ALLERGEN_STATUS[k].label + '</button>';
        }).join('') +
      '</div>' +
      '</div>';
  }

  function renderAllergens() {
    var list = $('#allergenList');
    if (!list) return;
    list.innerHTML = ALLERGENS.map(allergenRowHTML).join('');
    var tried = 0, safe = 0, testing = 0, watch = 0;
    ALLERGENS.forEach(function (a) {
      var rec = state.allergens[a.key] || { status: 'not_tried', date: '' };
      if (rec.status !== 'not_tried') tried++;
      if (rec.status === 'safe') safe++;
      if (rec.status === 'testing') testing++;
      if (rec.status === 'watch') watch++;
    });
    var sum = $('#allergenSummary');
    if (sum) sum.textContent = tried + ' of ' + ALLERGENS.length + ' introduced · ' + safe + ' safe so far · ' + testing + ' testing · ' + watch + ' watch';
  }

  /* ------------------------------ render: log ------------------------------ */

  function logEntryHTML(l) {
    var cat = CATS[l.category] ? l.category : 'grain';
    var info = INTAKE[l.intake] || { label: 'Not logged', emoji: '❔' };
    return '<div class="log-entry" data-log-id="' + esc(l.id) + '">' +
      '<div class="log-main"><span class="cat-dot cat-' + cat + '"></span>' +
      '<strong>' + esc(l.itemName) + '</strong><span class="qty">' + l.takenQty + ' ×</span>' +
      '<span class="log-time">' + esc(l.time || '') + '</span></div>' +
      '<span class="intake-tag intake-' + l.intake + '">' + info.emoji + ' ' + info.label + '</span>' +
      '<select class="log-edit" data-log-edit="' + esc(l.id) + '" aria-label="' + esc(l.itemName) + ' edit intake">' +
      INTAKE_KEYS.map(function (k) {
        return '<option value="' + k + '"' + (k === l.intake ? ' selected' : '') + '>' + INTAKE[k].label + '</option>';
      }).join('') +
      '</select></div>';
  }

  function renderLog(today) {
    var from = logRange === 'today' ? today : (logRange === '7d' ? addDays(today, -6) : null);
    var logs = state.logs.filter(function (l) {
      if (!from) return true;
      return l.date >= from && l.date <= today;
    }).slice().sort(function (a, b) { return String(a.takenAt).localeCompare(String(b.takenAt)); });

    var byDate = {};
    logs.forEach(function (l) { if (!byDate[l.date]) byDate[l.date] = []; byDate[l.date].push(l); });
    var dates = Object.keys(byDate).sort(function (a, b) { return a < b ? 1 : -1; });

    var list = $('#logList'), empty = $('#logEmpty');
    list.innerHTML = dates.map(function (d) {
      return '<div class="log-day" data-date="' + d + '">' +
        '<h3 class="log-day-title">' + fmtLongDate(d) + (d === today ? '<span class="today-mark">Today</span>' : '') + '</h3>' +
        byDate[d].map(logEntryHTML).join('') +
        '</div>';
    }).join('');

    if (!logs.length) {
      empty.hidden = false;
      empty.innerHTML = 'No feeding records in this range. Tap <strong>−1 Take</strong> in the Freezer tab, then choose how much baby ate.';
    } else {
      empty.hidden = true;
    }
    $$('#rangeRow .mini-chip').forEach(function (b) {
      var on = b.dataset.range === logRange;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', String(on));
    });
  }

  /* ------------------------------ render: tests ------------------------------ */

  function dayBtnHTML(t, d, today) {
    var rec = t.days[String(d)] || blankDay();
    var dayDate = addDays(t.startDate, d - 1);
    var isToday = dayDate === today;
    var isFuture = dayDate > today;
    var done = !!(rec.intake && rec.reaction);
    var cls = 'day-btn';
    if (done) cls += rec.reaction !== 'none' ? ' day-btn-alert' : ' day-btn-done';
    if (isToday) cls += ' day-btn-today';
    if (isFuture && !done) cls += ' day-btn-upcoming';
    var val, react;
    if (rec.intake) {
      val = INTAKE[rec.intake].emoji + ' ' + INTAKE[rec.intake].label;
    } else {
      val = isFuture ? 'Upcoming' : 'Not logged';
    }
    if (rec.reaction) {
      react = '<span class="d-react">' + (rec.reaction === 'none' ? '✅ ' : '⚠️ ') + REACTIONS[rec.reaction] + '</span>';
    } else {
      react = '';
    }
    return '<button type="button" class="' + cls + '" data-test-day="' + d + '" data-test-id="' + esc(t.id) + '" aria-label="' + esc(t.ingredient) + ' day ' + d + ' record">' +
      '<span class="d-label">Day ' + d + '</span>' +
      '<span class="d-date">' + fmtMD(dayDate) + (isToday ? ' · Today' : '') + '</span>' +
      '<span class="d-val">' + val + '</span>' + react +
      '</button>';
  }

  function testCardHTML(t, idx, total, today) {
    var st = testStatus(t);
    var c = testConclusion(t);
    return '<article class="test-card" data-test-id="' + esc(t.id) + '">' +
      '<div class="test-top">' +
        '<span class="test-order">Order ' + (idx + 1) + '</span>' +
        '<h3 class="test-title">' + esc(t.ingredient) + '</h3>' +
        '<span class="test-status st-' + st.key + '">' + st.label + '</span>' +
      '</div>' +
      '<p class="test-meta">Started ' + fmtLongDate(addDays(t.startDate, 0)) + ' · 3 days</p>' +
      '<div class="test-days">' + [1, 2, 3].map(function (d) { return dayBtnHTML(t, d, today); }).join('') + '</div>' +
      '<p class="test-conclusion ' + c.cls + '">' + esc(c.text) + '</p>' +
      '<div class="test-foot">' +
        '<button type="button" class="order-btn" data-order="-1" data-test-id="' + esc(t.id) + '" aria-label="' + esc(t.ingredient) + ' move up"' + (idx === 0 ? ' disabled' : '') + '>▲</button>' +
        '<button type="button" class="order-btn" data-order="1" data-test-id="' + esc(t.id) + '" aria-label="' + esc(t.ingredient) + ' move down"' + (idx === total - 1 ? ' disabled' : '') + '>▼</button>' +
        '<button type="button" class="test-del" data-del-test="' + esc(t.id) + '">Delete trial</button>' +
      '</div>' +
      '</article>';
  }

  function renderTests(today) {
    var list = $('#testList'), empty = $('#testEmpty');
    list.innerHTML = state.tests.map(function (t, i) { return testCardHTML(t, i, state.tests.length, today); }).join('');
    $('#testCount').textContent = String(state.tests.length);
    empty.hidden = state.tests.length > 0;
  }

  function buildSummaryHTML(today) {
    var baby = state.settings.babyName.trim();
    var html = '<div class="summary-head"><h3>' + (baby ? esc(baby) + '\'s ' : '') + 'Baby Food Allergy Trial Summary</h3>' +
      '<p>Prepared ' + fmtLongDate(today) + ' · For caregiver records · CubeShelf</p></div>';
    if (!state.tests.length) {
      html += '<p class="summary-empty">No allergy trials recorded yet.</p>';
    } else {
      state.tests.forEach(function (t, idx) {
        var st = testStatus(t);
        var c = testConclusion(t);
        var statusCls = st.key === 'alert' ? 'background:#FFE5E0;border-color:#EFB3A8;color:#A83D31;' :
          (st.key === 'done' ? 'background:#DEF2E6;border-color:#A9D8BF;color:#2C7255;' : 'background:#E8E1F7;border-color:#C2B3E6;color:#56468A;');
        html += '<div class="summary-card" data-summary-test="' + esc(t.id) + '">' +
          '<h4>' + (idx + 1) + '. ' + esc(t.ingredient) + ' <span class="s-status" style="' + statusCls + '">' + esc(st.label) + '</span></h4>' +
          '<div class="summary-days">' +
          [1, 2, 3].map(function (d) {
            var rec = t.days[String(d)] || blankDay();
            return '<div class="summary-day-row"><span class="sd-label">Day ' + d + ' (' + fmtMD(addDays(t.startDate, d - 1)) + ')</span>' +
              '<span>Intake: ' + (rec.intake ? INTAKE[rec.intake].label : 'not logged') + '</span>' +
              '<span>Reaction: ' + (rec.reaction ? REACTIONS[rec.reaction] : 'not logged') + '</span>' +
              '<span>Preference: ' + (rec.pref ? PREFS[rec.pref] : 'not logged') + '</span>' +
              (rec.memo ? '<span>Note: ' + esc(rec.memo) + '</span>' : '') +
              '</div>';
          }).join('') +
          '</div>' +
          '<p class="s-note">' + esc(c.text) + '</p>' +
          '</div>';
      });
    }
    html += '<div class="summary-card" data-summary-allergens="1"><h4>FDA Top 9 allergens</h4><div class="summary-recent">' +
      ALLERGENS.map(function (a) {
        var rec = state.allergens[a.key] || { status: 'not_tried', date: '' };
        var txt = rec.status === 'not_tried' ? 'Not tried' : (ALLERGEN_STATUS[rec.status].label + (rec.date ? ' · ' + fmtMD(rec.date) : ''));
        return '<span>' + a.emoji + ' ' + esc(a.name) + ' · ' + esc(txt) + '</span>';
      }).join('') + '</div></div>';
    var recentFrom = addDays(today, -13);
    var recentNames = [];
    state.logs.filter(function (l) { return l.date >= recentFrom && l.date <= today; })
      .sort(function (a, b) { return String(a.takenAt).localeCompare(String(b.takenAt)); })
      .forEach(function (l) { if (recentNames.indexOf(l.itemName) < 0) recentNames.push(l.itemName); });
    html += '<div class="summary-card"><h4>Foods offered in the last 14 days</h4>' +
      (recentNames.length
        ? '<div class="summary-recent">' + recentNames.map(function (n) { return '<span>' + esc(n) + '</span>'; }).join('') + '</div>'
        : '<p class="s-note">No feeding records in the last 14 days.</p>') +
      '</div>';
    html += '<p class="summary-disclaimer">' + DISCLAIMER + ' If you suspect an allergic reaction, contact your pediatrician right away.</p>';
    return html;
  }

  /* ------------------------------ render: share / tip / guide ------------------------------ */

  function renderShare(today) {
    var nameInput = $('#babyName');
    if (document.activeElement !== nameInput) nameInput.value = state.settings.babyName;
    $('#todayPreview').textContent = buildTodayMenuText(today);
    $('#shoppingPreview').textContent = buildShoppingText(today);
    $('#shopManual').innerHTML = state.shopping.map(function (s) {
      return '<span class="manual-chip">' + esc(s.text) +
        '<button type="button" class="manual-del" data-manual-del="' + esc(s.id) + '" aria-label="' + esc(s.text) + ' remove">✕</button></span>';
    }).join('');
  }

  function renderTip() {
    var c = CFG.affiliate || {};
    var tips = Array.isArray(c.tips) ? c.tips : [];
    var enabled = c.enabled === true && typeof c.url === 'string' && c.url.length > 0;
    var el = $('#tipCard');
    el.innerHTML = '<div class="tip-head"><span class="tip-badge">' + esc(c.badge || 'Prep check') + '</span></div>' +
      '<h2 id="tipTitle">' + esc(c.title || 'Prep check') + '</h2>' +
      (c.lead ? '<p class="tip-lead">' + esc(c.lead) + '</p>' : '') +
      '<ul class="tip-list">' + tips.map(function (t) { return '<li>' + esc(t) + '</li>'; }).join('') + '</ul>' +
      (enabled
        ? '<a class="tip-cta" href="' + esc(c.url) + '" target="_blank" rel="sponsored noopener">' + esc(c.ctaLabel || 'Take a look') + ' →</a>' +
          '<p class="ad-disclosure">' + esc(c.disclosure || '') + '</p>'
        : '');
  }

  function renderGuide() {
    var g = CFG.guide || {};
    var el = $('#guideSlot');
    if (g.enabled === true && g.url) {
      el.hidden = false;
      el.innerHTML = '<span class="g-badge">' + esc(g.badge || 'Printable') + '</span>' +
        '<h3>' + esc(g.title || '') + '</h3><p>' + esc(g.description || '') + '</p>' +
        '<a class="guide-cta" href="' + esc(g.url) + '" target="_blank" rel="' + esc(g.rel || 'noopener') + '">' + esc(g.ctaLabel || 'Take a look') + '</a>';
    } else if (g.showPlaceholder) {
      el.hidden = false;
      el.innerHTML = '<span class="g-badge">' + esc(g.badge || 'Printable') + '</span>' +
        '<h3>' + esc(g.title || '') + '</h3><p>' + esc(g.placeholderNote || 'Coming soon') + '</p>';
    } else {
      el.hidden = true; el.innerHTML = '';
    }
  }

  function renderDatalist() {
    var names = [];
    state.items.forEach(function (i) { if (names.indexOf(i.name) < 0) names.push(i.name); });
    state.tests.forEach(function (t) { if (names.indexOf(t.ingredient) < 0) names.push(t.ingredient); });
    $('#itemNames').innerHTML = names.map(function (n) { return '<option value="' + esc(n) + '"></option>'; }).join('');
  }

  function renderAll() {
    var today = todayISO();
    renderStats(today);
    renderShelf();
    renderPending();
    renderFreezer(today);
    renderConsumed(today);
    renderLog(today);
    renderAllergens();
    renderTests(today);
    renderShare(today);
    renderTip();
    renderGuide();
    renderDatalist();
  }

  /* ------------------------------ sheets / tabs ------------------------------ */

  function openSheet(id) {
    var el = $('#' + id);
    if (!el) return;
    el.hidden = false;
    document.body.classList.add('sheet-open');
  }
  function closeSheet(id) {
    var el = $('#' + id);
    if (el) el.hidden = true;
    var anyOpen = $$('.sheet-overlay').some(function (o) { return !o.hidden; });
    if (!anyOpen) document.body.classList.remove('sheet-open');
  }
  function closeAllSheets() {
    $$('.sheet-overlay').forEach(function (o) { o.hidden = true; });
    document.body.classList.remove('sheet-open');
  }

  function switchTab(name) {
    if (!name) return;
    currentTab = name;
    $$('.tab-btn').forEach(function (b) {
      var on = b.dataset.tab === name;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-selected', String(on));
    });
    $$('.panel').forEach(function (p) { p.hidden = p.dataset.panel !== name; });
    window.scrollTo(0, 0);
  }

  function renderTexPicks() {
    $$('#texPicks .tex-pick').forEach(function (b) {
      var on = b.dataset.texPick === addTexture;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', String(on));
    });
  }
  function setAddTexture(key) {
    if (key && !TEXTURES[key]) return;
    addTexture = (addTexture === key) ? '' : (key || '');
    renderTexPicks();
  }
  function updateSizeHint() {
    var unit = unitOf();
    var label = $('#addSizeLabel'), unitEl = $('#addSizeUnit'), eq = $('#addSizeEq'), input = $('#addSize');
    if (!input) return;
    var isDirect = addKind === 'direct';
    if (label) label.textContent = (isDirect ? 'Portion size' : 'Size per cube') + ' (' + unit + ')';
    if (unitEl) unitEl.textContent = unit;
    var step = unit === 'oz' ? 0.5 : (unit === 'tbsp' ? 1 : 5);
    input.setAttribute('step', String(step));
    var val = parseFloat(input.value);
    if (!(val > 0)) val = Math.round(gramsTo(DEFAULT_CUBE_GRAMS, unit) * 10) / 10;
    if (eq) {
      var g = gramsFromUnit(val, unit);
      eq.textContent = '≈ ' + (Math.abs(g - Math.round(g)) < 0.05 ? Math.round(g) : (Math.round(g * 10) / 10)) + ' g';
    }
  }

  function openAddSheet() {
    $('#addForm').reset();
    $('#addError').hidden = true;
    addCat = 'grain';
    $$('#catPicks .cat-pick').forEach(function (b) {
      var on = b.dataset.cat === 'grain';
      b.classList.toggle('is-active', on); b.setAttribute('aria-pressed', String(on));
    });
    $('#addDate').value = todayISO();
    addTexture = '';
    setAddTexture('puree');
    var unit = unitOf();
    $('#addSize').value = String(Math.round(gramsTo(DEFAULT_CUBE_GRAMS, unit) * 10) / 10);
    setAddKind('cube');
    openSheet('addSheet');
    setTimeout(function () { try { $('#addName').focus(); } catch (e) {} }, 60);
  }

  function setAddKind(kind) {
    addKind = kind === 'direct' ? 'direct' : 'cube';
    $$('#addSheet .seg-btn').forEach(function (b) {
      var on = b.dataset.kind === addKind;
      b.classList.toggle('is-active', on); b.setAttribute('aria-pressed', String(on));
    });
    var isDirect = addKind === 'direct';
    $('#addCountLabel').textContent = isDirect ? 'How many do you have?' : 'How many did you make?';
    $('#addDateLabel').textContent = isDirect ? 'Received on' : 'Frozen on';
    $('#directShelfField').hidden = !isDirect;
    $('#addSubmit').textContent = isDirect ? '🍌 Add fresh food' : '🧊 Add to freezer';
    var countInput = $('#addCount');
    if (isDirect && (countInput.value === '6' || !countInput.value)) countInput.value = '1';
    if (!isDirect && countInput.value === '1' && !countInput.dataset.touched) countInput.value = '6';
    updateSizeHint();
  }

  function setAddCat(cat) {
    if (!CATS[cat]) return;
    addCat = cat;
    $$('#catPicks .cat-pick').forEach(function (b) {
      var on = b.dataset.cat === cat;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', String(on));
    });
  }

  function openItemSheet(id) {
    var it = state.items.filter(function (i) { return i.id === id; })[0];
    if (!it) return;
    detailItemId = id;
    var info = expiryInfo(it);
    var cat = CATS[it.category];
    var tex = it.texture && TEXTURES[it.texture] ? TEXTURES[it.texture] : null;
    $('#itemSheetTitle').textContent = it.name;
    $('#itemSheetBody').innerHTML = '<div class="summary-card">' +
      '<h4>' + cat.emoji + ' ' + cat.label + (it.kind === 'direct' ? ' · Fresh food' : ' · Cube') + '</h4>' +
      '<div class="summary-day-row"><span class="sd-label">' + (it.kind === 'cube' ? 'Frozen on' : 'Received on') + '</span><span>' + fmtLongDate(it.frozenDate) + '</span></div>' +
      '<div class="summary-day-row"><span class="sd-label">Use by</span><span>' + fmtLongDate(info.expire) + ' · ' + info.badge + ' (' + info.levelLabel + ')</span></div>' +
      '<div class="summary-day-row"><span class="sd-label">Per ' + (it.kind === 'cube' ? 'cube' : 'portion') + '</span><span>' + esc(amountWithAlt(it.grams)) + '</span></div>' +
      '<div class="summary-day-row"><span class="sd-label">Amount left</span><span>' + esc(fmtAmount(it.grams * it.remaining)) + ' · ' + it.remaining + ' × ' + esc(fmtAmount(it.grams)) + '</span></div>' +
      '<div class="summary-day-row"><span class="sd-label">Texture</span><span>' + (tex ? tex.emoji + ' ' + esc(tex.label) : '—') + '</span></div>' +
      '<div class="summary-day-row"><span class="sd-label">Left</span><span>' + it.remaining + ' / ' + it.total + '</span></div>' +
      (it.memo ? '<p class="s-note">Note: ' + esc(it.memo) + '</p>' : '') +
      '</div>';
    $('#itemDeleteBtn').dataset.id = id;
    openSheet('itemSheet');
  }

  function renderDayOpts() {
    $$('#dayIntake [data-day-intake]').forEach(function (b) {
      var on = b.dataset.dayIntake === dayPick.intake;
      b.classList.toggle('is-active', on); b.setAttribute('aria-pressed', String(on));
    });
    $$('#dayReaction [data-day-reaction]').forEach(function (b) {
      var on = b.dataset.dayReaction === dayPick.reaction;
      b.classList.toggle('is-active', on); b.setAttribute('aria-pressed', String(on));
    });
    $$('#dayPref [data-day-pref]').forEach(function (b) {
      var on = b.dataset.dayPref === dayPick.pref;
      b.classList.toggle('is-active', on); b.setAttribute('aria-pressed', String(on));
    });
  }

  function openDaySheet(testId, day) {
    var t = state.tests.filter(function (x) { return x.id === testId; })[0];
    if (!t) return;
    dayEdit = { testId: testId, day: day };
    var rec = t.days[String(day)] || blankDay();
    dayPick = { intake: rec.intake || '', reaction: rec.reaction || '', pref: rec.pref || '' };
    $('#daySheetTitle').textContent = 'Day ' + day + ' record';
    $('#daySheetSub').textContent = t.ingredient + ' · ' + fmtLongDate(addDays(t.startDate, day - 1));
    $('#dayMemo').value = rec.memo || '';
    renderDayOpts();
    openSheet('daySheet');
  }

  function openSummary() {
    $('#summaryContent').innerHTML = buildSummaryHTML(todayISO());
    openSheet('summarySheet');
  }

  /* ------------------------------ events ------------------------------ */

  function handleAction(action, el) {
    switch (action) {
      case 'open-add': openAddSheet(); break;
      case 'print-labels': openPrintLabels(); break;
      case 'take': takeOne(el.dataset.id); break;
      case 'detail': openItemSheet(el.dataset.id); break;
      case 'item-delete': if (el.dataset.id) deleteItem(el.dataset.id); break;
      case 'open-summary': openSummary(); break;
      case 'download-allergy-csv': downloadAllergyCSV(); break;
      case 'print-summary': window.print(); break;
      case 'copy-today': copyText(buildTodayMenuText(), "Today's menu copied. Paste it into a message."); break;
      case 'copy-shopping': copyText(buildShoppingText(), 'Shopping list copied. Paste it into a message.'); break;
      case 'backup': doBackup(); break;
      case 'reseed': reseed(); break;
      case 'clear-all': clearAll(); break;
      default: break;
    }
  }

  document.addEventListener('click', function (e) {
    var el = e.target.closest ? e.target.closest('button, [data-close], [data-action], .sheet-overlay') : null;
    if (!el) return;

    if (el.classList.contains('sheet-overlay')) {
      if (e.target === el) closeSheet(el.id);
      return;
    }
    if (el.dataset.tab) { switchTab(el.dataset.tab); return; }
    if (el.dataset.close) { closeSheet(el.dataset.close); return; }
    if (el.dataset.shelf) {
      var nextShelf = migrateShelf(el.dataset.shelf);
      if (state.settings.shelfLife !== nextShelf) {
        state.settings.shelfLife = nextShelf;
        saveState(); renderAll();
        var sm = shelfMode();
        toast('Freezer storage limit: ' + (sm.label || sm.main));
      }
      return;
    }
    if (el.dataset.unit) {
      if (state.settings.unit !== el.dataset.unit && UNIT_GRAMS[el.dataset.unit]) {
        state.settings.unit = el.dataset.unit;
        saveState(); renderAll();
        toast('Cube size unit: ' + el.dataset.unit + ' (1 ' + el.dataset.unit + ' = ' + UNIT_GRAMS[el.dataset.unit] + ' g)');
      }
      return;
    }
    if (el.dataset.kind) { setAddKind(el.dataset.kind); return; }
    if (el.dataset.q) {
      $('#addName').value = el.dataset.q;
      var map = { 'Sweet potato': 'grain', 'Beef': 'protein', 'Chicken': 'protein', 'Broccoli': 'veggie', 'Carrot': 'veggie', 'Zucchini': 'veggie', 'Apple': 'fruit', 'Banana': 'fruit', 'Puffs': 'snack' };
      if (map[el.dataset.q]) setAddCat(map[el.dataset.q]);
      return;
    }
    if (el.classList.contains('cat-pick')) { setAddCat(el.dataset.cat); return; }
    if (el.dataset.texPick) { setAddTexture(el.dataset.texPick); return; }
    if (el.dataset.texFilter) { texFilter = el.dataset.texFilter; renderFreezer(todayISO()); return; }
    if (el.classList.contains('mini-chip') && el.dataset.cat) {
      catFilter = el.dataset.cat; renderFreezer(todayISO()); return;
    }
    if (el.dataset.range) { logRange = el.dataset.range; renderLog(todayISO()); return; }
    if (el.dataset.action) { handleAction(el.dataset.action, el); return; }
    if (el.dataset.intake && el.dataset.id) { setPendingIntake(el.dataset.id, el.dataset.intake); return; }
    if (el.dataset.dayIntake) { dayPick.intake = dayPick.intake === el.dataset.dayIntake ? '' : el.dataset.dayIntake; renderDayOpts(); return; }
    if (el.dataset.dayReaction) { dayPick.reaction = dayPick.reaction === el.dataset.dayReaction ? '' : el.dataset.dayReaction; renderDayOpts(); return; }
    if (el.dataset.dayPref) { dayPick.pref = dayPick.pref === el.dataset.dayPref ? '' : el.dataset.dayPref; renderDayOpts(); return; }
    if (el.dataset.testDay) { openDaySheet(el.dataset.testId, Number(el.dataset.testDay)); return; }
    if (el.dataset.order) { moveTest(el.dataset.testId, Number(el.dataset.order)); return; }
    if (el.dataset.delTest) { deleteTest(el.dataset.delTest); return; }
    if (el.dataset.algStatus) { setAllergenStatus(el.dataset.algKey, el.dataset.algStatus); return; }
    if (el.dataset.manualDel) { removeShopping(el.dataset.manualDel); return; }
    if (el.dataset.restore) { restoreItem(el.dataset.restore); return; }
  });

  document.addEventListener('change', function (e) {
    var el = e.target;
    if (!el || !el.dataset) return;
    if (el.dataset.logEdit) {
      updateLogIntake(el.dataset.logEdit, el.value);
    } else if (el.dataset.algDate) {
      setAllergenDate(el.dataset.algDate, el.value);
    }
  });

  $('#addForm').addEventListener('submit', addItemFromForm);
  $('#testForm').addEventListener('submit', startTest);
  $('#shopForm').addEventListener('submit', addShopping);
  $('#daySaveBtn').addEventListener('click', saveDay);
  $('#addSize').addEventListener('input', updateSizeHint);
  $('#countMinus').addEventListener('click', function () {
    var inp = $('#addCount'); inp.dataset.touched = '1';
    inp.value = String(Math.max(1, (parseInt(inp.value, 10) || 1) - 1));
  });
  $('#countPlus').addEventListener('click', function () {
    var inp = $('#addCount'); inp.dataset.touched = '1';
    inp.value = String(Math.min(99, (parseInt(inp.value, 10) || 0) + 1));
  });
  $('#babyName').addEventListener('input', function (e) {
    state.settings.babyName = e.target.value.slice(0, 12);
    saveState();
    $('#todayPreview').textContent = buildTodayMenuText(todayISO());
  });
  $('#restoreInput').addEventListener('change', function (e) {
    var file = e.target.files && e.target.files[0];
    handleRestoreFile(file);
    e.target.value = '';
  });
  $('#toastUndo').addEventListener('click', function () {
    var fn = toastUndoFn; toastUndoFn = null;
    hideToast();
    if (fn) { try { fn(); } catch (err) { /* ignore */ } toast('Undone'); }
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      var open = $$('.sheet-overlay').filter(function (o) { return !o.hidden; });
      if (open.length) closeSheet(open[open.length - 1].id);
    }
  });

  /* ------------------------------ init ------------------------------ */

  $('#addDate').value = todayISO();
  $('#testStart').value = todayISO();
  $('#babyName').value = state.settings.babyName;
  saveState(); /* persist seed on first visit (and migrated settings) */
  renderAll();
  switchTab('freezer');
})();
