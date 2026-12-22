"""Feeds the HyperFrames film with what the 3D shots know.

  python film/tools/tracks.py                    real tracks from film/hf/assets/3d/*-track.json -> film/hf/assets/tracks.js
  python film/tools/tracks.py --clips            the same, and every shot shows film/hf/assets/3d/<shot>.mp4 (needs ffmpeg for the cut stills)
  python film/tools/tracks.py --plates           go back to the small still pictures in film/hf/assets/plates
  python film/tools/tracks.py --standin <folder> tracks from another folder, marked as stand-ins inside the file

A shot with no track file keeps the track it already has, and is named in the output. Nothing here is fetched while rendering.
"""
import argparse, json, pathlib, re, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
HF = ROOT / "film" / "hf"
OUT = HF / "assets" / "tracks.js"
CLIPS = HF / "assets" / "3d"
PLATES = HF / "assets" / "plates"
FPS = 30
POINTS = {"open": ["tip", "elbow"], "people": ["tip", "lip"], "learn": ["lip"], "test": [f"b{i}" for i in range(14)] + ["cup"], "sit": [],
          "switch": ["s0", "s1", "s2", "s3", "btn", "tip", "wrist"], "lips": ["tip"], "made": ["line", "top"], "end": ["sh", "el", "wr", "cup"]}
# shots whose first or last frame is held for a few frames under a cut: (shot, which end)
EDGES = [("people", "last"), ("learn", "first"), ("learn", "last"), ("test", "first"), ("test", "last"), ("sit", "first"),
         ("lips", "last"), ("made", "first"), ("made", "last"), ("end", "first")]

FALLS = [("learn", "last"), ("test", "first")]


def read_track(path, frames, want):
    """-> {point: [[x, y, depth] or None for every frame]}; gaps between known frames are filled in a straight line."""
    raw = {int(k): v for k, v in json.load(open(path, encoding="utf-8")).items()}
    out = {}
    for p in want:
        known = sorted(f for f in raw if p in raw[f] and 0 <= f < frames)
        if not known:
            print(f"  ! {path.name}: no point '{p}'")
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


def picture_block(shot, dur, mode):
    grade = "data-color-grading='" + json.dumps(json.load(open(HF / "grade.json", encoding="utf-8")), separators=(",", ":")) + "'"
    if mode == "clips":
        return (f'<video id="{shot}-pic" class="clip pic" src="assets/3d/{shot}.mp4" muted playsinline data-start="0" data-duration="{dur}" '
                f'data-track-index="0" {grade}></video>')
    stills = sorted((int(p.stem.split("-")[1]), p.name) for p in PLATES.glob(f"{shot}-*.jpg") if p.stem.split("-")[1].isdigit())
    if not stills:
        sys.exit(f"no plates for {shot}")
    edges = [0.0] + [round((a[0] + b[0]) / 2 / FPS, 3) for a, b in zip(stills, stills[1:])] + [dur]
    return "\n        ".join(f'<img id="{shot}-pic{i}" class="clip pic" src="assets/plates/{n}" alt="" data-start="{edges[i]}" '
                             f'data-duration="{round(edges[i + 1] - edges[i], 3)}" data-track-index="0" {grade}>' for i, (_, n) in enumerate(stills))


def edge_stills(shots, mode):
    for shot, end in EDGES:
        dst = PLATES / f"edge-{shot}-{end}.jpg"
        if mode == "clips":
            src = CLIPS / f"{shot}.mp4"
            n = shots[shot]
            f = 0 if end == "first" else n - 1
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf",
                            f"select=eq(n\\,{f}),scale=out_color_matrix=bt601:out_range=pc", "-frames:v", "1", "-q:v", "2", str(dst)], check=True)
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
            small = tall.resize((w, 3 * 9), Image.BOX).resize((w, h * 3), Image.BICUBIC)
            Image.blend(small, tall.resize((w, 3 * 27), Image.BOX).resize((w, h * 3), Image.BICUBIC), 0.45).crop((0, h, w, 2 * h + round(h * 240 / 1080)) if end == "last" else (0, h - round(h * 240 / 1080), w, 2 * h)).save(PLATES / f"edge-{shot}-{end}-fall.jpg", quality=88)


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
            tracks[shot] = old.get("tracks", {}).get(shot, {})
            real[shot] = old.get("real", {}).get(shot, False)
            if POINTS[shot]:
                print(f"  - no {f.name} in {src}: kept the {'real' if real[shot] else 'stand-in'} track")
    code = (ROOT / "blender" / "film_shots.py").read_text(encoding="utf-8")  # the picture's own try-number table and the moment the test starts moving
    learn = [[float(x), float(y)] for x, y in re.findall(r"\(([\d.]+),([\d.]+)\)", re.search(r"^LEARN=\[(.*)\]", code, re.M).group(1))]
    data = {"learn": learn, "testgo": float(re.search(r"^TESTGO=([\d.]+)", code, re.M).group(1)), "real": real, "fps": FPS, "clock": {s["id"]: [s["start"], s["end"]] for s in T["shots"]}, "press": T["press"],
            "wipes": next(s["wipes"] for s in T["shots"] if s["id"] == "made"), "steps": next(s["steps"] for s in T["shots"] if s["id"] == "made"),
            "win": P["win"], "kinds": "".join(map(str, P["kinds"])), "tracks": tracks}
    stand = [s for s, r in real.items() if not r and POINTS[s]]
    head = ("// Written by film/tools/tracks.py. Do not edit by hand.\n" + ("// STAND-IN TRACKS (not from the final clips): " + ", ".join(stand) if stand
            else "// Real tracks for every shot, from the rendered clips.") + "\n")
    OUT.write_text(head + "window.MK = " + json.dumps(data, separators=(",", ":")) + ";\n", encoding="utf-8", newline="\n")
    print(OUT.relative_to(ROOT), f"{OUT.stat().st_size // 1024} KB;", "stand-ins: " + ", ".join(stand) if stand else "all tracks are real")

    mode = "clips" if a.clips else "plates" if a.plates else None
    if mode:
        if mode == "clips":
            missing = [s for s in shots if not (CLIPS / f"{s}.mp4").exists()]
            if missing:
                sys.exit("these clips are not in film/hf/assets/3d yet: " + ", ".join(missing))
        edge_stills(shots, mode)
        for s in T["shots"]:
            f = HF / "compositions" / f"{s['id']}.html"
            if not f.exists():
                continue
            t = f.read_text(encoding="utf-8")
            block = picture_block(s["id"], round(s["end"] - s["start"], 6), mode)
            t = re.sub(r"(<!-- picture:start -->).*?(<!-- picture:end -->)", lambda m: f"{m.group(1)}\n        {block}\n        {m.group(2)}", t, flags=re.S)
            f.write_text(t, encoding="utf-8", newline="\n")
        f = HF / "compositions" / "cuts.html"
        if f.exists():
            g = json.dumps(json.load(open(HF / "grade.json", encoding="utf-8")), separators=(",", ":"))
            f.write_text(re.sub(r"data-color-grading='[^']*'", lambda m: f"data-color-grading='{g}'", f.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
        print("every shot now shows its", "clip" if mode == "clips" else "still pictures")


main()
