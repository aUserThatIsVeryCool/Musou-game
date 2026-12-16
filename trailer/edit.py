"""The edit of the trailer: which shot plays when, the title cards, the music and the sound hits.
Read by build_trailer.py. All times are trailer seconds; the cuts sit on the beats of the music
("Five Armies" by Kevin MacLeod: bars of about 3.17 s in the first part, 2.1 s in the second).

Act 1  (0 - 14.2)   Kaldor under the Directorate: the city, the Iron Guard, the prison.
Act 2  (14.2 - 42)  The fighters and the uprising, cut on the bars, then on half bars; the aftermath.
Act 3  (42.2 - 78)  The four generals of the Directorate, the Fury attacks, the statue falls.
Close  (78 - 88.5)  Logo on the last chord, credits.
"""
import titles

FPS = 30
GAME_DB_DEFAULT = -11.5     # the game's own sound sits under the music...


def _timeline(items, end):
    """[(start, segment), ...] + end time -> segments with durations."""
    out = []
    for i, (t, seg) in enumerate(items):
        nxt = items[i + 1][0] if i + 1 < len(items) else end
        seg = dict(seg)
        seg["dur"] = (round(nxt * FPS) - round(t * FPS)) / FPS     # whole frames, so the cuts never drift
        out.append(seg)
    return out


def clip(take, shot, at=0.0, **kw):
    return dict(kind="clip", take=take, shot=shot, at=at, **kw)


def black(**kw):
    return dict(kind="black", **kw)


END = 88.5
SEGMENTS = _timeline([
    # --- act 1: the city under the Directorate (music: the opening stabs) ---------------------------
    (0.00, clip("kaldor", "intro", 0.4, fade_in=1.6, label="open")),
    (5.00, clip("kaldor", "army", 0.3)),                 # the Iron Guard marches on one woman
    (8.05, clip("prison", "prison", 0.4, gamma=1.12)),
    (11.08, clip("prison", "spotted", 0.6, gamma=1.08)),
    # --- act 2: the fighters (the full orchestra comes in at 14.24) ---------------------------------
    (14.24, clip("camp", "reveal", 0.55, flash=0.35, label="rise")),
    (17.45, clip("kaldor", "plaza_fight", 0.9)),
    (20.58, clip("foundry", "tomas_fight", 0.7)),
    (23.95, clip("prison", "vesna_fight", 0.75, gamma=1.08)),
    (27.38, clip("kaldor", "tower", 0.35, label="tower")),
    # half bars
    (30.57, clip("radio", "molotov", 1.3)),
    (32.14, clip("radio", "dynamite", 1.0)),
    (33.70, clip("kaldor", "mortars", 1.6)),
    (35.28, clip("kaldor", "finisher", "kill-0.35", label="finisher")),   # an officer's head, in slow motion
    (36.87, clip("foundry", "tomas_fury", 2.55)),   # the last blast, past the gantry
    (38.45, clip("kaldor", "apc", 1.2)),
    # the music breathes out: the plaza afterwards, the hero alone among the dead
    (40.03, clip("kaldor", "aftermath", 1.0, fade_in=0.35, fade_out=0.3, label="gap")),
    # --- act 3: the generals (the music comes back on a downbeat) ----------------------------------
    (42.20, clip("foundry", "brask", 0.6, label="brask")),
    (44.26, clip("foundry", "brask_fight", 0.6)),
    (46.41, clip("prison", "marr", -0.1, crop=1.3, zoom=1.05, gamma=1.2, label="marr")),
    (48.52, clip("prison", "marr_fight", 0.6, gamma=1.15)),
    (50.63, clip("radio", "kreutz", 0.6, label="kreutz")),
    (52.75, clip("radio", "kreutz_fight", 0.6)),
    (54.84, clip("prison", "cells", 1.0, gamma=1.15)),   # the prisoners break out
    (56.94, clip("kaldor", "vorn", 0.4, label="vorn")),
    (59.04, clip("kaldor", "vorn_fight", 1.2)),
    (61.15, clip("prison", "vesna_fury", 0.5, gamma=1.08)),
    (63.26, clip("kaldor", "plaza_fury", 0.4)),
    # the statue of Vorn comes down at sunrise
    (65.40, clip("kaldor", "ending", 2.6, label="ending")),
    (67.47, clip("kaldor", "ending", 7.0)),
    (69.57, clip("kaldor", "ending", 9.1, label="fall", game_db=0)),
    (71.68, clip("kaldor", "ending", 12.3, label="cheer")),
    # --- close ---------------------------------------------------------------------------------------
    (77.96, black(label="logo")),
    (84.00, black(label="credits")),
], END)

GAME_DB = [                 # ...except where it tells the story
    ("open", "open+5", -6.0),           # Vorn's broadcast over the city
    ("tower", "tower+3.1", -6.0),
    ("fall", "cheer", -3.0),
    ("cheer", "logo", -9.0),
]

MUSIC = [
    # part one: the opening to the end of the first big phrase
    dict(file="music_3.flac", **{"from": 0.0}, to=41.6, at=0.0, db=0.0, fade_at=40.4, fade=1.2),
    # part two: re-enters on a downbeat (111.6 s in the track) and plays to the final chord
    dict(file="music_3.flac", **{"from": 111.55}, at="brask-0.05", db=0.0, fade_in=0.03,
         fade_at="credits+2.5", fade=2.0),
]

SFX = [
    ("open+9.2", "heartbeat.flac", -9.0),
    (14.24 - 7.9, "riser_2.flac", -9.0),        # gong swell into the orchestra
    ("rise", "impact_1.flac", 0.0),
    (17.45, "impact_3.flac", -5.0),
    (20.58, "metal_hit_1.flac", -4.0),          # the Anvil
    (23.95, "impact_2.flac", -5.0),
    ("tower", "impact_1.flac", -3.0),
    (30.57 - 0.18, "whoosh_1.flac", -9.0),
    (32.14 - 0.18, "whoosh_2.flac", -9.0),
    (33.70 - 0.18, "whoosh_3.flac", -9.0),
    (35.28 - 0.18, "whoosh_1.flac", -9.0),
    (36.87 - 0.18, "whoosh_2.flac", -9.0),
    (38.45 - 0.18, "whoosh_3.flac", -9.0),
    ("gap", "boom_1.flac", -1.0),
    ("brask", "impact_1.flac", -1.0),
    ("marr", "impact_3.flac", -4.0),
    ("kreutz", "impact_3.flac", -4.0),
    ("vorn", "impact_1.flac", -3.0),
    ("fall+0.7", "impact_2.flac", -2.0),        # the statue hits the ground
    ("cheer-0.4", "crowd_roar.flac", -7.0),
    ("logo-7.9", "riser_1.flac", -14.0),        # cymbal swell into the logo
    ("logo", "impact_1.flac", 0.0),
]

NAME = dict(fade_in=0.3, fade_out=0.45)
TITLES = [
    dict(make=lambda: titles.statement(["FOR FOURTEEN YEARS"], sub="the Directorate has ruled Kaldor"),
         at=1.7, dur=3.0),
    dict(make=lambda: titles.statement(["THEY TOOK OUR STREETS"], y=150), at=5.3, dur=2.5),   # above the army
    dict(make=lambda: titles.statement(["THEY FILLED THEIR PRISONS"]), at=8.35, dur=2.5),
    dict(make=lambda: titles.statement(["TONIGHT", "WE TAKE THEM BACK"]), at=11.35, dur=2.75),
    dict(make=lambda: titles.name_card("MARA KADE", "The Red Banner"), at="rise+0.35", dur=2.75, **NAME),
    dict(make=lambda: titles.name_card("TOMAS VARGA", "The Anvil"), at=20.8, dur=2.95, **NAME),
    dict(make=lambda: titles.name_card("VESNA DRAY", "The Wildcat"), at=24.2, dur=2.95, **NAME),
    dict(make=lambda: titles.statement(["THEY WILL SEND", "THEIR BEST"], y=130), at="gap+0.2", dur=1.85,
         fade_in=0.25, fade_out=0.3),
    dict(make=lambda: titles.name_card("OVERSEER BRASK", "Master of the Ironworks", "right"),
         at="brask+0.25", dur=3.7, **NAME),
    dict(make=lambda: titles.name_card("WARDEN ILSE MARR", "Commandant of Blackwater", "right"),
         at="marr+0.25", dur=3.7, **NAME),
    dict(make=lambda: titles.name_card("COLONEL KREUTZ", "Champion of the Iron Guard", "right"),
         at="kreutz+0.25", dur=3.7, **NAME),
    dict(make=lambda: titles.name_card("GRAND MARSHAL VORN", "Ruler of Kaldor", "right"),
         at="vorn+0.25", dur=3.7, **NAME),
    dict(make=lambda: titles.statement(["THE CITY RISES"]), at="cheer+0.9", dur=4.9, fade_in=0.5),
    dict(make=lambda: titles.logo(footer="Made with Godot 4.8"), at="logo", dur=6.04, fade_in=0.04,
         fade_out=0.6),
    dict(make=lambda: titles.credits_card([
        "# MUSIC",
        "“Five Armies” Kevin MacLeod (incompetech.com)",
        "Licensed under Creative Commons: By Attribution 4.0 License",
        "http://creativecommons.org/licenses/by/4.0/",
        "# SOUND",
        "“taiko1.aif” by whatsanickname4u (freesound.org), CC BY 3.0",
        "Versilian Studios VSCO 2 CE and freesound.org recordists (CC0)",
        "In-game sounds and their authors: assets/sfx/CREDITS.md",
        "# TYPE",
        "Bebas Neue, Oswald (SIL Open Font License)",
    ]), at="credits", dur=4.5, fade_in=0.5, fade_out=0.8),
]

POSTER = "finisher+0.62"    # the frame used for the README thumbnail: the slow-motion kill
