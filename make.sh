#!/usr/bin/env bash
# Rebuilds everything that shows a 3D model, in order: web models, demo, film, images. Run from this folder with Git Bash: bash make.sh
# Takes about ten minutes. Look at media/images afterwards: if a person or the chair faces the wrong way, set YAW (default 90) for that model in blender/build_web.py.
# Add MESHY=1 to refuse to go on until all five Meshy models are in models/meshy/.
set -e; cd "$(dirname "$0")"; mkdir -p film/out media; BL="/c/Program Files/Blender Foundation/Blender 5.0/blender.exe"; PY="$LOCALAPPDATA/Programs/Python/Python312/python.exe"; missing=""
for n in arm chair kettle shosho baraka; do [ -f "models/meshy/$n.glb" ] || missing="$missing $n"; done
[ -n "$missing" ] && echo "Not from Meshy yet:$missing" && [ -n "$MESHY" ] && exit 1
echo "1/6 web models"; for n in arm chair kettle shosho baraka; do "$BL" -b -t 6 -P blender/build_web.py -- $n 2>&1 | grep -E "^WEB|^MESHY|Error" | tee film/out/web-$n.log || true; if [ -n "$MESHY" ]; then grep -q "^WEB $n from Meshy" film/out/web-$n.log || { echo "$n did not build from Meshy"; exit 1; }; fi; done
echo "2/6 checks and build"; (cd app && npx vitest run 2>&1 | tail -4 && npm run build 2>&1 | grep -E "error|built" && npx vite build --mode film 2>&1 | grep -E "error|built")
echo "3/6 sound"; "$PY" film/sound.py
echo "4/6 film frames, about five minutes"; (cd app && npx vite preview --mode film --outDir ../film/out/site --port 5190 --strictPort >/dev/null 2>&1 &) ; curl -s --retry 20 --retry-delay 1 --retry-connrefused -o /dev/null http://localhost:5190/film.html
rm -rf film/out/frames; node film/render.mjs shots open,test,sit & node film/render.mjs shots people,lips,made & node film/render.mjs shots learn,switch,end & wait
echo "5/6 film"; ffmpeg -y -v error -framerate 30 -i film/out/frames/%05d.jpg -i film/out/mix.wav -c:v libx264 -preset veryfast -crf 16 -pix_fmt yuv420p -color_range tv -c:a aac -b:a 192k -af loudnorm=I=-15:TP=-1.5:LRA=11,aresample=48000 -movflags +faststart -shortest media/mkono-film.mp4
echo "6/6 images"; node film/stills.mjs film; python film/layout.py; echo "Done. The phone pictures need the demo running: npm run dev in app/, then node film/stills.mjs phone && python film/layout.py"
