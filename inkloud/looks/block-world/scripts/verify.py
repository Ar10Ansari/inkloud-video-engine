"""Checks a finished reel: size, length, black or frozen stretches, join and hits. Usage: python verify.py <mp4>"""
import json, os, subprocess as sp, sys, numpy as np
p = sys.argv[1]; J = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "audio", "reel.json")))
print(sp.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height,r_frame_rate,nb_frames,duration,pix_fmt:format=duration,size", "-of", "compact", p], capture_output=True, text=True).stdout)
W, H = 108, 192; q = sp.run(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', p], capture_output=True, text=True).stdout.strip().split(','); H = 108 * int(q[1]) // int(q[0]); a = np.frombuffer(sp.run(["ffmpeg", "-v", "error", "-i", p, "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout, np.uint8).reshape(-1, H, W, 3).astype(np.float32)
d = np.abs(np.diff(a, axis=0)).mean((1, 2, 3)); m = a.mean((1, 2, 3))
print("frames", len(a), "| identical pairs", [round((i + 1) / 30, 2) for i in np.where(d < .02)[0]], "| black", [round(i / 30, 2) for i in np.where(m < 1.2)[0]][:12])
top = np.argsort(d)[::-1][:14]; print("biggest changes", sorted((round((i + 1) / 30, 2), round(float(d[i]), 1)) for i in top))
on = [o[0] for o in J["onsets"] if o[1] > 1.9]; print("strong onsets", on)
q = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "audio", "plan.json")
if os.path.exists(q): print("planned moments and the largest picture change within two frames of each:", [(m["name"], round(m["song"], 2), round(float(d[max(0, int(m["song"] * 30 + .5) - 3):int(m["song"] * 30 + .5) + 2].max(initial=0)), 1)) for m in json.load(open(q))["moments"][1:-1]])
r = sp.run(["ffmpeg", "-hide_banner", "-i", p, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr; print([l.strip() for l in r.splitlines() if "I:" in l or "Peak:" in l][-2:])
