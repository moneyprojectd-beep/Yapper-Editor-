# Cutting: raw talking head → a clean, flowing cut

This is the most important part of the skill. A great cut with plain captions beats a weak cut with great graphics.
These are Dev's (devgotmoney) own cutting rules, in his words where possible.

## The rules

1. **Flow first.** Cut at the micro level. The voice must sound natural and flowing, like one take said perfectly.
   No air gaps and no dead pauses between clips: clips sit tight against each other.
2. **Last take wins.** When a line is said more than once, listen to every repeat and take the one said LAST.
   It's usually the perfect one: the speaker restarted because the earlier ones were wrong.
   Exceptions (check, don't assume): the last take trails off, is cut short, has a flub or the eyes leave the lens.
   Then take the best *complete* take, or splice: words from one take + the clean ending of another.
3. **Eyes on the lens decide the picture.** Only use lines where the eyes are on the camera.
   If the eyes are on the lens the whole time, every take is usable and rule 2 decides.
   If a line exists only with the eyes off the lens (reading the phone, looking at a laptop, glancing sideways),
   it can stay as **voice only** (`"vo": true`) and its picture MUST be covered by B-roll or a full-screen screenshot.
   If it can't be covered, drop it. Never show a talking head that isn't looking into the lens.
4. **Strip redundancy.** Cut pauses and any repeated words or phrases, even small ones ("the the", "so so",
   "and I, and I think"). Cut lines that say the same thing twice in different words. Keep the stronger one.
5. **No ums.** Remove um, uh, erm, ah, hmm, and filler starts ("so basically", "like", "you know") when they add
   nothing. A filler word that carries meaning ("like" in "it's like a staircase") stays.
6. **No abrupt cuts.** Every join must sound like one breath: cut in silence, never inside a word or a breath,
   and never join a line that ends mid-thought (rising voice) to an unrelated start. If two takes differ in energy
   or loudness, pick takes that match, or put the join where a B-roll covers it.
7. **Word one at 0.00 s.** The video starts on the first spoken word of the hook. No breath, no "okay", no smile
   before it. It ends right after the last word.
8. **Recheck every time.** After every cut, run `verify.py` and fix what it finds. Repeat until it's clean.

## How to read micro.txt

```
RETAKE GROUPS (same line said again; the LAST take is usually the keeper):
  P003  ->  P004  ->  P006
P003    4.10-  6.20  eye 100%  w8-w15  [retake group 1]
    [w8] So the {um} [w11] first thing (0.62) [w12] you need
P006   11.80- 15.40  eye  95%  w30-w44  [retake group 1]
    [w30] So the first thing you need [w36] to do is post ~every~ [w38] single day.
```
- `[w12]` is the word index. cut.json uses these numbers.
- `(0.62)` is a pause in seconds before the next word.
- `{um}` is a filler. cut.py drops fillers inside a range on its own.
- `~every~` means the eyes were OFF the lens on that word. One stray word in a long line is fine (a glance).
  A whole line of `~words~` means that take is off-lens.
- `eye 95%` is the share of the phrase spent looking into the lens.
- `word?` means Whisper wasn't sure. Look at neighbouring takes for the real words.
- RESTARTS INSIDE A PHRASE lists spots like "so the- so the first": keep only the second, complete version.

## How to decide (do it line by line)

1. Read the whole micro transcript first. Work out the script the speaker was trying to say: the hook, each point,
   the ending/CTA. Write that intended script down in your head as a list of lines.
2. For each intended line, list every take of it (the retake groups help, but also look for takes Whisper split
   differently). Pick: the LAST complete take with eyes on the lens. If none is on-lens, pick the best audio take and
   mark it `"vo": true`.
3. Inside the chosen take, drop restarts, repeated words, fillers and false starts with `"drop": [...]`, or split it
   into two ranges.
4. Drop anything that repeats an idea already said, warm-up chatter ("okay, recording", "let me do that again"),
   and anything said to someone off camera.
5. Order: usually the order spoken. You may move a stronger line up to be the hook.
6. Write `work/cut.json`:

```json
{
  "keep": [
    {"from": 30, "to": 44, "why": "hook, take 3 of 3 (last), on lens"},
    {"from": 52, "to": 71, "drop": [58, 59], "why": "point 1; 58-59 = 'the the' restart"},
    {"phrase": "P014", "why": "point 2, only take"},
    {"from": 90, "to": 104, "vo": true, "why": "reads it off his phone in every take -> voice only, cover with a screenshot"},
    {"from": 110, "to": 130, "end_at": 107.66, "why": "word range, but end at an exact second"},
    {"src_start": 51.70, "src_end": 55.60, "why": "exact source seconds: the transcript merged two takes here"}
  ]
}
```

**When the transcript is wrong** (it happens; verify.py will tell you): Whisper sometimes merges two attempts of a
line into one, or hides a restart inside one stretched word (a "word" lasting 1–2 s is the tell). Then:
- re-transcribe just that spot to get real word times:
  `python -c "import sys; sys.path.insert(0,'<skill>/scripts'); from common import *; from analyze import load_whisper; x=read_audio('work/audio48.wav',16000); a,b=49.3,56.2; s,_=load_whisper('medium.en').transcribe(x[int(a*16000):int(b*16000)],word_timestamps=True,condition_on_previous_text=False); print(' '.join(f'{w.word}@{w.start+a:.2f}' for g in s for w in g.words))"`
- and/or print the audio level around it (`work/db.npy`, one value per 10 ms; speech ≈ −30…−10 dB, pauses near the floor)
- then cut that part with `"src_start"`/`"src_end"` (exact seconds), or trim one edge of a word range with
  `"start_at"`/`"end_at"`. Cut points snap to the quietest spot nearby.

7. Run `cut.py`. It prints every segment with its text and eye contact. Read it as the viewer will hear it.

## What cut.py does for you

- Cut points come from the AUDIO, not from Whisper's word times (Whisper stretches words over silence): each cut
  lands ~50 ms before the voice really starts and just after it really stops, keeping up to 0.15 s of a soft word
  ending so nothing is clipped. Cuts are rounded to whole frames so picture and sound never drift.
- Pauses longer than `--max-pause` (default 0.25 s) are found in the audio and cut out, so joins sound continuous.
  For a slower, calmer speaker use `--max-pause 0.40`.
- A piece left with no kept word (a breath, the edge of a dropped word) is thrown away.
- 6 ms fades at every join, so there are no clicks.

## The verify loop (never skip)

`verify.py` re-transcribes the cut and lists what to fix:

| flag | meaning | fix |
|---|---|---|
| `repeat` | a word or phrase is said twice | drop the first one (or the restart) |
| `filler` | an um/uh is still audible | drop that word index; if it's glued to a word, end the range one word earlier |
| `extra` | heard words you didn't keep: half a word at a join, OR a whole retake the first transcript merged | at a join: move it one word. A whole phrase: find it (see "When the transcript is wrong") and cut it out with `src_start`/`src_end` / `end_at` |
| `missing` | a word you kept isn't heard | extend the range by one word, or check the audio: a very quiet ending can be missed by the re-transcription even though it's there |
| `join-word` | at a join, heard ≠ kept with a different word count | likely a clipped word: move the join |
| `transcript` | heard ≠ kept away from any join | the FIRST transcript was wrong; harmless (captions use the re-heard words) |
| `gap` | silence > 0.30 s | lower `--max-pause`, or end/start the range at the real voice with `end_at`/`start_at` |
| `join` | the piece before a join ends while still loud | move the join to a different word boundary |
| `jump` | voice level jumps > 7 dB across a join (takes at different distances) | choose takes that match, or cover the join with B-roll |
| `eyes` | segment under 80 % on the lens and not `vo` | choose an on-lens take, or mark `vo` and cover it |
| `short` | segment < 0.45 s | merge it with its neighbour or drop it (reads choppy) |

Then open `work/qa/segments.jpg` (one frame per segment, green = on lens, orange = vo, red = off lens) and look at
it. Eyes must be on the lens in every green tile. Repeat cut → verify until it says CLEAN (only `transcript`
lines may stay). Expect 3–6 rounds on a messy raw: that's normal, and it's what makes the cut feel like one take.

verify.py also saves `work/words_final.json`: the words re-heard from the finished cut, with their times. Captions
and plan.json use these (better than the first transcript, which only heard the raw in pieces). Fix any remaining
misspelling there (names, brands, numbers: "Claude", "trial reels", "2%").

Finally read the `HEARD:` line from start to end, as a viewer. It must flow as one natural take: no repeated words,
no ums, no jumps in thought, a hook in the first sentence and a clean ending.

## If a line has no usable take

Tell the user plainly: "The line '…' only exists with your eyes on your phone. I kept the voice and need a B-roll or
screenshot to cover it (x.x s), or I can drop it." Never silently keep an off-lens talking head.
