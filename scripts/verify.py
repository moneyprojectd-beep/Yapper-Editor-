"""Step 4. Re-check the cut. Run after EVERY cut.py run; fix cut.json until the report says CLEAN.

    python verify.py <project-folder> [--model medium.en]

Re-transcribes the cut voice and checks:
  - words heard vs words you kept (a clipped or swallowed word shows up as a mismatch at a join)
  - repeated words / repeated phrases, ums and uhs that slipped through
  - pauses (silence OR breath > 0.18 s), joins that land inside a sound
  - stutters at joins (each join is re-heard on its own), joins that land inside a sound, loudness jumps across a join
  - eye contact per segment (lines under 80 % must be "vo" and covered later)
  - very short segments (< 0.45 s read as choppy)
Writes work/words_final.json (the re-heard words on the new timeline: captions and plan.json use these),
work/verify.json and work/qa/segments.jpg (one frame per segment, with its eye-contact score) - look at it.
"""
import argparse, difflib, os, re, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa
from analyze import FILLERS, PROMPT, norm

LEGIT_DOUBLES = {'that', 'had', 'very', 'really', 'so', 'no', 'bye', 'yeah', 'ha'}


def heard_words(wav, model_name):
    from faster_whisper import WhisperModel
    import multiprocessing
    x16 = read_audio(wav, 16000)
    m = WhisperModel(model_name, device='cpu', compute_type='int8', cpu_threads=max(2, multiprocessing.cpu_count() - 1))
    segs, _ = m.transcribe(x16, language='en', word_timestamps=True, initial_prompt=PROMPT, condition_on_previous_text=False,
                           beam_size=5, temperature=0.0, suppress_tokens=[])
    return [dict(w=w.word.strip(), s=w.start, e=w.end) for s in segs for w in (s.words or []) if w.word.strip()]


def contact_sheet(P, cm, path):
    import cv2
    segs = cm['segments']
    frames = [int(round((s['out_in'] + s['out_out']) / 2 * FPS)) for s in segs]
    tw, th = 216, 384
    imgs = list(frame_reader(os.path.join(P['work'], 'aroll_cut.mp4'), tw, th))
    cols = 8; rows = (len(segs) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * tw, rows * (th + 34)), (12, 12, 12))
    d = ImageDraw.Draw(sheet); f = font(20, 600)
    for k, (s, fi) in enumerate(zip(segs, frames)):
        if fi >= len(imgs):
            continue
        x, y = (k % cols) * tw, (k // cols) * (th + 34)
        sheet.paste(Image.fromarray(imgs[fi]), (x, y))
        col = (120, 230, 120) if s['eye'] >= 0.8 else ((255, 190, 60) if s['vo'] else (255, 80, 80))
        d.text((x + 6, y + th + 6), f'S{s["k"]:02d} eye {s["eye"]:.0%}{" VO" if s["vo"] else ""}', font=f, fill=col)
    sheet.save(path, quality=88)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('project')
    ap.add_argument('--model', default='medium.en')
    a = ap.parse_args()
    global FPS
    P = project(a.project); Wd = P['work']; FPS = P['fps']
    cm = jload(os.path.join(Wd, 'cutmap.json'))
    wo = jload(os.path.join(Wd, 'words_out.json'))
    issues = []
    def add(t, kind, msg):
        issues.append(dict(t=round(t, 2), kind=kind, msg=msg))

    # 1. what the viewer will hear vs what you kept
    heard = heard_words(os.path.join(Wd, 'voice_cut.wav'), a.model)
    exp_t = [norm(w['w']) for w in wo]; got_t = [norm(w['w']) for w in heard]
    NUM = {'zero': '0', 'one': '1', 'two': '2', 'three': '3', 'four': '4', 'five': '5', 'six': '6', 'seven': '7',
           'eight': '8', 'nine': '9', 'ten': '10'}
    NUM['percent'] = ''
    canon = lambda t: NUM.get(t, t).replace("'", '')
    joins = [s['out_in'] for s in cm['segments'][1:]]
    near_join = lambda t: any(abs(t - j) < 0.45 for j in joins)
    keep_e = [k for k, t in enumerate(exp_t) if canon(t)]; keep_g = [k for k, t in enumerate(got_t) if canon(t)]
    wo_c = [wo[k] for k in keep_e]; heard_c = [heard[k] for k in keep_g]
    exp_c = [exp_t[k] for k in keep_e]; got_c = [got_t[k] for k in keep_g]
    sm = difflib.SequenceMatcher(None, [canon(t) for t in exp_c], [canon(t) for t in got_c], autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == 'equal':
            continue
        t = wo_c[min(i1, len(wo_c) - 1)]['s'] if wo else 0
        if op == 'insert':
            t = heard_c[j1]['s']
        exp = ' '.join(w['w'] for w in wo_c[i1:i2]); got = ' '.join(w['w'] for w in heard_c[j1:j2])
        if ''.join(canon(x) for x in exp_c[i1:i2]) == ''.join(canon(x) for x in got_c[j1:j2]):
            continue                                       # "you have" vs "you've", "re-edited" spacing, etc.
        t_end = heard_c[j2 - 1]['e'] if j2 > j1 else t
        manual = any(x.get('manual') and x['out_in'] - 0.1 <= t_end and t <= x['out_out'] + 0.1 for x in cm['segments'])
        if manual and op in ('insert', 'delete', 'replace') and not all(norm(w['w']) in FILLERS for w in heard_c[j1:j2] or [{'w': 'x'}]):
            continue                                       # src_start/src_end parts have no reliable first transcript
        if op == 'insert' and all(norm(w['w']) in FILLERS for w in heard_c[j1:j2]):
            add(t, 'filler', f'filler heard: "{got}"')
        elif op == 'insert':
            add(t, 'extra', f'heard "{got}" that you did not keep: a clipped word at a join, or a retake the first '
                            f'transcript merged (listen around here; cut with "src_start"/"src_end" if needed)')
        elif op == 'delete':
            add(t, 'missing', f'kept "{exp}" but it is not heard (swallowed or cut off?)')
        elif near_join(t) and (i2 - i1) != (j2 - j1):         # same word count = a Whisper spelling slip, not a clip
            add(t, 'join-word', f'at a join: kept "{exp}" but heard "{got}" (clipped word?)')
        else:
            add(t, 'transcript', f'"{exp}" is really "{got}" (first transcript was wrong; captions use the re-heard words)')

    # 2. repeats + fillers in the words you kept
    for k in range(1, len(wo)):
        if exp_t[k] and exp_t[k] == exp_t[k - 1] and exp_t[k] not in LEGIT_DOUBLES:
            add(wo[k]['s'], 'repeat', f'word said twice: "{wo[k - 1]["w"]} {wo[k]["w"]}"')
    for n in (4, 3, 2):
        for k in range(len(exp_t) - n):
            for m in range(k + n, min(len(exp_t) - n + 1, k + n + 6)):
                if exp_t[k:k + n] == exp_t[m:m + n] and all(exp_t[k:k + n]):
                    add(wo[m]['s'], 'repeat', f'phrase repeated: "{" ".join(w["w"] for w in wo[k:m + n])}"')
    for w in wo:
        if norm(w['w']) in FILLERS:
            add(w['s'], 'filler', f'filler kept: "{w["w"]}"')
    seen = set()
    for n in (6, 5, 4, 3):                                  # repeats in what the viewer actually HEARS
        for k in range(len(got_t) - n):
            for m in range(k + n, min(len(got_t) - n + 1, k + n + 8)):
                if got_t[k:k + n] == got_t[m:m + n] and all(got_t[k:k + n]) and not any(k <= x <= m for x in seen):
                    seen.update(range(k, m + n))
                    add(heard[m]['s'], 'repeat', f'heard twice: "{" ".join(w["w"] for w in heard[k:m + n])}" '
                                                 f'-> keep only the second (cut with "src_start"/"src_end" if the transcript merged them)')

    # 3. air gaps, joins inside sound, loudness jumps
    x = read_audio(os.path.join(Wd, 'voice_cut.wav'))
    db = db_envelope(x)
    gz = jload(os.path.join(Wd, 'gaze.json'))
    speech = float(np.percentile(db, 75))
    pad = np.pad(db, 2, mode='edge')
    sdb = np.median(np.stack([pad[i:i + len(db)] for i in range(5)]), axis=0)
    from cut import pause_line
    quiet = sdb < pause_line(np.load(os.path.join(Wd, 'db.npy')), gz['floor'])   # the same pause line cut.py uses (breaths count)
    k = 0
    while k < len(quiet):
        if quiet[k]:
            j = k
            while j < len(quiet) and quiet[j]:
                j += 1
            if (j - k) * 0.01 > 0.18 and k > 5 and j < len(quiet) - 5:
                add(k * 0.01, 'gap', f'pause {(j - k) * 0.01:.2f} s (silence or breath)')
            k = j
        else:
            k += 1
    for s in cm['segments'][1:]:
        t = s['out_in']; i = int(t * 100)
        if 2 < i < len(db) - 1 and db[i - 2:i].max() > speech - 4:
            add(t, 'join', f'the piece before S{s["k"]:02d} ends while still loud (clipped syllable?)')
        pre = db[max(0, i - 120):i]; post = db[i:i + 120]
        pre = pre[pre > speech - 12]; post = post[post > speech - 12]
        if len(pre) > 20 and len(post) > 20 and abs(np.median(pre) - np.median(post)) > 7:
            add(t, 'jump', f'voice level jumps {np.median(post) - np.median(pre):+.1f} dB across join into S{s["k"]:02d} '
                           f'(takes recorded at different distances: pick matching takes, or cover the join with B-roll)')

    # 3b. re-hear 2.4 s around every join on its own: a stutter at a cut ("it, it") gets merged in a full pass
    from analyze import load_whisper
    mdl = load_whisper(a.model); x16 = read_audio(os.path.join(Wd, 'voice_cut.wav'), 16000)
    for sg in cm['segments'][1:] + [dict(out_in=(s_['out_in'] + s_['out_out']) / 2, k=s_['k'], mid=True)
                                     for s_ in cm['segments'] if s_['out_out'] - s_['out_in'] > 2.5]:
        j0 = sg['out_in']; a0 = max(0.0, j0 - 1.2)
        ss, _ = mdl.transcribe(x16[int(a0 * 16000):int((j0 + 1.2) * 16000)], language='en', word_timestamps=True,
                               condition_on_previous_text=False, temperature=0.0, compression_ratio_threshold=None,
                               log_prob_threshold=None, no_speech_threshold=None)
        lw = [w for g in ss for w in (g.words or []) if w.word.strip()]
        lt = [norm(w.word) for w in lw]
        for n in (3, 2, 1):
            for k in range(len(lt) - n):
                m_ = k + n
                if lt[k:k + n] == lt[m_:m_ + n] and all(lt[k:k + n]) and (n > 1 or lt[k] not in LEGIT_DOUBLES):
                    add(a0 + lw[m_].start, 'repeat', f'stutter heard near {"the middle of " if sg.get("mid") else "the join into "}'
                        f'S{sg["k"]:02d}: "{" ".join(w.word.strip() for w in lw[k:m_ + n])}" -> cut the first one '
                        f'(find it in the raw audio; src_start/end_at)')
                    break

    # 3c. the same stretch of raw used twice (overlapping pieces) plays a sound twice = a stutter
    for x in cm['segments']:
        for y in cm['segments']:
            if y['k'] > x['k'] and min(x['src_out'], y['src_out']) - max(x['src_in'], y['src_in']) > 0.005:
                add(y['out_in'], 'repeat', f'S{x["k"]:02d} and S{y["k"]:02d} use the same {min(x["src_out"], y["src_out"]) - max(x["src_in"], y["src_in"]):.2f} s of raw audio (it plays twice)')

    # 4. eye contact + choppy segments
    for s in cm['segments']:
        if s['eye'] < 0.8 and not s['vo']:
            add(s['out_in'], 'eyes', f'S{s["k"]:02d} eyes on lens only {s["eye"]:.0%}: pick a take that looks into the lens, '
                                     f'or mark it "vo": true and cover it with B-roll | {s["text"]}')
        if s['out_out'] - s['out_in'] < 0.2:
            add(s['out_in'], 'short', f'S{s["k"]:02d} is only {s["out_out"] - s["out_in"]:.2f} s (flickers) | {s["text"]}')

    issues.sort(key=lambda r: (r['kind'] == 'transcript', r['t']))
    segs = cm['segments']
    final = []
    for w in heard:                                         # captions + plan.json use the re-heard words (full context)
        sg = next((x for x in segs if x['out_in'] <= w['s'] < x['out_out']), segs[-1])
        final.append(dict(i=len(final), w=w['w'], s=round(w['s'], 3), e=round(w['e'], 3), seg=sg['k']))
    jsave(final, os.path.join(Wd, 'words_final.json'))
    contact_sheet(P, cm, os.path.join(P['qa'], 'segments.jpg'))
    jsave(dict(issues=issues, heard=' '.join(w['w'] for w in heard)), os.path.join(Wd, 'verify.json'))
    print(f'cut length {cm["duration"]:.2f} s, {len(cm["segments"])} segments')
    print('HEARD:', ' '.join(w['w'] for w in heard))
    if not issues:
        print('\nCLEAN: no repeats, fillers, air gaps, clipped joins or off-lens lines found.')
    elif all(r['kind'] == 'transcript' for r in issues):
        print('\nCLEAN (only first-transcript slips left, the captions use the re-heard words):')
        for r in issues:
            print(f'  {r["t"]:6.2f}s  {r["msg"]}')
    else:
        print(f'\n{len(issues)} things to check:')
        for r in issues:
            print(f'  {r["t"]:6.2f}s  [{r["kind"]}] {r["msg"]}')
    print(f'\nlook at: {os.path.join(P["qa"], "segments.jpg")}')


if __name__ == '__main__':
    main()
