# usage: look.sh <name> <samples> <pct> <framesA> [framesB] -> renders lists side by side, makes a labelled sheet
cd "$(dirname "$0")/.."; B="${BLENDER_EXE:-blender}"; PY="${PYTHON:-python}"; n=$1; rm -rf "out/$n"; mkdir -p "out/$n"; i=0
for fr in "${@:4}"; do i=$((i+1)); "$B" -b -P scripts/film.py -- "$(pwd -W)/out/$n" $2 $3 $fr > out/$n.$i.log 2>&1 & done; wait
grep -hE "Error|Traceback|line [0-9]+|shader.*fail" out/$n.*.log | head; grep -h "^FRAME" out/$n.*.log | tail -2
rm -rf "out/${n}_g"; "$PY" scripts/grade.py "out/$n" "out/${n}_g"; "$PY" scripts/sheet.py "out/${n}_g" "out/$n.jpg"
