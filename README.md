# Red Banner: Uprising

A Musou-style ("one against a thousand") action game for **Godot 4.8**.

The city of Kaldor has lived for fourteen years under **the Directorate**, a fictional fascist regime with
curfews, informants, labor camps and Grand Marshal Vorn's Iron Guard. Lead the uprising with nine fighters, **two of
them side by side in every battle**, through a campaign of six stages: free the ironworks, break open Blackwater
Prison, seize Radio Kaldor, take the harbour, save the Kessel Dam high in the snow and finally storm the Ministry of Order
and bring down Grand Marshal Vorn.

| Fighter | Weapon | Style |
|---|---|---|
| **Mara Kade, "the Red Banner"** | Glaive | Fast and far-reaching: 6-hit combo, whirling spins, dashing charge attacks |
| **Tomas Varga, "the Anvil"** | Sledgehammer | Slow but crushing: 5-hit combo, ground pounds, an earthquake leap and the *Forge Breaker*; a lot of health |
| **Vesna Dray, "the Wildcat"** | Twin machetes | Fastest and most critical: 7-hit combo, an untouchable dash slash, a satchel of dynamite and the *Wildcat Frenzy*; little health |
| **Ivo Raszek, "the Deserter"** | Cavalry sabre and revolver | An Iron Guard lieutenant who would not fire on the strikers: sabre cuts mixed with revolver shots that pick off soldiers up to 18 m away, the *Six Shooter*, the *Lancer's Charge* and the *Iron Rain* |
| **August Brand, "the Fire Chief"** | Fire axe and fire hose | Sweeps whole rows off their feet with real water; whoever is soaked cannot fire a shot; the axe splits shields in two |
| **Halina Mur, "the Wall"** 🔒 | Riot shield and baton | Slow and hardest to bring down: a perfectly timed guard throws blows and bullets back, the *Battering Ram* pushes a whole squad along |
| **No. 307, "the Nobody"** 🔒 | Rifle, bayonet, stick grenades | One of the thousand soldiers you knock down: the enemy loses him among its own, and his Fury brings his old company over to your side |
| **Radek Wolny, "the Houndmaster"** 🔒 | Five metres of chain, and his dog Nine | Keeps everybody at a distance while Nine pins officers down and fetches supplies; the regime's own dogs change sides |
| **Runa Lind, "the Owl"** 🔒 | Scoped rifle | Shoots whole rows from far away, sets tripwires, marks one enemy for everybody; weak up close |

🔒 joins once you have earned it, see [*Winning fighters over*](#winning-fighters-over).

All characters, places and organizations are fictional.

**Trailer:** [watch `docs/trailer.mp4`](docs/trailer.mp4) (1080p, 2:39, recorded from the game): the whole game, with
five of the six stages, nine fighters and five bosses. The two older trailers are
[`docs/trailer_second.mp4`](docs/trailer_second.mp4) (110 seconds, Ivo Raszek and the new enemies) and
[`docs/trailer_first.mp4`](docs/trailer_first.mp4) (88 seconds, the first campaign); they show the old characters and
maps. How they are made, and the credits for their music and sounds, are in [`trailer/README.md`](trailer/README.md).

[![Trailer: Red Banner: Uprising](docs/trailer_poster.jpg)](docs/trailer.mp4)

| | |
|---|---|
| ![Mara Kade at the Foundry](docs/screenshots/mara_foundry.jpg) | ![The Directorate's men come in different builds, with different gear](docs/screenshots/directorate_squad.jpg) |
| ![Choose your fighter: there are nine of them](docs/screenshots/fighter_select.jpg) | ![A fighter still to be won over, and how far you are](docs/screenshots/fighter_locked.jpg) |
| ![August Brand, the Fire Chief: the Water Cannon](docs/screenshots/august_foundry.jpg) | ![Halina Mur, the Wall: her Fury, the Shield Wall](docs/screenshots/halina_kaldor.jpg) |
| ![No. 307, the Nobody: his old company changes sides](docs/screenshots/nobody_kaldor.jpg) | ![Radek Wolny, the Houndmaster: Chain Sweep, while Nine holds an officer](docs/screenshots/radek_prison.jpg) |
| ![Runa Lind, the Owl: one shot through a whole row](docs/screenshots/runa_radio.jpg) | ![Finisher: the Wall over Overseer Brask](docs/screenshots/finisher_halina.jpg) |
| ![Finisher: the Fire Chief turns the hose on Colonel Kreutz](docs/screenshots/finisher_august.jpg) | ![Finisher: No. 307 stops Overseer Brask's club with his rifle](docs/screenshots/finisher_nobody.jpg) |
| ![Finisher: Tomas brings the hammer down on Colonel Kreutz](docs/screenshots/finisher_kreutz.jpg) | ![Finisher: Mara vaults over Grand Marshal Vorn](docs/screenshots/finisher_vorn.jpg) |
| ![Finisher: Mara under Commodore Skarn's anchor](docs/screenshots/finisher_skarn.jpg) | ![Finisher: Nine holds the commodore while Radek tears the anchor out of his hands](docs/screenshots/finisher_radek.jpg) |
| ![The campaign: best rank per stage](docs/screenshots/campaign_select.jpg) | ![Stage clear: results, rank, and a new fighter joins](docs/screenshots/results_rank.jpg) |
| ![Stage 1, The Foundry: a duel at the rail crossing](docs/screenshots/foundry_duel.jpg) | ![The fight against Overseer Brask at the blast furnace](docs/screenshots/foundry_brask.jpg) |
| ![Stage 2, Blackwater Prison: a searchlight finds you](docs/screenshots/prison_alarm.jpg) | ![Warden Ilse Marr and her dogs](docs/screenshots/prison_marr.jpg) |
| ![Stage 3, Radio Kaldor: the propaganda boulevard](docs/screenshots/radio_boulevard.jpg) | ![Main menu: the fighter you played last, the others at the fire](docs/screenshots/main_menu.jpg) |
| ![Stage 4, The Harbour: the docks, the drawbridge to Battery Point and the cruiser in the roads](docs/screenshots/harbour_view.jpg) | ![Water is a weapon: Halina rams a squad over the edge of the quay](docs/screenshots/harbour_water.jpg) |
| ![The cruiser shells the quay: get out of the red rings, the soldiers do not](docs/screenshots/harbour_shelling.jpg) | ![The captured coastal gun hits the cruiser "Obedience"](docs/screenshots/harbour_hit.jpg) |
| ![Commodore Skarn climbs out of the sea while his ship goes down behind him](docs/screenshots/harbour_skarn.jpg) | ![He brings the sea with him: dodge through the wave](docs/screenshots/harbour_wave.jpg) |
| ![Stage 5, The Kessel Dam: the gorge, the arch bridge and the falls](docs/screenshots/dam_view.jpg) | ![The dam seen from the arch bridge](docs/screenshots/dam_bridge.jpg) |
| ![The quarrymen's last charge: an avalanche comes down on the pass road](docs/screenshots/dam_avalanche.jpg) | ![Chief Engineer Strahl calls the lightning down on you](docs/screenshots/dam_strahl.jpg) |
| ![The lamps of Kaldor, far down in the plain, before the current is cut](docs/screenshots/dam_lights.jpg) | ![Every map has a troop of its own: works guard, warder, propaganda company, marine, mountain guard, Iron Guard](docs/screenshots/uniforms.jpg) |
| ![Intro: the flight over Kaldor](docs/screenshots/intro_kaldor.jpg) | ![Fighting at dusk](docs/screenshots/plaza_fight.jpg) |
| ![Fury attack](docs/screenshots/fury_attack.jpg) | ![A liberated district: the Old Market under the rebels' flag](docs/screenshots/liberated_district.jpg) |
| ![The armored car "Iron Fist" arrives](docs/screenshots/armored_car.jpg) | ![The prisoner convoy: free it before it reaches the Ministry](docs/screenshots/prisoner_convoy.jpg) |
| ![Storming the gate of the Ministry](docs/screenshots/ministry_gate.jpg) | ![Grand Marshal Vorn](docs/screenshots/vorn_entrance.jpg) |
| ![The crowd pulls down Vorn's statue](docs/screenshots/statue_pull.jpg) | ![Kaldor is free](docs/screenshots/kaldor_free.jpg) |
| ![A watchtower comes down on the Directorate's soldiers](docs/screenshots/tower_collapse.jpg) | ![Touch controls on a phone or tablet](docs/screenshots/touch_controls.jpg) |
| ![Kaldor's skyline runs on to the hills on the horizon](docs/screenshots/kaldor_skyline.jpg) | ![Past the edge of the map the streets carry on](docs/screenshots/kaldor_street_edge.jpg) |
| ![Searchlights cut through the night at Blackwater Prison](docs/screenshots/searchlights_fog.jpg) | ![Rain: a burning car and a street lamp mirrored on the wet street](docs/screenshots/wet_streets.jpg) |

*All pictures were taken in the game itself, by automated test runs and a few posed scenes, drawn in software with the
Forward+ renderer at High quality. The two older trailers were recorded before the characters and the maps were
rebuilt and still show the old ones. On a real GPU the game uses the Forward+ renderer with shadows, glow, ambient occlusion and,
at High quality, volumetric fog.*

## How to play

1. Install [Godot 4.8](https://godotengine.org/download) (standard build, no C# needed).
2. Open Godot, choose **Import**, pick this folder's `project.godot` and press **Run** (F5).
   The first start imports the assets, which takes a moment.

### The campaign

Six stages, played in order; each cleared stage unlocks the next. Every stage is a big map (about
180 to 350 m across) with **650 to 1,000 Directorate soldiers** to beat on the way. Progress and the best result
of every stage and fighter are saved to `user://progress.cfg`. **Campaign** in the main menu lists the stages with
your best rank; under them stand the place, the task in one sentence, the boss and your best run, and the
**difficulty** (Easy / Normal / Hard). The whole briefing is on the loading card.

| Stage | Where and when | Goal | Boss |
|---|---|---|---|
| **1. The Foundry** | Ironworks, sunrise | Free six workshops, from the coke ovens and the ore yard (with an armoured car) to the workers' quarter (the workers rise with you), deal with the spotter balloon and its mortars, then defuse three charges on the blast furnace within 2:00 while relief columns march on it | **Overseer Brask**: shield wall, then bull rushes, then molten slag |
| **2. Blackwater Prison** | Prison, deep night | Knock out three searchlight towers without being seen (a beam that finds you raises the alarm and the dogs come), get through the gate, smash open three cell blocks and free Ilya. Then **break out**: through the work gate, across the exercise yard and down the quarry road past three roadblocks to the quarry halt (Ilya holds the work gate with five freed prisoners; more run over from the cells while it is attacked) | **Warden Ilse Marr**: baton and pistol, then dogs and tear gas, then ambushes from the smoke |
| **3. Radio Kaldor** | Boulevard of Unity, dusk | Take the two relay stations and the three strongpoints round them (Old Arcades, Press House, Tram Depot, which also stops the armoured tram), then hold the plaza for 2 minutes against 13 marching waves while Dana broadcasts Ilya's call to rise (the broadcast stops while soldiers reach the transmitter) | **Colonel Anton Kreutz**, in a duel ring: parries, then riot police and side-steps, then lightning lunges |
| **4. The Harbour** | Docks, high noon | Free the six strongpoints of the docks while the cruiser *Obedience* shells the quays and lands marines from barges; every strongpoint you take hurts the fleet. Cross the drawbridge to Battery Point, take the Directorate's own coastal gun and sink the cruiser with three shells (see *The Harbour*) | **Commodore Jorund Skarn** climbs out of the water with his ship's anchor: waves over the quay, then the anchor cast on its chain, then the whirl |
| **5. The Kessel Dam** | Mountain valley in the snow, afternoon | Free five of the six strongpoints on both banks of a gorge 56 m deep; each sets something going, from an avalanche to a cableway full of comrades. Then storm the crest of the dam and stop five trolleys full of dynamite, two of them coming from both ends at once (see *The Kessel Dam*) | **Chief Engineer Viktor Strahl** with an electric lance: arcs that jump nine metres, rings of current to roll through, lightning at marked spots until he burns himself out |
| **6. The Battle of Kaldor** | The whole city, dusk to dawn | Cross the river, liberate 7 of the 9 outposts, get through the Ministry gate in time | **Grand Marshal Vorn** |

Every boss changes tactics at 66 % and 33 % health, announced with a roar and a banner.

Your fighter grows from stage to stage (a first run meets Brask at about level 3, Marr at 6, Kreutz at 8, Skarn at 9),
so the first boss is the gentlest. Brask: 5,000 health on Normal (6,000 against two fighters), a smaller sweep,
longer pauses between his blows, a shield that breaks sooner and leaves him dazed longer, and about 45
soldiers joining the fight instead of about 80. Measured with a scripted player at level 3 (combos, dodging the red
flashes, Fury when full; six fights over the three fighters): it used to take about 2.6 health bars of damage
to beat him, more than Marr (2.4); now it takes about 1.7, and the fight is over in about a minute.

**Each boss is a step harder than the last.** Measured the same way after the stun changes (see *Getting
knocked about*), on Normal, at the level a first run reaches each boss: Brask takes about 1.3 health bars of
damage to beat, Marr about 1.6, Kreutz about 1.7 and Vorn about 2.2 (level 10, about a minute and a half).
Vorn used to be a wall: 5 to 7 bars and up to four minutes, because he swung almost without a pause and his
Iron Guard came in squads of 8 and then 10. Now every swing ends with a short opening (about a second,
a little shorter each time he gets angrier), he has 8,800 health (10,560 against two fighters) and hits a bit less hard,
his Iron Storm comes every 11 to 14 seconds instead of 9 to 12, and his guard arrives as two squads of 8 (fewer shields),
then one of 9.

Commodore Skarn came later and was measured with a newer scripted player, in the harbour itself with his soldiers and
your comrades around him (level 9, Normal, twelve fights over three fighters): about 1.7 health bars and a minute and a
quarter. The same player loses as much against Vorn and about 2.3 bars against Kreutz. Skarn strikes seldom and hard: a
heavy blow costs 10 to 15 % of your health, but it warns you first, hits only once and leaves him open.

**A bit harder all round.** With two fighters the game had become too easy: a computer player who answers about half of the
blows and throws nothing won 28 of 30 boss fights on Normal. So everything the regime has is now worth a tenth more (its
blows, the health of its officers and bosses, its columns; Kreutz only half of that and Skarn nothing, they were hard enough),
one more soldier strikes at a time while two of you are on your feet, and Brask, Marr and Vorn stand up to two fighters longer. The same player with two fighters, at the level a first run
reaches each boss:

| Boss | Won before | Somebody went down | Won now | Somebody goes down |
|---|---|---|---|---|
| Brask | 6 of 6 | never | 6 of 6 | never |
| Marr | 6 of 6 | never | 7 of 8 | 2 times |
| Kreutz | 6 of 6 | 2 times | 7 of 9 | 4 times |
| Skarn | 4 of 6 | 2 times | 3 of 6 | 3 times |
| Vorn | 6 of 6 | never | 5 of 9 | 5 times |

That is 74 % instead of 93 %. In a crowd, two fighters lose about a fifth more health; the time spent staggered or on the
ground is the same as before (about 15 %). Alone little changes (that player wins 5 of 30, before and now), and **Brask is
exactly as he was** then; his blows and his charge have not changed for anybody. Easy and Hard have moved up with it. The values: `DIFFICULTIES` in `scripts/autoload/game.gd`, `two` and `haste` in
`scripts/units/boss.gd`.

**Brask's bull rush hits once.** It used to hit on every frame you stayed in front of him while he ran:
measured, one rush took 960 health (24 hits of 40), a third of a level-30 fighter's health and two thirds of
a fresh Mara's. Now each rush knocks a fighter down once, for 75 on Normal (one and a half of his normal
blows). It still hurts, and it still cannot be guarded, but it no longer ends a fight.

**Comrades join every boss fight.** Once you come within 45 m of a stage's boss, the liberated camps
nearest to him send fighters: up to three sentries from each camp leave their posts (the riflemen stay on the
sandbags, one sentry always keeps the flag, and a camp under attack sends nobody) and march over, five at first.
Whenever that group is nearly spent, three more come, at least 25 seconds later, four groups in all. They go
straight for the boss and work round to his back while he deals with someone else, and they are the camps'
best (360 health instead of 220). The HUD shows "5 comrades on the way to Overseer Brask" while they march.
Where no camp is free (the prison), fighters from the rebels' own camp come up the road. Kreutz's duel stays
the hero's alone until he calls in his riot squad or the duel ends. The camps fill their empty posts again
once they are quiet. The camps send these fighters on their own, so the ones who fall do not count against
*Comrades saved* on the results screen.

**Duels:** an officer may challenge you. His soldiers form a ring and watch; beat him inside the ring
(within 60 seconds for officers) for a big boost of morale and Fury. Leave the ring and the people lose heart,
and the ring attacks.

### Results and ranks

After each stage a results screen grades four things from S to C: clear time (against the stage's par
time), KOs, damage taken and comrades saved. Each stage also has **three bonus objectives** (for example
"Bring down the spotter balloon" or "Raise no more than one alarm"); together with a big combo they raise
the overall rank **S, A, B or C** and the score. The screen shows your best result and what you unlocked, with
buttons for the next stage, a retry, the stage select and the main menu. A pair shares the rank: it is written down for
both. The screen is printed as a newspaper front
page: after a victory the uprising's own paper, *The Red Banner*, with a headline for the stage ("KALDOR
RISES", "BLACKWATER FALLS"), the grades and experience as its articles and the rank stamped on in red ink;
after a defeat the Directorate's grey *Herald* gloats, with the rebels' answer stamped on it in red.

| Stage | KO target (grade S) | Par time |
|---|---|---|
| The Foundry | 700 | 20:00 |
| Blackwater Prison | 500 | 18:00 |
| Radio Kaldor | 650 | 20:00 |
| The Harbour | 800 | 22:00 |
| The Battle of Kaldor | 1,000 | 25:00 |

### A full battlefield

The stages keep the streets full without flooding them. Squads wait in their quarter until you come within
about 115 m. Reinforcements and big waves form up at far street entrances, out of sight where possible, and
march in as columns, mostly rank-and-file soldiers with officers and elites among them. A soft cap keeps
about 450 Directorate soldiers alive at once (300 in Blackwater, where everything funnels down one road); named officers, counterattacks, roadblock squads and boss guards
always come, cap or not.

**Distant soldiers are a cheap crowd.** Only soldiers near you (about 34 m, see "Crowd detail" in the
settings) are fully simulated with physics and animation. Farther away, rank-and-file soldiers, riflemen,
shield troopers, flamers, dogs, riot police and rebels join a crowd: they think 2 to 4 times a second, share
cached paths, keep marching in their columns, and fight each other with simple damage ticks. They are drawn as
one batch per model with their run, walk, idle, cheer and attack cycles baked into the GPU, with simpler meshes
farther out. The moment one is hit, comes near you or the camera, is locked on to or is targeted by a nearby
fighter, it steps back into full simulation in the same place and pose. Officers, bosses, duelists, snipers on
towers and anyone named are always fully simulated. With 500 enemies a frame takes about 8 ms instead of 76 ms.

**Reinforcements without a hitch.** A squad used to be built in one frame, and the picture halted. Now a newcomer who arrives far
away joins the crowd without a figure of his own (the crowd is drawn without them); he gets his model, bones and weapon when he comes
near or is struck, so never seventeen at once. Whoever arrives near you stands in line for it, about a millisecond's worth in every frame (`muster.gd`).
The pictures the crowd is drawn from are made in small steps while the opening flight is on, and the long calculations for them
run on the other processor cores (`Crowd.prepare`). Bosses, duelists, horses and a fighter's helpers are unpacked behind the loading
card (`BattleBase.will_need`), and faces, music and the rarer sounds are fetched in the background (`Loader.fetch`).

**Thirty decisions a second.** Soldiers near you make up their minds at every second physics step (`Unit.think_every`),
one half of them at the even and the other half at the odd ones. In between they carry on: the same way, the same turn,
the same pressing apart, so they walk and turn as smoothly as before. A blow is steered at every step, and so are the
hero, the bosses, riders, duels and Radek's dogs. In a fight with 150 soldiers that takes about 15 % off the processor time
of a frame.

**Simple versions for far away.** On Low and Medium quality everything gets simpler with the distance, by a share of the
screen rather than by metres, so that nobody sees it happen (`Settings.COARSE`). Houses, halls, quay walls, lamps and
other things that stand about in numbers have two simple versions of themselves, built by the same generator in a "seen from
afar" mode: no bevels, flat window frames, and nothing that shows from no side (`tools/far.py`; a town house has 8,300
triangles, then 2,500, then 550). Distant soldiers go down to 600 and 300 triangles, rubble to stubs of 15 that are drawn
only where the camera looks. Counted over whole pictures, shadows included, Low now draws 42 to 54 % fewer triangles than
it used to, Medium 20 to 42 %. High looks as it always did.

**Smooth movement at any frame rate.** Bodies move 60 times a second (the physics rate), but a screen may
show 144 frames or more. Every fighter within 45 m of you is drawn part of the way between its last two
physics steps (`Unit.vis` holds the model), and the camera, the name tags and the lock-on reticle follow that
drawn position, so the hero no longer shakes against the camera while walking. A jump of more than 1.5 m in
one step (a teleport) is shown at once.

### Two fighters in one battle

You take **two fighters** into a battle. One is in your hands, the other one fights beside you. Pick the first in the
fighter select, then who goes along; your last pair is suggested, and *Go Alone* is always there.

- **Swap with one button** (T, or D-pad down, or the other one's face on a touchscreen), even in the middle of a beating.
  If the other one is beside you, they dash in with a move of their own that hits everybody around. If they are further away
  than 9 m, **you take over exactly where they stand**: the camera flies across to them, and nothing can hurt them until it is
  there. The HUD, your lock-on and the whole mission follow. **After that it takes 30 seconds until you
  can swap again**: the button on the strip (and the face on a touchscreen) counts them down. If your fighter falls, the
  other one takes over at once, however long ago the last swap was.
- **Nobody ever teleports.** The second fighter goes everywhere on foot. When they want to be with you and are more than
  26 m away they sprint, and beyond 62 m they drop what they are doing and come after you.
- **Whoever is not in your hands thinks for themselves.** About once a second they weigh what matters most and go and do it:
  they come running when you are in trouble; fetch a ration when they are badly hurt; hurry to a strongpoint of yours that is
  being taken back while you are elsewhere, and hold it; stand by Ilya or Dana, defuse one of the sappers' charges, meet a
  landing barge; go after machine gunners (round the side of the nest, never into the barrel), grenadiers, riflemen and
  officers up to 40 m away; come into a strongpoint you are storming from another side; and when nothing is going on they
  look ahead. Whatever they have done for a while they get tired of, and everybody has their own taste: Vesna and Runa like
  hunting, Ivo goes for officers, Tomas and Halina for holding a place, August for helping you. A few words beside their
  strip say what they are up to and how far away they are. With a boss they stay with you, in a duel they watch from the edge.
- They strike half as hard as in your hands (about as many KOs as when they never left your side), feel less than half of a
  blow, and slowly get their breath back: swap to let somebody recover. *Settings > Second fighter > By your side* keeps
  them close, as they used to be.
- **Struck down is not lost.** If the fighter in your hands goes down, the other one takes over at once. Whoever is down
  comes round after 70 seconds with 40 % of their health, or after 30 if you stay beside them. The stage is lost only when
  both are down.
- **Fury together.** The other one has a Fury gauge of their own, but never uses it alone. When both are full, the Fury
  button lets both loose at once, 20 % stronger, each of them where they stand. Side by side (within 12 m) they end it with one
  more blast that reaches 14 m; apart, each ends it with a blast of their own. As soon as both are full, the other one comes
  running to you by themselves. With only yours full, it is the Fury you know.
- **Experience goes to the one in your hands;** the other one gets a tenth of it. That holds for every KO and for the rank
  bonus at the end (whoever you are playing when the stage is won gets all of it). The bonus for a first clear is not lost
  on the one beside you: it waits until you win the stage with them in your hands.
- **Shared:** the bag of throwables, rations, banners, the reward for a liberated outpost and the rank of the stage.
- The strip under your health banner shows the other one: health, Fury and the button. On the map they are the small gold
  arrow, on the ground the gold ring (yours is red). In the training yard you can practise all of it (*Training Options*
  changes either of the two).

How it works: a fighter asks its `Hands` what to do (`scripts/units/hands.gd`): those are your buttons or, for the other
one, a head of their own that presses the same buttons (`partner_mind.gd`: `_ponder` weighs the errands, `TEMPER` holds the
tastes, a stage adds its own jobs with `errands()`). So both follow the very same rules, and all nine can
stand in either place. Soldiers around the second one are fully simulated too, wherever they are (`Crowd.PAL_RADII`). `duo.gd` holds the pair together. What the second one does on their own shakes no camera, stops no
time and is a little quieter (`Game.aside`).

### Fighter levels

Every fighter grows stronger from stage to stage. **Every KO gives experience** (1 for a soldier, 3 for
shield and riot troopers, flamers and snipers, 20 for officers and duelists, 150 for an armoured car and 400
for a boss; KOs by your rebels count too), and a cleared stage adds a **rank bonus** (S 2500, A 1800, B 1200,
C 700) plus 1000 the first time a fighter clears it. Experience from a lost or abandoned stage is kept. A stage
gives roughly 3,000 to 5,000 experience, so one run through the campaign takes a new fighter to about level 13;
the last moves come with replays. With two fighters in a battle, all this goes to the one you are playing at that moment;
the other one gets a tenth of it.

A level up happens on the spot, in the middle of the fight: a golden burst, a big "LEVEL UP" and a second wind
(the extra health plus 20 %). **Each level adds 3.5 % health and 3 % attack** (up to level 30, about double
health). Levels also **unlock moves**: every fighter starts with a shorter combo and three charge attacks, and
earns the rest on the way:

| Level | Mara | Tomas | Vesna | Ivo |
|---|---|---|---|---|
| 1 | 4-hit combo, C1 to C3 | 3-hit combo, C1 to C3 | 5-hit combo, C1 to C3 | 4-hit combo, C1 to C3 |
| 3 | C4 Red Whirlwind | C4 Iron Cyclone | C4 Ghost Dash | C4 Sabre Whirl |
| 5 | 5-hit combo | 4-hit combo | C5 Blade Spiral | 5-hit combo: **Point Blank** |
| 7 | C5 Crimson Crash+ | C5 Earthshaker | 6-hit combo, C6 Satchel Toss | C5 Lancer's Charge |
| 9 | 6-hit combo | 5-hit combo | 7-hit combo | 6-hit combo |
| 10 | first outfit | first outfit | first outfit | first outfit |
| 11 | C6 Red Whirlwind+ | | C7 Blade Spiral+ | C6 Execution |
| 14 | 7-hit combo: **Overhead Cleave** (new) | 6-hit combo: **Great Swing** (new) | 8-hit combo: **Cross Flurry** (new) | 7-hit combo: **Deserter's Verdict** |
| 20 | **Banner Storm** (new charge), second outfit | **Anvil Drop** (new charge), second outfit | **Blade Tornado** (new charge), second outfit | C7 **Iron Rain**, second outfit |
| 30 | third outfit | third outfit | third outfit | third outfit |

The five newcomers all follow the same plan:

| Level | August, Halina, No. 307, Radek, Runa |
|---|---|
| 1 | 4-hit combo, C1 to C3 |
| 3, 7, 11 | C4, C5, C6 |
| 5, 9 | 5-hit combo, 6-hit combo |
| 14 | 7-hit combo with a finishing blow of their own (*Through the Roof*, *Gate Breaker*, *Last Round*, *Come to Heel*, *Held Breath*) |
| 20 | C7: *Full Pressure*, *The Wall Falls*, *Bundle Charge*, *Full Length*, *Helmet to Helmet* |
| 10, 20, 30 | the three outfits |

The HUD shows the level next to the name and a thin gold experience line under the Fury fuse whenever
experience comes in, and a level-up unrolls a printed banner with the moves it unlocked; the results
screen lists the experience gained (KOs, rank, first clear), the levels reached, new moves and the next
unlock; the fighter select shows each fighter's level, and their move list what it gives them and how much
experience is missing for the next one. Levels are saved with the campaign progress. Saves from before levels
existed start with experience for every stage already cleared.

### Winning fighters over

Mara, Tomas, Vesna, Ivo and August are there from the start. The other four join once you have earned it:

| Fighter | What it takes |
|---|---|
| **Halina Mur, the Wall** | Stop 120 blows with Guard |
| **No. 307, the Nobody** | Knock out 1,500 soldiers yourself, all battles together (your comrades' KOs don't count) |
| **Radek Wolny, the Houndmaster** | Clear stage 2, Blackwater Prison, with rank **A** or better |
| **Runa Lind, the Owl** | Bring down 20 snipers yourself (with a blow or a shot, or by knocking their watchtower over) |

- It doesn't matter with whom you do it or how hard the difficulty is, and what you count up counts even if the battle is
  lost. The training yard doesn't count, and neither does what the second fighter does on their own.
- Whoever you have won over once stays with you, whatever these numbers become later.
- The fighter select shows them as dark figures behind a padlock, with what to do and how far you are. **You can already try
  them in the training yard**, straight from there.
- When it is done, a banner with their portrait drops into the battle, the results page reports it, and a gold **NEW** tag
  in the menus leads you to them.
- **Old saves count:** the KOs of your recorded battles and a prison you have already cleared are credited at once.
- The numbers are in one place, `LOCKS` in `scripts/data/fighters.gd`; whoever is not in that list can be played from the
  start.

### The five newcomers

Each of them has seven charge attacks, a Fury, two traits nobody else has, three outfits, a voice, radio lines on every stage
and ten finishers of their own.

- **August Brand, the Fire Chief.** Thirty years at the head of the fire brigade, until he was told to let the workers'
  quarter burn. His hose is real water: it strikes whoever it reaches, stops at walls, wets the street and puts out fires.
  **Soaked** soldiers cannot fire rifles, machine guns or flamethrowers for about ten seconds. *Water Cannon* sweeps the whole
  front, *Burst Main* breaks the pipe under the street, *Water Lift* carries him up over the crowd. His slow axe splits
  shields. Fury: **Hydrant!**
- **Halina Mur, the Wall.** A sergeant of the riot police who turned her shield around when she was told to clear the bread
  queue. **Perfect Block:** raise the guard within a quarter of a second before a blow lands, and it goes back to whoever sent
  it, even a red flash, even a bullet. **Cover:** rebels behind her raised shield are safe. *Battering Ram* carries up to 14
  soldiers along, *Shield Throw* cuts a lane out and back. Fury: **Shield Wall!**, six comrades with captured shields.
- **No. 307, the Nobody.** He was told to burn the letters of the dead, and read one. **One of Them:** stand still for a
  moment and the soldiers lose you among their own (dogs, officers close by and bosses don't); hold Guard to march through
  their ranks and past the searchlights, and the first blow from hiding does more than double the damage. Bayonet, *Five
  Rounds* through whole rows, grenades that spare his own side. Fury: **Mutiny!**, up to eight soldiers change sides. You learn
  his real name only when Kaldor is free.
- **Radek Wolny, the Houndmaster.** The kennel master who opened the kennels and the cells of Blackwater. His chain is
  simulated link by link and reaches five metres. **Nine** fights at his side and cannot be killed: *Nine, Hold!* pins the
  strongest enemy down, *Fetch* brings back what you need most, *Leash* drags somebody in. **They Know His Voice:** the
  regime's dogs never bite him, and those that come close change sides. Fury: **The Pack!**
- **Runa Lind, the Owl.** The regime's best tower sniper, until she was told to shoot the woman at the microphone. Her shots go
  through whole rows, but not through walls, and do a third more harm beyond 14 m and a quarter less up close. *Tripwire*,
  *Marked* (all comrades nearby go for one enemy), *Helmet to Helmet* (one bullet, up to 16 soldiers). **Forty-One Notches:**
  every officer she brings down makes her shots a little stronger, for good. Fury: **Forty-One!**, time nearly stands still and
  every press of Attack is a shot.

### Ivo Raszek, the Deserter

Ivo fights with a cavalry sabre in his right hand and an old service revolver in his left. His sabre combo is
quick and wide; from the 5-hit combo on, **revolver shots** are part of his strings. A shot picks the best
target in a cone in front of him (your lock-on target first), turns him towards it and hits at once if
nothing is in the way, so he can pick off a rifleman or a grenadier 15 to 18 m away; a tracer shows where
each shot went. His charges: **Rising Cut** (launcher), **Six Shooter** (six shots fanned over the crowd in
front, each at a different soldier), **Cavalry Sweep** (a wide launching cut), **Sabre Whirl** (a spinning
flurry and a blast), **Lancer's Charge** (a long dash and thrust through the crowd), **Execution** (a thrust,
then a shot point-blank that blows the soldier away) and **Iron Rain** (he leaps, fires six shots down into
the crowd all round and lands with a slash). His Fury, **Deserter's Fury**, mixes sabre waves with shots
all round. Health and attack sit between Mara and Tomas; his voice is a set of real recordings
(`male2_*`).

### Outfits

Every fighter has **three alternate outfits**, unlocked at **levels 10, 20 and 30** (the level-up banner and
the results screen announce them). Choose one in the fighter select on the **Outfit** line (left and right, or
a click); until the first one comes, the line says at which level. The outfits recolour the fighter's clothes
(coat, sleeves, trousers, scarf or armband); the weapons, faces and hair stay the same.

| Fighter | Default | Level 10 | Level 20 | Level 30 |
|---|---|---|---|---|
| Mara | Red Banner | Night Raid | Winter Partisan | Banner of Gold |
| Tomas | The Anvil | Foundry Ash | Rail Yard | Iron Anvil |
| Vesna | The Wildcat | Street Cat | Green Fields | Wildfire |
| Ivo | The Deserter | Night Patrol | Winter Coat | Hussar |
| August | Fire Chief | Harbour Brigade | Night Shift | Chief of the Free City |
| Halina | The Wall | Night Watch | Bread Queue | Shield of the People |
| No. 307 | The Nobody | Winter Front | Blackwater Guard | First of the Mutiny |
| Radek | The Houndmaster | Kennel Master | Deep Winter | The Huntsman |
| Runa | Tawny Owl | Snowy Owl | Barn Owl | Night of the Eagle Owl |

The recolour is done on the fly: each fighter's model has a small palette texture, and an outfit repaints
the cells of three clothing slots (main, second, accent) together with their lighter and darker shades.
The choice is saved per fighter in `user://settings.cfg`.

### Move list

**Move List** in the pause menu (and in the fighter select) begins with the fighter's story and what their level
gives them, then lists every move: the combo, each charge attack with its input (for example *Attack x4,
Charge*), its name, what it does and the level that unlocks it. Locked moves are greyed out with their level.
The inputs are shown for the device you are using and follow your remapped buttons.

### Training yard

**Training Yard** in the main menu leads through the fighter select (here everybody can be picked, even those who
have not joined yet) to a small walled drill yard behind the Iron Guard barracks: a row of straw dummies with a
tally board over each (hits, damage, best combo), a weapon rack and a sparring ring. Nothing is at stake: no
experience, no deaths, no timer, and the fighter's health refills. **Training Options** in the pause menu
calls up soldiers to spar with (any kind, one at a time or in squads, up to 16), a boss, mounted police or a
gunner on the yard's machine-gun nest; switches *fight back* on or off (with it off they stand and take the
blows), gives an endless Fury gauge, unlocks every move (level 30) to try the moves you haven't earned yet,
clears the yard, and changes either of the two fighters. The pause menu's Move List works here too.

### Sub-weapons

A pouch of four throwables, refilled by supply boxes (amber ring) that fallen soldiers sometimes drop:

- **Molotov** (3): a pool of fire that burns for several seconds.
- **Smoke** (2): a smoke screen; snipers, searchlights and the balloon cannot see you inside it, and soldiers in it fight blind.
- **Dynamite** (2): a short fuse, then a big blast that also brings down watchtowers.
- **Signal flare** (1): a red flare goes up and four comrades come running from the side streets.

### The Harbour (stage 4)

Noon, the day after the broadcast. The Grand Marshal's reserves come by sea: the cruiser *Obedience* lies in the roads
and puts marines ashore. The map is about 250 x 250 m: two streets of warehouses in the south, then the Long
Quay, and beyond it the shipyard, the Coal Pier and the Crane Quay, with three basins between them.

**Water is a weapon.** A soldier who is knocked over the edge of a quay or a bridge falls in with a splash and is gone
(thirty of them are a bonus goal). Your fighter never falls in, and neither do your comrades.

**The cruiser shells you.** Red rings show where the shells will come down; you hear them whistle before they strike.
They hurt soldiers just as much, so lure a squad into a ring and leave it. Landing barges come in at three berths,
with about a dozen marines each. Meet them at the edge of the quay.

**Every strongpoint you take hurts the fleet:**

| Strongpoint | What happens |
|---|---|
| Shipyard | The workers let the unfinished ship go down the slip: she blocks the west basin and rams a barge on the way |
| Crane Quay | The crane swings its load over the berth and drops it on a barge |
| Fish Market | The fishing boats put out and lie across the middle basin: no more landings at the Coal Pier |
| Customs House | The cruiser loses the men who gave it the ranges. It fires blind: less often, and the shells fall further off |
| Granary | Food for you and four more comrades |
| Coal Pier | Dynamite, a banner and four stokers for your side |

Once all six are free, the dockers let down **the drawbridge to Battery Point**. Take it, and the coastal gun is yours:

1. Stand on the ring behind the gun to **fire** it. The first shell is in the breech already.
2. The dockers need about 20 seconds to load the next one, and they only work while no soldier is near the gun. In that
   time everything the Directorate has left comes for you: barges on both sides of the island and columns over the bridge.
3. The first shell falls short, the second sets her on fire, **the third sinks her**.

**Commodore Jorund Skarn** then climbs over the edge of the island, dripping wet, with his ship's anchor on its chain:

- **At first** he sweeps with the anchor (often once more on the way back), smashes it into the stones, shoves
  whoever clings to him out to arm's length and casts it after them, ten metres far along a red lane.
- **From two thirds of his health** he calls up a **wave** that runs over the quay and takes everyone off their feet, his
  own men too. And when he has cast the anchor, he **hauls it back** through whoever stands in its way.
- **From one third** he whirls it round himself, three times and then into the ground. A red ring on the stones shows how
  far it reaches.

The anchor strikes where you see it (a cast one along its whole red lane), and nobody twice with the same blow. Every
heavy one leaves him open while he pulls it out of the stones. While the anchor is far from his hand nothing interrupts
him, but he feels it once he has it back.

Bram, the foreman of the dockers' union, is the voice on the radio in this stage, and every fighter has their own words
for the harbour.

### The Kessel Dam (stage 5)

The afternoon before the uprising, high in the mountains above the city. The Grand Marshal has signed his last order,
*Nightfall*: if Kaldor rises, the dam is to be blown up and the city drowned. The map is about 250 x 250 m: the village of
Kesselbach and its station in the south, a gorge 56 m deep in the middle, two banks, a steel arch bridge and an old stone
bridge between them, and in the north the crest of the dam with the frozen lake behind it. Mountains stand all round, and in
the south one looks down on the plain and the city.

**Everything has an edge.** Whoever is thrown off a bridge, a cliff or the dam falls for almost three seconds and is gone (forty
soldiers are a bonus goal). Your fighters and comrades never fall. Three more things on the map fight for whoever uses them:

- **Electric fences** round the switchyard and the labour camp: a soldier who is knocked against the wires gets the current.
  It costs you a little health too. They are dead once the switchyard is yours.
- **Stacks of logs** beside the roads: one good blow, and sixteen trunks roll away from you over everybody in their way,
  the ones by the gorge right over its edge.
- **The snow** keeps your footprints, lies on roofs, firs, helmets and shoulders, and falls: a few flakes on a clear day, a thick
  fall if the weather is set to rain.

**Every strongpoint sets something going.** Five of the six are enough:

| Strongpoint | What happens |
|---|---|
| Kesselbach Station | The stationmaster sets every signal to red: no more soldiers come by rail |
| Sawmill | Dynamite, a banner and four sawyers for your side |
| Cableway | The cabins run again, and bring three comrades up from the city every time one arrives |
| Gravel Works | The quarrymen's last charge sets off **an avalanche** that buries the pass road and everybody on it |
| Switchyard | The current is cut: fences, searchlights and loudspeakers are dead |
| Labour Camp | Nine freed prisoners join you |

Then the workers open the gates at both ends of the crest, and the engineers send **charges on electric trolleys** to the two shafts of
the dam: one, then two at once from both ends, then two faster ones. A trolley stops as soon as somebody stands beside it; after three
seconds its wires are cut. The second fighter takes the one you are not at, all by themselves. A trolley that reaches its shaft
blows up after 16 seconds. The dam can take one of these, not two.

**Chief Engineer Viktor Strahl** built the dam, and four hundred forced labourers died of it. He fights with a lineman's lance and
the current from two coils on his back:

- **At first** he sweeps with the lance (often there and back), smashes the fork into the ground, and stabs: after a red lane has
  shown where, an arc jumps nine metres on from the fork, through his own men too.
- **From two thirds of his health** he drives the lance into the dam, and **rings of current** run outwards from it. Roll through them.
- **From one third** he takes the whole current upon himself: **lightning** strikes at marked spots, eleven times. Then the condenser
  on his back bursts, he kneels for three seconds, and every blow counts half as much again.

When he falls, the turbines run down, and far below in the plain the lamps of the city go out, quarter by quarter. Enna, who ran the cableway until
they took it from her, is the voice on the radio in this stage.

### The Battle of Kaldor (stage 6)

The city is about 350 x 290 m. You start south of the river; three bridges are the only ways across (a
soldier knocked into the river doesn't come back). North of it lie the tenements with their narrow alleys,
the Old Market with its stalls as cover, the rail yard where an **armoured train** runs up and down its
track (anyone on the rails is flung aside; it stops for good once the Rail Depot falls), and the park with
the regime's reviewing stand and the parade ground.

1. **Liberate 7 of the 9 outposts**: Bridgehead, West Checkpoint, East Checkpoint, Tenement Yard, Old Market,
   Labor Camp 7, Iron Guard Barracks, Rail Depot and Parade Ground. Each outpost keeps sending soldiers while
   you are near. Once you have beaten enough of them, its
   commander appears. Defeat the commander to liberate the outpost: you are healed, gain Fury and new
   rebels join you. (Snipers on the towers and guards who were lured away do not count as its garrison, so it never
   stands empty with its commander still to come; and a commander stays near his flag. When an outpost falls, the rest of its
   soldiers go down one after the other, from the flag outwards.)
2. When seven have fallen, **the Ministry gate opens**, but the workers can only hold the gate machinery
   for 2:30. If you are not through in time, the gate closes and the workers need 40 seconds to force it open
   again.
3. **Defeat Grand Marshal Vorn** in front of the Ministry. He gets angrier at 66 % and 33 % health and calls
   in his Iron Guard.

You lose if your fighter falls. Explosive barrels are scattered around the city; hit one to blow up the
soldiers around it.

**Catching your breath:** after 7 seconds out of combat (no blow given or taken and no enemy soldier within
9 m) your fighter starts to heal, slowly at first and then 2 % of their health per second. The health bar
glows a lighter green with a "+" while this happens.

**Pickups:** fallen soldiers sometimes drop something. Each kind has its own model and colour, so you can
tell them apart from across a fight, day or night: a soft ring of light on the ground, a rim of light on the
item and a few motes rising from it. A dropped item pops out of the fallen soldier, then floats and turns;
it blinks in its last five seconds. Walk over it to take it: it flies into your fighter in a burst of its
colour.

- **Ration** (green): a canvas medic satchel with a green-cross patch, a rye loaf strapped on top, a rolled
  bandage and a canteen. Heals 30 % of your health.
- **Supplies** (amber): an open ammunition box on straw with Molotovs, a bundle of dynamite and a signal
  flare. Refills the sub-weapon pouch; it stays on the ground while the pouch is full.
- **Rebel banner** (red): a hand banner with the three arrows, gold fringe and a spear point. Fury +50.

**Healing shows:** a real heal (a ration, a liberated outpost, freed prisoners) sends green motes spiralling
up around your fighter with a ring of light at their feet, and the health banner fills up in a green glow
instead of jumping.

**Watchtowers can be brought down.** Hack at a tower's legs (or blow up a barrel next to it): it sways, leans
further with every blow, then creaks and topples like a felled tree. Whoever stands on the platform falls
with it and doesn't get up again, the rank-and-file soldiers where it lands are crushed (officers and bosses
take a heavy blow), and its roof breaks off and skids across the street. The way through is free afterwards,
and no sniper is posted there again. Every tower stands on open ground: no crate, coal heap, beam pile, bench,
market stall or explosive barrel within two metres of its legs, on any map, so you can always walk up to it
and swing. The level builder pushes such props aside (or leaves them out when there is no room nearby),
whichever order a stage sets them down in, and the city keeps its new buildings off that ground too.

### Mission events

- **Ilya Sorn in danger:** the uprising's organiser is ambushed on Market Street or Foundry Street. Clear
  the ambush and he fights at your side; if he dies, morale drops.
- **Prisoner convoy:** guards march prisoners from Labor Camp 7 to the Ministry's cells. Beat every guard
  before the column reaches the gate and the freed prisoners take up the guards' rifles.
- **Armored car "Iron Fist":** a mid-boss that rolls in after the second liberated outpost. It turns slowly,
  fires machine-gun bursts from its turret and rams anything in front of it. Get close and hit hard. Its eight
  wheels roll as it drives (the outer side of a turn faster than the inner one) and the two front axles
  steer into the turn.
- **Liberated outposts can be lost again** (in every stage with outposts). Whenever Directorate troops near
  a liberated outpost outnumber its defenders (an officer counts for three, the hero for four), the
  uprising's hold on it drains: slowly against a small edge, in about ten seconds against a big one. It
  recovers once they are driven off. At zero the regime's flag goes back up, the attackers become its
  garrison, and you have to liberate it again. A red toast with an arrow pointing the way says it is
  "UNDER ATTACK" (or "LOST"), the objective leaflet shows the hold in percent and the minimap blinks it.
- **Counterattacks:** from time to time an officer leads a squad from the nearest street entrance against
  a liberated outpost far from you. Kill the officer to repel it. Three comrades set off at once from the
  nearest other liberated outpost (or from the rebels' camp) to help hold it.
- **The district fights for its outpost.** While a liberated outpost is under attack, a volunteer comes
  running from the side away from the attackers about every 20 seconds. He takes over an empty sentry
  post, or else joins the ring round the flag (up to four extra). When three or more soldiers close in,
  up to five townspeople take up arms as **militia**: the nearest freed citizens drop what they were doing,
  and if too few are about, the rest come out of the houses. They fight with what came to hand (a pipe
  wrench, a furnace bar), have well under half a rebel's health, hit about half as hard and count only half
  when the hold is weighed. Twelve seconds after the last soldier has gone they put their tools down and are
  townspeople again. They are not counted among your comrades on the results page. Measured with you far
  away, three runs each at four outposts that often fell (the Old Market and the Iron Guard Barracks in
  Kaldor, the Casting Shop and the Rail Yard at the foundry): before, 5 of 12 counterattacks were thrown
  back, 5 took the outpost and 2 stalled; with the district's help, 10 were thrown back, 1 took it and 1
  stalled. Where the attackers' street entrance is right next to the flag and everybody is fully simulated
  (you nearby), the attack is still decided in under 20 seconds, before help arrives: that one needs you.
- **Outposts replace their fallen men** (in every stage with outposts). Once nobody has attacked an outpost
  for 10 seconds, whoever holds it fills the gaps: the Directorate sends out a soldier every 5 seconds until
  the outpost is back at full strength, and a volunteer takes over an empty rebel sentry post every 12
  seconds. The minimap shows a pulsing ring round a reinforcing outpost. An outpost you are fighting at (you within 55 m,
  or soldiers of the other side within 16 m) gets no one back, and neither does one whose commander has
  already come out. So if you leave an outpost half-beaten, it will be stronger when you return.

### A living city

- **Townsfolk:** people fill the streets of every stage. Under the regime they cower and run from the
  soldiers; once a district is free they wave at you, cheer, throw stones at the Directorate's soldiers, and
  the bravest pick up a weapon and join you. If the Directorate comes back for their outpost, they defend
  it as militia. Freed prisoners and workers pour out after you.
- **Propaganda you can smash:** loudspeakers and billboards can be knocked down; each one raises morale.
- **The night passes while you fight:** the battle starts at dusk, deep night falls while the outposts fall,
  the first light appears during the fight with Vorn and the sun rises over the free city.
- **Liberated districts change:** the windows light up, the regime's banners drop and red banners unroll,
  propaganda posters are torn down, the loudspeakers fall silent and rebels guard the sandbags. If the
  Directorate retakes an outpost, the lights go out again.
- **The city goes on past the edge:** beyond the playing area the streets, the railway and the river simply run
  on between real rows of houses, with a landmark closing the view at their end. Farther out stands a skyline of
  blocks, halls and chimneys, and each stage has its own landmarks: a cathedral, a town hall, a great dome and the
  harbour cranes in Kaldor; cooling towers, furnaces and a pit-head behind the Foundry; a castle on its hill and
  pine woods round the prison; the cathedral and the castle beyond Radio Kaldor; the open sea with ships at anchor at the
  Harbour. Hills and distant roofs close the horizon in the colours of the sky and the haze. At night some of the
  windows are lit.
- **Streets that are lived in:** avenues of trees, parked cars and lorries, handcarts, bicycles and bins, café
  tables, poster columns, scaffolding, telegraph poles and the tram's overhead wires. Washing hangs between the
  houses and moves in the wind. Pigeons walk about on the squares and take off in a flock when you run at them or
  something explodes, then settle again a while later.
- **Slogans on the walls:** the rebels' slogans ("VORN MUST FALL", "FREE ILYA", "WE ARE MANY") are painted across
  whole walls with a broad brush, with drips and dry strokes. The Directorate's posters hang wrinkled, washed out
  and torn at the corners, some with older ones showing through beneath.
- **Every stage has its own places:** coke ovens, an ore yard and a proper railway bed at the Foundry; a quarry
  with cliffs and pines behind Blackwater Prison; avenues and arcades at Radio Kaldor; a slipway, coal heaps, a drawbridge
  and a lighthouse at the Harbour; a leafy park, narrow alleys and the quay in Kaldor. The training yard is an old brickworks with a round kiln, stacks of bricks and a brick wall
  all round.
- **Fires spread:** burning buildings send up smoke columns you can see across the city, and every so often
  the fire jumps to a neighbouring building.
- **Rain (optional):** wet, shiny streets, lightning and thunder. On Medium and High quality the wet street
  mirrors the houses, the lit windows and the fighters, puddles lie in the same places every time, and every
  street lamp and fire draws a long, broken streak of light across the wet cobbles towards you, the way a
  real wet street at night does. The streets dry out as the rain eases at dawn.
- **Wanted posters:** the Directorate has pasted wanted posters of your fighter over the city, beside its
  propaganda: a halftone print of your face, your name, "DEAD OR ALIVE", an "ENEMY OF THE STATE" stamp and
  the reward. The reward climbs while you fight (5,000 crowns, 2,500 more for every stage you have reached
  and 25 for every soldier you knock out). When a district is freed its posters are torn down with the rest
  of the propaganda.
- **Sound:** the music shifts between a calm theme, combat music, boss music and a dawn theme for the
  ending. The loudspeakers blare propaganda until their district is free, the crowd's chants swell with
  morale, flamethrowers roar, the armored car's engine growls and sniper bullets crack past your head.
- **Sound design:** every weapon sounds like itself: the glaive's long whoosh and cut, the hammer's heavy
  swing and blunt crunch, the machetes' quick slashes, sabres, batons, rifle butts and dog bites. Plate
  armour rings, riot shields boom, parries clang, finishers land with a heavy thump and one blow felling a
  crowd adds tumbling bodies. Mara and Vesna have a woman's voice and Tomas a man's (efforts, hurt, battle
  cry and knockout), soldiers shout alerts and charges, and gunfire far away sounds far away. Footsteps follow the run cycle and the ground under
  foot (stone, dirt, metal, cinders, the plank decks of the harbour's bridges; in the rain they splash), armoured soldiers
  clank, and bodies hit the ground with rattling kit.
- **Everybody has a voice:** each of the six bosses has a performer of their own for the roar, the blows, the wounds and
  the last cry: Brask growls, Kreutz stays controlled, Skarn shouts like a sailor, Vorn has a war cry that carries across the
  parade ground, and Warden Marr rages and laughs out of her smoke. The rebels, men and women, shout as they strike, a whole
  group yells when they charge, answer a flare or take a strongpoint, the townspeople cry out when soldiers come too close
  and cheer once their street is free.
- **You hear what is coming:** the tramp of a marching column carries well before it reaches you, a crowd of running
  soldiers is a crowd (its boots grow louder with their number), the armoured train whistles, gathers way under steam and
  brakes, the armoured tram rings its bell. The ring round a duel stamps and beats its shields, murmurs, gasps when its
  champion is hit hard and cheers when you are. Banners drop, posters rip, the Ministry gate groans open and slams, and the
  last ten seconds of a countdown tick. In the main menu the campfire crackles and whoever you choose salutes with their weapon.
- **Acoustics and mix:** every stage has its own acoustics (the slap of Kaldor's facades, the prison's
  stone walls, the foundry's ringing yards, the radio station's arcades) and ambience layers that follow
  you from zone to zone. Fury, boss entrances, radio lines and big explosions duck the music, slow motion
  muffles the world, and a heartbeat sets in at low health. The nearest and loudest sounds win when a
  fight gets busy (your own always do), and a limiter keeps the mix from clipping.
- **Moments of silence:** when a district falls, a duel is won or the armored car burns out, the music drops
  away for a few seconds: only the wind, a church bell far off and distant cheering, then the music comes
  back. When a boss falls, the bell tolls before the victory fanfare. The contrast makes the next fight hit
  harder (at most one silence every 40 seconds, never during a cut-scene).

### Effects

- **Hits:** a white-hot flash with sparks that fly off along the blow; heavy hits add glowing embers and a
  quick ring, blocked hits throw cold blue-white sparks. Critical hits burst into a star with a ring of light,
  and Fury sends a red wave across the ground.
- **Guns:** muzzle flashes with a flame tongue, a puff of smoke and sparks; bullets leave glowing tracers
  and strike sparks off walls.
- **Explosions:** a flash and fireball, then a dark smoke column, flying debris, a shock ring and a scorch
  mark that stays on the ground for a while.
- **Fire and smoke:** flames are drawn from flame tongues that bend and tear at the top as heat rises through
  them, coloured by heat: a pale yellow core, orange, and deep red at the cooling edges. Smoke is lit by the
  scene like a soft, rounded volume: the sun, fires and lamps light one side, light from behind shines
  through its thin edges, and each puff swirls and slowly breaks up into wisps as it rises, instead of
  fading out as a grey ball. It fades softly where it meets walls and the ground.
- **Sub-weapons:** a burning Molotov arc, a fizzing dynamite fuse, a sputtering red flare you can spot from
  far away, and smoke and tear-gas clouds that swell and drift.
- **World:** weapon trails curve smoothly behind the blade, rain makes ripples on the ground and planted
  charges pulse with a glowing ring.
- **Searchlights:** a real light throws a hot-centred pool with a soft rim (the area where you are spotted),
  and figures caught in it cast long shadows (High quality). The beam is a shaft of lit air, thin at the
  lens and widening to the pool, with dust drifting through it; it is brightest near the lamp, glows when
  it points your way and fades softly into the ground. At High quality the lamp also lights the fog itself, so
  the beam is a real shaft of light through the mist and the gun smoke. The lamp only blinds you when it looks straight at
  you. The pool warms as it settles on you and turns red when the alarm goes up, and the operators ease
  the heavy lamps into each turn of their sweep.
- **Performance:** burst effects are reused from a pool instead of being created on every hit, particle
  counts follow the graphics quality setting, and small effects far from the camera are skipped.

### Atmosphere

- **Real volumetric fog (High quality):** the air itself is lit. Searchlights cut solid beams through the
  night, street lamps glow in a halo of mist and fires light the smoke around them. A thin ground mist lies
  in the distance at night (a little thicker in the rain) and thins out towards dawn.
- **Gun smoke:** rifle shots, explosions and knockouts leave a little smoke in the air where they happened.
- **Fog and smoke setting (Off / Light / Full):** on *Light*, the default, the air for about 20 m around you stays
  clear, so nothing hides the fight, and gun smoke is thin and gone after a few seconds. *Full* fills the
  streets with ground mist and lets a grey veil hang over a battlefield for about a minute. *Off* switches the
  volumetric fog off, which also saves graphics power. The setting also decides how thick the smoke of fires and
  explosions is.
- **Smoke never hides your fighter:** whatever drifts between the camera and your fighter (smoke grenades, tear gas,
  the smoke of a blast) turns nearly see-through. Only a low layer on the ground stays, so you still see how far a cloud
  reaches. Behind your fighter the smoke is as thick as ever, and a smoke grenade blinds the enemy exactly as before.
- **Cost:** volumetric fog is the most expensive effect in the game, so it is on only at High quality. On
  Medium the game keeps the wet-street reflections and the painted light beams; on Low both are off.

### Look of the world

- **Camera:** the follow camera sits a little lower and has a narrower view, so the buildings, the skyline
  and the sky fill more of the screen. Anything between the camera and your fighter (a lamp post, a pole, a
  wall corner) dissolves into a fine dither as it comes close to the lens, and where a wall or a crowd hides
  your fighter, an orange outline shows where you are.
- **Real surfaces:** ground, walls, roofs, wood and metal use photo-scanned materials: granite setts laid in rows
  or arcs, old flagstones, worn asphalt, gravel, mud and rubble; brick, plaster, concrete, stone, roof tiles, planks
  and rusty iron. The setts have real depth (parallax, deeper on High), and in the rain the water collects in the
  joints. Bricks, tiles and stones have their real size.
- **Wear in the right places:** bare bricks show where the plaster has come off, rust where the paint has
  flaked, moss and damp at the foot of the walls and streaks where the rain runs down. Large patches of wear and
  dirt break up the repeat, so no two houses look the same.
- **Windows with rooms behind them:** the glass mirrors the sky, and behind it lies a room with walls, a floor
  and a lamp: dark by day, warm where somebody is at home.
- **Kerbs, gutters and rubble:** streets have kerbs, gutters with drain grates, manhole covers and tram rails;
  rubble and broken bricks lie along the walls, and leaves, leaflets, newspaper and oil stains are scattered about.
- **Trees and plants:** oaks, poplars, firs, bushes and hedges have grown branches and real leaves that move in
  the wind and let the sun shine through. Grass grows on the lawns, weeds along the walls and rails, and ivy
  climbs bare facades. Low quality leaves out the grass and the wind.
- **Skies:** every stage has photographed skies with real clouds, from the burning evening over Kaldor to the
  moonlit night at the prison. They fade into each other as the hours pass, with the game's own sun, moon and
  stars.
- **Light and colour:** a filmic colour process (AgX) holds bright fires and skies without burning them out.
  Sunlight is warm and shadows are cool but never black, because the open sky lights them. Every stage has its own
  mood on top of the time of day: a warm sunrise at the Foundry, a cold blue moonlit night at the Prison, a golden
  evening at Radio Kaldor, a bright noon by the sea at the Harbour, and dusk turning to dawn over Kaldor.
- **Smooth edges:** Medium and High use SMAA plus temporal anti-aliasing (TAA), so thin things like spears,
  lamp posts, wires and rain stop flickering and looking jagged. Low keeps the cheap FXAA. The *Smooth
  edges* setting can override this.
- **Light bouncing (High quality):** fires, lamps, muzzle flashes and explosions softly light the walls and
  the ground near them (screen-space indirect light, SSIL). It costs graphics card power, so it is on only
  at High.

- **Light on people:** everyone carries a soft light of their own that follows the time of day, so nobody turns
  into a black shape against the Foundry's fires or in Radio Kaldor's evening.

### People and animals

- **Faces that live:** everybody without a mask blinks, looks tense in a fight, shouts when they strike or
  raise the alarm, winces when they are hit, smiles when they cheer and closes their eyes when they die. When a
  line of theirs is on the screen, their lips move. (The 24 nearest faces are animated, 8 on Low quality.)
- **Real hands and bodies:** hands have five jointed fingers that close round each weapon's grip or hang open.
  Figures have an adult's proportions: longer legs, narrower shoulders, slim arms with smooth
  shoulders.
- **Clothes:** jackets and trousers carry folds from a cloth simulation, seams, pockets, wear at the elbows and
  knees, mud and soot. Long coats, capes and aprons are cut in one piece and swing with every step.
- **Four kinds of line soldier:** the rifleman with his field pack, a heavy man in a greatcoat with a blanket
  roll, a slight one in a side cap with a wireless set on his back, and a storm trooper with a breastplate,
  grenade bags and knee guards.
- **Weapons stay outside the body:** every animation is checked against the figure, and shafts, blades, hands
  and elbows that would cut through a chest or a coat are moved aside.
- **Animals:** the guard dogs are shepherds with a real coat, round eyes and a harness; the police horses are
  sculpted down to the muscles, with reins, saddle and a face plate, under riders in full riot gear.

### How they move

- **Feet that stand:** whoever swings a hammer stands on the ground while doing it. A foot stays where it was put
  down; when the body goes too far, the other one takes a real step. Lunges, leaps and spins are stepped, too.
- **Blows with the whole body:** hips and shoulders turn first, then come the hands and the blade. Tomas hangs back
  against his hammer, Vesna strikes from a crouch, Ivo lunges like a fencer, Halina is always behind her shield, the
  Nobody moves by the drill book, Radek follows the pull of his chain. Each blow of a combo begins where the last one
  ended, and a blow that is not followed by another swings out (you can already act again by then).
- **Falls from physics:** fifteen falls were worked out with a simulated body: struck down forwards, backwards and to
  either side, spun round, knees giving way, thrown off the feet, tumbling through the air, landing on the back or on
  the face. Which one it is depends on where the blow came from and how hard it was. Dropped weapons fall by
  themselves, and whoever lies on their face gets up from their face. A body struck on the ground flies up as it lay.
- **Walking, running, stopping:** push the stick a little and your fighter walks, a little more and they jog, all the
  way and they run; out of a run they brake with a foot dug in. Behind the guard they step in all four directions.
  Soldiers sidestep and back off with their eyes on you, bosses stride towards you between their blows.
- **Nobody stands like a statue:** everybody breathes, shifts their weight and looks about, and heads follow whoever they
  are fighting. Stand still for a while, and your fighter does something of their own: Mara lays the glaive over her
  shoulder and straightens her scarf. Badly hurt, they stand bent and out of breath.
- **Hits have a direction:** a blow from the left throws the upper body to the right; those in armour do not stagger, but
  you see it land.
- **Townsfolk, dogs, horses:** people throw stones with their whole body, cheer in three ways and look up from their
  hiding place now and then; dogs sniff the ground, shake themselves and roll over when they are struck; horses toss
  their heads and swat at flies.

### Blood and gore

The **Blood and gore** setting (Off / Blood / Full, default Full) controls all of this. Off looks and sounds
like a bloodless game. Only soldiers, officers, bosses, rebels and the fighters bleed; dogs, civilians and
prisoners never do.

- **Hits:** the blood matches the weapon. Blades spray along the cut, the hammer gives a burst and a fine
  mist, bullets give a puff and an exit spray, and finishers and Fury throw a heavy burst. Drops fall and
  leave a splatter where they land. Wet hit sounds (real recordings) play under the weapon sounds.
- **The ground:** splatters stay on the cobbles, dirt and steps, and a pool spreads slowly under every body
  and stays after the body is gone. Blood darkens as it dries, fades after a few minutes and washes away
  faster in rain.
- **The fighters:** the hero's clothes and weapon get bloodier with every kill and rain washes them clean;
  enemies show wounds where they were hit. After kills the weapon trail turns dark red for a moment.
- **The camera:** a heavy kill right in front of the camera leaves drops of blood on the lens, and low health
  turns the screen edge a ragged blood red.
- **Full only, dismemberment:** heavy blade blows and finishers can cut off a regime soldier's head, an arm
  or a leg (the hammer only knocks off heads), and explosions close by tear soldiers apart. Each cut shows a
  wound with bone, the stump spurts, and the parts fly, bounce, roll and come to rest with a splatter. This
  applies to ordinary regime troops (not dogs) near the camera; caps on how many cuts
  happen at once and how many parts lie around keep it fast. Officers, duelists and bosses lose parts, too, but only
  to a finisher's last blow.

### Finishers

A boss or mini boss does not simply drop when their health runs out. They **break**: down on one knee, out of
breath, nothing hurts them any more, and the soldiers around them step back and stare. A red **FINISH** sign with
your attack key hangs over them. Walk up and press **Attack** (Charge and Fury work too), and your fighter gives
them the last blow in a short film with its own cameras, slow motion, faces and sounds.

- **Ninety-nine films, eleven for each fighter.** Every pair moves together: the blade arrives where the shoulder is,
  the hand closes round the wrist, and every boss has their own version, because a tall Vorn falls differently from a
  slight Marr, and Skarn's anchor stays on its chain wherever it flies.

  | Fighter | Against a boss (about 7 seconds) |
  |---|---|
  | **Mara** | Leads the weapon aside, sweeps the legs with the shaft, vaults over the boss on her glaive and ends it with one thrust |
  | **Tomas** | Catches the arm in mid-swing, headbutts, sends the boss flying with an uppercut of the hammer and leaps after them |
  | **Vesna** | Slides under the blow, cuts the legs in passing, runs up the boss's back and somersaults over their head |
  | **Ivo** | Turns the weapon out of the boss's hand, shoots from the hip, runs them through and fires the last shot over his shoulder without looking |
  | **August** | Holds the blow on the haft, shoves the boss off like a jammed door, blinds them with the hose, rams the iron cap into their belly and fells them with one chop |
  | **Halina** | Lets the blow break on her shield, puts the baton into their ribs and the shield's rim under their chin, then rams them off their feet and brings the rim down |
  | **No. 307** | Rifle drill by numbers: parry, butt under the chin, bayonet, and a shot that takes them off it |
  | **Radek** | Catches the weapon with the chain and tears it out of their hands; Nine holds the arm while the whole chain comes down |
  | **Runa** | Is not where the blow lands: a shot into the knee, a blow with the butt, and the last bullet from close by |

- **Mini bosses (3 to 7 seconds):** officers and duelists have two different films per fighter. A mounted
  policeman is pulled from the saddle while the horse bolts. On the armoured car your fighter climbs the roof,
  breaks the hatch open, throws in dynamite and jumps clear.
- **Never in the way of the fight:** the officers of the story, duelists, the armoured car and bosses always
  get their film; ordinary officers and riders only when you strike the blow yourself, and at most once a minute.
  Nothing can hurt you during a film. If you do nothing, the last blow comes by itself after 2.5 seconds beside
  them; if you stay away, they collapse on their own.
- **What it costs them** (*Blood and gore* on *Full*): every last blow takes something off. Blades and the shield's rim take
  heads and arms, the hammer and the big rifles burst a head into pieces of skull with what was in it, a thrust opens the
  throat, Nine keeps hold of the arm, and the armoured car's crew comes out of the hatch in parts. The stump pumps, the parts
  bounce and roll, whoever stands close gets splashed. On *Blood* they only bleed, on *Off* not even that.
- **Room to move:** the film looks for clear, level ground nearby, and a camera whose view is blocked by a wall
  picks another angle. After the armoured car's film your own camera comes back on the side away from the burning wreck.
- **Skip** it like any cut-scene. A key that also strikes (such as the left mouse button) asks for a second press,
  so the click that won the fight does not skip the film.
- **Boss finishers** in the settings: *All*, *Bosses only* or *Off*. The films respect the *Blood and gore* setting.

### Cut-scenes and dialogue

- **Into a stage:** when you pick your fighter, the menu slides away, the light on the fighter flares and
  the camera pushes in on their face while the music fades. A loading card follows, printed like a poster:
  the stage's chapter, title, place, briefing and boss, the fighter's portrait, level and best result
  there, and a tip. A burning fuse shows how far the stage is, and the distant fighting in the city
  plays underneath. The fuse keeps burning while the stage is being built. When the stage is ready, the
  card holds for a moment (so the first, slow frames stay hidden) and then dissolves straight into the
  intro flight. Restarting a stage and going on to the next one use the same card.
- **Intro:** the camera flies over Kaldor while Vorn's propaganda broadcast plays. The flight has no cut at its end: it slows
  down, sweeps round behind your fighter, who straightens up and takes a grip on the weapon, and turns into the game's own
  camera while the display fades in and the black bars slide away. Skipping it glides over in the same way, only faster.
- **Entrances:** the armored car and Vorn each get a short camera shot with black bars and a title card.
- **Ending:** at sunrise the crowd pulls down Vorn's statue with ropes.
- **Dialogue** as subtitles at the bottom of the screen, with a portrait that blinks and moves its lips while the
  line is spoken. Ilya speaks to you over the radio (a crackling, scan-lined portrait and a RADIO tag); if he falls, Dana takes over. The Ministry's
  broadcasts come with a red MINISTRY BROADCAST tag.

Cut-scenes can be skipped with Enter, Space, Esc, a mouse click, or A / Start on a gamepad.

### Morale

A tug-of-war bar under the objective shows who is winning whenever morale moves: red is the uprising, black
is the Directorate. Liberated
outposts, defeated officers, rescues and the armored car push it towards the rebels (they hit up to 35 %
harder). Lost outposts, a closed gate, fallen comrades and reinforcements push it towards the regime (its
soldiers hit up to 25 % harder).

### Enemies

**Attack dogs** (fast, they lunge and pull you down; Marr whistles for them), **riot police** (shields
and tear gas, which hurts and slows you), **duelists** (tough sabre officers who guard against your blows and
challenge you to a duel), the **spotter balloon** (its searchlight calls in mortar barrages; break its winch to set it adrift),
**searchlight towers**, riflemen, riot-shield troopers (block frontal blows; every blocked blow wears their guard down until the
shield is knocked aside, and charge attacks break through at once), officers (block and combo),
**flamethrower troopers** (burning cone; their fuel tanks explode when they fall, hurting their comrades),
**snipers on the watchtowers** (a red laser tracks you, dodge when it starts to blink; strike the tower
to knock them down, or bring the whole tower down), the armored car and Grand Marshal Vorn.
Snipers only shoot what they can see: they need a clear line to you to start aiming, and keep checking it while
they aim. A wall, a building, a billboard or a coal heap in between stops the laser on it (and the scope stops
glinting); step out of sight for a third of a second and the sniper lowers the rifle without firing, then
waits for you to show yourself again.

**Every map has a troop of its own.** The kinds of enemies are the same everywhere and are told apart by the same things (shields,
masks, helmets, the officers' sashes), but the uniforms, the vehicles and the most common soldier change from map to map:

| Map | Troop | Colours | Their own soldier (about four in ten) |
|---|---|---|---|
| The Foundry | Works Guard | drab brown, rusty shields | leather apron and gauntlets, welding goggles, a scarf over the mouth, a lantern at the belt |
| Blackwater Prison | Warders | slate blue with silver | peaked cap, shoulder cape, dark glasses over a steel half mask, a ring of keys |
| Radio Kaldor | Propaganda Company | light grey, white leather | white helmet and a smooth white mask, a loudspeaker horn on the back, a quiver of posters |
| The Harbour | Marines | navy blue and white, gold for the officers | sailor's cap, breathing mask, cork life vest, white gaiters |
| The Kessel Dam | Mountain Guard | pale grey, whitewashed vehicles | white hooded smock with a fur edge, snow goggles, a coil of rope |
| Kaldor | Iron Guard | black, with dark red trousers | long coat with red lapels, steel shoulder plates, a closed visor with one glowing slit |

New in the latest round:

- **Grenadiers** stay back behind the line and lob a grenade at you. It bounces, its fuse sputters and a
  ring on the ground shows where it will burst (about 1.5 seconds): get out of the ring, or knock the
  grenadier down first. Soldiers caught in the ring are hurt too.
- **Machine-gun nests** (one on each stage): a gunner behind a sandbag horseshoe sweeps the street in front
  with long bursts and tracers that cut you down fast and knock you over. Don't walk into the fire: **flank
  it**. The sandbags cover the front only; the gunner is open from the sides and the back, and the gun can't
  turn fast enough to follow you round. Kill the gunner and the nest is silent until another soldier runs
  to the gun.
- **Mounted police** ride in pairs and threes on the open squares and boulevards. They wheel round at a
  gallop and cut at you in passing; when they have a clear run they **rear up** (red flash) and charge in a
  straight line, trampling everyone in the way. Dodge sideways. Stand right in front of a horse and it rears
  and **stamps** down on you (another red flash). A horse can't be staggered by ordinary blows, but a
  launcher, a blast, a knockdown or enough damage **unhorses** the rider: he is thrown from the saddle, lands
  on his back and fights on foot as a riot policeman, while the horse bolts.

**Officers keep up with you.** The commanders of the camps, the leaders of counterattacks and roadblocks, the officers of the
story and the duelists used to be the same from the first stage to the last, and a strong fighter ran them over. Now the regime
sends better men the farther you get. Up to level 3 nothing changes; from then on they gain

- **health:** three quarters of what your attack has gained since then,
- **harder blows:** half of what your health has gained,
- **skill:** they parry more, pause less, sometimes strike twice in a row, and don't let themselves be knocked about for
  ever: after 2 to 5 seconds of a beating one plants his feet (a red ring on the ground, "Enough!") and for a moment no blow
  staggers him. That still hurts him, but now it is time to dodge or guard.

What you have *learned* (longer combos, more charges) stays your own advantage, so they get easier, only not trivial.
With two fighters they go mostly by the stronger one (three quarters), and stand up to a little more. Easy takes half of
all this, Hard a little more. Gold **service stripes** behind the name (one to three) show how good he is. Soldiers and
bosses don't change with your level. The numbers are just above `Progression.officer`. Measured with a computer-played Mara
against a commander and his three shield troopers (the middle of 42 fights each, before everything got a tenth stronger):

| Mara's level | 1 | 6 | 13 | 30 |
|---|---|---|---|---|
| He used to last | 22 s | 16 s | 15 s | 9 s |
| ... and strike | 9 times | 7 times | 6 times | 4 times |
| Now he lasts | 22 s | 19 s | 16 s | 13 s |
| ... and strikes | 9 times | 7 times | 7 times | 6 times |

Against two of you, the other one far behind in experience, he lasts 15 s at levels 14 and 4, and 12 s at levels 30 and 8.

**Your rebels fight smart against shields:** they go for unshielded soldiers first, work their way round to a
shield trooper's open side, and shoulder-charge through a raised shield when they get stuck in front of it.

### How the soldiers think

- **Fear.** Soldiers who see comrades nearby sent flying or cut down get scared. A little fear makes them
  hesitate: they drop back into the ring and wait instead of attacking. More fear makes them back away, eyes
  on you. Too much, and they cower with their arms over their heads. Every soldier who cowers nudges the
  morale bar towards the uprising. Fear grows faster when the uprising is winning and during your Fury, and
  slower on harder difficulties. Shield troopers and riot police are steadier; officers, duelists, named foes,
  dogs and bosses are never afraid. Hitting a scared soldier snaps them out of it.
- **Officers.** An officer who spots you blows a whistle and calls every soldier within about 28 m. Soldiers
  near an officer get scared only half as fast and calm down twice as fast. When three or more soldiers around
  an officer are shaken, the officer shouts them back into line ("Hold the line!") and their fear drops. Kill
  the officer first and the squad breaks much sooner.
- **Spin attacks.** When you start a spinning charge attack (or your Fury), soldiers close by back off to the
  edge of your blades and wait with their guard up. The moment the spin ends, they rush in, and more of them
  attack at once than usual. Finish a spin with your back covered.
- **Taking turns.** Only a few soldiers swing at you at the same time: 2 on Easy, 3 on Normal, 4 on Hard, and one more
  (but never more than 4) as long as two of you are on your feet
  (the rest close the ring and wait for their turn).
- **Riflemen** keep at least 9 m away, backing off with the rifle raised if you close in. Whoever gets behind a
  corner that way catches his breath there for a moment before he comes out again. They only shoot
  when no comrade is standing in the line of fire. If one is in the way, they sidestep until the line is clear.
- **Walls and corners.** Everyone on the field, on foot or on horseback, finds a way round whatever stands between
  him and where he wants to go. Whoever still runs into a corner, a crate or a fence walks along it until he is
  past it, instead of running on the spot. Your comrades close up around you beside a wall or at the water's edge.
- **Your rebels** attack the soldier you have locked on to (Tab / F / LB), as long as you are close and no
  more than three rebels are on that soldier already. They protect Ilya and Dana first: a soldier going for one of them
  is cut down before anyone else.
- **Rebels holding a liberated outpost** are six: two riflemen behind the sandbags facing the street, who
  stay there and shoot (with the bayonet if a soldier gets close), and four more on every side. Once
  Directorate soldiers come within about 24 m, the four fall back and form a ring round the flag, facing
  out. They fight the soldiers who push in to within 10 m of the flag (the riflemen cover the rest of the
  13 m circle that decides who holds it) and don't chase anyone into the streets. Up to three of them go
  for the officer leading the attack, since he counts triple and his death ends it: while he fights one of
  them, the others come round to his back and sides, out of the sweep of his sabre. Inside the circle they
  take a quarter less damage, because they hold good ground. Measured with you far away and nobody helping:
  an outpost that used to fall 14 to 25 seconds into a counterattack (its officer barely scratched) now
  usually throws it back, and when it doesn't it holds for about half a minute with the officer badly hurt.

### Controls

| Action | Keyboard / Mouse | Gamepad |
|---|---|---|
| Move | WASD / arrow keys | Left stick |
| Camera | Mouse | Right stick |
| Attack (combo of 3 to 8 hits, longer with levels) | Left mouse / J | X |
| Charge attack | Right mouse / K | Y |
| Fury attack (Musou), when the fuse has burnt down to the dynamite | Q / middle mouse / L | B |
| Dodge | Space / Shift | A / RT |
| Guard (hold) | Ctrl / U / mouse side button | LT |
| Swap the two fighters | T / G / second mouse side button | D-pad down |
| Lock-on (officers first; press again to release) | Tab / F | LB |
| Throw the sub-weapon | E | RB |
| Choose the sub-weapon | 1-4, mouse wheel, C / X | D-pad left / right |
| Re-center camera | R | R3 |
| Pause | Esc / P | Start |
| Full map (the battle goes on) | M | D-pad up |
| Hide / show the HUD (Full, Minimal, Hidden) | H | Back |
| Photo mode (also in the pause menu) | V | Pause menu |
| Skip a cut-scene or a finisher | Enter / Space / Esc / click | A / Start |
| Menus: choose / back | Enter or a click / Esc | A / B |

**Remapping:** Settings > **Controls** lists every action with a keyboard / mouse slot and a gamepad slot.
Pick a slot and press the new key, mouse button, gamepad button or trigger (Esc cancels). If another action
already had that button, the two swap, so no action is left without one. A star marks changed slots, and
**Reset all** brings back the defaults. Movement on the gamepad stays on the left stick. The prompts, the
move list and the hints show your own buttons. Saved in `user://settings.cfg` (section `[bindings]`).

**Touch controls (phones and tablets):** they appear automatically on a touchscreen; you can also turn them
on or off in the settings. There the game begins with *Low* graphics and a smaller crowd, tries out whether *Medium* runs
smoothly too (see *Settings*), and both can be raised in the settings.

| Action | Touch |
|---|---|
| Move | Put a finger down anywhere on the left side and drag (a floating stick) |
| Camera | Drag anywhere on the right side |
| Attack, Charge, Dodge, Guard, Fury, Lock-on | Buttons on the right (hold GUARD); the Fury button fills up with the gauge and glows when it is ready |
| Swap the two fighters | The other one's face (the ring round it is their health) |
| Sub-weapon | The ITEM button throws it (it shows the chosen item and how many are left); ">" picks the next |
| Pause, map | The "II" and "MAP" buttons at the top |
| Skip a cut-scene | Tap the screen |

The phone's back button (or the swipe in from the edge) goes one page back in the menus and opens or closes the pause menu in
a battle; only on the front page of the main menu it ends the game.

**Exporting from the Godot editor:** open *Project > Export*. Four presets are ready, and they all write into the `build`
folder: *Windows* and *Linux* (one file each), *macOS* (a zip with the app) and *Android* (an APK). Pick one and press *Export
Project*. The export templates have to be there once (*Editor > Manage Export Templates > Download and Install*). For Android,
Godot also needs a JDK 17 and the Android SDK (*Editor > Editor Settings > Export > Android*) and, for an APK that is not only for
testing, a signing key (preset *Android*, section *Keystore*). Godot keeps the key's password on your computer
(`.godot/export_credentials.cfg`), not in the presets; keys are on the ignore list and must never go into the repository. The version
number is in *Project Settings > Application > Config*; for an update on Android, *Version > Code* in the preset has to go up as well.
Phones and Macs have texture formats of their own (ETC2 / ASTC), so Godot converts every texture twice when it opens the project
for the first time, which takes some minutes.

**Shaders are translated during the export** (Godot's *Shader Baker*, switched on in every preset), so that the first start on a new
device doesn't have to. Two things make it work. The game writes most of its shaders in code, where the baker can't see them;
`assets/shaders/list.tscn` lists them all for it (after changing a shader, run `tools/shader_list.sh`: it plays every stage without
pictures and writes the list anew. A shader that is missing there is translated at the first start, as before). And the editor has to run with
the renderer of the target: *Forward+* for Windows, Linux and macOS, but **for Android switch to *Mobile* first** (the menu in the
editor's upper right corner), and back afterwards. Godot reminds you of it in the export window. For *macOS* the baker only
works on a Mac; elsewhere Godot leaves that step out and the export is fine all the same. How much it saves: measured on a server
that calculates its graphics in software, the first start on a PC went from 97 to 92 seconds, the phone version's from 71 to 68; the
rest is the graphics driver's own work, which nobody can do ahead.

**Building an APK for Android with a script:** `tools/apk.sh out.apk` (Linux) uses the same preset, but works in a copy of the
project and then packs the models and textures more tightly (`tools/android/tighter.py`) without changing a byte of what the game
reads: 413 MB instead of about 520 from the editor. It also takes care of the phone's renderer for the Shader Baker. What it needs is listed at the top of the script. The APK is for 64-bit
phones and tablets with Android 7 or newer, asks for no permissions and runs in landscape. There the game uses Godot's *Mobile*
renderer (Vulkan; OpenGL where a phone has none). Keep the signing key the script makes: a phone takes an update only if it is
signed with the same one. For iOS, add a preset in *Project > Export*; it needs a Mac with Xcode and an Apple developer account.

**Combo system:** the charge attack changes depending on how many normal attacks came before it.
Attack, Attack, Charge is a launcher (it strikes all round you, but only the soldiers in front of you go
flying; those behind are just staggered, so turn to face the crowd); four attacks then Charge is a spinning
whirlwind; and so on (at full
strength Tomas has C1 to C6, Vesna C1 to C8 and everybody else C1 to C7; see *Fighter levels*). You burn down the Fury fuse by landing hits and taking damage. The Fury attack makes you
invulnerable and ends in a huge explosion. Some blows are **critical hits** (gold number, flash and a short
slow-motion); damage numbers can be turned off in the settings.

**Fight feel:** defeating an officer triggers a short slow-motion zoom or a whole *finisher*, the camera pulls back during the
Fury attack, and a gamepad vibrates on hits, explosions and big moments.

**Guard and counter:** hold Guard to block blows from the front: normal blows do nothing, heavy ones and a
boss's blows still cost a little health and push you back. The hero can shuffle slowly while guarding. Press
Attack right after a block for a **counter**: the fighter's first charge attack, faster and harder.

**Red flash = dodge!** Some blows can't be guarded and break through the armour of your charge attacks. A
**red star flares** at the attacker's head about half a second before the blow, the attacker glows red and a
blade rings out; wide slams also draw their reach on the ground as a red ring that fills up until the blow
lands. Officers sometimes put everything into a heavy swing, duelists into their thrust, and the bosses
into their signature attacks (Brask's bull rush and launching slam, Marr's ambush from the smoke, Kreutz's
lightning lunges, Skarn's anchor on its chain, Vorn's leaping slam); armoured cars flash before they ram and mounted
police before they charge. What comes along a line, such as Skarn's anchor or the wave he calls up, draws a red lane on
the ground: step out of it sideways. Dodge it: **a dodge through the blow at the last moment slows time** ("Evaded!", some Fury) and the
next Attack is a counter.

**Colour-blind mode** (Settings): red is hard to tell apart for many players, so the warning can use another
colour and gains a shape. *Red-green* turns it amber, *Blue-yellow* turns it a pinkish red, and in both a
black **"!" warning sign** appears over the attacker's head with the star, so the warning reads by shape as
well as by colour. The ground rings, the danger arrows on the edge of the screen and the glow on the
attacker change colour with it.

**Getting knocked about:** a crowd can't keep you stunned for long.
- **Break free:** every moment you spend staggered or on the ground fills a hidden meter (it drains again
  while you fight). After about 1.6 seconds of that in a short time, your fighter breaks free with a gold
  shockwave that shoves the soldiers nearby back, and stays steady for 1.8 seconds: blows still hurt but
  don't stagger (explosions still do).
- **Dodge out:** press Dodge while staggered to roll out of it (once every 1.2 seconds).
- **Quick rise:** press Dodge or Attack while lying on the ground to get up at once; you can't be hurt while
  getting up. The first time you are knocked down, a hint says so.
- **No endless juggles:** in the air, only the first two blows keep you up (an explosion can add one more); after that you drop.
- **Nobody kicks a fighter who is down:** soldiers circle and wait until you are up (bosses and explosions
  don't wait). Duelists rest 2 to 3 seconds after their big thrust.

Measured with the fighter surrounded by about 20 soldiers for a minute: with the fighter doing nothing,
the time spent stunned fell from 69 % to 41 %; fighting an elite mix (dogs, a duelist, riot police, a
flamer), it fell from 78 % to 36 %, and the longest stretch without control from 5.3 to 1.9 seconds.

**Lock-on:** keeps the camera on one enemy, shows a reticle and its health bar, and makes your attacks turn
towards it. When the target falls, the lock jumps to the next officer nearby.

### The HUD

The interface is printed like the uprising's posters and leaflets: red, black ink and off-white paper (gold
for rewards), torn paper, slanted ink blocks and rubber stamps, in two typefaces (Oswald for headings and
numbers, Barlow Semi Condensed for text). It shows little until it matters:

- **Always:** your health as a red banner strip (top left; it pulses while wounds close out of combat), the
  subtitles, and the **current objective marked in the world** - a column of red signal smoke over the next
  outpost, gate, relay, charge or roadblock (a flare over the boss's head), seen from across the city, with a
  red diamond and the distance on the edge of the screen when it is out of sight.
- **In a fight** (a soldier within about 20 m, or a blow given or taken in the last 5 seconds): the Fury fuse
  (it burns down towards a bundle of dynamite and sparks when it is ready), the chosen sub-weapon with its
  count (the others slide out for a moment when you switch or pick something up), the small map with
  "OUTPOSTS 3 / 7", the KO counter (it grows on every KO), the objective leaflet and a short event log.
  Out of a fight they fade away, leaving only the health banner; they are back the moment the fighting
  starts.
- **The other fighter** (when you have taken two): a small strip under your health with their face, health, Fury and the swap
  button (or the seconds until it works again). It turns gold when both can let their Fury loose together, and grey while they are down.
- **When it matters:** a clock for timed objectives (the closing gate, the furnace charges, the broadcast),
  the boss's or locked target's health, officers' names over their heads when they are near, morale when it
  moves, a toast with an arrow when an outpost is attacked or lost, a **LIBERATED** stamp when one falls, KO
  milestones at 100, 250, 500 and 1,000, and the LEVEL UP banner.
- **Danger arrows:** red chevrons on the edge of the screen for threats you can't see - a red-flash blow from
  behind, a sniper taking aim, an armoured car about to ram.
- **The last few of an outpost:** when an outpost you are within 55 m of has 5 or fewer soldiers left to beat
  before its commander comes out, each one gets a red pointer over its head (a small red arrow on the edge
  of the screen when it is out of view) and a pulsing red dot on the map, and a line in the log says how
  many are left.
- **Low health:** the edges of the screen darken and lose their colour, pulsing.
- **Prompts** ("[E] Throw Molotov", "Hit its legs", "Dodge the red flash") appear the first few times they
  are useful and then never again (counted in `user://settings.cfg`); they name the keys of the device you
  are using.
- **M** (D-pad up) opens the full map with every outpost by name and state; the battle goes on behind it. On both maps enemies
  up on a tower are triangles instead of squares: they shoot, but they don't hold an outpost.

The display is redrawn **only where something has changed**: every piece (a bar, a button, a number) is a layer of its own that
remembers what it shows. What glows or fades does so by the layer's colour, and the ground of the map is drawn once and then only
pushed along under the frame.

The HUD mode (Settings or **H**) switches between **Full**, **Minimal** (health, Fury, items, the objective
marker, warnings and the boss bar) and **Hidden**.

### Photo mode

Press **V** in battle or choose **Photo Mode** in the pause menu. The battle freezes and a free camera flies
around the hero (up to 45 m away): hold the right mouse button (or drag) to look, **WASD** to fly, **Q / E**
down and up, **Shift** faster, the **mouse wheel** zooms, **Z / X** roll and **R** levels the horizon. A gamepad
flies with the sticks, triggers and bumpers. The panel sets field of view, roll, focus distance and background
blur (depth of field), exposure, contrast, saturation and brightness, a **film look** (Noir, War photo, Cold
dawn, Poster, Faded film) with its strength, vignette, film grain and letterbox bars, and can hide the hero
for scenery shots. **Face the hero** frames a portrait. **F12 / Enter** (or (A) with the panel hidden) takes the
photo without the panel and saves it as a PNG to `user://screenshots`; a small print of it shows in the
corner for a few seconds. **Tab** hides the panel, **Esc** returns to the pause menu. The HUD, damage numbers
and the ring under the hero are left out of the photos.

**The photo album.** **G** (or (X), or the **Photos** button) in photo mode, and **Photos** in the main menu
(it shows how many there are), open the album: every photo as a print, newest first, with the date. Pick one to
see it full size, step through with the arrow keys or **Previous / Next**, and **Delete** it (press twice).
**Open Folder** opens the photo folder in your file manager (on Windows, macOS and Linux; the folder's path
is shown at the top).

### Main menu

One column of plain words on the left, a picture on the right, and only one thing that stands out: the line you are
on. The picture is a night square by the prison wall. The fighter you played last stands in the light, the others
gather round a fire behind them; on the wall hangs the Directorate's wanted poster of that fighter, with a reward
that grows with their level.

| Line | What is behind it |
|---|---|
| **Campaign** | the six stages, the difficulty, then the fighter select. A gold tag says when somebody new has joined |
| **Training Yard** | the fighter select, then the yard |
| **Photos** | the photo album (see *Photo mode*), with the number of pictures |
| **Extras** | The Story, How to Play (your own buttons in one table, and three tips) and the Credits |
| **Settings**, **Quit** | |

In the **fighter select** all portraits stand in one row. The one you pick runs up from the fire into a warm light,
raises their weapon and stands head to foot beside the menu, in the outfit you chose; the others go back to the
fire. Beside them: name, title and level, how they fight in a sentence or two, and four numbers. The longer story is in the
move list. Enter or (A) on a portrait chooses at once; with the mouse or a finger the first tap shows the fighter and
the second one chooses. Then the same row asks who goes along (*Who goes with Mara?*): the second one runs up beside the first,
and *Start* or *Go Alone* leads to the battle. The last pair is suggested, so the same two again are two presses.

### Settings

Main menu or pause menu: music, effects and voice volume, mouse sensitivity, invert mouse Y, **graphics quality**
(Auto / Low / Medium / High; Medium adds ground relief, the wet-street reflections and TAA, High adds deep ground
relief, volumetric fog and light bouncing off walls), **smooth edges** (Auto / Fast FXAA / Sharp SMAA /
Smooth SMAA + TAA; Auto uses Fast on Low and Smooth on Medium and High), fullscreen, weather (Clear / Rain / Random), HUD (Full / Minimal / Hidden, see *The HUD*), damage
numbers, blood and gore (Off / Blood / Full), **boss finishers** (All / Bosses only / Off, see *Finishers*), **fog and
smoke** (Off / Light / Full, see *Atmosphere*), controller vibration, touch controls (Auto / On / Off), crowd detail (Low / Medium / High: how far
out soldiers stay fully simulated, 26 / 34 / 46 m), **colour-blind mode** (Off / Red-green / Blue-yellow, see
*Red flash = dodge!*) and **Controls** (button remapping, see *Controls*). Settings, the chosen fighter and the difficulty are
saved to `user://settings.cfg` (with how often each prompt has been shown).

**Auto: the game finds the right picture quality itself.** At the first start it draws its own main menu for a second or
two behind a dark card, High first and then the next level down, until a frame is ready in time: 12 ms for a calm view,
which leaves room for 60 pictures a second in the thick of a battle. The first time a stage is loaded, the stage itself is
tried out as well, behind the loading card, because a battle is a much larger picture; there the quality can only go
down. A slow processor also gets a smaller crowd detail. After that the matter is settled until the graphics card or the
size of the picture changes. Picking Low, Medium or High switches this off, *Auto* tries again at once. Whoever has
played an older version keeps the quality they had (`scripts/ui/picture_test.gd`).

## Project layout

```
project.godot
export_presets.cfg  how the game is exported: Windows, Linux, macOS, Android
scenes/           main_menu.tscn, battle.tscn (stage 6), stage_foundry/prison/radio/harbour/dam.tscn (all built in code)
scripts/
  autoload/       game.gd (units, spatial queries, morale, input map), campaign.gd (stages, unlocks,
                  records), loader.gd (the loading card between the menu and a stage), settings.gd (saved options,
                  audio buses, graphics presets), sfx.gd (plays sounds: events, voice limits, ducking,
                  acoustics, music and ambience), fx.gd (particles, damage numbers)
  audio/          audio_buses.gd (the mixer: Combat / Voice / World / UI buses, reverbs, compressor,
                  limiter), sound_events.gd (the sound design as data: events, layers, voice limits,
                  weapons and voices per fighter, ground surfaces, stage acoustics)
  units/          unit.gd (base), player.gd (a fighter: combos, charges, Fury, lock-on, sub-weapons), hands.gd (your
                  buttons), partner_mind.gd (the head of the second fighter), duo.gd (the two of them: swapping,
                  falling, Fury together),
                  fighters/ (kit.gd and one kit per newcomer: what only they can do), hound.gd (Nine and the
                  pack), helper.gd (comrades who stay for a while: shield wall, mutiny),
                  enemy.gd (grunt / rifle / shield / officer / flamethrower / sniper / dog / riot police /
                  duelist / grenadier / machine gunner), mounted_police.gd (rider and horse: wheel, rear,
                  charge, trample, unhorsing), loose_horse.gd (the horse bolting), training_dummy.gd,
                  boss.gd (the six bosses and their phases), strahl_fight.gd (how Chief Engineer Strahl fights), armored_car.gd, ally.gd,
                  militia.gd (townspeople defending their outpost), prisoner.gd,
                  crowd.gd (cheap simulation and batched, GPU-animated drawing of far-off soldiers),
                  char_shading.gd (the shared character shader: occlusion, materials, cloth folds, rim light,
                  own light, blood), face_life.gd (blinking, talking, shouting faces),
                  body_life.gd (heads that follow the enemy, armoured bodies that jolt under a blow),
                  dismember.gd (severed heads and limbs, soldiers torn apart, the flying parts)
  world/          battle_base.gd (shared stage shell, results and ranks), battle.gd (stage 6), muster.gd (dresses the
                  reinforcements a few at a time),
                  stages/ (foundry, prison, radio, harbour, dam: mission + map per stage), level.gd (city builder,
                  A* grid, liberated districts), backdrop.gd (the city past the map edge, the skyline
                  and the hills), ground_shading.gd (the ground shader: relief, wear, grime at the walls, rain),
                  surface_shading.gd (scanned walls, roofs, wood and metal, worn places, rooms behind the
                  windows), stage_sky.gd (the photographed skies), plants.gd (trees, grass, weeds, ivy, wind),
                  street_life.gd (parked cars, avenues, wires, washing, set pieces), birds.gd (pigeons),
                  street_dressing.gd (kerbs, gutters, manholes, tram rails, rubble and litter),
                  finisher.gd (the last blow on bosses and mini bosses: the short films),
                  outpost.gd, civilians.gd, destructible.gd, duel.gd,
                  search_beam.gd, spotter_balloon.gd, planted_charge.gd, cinematics.gd (intro, entrances, ending), flight.gd
                  (a smooth camera flight through points), day_cycle.gd, weather.gd, fires.gd,
                  atmosphere.gd (volumetric fog: ground mist, lit air, gun smoke), wet_streets.gd (reflections,
                  puddles and light streaks in the rain), wanted_poster.gd (the wanted poster, drawn live),
                  battle_audio.gd (dynamic music, loudspeakers, crowd, moments of silence), barrel.gd, pickup.gd,
                  train.gd (Kaldor's armoured train and Radio Kaldor's armoured tram), mg_nest.gd (the
                  machine-gun nest), stages/training_yard.gd + training_level.gd (the drill yard),
                  sea.gd (the harbour's water: waves, foam at the quays), cruiser.gd (the cruiser: salvos, hits,
                  sinking), landing_barge.gd, coast_gun.gd (the gun, its crew and loading), gulls.gd,
                  shore_level.gd (maps with water or an abyss in them), valley.gd (the mountains, the gorge, the falls and the
                  lake of the Kessel Dam), snow.gd + snow_prints.gd (snow that falls, lies and keeps footprints), avalanche.gd,
                  cableway.gd, log_stack.gd, electric_fence.gd, charge_trolley.gd (the charges on their way to the shafts)
  ui/             hud.gd (the battle HUD, pause menu, full map), ui_kit.gd (the poster look: colours, fonts,
                  sizes, torn paper, slide / fade), hud_status.gd (health banner, Fury fuse), hud_partner.gd (the
                  other fighter's strip),
                  hud_overlay.gd (objective diamond, officer names, danger arrows, lock-on),
                  objective_beacon.gd (the red smoke column), sub_bar.gd, minimap.gd, dialogue_box.gd,
                  load_card.gd (the stage's loading card),
                  paper_panel.gd, print_stamp.gd, woodcut_banner.gd, results_page.gd (the newspaper),
                  touch_controls.gd, main_menu.gd (with the campaign page and the fighter select), menu_entry.gd (a
                  line of the menu), fighter_card.gd (a fighter's portrait in the row), kit_badge.gd (the sign of a fighter's trait in the HUD),
                  settings_panel.gd, picture_test.gd (finds the picture quality that suits the device),
                  photo_mode.gd (free camera, film looks, depth of field, screenshots),
                  photo_gallery.gd (the photo album: prints, full view, delete, open folder),
                  bindings.gd + controls_panel.gd (button remapping), move_list_panel.gd,
                  training_panel.gd (the yard's options)
  fx/             fx_assets.gd (shared particle materials and shaders), weapon_trail.gd, projectile.gd,
                  thrown.gd (sub-weapons), effects.gd (fire, smoke, gas), gore.gd (blood sprays,
                  splatters and pools, blood on characters, lens drops), water_jet.gd + water.gd (the fire hose,
                  splashes, foam, columns of water, wet clothes), flying_shield.gd, trip_wire.gd, owl_mark.gd,
                  arcs.gd (electric arcs and lightning), shock_ring.gd (the rings of current)
  data/           asset_meta.gd (generated: animation timings, collision boxes), fighters.gd (all nine fighters:
                  order, cards, colours, what unlocks them), fighters/ (one file per newcomer: health, blows,
                  moves, outfits, radio lines), progression.gd (fighter
                  levels: experience curve, stat growth, move unlocks; how officers keep up), move_list.gd (inputs, names and
                  descriptions of every move), outfits.gd (the alternate outfits and the palette recolour),
                  finisher_meta.gd (generated: cameras, slow motion and moments of the finishers),
                  uniforms.gd (every map's own troop: its colours and which soldier only it has),
                  kessel_woods.gd (generated: the firs on the slopes and the avalanche's track)
  combat.gd, camera_rig.gd
assets/
  models/         .glb models (generated)
  textures/       .png textures (generated)
  portraits/      dialogue portraits and their strips of expressions (rendered from the models by
                  tools/portraits.tscn)
  sfx/            sounds and music (downloaded, see assets/sfx/CREDITS.md)
  shaders/        list.tscn: all shaders the game writes in code, for the export (made by tools/shader_list.sh)
tools/            Python asset generators, preview scenes, an automated play-through test and the
                  trailers' directors (trailer.tscn, trailer_full.tscn); tools/data/ holds the public-domain human base;
                  import_far.gd turns the simple versions of the houses into levels of detail when Godot imports them
tools/concepts/   the mockups the five newcomers were chosen from (not part of the game); the cards are in docs/concepts/
trailer/          the trailers' edits, title cards, music and sounds (see trailer/README.md)
docs/             screenshots and the trailers
```

## Models and textures are our own

Every 3D model and animation, and most textures, are generated by the Python scripts in `tools/`. Three things were
not made for this game, all of them public domain (CC0, see *Credits*):

- The people's bodies, hands and expressions start from the **human base** of the MakeHuman community, a neutral
  figure that our scripts shape into each character. Their hair, painted faces, clothes, gear and animations, and the
  animals, are our own.
- The **surfaces** of ground, walls, roofs, wood and metal and the **skies** are photo scans from Poly Haven.
- The **leaves** on the trees are scans from ambientCG; the trees themselves are our own.

- `tools/glb.py`: a small glTF 2.0 (GLB) writer with skinned meshes, a skeleton, baked animations
  (including a two-handed IK for the glaive grip) and emissive materials. Its modelling kit keeps shapes
  smooth rather than blocky:
  - Round parts (tubes, spheres, cones, lathes, capsules) get as many sides as their size needs and are
    shaded smooth; bevelled boxes have rounded edges.
  - `loft` builds organic shapes (torsos, limbs, boots, helmets, rifle stocks, sandbags, tyres) by passing
    a spline through elliptical or rounded-rectangle cross-sections.
  - Near knees, elbows, shoulders, hips and the spine, vertices are shared between both bones, so joints
    bend in a curve instead of folding like two pipes.
  - Identical vertices are merged, so Godot can generate levels of detail for crowds.

  Its animation baker adds the finishing touches to every hand-keyed move:
  - Motion flows through the keys on smooth splines instead of stopping at each pose.
  - Movement travels along the body: in a strike the hips and shoulders lead and the blade follows;
    in a fall or a hit reaction the arms and head trail behind.
  - The head, scarves and the dog's tail sit on damped springs, so they drag and settle.
  - Running and walking are planted with leg IK. The foot stays fixed on the ground while the body
    passes over it, the knee takes the weight, the heel peels off and the toes push; then the heel comes up behind,
    the knee drives forward and the shin swings out. The cycle's ground speed is exported, and the game sets each
    runner's playback speed from it, so feet don't slide.
  - A clip can run on after the game has given control back (its "tail"), so recoveries are seen without slowing
    anybody down.
- How they move:
  - `moves.py`: a blow is written the way a fencer thinks: where the hands go and where the blade points, how far hips
    and chest wind up, where the weight is. The joints are solved from that, hips first and hands last; heavy bodies lag
    and swing past, a cutting edge leads.
  - `footwork.py`: plans the feet of every clip. It finds where the body rests, tries out the step sequences between
    those stances and takes the one a person would take; one foot turns on its ball in a spin, both push off and land in
    a leap. It knows how far the game carries the fighter during each blow.
  - `basics.py`: what everybody does, each in their own stance (standing, guarding, braking, dodging, being hit).
    `moves_mara.py`, `moves_tomas.py` and so on: the moves of each fighter; `moves_soldiers.py`, `moves_bosses.py`,
    `moves_people.py`, `moves_animals.py`: everybody else's.
  - `haft.py`: a heavy tool in both hands. The right hand slides along the haft, the iron rests on the ground or sticks in
    it, falls by itself when its owner falls, and serves as a crutch for getting up. `arms.py`: free arms; `sprint.py`:
    running strides in the middle of a move.
  - `falls.py`: the falls. A jointed body with an adult's masses and joint limits is struck in the physics library
    [MuJoCo](https://mujoco.org) (Apache 2.0; only a tool here, nothing of it is in the game), 96 times for each fall with
    slightly different blows, once with a pack on its back and once without; the most natural ones go into
    `data/falls.npz`. Needed only to make new falls.
  - `anim_check.py`: measures every clip: how far feet slide, whether they hover or sink.
- `tools/gen_roster.py`: Vesna and the bosses Brask, Marr and Kreutz. `tools/gen_characters_extra.py`: attack
  dogs, riot police, the duelist and the foundry workers (also as militia, with a pipe wrench and a furnace
  bar).
- `tools/gen_august.py`, `gen_halina.py`, `gen_nobody.py`, `gen_radek.py` (with Nine) and `gen_runa.py`: the five
  newcomers, on parts they share (`fighter_parts.py`). `rope_anim.py` lets August's hose hang and trail,
  `chain_anim.py` swings Radek's chain link by link.
- `tools/gen_skarn.py`: Commodore Skarn, his sea coat and his ship's anchor. `anchor_anim.py` lets the anchor swing,
  fly, bite into the stones and hang from its chain as something that heavy does.
- `tools/gen_strahl.py` and `moves_strahl.py`: Chief Engineer Strahl, the coils on his back and his lance, which stands still to
  the millimetre wherever he has rammed it into the ground. `cable_anim.py` hangs the cable between the two.
- `tools/gen_companies.py`: the six soldiers only one map has (works guard, warder, propaganda company, marine, mountain guard,
  Iron Guard).
- `tools/gen_recruits.py`: Ivo Raszek (cavalry sabre and revolver), the grenadier and the machine gunner.
  `tools/gen_cavalry.py`: the police horse and the mounted policeman, with the rear, the charge, the stamp,
  the rider thrown from the saddle and the fall of horse and rider. `tools/gen_field.py`: the machine-gun
  nest and its gun, and the training yard's dummies, weapon racks and straw bales. `tools/gen_pickups.py`: the
  three pickups (medic satchel, supply box, rebel banner with its cloth texture).
- `tools/gen_characters.py`: Mara, Tomas, the four Directorate soldiers, the riot-shield trooper, the
  flamethrower trooper, the sniper, the officer, Grand Marshal Vorn, two rebel fighters, prisoners, three
  citizens of Kaldor and the waving flags, plus all their animations (combos, charge attacks, Fury attacks, dodge, hit reactions,
  knockdown, death, victory and more). Every unit has its own silhouette: the soldier's field pack and
  blanket roll, the shield trooper's plate armour, the flamer's fuel tanks and hose, the sniper's ghillie
  cape, the officer's long coat and tall cap, the rebels' bandoliers and berets. Peaked caps sit high enough
  that faces show from the game camera. The weapons include a forged glaive with riveted straps, a
  lathe-turned sledgehammer, bolt-action rifles with bayonets and slings, a scoped sniper rifle and a flame
  projector. The skeleton and the timings stay fixed when shapes change.
- How a person is made:
  - `human.py` shapes the public-domain base (`data/human.npz`, packed by `human_pack.py`) into a figure: sex,
    age, build, face; then moves it into our skeleton. Soldiers and far-off figures use lighter versions of
    the same mesh.
  - `people.py` dresses and measures it; `tailor.py` cuts collars, coats, capes, aprons, boots and gas masks
    to its measure; `hair.py` combs hair and beards from single locks.
  - `faces.py` paints each face (skin, brows, stubble, freckles, lines, scars, dirt, eyes) and builds the
    seven expressions: blink, talk, "oh", shout, anger, pain, smile.
  - `gen_cloth.py` hangs a jacket and trousers on a standing figure in a cloth simulation; the folds go on
    every character (`data/cloth.npz`, `assets/textures/cloth_folds.png`).
  - `cloth_anim.py` works out how coats, capes, aprons, scarves and ponytails swing in each animation;
    `clearance.py` keeps weapons, hands and elbows out of the body.
- `tools/sculpt.py` and `tools/animals.py`: the guard dog and the police horse, modelled as one smooth skin
  over muscles and bones, with a painted coat.
- `tools/char_ao.py`: when a character is written, bakes ambient occlusion and cavity into its vertex
  colours on the rest pose (armpits, between the legs, under collars and brims; held weapons and arms
  are kept apart so they don't stamp dark blobs), plus a mask that keeps the rim light off seams.
  `tools/prop_ao.py` does the same for the big things that stand too far away for real shadows, such as the cruiser.
- `tools/gen_character_shading.py`: gives every palette colour a material class (skin, hair, cloth,
  knit, denim, canvas, leather, polished boot, rubber, steel, brass, gunmetal, glass, glow and more) and
  writes the class map and tileable detail normals (`assets/textures/char_classes.png`,
  `char_detail.png`). In the game, `scripts/units/char_shading.gd` gives every character one shared
  shader per material: occlusion, per-class roughness, metal and detail (Medium and High), the cloth's folds
  and wear, soft light on skin, a sheen on hair, a thin rim from the sun, lamps and sky, and the soft own light
  that keeps dark uniforms readable at dusk, at night and in rain. The far-off crowd uses the same shading, so nothing pops when a unit moves
  between the two. Low quality keeps only the occlusion and the material values.
- `tools/gen_finishers.py`: the finishers. Each one is a choreography for two, solved for the bodies that play it, so
  a blade arrives where the shoulder is and a hand closes round a wrist (`tools/finisher_rig.py`); the five newcomers have
  a module each, `tools/fin_august.py` and so on, with their moves and their films;
  `tools/finisher_shots.py` sets the cameras, the slow motion, the faces and the moments that are heard and felt.
  `tools/finisher_check.py` holds every film against the real models and lists each weapon that goes through a
  fighter where it should not.
- `tools/gen_props.py`: the stage buildings (factory halls, blast furnace, smokestacks, rail wagons, prison
  walls and gate, cell blocks, kennels, the broadcasting house and its mast, relay stations, trams, kiosks,
  billboards, the observation balloon and its winch), buildings with plinths, cornices, framed windows with sashes and shutters,
  balconies, shopfronts, drainpipes and tiled roofs; the Ministry of Order with its portico; the gate towers
  and walls with razor wire; the bronze statue; the fountain; watchtowers (built in two parts, so they can
  break apart); barricades, sandbags, loudspeaker poles, the armored car (with a separate turret and eight wheels
  the game rolls and steers), car wrecks, lamps, tents and more. Building windows are separate meshes so
  liberated districts can light them up. Facades have recessed windows in different states (blinds, open casements, broken or boarded
  panes), dormers, mansard and hipped roofs, granite steps and drips under the sills; the Ministry has a
  clock tower with a spire and fire bowls. Street props, vehicles and trees look used: `weather()`
  recolours faces (mud at the foot, rust on top, patina on bronze), and `streak()` and `blob()` add rust
  runs and stains. Trees have root flares, bark and lumpy leaf clumps.
- `tools/gen_street.py`: what stands about in the streets: parked cars and lorries, handcarts, bicycles, poster
  columns, telegraph poles, tram masts, scaffolding, washing lines, bins, and set pieces such as the round kiln.
- `tools/gen_ships.py`, `gen_docks.py`, `gen_harbour.py` and `gen_quay.py`: the harbour. The cruiser with turrets that
  turn and gun barrels that rise, the landing barge with its ramp, the steamer, fishing boats and the unfinished ship on
  its slipway; the coastal gun, the drawbridge, the portal cranes, sheds, the fish market, the Customs House, the
  granary, the lighthouse; what lies about on a quay, the breakwater and the steamers on the horizon.
- `tools/gen_dam.py` and `gen_alpine.py`: the Kessel Dam. The dam with its spillways, the intake tower, the two bridges, the
  powerhouse and the switchyard; the chalets, chapel and station of Kesselbach, the cableway, the sawmill and the gravel works.
- `tools/gen_mountains.py`: the mountains round it, one mesh with its own light and woods: slopes that rise from the valley floor,
  carved by noise the way water carves rock, and the steep one the avalanche comes down.
- `tools/gen_backdrop.py`: the 59 models past the edge of the maps: town houses, cottages, works, towers, cliffs and
  the landmarks on the horizon, made of few triangles.
- `tools/gen_plants.py`: trees whose branches grow towards the light, firs, bushes and hedges, and the pictures of
  leaves, grass, weeds and ivy put together from scanned leaves.
- `tools/gen_scans.py` and `tools/gen_skies.py`: pack the photo scans and the skies for the game (`fetch` downloads
  the originals, which are not in the repository).
- `tools/gen_street_art.py`: the rebels' brushed slogans and the ageing of the Directorate's posters.
- `tools/gen_detail_textures.py`: a map from each palette colour to its kind of surface (brick, plaster, stone, roof
  tile, wood, metal and so on). In the game, `SurfaceShading` lays the scan of that surface over every prop, in its
  real size, and tints it with the palette colour (Medium and High quality; Low keeps the plain colours).
- `tools/gen_textures.py`: flags, propaganda posters, rebel graffiti, banners, UI icons and the particle
  textures (smoke and flame sheets, star, ring, shock wave, glow, stone chips, scorch mark). It calls
  `tools/gen_ground_textures.py` for the ground.
- `tools/gen_ground_textures.py`: the atlas of ground details (leaves, leaflets, newspaper, posters, oil stains,
  cracks, manhole cover, drain grate, soot, damp, litter, mud).
- `tools/gen_blood_textures.py`: the blood splatter, spray and pool textures for the ground decals.
- `tools/gen_gore.py`: cuts the severed parts (head, arms, legs, torso, weapon) and their wound caps and stumps
  from each regime soldier model's own mesh into `assets/models/gore.glb`, so they look and light exactly
  like the body. The soldiers only one map has get a file each, so that a map loads only what it needs.
- `tools/gen_ui_textures.py`: the interface's paper, print grain, rubber-stamp wear and woodcut hatching
  (tileable, in `assets/textures/ui/`).
- `tools/gen_icon.py`: the game icon, a torn red banner raised over a crowd of spears
  (`assets/textures/game_icon.svg`; Godot makes the window and export icons from it).
- `tools/fx_gallery.tscn`: renders contact sheets of every effect, for checking changes to them.

Rebuild all assets (needs Python 3 with `numpy`, `scipy` and `Pillow`):

```bash
pip install numpy scipy pillow
```

```bash
python3 tools/build_assets.py
```

The dialogue portraits (a still and a strip of four expressions each) are rendered from the models with the
Forward+ renderer (needs a display, or `xvfb-run`); names after `--` render only those:

```bash
godot --path . res://tools/portraits.tscn -- mara tomas
```

`python3 tools/build_assets.py hero` rebuilds just one asset, `python3 tools/build_assets.py people` all people
and animals. All models share one colour palette
(`PALETTE` in `tools/glb.py`); new colours go at the end, and after changing it rebuild everything. The script also rewrites
`scripts/data/asset_meta.gd`, which holds the animation hit timings, the ground speed of every run and walk
cycle, and the collision boxes.

In the game, units also lean into acceleration and bank into turns; `scripts/units/body_life.gd` turns heads towards
whoever they fight and jolts armoured bodies when they are struck. Every looping animation (idle, run,
walk) starts at a random point in its cycle, and idles run at a slightly different tempo per person, so
squads and crowds never move in lockstep. When somebody changes from a walk into a run, the feet keep step.

## Automated test

`tools/autotest.tscn` plays through a stage with scripted input and some shortcuts (it captures every
outpost and defeats the boss) and saves screenshots:

```bash
godot --path . res://tools/autotest.tscn -- /tmp/red_banner_shots tomas
```

The arguments pick the fighter (`mara`, `tomas`, `vesna`, `ivo`, `august`, `halina`, `nobody`, `radek` or `runa`), the stage (`stage=foundry`, `stage=prison`,
`stage=radio`, `stage=harbour` or `stage=dam`; without it, the Battle of Kaldor), and optionally `cine` (play the cut-scenes and the
boss finishers instead of skipping them), `cineonly` (only the cut-scenes and a liberated district), `introonly` (only the intro) and
`rain` or `clear`. `second=<fighter>` takes a second fighter along: every few seconds the two trade places and back again. Three short modes test single features: `allytest` (the camp's rebels against waves of
shield troopers), `towertest` (the hero brings down a watchtower), `touch` (simulated fingers on the touch
controls), `phototest` (opens photo mode in a fight and saves five photos with different looks) and `uitest`
(screenshots of the HUD: a fight, a KO milestone and toast, dialogue and radio subtitles, a danger arrow, the
calm HUD out of a fight, the full map, a LIBERATED stamp, low health, the level-up banner, the pause menu and
both results pages). The test also exercises lock-on, a flamethrower trooper, a tower sniper, every mission
event, the liberated districts, a level up, the guard, a red-flash blow and an evade with counter. `tools/menu_shot.tscn` does the same for every page of the main menu and the settings. With `--headless` the play-through runs without
screenshots and logs the CPU time per frame instead, plus how many bodies got stuck in the falling pose
(should be 0), how much of their walking time the soldiers and rebels spent hanging on a wall (well under 2 %),
and what was cut off. `fps=30` runs the game clock at a fixed step, for Movie Maker recordings, and `gore=0` / `gore=1` / `gore=2`
sets blood and gore to Off / Blood / Full.

## Credits

**Game code, 3D models, animations and textures:** made for this project, except:

**The human base** under the characters (bodies, hands, faces and their expressions; both CC0 1.0, public domain):

- MakeHuman / MPFB2 core data by the MakeHuman community, https://github.com/makehumancommunity/mpfb2
- "Face Units 01" by Mika Suominen, https://static.makehumancommunity.org/assets/assetpacks/index.html

**Surfaces, skies and leaves** (all CC0 1.0, public domain):

- Photo-scanned surfaces from Poly Haven, https://polyhaven.com/textures: asphalt_02, bark_brown_02, bitumen,
  brick_wall_001, brown_mud_dry, brown_mud_rocks_01, clay_roof_tiles_03, cobblestone_floor_02, cobblestone_floor_08,
  concrete_floor_02, concrete_layers_02, corrugated_iron_02, damaged_plaster, dry_mud_field_001, floor_pattern_02,
  gravel_floor_02, green_metal_rust, grey_roof_tiles_02, hessian_380, large_grey_tiles, large_square_pattern_01,
  leafy_grass, marble_cliff_06, medieval_blocks_03, medieval_red_brick, mossy_cobblestone, old_planks_02,
  painted_plaster_wall, rough_wood, rubble, rustic_stone_wall, rusty_metal_04, rusty_metal_05, white_plaster_02
- Skies (HDR panoramas) from Poly Haven, https://polyhaven.com/hdris: belfast_sunset_puresky,
  citrus_orchard_road_puresky, evening_road_01_puresky, kloofendal_48d_partly_cloudy_puresky,
  kloppenheim_06_puresky, kloppenheim_07_puresky, overcast_soil_puresky, the_sky_is_on_fire
- Leaf and grass scans from ambientCG, https://ambientcg.com: LeafSet012, LeafSet014, LeafSet016, LeafSet017,
  LeafSet019, LeafSet021, LeafSet024, LeafSet026, Foliage001, Foliage002, Foliage004, Foliage006

**Fonts** (SIL Open Font License 1.1, from the official Google Fonts repository, licence texts next to the
fonts in `assets/fonts/`):

- Oswald, Copyright 2016 The Oswald Project Authors (https://github.com/googlefonts/OswaldFont): headings and
  numbers
- Barlow Semi Condensed, Copyright 2017 The Barlow Project Authors (https://github.com/jpt/barlow): text

**Music**

- "JRPG Epic Rock Battle Theme #1" by HydroGene, CC0 (battle)
- "Ruined City Theme" by CleytonKauffman, CC0 (exploring)
- "Colossal Boss Battle Theme" by Matthew Pablo, CC-BY 3.0, https://opengameart.org/content/colossal-boss-battle-theme (www.matthewpablo.com)
- "The Enemy Marches" by peastman, CC-BY 3.0, https://opengameart.org/content/the-enemy-marches (intro)
- "Fantasy Orchestral Theme" by Joth, CC0 (sunrise ending)
- "Ashbringer (Epic Main Menu Theme)" by William Hector, CC-BY 4.0, https://opengameart.org/content/ashbringer-epic-main-menu-theme
- "Victory Fanfare Short" by cynicmusic, CC0
- "Lose Game Short Music Clip" by Robin Lamb, CC0
- "Determined Pursuit (epic orchestra loop)" by Emma_MA, CC0 (Foundry and Radio Kaldor)
- "Midnight Creeping" (RPG Orchestral Essentials), composed by Jonathan Shaw (www.jshaw.co.uk), CC-BY 3.0, https://opengameart.org/content/midnight-creeping-rpg-orchestral-essentials-stealth-music (Blackwater Prison)
- "Blackmoor Tides (Epic Pirate Battle Theme)" by Matthew Pablo, CC-BY 3.0, https://opengameart.org/content/blackmoor-tides-epic-pirate-battle-theme (www.matthewpablo.com) (The Harbour, battle)
- "Impending Boom" and "Crusade" by Kevin MacLeod (incompetech.com), CC-BY 4.0, https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1100198 and https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1100884 (The Harbour, exploring; Commodore Skarn)
- "The Weight of Air – Anabasis I" by Scott Buckley, CC-BY 4.0, https://www.scottbuckley.com.au/library/anabasis-i/ (The Kessel Dam, calm): 'Anabasis I' by Scott Buckley - released under CC-BY 4.0. www.scottbuckley.com.au
- "When Snow Become Ashes" by Alexandr Zhelanov, CC-BY 4.0, https://opengameart.org/content/when-snow-become-ashes and https://www.youtube.com/c/AlexandrZhelanovsMusic (The Kessel Dam, battle)
- "Volatile Reaction" by Kevin MacLeod (incompetech.com), CC-BY 4.0, https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1400039 (Chief Engineer Strahl)

**Sound effects that need attribution (CC-BY 3.0 / 4.0)**

- "Battlecry" by spookymodem, https://opengameart.org/content/battlecry
- "Breaking Bottle" by spookymodem, https://opengameart.org/content/breaking-bottle
- "11 male human pain/death sounds" by Michel Baradari, https://opengameart.org/content/11-male-human-paindeath-sounds
- "Gunshot Sounds" by Tabasco / Vincent Sevedge, https://opengameart.org/content/gunshot-sounds
- "Big Explosion" (Yo Frankie!) by the Blender Foundation, https://opengameart.org/content/big-explosion
- "Free Crowd Cheering Sounds" by Gregor Quendel (CC-BY 4.0), https://opengameart.org/content/free-crowd-cheering-sounds
- "Fire Loop" by qubodup, https://opengameart.org/content/fire-loop
- "3 Background Crash Explosion Bang Sounds" by qubodup / Iwan Gabovitch, https://opengameart.org/content/3-background-crash-explosion-bang-sounds
- "WWS Bonfire burning" by Work With Sounds / Werstas, recorded by Kimmo Kestinen (CC BY 4.0), https://commons.wikimedia.org/wiki/File:WWS_Bonfireburning.ogg
- "WWS John Deere Tractor" by Work With Sounds / Werstas, recorded by Sami Laaksonen (CC BY 4.0), https://commons.wikimedia.org/wiki/File:WWS_JohnDeereTractor.ogg
- "Plate Armor- Hit 4", "Plate Armor- Drop 4" and "Plate Armor- Rustle 3 / 4 / 5" by sgossner (CC-BY 4.0), https://freesound.org/people/sgossner/sounds/209401/ and the neighbouring pages 209400-209405
- "Mus 152, Ulysses Gonzalez, Sword Hitting Armor" and "... Wooden Shield hitting Armor" by Goten151, https://freesound.org/people/Goten151/sounds/539724/ and https://freesound.org/people/Goten151/sounds/539739/
- "Trash Can Hit 01 Rim" and "Trash Can Hit 02 Top" by Ev-Dawg, https://freesound.org/people/Ev-Dawg/sounds/336221/ and https://freesound.org/people/Ev-Dawg/sounds/336220/
- "Sledgehammer - using to break a block of concrete." by SoundsnapFX, https://freesound.org/people/SoundsnapFX/sounds/583964/
- "Heavy Impacts" by RICHERlandTV (CC-BY 4.0), https://freesound.org/people/RICHERlandTV/sounds/232358/
- "Power up yells" and "Female battle cries/grunts" by AmeAngelofSin (CC-BY 4.0), https://freesound.org/people/AmeAngelofSin/sounds/382010/ and https://freesound.org/people/AmeAngelofSin/sounds/264982/
- "Male Yell Ha" by jorickhoofd (CC-BY 4.0), https://freesound.org/people/jorickhoofd/sounds/179327/
- "HAH! 01.wav" by sandyrb (CC-BY 4.0), https://freesound.org/people/sandyrb/sounds/85896/
- "Distant WW2 Gunfire Kent.wav" by Cheeseheadburger (CC-BY 4.0), https://freesound.org/people/Cheeseheadburger/sounds/170478/
- "Stab, Metal Knife in Lettuce, B / C / D / E.wav" by InspectorJ (www.jshaw.co.uk) of Freesound.org (CC-BY 4.0), https://freesound.org/people/InspectorJ/sounds/413493/ and the neighbouring pages 413494, 413495 and 413497
- "Smashing head on wall" by pfranzen (CC-BY 4.0), https://freesound.org/people/pfranzen/sounds/377157/
- "Melon Stab" by d.n.audio.uk (CC-BY 4.0), https://freesound.org/people/d.n.audio.uk/sounds/461048/
- "Golpe_hueso.wav" by Eirikr (CC-BY 3.0), https://freesound.org/people/Eirikr/sounds/188753/
- "splats.wav" by FreqMan (CC-BY 4.0), https://freesound.org/people/FreqMan/sounds/42962/
- "Liquid splatter on floor 1" and "Liquid splatter on floor 3" by JakLocke (CC-BY 4.0), https://freesound.org/people/JakLocke/sounds/261302/ and https://freesound.org/people/JakLocke/sounds/261300/
- "Male Attack Grunt 3 / 4 / 7 / 8", "Male Attack Cry 1 / 2" and "Male Death Cry 1 to 6" by F.M.Audio (CC-BY 4.0), https://freesound.org/people/F.M.Audio/sounds/695376/ and the neighbouring pages 695377 to 695389 (Ivo's voice)
- "Horse Whinny, Close, A.wav" by InspectorJ (www.jshaw.co.uk) of Freesound.org (CC-BY 4.0), https://freesound.org/people/InspectorJ/sounds/419231/
- "Horse Whinny 1.wav" by GoodListener (CC-BY 4.0), https://freesound.org/people/GoodListener/sounds/322445/
- "sandbag.wav" by FreqMan (CC-BY 4.0), https://freesound.org/people/FreqMan/sounds/43607/ (in the horse fall)
- "Voice Pack│Universal Spurts" by Alba_Mac (Alba MacKenna) (CC-BY 4.0), https://opengameart.org/content/voice-pack%E2%94%82universal-spurts (Runa's voice)
- "NPC/Player - Effort Grunts (Male)" and "NPC/Player - Death Groans (Male)" by SoundBiterSFX (VoiceBosch / SoundBiter) (CC-BY 4.0), https://freesound.org/people/SoundBiterSFX/sounds/731509/ and https://freesound.org/people/SoundBiterSFX/sounds/731506/ (August's voice)
- "Henchman #1 Fight Vocalizations" by beyercreative (Beyer Creative) (CC-BY 4.0), https://freesound.org/people/beyercreative/sounds/812324/ (Radek's voice)
- "Breathing through C3 gas msak" by DamTheGreat (CC-BY 4.0), https://freesound.org/people/DamTheGreat/sounds/822390/ (No. 307's mask)
- "Ropeswoosh 1 to 5.wav", "Anchor Chain 2.wav" and "Bullroarer Flyby.wav" by Benboncan (CC-BY 4.0), https://freesound.org/people/Benboncan/sounds/77936/, 77937, 77938, 78248, 78249, 61688 and 91384 (chain and shield)
- "Metal chain hits wood 1 to 4.WAV" by Kamix0 (CC-BY 4.0), https://freesound.org/people/Kamix0/sounds/656663/, 656664, 656669 and 656670
- "Metal chain - suddenly dropped - 221098_AshtiHari_SD100_Term4.wav" by 221098HariPotter (CC-BY 4.0), https://freesound.org/people/221098HariPotter/sounds/655590/
- "low rumbly short metal impact", "metal impact light metal sheet hit" and "small metal plate hit" by jerry.berumen (CC-BY 4.0), https://freesound.org/people/jerry.berumen/sounds/770776/, 770774 and 770773 (shield)
- "metal plate striking wall.wav" by DC2014 (Dharmendra Chakrasali) (CC-BY 4.0), https://freesound.org/people/DC2014/sounds/231405/ (shield)
- "Big Splash.wav" by darcydunes (CC-BY 4.0), https://freesound.org/people/darcydunes/sounds/273834/ (water)
- "Splashing a cup of soda in someone's face" by pfranzen (CC-BY 4.0), https://freesound.org/people/pfranzen/sounds/704941/ (water)
- "Steam water on hot plate.aif" by KBarbie (CC-BY 3.0), https://freesound.org/people/KBarbie/sounds/118952/
- "Rifle-223 cal (take 1)" and "(take 2)" by knufds (CC-BY 4.0), https://freesound.org/people/knufds/sounds/87562/ and https://freesound.org/people/knufds/sounds/78776/ (Runa's rifle)
- "Bolt Cycle Fast.wav" by Bunny_Clark (CC-BY 4.0), https://freesound.org/people/Bunny_Clark/sounds/377550/
- "Kivääri, sotilaskivääri, viritys / Rifle (army), a few cocking sounds of a gun nearby, edited, exterior" by YleArkisto (CC-BY 4.0), https://freesound.org/people/YleArkisto/sounds/341223/
- "Incoming Ricochets 2.wav" by rakurka (CC-BY 3.0), https://freesound.org/people/rakurka/sounds/109957/
- "Tawny_owl_sound_night_1.aif" by leonseptavaux (CC-BY 4.0), https://freesound.org/people/leonseptavaux/sounds/521162/
- "Cutting steel wire (SoundAction 225)" by alexarje (CC-BY 4.0), https://freesound.org/people/alexarje/sounds/863203/ (trip wire)
- "Wire explosions / vibrations" by mlteenie (CC-BY 4.0), https://freesound.org/people/mlteenie/sounds/153110/ (trip wire)
- "Pounding a metal stake with hammer.wav" by CGEffex (CC-BY 4.0), https://freesound.org/people/CGEffex/sounds/99964/ (trip wire)
- "Boards Fall 2" by AleXZavesa (CC-BY 4.0), https://freesound.org/people/AleXZavesa/sounds/853902/
- "Metal Creaks_Groans.wav" by Cell31_Sound_Productions (CC-BY 4.0), https://freesound.org/people/Cell31_Sound_Productions/sounds/380403/
- "Oil Drum 03" by Department64 (CC-BY 4.0), https://freesound.org/people/Department64/sounds/795463/
- "WATRSplsh_Water Splash, Big, Dive Into Water, Person or Animal_Nicholas Judy_TDC" by designerschoice (CC-BY 4.0), https://freesound.org/people/designerschoice/sounds/811439/
- "Heavy_Steel_Pipe_On_Concrete_1.wav" by dheming (CC-BY 4.0), https://freesound.org/people/dheming/sounds/128412/
- "Open Vault" by Funkelfang (CC-BY 4.0), https://freesound.org/people/Funkelfang/sounds/844296/
- "industrial_skipbin_close_reverb" and "industrial_skipbin_hit_reverb_side" by gilly11 (CC-BY 3.0), https://freesound.org/people/gilly11/sounds/143593/ ; https://freesound.org/people/gilly11/sounds/143597/
- "Sinking_Submarine.wav" by gkillhour (CC-BY 4.0), https://freesound.org/people/gkillhour/sounds/267223/
- "Seagull Calls" by iamaviolin (CC-BY 4.0), https://freesound.org/people/iamaviolin/sounds/463034/
- "Bubbling, Large, A.wav" by InspectorJ (CC-BY 4.0), https://freesound.org/people/InspectorJ/sounds/398808/
- "heavy large metal scraping and moving" by jerry.berumen (CC-BY 4.0), https://freesound.org/people/jerry.berumen/sounds/770814/
- "Metal heavy mechanics" by jorickhoofd (CC-BY 4.0), https://freesound.org/people/jorickhoofd/sounds/160048/
- "Metallic gong.wav" by juskiddink (CC-BY 4.0), https://freesound.org/people/juskiddink/sounds/57625/
- "ship2_bergen.aif" by milo (CC-BY 3.0), https://freesound.org/people/milo/sounds/23722/
- "chains.wav" by mshahen (CC-BY 4.0), https://freesound.org/people/mshahen/sounds/267543/
- "Sukhapha anchor chain.wav" by phonoflora (CC-BY 4.0), https://freesound.org/people/phonoflora/sounds/201169/
- "big_metal_unlock_and_slam.wav" by simpsi (CC-BY 3.0), https://freesound.org/people/simpsi/sounds/175663/
- "Metal clangs_1.wav" by snapssound (CC-BY 4.0), https://freesound.org/people/snapssound/sounds/528117/
- "Thick Gurgling Water Drain" by Tomlija (CC-BY 3.0), https://freesound.org/people/Tomlija/sounds/173411/
- "Rail Cars Slam Hard and Couple Together Air Released" by WeenyBeany (CC-BY 4.0), https://freesound.org/people/WeenyBeany/sounds/750751/
- "Satama, venesatama, vantit kolisevat tuulessa / Harbour, marina, shrouds clattering in the wind", "Sumusireeni, laiva / Big boat in the harbour, foghorn signal at some distance 3x, siren", "Tykki, laukaus ja kaiku / Big gun, cannon, 155 mm, shot, gunshot 2 x, a long, hefty echo", "Tykki, laukaus / Big gun, cannon, 76 mm, single shots, gunshots", "Tykit, tykistö ampuu, tykistöammunta / Artillery firing further away, cannons shooting at the front, echoing gunshots, mix", "Tykki, vanha, laukaus / An old gun, cannon shooting, two echoing gunshots, Obuhff, a Russian cannon, 305 mm, a 1911-1915 model", "Ovi, raskas metalliovi kiinni, kaiku / A heavy metal door shuts, echo, low creak, squeak, door slams and lock clicks, a processed sound", "Ovi, raskas metalliovi kiinni, kaiku / A heavy metal door shuts, echo, creak, squeak, door slams, a processed sound" and "Kalastusvene, ajoa / Fishing boat running, wooden, 1-cylinder Wickström marine engine. Start and run, rec near the motor." by YleArkisto (CC-BY 4.0), https://freesound.org/people/YleArkisto/sounds/248286/ ; https://freesound.org/people/YleArkisto/sounds/325542/ ; https://freesound.org/people/YleArkisto/sounds/332934/ ; https://freesound.org/people/YleArkisto/sounds/332935/ ; https://freesound.org/people/YleArkisto/sounds/258204/ ; https://freesound.org/people/YleArkisto/sounds/258203/ ; https://freesound.org/people/YleArkisto/sounds/268233/ ; https://freesound.org/people/YleArkisto/sounds/268232/ ; https://freesound.org/people/YleArkisto/sounds/289689/
- "Fighting Game grunts - young female.wav" by AderuMoro (CC-BY 4.0), https://freesound.org/people/AderuMoro/sounds/213295/ (the women among the rebels)
- "Terrified Screams - young lady" by AderuMoro (CC-BY 3.0), https://freesound.org/people/AderuMoro/sounds/264918/ (townspeople)
- "train_breaking_outside.WAV" by Anton (CC-BY 3.0), https://freesound.org/people/Anton/sounds/23641/ (the train's brakes)
- "High_Effort_1 / 2 / 3", "Pain_Grunt_2 / 6 / 9 / 11", "Growl_3 / 4" and "Dying_1_VideoGameMaleVoice" by C.E.Bailey (CC-BY 4.0), https://freesound.org/people/C.E.Bailey/sounds/879703/ and the sounds 879704 to 879735 of the same author (Colonel Kreutz's voice)
- "boo 01.wav" by Corsica_S (CC-BY 3.0), https://freesound.org/people/Corsica_S/sounds/336997/ (the ring round a duel)
- "K183.wav" by doubletrigger (CC-BY 3.0), https://freesound.org/people/doubletrigger/sounds/112379/ (the armoured train)
- "woman fighting.wav" by drotzruhn (CC-BY 4.0), https://freesound.org/people/drotzruhn/sounds/405328/ (Warden Marr's voice)
- "RunningPast.wav" by edwar64896 (CC-BY 3.0), https://freesound.org/people/edwar64896/sounds/250940/ (running crowds)
- "steam train horn 02" by eliasheuninck (CC-BY 3.0), https://freesound.org/people/eliasheuninck/sounds/170848/ (the train's whistle)
- "CHAIN_DOOR_SQUEAK_OPEN_001.wav" by JoelAudio (CC-BY 3.0), https://freesound.org/people/JoelAudio/sounds/135448/ (the big gate)
- "Nikon FM Shutter 125 Crank and Shot 2" by joshuaempyre (CC-BY 3.0), https://freesound.org/people/joshuaempyre/sounds/396090/ (photo mode)
- "warcry.wav" by JPolito (CC-BY 3.0), https://freesound.org/people/JPolito/sounds/144337/ (Brask's roar)
- "steam train 02.wav" by klankbeeld (CC-BY 3.0), https://freesound.org/people/klankbeeld/sounds/174203/ (the train setting off)
- "big-gate-close.wav" by newagesoup (CC-BY 3.0), https://freesound.org/people/newagesoup/sounds/339369/ (the big gate)
- "old clock.wav" by Sempoo (CC-BY 3.0), https://freesound.org/people/Sempoo/sounds/380760/ (the countdown)
- "Group of people - Screaming Yeaaaah - Outside - 02 / 03 / 04 / 06.wav" by Sirderf (CC-BY 3.0), https://freesound.org/people/Sirderf/sounds/332316/, 332314, 332315 and 332318 (rebels)
- "splashing footsteps.mp3" and "splashing footsteps1.mp3" by soundmary (CC-BY 3.0), https://freesound.org/people/soundmary/sounds/194993/ ; https://freesound.org/people/soundmary/sounds/194991/ (steps in the rain)
- "scream_group_women.aif" by thanvannispen (CC-BY 3.0), https://freesound.org/people/thanvannispen/sounds/30279/ (townspeople)
- "Warcry Yarghh! - British Male" by theuncertainman (CC-BY 3.0), https://freesound.org/people/theuncertainman/sounds/402645/ (Skarn's roar)
- "small crowd yelling 'YEAH'.wav" and "small crowd cheering and clapping.wav" by Tomlija (CC-BY 3.0), https://freesound.org/people/Tomlija/sounds/99636/ ; https://freesound.org/people/Tomlija/sounds/99634/ (the ring and the townspeople)
- "crowdbooing_01.wav" and "rowdy crowd.wav" by xtrgamr (CC-BY 3.0), https://freesound.org/people/xtrgamr/sounds/239595/ ; https://freesound.org/people/xtrgamr/sounds/243798/ (the ring round a duel)
- "MedievalArmyMarchingAndChanting.mp3" by Yap_Audio_Production (CC-BY 3.0), https://freesound.org/people/Yap_Audio_Production/sounds/218999/ (marching columns)
- "steel_doors.mp3" by zaphodikus (CC-BY 3.0), https://freesound.org/people/zaphodikus/sounds/342989/ (the big gate)
- "lightning_strike.wav" by artifact (CC-BY 3.0), https://freesound.org/people/artifact/sounds/29675/ (arc_big 1)
- "MXHX+JM Montcel, France - Avalanche" by georgescastagne (CC-BY 3.0), https://archive.org/details/aporee_57832_66202 (avalanche, snow_slide 1/2)
- "JacobsLadderSingle2.flac" by Halleck (CC-BY 3.0), https://freesound.org/people/Halleck/sounds/19487/ (arc 2/4/6)
- "Running, Snow, A.wav" by InspectorJ (www.jshaw.co.uk) of Freesound.org (CC-BY 3.0), https://freesound.org/people/InspectorJ/sounds/421022/ (step_snow_run 1/2/3/4/5)
- "snow_5.wav" by iujhu (CC-BY 3.0), https://freesound.org/people/iujhu/sounds/269847/ (step_snow 1)
- "snow_6.wav" by iujhu (CC-BY 3.0), https://freesound.org/people/iujhu/sounds/269855/ (step_snow 2)
- "snow_9.wav" by iujhu (CC-BY 3.0), https://freesound.org/people/iujhu/sounds/269856/ (step_snow 3)
- "snow_24.wav" by iujhu (CC-BY 3.0), https://freesound.org/people/iujhu/sounds/269860/ (step_snow 4)
- "snow_22.wav" by iujhu (CC-BY 3.0), https://freesound.org/people/iujhu/sounds/269864/ (step_snow 5)
- "Falling logs 01" by Jagadamba (CC-BY 3.0), https://freesound.org/people/Jagadamba/sounds/258042/ (logs_roll 1)
- "Thunderstrikes very close.wav" by jus (CC-BY 3.0), https://freesound.org/people/jus/sounds/75721/ (arc_big 3)
- "Crack and Stress.wav" by JustinBW (CC-BY 3.0), https://freesound.org/people/JustinBW/sounds/70112/ (ice_break 2)
- "Arc Welding.wav" by kev_durr (CC-BY 3.0), https://freesound.org/people/kev_durr/sounds/396511/ (arc_loop)
- "WWS Signalbell.ogg" by Work With Sounds / Konrad Gutkowski (CC-BY 4.0), https://commons.wikimedia.org/wiki/File:WWS_Signalbell.ogg (station_bell)
- "WWS Crankwheel.ogg" by Work With Sounds / Konrad Gutkowski (CC-BY 4.0), https://commons.wikimedia.org/wiki/File:WWS_Crankwheel.ogg (sluice_open)
- "WWS Hydropowerplant.ogg" by Work With Sounds / Technical Museum of Slovenia (CC-BY 4.0), https://commons.wikimedia.org/wiki/File:WWS_Hydropowerplant.ogg (turbine_loop)
- "WWS Hoist.ogg" by Work With Sounds / Torsten Nilsson (CC-BY 4.0), https://commons.wikimedia.org/wiki/File:WWS_Hoist.ogg (cable_car_loop, cable_car_stop)

**CC0 sound effects** by qubodup, Independent.nu, rubberduck, Still North Media (Ben Jaszczak & Brian
Nelson), Jan Schupke, EmoPreben, thebardofblasphemy, wolfwoot, Joth, untamedpixels, lentikula, artisticdude,
Eldritch Grim, aquinn, Fantozzi, Kenney, StarNinjas, HaelDB, the Free Firearm Sound Library team (Ben
Jaszczak, Brian Nelson, Kevin Heras, Matthew Nanney), Kresiek The Furry (XeonFolf), WuxiaScrub and Tsorthan
Grove, all from https://opengameart.org, and by Sheyvan, unfa, Seidolon, Iamgiorgio, strongbot, magnuswaker,
CleytonKauffman, BMacZero, kyles, SamsterBirdies, OwlishMedia, frosty ham, decadylan, TheLittleCrow, xkeril,
dersinnsspace, PKCubed, v23, FillMat, AuraVoice, Garuda1982, Sadiquecat, Vrymaa, Wigglesworth, MWsfx,
Rudmer_Rotteveel, martian, MrFossy, ale-batec, slamaxu, craigsmith, Evan Cruder, felix.blume, ShangusBurger,
SpaceJoe, BenjaminNelan, bmacphail, brandondelehoy, courtneyeck, Daphne_in_Wonderland, Department64,
EricsSoundschmiede, eyesonlegs, florianreichelt, I.fekry, IENBA, iwanPlays, JesterWhoo, jmdh, kermite607,
kingsrow, leonelmail, loganzsound, mincedbeats, MTJohnson, Nox_Sound, rsellick, saturdaysoundguy,
SoundDesignForYou, speedygonzo, sturmankin, thebondman, trijohnstone, FlaxGod, gmsmith1918, GreatNate98,
greenlinker, lolamadeus, MaddieCooper, minituffy, mrickey13, neilsher, NinjaSharkStudios, ProductionNow,
sound_and_fury, Valerie-Vivegnis, Vinni_R, aoristos, 15GPanskaBokstefflova_Nicola, 17nflores2,
7of9Designs, Alex_hears_things, AugustSandberg, Bandslam33, C-V, CHallSmith, C_Sander, Dredile,
FocusBay, GryffDavid, Hano_van_Dalen, JackMenhorn, Laughingfish78, Profispiesser, Robo9418,
Sonic-ranger, Stefan021, Tim_Verberne, Volonda, Walking.With.Microphones, betchkal, birdswkaren, breiti,
bruno.auzet, elonen, j1987, jdr3productions, jedg, klangfabrik, ldezem, mael46, oscaraudiogeek, pwausc1,
serøutōnin--deprivəd, sit_walk, tonalt, wolfdoctor, 13FPanska_Mokrolusky_Tomas, 1urker, Canardo55,
NIkhill Kumar, Nic3_one, Pfannkuchn, RealSquink, Rmutt, RutgerMuller, Urkki69, achats57, actioncircus,
belanhud, deleted_user_229898, genel, genghisattenborough, gokalp_gonen, hinchinbrook, klakmart, morosopher,
schneidi67, soundskeep, tbsounddesigns, tierrafilm, tosha73, yurkobb, Adam_N, akennedybrewer, ani_music,
BaggoNotes, benjaminharveydesign, bertiehs, celadon_noise, cognito perceptu, gpag1, Halgrimm, Heigh-hoo,
JohnsonBrandEditing, Reitanna, Rhulk, ShadowFlayer, SnowFightStudios, Sojan, tcrocker68, Volvion,
WelvynZPorterSamples, Yin_Yang_Jake007, AslakHostaker, Aurelon, dADDoiT, obhas and timbreknight from https://freesound.org and https://opengameart.org (many of the
last ones by way of the FSD50K collection, https://zenodo.org/records/4060432), plus drum and timpani hits from Versilian Studios' VSCO 2 Community Edition. The pigeons are
from the USC Cinema / Sunset Editorial Collection, https://archive.org/details/Red_Library_Animals_Birds, and so are Chief
Engineer Strahl's voice and many effects of the Kessel Dam (arcs, logs, ice, the sluice; digitised by Craig Smith). More of its
sounds come from the Designer's Choice collection by Nicholas A. Judy.

**Public domain:** the falls, wires, transformers, lake ice and the cableway station of the Kessel Dam are field recordings of the
radio aporee collection (https://archive.org/details/radio-aporee-maps) by abyssence, Justin Bennett, Lucien Geissler, Maciej Janasik,
Matt Todd, mike, Peter Cusack, Pierrot Desperes and ymurayama; its wind, ravens and crows were recorded by David Restivo and Jacob Job
for the U.S. National Park Service. The loudspeaker broadcasts use the LibriVox reading of Virgil's *Aeneid* (in Latin) by
Malone, https://archive.org/details/aeneidis_libri_xii_dm_librivox, played through a loudspeaker filter.

Every sound is a real recording or a piece by a human composer; nothing is AI-generated or synthesized.
The sounds were trimmed, mixed down to mono, normalized and in some cases pitch-shifted, filtered, layered
or looped. The battle ambience, the bullet whizz, the statue creak and crash and the city night ambience are
our own mixes of the recordings above. The complete list with source links, licenses and the changes we
made is in [`assets/sfx/CREDITS.md`](assets/sfx/CREDITS.md).

**Trailers:** music of the current trailer: 'Vanguard' by Scott Buckley - released under CC-BY 4.0.
www.scottbuckley.com.au. Music "Nerves" (the second trailer) and "Five Armies" (the first) Kevin MacLeod
(incompetech.com), licensed under Creative Commons: By Attribution 4.0 License,
http://creativecommons.org/licenses/by/4.0/. Taiko hit "taiko1.aif" (the first trailer) by
whatsanickname4u (https://freesound.org/s/95624/), CC-BY 3.0. The other trailer sounds are CC0 (Versilian
Studios VSCO 2 CE and freesound.org); the fonts Bebas Neue and Oswald are under the SIL Open Font License.
Details in [`trailer/audio/CREDITS.md`](trailer/audio/CREDITS.md).

License texts: https://creativecommons.org/licenses/by/3.0/ and https://creativecommons.org/licenses/by/4.0/
