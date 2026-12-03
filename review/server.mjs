// DGM Review: a local Frame.io-style review room for every video under the configured roots.
// Frame-accurate comments, drawings, range notes, attachments pinned to a time, replies, done/open, versions.
// Data lives in ./data (comments/<vid>.json, files/, snaps/, thumbs/, proxy/). No npm dependencies.
import http from 'node:http';
import fs from 'node:fs';
import fsp from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import { spawn, execFile } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const APP = path.dirname(fileURLToPath(import.meta.url));
const DATA = path.join(APP, 'data');
const DIRS = ['comments', 'files', 'snaps', 'thumbs', 'proxy'].map(d => path.join(DATA, d));
DIRS.forEach(d => fs.mkdirSync(d, { recursive: true }));
const CFG_FILE = path.join(APP, 'config.json');
const CFG_PATH = path.join(APP, 'config.json');
if (!fs.existsSync(CFG_PATH)) fs.copyFileSync(path.join(APP, 'config.example.json'), CFG_PATH);   // first run
const cfg = JSON.parse(fs.readFileSync(CFG_PATH, 'utf8'));
const PORT = cfg.port || 7790;
let ROOTS = cfg.roots.map(r => path.resolve(r.replace(/^~/, process.env.HOME)));
const reloadRoots = () => { try { ROOTS = JSON.parse(fs.readFileSync(CFG_PATH, 'utf8')).roots.map(r => path.resolve(r.replace(/^~/, process.env.HOME))); } catch {} };
const SKIP = new Set(cfg.skipDirs || []);
const EXT = /\.(mp4|mov|m4v|webm|mkv)$/i;
const FFMPEG = cfg.ffmpeg || 'ffmpeg', FFPROBE = cfg.ffprobe || 'ffprobe';

const vidOf = p => crypto.createHash('sha1').update(p).digest('hex').slice(0, 12);
const readJSON = (f, d) => { try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch { return d; } };
const writeJSON = (f, o) => { const t = f + '.tmp'; fs.writeFileSync(t, JSON.stringify(o, null, 1)); fs.renameSync(t, f); };
const uid = () => crypto.randomBytes(5).toString('hex');

// ---------- library scan ----------
let LIB = { at: 0, items: [], byId: new Map() };
async function walk(dir, root, out) {
  let ents; try { ents = await fsp.readdir(dir, { withFileTypes: true }); } catch { return; }
  for (const e of ents) {
    if (e.name.startsWith('.')) continue;
    const p = path.join(dir, e.name);
    if (e.isDirectory()) { if (!SKIP.has(e.name)) await walk(p, root, out); continue; }
    if (!EXT.test(e.name)) continue;
    let st; try { st = await fsp.stat(p); } catch { continue; }
    if (st.size < 20000) continue;
    const rel = path.relative(root, p), parts = rel.split(path.sep);
    out.push({ id: vidOf(p), path: p, rel, root: path.basename(root), project: parts.length > 1 ? parts[0] : '(loose files)',
      folder: parts.slice(1, -1).join('/') || '', name: e.name, size: st.size, mtime: st.mtimeMs });
  }
}
async function scan(force) {
  if (!force && Date.now() - LIB.at < 15000) return LIB;
  reloadRoots();                                   // folders added by `review.mjs show` appear without a restart
  const out = []; for (const r of ROOTS) await walk(r, r, out);
  LIB = { at: Date.now(), items: out, byId: new Map(out.map(v => [v.id, v])) };
  queueProbes(out);
  return LIB;
}

// ---------- probe (duration / fps / size / codec) ----------
const PROBE_F = path.join(DATA, 'probe.json');
const PROBE = readJSON(PROBE_F, {});
const pkey = v => `${v.path}|${v.size}|${Math.round(v.mtime)}`;
function ffprobe(p) {
  return new Promise(res => execFile(FFPROBE, ['-v', 'error', '-print_format', 'json', '-show_streams', '-show_format', p], { maxBuffer: 1 << 22 }, (err, so) => {
    if (err) return res(null);
    try {
      const j = JSON.parse(so), vs = j.streams.find(s => s.codec_type === 'video'), as = j.streams.find(s => s.codec_type === 'audio');
      if (!vs) return res(null);
      const [n, d] = (vs.avg_frame_rate && vs.avg_frame_rate !== '0/0' ? vs.avg_frame_rate : vs.r_frame_rate).split('/').map(Number);
      let fps = d ? n / d : 25; if (Math.abs(fps - Math.round(fps)) < 0.02) fps = Math.round(fps);
      let w = vs.width, h = vs.height; const rot = Number(vs.tags?.rotate || vs.side_data_list?.find(s => s.rotation != null)?.rotation || 0);
      if (Math.abs(rot) % 180 === 90) [w, h] = [h, w];
      res({ duration: Number(j.format.duration || vs.duration || 0), fps, w, h, codec: vs.codec_name, pix: vs.pix_fmt, audio: !!as });
    } catch { res(null); }
  }));
}
async function probe(v) {
  const k = pkey(v); if (PROBE[k]) return PROBE[k];
  const r = await ffprobe(v.path); if (r) { PROBE[k] = r; saveProbeSoon(); } return r;
}
let probeTimer; const saveProbeSoon = () => { clearTimeout(probeTimer); probeTimer = setTimeout(() => writeJSON(PROBE_F, PROBE), 800); };
let probing = false;
async function queueProbes(items) {
  if (probing) return; probing = true;
  try { for (const v of [...items].sort((a, b) => b.mtime - a.mtime)) if (!PROBE[pkey(v)]) await probe(v); } finally { probing = false; }
}
const playable = m => m && ['h264', 'hevc', 'vp9', 'av1', 'vp8'].includes(m.codec) && !/422|444|10le|12le/.test(m.pix || '') || (m && m.codec === 'hevc');

// ---------- jobs: thumbs + proxies (small queue) ----------
const jobs = new Map(); let running = 0; const queue = [];
function runJob(key, args) {
  if (jobs.has(key)) return jobs.get(key);
  const pr = new Promise(res => { queue.push(() => { const c = spawn(FFMPEG, args, { stdio: 'ignore' }); c.on('close', code => { running--; next(); res(code === 0); }); }); next(); });
  jobs.set(key, pr); pr.finally(() => setTimeout(() => jobs.delete(key), 1000)); return pr;
}
function next() { while (running < 3 && queue.length) { running++; queue.shift()(); } }
async function thumb(v) {
  const f = path.join(DATA, 'thumbs', v.id + '_' + Math.round(v.mtime) + '.jpg');
  if (fs.existsSync(f)) return f;
  const m = await probe(v), ss = m ? Math.min(1.2, m.duration / 3) : 0.5;
  await runJob('t' + v.id, ['-y', '-v', 'error', '-ss', String(ss), '-i', v.path, '-frames:v', '1', '-vf', 'scale=480:-2', '-q:v', '4', f]);
  return fs.existsSync(f) ? f : null;
}
function proxyPath(v) { return path.join(DATA, 'proxy', v.id + '_' + Math.round(v.mtime) + '.mp4'); }
function makeProxy(v) {
  const f = proxyPath(v), tmp = f.replace('.mp4', '.part.mp4');
  return runJob('p' + v.id, ['-y', '-v', 'error', '-i', v.path, '-vf', 'scale=-2:min(1920\\,ih)', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20',
    '-pix_fmt', 'yuv420p', '-g', '12', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', tmp]).then(ok => { if (ok) fs.renameSync(tmp, f); return ok; });
}

// ---------- comments ----------
const cfile = vid => path.join(DATA, 'comments', vid + '.json');
const loadC = vid => readJSON(cfile(vid), { vid, comments: [] });
function saveC(vid, doc) { doc.updated = Date.now(); writeJSON(cfile(vid), doc); broadcast({ type: 'comments', vid }); }
function counts(vid) { const c = loadC(vid).comments; return { total: c.length, open: c.filter(x => !x.done).length }; }

// versions: same folder, same stem once a version token is removed
const VTOK = /[_\-\s.]*(v|ver|version|draft|rev)[_\-\s]?(\d+)([_\-\s.]*preview)?$/i;
const stem = n => n.replace(EXT, '').replace(VTOK, '').toLowerCase();
const vnum = n => { const m = n.replace(EXT, '').match(VTOK); return m ? Number(m[2]) : 0; };
function versionsOf(v) {
  return LIB.items.filter(x => path.dirname(x.path) === path.dirname(v.path) && stem(x.name) === stem(v.name))
    .sort((a, b) => vnum(a.name) - vnum(b.name) || a.mtime - b.mtime).map((x, i) => ({ id: x.id, name: x.name, n: i + 1, mtime: x.mtime }));
}

// ---------- SSE ----------
const clients = new Set();
function broadcast(o) { const s = `data: ${JSON.stringify(o)}\n\n`; for (const r of clients) r.write(s); }
let watchT; fs.watch(path.join(DATA, 'comments'), () => { clearTimeout(watchT); watchT = setTimeout(() => broadcast({ type: 'comments', vid: '*' }), 200); });

// ---------- http ----------
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp', '.mp4': 'video/mp4', '.mov': 'video/quicktime', '.m4v': 'video/mp4', '.webm': 'video/webm',
  '.mkv': 'video/x-matroska', '.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.m4a': 'audio/mp4', '.pdf': 'application/pdf', '.json': 'application/json', '.txt': 'text/plain' };
const send = (res, code, body, type = 'application/json') => { res.writeHead(code, { 'Content-Type': type, 'Cache-Control': 'no-store' }); res.end(typeof body === 'string' || Buffer.isBuffer(body) ? body : JSON.stringify(body)); };
async function body(req, limit = 2e9) { const ch = []; let n = 0; for await (const c of req) { n += c.length; if (n > limit) throw new Error('too big'); ch.push(c); } return Buffer.concat(ch); }
function streamFile(req, res, f, type) {
  let st; try { st = fs.statSync(f); } catch { return send(res, 404, { error: 'missing' }); }
  const r = req.headers.range, t = type || MIME[path.extname(f).toLowerCase()] || 'application/octet-stream';
  if (r) {
    const m = /bytes=(\d*)-(\d*)/.exec(r); let s = m[1] ? +m[1] : 0, e = m[2] ? +m[2] : st.size - 1; e = Math.min(e, st.size - 1);
    if (s > e) { res.writeHead(416, { 'Content-Range': `bytes */${st.size}` }); return res.end(); }
    res.writeHead(206, { 'Content-Type': t, 'Content-Range': `bytes ${s}-${e}/${st.size}`, 'Accept-Ranges': 'bytes', 'Content-Length': e - s + 1 });
    fs.createReadStream(f, { start: s, end: e }).pipe(res);
  } else { res.writeHead(200, { 'Content-Type': t, 'Content-Length': st.size, 'Accept-Ranges': 'bytes' }); fs.createReadStream(f).pipe(res); }
}
const getV = async id => { let v = LIB.byId.get(id); if (!v) { await scan(true); v = LIB.byId.get(id); } return v; };

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://x'), p = url.pathname, M = req.method;
  try {
    if (p === '/api/library') {
      const L = await scan(url.searchParams.get('force') === '1');
      return send(res, 200, L.items.map(v => ({ ...v, path: undefined, meta: PROBE[pkey(v)] || null, ...counts(v.id) })));
    }
    if (p === '/api/events') {
      res.writeHead(200, { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-store', Connection: 'keep-alive' }); res.write(':ok\n\n');
      clients.add(res); const k = setInterval(() => res.write(':k\n\n'), 25000); req.on('close', () => { clients.delete(res); clearInterval(k); }); return;
    }
    let m;
    if ((m = p.match(/^\/api\/video\/(\w+)$/))) {
      const v = await getV(m[1]); if (!v) return send(res, 404, { error: 'not found' });
      const meta = await probe(v), needProxy = !playable(meta), px = proxyPath(v);
      if (needProxy && !fs.existsSync(px)) makeProxy(v).then(() => broadcast({ type: 'proxy', vid: v.id }));
      return send(res, 200, { ...v, meta, needProxy, proxyReady: !needProxy || fs.existsSync(px), versions: versionsOf(v), doc: loadC(v.id) });
    }
    if ((m = p.match(/^\/media\/(\w+)/))) {
      const v = await getV(m[1]); if (!v) return send(res, 404, {});
      const meta = await probe(v); const f = !playable(meta) && fs.existsSync(proxyPath(v)) ? proxyPath(v) : v.path;
      return streamFile(req, res, f);
    }
    if ((m = p.match(/^\/thumb\/(\w+)/))) {
      const v = await getV(m[1]); const f = v && await thumb(v); if (!f) return send(res, 404, {});
      res.writeHead(200, { 'Content-Type': 'image/jpeg', 'Cache-Control': 'max-age=86400' }); return fs.createReadStream(f).pipe(res);
    }
    if ((m = p.match(/^\/(files|snaps)\/([\w.\-]+)$/))) return streamFile(req, res, path.join(DATA, m[1], m[2]));
    if (p === '/api/upload' && M === 'POST') {
      const name = decodeURIComponent(req.headers['x-name'] || 'file').replace(/[^\w.\- ]+/g, '_').slice(-80);
      const id = uid() + '-' + name.replace(/\s+/g, '_'); const buf = await body(req);
      fs.writeFileSync(path.join(DATA, 'files', id), buf);
      return send(res, 200, { id, name, type: req.headers['content-type'] || MIME[path.extname(name).toLowerCase()] || '', size: buf.length, url: '/files/' + id });
    }
    if ((m = p.match(/^\/api\/video\/(\w+)\/comments$/)) && M === 'POST') {
      const vid = m[1], b = JSON.parse(await body(req, 6e7)), doc = loadC(vid), v = await getV(vid);
      const c = { id: uid(), author: b.author || 'Dev', text: b.text || '', t: +b.t || 0, frame: b.frame | 0, tOut: b.tOut != null ? +b.tOut : null,
        frameOut: b.frameOut != null ? b.frameOut | 0 : null, fps: b.fps, drawing: b.drawing || null, attachments: b.attachments || [], done: false,
        created: Date.now(), replies: [], video: v ? v.rel : null };
      if (b.snapshot) { const f = c.id + '.jpg'; fs.writeFileSync(path.join(DATA, 'snaps', f), Buffer.from(b.snapshot.split(',')[1], 'base64')); c.snapshot = f; }
      doc.comments.push(c); saveC(vid, doc); return send(res, 200, c);
    }
    if ((m = p.match(/^\/api\/video\/(\w+)\/comments\/(\w+)(\/replies)?$/))) {
      const [, vid, cid, rep] = m, doc = loadC(vid), c = doc.comments.find(x => x.id === cid); if (!c) return send(res, 404, {});
      if (rep && M === 'POST') { const b = JSON.parse(await body(req)); const r = { id: uid(), author: b.author || 'Dev', text: b.text || '', attachments: b.attachments || [], created: Date.now() }; c.replies.push(r); saveC(vid, doc); return send(res, 200, r); }
      if (M === 'PATCH') { const b = JSON.parse(await body(req)); for (const k of ['text', 'done']) if (k in b) c[k] = b[k]; c.edited = Date.now(); saveC(vid, doc); return send(res, 200, c); }
      if (M === 'DELETE') {
        const rid = url.searchParams.get('reply');
        if (rid) c.replies = c.replies.filter(r => r.id !== rid); else doc.comments = doc.comments.filter(x => x.id !== cid);
        saveC(vid, doc); return send(res, 200, { ok: true });
      }
    }
    if (p === '/api/send' && M === 'POST') {
      const b = JSON.parse(await body(req)); const f = path.join(DATA, 'inbox.json'); const inbox = readJSON(f, []);
      inbox.push({ vid: b.vid, rel: b.rel, at: Date.now(), open: counts(b.vid).open }); writeJSON(f, inbox.slice(-50)); return send(res, 200, { ok: true });
    }
    // static UI
    const f = path.join(APP, 'ui', p === '/' ? 'index.html' : p.replace(/^\/+/, ''));
    if (!f.startsWith(path.join(APP, 'ui')) || !fs.existsSync(f)) return send(res, 404, 'not found', 'text/plain');
    return send(res, 200, fs.readFileSync(f), MIME[path.extname(f)] || 'application/octet-stream');
  } catch (e) { console.error(e); send(res, 500, { error: String(e.message || e) }); }
});
server.listen(PORT, '127.0.0.1', () => { console.log(`DGM Review on http://127.0.0.1:${PORT}`); scan(true); });
