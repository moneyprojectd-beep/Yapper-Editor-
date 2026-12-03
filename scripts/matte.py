"""Person matte for "behind" layouts (cards tucked behind the speaker's head and shoulders).

    python matte.py <project-folder>

Robust Video Matting, gated by MediaPipe's person segmenter (a real video matte: temporally stable, no halos; per-frame segmentation leaves halos and
ghosts). Runs on work/aroll_cut.mp4 and writes work/matte.mkv (grey alpha, 720x1280, same frames as the cut).
The recurrent state resets at every jump cut so one take never ghosts into the next.
render.py runs this by itself when a plan uses layout "behind".
Model: models/rvm_mobilenetv3_fp32.onnx (install.sh downloads it; GPL-3.0, PeterL1n/RobustVideoMatting).
"""
import os, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa

MW, MH = 720, 1280
MODEL = os.path.join(SKILL, 'models', 'rvm_mobilenetv3_fp32.onnx')
URL = 'https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx'
SEG = os.path.join(SKILL, 'models', 'selfie_segmenter.tflite')
SEG_URL = 'https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_segmenter/float16/latest/selfie_segmenter.tflite'


def ensure_model():
    for path, url, what in ((MODEL, URL, 'matting model (15 MB)'), (SEG, SEG_URL, 'person segmenter (0.3 MB)')):
        if not os.path.exists(path):
            print(f'downloading the {what}, once')
            subprocess.run(['curl', '-sSfL', '-o', path, url], check=True)


def main():
    P = project(sys.argv[1]); Wd = P['work']; fps = P['fps']
    ensure_model()
    import onnxruntime as ort
    prov = [p for p in ('CoreMLExecutionProvider', 'CPUExecutionProvider') if p in ort.get_available_providers()]
    try:
        sess = ort.InferenceSession(MODEL, providers=prov)
    except Exception:
        sess = ort.InferenceSession(MODEL, providers=['CPUExecutionProvider'])
    import cv2, mediapipe as mp
    from mediapipe.tasks import python as mpp
    from mediapipe.tasks.python import vision
    seg = vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
        base_options=mpp.BaseOptions(model_asset_path=SEG), output_confidence_masks=True))
    kernel = np.ones((31, 31), np.uint8)
    cm = jload(os.path.join(Wd, 'cutmap.json'))
    starts = {int(round(s['out_in'] * fps)) for s in cm['segments']}
    out = os.path.join(Wd, 'matte.mkv')
    wr = subprocess.Popen([ffmpeg_bin(), '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'gray', '-s', f'{MW}x{MH}',
                           '-r', str(fps), '-i', '-', '-c:v', 'ffv1', out], stdin=subprocess.PIPE)
    dr = np.array([0.375], np.float32)
    rec = None
    for i, fr in enumerate(frame_reader(os.path.join(Wd, 'aroll_cut.mp4'), MW, MH)):
        if i in starts or rec is None:                     # new take: fresh recurrent state
            rec = [np.zeros((1, 1, 1, 1), np.float32)] * 4
        src = (fr.astype(np.float32) / 255).transpose(2, 0, 1)[None]
        fgr, pha, *rec = sess.run(None, {'src': src, 'r1i': rec[0], 'r2i': rec[1], 'r3i': rec[2], 'r4i': rec[3],
                                          'downsample_ratio': dr})
        # RVM gives the fine edges (hair); a widened person mask removes background RVM leaks on bright windows
        sm = np.squeeze(seg.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(fr)))
                        .confidence_masks[0].numpy_view()).astype(np.float32)
        gate = cv2.GaussianBlur(cv2.dilate((sm > 0.5).astype(np.uint8), kernel).astype(np.float32), (0, 0), 8)
        a = np.clip(pha[0, 0], 0, 1) * gate
        wr.stdin.write((a * 255 + 0.5).astype(np.uint8).tobytes())
        if i % (fps * 10) == 0:
            print(f'  matte {i / fps:5.1f} s', flush=True)
    wr.stdin.close(); wr.wait()
    print(f'matte: {out}')


if __name__ == '__main__':
    main()
