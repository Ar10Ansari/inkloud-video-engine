# time and picture of one switch set: ab.sh <tag> <LOOK> <frames>
cd "$(dirname "$0")/.."; B="${BLENDER_EXE:-blender}"; PY="${PYTHON:-python}"
if [ -n "$STYLE" ] && [ "$STYLE" != classic ]; then "$PY" scripts/style.py || exit 1; SX="-$STYLE"; VX=$("$PY" scripts/style.py variant) || exit 1; else SX=; VX=; fi   # each style keeps its own folders
set -- "$1$SX" "${@:2}"; mkdir -p "out/ab_$1"; rm -f "out/ab_$1"/f*; LOOK=$2 "$B" -b -P scripts/film.py -- "$(pwd -W)/out/ab_$1" 14 100 $3 > "out/ab_$1.log" 2>&1
rm -rf "out/ab_$1${VX}_g"; LOOK=$2 "$PY" scripts/grade.py "out/ab_$1" "out/ab_$1${VX}_g"; echo "$1: $(grep -h ^FRAME out/ab_$1.log | tail -n +2 | awk '{s+=$3;n++}END{printf "%.2f s/frame over %d",s/n,n}') $(grep -h ^BAKE out/ab_$1.log | cut -c1-60) $(grep -c Error out/ab_$1.log) errors"
