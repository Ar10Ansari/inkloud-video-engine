"""python scripts/encode.py FRAMES_DIR OUT.mp4 [crf]  -> OUT.mp4 with the song, OUT-nosong.mp4 silent"""
import sys,subprocess,os
R=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..')); d,o=sys.argv[1:3]; crf=sys.argv[3] if len(sys.argv)>3 else '14'
n=len([f for f in os.listdir(d) if f.endswith('.png') and '.tmp' not in f]); print(n,'frames')
V=['-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset','slow','-crf',crf,'-maxrate','24M','-bufsize','48M','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv','-movflags','+faststart']
subprocess.run(['ffmpeg','-v','error','-y','-framerate','30','-i',d+'/%05d.png',*V,'-an',o[:-4]+'-nosong.mp4'],check=True)
subprocess.run(['ffmpeg','-v','error','-y','-i',o[:-4]+'-nosong.mp4','-i',R+'/audio/reel.wav','-c:v','copy','-af','volume=-1.6dB','-c:a','aac','-b:a','256k','-shortest','-movflags','+faststart',o],check=True)
print(os.path.getsize(o)/1e6,'MB')
