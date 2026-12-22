# Runs one Blender job at low priority and really stops it at the time limit. python blender/r.py <seconds> <shot> [args...]   (env: OUT RES SAMPLES GPU)
import subprocess,sys,os,re,threading,time
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); lim=float(sys.argv[1]); c=[r'C:\Program Files\Blender Foundation\Blender 5.0\blender.exe','-b']+(['--gpu-backend',os.environ['GPU']] if os.environ.get('GPU') else [])+['-P',os.path.join(root,'blender','film.py'),'--']+sys.argv[2:]
p=subprocess.Popen(c,cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace',creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS); k=threading.Timer(lim,p.kill); k.start()
for l in p.stdout:
    if re.search(r'^F |^SHOT|rror|line \d',l) and 'Deprec' not in l: print(l.rstrip(),flush=True)
k.cancel(); print('exit',p.wait(),flush=True)
