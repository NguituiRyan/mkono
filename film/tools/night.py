"""Renders the film's Blender shots on this laptop at night: one Blender at a time, in short runs, and it carries on where it stopped.

python film/tools/night.py --start 2026-12-23T23:00 --stop 08:00 [--config film/night.json] [--only open,lips] [--dry]
Frames: film/out/night/<shot>/frames. A finished shot is joined into film/hf/assets/3d/<shot>.mp4 with its <shot>-track.json.
It ends at the stop time, stops only the Blender it started, and never touches frames that are already there."""
import argparse, ctypes, datetime as dt, json, os, pathlib, subprocess, sys, time
P = argparse.ArgumentParser(); P.add_argument("--stop", required=True); P.add_argument("--start"); P.add_argument("--config", default="film/night.json"); P.add_argument("--only", default="")
P.add_argument("--dry", action="store_true"); P.add_argument("--blender", default=r"C:\Program Files\Blender Foundation\Blender 5.0\blender.exe"); P.add_argument("--out", default="film/out/night"); a = P.parse_args()
ROOT = pathlib.Path(__file__).resolve().parents[2]; os.chdir(ROOT); cfg = json.load(open(a.config, encoding="utf-8")); OUT = ROOT / a.out; OUT.mkdir(parents=True, exist_ok=True)
def at(s, after): # a full date and time, or the next time the clock shows HH:MM
    if "T" in s: return dt.datetime.fromisoformat(s).timestamp()
    t = dt.datetime.combine(dt.datetime.fromtimestamp(after).date(), dt.time(*map(int, s.split(":")))).timestamp(); return t if t > after else t + 86400
now = time.time(); start = at(a.start, now) if a.start else now; stop = at(a.stop, start)
def log(*x): s = time.strftime("%a %H:%M:%S ") + " ".join(map(str, x)); print(s, flush=True); open(OUT / "night.log", "a", encoding="utf-8").write(s + "\n")
good = lambda p: p.exists() and p.stat().st_size > 1000 and p.read_bytes()[-8:-4] == b"IEND" # a whole PNG, not one cut off by a stop
jobs = []
for s in cfg["scenes"]:
    s = {**{k: v for k, v in cfg.items() if k != "scenes"}, **s}; s = dict(engine="CYCLES", format="PNG", denoise=True, alpha=False, fps=30, scale=100) | s
    if a.only and s["name"] not in a.only.split(","): continue
    s["all"] = s.get("stills") or list(range(s["frames"][0], s["frames"][1] + 1)); jobs.append(s)
def todo(s): return [f for f in s["all"] if not good(OUT / s["name"] / "frames" / f"{f:05d}.png")]
def join(s):
    d = OUT / s["name"]; F = d / "frames"
    if "stills" in s: return
    to = ROOT / cfg.get("clips", "film/hf/assets/3d"); to.mkdir(parents=True, exist_ok=True); n = s["name"]
    tr = {f: json.load(open(F / f"{f:05d}.json")) for f in s["all"] if (F / f"{f:05d}.json").exists()}
    if tr: json.dump(tr, open(to / f"{n}-track.json", "w"))
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-start_number", str(s["all"][0]), "-i", str(F / "%05d.png"), "-frames:v", str(len(s["all"])), "-c:v", "libx264", "-preset", "slow", "-crf", "11", "-pix_fmt", "yuv420p", "-g", "30",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-movflags", "+faststart", str(to / f"{n}.mp4")])
    log(n, "joined" if r.returncode == 0 else "JOIN FAILED", len(s["all"]), "frames")
if a.dry:
    for s in jobs: print(f"{s['name']:8} {len(todo(s)):4} of {len(s['all']):4} left  {s['width']}x{s['height']} {s['samples']} samples")
    print("start", dt.datetime.fromtimestamp(start), "stop", dt.datetime.fromtimestamp(stop)); sys.exit()
if start > now: log("waiting until", dt.datetime.fromtimestamp(start).strftime("%a %H:%M")); time.sleep(max(0, start - time.time()))
if os.name == "nt": ctypes.windll.kernel32.SetThreadExecutionState(0x80000001) # keep the laptop awake while this runs
total = sum(len(todo(s)) for s in jobs); done, t0, fails = 0, time.time(), 0; log("start:", total, "frames to render, stop at", dt.datetime.fromtimestamp(stop).strftime("%a %H:%M"))
for s in jobs:
    d = OUT / s["name"]; (d / "frames").mkdir(parents=True, exist_ok=True); last = 90
    while (T := todo(s)) and fails < 3 and time.time() < stop - 240:
        part = {k: v for k, v in s.items() if k not in ("stills", "frames", "all", "chunk")} | {"list": T[: s.get("chunk", 80)]}; got = 0; f0 = time.time()
        cmd = [a.blender] if not a.blender.endswith(".py") else [sys.executable, a.blender]
        p = subprocess.Popen(cmd + ["-b", "--factory-startup", "--python-exit-code", "1", "-P", str(ROOT / s["file"]), "-P", str(ROOT / "film/tools/render_frames.py"), "--", *map(str, s.get("args", []))],
            cwd=d, env={**os.environ, "PART": json.dumps({"s": part})}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        tail = []
        for line in p.stdout:
            tail = (tail + [line.rstrip()])[-12:]
            if not line.startswith("FRAME "): continue
            got += 1; done += 1; last = float(line.split()[2].rstrip("s")); left = total - done; per = (time.time() - t0) / done
            if got == 1 or done % 20 == 0: log(s["name"], line.strip(), f"| {per:.0f}s a frame overall, {left} left, about {left * per / 3600:.1f} h")
            if time.time() + last * 1.5 > stop: log("stop time"); p.terminate(); break
        p.wait()
        if got == 0: fails += 1; log(s["name"], "NO FRAMES, exit", p.returncode, *tail)
        else: fails = 0
    if not todo(s): join(s)
    if time.time() + last * 1.5 > stop - 240 or fails >= 3: break
left = {s["name"]: len(todo(s)) for s in jobs if todo(s)}; log("end:", done, "frames in", f"{(time.time() - t0) / 3600:.1f} h; left:", left or "nothing"); sys.exit(1 if fails >= 3 else 0)
