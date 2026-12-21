# Trailer

The finished trailer is [`docs/trailer.mp4`](../docs/trailer.mp4) (1920×1080, 30 fps, about 88 seconds).
Every shot in it is real gameplay or one of the game's own cut-scenes, recorded from the game.
This folder holds everything needed to make it again.

## How it is made

1. **Film the takes.** `tools/trailer.tscn` loads a stage, hides the HUD, mutes the game's music
   and runs a list of scripted shots with its own camera, while the hero fights by itself.
   Godot's Movie Maker mode records every frame at a fixed 30 fps, however slowly the frame renders.
   There are four takes, one per stage: `kaldor`, `foundry`, `prison` and `radio`, and a short one,
   `camp`, with only the hero's reveal at the rebel camp (so that shot can be filmed again on its own).

   ```bash
   godot --path . --rendering-method forward_plus --write-movie takes/kaldor.avi --fixed-fps 30 \
       res://tools/trailer.tscn -- takes kaldor
   ```

   The project sets a fixed window size, so a temporary `override.cfg` in the project folder sets
   the recording size (it is ignored by git):

   ```ini
   [display]
   window/size/window_width_override=1920
   window/size/window_height_override=1080

   [editor]
   movie_writer/mjpeg_quality=0.94
   ```

   Each take writes `<take>.avi` and `<take>.json`: the frame range of every shot, and marked moments
   inside a shot (such as `kill`, the frame an officer falls), so the edit can cut on them
   (`clip("kaldor", "finisher", "kill-0.35")`). The takes are filmed with blood and gore at *Full*.

2. **Edit.** `build_trailer.py` cuts the shots out of the takes, puts them on the music, adds the
   title cards and mixes the sound. It needs Python 3 with Pillow, and ffmpeg.

   ```bash
   python3 trailer/build_trailer.py takes work docs/trailer.mp4
   ```

## Files

| File | What it does |
|---|---|
| `edit.py` | The edit: which shot plays when (the cuts sit on the beats of the music), the title cards, the music passages, the sound hits and the game-sound levels. |
| `build_trailer.py` | Renders the edit with ffmpeg: cuts, colour grade, titles, mix, loudness to −14 LUFS. |
| `titles.py` | Draws the title cards with Pillow (statements, name cards, logo, credits). |
| `fonts/` | Bebas Neue and Oswald, both under the SIL Open Font License (licence texts included). |
| `audio/` | The music and sound effects. All are real recordings under CC0 or CC BY; see `audio/CREDITS.md`. |

## Music and sound credits

- Music: "Five Armies" Kevin MacLeod (incompetech.com)
  Licensed under Creative Commons: By Attribution 4.0 License
  http://creativecommons.org/licenses/by/4.0/
- Music (`audio/music_4.flac`): "Nerves" Kevin MacLeod (incompetech.com)
  Licensed under Creative Commons: By Attribution 4.0 License
  http://creativecommons.org/licenses/by/4.0/
- Taiko hit: "taiko1.aif" by whatsanickname4u (https://freesound.org/s/95624/), CC BY 3.0
  (https://creativecommons.org/licenses/by/3.0/). Trimmed and normalized.
- All other sounds are CC0: orchestral percussion from Versilian Studios' VSCO 2 Community Edition,
  and recordings by Dave Welsh, Sadiquecat, Dalesome, Danjocross, Duasun, itmightgetloud and
  Garuda1982 on freesound.org.

Full sources, licences and the changes made to each file are listed in [`audio/CREDITS.md`](audio/CREDITS.md).
