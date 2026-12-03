# B-roll, screenshots and plan.json

The talking head is the base. Two kinds of overlay go on top, and only where the words call for them:

- **B-roll**: full-screen footage or a photo that shows what's being said. The only place where text gets *designed*.
- **Screenshots** ("authentic" style): the creator's real proof (views, DMs, comments, analytics, a doc, a tweet)
  placed over the talking head as clean cards.

No colour grading anywhere: footage and screenshots stay exactly as supplied.

## 1. Find the spots (after the cut is clean)

Read `work/words_final.json` (the words on the new timeline) and mark beats:

| the line… | gets |
|---|---|
| names a thing, place or action you can film (desk, gym, laptop, city, client call, "I was editing at 2 am") | B-roll |
| is voice-only (`vo`) because the eyes were off the lens | B-roll footage (mandatory: only real B-roll covers a voice-only line) |
| claims proof: a number, a result, views, money, followers, a message, a comment, a review | screenshot |
| mentions a platform, app or document ("my Notion", "this DM", "the analytics") | screenshot |
| runs 7+ seconds of plain talking head | consider a B-roll to reset attention |

Rules:
- The hook (first ~2 s) stays on the face unless it opens with proof (then a chest screenshot).
- A beat runs for the whole thought it illustrates, minimum ~1.2 s. Screenshots stay for the whole beat.
- Beats start and end on a jump cut when one is near (render.py snaps edges within 0.25 s). A scene that ends one
  frame early shows the old take and reads as a glitch.
- Aim for roughly one overlay every 5–8 s. Don't cover the speaker's strongest on-camera lines.

## 2. Ask for the assets (always stop here)

Never invent footage, UI or numbers. Ask the user for every asset, in one clear message, then wait:

```
Your cut is 48.2 s and clean. Here's where B-roll and screenshots go. Drop the files into
<project>/assets/ with these names (any format: mp4/mov/jpg/png):

| # | time        | line                                  | what to send                         | name        |
|---|-------------|---------------------------------------|--------------------------------------|-------------|
| 1 | 0:06–0:09   | "I was editing until 2 am"            | B-roll: you at your laptop at night  | broll1.mp4  |
| 2 | 0:14–0:18   | "this reel did 1.2 million views"     | screenshot of that reel's insights   | shot1.png   |
| 3 | 0:31–0:35   | (voice only, you were reading notes)  | any B-roll of your work, 4+ s        | broll2.mp4  |

1 and 3 are needed (3 covers a line where your eyes weren't on the lens). Skip any of the others and that line stays
on your face. Tell me when they're in.
```

When they arrive, check each one: B-roll long enough for its beat (render.py warns if not), screenshots readable at
phone size (crop tight if not), nothing of someone else's face/name they didn't mean to show.

## 3. B-roll text design (simple, creative, only on B-roll)

On A-roll there are only the plain captions. On B-roll the caption is replaced by ONE small designed text block.
Pick the style by what the line is:

| style | looks like | use for |
|---|---|---|
| `sandwich` | tiny tracked CAPS / **BIG BOLD WORD** / tiny tracked CAPS | a single key word with context: "THE ONE / **SYSTEM** / THAT SCALES" |
| `kicker` | 2–4 small words just above a big bold word | a punchline: "this is what / **CONVERTS**" |
| `serif` | one hero word in Bodoni Moda Italic, small Inter lines tight around it | emotional / aspirational words: "you'll finally feel / *free*" |
| `quote` | the line word by word, alternating bold and light, max ~14 chars per line | a short quotable sentence (≤ 7 words) |

Rules (Dev's):
- White only. Orange `#FF7300` (`"accent": true`) is for 1–3 hero words per video at most, never glowing.
- Small and tight: lines stacked by their ink with ONE equal gap above and below the hero word.
- Words land as they're spoken (each line appears on the frame its first word is said). The layout is fixed, so
  nothing shifts while words land. No bouncing, no typewriter, no boxes, no outlines, no emojis.
- The block sits in the calmest part of the frame (render.py finds it) inside the safe zone: never in the right 18 %
  or the bottom ~28 %, never over a face. Override with `"y": 600`.
- One text block per B-roll. Never stack two texts in one area, never repeat a word that's already on screen.
- The text uses the speaker's own words. Don't invent slogans.

## 4. Screenshots: "authentic" style

**Every screenshot, card and graphic sits either BELOW THE CHIN or BEHIND the speaker. Never full screen, never over
a blurred background** (Dev's rule). The speaker always stays on screen with them.

| layout | where | captions |
|---|---|---|
| `chest` | 1–3 cards in the chest area just below the chin, crammed close together | hidden while the cards are up |
| `behind` | tucked behind the speaker: one card above the head (its bottom edge behind the hair), or 2–3 cards either side of the head with their inner edges behind it. The speaker is cut out with a video matte and put back on top | stay (they're below the chin) |

`behind` builds a person matte the first time it's used (`scripts/matte.py`: Robust Video Matting gated by MediaPipe's
person segmenter, ~2 min per minute of video). Keep the important part of a card (the number, the key line) away from
the edge that tucks behind the head, and crop tight so it reads at phone size.

Motion (all built in, Dev's principles):
- Cards rise in ~150 px and scale 94 → 100 % on **curve A** (slow start, fast middle, long slow end) in 0.5 s,
  staggered 0.08 s, with a little motion blur (7 sub-frames, 90° shutter). Never a linear or static move.
- While held they drift (scale +0.6 %/s). Holds never freeze.
- `"flash": true` = a sudden 2-frame full-white flash on the cards as they land. No fade in or out.
- `"zoom"`: ease in, hold, then a slow 0.9 s curve-A push (max 1.3x, in place) into the one thing that matters
  (`focus` = x,y on the card, 0–1), then hold so it can be read.
- Exit: a hard cut on a jump cut. Scenes cut, elements move.
- Never squash an image. Crop tight on the part that matters with `"crop": [[x0, y0, x1, y1]]` (0–1 per card).
- Never fake a UI or change a number. If a screenshot has text that's unreadable, ask for a better one.

## 4b. Built-in animations (no asset needed): show the IDEA

When the script explains a concept, the clearest visual is often the concept itself, built simply. Pick ONE recurring
object for the video's core idea and bring it back each time the idea returns (Dev's law: one metaphor object per
framework). Built in today: `graphic` with `mode` "race" (two progress bars: one steady, one jumps to 80 % then crawls,
both finish together) and "jump" (one bar jumps 0 → `to` % fast, with a short label in the speaker's own words).
Layout `behind` (above the head, bottom edge tucked behind the hair: great as the hook's visual jolt) or `chest`
(white card under the chin; captions hide while it's up). Never full screen. It rises in on curve A with motion blur, ticks on each 10 %,
and the bars land with a soft pop. Time it so the moment of truth lands ON the word (`start_word` + `dur`: e.g. both
bars hit 100 % on "…the same **time**").

Ask yourself for every section: "could someone with the sound off understand this?" If not, add the one simple
visual that makes it obvious. Nothing flashy: white cards, Inter, black and one orange accent.

## 5. plan.json

```json
{
  "captions": true,
  "caption_y": "auto",
  "push": 0.04,
  "center": true,
  "beats": [
    {"type": "graphic", "mode": "race", "layout": "behind", "from_word": 0, "to_word": 30, "start_word": 10, "dur": 4.35},
    {"type": "graphic", "mode": "jump", "to": 80, "label": "0 → 80% in one shot", "from_word": 85, "to_word": 97, "start_word": 88},
    {"type": "broll", "from_word": 12, "to_word": 25, "asset": "assets/broll1.mp4", "asset_in": 1.5,
     "focus": [0.5, 0.4],
     "text": {"style": "sandwich", "top": "the one", "hero": "system", "bottom": "that scales"}},
    {"type": "screenshot", "from_word": 30, "to_word": 44, "assets": ["assets/shot1.png", "assets/shot2.png"],
     "layout": "chest", "flash": true, "crop": [[0, 0.05, 1, 0.55], null]},
    {"type": "screenshot", "from_word": 50, "to_word": 61, "assets": ["assets/dm.png"], "layout": "behind",
     "zoom": {"at_word": 55, "focus": [0.5, 0.72], "amount": 1.5}},
    {"type": "transition", "at_word": 62, "kind": "sweep"}
  ]
}
```
- `from_word` / `to_word` are indexes in `work/words_final.json` (print them with
  `python -c "import json;[print(w['i'],round(w['s'],2),w['w']) for w in json.load(open('work/words_final.json'))]"`).
  You can also give `"start"` / `"end"` in seconds.
- `asset_in` = where in the B-roll clip to start (s). `focus` = which part of a B-roll to keep when cropping to 9:16.
- `push` = the slow push-in/pull-out per take on the talking head (0.04 = 4 %). 0 turns it off.
- `center` (default true) = the speaker's face sits dead centre in every take, eyes at the same height (`eye_y`
  0.42), with ONE shared zoom for the whole video (max `max_zoom` 1.3) so the face stays the same size cut to cut.
- Transitions: see `transitions.md`.

Render a draft first (`render.py --draft`), look at `work/qa/render_sheet.jpg`, fix, then the full render.
