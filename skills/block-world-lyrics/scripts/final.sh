# FMT=4x5 bash scripts/final.sh <name>-4x5  makes the 1080x1350 version in its own folders
# full-size render in two halves, then grade, encode, check. Waits for any other Blender to finish first. It resumes: frames already in out/final are NOT redrawn, so after changing the film use patch.sh, or move out/final away first.
cd "$(dirname "$0")/.."; B="${BLENDER_EXE:-blender}"; PY="${PYTHON:-python}"; n=${1:-film}; S=${2:-14}; X=${FMT:+-$FMT}; mkdir -p "out/final$X"
while tasklist //FI "IMAGENAME eq blender.exe" 2>/dev/null | grep -qi blender.exe; do sleep 10; done
N=$("$PY" -c "import json;print(int(json.load(open('audio/reel.json')).get('dur',40)*30))"); M=$((N*52/100)); echo "start $(date), $N frames"; D="$(pwd -W)/out/final$X"
"$B" -b -P scripts/film.py -- "$D" $S 100 0-$M > "out/final$X.1.log" 2>&1 &
"$B" -b -P scripts/film.py -- "$D" $S 100 $M-$N > "out/final$X.2.log" 2>&1 & wait
echo "rendered $(date)"; ls "out/final$X" | wc -l; rm -rf "out/graded$X"; "$PY" scripts/grade.py "out/final$X" "out/graded$X" && bash scripts/finish.sh "out/graded$X" "$n" && "$PY" scripts/verify.py "out/$n.mp4"; echo "done $(date)"
