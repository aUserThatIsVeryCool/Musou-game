# Trailers

There are three trailers, all 1920×1080 at 30 fps. Every shot in them is real gameplay, one of the game's own
cut-scenes or a scene set up with the game's own figures, recorded from the game. This folder holds everything
needed to make them again.

- [`docs/trailer.mp4`](../docs/trailer.mp4) (2:39, to "Vanguard"): **the current trailer**, about the whole game: five
  stages, nine fighters, five bosses, the last blows, the sinking cruiser and the statue. Its edit is `edit.py`, its
  director `tools/trailer_full.tscn`.
- [`docs/trailer_second.mp4`](../docs/trailer_second.mp4) (about 110 seconds, to "Nerves"): the second trailer, for the
  fourth fighter **Ivo Raszek**, the first new enemies (machine-gun nests, grenadiers, mounted police), the training
  yard and the outfits. Its edit is `edit_second.py`.
- [`docs/trailer_first.mp4`](../docs/trailer_first.mp4) (about 88 seconds, to "Five Armies"): the first trailer, the
  first four stages and their bosses. Its edit is `edit_first.py`.

The two older ones were filmed with `tools/trailer.tscn`, before the characters and the maps were rebuilt. Filming
their takes again gives today's characters and maps.

## How the current trailer is made

1. **Look at the shots.** `tools/trailer_full.tscn` has one take per fighter (`mara`, `tomas`, `vesna`, `ivo`,
   `august`, `halina`, `nobody`, `radek`, `runa`) and one for the menu (`menu`). Every shot sets its own scene, so any
   of them can be filmed again on its own. As small pictures, two for every second:

   ```bash
   godot --path . --fixed-fps 30 --resolution 960x540 res://tools/trailer_full.tscn -- previews halina stills=2
   ```

2. **Film the takes.** Godot's Movie Maker mode records every frame at a fixed 30 fps, however slowly it is drawn.
   `cuts` first writes down which seconds of every shot the edit shows; only those are drawn:

   ```bash
   python3 trailer/build_trailer.py cuts previews takes
   ```

   ```bash
   godot --path . --rendering-method forward_plus --write-movie takes/halina.avi --fixed-fps 30 \
       res://tools/trailer_full.tscn -- takes halina
   ```

   The project sets a fixed window size, so a temporary `override.cfg` in the project folder sets the recording size
   (it is ignored by git):

   ```ini
   [display]
   window/size/window_width_override=1920
   window/size/window_height_override=1080

   [editor]
   movie_writer/mjpeg_quality=0.94
   ```

   Each take writes `<take>.avi` and `<take>.json`: the frame range of every shot, and marked moments inside a shot
   (such as `blow`, the last blow on a boss), so the edit can cut on them (`clip("ivo", "kreutz_last", "shot2-0.85")`).
   A single shot can be filmed again on its own (add `only=ram` at the end, into another folder); put next to the
   takes as `halina.ram.avi` and `halina.ram.json`, it is used instead of the one in the take.

3. **Edit.** `build_trailer.py` cuts the shots out of the takes, puts them on the beats of the music, adds the title
   cards and mixes the sound. It needs Python 3 with Pillow, and ffmpeg.

   ```bash
   python3 trailer/build_trailer.py takes work docs/trailer.mp4
   ```

## The older trailers

They are filmed and built the same way, with their own director and edit:

```bash
godot --path . --rendering-method forward_plus --write-movie takes_old/kaldor.avi --fixed-fps 30 \
    res://tools/trailer.tscn -- takes_old kaldor
```

```bash
python3 trailer/build_trailer.py takes_old work_second docs/trailer_second.mp4 edit_second
```

```bash
python3 trailer/build_trailer.py takes_old work_first docs/trailer_first.mp4 edit_first
```

The first trailer has the takes `kaldor`, `foundry`, `prison`, `radio` and `camp`. The second adds `ivo`, `yard`,
`cavalry`, `mara_o`, `tomas_o` and `vesna_o` and reuses the boss fights, two Fury attacks and the statue's fall from
the first trailer's takes. Both are filmed with blood and gore at *Full*; the current trailer shows blood only.

## Files

| File | What it does |
|---|---|
| `edit.py` | The current trailer's edit: which shot plays when, the title cards, the music passages, the sound hits and the game-sound levels. |
| `edit_second.py`, `edit_first.py` | The older trailers' edits, in the same form. |
| `build_trailer.py` | Renders an edit with ffmpeg: cuts, colour grade, titles, mix, loudness to −14 LUFS. |
| `cards.py` | The current trailer's moving title cards, in the style of the game's own menus. |
| `titles.py` | The older trailers' title cards, and the picture for the README. |
| `fonts/` | Bebas Neue and Oswald, both under the SIL Open Font License (licence texts included). |
| `audio/` | The music and sound effects. All are real recordings under CC0 or CC BY; see `audio/CREDITS.md`. |

## Music and sound credits

- Music of the current trailer (`audio/music_5.flac`):
  'Vanguard' by Scott Buckley - released under CC-BY 4.0. www.scottbuckley.com.au
  **If you upload the trailer to YouTube, this line has to stand in the video's description** (the composer asks for
  it on [his page](https://www.scottbuckley.com.au/library/vanguard/)).
- Music of the second trailer (`audio/music_4.flac`): "Nerves" Kevin MacLeod (incompetech.com)
  Licensed under Creative Commons: By Attribution 4.0 License
  http://creativecommons.org/licenses/by/4.0/
- Music of the first trailer (`audio/music_3.flac`): "Five Armies" Kevin MacLeod (incompetech.com)
  Licensed under Creative Commons: By Attribution 4.0 License
  http://creativecommons.org/licenses/by/4.0/
- Taiko hit (first trailer only): "taiko1.aif" by whatsanickname4u (https://freesound.org/s/95624/), CC BY 3.0
  (https://creativecommons.org/licenses/by/3.0/). Trimmed and normalized.
- All other sounds are CC0: orchestral percussion from Versilian Studios' VSCO 2 Community Edition,
  and recordings by Dave Welsh, Sadiquecat, Dalesome, Danjocross, Duasun, itmightgetloud and
  Garuda1982 on freesound.org.

Full sources, licences and the changes made to each file are listed in [`audio/CREDITS.md`](audio/CREDITS.md).
