#!/usr/bin/env bash
# Focus Rank Check #3: count the push-ups (8 ranks, 1.0x to 4.0x, answer 26), drawn in headless Chromium.
set -euo pipefail
pip install playwright
python -m playwright install --with-deps chromium
(cd render && python focus3.py)
cp render/out_focus3/focus-rank-check-3.mp4 videos/focus-rank-check-3.mp4
