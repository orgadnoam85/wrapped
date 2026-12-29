/* The story. One idea carries it: every message the person sent is one dot, and the same dots rearrange on every slide. */
const R = JSON.parse(document.getElementById('data').textContent);
const HASH = new URLSearchParams(location.hash.slice(1));
const STILL = HASH.has('still') || matchMedia('(prefers-reduced-motion: reduce)').matches;
document.documentElement.classList.toggle('still', STILL);
let ready = false; // scripts/look.mjs waits for this
const TAU = Math.PI * 2, GOLD = Math.PI * (3 - Math.sqrt(5)), DAY = 864e5;
const $ = (id) => document.getElementById(id);
const clamp = (a, x, b) => Math.min(b, Math.max(a, x)), lerp = (a, b, t) => a + (b - a) * t;
const inOut = (t) => (t < .5 ? 4 * t * t * t : 1 - (2 - 2 * t) ** 3 / 2), out3 = (t) => 1 - (1 - t) ** 3;
const hash = (i) => { let x = Math.imul(i ^ 0x9e3779b9, 0x85ebca6b); x ^= x >>> 13; x = Math.imul(x, 0xc2b2ae35); return ((x ^ (x >>> 16)) >>> 0) / 4294967296; };

/* ── words and numbers ── */
const MONTHS = ['ינואר', 'פברואר', 'מרץ', 'אפריל', 'מאי', 'יוני', 'יולי', 'אוגוסט', 'ספטמבר', 'אוקטובר', 'נובמבר', 'דצמבר'];
const num = (n) => Math.round(n).toLocaleString('en-US');
const usd = (n) => '$' + num(n);
const clock = (ms) => { const d = new Date(ms); return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };
const hour = (h) => `${String(h % 24).padStart(2, '0')}:00`;
const asDate = (v) => (typeof v === 'string' ? new Date(v.slice(0, 10) + 'T12:00') : new Date(v));
const date = (v) => `${asDate(v).getDate()} ב${MONTHS[asDate(v).getMonth()]}`;
const JAN1 = new Date(R.year, 0, 1, 12), dayIndex = (iso) => Math.round((asDate(iso) - JAN1) / DAY);
const least = R.atLeast ? 'לפחות ' : '';
const toolName = (id) => R.tools.find((t) => t.id === id)?.name ?? id;
// Hebrew has its own words for one and for two of a thing.
const DAYS = ['יום אחד', 'יומיים', 'ימים'], HOURS = ['שעה אחת', 'שעתיים', 'שעות'], MESSAGES = ['הודעה אחת', 'שתי הודעות', 'הודעות'], CHATS = ['שיחה אחת', 'שתי שיחות', 'שיחות'], TOOLS = ['כלי אחד', 'שני כלים', 'כלים'], AGENTS = ['סוכן אחד', 'שני סוכנים', 'סוכנים'], MODELS = ['מודל אחד', 'שני מודלים', 'מודלים'];
const some = (n, w) => (n < 1 || n > 2 ? `${num(n)} ${w[2]}` : w[n - 1]);
const within = (n, w) => (n < 1 || n > 2 ? `ב-${some(n, w)}` : `ב${some(n, w)}`);

const el = (tag, cls, ...kids) => { const e = document.createElement(tag); if (cls) e.className = cls; e.append(...kids.filter((k) => k != null)); return e; };
/** A name in English stays one piece, so it never comes out as 'Code Claude' inside Hebrew. */
const en = (s) => { const b = el('bdi', '', String(s)); b.dir = 'auto'; return b; };
/** Words that must not part at the end of a line, such as a date. */
const keep = (s) => el('span', '', s);
const key = (...kids) => { const s = el('span', 'key', ...kids); s.key = true; return s; };
/** A number that counts up. Its final width is held from the start, so nothing around it moves. */
function count(to, { fmt = num, at = 300, ms = 1300, ease = out3 } = {}) {
  const live = el('span', 'live', fmt(STILL ? to : 0)), n = el('span', 'n', el('span', 'last', fmt(to)), live);
  n.dir = 'ltr'; if (!STILL) counters.push({ live, to, fmt, at, ms, ease });
  return n;
}
/** '5,943 הודעות' in the key colour, counting up. One and two are words, so they just stand there. */
const tally = (n, w, how) => (n < 3 ? key(some(n, w)) : key(count(n, how), ` ${w[2]}`));
let counters = [];
/** Splits a headline into words that rise one after another. Only a space separates words, so 'ל-' stays with the name after it. */
function rise(tag, parts, from = 90) {
  const h = el(tag); let word = null, d = from;
  const put = (node, cls) => { if (!word) { word = el('span'); word.style.setProperty('--d', `${d}ms`); d += 38; h.append(el('span', 'w', word)); } word.append(cls ? el('span', cls, node) : node); };
  const walk = (part, cls) => {
    if (typeof part === 'string') part.split(/(\s+)/).forEach((s) => { if (!s) return; if (/^\s/.test(s)) { word = null; h.append(' '); } else put(s, cls); });
    else if (part?.key) [...part.childNodes].forEach((k) => walk(k.nodeType === 3 ? k.data : k, 'key'));
    else if (part) put(part, cls);
  };
  parts.forEach((p) => walk(p)); return h;
}

/* ── colour ── */
const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
const mix = (a, b, t) => { const [x, y] = [rgb(a), rgb(b)]; return '#' + x.map((v, i) => Math.round(lerp(v, y[i], t)).toString(16).padStart(2, '0')).join(''); };
const isDark = (hex) => { const [r, g, b] = rgb(hex); return r * .3 + g * .59 + b * .11 < 128; };
const INK = '#14130F', PAPER = '#F4EFE4';
const ON_DARK = { claude: '#F58A55', cursor: '#F4EFE4', codex: '#8CF0C8', grok: '#F6A9C4', gemini: '#A9D4FF', other: '#F7B21B' };
const ON_LIGHT = { claude: '#C93A12', cursor: '#14130F', codex: '#0B6B4B', grok: '#8A2C86', gemini: '#2440E0', other: '#8A5A00' };
const toolColor = (bg) => (id) => (isDark(bg) ? ON_DARK : ON_LIGHT)[{ antigravity: 'gemini', 'claude.ai': 'claude', chatgpt: 'codex', 'gemini.google.com': 'gemini', 'grok.com': 'grok' }[id] ?? id] ?? (isDark(bg) ? ON_DARK : ON_LIGHT).other;

/* ── the dots ── */
const COUNT = R.dots.length, D_DAY = 0, D_MIN = 1, D_TOOL = 2, D_LONG = 3, D_PROJECT = 4, D_SAID = 5;
const view = { w: 0, h: 0, dpr: 1, tall: false, m: 0 };
const CROWD = R.agents.sessions, ALL = COUNT + CROWD; // after the messages come the agents, seen on one slide only
const Dots = (() => {
  // One row for each dot: from x y radius alpha, to x y radius alpha, from r g b, to r g b, wait in ms, sway in px.
  const W = 16, d = new Float32Array(ALL * W), canvas = $('dots'), colours = new Map();
  const colour = (hex) => { let c = colours.get(hex); if (!c) colours.set(hex, c = rgb(hex).map((v) => v / 255)); return c; };
  let t0 = 0, ms = 1, end = 0, moving = false, painter;
  /** Where dot i is now, written into p as x y radius alpha r g b. The shader below does the same sum. */
  function where(i, now, p) {
    const k = i * W, t = clamp(0, (now - t0 - d[k + 14]) / ms, 1), e = inOut(t), bow = Math.sin(t * Math.PI) * d[k + 15];
    for (let j = 0; j < 4; j++) p[j] = lerp(d[k + j], d[k + 4 + j], e); for (let j = 0; j < 3; j++) p[4 + j] = lerp(d[k + 8 + j], d[k + 11 + j], e);
    p[0] += bow; p[1] -= Math.abs(bow) * .6; return p;
  }
  function withGL() {
    const probe = !HASH.has('flat') && document.createElement('canvas').getContext('webgl'); if (!probe || probe.getParameter(probe.ALIASED_POINT_SIZE_RANGE)[1] < 140) return null; // asked on another canvas, because this one could not go back to 2D
    probe.getExtension('WEBGL_lose_context')?.loseContext(); const gl = canvas.getContext('webgl', { antialias: false }); if (!gl) return null;
    let buffer, u, t;
    const setup = () => {
      const program = gl.createProgram(), add = (type, code) => { const s = gl.createShader(type); gl.shaderSource(s, code); gl.compileShader(s); gl.attachShader(program, s); };
      add(gl.VERTEX_SHADER, `attribute vec4 a, b; attribute vec3 ca, cb; attribute vec2 w; uniform vec3 u; uniform vec2 t; varying vec4 c; varying float r;
        void main() { float p = clamp((t.x - w.x) / t.y, 0., 1.), e = p < .5 ? 4. * p * p * p : 1. - pow(2. - 2. * p, 3.) / 2., bow = sin(p * 3.14159265) * w.y; vec4 m = mix(a, b, e);
          r = m.z * u.z; c = vec4(mix(ca, cb, e) * m.w, m.w); gl_PointSize = r * 2. + 2.; gl_Position = m.w < .01 ? vec4(2., 2., 0., 1.) : vec4((m.x + bow) / u.x * 2. - 1., 1. - (m.y - abs(bow) * .6) / u.y * 2., 0., 1.); }`);
      add(gl.FRAGMENT_SHADER, 'precision highp float; varying vec4 c; varying float r; void main() { gl_FragColor = c * clamp(r + .5 - length(gl_PointCoord - .5) * (r * 2. + 2.), 0., 1.); }');
      gl.linkProgram(program); if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return false; gl.useProgram(program); u = gl.getUniformLocation(program, 'u'); t = gl.getUniformLocation(program, 't');
      gl.bindBuffer(gl.ARRAY_BUFFER, buffer = gl.createBuffer()); let at = 0;
      for (const [name, n] of [['a', 4], ['b', 4], ['ca', 3], ['cb', 3], ['w', 2]]) { const l = gl.getAttribLocation(program, name); gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, n, gl.FLOAT, false, W * 4, at); at += n * 4; }
      gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); return true;
    };
    if (!setup()) return null;
    canvas.addEventListener('webglcontextlost', (e) => e.preventDefault()); canvas.addEventListener('webglcontextrestored', () => { setup(); painter.load(); moving = true; });
    return { load: () => gl.bufferData(gl.ARRAY_BUFFER, d, gl.STATIC_DRAW), draw(now) { gl.viewport(0, 0, canvas.width, canvas.height); gl.uniform3f(u, view.w, view.h, view.dpr); gl.uniform2f(t, clamp(-1e6, now - t0, 1e6), ms); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); gl.drawArrays(gl.POINTS, 0, ALL); } };
  }
  function with2D() { // the same picture without a graphics card
    const g = canvas.getContext('2d'), p = [];
    return { load() {}, draw(now) { g.setTransform(view.dpr, 0, 0, view.dpr, 0, 0); g.clearRect(0, 0, view.w, view.h); for (let i = 0; i < ALL; i++) { where(i, now, p); if (p[3] < .02 || p[2] < .15) continue; g.globalAlpha = p[3]; g.fillStyle = `rgb(${p[4] * 255 | 0} ${p[5] * 255 | 0} ${p[6] * 255 | 0})`; g.beginPath(); g.arc(p[0], p[1], p[2], 0, TAU); g.fill(); } } };
  }
  return {
    resize() { canvas.width = view.w * view.dpr; canvas.height = view.h * view.dpr; painter ??= withGL() ?? with2D(); moving = true; },
    /** place(i, set) calls set(x, y, r, colour, alpha) for each message, crowd(i, set) for each agent. order(i), 0 to 1, says who leaves first. */
    go(place, { crowd = null, time = 1050, spread = 520, order = (i) => hash(i), now = performance.now(), jump = false } = {}) {
      const p = []; for (let i = 0; i < ALL; i++) { where(i, now, p); const k = i * W; for (let j = 0; j < 4; j++) d[k + j] = p[j]; for (let j = 0; j < 3; j++) d[k + 8 + j] = p[4 + j]; }
      end = 0;
      for (let i = 0; i < ALL; i++) {
        const k = i * W, mine = i < COUNT, put = (x, y, r, c, a = 1) => { d[k + 4] = x; d[k + 5] = y; d[k + 6] = r; d[k + 7] = a; const q = colour(c); d[k + 11] = q[0]; d[k + 12] = q[1]; d[k + 13] = q[2]; };
        d[k + 14] = mine ? order(i) * spread : 0; d[k + 15] = mine ? (hash(i + 7) - .5) * 90 : 0;
        if (mine) place(i, put); else if (crowd) crowd(i - COUNT, put, (x, y, wait) => { d[k] = x; d[k + 1] = y; d[k + 2] = d[k + 6]; d[k + 3] = 0; for (let j = 0; j < 3; j++) d[k + 8 + j] = d[k + 11 + j]; d[k + 14] = wait; }); else { for (let j = 4; j < 7; j++) d[k + j] = d[k + j - 4]; d[k + 7] = 0; }
        end = Math.max(end, d[k + 14]);
      }
      t0 = jump ? -1e9 : now; ms = time; moving = true; painter.load();
    },
    frame(now) { if (!moving) return; painter.draw(now); moving = now - t0 < end + ms + 50; },
  };
})();

/** Points on an even honeycomb inside whatever `paint` fills, one for each of n dots, and the gap between them. */
function inside(paint, b, n) {
  const w = Math.max(1, Math.round(b.w)), h = Math.max(1, Math.round(b.h)), c = document.createElement('canvas'); c.width = w; c.height = h;
  const x = c.getContext('2d', { willReadFrequently: true }); x.fillStyle = x.strokeStyle = '#000'; paint(x, w, h);
  const px = x.getImageData(0, 0, w, h).data, grid = (gap) => {
    const out = [], row = gap * .866;
    for (let j = 0, y = row / 2; y < h; y += row, j++) { let side = 0; for (let i = (j % 2 ? gap : gap / 2); i < w + gap; i += gap) { if (i < w && px[(Math.floor(y) * w + Math.floor(i)) * 4 + 3] > 120) { out.push([b.x + i, b.y + y]); side++; } else { if (side === 1 && n > 1000) out.pop(); side = 0; } } } // a dot alone in its row looks like dirt on a big shape
    return out;
  };
  let lo = 1.2, hi = Math.max(w, h) / 2;
  for (let k = 0; k < 15; k++) { const mid = (lo + hi) / 2; if (grid(mid).length >= n) lo = mid; else hi = mid; }
  const all = grid(hi); return { gap: hi, at: Array.from({ length: all.length ? n : 0 }, (_, i) => all[i < all.length ? i : Math.floor(hash(i) * all.length)]) }; // the few left over hide behind others, so no holes show
}
const sun = (i, c) => { const r = c * Math.sqrt(i + .5), a = i * GOLD; return [Math.cos(a) * r, Math.sin(a) * r]; };

/* ── helpers for one slide ── */
const labels = [];
function label(slide, x, y, cls, main, sub, delay = 700) {
  const l = el('div', `label ${cls}`, el('span', 'fade', main == null ? null : el('b', '', main), sub ?? null));
  l.firstChild.style.setProperty('--d', `${delay}ms`); l.style.left = `${x}px`; l.style.top = `${y}px`; slide.append(l); return l;
}
const font = (size, weight = 500) => `${weight} ${size}px "Plex Hebrew","IBM Plex Sans Hebrew",sans-serif`;
const small = () => clamp(13, Math.min(view.w * .0115, view.h * .02) * (view.tall ? 1.7 : 1), 20);
/** Dots a slide does not talk about wait here, out of sight. */
const away = (set, i, b, look) => set(b.x + hash(i) * b.w, b.y + b.h + 30 + hash(i + 3) * 40, .5, look.key, 0);

/* Discs of dots, one for each group, biggest first from the right. Returns where each one is. */
function discs(groups, b) {
  const total = groups.reduce((s, g) => s + Math.sqrt(g.n), 0), pad = 26, foot = small() * 4.4, tall = view.tall;
  let c = Math.min((b.w - pad * (groups.length - 1)) / (2 * total), (b.h - foot) / (2 * Math.sqrt(groups[0].n)));
  if (tall) { // on a phone the first disc has a row of its own
    const rest = groups.slice(1);
    c = Math.min(b.w / (2 * Math.sqrt(groups[0].n)), (b.h - foot * 2 - 12) / (2 * (Math.sqrt(groups[0].n) + Math.sqrt(rest[0]?.n ?? 0))), rest.length ? (b.w / rest.length - 12) / (2 * Math.sqrt(rest[0].n)) : 1e9);
    const r0 = c * Math.sqrt(groups[0].n), y1 = b.y + r0 * 2 + foot + 12, r1 = c * Math.sqrt(rest[0]?.n ?? 0); let x = b.x + b.w;
    const slot = b.w / Math.max(1, rest.length);
    return groups.map((g, i) => { const r = c * Math.sqrt(g.n); if (!i) return { ...g, c, r, x: b.x + b.w / 2, y: b.y + r0, foot: b.y + r0 * 2 + 8 }; x -= slot; return { ...g, c, r, x: x + slot / 2, y: y1 + r1, foot: y1 + r1 * 2 + 8 }; });
  }
  const min = small() * 6.4, widths = groups.map((g) => Math.max(min, 2 * c * Math.sqrt(g.n))), used = widths.reduce((s, w) => s + w, 0);
  if (used + pad * (groups.length - 1) > b.w) c *= Math.max(.4, (b.w - pad * (groups.length - 1) - min * (groups.length - 1)) / (2 * c * Math.sqrt(groups[0].n)));
  const real = groups.map((g) => Math.max(min, 2 * c * Math.sqrt(g.n))), gap = Math.min(90, (b.w - real.reduce((s, w) => s + w, 0)) / Math.max(1, groups.length - 1));
  let x = b.x + b.w; const R0 = c * Math.sqrt(groups[0].n), cy = b.y + (b.h - foot) / 2;
  return groups.map((g, i) => { const r = c * Math.sqrt(g.n), w = real[i], at = { ...g, c, r, x: x - w / 2, y: cy + R0 - r, foot: cy + R0 + 12 }; x -= w + gap; return at; });
}

/* ── the slides ── */
const byTool = R.tools.map((t, i) => ({ ...t, i, n: t.prompts })).filter((t) => t.n);
const topModels = R.mainModel.ranking.slice(0, 5);
// Which tool led each month, among those the person really wrote in.
const leads = R.lead.map((m) => ({ month: m.month, tool: m.tool && Object.keys(m.days).find((id) => byTool.some((t) => t.id === id)) })), leaders = leads.filter((m) => m.tool), first = leaders[0]?.tool, now = leaders.at(-1)?.tool;
const since = MONTHS[+(leaders[leaders.findLastIndex((m) => m.tool !== now) + 1]?.month ?? R.since).slice(5, 7) - 1]; // the first month of the lead that still holds
const allYear = leads.every((m) => m.tool === now) && asDate(R.since).getMonth() < 2 && Math.min(asDate(R.made), new Date(R.year, 11, 31)) - asDate(R.until) < 45 * DAY && byTool[0]?.id === now;
const sameDay = !!R.peak && !!R.workday && R.peak.day === R.workday.day;
const byDaylight = !!R.away && ((h) => h >= 7 && h < 18)(new Date((R.away.a + R.away.b) / 2).getHours());
const usual = (v) => [v < 3 ? `${some(v, DAYS)} עם AI.` : `${some(v, DAYS)} עם AI מתוך ${num(R.spanDays)}.`];
const TITLES = {
  tower: ['מגדל פיקוח', (v) => [`${some(v, AGENTS)} באוויר באותו רגע.`]], manager: ['הנהלה בכירה', (v) => [`${some(v, AGENTS)} עבדו בשבילך השנה.`]],
  remote: ['ניהול מרחוק', (v) => [`${some(v, HOURS)} עבודה של סוכנים ביום אחד.`]], night: ['משמרת לילה', (v) => [`${v}% מההודעות שלך נשלחו בין חצות ל-5 בבוקר.`]],
  early: ['משמרת בוקר', (v) => [`${v}% מההודעות שלך נשלחו בין 5 ל-9 בבוקר.`]], weekend: ['משמרת סוף שבוע', (v) => [`${v}% מההודעות שלך נשלחו בשישי ובשבת.`]],
  marathon: ['מרתון', (v) => [`${some(v, DAYS)} ברצף.`]], regular: ['כמעט כל יום', usual], half: ['יום כן, יום לא', usual], sometimes: ['מדי פעם', usual],
};
const [titleName, titleWhy] = TITLES[R.title.id];

/* A sign for each title, drawn into a square of width w. */
const SIGNS = {
  night: (x, w) => { x.beginPath(); x.arc(w / 2, w / 2, w * .44, 0, TAU); x.fill(); x.globalCompositeOperation = 'destination-out'; x.beginPath(); x.arc(w * .34, w * .4, w * .37, 0, TAU); x.fill(); },
  early: (x, w) => { x.beginPath(); x.arc(w / 2, w * .68, w * .26, Math.PI, 0); x.fill(); x.fillRect(w * .06, w * .72, w * .88, w * .05); for (let i = 0; i < 7; i++) { x.save(); x.translate(w / 2, w * .68); x.rotate(-Math.PI / 2 + (i - 3) * .46); x.fillRect(w * .33, -w * .022, w * .15, w * .044); x.restore(); } },
  weekend: (x, w) => { for (let i = 0; i < 7; i++) { x.beginPath(); x.arc(w * (i < 5 ? .94 - i * .1 : i === 5 ? .4 : .14), w / 2, w * (i < 5 ? .034 : .12), 0, TAU); x.fill(); } }, // a week from the right, and its last two days
  marathon: (x, w) => { x.lineWidth = w * .045; for (const s of [.45, .36, .27]) { x.beginPath(); x.roundRect(w * (.5 - s), w * (.5 - s * .62), w * s * 2, w * s * 1.24, w * s * .62); x.stroke(); } },
  manager: (x, w) => { x.lineWidth = w * .02; [[.5, .16, .1]].concat([.18, .5, .82].map((a) => [a, .5, .075]), Array.from({ length: 9 }, (_, i) => [.08 + i * .105, .84, .04])).forEach(([a, y, r], i) => { x.beginPath(); x.arc(a * w, y * w, r * w, 0, TAU); x.fill(); if (i) { const p = i < 4 ? [.5, .16] : [[.18, .5, .82][Math.floor((i - 4) / 3)], .5]; x.beginPath(); x.moveTo(a * w, y * w); x.lineTo(p[0] * w, p[1] * w); x.stroke(); } }); },
  remote: (x, w) => { x.beginPath(); x.moveTo(w * .5, w * .1); x.lineTo(w * .92, w * .46); x.lineTo(w * .08, w * .46); x.fill(); x.fillRect(w * .18, w * .46, w * .64, w * .42); x.globalCompositeOperation = 'destination-out'; x.fillRect(w * .42, w * .6, w * .16, w * .28); },
  regular: (x, w, h, every = 1) => { for (let i = 0; i < 35; i += every) { x.beginPath(); x.arc(w * (.14 + (i % 7) * .12), w * (.22 + Math.floor(i / 7) * .14), w * .045, 0, TAU); x.fill(); } },
};
SIGNS.half = (x, w) => SIGNS.regular(x, w, w, 2); SIGNS.sometimes = (x, w) => SIGNS.regular(x, w, w, 6);

const SLIDES = [
  { id: 'start', bg: PAPER, ink: INK, key: '#D8321C', dur: 9000, mood: 'open', spread: 2500, order: (i) => i / COUNT,
    title: () => ['מאז ', keep(date(R.since)), ` שלחת ${least}`, tally(R.prompts, MESSAGES, { ms: 2900, at: 350 }), ' ל-AI.'],
    line: () => [`${R.chats ? `${within(R.chats, CHATS)}, עם ${some(R.tools.filter((t) => t.chats || t.prompts).length, TOOLS)}. ` : ''}כל עמודה היא שבוע.`],
    note: () => (!R.coverage.lost ? null : [R.coverage.lost === 1 ? 'ברשימה של Claude Code יש עוד שיחה אחת שכבר לא שמורה במחשב, ולכן היא לא נספרה.' : `ברשימה של Claude Code יש עוד ${some(R.coverage.lost, CHATS)} שכבר לא שמורות במחשב, ולכן הן לא נספרו.`]),
    dots(b, look, slide) {
      const lead = JAN1.getDay(), week = (d) => Math.floor((d + lead) / 7), a = week(dayIndex(R.since)), z = week(dayIndex(R.until)), n = z - a + 1;
      const gaps = R.coverage.lost > 0, foot = small() * (gaps ? 4 : 2), col = b.w / n, per = new Map(); R.dots.forEach((d) => per.set(week(d[D_DAY]), (per.get(week(d[D_DAY])) ?? 0) + 1));
      const most = Math.max(...per.values()); let gap = 9, k;
      do { gap *= .96; k = Math.max(1, Math.floor((col - Math.min(4, col * .18)) / gap)); } while (Math.ceil(most / k) * gap > b.h - foot && gap > .15);
      const seen = new Map(), inset = (col - k * gap) / 2;
      let last = -9; for (let d = dayIndex(R.since); d <= dayIndex(R.until); d++) { const at = new Date(JAN1.getTime() + d * DAY); if (at.getDate() === 1 && week(d) - last > (view.tall ? 7 : 2)) { last = week(d); label(slide, b.x + b.w - (last - a + .5) * col, b.y + b.h - foot + 8, 'soft mid', null, MONTHS[at.getMonth()], 400 + 2400 * (last - a) / n); } }
      const sure = gaps ? clamp(0, (week(dayIndex(R.coverage.sureFrom)) - a) * col, b.w) : 0; this.gap = sure > 90 ? [b.x + b.w - sure, b.x + b.w, b.y + b.h - foot + small() * 2.1] : null;
      if (this.gap) label(slide, b.x + b.w - sure / 2, this.gap[2] + small() * .45, 'soft mid', null, 'בתקופה הזאת חלק מההודעות חסרות', 2600);
      return (i, set) => { const w = week(R.dots[i][D_DAY]), j = seen.get(w) ?? 0; seen.set(w, j + 1); set(b.x + b.w - (w - a) * col - inset - (j % k + .5) * gap, b.y + b.h - foot - (Math.floor(j / k) + .5) * gap, gap * .4, look.key); };
    },
    scene(c, b, r, k) { if (!this.gap) return; const [x0, x1, y] = this.gap, w = (x1 - x0) * out3(clamp(0, (k.t - 2300) / 700, 1)); c.fillStyle = k.dim; c.fillRect(x1 - w, y, w, 1.5); } },
  { id: 'tools', bg: '#1F35D0', ink: PAPER, key: '#F7B21B', dur: 8000, mood: 'bright', show: () => byTool.length > 1,
    title: () => (first && first !== now ? ['בהתחלה זה היה בעיקר ', en(toolName(first)), '. ', keep(`מאז ${since}`), ' זה ', key(en(toolName(now))), '.'] : [key(en(byTool[0].name)), allYear ? ' היה הכלי הראשי שלך כל השנה.' : ' הוא הכלי הראשי שלך.']),
    line: () => { const quiet = R.tools.filter((t) => t.chats && !t.prompts).length; return [`כל עיגול הוא ההודעות ששלחת בכלי אחד.${quiet ? ` בעוד ${some(quiet, TOOLS)} נספרו רק שיחות.` : ''}`]; },
    dots(b, look, slide) {
      const at = discs(byTool.slice(0, 5), b), seen = new Map(), of = new Map(at.map((d) => [d.i, d])), color = toolColor(look.bg);
      at.forEach((d, i) => label(slide, d.x, d.foot, 'mid', `${d.gone ? 'לפחות ' : ''}${num(d.n)}`, en(d.name), 500 + i * 110).style.textAlign = 'center');
      return (i, set) => { const d = of.get(R.dots[i][D_TOOL]); if (!d) return away(set, i, b, look); const j = seen.get(d.i) ?? 0; seen.set(d.i, j + 1); const [x, y] = sun(j, d.c); set(d.x + x, d.y + y, d.c * .74, color(d.id)); };
    } },
  { id: 'days', bg: '#9FE3C1', ink: '#0B2E22', key: '#C8102E', dur: 8000, mood: 'bright',
    title: () => [`${R.activeDays === 1 ? 'היה לך' : 'היו לך'} ${least}`, tally(R.activeDays, DAYS), ' עם AI.'],
    line: () => (R.streak.days > 2 ? [`הרצף הארוך ביותר, באדום: ${least}${some(R.streak.days, DAYS)}, עד ${date(R.streak.end)}.`] : null),
    note: () => [`כל עיגול הוא יום, וגודלו לפי מספר ההודעות.${R.coverage.daysOnly ? ' עיגול ריק: יום שהיה בו שימוש, אבל ההודעות שלו לא נספרו.' : ''}`],
    grid(b) { // a wall calendar: one block for each month, Sunday on the right
      const from = asDate(R.since).getMonth(), n = asDate(R.until).getMonth() - from + 1, head = small() * 2; let best = { s: 0 };
      for (let cols = 1; cols <= n; cols++) { const rows = Math.ceil(n / cols), s = Math.min(b.w / (cols * 7 + (cols - 1) * 1.1), (b.h / rows - head) / 6.3); if (s > best.s) best = { s, cols, rows }; }
      const { s, cols, rows } = best, wide = s * 7, gapX = cols > 1 ? Math.min(s * 2.6, (b.w - wide * cols) / (cols - 1)) : 0, high = head + 6 * s, gapY = rows > 1 ? Math.min(s * 1.2, (b.h - high * rows) / (rows - 1)) : 0, y0 = b.y + (b.h - high * rows - gapY * (rows - 1)) / 2;
      const corner = (m) => [b.x + b.w - ((m - from) % cols) * (wide + gapX), y0 + Math.floor((m - from) / cols) * (high + gapY)];
      const at = (d) => { const t = new Date(JAN1.getTime() + d * DAY), [x, y] = corner(t.getMonth()), lead = new Date(R.year, t.getMonth(), 1).getDay(), i = t.getDate() - 1 + lead; return [x - (i % 7 + .5) * s, y + head + (Math.floor(i / 7) + .5) * s]; };
      return { s, at, corner, from, n, most: Math.max(1, ...R.days.map((d) => d[1])) };
    },
    dots(b, look, slide) {
      const g = this.grid(b), seen = new Map(), n = new Map(R.days), end = dayIndex(R.streak.end), start = end - R.streak.days + 1;
      for (let m = g.from; m < g.from + g.n; m++) { const [x, y] = g.corner(m), l = label(slide, 0, y, '', null, MONTHS[m], 350 + (m - g.from) * 60); l.style.left = 'auto'; l.style.right = `${view.w - x + g.s * .12}px`; l.style.fontWeight = 700; }
      return (i, set) => { const d = R.dots[i][D_DAY], [x, y] = g.at(d), many = n.get(d) ?? 1, j = seen.get(d) ?? 0; seen.set(d, j + 1); set(x, y, g.s * (.15 + .33 * Math.sqrt(many / g.most)) * (j ? .55 : 1), d >= start && d <= end && end - start > 1 ? look.key : look.ink); };
    },
    scene(c, b, r, k) {
      const g = this.grid(b), end = dayIndex(r.streak.end), start = end - r.streak.days + 1; c.lineWidth = Math.max(1.2, g.s * .06); c.globalAlpha = clamp(0, (k.t - 900) / 600, 1) * .85;
      for (const [d, n] of r.days) if (!n) { const [x, y] = g.at(d); c.strokeStyle = d >= start && d <= end && end - start > 1 ? k.key : k.ink; c.beginPath(); c.arc(x, y, g.s * .2, 0, TAU); c.stroke(); }
      c.globalAlpha = 1;
    } },
  { id: 'busiest', bg: '#DE3B22', ink: PAPER, key: '#FFD36B', dur: 7500, mood: 'rush', show: () => R.busiestDay.prompts >= 20,
    title: () => [keep(`ב-${date(R.busiestDay.day)}`), ' שלחת ', key(count(R.busiestDay.prompts), ' הודעות'), ' ביום אחד.'],
    line: () => { const d = R.busiestDay, gap = Math.max(1, Math.round((d.last - d.first) / 6e4 / (d.prompts - 1))); const every = (d.last - d.first) / 1e3 / (d.prompts - 1); return [`הודעה ${every < 1.5 ? 'כל שנייה' : every < 50 ? `כל ${Math.round(every)} שניות` : gap === 1 ? 'כל דקה' : gap === 2 ? 'כל שתי דקות' : `כל ${gap} דקות`} בממוצע, מ-${clock(d.first)} עד ${clock(d.last)}.`]; },
    dots(b, look, slide) {
      const d = R.busiestDay, day = dayIndex(d.day), t = (i) => { const m = R.dots[i][D_MIN]; return m < 360 ? m + 1440 : m; }, mine = R.dots.map((x, i) => i).filter((i) => R.dots[i][D_DAY] === day);
      const a = Math.floor(t(mine[0]) / 60) * 60, z = Math.ceil((t(mine.at(-1)) + 1) / 60) * 60, foot = small() * 2, seen = new Map(), of = new Set(mine);
      // The step that lets the dots be largest fills the box best.
      const { step, col, gap } = [10, 15, 20, 30, 60, 120].map((step) => { const bins = new Map(), col = b.w / ((z - a) / step); mine.forEach((i) => { const q = Math.floor((t(i) - a) / step); bins.set(q, (bins.get(q) ?? 0) + 1); }); return { step, col, gap: Math.min(col * .92, (b.h - foot) / Math.max(...bins.values()), 58) }; }).reduce((x, y) => (y.gap > x.gap * 1.02 ? y : x));
      const every = view.tall ? 4 : 2, marks = []; for (let h = a / 60; h < z / 60 - every * .6; h += every) marks.push(h); marks.push(z / 60);
      for (const h of marks) label(slide, clamp(b.x + 20, b.x + b.w - (h * 60 - a) / step * col, b.x + b.w - 20), b.y + b.h - foot + 8, 'soft mid', null, hour(h), 500);
      return (i, set) => { if (!of.has(i)) return away(set, i, b, look); const q = Math.floor((t(i) - a) / step), j = seen.get(q) ?? 0; seen.set(q, j + 1); set(b.x + b.w - (q + .5) * col, b.y + b.h - foot - (j + .5) * gap, gap * .43, look.key); };
    } },
  { id: 'clock', side: true, bg: '#2C1238', ink: PAPER, key: '#F7B21B', dur: 8000, mood: 'deep', show: () => R.prompts >= 100,
    title: () => ['השעה שלך היא ', key(hour(R.hours.busiest)), '.'],
    line: () => (R.hours.quiet ? [`בין ${hour(R.hours.quiet.start)} ל-${hour(R.hours.quiet.start + R.hours.quiet.length)} כמעט לא נשלחו הודעות.`] : Math.min(...R.hours.prompts) > 0 ? ['אין שעה ביממה שבה לא נשלחה הודעה.'] : null),
    dots(b, look, slide) {
      const size = Math.min(b.w, b.h), cx = b.x + b.w / 2, cy = b.y + b.h / 2, r0 = size * .13, r1 = size / 2 - small() * 3.4, most = Math.max(...R.hours.prompts); let gap = 14, cap;
      const slots = (g) => { const out = []; for (let r = r0 + g / 2; r < r1; r += g) { const n = Math.max(1, Math.floor(r * TAU / 24 * .86 / g)); for (let j = 0; j < n; j++) out.push([r, ((j + .5) / n - .5) * TAU / 24 * .86]); } return out; };
      do { gap *= .97; cap = slots(gap); } while (cap.length < most && gap > .8);
      for (let h = 0; h < 24; h += 6) { const a = (h + .5) / 24 * TAU - TAU / 4; label(slide, cx + Math.cos(a) * (r1 + small() * 2.2), cy + Math.sin(a) * (r1 + small() * 2.2), 'soft on', null, hour(h), 700); }
      const seen = Array(24).fill(0);
      return (i, set) => { const h = Math.floor(R.dots[i][D_MIN] / 60), [r, w] = cap[seen[h]++] ?? [0, 0], a = (h + .5) / 24 * TAU - TAU / 4 + w; set(cx + Math.cos(a) * r, cy + Math.sin(a) * r, gap * .41, h === R.hours.busiest ? look.key : h >= 6 && h < 19 ? '#F4EFE4' : '#B58BD6'); };
    },
    scene(c, b, r, k) { const size = Math.min(b.w, b.h), cx = b.x + b.w / 2, cy = b.y + b.h / 2; c.globalAlpha = .3 * clamp(0, (k.t - 300) / 700, 1); c.strokeStyle = k.ink; c.lineWidth = 1.5; for (let h = 0; h < 24; h++) { const a = (h + .5) / 24 * TAU - TAU / 4, r1 = size / 2 - small() * 2.5, w = h % 6 ? size * .012 : size * .03; c.beginPath(); c.moveTo(cx + Math.cos(a) * (r1 - w), cy + Math.sin(a) * (r1 - w)); c.lineTo(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1); c.stroke(); } c.globalAlpha = 1; } },
  { id: 'said', side: true, bg: '#F7B21B', ink: INK, key: '#C8102E', dur: 8000, mood: 'bright', show: () => R.said[0]?.n >= 12,
    title: () => [key(count(R.said[0].n), ' פעמים'), ' שלחת רק את זה:'],
    line: () => (R.said[0].n < 8 * R.said[0].text.replace(/\s/g, '').length ? [en(R.said[0].text)] : null), // too few dots to draw the letters well
    extra: () => (R.said.length > 2 ? el('ul', 'said fade', ...R.said.slice(1, 5).map((s) => el('li', '', el('b', '', num(s.n)), en(s.text)))) : null),
    dots(b, look) {
      const text = R.said[0].text, n = R.dots.filter((d) => d[D_SAID]).length;
      const paint = (x, w, h) => { let s = h * 1.12; x.font = font(s, 700); const k = Math.min(1, w * .96 / x.measureText(text).width); x.font = font(s * k, 700); x.textAlign = 'center'; x.direction = /[\u0590-\u05ff]/.test(text) ? 'rtl' : 'ltr'; const m = x.measureText(text); x.fillText(text, w / 2, h / 2 + (m.actualBoundingBoxAscent - m.actualBoundingBoxDescent) / 2); };
      const { at, gap } = inside(paint, b, n); let j = 0;
      return (i, set) => { const p = R.dots[i][D_SAID] ? at[j++] : null; if (p) set(p[0], p[1], gap * .46, look.ink); else away(set, i, b, look); };
    } },
  { id: 'projects', bg: '#FF8A3D', ink: INK, key: PAPER, dur: 7500, mood: 'bright', show: () => R.projects.length > 1 && R.projects[0].prompts >= 20,
    title: () => [key(`${Math.round(R.projects[0].prompts / R.prompts * 100)}%`), ' מההודעות נשלחו בפרויקט ', key(en(R.projects[0].name)), '.'],
    dots(b, look, slide) { // a bar of dots for each project
      const list = R.projects.slice(0, 6), row = b.h / list.length, name = view.tall ? 0 : Math.min(330, b.w * .27), top = view.tall ? small() * 1.7 : 0, room = b.w - name; let gap = 16, tall;
      do { gap *= .97; tall = Math.max(1, Math.floor((row - top - 8) / gap)); } while (Math.ceil(list[0].prompts / tall) * gap > room && gap > .8);
      list.forEach((p, k) => { const l = label(slide, 0, b.y + k * row + (view.tall ? 0 : Math.max(0, (tall * gap) / 2 - small() * 1.5)), '', view.tall ? null : en(p.name), view.tall ? el('span', '', en(p.name), ` · ${num(p.prompts)}`) : some(p.prompts, MESSAGES), 350 + k * 90); l.style.left = 'auto'; l.style.right = `${view.w - b.x - b.w}px`; });
      const seen = Array(8).fill(0);
      return (i, set) => { const p = R.dots[i][D_PROJECT]; if (!p) return away(set, i, b, look); const j = seen[p]++; set(b.x + b.w - name - (Math.floor(j / tall) + .5) * gap, b.y + (p - 1) * row + top + (j % tall + .5) * gap, gap * .42, p === 1 ? look.key : look.ink); };
    } },
  { id: 'long', bg: '#A9D4FF', ink: '#0A1F44', key: '#C8102E', dur: 8500, mood: 'deep', show: () => !!R.longestChat, spread: 1500, order: (i) => i / COUNT,
    title: () => ['בשיחה אחת שלחת ', tally(R.longestChat.prompts, MESSAGES), '.'],
    line: () => (R.longestChat.span > 1 ? [`היא נמשכה ${some(R.longestChat.span, DAYS)} ב-`, en(toolName(R.longestChat.tool)), `, מ-${date(R.longestChat.first)} עד ${date(R.longestChat.last)}. הצבע מתחלף בכל יום.`] : [`ב-${date(R.longestChat.first)}, ב-`, en(toolName(R.longestChat.tool)), '.']),
    dots(b, look) { // one thread that winds back and forth, a dot for each message, a new shade for each day
      const n = R.dots.filter((d) => d[D_LONG]).length; let row = 60, path;
      const wind = (h) => { const lanes = Math.max(1, Math.floor(b.h / h)), turn = Math.PI * h / 2, straight = b.w - h, len = lanes * straight + (lanes - 1) * turn; return { lanes, turn, straight, len }; };
      do { row *= .97; path = wind(row); } while (path.len / n < row * .34 && row > 5);
      const gap = path.len / n, y0 = b.y + (b.h - (path.lanes - 1) * row) / 2, at = (s) => {
        const unit = path.straight + path.turn, k = Math.min(path.lanes - 1, Math.floor(s / unit)), u = s - k * unit, back = k % 2, y = y0 + k * row, R0 = b.x + b.w - row / 2, L0 = b.x + row / 2;
        if (u <= path.straight) return [back ? L0 + u : R0 - u, y];
        const a = (u - path.straight) / path.turn * Math.PI; return [(back ? R0 : L0) + (back ? 1 : -1) * Math.sin(a) * row / 2, y + row / 2 - Math.cos(a) * row / 2];
      };
      let j = 0, day = -1, odd = 0;
      return (i, set) => { const d = R.dots[i]; if (!d[D_LONG]) return away(set, i, b, look); if (d[D_DAY] !== day) { day = d[D_DAY]; odd ^= 1; } const [x, y] = at((j++ + .5) * gap); set(x, y, clamp(1.2, Math.min(row * .3, gap * .62), 9), odd ? look.key : look.ink); };
    } },
  { id: 'model', bg: PAPER, ink: INK, key: '#1F35D0', dur: 8500, mood: 'bright', show: () => topModels.length > 1 && topModels[0].days >= 5,
    title: () => [key(en(topModels[0].name)), ' היה המודל הראשי שלך ב-', key(some(topModels[0].days, DAYS)), '.'],
    line: () => [`${R.models.length === 1 ? 'מודל אחד עבד' : `${some(R.models.length, MODELS)} עבדו`} בשבילך השנה. כל עיגול הוא יום.`],
    rows(b) { const name = view.tall ? 0 : Math.min(300, b.w * .23), row = b.h / topModels.length, top = view.tall ? small() * 1.8 : 0, room = b.w - name, most = topModels[0].days; let s = Math.min(row - top - 6, 46), per; do { s *= .97; per = Math.floor(room / s); } while (Math.ceil(most / per) * s > row - top - 6 && s > 4); return { name, row, top, s, per, room }; },
    dots(b, look, slide) {
      const g = this.rows(b), days = topModels.map((m) => R.mainModel.days.filter((d) => d[1] === m.name).map((d) => d[0])), of = new Map(), n = new Map(R.days), seen = new Map(), most = Math.max(...n.values());
      topModels.forEach((m, k) => { const y = b.y + k * g.row; const l = label(slide, 0, y + (view.tall ? 0 : Math.max(0, g.s / 2 - small() * 1.5)), '', view.tall ? null : en(m.name), view.tall ? el('span', '', en(m.name), ` · ${m.days}`) : some(m.days, DAYS), 350 + k * 90); l.style.left = 'auto'; l.style.right = `${view.w - b.x - b.w}px`; days[k].forEach((d, j) => of.set(d, [b.x + b.w - g.name - (j % g.per + .5) * g.s, y + g.top + (Math.floor(j / g.per) + .5) * g.s, k])); });
      this.spots = of;
      return (i, set) => { const d = R.dots[i][D_DAY], p = of.get(d); if (!p) return away(set, i, b, look); const many = n.get(d) || 1, j = seen.get(d) ?? 0; seen.set(d, j + 1); set(p[0], p[1], g.s * (.2 + .25 * Math.sqrt(many / most)) * (j ? .55 : 1), p[2] ? look.ink : look.key); };
    },
    scene(c, b, r, k) { const g = this.rows(b), n = new Map(r.days); c.globalAlpha = clamp(0, (k.t - 900) / 600, 1); c.lineWidth = Math.max(1.2, g.s * .06); for (const [d, [x, y, m]] of this.spots ?? []) if (!n.get(d)) { c.strokeStyle = m ? k.ink : k.key; c.beginPath(); c.arc(x, y, g.s * .24, 0, TAU); c.stroke(); } c.globalAlpha = 1; } },
  { id: 'agents', side: true, bg: INK, ink: PAPER, key: '#F26B3A', dur: 9500, mood: 'rush', show: () => R.agents.sessions >= 10,
    title: () => [`מאחורי ההודעות שלך עבדו ${least}`, tally(R.agents.sessions, AGENTS, { at: 1250, ms: 2350, ease: (t) => t }), '.'],
    line: () => [R.agents.hours > 1 ? `ביחד הם עבדו ${some(R.agents.hours, HOURS)}. ` : '', 'העיגול במרכז הוא ההודעות שלך, וכל נקודה מסביבו היא סוכן.'],
    ring(look) { const color = toolColor(look.bg); return (id) => (id === 'cursor' ? '#F7B21B' : color(id)); },
    extra(look) { const color = this.ring(look); return el('ul', 'said fade', ...this.bands().map((t) => { const b = el('b', '', num(t.agents)); b.style.color = color(t.id); return el('li', '', b, en(t.name)); })); },
    bands: () => R.tools.filter((t) => t.agents).sort((a, b) => a.agents - b.agents),
    unit(b) { return Math.min(b.w, b.h) / 2 / Math.sqrt(COUNT + R.agents.sessions); },
    dots(b, look) { const c = this.unit(b); return (i, set) => { const [x, y] = sun(i, c); set(b.x + b.w / 2 + x, b.y + b.h / 2 + y, c * .72, look.ink); }; },
    crowd(b, look) { // rings of agents around the messages, flying in from outside the picture
      const c = this.unit(b), color = this.ring(look), cx = b.x + b.w / 2, cy = b.y + b.h / 2, ends = []; let n = 0; for (const t of this.bands()) ends.push([n += t.agents, color(t.id)]);
      return (i, set, from) => { const [x, y] = sun(COUNT + i, c), a = Math.atan2(y, x) + .9, far = Math.hypot(x, y) + 140 + hash(i) * 260; set(cx + x, cy + y, c * .7, (ends.find((e) => i < e[0]) ?? ends.at(-1))[1]); from(cx + Math.cos(a) * far, cy + Math.sin(a) * far, 650 + 2300 * i / CROWD); };
    } },
  { id: 'peak', bg: '#0B3B45', ink: PAPER, key: '#8CF0C8', dur: 8500, mood: 'rush', show: () => R.peak?.agents >= 5 && !!SCENES.peak,
    title: () => [key(count(R.peak.agents, { at: 200, ms: 2300 }), ' סוכנים'), ' עבדו באותו רגע.'], scene: (...a) => SCENES.peak(...a) },
  { id: 'workday', bg: '#F6A9C4', ink: INK, key: '#C8102E', dur: 8500, mood: 'rush', show: () => !!R.workday && !!SCENES.workday,
    title: () => (sameDay && R.peak.agents >= 5 ? ['באותו יום הסוכנים עבדו ', key(some(R.workday.hours, HOURS)), '.'] : [keep(`ב-${date(R.workday.day)}`), ' הסוכנים עבדו ', key(some(R.workday.hours, HOURS)), ' ביום אחד.']),
    line: () => [`${sameDay && R.peak.agents >= 5 ? `${date(R.workday.day)}. ` : ''}כל סיבוב שלם הוא 24 שעות עבודה.`], scene: (...a) => SCENES.workday(...a) },
  { id: 'away', bg: byDaylight ? '#BFE3FA' : '#141B3C', ink: byDaylight ? '#0A1F44' : PAPER, key: byDaylight ? '#D8321C' : '#F7B21B', dur: 9000, mood: 'night', show: () => !!R.away && !!SCENES.away,
    title: () => [`${some(Math.round((R.away.b - R.away.a) / 36e5), HOURS)} בלי הודעה ממך. הסוכנים עבדו בהן `, tally(R.away.hours, HOURS, { at: 500, ms: 2300 }), '.'], scene: (c, b, r, k) => SCENES.away(c, b, r, { ...k, disc: byDaylight ? '#F7B21B' : k.ink }) },
  { id: 'handoffs', bg: '#0E3B2E', ink: PAPER, key: '#F7B21B', dur: 9000, mood: 'bright', show: () => R.agents.pairs[0]?.n >= 10 && !!SCENES.handoffs,
    title: () => { const p = R.agents.pairs[0]; return [key(count(p.n), ' משימות'), ' עברו מ-', en(p.a), ' ל-', en(p.b), '.']; },
    line: () => (R.agents.advice >= 5 ? [`ו-${num(R.agents.advice)} פעמים מודל אחד עצר כדי לבקש עצה ממודל אחר.`] : null), scene: (...a) => SCENES.handoffs(...a) },
  { id: 'spend', bg: '#D3EE4F', ink: INK, key: '#1F35D0', dur: 9000, mood: 'deep', show: () => R.spend.usd >= 20,
    title: () => ['במחירי API זה היה עולה לפחות ', key(count(R.spend.usd, { fmt: usd, ms: 1900 })), '.'],
    line: () => [`זה לא מה ששילמת בפועל. היום היקר ביותר: ${date(R.spend.peak.day)}, ${usd(R.spend.peak.usd)}.`],
    note: () => (dayIndex(R.spend.since) - dayIndex(R.since) > 14 ? [`מחושב מ-${date(R.spend.since)}${Object.keys(R.spend.unpriced).length ? '.' : '. נתוני שימוש מוקדמים יותר לא נשארו במחשב.'}`] : null),
    scene(c, b, r, k) { // a column for each tool as wide as its share, split into its models
      const tools = Object.entries(r.spend.tools), total = tools.reduce((s, [, v]) => s + v, 0), color = toolColor(k.bg), gap = 4, foot = small() * 3.5, wide = (text, size, weight) => { c.font = font(size, weight); return c.measureText(text).width; }; let x = b.x + b.w;
      tools.forEach(([id, v], n) => {
        const w = (b.w - gap * (tools.length - 1)) * v / total, high = b.h - foot, grow = out3(clamp(0, (k.t - 200 - n * 260) / 1100, 1)), models = r.spend.models.filter((m) => m.tool === id), sum = models.reduce((s, m) => s + m.usd, 0) || 1, line = small() * 1.75;
        const own = models.filter((m) => high * m.usd / sum >= line), rest = sum - own.reduce((s, m) => s + m.usd, 0), list = own.map((m) => [m.name, m.usd]); if (rest >= 1) list.push(['השאר', rest]);
        let y = b.y + high - high * grow; x -= w;
        list.forEach(([name, cost], i) => {
          const last = i === list.length - 1, h = last ? b.y + high - y : high * grow * cost / sum, size = clamp(small(), Math.min(h * .3, w * .075), 30), pad = size * .7, one = h < size * 2.9; c.fillStyle = color(id); c.fillRect(x, y, w, Math.max(0, h - (last ? 0 : gap)));
          const z = one ? small() : size, room = w - pad * 2, price = usd(cost), long = wide(name, z, 700);
          if (grow > .9 && h >= line * .8 && long <= room) { // a name that does not fit is left out, never cut
            k.say(name, x + w - pad, one ? y + (h - gap) / 2 : y + size * .62, { size: z, weight: 700, color: PAPER, align: 'right', base: one ? 'middle' : 'top' });
            if (one ? long + wide(price, z, 500) + pad <= room : wide(price, size * .85, 500) <= room) k.say(price, one ? x + pad : x + w - pad, one ? y + (h - gap) / 2 : y + size * 1.76, { size: one ? z : size * .85, color: PAPER, align: one ? 'left' : 'right', base: one ? 'middle' : 'top' });
          }
          y += h;
        });
        [[k.toolName(id), 9], [usd(v), 9 + small() * 1.3]].forEach(([text, down]) => { if (wide(text, small(), 700) <= w) k.say(text, x + w, b.y + high + down, { size: small(), weight: 700, color: k.ink, align: 'right', base: 'top' }); }); x -= gap;
      });
    } },
  { id: 'title', side: true, bg: '#0A2A22', ink: PAPER, key: '#8CF0C8', dur: 8500, mood: 'end', show: () => true,
    title: () => [`התואר שלך לשנת ${R.year}: `, key(titleName)], line: () => titleWhy(R.title.value),
    dots(b, look) { // the dots draw a sign for the title
      const v = Math.min(300, R.title.value), size = Math.min(b.w, b.h), box = { x: b.x + (b.w - size) / 2, y: b.y + (b.h - size) / 2, w: size, h: size }, cx = box.x + size / 2, cy = box.y + size / 2;
      if (R.title.id === 'tower') { // radar: rings, and one large dot for each agent in the air
        const rings = [.32, .62, .94], len = rings.reduce((s, r) => s + r, 0), rest = COUNT - v, cum = []; let s = 0; rings.forEach((r) => { cum.push(s); s += r / len; });
        return (i, set) => {
          if (i < v) { const r = Math.sqrt(.02 + .82 * hash(i * 3)) * size / 2 * .92, a = hash(i * 3 + 1) * TAU; return set(cx + Math.cos(a) * r, cy + Math.sin(a) * r, size * .0085 * (.8 + hash(i) * .7), PAPER); }
          const t = (i - v) / rest, q = cum.findLastIndex((c) => t >= c), a = (t - cum[q]) / (rings[q] / len) * TAU * 3, w = (Math.floor((t - cum[q]) / (rings[q] / len) * 3) - 1) * size * .0045; set(cx + Math.cos(a) * (rings[q] * size / 2 + w), cy + Math.sin(a) * (rings[q] * size / 2 + w), size * .0021, look.key);
        };
      }
      if (COUNT < 100) return (i, set) => away(set, i, b, look);
      const { at, gap } = inside(SIGNS[R.title.id], box, COUNT); return (i, set) => { const p = at[i]; if (p) set(p[0], p[1], gap * .44, look.key); else away(set, i, b, look); };
    },
    scene(c, b, r, k) { const size = Math.min(b.w, b.h); if (r.title.id !== 'tower') { if (COUNT < 100) { c.translate(b.x + (b.w - size) / 2, b.y + (b.h - size) / 2); c.globalAlpha = clamp(0, (k.t - 300) / 600, 1); c.fillStyle = c.strokeStyle = k.key; SIGNS[r.title.id](c, size, size); } return; } // too few dots to draw a sign with
      const a = (k.t === Infinity ? .8 : (k.t - 1200) / 5200 * TAU) - TAU / 4, on = clamp(0, (k.t - 1000) / 500, 1); c.globalAlpha = on; c.strokeStyle = k.key; c.lineWidth = Math.max(2, size * .005); c.beginPath(); c.moveTo(b.x + b.w / 2, b.y + b.h / 2); c.lineTo(b.x + b.w / 2 + Math.cos(a) * size * .47, b.y + b.h / 2 + Math.sin(a) * size * .47); c.stroke(); c.globalAlpha = 1; } },
  { id: 'card', side: true, bg: '#1F35D0', ink: PAPER, key: '#F7B21B', dur: 1e9, mood: 'end', show: () => true,
    title: () => ['זאת השנה שלך.'], line: () => ['בתמונה אין שמות של פרויקטים, סכומים או טקסט מהשיחות.'],
    extra() {
      const pick = (text, on, fn) => { const b = el('button', '', text); b.setAttribute('aria-pressed', on); b.onclick = fn; return b; };
      const save = el('button', 'main', 'שמירת התמונה'); save.onclick = () => cardCanvas(this.shape, this.look).toBlob((blob) => { const a = el('a'); a.href = URL.createObjectURL(blob); a.download = `wrapped-${R.year}-${this.shape}.png`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4e3); });
      return el('div', 'tray fade', save, pick('סטורי', this.shape === 'story', () => { this.shape = 'story'; refresh(); }), pick('ריבוע', this.shape === 'square', () => { this.shape = 'square'; refresh(); }), pick('צבע אחר', false, () => { this.look = (this.look + 1) % CARD.length; refresh(); }), pick('מההתחלה', false, () => show(0)));
    },
    shape: 'story', look: 0,
    dots: (b, look) => (i, set) => away(set, i, b, look),
    after(b, slide) { const c = cardCanvas(this.shape, this.look), k = Math.min(b.w / c.width, b.h / c.height); c.id = 'card'; c.style.width = `${c.width * k}px`; c.style.height = `${c.height * k}px`; c.style.left = `${b.x + (b.w - c.width * k) / 2}px`; c.style.top = `${b.y + (b.h - c.height * k) / 2}px`; slide.append(c); } },
].filter((s) => !s.show || s.show());

/* ── the picture to share ── */
const CARD = [{ bg: INK, ink: PAPER, key: '#F26B3A' }, { bg: PAPER, ink: INK, key: '#D8321C' }, { bg: '#2C1238', ink: PAPER, key: '#F7B21B' }, { bg: '#9FE3C1', ink: '#0B2E22', key: '#C8102E' }];
function cardCanvas(shape, n) {
  const W = 1080, H = shape === 'story' ? 1920 : 1080, L = CARD[n], c = document.createElement('canvas'), g = c.getContext('2d'), tall = H > W, m = 72; c.width = W; c.height = H; g.direction = 'rtl';
  g.fillStyle = L.bg; g.fillRect(0, 0, W, H);
  const put = (text, x, y, size, color, weight = 700, align = 'right') => { g.font = font(size, weight); g.fillStyle = color; g.textAlign = align; g.textBaseline = 'alphabetic'; g.fillText(text, x, y); };
  const cx = tall ? W / 2 : 390, cy = tall ? 590 : 372, all = R.tools.filter((t) => t.agents).sort((a, b) => a.agents - b.agents), total = COUNT + all.reduce((s, t) => s + t.agents, 0), u = (tall ? 500 : 318) / Math.sqrt(total), color = toolColor(L.bg);
  let i = 0; for (const [size, col] of [[COUNT, L.ink], ...all.map((t) => [t.agents, t.id === 'cursor' ? L.key : color(t.id)])]) { g.fillStyle = col; g.beginPath(); for (const end = i + size; i < end; i++) { const [x, y] = sun(i, u); g.moveTo(cx + x + u * .72, cy + y); g.arc(cx + x, cy + y, u * .72, 0, TAU); } g.fill(); }
  const facts = [[num(R.prompts), 'הודעות'], [num(R.chats), 'שיחות'], [num(R.activeDays), 'ימים עם AI'], R.agents.sessions >= 10 ? [num(R.agents.sessions), 'סוכנים'] : [hour(R.hours.busiest), 'השעה שלי'], R.peak ? [num(R.peak.agents), 'סוכנים באותו רגע'] : [num(R.streak.days), 'ימים ברצף'], topModels[0] ? [topModels[0].name, 'המודל הראשי שלי'] : [hour(R.hours.busiest), 'השעה שלי']];
  const plate = tall ? 1210 : 0; g.fillStyle = L.bg; if (tall) g.fillRect(0, plate, W, H - plate); else g.fillRect(0, 700, W, H - 700);
  const y0 = tall ? 1345 : 0, x0 = W - m, mine = R.name ? [`השנה של ${R.name}`, 'עם AI'] : ['השנה שלי', 'עם AI']; // the year is in the footer: after 'AI' a number would jump to the wrong side
  if (tall) { put(titleName, x0, y0, 118, L.key); put(mine.join(' '), x0, y0 + 62, 42, L.ink, 500); }
  else { const name = titleName.includes(',') ? titleName.split(/(?<=,) /) : titleName.split(' '), size = Math.min(88, ...name.map((w) => fit(w, 88, 270))); name.forEach((w, i) => put(w, x0, 150 + i * size * .96, size, L.key)); mine.forEach((w, i) => put(w, x0, 170 + name.length * size * .96 + i * 42, Math.min(33, fit(w, 33, 250)), L.ink, 500)); }
  function fit(text, size, room) { g.font = font(size, 700); return Math.min(size, size * room / g.measureText(text).width); }
  facts.forEach(([v, what], k) => { const cols = 3, w = (W - m * 2) / cols, x = x0 - (k % cols) * w, y = (tall ? 1540 : 800) + Math.floor(k / cols) * (tall ? 170 : 140); put(v, x, y, fit(v, tall ? 72 : 64, w - 24), L.ink); put(what, x, y + 40, 29, mix(L.ink, L.bg, .28), 500); });
  put(`כל נקודה היא הודעה${all.length ? ' או סוכן' : ''}.${R.atLeast ? ' המספרים הם מינימום.' : ''}`, x0, H - 48, 25, mix(L.ink, L.bg, .35), 500); put(`WRAPPED ${R.year}`, m, H - 48, 25, mix(L.ink, L.bg, .35), 700, 'left');
  return c;
}

/* ── showing a slide ── */
const stage = $('stage'), sceneCanvas = $('scene'), sc = sceneCanvas.getContext('2d');
let at = -1, slide = null, node = null, box = null, look = null, opened = 0, spent = 0, last = 0, paused = STILL, started = false, dirty = false;

function free(textNode, side) { // the room a headline leaves for its picture
  const r = textNode.getBoundingClientRect(), low = view.h - Math.max(84, view.h * .1), m = view.m;
  if (side && !view.tall) return { x: m, y: view.h * .085, w: r.left - m * 1.55, h: low - view.h * .085 };
  const y = Math.max(r.bottom + clamp(16, view.h * .036, 40), view.h * .2); return { x: m, y, w: view.w - m * 2, h: Math.max(60, low - y) };
}
const tone = (s) => ({ bg: s.bg, ink: s.ink, key: s.key, dim: mix(s.ink, s.bg, .27) });
function paintRoot(l) { const s = document.documentElement.style; for (const k of ['bg', 'ink', 'dim', 'key']) s.setProperty(`--${k}`, l[k]); }
function backdrop(color, dir) {
  const i = el('i', dir ?? ''); i.style.setProperty('--c', color); $('bg').append(i);
  const clean = () => { while ($('bg').firstChild !== i && i.parentNode) $('bg').firstChild.remove(); }; if (dir && !STILL) i.onanimationend = clean; else clean();
}
function build(s, dir) {
  counters = []; const old = node, n = el('section', `slide${s.side ? ' side' : ''}`); n.dataset.id = s.id;
  const text = el('div', 'text', rise('h2', s.title(), dir ? 230 : 60)), line = s.line?.(), note = s.note?.(), extra = s.extra?.(tone(s));
  const later = (e, d) => { e.classList.add('fade'); e.style.setProperty('--d', `${d}ms`); text.append(e); };
  if (line) later(el('p', 'line', ...line), 620); if (note) later(el('p', 'note', ...note), 900); if (extra) { extra.style.setProperty('--d', '1100ms'); text.append(extra); }
  n.append(text); stage.append(n);
  if (old) { if (dir && !STILL) { old.classList.add('leave'); old.onanimationend = (e) => e.target === old && old.remove(); } else old.remove(); }
  slide = s; node = n; look = tone(s); paintRoot(look); box = free(text, s.side);
  Dots.go(s.dots ? s.dots(box, look, n) : (i, set) => away(set, i, box, look), { crowd: s.crowd?.(box, look), spread: s.spread, order: s.order, jump: STILL || !dir });
  s.after?.(box, n);
}
function show(i, dir = i >= at ? 'next' : 'prev') {
  i = clamp(0, i, SLIDES.length - 1); if (i === at) return; const s = SLIDES[i];
  backdrop(s.bg, dir); at = i; build(s, dir); opened = performance.now(); spent = 0;
  $('controls').hidden = false; $('cover')?.remove(); $('prev').disabled = !i; $('next').hidden = $('pause').hidden = i === SLIDES.length - 1;
  Sound.slide?.(i, SLIDES.length, s.mood); if (Sound.on) Sound.hit?.('rise');
}
/** Draws the slide again where it stands, after a resize or a choice on the card. */
function refresh() { if (slide) build(slide, null); else if ($('cover')) cover(); }

const kit = () => ({ ...look, tool: toolColor(look.bg), toolName, portrait: view.tall, num, clock, date, say });
function say(text, x, y, { size = 15, weight = 500, color = look.ink, align = 'right', base = 'alphabetic' } = {}) { sc.font = font(size, weight); sc.fillStyle = color; sc.textAlign = align; sc.textBaseline = base; sc.direction = /[֐-׿]/.test(text) ? 'rtl' : 'ltr'; sc.fillText(text, x, y); }

function frame(now) {
  requestAnimationFrame(frame); const step = Math.min(100, now - last); last = now; Dots.frame(now);
  if (dirty) { sc.setTransform(view.dpr, 0, 0, view.dpr, 0, 0); sc.clearRect(0, 0, view.w, view.h); dirty = false; }
  if (!slide) return; const t = STILL ? Infinity : now - opened;
  for (const c of counters) if (t >= c.at && !c.done) { const u = clamp(0, (t - c.at) / c.ms, 1); c.live.textContent = c.fmt(c.to * c.ease(u)); c.done = u === 1; }
  if (slide.scene) { dirty = true; sc.setTransform(view.dpr, 0, 0, view.dpr, 0, 0); sc.save(); slide.scene(sc, box, R, { t: Math.max(0, t - 260), ...kit() }); sc.restore(); }
  if (!paused && !document.hidden && !$('method').open) spent += step;
  $('bars').childNodes.forEach((b, i) => b.style.setProperty('--p', i < at ? 1 : i > at ? 0 : clamp(0, spent / slide.dur, 1)));
  if (spent >= slide.dur && at < SLIDES.length - 1) show(at + 1);
}

/* ── the cover ── */
function cover() {
  $('cover')?.remove(); const l = { bg: INK, ink: PAPER, key: '#F26B3A' }; look = tone(l); paintRoot(look); if (!$('bg').firstChild) backdrop(l.bg);
  const go = el('button', 'main', 'להתחיל'); go.onclick = begin;
  const text = el('div', 'text', rise('h1', [R.name ? `השנה של ${R.name} עם AI` : 'השנה שלך עם AI'], 500), el('p', 'line fade', 'כל נקודה כאן היא הודעה אחת ששלחת.'), go), n = el('section', 'slide', text); n.id = 'cover'; stage.append(n);
  const top = view.h * .07, b = { x: view.m, y: top, w: view.w - view.m * 2, h: text.getBoundingClientRect().top - top - view.h * .04 }, digits = String(R.year), rows = view.tall ? [digits.slice(0, 2), digits.slice(2)] : [digits];
  const { at: spots, gap } = inside((x, w, h) => { const row = h / rows.length; let s = row * 1.36; x.font = font(s, 700); s *= Math.min(1, w / Math.max(...rows.map((r) => x.measureText(r).width))); x.font = font(s, 700); x.textAlign = 'center'; rows.forEach((r, i) => { const m = x.measureText(r); x.fillText(r, w / 2, row * (i + .5) + m.actualBoundingBoxAscent / 2); }); }, b, COUNT);
  Dots.go((i, set) => { const p = spots[i]; if (p) set(p[0], p[1], gap * .44, i % 23 ? PAPER : l.key); else set(0, 0, 0, l.key, 0); }, { time: 1300, spread: 900, jump: STILL });
}
function begin() { if (started) return; started = true; Sound.start?.(); sync(); show(0); }

/* ── controls ── */
function sync() { $('pause').textContent = paused ? 'המשך' : 'השהיה'; $('pause').setAttribute('aria-pressed', paused); $('sound').setAttribute('aria-pressed', !!Sound.on); }
const step = (d) => { if (!started) return begin(); show(at + d); };
const toggle = () => { paused = !paused; sync(); };
$('next').onclick = () => step(1); $('prev').onclick = () => step(-1); $('pause').onclick = toggle;
$('sound').onclick = () => { Sound.on ? Sound.stop?.() : (Sound.start?.(), Sound.slide?.(at, SLIDES.length, slide?.mood)); sync(); };
$('how').onclick = () => { $('method').showModal(); $('method').scrollTop = 0; };
addEventListener('keydown', (e) => {
  if (e.metaKey || e.ctrlKey || e.altKey || $('method').open) return; const k = e.key;
  if (k === 'ArrowLeft') step(1); else if (k === 'ArrowRight') step(-1); else if (k === ' ' && !(document.activeElement instanceof HTMLButtonElement)) started ? toggle() : begin(); else if (k === 'm' || k === 'M') $('sound').click(); else return;
  e.preventDefault();
});
let press = null; stage.addEventListener('pointerdown', (e) => { press = e.target.closest('button') ? null : [e.clientX, e.clientY]; });
stage.addEventListener('pointerup', (e) => { if (!press || !started) return; const dx = e.clientX - press[0]; press = null; if (Math.abs(dx) > 44) step(dx > 0 ? 1 : -1); else step(e.clientX < view.w * .64 ? 1 : -1); });
document.addEventListener('click', (e) => e.detail && document.activeElement instanceof HTMLButtonElement && document.activeElement.blur());

function method() { // how everything was counted, in plain words
  const cov = R.coverage, row = (...c) => el('tr', '', ...c.map((x) => el('td', '', x))), d = $('method'), shut = el('button', '', 'סגירה'); shut.onclick = () => d.close();
  const head = el('tr', '', ...['כלי', 'הודעות', 'שיחות', 'סוכנים', 'ימים'].map((x) => el('th', '', x))), dash = (n) => (n ? num(n) : '-');
  const p = (...t) => el('p', '', ...t);
  d.append(...[el('h3', '', 'איך ספרנו'), p('הכל חושב במחשב הזה, מההיסטוריה שהכלים שומרים בו. שום דבר לא נשלח, ובדף אין טקסט מהשיחות חוץ מהודעות קצרות שחזרו הרבה.'),
    el('table', '', head, ...R.tools.map((t) => row(en(t.name), dash(t.prompts), dash(t.chats), dash(t.agents), dash(t.days)))),
    p('נספרו רק הודעות שנכתבו ונשלחו ביד. התראות, תשובות של כלים והודעות שכתב סקריפט או סוכן לא נספרו.'), p('סוכן הוא ריצה שאף אחד לא הקליד בה. הוא נחשב עובד כל עוד הלוג שלו מתעדכן, והפסקה של יותר מ-10 דקות לא נספרת.'),
    cov.lost ? p(`כברירת מחדל, Claude Code מוחק שיחה אחרי 30 יום בלי שימוש. ברשימה של התוסף יש ${some(cov.lost, CHATS)} שכבר לא שמורות במחשב. חלקן אולי ריצות של סקריפטים, ולכן הן לא נספרו, והמספרים האמיתיים גבוהים מאלה שכאן.`) : null, cov.undated ? p(`עוד ${num(cov.undated)} שיחות מופיעות ברשימה של התוסף, אבל לא ידוע מאיזו שנה הן, ולכן הן לא נספרו.`) : null,
    Object.keys(cov.web).length ? p('שיחות באתרים נספרו מהיסטוריית הדפדפן, שזוכרת בערך 90 יום: ', en(Object.entries(cov.web).map(([n, c]) => `${n} ${c}`).join(', ')), '.') : null,
    Object.keys(cov.timesOnly).length ? p('השיחות של ', en(Object.keys(cov.timesOnly).join(', ')), ' מוצפנות במחשב, ולכן נספרו רק השיחות והימים.') : null,
    p(`המחירים הם מחירי ה-API הרשמיים, נכון ל-${date(R.spend.checked)}.${R.tools.some((t) => t.id === 'cursor') ? ' Cursor לא שומר עלות במחשב, ולכן הוא לא נכלל בסכום.' : ''}`),
    Object.keys(R.spend.unpriced).length ? p('מודלים בלי מחיר רשמי לא נכללו: ', en(Object.keys(R.spend.unpriced).join(', ')), '.') : null, p('יום מתחיל ב-6 בבוקר, כך שהודעה ב-2 בלילה שייכת ליום הקודם.'), shut].filter(Boolean));
}

function measure() { view.w = innerWidth; view.h = innerHeight; view.dpr = Math.min(devicePixelRatio || 1, 2); view.tall = view.w <= view.h; view.m = parseFloat(getComputedStyle($('bars')).right); sceneCanvas.width = view.w * view.dpr; sceneCanvas.height = view.h * view.dpr; Dots.resize(); }
let wait = 0; addEventListener('resize', () => { clearTimeout(wait); wait = setTimeout(() => { measure(); refresh(); }, 120); });

document.fonts.ready.then(() => Promise.all([400, 500, 700].map((w) => document.fonts.load(font(20, w), 'א2')))).finally(() => {
  measure(); method(); SLIDES.forEach(() => $('bars').append(el('i')));
  const want = SLIDES.findIndex((s) => s.id === HASH.get('slide'));
  if (HASH.has('card')) { document.body.replaceChildren(el('pre', '', cardCanvas(HASH.get('card'), +(HASH.get('look') ?? 0)).toDataURL())); return; } // read back by wrapped.py
  if (want >= 0) { started = true; backdrop(SLIDES[want].bg); show(want, STILL ? null : 'next'); } else cover();
  requestAnimationFrame(frame); ready = true;
});
