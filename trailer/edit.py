"""The edit of the third trailer: the whole game - five stages, nine fighters, five bosses. Read by build_trailer.py.

Music: "Vanguard" by Scott Buckley, 133 1/3 BPM: a beat is 0.45 s and a new section begins every 10.8 s (24 beats).
Its first 114.9 s are used without one quiet section, then its last 55 s; both cuts lie on section starts, where the
harmony closes, so they are not heard. The trailer's clock:

  0.0 -  12.3  They took the city         the deep hit at 1.5
 12.3 -  23.1  ... not its people         the strings begin
 23.1 -  50.1  the five stages            5.4 s each
 50.1 -  58.2  the five who rule          one bar each, Vorn two
 58.2 -  60.9  silence                    one against a thousand
 60.9 -  87.9  THE DROP                   the nine fighters
 87.9 - 104.1  what you do                strongpoints, KOs, Fury
104.1 - 141.9  the climax                 the cruiser, the last blows, the statue; its crash is the last note
141.9 - 145.5  dawn
145.5 - 159.0  the title on the last hits, credits

beat(k) is k beats after the first deep hit; the drop is beat(132)."""
import cards

FPS = 30
MEGABYTES = 88               # GitHub takes files up to 100 MB
GRADE = "eq=contrast=1.04:saturation=1.07:gamma=1.02,vignette=angle=PI/7:mode=forward"
GAME_DB_DEFAULT = -8.0       # the game's own sound sits under the music


def beat(k):
    return 1.5 + 0.45 * k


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


DROP = 132
END_HIT = beat(312)          # 141.9: the climax's last note
TAG = beat(320)              # 145.5: the title
END = 159.0

SEGMENTS = _timeline([
    # --- they took the city -------------------------------------------------------------------------------------------
    (0.0, clip("mara", "ministry", 0.0, gamma=1.08, fade_in=1.6, label="open")),
    (beat(12), clip("mara", "guards", 0.3, gamma=1.14)),
    (beat(18), clip("mara", "wanted", 0.55, gamma=1.06)),
    (beat(24), clip("mara", "people", 0.2, gamma=1.1, label="people")),
    (beat(36), clip("mara", "reveal", 0.6, gamma=1.05, label="reveal")),
    # --- the five stages ------------------------------------------------------------------------------------------------
    (beat(48), clip("tomas", "works", 0.9, label="stage1")),
    (beat(54), clip("tomas", "fire", 0.85, game_db=2.0)),
    (beat(57), clip("tomas", "mortars", 1.2, game_db=2.0)),
    (beat(60), clip("radek", "walls", 0.6, gamma=1.25, label="stage2")),
    (beat(66), clip("radek", "beam", 0.6, gamma=1.14)),
    (beat(69), clip("radek", "cells", 2.1, gamma=1.2)),
    (beat(72), clip("ivo", "boulevard", 0.6, label="stage3")),
    (beat(78), clip("vesna", "cavalry", 1.48)),
    (beat(81), clip("runa", "billboard", 0.8)),
    (beat(84), clip("halina", "cruise", 0.4, label="stage4")),
    (beat(87), clip("halina", "docks", 1.0)),
    (beat(90), clip("halina", "salvo", 0.5, game_db=2.0, label="salvo")),
    (beat(96), clip("mara", "clash", 0.4, gamma=1.14, label="stage5")),
    (beat(102), clip("mara", "free", 0.6, gamma=1.13)),
    # --- the five who rule ----------------------------------------------------------------------------------------------
    (beat(108), clip("tomas", "brask", 0.5, punch=0.07, label="brask")),
    (beat(111), clip("radek", "marr", 0.5, punch=0.07, gamma=1.18, label="marr")),
    (beat(114), clip("ivo", "kreutz", 0.5, punch=0.07, label="kreutz")),
    (beat(117), clip("halina", "skarn", 0.25, punch=0.07, label="skarn")),
    (beat(120), clip("mara", "vorn", 0.5, gamma=1.12, punch=0.07, label="vorn")),
    # --- silence --------------------------------------------------------------------------------------------------------
    (beat(126), clip("mara", "army", 0.2, gamma=1.14, label="silence")),
    # --- the drop: nine fighters ------------------------------------------------------------------------------------------
    (beat(DROP), clip("mara", "charge", 0.3, gamma=1.14, label="drop")),
    (beat(DROP + 8), clip("mara", "whirl", 0.6, gamma=1.14)),
    (beat(144), clip("tomas", "look", 0.6, punch=0.05, label="tomas")),
    (beat(146), clip("tomas", "quake", 1.0)),
    (beat(150), clip("vesna", "look", 0.6, punch=0.05, label="vesna")),
    (beat(152), clip("vesna", "tornado", 0.55)),
    (beat(156), clip("ivo", "look", 0.6, punch=0.05, label="ivo")),
    (beat(158), clip("ivo", "rain", 0.55)),
    (beat(162), clip("august", "look", 0.7, punch=0.05, label="august")),
    (beat(164), clip("august", "water", 0.6)),
    (beat(168), clip("halina", "look", 0.6, punch=0.05, label="halina")),
    (beat(170), clip("halina", "ram", 1.08)),
    (beat(174), clip("nobody", "look", 0.8, punch=0.05, gamma=1.1, label="nobody")),
    (beat(176), clip("nobody", "ranks", 1.75, gamma=1.18)),
    (beat(180), clip("radek", "look", 0.9, punch=0.05, gamma=1.08, label="radek")),
    (beat(182), clip("radek", "chain", 0.6, gamma=1.18)),
    (beat(186), clip("runa", "look", 0.8, punch=0.05, label="runa")),
    (beat(188), clip("runa", "through", 0.5)),
    # --- what you do ----------------------------------------------------------------------------------------------------------
    (beat(192), clip("mara", "play", "thousand-1.75", gamma=1.13, whole=True, label="play")),
    (beat(199), clip("menu", "fighters", 0.25, label="menu")),
    (beat(207), clip("mara", "tower", 1.3, gamma=1.1, label="tower")),
    (beat(212), clip("nobody", "mutiny", 0.6, gamma=1.16, label="fury")),
    (beat(215), clip("radek", "pack", 0.6, gamma=1.16)),
    (beat(218), clip("august", "hydrant", 1.2)),
    (beat(222), clip("halina", "gun", 0.03, label="gun")),
    (beat(225), clip("halina", "hit", 0.2)),
    # --- the climax --------------------------------------------------------------------------------------------------------------
    (beat(228), clip("halina", "blow_up", 0.72, punch=0.05, label="climax")),       # her magazine goes up on the beat
    (beat(234), clip("halina", "sink", 1.6)),
    (beat(240), clip("august", "brask_last", "blow-1.9", label="last1")),
    (beat(246), clip("radek", "marr_last", "bite-0.2", gamma=1.18, label="last2")),      # Nine first ...
    (beat(248), clip("radek", "marr_last", "blow-0.75", gamma=1.18)),                    # ... then he
    (beat(252), clip("ivo", "kreutz_last", "disarm-0.15", label="last3")),
    (beat(254), clip("ivo", "kreutz_last", "shot2-0.85")),                                # over his shoulder, without looking
    (beat(258), clip("halina", "skarn_last", "rim-0.22", label="last4")),
    (beat(260), clip("halina", "skarn_last", "thud-0.15")),
    (beat(264), clip("runa", "officer_last", "blow-1.05")),
    (beat(267), clip("vesna", "rider_last", "hook-0.1")),
    (beat(271), clip("nobody", "officer_last", "blow-0.45", gamma=1.16)),
    (beat(273), clip("tomas", "car_last", "hatch-0.28", game_db=2.0, label="car")),
    (beat(283), clip("mara", "vorn_last", 0.1, gamma=1.1, label="last5")),
    (beat(294), clip("mara", "heave", 0.2, label="statue")),
    (beat(299), clip("mara", "pull", 0.0)),
    (beat(304), clip("mara", "fall", "crash-3.6", label="fall")),      # it lands on the climax's last note
    (beat(314), clip("mara", "dawn", 0.9, label="dawn", fade_out=0.6)),
    # --- close --------------------------------------------------------------------------------------------------------------------
    (TAG, black(label="logo")),
    (TAG + 7.6, black(label="credits")),
], END)

GAME_DB = [
    ("open", "people", -6.0),
    ("brask", "silence", -10.0),     # five roars, one after the other
    ("silence", "drop", -3.0),       # her steps, the wind, somebody's rifle
    ("gun", "last1", -5.0),
    ("fall", "logo", -3.0),
]

MUSIC = [
    dict(file="music_5.flac", **{"from": 0.0}, to=12.3, at=0.0, db=0.0, fade_at=12.27, fade=0.03),
    dict(file="music_5.flac", **{"from": 23.1}, to=114.9, at=12.3, db=0.0, fade_in=0.01, fade_at=104.07, fade=0.03),
    dict(file="music_5.flac", **{"from": 179.7}, at=104.1, db=0.0, fade_in=0.01),
]

SFX = [
    ("open+1.5", "boom_1.flac", -9.0),
    ("stage1", "metal_hit_1.flac", -9.0),
    ("stage2", "metal_hit_1.flac", -9.0),
    ("stage3", "metal_hit_1.flac", -9.0),
    ("stage4", "metal_hit_1.flac", -9.0),
    ("stage5", "metal_hit_1.flac", -9.0),
    ("brask", "impact_2.flac", -6.0),
    ("marr", "impact_2.flac", -6.0),
    ("kreutz", "impact_2.flac", -6.0),
    ("skarn", "impact_2.flac", -6.0),
    ("vorn", "impact_1.flac", -3.0),
    ("silence", "heartbeat.flac", -14.0),         # the music falls silent by itself
    ("drop-1.4", "riser_1.flac", -6.0, 6.6),       # the last moments of a cymbal's swell
    ("drop", "impact_1.flac", -1.0),
    ("tomas-0.12", "whoosh_1.flac", -12.0),
    ("vesna-0.12", "whoosh_2.flac", -12.0),
    ("ivo-0.12", "whoosh_1.flac", -12.0),
    ("august-0.12", "whoosh_2.flac", -12.0),
    ("halina-0.12", "whoosh_1.flac", -12.0),
    ("nobody-0.12", "whoosh_2.flac", -12.0),
    ("radek-0.12", "whoosh_1.flac", -12.0),
    ("runa-0.12", "whoosh_2.flac", -12.0),
    ("climax-2.2", "riser_2.flac", -9.0, 5.73),    # a gong, over the join in the music
    ("climax", "boom_1.flac", -3.0),
    ("fall+3.6", "impact_1.flac", -2.0),
    ("fall+3.7", "crowd_roar.flac", -11.0),
    ("logo", "impact_1.flac", -1.0),
]

C = cards


def _at(label, dur, make, off=0.0):
    return dict(make=make, at=f"{label}+{off}" if off else label, dur=dur)


BAR = 1.35                   # three beats
TITLES = [
    _at("open", 4.6, lambda: C.statement("THEY TOOK THE CITY"), 2.0),
    _at("people", 4.2, lambda: C.statement("NOT ITS PEOPLE"), 0.6),
    _at("stage1", 4.9, lambda: C.stage(1, "THE FOUNDRY", "Ironworks, sunrise"), 0.1),
    _at("stage2", 4.9, lambda: C.stage(2, "BLACKWATER PRISON", "Deep night"), 0.1),
    _at("stage3", 4.9, lambda: C.stage(3, "RADIO KALDOR", "Boulevard of Unity, dusk"), 0.1),
    _at("stage4", 4.9, lambda: C.stage(4, "THE HARBOUR", "Docks of Kaldor, noon"), 0.1),
    _at("stage5", 4.9, lambda: C.stage(5, "THE BATTLE OF KALDOR", "The whole city, dusk to dawn"), 0.1),
    _at("brask", BAR, lambda: C.tyrant("BRASK", "OVERSEER")),
    _at("marr", BAR, lambda: C.tyrant("MARR", "WARDEN")),
    _at("kreutz", BAR, lambda: C.tyrant("KREUTZ", "COLONEL")),
    _at("skarn", BAR, lambda: C.tyrant("SKARN", "COMMODORE")),
    _at("vorn", 2 * BAR, lambda: C.tyrant("VORN", "GRAND MARSHAL")),
    _at("silence", 2.1, lambda: C.whisper("ONE AGAINST A THOUSAND"), 0.5),
    _at("drop", 3.4, lambda: C.fighter("MARA KADE", "The Red Banner"), 1.8),
    _at("tomas", 2.6, lambda: C.fighter("TOMAS VARGA", "The Anvil")),
    _at("vesna", 2.6, lambda: C.fighter("VESNA DRAY", "The Wildcat")),
    _at("ivo", 2.6, lambda: C.fighter("IVO RASZEK", "The Deserter")),
    _at("august", 2.6, lambda: C.fighter("AUGUST BRAND", "The Fire Chief")),
    _at("halina", 2.6, lambda: C.fighter("HALINA MUR", "The Wall")),
    _at("nobody", 2.6, lambda: C.fighter("NO. 307", "The Nobody")),
    _at("radek", 2.6, lambda: C.fighter("RADEK WOLNY", "The Houndmaster")),
    _at("runa", 2.6, lambda: C.fighter("RUNA LIND", "The Owl")),
    _at("play", 2.9, lambda: C.shout("CUT THROUGH HUNDREDS", y=950), 0.1),
    _at("menu", 3.4, lambda: C.shout("NINE WAYS TO FIGHT", y=930, px=76), 0.1),
    _at("tower", 2.1, lambda: C.shout("TAKE BACK THE CITY", y=905), 0.05),
    _at("fury", 4.3, lambda: C.shout("UNLEASH THEIR FURY", y=905), 0.05),
    _at("last1", 4.6, lambda: C.shout("BRING THEM DOWN", y=905), 0.1),
    dict(make=lambda: C.logo("FIVE STAGES.   NINE FIGHTERS.   ONE UPRISING.", "Made with Godot 4.8"), at="logo", dur=7.6),
    dict(make=lambda: C.credits([
        "# MUSIC",
        "'Vanguard' by Scott Buckley - released under CC-BY 4.0. www.scottbuckley.com.au",
        "# SOUND",
        "Versilian Studios VSCO 2 CE and freesound.org recordists (CC0)",
        "In-game sounds and their authors: assets/sfx/CREDITS.md",
        "# TYPE",
        "Oswald (SIL Open Font License)",
    ]), at="credits", dur=5.8),
]

POSTER = "drop+2.4"          # the frame for the README's picture ...


def poster(frame):           # ... and what is drawn on it
    return cards.poster(frame, "TRAILER")
