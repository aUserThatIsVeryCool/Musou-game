# Ideas for a fifth fighter

Mockups only: nothing in this folder is part of the game, and Godot skips it (`.gdignore`).
The finished cards are in `docs/concepts/`.

| No. | Fighter | File |
| --- | --- | --- |
| 1 | The Houndmaster, Radek Wolny, with his dog Nine | `f1_radek.py` |
| 2 | The Owl, Runa Lind | `f2_runa.py` |
| 3 | The Wall, Halina Mur | `f3_halina.py` |
| 4 | The Nobody, No. 307 | `f4_nobody.py` |
| 5 | The Surgeon, Dr. Irena Krol | `f5_irena.py` |
| 6 | The Fire Chief, August Brand | `f6_brand.py` |

## Build the figures

Each script uses the game's own character generator (`tools/gen_characters.py`) and writes two still
poses, `hero` and `action`, to `build/concepts/glb`:

```bash
python3 tools/concepts/f3_halina.py
```

## Photograph them on the real maps

```bash
GODOT=/path/to/godot tools/concepts/studio/studio.sh start kaldor
```

```bash
tools/concepts/studio/studio.sh shoot 1 1.0 build/concepts/pictures halina_hero halina_action
```

```bash
tools/concepts/studio/studio.sh quit
```

The scenes are in `studio/_scn.gd`. Halina and No. 307 stand in Kaldor, Radek and Irena in the prison,
August in the foundry and Runa at the radio station.
