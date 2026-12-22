# Narration + a small kalimba tune + switch and bead sounds, all made here. python film/sound.py
import json, os, numpy as np, soundfile as sf
D=os.path.dirname(os.path.abspath(__file__)); SR=48000; TL=json.load(open(D+'/data/timeline.json',encoding='utf-8')); RUN=json.load(open(D+'/data/run.json',encoding='utf-8')); N=int((TL['total']+.3)*SR); rng=np.random.default_rng(5); voice=np.zeros(N); music=np.zeros((N,2)); fx=np.zeros((N,2)); shots={s['id']:s for s in TL['shots']}
def put(buf,x,t,g=1,pan=0):
    i=max(0,int(t*SR)); x=x[:max(0,N-i)]*g
    if buf.ndim==1: buf[i:i+len(x)]+=x
    else: buf[i:i+len(x),0]+=x*np.sqrt(.5*(1-pan)); buf[i:i+len(x),1]+=x*np.sqrt(.5*(1+pan))
for s in TL['shots']:
    for y in s['say']:
        a,sr=sf.read(f"{D}/voice/{y['f']}"); n=int(len(a)*SR/sr); put(voice,np.interp(np.arange(n)*sr/SR,np.arange(len(a)),a),s['start']+y['a'])
def pluck(f,g=1,L=1.7):
    t=np.arange(int(L*SR))/SR; e=np.exp(-t*(2.6+f/420)); x=np.sin(2*np.pi*f*t)*e+.22*np.sin(2*np.pi*2.01*f*t)*np.exp(-t*7)+.12*np.sin(2*np.pi*5.43*f*t)*np.exp(-t*26); x[:96]*=np.linspace(0,1,96); return x*g
P=[392,440,493.9,587.3,659.3,784,880,987.8]; bass=[196,164.8,130.8*2/2*1.0,146.8]; beat=60/84; bars=int(TL['total']/(4*beat))+1; phrase=[[0,None,3,None,5,3,None,4],[4,None,2,None,3,None,1,None],[0,None,4,5,None,3,None,2],[1,None,3,None,6,None,5,None]]
for b in range(bars):
    t0=b*4*beat
    if t0>TL['total']-3: break
    put(music,pluck(bass[b%4],.75,2.6),t0,1,-.15); put(music,pluck(bass[b%4]*1.5,.35,2.2),t0+2*beat,1,.1)
    for k,n in enumerate(phrase[(b+(b//4))%4]):
        if n is not None and rng.random()>.12: put(music,pluck(P[n],.42+.14*rng.random()),t0+k*beat/2+rng.normal(0,.006),1,.5*(k%2*2-1)*rng.random())
end=shots['end']; e=end['start']+end['say'][2]['a']
for i,f in enumerate([392,493.9,587.3,784]): put(music,pluck(f,.8,3),e+i*.09)
def click(f=1500,g=.5): t=np.arange(int(.06*SR))/SR; return g*(np.sin(2*np.pi*f*t)*np.exp(-t*90)+.5*rng.normal(0,1,len(t))*np.exp(-t*240))
def thunk(): t=np.arange(int(.16*SR))/SR; return .9*np.sin(2*np.pi*(150-300*t)*t)*np.exp(-t*30)+.35*rng.normal(0,1,len(t))*np.exp(-t*160)
sw=shots['switch']; go=sw['start']+TL['press']['go']; st=go+TL['press']['stop']; li=shots['lips']['start']
for t in (go,st,li+.06): put(fx,thunk(),t-.06,.55,.4); put(fx,click(900),t+.2,.12,.4)
for d in (0,.85,1.7): put(fx,click(2100),sw['start']+sw['say'][1]['a']+d,.13,-.4)
ex=shots['test']; q=np.array(RUN['exam']['b']).reshape(-1,14,3); v=np.linalg.norm(np.diff(q-q.mean(1,keepdims=True),axis=0),axis=2).sum(1)*RUN['exam']['fps']; t0=ex['start']+ex['say'][0]['b'] # beads click as they shift against each other
for i,s in enumerate(v):
    for _ in range(rng.poisson(min(3,s*1.6))): put(fx,click(rng.uniform(2800,5200),.5),t0+i/RUN['exam']['fps']+rng.random()*.016,.10+.05*rng.random(),rng.uniform(-.3,.5))
for i,f in enumerate([587.3,784,987.8]): put(music,pluck(f,.9,2),t0+len(q)/RUN['exam']['fps']+i*.08)
ir=rng.normal(0,1,(int(1.1*SR),2))*np.exp(-np.arange(int(1.1*SR))/SR*5.5)[:,None]; ir/=np.sqrt((ir**2).sum(0))
F=2**int(np.ceil(np.log2(N+len(ir)))); wet=lambda x:np.stack([np.fft.irfft(np.fft.rfft(x[:,c],F)*np.fft.rfft(ir[:,c],F),F)[:N] for c in(0,1)],1)
music=music+.35*wet(music); fx=fx+.12*wet(fx); env=np.abs(voice); w=int(.18*SR); c=np.cumsum(np.concatenate([np.zeros(w//2+1),(env>.01).astype(float),np.zeros(w)])); env=(c[w:]-c[:-w])[:N]/w; duck=1-.62*np.clip(env*1.6,0,1)
music*=.085/np.sqrt((music**2).mean()); voice*=.11/np.sqrt((voice[np.abs(voice)>.004]**2).mean()); fade=np.clip((N/SR-np.arange(N)/SR)/1.6,0,1); mix=voice[:,None]+music*.55*duck[:,None]*fade[:,None]+fx*.5; mix=np.tanh(mix*1.5)/1.5; os.makedirs(D+'/out',exist_ok=True); sf.write(D+'/out/mix.wav',mix*.92/np.abs(mix).max(),SR); print('mix',round(N/SR,1),'s')
