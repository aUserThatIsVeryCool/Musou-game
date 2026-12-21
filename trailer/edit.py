"""The edit of the second trailer: Ivo Raszek, the new enemies and the outfits.
Read by build_trailer.py. All times are trailer seconds.

Music: "Nerves" by Kevin MacLeod (135 BPM, a bar is 1.778 s; 140 BPM from the drop, a bar is 1.714 s).
The trailer plays the track's quiet opening (0 - 28.45 s of the track), then jumps to the stabs
before its breakdown (95.15 s of the track, which lands on the opening's last downbeat) and plays on
to the end. On the trailer's clock:

Intro      (0 - 28.45)   Ivo's story in two shots, then the training yard and the new enemies.
Stabs      (28.45 - 35.6) The four fighters in new outfits, one stab each.
Breakdown  (35.6 - 41.8) Flank the machine gun.
Riser      (41.8 - 47.1) Ivo draws on his Fury; his name.
Drop       (47.1 - 99.9) The blast, his moves, the cavalry, the other fighters, the bosses, the statue.
Close      (99.9 - 110.4) Logo on the last hit, credits.
"""
import titles

FPS = 30
GAME_DB_DEFAULT = -12.0     # the game's own sound sits under the music...

INTRO_BAR = 60.0 / 135.0 * 4        # 1.778 s
DROP_BAR = 60.0 / 140.0 * 4         # 1.714 s
JUMP = 28.45                        # the trailer time where the track jumps to 95.15 s
DROP = 47.10                        # the drop (113.8 s of the track)
END_HIT = 99.925                    # the track's last hit (166.625 s)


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


def bar(k):
    """The start of bar k of the drop."""
    return round(DROP + k * DROP_BAR, 3)


STAB = INTRO_BAR    # one outfit per stab pair (4 beats)
END = 110.4
SEGMENTS = _timeline([
    # --- intro: the officer who would not fire ---------------------------------------------------------
    (0.00, clip("ivo", "ivo_reveal", 0.0, fade_in=1.8, label="open")),
    (4 * INTRO_BAR, clip("ivo", "army", 0.15)),                     # 7.11: the Iron Guard marches on him
    (8 * INTRO_BAR, clip("yard", "yard_dummy", 0.6, label="yard")),  # 14.22: the training yard
    (10 * INTRO_BAR, clip("ivo", "nest_night", 0.3, gamma=1.12, label="enemies")),   # 17.78
    (12 * INTRO_BAR, clip("ivo", "grenade", 0.5)),                  # 21.33
    (14 * INTRO_BAR, clip("cavalry", "cav_rear", 0.4)),             # 24.89
    # --- stabs: the outfits ------------------------------------------------------------------------------
    (JUMP, clip("mara_o", "pose", 0.6, label="outfits")),
    (JUMP + STAB, clip("tomas_o", "pose", 0.6)),
    (JUMP + 2 * STAB, clip("vesna_o", "pose", 0.6)),
    (JUMP + 3 * STAB, clip("ivo", "ivo_coat", 0.6)),
    # --- breakdown: flank the gun ------------------------------------------------------------------------
    (JUMP + 4 * STAB, clip("ivo", "flank_wide", 0.5, gamma=1.12, label="flank")),   # 35.56
    (38.68, clip("ivo", "flank_kill", "kill-2.6", gamma=1.12, label="execution")),
    # --- riser: the Fury -----------------------------------------------------------------------------------
    (41.775, clip("ivo", "ivo_fury", "fury-3.3", label="riser")),
    # --- drop ----------------------------------------------------------------------------------------------
    (bar(1), clip("ivo", "six_shooter", 0.15, label="drop")),
    (bar(3), clip("ivo", "lancer", 0.0)),
    (bar(5), clip("cavalry", "cav_charge", 0.8)),
    (bar(7), clip("cavalry", "unhorse", "unhorse-0.35")),
    (bar(8), clip("ivo", "grenades", 1.6)),
    (bar(9), clip("mara_o", "fight", 0.4)),
    (bar(11), clip("tomas_o", "fight", 0.4)),
    (bar(13), clip("vesna_o", "fight", 0.4)),
    (bar(15), clip("ivo", "iron_rain", 0.1)),
    (bar(17), clip("foundry", "brask_fight", 3.4)),
    (bar(18), clip("prison", "marr_fight", 1.2, gamma=1.15)),
    (bar(19), clip("radio", "kreutz_fight", 3.0)),
    (bar(20), clip("kaldor", "vorn_fight", 1.6)),
    (bar(21), clip("ivo", "nest_kill", "kill-1.0", gamma=1.12)),
    (bar(22), clip("cavalry", "cav_wheel", 0.8)),
    (bar(24), clip("ivo", "verdict", 0.1)),
    (bar(26), clip("foundry", "tomas_fury", 1.9)),
    (bar(27), clip("prison", "vesna_fury", 0.8, gamma=1.08)),
    # the statue of Vorn comes down at sunrise
    (bar(28), clip("kaldor", "ending", 8.6, label="fall", game_db=-4.0)),
    # --- close ---------------------------------------------------------------------------------------------
    (END_HIT, black(label="logo")),
    (END_HIT + 6.0, black(label="credits")),
], END)

GAME_DB = [                 # ...except where it tells the story
    ("enemies", "enemies+3.5", -7.0),       # the machine gun
    ("flank", "riser", -8.0),               # the breakdown is quiet: the gun and the shot come through
    ("fall", "logo", -6.0),
]

MUSIC = [
    # the opening, up to the downbeat where the track is cut
    dict(file="music_4.flac", **{"from": 0.0}, to=JUMP + 0.02, at=0.0, db=0.0, fade_at=JUMP - 0.03, fade=0.05),
    # the stabs, the breakdown, the riser, the drop and the end
    dict(file="music_4.flac", **{"from": 95.15}, at=JUMP, db=0.0, fade_in=0.02),
]

SFX = [
    ("yard", "metal_hit_1.flac", -9.0),
    ("enemies", "impact_2.flac", -8.0),
    ("outfits", "impact_2.flac", -6.0),
    ("flank", "boom_1.flac", -5.0),
    ("drop", "impact_1.flac", -1.0),
    ("fall+0.7", "impact_2.flac", -3.0),
    ("logo", "impact_1.flac", -2.0),
]

NAME = dict(fade_in=0.3, fade_out=0.45)
TITLES = [
    dict(make=lambda: titles.statement(["HE WAS AN OFFICER", "OF THE IRON GUARD"], sub="Lieutenant Ivo Raszek"),
         at=1.4, dur=4.9),
    dict(make=lambda: titles.statement(["THEY ORDERED HIM", "TO FIRE ON THE STRIKERS"], y=150),
         at=7.5, dur=4.3),
    dict(make=lambda: titles.statement(["MASTER EVERY MOVE"], sub="the training yard"), at="yard+0.3", dur=3.0),
    dict(make=lambda: titles.statement(["FACE NEW ENEMIES"], y=150), at="enemies+0.3", dur=3.0),
    dict(make=lambda: titles.statement(["NEW OUTFITS"], sub="unlocked at levels 10, 20 and 30", y=150),
         at="outfits+0.2", dur=6.6, fade_in=0.2),
    dict(make=lambda: titles.statement(["FLANK THE GUNS"], y=150), at="flank+0.4", dur=2.6),
    dict(make=lambda: titles.statement(["A NEW FIGHTER", "JOINS THE UPRISING"]), at="riser+0.2", dur=2.5,
         fade_in=0.25, fade_out=0.3),
    dict(make=lambda: titles.name_card("IVO RASZEK", "The Deserter"), at="riser+2.9", dur=2.3, **NAME),
    dict(make=lambda: titles.logo(footer="Made with Godot 4.8"), at="logo", dur=6.04, fade_in=0.04,
         fade_out=0.6),
    dict(make=lambda: titles.credits_card([
        "# MUSIC",
        "“Nerves” Kevin MacLeod (incompetech.com)",
        "Licensed under Creative Commons: By Attribution 4.0 License",
        "http://creativecommons.org/licenses/by/4.0/",
        "# SOUND",
        "Versilian Studios VSCO 2 CE and freesound.org recordists (CC0)",
        "In-game sounds and their authors: assets/sfx/CREDITS.md",
        "# TYPE",
        "Bebas Neue, Oswald (SIL Open Font License)",
    ]), at="credits", dur=4.4, fade_in=0.5, fade_out=0.8),
]

POSTER = "drop+1.0"    # the frame used for the README thumbnail: the Six Shooter
