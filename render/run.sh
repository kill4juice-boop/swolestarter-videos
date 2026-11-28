#!/usr/bin/env bash
# Builds all 6 Reels and saves them to videos/ in this repo.
set -euo pipefail
sudo apt-get update
sudo apt-get install -y ffmpeg libcairo2-dev pkg-config
python3 -m venv .venv
. .venv/bin/activate
pip install pycairo pillow numpy scipy kokoro-onnx soundfile
mkdir -p render/fonts render/tts
curl -sSfL -o render/fonts/Anton-Regular.ttf https://github.com/google/fonts/raw/main/ofl/anton/Anton-Regular.ttf
curl -sSfL -o render/fonts/Poppins-Bold.ttf https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-Bold.ttf
curl -sSfL -o render/tts/kokoro.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx
curl -sSfL -o render/tts/voices.bin https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
export FONT_DIR="$PWD/render/fonts"
(cd render && python make3.py vo && python make3.py render)
mkdir -p videos
for f in render/final3/*-30-days.mp4; do cp "$f" "videos/$(basename "$f" -30-days.mp4).mp4"; done
git config user.name "render-bot"
git config user.email "render-bot@users.noreply.github.com"
git add videos
git commit -m "Rendered videos" || echo "nothing new"
git push
