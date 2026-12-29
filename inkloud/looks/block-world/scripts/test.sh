# test clip: test.sh <name> <from> <to> [samples]  -> out/<name>.mp4 with sound, and out/<name>-compare.mp4 beside the old look when BEFORE=<graded folder> is set
cd "$(dirname "$0")/.."; B="${BLENDER_EXE:-blender}"; PY="${PYTHON:-python}"
if [ -n "$STYLE" ] && [ "$STYLE" != classic ]; then "$PY" scripts/style.py || exit 1; SX="-$STYLE"; VX=$("$PY" scripts/style.py variant) || exit 1; else SX=; VX=; fi   # each style keeps its own folders
n=$1$SX; a=$2; b=$3; m=$(((a+b)/2)); mkdir -p "out/$n"; D="$(pwd -W)/out/$n"; s=$(date +%s)
while tasklist //FI "IMAGENAME eq blender.exe" 2>/dev/null | grep -qi "^blender.exe"; do sleep 5; done
"$B" -b -P scripts/film.py -- "$D" ${4:-14} 100 $a-$m > "out/$n.1.log" 2>&1 &
"$B" -b -P scripts/film.py -- "$D" ${4:-14} 100 $m-$b > "out/$n.2.log" 2>&1 & wait
e=$(date +%s); [ -n "$SX" ] && rm -rf "out/$n${VX}_g"; "$PY" scripts/grade.py "out/$n" "out/$n${VX}_g"; g=$(date +%s); echo "render $((e-s)) s, finish $((g-e)) s, $(ls out/$n${VX}_g | wc -l) frames, shadow warnings $(cat out/$n.*.log | grep -c 'Shadow buffer')"
T=$("$PY" -c "print($a/30)"); X="-c:v libx264 -preset medium -crf 17 -pix_fmt yuv420p -c:a aac -b:a 192k -shortest -movflags +faststart"
ffmpeg -v error -y -framerate 30 -start_number $a -i "out/$n${VX}_g/f%04d.png" -ss $T -i audio/reel.wav -map 0:v -map 1:a $X "out/$n$VX.mp4"
[ -n "$BEFORE" ] && ffmpeg -v error -y -framerate 30 -start_number $a -i "$BEFORE/f%04d.png" -framerate 30 -start_number $a -i "out/$n${VX}_g/f%04d.png" -ss $T -i audio/reel.wav -filter_complex "[0:v][1:v]hstack=shortest=1,format=yuv420p[v]" -map "[v]" -map 2:a $X "out/$n$VX-compare.mp4"; ls -la out/$n*.mp4
