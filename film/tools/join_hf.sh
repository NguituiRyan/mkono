#!/usr/bin/env bash
# Joins the rendered parts and lays the finished sound mix under them. The picture is copied, not re-encoded.
set -euo pipefail
g() { python3 -c "import json,sys;print(json.loads(sys.argv[1]).get(sys.argv[2],'') or '')" "$CFGJ" "$1"; }
CFGJ="$1"; mkdir -p out; NAME=$(g name); AUDIO=$(g audio); FPS=$(g fps)
ls parts/*.mp4 | sort | sed "s/.*/file '&'/" > list.txt; cat list.txt
if [ -n "$AUDIO" ]; then
  ffmpeg -y -loglevel error -f concat -safe 0 -i list.txt -i "$AUDIO" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -ar 48000 -shortest -movflags +faststart "out/$NAME.mp4"
else  # no mix file: decode each part's own sound and join it without gaps
  N=$(wc -l < list.txt); IN=(); F=""; k=0
  for p in $(ls parts/*.mp4 | sort); do IN+=(-i "$p"); F+="[$k:a]aresample=48000,asetpts=N/SR/TB[a$k];"; k=$((k+1)); done
  L=""; for ((i=0;i<N;i++)); do L+="[a$i]"; done
  ffmpeg -y -loglevel error -f concat -safe 0 -i list.txt -map 0:v -c copy out/v.mp4
  if ffmpeg -y -loglevel error "${IN[@]}" -filter_complex "$F${L}concat=n=$N:v=0:a=1[a]" -map "[a]" out/a.wav; then
    ffmpeg -y -loglevel error -i out/v.mp4 -i out/a.wav -c:v copy -c:a aac -b:a 256k -shortest -movflags +faststart "out/$NAME.mp4"; else mv out/v.mp4 "out/$NAME.mp4"; fi
  rm -f out/v.mp4 out/a.wav
fi
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "out/$NAME.mp4")
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,nb_frames -show_entries format=duration,size -of default=nw=1 "out/$NAME.mp4" | tee -a "$GITHUB_STEP_SUMMARY"
# contact sheets: one frame every 2 s, 5 across
ffmpeg -y -loglevel error -i "out/$NAME.mp4" -vf "fps=1/2,scale=640:-1,tile=5x6:padding=6:color=white" -q:v 3 "out/$NAME-sheet-%02d.jpg"
ffmpeg -y -loglevel error -i "out/$NAME.mp4" -vf scale=1280:-2 -c:v libx264 -preset veryfast -crf 25 -c:a aac -b:a 128k -movflags +faststart "out/$NAME-preview.mp4"
