"""Step 3. Build the cut from work/cut.json (the word ranges YOU chose from micro.txt).

    python cut.py <project-folder> [--max-pause 0.30] [--keep-fillers]

cut.json:
{
  "keep": [
    {"from": 12, "to": 30, "why": "hook, take 3 = last take"},
    {"phrase": "P014"},
    {"from": 40, "to": 55, "drop": [44, 45], "vo": true, "why": "eyes on phone in every take -> voice only, cover with B-roll"},
    {"src_start": 51.70, "src_end": 55.60, "why": "exact source seconds, for spots the transcript got wrong"},
    {"from": 248, "to": 268, "end_at": 107.66, "why": "word range, but end exactly here (a mumbled restart hides in a stretched word)"}
  ]
}
- Items play in the order listed (you may re-order lines).
- Fillers ({um}, {uh}) inside a range are dropped automatically unless --keep-fillers.
- Pauses longer than --max-pause inside a range are cut out (the pause shrinks to a natural ~0.08 s). Pauses are found
  in the AUDIO, so silences Whisper hides inside a stretched word are caught too.
- "vo": true marks a line whose picture MUST be covered by B-roll or a screenshot (no on-lens take exists).

Writes work/aroll_cut.mp4 (picture), work/voice_cut.wav (voice), work/cut_preview.mp4 (both),
work/cutmap.json (segments) and work/words_out.json (words on the new timeline; plan.json indexes these).
"""
import argparse, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa

HOP = 0.01
QUIET = 12          # dB above the room's noise floor = silence (minimum)
BREATH = 14         # dB under the speaker's own voice level = pause too (breaths, room tone; Dev hears these as pauses)


def pause_line(db, floor):
    """Anything quieter than this is a pause: the higher of floor + 12 dB and the speaker's voice level - 14 dB."""
    voice = float(np.median(db[db > floor + 15])) if (db > floor + 15).any() else floor + 30
    return max(floor + QUIET, voice - BREATH)


def voiced(db, floor, above=8, line=None):
    """Voice activity from the audio itself (Whisper stretches word ends over silence, so never trust them alone).
    Cut points use a soft line (floor + 8 dB) so quiet word endings and soft starts are never clipped."""
    on = smooth(db) > (line if line is not None else floor + above)
    k = np.ones(5)                                     # 40 ms hangover so short dips inside words stay voiced
    return np.convolve(on.astype(float), k, 'same') > 0


def smooth(db):
    """50 ms running median: a breath click or chair creak doesn't break a pause."""
    pad = np.pad(db, 2, mode='edge')
    return np.median(np.stack([pad[i:i + len(db)] for i in range(5)]), axis=0)


def onset_cut(w, prev, db, floor, va):
    lo_va, hi_va = va
    """Cut point ~30 ms before the voice of word w actually starts, in silence."""
    lo = max(0.0, w['s'] - 0.30, (prev['e'] - 0.05) if prev else 0.0)
    k = int(w['s'] / HOP)
    if not lo_va[k]:                                   # Whisper starts early: walk forward to the real (soft) onset
        j = k
        while j < int((w['s'] + 0.40) / HOP) and not hi_va[j]:
            j += 1
        return max(lo, j * HOP - 0.05) if hi_va[j] else w['s']
    j = k                                              # already voiced: walk back to where this sound starts
    while j > int(lo / HOP) and hi_va[j - 1]:
        j -= 1
    if j <= int(lo / HOP):                             # glued to the previous word: cut in the quietest spot between
        a, b = int(lo / HOP), max(int(lo / HOP) + 1, int((w['s'] + 0.06) / HOP))
        return (a + int(np.argmin(db[a:b]))) * HOP
    return j * HOP - 0.03


def offset_cut(w, nxt, db, dur, va):
    lo_va, hi_va = va
    """Cut point ~60 ms after the voice of word w actually stops (no clipped consonant, no dead air)."""
    hi = min(dur, w['e'] + 0.30, (nxt['s'] + 0.02) if nxt else dur)
    k = min(len(lo_va) - 1, int(w['e'] / HOP))
    if not hi_va[k]:                                   # Whisper ends late: walk back to the last clearly voiced frame,
        j = k                                          # then keep up to 0.15 s of soft tail (quiet word endings), never a pause
        while j > int(w['s'] / HOP) and not hi_va[j]:
            j -= 1
        e = j
        while e < j + 10 and e < len(lo_va) - 1 and lo_va[e + 1] and db[e + 1] > db[j] - 15:
            e += 1
        return min(hi, (e + 1) * HOP + 0.03)
    j = k                                              # still voiced: walk forward to where it stops (strict line: no room tone)
    while j < int(hi / HOP) and hi_va[j]:
        j += 1
    if j >= int(hi / HOP):
        a, b = int(max(0.0, w['e'] - 0.04) / HOP), int(hi / HOP)
        return (a + int(np.argmin(db[a:b]))) * HOP if b > a + 1 else hi
    return min(hi, j * HOP + 0.06)


def snap_quiet(t, db, win=0.12):
    """Move a hand-given time to the quietest 10 ms within +-win."""
    a, b = max(0, int((t - win) / HOP)), min(len(db), int((t + win) / HOP))
    return (a + int(np.argmin(db[a:b]))) * HOP if b > a else t


def bounds(idx, words, db, gz, dur, va):
    prev = words[idx[0] - 1] if idx[0] > 0 else None
    nxt = words[idx[-1] + 1] if idx[-1] + 1 < len(words) else None
    return [onset_cut(words[idx[0]], prev, db, gz['floor'], va), offset_cut(words[idx[-1]], nxt, db, dur, va)]


def expand(keep, words, phrases, keep_fillers):
    pid = {p['id']: p for p in phrases}
    runs = []
    for item in keep:
        if 'phrase' in item:
            p = pid[item['phrase']]; a, b = p['a'], p['b']
        else:
            a, b = int(item['from']), int(item['to'])
        drop = set(item.get('drop', []))
        idx = [i for i in range(a, b + 1) if i not in drop and (keep_fillers or not words[i]['filler'])]
        cur = []
        for i in idx:
            if cur and i != cur[-1] + 1:
                runs.append((cur, item)); cur = []
            cur.append(i)
        if cur:
            runs.append((cur, item))
    return runs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('project')
    ap.add_argument('--max-pause', type=float, default=0.15)
    ap.add_argument('--keep-fillers', action='store_true')
    a = ap.parse_args()
    global FPS
    P = project(a.project); Wd = P['work']; FPS = P['fps']
    words = jload(os.path.join(Wd, 'words.json'))
    phrases = jload(os.path.join(Wd, 'phrases.json'))['phrases']
    gz = jload(os.path.join(Wd, 'gaze.json'))
    cut = jload(os.path.join(Wd, 'cut.json'))
    db = np.load(os.path.join(Wd, 'db.npy'))
    dur = gz['info']['duration']
    x = read_audio(os.path.join(Wd, 'audio48.wav'))

    PL = pause_line(db, gz['floor'])
    va = (voiced(db, gz['floor'], 8), voiced(db, gz['floor'], line=PL))
    # 1. word ranges -> source in/out points (in silence); "src_start"/"src_end" items use exact seconds
    spans = []
    for item in cut['keep']:
        if 'src_start' in item:
            s_in = snap_quiet(float(item['src_start']), db); s_out = snap_quiet(float(item['src_end']), db)
            idx = [w['i'] for w in words if s_in <= (w['s'] + w['e']) / 2 < s_out and (a.keep_fillers or not w['filler'])]
            spans.append([s_in, s_out, idx, item])
            continue
        first = len(spans)
        for idx, it in expand([item], words, phrases, a.keep_fillers):
            part = [idx[0]]
            for i in idx[1:]:
                if words[i]['s'] - words[part[-1]]['e'] > a.max_pause:
                    spans.append(bounds(part, words, db, gz, dur, va) + [part, it]); part = []
                part.append(i)
            spans.append(bounds(part, words, db, gz, dur, va) + [part, it])
        if 'start_at' in item and len(spans) > first:      # exact-second override for one edge of a word range
            spans[first][0] = snap_quiet(float(item['start_at']), db, 0.04)
        if 'end_at' in item and len(spans) > first:
            spans[-1][1] = snap_quiet(float(item['end_at']), db, 0.04)

    # 2. pauses the transcript hides (Whisper stretches words over silence): find them in the audio and cut them out
    sdb = smooth(db)
    segs = []
    def local_line(a_, b_):
        """Pause line for ONE take: takes recorded nearer/further from the mic differ by up to ~10 dB."""
        d_ = db[int(a_ / HOP):int(b_ / HOP)]; v_ = d_[d_ > gz['floor'] + 15]
        return max(gz['floor'] + QUIET, float(np.median(v_)) - BREATH) if len(v_) > 20 else PL
    for s_in, s_out, idx, item in spans:
        quiet_db = local_line(s_in, s_out)
        cuts, k0, k = [], int(s_in / HOP), int(s_in / HOP)
        while k < int(s_out / HOP):
            if sdb[k] < quiet_db:
                j = k
                while j < int(s_out / HOP) and sdb[j] < quiet_db:
                    j += 1
                c0, c1 = k * HOP + 0.05, j * HOP - 0.03
                # a pause may not cut through a normal-length word (quiet endings like "...next video" live under the
                # breath line); words Whisper stretched past 0.6 s are where hidden pauses live, so those don't protect
                def inside(i):                     # share of a word's span that falls inside this quiet run
                    w_ = words[i]; L = w_['e'] - w_['s']
                    return max(0.0, min(w_['e'], c1) - max(w_['s'], c0)) / L if L > 0 else 0
                # protect only SOFT words: normal-length words lying mostly inside the quiet run (a whispered "video")
                def has_voice(i):                  # Whisper sometimes parks a word in pure silence: that protects nothing
                    w_ = words[i]; seg_ = sdb[int(max(w_['s'], c0) / HOP):int(min(w_['e'], c1) / HOP) + 1]
                    return len(seg_) > 0 and float(np.median(seg_)) > quiet_db - 6
                hits_word = any(words[i]['e'] - words[i]['s'] <= 0.6 and inside(i) >= 0.6 and has_voice(i) for i in idx)
                if (j - k) * HOP > a.max_pause and k > k0 + 5 and j < int(s_out / HOP) - 5 and not hits_word:
                    cuts.append((c0, c1))
                k = j
            else:
                k += 1
        while True:                                    # never leave a piece < 0.2 s (Dev micro-trims 0.1-0.4 s inside a take;
            edges = [s_in] + [x for c in cuts for x in c] + [s_out]          # a jump inside one take barely shows)
            lens = [p1 - p0 for p0, p1 in zip(edges[::2], edges[1::2])]
            short = [n for n, L in enumerate(lens) if L < 0.2]
            if not short or not cuts:
                break
            n = short[0]
            cuts.pop(n if n < len(cuts) else n - 1)    # keep that pause instead
        edges = [s_in] + [x for c in cuts for x in c] + [s_out]
        parts = list(zip(edges[::2], edges[1::2]))
        owner = {}
        for i in idx:                                  # each word belongs to the part holding most of it
            mid = (max(words[i]['s'], s_in) + min(words[i]['e'], s_out)) / 2
            owner[i] = min(range(len(parts)), key=lambda j: 0 if parts[j][0] <= mid < parts[j][1]
                           else min(abs(mid - parts[j][0]), abs(mid - parts[j][1])))
        for j, (p0, p1) in enumerate(parts):
            pw = [i for i in idx if owner[i] == j]
            if pw or 'src_start' in item:                   # a part with no kept word is a breath / an excluded word's edge
                segs.append((p0, p1, pw, dict(item, manual='src_start' in item)))

    # 2b. trim every piece's edges to the voice: <= 0.04 s lead-in, <= 0.08 s soft tail (no air at any join)
    lo_va, hi_va = va
    trimmed = []
    for s_in, s_out, idx, item in segs:
        i, j = int(s_in / HOP), int(s_out / HOP)
        hv = sdb > local_line(s_in, s_out)
        while i < j - 20 and not hv[i]:
            i += 1
        while j > i + 20 and not hv[j - 1]:
            j -= 1
        e = j
        while e < j + 8 and e < int(s_out / HOP) and lo_va[e] and db[e] > db[j - 1] - 15:
            e += 1
        trimmed.append((max(s_in, i * HOP - 0.04), min(s_out, e * HOP + 0.03), idx, item))
    segs = trimmed

    # 3. pieces that are neighbours in the raw must never overlap (overlap = the same sound plays twice = a stutter)
    segs = [list(x) for x in segs]
    for k in range(len(segs) - 1):
        a_, b_ = segs[k], segs[k + 1]
        if b_[0] < a_[1] and b_[0] > a_[0] - 0.5:          # next piece starts inside this one (same stretch of raw)
            lo_, hi_ = int(min(a_[1], b_[0]) / HOP), int(max(a_[1], b_[0]) / HOP) + 1
            m = (lo_ + int(np.argmin(db[lo_:hi_]))) * HOP if hi_ > lo_ else b_[0]
            a_[1] = b_[0] = m                              # meet at the quietest point between them
    out, T, F = [], 0.0, 0
    rows = gz['rows']; ts = np.array([r['t'] for r in rows]); on = np.array([r.get('on', False) for r in rows], float)
    for k, (s_in, s_out, idx, item) in enumerate(segs):
        fa, fb = int(round(s_in * FPS)), int(round(s_out * FPS))
        if out and 0 <= out[-1]['fb'] - fa <= 3 and fa >= out[-1]['fa']:
            fa = out[-1]['fb']                             # frame rounding never repeats a frame of the raw
        if fb <= fa:
            fb = fa + 1
        m = (ts >= fa / FPS) & (ts <= fb / FPS)
        eye = float(on[m].mean()) if m.any() else 0.0
        out.append(dict(k=k, fa=fa, fb=fb, src_in=fa / FPS, src_out=fb / FPS, out_in=F / FPS, out_out=(F + fb - fa) / FPS,
                        words=idx, vo=bool(item.get('vo', False)), manual=bool(item.get('manual')), eye=round(eye, 2), why=item.get('why', ''),
                        text=' '.join(words[i]['w'] for i in idx)))
        F += fb - fa

    # audio: exact frame-length pieces with 6 ms edge fades (no clicks), same length as the picture
    spf = 48000 // FPS
    fade = int(0.006 * 48000); ramp = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, fade))
    # match each piece's voice level to the median (takes recorded closer/further away), max +-6 dB
    lv = []
    for s in out:
        d_ = db[int(s['src_in'] / HOP):int(s['src_out'] / HOP)]
        d_ = d_[d_ > PL]
        lv.append(float(np.median(d_)) if len(d_) > 10 else None)
    ref = float(np.median([v for v in lv if v is not None])) if any(v is not None for v in lv) else 0.0
    pieces = []
    for s, v in zip(out, lv):
        s['gain_db'] = round(float(np.clip(ref - v, -6, 6)), 1) if v is not None else 0.0
        p = x[s['fa'] * spf:s['fb'] * spf].copy() * (10 ** (s['gain_db'] / 20))
        if len(p) < (s['fb'] - s['fa']) * spf:
            p = np.pad(p, (0, (s['fb'] - s['fa']) * spf - len(p)))
        p[:fade] *= ramp; p[-fade:] *= ramp[::-1]
        pieces.append(p)
    voice = np.concatenate(pieces)
    write_wav(os.path.join(Wd, 'voice_cut.wav'), voice)

    # picture: select the exact frames from the plate
    expr = '+'.join(f'between(n,{s["fa"]},{s["fb"] - 1})' for s in out)
    run([ffmpeg_bin(), '-i', os.path.join(Wd, 'plate.mp4'), '-vf', f"select='{expr}',setpts=N/{FPS}/TB",
         '-an', '-r', str(FPS), '-c:v', 'libx264', '-crf', '15', '-preset', 'fast', '-g', '15', os.path.join(Wd, 'aroll_cut.mp4')])
    run([ffmpeg_bin(), '-i', os.path.join(Wd, 'aroll_cut.mp4'), '-i', os.path.join(Wd, 'voice_cut.wav'),
         '-vf', f'scale={W}:{H}', '-c:v', 'libx264', '-crf', '23', '-preset', 'veryfast', '-c:a', 'aac', '-b:a', '192k',
         '-shortest', os.path.join(Wd, 'cut_preview.mp4')])

    # words on the new timeline
    wo = []
    for s in out:
        for i in s['words']:
            w = words[i]
            ws = s['out_in'] + max(0.0, w['s'] - s['src_in'])
            we = s['out_in'] + min(s['src_out'] - s['src_in'], w['e'] - s['src_in'])
            wo.append(dict(i=len(wo), src=i, w=w['w'], s=round(ws, 3), e=round(max(ws + 0.04, we), 3), eye=w['eye'], seg=s['k']))
    jsave(dict(fps=FPS, duration=F / FPS, segments=out), os.path.join(Wd, 'cutmap.json'))
    jsave(wo, os.path.join(Wd, 'words_out.json'))

    print(f'cut: {len(out)} segments, {F / FPS:.2f} s (raw {dur:.1f} s)')
    for s in out:
        flag = ''
        if s['eye'] < 0.8:
            flag = '  VO -> must be covered' if s['vo'] else f'  !! eyes on lens only {s["eye"]:.0%}'
        print(f'  S{s["k"]:02d} {s["out_in"]:6.2f}-{s["out_out"]:6.2f}  src {s["src_in"]:7.2f}  eye {s["eye"]:.0%}{flag}  | {s["text"]}')
    print(f'words on new timeline: {os.path.join(Wd, "words_out.json")} ({len(wo)})')
    print(f'watch: {os.path.join(Wd, "cut_preview.mp4")}   next: python verify.py {P["root"]}')


if __name__ == '__main__':
    main()
