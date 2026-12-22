# quick looks: bash blender/t.sh <shot> <frames,comma> ...   (low resolution, into film/out/test/<shot>)
cd "$(dirname "$0")/.."; BL="/c/Program Files/Blender Foundation/Blender 5.0/blender.exe"
while [ $# -gt 1 ]; do OUT="$(cygpath -w $PWD/film/out/test/$1)" RES=${RES:-40} SAMPLES=${SAMPLES:-8} "$BL" -b -t 6 -P blender/film.py -- $1 $2 2>&1 | grep --line-buffered -E "^F |^SHOT|rror|line [0-9]" ; shift 2; done
