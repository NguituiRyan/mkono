"""Contact sheet of a clip: python film/tools/strip.py clip.mp4 out.jpg [columns] [rows] [start] [end]"""
import subprocess, sys
f, o = sys.argv[1:3]; c, r = (int(x) for x in (sys.argv[3:5] or (5, 4))); d = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout)
a = float(sys.argv[5]) if len(sys.argv) > 5 else 0; b = float(sys.argv[6]) if len(sys.argv) > 6 else d
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-threads', '2', '-ss', str(a), '-t', str(b - a), '-i', f, '-vf', f'fps={c * r}/{b - a:.4f},scale={1900 // c}:-1,tile={c}x{r}:padding=3', '-frames:v', '1', '-q:v', '3', o])
