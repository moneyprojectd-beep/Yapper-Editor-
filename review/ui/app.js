// DGM Review UI: library + frame-accurate review room (comments, ranges, drawings, attachments, replies, versions)
const $ = (s, el = document) => el.querySelector(s);
const h = (html) => { const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const api = async (u, o = {}) => { const r = await fetch(u, { ...o, headers: { 'Content-Type': 'application/json', ...(o.headers || {}) } }); if (!r.ok) throw new Error(await r.text()); return r.json(); };
const store = { get: (k, d) => { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch { return d; } }, set: (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { } } };
const ago = ms => { const s = (Date.now() - ms) / 1000; if (s < 60) return 'just now'; if (s < 3600) return Math.floor(s / 60) + 'm ago'; if (s < 86400) return Math.floor(s / 3600) + 'h ago'; if (s < 86400 * 30) return Math.floor(s / 86400) + 'd ago'; return new Date(ms).toLocaleDateString(); };
const dur = s => { if (!s && s !== 0) return ''; s = Math.round(s); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };
const initial = n => (n || '?').trim()[0].toUpperCase();
const whoCls = a => a === 'Claude' ? 'c' : a === store.get('name', 'Dev') ? '' : 'o';
function toast(t) { const el = $('#toast'); el.textContent = t; el.hidden = false; clearTimeout(toast.t); toast.t = setTimeout(() => el.hidden = true, 2600); }
const I = {
  play: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M7 4.5v15l13-7.5z"/></svg>',
  pause: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M6 4h4v16H6zM14 4h4v16h-4z"/></svg>',
  prev: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M6 5h2v14H6zM20 5v14L9 12z"/></svg>',
  next: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M16 5h2v14h-2zM4 5v14l11-7z"/></svg>',
  loop: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 2l3 3-3 3"/><path d="M4 11V9a4 4 0 014-4h12M7 22l-3-3 3-3"/><path d="M20 13v2a4 4 0 01-4 4H4"/></svg>',
  vol: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 5L6 9H2v6h4l5 4z" fill="currentColor"/><path d="M15.5 8.5a5 5 0 010 7M19 5a10 10 0 010 14"/></svg>',
  mute: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 5L6 9H2v6h4l5 4z" fill="currentColor"/><path d="M23 9l-6 6M17 9l6 6"/></svg>',
  full: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M8 3H3v5M16 3h5v5M8 21H3v-5M16 21h5v-5"/></svg>',
  pen: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 013 3L7 19l-4 1 1-4z"/></svg>',
  arrow: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M5 19L19 5M9 5h10v10"/></svg>',
  rect: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="6" width="16" height="12" rx="1"/></svg>',
  ell: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><ellipse cx="12" cy="12" rx="8" ry="6"/></svg>',
  undo: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 14L4 9l5-5"/><path d="M4 9h11a5 5 0 010 10h-3"/></svg>',
  clip: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21.4 11.1l-9.2 9.2a6 6 0 01-8.5-8.5l9.2-9.2a4 4 0 015.7 5.7l-9.2 9.2a2 2 0 01-2.8-2.8l8.5-8.5"/></svg>',
  range: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 4v16M20 4v16M8 12h8"/></svg>',
  check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.2"><path d="M5 12.5l4.5 4.5L19 7"/></svg>',
  file: '<svg viewBox="0 0 24 24" width="14" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><path d="M14 2v6h6"/></svg>',
  draw: '<svg viewBox="0 0 24 24" width="13" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 013 3L7 19l-4 1 1-4z"/></svg>',
  back: '<svg viewBox="0 0 24 24" width="18" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 18l-6-6 6-6"/></svg>',
};
const COLORS = ['#FF3B30', '#FF7300', '#FFD60A', '#34C759', '#0A84FF', '#FFFFFF'];

// ================= state =================
let LIB = [];
const S = { route: null, v: null, fps: 25, dur: 0, sel: null, filter: store.get('filter', 'all'), tcMode: store.get('tc', 'tc'),
  tool: null, color: store.get('color', '#FF3B30'), shapes: [], atts: [], rIn: null, rOut: null, loop: false, editing: null };

// ================= routing =================
window.addEventListener('hashchange', route);
async function route() {
  const hsh = location.hash.slice(1) || '/';
  const [p, q] = hsh.split('?'); const qs = new URLSearchParams(q || '');
  const seg = p.split('/').filter(Boolean);
  if (seg[0] === 'v') return openVideo(seg[1], qs);
  teardownPlayer();
  if (!LIB.length) await loadLib();
  renderLib(seg[0] === 'p' ? { project: decodeURIComponent(seg[1]) } : seg[0] === 'open' ? { open: 1 } : { recent: 1 }, qs.get('q') || '');
}
async function loadLib(force) { LIB = await api('/api/library' + (force ? '?force=1' : '')); }

// ================= library =================
function topbar(inner) { return `<div class="top"><a class="brand" href="#/"><img src="icon.svg">DGM Review</a>${inner}</div>`; }
function card(v) {
  const m = v.meta; const cm = v.total ? `<span class="badge cm ${v.open ? '' : 'done'}">${v.open ? v.open + ' open' : '✓ ' + v.total}</span>` : '';
  return `<div class="card" data-id="${v.id}"><div class="th"><img loading="lazy" src="/thumb/${v.id}" onerror="this.style.opacity=.15">${cm}${m ? `<span class="badge">${dur(m.duration)}</span>` : ''}</div>
  <div class="meta"><div class="nm" title="${esc(v.name)}">${esc(v.name)}</div><div class="fd" title="${esc(v.rel)}">${esc(v.folder || v.project)} · ${ago(v.mtime)}</div></div></div>`;
}
function renderLib(sel, q) {
  const projects = {}; for (const v of LIB) (projects[v.project] ||= []).push(v);
  const plist = Object.entries(projects).map(([k, a]) => [k, a, Math.max(...a.map(x => x.mtime)), a.reduce((s, x) => s + x.open, 0)]).sort((a, b) => b[2] - a[2]);
  const openN = LIB.filter(v => v.open).length;
  const app = $('#app');
  app.innerHTML = topbar(`<div class="sp"></div><input class="search" placeholder="Search all videos…" value="${esc(q)}"><button class="btn" id="rescan">Rescan</button><button class="who" id="me" title="Your name">${initial(store.get('name', 'Dev'))}</button>`) +
    `<div class="lib"><nav class="side"><a href="#/" class="${sel.recent ? 'on' : ''}">Recent</a><a href="#/open" class="${sel.open ? 'on' : ''}">Needs changes<span class="n ${openN ? 'hot' : ''}">${openN}</span></a><h6>Projects</h6>` +
    plist.map(([k, a, , o]) => `<a href="#/p/${encodeURIComponent(k)}" class="${sel.project === k ? 'on' : ''}" title="${esc(k)}"><span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(k)}</span><span class="n ${o ? 'hot' : ''}">${o || a.length}</span></a>`).join('') +
    `</nav><div class="main" id="main"></div></div>`;
  const main = $('#main');
  const draw = (q) => {
    if (q) {
      const ql = q.toLowerCase(), r = LIB.filter(v => v.rel.toLowerCase().includes(ql)).sort((a, b) => b.mtime - a.mtime).slice(0, 200);
      main.innerHTML = `<h2>Search</h2><div class="sub">${r.length} result${r.length === 1 ? '' : 's'} for “${esc(q)}”</div><div class="grid">${r.map(card).join('')}</div>`; return;
    }
    if (sel.recent) {
      const r = [...LIB].sort((a, b) => b.mtime - a.mtime).slice(0, 48);
      main.innerHTML = `<h2>Recent</h2><div class="sub">Newest videos across every project</div><div class="grid">${r.map(card).join('')}</div>`;
    } else if (sel.open) {
      const r = LIB.filter(v => v.open).sort((a, b) => b.mtime - a.mtime);
      main.innerHTML = `<h2>Needs changes</h2><div class="sub">Videos with open comments</div>` + (r.length ? `<div class="grid">${r.map(card).join('')}</div>` : `<div class="empty">No open comments. Nice.</div>`);
    } else {
      const a = projects[sel.project] || []; const fol = {}; for (const v of a) (fol[v.folder] ||= []).push(v);
      const fl = Object.entries(fol).map(([k, x]) => [k, x.sort((p, q) => q.mtime - p.mtime)]).sort((p, q) => q[1][0].mtime - p[1][0].mtime);
      main.innerHTML = `<h2>${esc(sel.project)}</h2><div class="sub">${a.length} videos</div>` + fl.map(([k, x]) => `<div class="sec"><h3>${esc(k || 'Project root')}</h3><span>${x.length}</span></div><div class="grid">${x.map(card).join('')}</div>`).join('');
    }
  };
  draw(q);
  main.addEventListener('click', e => { const c = e.target.closest('.card'); if (c) location.hash = '#/v/' + c.dataset.id; });
  const se = $('.search'); se.addEventListener('input', () => draw(se.value.trim()));
  $('#rescan').onclick = async () => { await loadLib(true); renderLib(sel, se.value.trim()); toast('Library rescanned'); };
  $('#me').onclick = askName;
}
function askName() { const n = prompt('Your name on comments:', store.get('name', 'Dev')); if (n && n.trim()) { store.set('name', n.trim()); location.reload(); } }

// ================= review =================
let video, cv, ctx, pv, raf, es;
function teardownPlayer() { if (video) { video.pause(); video.removeAttribute('src'); video.load(); } video = null; cancelAnimationFrame(raf); document.onkeydown = null; window.onresize = null; }

async function openVideo(id, qs) {
  let d; try { d = await api('/api/video/' + id); } catch { $('#app').innerHTML = topbar('') + '<div class="empty">Video not found. <a href="#/">Back to library</a></div>'; return; }
  const same = S.v && S.v.id === id && video;
  S.v = d; S.fps = d.meta?.fps || 25; S.dur = d.meta?.duration || 0;
  if (same) { renderComments(); return; }
  teardownPlayer(); Object.assign(S, { sel: qs.get('c') || null, shapes: [], atts: [], rIn: null, rOut: null, tool: null, editing: null });
  const vers = d.versions.length > 1 ? `<select class="btn" id="ver">${d.versions.map(x => `<option value="${x.id}" ${x.id === d.id ? 'selected' : ''}>v${x.n} · ${esc(x.name)}</option>`).join('')}</select>` : '';
  $('#app').innerHTML = topbar(`<div class="crumbs"><a href="#/p/${encodeURIComponent(d.project)}">${esc(d.project)}</a>${d.folder ? ' / <span>' + esc(d.folder) + '</span>' : ''} / <b>${esc(d.name)}</b></div><div class="sp"></div>${vers}
    <button class="btn ghost" id="keysb" title="Shortcuts">?</button><button class="btn primary" id="send">Send to Claude</button><button class="who" id="me">${initial(store.get('name', 'Dev'))}</button>`) +
  `<div class="rv"><div class="pl"><div class="stage" id="stage"><div class="vw" id="vw"><video id="v" preload="auto" playsinline></video><canvas id="cv"></canvas>${d.proxyReady ? '' : '<div class="prep" id="prep">Making a playable preview of this file…</div>'}</div></div>
    <div class="bar"><div class="tl" id="tl"><div class="track"></div><div class="fill" id="fill"></div><div id="mks"></div><div class="rng" id="rng" hidden></div><div class="head" id="head"></div><div class="hov" id="hov" hidden><canvas id="pvc" width="96" height="96"></canvas><span id="hovt"></span></div></div>
    <div class="ctr"><button class="ib" id="pp" title="Play (Space)">${I.play}</button><button class="ib" id="fb" title="Back 1 frame (←)">${I.prev}</button><button class="ib" id="ff" title="Forward 1 frame (→)">${I.next}</button>
    <div class="tc" id="tc" title="Click to switch timecode / frames / seconds"></div><div class="sp"></div>
    <button class="ib" id="rgb" title="Mark a range for the next comment (I / O)">${I.range}</button>
    <button class="ib ${S.loop ? 'on' : ''}" id="lp" title="Loop">${I.loop}</button>
    <select class="btn" id="spd" title="Speed">${[0.25, 0.5, 1, 1.5, 2].map(r => `<option ${r === 1 ? 'selected' : ''} value="${r}">${r}×</option>`).join('')}</select>
    <button class="ib" id="mu">${I.vol}</button><input class="vol" id="vo" type="range" min="0" max="1" step="0.02" value="${store.get('vol', 1)}"><button class="ib" id="fs" title="Fullscreen (F)">${I.full}</button></div></div></div>
    <aside class="cp"><div class="cph"><button class="tab" data-f="all">All</button><button class="tab" data-f="open">Open</button><button class="tab" data-f="done">Done</button><div class="sp"></div><span class="hint" id="cnt"></span></div>
    <div class="list" id="list"></div>
    <div class="cmp" id="cmp"><div class="row"><span class="tcb" id="ctc"></span><span class="hint" id="crng"></span><div class="sp"></div>
      ${['pen', 'arrow', 'rect', 'ell'].map(t => `<button class="ib" data-tool="${t}" title="${{ pen: 'Draw', arrow: 'Arrow', rect: 'Box', ell: 'Circle' }[t]}">${I[t]}</button>`).join('')}
      <button class="ib" id="und" title="Undo drawing">${I.undo}</button></div>
      <div class="row" id="sws" style="margin-top:6px">${COLORS.map(c => `<span class="sw ${c === S.color ? 'on' : ''}" data-c="${c}" style="background:${c}"></span>`).join('')}<div class="sp"></div><span class="hint" id="dn"></span></div>
      <textarea id="ta" placeholder="Leave a note at this frame…  (drop or paste files to attach)"></textarea>
      <div class="att" id="catt" style="margin:0 0 8px"></div>
      <div class="row"><button class="ib" id="atb" title="Attach files">${I.clip}</button><input type="file" id="fi" multiple hidden><span class="hint"><span class="kbd">⌘↵</span> to post</span><div class="sp"></div><button class="btn" id="cancel" hidden>Cancel</button><button class="btn primary" id="post">Comment</button></div></div>
    </aside></div>`;
  video = $('#v'); cv = $('#cv'); ctx = cv.getContext('2d');
  video.src = '/media/' + id; video.volume = store.get('vol', 1);
  video.addEventListener('loadedmetadata', () => { if (!S.dur || !isFinite(S.dur)) S.dur = video.duration; layout(); renderMarkers(); const t = qs.get('t'); const c = S.v.doc.comments.find(x => x.id === S.sel); if (c) seekTime(c.t); else if (t) seekTime(+t); });
  video.addEventListener('play', () => { $('#pp').innerHTML = I.pause; if (S.tool) setTool(null); });
  video.addEventListener('pause', () => { $('#pp').innerHTML = I.play; tick(); });
  video.addEventListener('seeked', () => { tick(); redraw(); });
  video.addEventListener('ended', () => { if (S.loop) { video.currentTime = 0; video.play(); } });
  bindPlayer(); bindComposer(); renderComments(); layout(); loop();
  $('#send').onclick = sendToClaude; $('#me').onclick = askName; $('#keysb').onclick = showKeys;
  if ($('#ver')) $('#ver').onchange = e => location.hash = '#/v/' + e.target.value;
}

// ---------- layout / drawing ----------
function layout() {
  const st = $('#stage'), vw = $('#vw'); if (!st || !video) return;
  const W = st.clientWidth - 40, H = st.clientHeight - 32;
  const ar = (S.v.meta?.w && S.v.meta?.h) ? S.v.meta.w / S.v.meta.h : (video.videoWidth / video.videoHeight || 9 / 16);
  let w = W, hh = W / ar; if (hh > H) { hh = H; w = H * ar; }
  vw.style.width = w + 'px'; vw.style.height = hh + 'px';
  const dpr = devicePixelRatio || 1; cv.width = Math.round(w * dpr); cv.height = Math.round(hh * dpr); redraw();
}
function shapePath(c, s, W, H) {
  const p = s.pts.map(([x, y]) => [x * W, y * H]); const lw = Math.max(2, s.size * H);
  c.strokeStyle = s.color; c.fillStyle = s.color; c.lineWidth = lw; c.lineCap = 'round'; c.lineJoin = 'round';
  c.shadowColor = 'rgba(0,0,0,.55)'; c.shadowBlur = lw * 1.2;
  if (s.tool === 'pen') { c.beginPath(); p.forEach(([x, y], i) => i ? c.lineTo(x, y) : c.moveTo(x, y)); c.stroke(); }
  else if (s.tool === 'arrow' && p.length > 1) {
    const [a, b] = [p[0], p[p.length - 1]], ang = Math.atan2(b[1] - a[1], b[0] - a[0]), hl = lw * 4.5;
    c.beginPath(); c.moveTo(...a); c.lineTo(b[0] - Math.cos(ang) * hl * .6, b[1] - Math.sin(ang) * hl * .6); c.stroke();
    c.beginPath(); c.moveTo(...b); c.lineTo(b[0] - hl * Math.cos(ang - .45), b[1] - hl * Math.sin(ang - .45)); c.lineTo(b[0] - hl * Math.cos(ang + .45), b[1] - hl * Math.sin(ang + .45)); c.closePath(); c.fill();
  } else if (s.tool === 'rect' && p.length > 1) { const [a, b] = [p[0], p[p.length - 1]]; c.strokeRect(a[0], a[1], b[0] - a[0], b[1] - a[1]); }
  else if (s.tool === 'ell' && p.length > 1) { const [a, b] = [p[0], p[p.length - 1]]; c.beginPath(); c.ellipse((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, Math.abs(b[0] - a[0]) / 2, Math.abs(b[1] - a[1]) / 2, 0, 0, Math.PI * 2); c.stroke(); }
  else if (s.tool === 'pin') {
    const [x, y] = p[0], r = H * 0.022; c.shadowBlur = 8; c.beginPath(); c.arc(x, y - r * 1.6, r, Math.PI * 0.85, Math.PI * 0.15); c.lineTo(x, y); c.closePath(); c.fill();
    c.fillStyle = '#111'; c.beginPath(); c.arc(x, y - r * 1.6, r * 0.42, 0, Math.PI * 2); c.fill();
  }
  c.shadowBlur = 0;
}
function shownShapes() {
  if (S.shapes.length) return S.shapes;
  const c = S.v?.doc.comments.find(x => x.id === S.sel);
  if (c?.drawing && video?.paused && Math.abs(curFrame() - c.frame) <= 0) return c.drawing.shapes;
  return [];
}
function redraw() { if (!ctx) return; ctx.clearRect(0, 0, cv.width, cv.height); for (const s of shownShapes()) shapePath(ctx, s, cv.width, cv.height); }

// ---------- time ----------
const curFrame = () => Math.floor((video?.currentTime || 0) * S.fps + 1e-4);
const maxFrame = () => Math.max(0, Math.floor(S.dur * S.fps) - 1);
function seekFrame(f) { f = Math.max(0, Math.min(maxFrame(), f)); video.currentTime = (f + 0.5) / S.fps; }
function seekTime(t) { seekFrame(Math.floor(t * S.fps + 1e-4)); }
function fmt(f, mode = S.tcMode) {
  const fps = Math.round(S.fps);
  if (mode === 'f') return 'f ' + f;
  if (mode === 's') return (f / S.fps).toFixed(2) + 's';
  const s = Math.floor(f / fps), ff = f % fps; return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}:${String(ff).padStart(2, '0')}`;
}
function tick() {
  if (!video) return; const f = curFrame(), t = video.currentTime, D = S.dur || video.duration || 1;
  $('#tc').innerHTML = `${fmt(f)} <small>/ ${fmt(maxFrame())}</small>`;
  const pc = Math.min(100, t / D * 100); $('#fill').style.width = pc + '%'; $('#head').style.left = pc + '%';
  if (!S.editing) $('#ctc').textContent = S.rIn != null ? fmt(S.rIn) + (S.rOut != null ? ' → ' + fmt(S.rOut) : ' → …') : fmt(f);
  const rg = $('#rng'); if (S.rIn != null) { const a = S.rIn / S.fps / D * 100, b = ((S.rOut ?? f) / S.fps) / D * 100; rg.hidden = false; rg.style.left = Math.min(a, b) + '%'; rg.style.width = Math.abs(b - a) + '%'; } else rg.hidden = true;
  if (S.loop && S.rIn != null && S.rOut != null && !video.paused && f >= S.rOut) seekFrame(S.rIn);
}
function loop() { tick(); if (!video?.paused) redraw(); raf = requestAnimationFrame(loop); }

// ---------- player controls ----------
function bindPlayer() {
  const tl = $('#tl'), hov = $('#hov'), pvc = $('#pvc').getContext('2d');
  pv = document.createElement('video'); pv.src = video.src; pv.muted = true; pv.preload = 'auto';
  pv.addEventListener('seeked', () => { const ar = pv.videoWidth / pv.videoHeight || 1, W = ar >= 1 ? 120 : 68, H = Math.round(W / ar); $('#pvc').width = W; $('#pvc').height = H; pvc.drawImage(pv, 0, 0, W, H); });
  const tAt = e => { const r = tl.getBoundingClientRect(); return Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * (S.dur || video.duration); };
  let drag = false, pvT = 0;
  tl.addEventListener('pointerdown', e => { if (e.target.closest('.mk')) return; drag = true; tl.setPointerCapture(e.pointerId); video.pause(); seekTime(tAt(e)); });
  tl.addEventListener('pointermove', e => {
    const t = tAt(e), r = tl.getBoundingClientRect(); hov.hidden = false; hov.style.left = (e.clientX - r.left) + 'px'; $('#hovt').textContent = fmt(Math.floor(t * S.fps));
    if (drag) seekTime(t); else if (Date.now() - pvT > 90) { pvT = Date.now(); pv.currentTime = t; }
  });
  tl.addEventListener('pointerup', () => drag = false); tl.addEventListener('pointerleave', () => { hov.hidden = true; });
  $('#pp').onclick = () => video.paused ? video.play() : video.pause();
  $('#fb').onclick = () => { video.pause(); seekFrame(curFrame() - 1); };
  $('#ff').onclick = () => { video.pause(); seekFrame(curFrame() + 1); };
  $('#tc').onclick = () => { S.tcMode = { tc: 'f', f: 's', s: 'tc' }[S.tcMode]; store.set('tc', S.tcMode); renderComments(); };
  $('#lp').onclick = e => { S.loop = !S.loop; e.currentTarget.classList.toggle('on', S.loop); };
  $('#spd').onchange = e => video.playbackRate = +e.target.value;
  $('#mu').onclick = () => { video.muted = !video.muted; $('#mu').innerHTML = video.muted ? I.mute : I.vol; };
  $('#vo').oninput = e => { video.volume = +e.target.value; store.set('vol', video.volume); };
  $('#fs').onclick = () => document.fullscreenElement ? document.exitFullscreen() : $('.pl').requestFullscreen();
  $('#rgb').onclick = markRange;
  video.addEventListener('click', () => { if (!S.tool) video.paused ? video.play() : video.pause(); });
  window.onresize = layout; document.addEventListener('fullscreenchange', () => setTimeout(layout, 50));
  // drawing
  let cur = null; const pt = e => { const r = cv.getBoundingClientRect(); return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height]; };
  cv.addEventListener('pointerdown', e => { if (!S.tool) return; cv.setPointerCapture(e.pointerId); cur = { tool: S.tool, color: S.color, size: 0.006, pts: [pt(e)] }; S.shapes.push(cur); redraw(); drawNote(); });
  cv.addEventListener('pointermove', e => { if (!cur) return; const p = pt(e); if (cur.tool === 'pen') cur.pts.push(p); else cur.pts[1] = p; redraw(); });
  cv.addEventListener('pointerup', () => { if (cur && cur.pts.length < 2 && cur.tool !== 'pen') S.shapes.pop(); cur = null; redraw(); drawNote(); });
  // drop files on the frame: attach + pin at the drop point
  const st = $('#stage');
  st.addEventListener('dragover', e => { e.preventDefault(); st.classList.add('drop'); });
  st.addEventListener('dragleave', () => st.classList.remove('drop'));
  st.addEventListener('drop', e => {
    e.preventDefault(); st.classList.remove('drop'); if (!e.dataTransfer.files.length) return; video.pause();
    const r = cv.getBoundingClientRect(), x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
    if (x >= 0 && x <= 1 && y >= 0 && y <= 1) { S.shapes.push({ tool: 'pin', color: S.color, size: 0.006, pts: [[x, y]] }); redraw(); drawNote(); }
    uploadFiles(e.dataTransfer.files); $('#ta').focus();
  });
  document.onkeydown = onKey;
}
function markRange() {
  const f = curFrame();
  if (S.rIn == null || S.rOut != null) { S.rIn = f; S.rOut = null; toast('Range start set. Move to the end and press O (or the range button again).'); }
  else { S.rOut = f; if (S.rOut < S.rIn) [S.rIn, S.rOut] = [S.rOut, S.rIn]; }
  tick(); $('#rgb').classList.toggle('on', S.rIn != null);
}
function clearRange() { S.rIn = S.rOut = null; $('#rgb')?.classList.remove('on'); tick(); }
function onKey(e) {
  const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName);
  if (typing) { if (e.key === 'Escape') document.activeElement.blur(); return; }
  const k = e.key;
  if (k === ' ' || k === 'k' || k === 'K') { e.preventDefault(); video.paused ? video.play() : video.pause(); }
  else if (k === 'ArrowLeft') { e.preventDefault(); video.pause(); seekFrame(curFrame() - (e.shiftKey ? Math.round(S.fps) : 1)); }
  else if (k === 'ArrowRight') { e.preventDefault(); video.pause(); seekFrame(curFrame() + (e.shiftKey ? Math.round(S.fps) : 1)); }
  else if (k === ',') { video.pause(); seekFrame(curFrame() - 1); } else if (k === '.') { video.pause(); seekFrame(curFrame() + 1); }
  else if (k === 'j' || k === 'J') { video.pause(); seekTime(Math.max(0, video.currentTime - 2)); }
  else if (k === 'l' || k === 'L') { video.playbackRate = video.paused ? 1 : Math.min(4, video.playbackRate * 2); video.play(); $('#spd').value = String(video.playbackRate); }
  else if (k === 'i' || k === 'I') { S.rIn = curFrame(); if (S.rOut != null && S.rOut < S.rIn) S.rOut = null; tick(); $('#rgb').classList.add('on'); }
  else if (k === 'o' || k === 'O') { if (S.rIn == null) S.rIn = 0; S.rOut = Math.max(S.rIn, curFrame()); tick(); $('#rgb').classList.add('on'); }
  else if (k === 'Escape') { if (S.tool) setTool(null); else if (S.rIn != null) clearRange(); else { S.sel = null; renderComments(); redraw(); } }
  else if (k === 'c' || k === 'C' || k === 'Enter') { e.preventDefault(); video.pause(); $('#ta').focus(); }
  else if (k === 'd' || k === 'D') setTool(S.tool ? null : 'pen');
  else if (k === 'm' || k === 'M') $('#mu').click();
  else if (k === 'f' || k === 'F') $('#fs').click();
  else if (k === 'Home') seekFrame(0); else if (k === 'End') seekFrame(maxFrame());
  else if ((e.metaKey || e.ctrlKey) && (k === 'z' || k === 'Z')) { S.shapes.pop(); redraw(); drawNote(); }
  else if (k === 'ArrowUp' || k === 'ArrowDown') { e.preventDefault(); jumpComment(k === 'ArrowDown' ? 1 : -1); }
  else if (k === '?') showKeys();
}
function jumpComment(d) {
  const cs = visibleComments(); if (!cs.length) return; const f = curFrame();
  const c = d > 0 ? cs.find(x => x.frame > f) || cs[0] : [...cs].reverse().find(x => x.frame < f) || cs[cs.length - 1]; selectComment(c.id);
}
function showKeys() {
  const rows = [['Space / K', 'Play / pause'], ['← →', '1 frame (Shift: 1 second)'], [', .', '1 frame'], ['J / L', 'Back 2 s / faster'], ['I / O', 'Range in / out'], ['C or Enter', 'Write a comment'], ['D', 'Draw on the frame'],
    ['⌘Z', 'Undo drawing'], ['↑ ↓', 'Previous / next comment'], ['M / F', 'Mute / fullscreen'], ['Esc', 'Stop drawing / clear range'], ['⌘↵', 'Post comment'], ['Drop a file on the video', 'Attach it, pinned at that spot']];
  const el = h(`<div class="keys"><div><h3 style="margin-top:0">Shortcuts</h3><table>${rows.map(([a, b]) => `<tr><td><span class="kbd">${a}</span></td><td>${b}</td></tr>`).join('')}</table></div></div>`);
  el.onclick = () => el.remove(); document.body.append(el);
}

// ---------- composer ----------
function setTool(t) {
  S.tool = t; document.querySelectorAll('[data-tool]').forEach(b => b.classList.toggle('on', b.dataset.tool === t)); $('#vw').classList.toggle('draw', !!t);
  if (t) { video.pause(); if (S.sel) { S.sel = null; renderComments(); } } redraw();
}
function drawNote() { $('#dn').textContent = S.shapes.length ? `${S.shapes.length} mark${S.shapes.length > 1 ? 's' : ''} on this frame` : ''; }
function bindComposer() {
  document.querySelectorAll('.tab').forEach(b => { b.classList.toggle('on', b.dataset.f === S.filter); b.onclick = () => { S.filter = b.dataset.f; store.set('filter', S.filter); document.querySelectorAll('.tab').forEach(x => x.classList.toggle('on', x === b)); renderComments(); }; });
  document.querySelectorAll('[data-tool]').forEach(b => b.onclick = () => setTool(S.tool === b.dataset.tool ? null : b.dataset.tool));
  document.querySelectorAll('.sw').forEach(s => s.onclick = () => { S.color = s.dataset.c; store.set('color', S.color); document.querySelectorAll('.sw').forEach(x => x.classList.toggle('on', x === s)); });
  $('#und').onclick = () => { S.shapes.pop(); redraw(); drawNote(); };
  const ta = $('#ta'), cmp = $('#cmp');
  ta.addEventListener('focus', () => video.pause());
  ta.addEventListener('keydown', e => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); post(); } });
  ta.addEventListener('paste', e => { const fs = [...e.clipboardData.files]; if (fs.length) { e.preventDefault(); uploadFiles(fs); } });
  cmp.addEventListener('dragover', e => { e.preventDefault(); cmp.classList.add('drop'); }); cmp.addEventListener('dragleave', () => cmp.classList.remove('drop'));
  cmp.addEventListener('drop', e => { e.preventDefault(); cmp.classList.remove('drop'); uploadFiles(e.dataTransfer.files); });
  $('#atb').onclick = () => $('#fi').click(); $('#fi').onchange = e => { uploadFiles(e.target.files); e.target.value = ''; };
  $('#post').onclick = post; $('#cancel').onclick = cancelEdit;
}
async function uploadFiles(files) {
  for (const f of files) {
    const tmp = { id: 'up' + Math.random(), name: f.name, type: f.type, uploading: true, url: URL.createObjectURL(f) }; S.atts.push(tmp); renderAtts();
    try { const r = await fetch('/api/upload', { method: 'POST', headers: { 'x-name': encodeURIComponent(f.name || 'pasted.png'), 'Content-Type': f.type || 'application/octet-stream' }, body: f }).then(r => r.json()); Object.assign(tmp, r, { uploading: false }); }
    catch { S.atts = S.atts.filter(a => a !== tmp); toast('Upload failed: ' + f.name); }
    renderAtts();
  }
}
const isImg = a => /^image\//.test(a.type) || /\.(png|jpe?g|gif|webp|svg)$/i.test(a.name);
const isVid = a => /^video\//.test(a.type) || /\.(mp4|mov|m4v|webm)$/i.test(a.name);
function attHtml(list, removable) {
  return list.map((a, i) => isImg(a) || isVid(a)
    ? `<div class="a" data-open="${i}" title="${esc(a.name)}">${isImg(a) ? `<img src="${a.url}">` : `<video src="${a.url}#t=0.1" muted></video>`}${removable ? `<button class="x" data-rm="${i}">×</button>` : ''}</div>`
    : `<a class="f" ${removable ? '' : `href="${a.url}" target="_blank"`} title="${esc(a.name)}">${I.file}<span>${esc(a.name)}</span>${removable ? `<button data-rm="${i}">×</button>` : ''}</a>`).join('');
}
function renderAtts() {
  const el = $('#catt'); el.innerHTML = attHtml(S.atts, true);
  el.querySelectorAll('[data-rm]').forEach(b => b.onclick = e => { e.stopPropagation(); S.atts.splice(+b.dataset.rm, 1); renderAtts(); });
  el.querySelectorAll('[data-open]').forEach(b => b.onclick = () => lightbox(S.atts[+b.dataset.open]));
}
function snapshot() {
  const W0 = video.videoWidth, H0 = video.videoHeight; if (!W0) return null; const k = Math.min(1, 1920 / Math.max(W0, H0));
  const W = Math.round(W0 * k), H = Math.round(H0 * k); const c = document.createElement('canvas'); c.width = W; c.height = H; const x = c.getContext('2d');
  try { x.drawImage(video, 0, 0, W, H); for (const s of S.shapes) shapePath(x, s, W, H); return c.toDataURL('image/jpeg', 0.86); } catch { return null; }
}
async function post() {
  const text = $('#ta').value.trim();
  if (S.editing) { await api(`/api/video/${S.v.id}/comments/${S.editing}`, { method: 'PATCH', body: JSON.stringify({ text }) }); cancelEdit(); return reloadDoc(); }
  if (!text && !S.shapes.length && !S.atts.length) { $('#ta').focus(); return; }
  if (S.atts.some(a => a.uploading)) return toast('Wait for the upload to finish');
  video.pause();
  const f = S.rIn != null ? S.rIn : curFrame(); if (S.rIn != null) seekFrame(f);
  if (S.rIn != null) await new Promise(r => video.addEventListener('seeked', r, { once: true }));
  const body = { author: store.get('name', 'Dev'), text, t: f / S.fps, frame: f, fps: S.fps, tOut: S.rOut != null ? S.rOut / S.fps : null, frameOut: S.rOut,
    drawing: S.shapes.length ? { shapes: S.shapes } : null, attachments: S.atts.map(({ id, name, type, size, url }) => ({ id, name, type, size, url })), snapshot: snapshot() };
  const c = await api(`/api/video/${S.v.id}/comments`, { method: 'POST', body: JSON.stringify(body) });
  $('#ta').value = ''; S.shapes = []; S.atts = []; renderAtts(); drawNote(); clearRange(); setTool(null); S.sel = c.id;
  await reloadDoc(); toast('Comment added at ' + fmt(f));
}
function cancelEdit() { S.editing = null; $('#ta').value = ''; $('#cancel').hidden = true; $('#post').textContent = 'Comment'; tick(); }
async function reloadDoc() { const d = await api('/api/video/' + S.v.id); S.v.doc = d.doc; renderComments(); redraw(); }

// ---------- comments list ----------
function visibleComments() {
  return S.v.doc.comments.filter(c => S.filter === 'all' || (S.filter === 'open' ? !c.done : c.done)).sort((a, b) => a.frame - b.frame || a.created - b.created);
}
function renderMarkers() {
  const D = S.dur || video?.duration; if (!D) return; const all = [...S.v.doc.comments].sort((a, b) => a.frame - b.frame);
  $('#mks').innerHTML = all.map((c, i) => `${c.frameOut != null ? `<div class="mkr" style="left:${c.t / D * 100}%;width:${(c.tOut - c.t) / D * 100}%"></div>` : ''}<button class="mk ${whoCls(c.author)} ${c.done ? 'done' : ''} ${c.id === S.sel ? 'sel' : ''}" data-id="${c.id}" style="left:${c.t / D * 100}%" title="${esc(c.author)}: ${esc(c.text.slice(0, 80))}">${i + 1}</button>`).join('');
  $('#mks').querySelectorAll('.mk').forEach(b => b.onclick = e => { e.stopPropagation(); selectComment(b.dataset.id); });
}
function renderComments() {
  if (!$('#list')) return; const all = [...S.v.doc.comments].sort((a, b) => a.frame - b.frame || a.created - b.created); const num = new Map(all.map((c, i) => [c.id, i + 1]));
  const cs = visibleComments(), open = all.filter(c => !c.done).length;
  $('#cnt').textContent = `${open} open · ${all.length} total`;
  $('#list').innerHTML = cs.length ? cs.map(c => `<div class="cm ${c.id === S.sel ? 'sel' : ''} ${c.done ? 'done' : ''}" data-id="${c.id}">
    <div class="cmh"><span class="who ${whoCls(c.author)}">${initial(c.author)}</span><b>${esc(c.author)}</b><span class="tcb" data-seek>${fmt(c.frame)}${c.frameOut != null ? ' → ' + fmt(c.frameOut) : ''}</span><span class="ago">${ago(c.created)}</span>
    <span class="num">#${num.get(c.id)}</span><button class="chk ${c.done ? 'on' : ''}" data-done title="${c.done ? 'Reopen' : 'Mark done'}">${c.done ? I.check : ''}</button></div>
    ${c.text ? `<div class="tx">${linkify(esc(c.text))}</div>` : ''}
    ${c.drawing ? `<div class="tags"><span>${I.draw} ${c.drawing.shapes.length} mark${c.drawing.shapes.length > 1 ? 's' : ''} on frame</span></div>` : ''}
    ${c.attachments?.length ? `<div class="att" data-att="${c.id}">${attHtml(c.attachments)}</div>` : ''}
    ${c.replies?.length ? `<div class="reps">${c.replies.map(r => `<div class="rep"><div class="cmh"><span class="who ${whoCls(r.author)}">${initial(r.author)}</span><b>${esc(r.author)}</b><span class="ago">${ago(r.created)}</span><button class="num" data-delrep="${r.id}" title="Delete reply">×</button></div><div class="tx">${linkify(esc(r.text))}</div>${r.attachments?.length ? `<div class="att">${attHtml(r.attachments)}</div>` : ''}</div>`).join('')}</div>` : ''}
    <div class="acts"><button data-reply>Reply</button>${c.author === store.get('name', 'Dev') ? '<button data-edit>Edit</button>' : ''}<button data-del>Delete</button></div>
  </div>`).join('') : `<div class="empty">${S.v.doc.comments.length ? 'Nothing here with this filter.' : 'No comments yet.<br>Pause on a frame and write what to change.'}</div>`;
  $('#list').querySelectorAll('.cm').forEach(el => {
    const id = el.dataset.id, c = S.v.doc.comments.find(x => x.id === id);
    el.onclick = e => { if (e.target.closest('button,a,input,.a')) return; selectComment(id); };
    el.querySelector('[data-done]').onclick = async () => { await api(`/api/video/${S.v.id}/comments/${id}`, { method: 'PATCH', body: JSON.stringify({ done: !c.done }) }); reloadDoc(); };
    el.querySelector('[data-del]').onclick = async () => { if (!confirm('Delete this comment?')) return; await api(`/api/video/${S.v.id}/comments/${id}`, { method: 'DELETE' }); if (S.sel === id) S.sel = null; reloadDoc(); };
    el.querySelector('[data-edit]')?.addEventListener('click', () => { S.editing = id; $('#ta').value = c.text; $('#ta').focus(); $('#cancel').hidden = false; $('#post').textContent = 'Save'; $('#ctc').textContent = 'Editing #' + num.get(id); });
    el.querySelectorAll('[data-delrep]').forEach(b => b.onclick = async () => { await api(`/api/video/${S.v.id}/comments/${id}?reply=${b.dataset.delrep}`, { method: 'DELETE' }); reloadDoc(); });
    el.querySelector('[data-reply]').onclick = () => {
      if (el.querySelector('.ri')) return; const ri = h(`<div class="ri"><input placeholder="Reply…"><button class="btn primary">Reply</button></div>`); el.append(ri); const inp = ri.querySelector('input'); inp.focus();
      const go = async () => { if (!inp.value.trim()) return; await api(`/api/video/${S.v.id}/comments/${id}/replies`, { method: 'POST', body: JSON.stringify({ author: store.get('name', 'Dev'), text: inp.value.trim() }) }); reloadDoc(); };
      ri.querySelector('button').onclick = go; inp.onkeydown = e => { if (e.key === 'Enter') go(); if (e.key === 'Escape') ri.remove(); };
    };
    el.querySelectorAll('[data-att] .a').forEach(a => a.onclick = () => lightbox(c.attachments[+a.dataset.open]));
    el.querySelectorAll('.rep').forEach((re, ri) => re.querySelectorAll('.att .a').forEach(a => a.onclick = () => lightbox(c.replies[ri].attachments[+a.dataset.open])));
  });
  renderMarkers();
  const sel = $('#list .cm.sel'); if (sel && !renderComments.noScroll) sel.scrollIntoView({ block: 'nearest' });
}
const linkify = s => s.replace(/(https?:\/\/[^\s<]+)/g, '<a href="$1" target="_blank">$1</a>');
function selectComment(id) {
  const c = S.v.doc.comments.find(x => x.id === id); if (!c) return;
  S.sel = id; S.shapes = []; if (S.tool) setTool(null); video.pause(); seekFrame(c.frame);
  if (c.frameOut != null) { S.rIn = null; }
  history.replaceState(null, '', `#/v/${S.v.id}?c=${id}`); renderComments(); redraw();
}
function lightbox(a) {
  const lb = $('#lightbox'); lb.innerHTML = `<div>${isImg(a) ? `<img src="${a.url}">` : isVid(a) ? `<video src="${a.url}" controls autoplay></video>` : ''}<div class="cap">${esc(a.name)} · <a href="${a.url}" target="_blank">open</a></div></div>`;
  if (!isImg(a) && !isVid(a)) return window.open(a.url, '_blank');
  lb.hidden = false; lb.onclick = e => { if (e.target === lb) { lb.hidden = true; lb.innerHTML = ''; } };
}
async function sendToClaude() {
  const open = S.v.doc.comments.filter(c => !c.done).length;
  await api('/api/send', { method: 'POST', body: JSON.stringify({ vid: S.v.id, rel: S.v.rel }) });
  const msg = `I left ${open} note${open === 1 ? '' : 's'} on ${S.v.rel} in DGM Review. Read them and make the changes.`;
  try { await navigator.clipboard.writeText(msg); toast('Copied. Paste it to Claude.'); } catch { prompt('Copy this to Claude:', msg); }
}

// ================= live updates =================
function live() {
  es = new EventSource('/api/events');
  es.onmessage = async e => {
    const m = JSON.parse(e.data);
    if (m.type === 'comments') {
      if (S.v && video && (m.vid === '*' || m.vid === S.v.id)) { const d = await api('/api/video/' + S.v.id); S.v.doc = d.doc; renderComments.noScroll = true; renderComments(); renderComments.noScroll = false; redraw(); }
      if (!video) { const i = LIB.length; if (i) { LIB = await api('/api/library'); } }
    }
    if (m.type === 'proxy' && S.v && m.vid === S.v.id) { const t = video.currentTime; video.src = '/media/' + S.v.id + '?p=' + Date.now(); video.currentTime = t; $('#prep')?.remove(); }
  };
}
live(); route();
