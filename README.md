![The Yapper Editor](assets/banner.jpg)

# The Yapper Editor

A Claude Code skill by **devgotmoney**. Drop in a raw talking-head video ("yapping" into your phone, retakes and all)
and get back a finished 9:16 reel:

- **Cut like an editor:** reads a word-by-word micro transcript, keeps your best (usually last) take of every line,
  removes ums, repeats, pauses and dead space, keeps only the parts where you're looking into the lens, and
  re-checks the cut until it flows like one perfect take.
- **Simple captions** under your chin. No caption gimmicks.
- **B-roll where it belongs:** it tells you exactly which shots or screenshots to send, then designs one clean
  text block on each B-roll.
- **Authentic screenshots:** your real proof (views, DMs, results) placed as clean cards.
- **The devgotmoney light sweep + white flash** transition.
- **Sound design** from devgotmoney's own SFX library, placed on every graphic event, softly muffled.
- No colour grading. Your footage stays your footage.

## Install (once)

You need [Claude Code](https://claude.com/claude-code), Python 3.10+, ffmpeg and Node.js 18+ (for the review room).

```bash
git clone https://github.com/moneyprojectd-beep/Yapper-Editor-.git yapper-editor
```

```bash
bash yapper-editor/install.sh
```

The installer copies the skill to `~/.claude/skills/yapper-editor`, sets up its Python tools and tells you if
anything is missing.

## Use

1. Film yourself talking. Retakes are fine: just say the line again, the skill keeps the last good one.
2. Open Claude Code and say: **"edit my raw video ~/Videos/raw.mov"** (or type `/yapper-editor`).
3. Claude cuts it, then sends you a list of B-roll / screenshots to drop into the `assets/` folder.
4. Say "done", and your reel opens in **DGM Review**, a private review room on your own computer.
5. Leave notes right on the frames (type, draw, mark a range), press **Send to Claude**, and Claude fixes them.
   Every round stacks as a new version. The finished file is in `out/<name>_final.mp4`.

Tell Claude what you like and what you'd change. It saves your taste in `my-style.md` and uses it on every video.

## Tips for better raw footage

- Look into the lens, not at the screen. Lines where you look away can only be used under B-roll.
- After a mistake, pause a second, then say the whole line again.
- Film vertical (9:16) if you can. Horizontal works too (it crops around your face).
- Record proof as screenshots while you film, so you have them ready.

## Credits

Editing style, cutting rules, transition and sound design: devgotmoney.
Fonts: Inter and Bodoni Moda (SIL Open Font License). Face model and person segmenter: Google MediaPipe (Apache 2.0).
Person matte: Robust Video Matting (GPL-3.0), downloaded from its official release at install, not included here.
Transcription: faster-whisper (MIT).
