#!/usr/bin/env bash
# The Yapper Editor - one-time setup.
# Installs the skill into ~/.claude/skills/yapper-editor (if run from elsewhere) and creates its Python environment.
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.claude/skills/yapper-editor"

say() { printf "\n\033[1m%s\033[0m\n" "$1"; }

say "1/4 Checking ffmpeg"
if ! command -v ffmpeg >/dev/null 2>&1 || ! command -v ffprobe >/dev/null 2>&1; then
  echo "ffmpeg is missing."
  echo "  macOS:   brew install ffmpeg        (no Homebrew? see https://brew.sh)"
  echo "  Windows: winget install ffmpeg      (then reopen the terminal)"
  echo "  Linux:   sudo apt install ffmpeg"
  exit 1
fi
ffmpeg -version | head -1

if ! command -v node >/dev/null 2>&1; then
  echo "Node.js is missing (needed for DGM Review, the review room). Install it: brew install node, or https://nodejs.org"
  echo "The editor still works without it; you just won't get the review room."
fi

say "2/4 Putting the skill where Claude Code finds it"
REAL_DEST="$( [ -d "$DEST" ] && cd "$DEST" && pwd -P || echo "$DEST")"
if [ "$(cd "$SRC" && pwd -P)" != "$REAL_DEST" ]; then
  mkdir -p "$HOME/.claude/skills"
  if [ -e "$DEST" ] && [ ! -L "$DEST" ]; then
    echo "$DEST already exists; updating its files (your my-style.md is kept)."
  fi
  mkdir -p "$DEST"
  rsync -a --exclude '.venv' --exclude '.git' --exclude 'my-style.md' --exclude 'review/data' --exclude 'review/config.json' "$SRC/" "$DEST/"
fi
cd "$DEST"

say "3/4 Python environment"
PY=""
for c in python3.12 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)' 2>/dev/null; then PY="$c"; break; fi
done
if command -v uv >/dev/null 2>&1; then
  uv venv -q --python 3.12 .venv
  uv pip install -q --python .venv/bin/python -r requirements.txt
elif [ -n "$PY" ]; then
  "$PY" -m venv .venv
  .venv/bin/python -m pip install -q --upgrade pip
  .venv/bin/python -m pip install -q -r requirements.txt
else
  echo "Python 3.10+ is missing. Install it from https://www.python.org/downloads/ (or: brew install python@3.12), then run this again."
  exit 1
fi

say "Models for cards behind the speaker"
mkdir -p models
[ -f models/rvm_mobilenetv3_fp32.onnx ] || curl -sSfL -o models/rvm_mobilenetv3_fp32.onnx \
  https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx || echo "(will retry on first use)"
[ -f models/selfie_segmenter.tflite ] || curl -sSfL -o models/selfie_segmenter.tflite \
  https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_segmenter/float16/latest/selfie_segmenter.tflite || echo "(will retry on first use)"

say "4/4 Checking"
.venv/bin/python -c "import faster_whisper, mediapipe, cv2, numpy, PIL, onnxruntime; print('all good')" 2>/dev/null

say "Done. Open Claude Code and say: edit my raw video <path-to-video>"
