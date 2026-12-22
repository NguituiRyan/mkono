#!/usr/bin/env bash
# Puts the titles, callouts, cuts and grade on the 3D clips, and lays the sound under them. On this laptop, at night, one Chrome at a time.
#
#   bash film/tools/night_titles.sh --check                 look at the inputs only: clips, lengths, tracks, sound (a few seconds)
#   bash film/tools/night_titles.sh --stills                do this first: 24 stills, one for every title, label and cut -> film/out/titles/stills
#   bash film/tools/night_titles.sh --stop 08:00            the film -> film/out/titles/mkono-film.mp4
#   bash film/tools/night_titles.sh --only made,switch      only the 4-second parts that touch these shots
#   bash film/tools/night_titles.sh --thumb                 the thumbnail -> film/out/titles/mkono-thumb.png
#
# Run it again after a stop: finished parts are kept, and a part is made again only if something it shows has changed.
# The clips are 1600x900 (1440x810 is the smallest it takes). They are scaled once to 1920x1080 with Lanczos (film/hf/assets/3d/hd), so the titles, bloom and grain are made at full size.
cd "$(dirname "$0")/../.." && exec python film/tools/night_titles.py "$@"
