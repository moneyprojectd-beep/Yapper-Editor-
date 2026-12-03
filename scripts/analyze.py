"""Step 1. Analyse a raw talking-head video.

    python analyze.py <project-folder>/<raw-video> [--model medium.en] [--lang en]

Writes into <project>/work/:
  audio48.wav     the raw voice (mono, 48 kHz)
  plate.mp4       the picture as a 9:16 plate (1296x2304, 30 fps, no grade) that every later step cuts from
  gaze.json       10 samples/s: eyes on the lens or not + chin / head-top / eye line / face centre (plate 0..1)
  words.json      every spoken word with start/end, confidence, filler flag, eye-contact fraction
  phrases.json    words grouped into phrases (split at pauses) + retake groups
  micro.txt       the MICRO TRANSCRIPT you read to decide the cut (see references/cutting.md)
"""
import argparse, os, re, sys, difflib
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa

FILLERS = {'um', 'umm', 'uh', 'uhh', 'uhm', 'erm', 'er', 'ah', 'ahh', 'hmm', 'mm', 'mhm', 'eh'}
SOFT_FILLERS = {'like', 'basically', 'literally', 'actually', 'so', 'okay', 'right'}   # flagged only when standalone
PROMPT = "Umm, so, uh, I mean, like... Uh, let me say that again. So the first thing, the first thing you need to do is, um, this."


def norm(w):
    return re.sub(r"[^a-z0-9']", '', w.lower())


# ------------------------------------------------------------------ 1. audio + speech regions
def speech_regions(db, hop=0.01):
    floor = np.percentile(db, 10); top = np.percentile(db, 97)
    thr = max(floor + 10, top - 38)
    on = db > thr
    regs, i, n = [], 0, len(on)
    while i < n:
        if on[i]:
            j = i
            while j < n and on[j]:
                j += 1
            regs.append([i * hop, j * hop]); i = j
        else:
            i += 1
    merged = []
    for a, b in regs:                                   # bridge tiny gaps inside words
        if merged and a - merged[-1][1] < 0.12:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    return [r for r in merged if r[1] - r[0] >= 0.08], float(thr), float(floor)


def whisper_clips(regs, dur, split_pause=0.55, max_len=20.0):
    """Group speech regions into clips for Whisper, split at pauses so each retake is heard on its own."""
    clips = []
    for a, b in regs:
        a, b = max(0.0, a - 0.2), min(dur, b + 0.25)
        if clips and a - clips[-1][1] < split_pause and b - clips[-1][0] < max_len:
            clips[-1][1] = b
        else:
            clips.append([a, b])
    return clips


def load_whisper(model_name):
    from faster_whisper import WhisperModel
    import multiprocessing, platform
    if platform.system() == 'Darwin' and platform.machine() == 'arm64':
        try:                                           # Apple Silicon: ~2x faster when this ctranslate2 build supports it
            return WhisperModel(model_name, device='mps', compute_type='float16')
        except Exception:
            pass
    return WhisperModel(model_name, device='cpu', compute_type='int8', cpu_threads=max(2, multiprocessing.cpu_count() - 1))


def transcribe(wav16, clips, model_name, lang, vocab='', regs=()):
    model = load_whisper(model_name)
    flat = [round(x, 2) for c in clips for x in c]
    prompt = PROMPT + (f' Words used: {vocab}.' if vocab else '')
    segs, info = model.transcribe(wav16, language=lang, word_timestamps=True, initial_prompt=prompt,
                                  condition_on_previous_text=False, vad_filter=False, beam_size=5,
                                  clip_timestamps=flat, temperature=0.0, suppress_tokens=[],
                                  # retakes LOOK like repetition hallucinations ("where I flip, where I flip..."):
                                  # Whisper's filters would silently drop them, so they are off
                                  compression_ratio_threshold=None, log_prob_threshold=None, no_speech_threshold=None)
    words = []
    for s in segs:
        for w in (s.words or []):
            t = w.word.strip()
            if not t:
                continue
            words.append(dict(w=t, s=round(w.start, 3), e=round(w.end, 3), p=round(w.probability, 2)))
    # safety net: any speech region Whisper skipped gets transcribed again on its own
    for a, b in regs:
        if b - a < 0.35 or any(w['e'] > a and w['s'] < b for w in words):
            continue
        a2, b2 = max(0.0, a - 0.25), min(len(wav16) / 16000, b + 0.3)
        for pr in (prompt, None):
            segs, _ = model.transcribe(wav16[int(a2 * 16000):int(b2 * 16000)], language=lang, word_timestamps=True,
                                       initial_prompt=pr, condition_on_previous_text=False, beam_size=5, temperature=0.0,
                                       compression_ratio_threshold=None, log_prob_threshold=None, no_speech_threshold=None)
            got = [dict(w=w.word.strip(), s=round(w.start + a2, 3), e=round(w.end + a2, 3), p=round(w.probability, 2))
                   for s in segs for w in (s.words or []) if w.word.strip()]
            if got:
                words += got
                break
    words.sort(key=lambda x: x['s'])
    words.sort(key=lambda x: x['s'])
    out = []                                          # drop exact duplicates from overlapping clips
    for w in words:
        if out and abs(w['s'] - out[-1]['s']) < 0.02 and norm(w['w']) == norm(out[-1]['w']):
            continue
        out.append(w)
    return out


# ------------------------------------------------------------------ 2. face + gaze
def face_pass(raw, info, fps_s=10):
    import mediapipe as mp
    from mediapipe.tasks import python as mpp
    from mediapipe.tasks.python import vision
    sw, sh = info['width'], info['height']
    aw = 480; ah = int(round(sh * aw / sw / 2)) * 2
    lm = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
        base_options=mpp.BaseOptions(model_asset_path=FACE_MODEL), running_mode=vision.RunningMode.VIDEO,
        num_faces=1, output_face_blendshapes=True))
    rows = []
    for i, fr in enumerate(frame_reader(raw, aw, ah, fps=fps_s)):
        r = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(fr)), int(i * 1000 / fps_s))
        row = dict(t=round(i / fps_s, 2))
        if r.face_landmarks:
            L = r.face_landmarks[0]; bs = {b.category_name: b.score for b in r.face_blendshapes[0]}
            def off(iris, a, b, top, bot):
                c = np.array([L[iris].x, L[iris].y]); A_ = np.array([L[a].x, L[a].y]); B_ = np.array([L[b].x, L[b].y])
                v = B_ - A_; tt = np.dot(c - A_, v) / np.dot(v, v)
                return tt - 0.5, (L[iris].y - (L[top].y + L[bot].y) / 2) / (abs(L[bot].y - L[top].y) + 1e-6)
            h1, v1 = off(468, 33, 133, 159, 145); h2, v2 = off(473, 362, 263, 386, 374)
            xs = [p.x for p in L]
            fh = L[152].y - L[10].y
            row.update(
                h=(h1 + h2) / 2, v=(v1 + v2) / 2,
                yaw=(L[1].x - (L[234].x + L[454].x) / 2) / (abs(L[454].x - L[234].x) + 1e-6),
                pitch=(L[1].y - (L[10].y + L[152].y) / 2) / (abs(fh) + 1e-6),
                down=(bs['eyeLookDownLeft'] + bs['eyeLookDownRight']) / 2,
                up=(bs['eyeLookUpLeft'] + bs['eyeLookUpRight']) / 2,
                side=(abs(bs['eyeLookOutLeft'] - bs['eyeLookInLeft']) + abs(bs['eyeLookOutRight'] - bs['eyeLookInRight'])) / 2,
                blink=(bs['eyeBlinkLeft'] + bs['eyeBlinkRight']) / 2,
                chin=L[152].y, top=L[10].y - 0.45 * fh, eye=(L[33].y + L[263].y) / 2, cx=L[1].x,
                fw=max(xs) - min(xs))
        rows.append(row)
    return rows


def classify_gaze(rows):
    F = [r for r in rows if 'h' in r and r['blink'] < 0.5]
    if not F:
        return rows
    # Calibrated on real footage checked frame by frame: eyelids droop while talking (high eyeLookDown on its own is
    # NOT a look-away, especially with a low phone angle). Real look-aways = the iris leaves the centre (sideways),
    # the head turns a lot, or a strong look-down with the head tipping down / eyes closing.
    med = {k: float(np.median([r[k] for r in F])) for k in ('h', 'v', 'yaw', 'pitch', 'down', 'side', 'up')}
    prev = True
    for r in rows:
        if 'h' not in r:
            r['on'] = False; r['why'] = 'no face'; prev = False; continue
        dh = abs(r['h'] - med['h'])
        down_score = r['down'] + 0.5 * r['blink'] + 1.5 * (r['pitch'] - med['pitch'])
        why = []
        if down_score > 0.72: why.append('looking down')
        if r['up'] > max(0.40, med['up'] + 0.25): why.append('eyes up')
        if (r['side'] > max(0.45, med['side'] + 0.30) and dh > 0.125) or dh > 0.18: why.append('eyes sideways')
        if abs(r['yaw'] - med['yaw']) > 0.26: why.append('head turned')
        if r['blink'] >= 0.5 and down_score <= 1.0:   # an ordinary blink: keep the previous state
            r['on'] = prev; r['why'] = 'blink'; continue
        r['on'] = not why; r['why'] = ', '.join(why); prev = r['on']
    on = np.array([r['on'] for r in rows], float)       # 5-sample (0.5 s) median: a single stray sample never flips a state
    sm = np.array([np.median(on[max(0, i - 2):i + 3]) for i in range(len(on))])
    for r, v in zip(rows, sm):
        r['on'] = bool(v >= 0.5)
    return rows


# ------------------------------------------------------------------ 3. plate (9:16 picture, no grade)
def build_plate(raw, info, rows, out):
    sw, sh = info['width'], info['height']
    target = 9 / 16
    cxs = [r['cx'] for r in rows if 'cx' in r]
    fcx = float(np.median(cxs)) if cxs else 0.5
    if sw / sh > target + 0.01:                         # wider than 9:16: crop around the face
        cw = int(round(sh * target / 2)) * 2; ch = sh
        x0 = int(np.clip(fcx * sw - cw / 2, 0, sw - cw)); y0 = 0
    elif sw / sh < target - 0.01:                       # taller: crop centred high (keep the head)
        cw = sw; ch = int(round(sw / target / 2)) * 2
        x0 = 0; y0 = int(np.clip(0.42 * sh - ch / 2, 0, sh - ch))
    else:
        cw, ch, x0, y0 = sw, sh, 0, 0
    fps = pick_fps(info['fps'])
    jsave(dict(fps=fps), os.path.join(os.path.dirname(out), 'fps.json'))
    run([ffmpeg_bin(), '-i', raw, '-vf', f'crop={cw}:{ch}:{x0}:{y0},fps={fps},scale={PW}:{PH}:flags=lanczos,format=yuv420p',
         '-an', '-c:v', 'libx264', '-crf', '15', '-preset', 'fast', '-g', '15', out])
    for r in rows:                                      # face coordinates -> plate 0..1
        if 'cx' in r:
            r['cx'] = (r['cx'] * sw - x0) / cw
            for k in ('chin', 'top', 'eye'):
                r[k] = (r[k] * sh - y0) / ch
            r['fw'] = r['fw'] * sw / cw
    return dict(crop=[x0, y0, cw, ch])


# ------------------------------------------------------------------ 4. words -> phrases, retakes, micro transcript
def attach(words, rows, db, thr):
    ts = np.array([r['t'] for r in rows]); on = np.array([r.get('on', False) for r in rows], float)
    for i, w in enumerate(words):
        w['i'] = i
        k = norm(w['w'])
        w['filler'] = k in FILLERS
        m = (ts >= w['s'] - 0.05) & (ts <= w['e'] + 0.05)
        w['eye'] = round(float(on[m].mean()), 2) if m.any() else (float(on[np.argmin(np.abs(ts - w['s']))]) if len(ts) else 0.0)
        seg = db[int(w['s'] * 100):max(int(w['s'] * 100) + 1, int(w['e'] * 100))]
        w['loud'] = round(float(seg.max()), 1) if len(seg) else -90.0
    return words


def phrases_of(words, pause=0.45):
    P, cur = [], []
    for i, w in enumerate(words):
        if cur and (w['s'] - cur[-1]['e'] > pause):
            P.append(cur); cur = []
        cur.append(w)
        if w['w'][-1:] in '.?!' and i + 1 < len(words) and words[i + 1]['s'] - w['e'] > 0.25:
            P.append(cur); cur = []
    if cur:
        P.append(cur)
    out = []
    for k, ph in enumerate(P):
        toks = [norm(w['w']) for w in ph if not w['filler']]
        out.append(dict(id=f'P{k + 1:03d}', a=ph[0]['i'], b=ph[-1]['i'], s=ph[0]['s'], e=ph[-1]['e'],
                        eye=round(float(np.mean([w['eye'] for w in ph])), 2), text=' '.join(w['w'] for w in ph),
                        toks=toks))
    return out


def retake_groups(phr):
    """A phrase that starts like an earlier one (or mostly repeats it) is a retake of it. Last take = usually the keeper."""
    parent = list(range(len(phr)))
    def find(x):
        while parent[x] != x:
            x = parent[x]
        return x
    for i, a in enumerate(phr):
        for j in range(i + 1, min(len(phr), i + 10)):
            b = phr[j]
            if not a['toks'] or not b['toks']:
                continue
            n = min(3, len(a['toks']), len(b['toks']))
            same_start = n >= 2 and a['toks'][:n] == b['toks'][:n]
            ratio = difflib.SequenceMatcher(None, a['toks'], b['toks']).ratio()
            cover = difflib.SequenceMatcher(None, a['toks'], b['toks']).find_longest_match(0, len(a['toks']), 0, len(b['toks'])).size
            if same_start or ratio > 0.6 or (cover >= 4 and cover >= 0.6 * min(len(a['toks']), len(b['toks']))):
                parent[find(i)] = find(j)
    groups = {}
    for i in range(len(phr)):
        groups.setdefault(find(i), []).append(i)
    return [[phr[i]['id'] for i in g] for g in groups.values() if len(g) > 1]


def stutters(words):
    """Restarts inside a phrase: the same 1-3 words said twice within a few words ('so the- so the first')."""
    hits = []
    t = [norm(w['w']) for w in words]
    for n in (3, 2, 1):
        for k in range(len(t) - n):
            for m in range(k + n, min(len(t) - n + 1, k + n + 4)):
                if t[k:k + n] == t[m:m + n] and all(t[k:k + n]) and words[m]['s'] - words[k]['s'] < 4.0:
                    if n == 1 and t[k] in ('that', 'the', 'a', 'and', 'you', 'is', 'to', 'it') and m != k + 1:
                        continue
                    if not any(h[0] <= k <= h[1] for h in hits):
                        hits.append((k, m + n - 1, ' '.join(w['w'] for w in words[k:m + n])))
    return sorted(hits)


def micro(words, phr, groups, stut, raw, dur, missed=()):
    L = [f'YAPPER MICRO TRANSCRIPT  {os.path.basename(raw)}  {dur:.1f} s  {len(words)} words  {len(phr)} phrases',
         'legend: [w12] = word index (cut.json uses these) | (0.42) = pause in seconds | {um} = filler | '
         '~word~ = eyes OFF the lens | word? = Whisper unsure | eye NN% = share of the phrase looking into the lens', '']
    if missed:
        L.append('SPEECH WITH NO WORDS (Whisper missed it - check these spots before cutting; re-run with --model large-v3 if it matters):')
        for a, b in missed:
            L.append(f'  {a:.2f}-{b:.2f} s ({b - a:.1f} s)')
        L.append('')
    if groups:
        L.append('RETAKE GROUPS (same line said again; the LAST take is usually the keeper):')
        for g in groups:
            L.append('  ' + '  ->  '.join(g))
        L.append('')
    if stut:
        L.append('RESTARTS INSIDE A PHRASE (keep only the second, complete version):')
        for a, b, s in stut:
            L.append(f'  w{a}-w{b}: "{s}"')
        L.append('')
    gid = {pid: k + 1 for k, g in enumerate(groups) for pid in g}
    for p in phr:
        tag = f'  [retake group {gid[p["id"]]}]' if p['id'] in gid else ''
        L.append(f'{p["id"]}  {p["s"]:7.2f}-{p["e"]:7.2f}  eye {int(p["eye"] * 100):3d}%  w{p["a"]}-w{p["b"]}{tag}')
        parts, since = [], 99
        for w in words[p['a']:p['b'] + 1]:
            i = w['i']
            gap = w['s'] - words[i - 1]['e'] if i > 0 else 0
            mark = False
            if i > p['a'] and gap >= 0.18:
                parts.append(f'({gap:.2f})'); mark = True
            s = w['w']
            if w['filler']:
                s = '{' + s + '}'; mark = True
            elif w['eye'] < 0.5:
                s = '~' + s + '~'; mark = True
            if w['p'] < 0.5:
                s += '?'
            if mark or since >= 6 or i == p['a']:
                s = f'[w{i}] ' + s; since = 0
            since += 1
            parts.append(s)
        L.append('    ' + ' '.join(parts))
    return '\n'.join(L) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('raw')
    ap.add_argument('--model', default='medium.en', help='faster-whisper model: small.en (fast) / medium.en (default) / large-v3')
    ap.add_argument('--lang', default='en')
    ap.add_argument('--vocab', default='', help='names/brands/jargon the speaker uses, comma separated (better spelling)')
    ap.add_argument('--reuse', action='store_true', help='reuse the transcript, face data and plate already in work/ '
                    '(re-runs only eye-contact classification, phrases and micro.txt)')
    a = ap.parse_args()
    raw = os.path.abspath(a.raw)
    P = project(raw)
    W_ = P['work']
    info = probe(raw)
    print(f'raw {info["width"]}x{info["height"]} {info["fps"]:.2f} fps {info["duration"]:.1f} s')
    raw_words = os.path.join(W_, 'words_raw.json'); raw_rows = os.path.join(W_, 'face_raw.json')
    if a.reuse and os.path.exists(os.path.join(W_, 'db.npy')):
        db = np.load(os.path.join(W_, 'db.npy'))
    else:
        print('1/4 audio'); x = read_audio(raw, 48000); write_wav(os.path.join(W_, 'audio48.wav'), x)
        db = db_envelope(x, 48000); np.save(os.path.join(W_, 'db.npy'), db)
    regs, thr, floor = speech_regions(db)
    if a.reuse and os.path.exists(raw_words):
        words = jload(raw_words)
    else:
        clips = whisper_clips(regs, info['duration'])
        print(f'2/4 transcribe ({a.model}, {len(clips)} clips; first run downloads the model)')
        words = transcribe(read_audio(raw, 16000), clips, a.model, a.lang, a.vocab, regs)
        jsave(words, raw_words)
    print(f'    {len(words)} words')
    if a.reuse and os.path.exists(raw_rows):
        rows = jload(raw_rows)
    else:
        print('3/4 face + eye contact')
        rows = face_pass(raw, info)
    plate = os.path.join(W_, 'plate.mp4')
    if a.reuse and os.path.exists(plate) and rows and rows[0].get('plate'):
        crop = jload(os.path.join(W_, 'gaze.json'), {}).get('crop', {})
    else:
        print(f'4/4 plate (9:16, {pick_fps(info["fps"])} fps, no grade)')
        crop = build_plate(raw, info, rows, plate)
        for r in rows:
            r['plate'] = True
        jsave(rows, raw_rows)
    rows = classify_gaze([dict(r) for r in rows])
    words = attach(words, rows, db, thr)
    phr = phrases_of(words)
    groups = retake_groups(phr)
    stut = stutters(words)
    jsave(dict(raw=raw, info=info, crop=crop, speech_thr=thr, floor=floor, rows=rows), os.path.join(W_, 'gaze.json'))
    jsave(words, os.path.join(W_, 'words.json'))
    jsave(dict(phrases=[{k: v for k, v in p.items() if k != 'toks'} for p in phr], retakes=groups,
               restarts=[list(s) for s in stut]), os.path.join(W_, 'phrases.json'))
    missed = [(a, b) for a, b in regs if b - a >= 0.6 and not any(w['e'] > a and w['s'] < b for w in words)]
    txt = micro(words, phr, groups, stut, raw, info['duration'], missed)
    open(os.path.join(W_, 'micro.txt'), 'w').write(txt)
    on = np.mean([r.get('on', False) for r in rows]) if rows else 0
    print(f'done: {len(words)} words, {len(phr)} phrases, {len(groups)} retake groups, eyes on lens {on:.0%} of the time')
    print(f'read: {os.path.join(W_, "micro.txt")}')


if __name__ == '__main__':
    main()
