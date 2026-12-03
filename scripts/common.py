"""Shared helpers for The Yapper Editor: paths, ffmpeg I/O, fonts, Dev's motion curves, compositing.

Only numpy, opencv and Pillow are needed here. Every other script imports this file.
"""
import json, os, shutil, subprocess, sys
import numpy as np

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(SKILL, 'fonts')
SFX_DIR = os.path.join(SKILL, 'sfx', 'priority')
FACE_MODEL = os.path.join(SKILL, 'models', 'face_landmarker.task')

W, H, FPS = 1080, 1920, 30          # output: 9:16; FPS follows the raw (24/25/30), see project()
PW, PH = 1296, 2304                 # A-roll plate = 1.2x output, so pushes stay sharp


# ------------------------------------------------------------------ project folders
def project(path):
    """A project is a folder with the raw video in it. Returns dict of standard paths (creates work/ and out/)."""
    root = os.path.abspath(path)
    if os.path.isfile(root):
        root = os.path.dirname(root)
    p = dict(root=root, work=os.path.join(root, 'work'), out=os.path.join(root, 'out'),
             assets=os.path.join(root, 'assets'), qa=os.path.join(root, 'work', 'qa'))
    for k in ('work', 'out', 'qa'):
        os.makedirs(p[k], exist_ok=True)
    f = os.path.join(p['work'], 'fps.json')
    p['fps'] = json.load(open(f))['fps'] if os.path.exists(f) else 30
    return p


def pick_fps(src_fps):
    """Keep the raw's own frame rate (24/25/30) so nothing judders; anything else -> 30."""
    for f in (24, 25, 30):
        if abs(src_fps - f) < 0.6:
            return f
    return 30


def jload(path, default=None):
    if not os.path.exists(path):
        if default is not None:
            return default
        sys.exit(f'missing {path}')
    with open(path) as f:
        return json.load(f)


def jsave(obj, path):
    with open(path, 'w') as f:
        json.dump(obj, f, indent=1)


# ------------------------------------------------------------------ ffmpeg
def ffmpeg_bin(name='ffmpeg'):
    b = shutil.which(name)
    if not b:
        sys.exit(f'{name} not found. Install it (macOS: brew install ffmpeg) and run again.')
    return b


def run(args, quiet=True):
    if quiet and args[0].endswith('ffmpeg'):
        args = [args[0], '-v', 'error', '-y'] + args[1:]
    subprocess.run(args, check=True)


def probe(path):
    out = subprocess.run([ffmpeg_bin('ffprobe'), '-v', 'error', '-print_format', 'json', '-show_streams',
                          '-show_format', path], capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    v = next((s for s in d['streams'] if s['codec_type'] == 'video'), None)
    a = next((s for s in d['streams'] if s['codec_type'] == 'audio'), None)
    rot = 0
    if v:
        for sd in v.get('side_data_list', []) or []:
            if 'rotation' in sd:
                rot = int(sd['rotation'])
        rot = int(v.get('tags', {}).get('rotate', rot))
    info = dict(duration=float(d['format']['duration']), has_audio=a is not None)
    if v:
        w, h = int(v['width']), int(v['height'])
        if abs(rot) in (90, 270):
            w, h = h, w
        num, den = v.get('avg_frame_rate', v['r_frame_rate']).split('/')
        info.update(width=w, height=h, fps=float(num) / max(1.0, float(den)))
    return info


def read_audio(path, sr=48000):
    """Mono float32 samples of any media file."""
    raw = subprocess.run([ffmpeg_bin(), '-v', 'error', '-i', path, '-vn', '-ac', '1', '-ar', str(sr), '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def write_wav(path, x, sr=48000):
    p = subprocess.Popen([ffmpeg_bin(), '-v', 'error', '-y', '-f', 'f32le', '-ar', str(sr), '-ac', '1', '-i', '-',
                          '-c:a', 'pcm_s24le', path], stdin=subprocess.PIPE)
    p.stdin.write(np.asarray(x, np.float32).tobytes()); p.stdin.close(); p.wait()


def frame_reader(path, w, h, start=0.0, fps=None, pix='rgb24'):
    args = [ffmpeg_bin(), '-v', 'quiet']               # quiet: stopping early (partial renders) is not an error
    if start > 0:
        args += ['-ss', f'{start:.4f}']
    args += ['-i', path]
    vf = [f'scale={w}:{h}:flags=bicubic']
    if fps:
        vf.insert(0, f'fps={fps}')
    args += ['-vf', ','.join(vf), '-f', 'rawvideo', '-pix_fmt', pix, '-']
    p = subprocess.Popen(args, stdout=subprocess.PIPE, bufsize=w * h * 3)
    ch = 3 if pix == 'rgb24' else 1
    def gen():
        while True:
            b = p.stdout.read(w * h * ch)
            if len(b) < w * h * ch:
                break
            yield np.frombuffer(b, np.uint8).reshape(h, w, ch) if ch == 3 else np.frombuffer(b, np.uint8).reshape(h, w)
    return gen()


def frame_writer(path, w=W, h=H, fps=30, crf=16):
    return subprocess.Popen([ffmpeg_bin(), '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}',
                             '-r', str(fps), '-i', '-', '-c:v', 'libx264', '-crf', str(crf), '-preset', 'medium',
                             '-pix_fmt', 'yuv420p', '-movflags', '+faststart', path], stdin=subprocess.PIPE)


def db_envelope(x, sr=48000, hop=0.01):
    """RMS level in dBFS every 10 ms."""
    n = int(sr * hop)
    m = len(x) // n
    r = np.sqrt(np.mean(x[:m * n].reshape(m, n) ** 2, axis=1) + 1e-12)
    return 20 * np.log10(r + 1e-9)


# ------------------------------------------------------------------ Dev's motion curves (fitted to his AE speed graphs)
def _bezier(x1, y1, x2, y2, n=4001):
    s = np.linspace(0.0, 1.0, n)
    bx = 3 * (1 - s) ** 2 * s * x1 + 3 * (1 - s) * s ** 2 * x2 + s ** 3
    by = 3 * (1 - s) ** 2 * s * y1 + 3 * (1 - s) * s ** 2 * y2 + s ** 3
    return lambda t: float(np.interp(np.clip(t, 0.0, 1.0), bx, by))

# A "Snap": slow start, fast middle, long slow end. AE: out influence 76 %, in influence 93 %. THE default.
A = _bezier(0.76, 0.0, 0.07, 1.0)
# B "Land": 2-3 frame ramp, long smooth settle. AE: out 10 %, in 95 %.
B = _bezier(0.10, 0.0, 0.05, 1.0)
# C "Launch": exponential ease-in, max speed on the last frame (exits). AE: out 100 %, linear in.
def C(t):
    t = float(np.clip(t, 0.0, 1.0))
    return 0.0 if t <= 0 else (2.0 ** (10.0 * t - 10.0) - 2.0 ** -10.0) / (1 - 2.0 ** -10.0)

def inout(t):
    """Cosine ease in-out for slow camera pushes."""
    t = float(np.clip(t, 0.0, 1.0))
    return 0.5 - 0.5 * np.cos(np.pi * t)

def spring(t, t0, a, b, dur=0.6, zeta=0.85):
    """Near-critically damped spring, <= ~4 % overshoot, settles in ~dur."""
    if t <= t0:
        return a
    x = (t - t0) / max(dur, 1e-6) * 7.0
    wd = np.sqrt(max(1e-6, 1 - zeta ** 2))
    y = 1 - np.exp(-zeta * x) * (np.cos(wd * x) + zeta / wd * np.sin(wd * x))
    return a + (b - a) * y

def clamp01(x):
    return max(0.0, min(1.0, float(x)))

def prog(t, t0, dur, curve=A):
    p = clamp01((t - t0) / dur) if dur > 0 else float(t >= t0)
    return curve(p) if curve else p


# ------------------------------------------------------------------ fonts
from PIL import Image, ImageDraw, ImageFont, ImageFilter  # noqa: E402

_fc = {}
def font(size, weight=600, family='inter', italic=False):
    """Inter (variable) or Bodoni Moda Italic. weight 100-900."""
    k = (family, size, weight, italic)
    if k in _fc:
        return _fc[k]
    if family == 'bodoni':
        f = ImageFont.truetype(os.path.join(FONTS, 'BodoniModa-Italic-Variable.ttf'), size)
        axes = {'wght': weight, 'opsz': 72}
    else:
        fn = 'Inter-Italic-Variable.ttf' if italic else 'Inter-Variable.ttf'
        f = ImageFont.truetype(os.path.join(FONTS, fn), size)
        axes = {'wght': weight, 'opsz': 32 if size >= 48 else 14}
    try:
        names = [a.get('name', b'').decode() if isinstance(a.get('name'), bytes) else a.get('name', '') for a in f.get_variation_axes()]
        vals = []
        for a, n in zip(f.get_variation_axes(), names):
            key = 'wght' if 'eight' in n else 'opsz' if ('ptical' in n or 'opsz' in n) else None
            v = axes.get(key, a.get('default', a['minimum']))
            vals.append(max(a['minimum'], min(a['maximum'], v)))
        f.set_variation_by_axes(vals)
    except Exception:
        pass
    _fc[k] = f
    return f


def ink(fnt, s, tracking=0.0):
    """Ink bounding box of a string drawn at (0,0) with optional tracking (em fraction). -> (x0,y0,x1,y1)"""
    if not tracking:
        return fnt.getbbox(s)
    x, boxes = 0.0, []
    for ch in s:
        b = fnt.getbbox(ch)
        boxes.append((x + b[0], b[1], x + b[2], b[3]))
        x += fnt.getlength(ch) + tracking * fnt.size
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def draw_text(d, xy, s, fnt, fill, tracking=0.0):
    if not tracking:
        d.text(xy, s, font=fnt, fill=fill); return
    x, y = xy
    for ch in s:
        d.text((x, y), ch, font=fnt, fill=fill)
        x += fnt.getlength(ch) + tracking * fnt.size


# ------------------------------------------------------------------ compositing (float32 RGB 0..1 frames, uint8 RGBA sprites)
def over(dst, src, x, y, opacity=1.0):
    h, w = src.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(dst.shape[1], x + w), min(dst.shape[0], y + h)
    if x1 <= x0 or y1 <= y0 or opacity <= 0:
        return
    s = src[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32) / 255.0
    a = s[..., 3:4] * opacity
    dst[y0:y1, x0:x1] = dst[y0:y1, x0:x1] * (1 - a) + s[..., :3] * a


def warp_over(dst, src, M2, opacity=1.0):
    """Composite a uint8 RGBA sprite through a 2x3 affine (premultiplied, clean edges)."""
    import cv2
    if opacity <= 0:
        return
    s = src.astype(np.float32) / 255.0
    pm = np.dstack([s[..., :3] * s[..., 3:4], s[..., 3:4]])
    out = cv2.warpAffine(pm, M2, (dst.shape[1], dst.shape[0]), flags=cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    a = out[..., 3:4] * opacity
    dst[:] = dst * (1 - a) + out[..., :3] * opacity


def affine(cx, cy, sx, sy, ox, oy, rot=0.0):
    """Affine mapping sprite point (ox,oy) to frame point (cx,cy), scale sx/sy, rotation in radians."""
    c, s = np.cos(rot), np.sin(rot)
    Am = np.array([[sx * c, -sy * s], [sx * s, sy * c]], np.float32)
    t = np.array([cx, cy], np.float32) - Am @ np.array([ox, oy], np.float32)
    return np.hstack([Am, t[:, None]]).astype(np.float32)


def rgba(img):
    return np.asarray(img.convert('RGBA'))


def rounded_mask(w, h, r, ss=3):
    m = Image.new('L', (w * ss, h * ss), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], r * ss, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def with_shadow(img, blur=18, alpha=0.30, dy=6, pad=40):
    w, h = img.size
    out = Image.new('RGBA', (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    sh = Image.new('RGBA', out.size, (0, 0, 0, 0))
    a = img.split()[3].point(lambda v: int(v * alpha))
    sh.paste(Image.new('RGBA', (w, h), (0, 0, 0, 255)), (pad, pad + dy), a)
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    out.alpha_composite(img, (pad, pad))
    return out


def soft_halo(img, radius=10, alpha=0.55):
    """Very soft black border behind white text over busy footage (Dev: dilated, blurred halo)."""
    a = img.split()[3]
    halo = Image.new('RGBA', img.size, (0, 0, 0, 0))
    halo.putalpha(a.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(radius)).point(lambda v: int(v * alpha)))
    out = Image.new('RGBA', img.size, (0, 0, 0, 0))
    out.alpha_composite(halo); out.alpha_composite(img)
    return out


def cover(img, w, h, cx=0.5, cy=0.5):
    """Cover-crop an RGB numpy image to w x h (never squash). cx/cy = focus 0..1."""
    import cv2
    ih, iw = img.shape[:2]
    s = max(w / iw, h / ih)
    nw, nh = int(np.ceil(iw * s)), int(np.ceil(ih * s))
    r = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    x0 = int(np.clip(cx * nw - w / 2, 0, nw - w)); y0 = int(np.clip(cy * nh - h / 2, 0, nh - h))
    return r[y0:y0 + h, x0:x0 + w]
