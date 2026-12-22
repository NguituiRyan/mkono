"""See night_titles.sh. The film is made in parts of 120 frames (4 s): each is one HyperFrames render of a time range, checked, then kept."""
import argparse, datetime as dt, glob, hashlib, json, os, pathlib, re, shutil, subprocess, sys, time

ROOT = pathlib.Path(__file__).resolve().parents[2]
HF, OUT = ROOT / "film/hf", ROOT / "film/out/titles"
CLIPS, HD, PARTS = HF / "assets/3d", HF / "assets/3d/hd", OUT / "parts"
FPS, STEP, VERSION = 30, 120, "0.10.60"
P = argparse.ArgumentParser()
P.add_argument("--check", action="store_true"); P.add_argument("--stills", nargs="?", const="auto"); P.add_argument("--thumb", action="store_true"); P.add_argument("--join", action="store_true")
P.add_argument("--stop", help="HH:MM, start no part that would run past it"); P.add_argument("--only", default=""); P.add_argument("--mb", type=int, default=2200, help="memory limit for one render")
a = P.parse_args()
os.chdir(ROOT); PARTS.mkdir(parents=True, exist_ok=True)
T = json.load(open("film/data/timeline.json", encoding="utf-8")); SHOTS = {s["id"]: (s["start"], s["end"]) for s in T["shots"]}; TOTAL = round(T["total"] * FPS)
ENV = {**os.environ, "HYPERFRAMES_NO_TELEMETRY": "1", "HYPERFRAMES_NO_UPDATE_CHECK": "1", "PRODUCER_LOW_MEMORY_MODE": "true"}


def log(*x):
    s = time.strftime("%a %H:%M:%S ") + " ".join(map(str, x)); print(s, flush=True); open(OUT / "titles.log", "a", encoding="utf-8").write(s + "\n")


def probe(f):  # -> width, height, frames, seconds
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,nb_frames:format=duration", "-of", "json", str(f)], capture_output=True, text=True)
    if r.returncode: return 0, 0, 0, 0.0
    j = json.loads(r.stdout); v = next((s for s in j["streams"] if s["codec_type"] == "video"), {}); return v.get("width", 0), v.get("height", 0), int(v.get("nb_frames", 0) or 0), float(j["format"].get("duration", 0))


def turn(cmd, mb, **k):  # wait for our turn on the laptop, run at low priority, stop it if it grows too big
    return subprocess.run([sys.executable, "film/tools/one.py", "-m", str(mb), *map(str, cmd)], **k).returncode


def hyperframes():  # the copy that is already on this machine: nothing is downloaded
    for p in glob.glob(str(pathlib.Path.home() / "AppData/Local/npm-cache/_npx/*/node_modules/hyperframes")):
        if json.load(open(p + "/package.json", encoding="utf-8"))["version"] == VERSION: return [shutil.which("node"), p + "/dist/cli.js"]
    sys.exit(f"HyperFrames {VERSION} is not in the npx cache")


def check():
    bad = []
    for s, (t0, t1) in SHOTS.items():
        f, want = CLIPS / f"{s}.mp4", round((t1 - t0) * FPS)
        if not f.exists(): bad.append(f"{s}: no clip"); continue
        w, h, n, _ = probe(f); tr = CLIPS / f"{s}-track.json"
        if n != want: bad.append(f"{s}: {n} frames, the clock needs {want}")
        if w < 1440 or w * 9 != h * 16: bad.append(f"{s}: {w}x{h}, a draft? The spec asks for 1440x810 or larger")
        if s != "sit" and not tr.exists(): bad.append(f"{s}: no track file")
    w = probe("film/audio/mix.wav")[3]
    if abs(w - TOTAL / FPS) > 0.05: bad.append(f"mix.wav is {w:.3f} s, the film is {TOTAL / FPS:.3f} s")
    print("\n".join("  ! " + b for b in bad) or f"  all {len(SHOTS)} clips, their tracks and the sound fit the clock"); return not bad


def prepare():  # clips at full size, their tracks, and the held frames under the cuts
    HD.mkdir(exist_ok=True)
    for s in SHOTS:
        src, dst = CLIPS / f"{s}.mp4", HD / f"{s}.mp4"
        if not src.exists() or (dst.exists() and dst.stat().st_mtime > src.stat().st_mtime and probe(dst)[2] == probe(src)[2]): continue
        log("scaling", s, "to 1920x1080"); tmp = HD / f"{s}.tmp.mp4"
        r = turn(["ffmpeg", "-y", "-loglevel", "error", "-threads", 2, "-i", src, "-vf", "scale=1920:1080:flags=lanczos+accurate_rnd+full_chroma_int:in_color_matrix=bt709:out_color_matrix=bt709", "-c:v", "libx264", "-preset", "medium", "-crf", 10, "-g", 30,
                  "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-movflags", "+faststart", "-an", tmp], 1200)
        if r: sys.exit(f"scaling {s} failed")
        os.replace(tmp, dst)
    if turn([sys.executable, "film/tools/tracks.py", "--clips"], 600): sys.exit("tracks.py failed")


def key(f0, f1):  # everything a part can show, as one number: the part is made again only when this changes
    h = hashlib.sha1(f"{f0}-{f1}".encode()); t0, t1 = f0 / FPS - 0.5, f1 / FPS + 0.5; files = [HF / "index.html", *(HF / "assets").glob("*.*"), HF / "compositions/cuts.html"]
    for s, (p, q) in SHOTS.items():
        if q > t0 and p < t1: files += [HF / f"compositions/{s}.html", HD / f"{s}.mp4", *sorted((HF / "assets/plates").glob(f"edge-{s}-*.jpg"))]
    for f in sorted(files):
        if f.exists(): h.update(f.name.encode()); h.update(str(f.stat().st_size).encode() if f.suffix == ".mp4" else f.read_bytes()); h.update(str(int(f.stat().st_mtime)).encode() if f.suffix == ".mp4" else b"")
    return h.hexdigest()


def stills():
    at = {"open": [2.5, 6.1, 8.6], "people": [4.2, 7.95, 9.15, 11.4], "learn": [2.4, 4.1, 9.0, 13.2], "test": [6.6, 9.6], "switch": [3.6, 6.4, 8.9], "made": [6.9, 10.7], "end": [3.4, 10.0]}
    cuts = [SHOTS[s][0] for s in ("learn", "sit", "lips", "end")]; times = sorted([SHOTS[s][0] + t for s, l in at.items() for t in l] + [c - 0.034 for c in cuts] + [SHOTS["lips"][0]]) if a.stills == "auto" else [float(x) for x in a.stills.split(",")]
    d = OUT / "stills"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True); shutil.rmtree(HF / "snapshots", ignore_errors=True); t0 = time.time()
    r = turn([*hyperframes(), "snapshot", "film/hf", "--at", ",".join(f"{round(t * FPS) / FPS:.4f}" for t in times)], a.mb, env=ENV)
    for f in (HF / "snapshots").rglob("*.png"): shutil.move(str(f), d / f.name)
    n = len(list(d.glob("*.png"))); log("stills:", n, "of", len(times), f"in {time.time() - t0:.0f} s ->", d); return 0 if r == 0 and n >= len(times) else 1


def thumb():
    still, back = ROOT / "film/out/night/thumb/frames/00001.png", HF / "assets/plates/thumb.jpg"
    if still.exists() and turn(["ffmpeg", "-y", "-loglevel", "error", "-i", still, "-q:v", 2, back], 450): return 1
    exe = next(iter(glob.glob(str(pathlib.Path.home() / ".cache/hyperframes/chrome/**/chrome-headless-shell.exe"), recursive=True) + glob.glob(str(pathlib.Path.home() / ".cache/hyperframes/chrome/**/chrome.exe"), recursive=True)), None)
    if not exe: sys.exit("no Chrome in the HyperFrames cache")
    f = OUT / "mkono-thumb.png"; f.unlink(missing_ok=True)
    turn([exe, "--headless", "--hide-scrollbars", "--force-device-scale-factor=1", "--allow-file-access-from-files", "--window-size=1920,1080", "--virtual-time-budget=20000", f"--screenshot={f}", (HF / "thumb.html").as_uri()], a.mb)
    if not f.exists(): return 1
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(f), "-q:v", "2", str(f.with_suffix(".jpg"))]); log("thumbnail", f.with_suffix(".jpg"), f"{f.with_suffix('.jpg').stat().st_size // 1024} KB (YouTube's limit is 2 MB)", "" if still.exists() else "over the small stand-in picture"); return 0


def join(parts):
    lst = OUT / "list.txt"; lst.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in parts)); film = OUT / "mkono-film.mp4"
    r = turn(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", 0, "-i", lst, "-i", "film/audio/mix.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-ar", 48000, "-movflags", "+faststart", film], 450)
    w, h, n, sec = probe(film); ok = r == 0 and (w, h, n) == (1920, 1080, TOTAL) and abs(sec - TOTAL / FPS) < 0.06
    log("film:", film, f"{w}x{h}, {n} of {TOTAL} frames, {sec:.3f} s, {film.stat().st_size / 1e6:.0f} MB", "OK" if ok else "WRONG LENGTH OR SIZE")
    turn(["ffmpeg", "-y", "-loglevel", "error", "-threads", 1, "-i", film, "-vf", "fps=1/2,scale=640:-1,tile=5x9:padding=6:color=white", "-frames:v", 1, "-q:v", 3, OUT / "sheet.jpg"], 700); return 0 if ok else 1


def render():
    now = time.time(); stop = None
    if a.stop: t = dt.datetime.combine(dt.date.today(), dt.time(*map(int, a.stop.split(":")))).timestamp(); stop = t if t > now else t + 86400
    only = [SHOTS[s] for s in a.only.split(",") if s]; todo, parts, took = [], [], 0
    for i, f0 in enumerate(range(0, TOTAL, STEP)):
        f1 = min(TOTAL, f0 + STEP); p = PARTS / f"part-{i:03d}.mp4"; parts.append(p); k = key(f0, f1); old = p.with_suffix(".key")
        if p.exists() and probe(p)[2] == f1 - f0 and old.exists() and old.read_text() == k: continue
        if only and not any(q * FPS > f0 and r * FPS < f1 for r, q in only): continue
        todo.append((f0, f1, p, k))
    log(f"{len(todo)} of {len(parts)} parts to make" + (f", stop at {a.stop}" if stop else "")); fails = 0
    for j, (f0, f1, p, k) in enumerate(todo):
        if stop and time.time() + took * 1.3 > stop: log("stop time: run the same command again to carry on"); return 2
        t0 = time.time(); tmp = PARTS / "now.mp4"; tmp.unlink(missing_ok=True)
        turn([*hyperframes(), "render", "film/hf", "--start", f"{f0 / FPS:.6f}", "--end", f"{f1 / FPS:.6f}", "--fps", FPS, "--crf", 14, "--workers", 1, "--low-memory-mode", "--no-browser-gpu", "--video-frame-format", "png",
              "--player-ready-timeout", 300000, "--protocol-timeout", 900000, "--browser-timeout", 300, "--quiet", "-o", tmp], a.mb, env=ENV)
        w, h, n, _ = probe(tmp) if tmp.exists() else (0, 0, 0, 0); took = time.time() - t0
        if (w, h, n) != (1920, 1080, f1 - f0):
            fails += 1; log(p.stem, f"FAILED: {w}x{h}, {n} of {f1 - f0} frames, {took:.0f} s")
            if fails == 3: log("three failures: stopping"); return 1
            continue
        os.replace(tmp, p); p.with_suffix(".key").write_text(k); log(p.stem, f"{f0 / FPS:.2f} to {f1 / FPS:.2f} s made in {took:.0f} s; {len(todo) - j - 1} left, about {(len(todo) - j - 1) * took / 3600:.1f} h")
    if fails or not all(p.exists() for p in parts): log("some parts are missing: run the same command again"); return 1
    return join(parts)


ok = check()
if a.check: sys.exit(0 if ok else 1)
if a.thumb: sys.exit(thumb())
if a.join: sys.exit(join(sorted(PARTS.glob("part-*.mp4"))))
if not ok and not a.stills: sys.exit("not rendering until the inputs are right")
prepare(); sys.exit(stills() if a.stills else render())
