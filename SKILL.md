---
name: yapper-editor
description: The Yapper Editor by devgotmoney. Turns a raw talking-head video into a finished 9:16 reel in the devgotmoney style - a tight micro cut (best last takes, eyes on the lens, no ums, no repeats, no air gaps, no abrupt joins), simple white captions below the chin, B-roll with one simple designed text block, "authentic" screenshot cards, the devgotmoney light-sweep + white-flash transition, and sparse muffled SFX from Dev's priority library. No colour grading. Use whenever someone drops a raw talking-head / selfie / yapping video and wants it cut, edited, captioned or turned into a reel, short or TikTok, or asks to remove pauses, ums, retakes or dead space from a talking video, even if they don't name the skill.
---

# The Yapper Editor

Raw talking-head video in → finished 9:16 reel out (`out/<project>_final.mp4`).
Built on devgotmoney's editing rules. The order of importance: **the cut > the captions > the overlays > the sound.**

## Rules that never bend
1. **Cut psychology** (`references/cutting.md`): flow first, zero air gaps, last take wins, eyes on the lens decide
   the picture, strip every repeat and um, no abrupt joins, word one at 0.00 s. **Recheck after every cut.**
2. **Captions** (`references/captions.md`): white Inter SemiBold, 1–2 words, below the chin in one fixed place,
   no animation, no design. Hidden under B-roll and screenshots.
3. **Design only on B-roll** (`references/broll-and-screenshots.md`): one small, tight text block in the speaker's
   own words, landing as spoken. Never invent footage, UI or numbers: **ask the user for every asset.**
4. **Authentic screenshots**: real proof cards, curve-A entry with a little motion blur, 2-frame flash, hard cut out.
   Every screenshot, card and graphic sits **below the chin or behind the speaker** (person matte), never full
   screen and never over a blurred background. Voice-only lines are covered by real B-roll only.
5. **One transition**: the devgotmoney light sweep + white flash (`references/transitions.md`), section turns only.
6. **Motion** (`references/motion.md`): Dev's curve A, breathing space, nothing linear, nothing static, nothing too fast.
7. **Sound** (`references/sound.md`): Dev's priority SFX only, one per graphic event, muffled, captions silent,
   no music unless asked.
8. **No colour grading.** Footage and screenshots stay exactly as shot.

## Setup (once per machine)
Check `<skill>/.venv/bin/python` exists. If not, run `bash <skill>/install.sh` (needs Python 3.10+ and ffmpeg;
it tells the user how to get them). Run every script with `<skill>/.venv/bin/python <skill>/scripts/<script>.py`.
First run downloads the Whisper model (~1.5 GB for medium.en; `--model small.en` is faster on slow machines).

## Workflow

### 0. Project folder
Ask for the raw video if you don't have it. Make a project folder named after the video (e.g. `~/Videos/my-reel/`),
put (or symlink) the raw file in it and create `assets/` inside. Everything the skill writes goes into
`work/` and `out/` there. If the creator recorded several clips, ask whether they're one video, then join them
first with ffmpeg (concat) into one raw file.

### 1. Analyse
Ask the user for names, brands or jargon they say (e.g. "Claude, trial reels, Notion") and pass them:
`python scripts/analyze.py <project>/<raw> --vocab "Claude, trial reels"` → transcript with every um and retake,
pauses, eye contact per word, a 9:16 plate, and `work/micro.txt`. ~2–4 min for a 3-min raw on a Mac.
`--reuse` re-runs only the cheap parts (eye contact, phrases, micro.txt) after a change.

### 2. Decide the cut (your judgment; the important part)
Read ALL of `work/micro.txt` (if it lists SPEECH WITH NO WORDS, check those spots first). Follow
`references/cutting.md` line by line: work out the intended script, pick the
last complete on-lens take of every line, drop restarts, repeats, fillers and redundant lines, mark voice-only lines
(`"vo": true`). Write `work/cut.json`.

### 3. Cut → 4. Verify (loop until clean)
`python scripts/cut.py <project>` then `python scripts/verify.py <project>`.
Fix every flag in cut.json and repeat (3–6 rounds is normal on a messy raw; when the transcript merged two takes, use
`src_start`/`src_end` or `end_at` as cutting.md explains). Look at `work/qa/segments.jpg`: every talking-head segment must be looking into
the lens. Read the `HEARD:` text as a viewer: it must flow like one perfect take. Don't move on until it does.

### 5. Spot B-roll + screenshots, then ASK
Read `work/words_final.json` (the re-heard words; index = `i`), mark the beats (`references/broll-and-screenshots.md` §1), and send the user ONE message
with a table: time, line, exactly what to send, the file name to save it as in `assets/`. Say which are required
(voice-only lines) and which are optional. Then **stop and wait** for the files.
Also tell them the cut length and offer `work/cut_preview.mp4` so they can check the cut meanwhile.

### 6. Plan + render
Check each asset arrived and fits. Write `work/plan.json` (schema in `references/broll-and-screenshots.md` §5):
B-roll beats with their text design, screenshot beats (layout, flash, crop, zoom), built-in concept graphics
(§4b: show the idea so it's understood with the sound off) and 2–5 light sweeps at section turns. The speaker is
centred in every take automatically. The skill keeps the raw's frame rate (24/25/30) so nothing judders. Fix any misheard caption words in `work/words_final.json`.
`python scripts/render.py <project> --draft` → open `work/qa/render_sheet.jpg` and check: captions under the chin
and never on the face, text in clean space and readable, cards not covering the face or key numbers, nothing in the
right 18 % / bottom 28 % except the captions. Fix, then `python scripts/render.py <project>` (full quality).

### 7. Sound + final
`python scripts/sfx.py <project>` → `out/<project>_final.mp4`. Check the cue list it prints against
`references/sound.md`.

### 8. Deliver in DGM Review (the review room)
Show every draft in **DGM Review**, a local Frame.io-style review room that ships in `review/` (needs Node.js 18+, no
other installs): `node <skill>/review/review.mjs show <project>/out/<project>_final.mp4`. It starts the room if it's not
running, adds the project folder, opens the draft in the user's browser and prints the link. Give the user that link
(not the file) plus: the length (raw → cut), what was cut (retakes, ums, pauses), any line you had to drop or cover and
why, and the beats you added. Tell them to leave notes on the frames (click the timeline, type; draw, mark a range,
drop a file on the frame) and press **Send to Claude**.
Each new round renders as `<project>_final_v2.mp4`, `_v3`… in the same `out/` folder, so the rounds stack as versions.

**When the user says they left notes:**
1. `node <skill>/review/review.mjs inbox`, then `node <skill>/review/review.mjs notes <vid or file name>`.
2. Open every snapshot JPG it lists (the frame with their drawing) and every attached file before changing anything.
3. Fix each note, re-render, `show` the new version, then mark each fixed note:
   `node <skill>/review/review.mjs done <vid> <note id> "what changed"`. Never mark a note done that you didn't fix.
   To ask them something on a note: `review.mjs reply <vid> <note id> "question"`.
If Node.js isn't installed, tell the user (`brew install node` / nodejs.org) and give the MP4 path meanwhile.

## Learn the creator's taste (always)
When the user approves something ("love this", "keep it like that") or corrects something ("captions too low",
"less B-roll", "don't cut that pause"), fix it, then write the general rule into `my-style.md` in this skill folder
(create it if missing: one line per rule, newest first, with the date). Read `my-style.md` before every new video;
its rules beat the defaults here.

## Files
- `scripts/analyze.py` · `cut.py` · `verify.py` · `render.py` · `sfx.py` · `matte.py` (person cut-out for `behind`) · `common.py`
- `references/` cutting · captions · broll-and-screenshots · motion · transitions · sound
- `review/` DGM Review: the local review room (frame notes, drawings, versions) · `sfx/priority/` Dev's SFX packs (role table in its README.md) · `fonts/` Inter + Bodoni Moda (OFL)
- `models/face_landmarker.task` (Google MediaPipe, Apache 2.0) for eye contact and chin tracking
