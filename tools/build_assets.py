#!/usr/bin/env python3
"""Generates every model and texture of the game.

    python3 tools/build_assets.py            # everything
    python3 tools/build_assets.py hero       # only models whose name contains "hero"
    python3 tools/build_assets.py people     # every character and the soldiers' severed parts, but no props
    python3 tools/build_assets.py props      # only the props / buildings
    python3 tools/build_assets.py field      # only the machine-gun nest and training yard props
    python3 tools/build_assets.py harbour    # only the ships and the docks of the harbour stage
    python3 tools/build_assets.py dam        # only the dam, the bridges, the village and the works of the Kessel Dam stage
                                             # (the mountains round it: tools/gen_mountains.py)
    python3 tools/build_assets.py textures   # only the textures
    python3 tools/build_assets.py gore       # only the soldiers' severed parts (any soldier model rebuilds them too)

Outputs:
    assets/models/*.glb          characters (skinned + animated) and props
    assets/models/gore.glb       the soldiers' severed parts and wound caps (tools/gen_gore.py)
    assets/textures/*.png        ground, posters, graffiti, flags, UI icons, the characters' material classes
    scripts/data/asset_meta.gd   animation lengths, hit timings and collision boxes for the game code
    tools/cache/*.json           the same data, so a partial rebuild keeps the other entries
"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

os.environ.setdefault("OMP_NUM_THREADS", "1")   # one model per core instead
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gen_cavalry as H  # noqa: E402
import gen_characters as C  # noqa: E402
import gen_characters_extra as X  # noqa: E402
import gen_companies as G  # noqa: E402
import gen_recruits as N  # noqa: E402
import gen_halina as W  # noqa: E402
import gen_nobody as Y  # noqa: E402
import gen_august as Q  # noqa: E402
import gen_runa as U  # noqa: E402
import gen_radek as K  # noqa: E402
import gen_roster as V  # noqa: E402
import gen_skarn as Z  # noqa: E402
import gen_strahl as L  # noqa: E402
import footwork  # noqa: E402
import gen_textures as T  # noqa: E402
import glb  # noqa: E402
from glb import write_character  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS = os.path.join(ROOT, "assets", "models")
CACHE = os.path.join(ROOT, "tools", "cache")
META_GD = os.path.join(ROOT, "scripts", "data", "asset_meta.gd")
TEXTURES = os.path.join(ROOT, "assets", "textures")


def characters():
    return {
        "hero": (C.build_hero, C.hero_anims),
        "soldier": (C.build_soldier, lambda: C.soldier_anims("rifle")),
        # the same rank and file in other sizes and kit: greatcoat and blanket roll, wireless set and side cap, storm trooper
        "soldier_b": (lambda: C.build_soldier(1), lambda: C.soldier_anims("rifle")),
        "soldier_c": (lambda: C.build_soldier(2), lambda: C.soldier_anims("rifle")),
        "soldier_d": (lambda: C.build_soldier(3), lambda: C.soldier_anims("rifle")),
        # and the troop every map has of its own: works guards, warders, propaganda company, marines, mountain guard, Iron Guard
        # (tools/gen_companies.py, scripts/data/uniforms.gd)
        **{n: (build, lambda: C.soldier_anims("rifle")) for n, build in G.TROOPS.items()},
        "shield_trooper": (C.build_shield_trooper, lambda: C.soldier_anims("shield")),
        "officer": (C.build_officer, lambda: C.soldier_anims("saber")),
        "general": (C.build_general, C.boss_anims),
        "rebel_a": (lambda: C.build_rebel(0), lambda: C.soldier_anims("rifle")),
        "rebel_b": (lambda: C.build_rebel(1), lambda: C.soldier_anims("rifle")),
        "tomas": (C.build_tomas, C.tomas_anims),
        "flamer": (C.build_flamer, C.flamer_anims),
        "sniper": (C.build_sniper, lambda: C.soldier_anims("rifle")),
        "prisoner_a": (lambda: C.build_prisoner(0), lambda: C.prisoner_anims() + [C.pull_anim()]),
        "prisoner_b": (lambda: C.build_prisoner(1), lambda: C.prisoner_anims() + [C.pull_anim()]),
        "civilian_a": (lambda: C.build_civilian(0), C.civilian_anims),
        "civilian_b": (lambda: C.build_civilian(1), C.civilian_anims),
        "civilian_c": (lambda: C.build_civilian(2), C.civilian_anims),
        # guard dog, riot police, the duelist and foundry workers (tools/gen_characters_extra.py)
        "dog": (X.build_dog, X.dog_anims),
        "riot_police": (X.build_riot_police, X.riot_anims),
        "duelist": (X.build_duelist, X.duelist_anims),
        "worker_a": (lambda: X.build_worker(0), C.civilian_anims),
        "worker_b": (lambda: X.build_worker(1), C.civilian_anims),
        # the same workers as district militia: a pipe wrench / furnace bar and the riot police's one-handed swings
        "militia_a": (lambda: X.build_worker(0, armed=True), X.riot_anims),
        "militia_b": (lambda: X.build_worker(1, armed=True), X.riot_anims),
        "vesna": (V.build_vesna, V.vesna_anims),
        "brask": (V.build_brask, V.brask_anims),
        "warden": (V.build_warden, V.warden_anims),
        "kreutz": (V.build_kreutz, V.kreutz_anims),
        # Commodore Jorund Skarn with his ship's anchor (tools/gen_skarn.py)
        "commodore": (Z.build_skarn, Z.skarn_anims),
        # Chief Engineer Viktor Strahl of the Kessel Dam with his lance and the coils on his back (tools/gen_strahl.py, moves_strahl.py)
        "strahl": (L.build_strahl, L.strahl_anims),
        # Ivo the Deserter, the grenadier and the machine gunner (tools/gen_recruits.py)
        "ivo": (N.build_ivo, N.ivo_anims),
        "grenadier": (N.build_grenadier, N.grenadier_anims),
        "mg_gunner": (N.build_mg_gunner, N.mg_gunner_anims),
        # Halina "the Wall", her shield in flight and the comrades of her Shield Wall (tools/gen_halina.py)
        "halina": (W.build_halina, W.halina_anims),
        "thrown_shield": (W.build_thrown_shield, W.thrown_shield_anims),
        "rebel_shield_a": (lambda: W.build_shield_rebel(0), W.shield_rebel_anims),
        "rebel_shield_b": (lambda: W.build_shield_rebel(1), W.shield_rebel_anims),
        # No. 307, "the Nobody", and the red cloths of those who mutiny with him (tools/gen_nobody.py)
        "nobody": (Y.build_nobody, Y.nobody_anims),
        "red_cloth": (Y.build_red_cloth, Y.red_cloth_anims),
        # August Brand, "the Fire Chief", with his water tank and hose (tools/gen_august.py)
        "august": (Q.build_august, Q.august_anims),
        # Runa Lind, "the Owl", in her cloak of feathers (tools/gen_runa.py)
        "runa": (U.build_runa, U.runa_anims),
        # Radek Wolny, "the Houndmaster", with his chain; his dog Nine, and the dogs of the pack (tools/gen_radek.py)
        "radek": (K.build_radek, K.radek_anims),
        "nine": (K.build_nine, K.nine_anims),
        "pack_dog": (K.build_pack_dog, K.nine_anims),
        # the police horse, and the mounted policeman on it as one model (tools/gen_cavalry.py)
        "horse": (H.build_horse, H.horse_anims),
        "mounted_police": (H.build_mounted_police, H.mounted_anims),
    }


def build_character(name):
    """Writes one character's GLB: (name, its animation timings, triangles)."""
    build, anims = characters()[name]
    sk, geo = build()
    m = write_character(os.path.join(MODELS, f"{name}.glb"), sk, geo, footwork.from_game(name, anims()))
    return name, m, sum(len(a[0]) for a in geo.arrays().values()) // 3


def build_gore(troop):
    """The severed parts of every soldier model, in one file, or those of one map's own troop: (None, None, triangles per model)."""
    import gen_gore as GG
    if troop:
        tris = GG.write({troop: characters()[troop][0]()}, GG.OUT.replace(".glb", "_%s.glb" % troop))
    else:
        tris = GG.write({n: characters()[n][0]() for n in GG.MODELS})
    return None, None, {n: sum(t.values()) for n, t in tris.items()}


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else ""
    os.makedirs(MODELS, exist_ok=True)
    os.makedirs(CACHE, exist_ok=True)
    meta_path = os.path.join(CACHE, "anim_meta.json")
    meta = json.load(open(meta_path)) if os.path.exists(meta_path) else {}

    if not only or only == "textures":
        T.write_world_textures(TEXTURES)
        import gen_detail_textures as D
        D.write_classes(TEXTURES)
        import gen_character_shading as CS
        CS.write_detail(TEXTURES)
        CS.write_classes(TEXTURES)
        print("textures ->", TEXTURES)

    import gen_gore as GG
    names = [n for n in characters() if any(o in n for o in only.split(",")) or only == "people"]   # "halina,vesna": both
    if names:  # the material classes follow the palette (tools/gen_character_shading.py)
        import gen_character_shading as CS
        CS.write_classes(TEXTURES)
    with ProcessPoolExecutor(max_workers=int(os.environ.get("BUILD_JOBS") or os.cpu_count())) as pool:
        jobs = [pool.submit(build_character, n) for n in names]
        if only == "gore" or any(n in GG.MODELS for n in names):
            jobs.insert(0, pool.submit(build_gore, None))
        jobs += [pool.submit(build_gore, n) for n in GG.TROOPS if only == "gore" or n in names]
        for job in jobs:
            name, m, tri = job.result()
            if name is None:
                print("gore:", tri, "tris", flush=True)
            else:
                meta[name] = m
                print(f"{name}: {tri} tris, {len(m)} anims", flush=True)

    if "commodore" in names:  # his anchor by itself, for the entrance (tools/gen_skarn.py)
        glb.write_static(os.path.join(MODELS, "skarn_anchor.glb"), Z.anchor_prop())

    for name, tex in (("flag_rebel", T.flag_rebel()), ("flag_regime", T.flag_regime())):
        if only and only not in name:
            continue
        sk, geo, anims = C.build_flag(name)
        write_character(os.path.join(MODELS, f"{name}.glb"), sk, geo, anims, textures={"flag": T.png_bytes(tex)},
                        shade=False)
        print(name)

    props_path = os.path.join(CACHE, "props_meta.json")
    if not only or only in ("props", "prop", "field", "harbour", "dam"):
        import gen_props as P
        if only == "field":  # just the machine-gun nest, the training yard and the pickups (gen_field, gen_pickups)
            import gen_field as F
            import gen_pickups as K
            P.OUT = MODELS
            F.build_all()
            K.build_all()
        elif only == "harbour":  # the ships and the docks (gen_ships, gen_harbour)
            import gen_harbour as B
            B.build_all(MODELS, P.collide)
        elif only == "dam":  # the Kessel Dam (gen_dam) and its village (gen_alpine)
            import gen_alpine
            import gen_dam
            gen_dam.build_all(MODELS, P.collide)
            gen_alpine.build_all(MODELS, P.collide)
        if only in ("field", "harbour", "dam"):
            P.META = dict(json.load(open(props_path)) if os.path.exists(props_path) else {}, **P.META)
        else:
            P.build_all(MODELS)
        with open(props_path, "w") as f:
            json.dump(P.META, f, indent=1, sort_keys=True)
        import gen_detail_textures as D  # the palette -> surface detail map follows the palette
        D.write_classes(TEXTURES)

    with open(meta_path, "w") as f:
        json.dump(meta, f, indent=1, sort_keys=True)
    props = json.load(open(props_path)) if os.path.exists(props_path) else {}
    write_meta_gd(meta, props)


def write_meta_gd(anims, props):
    """Expose animation timings and prop collision boxes to GDScript."""
    os.makedirs(os.path.dirname(META_GD), exist_ok=True)
    with open(META_GD, "w") as f:
        f.write("# Generated by tools/build_assets.py - do not edit by hand.\n")
        f.write("class_name AssetMeta\n\n")
        f.write("## Animation length / hit timings per model and animation.\n")
        f.write("const ANIMS := " + json.dumps(anims, sort_keys=True) + "\n\n")
        f.write("## Collision boxes (center c, size s) per prop model.\n")
        f.write("const PROPS := " + json.dumps(props, sort_keys=True) + "\n\n")
        slots, shades = outfit_meta()
        f.write("## The models' palette textures: one PALETTE_CELL x PALETTE_CELL pixel block per colour, PALETTE_COLS\n"
                "## colours to a row (colour i at column i % PALETTE_COLS, row i / PALETTE_COLS).\n")
        f.write(f"const PALETTE_CELL := {glb.PAL_CELL}\n")
        f.write(f"const PALETTE_COLS := {glb.PAL_COLS}\n\n")
        f.write("## Alternate outfits: per fighter the palette index of each recolourable garment slot (main: the\n"
                "## largest garment, second: trousers / shirt, accent: scarf, sash or armband). Each holds the\n"
                "## default colour; paint a new colour into that cell of the fighter's palette texture.\n")
        f.write("const OUTFIT_SLOTS := " + json.dumps(slots, sort_keys=True) + "\n")
        f.write("## The slots' shades (folds, trims, worn patches): [palette index, r, g, b] with r, g, b the shade's\n"
                "## colour over the slot's default colour per channel; paint them as the slot's new colour times\n"
                "## these factors.\n")
        f.write("const OUTFIT_SHADES := " + json.dumps(shades, sort_keys=True) + "\n")


def outfit_meta():
    """OUTFIT_SLOTS and OUTFIT_SHADES (see write_meta_gd) from glb.OUTFITS."""
    slots, shades = {}, {}
    for fid, fs in glb.OUTFITS.items():
        slots[fid], shades[fid] = {}, {}
        for slot, (base, sh) in fs.items():
            slots[fid][slot] = glb.PAL_INDEX[f"{fid}_{slot}"]
            b = glb.PALETTE[base]
            shades[fid][slot] = [[glb.PAL_INDEX[f"{fid}_{slot}_{suf}"]] +
                                 [round(c / max(bc, 1), 3) for c, bc in zip(glb.PALETTE[src], b)]
                                 for suf, src in sh]
    return slots, shades


if __name__ == "__main__":
    main()
