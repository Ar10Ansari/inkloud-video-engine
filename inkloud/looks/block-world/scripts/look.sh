# usage: look.sh <name> <samples> <pct> <framesA> [framesB] -> renders lists side by side, makes a labelled sheet
cd "$(dirname "$0")/.."; B="${BLENDER_EXE:-blender}"; PY="${PYTHON:-python}"
if [ -n "$STYLE" ] && [ "$STYLE" != classic ]; then "$PY" scripts/style.py || exit 1; SX="-$STYLE"; VX=$("$PY" scripts/style.py variant) || exit 1; else SX=; VX=; fi   # each style keeps its own folders
n=$1$SX; rm -rf "out/$n"; mkdir -p "out/$n"; i=0
for fr in "${@:4}"; do i=$((i+1)); "$B" -b -P scripts/film.py -- "$(pwd -W)/out/$n" $2 $3 $fr > out/$n.$i.log 2>&1 & done; wait
grep -hE "Error|Traceback|line [0-9]+|shader.*fail" out/$n.*.log | head; grep -h "^FRAME" out/$n.*.log | tail -2
rm -rf "out/$n${VX}_g"; "$PY" scripts/grade.py "out/$n" "out/$n${VX}_g"; "$PY" scripts/sheet.py "out/$n${VX}_g" "out/$n$VX.jpg"
