# Transitions: the devgotmoney light sweep + white flash

There is one transition in this style. Everything else is a hard cut.

## Light sweep (`"kind": "sweep"`)

A film-burn light sweep that ends in a very quick, clean white flash. Built from Dev's Pinterest reference and used
in his "think like an editor" and "trial reels" reels. Exact numbers (ported 1:1 in `render.py → light_sweep`):

- **Length:** 0.42 s in total, from 0.20 s before the cut to 0.22 s after it.
- **Streaks:** 9 full-height vertical light streaks, screen-blended, travelling left → right across the frame
  (from −35 % to +135 % of the width) on a cosine ease. Their width swells in the middle (envelope = sin).
- **Colours:** warm film-burn: amber (255,176,90), orange (255,120,40), red (232,40,42), magenta (150,20,90),
  cream (255,230,200), cycling across the 9 streaks.
- **Flicker:** each frame's brightness is randomised 55–100 % (seeded per frame), so it feels like real film.
- **White flash:** ramps up over the last 0.08 s before the cut (squared, to 92 % white), then decays over 0.14 s
  after it. Very quick.
- **The cut happens inside the flash**, so the viewer never sees the jump.

## White flash only (`"kind": "flash"`)

Just the flash half: 0.08 s up, 0.14 s down, 92 % white. Use it where the sweep would be too much (a quick
in-section change).

## When to use them

- **Section turns only:** between tips/points, out of a screenshot scene into the next part, from the hook into the
  body. 2–5 per reel. Most changes stay hard cuts.
- Put it ON a jump cut (render.py snaps `at_word` to the nearest cut within 0.3 s).
- Never on the very first frame, never two within 3 s, never over a hero word the viewer has to read.
- Sound: Dev's deep `epic_whoosh`, placed so its pass (0.24 s into the file) lands on the flash. sfx.py does this.

`{"type": "transition", "at_word": 62, "kind": "sweep"}` puts it on the cut just before word 62.

## Not this style

No crossfades, no spins, no glitch packs, no zoom-through presets, no whooshes on ordinary cuts (those get a
short, muffled click), no light leaks on every cut.
