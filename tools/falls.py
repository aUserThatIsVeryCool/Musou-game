#!/usr/bin/env python3
"""How bodies fall: a jointed figure with muscles that give way, hit, thrown and dropped in a physics simulation (MuJoCo, Apache 2.0).

    pip install mujoco
    python3 tools/falls.py            # all falls -> tools/data/falls.npz
    python3 tools/falls.py death_back # only some, the others stay as they are

The results are in the repository, so nobody needs the simulator to build the game. The model builder puts them on the characters
(tools/moves.py, class Fall): it lays them on the ground in their own clothes and lets the weapon lie where it fell.

The figure has the proportions of our skeleton, weighs 80 kg with its kit (a pack on its back; "_flat": without) and stands in the soldiers' stance. Every joint has the range
of a human one and a muscle that pulls towards a pose; `tone` says how strongly. A dying man's muscles let go within a third of a
second, a living one's pull his arms out to break the fall.

A fall is written in the frame the game moves: it throws a body with a speed (`push`, metres a second) that runs out by 16 m/s²; what is
stored is where the body is beyond that.
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_characters as C  # noqa: E402
import glb  # noqa: E402
from glb import mat_to_quat, quat_to_mat, rot_x, rot_y, v3  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "falls.npz")
FPS, STEP = 60, 0.001
GRAVITY = 11.5                               # a little more than in life: the game is a quick one
BRAKE = 16.0                                 # m/s²: how the game's ground stops whoever is thrown (Unit._move)
BONES = ("hips", "spine", "chest", "neck", "head", "upperarm_L", "forearm_L", "hand_L", "upperarm_R", "forearm_R", "hand_R",
         "thigh_L", "shin_L", "foot_L", "thigh_R", "shin_R", "foot_R")

# joint: ranges in degrees about x (+ bends back at the knee, forward at the back), y (twist), z (+ to the left), strength and damping
JOINT = {
    "spine": (((-24, 46), (-30, 30), (-24, 24)), 320, 26), "chest": (((-20, 34), (-30, 30), (-20, 20)), 280, 22),
    "neck": (((-28, 34), (-38, 38), (-24, 24)), 60, 4.0), "head": (((-24, 26), (-34, 34), (-18, 18)), 45, 3.0),
    "upperarm_L": (((-172, 58), (-80, 80), (-24, 158)), 90, 5.0), "upperarm_R": (((-172, 58), (-80, 80), (-158, 24)), 90, 5.0),
    "forearm_L": (((-142, -2), (-70, 70), None), 55, 2.6), "forearm_R": (((-142, -2), (-70, 70), None), 55, 2.6),
    "hand_L": (((-50, 50), None, (-28, 28)), 10, 0.5), "hand_R": (((-50, 50), None, (-28, 28)), 10, 0.5),
    "thigh_L": (((-118, 24), (-36, 36), (-14, 46)), 380, 24), "thigh_R": (((-118, 24), (-36, 36), (-46, 14)), 380, 24),
    "shin_L": (((1, 142), None, None), 260, 14), "shin_R": (((1, 142), None, None), 260, 14),
    "foot_L": (((-30, 46), (-12, 12), (-14, 14)), 110, 4.0), "foot_R": (((-30, 46), (-12, 12), (-14, 14)), 110, 4.0)}


def skeleton():
    return C.make_skeleton(1.0)


def geoms(pack):
    """Bone: [(shape, sizes, place seen from the bone, axis from-to or None, kg)] in metres."""
    g = {
        "hips": [("capsule", 0.108, (0.070, -0.02, 0.0), (-0.070, -0.02, 0.0), 11.5)],
        "spine": [("capsule", 0.108, (0.045, 0.06, 0.0), (-0.045, 0.06, 0.0), 11.0)],
        "chest": [("capsule", 0.118, (0.085, 0.07, 0.0), (-0.085, 0.07, 0.0), 17.0)],
        "neck": [("capsule", 0.055, (0, 0.0, 0), (0, 0.07, 0.005), 1.0)],
        "head": [("sphere", 0.118, (0, 0.10, 0.012), None, 5.0)],
    }
    if pack:
        g["chest"].append(("box", (0.13, 0.13, 0.055), (0, 0.02, -0.165), None, 6.0))
    for s, k in (("L", 1), ("R", -1)):
        g[f"upperarm_{s}"] = [("capsule", 0.046, (0.004 * k, -0.03, 0), (0.017 * k, -0.24, 0), 2.3)]
        g[f"forearm_{s}"] = [("capsule", 0.040, (0.001 * k, -0.03, 0), (0.007 * k, -0.21, 0), 1.6)]
        g[f"hand_{s}"] = [("sphere", 0.045, (0, -0.075, 0), None, 0.6)]
        g[f"thigh_{s}"] = [("capsule", 0.072, (0, -0.06, 0), (0, -0.36, 0), 8.6)]
        g[f"shin_{s}"] = [("capsule", 0.052, (0, -0.05, 0), (0, -0.37, -0.005), 3.9)]
        g[f"foot_{s}"] = [("capsule", 0.040, (0.012 * k, -0.060, -0.035), (0.012 * k, -0.060, 0.135), 0.7), ("capsule", 0.040, (-0.014 * k, -0.060, -0.030), (-0.014 * k, -0.060, 0.120), 0.6)]
    return g


def xml(sk, pack=True, rifle=True):
    sk_l = lambda b: sk.local(b)
    G = geoms(pack)
    f = lambda v: " ".join(f"{x:.5f}" for x in v)
    kids = {}
    for b in BONES[1:]:
        kids.setdefault(sk.parent[b], []).append(b)

    def body(b, depth):
        pad = "  " * depth
        o = [f'{pad}<body name="{b}" pos="{f(sk.gpos[b] if b == "hips" else sk_l(b))}">']
        if b == "hips":
            o.append(f'{pad}  <freejoint name="root"/>')
        else:
            rng, _, damp = JOINT[b]
            for ax, r in zip("xyz", rng):
                if r is not None:
                    a = {"x": "1 0 0", "y": "0 1 0", "z": "0 0 1"}[ax]
                    o.append(f'{pad}  <joint name="{b}:{ax}" type="hinge" axis="{a}" range="{r[0]} {r[1]}" limited="true" damping="{damp * 0.035:.3f}" armature="0.012" solreflimit="0.012 1"/>')
        for shape, size, p, q, kg in G[b]:
            if shape == "capsule":
                o.append(f'{pad}  <geom type="capsule" size="{size}" fromto="{f(p)} {f(q)}" mass="{kg}"/>')
            elif shape == "sphere":
                o.append(f'{pad}  <geom type="sphere" size="{size}" pos="{f(p)}" mass="{kg}"/>')
            else:
                o.append(f'{pad}  <geom type="box" size="{f(size)}" pos="{f(p)}" mass="{kg}"/>')
        for c in kids.get(b, []):
            o += body(c, depth + 1)
        o.append(f"{pad}</body>")
        return o
    gun = ('<body name="gun" pos="0 1 1"><freejoint name="gun"/><geom type="capsule" size="0.021" fromto="0 -0.02 -0.34 0 0.0 0.92" mass="3.6"/>'
           '<geom type="box" size="0.018 0.045 0.10" pos="0 -0.05 -0.30" mass="0.6"/></body>') if rifle else ""
    weld = '<equality><weld name="grip" body1="hand_R" body2="gun" solref="0.004 1"/></equality>' if rifle else ""
    act = []
    for b, (rng, kp, kv) in JOINT.items():
        for ax, r in zip("xyz", rng):
            if r is not None:
                act.append(f'<position name="{b}:{ax}" joint="{b}:{ax}" kp="{kp}" kv="{kv}"/>')
    skip = "".join(f'<exclude body1="{a}" body2="{b}"/>' for a, b in [("hips", "chest"), ("neck", "chest"), ("head", "chest"), ("hips", "thigh_L"), ("hips", "thigh_R"), ("spine", "thigh_L"), ("spine", "thigh_R"), ("thigh_L", "thigh_R"),
                                                                      ("chest", "forearm_L"), ("chest", "forearm_R"), ("spine", "upperarm_L"), ("spine", "upperarm_R")])
    if rifle:
        skip += "".join(f'<exclude body1="gun" body2="{b}"/>' for b in ("hand_R", "forearm_R", "hand_L", "forearm_L", "upperarm_L", "upperarm_R"))
    return f"""<mujoco><compiler angle="degree" autolimits="true"/>
<option timestep="{STEP}" gravity="0 -9.81 0" integrator="implicitfast" cone="elliptic" impratio="4"/>
<default><geom friction="0.85 0.02 0.004" solref="0.010 1" solimp="0.92 0.98 0.002" condim="4"/></default>
<worldbody><geom name="floor" type="plane" size="20 20 0.1" quat="0.7071068 -0.7071068 0 0"/>
{chr(10).join(body("hips", 1))}
{gun}</worldbody>
<contact>{skip}</contact>{weld}
<actuator>{"".join(act)}</actuator></mujoco>"""


def euler_xyz(R):
    """R = Rx Ry Rz."""
    b = math.asin(max(-1.0, min(1.0, R[0, 2])))
    return math.atan2(-R[1, 2], R[2, 2]), b, math.atan2(-R[0, 1], R[0, 0])


def wxyz(R):
    q = mat_to_quat(np.asarray(R, float))
    return np.array([q[3], q[0], q[1], q[2]])


class Man:
    def __init__(self, stance, pack=True, rifle=True):
        import mujoco
        self.mj = mujoco
        self.sk = sk = skeleton()
        self.m = mujoco.MjModel.from_xml_string(xml(sk, pack, rifle))
        self.d = mujoco.MjData(self.m)
        self.rifle = rifle
        self.act = {self.m.actuator(i).name: i for i in range(self.m.nu)}
        self.kp = self.m.actuator_gainprm[:, 0].copy()
        self.kv = -self.m.actuator_biasprm[:, 2].copy()
        self.set(stance)

    def angles(self, pose):
        """Joint angles of a pose of the animations: {actuator: radians}; also the rotations themselves."""
        tr = {b: [(0.0, tuple(float(x) for x in v), "smooth")] for b, v in pose.items()}
        L, off = glb.evaluate_pose(self.sk, tr, (), 0.0)
        out = {}
        for b in JOINT:
            for ax, a in zip("xyz", euler_xyz(L[b])):
                if f"{b}:{ax}" in self.act:
                    out[f"{b}:{ax}"] = a
        return out, L, off

    def set(self, stance):
        d, m = self.d, self.m
        ang, L, off = self.angles(stance)
        d.qpos[:3] = self.sk.gpos["hips"] + off
        d.qpos[3:7] = wxyz(L["hips"])
        for n, i in self.act.items():
            j = m.joint(n)
            lo, hi = m.jnt_range[j.id]
            d.qpos[j.qposadr[0]] = min(max(ang[n], lo + 0.01), hi - 0.01)
        self.mj.mj_forward(m, d)
        if self.rifle:
            h = m.body("hand_R").id
            R = d.xmat[h].reshape(3, 3)
            G = R @ L["weapon"]
            p = d.xpos[h] + R @ self.sk.local("weapon")
            a = m.joint("gun").qposadr[0]
            d.qpos[a:a + 3] = p
            d.qpos[a + 3:a + 7] = wxyz(G)
            self.mj.mj_forward(m, d)
            rel = R.T @ (p - d.xpos[h])
            q = wxyz(R.T @ G)
            m.eq_data[0, :] = 0.0                      # (anchor in the gun's frame, then the gun as the hand sees it)
            m.eq_data[0, 3:6] = rel
            m.eq_data[0, 6:10] = q
            m.eq_data[0, 10] = 1.0
        low = min(float(d.geom_xpos[i][1]) - 0.040 for i in range(m.ngeom) if m.body(m.geom_bodyid[i]).name.startswith("foot"))
        d.qpos[1] -= low - 0.002                       # feet on the floor
        if self.rifle:
            d.qpos[m.joint("gun").qposadr[0] + 1] -= low - 0.002
        self.mj.mj_forward(m, d)
        self.rest = self.target(ang)
        self.y0 = float(self.sk.gpos["hips"][1])

    def target(self, ang):
        c = np.zeros(self.m.nu)
        for n, i in self.act.items():
            lo, hi = self.m.actuator_trnid[i, 0], None
            r = self.m.jnt_range[lo]
            c[i] = min(max(ang.get(n, 0.0), r[0]), r[1])
        return c

    def tone(self, w):
        """w: strength of each muscle (0..1)."""
        self.m.actuator_gainprm[:, 0] = self.kp * w
        self.m.actuator_biasprm[:, 1] = -self.kp * w
        self.m.actuator_biasprm[:, 2] = -self.kv * np.sqrt(w)

    def frame(self):
        d, m = self.d, self.m
        G = {b: d.xmat[m.body(b).id].reshape(3, 3).copy() for b in BONES}
        q = np.array([mat_to_quat(G[b] if b == "hips" else G[self.sk.parent[b]].T @ G[b]) for b in BONES])
        gun = np.zeros(7)
        if self.rifle:
            i = m.body("gun").id
            gun[:3] = d.xpos[i]
            gun[3:] = mat_to_quat(d.xmat[i].reshape(3, 3))
        return q, d.xpos[m.body("hips").id].copy(), gun, self.lowest()

    def lowest(self):
        """Height of the lowest point of the body."""
        d, m, low = self.d, self.m, 9.0
        for i in range(m.ngeom):
            if m.body(m.geom_bodyid[i]).name in ("world", "gun"):
                continue
            R, s = d.geom_xmat[i].reshape(3, 3), m.geom_size[i]
            e = s[0] if m.geom_type[i] == self.mj.mjtGeom.mjGEOM_SPHERE else s[0] + abs(R[1, 2]) * s[1] if m.geom_type[i] == self.mj.mjtGeom.mjGEOM_CAPSULE else float(np.abs(R[1]) @ s)
            low = min(low, float(d.geom_xpos[i][1]) - e)
        return low


def group(n):
    b = n.split(":")[0]
    return "arm" if "arm" in b or "hand" in b else "leg" if b[:4] in ("thig", "shin", "foot") else "neck" if b in ("neck", "head") else "back"


def run(spec, stance):
    """One fall. spec: see FALLS."""
    man = Man(spec.get("from", stance), pack=spec.get("pack", True), rifle=spec.get("rifle", True))
    m, d, mj = man.m, man.d, man.mj
    if spec.get("nofloor"):
        m.geom_conaffinity[m.geom("floor").id] = m.geom_contype[m.geom("floor").id] = 0
    if "start" in spec:
        spec["start"](man)
    g = spec.get("gravity", GRAVITY)
    m.opt.gravity[1] = -g
    n_act = [group(m.actuator(i).name) for i in range(m.nu)]
    poses = [(t, man.target(man.angles({**stance, **p})[0])) for t, p in spec.get("poses", [])]
    v0 = v3(spec.get("push", (0, 0, 0)))
    speed = float(np.linalg.norm(v0))
    T = spec["secs"]
    rows, per = [], int(round(1.0 / FPS / STEP))
    let_go = spec.get("drop", None)
    ids = {b: m.body(b).id for b in BONES}
    for k in range(int(round(T / STEP)) + 1):
        t = k * STEP
        if k % per == 0:
            q, p, gun, low = man.frame()
            u = min(t, speed / BRAKE) if speed > 0 else 0.0
            go = v0 / max(speed, 1e-9) * (speed * u - 0.5 * BRAKE * u * u)
            p = p - go
            gun[:3] -= go
            rows.append((q, p, gun, low))
        tone = spec["tone"](t)
        man.tone(np.array([max(1e-3, tone[c] if isinstance(tone, dict) else tone) for c in n_act]))
        c = man.rest
        for t0, q in poses:
            if t >= t0:
                w = min(1.0, (t - t0) / 0.10)
                c = c + (q - c) * w * w * (3 - 2 * w)
        d.ctrl[:] = c
        d.xfrc_applied[:] = 0.0
        for b, t0, t1, F, at in spec.get("blows", []):      # newtons at a point of a bone
            if t0 <= t < t1:
                i = ids[b]
                r = d.xmat[i].reshape(3, 3) @ v3(at)
                s = math.sin(math.pi * (t - t0) / (t1 - t0)) * math.pi / 2
                d.xfrc_applied[i, :3] += v3(F) * s
                d.xfrc_applied[i, 3:] += np.cross(r, v3(F) * s)
        if man.rifle and let_go is not None and t >= let_go:
            d.eq_active[0] = 0
        mj.mj_step(m, d)
        if not np.isfinite(d.qpos).all():
            raise RuntimeError("the simulation blew up")
    at = {b: float(d.xpos[ids[b]][1]) for b in ids}
    at["head"] = float(d.xpos[ids["head"]][1])
    face = float(d.xmat[ids["chest"]].reshape(3, 3)[1, 2])                 # + the chest looks up
    move = float(np.linalg.norm(rows[-1][1] - rows[-7][1])) * 10 + float(np.abs(rows[-1][0] - rows[-7][0]).max()) * 4
    return tuple(np.array([r[i] for r in rows]) for i in range(4)) + ((at, face, move),)


def fade(at, secs, high=1.0, low=0.03):
    """Muscles that let go."""
    def f(t):
        u = min(1.0, max(0.0, (t - at) / secs))
        return high + (low - high) * u * u * (3 - 2 * u)
    return f


def parts(**fs):
    return lambda t: {n: (f(t) if callable(f) else f) for n, f in fs.items()}


BUCKLE = {"thigh_L": (-46, 0, 8), "shin_L": (96, 0, 0), "foot_L": (-26, 0, 0), "thigh_R": (-34, 0, -8), "shin_R": (104, 0, 0), "foot_R": (-20, 0, 0)}
CATCH_BACK = {"upperarm_L": (44, 0, 36), "forearm_L": (-24, 0, 0), "upperarm_R": (40, 0, -36), "forearm_R": (-26, 0, 0), "head": (24, 0, 0), "neck": (22, 0, 0), "spine": (20, 0, 0), "thigh_L": (-52, 0, 10), "shin_L": (52, 0, 0), "thigh_R": (-38, 0, -10), "shin_R": (56, 0, 0)}
CATCH_FRONT = {"upperarm_L": (-88, 0, 24), "forearm_L": (-62, 0, 0), "upperarm_R": (-84, 0, -24), "forearm_R": (-66, 0, 0), "head": (-22, 0, 0), "neck": (-18, 0, 0), "spine": (-4, 0, 0), "thigh_L": (-30, 0, 8), "shin_L": (52, 0, 0), "thigh_R": (-8, 0, -8), "shin_R": (40, 0, 0)}
CLUTCH = {"upperarm_L": (-26, -40, 6), "forearm_L": (-104, 0, 0), "spine": (30, 0, 0), "chest": (18, 0, 0), "neck": (16, 0, 0), "head": (14, 0, 0)}
FLAIL = {"upperarm_L": (-96, 0, 84), "forearm_L": (-34, 0, 0), "upperarm_R": (-70, 0, -96), "forearm_R": (-30, 0, 0), "spine": (-14, 0, 0), "chest": (-10, 0, 0), "head": (-14, 0, 0), "thigh_L": (-58, 0, 18), "shin_L": (64, 0, 0), "thigh_R": (-12, 0, -16), "shin_R": (78, 0, 0), "foot_L": (20, 0, 0), "foot_R": (24, 0, 0)}


def moving(v, w=(0, 0, 0), turn=None, y=None):
    """Starts with a speed (m/s) and a spin (rad/s), perhaps turned over and at a height."""
    def f(man):
        d, m = man.d, man.m
        if turn is not None or y is not None:
            h0 = d.qpos[:3].copy()
            c = h0 + v3(0, 0.12, 0)
            R = np.eye(3) if turn is None else turn
            R0 = d.xmat[m.body("hips").id].reshape(3, 3).copy()
            d.qpos[:3] = c + R @ (h0 - c)
            d.qpos[3:7] = wxyz(R @ R0)
            up = 0.0 if y is None else y - d.qpos[1]
            d.qpos[1] += up
            if man.rifle:
                a = m.joint("gun").qposadr[0]
                d.qpos[a:a + 3] = c + R @ (d.qpos[a:a + 3] - c) + v3(0, up, 0)
                G = d.xmat[m.body("gun").id].reshape(3, 3).copy()
                d.qpos[a + 3:a + 7] = wxyz(R @ G)
            man.mj.mj_forward(m, d)
        com = d.subtree_com[m.body("hips").id].copy()
        w_ = v3(w)
        hips = d.xpos[m.body("hips").id]
        d.qvel[:3] = v3(v) + np.cross(w_, hips - com)
        d.qvel[3:6] = d.xmat[m.body("hips").id].reshape(3, 3).T @ w_          # (a free joint's spin is in its own frame)
        if man.rifle:
            a = m.joint("gun").dofadr[0]
            i = m.body("gun").id
            d.qvel[a:a + 3] = v3(v) + np.cross(w_, d.xpos[i] - com)
            d.qvel[a + 3:a + 6] = d.xmat[i].reshape(3, 3).T @ w_
        man.mj.mj_forward(m, d)
    return f


S = C.soldier_stance("rifle")
SPLAY = {**FLAIL, "thigh_L": (-40, 0, 8), "shin_L": (30, 0, 0), "thigh_R": (-20, 0, -8), "shin_R": (40, 0, 0)}


def dying(back=0.05, neck=0.0, arm=0.0, leg=0.10, left=0.0):
    """Muscles that let go one after another (when), and what is left of them."""
    return dict(back=fade(back, 0.40, 1.0, 0.012), neck=fade(neck, 0.22, 0.5, 0.012), arm=fade(arm, 0.28, 0.6, 0.008), leg=fade(leg, 0.32, 1.0, 0.006 + left))


FALLS = {
    # --- the last blow, from in front: chest, head, belly, a shoulder ---------------------------------------------------------
    "death_back": dict(secs=1.9, push=(0, 0, -3.4), muscles=dying(), drop=0.16, poses=[(0.0, SPLAY)], blows=[("chest", 0.0, 0.05, (60, 300, -3700), (0.03, 0.12, 0.1))], up=True),
    "death_head": dict(secs=1.9, push=(0, 0, -2.6), muscles=dying(0.04, 0.0, 0.0, 0.10), drop=0.22,
                       blows=[("head", 0.0, 0.045, (300, 350, -1500), (0, 0.1, 0.1)), ("chest", 0.02, 0.07, (0, 0, -1300), (0, 0.1, 0.1))], up=True),
    "death_knees": dict(secs=2.4, push=(0, 0, -1.6), muscles=dict(back=fade(0.42, 0.5, 0.75, 0.012), neck=fade(0.3, 0.5, 0.6, 0.012), arm=fade(0.55, 0.35, 0.8, 0.008), leg=fade(0.0, 0.18, 0.5, 0.020)), drop=0.50,
                        poses=[(0.0, CLUTCH), (0.04, {**CLUTCH, **BUCKLE})], blows=[("spine", 0.0, 0.05, (0, 0, -1300), (0, 0.05, 0.1)), ("chest", 0.34, 0.60, (10, 0, 210), (0, 0.1, 0))], up=False),
    "death_spin": dict(secs=1.9, push=(0.4, 0, -3.0), muscles=dying(0.12, 0.05, 0.05, 0.16), drop=0.20, poses=[(0.0, FLAIL)],
                       blows=[("chest", 0.0, 0.06, (700, 300, -2900), (0.21, 0.15, 0.06)), ("chest", 0.0, 0.06, (0, 0, 1300), (-0.2, 0.12, -0.05))]),
    # --- from behind and from the sides -------------------------------------------------------------------------------------------
    "death_front": dict(secs=1.9, push=(0, 0, 3.2), muscles=dying(0.10, 0.0, 0.05, 0.12), drop=0.20, poses=[(0.0, {**FLAIL, "spine": (-20, 0, 0), "thigh_L": (0, 0, 8), "thigh_R": (10, 0, -8)})],
                        blows=[("chest", 0.0, 0.055, (-60, 150, 2700), (0, 0.08, -0.12))], up=False),
    "death_left": dict(secs=1.9, push=(-3.0, 0, 0), muscles=dying(0.08, 0.0, 0.0, 0.10), drop=0.18, poses=[(0.0, {"upperarm_L": (-50, 0, 90), "upperarm_R": (-20, 0, -50), "thigh_L": (-30, 0, 20), "shin_L": (50, 0, 0)})],
                       blows=[("chest", 0.0, 0.055, (-2500, 150, -300), (0.1, 0.12, 0.0))]),
    "death_right": dict(secs=1.9, push=(3.0, 0, 0), muscles=dying(0.08, 0.0, 0.0, 0.10), drop=0.18, poses=[(0.0, {"upperarm_R": (-50, 0, -90), "upperarm_L": (-20, 0, 50), "thigh_R": (-30, 0, -20), "shin_R": (50, 0, 0)})],
                        blows=[("chest", 0.0, 0.055, (2500, 150, -300), (-0.1, 0.12, 0.0))]),
    # thrown clean off his feet
    "death_thrown": dict(secs=2.0, push=(0, 0, -4.6), muscles=dying(0.10, 0.02, 0.05, 0.14), drop=0.12, poses=[(0.0, FLAIL)],
                         blows=[("chest", 0.0, 0.055, (200, 1600, -4300), (0.05, 0.10, 0.1)), ("hips", 0.0, 0.055, (0, 1100, -600), (0, 0, 0))], far=1.5),
    # --- knocked off his feet, but alive: he braces himself --------------------------------------------------------------------
    "knockdown": dict(secs=1.25, push=(0, 0, -4.6), muscles=dict(back=0.85, neck=0.9, arm=fade(0.5, 0.35, 0.8, 0.12), leg=fade(0.05, 0.5, 0.6, 0.10)), poses=[(0.03, CATCH_BACK)],
                      blows=[("chest", 0.0, 0.055, (40, 500, -3400), (0, 0.1, 0.1)), ("shin_L", 0.0, 0.06, (0, 100, 350), (0, -0.3, 0)), ("shin_R", 0.0, 0.06, (0, 100, 350), (0, -0.3, 0))], up=True, alive=True),
    "knockdown_f": dict(secs=1.25, push=(0, 0, 4.6), muscles=dict(back=0.85, neck=0.9, arm=fade(0.55, 0.35, 0.9, 0.15), leg=fade(0.05, 0.5, 0.6, 0.10)), poses=[(0.03, CATCH_FRONT)],
                        blows=[("chest", 0.0, 0.055, (-40, 250, 2900), (0, 0.1, -0.1)), ("shin_L", 0.0, 0.06, (0, 100, -300), (0, -0.3, 0)), ("shin_R", 0.0, 0.06, (0, 100, -300), (0, -0.3, 0))], up=False, alive=True),
    # --- in the air (the game carries him up and down again, so there is no weight here): over backwards, a somersault, a corkscrew
    "air": dict(secs=1.5, gravity=0.0, floor=False, muscles=dict(back=0.25, neck=0.2, arm=0.10, leg=0.10), poses=[(0.0, FLAIL)], start=("moving", (0, 0, 0), (-3.1, 0.4, 0.3)),
                blows=[("chest", 0.0, 0.05, (30, 0, -900), (0, 0.15, 0.1)), ("hips", 0.0, 0.05, (-30, 0, 900), (0, 0, 0))], stay=True),
    "air_flip": dict(secs=1.5, gravity=0.0, floor=False, muscles=dict(back=0.3, neck=0.2, arm=0.10, leg=0.14), poses=[(0.0, {**FLAIL, "thigh_L": (-90, 0, 14), "shin_L": (96, 0, 0), "thigh_R": (-60, 0, -12), "shin_R": (84, 0, 0)})], start=("moving", (0, 0, 0), (-7.2, 0.5, -0.4)),
                     blows=[("chest", 0.0, 0.05, (30, 0, -900), (0, 0.15, 0.1)), ("hips", 0.0, 0.05, (-30, 0, 900), (0, 0, 0))], stay=True),
    "air_twist": dict(secs=1.5, gravity=0.0, floor=False, muscles=dict(back=0.3, neck=0.2, arm=0.08, leg=0.10), poses=[(0.0, FLAIL)], start=("moving", (0, 0, 0), (-2.6, 6.0, 1.4)),
                      blows=[("chest", 0.0, 0.05, (30, 0, -700), (0.1, 0.15, 0.1)), ("hips", 0.0, 0.05, (-30, 0, 700), (0, 0, 0))], stay=True),
    # --- coming down: on the back, on the belly. The dead stay as they fall, the living ones brace themselves a little
    "land": dict(secs=1.3, push=(0, 0, -3.0), muscles=dict(back=fade(0.05, 0.4, 0.5, 0.05), neck=fade(0.0, 0.2, 0.5, 0.08), arm=fade(0.0, 0.3, 0.3, 0.02), leg=fade(0.02, 0.3, 0.35, 0.02)), stance=SPLAY, start=("moving", (0, -7.0, -3.0), (-1.2, 0, 0), -82.0, 0.62), up=True),
    "land_f": dict(secs=1.3, push=(0, 0, -3.0), muscles=dict(back=fade(0.05, 0.4, 0.5, 0.05), neck=fade(0.0, 0.2, 0.5, 0.08), arm=fade(0.0, 0.3, 0.4, 0.02), leg=fade(0.02, 0.3, 0.35, 0.02)), stance={**CATCH_FRONT}, start=("moving", (0, -7.0, -3.0), (1.0, 0, 0), 84.0, 0.60), up=False),
}


# whoever has no pack on the back lies flat: every fall that ends on the ground is worked out for such a body as well
FALLS.update({n + "_flat": dict(s, pack=False) for n, s in list(FALLS.items()) if not s.get("stay")})
FALLS["knockdown_f_flat"].update(blows=[("chest", 0.0, 0.055, (-40, 150, 2150), (0, 0.0, -0.1)), ("shin_L", 0.0, 0.06, (0, 60, -200), (0, -0.3, 0)), ("shin_R", 0.0, 0.06, (0, 60, -200), (0, -0.3, 0))])


def tried(name, seed):
    """The fall with everything about the blow a little different (seed 0: as written)."""
    r = np.random.default_rng(seed * 7919 + sum(map(ord, name)))
    s = dict(FALLS[name])
    j = (lambda a: 0.0) if seed == 0 else (lambda a: float(r.uniform(-a, a)))
    mu = s["muscles"]
    shift = {n: j(0.04) for n in mu}
    s["tone"] = lambda t: {n: (f(t + shift[n]) if callable(f) else f) for n, f in mu.items()}
    s["blows"] = [(b, t0, t1, tuple(np.array(F) * (1 + j(0.28)) + np.array([j(260), j(180), j(160)]) * (np.linalg.norm(F) > 800)), tuple(np.array(at) + np.array([j(0.05), j(0.05), 0]))) for b, t0, t1, F, at in s.get("blows", [])]
    st = s.get("start")
    if st:
        turn = rot_x(math.radians(st[3] + j(9))) @ glb.rot_z(math.radians(j(12))) if len(st) > 3 else None
        s["start"] = moving(st[1], tuple(np.array(st[2]) * (1 + j(0.12)) + np.array([0, j(0.3), j(0.3)])), turn, st[4] + j(0.04) if len(st) > 4 else None)
    if "stance" in s:
        s["from"] = {**S, **s["stance"]}
    if s.get("floor", True) is False:
        s["nofloor"] = True
    return s


def ugly(name, q, p, gun, low, man_pts):
    """How unnatural a fall ends or runs: things sticking up, a body that does not rest, far from where the game thinks it is."""
    s = FALLS[name]
    if s.get("stay"):
        return float(np.abs(p[-1]).max()) * 0.2
    H, head_up, move = man_pts
    c = 0.0
    for b, most in (("head", 0.20), ("hand_L", 0.13), ("hand_R", 0.13), ("forearm_L", 0.24), ("forearm_R", 0.24), ("foot_L", 0.17), ("foot_R", 0.17), ("shin_L", 0.34), ("shin_R", 0.34), ("hips", 0.17), ("chest", 0.24)):
        c += 6.0 * max(0.0, H[b] - most)
    c += 3.0 * move                                                   # still moving at the end
    c += 1.6 * max(0.0, math.hypot(p[-1][0], p[-1][2]) - s.get("far", 0.75))
    if "up" in s:                                                     # face up or face down
        c += 2.5 * max(0.0, 0.75 - (head_up if s["up"] else -head_up))
    return c


def best(job):
    name, seeds = job
    out = None
    for seed in seeds:
        try:
            q, p, gun, low, pts = run(tried(name, seed), S)
        except RuntimeError:
            continue
        c = ugly(name, q, p, gun, low, pts)
        if out is None or c < out[0]:
            out = (c, seed, q, p, gun, low)
    return name, out


def main():
    import multiprocessing as mp
    args = [a for a in sys.argv[1:] if not a.isdigit()]
    tries = next((int(a) for a in sys.argv[1:] if a.isdigit()), 96)
    want = args or list(FALLS)
    old = dict(np.load(OUT)) if os.path.exists(OUT) else {}
    per = 12
    jobs = [(n, range(a, min(a + per, tries))) for n in want for a in range(0, tries, per)]
    got = {}
    with mp.get_context("fork").Pool(os.cpu_count()) as pool:
        for n, r in pool.imap_unordered(best, jobs, chunksize=1):
            if r and (n not in got or r[:2] < got[n][:2]):
                got[n] = r
    for n in want:
        c, seed, q, p, gun, low = got[n]
        old[f"{n}/q"], old[f"{n}/p"], old[f"{n}/w"], old[f"{n}/h"] = q.astype(np.float32), (p - v3(0, 0.995, 0)).astype(np.float32), gun.astype(np.float32), low.astype(np.float32)
        print(f"{n:14s} {len(q)} frames, best of {tries}: no. {seed}, {c:.2f}; pelvis ends at {np.round(p[-1], 2)}", flush=True)
    keep = {k: v for k, v in old.items() if k.split("/")[0] in FALLS}
    np.savez_compressed(OUT, fps=FPS, bones=np.array(BONES), **keep)
    print("->", OUT, os.path.getsize(OUT) // 1024, "KB")


if __name__ == "__main__":
    main()
