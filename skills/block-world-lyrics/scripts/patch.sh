# re-render only some ranges after a change: patch.sh <name> <samples> <rangesA> <rangesB>   e.g. 248-420+570-700 700-826
cd "$(dirname "$0")/.."; B="${BLENDER_EXE:-blender}"; PY="${PYTHON:-python}"; n=$1; X=${FMT:+-$FMT}; F="out/patch${X}_$(date +%H%M%S)"; mkdir -p "$F"; D="$(pwd -W)/$F"
while tasklist //FI "IMAGENAME eq blender.exe" 2>/dev/null | grep -qi blender.exe; do sleep 5; done
"$B" -b -P scripts/film.py -- "$D" $2 100 $3 > "$F.1.log" 2>&1 &
"$B" -b -P scripts/film.py -- "$D" $2 100 $4 > "$F.2.log" 2>&1 & wait
echo "new frames $(ls "$F" | wc -l)"; cp "$F"/f*.png "out/final$X/"; G="${F}_graded"
"$PY" scripts/grade.py "out/final$X" "$G" && bash scripts/finish.sh "$G" "$n" && "$PY" scripts/verify.py "out/$n.mp4"; echo "graded frames in $G"
