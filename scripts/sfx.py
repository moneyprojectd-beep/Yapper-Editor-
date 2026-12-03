"""Step 7. Sound design + final mux.

    python sfx.py <project-folder> [--keep-cues] [--music song.mp3 --music-start 0]

Reads work/events.json (written by render.py), turns every graphic event into a cue from the priority SFX
library using Dev's approved sound-to-motion map (references/sound.md), writes work/cues.json (edit it and
re-run with --keep-cues to adjust), mixes voice + SFX (+ optional music) and muxes out/<project>_final.mp4.

Rules baked in: sound follows GRAPHICS, never captions; plain captions are silent; takes rotate so nothing
repeats back to back; the SFX buses are muffled (low-passed); no music unless asked; master -14 LUFS.
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa

# event kind -> (candidate files, gain dB, bus, offset s)   bus: main = lp 2.8 kHz, lite = lp 5.5 kHz, low = lp 1.4 kHz
MAP = {
    'broll_in':   (['dev-picks/click.wav', 'premium-green/button_2.wav'], -25, 'lite', 0.0),
    'broll_out':  (['dev-picks/click.wav', 'premium-green/button_2.wav'], -27, 'lite', 0.0),
    'scene_in':   (['dev-picks/click.wav'], -25, 'lite', 0.0),
    'scene_out':  (['dev-picks/click.wav', 'premium-green/button_2.wav'], -27, 'lite', 0.0),
    'text_word':  ([f'pixel-beeps/word_tok_0{i}.wav' for i in range(1, 8)], -28, 'main', 0.0),
    'text_hero':  (['premium-green/button_1.wav'], -24, 'main', 0.0),
    'card_in':    (['camera-shutter/shutter_click.wav', 'camera-shutter/lens_shutter.wav', 'camera-shutter/cam_shutter.wav',
                    'camera-shutter/shutter_hard_click.wav', 'camera-shutter/digital_shutter.wav'], -25, 'lite', 0.0),
    'card_tick':  ([f'gear/ticks/tick_{i:02d}.wav' for i in range(1, 19)], -27, 'lite', 0.0),
    'bar_tick':   ([f'gear/ticks/tick_{i:02d}.wav' for i in range(1, 19)], -28, 'lite', 0.0),
    'card_flash': (['camera-shutter/shutter_click.wav'], -26, 'lite', 0.0),
    'zoom':       ([f'camera-shutter/lens_autofocus_b_0{i}.wav' for i in range(1, 8)], -28, 'lite', 0.0),
    'sweep':      (['dev-picks/epic_whoosh.wav'], -27, 'low', -0.24),   # the whoosh's pass lands on the flash
    'flash':      (['camera-shutter/shutter_click.wav'], -26, 'lite', 0.0),
}
PRIORITY = ['sweep', 'flash', 'card_flash', 'text_hero', 'card_in', 'scene_in', 'broll_in', 'zoom', 'text_word',
            'card_tick', 'bar_tick', 'scene_out', 'broll_out']
LP = {'main': 'lowpass=f=2800,lowpass=f=6000', 'lite': 'lowpass=f=5500', 'low': 'lowpass=f=1400'}


def build_cues(events):
    used = {}
    cues = []
    for e in sorted(events, key=lambda e: (e['t'], PRIORITY.index(e['kind']) if e['kind'] in PRIORITY else 99)):
        if e['kind'] not in MAP:
            continue
        files, g, bus, off = MAP[e['kind']]
        t = max(0.0, e['t'] + off)
        clash = next((c for c in cues if abs(c['event_t'] - e['t']) < 0.06), None)   # never stack two sounds on one event
        if clash:
            if PRIORITY.index(e['kind']) < PRIORITY.index(clash['kind']):
                cues.remove(clash)
            else:
                continue
        k = used.get(e['kind'], -1) + 1; used[e['kind']] = k      # rotate takes
        cue = dict(t=round(t, 3), event_t=e['t'], kind=e['kind'], file=files[k % len(files)], gain=g, bus=bus)
        if e['kind'] == 'zoom':
            cue['dur'] = e.get('dur', 0.9)
        cues.append(cue)
    return cues


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('project')
    ap.add_argument('--keep-cues', action='store_true')
    ap.add_argument('--music', help="optional music file (only when the creator asks for music)")
    ap.add_argument('--music-start', type=float, default=0.0, help='where in the song to start (s)')
    a = ap.parse_args()
    P = project(a.project); Wd = P['work']
    evs = jload(os.path.join(Wd, 'events.json'))
    cues_path = os.path.join(Wd, 'cues.json')
    cues = jload(cues_path) if (a.keep_cues and os.path.exists(cues_path)) else build_cues(evs['events'])
    jsave(cues, cues_path)
    dur = evs['duration']

    args = [ffmpeg_bin(), '-i', os.path.join(Wd, 'voice_cut.wav')]
    for c in cues:
        args += ['-i', os.path.join(SFX_DIR, c['file'])]
    fc = ['[0]aresample=48000,pan=mono|c0=c0,highpass=f=70[v]']
    buses = {'main': [], 'lite': [], 'low': []}
    for i, c in enumerate(cues, 1):
        trim = f",atrim=0:{c['dur']:.3f},afade=t=out:st={max(0.0, c['dur'] - 0.12):.3f}:d=0.12" if c.get('dur') else ''
        fc.append(f"[{i}]aresample=48000,pan=mono|c0=0.5*c0+0.5*c1{trim},volume={c['gain']}dB,adelay={int(c['t'] * 1000)}:all=1[s{i}]")
        buses[c['bus']].append(f'[s{i}]')
    mix_in = ['[v]']
    for name, ins in buses.items():
        if ins:
            fc.append(''.join(ins) + f'amix=inputs={len(ins)}:normalize=0,{LP[name]}[b_{name}]')
            mix_in.append(f'[b_{name}]')
    n_in = len(cues) + 1
    if a.music:
        # Dev's music recipe: tape-slowed 5 %, muffled but punchy, ~14 LU under the voice, ducked under speech
        args += ['-ss', str(a.music_start), '-i', a.music]
        fc.append(f'[{n_in}]aresample=48000,pan=mono|c0=0.5*c0+0.5*c1,asetrate=45600,aresample=48000,highpass=f=40,'
                  f'lowpass=f=3000:p=2,lowpass=f=6000,volume=-16dB,afade=t=out:st={max(0, dur - 0.9):.2f}:d=0.9[mus]')
        fc.append('[v]asplit=2[v][vkey]')
        fc.append('[mus][vkey]sidechaincompress=threshold=0.03:ratio=4:attack=30:release=350[duck]')
        mix_in.append('[duck]')
    fc.append(''.join(mix_in) + f'amix=inputs={len(mix_in)}:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000,'
              'pan=stereo|c0=c0|c1=c0[out]')
    mix = os.path.join(Wd, 'mix.wav')
    args += ['-filter_complex', ';'.join(fc), '-map', '[out]', '-t', f'{dur:.3f}', '-c:a', 'pcm_s16le', mix]
    run(args)

    name = os.path.basename(P['root'].rstrip('/'))
    final = os.path.join(P['out'], f'{name}_final.mp4')
    run([ffmpeg_bin(), '-i', os.path.join(Wd, 'picture.mp4'), '-i', mix, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
         '-c:a', 'aac', '-b:a', '320k', '-shortest', '-movflags', '+faststart', final])
    print(f'{len(cues)} SFX cues -> {cues_path}')
    for c in cues:
        print(f'  {c["t"]:6.2f}s  {c["kind"]:<10} {c["file"]}  {c["gain"]} dB')
    print(f'FINAL: {final}')


if __name__ == '__main__':
    main()
