"""Pulls clips made by film-blender runs into the HyperFrames project, so big files never go in git.
cfg.assets = [{"run": 123, "artifact": "clip-board", "to": "film/hf/assets/3d"}]"""
import json, os, pathlib, subprocess, sys
for a in json.loads(sys.argv[1]).get("assets", []):
    pathlib.Path(a["to"]).mkdir(parents=True, exist_ok=True)
    subprocess.run(["gh", "run", "download", str(a["run"]), "-n", a["artifact"], "-D", a["to"], "-R", os.environ["GITHUB_REPOSITORY"]], check=True)
    print(a["artifact"], [p.name for p in pathlib.Path(a["to"]).iterdir()])
