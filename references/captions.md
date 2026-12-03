# Captions: simple, below the chin, no design

The captions are deliberately plain. All the design goes on the B-roll.

- **Font:** Inter SemiBold, ~62 px on a 1080x1920 frame, white, with a very faint soft shadow (no box, no outline,
  no stroke, no emoji, no colour, no highlight).
- **1–2 words per card**, as spoken. A card breaks at punctuation, a new sentence or a pause > 0.35 s.
- **Timing:** each card cuts on 1 frame before its first word and stays until the next card (or +0.12 s after the
  last word if there's a pause). Hard cut on, hard cut off. **Zero animation.**
- **Position:** just below the chin, in ONE fixed place for the whole video (measured from the face: ~60 px under
  the lowest chin position, usually y ≈ 1300–1350). Captions never jump around and never sit on the face.
  Override with `"caption_y": 1330` in plan.json.
- **Hidden** under B-roll (the B-roll gets its designed text instead), and while screenshot cards or graphics sit in
  the chest area. Cards placed `behind` the speaker keep the captions.
- Spelling comes from the transcript. Fix any word Whisper got wrong in `work/words_final.json` (`"w"`) before
  rendering: names, brands and numbers especially. Write numbers the way people read them ("$10k", "1.2M").
- Silent: captions never get a sound effect.
