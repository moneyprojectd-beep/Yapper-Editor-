"""Step 6. Render the edit from work/plan.json (picture only; sfx.py adds the sound and muxes the final).

    python render.py <project-folder> [--from 0] [--to 999] [--draft]

plan.json (all times come from work/words_final.json word indexes (written by verify.py), or seconds with "start"/"end"):
{
  "captions": true,                 # simple white captions below the chin (hidden under B-roll and screenshots)
  "caption_y": "auto",              # or a pixel y (1080x1920 frame) for the caption centre
  "push": 0.04,                     # slow push-in / pull-out per take on the talking head (0 = off)
  "center": true,                   # face dead centre in every take (one shared zoom, max_zoom 1.3), eyes at eye_y 0.42
  "beats": [
    {"type": "broll", "from_word": 12, "to_word": 25, "asset": "assets/desk.mp4", "asset_in": 1.5,
     "text": {"style": "sandwich", "top": "the one", "hero": "SYSTEM", "bottom": "that scales"}},
    {"type": "screenshot", "from_word": 30, "to_word": 44, "assets": ["assets/views.png"],
     "layout": "chest", "flash": true, "crop": [[0, 0.1, 1, 0.6]]},
    {"type": "screenshot", "from_word": 50, "to_word": 61, "assets": ["assets/dm.png"], "layout": "full",
     "zoom": {"at_word": 55, "focus": [0.5, 0.7], "amount": 1.5}},
    {"type": "graphic", "from_word": 70, "to_word": 84, "mode": "race", "start_word": 72},
    {"type": "graphic", "from_word": 90, "to_word": 99, "mode": "jump", "to": 80, "start_word": 94},
    {"type": "transition", "at_word": 62, "kind": "sweep"}
  ]
}
Text styles: sandwich | kicker | serif | quote  (see references/broll-and-screenshots.md)
Screenshot + graphic layouts: chest (below the chin) | behind (tucked behind the speaker's head/shoulders, person matte)
Transition kinds: sweep (film-burn light sweep + white flash) | flash (white flash only)
"""
import argparse, os, sys
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa
from analyze import norm

ap = argparse.ArgumentParser()
ap.add_argument('project')
ap.add_argument('--from', dest='t0', type=float, default=0.0)
ap.add_argument('--to', dest='t1', type=float, default=1e9)
ap.add_argument('--draft', action='store_true', help='no motion blur, faster, for checking timing')
ARGS = ap.parse_args()
P = project(ARGS.project); WD = P['work']; FPS = P['fps']
CM = jload(os.path.join(WD, 'cutmap.json')); SEGS = CM['segments']; DUR = CM['duration']
WO = jload(os.path.join(WD, 'words_final.json')) if os.path.exists(os.path.join(WD, 'words_final.json')) else jload(os.path.join(WD, 'words_out.json'))
GZ = jload(os.path.join(WD, 'gaze.json'))
PLAN = jload(os.path.join(WD, 'plan.json'))
NF = int(round(DUR * FPS))
EVENTS = []
JUMPS = [s['out_in'] for s in SEGS[1:]]


def ev(t, kind, **kw):
    EVENTS.append(dict(t=round(float(t), 3), kind=kind, **kw))


def asset_path(p):
    return p if os.path.isabs(p) else os.path.join(P['root'], p)


# ------------------------------------------------------------------ timing helpers
def snap(t, tol=0.25):
    """Scene edges land ON a jump cut of the take when one is near (a scene ending 1 frame early shows the old take = glitch)."""
    best = min(JUMPS + [0.0, DUR], key=lambda j: abs(j - t))
    return best if abs(best - t) <= tol else t


def span(b):
    if 'start' in b:
        a = float(b['start'])
    else:
        a = WO[int(b['from_word'])]['s'] - 1 / FPS
    if 'end' in b:
        e = float(b['end'])
    else:
        k = int(b['to_word'])
        e = WO[k + 1]['s'] - 1 / FPS if k + 1 < len(WO) else DUR
    a, e = snap(max(0.0, a)), snap(min(DUR, e))
    if b['type'] == 'broll':                           # a B-roll that touches a voice-only line covers ALL of it
        for s_ in SEGS:
            if s_['vo'] and a < s_['out_out'] and e > s_['out_in']:
                a, e = min(a, s_['out_in']), max(e, s_['out_out'])
    return round(a * FPS) / FPS, round(e * FPS) / FPS


def word_t(k):
    return WO[int(k)]['s'] - 1 / FPS


# ------------------------------------------------------------------ face on the output timeline
ROWS = GZ['rows']; RT = np.array([r['t'] for r in ROWS])
def face_at(t):
    seg = next((s for s in SEGS if s['out_in'] <= t < s['out_out']), SEGS[-1])
    st = seg['src_in'] + (t - seg['out_in'])
    i = int(np.clip(np.searchsorted(RT, st), 0, len(ROWS) - 1))
    for d in (0, -1, 1, -2, 2, -3, 3):
        r = ROWS[int(np.clip(i + d, 0, len(ROWS) - 1))]
        if 'cx' in r:
            return r
    return None


def seg_index(t):
    for s in SEGS:
        if s['out_in'] <= t < s['out_out']:
            return s['k']
    return SEGS[-1]['k']


SEG_CX, SEG_EYE = {}, {}
for s in SEGS:
    rs = [face_at(t) for t in np.arange(s['out_in'], s['out_out'], 0.1)]
    rs = [r for r in rs if r]
    SEG_CX[s['k']] = float(np.median([r['cx'] for r in rs])) if rs else 0.5
    SEG_EYE[s['k']] = float(np.median([r['eye'] for r in rs])) if rs else 0.42

# CENTRE THE SPEAKER: one shared zoom for the whole video (face stays the same size cut to cut) that is just big
# enough to put the face dead centre in (almost) every take; eyes sit at the same height in every take.
EYE_Y = float(PLAN.get('eye_y', 0.42))               # eye line as a share of frame height
if PLAN.get('center', True):
    need = []
    for k_, cx_ in SEG_CX.items():
        half = min(cx_, 1 - cx_)                     # room on the tighter side
        need.append(0.5 / max(half, 0.05))
        ey = SEG_EYE[k_]
        need.append(max(EYE_Y / max(ey, 0.05), (1 - EYE_Y) / max(1 - ey, 0.05)))
    BASE_Z = float(np.clip(np.percentile(need, 90), 1.0, float(PLAN.get('max_zoom', 1.3))))
else:
    BASE_Z = 1.0


def crop_box(t):
    """Speaker centred, plus one slow ease-in-out push per take (alternating in/out). Never a punch-in on the cut."""
    k = seg_index(t); s = SEGS[k]; push = float(PLAN.get('push', 0.04))
    p = inout((t - s['out_in']) / max(0.1, s['out_out'] - s['out_in']))
    z = BASE_Z * (1 + push * (p if k % 2 == 0 else 1 - p))
    cw, ch = PW / z, PH / z
    if PLAN.get('center', True):
        cx = np.clip(SEG_CX[k] * PW, cw / 2, PW - cw / 2)
        y0 = np.clip(SEG_EYE[k] * PH - EYE_Y * ch, 0, PH - ch)
    else:
        cx = np.clip(0.5 * PW + 0.6 * (SEG_CX[k] - 0.5) * PW, cw / 2, PW - cw / 2); y0 = (PH - ch) / 2
    return cw, ch, cx - cw / 2, y0


def aroll(fr, t):
    cw, ch, x0, y0 = crop_box(t)
    M2 = np.array([[W / cw, 0, -x0 * W / cw], [0, H / ch, -y0 * H / ch]], np.float32)
    return cv2.warpAffine(fr, M2, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def face_px(t, key):
    r = face_at(t)
    if not r:
        return None
    cw, ch, x0, y0 = crop_box(t)
    if key == 'cx':
        return (r['cx'] * PW - x0) * W / cw
    return (r[key] * PH - y0) * H / ch


# ------------------------------------------------------------------ captions: white Inter SemiBold, 1-2 words, under the chin, no animation
def caption_cards():
    cards, cur = [], []
    for i, w in enumerate(WO):
        cur.append(w)
        nxt = WO[i + 1] if i + 1 < len(WO) else None
        brk = (len(cur) == 2 or w['w'][-1:] in '.,?!:;' or nxt is None or nxt['s'] - w['e'] > 0.35
               or nxt.get('seg', -1) != w.get('seg', -1)                      # never across a jump cut
               or (nxt['w'][:1].isupper() and norm(nxt['w']) not in ('i', "i'm", "i'll", "i've", "i'd")))
        if brk:
            txt = ' '.join(x['w'].strip('.,?!:;"') for x in cur if x['w'].strip()).strip()
            cards.append([cur[0]['s'] - 1 / FPS, cur[-1]['e'], txt]); cur = []
    for a, b in zip(cards, cards[1:]):
        a[1] = b[0] if b[0] - a[1] < 0.5 else a[1] + 0.12
    return cards


CARDS = caption_cards()
if PLAN.get('caption_y', 'auto') == 'auto':
    ch_ = [face_px(t, 'chin') for t in np.arange(0, DUR, 0.2)]
    ch_ = [c for c in ch_ if c is not None]
    CAP_Y = int(np.clip((np.percentile(ch_, 99.5) if ch_ else 1270) + 70, 1150, 1500))   # below the LOWEST chin (Dev: below the chin always wins)
else:
    CAP_Y = int(PLAN['caption_y'])
_capc = {}
def caption_sprite(s):
    if s not in _capc:
        f = font(62, 600); b = f.getbbox(s)
        im = Image.new('RGBA', (b[2] - b[0] + 60, b[3] - b[1] + 60), (0, 0, 0, 0))
        sh = Image.new('RGBA', im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((30 - b[0], 30 - b[1] + 3), s, font=f, fill=(0, 0, 0, 90))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
        ImageDraw.Draw(im).text((30 - b[0], 30 - b[1]), s, font=f, fill=(255, 255, 255, 255))
        _capc[s] = rgba(im)
    return _capc[s]


# ------------------------------------------------------------------ B-roll text designs (fixed layout, words land as spoken)
def text_elements(spec):
    """-> list of (string, font, tracking, colour). Lines are stacked by INK with one shared gap (symmetric)."""
    st = spec.get('style', 'sandwich'); white = (255, 255, 255, 255)
    hero_col = (255, 115, 0, 255) if spec.get('accent') else white
    E = []
    if st == 'sandwich':
        if spec.get('top'): E.append((spec['top'].upper(), font(30, 600), 0.22, white))
        E.append((spec['hero'].upper(), font(128, 800), -0.02, hero_col))
        if spec.get('bottom'): E.append((spec['bottom'].upper(), font(30, 600), 0.22, white))
    elif st == 'kicker':
        E.append((spec.get('top', ''), font(44, 500), -0.01, white))
        E.append((spec['hero'], font(136, 800), -0.03, hero_col))
    elif st == 'serif':
        if spec.get('top'): E.append((spec['top'], font(42, 500), -0.01, white))
        E.append((spec['hero'], font(150, 500, 'bodoni'), -0.01, hero_col))
        if spec.get('bottom'): E.append((spec['bottom'], font(42, 500), -0.01, white))
    elif st == 'quote':
        words = spec['text'].split(); lines, cur = [], []
        for w in words:
            if len(' '.join(cur + [w])) > 14 and cur:
                lines.append(cur); cur = []
            cur.append(w)
        lines.append(cur)
        for k, ln in enumerate(lines):
            E.append((' '.join(ln), font(78, 800 if k % 2 == 0 else 400), -0.02, white))
    return E


def layout_block(E, gap=12):
    """Measure each line by ink and stack with one gap. -> sprites [(rgba, x, y)] relative to block centre, block h."""
    boxes = [ink(f, s, tr) for s, f, tr, c in E]
    hs = [b[3] - b[1] for b in boxes]
    total = sum(hs) + gap * (len(E) - 1)
    y = -total / 2; out = []
    for (s, f, tr, col), b, h in zip(E, boxes, hs):
        w = b[2] - b[0]
        im = Image.new('RGBA', (int(w + 60), int(h + 60)), (0, 0, 0, 0))
        draw_text(ImageDraw.Draw(im), (30 - b[0], 30 - b[1]), s, f, col, tr)
        im = soft_halo(im, 12, 0.5)
        out.append((rgba(im), -im.width / 2, y - 30))
        y += h + gap
    return out, total


def clean_space_y(frame, block_h):
    """Pick the calmest band (least detail) for the text block, inside the safe zone."""
    g = cv2.cvtColor((frame * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
    e = np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1))
    best, by = 1e18, 0.3 * H
    for yc in np.linspace(0.16 * H, 0.70 * H - block_h / 2, 9):
        a, b = int(yc - block_h / 2 - 20), int(yc + block_h / 2 + 20)
        sc = float(e[max(0, a):b, int(0.12 * W):int(0.82 * W)].mean()) * (1 + 0.15 * abs(yc / H - 0.33))
        if sc < best:
            best, by = sc, yc
    return by


# ------------------------------------------------------------------ beats
class Broll:
    def __init__(self, b):
        self.a, self.e = span(b); self.b = b
        self.path = asset_path(b['asset'])
        self.still = os.path.splitext(self.path)[1].lower() in ('.png', '.jpg', '.jpeg', '.webp', '.heic')
        self.reader = None; self.last = None; self.n = 0
        if self.still:
            im = cv2.imread(self.path)[:, :, ::-1]
            self.img = cover(im, int(W * 1.06), int(H * 1.06), *b.get('focus', [0.5, 0.5]))
        else:
            info = probe(self.path)
            avail = info['duration'] - float(b.get('asset_in', 0))
            if avail < self.e - self.a:
                print(f'  ! B-roll {b["asset"]} has {avail:.1f} s from asset_in, beat needs {self.e - self.a:.1f} s: '
                      f'last frame holds (ask for a longer clip)')
        self.text = None
        if b.get('text'):
            E = text_elements(b['text'])
            self.sprites, self.bh = layout_block(E)
            spoken = [w for w in WO if self.a <= w['s'] < self.e]
            self.reveal = []
            for k, (s, *_r) in enumerate(E):
                first = norm(s.split()[0]) if s.split() else ''
                hit = next((w for w in spoken if norm(w['w']) == first), None)
                t = (hit['s'] - 1 / FPS) if hit else self.a + 0.12 + k * min(0.45, (self.e - self.a) / (len(E) + 1))
                self.reveal.append(max(self.a, t))
            self.reveal = list(np.maximum.accumulate(self.reveal))  # lines never land out of order
            self.text = b['text']
        ev(self.a, 'broll_in')
        if self.text:
            for k, t in enumerate(self.reveal):
                ev(t, 'text_hero' if len(self.sprites) > 1 and k == (1 if len(self.sprites) > 2 else len(self.sprites) - 1) else 'text_word')

    def frame(self, t):
        if self.still:
            p = inout((t - self.a) / max(0.1, self.e - self.a))
            z = 1.0 + 0.04 * p; cw, ch = W * 1.06 / z, H * 1.06 / z
            x0, y0 = (W * 1.06 - cw) / 2, (H * 1.06 - ch) / 2
            M2 = np.array([[W / cw, 0, -x0 * W / cw], [0, H / ch, -y0 * H / ch]], np.float32)
            return cv2.warpAffine(self.img, M2, (W, H), flags=cv2.INTER_LINEAR).astype(np.float32) / 255
        if self.reader is None:
            fx, fy = self.b.get('focus', [0.5, 0.5])
            vf = (f'fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase:flags=bicubic,'
                  f'crop={W}:{H}:(iw-{W})*{fx}:(ih-{H})*{fy}')
            import subprocess
            self.proc = subprocess.Popen([ffmpeg_bin(), '-v', 'quiet', '-ss', f'{float(self.b.get("asset_in", 0)) + max(0, t - self.a):.3f}',
                                          '-i', self.path, '-vf', vf, '-an', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                                         stdout=subprocess.PIPE, bufsize=W * H * 3)
            self.reader = True
        want = int(round((t - self.a) * FPS))
        while self.n <= want:
            buf = self.proc.stdout.read(W * H * 3)
            if len(buf) == W * H * 3:
                self.last = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
            self.n += 1
        return self.last.astype(np.float32) / 255

    def draw_text(self, img, t):
        if not self.text:
            return
        if not hasattr(self, 'ty'):
            self.ty = self.text.get('y', 'auto')
            self.ty = clean_space_y(img, self.bh) if self.ty == 'auto' else float(self.ty)
        for (sp, x, y), r in zip(self.sprites, self.reveal):
            if t >= r:
                over(img, sp, int(W / 2 + x), int(self.ty + y))


def norm_layout(b):
    """Dev (2026-12-03): screenshots, cards and graphics sit BELOW THE CHIN (chest) or BEHIND the speaker (behind).
    Never full screen over a blurred background."""
    lay = b.get('layout', 'chest')
    if lay not in ('chest', 'behind'):
        print(f'  ! layout "{lay}" is not used in this style: placed "behind" the speaker instead')
        lay = 'behind'
    return lay


def head_box(a, e):
    """Median head top, chin, face centre and face width (output px) over a beat."""
    ts = np.arange(a, max(e, a + 0.1), 0.1)
    top = [v for v in (face_px(t, 'top') for t in ts) if v]; chin = [v for v in (face_px(t, 'chin') for t in ts) if v]
    cx = [v for v in (face_px(t, 'cx') for t in ts) if v]
    top = float(np.median(top)) if top else H * 0.25; chin = float(np.percentile(chin, 90)) if chin else H * 0.62
    return top, chin, (float(np.median(cx)) if cx else W / 2), 0.6 * (chin - top)


class Shots:
    """Authentic screenshot cards: rise in on curve A with motion blur, hold with drift, sudden 2-frame flash, cut out on a jump cut."""
    def __init__(self, b):
        self.a, self.e = span(b); self.b = b; self.layout = norm_layout(b)
        crops = b.get('crop', [None] * len(b['assets']))
        imgs = []
        for pth, cr in zip(b['assets'], crops):
            im = Image.open(asset_path(pth)).convert('RGBA')
            if cr:
                im = im.crop((int(cr[0] * im.width), int(cr[1] * im.height), int(cr[2] * im.width), int(cr[3] * im.height)))
            imgs.append(im)
        n = len(imgs)
        t0 = self.a
        htop, chin, fcx, fw = head_box(self.a, self.e)
        top_room = htop + 40 - H * 0.07                 # space above the head (card bottom tucks 40 px behind the hair)
        if self.layout == 'behind':
            if n == 1 and top_room >= 260:              # one card: above the head, its bottom edge behind the hair
                boxw, boxh = 620, min(520, top_room)
                cxs, cys = [fcx], [htop + 40 - boxh / 2]
            else:                                       # cards either side of the head, inner edge tucked behind it
                boxw, boxh = 400, 460
                off = fw / 2 + boxw * 0.38
                cxs = [fcx - off, fcx + off, fcx][:max(n, 1)]
                cys = [htop + boxh * 0.30, htop + boxh * 0.30 + 30, htop + 40 - min(boxh, max(200, top_room)) / 2][:max(n, 1)]
        else:  # chest: below the chin
            boxw = 780 if n == 1 else (400 if n == 2 else 300); boxh = 560
            cy0 = min(chin + 70 + boxh / 2, H * 0.80 - boxh / 2 + 40)
            step = boxw * 0.86
            cxs = [W / 2 + (k - (n - 1) / 2) * step for k in range(n)]
            cys = [cy0 + (k % 2) * (26 if n > 1 else 0) for k in range(n)]
        self.cards = []
        for k, im in enumerate(imgs):
            s = min(boxw / im.width, boxh / im.height)
            im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
            r = max(10, int(min(im.size) * 0.045))
            m = rounded_mask(im.width, im.height, r)
            a = im.split()[3].point(lambda v: v) if im.mode == 'RGBA' else None
            card = Image.new('RGBA', im.size, (0, 0, 0, 0)); card.paste(im, (0, 0), m)
            card = with_shadow(card, blur=16, alpha=0.30, dy=6, pad=34)
            self.cards.append(dict(img=rgba(card), cx=float(np.clip(cxs[k % len(cxs)], card.width / 2 - 30, W - card.width / 2 + 30)),
                                   cy=float(max(H * 0.07 + card.height / 2 - 34, cys[k % len(cys)])), t=self.a + 0.08 * k))
        self.land = self.cards[-1]['t'] + 0.5
        self.flash = b.get('flash', False)
        self.zoom = b.get('zoom')
        if self.zoom:
            self.zt = word_t(self.zoom['at_word']) if 'at_word' in self.zoom else self.a + 0.8
        ev(self.a, 'card_in', n=n)
        for c in self.cards[1:]:
            ev(c['t'] + 0.25, 'card_tick')
        if self.flash:
            ev(self.land, 'card_flash')
        if self.zoom:
            ev(self.zt, 'zoom', dur=0.9)
        ev(self.e, 'scene_out')

    def moving(self, t):
        return any(c['t'] <= t < c['t'] + 0.55 for c in self.cards) or (self.zoom and self.zt <= t < self.zt + 0.95)

    def draw(self, img, base, t):
        zp = prog(t, self.zt, 0.9, A) if self.zoom else 0.0      # ease out, hold, slow push into the one focus, hold
        for c in self.cards:
            if t < c['t']:
                continue
            p = prog(t, c['t'], 0.5, A)
            drift = 1 + 0.006 * max(0.0, t - c['t'] - 0.5)        # holds drift, never freeze
            sc0 = (0.94 + 0.06 * p) * drift
            im = c['img']; h, w = im.shape[:2]
            cx, cy = c['cx'], c['cy'] + (1 - p) * 150
            if zp > 0:
                fx, fy = self.zoom.get('focus', [0.5, 0.5])
                ox, oy = 34 + fx * (w - 68), 34 + fy * (h - 68)          # focus point on the card (34 = shadow pad)
                sx0, sy0 = cx + (ox - w / 2) * sc0, cy + (oy - h / 2) * sc0
                ax, ay = sx0, sy0                           # push into the focus where the card is (it never leaves its place)
                sc = sc0 * (1 + (min(1.3, float(self.zoom.get('amount', 1.2))) - 1) * zp)
                M2 = affine(ax, ay, sc, sc, ox, oy)
            else:
                M2 = affine(cx, cy, sc0, sc0, w / 2, h / 2)
            warp_over(img, im, M2, opacity=clamp01((t - c['t']) / 0.1))
            if self.flash and self.land <= t < self.land + 2 / FPS:          # sudden: 2 frames full white, no fade
                a = (im[..., 3] > 200).astype(np.float32)
                wa = cv2.warpAffine(a, M2, (W, H), flags=cv2.INTER_LINEAR)[..., None]
                img[:] = img * (1 - wa) + wa


class Bars:
    """Built-in graphic: the loading-bar metaphor (or any progress idea) on a clean white card in the chest area.
    mode "race": bar 1 fills steadily, bar 2 jumps to 80 % then crawls; both finish together.
    mode "jump": one bar jumps 0 -> `to` % fast (curve B) and a label lands over the filled part.
    Card rises in on curve A (motion blur), holds with drift, cuts out on a jump cut. Captions hide while it's up."""
    def __init__(self, b):
        self.a, self.e = span(b); self.b = b; self.mode = b.get('mode', 'race')
        self.t0 = word_t(b['start_word']) if 'start_word' in b else self.a + 0.55
        self.dur = float(b.get('dur', min(3.2, max(1.2, self.e - self.t0 - 0.4))))
        self.to = float(b.get('to', 80)) / 100
        self.labels = b.get('labels', ['LOADING BAR 1', 'LOADING BAR 2'])
        self.tag = b.get('label', f'0 → {int(self.to * 100)}%')
        chin = [face_px(t, 'chin') for t in np.arange(self.a, self.e, 0.1)]; chin = [c for c in chin if c]
        chin = float(np.percentile(chin, 90)) if chin else 1250
        self.layout = norm_layout(b)
        self.cw = 860; self.chh = 250 if self.mode == 'race' else 190
        if self.layout == 'chest':
            self.cy = min(chin + 60 + self.chh / 2, H * 0.82 - self.chh / 2); self.zoom = 1.0
        else:                                            # above the head, bottom edge tucked behind the hair
            htop, _c, self.fcx, _fw = head_box(self.a, self.e)
            room = htop + 40 - H * 0.07
            self.zoom = float(np.clip(room / (self.chh + 68), 0.6, 0.9))
            self.cy = htop + 40 - (self.chh + 68) * self.zoom / 2
        ev(self.a, 'card_in', n=1)
        if self.mode == 'race':
            for k in range(1, 9):                       # one tick per 10 % while bar 2 jumps
                ev(self.t0 + self.dur * 0.18 * B_inv(k / 8), 'bar_tick')
            ev(self.t0 + self.dur, 'text_hero')         # both land on 100 % together
        else:
            for k in range(1, int(self.to * 10) + 1):
                ev(self.t0 + 0.6 * B_inv(k / (self.to * 10)), 'bar_tick')
            ev(self.t0 + 0.6, 'text_hero')
        ev(self.e, 'scene_out')

    def fills(self, t):
        u = clamp01((t - self.t0) / self.dur)
        if self.mode == 'race':
            p1 = inout(u)
            p2 = 0.8 * B(clamp01(u / 0.18)) + 0.2 * inout(clamp01((u - 0.18) / 0.82))
            return [p1, p2]
        return [self.to * B(clamp01((t - self.t0) / 0.6))]

    def card(self, t):
        ss = 2; w, h = self.cw * ss, self.chh * ss
        im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        im.paste(Image.new('RGBA', (w, h), (250, 250, 250, 255)), (0, 0), rounded_mask(w, h, 30 * ss))
        d = ImageDraw.Draw(im)
        fills = self.fills(t)
        rows = len(fills); top = 78 * ss; gap = 100 * ss
        for r, p in enumerate(fills):
            y = top + r * gap
            lab = self.labels[r if self.mode == 'race' else -1]
            draw_text(d, (44 * ss, y - 44 * ss), lab, font(28 * ss, 600), (120, 120, 120, 255), 0.14)
            pct = f'{int(round(p * 100))}%'
            f = font(40 * ss, 700); bb = f.getbbox(pct)
            d.text((w - 44 * ss - (bb[2] - bb[0]) - bb[0], y - 54 * ss - bb[1] + 4 * ss), pct, font=f, fill=(15, 15, 15, 255))
            x0, x1, bh = 44 * ss, w - 44 * ss, 34 * ss
            d.rounded_rectangle([x0, y, x1, y + bh], bh // 2, fill=(228, 228, 228, 255))
            col = (255, 115, 0, 255) if (r == rows - 1) else (20, 20, 20, 255)
            if p > 0.005:
                d.rounded_rectangle([x0, y, x0 + max(bh, (x1 - x0) * p), y + bh], bh // 2, fill=col)
            if self.mode == 'jump' and t >= self.t0 + 0.6:
                xe = x0 + (x1 - x0) * self.to
                f2 = font(32 * ss, 700); tb = f2.getbbox(self.tag)
                d.text(((x0 + xe) / 2 - (tb[2] - tb[0]) / 2 - tb[0], y + bh + 14 * ss - tb[1]), self.tag, font=f2, fill=(255, 115, 0, 255))
        im = im.resize((self.cw, self.chh), Image.LANCZOS)
        return rgba(with_shadow(im, blur=16, alpha=0.28, dy=6, pad=34))

    def moving(self, t):
        return self.a <= t < self.a + 0.55

    def draw(self, img, base, t):
        p = prog(t, self.a, 0.5, A)
        sc = self.zoom * (0.94 + 0.06 * p) * (1 + 0.005 * max(0.0, t - self.a - 0.5))
        sp = self.card(t); h, w = sp.shape[:2]
        warp_over(img, sp, affine(W / 2, self.cy + (1 - p) * 150, sc, sc, w / 2, h / 2), opacity=clamp01((t - self.a) / 0.1))


def B_inv(y):
    """Time share at which curve B reaches y (for placing ticks on the frames the bar crosses each 10 %)."""
    lo, hi = 0.0, 1.0
    for _ in range(30):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if B(m) < y else (lo, m)
    return (lo + hi) / 2


class Transition:
    def __init__(self, b):
        t = word_t(b['at_word']) + 1 / FPS if 'at_word' in b else float(b['at'])
        self.t = snap(t, 0.3); self.kind = b.get('kind', 'sweep')
        ev(self.t, 'sweep' if self.kind == 'sweep' else 'flash')

    def apply(self, img, t, fi):
        if self.kind == 'sweep':
            return light_sweep(img, t, self.t, fi)
        return white_flash(img, t, self.t)


def white_flash(img, t, t_cut):
    """Very quick clean white flash: 0.08 s up to 92 %, 0.14 s down (the flash half of the light sweep)."""
    if not (t_cut - 0.08 <= t < t_cut + 0.14):
        return img
    fl = clamp01((t - (t_cut - 0.08)) / 0.08) if t < t_cut else 1 - clamp01((t - t_cut) / 0.14)
    fl = 0.92 * fl * fl
    return img * (1 - fl) + fl


def light_sweep(img, t, t_cut, fi):
    """devgotmoney film-burn light sweep + clean white flash (think-like-editor v19 / trial-reels v3). Exact port."""
    s0, s1 = t_cut - 0.20, t_cut + 0.22
    if not (s0 <= t < s1):
        return img
    k = (t - s0) / (s1 - s0); env = np.sin(np.pi * k)
    rng = np.random.default_rng(fi * 11 + 7); flick = 0.55 + 0.45 * rng.random()
    io = 0.5 - 0.5 * np.cos(np.pi * k)
    cols = [(255, 176, 90), (255, 120, 40), (232, 40, 42), (150, 20, 90), (255, 230, 200)]
    xs = np.arange(W, dtype=np.float32)
    add = np.zeros((1, W, 3), np.float32)
    for i in range(9):
        off = (i / 9 - 0.5) * 0.55
        x = (-0.35 + 1.70 * io + off) * W
        w = (18 + ((i * 37) % 5) * 22) * (1 + env) * W / 960
        prof = np.clip(1 - np.abs(xs - x) / w, 0, 1) * 0.85 * env * flick
        add[0] = 1 - (1 - add[0]) * (1 - prof[:, None] * np.array(cols[i % 5], np.float32) / 255)
    img = 1 - (1 - img) * (1 - add)                     # screen blend, full-height streaks
    return white_flash(img, t, t_cut)


# ------------------------------------------------------------------ build + render
BROLLS, SHOTS, TRANS = [], [], []
GRAPHICS = []
for b in PLAN.get('beats', []):
    if b['type'] == 'broll':
        BROLLS.append(Broll(b))
    elif b['type'] == 'screenshot':
        SHOTS.append(Shots(b))
    elif b['type'] == 'graphic':
        GRAPHICS.append(Bars(b))
    elif b['type'] == 'transition':
        TRANS.append(Transition(b))
for bb in BROLLS:
    if not any(t.t == bb.e for t in TRANS):
        ev(bb.e, 'broll_out')

# off-lens (vo) segments must be covered
for s in SEGS:
    if s['vo']:
        cov = [(x.a, x.e) for x in BROLLS]                  # only real B-roll footage covers a voice-only line
        bad = [t for t in np.arange(s["out_in"] + 0.01, s["out_out"] - 0.01, 0.1) if not any(a - 1e-3 <= t < e + 1e-3 for a, e in cov)]
        if bad:
            print(f'  ! S{s["k"]:02d} is voice-only (eyes off the lens) but {len(bad) / 10:.1f} s of it is not covered by B-roll')


CUR = {'matte': None}
MATTE_W, MATTE_H = 720, 1280


def matte_out(m, t):
    """Warp a matte frame (720x1280, same picture as the plate) through the A-roll's crop, like aroll()."""
    cw, ch, x0, y0 = crop_box(t); k = MATTE_W / PW
    M2 = np.array([[W / (cw * k), 0, -x0 * W / cw], [0, H / (ch * k), -y0 * H / ch]], np.float32)
    return cv2.warpAffine(m, M2, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32) / 255


def caption_hidden(t):
    return (any(x.a <= t < x.e for x in BROLLS) or any(x.a <= t < x.e for x in SHOTS + GRAPHICS if x.layout == 'chest')
            or not PLAN.get('captions', True))


def compose(base, t, fi):
    br = next((x for x in BROLLS if x.a <= t < x.e), None)
    img = br.frame(t) if br else base.copy()
    if br:
        br.draw_text(img, t)
    behind = False
    for s in SHOTS + GRAPHICS:
        if s.a <= t < s.e:
            s.draw(img, base, t); behind = behind or s.layout == 'behind'
    if behind and not br and CUR['matte'] is not None:   # the speaker in front: cards sit behind head and shoulders
        a_ = CUR['matte'][..., None]
        img[:] = img * (1 - a_) + base * a_
    if not caption_hidden(t):
        c = next((c for c in CARDS if c[0] <= t < c[1]), None)
        if c and c[2]:
            sp = caption_sprite(c[2])
            over(img, sp, int(W / 2 - sp.shape[1] / 2), int(CAP_Y - sp.shape[0] / 2))
    return img


def main():
    f0, f1 = int(ARGS.t0 * FPS), min(NF, int(ARGS.t1 * FPS))
    name = os.path.basename(P['root'].rstrip('/'))
    out = os.path.join(WD, 'picture.mp4') if (f0 == 0 and f1 == NF) else os.path.join(WD, f'picture_{f0}_{f1}.mp4')
    rd = frame_reader(os.path.join(WD, 'aroll_cut.mp4'), PW, PH, start=f0 / FPS)
    mrd = None
    if any(x.layout == 'behind' for x in SHOTS + GRAPHICS):
        mf = os.path.join(WD, 'matte.mkv')
        if not os.path.exists(mf) or os.path.getmtime(mf) < os.path.getmtime(os.path.join(WD, 'aroll_cut.mp4')):
            print('  building the person matte (for cards behind the speaker)')
            import subprocess
            subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'matte.py'), P['root']], check=True)
        mrd = frame_reader(mf, MATTE_W, MATTE_H, start=f0 / FPS, pix='gray')
    wr = frame_writer(out, fps=FPS)
    thumbs = []
    for fi in range(f0, f1):
        fr = next(rd, None)
        if fr is None:
            break
        t = fi / FPS
        base = aroll(fr, t).astype(np.float32) / 255
        if mrd is not None:
            mm = next(mrd, None)
            CUR['matte'] = matte_out(mm, t) if mm is not None else None
        if not ARGS.draft and any(s.a <= t < s.e and s.moving(t) for s in SHOTS + GRAPHICS):
            # 7 sub-frames over a 90-degree shutter (1/120 s): a little motion blur, never a smear
            out_img = sum(compose(base, min(max(t + d, 0.0), DUR - 1e-3), fi) for d in np.linspace(-1 / 240, 1 / 240, 7)) / 7
        else:
            out_img = compose(base, t, fi)
        for tr in TRANS:
            out_img = tr.apply(out_img, t, fi)
        u8 = (np.clip(out_img, 0, 1) * 255 + 0.5).astype(np.uint8)
        wr.stdin.write(u8.tobytes())
        if fi % int(FPS * 1.5) == 0:
            thumbs.append((t, Image.fromarray(u8).resize((216, 384))))
        if fi % 150 == 0:
            print(f'  {t:6.1f}/{DUR:.1f} s', flush=True)
    wr.stdin.close(); wr.wait()
    for b in BROLLS:
        if getattr(b, 'reader', None):
            b.proc.kill()
    cols = 10; rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * 216, rows * 410), (10, 10, 10)); d = ImageDraw.Draw(sheet)
    for k, (t, im) in enumerate(thumbs):
        sheet.paste(im, ((k % cols) * 216, (k // cols) * 410)); d.text(((k % cols) * 216 + 6, (k // cols) * 410 + 386), f'{t:.1f}s', font=font(20, 600), fill=(230, 230, 230))
    sheet.save(os.path.join(P['qa'], 'render_sheet.jpg'), quality=85)
    jsave(dict(duration=DUR, caption_y=CAP_Y, events=sorted(EVENTS, key=lambda e: e['t'])), os.path.join(WD, 'events.json'))
    print(f'picture: {out}\nevents: {len(EVENTS)} -> work/events.json   sheet: {os.path.join(P["qa"], "render_sheet.jpg")}')
    print(f'next: python sfx.py {P["root"]}')


if __name__ == '__main__':
    main()
