#!/usr/bin/env bash
# Builds the videos named in render/GO (one job per word) and saves them to videos/ in this repo.
#   challenges = the six 30-day challenge Reels
#   levels     = Push-Up Levels 1-10
#   ranks      = Rank Check #1: push-up ranks
#   lung       = Lung Rank Check: hold your breath
set -euo pipefail
JOBS="$(cat render/GO 2>/dev/null || echo challenges)"
sudo apt-get update
sudo apt-get install -y ffmpeg libcairo2-dev pkg-config
python3 -m venv .venv
. .venv/bin/activate
pip install pycairo pillow numpy scipy kokoro-onnx soundfile
mkdir -p render/fonts render/tts videos
curl -sSfL -o render/fonts/Anton-Regular.ttf https://github.com/google/fonts/raw/main/ofl/anton/Anton-Regular.ttf
curl -sSfL -o render/fonts/Poppins-Bold.ttf https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-Bold.ttf
curl -sSfL -o render/tts/kokoro.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx
curl -sSfL -o render/tts/voices.bin https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
export FONT_DIR="$PWD/render/fonts"
for job in $JOBS; do
  case "$job" in
    challenges)
      (cd render && python make3.py vo && python make3.py render)
      for f in render/final3/*-30-days.mp4; do cp "$f" "videos/$(basename "$f" -30-days.mp4).mp4"; done
      ;;
    levels)
      (cd render && python levels.py vo && python levels.py render)
      cp render/out_levels/pushup-levels.mp4 videos/pushup-levels.mp4
      ;;
    ranks)
      (cd render && python ranks.py vo && python ranks.py render)
      cp render/out_ranks/pushup-ranks.mp4 videos/pushup-ranks.mp4
      ;;
    lung)
      (cd render && python lung.py vo && python lung.py render)
      cp render/out_lung/lung-rank-check.mp4 videos/lung-rank-check.mp4
      ;;
    *) echo "unknown job: $job" ;;
  esac
done
git config user.name "render-bot"
git config user.email "render-bot@users.noreply.github.com"
git add videos
git commit -m "Rendered videos: $JOBS" || echo "nothing new"
git push
