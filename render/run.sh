#!/usr/bin/env bash
# Builds the videos named in render/GO (one job per word) and saves them to videos/ in this repo.
#   challenges = the six 30-day challenge Reels
#   levels     = Push-Up Levels 1-10
#   ranks      = Rank Check #1: push-up ranks
#   pullranks  = Rank Check #2: pull-up ranks
#   plankranks = Rank Check #3: plank ranks
#   squatranks = Rank Check #4: squat ranks
#   ptimer     = Reaction Rank Check: pause at exactly 10.00
#   skit       = Gym Mates #1: your mate after one gym session
#   lung       = Lung Rank Check: hold your breath
#   story      = 15 s story teaser cut from videos/lung-rank-check.mp4
#   birthmonth = Your Birth Month = Your Workout
#   squad      = Squad Ranks: every group chat has these 5
#   slot       = Punishment Slot: pause it, that's your punishment
#   ptimer2    = Reaction Rank Check part 2: pause at exactly 7.77, the timer speeds up
#   ptimer2plain = first cut of part 2 (Pillow only, ticking soundtrack), kept as a fallback
#   day30      = Day 1 vs Day 30: opener for the 30-day pull-up challenge (deep narrator, loops)
#   crown      = Focus Rank Check: follow the crown (three guys swap places, 3 rounds)
#   focus      = Focus Test part 1: count the real push-ups while a gorilla walks past behind him
#   bleep      = School PE: the bleep test (the class drops out level by level)
#   ptimer3    = Reaction Rank Check part 3: pause at exactly 3.33, the timer cheats
#   pausegame  = Pause Game: fit the red outline, 3 levels + follow end card
#   facts      = Body Facts #1: 5 body facts that sound fake (voiceover)
#   crowncatch2 = Crown Catch Day 2 remake: pause at exactly 9.99, same engine as ptimer2
#   ninja2     = 10 habits that turn you into a NINJA: gear unlocks per habit, transformation at #10
#   reflex     = Swole Reflex Test: pause when the gym lights go out (A clean, B fake-out)
#   ninja3     = ninja2 recut fast (render/ninja3.patch applied to ninja2.py): slash hook, ~26 s, loops
#   hidetimer  = Reaction Rank Check part 5: pause at exactly 5.00, the timer hides at 2.00 (headless Chromium)
#   focus3     = Focus Rank Check #3: count the push-ups, 8 ranks 1.0x-4.0x, crown flies past (headless Chromium)
#   ptimer6    = Reaction Rank Check part 6: pause at exactly 6.66, speeds up + hides at 04.00 (Pillow, ticks)
#   meter      = Reaction Rank Check: METER MODE, pause at exactly 100%, needle speeds up (Pillow, beat)
#   dopamine   = Dopamine Rank Check: daily screen time, BRAINROT 8h+ up to MONK MODE under 1h (Pillow, voiceover)
#   pullup     = World Record Check: pull-ups in 24 hours, fake ending at 8,940 then 12,345 (Pillow, voiceover)
#   facts3     = Sounds Fake But It's True: 3 gym facts countdown, treadmill / cross-education / prison plank (Pillow, voiceover)
#   plank      = Plank With Him: real-time 20 s challenge-along + fake ending + 10 s bonus round (Pillow, voiceover, needs facts3.py)
#   bomb       = Reaction Rank Check part 7: defuse the bomb at exactly 0.07, one frame late = KABOOM (cairo, voiceover, crowd)
#   lift       = Reaction Rank Check part 8: stop the falling lift at exactly floor 0, one frame late = CRASH (cairo, voiceover, crowd)
#   duel       = Reaction Rank Check part 9: THE DUEL, you (orange) vs your mate (blue), pause at exactly 7.77, Part 2 speed-up (cairo, voiceover)
#   anticheat  = Reaction Rank Check part 10: ANTI-CHEAT, pause at exactly 10.00, 5 hidden single frames, CAUGHT!/BUSTED! around the crown (cairo, voiceover)
#   giveawayad = Ad for the Part 10 GBP 1000 giveaway: hook, blurred Part 10 teaser, how to enter, dates (cairo, voiceover, needs anticheat.py)
#   giveawayad2 = Ad 2 for the Part 10 giveaway: a practice hidden frame in the ad, word-by-word captions, cheque (cairo, voiceover, needs anticheat.py + giveaway_ad.py)
#   wish       = Reaction Rank Check 11:11: pause at exactly 11:11 and make a wish, Part 2 speed-up from 4.00, stars streak (cairo, voiceover)
#   part12     = Reaction Rank Check 12:34 (Part 12): pause at exactly 12:34, quick loop with no end card, 1-2-3-4 count-in (cairo, voiceover)
#   pushzero   = Zero or Push-ups: the number is the push-ups you owe, counts down 100 to 0 speeding up, one frame is 0, seamless 5 s loop (cairo, voiceover)
#   pushzero2  = Zero or Push-ups v2: 100 slams in, verdict words and colours, a bar that drains to 0, crowd groan on a miss (cairo, voiceover, crowd)
#   pushzero3  = Zero or Push-ups v3: miss 0 and the number drops on him (thud, dust, stars, crowd), spoken send line, 6 s loop (cairo, voiceover, crowd)
#   pushduel2  = Push-up Duel, low-skip cut: you vs your mate (blue), higher number does the push-ups, loud urgent first 3 s, 0 at 3.1 s (cairo, voiceover, crowd)
#   slot777    = 777 Jackpot: pause on exactly 777 on a slot machine, one target, ONE frame pays out, tap to pause, 4.2 s loop (cairo, voiceover)
#   bullseye   = Bullseye: a dart spirals in on a dartboard, pause on the bullseye, ONE frame, every pause is a darts score, 4.4 s loop (cairo, voiceover)
set -euo pipefail
JOBS="$(cat render/GO 2>/dev/null || echo challenges)"
sudo apt-get update
sudo apt-get install -y ffmpeg libcairo2-dev pkg-config fonts-noto-color-emoji
python3 -m venv .venv
. .venv/bin/activate
pip install pycairo pillow numpy scipy kokoro-onnx soundfile
mkdir -p render/fonts render/tts videos
curl -sSfL -o render/fonts/Anton-Regular.ttf https://github.com/google/fonts/raw/main/ofl/anton/Anton-Regular.ttf
curl -sSfL -o render/fonts/Poppins-Bold.ttf https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-Bold.ttf
curl -sSfL -o render/fonts/ArchivoBlack-Regular.ttf https://github.com/google/fonts/raw/main/ofl/archivoblack/ArchivoBlack-Regular.ttf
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
    pullranks)
      (cd render && python pullranks.py vo && python pullranks.py render)
      cp render/out_pullranks/pullup-ranks.mp4 videos/pullup-ranks.mp4
      ;;
    plankranks)
      (cd render && python plankranks.py vo && python plankranks.py render)
      cp render/out_plankranks/plank-ranks.mp4 videos/plank-ranks.mp4
      ;;
    squatranks)
      (cd render && python squatranks.py vo && python squatranks.py render)
      cp render/out_squatranks/squat-ranks.mp4 videos/squat-ranks.mp4
      ;;
    ptimer)
      (cd render && python ptimer.py vo && python ptimer.py render)
      cp render/out_ptimer/pause-10.mp4 videos/pause-10.mp4
      ;;
    skit)
      (cd render && python skit.py vo && python skit.py render)
      cp render/out_skit/gym-mates-1.mp4 videos/gym-mates-1.mp4
      ;;
    lung)
      (cd render && python lung.py vo && python lung.py render)
      cp render/out_lung/lung-rank-check.mp4 videos/lung-rank-check.mp4
      ;;
    story)
      ffmpeg -v error -y -i videos/lung-rank-check.mp4 -t 15 \
        -vf "drawbox=x=90:y=1590:w=900:h=130:color=0xFF4D2E@1:t=fill,drawtext=fontfile=$FONT_DIR/Anton-Regular.ttf:text='FULL VIDEO ON MY PAGE':fontsize=84:fontcolor=0x0B0F1E:x=(w-text_w)/2:y=1610" \
        -c:v libx264 -crf 20 -preset veryfast -pix_fmt yuv420p -c:a aac -b:a 160k -movflags +faststart videos/lung-story.tmp.mp4
      mv videos/lung-story.tmp.mp4 videos/lung-story.mp4
      ;;
    birthmonth)
      (cd render && python birthmonth.py vo && python birthmonth.py render)
      cp render/out_birthmonth/birth-month.mp4 videos/birth-month.mp4
      ;;
    squad)
      (cd render && python squad.py vo && python squad.py render)
      cp render/out_squad/squad-ranks.mp4 videos/squad-ranks.mp4
      ;;
    slot)
      (cd render && python slot.py vo && python slot.py render)
      cp render/out_slot/punishment-slot.mp4 videos/punishment-slot.mp4
      ;;
    ptimer2)
      (cd render && python ptimer2.py vo && python ptimer2.py render)
      cp render/out_ptimer2/pause-777.mp4 videos/pause-777.mp4
      ;;
    ptimer2plain)
      (cd render && python ptimer2_plain.py render)
      cp render/out_ptimer2_plain/pause-777-plain.mp4 videos/pause-777-plain.mp4
      ;;
    day30)
      sudo apt-get install -y libegl1 libgl1 libfontconfig1
      pip install skia-python
      curl -sSfL -o render/tts/kokoro-full.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
      mkdir -p render/out_day30
      (cd render/out_day30 && python ../day30_vo.py && python ../day30_audio.py && python ../day30_make.py)
      cp render/out_day30/day1-vs-day30.mp4 videos/day1-vs-day30.mp4
      cp render/out_day30/day1-vs-day30-cover.jpg videos/day1-vs-day30-cover.jpg
      ;;
    crown)
      (cd render && python crown.py vo && python crown.py render)
      cp render/out_crown/follow-the-crown.mp4 videos/follow-the-crown.mp4
      ;;
    focus)
      (cd render && python focus.py vo && python focus.py render)
      cp render/out_focus/focus-test-1.mp4 videos/focus-test-1.mp4
      ;;
    bleep)
      (cd render && python bleep.py vo && python bleep.py render)
      cp render/out_bleep/bleep-test.mp4 videos/bleep-test.mp4
      ;;
    ptimer3)
      (cd render && python ptimer3.py vo && python ptimer3.py render)
      cp render/out_ptimer3/pause-333.mp4 videos/pause-333.mp4
      ;;
    pausegame)
      pip install opencv-python-headless cairosvg
      curl -sSfL -o render/fonts/Montserrat-Variable.ttf "https://raw.githubusercontent.com/google/fonts/main/ofl/montserrat/Montserrat%5Bwght%5D.ttf"
      mkdir -p render/emoji
      for e in 1f629 1f4aa 1f9e0 1f64f 1f525 1f3c6 26a1 1f480 1f92f 1f602 1f440 1f608 2705 1f447; do
        curl -sSfL -o "render/emoji/$e.svg" "https://raw.githubusercontent.com/jdecked/twemoji/main/assets/svg/$e.svg"
      done
      (cd render && OUT_DIR=out_pausegame EMOJI_DIR="$PWD/emoji" python pausegame.py swolestarter)
      cp render/out_pausegame/swolestarter.mp4 videos/pause-outline-levels.mp4
      ;;
    facts)
      pip install opencv-python-headless cairosvg
      curl -sSfL -o render/fonts/Montserrat-Variable.ttf "https://raw.githubusercontent.com/google/fonts/main/ofl/montserrat/Montserrat%5Bwght%5D.ttf"
      mkdir -p render/emoji
      for e in 1f92f 1f440 1f633 2600 1f442 1f680 1f447 1f319; do
        curl -sSfL -o "render/emoji/$e.svg" "https://raw.githubusercontent.com/jdecked/twemoji/main/assets/svg/$e.svg"
      done
      (cd render && OUT_DIR=out_facts EMOJI_DIR="$PWD/emoji" python factvid.py vo && OUT_DIR=out_facts EMOJI_DIR="$PWD/emoji" python factvid.py render)
      cp render/out_facts/body-facts.mp4 videos/body-facts.mp4
      ;;
    crowncatch2)
      (cd render && python crowncatch2.py vo && python crowncatch2.py render)
      cp render/out_crowncatch2/crown-catch-day2.mp4 videos/crown-catch-day2.mp4
      ;;
    ninja2)
      pip install opencv-python-headless cairosvg
      curl -sSfL -o render/fonts/Montserrat-Variable.ttf "https://raw.githubusercontent.com/google/fonts/main/ofl/montserrat/Montserrat%5Bwght%5D.ttf"
      mkdir -p render/emoji
      for e in 1f319 1f440 1f4ac 1f92b 1f977 2705; do
        curl -sSfL -o "render/emoji/$e.svg" "https://raw.githubusercontent.com/jdecked/twemoji/main/assets/svg/$e.svg"
      done
      (cd render && EMOJI_DIR="$PWD/emoji" python ninja2.py vo && EMOJI_DIR="$PWD/emoji" python ninja2.py render)
      cp render/out_ninja2/ninja-habits-v2.mp4 videos/ninja-habits-v2.mp4
      ;;
    reflex)
      bash render/reflex.sh
      ;;
    ninja3)
      pip install opencv-python-headless cairosvg
      command -v patch >/dev/null || sudo apt-get install -y patch
      curl -sSfL --retry 3 --max-time 120 -o render/fonts/Montserrat-Variable.ttf "https://raw.githubusercontent.com/google/fonts/main/ofl/montserrat/Montserrat%5Bwght%5D.ttf"
      mkdir -p render/emoji
      for e in 1f319 1f440 1f447 1f4ac 1f512 1f92b 1f977 2705; do
        curl -sSfL --retry 3 --max-time 60 -o "render/emoji/$e.svg" "https://raw.githubusercontent.com/jdecked/twemoji/main/assets/svg/$e.svg"
      done
      cp render/ninja2.py render/ninja3.py
      patch render/ninja3.py < render/ninja3.patch
      (cd render && EMOJI_DIR="$PWD/emoji" python ninja3.py vo && EMOJI_DIR="$PWD/emoji" python ninja3.py render)
      cp render/out_ninja3/ninja-habits-v3.mp4 videos/ninja-habits-v3.mp4
      ;;
    hidetimer)
      bash render/hidetimer.sh
      ;;
    focus3)
      bash render/focus3.sh
      ;;
    ptimer6)
      (cd render && OUT_DIR=out_ptimer6 python ptimer6.py video)
      cp render/out_ptimer6/pause-666.mp4 videos/pause-666.mp4
      ;;
    meter)
      (cd render && OUT_DIR=out_meter python meter.py)
      cp render/out_meter/meter-mode.mp4 videos/meter-mode.mp4
      ;;
    dopamine)
      (cd render && OUT_DIR=out_dopamine python dopamine.py)
      cp render/out_dopamine/dopamine-rank-check.mp4 videos/dopamine-rank-check.mp4
      ;;
    pullup)
      (cd render && OUT_DIR=out_pullup python pullup.py)
      cp render/out_pullup/pullup-record.mp4 videos/pullup-record.mp4
      ;;
    facts3)
      (cd render && OUT_DIR=out_facts3 python facts3.py)
      cp render/out_facts3/three-facts.mp4 videos/three-facts.mp4
      ;;
    plank)
      (cd render && OUT_DIR=out_plank python plank.py)
      cp render/out_plank/plank-with-him.mp4 videos/plank-with-him.mp4
      ;;
    bomb)
      (cd render && python bomb.py vo && python bomb.py render)
      cp render/out_bomb/part7-bomb.mp4 videos/part7-bomb.mp4
      ;;
    lift)
      (cd render && python lift.py vo && python lift.py render)
      cp render/out_lift/part8-lift.mp4 videos/part8-lift.mp4
      ;;
    duel)
      (cd render && python duel.py vo && python duel.py render)
      cp render/out_duel/part9-duel.mp4 videos/part9-duel.mp4
      ;;
    anticheat)
      (cd render && python anticheat.py vo && python anticheat.py render)
      cp render/out_anticheat/part10-anticheat.mp4 videos/part10-anticheat.mp4
      ;;
    giveawayad)
      (cd render && python giveaway_ad.py vo && python giveaway_ad.py render)
      cp render/out_giveaway_ad/giveaway-ad.mp4 videos/giveaway-ad.mp4
      ;;
    giveawayad2)
      (cd render && python giveaway_ad2.py vo && python giveaway_ad2.py render)
      cp render/out_giveaway_ad2/giveaway-ad-2.mp4 videos/giveaway-ad-2.mp4
      ;;
    wish)
      (cd render && python wish.py vo && python wish.py render)
      cp render/out_wish/pause-1111.mp4 videos/pause-1111.mp4
      ;;
    part12)
      (cd render && python part12.py vo && python part12.py render)
      cp render/out_part12/pause-1234.mp4 videos/pause-1234.mp4
      ;;
    pushzero)
      (cd render && python pushzero.py vo && python pushzero.py render)
      cp render/out_pushzero/pause-zero.mp4 videos/pause-zero.mp4
      ;;
    pushzero2)
      (cd render && python pushzero2.py vo && python pushzero2.py render)
      cp render/out_pushzero2/pause-zero-2.mp4 videos/pause-zero-2.mp4
      ;;
    pushzero3)
      (cd render && python pushzero3.py vo && python pushzero3.py render)
      cp render/out_pushzero3/pause-zero-3.mp4 videos/pause-zero-3.mp4
      ;;
    pushduel2)
      (cd render && python pushduel2.py vo && python pushduel2.py render)
      cp render/out_pushduel2/push-duel-2.mp4 videos/push-duel-2.mp4
      ;;
    slot777)
      (cd render && python slot777.py vo && python slot777.py render)
      cp render/out_slot777/jackpot-777.mp4 videos/jackpot-777.mp4
      ;;
    bullseye)
      (cd render && python bullseye.py vo && python bullseye.py render)
      cp render/out_bullseye/pause-bullseye.mp4 videos/pause-bullseye.mp4
      ;;
    *) echo "unknown job: $job" ;;
  esac
done
git config user.name "render-bot"
git config user.email "render-bot@users.noreply.github.com"
git add videos
git commit -m "Rendered videos: $JOBS" || echo "nothing new"
git push
