# Narration with the local Kokoro voice (af_heart), one file per sentence so captions line up exactly. Python 3.12.
import json, os, sys, numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
H=os.path.expanduser('~/.cache/hyperframes/tts'); K=Kokoro(H+'/models/kokoro-v1.0.onnx',H+'/voices/voices-v1.0.bin'); D=os.path.dirname(os.path.abspath(__file__)); os.makedirs(D+'/voice',exist_ok=True)
lines=json.load(open(D+'/lines.json',encoding='utf-8')); out={}
for shot,sents in lines:
    out[shot]=[]
    for i,t in enumerate(sents):
        ph=K.tokenizer.phonemize(t,'en-us'); 
        if 'Mkono' in t: ph=ph.replace(K.tokenizer.phonemize('Mkono','en-us').strip(),'əmkˈoʊnoʊ')
        a,sr=K.create(ph,voice='af_heart',speed=1.0,is_phonemes=True); a=np.asarray(a,dtype=np.float32); L=np.where(np.abs(a)>.008)[0]; a=a[max(0,L[0]-int(.02*sr)):L[-1]+int(.08*sr)]
        f=f'{shot}{i}.wav'; sf.write(f'{D}/voice/{f}',a,sr); out[shot].append(dict(t=t,f=f,d=round(len(a)/sr,3))); print(shot,i,out[shot][-1]['d'])
json.dump(out,open(D+'/voice/times.json','w',encoding='utf-8'),indent=1,ensure_ascii=False); print('total',sum(s['d'] for v in out.values() for s in v))
