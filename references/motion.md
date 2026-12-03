# Motion principles (anything that moves: cards, B-roll text, zooms, pushes)

Captions never move. Everything else that moves follows Dev's principles. They are built into `render.py`;
read this before you add or change any animation.

## The three curves (fitted to Dev's After Effects speed graphs; in `scripts/common.py`)

| curve | shape | AE keyframes | use |
|---|---|---|---|
| **A "Snap"** (default) | slow start, fast middle, long slow end | out influence 76 %, in influence 93 %, speed 0 both | cards rising in, text gliding, zooms, camera moves. Use A unless there's a reason not to |
| **B "Land"** | 2–3 frame ramp, long smooth settle | out 10 %, in 95 % | something dropping into place fast and settling |
| **C "Launch"** | exponential ease-in, fastest on the last frame | out 100 %, linear in | exits: slow start, leaves fast, cut on the last frame |

`spring()` (near-critically damped, ≤ 4 % overshoot, never bouncy) is for things that morph between states.
`inout()` (cosine) is only for the slow push-in / pull-out on the talking head.

## Rules

1. **Zero linear or static movement.** Every move eases in and out. A move that looks "keyframed" is wrong.
2. **Breathing space.** Move quickly (0.35–0.6 s), then **hold** long enough to read:
   at least 0.6 s + 0.25 s per word, 1 s+ for numbers or UI, 1.5–2 s for a hero reveal.
   Never more than two moves back to back. If a move doesn't fit the voice, drop it; never speed it up.
3. **Holds drift, never freeze.** A held card slowly scales up ~0.6 %/s.
4. **Motion blur on every move:** 7 sub-frames over a 90° shutter (1/120 s at 30 fps). 3 sub-frames ghost,
   180° smears too much.
5. **Primary principles at UI strength** (not cartoon strength):
   - anticipation 4–8 % on big moves only,
   - overlap: parts stagger 2–3 frames (cards: 0.08 s),
   - overshoot ≤ 2–4 %, settling in 12–18 frames,
   - squash/stretch 5–12 % with the area kept, only on fast or landing objects,
   - exaggeration only on hero beats,
   - physical objects travel on arcs, UI moves in straight lines.
6. **Scenes cut, elements move.** Scene changes (A-roll ↔ B-roll ↔ full screenshot) are hard cuts on a jump cut,
   except at section turns where the light sweep goes (see `transitions.md`). Elements *inside* a scene move on curve A.
7. **The talking head** gets one slow ease-in-out push (in, then out on the next take, ~4 %) per take, never a punch-in
   on the cut. Set `"push": 0` for a locked shot.
8. **Nothing too fast, anywhere.** The viewer's brain needs a beat to read.
9. **Speed changes drop frames, never blend them** (`setpts=PTS/1.05,fps=30`); blending looks like motion blur.
   No slow motion on B-roll.
10. **Never squash an image.** Photos and footage are cover-cropped to their frame.
