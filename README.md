# Red Banner: Uprising

A Musou-style ("one against a thousand") action game for **Godot 4.8**.

The city of Kaldor has lived for fourteen years under **the Directorate**, a fictional fascist regime with
curfews, informants, labor camps and Grand Marshal Vorn's Iron Guard. Lead the uprising as one of two
fighters, cut through hundreds of soldiers, liberate the city's outposts, storm the Ministry of Order and
bring down Grand Marshal Vorn.

| Fighter | Weapon | Style |
|---|---|---|
| **Mara Kade, "the Red Banner"** | Glaive | Fast and far-reaching: 6-hit combo, whirling spins, dashing charge attacks |
| **Tomas Varga, "the Anvil"** | Sledgehammer | Slow but crushing: 5-hit combo, ground pounds, an earthquake leap and the *Forge Breaker*; more health |

All characters, places and organizations are fictional.

| | |
|---|---|
| ![Main menu](docs/screenshots/main_menu.jpg) | ![Fighting in Unity Plaza](docs/screenshots/plaza_fight.jpg) |
| ![Fury attack](docs/screenshots/fury_attack.jpg) | ![The Ministry gate](docs/screenshots/ministry_gate.jpg) |
| ![Choose your fighter](docs/screenshots/fighter_select.jpg) | ![The armored car "Iron Fist"](docs/screenshots/armored_car.jpg) |
| ![Freeing the prisoner convoy](docs/screenshots/prisoner_convoy.jpg) | ![The gate closes when time runs out](docs/screenshots/gate_closed.jpg) |

*Screenshots from the automated test, rendered in software (compatibility renderer). On a real GPU the game
uses the Forward+ renderer with shadows, glow and ambient occlusion.*

## How to play

1. Install [Godot 4.8](https://godotengine.org/download) (standard build, no C# needed).
2. Open Godot, choose **Import**, pick this folder's `project.godot` and press **Run** (F5).
   The first start imports the assets, which takes a moment.

### Mission

1. **Liberate the four outposts**: West Checkpoint, East Checkpoint, Labor Camp 7 and the Iron Guard
   Barracks. Each outpost keeps sending soldiers while you are near. Once you have beaten enough of them, its
   commander appears. Defeat the commander to liberate the outpost: you are healed, gain Fury and new
   rebels join you.
2. When all four have fallen, **the Ministry gate opens**, but the workers can only hold the gate machinery
   for 2:30. If you are not through in time, the gate closes and the workers need 40 seconds to force it open
   again.
3. **Defeat Grand Marshal Vorn** in front of the Ministry. He gets angrier at 66 % and 33 % health and calls
   in his Iron Guard.

You lose if your fighter falls. Explosive barrels are scattered around the city; hit one to blow up the
soldiers around it.

### Mission events

- **Ilya Sorn in danger:** the uprising's organiser is ambushed on Market Street or Foundry Street. Clear
  the ambush and he fights at your side; if he dies, morale drops.
- **Prisoner convoy:** guards march prisoners from Labor Camp 7 to the Ministry's cells. Beat every guard
  before the column reaches the gate and the freed prisoners take up the guards' rifles.
- **Armored car "Iron Fist":** a mid-boss that rolls in after the second liberated outpost. It turns slowly,
  fires machine-gun bursts from its turret and rams anything in front of it. Get close and hit hard.
- **Counterattacks:** the Directorate tries to retake liberated outposts. If its officer holds the flag for
  10 seconds, the outpost is lost again.

### Morale

The bar under the objective shows who is winning: blue is the uprising, red is the Directorate. Liberated
outposts, defeated officers, rescues and the armored car push it towards the rebels (they hit up to 35 %
harder). Lost outposts, a closed gate, fallen comrades and reinforcements push it towards the regime (its
soldiers hit up to 25 % harder).

### Enemies

Riflemen, riot-shield troopers (block frontal blows; use charge attacks), officers (block and combo),
**flamethrower troopers** (burning cone; their fuel tanks explode when they fall, hurting their comrades),
**snipers on the watchtowers** (a red laser tracks you, dodge when it starts to blink; strike the tower
to knock them down), the armored car and Grand Marshal Vorn.

### Controls

| Action | Keyboard / Mouse | Gamepad |
|---|---|---|
| Move | WASD / arrow keys | Left stick |
| Camera | Mouse | Right stick |
| Attack (combo of up to 6 hits) | Left mouse / J | X |
| Charge attack | Right mouse / K | Y |
| Fury attack (Musou), when the orange bar is full | Q / middle mouse / L | B |
| Dodge | Space / Shift | A / RT |
| Lock-on (officers first; press again to release) | Tab / F | LB |
| Re-center camera | R | R3 |
| Pause | Esc / P | Start |

**Combo system:** the charge attack changes depending on how many normal attacks came before it.
Attack, Attack, Charge is a launcher; four attacks then Charge is a spinning whirlwind; and so on (Mara C1 to
C6, Tomas C1 to C5). You fill the Fury bar by landing hits and taking damage. The Fury attack makes you
invulnerable and ends in a huge explosion. Some blows are **critical hits** (gold number, flash and a short
slow-motion); damage numbers can be turned off in the settings.

**Lock-on:** keeps the camera on one enemy, shows a reticle and its health bar, and makes your attacks turn
towards it. When the target falls, the lock jumps to the next officer nearby.

### Settings

Main menu or pause menu: music and effects volume, mouse sensitivity, invert mouse Y, graphics quality
(Low / Medium / High), fullscreen and damage numbers. Settings, the chosen fighter and the difficulty are
saved to `user://settings.cfg`.

## Project layout

```
project.godot
scenes/           main_menu.tscn, battle.tscn (both are built in code)
scripts/
  autoload/       game.gd (units, spatial queries, morale, input map), settings.gd (saved options,
                  audio buses, graphics presets), sfx.gd (audio), fx.gd (particles, damage numbers)
  units/          unit.gd (base), player.gd (both fighters, lock-on), enemy.gd (grunt / rifle / shield /
                  officer / flamethrower / sniper / boss), armored_car.gd, ally.gd, prisoner.gd
  world/          level.gd (city builder + A* grid), outpost.gd, battle.gd (mission + events), barrel.gd,
                  pickup.gd
  ui/             hud.gd, minimap.gd, main_menu.gd (with fighter select), settings_panel.gd
  fx/             weapon_trail.gd, projectile.gd
  data/           asset_meta.gd (generated: animation timings, collision boxes)
  combat.gd, camera_rig.gd
assets/
  models/         .glb models (generated)
  textures/       .png textures (generated)
  sfx/            sounds and music (downloaded, see assets/sfx/CREDITS.md)
tools/            Python asset generators, preview scenes and an automated play-through test
```

## Models and textures are our own

Every 3D model, animation and texture is generated by the Python scripts in `tools/`. Nothing was downloaded.

- `tools/glb.py`: a small glTF 2.0 (GLB) writer with skinned meshes, a skeleton, baked animations
  (including a two-handed IK for the glaive grip) and emissive materials.
- `tools/gen_characters.py`: Mara, Tomas, the Directorate soldier, the riot-shield trooper, the
  flamethrower trooper, the sniper, the officer, Grand Marshal Vorn, two rebel fighters, prisoners and the
  waving flags, plus all their animations (combos, charge attacks, Fury attacks, dodge, hit reactions,
  knockdown, death, victory and more).
- `tools/gen_props.py`: buildings, the Ministry of Order, walls and gate, the statue, the fountain,
  watchtowers, barricades, the armored car (with a separate turret), car wrecks, lamps, tents and more.
- `tools/gen_textures.py`: flags, propaganda posters, rebel graffiti, banners, ground textures and UI icons.

Rebuild all assets (needs Python 3 with `numpy` and `Pillow`):

```bash
pip install numpy pillow
```

```bash
python3 tools/build_assets.py
```

`python3 tools/build_assets.py hero` rebuilds just one asset. The script also rewrites
`scripts/data/asset_meta.gd`, which holds the animation hit timings and collision boxes.

## Automated test

`tools/autotest.tscn` plays through the whole battle with scripted input and some shortcuts (it captures
every outpost and defeats the boss) and saves screenshots:

```bash
godot --path . res://tools/autotest.tscn -- /tmp/red_banner_shots tomas
```

The last argument picks the fighter (`mara` or `tomas`). The test also exercises lock-on, a flamethrower
trooper, a tower sniper and every mission event. `tools/menu_shot.tscn` does the same for the main menu,
the fighter select and the settings. With `--headless` the play-through runs without
screenshots and logs the CPU time per frame instead.

## Credits

**Game code, 3D models, animations and textures:** made for this project.

**Music**

- "JRPG Epic Rock Battle Theme #1" by HydroGene, CC0
- "Ashbringer (Epic Main Menu Theme)" by William Hector, CC-BY 4.0, https://opengameart.org/content/ashbringer-epic-main-menu-theme
- "Victory Fanfare Short" by cynicmusic, CC0
- "Lose Game Short Music Clip" by Robin Lamb, CC0

**Sound effects that need attribution (CC-BY 3.0)**

- "Battlecry" by spookymodem, https://opengameart.org/content/battlecry
- "11 male human pain/death sounds" by Michel Baradari, https://opengameart.org/content/11-male-human-paindeath-sounds
- "Gunshot Sounds" by Tabasco / Vincent Sevedge, https://opengameart.org/content/gunshot-sounds
- "Big Explosion" (Yo Frankie!) by the Blender Foundation, https://opengameart.org/content/big-explosion

**CC0 sound effects** by qubodup, Independent.nu, rubberduck, Still North Media (Ben Jaszczak & Brian
Nelson), Jan Schupke, EmoPreben, thebardofblasphemy, wolfwoot, Joth, untamedpixels, lentikula, artisticdude,
Eldritch Grim, aquinn, Fantozzi, Kenney, StarNinjas and HaelDB, all from https://opengameart.org.

The sounds were trimmed, mixed down to mono, normalized and in some cases layered or mixed. The battle
ambience is our own mix of several of the sounds above. The complete list with source links, licenses and
the changes we made is in [`assets/sfx/CREDITS.md`](assets/sfx/CREDITS.md).
License texts: https://creativecommons.org/licenses/by/3.0/ and https://creativecommons.org/licenses/by/4.0/
