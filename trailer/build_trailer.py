#!/usr/bin/env python3
"""Edits the game's trailers from the takes filmed by tools/trailer_full.gd (the current one) and tools/trailer.gd.
    python3 trailer/build_trailer.py <takes_dir> <work_dir> <out.mp4> [<edit>]
    python3 trailer/build_trailer.py cuts <previews_dir> <takes_dir> [<edit>]
The second form writes <takes_dir>/cuts.json: the seconds of every shot the edit shows (tools/trailer_full.gd then
draws only those). <previews_dir> holds the .json files of small previews; they know the moments marked in the shots.
<takes_dir> holds <take>.avi and <take>.json for every take the edit uses (see the headers of the two
directors). The edit (which shot plays when), the title cards, the music and the sound hits are in edit.py
next to this file (the current trailer); edit_second.py and edit_first.py are the older trailers' edits
(pass "edit_second" or "edit_first" as <edit>). Needs ffmpeg/ffprobe and Pillow."""
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import concurrent.futures  # noqa: E402
import importlib  # noqa: E402
edit = importlib.import_module(sys.argv[4] if len(sys.argv) > 4 else "edit")   # the edit decision list
from PIL import Image  # noqa: E402
import titles    # noqa: E402

FPS = 30
W, H = 1920, 1080
CRF = 19          # final quality (lower = better and bigger)...
MAXRATE, BUFSIZE = "4200k", "8400k"   # ...capped so the file stays under ~50 MB
# an edit may bring its own look, and a size to aim at (then the picture is encoded in two passes)
GRADE = getattr(edit, "GRADE", "eq=contrast=1.07:saturation=1.12:gamma=0.98,vignette=angle=PI/5:mode=forward")
MEGABYTES = getattr(edit, "MEGABYTES", None)


def run_bytes(cmd):
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0 or not r.stdout:
        raise SystemExit("ffmpeg failed: " + r.stderr.decode(errors="replace")[-2000:])
    return r.stdout


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(" ".join(cmd))
        print(r.stderr[-3000:])
        raise SystemExit("ffmpeg failed")
    return r.stdout


class Takes:
    def __init__(self, d):
        self.d = d
        self.meta = {}
        self.offset = {}
        self.frames = {}

    def file(self, take, shot):
        """The take a shot is in - or its own film, <take>.<shot>.avi, if it was filmed again on its own."""
        again = f"{take}.{shot}"
        return again if os.path.exists(os.path.join(self.d, again + ".avi")) else take

    def load(self, take):
        if take in self.meta:
            return
        m = json.load(open(os.path.join(self.d, take + ".json")))
        avi = os.path.join(self.d, take + ".avi")
        n = int(run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                     "stream=nb_read_packets", "-of", "csv=p=0", avi]).strip())
        self.meta[take] = {s["name"]: s for s in m["shots"]}
        self.offset[take] = m["offset"] if "offset" in m else m["final_frame"] - n     # (the older director counts from the end)
        self.frames[take] = n

    def span(self, take, shot, t0, dur):
        """First video frame and frame count of `dur` seconds starting `t0` seconds into the shot."""
        take = self.file(take, shot)
        self.load(take)
        s = self.meta[take][shot]
        a = s["start"] - self.offset[take]
        b = s["end"] - self.offset[take]
        t0 = max(0.0, moment(s, t0)) if isinstance(t0, str) else t0
        if t0 < 0:                       # negative: counted back from the end of the shot
            t0 = max(0.0, (b - a) / FPS + t0 - dur)
        start = a + round(t0 * FPS)
        n = round(dur * FPS)
        if start + n > b:
            print(f"  ! {take}/{shot}: wanted {t0:.2f}+{dur:.2f}s, shot has {(b - a) / FPS:.2f}s - clamped")
            start = max(a, b - n)
            n = min(n, b - a)
        return start, n


def render_segment(tk, seg, i, work):
    """One piece of the edit -> seg_i.mp4 (video) + seg_i.wav (the game's sound), exact frame count."""
    n = round(seg["dur"] * FPS)
    v = os.path.join(work, f"seg_{i:03d}.mp4")
    a = os.path.join(work, f"seg_{i:03d}.wav")
    vf = []
    if seg["kind"] == "black":
        run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c=black:s={W}x{H}:r={FPS}",
             "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-frames:v", str(n), "-t", f"{n / FPS:.4f}",
             "-c:v", "libx264", "-preset", "fast", "-crf", "12", "-pix_fmt", "yuv420p", "-an", v])
        run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
             "-t", f"{n / FPS:.4f}", a])
        return v, a, n
    start, n = tk.span(seg["take"], seg["shot"], seg.get("at", 0.0), seg["dur"])
    avi = os.path.join(tk.d, tk.file(seg["take"], seg["shot"]) + ".avi")
    # reuse the pieces of an earlier build when nothing about them has changed
    st = os.stat(avi)
    key = json.dumps({k: v for k, v in seg.items() if k not in ("start", "label")} | {
        "first": start, "n": n, "avi": [os.path.realpath(avi), st.st_size, st.st_mtime], "grade": GRADE, "w": W}, sort_keys=True)
    keyfile = os.path.join(work, f"seg_{i:03d}.key")
    if os.path.exists(v) and os.path.exists(a) and os.path.exists(keyfile) and open(keyfile).read() == key:
        return v, a, n
    vf.append(f"trim=start_frame={start}:end_frame={start + n},setpts=PTS-STARTPTS")
    vf.append(f"scale={W}:{H}:flags=lanczos,setsar=1,fps={FPS}")
    if seg.get("zoom") or seg.get("crop"):
        z = seg.get("zoom", 1.0)    # slow push-in, e.g. 1.06 = 6 % over the segment
        c = seg.get("crop", 1.0)    # fixed enlargement around the centre, e.g. 1.3 for a far subject
        vf.append(f"zoompan=z='{c}*(1+({z}-1)*on/{n})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1"
                  f":s={W}x{H}:fps={FPS}")
    if seg.get("punch"):            # the picture jumps at the viewer on the cut and settles, e.g. 0.08
        vf.append(f"zoompan=z='1+{seg['punch']}*exp(-on/3)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS}")
    if seg.get("gamma"):
        vf.append(f"eq=gamma={seg['gamma']}")   # lifts a dark night shot
    vf.append(GRADE)
    d = n / FPS
    if seg.get("fade_in"):
        vf.append(f"fade=in:st=0:d={seg['fade_in']}")
    if seg.get("flash"):
        vf.append(f"fade=in:st=0:d={seg['flash']}:color=white")
    if seg.get("fade_out"):
        vf.append(f"fade=out:st={d - seg['fade_out']:.3f}:d={seg['fade_out']}")
    run(["ffmpeg", "-y", "-v", "error", "-i", avi, "-vf", ",".join(vf), "-frames:v", str(n), "-an",
         "-c:v", "libx264", "-preset", "fast", "-crf", "12", "-pix_fmt", "yuv420p", v])
    t0, t1 = start / FPS, (start + n) / FPS
    af = [f"atrim=start={t0:.4f}:end={t1:.4f},asetpts=PTS-STARTPTS", "aresample=48000",
          f"apad=whole_dur={d:.4f}", f"atrim=end={d:.4f}"]
    if seg.get("game_db") is not None:
        af.append(f"volume={seg['game_db']}dB")
    af.append("afade=in:st=0:d=0.03")
    af.append(f"afade=out:st={max(0.0, d - 0.04):.4f}:d=0.04")
    run(["ffmpeg", "-y", "-v", "error", "-i", avi, "-af", ",".join(af), "-ac", "2", "-ar", "48000", a])
    with open(keyfile, "w") as f:
        f.write(key)
    return v, a, n


def film_card(job):
    """A moving title card -> a little film with a transparent background."""
    i, dur, mov = job
    c = edit.TITLES[i]["make"]()
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "qtrle", "-pix_fmt", "argb", mov], stdin=subprocess.PIPE)
    for im in c.frames(dur):
        p.stdin.write(im.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit(f"title card {i}: ffmpeg failed")
    return mov


def moment(shot, t0):
    """Seconds into the shot; "kill-0.4" counts from a moment the director marked in it."""
    if not isinstance(t0, str):
        return t0
    name, sign, off = t0.partition("+") if "+" in t0 else t0.partition("-")
    return (shot["marks"][name] - shot["start"]) / FPS + (float(off) if sign == "+" else -float(off or 0.0))


def cuts(previews, takes_dir, before=0.2, after=0.1):
    """What the edit shows of every shot; the pictures just before let shadows and edges settle."""
    known, need, total = {}, {}, 0.0
    for s in edit.SEGMENTS:
        if s["kind"] != "clip":
            continue
        if s["take"] not in known:
            known[s["take"]] = {x["name"]: x for x in json.load(open(os.path.join(previews, s["take"] + ".json")))["shots"]}
        shot = known[s["take"]][s["shot"]]
        length = (shot["end"] - shot["start"]) / FPS
        t0 = moment(shot, s.get("at", 0.0))
        t0 = max(0.0, t0) if s.get("whole") else t0
        if t0 < -0.001 or t0 + s["dur"] > length + 0.001:
            print(f"  ! {s['take']}/{s['shot']}: wants {t0:.2f} to {t0 + s['dur']:.2f} s, the shot has {length:.2f} s")
        a, b = (0.0, length) if s.get("whole") else (t0 - before, t0 + s["dur"] + after)    # "whole": its moment is not the same every time
        need.setdefault(s["take"], {}).setdefault(s["shot"], []).append([round(a, 3), round(b, 3)])
        total += b - a
    os.makedirs(takes_dir, exist_ok=True)
    with open(os.path.join(takes_dir, "cuts.json"), "w") as f:
        json.dump(need, f, indent=1)
    for k, v in need.items():
        secs = sum(b - a for w in v.values() for a, b in w)
        print(f"  {k:8s} {len(v):2d} shots {secs:6.1f} s: only={','.join(v)}")
    print(f"  {total:.0f} s to film")


def build(takes_dir, work, out):
    os.makedirs(work, exist_ok=True)
    tk = Takes(takes_dir)
    segs = edit.SEGMENTS
    # timeline: where every segment starts
    t = 0.0
    starts = {}
    for i, s in enumerate(segs):
        s["start"] = t
        if s.get("label"):
            starts[s["label"]] = t
        t += round(s["dur"] * FPS) / FPS
    total = t
    print(f"edit: {len(segs)} segments, {total:.2f} s")
    vids, auds = [], []
    for i, s in enumerate(segs):
        v, a, n = render_segment(tk, s, i, work)
        vids.append(v)
        auds.append(a)
        print(f"  {i:2d} {s['start']:6.2f}s {s['kind']:5s} {s.get('take', ''):8s} {s.get('shot', ''):14s} {n} frames")
    lst = os.path.join(work, "video.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{v}'\n" for v in vids)
    video = os.path.join(work, "video.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", video])
    lst = os.path.join(work, "audio.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{a}'\n" for a in auds)
    game = os.path.join(work, "game.wav")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "pcm_s16le", game])

    def at(ref):
        """A time on the timeline: a number, or "label", "label+seconds" or "label-seconds"."""
        if isinstance(ref, (int, float)):
            return float(ref)
        m = re.fullmatch(r"(\w+)([+-][\d.]+)?", ref)
        if not m or m.group(1) not in starts:
            raise SystemExit(f"edit.py: unknown time {ref!r}")
        return starts[m.group(1)] + (float(m.group(2)) if m.group(2) else 0.0)

    # title cards: transparent PNGs laid over the picture with fades (encoded with the sound at the end)
    tin, tfc = [], []
    last = "0:v"
    moving = [i for i, c in enumerate(edit.TITLES) if hasattr(c["make"](), "frames")]
    with concurrent.futures.ProcessPoolExecutor(4) as pool:
        list(pool.map(film_card, [(i, edit.TITLES[i]["dur"], os.path.join(work, f"title_{i:02d}.mov")) for i in moving]))
    for i, c in enumerate(edit.TITLES):
        t0 = round(at(c["at"]) * FPS) / FPS
        dur = c["dur"]
        if i in moving:
            tin += ["-i", os.path.join(work, f"title_{i:02d}.mov")]
            tfc.append(f"[{i + 2}:v]format=rgba,setpts=PTS+{t0:.4f}/TB[t{i}]")
            tfc.append(f"[{last}][t{i}]overlay=0:0:eof_action=pass:enable='between(t,{t0 - 0.001:.4f},{t0 + dur - 0.01:.4f})'[v{i}]")
            last = f"v{i}"
            continue
        png = os.path.join(work, f"title_{i:02d}.png")
        c["make"]().save(png)
        fi, fo = c.get("fade_in", 0.35), c.get("fade_out", 0.4)
        tin += ["-loop", "1", "-t", f"{dur:.3f}", "-i", png]
        tfc.append(f"[{i + 2}:v]format=rgba,fade=in:st=0:d={fi}:alpha=1,fade=out:st={dur - fo:.3f}:d={fo}:alpha=1,"
                   f"setpts=PTS+{t0:.3f}/TB[t{i}]")
        tfc.append(f"[{last}][t{i}]overlay=0:0:eof_action=pass:enable='between(t,{t0:.3f},{t0 + dur:.3f})'[v{i}]")
        last = f"v{i}"

    # sound: music + the game's own sound + trailer hits, then loudness to -14 LUFS
    cmd = ["ffmpeg", "-y", "-v", "error"]
    fc = []
    mix = []
    idx = 0
    # music: one or more passages of the track, each placed on the timeline with its own fades
    for j, m in enumerate(edit.MUSIC):
        cmd += ["-i", os.path.join(HERE, "audio", m["file"])]
        mt0 = at(m.get("at", 0.0))
        trim = f"start={m.get('from', 0.0)}" + (f":end={m['to']}" if m.get("to") else "")
        chain = f"[{idx}:a]atrim={trim},asetpts=PTS-STARTPTS,aresample=48000,volume={m.get('db', 0)}dB"
        if m.get("fade_in"):
            chain += f",afade=in:st=0:d={m['fade_in']}"
        chain += f",adelay={int(mt0 * 1000)}:all=1"
        if m.get("fade_at") is not None:
            chain += f",afade=out:st={at(m['fade_at']):.3f}:d={m.get('fade', 2.0)}"
        fc.append(chain + f"[mus{j}]")
        mix.append(f"[mus{j}]")
        idx += 1
    cmd += ["-i", game]
    vol = edit.GAME_DB_DEFAULT
    expr = str(vol)
    for (a_, b_, db) in reversed(edit.GAME_DB):
        expr = f"if(between(t,{at(a_):.3f},{at(b_):.3f}),{db},{expr})"
    fc.append(f"[{idx}:a]volume='pow(10,({expr})/20)':eval=frame[game]")
    mix.append("[game]")
    idx += 1
    for j, (when, name, db, *cut) in enumerate(edit.SFX):      # cut: start this many seconds into the sound (a swell's last moments)
        cmd += ["-i", os.path.join(HERE, "audio", name)]
        ms = int(at(when) * 1000)
        trim = f"atrim=start={cut[0]},asetpts=PTS-STARTPTS,afade=in:st=0:d=0.25," if cut else ""
        fc.append(f"[{idx}:a]{trim}aresample=48000,volume={db}dB,adelay={ms}:all=1[s{j}]")
        mix.append(f"[s{j}]")
        idx += 1
    fc.append(f"{''.join(mix)}amix=inputs={len(mix)}:normalize=0:duration=longest,"
              f"atrim=end={total:.3f},afade=out:st={total - 1.5:.3f}:d=1.5,"
              f"alimiter=limit=0.89:attack=3:release=90:level=disabled[aout]")       # music, blows and blasts together: no clipping
    raw = os.path.join(work, "mix_raw.wav")
    cmd += ["-filter_complex", ";".join(fc), "-map", "[aout]", "-ac", "2", "-c:a", "pcm_f32le", raw]
    run(cmd)
    # loudness to -14 LUFS in two passes (measure, then one linear gain: no pumping)
    norm = "loudnorm=I=-14:TP=-1.5:LRA=11"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", raw, "-af", norm + ":print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    ms = json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])
    mixwav = os.path.join(work, "mix.wav")
    run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-af",
         f"{norm}:measured_I={ms['input_i']}:measured_TP={ms['input_tp']}:measured_LRA={ms['input_lra']}"
         f":measured_thresh={ms['input_thresh']}:offset={ms['target_offset']}:linear=true,aresample=48000",
         "-ac", "2", mixwav])
    print(f"  sound: {ms['input_i']} LUFS -> -14 LUFS")

    # picture + titles + sound in one final encode
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", video, "-i", mixwav] + tin
    if tfc:
        cmd += ["-filter_complex", ";".join(tfc), "-map", f"[{last}]"]
    else:
        cmd += ["-map", "0:v"]
    if MEGABYTES is None:
        cmd += ["-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", str(CRF), "-maxrate", MAXRATE,
                "-bufsize", BUFSIZE, "-pix_fmt", "yuv420p",
                "-movflags", "+faststart", "-c:a", "aac", "-b:a", "192k", "-shortest", out]
        run(cmd)
    else:
        # the finished picture once, nearly lossless; from it the file, in two passes to the size the edit asks for
        master = os.path.join(work, "master.mp4")
        run(cmd + ["-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "10", "-pix_fmt", "yuv420p", "-c:a", "aac",
                   "-b:a", "256k", "-shortest", master])
        rate = int((MEGABYTES * 8000 - 200 * total) / total)     # kbit/s left for the picture
        two = ["ffmpeg", "-y", "-v", "error", "-i", master, "-c:v", "libx264", "-preset", "slower", "-tune", "film", "-b:v", f"{rate}k",
               "-maxrate", f"{int(rate * 2.2)}k", "-bufsize", f"{rate * 4}k", "-pix_fmt", "yuv420p", "-passlogfile", os.path.join(work, "pass")]
        run(two + ["-pass", "1", "-an", "-f", "null", "-"])
        run(two + ["-pass", "2", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out])
    print("wrote", out, f"({os.path.getsize(out) / 1e6:.1f} MB, {total:.1f} s)")
    # a still for the README, without the title cards: <out>_poster.jpg
    if getattr(edit, "POSTER", None) is not None:
        png = run_bytes(["ffmpeg", "-v", "error", "-ss", f"{at(edit.POSTER):.3f}", "-i", video, "-frames:v", "1",
                         "-f", "image2pipe", "-vcodec", "png", "-"])
        still = os.path.splitext(out)[0] + "_poster.jpg"
        draw = getattr(edit, "poster", titles.poster)
        draw(Image.open(io.BytesIO(png))).resize((1280, 720), Image.LANCZOS).save(still, quality=86)
        print("wrote", still)


if __name__ == "__main__":
    if len(sys.argv) not in (4, 5):
        raise SystemExit(__doc__)
    if sys.argv[1] == "cuts":
        cuts(*sys.argv[2:4])
        raise SystemExit
    build(*sys.argv[1:4])
