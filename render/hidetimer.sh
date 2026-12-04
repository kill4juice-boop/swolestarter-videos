#!/usr/bin/env bash
# Reaction Rank Check part 5: pause at exactly 5.00, the timer hides at 2.00 (drawn in headless Chromium).
set -euo pipefail
pip install playwright
python -m playwright install --with-deps chromium
(cd render && python hidetimer.py)
cp render/out_hidetimer/pause-hide-500.mp4 videos/pause-hide-500.mp4
