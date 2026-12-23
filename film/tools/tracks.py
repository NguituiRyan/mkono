"""Feeds the HyperFrames film with what the 3D shots know.

  python film/tools/tracks.py                    real tracks from film/hf/assets/3d/*-track.json -> film/hf/assets/tracks.js
  python film/tools/tracks.py --clips            the same, and every shot that has film/hf/assets/3d/<shot>.mp4 shows it (needs ffmpeg for the cut stills)
  python film/tools/tracks.py --plates           go back to the small still pictures in film/hf/assets/plates
  python film/tools/tracks.py --standin <folder> tracks from another folder, marked as stand-ins inside the file

A shot with no track file keeps the track it already has, and is named in the output. Nothing here is fetched while rendering.
"""
import argparse, json, math, pathlib, re, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
HF = ROOT / "film" / "hf"
OUT = HF / "assets" / "tracks.js"
CLIPS = HF / "assets" / "3d"
PLATES = HF / "assets" / "plates"
FPS = 30
POINTS = {"open": ["tip", "elbow"], "people": ["tip", "lip", "shoulder"], "learn": ["lip"], "test": [f"b{i}" for i in range(14)] + ["cup"], "sit": [],
          "switch": ["s0", "s1", "s2", "s3", "btn", "tip", "wrist"], "lips": ["tip"], "made": ["line", "top", "j1", "j2", "j3"], "end": ["sh", "el", "wr", "cup"]}
OPTIONAL = {"shoulder"}
PASSES = [4.95, 5.91, 6.83, 7.74, 8.9]  # when the five plinths go through the light (Baraka, Shosho, kettle, chair, arm), unless timeline.json says so in made.passes
# shots whose first or last frame is held for a few frames under a cut: (shot, which end)
EDGES = [("people", "last"), ("learn", "first"), ("learn", "last"), ("test", "first"), ("test", "last"), ("sit", "first"),
         ("lips", "last"), ("made", "first"), ("made", "last"), ("end", "first")]

FALLS = [("learn", "last"), ("test", "first")]

# ---- things that stand still, for labels and cuts: the shot's own camera puts them on the picture, so no 3D shot has to be made again for them
ease = lambda u: (lambda u: u * u * u * (10 - 15 * u + 6 * u * u))(min(1, max(0, u)))
mix = lambda a, b, k: [p + (q - p) * k for p, q in zip(a, b)]
LIP = (.112, 0, 1.13)  # Shosho's lips, in metres


def cam_open(t, T):
    if t < 4.3:
        k = ease(t / 4.3 * .8 + .1)
        return mix((1.02, .70, 1.21), (.84, .59, 1.17), k), mix((.185, -.035, 1.135), (.15, -.02, 1.14), k), 62, 1
    k = ease((t - 4.3) / 6.4)
    return mix((2.05, 1.02, 1.02), (1.60, 1.16, 1.2), k), mix((.27, -.02, .93), (.2, -.03, 1.0), k), 44, 1


def cam_learn(t, T):
    k = t / 14.4
    th, rad = math.radians(72 - 128 * ease(k * .92 + .04)), 2.0 - .42 * ease(k * 1.1)
    return (.28 + rad * math.cos(th), -.12 + rad * math.sin(th), 1.34 + .22 * math.sin(k * 3.0)), (.24, -.1, .99), 38, 1


def cam_switch(t, T):
    go = T["press"]["go"]
    if t < go + .1:
        k = ease(t / 5.6)
        return mix((.13, .02, 1.265), (.14, .03, 1.25), k), mix((.33, .33, .80), (.33, .32, .805), k), 30, .8
    k = ease((t - go) / 5.2)
    return mix((1.66, 1.41, 1.42), (1.54, 1.30, 1.38), k), mix((.34, .07, .965), (.32, .05, .975), k), 42, .8


def cam_lips(t, T):
    k = ease(t / 5.4 + .05)
    return mix((.66, 1.62, 1.13), (.50, 1.42, 1.15), k), mix((.15, -.05, 1.085), (.12, -.04, 1.095), k), 56, 1


# shot: (its camera, the text in blender/film_shots.py the camera was copied from, {point: where it is})
STILL = {
    "open": (cam_open, ["shoot(mixv((1.02,.70,1.21),(.84,.59,1.17),k),mixv((.185,-.035,1.135),(.15,-.02,1.14),k),62,"], {"wrap": (.108, -.02, 1.275)}),
    "learn": (cam_learn, ["th=math.radians(72-128*ease(k*.92+.04)); rad=2.0-.42*ease(k*1.1)", "shoot((.28+rad*math.cos(th),-.12+rad*math.sin(th),1.34+.22*math.sin(k*3.0)),(.24,-.1,.99),38,"],
              {"lip": LIP, "chair": (-.26, .22, .99), "kettle": (.64, .21, .845)}),
    "switch": (cam_switch, ["POV=((.13,.02,1.265),(.14,.03,1.25),(.33,.33,.80),(.33,.32,.805),30); SIDE=((1.66,1.41,1.42),(1.54,1.30,1.38),(.34,.07,.965),(.32,.05,.975),42)", "if t<PR['go']+.1: a=ease(t/5.6)", "else: a=ease((t-PR['go'])/5.2)"],
               {"lip": LIP, "kettle": (.64, .18, .82)}),
    "lips": (cam_lips, ["k=ease(t/5.4+.05)", "shoot(mixv((.66,1.62,1.13),(.50,1.42,1.15),k),mixv((.15,-.05,1.085),(.12,-.04,1.095),k),56,"], {"lip": LIP}),
}


def look(eye, target, lens, shake, t, p):
    """blender/film.py shoot() and project(): where the point p is in the picture, and how far away."""
    n = lambda k, a: a * shake * (math.sin(t * .83 + k * 2.1) + .6 * math.sin(t * 1.71 + k * 4.7) + .3 * math.sin(t * 3.1 + k)) / 1.9
    e = [eye[0] + n(1, .003), eye[1] + n(2, .003), eye[2] + n(3, .0025)]
    f = [target[i] + n(4 + i, .0016) - e[i] for i in range(3)]
    s = math.hypot(*f)
    f = [v / s for v in f]
    h = math.hypot(f[0], f[1])
    r = (f[1] / h, -f[0] / h, 0)
    u = (r[1] * f[2], -r[0] * f[2], r[0] * f[1] - r[1] * f[0])
    d = [p[i] - e[i] for i in range(3)]
    dot = lambda a: sum(x * y for x, y in zip(a, d))
    z = dot(f)
    return [round(960 + dot(r) / z * lens / 36 * 1920, 1), round(540 - dot(u) / z * lens / 36 * 1920, 1), round(z, 3)]


def add_still(shot, frames, track, code, T):
    """A point the clip's own track already has is not replaced. It is the test that the camera above is still the right one."""
    camera, lines, points = STILL[shot]
    if any(s not in code for s in lines):
        print(f"  ! {shot}: its camera has changed in film_shots.py, so {', '.join(points)} are left out and their labels stay hidden. Update STILL in tracks.py")
        return
    new = {p: [look(*camera(f / FPS, T), f / FPS, xyz) for f in range(frames)] for p, xyz in points.items()}
    off = max((abs(a[i] - b[i]) for p in new if p in track for a, b in zip(new[p], track[p]) for i in (0, 1)), default=None)
    if off is not None:
        print(f"  {shot}: worked-out points agree with the clip to {off:.1f} px" + ("" if off < 4 else ": TOO FAR, left out"))
        if off >= 4:
            return
    for p in new:
        track.setdefault(p, new[p])


def read_track(path, frames, want):
    """-> {point: [[x, y, depth] or None for every frame]}; gaps between known frames are filled in a straight line."""
    raw = {int(k): v for k, v in json.load(open(path, encoding="utf-8")).items()}
    out = {}
    for p in want:
        known = sorted(f for f in raw if p in raw[f] and 0 <= f < frames)
        if not known:
            print(f"  ! {path.name}: no point '{p}'" + (" (optional)" if p in OPTIONAL else ""))
            continue
        row = []
        for f in range(frames):
            a = max((k for k in known if k <= f), default=None)
            b = min((k for k in known if k >= f), default=None)
            if a is None or b is None:
                row.append(raw[b if a is None else a][p])
            elif a == b:
                row.append(raw[a][p])
            else:
                w = (f - a) / (b - a)
                row.append([raw[a][p][i] * (1 - w) + raw[b][p][i] * w for i in range(3)])
        out[p] = [[round(v[0], 1), round(v[1], 1), round(v[2], 3)] for v in row]
    return out


def clip(shot):
    """The full-size copy made by night_titles.py, when there is one that is newer than the clip; else the clip as it was rendered."""
    small, big = CLIPS / f"{shot}.mp4", CLIPS / "hd" / f"{shot}.mp4"
    return big if big.exists() and big.stat().st_mtime > small.stat().st_mtime else small


def picture_block(shot, dur, mode):
    grade = "data-color-grading='" + json.dumps(json.load(open(HF / "grade.json", encoding="utf-8")), separators=(",", ":")) + "'"
    if mode == "clips":
        return (f'<video id="{shot}-pic" class="clip pic" src="assets/3d/{clip(shot).relative_to(CLIPS).as_posix()}" muted playsinline data-start="0" data-duration="{dur}" '
                f'data-track-index="0" {grade}></video>')
    stills = sorted((int(p.stem.split("-")[1]), p.name) for p in PLATES.glob(f"{shot}-*.jpg") if p.stem.split("-")[1].isdigit())
    if not stills:
        sys.exit(f"no plates for {shot}")
    edges = [0.0] + [round((a[0] + b[0]) / 2 / FPS, 3) for a, b in zip(stills, stills[1:])] + [dur]
    return "\n        ".join(f'<img id="{shot}-pic{i}" class="clip pic" src="assets/plates/{n}" alt="" data-start="{edges[i]}" '
                             f'data-duration="{round(edges[i + 1] - edges[i], 3)}" data-track-index="0" {grade}>' for i, (_, n) in enumerate(stills))


def edge_stills(shots, has_clip):
    for shot, end in EDGES:
        dst = PLATES / f"edge-{shot}-{end}.jpg"
        if has_clip[shot]:
            f = 0 if end == "first" else shots[shot] - 1
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(clip(shot)), "-vf",
                            f"select=eq(n\\,{f}),scale=in_color_matrix=bt709:out_color_matrix=bt601:out_range=pc", "-frames:v", "1", "-q:v", "2", str(dst)], check=True)
        else:
            stills = sorted(PLATES.glob(f"{shot}-[0-9]*.jpg"), key=lambda p: int(p.stem.split("-")[1]))
            shutil.copy(stills[0] if end == "first" else stills[-1], dst)
        if (shot, end) in FALLS:  # the same picture, smeared the way a falling camera smears it
            from PIL import Image
            im = Image.open(dst).convert("RGB")
            w, h = im.size
            tall = Image.new("RGB", (w, h * 3))
            for k, part in enumerate([im.transpose(Image.FLIP_TOP_BOTTOM), im, im.transpose(Image.FLIP_TOP_BOTTOM)]):
                tall.paste(part, (0, h * k))
            soft = [tall.resize((w, 3 * k), Image.BOX).resize((w, h * 3), Image.BICUBIC) for k in (9, 27)]
            more = round(h * 240 / 1080)  # a little extra where the two falling pictures meet, so they can melt together
            Image.blend(*soft, 0.45).crop((0, h, w, 2 * h + more) if end == "last" else (0, h - more, w, 2 * h)).save(PLATES / f"edge-{shot}-{end}-fall.jpg", quality=88)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--standin")
    ap.add_argument("--clips", action="store_true")
    ap.add_argument("--plates", action="store_true")
    a = ap.parse_args()
    T = json.load(open(ROOT / "film" / "data" / "timeline.json", encoding="utf-8"))
    P = json.load(open(ROOT / "film" / "data" / "paths.json", encoding="utf-8"))
    shots = {s["id"]: round((s["end"] - s["start"]) * FPS) for s in T["shots"]}
    src = pathlib.Path(a.standin) if a.standin else CLIPS
    old = {}
    if OUT.exists():
        old = json.loads(re.search(r"^window\.MK = (\{.*\});$", OUT.read_text(encoding="utf-8"), re.M).group(1))
    tracks, real = {}, {}
    for shot, n in shots.items():
        f = src / f"{shot}-track.json"
        if f.exists():
            tracks[shot] = read_track(f, n, POINTS[shot])
            real[shot] = not a.standin
        else:
            tracks[shot] = {p: v for p, v in old.get("tracks", {}).get(shot, {}).items() if p in POINTS[shot]}
            real[shot] = old.get("real", {}).get(shot, False)
            if POINTS[shot]:
                print(f"  - no {f.name} in {src}: kept the {'real' if real[shot] else 'stand-in'} track")
    code = (ROOT / "blender" / "film_shots.py").read_text(encoding="utf-8")  # the picture's own try-number table and the moment the test starts moving
    for shot in STILL:
        add_still(shot, shots[shot], tracks[shot], code, T)
    shape = [[float(x), float(y)] for x, y in re.findall(r"\(([\d.]+),([\d.]+)\)", re.search(r"^SHAPE=\[(.*?)\]", code, re.M).group(1))]
    learn = [[x, y if y <= 40 else P["win"] if y == 2306 else P["tries"] if y == 2320 else round(40 + (y - 40) * (P["win"] - 40) / 2266)] for x, y in shape]  # as fitrun in film_shots.py
    data = {"learn": learn, "testgo": float(re.search(r"^TESTGO=([\d.]+)", code, re.M).group(1)), "real": real, "fps": FPS, "clock": {s["id"]: [s["start"], s["end"]] for s in T["shots"]}, "press": T["press"],
            "passes": next(s.get("passes") or PASSES for s in T["shots"] if s["id"] == "made"), "steps": next(s["steps"] for s in T["shots"] if s["id"] == "made"),
            "miss": [round(P["miss"][k]["reach"] * 100) for k in ("lean", "seat", "boy")], "win": P["win"], "kinds": "".join(map(str, P["kinds"])), "tracks": tracks}
    stand = [s for s, r in real.items() if not r and POINTS[s]]
    head = ("// Written by film/tools/tracks.py. Do not edit by hand.\n" + ("// STAND-IN TRACKS (not from the final clips): " + ", ".join(stand) if stand
            else "// Real tracks for every shot, from the rendered clips.") + "\n")
    OUT.write_text(head + "window.MK = " + json.dumps(data, separators=(",", ":")) + ";\n", encoding="utf-8", newline="\n")
    print(OUT.relative_to(ROOT), f"{OUT.stat().st_size // 1024} KB;", "stand-ins: " + ", ".join(stand) if stand else "all tracks are real")

    if not (a.clips or a.plates):
        return
    has_clip = {s: a.clips and (CLIPS / f"{s}.mp4").exists() for s in shots}
    edge_stills(shots, has_clip)
    for s in T["shots"]:
        f = HF / "compositions" / f"{s['id']}.html"
        block = picture_block(s["id"], round(s["end"] - s["start"], 6), "clips" if has_clip[s["id"]] else "plates")
        t = re.sub(r"(<!-- picture:start -->).*?(<!-- picture:end -->)", lambda m: f"{m.group(1)}\n        {block}\n        {m.group(2)}", f.read_text(encoding="utf-8"), flags=re.S)
        f.write_text(t, encoding="utf-8", newline="\n")
    f = HF / "compositions" / "cuts.html"
    g = json.dumps(json.load(open(HF / "grade.json", encoding="utf-8")), separators=(",", ":"))
    f.write_text(re.sub(r"data-color-grading='[^']*'", lambda m: f"data-color-grading='{g}'", f.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    print("clips:", ", ".join(s for s in shots if has_clip[s]) or "none", "| still pictures:", ", ".join(s for s in shots if not has_clip[s]) or "none")


main()
