# usage: finish.sh <graded folder> <name>  -> out/<name>.mp4 (post this) and a silent copy for adding the song inside the Instagram app
cd "$(dirname "$0")/.."; g=$1; n=$2; ls "$g"/f*.png | wc -l
ffmpeg -v error -y -framerate 30 -i "$g/f%04d.png" -i audio/reel.wav -map 0:v -map 1:a -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" -c:v libx264 -preset slow -crf 17 -maxrate 18M -bufsize 30M -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:a aac -b:a 192k -shortest -movflags +faststart "out/$n.mp4"
ffmpeg -v error -y -i "out/$n.mp4" -map 0:v -c copy -movflags +faststart "out/$n-nosong.mp4"
