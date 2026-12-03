# Sound design (Dev's priority SFX library + his approved sound-to-motion map)

Every sound comes from `sfx/priority/` (Dev's own picks; `sfx/priority/README.md` describes every file).
`sfx.py` places them automatically from `work/events.json`; edit `work/cues.json` and re-run
`sfx.py --keep-cues` to adjust.

## The rules

1. **Sound follows graphics, never captions.** Plain captions are silent. Every sound is caused by something you see.
2. **The sound imitates the movement's physical source** and sits on the exact frame of the event
   (a card landing, a word appearing, a cut), not on the voice.
3. **Sparse.** One sound per event. Never two sounds on one event.
4. **Rotate takes** so the same file never plays twice in a row.
5. **Slightly muffled, never bright.** The SFX buses are low-passed: pops 2.8 kHz, clicks/shutters 5.5 kHz,
   whooshes 1.4 kHz. Levels −24 to −28 dB before the master.
6. **No whooshes on ordinary cuts.** Cuts, scene in/out and pop-ins get a short click. The one whoosh is the deep
   `epic_whoosh` under the light sweep.
7. **No music by default.** Voice + sparse SFX. Only add music if the creator asks (`--music`).
8. Never use `shutter_and_flash` (its flash-charge whine was "very bad"; it's not in this library).
9. Master: −14 LUFS, true peak −1.5 dB.

## Approved map (what `sfx.py` does)

| event | sound | level | bus |
|---|---|---|---|
| hard cut A-roll → B-roll / full screenshot | `dev-picks/click.wav` (Dev's default click), rotating with `premium-green/button_2` | −25 dB | lite |
| back to A-roll | same clicks | −27 dB | lite |
| screenshot card pops in | one subtle camera shutter (`shutter_click`, `lens_shutter`, `cam_shutter`, `shutter_hard_click`, `digital_shutter`, rotating) | −25 dB | lite |
| more cards landing in a group | one gear tooth tick per card (`gear/ticks/tick_NN`) | −27 dB | lite |
| 2-frame flash on cards | `shutter_click` | −26 dB | lite |
| slow zoom / push into a focus | `lens_autofocus_b_0N` whir, cut to the zoom's length | −28 dB | lite |
| B-roll text line lands | `pixel-beeps/word_tok_0N` (one per line, rotating) | −28 dB | main |
| B-roll hero word lands | `premium-green/button_1` (soft double pop) | −24 dB | main |
| light sweep | `dev-picks/epic_whoosh` starting 0.24 s before the cut | −27 dB | low |
| white flash only | `shutter_click` | −26 dB | lite |

Other sounds in the library for custom moments (add a cue by hand in cues.json):
`premium-green/sparkle` (money/number reveal), `premium-green/typing` (letters landing),
`camera-shutter/film_auto_winder` (next slide/carousel step), `gear/gear_spin_down` (a counter or list slowing
onto its value), `uimotion/outro_text_hit` (CTA word), `pixel-beeps/pixel_blip_0N` (a dot or square hopping).

cues.json entry: `{"t": 12.40, "kind": "custom", "file": "premium-green/sparkle.wav", "gain": -26, "bus": "main"}`

## Music (only when asked)

Dev's recipe, built into `sfx.py --music song.mp3 --music-start 0`: start from the part the creator names
(default the song's start), slowed 5 % tape-style, low-passed so it's muffled but still punchy, ~14 LU under the
voice, ducked under speech (30 ms attack, 350 ms release), 0.9 s fade out.
