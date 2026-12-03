# PRIORITY SFX library (Dev, 2026-11-29): use these first, and only these where one fits

Dev: "These are the priority sound effects … you'll be only using this and finding the exact right spot using your shot, so it actually sounds real and not fake."
Every file is cut onset-exact (5 ms before the attack), 48 kHz / 24-bit, peak ≤ −1 dBFS. Each pack's `index.json` gives the source time of each take.
Sources are IG demo reels (AAC) plus one Epidemic Sound preview. The full-quality originals come from commenting the keyword on each reel (or Dev's Epidemic account): swap them in when Dev has them.

## gear/ ("really like this gear sound"): Epidemic Sound "Mechanical, Click, Spin, Clocks 01"
| file | what it is | use it on |
|---|---|---|
| `gear_spin_down.wav` (1.8 s) | ratchet spinning down: 18 clicks, gaps 70 → 190 ms (decelerating) | counters slowing to their number, list/scroll decelerating onto a row, dials, wheels, anything with a long slowdown |
| `ticks/tick_01…18.wav` (60 ms each) | each tooth click on its own | one tick per visible step: a counter digit, a list row passing, a staircase step, a gear tooth. Re-time the ticks to the picture; never let the spin-down's own rhythm drift off the motion |

## dev-picks/ (single sounds Dev sends himself; 2026-11-29)
| file | what it is | use it on |
|---|---|---|
| `epic_whoosh.wav` (2.0 s, Pixabay dragon-studio) | deep cinematic whoosh, low (~380 Hz brightness), 0.26 s rise into the pass | big scene transitions, A-roll to full-screen graphic, phone/panel rising in. Put the pass (loudest point) on the cut or landing frame |
| `click.wav` (0.18 s, Pixabay ksjsbwuil) | dry, tight click (press + release) | THE default click: UI taps, tap dot, button press, small text/card snaps, every "click instead of whoosh" beat. Rotate with button_2 / shutter clicks so it never repeats too often |

## premium-green/ (reel Del_eI7N5VM: "Want this premium sound effects? Comment SFX")
| file | what it is | use it on |
|---|---|---|
| `button_1` | soft double pop (bubble/cork, ~1 kHz) | text/word pop-in, chip/card appears |
| `button_2` | crisp toggle click (bright) | UI button press, tap dot, toggle |
| `button_3` | cork-crack pop cluster (low-mid) | card/object lands, step marker |
| `combo` | sub-bass drop + thud tail (1.15 s) | weighty scene entry, hero reveal |
| `sparkle` | glockenspiel shimmer + reverse swell (1.2 s) | money/number reveal, positive "win" moment, glow |
| `deep_whoosh` | low rise → whoosh → wood thud (0.9 s) | going into a scene, panel drop-down, phone rise |
| `typing` | single key tap | letters/words landing, typing beats |

## uimotion/ (reel DfG3B45x5nR, @adrianrzen "UIMOTION")
| file | what it is | use it on |
|---|---|---|
| `ripple_textures`, `ripple_textures_2` | rippling glitch texture | shape morphs, UI transforms |
| `alienated_warps` | warped sub thud + rattling texture | warp/morph transitions |
| `basscrack` | deep crack/boom | hard impact, slam, big title land |
| `cyber_shift` | rapid mechanical click burst | fast UI shifts, screen swaps |
| `distortion_glitch` | pulsing sub drops | glitch cut, error, red flash |
| `cinestrike` | big kick + low whoosh tail | hero beat, section turn |
| `outro_text_hit` | punchy kick hits | title or CTA text landing |
| `outro_ding` | soft notification ding | notification, CTA reveal |

## camera-shutter/ (reel Dfrq67tpWsB, @adrianrzen "CAMERA SHUTTER")
| file | use it on |
|---|---|
| `shutter_hard_click`, `shutter_click`, `cam_shutter`, `camera`, `lens_shutter`, `digital_shutter` | screenshot/photo appears, freeze frame, hard cut onto a still, card snapping in (rotate takes) |
| `shutter_and_flash` | flash transitions, white-flash section turns |
| `film_auto_winder` | advance to next item: next slide, carousel step, scroll flick |
| `lens_autofocus_a_01/02`, `lens_autofocus_b_01…07` | slow push-ins / zooms into a UI focus, rack-focus, defocus-blur transitions (match the whir length to the zoom) |
| `outro_kick`, `outro_ding` | text landing / CTA |

## pixel-beeps/ (reel DfWvqYMM7uA, the red-room "Why waste hours on work…" reel; Dev 2026-12-02: "I really like it … use it more as a priority sound effect")
The reel's whole sound design is these 3 sounds plus the voice. No whooshes, no music. Cut from the Demucs no-vocal stem with the 1066 Hz tone notched out. They are electronic by nature: Dev picked them himself, so they are exempt from the "real recordings only" rule.
| file | what it is | use it on |
|---|---|---|
| `pixel_blip_01…07.wav` (60–110 ms) | low tonal blip, 279 Hz, with a quick down-chirp from ~550 Hz, 4 ms attack. Loud: about 6 dB over the toks | **every pixel/box/dot event:** a white square appears or hops to a new spot, a corner dot/bracket pops in, a loading dot lights, a line connects. One blip per hop. In the reel the box hops every 2–3 frames and each hop gets its own blip |
| `pixel_blip_burst_box_hop.wav` (0.6 s) | the reel's own run of 7 blips (box hopping word → face → hand → off-frame) | a box-transition run when the hop timing matches; otherwise build the run from single blips placed on each hop frame |
| `pixel_blip_burst_dots.wav` (0.73 s) | run of 7 blips (dots scattering in, then lines connecting) | node/network/constellation builds, scattered dots appearing |
| `word_tok_01…07.wav` (60–80 ms) | short snappy "tok", ~340 Hz body, 3 ms attack, 58 ms decay, about 6 dB under the blips | **every new word of a one-word-at-a-time caption** (Why / waste / hours / on / work), each word of a typed-on line, each piece of a title stack (Handle / the / rest). Lands on the frame the word appears (the reel leads by ~0.5 f) |
| `tone_1066hz_bed.wav` (0.4 s, loop it) | steady sine "monitor" tone: 1066 Hz with 2133 and 3200 Hz partials | optional bed under a pixel/box sequence, about 20 dB under the voice. The reel runs it under the whole video. Cut it to silence for 1 frame on a hard cut if you want the cut to hit |

## Placement ("find the exact right spot using your shot")
1. Find the event frame from the shot itself (contact sheet / frame steps / the scene's cue list), not from the voice.
2. Each file starts 5 ms before its attack, so the file's start goes on the event frame (the transient lands within the same frame).
3. Long sounds (`combo`, `deep_whoosh`, `cinestrike`, `gear_spin_down`): align the moment that matters (thud, last click) to the landing frame and let the head lead in.
4. Verify with Earshot `timeline` + `sheet` with the cues: every hit green (within one frame).
