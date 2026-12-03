#!/usr/bin/env node
// Claude's side of DGM Review. Reads and answers the review notes Dev leaves in the browser.
//   node review.mjs inbox                 videos Dev pressed "Send to Claude" on (newest first)
//   node review.mjs list                  every video with comments (open / total)
//   node review.mjs notes <vid|path|name> [--all]   open notes as markdown: time, frame, range, text,
//                                         snapshot (frame + drawing) path, attachment paths, replies
//   node review.mjs reply <vid> <cid> "text"        reply as Claude
//   node review.mjs done <vid> <cid> ["reply"]      mark fixed (optional reply)
//   node review.mjs reopen <vid> <cid>
//   node review.mjs url <vid|path|name>   link to open the video in the review room
//   node review.mjs show <file> [file…]   start the app if needed, open each draft in your browser, print links
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';
const APP = path.dirname(fileURLToPath(import.meta.url)), DATA = path.join(APP, 'data');
const CFG_PATH = path.join(APP, 'config.json');
if (!fs.existsSync(CFG_PATH)) fs.copyFileSync(path.join(APP, 'config.example.json'), CFG_PATH);   // first run
const cfg = JSON.parse(fs.readFileSync(CFG_PATH, 'utf8'));
const ROOTS = cfg.roots.map(r => path.resolve(r.replace(/^~/, process.env.HOME)));
const addRoot = dir => { const c = JSON.parse(fs.readFileSync(CFG_PATH, 'utf8')); if (!c.roots.includes(dir)) { c.roots.push(dir); fs.writeFileSync(CFG_PATH, JSON.stringify(c, null, 1)); } ROOTS.push(dir); };
const read = (f, d) => { try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch { return d; } };
const cfile = vid => path.join(DATA, 'comments', vid + '.json');
const vidOf = p => crypto.createHash('sha1').update(p).digest('hex').slice(0, 12);
const uid = () => crypto.randomBytes(5).toString('hex');
const save = (vid, doc) => { doc.updated = Date.now(); const f = cfile(vid), t = f + '.tmp'; fs.writeFileSync(t, JSON.stringify(doc, null, 1)); fs.renameSync(t, f); };
const docs = () => fs.readdirSync(path.join(DATA, 'comments')).filter(f => f.endsWith('.json')).map(f => read(path.join(DATA, 'comments', f))).filter(Boolean);
const tc = (f, fps) => { fps = Math.round(fps || 25); const s = Math.floor(f / fps); return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}:${String(f % fps).padStart(2, '0')}`; };
const relOf = d => d.comments.find(c => c.video)?.video || '?';

function resolve(q) {
  if (!q) throw new Error('give a video id, path or name');
  if (/^[0-9a-f]{12}$/.test(q)) return q;
  const abs = path.resolve(q); if (fs.existsSync(abs)) return vidOf(abs);
  for (const r of ROOTS) { const p = path.join(r, q); if (fs.existsSync(p)) return vidOf(p); }
  const hit = docs().find(d => relOf(d).toLowerCase().includes(q.toLowerCase())); if (hit) return hit.vid;
  throw new Error('no reviewed video matches ' + q);
}
const [cmd, ...a] = process.argv.slice(2);
const port = cfg.port || 7790;
if (cmd === 'inbox') {
  const ib = read(path.join(DATA, 'inbox.json'), []).reverse(); const seen = new Set();
  for (const x of ib) { if (seen.has(x.vid)) continue; seen.add(x.vid); const d = read(cfile(x.vid), { comments: [] });
    console.log(`${new Date(x.at).toLocaleString()}  ${x.vid}  ${x.rel}  (${d.comments.filter(c => !c.done).length} open)`); }
  if (!ib.length) console.log('Inbox empty.');
} else if (cmd === 'list') {
  for (const d of docs().sort((p, q) => (q.updated || 0) - (p.updated || 0))) if (d.comments.length)
    console.log(`${d.vid}  ${relOf(d)}  ${d.comments.filter(c => !c.done).length} open / ${d.comments.length}`);
} else if (cmd === 'notes') {
  const vid = resolve(a[0]), d = read(cfile(vid), { comments: [] }), all = a.includes('--all');
  const cs = [...d.comments].sort((p, q) => p.frame - q.frame || p.created - q.created);
  console.log(`# Review notes: ${relOf(d)}  (vid ${vid})\n${cs.filter(c => !c.done).length} open / ${cs.length} total · http://127.0.0.1:${port}/#/v/${vid}\n`);
  cs.forEach((c, i) => {
    if (c.done && !all) return;
    const range = c.frameOut != null ? ` → ${tc(c.frameOut, c.fps)} (${c.t.toFixed(2)}–${c.tOut.toFixed(2)} s, frames ${c.frame}–${c.frameOut})` : ` (${c.t.toFixed(2)} s, frame ${c.frame})`;
    console.log(`## #${i + 1} ${c.done ? '[done]' : '[open]'} ${tc(c.frame, c.fps)}${range} · ${c.author} · cid ${c.id}`);
    if (c.text) console.log(c.text);
    if (c.drawing) console.log(`- drawing: ${c.drawing.shapes.map(s => s.tool + (s.tool === 'pin' ? ` at (${s.pts[0].map(v => v.toFixed(2)).join(', ')})` : '')).join(', ')} (normalized 0–1 coords; see snapshot)`);
    if (c.snapshot) console.log(`- snapshot (frame + marks): ${path.join(DATA, 'snaps', c.snapshot)}`);
    for (const at of c.attachments || []) console.log(`- attachment: ${at.name} → ${path.join(DATA, 'files', at.id)}`);
    for (const r of c.replies || []) { console.log(`  > ${r.author}: ${r.text}`); for (const at of r.attachments || []) console.log(`  > attachment: ${at.name} → ${path.join(DATA, 'files', at.id)}`); }
    console.log('');
  });
} else if (cmd === 'reply' || cmd === 'done' || cmd === 'reopen') {
  const vid = resolve(a[0]), d = read(cfile(vid)), c = d?.comments.find(x => x.id === a[1]); if (!c) throw new Error('comment not found');
  const text = cmd === 'reply' ? a[2] : a[2];
  if (text) c.replies.push({ id: uid(), author: 'Claude', text, attachments: [], created: Date.now() });
  if (cmd === 'done') c.done = true; if (cmd === 'reopen') c.done = false;
  save(vid, d); console.log('ok');
} else if (cmd === 'url') {
  console.log(`http://127.0.0.1:${port}/#/v/${resolve(a[0])}`);
} else if (cmd === 'show') {
  // start the server if needed, open each draft in your browser, print the links
  const files = a.filter(x => !x.startsWith('--'));
  for (const f of files) {
    const abs = path.resolve(f);
    if (!fs.existsSync(abs)) { console.error(`NOT FOUND: ${abs}`); process.exitCode = 1; continue; }
    if (!ROOTS.some(r => abs.startsWith(r + path.sep))) {   // add the video's project folder to the review room
      const dir = path.dirname(abs); addRoot(path.basename(dir) === 'out' ? path.dirname(dir) : dir);
    }
    const vid = resolve(abs);
    execFileSync(path.join(APP, 'open.sh'), ['#/v/' + vid], { stdio: 'inherit' });
    console.log(`${path.basename(abs)} → http://127.0.0.1:${port}/#/v/${vid}`);
  }
} else {
  console.log(fs.readFileSync(fileURLToPath(import.meta.url), 'utf8').split('\n').slice(1, 11).map(l => l.replace(/^\/\/ ?/, '')).join('\n'));
}
