#!/usr/bin/env bash
# Swole Reflex Test: gym-lights reaction test. A = clean lights-out, B = one fake-out before the real go.
set -euo pipefail
FD="${FONT_DIR:-$PWD/render/fonts}"
mkdir -p "$FD"
for w in Bold ExtraBold; do
  [ -f "$FD/FiraSans-$w.ttf" ] || curl -sSfL -o "$FD/FiraSans-$w.ttf" "https://github.com/google/fonts/raw/main/ofl/firasans/FiraSans-$w.ttf"
done
cd render
mkdir -p out_reflex
for v in A B; do
  python reflex.py video "$v" "out_reflex/$v-silent.mp4"
  python reflex_audio.py "$v" "out_reflex/$v.wav"
  ffmpeg -v error -y -i "out_reflex/$v-silent.mp4" -i "out_reflex/$v.wav" -map 0:v -map 1:a -c:v copy \
    -c:a aac -b:a 192k -ar 48000 -shortest -movflags +faststart "out_reflex/$v.mp4"
done
cd ..
cp render/out_reflex/A.mp4 videos/swole-reflex-test-a.mp4
cp render/out_reflex/B.mp4 videos/swole-reflex-test-b.mp4
