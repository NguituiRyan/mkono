"""The sound of the Mkono film: narration, music and effects, all made here. Nothing is downloaded or sampled.

    python film/audio/score.py          ->  film/audio/mix.wav, film/audio/cues.json, stems in film/out/audio/

The clock is film/data/timeline.json. The music is written in beats, and TEMPO below pins beats to picture events, so
the cuts and the big moments fall on beats. The effects are driven by film/data/run.json, the recorded movement.
Music: D major at about 100 beats a minute. A plucked lyre in the spirit of the Luo nyatiti, a kalimba, a soft bass,
a warm pad, and light hand percussion, in one small wooden room.
It stays small on purpose (well under 500 MB): one section is played at a time, long tracks live on disk, and every
long pass reads ten seconds at once.
"""
import json, os, sys, time
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy import ndimage, signal
from scipy.fft import irfft, next_fast_len, rfft

T00 = time.time()
def peak_mb():                                         # the most memory this process has held: (in RAM, promised by Windows)
    if os.name != 'nt': return 0, 0
    class M(ctypes.Structure): _fields_ = [('cb', ctypes.c_uint32), ('faults', ctypes.c_uint32)] + [(k, ctypes.c_size_t) for k in ('peak', 'now', 'a', 'b', 'c', 'd', 'commit', 'peakcommit')]
    m = M(); m.cb = ctypes.sizeof(m); ctypes.WinDLL('psapi').GetProcessMemoryInfo(ctypes.c_void_p(-1), ctypes.byref(m), m.cb); return m.peak / 2 ** 20, m.peakcommit / 2 ** 20
if os.name == 'nt':                                    # stay out of the way on a shared laptop
    import ctypes
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000)

SR = 48000
HERE = Path(__file__).resolve().parent; FILM = HERE.parent; OUT = FILM / 'out' / 'audio'; TMP = OUT / 'tmp'
load = lambda p: json.loads((FILM / p).read_text(encoding='utf-8'))
TL, RUN, RUN2, PATHS = load('data/timeline.json'), load('data/run.json'), load('data/run_stop2.json'), load('data/paths.json')
SH = {s['id']: s for s in TL['shots']}; S = {k: v['start'] for k, v in SH.items()}; S['out'] = TL['total']
say = lambda shot, i, k='a': S[shot] + SH[shot]['say'][i][k]
GO = S['switch'] + TL['press']['go']; STOP = GO + TL['press']['stop']; RESUME = GO + TL['press']['resume']; CLOSER = GO + RUN2['times']['finish']
made = lambda k, *d: [S['made'] + x for x in SH['made'].get(k, d)]
STEPS = made('steps'); TURN = made('turn', 4.75, 8.9); CROSS = made('passes', 4.95, 5.91, 6.83, 7.74, 8.9); XB = (8, 9.5, 11, 12.5, 14.5)      # the ring turns without stopping; each model passes the line of light, on these beats
LINE = made('line', 4.45, 5.2, 8.55, 9.2); CUTS = made('cuts', 9.28, 9.34, 9.40); PARTS = made('parts', 9.48, 9.86); SHUT, BENT = made('bend', 10.22, 11.07)      # the line slides in and out; the arm is cut at three joints, comes apart, closes, and bends
WIND = TL['press'].get('ease', .5)                     # the arm takes this long to come to rest after the second press, and so does the music
BACK = 15                                              # the beat of the switch shot on which the music returns
EXAM = S['test'] + 3.35; KEPT = S['test'] + 9.05
N = round(TL['total'] * SR); PADN = N + 4 * SR         # work past the end, then trim
rng = np.random.default_rng(1407)
dB = lambda x: 10 ** (x / 20)
ease = lambda u: (lambda v: v * v * v * (10 - 15 * v + 6 * v * v))(np.clip(u, 0, 1))
out3 = lambda u: 1 - (1 - np.clip(u, 0, 1)) ** 3

# ------------------------------------------------------------------ tempo: (film time, beat), beats counted per section
TEMPO = {
    'open':   [(S['open'], 0), (S['people'], 17)],                                  # one pickup beat, then 4 bars
    'people': [(S['people'], 0), (say('people', 3) + .30, 12), (S['learn'], 20)],         # Baraka is half drawn on a downbeat
    'learn':  [(S['learn'] + t, b) for t, b in ((0, 0), (4.83, 8), (6.905, 11.5), (9.47, 15.75), (12, 20))] + [(S['test'], 24)],     # 100 bpm; the colours, then the release on beat 20
    'test':   [(S['test'], 0), (KEPT, 15), (S['sit'], 17)],
    'sit':    [(S['sit'], 0), (S['switch'], 5)],
    'switch': [(S['switch'], 0), (GO, 9), (STOP, 13), (S['lips'], 17)],             # the arm moves for exactly one bar
    'lips':   [(S['lips'], 0), (S['made'], 8)],
    'made':   [(S['made'] + t, b) for t, b in ((0, 0), (1.28, 2), (3.11, 5), (4.03, 6.5))] + list(zip(CROSS, XB)) + [(SHUT, 16.5), (BENT, 18), (S['end'], 18.5)],
    'end':    [(S['end'], 0), (say('end', 1), 8), (say('end', 2), 11), (say('end', 2) + 4 * .62, 15), (say('end', 2) + 8 * .62, 19)],
}
def at(sec, beat):
    t, b = zip(*TEMPO[sec]); return float(np.interp(beat, b, t))

# ------------------------------------------------------------------ small tools
NAMES = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
def hz(n): return 440 * 2 ** ((NAMES[n[0]] + n.count('#') - n.count('b') + 12 * (int(n[-1]) + 1) - 69) / 12)
def sos(kind, f, order=2): return signal.butter(order, f, kind, fs=SR, output='sos')
def filt(x, kind, f, order=2): return signal.sosfilt(sos(kind, f, order), x, axis=0)
def fadeout(x, n): n = min(n, len(x)); x[-n:] *= np.cos(np.linspace(0, np.pi / 2, n)) ** 2 if x.ndim == 1 else (np.cos(np.linspace(0, np.pi / 2, n)) ** 2)[:, None]; return x
def conv(x, ir, tail=0):
    n = next_fast_len(len(x) + len(ir), real=True); x, ir = x.astype('f4'), ir.astype('f4')
    return np.stack([irfft(rfft(x[:, c], n) * rfft(ir[:, c], n), n)[:len(x) + tail] for c in (0, 1)], 1)
def put(buf, x, t, g=1., pan=0.):                      # constant power pan; stereo sources are balanced, not collapsed
    i = int(round(t * SR)); j = max(0, -i); x = x[j:max(0, len(buf) - i) + 0 if i >= 0 else len(buf)]; i = max(0, i)
    if not len(x): return
    l, r = np.cos((pan + 1) * np.pi / 4) * g, np.sin((pan + 1) * np.pi / 4) * g
    if x.ndim == 1: buf[i:i + len(x), 0] += x * l; buf[i:i + len(x), 1] += x * r
    else: buf[i:i + len(x), 0] += x[:, 0] * l * 1.414; buf[i:i + len(x), 1] += x[:, 1] * r * 1.414
KW = (([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585]), ([1., -2., 1.], [1, -1.99004745483398, .99007225036621]))
def kweight(x):                                        # ITU-R BS.1770 at 48 kHz
    for b, a in KW: x = signal.lfilter(b, a, x, axis=0)
    return x
def blocks(n, size=10 * SR):
    for a in range(0, n, size): yield a, min(n, a + size)
class Disk:                                            # a long track that lives on disk; reading past either end gives silence
    def __init__(s, name, ch=2): TMP.mkdir(parents=True, exist_ok=True); s.path, s.ch = TMP / f'{name}.f4', ch; open(s.path, 'wb').truncate(PADN * ch * 4)
    def read(s, a, b): i, j = max(0, a), max(0, min(PADN, b)); x = np.fromfile(s.path, 'f4', max(0, j - i) * s.ch, offset=min(i, PADN) * s.ch * 4).reshape(-1, s.ch); return x if (i, j) == (a, b) else np.pad(x, ((i - a, b - j), (0, 0)))
    def write(s, a, x):
        x = x[:PADN - a].astype('f4')
        with open(s.path, 'r+b') as f: f.seek(a * s.ch * 4); f.write(x.tobytes())
    def add(s, a, x): x = x[:PADN - a]; s.write(a, s.read(a, a + len(x)) + x)
class Flow:                                            # a filter that remembers where the last block ended
    def __init__(s, kind, f, order=2, ch=2): s.f = sos(kind, f, order); s.z = np.zeros((len(s.f), 2, ch))
    def __call__(s, x): y, s.z = signal.sosfilt(s.f, x, axis=0, zi=s.z); return y
def lufs(x, n=None):                                   # gated, integrated. x: an array, or a function that reads samples a to b
    get, n = (x, n) if callable(x) else ((lambda a, b: x[a:b]), len(x)); h = SR // 10; zs = [np.zeros((2, 2)), np.zeros((2, 2))]; hop = []
    for a, b in blocks(n // h * h):
        y = get(a, b)
        for i, (bb, aa) in enumerate(KW): y, zs[i] = signal.lfilter(bb, aa, y, axis=0, zi=zs[i])
        hop.append((y ** 2).sum(1).reshape(-1, h).sum(1))
    if not hop: return -99.
    k = np.concatenate(hop); p = np.convolve(k, np.ones(4), 'valid') / (4 * h) if len(k) > 3 else np.array([k.mean() / h]); p = p[p > 1e-7]
    if not len(p): return -99.
    q = p[p > p.mean() / 10]; return float(-.691 + 10 * np.log10(q.mean()))
def loud(x): return float(-.691 + 10 * np.log10((kweight(x) ** 2).sum(1).mean() + 1e-12))   # not gated: how loud a stretch is

# ------------------------------------------------------------------ instruments
CACHE = {}                                             # notes already made, newest use last; never more than 80 MB of them
def cached(fn):
    def g(*a, v=0, **k):
        key = (fn.__name__, a, v, tuple(k.items())); x = CACHE.pop(key, None)
        if x is None:
            x = fn(*a, v=v, **k).astype('f4')
            while CACHE and sum(y.nbytes for y in CACHE.values()) + x.nbytes > 8e7: del CACHE[next(iter(CACHE))]
        CACHE[key] = x; return x
    return g
def string(f, sec, t60, bright, exc):                  # one Karplus-Strong string: a comb filter with a tuned, damped loop
    b = .5 * (1 - bright); D = SR / f - b; M = int(D) - 1; d = D - M                          # d in [1,2): 3rd order Lagrange
    L = np.array([-(d - 1) * (d - 2) * (d - 3) / 6, d * (d - 2) * (d - 3) / 2, -d * (d - 1) * (d - 3) / 2, d * (d - 1) * (d - 2) / 6])
    loop = np.convolve(L, [1 - b, b]) * 10 ** (-3 / (f * t60)); n = int(sec * SR); z = M + 8; y = np.zeros(z + n + M); y[z:z + len(exc)] = exc
    for i in range(z, z + n, M): y[i:i + M] += np.convolve(y[i - M - 4:i], loop, 'valid')      # a whole period at a time: nothing in it depends on itself
    return y[z:z + n]
@cached
def lyre(note, soft, mute=False, v=0):                 # gut strings on a skin bowl: two courses a hair apart, plucked off centre, never twice in the same spot
    f = hz(note) * 2 ** ((v - 1.5) * 1.3 / 1200); r = np.random.default_rng(int(f * 10) + v * 77); per = SR / f
    w = int(np.clip(per * (.26 if mute else .24 if soft else .14), 26 if mute else 12, 70)); e = np.hanning(w + 2)[1:-1]; e = np.concatenate([e, np.zeros(int(per))])
    e[:int(per)] += filt(r.normal(0, 1, int(per)), 'lowpass', 2200 if soft else 3800, 1) * (.10 if soft else .17); p = int(per * (.17 + .035 * v)); e[p:] -= .85 * e[:-p].copy()
    e -= e.mean(); t = (.34 if mute else float(np.clip(2.9 * (220 / f) ** .55, .9, 3.4))) * (1, .86, 1.10, .94)[v]; sec = .5 if mute else min(3.2, t * 1.15)
    y = string(f * 2 ** (1.3 / 1200), sec, t, .55 if soft else .68, e) + .62 * string(f * 2 ** (-1.9 / 1200), sec, t * .62, .50 if soft else .64, np.roll(e, 9))
    y /= np.abs(y).max(); th = .42; y = y - .22 * np.maximum(0, y - th) + (0 if soft else .035 * filt(np.maximum(0, y - th), 'highpass', 900)) # the bridge gives a little on strong notes
    return fadeout(y * (.75 if mute else 1), int(.08 * SR))
@cached
def kalimba(note, soft, v=0):                          # a steel tine clamped at one end: a note that sags a few cents as it settles, high partials that die fast, a thumb, and a shell that buzzes on strong notes
    f = hz(note) * 2 ** ((v - 1.5) * .8 / 1200); r = np.random.default_rng(int(f * 7) + v * 31); T = float(np.clip(2.3 * (440 / f) ** .5, .9, 2.8)); n = int(min(3., T * 1.2) * SR); t = np.arange(n) / SR; h = .55 if soft else 1.; w = t + .0034 * h * .07 * (1 - np.exp(-t / .07))
    out = []
    for side in (-1, 1):
        y = np.sin(2 * np.pi * f * 2 ** (side * 1.6 / 1200) * w + .2 * side) * np.exp(-6.91 * t / T) * (1 + .035 * np.sin(2 * np.pi * 4.6 * t + side))
        z = np.maximum(0, y - .22) - np.maximum(0, -y - .34); y += (.55 + .1 * v) * h * filt(z, 'highpass', 2.2 * f, 1) * (1 + .3 * np.sin(2 * np.pi * (31 + 3 * v) * t + side)); y += (.13 + .02 * v) * h * np.sin(2 * np.pi * 2.003 * f * t) * np.exp(-6.91 * t / (T * .45))
        for q, a, d in ((5.87 + .05 * v, .17, .17), (6.32, .05, .12), (15.9, .035, .05)):
            if q * f < 14000: y += a * h * np.sin(2 * np.pi * q * f * t + side * .6) * np.exp(-6.91 * t / d)
        y += .16 * np.sin(2 * np.pi * 214 * t) * np.exp(-t * 42) + .08 * np.sin(2 * np.pi * 371 * t) * np.exp(-t * 60)
        k = int(.012 * SR); y[:k] += filt(r.normal(0, 1, k), 'bandpass', (900, 3200), 1) * np.exp(-np.arange(k) / 110) * .22 * h; y[:40] *= np.linspace(0, 1, 40); out.append(y)
    y = np.stack(out, 1); return fadeout(y / np.abs(y).max(), int(.1 * SR))
@cached
def bass(note, sec, v=0):                              # a big soft lyre string: round, with enough second and third harmonic for a phone
    f = hz(note); per = SR / f; e = np.hanning(int(per * .42)); p = int(per * .27); e = np.concatenate([e, np.zeros(p)]); e[p:] -= .8 * e[:-p].copy(); e -= e.mean()
    y = string(f, sec + .25, 1.9, .30, e); y /= np.abs(y).max(); t = np.arange(len(y)) / SR; y = .74 * y + .40 * np.sin(2 * np.pi * f * t) * np.exp(-t * 1.5) * np.minimum(1, t / .012)
    y = np.tanh(2.6 * y + .25) - np.tanh(.25); y = filt(y, 'lowpass', 1500, 2); return fadeout(y / np.abs(y).max(), int(.22 * SR))
@cached
def padtone(note, bright, v=0):                        # a choir of slightly wide partials (the PADsynth idea): warm, no beating, loops cleanly
    f = hz(note); n = 2 ** 18; fr = np.fft.rfftfreq(n, 1 / SR); mag = np.zeros(len(fr))
    for k in range(1, 15):
        fk = f * k * (1 + .00004 * k * k)
        if fk > 7000: break
        a = k ** (-1.35 if bright else -2.0) / (1 + (fk / (2600 if bright else 1100)) ** 2) * (1 if k % 2 else .8); s = fk * .0055 * k ** -.25 + .25; j = slice(max(0, int((fk - 5 * s) / fr[1])), int((fk + 5 * s) / fr[1]) + 2); mag[j] += a / s ** .5 * np.exp(-.5 * ((fr[j] - fk) / s) ** 2)
    r = np.random.default_rng(int(f * 13) + v); y = np.stack([np.fft.irfft(mag * np.exp(2j * np.pi * r.random(len(fr))), n) for _ in (0, 1)], 1); return y / np.sqrt((y ** 2).mean()) * .1
def pad(buf, notes, t0, t1, g=1., up=.5, down=.6, bright=0., rise=None):
    n = int((t1 - t0 + down) * SR); t = np.arange(n) / SR; e = np.sin(np.clip(t / up, 0, 1) * np.pi / 2) ** 2 * np.cos(np.clip((t - (t1 - t0)) / down, 0, 1) * np.pi / 2) ** 2; b = np.full(n, float(bright)) if rise is None else np.interp(t, (0, t1 - t0), (bright, rise))
    for i, q in enumerate(notes):
        o = 9973 * i; ix = (np.arange(n) + o) % 2 ** 18; y = padtone(q, 0)[ix] * ((1 - b) * e)[:, None]
        if b.max() > 0: y = y + padtone(q, 1)[ix] * (b * e)[:, None]
        put(buf, y, t0, g * (hz(q) / 220) ** -.22, .5 * np.sin(i * 2.1))
@cached
def shaker(back, v=0):                                 # seeds in a gourd: a cloud of tiny grains, not one burst of noise
    r = np.random.default_rng(500 + v + 50 * back); n = int(.11 * SR); y = np.zeros(n); k = 85
    for t, a in zip(np.clip(r.gamma(3.2, .0085 if not back else .0105, k), 0, .09), r.uniform(.2, 1, k)): i = int(t * SR); m = min(160, n - i); y[i:i + m] += a * r.normal(0, 1, m) * np.exp(-np.arange(m) / 26)
    y = filt(filt(y, 'bandpass', (3600, 8200), 1), 'lowpass', 9500, 2); return fadeout(y / np.abs(y).max(), 900)
@cached
def wood(f, v=0):                                      # the ring on the player's toe, tapping the wooden foot of the lyre
    r = np.random.default_rng(900 + v); n = int(.13 * SR); t = np.arange(n) / SR; y = sum(a * np.sin(2 * np.pi * f * q * r.uniform(.995, 1.005) * t) * np.exp(-t * d) for q, a, d in ((1, 1, 62), (2.42, .42, 95), (3.9, .16, 170)))
    y[:240] += filt(r.normal(0, 1, 240), 'lowpass', 2200, 2) * np.exp(-np.arange(240) / 40) * .30; y[:36] *= np.linspace(0, 1, 36); return fadeout(y / np.abs(y).max(), 600)
@cached
def drum(f, slap, v=0):                                # a small hand drum
    r = np.random.default_rng(700 + v); n = int(.42 * SR); t = np.arange(n) / SR; bend = f * t + f * .10 * .03 * (1 - np.exp(-t / .03))
    y = sum(a * np.sin(2 * np.pi * q * bend) * np.exp(-t * d) for q, a, d in ((1, 1, 11), (1.594, .34, 19), (2.136, .20, 24), (2.653, .13, 30))); m = int(.05 * SR)
    y[:m] += filt(r.normal(0, 1, m), 'bandpass', (500, 2600), 1) * np.exp(-np.arange(m) / 300) * (.55 if slap else .16); y[:30] *= np.linspace(0, 1, 30); return fadeout(y / np.abs(y).max(), 2400)
@cached
def clap(v=0):                                         # three or four people, not a machine
    r = np.random.default_rng(1100 + v); n = int(.16 * SR); y = np.zeros((n, 2))
    for i in range(7): k = int(abs(r.normal(0, .009)) * SR); m = n - k; x = filt(r.normal(0, 1, m), 'bandpass', (r.uniform(700, 950), r.uniform(1700, 2400)), 1) * np.exp(-np.arange(m) / SR * r.uniform(75, 120)); p = r.uniform(.15, .85); y[k:, 0] += x * (1 - p) ** .5; y[k:, 1] += x * p ** .5
    return fadeout(y / np.abs(y).max(), 900)

# ------------------------------------------------------------------ the band: one small set of tracks per section, then a fader per section
TRK = ('lyre', 'kal', 'bass', 'pad', 'perc')
LEVEL = dict(lyre=.42, kal=.33, bass=.22, pad=.20, perc=.36)
hand = np.random.default_rng(5)
class Section:
    def __init__(s, name): s.name = name; s.t0 = TEMPO[name][0][0]; s.len = TEMPO[name][-1][0] - s.t0; s.b = {k: np.zeros((int((s.len + 5.2) * SR), 2), 'f4') for k in TRK}; s.split = None; s.count = {}; s.low = []; s.notes = []; s.basses = []
    def rel(s, beat): return at(s.name, beat) - s.t0
    def late(s, beat, tight):                          # people are not grids: a light swing on the off sixteenths and a few milliseconds of give
        x = beat % .5; return 0 if tight else (.011 if abs(x - .25) < .01 else 0) + float(np.clip(rng.normal(0, .0042), -.009, .009))
    def seq(s, inst, b0, step, text, vel=.7, pan=0., tight=False, vary=.09, **kw):  # "A4! . F#4, D3+A3" : ! strong, comma soft, . rest, + rolled chord
        for i, tok in enumerate(text.replace('|', ' ').split()):
            if tok == '.': continue
            b = b0 + i * step; g = vel * (1.22 if '!' in tok else .72 if ',' in tok else 1) * (1.06 if b % 1 < .01 else .96); g *= 1 + rng.normal(0, vary)
            c = tok.strip('!,').split('+')
            for j, q in enumerate(c): s.hit(inst, q, b, g * len(c) ** -.6, pan, tight or '!' in tok, .012 * (j - len(c) + 1), **kw)
    def hit(s, inst, q, beat, g, pan=0., tight=False, extra=0., **kw):
        t = s.rel(beat) + s.late(beat, tight) + extra; v = s.count[q, inst] = (s.count.get((q, inst), -1) + 1) % 4; soft = bool(g < .55)
        if inst == 'lyre': x = lyre(q, soft, kw.get('mute', False), v=v); p = pan + float(np.clip(np.log2(hz(q) / 260) * .30, -.42, .42)) - .12
        elif inst == 'kal': x = kalimba(q, soft, v=v); p = pan + .24 + .10 * np.sin(hz(q))
        elif inst == 'bass': s.basses.append((t, q, g, kw.get('sec', .7))); s.low.append((beat, hz(q))); return
        x = filt(x, 'lowpass', float(np.clip(1500 * 2 ** (3. * g + hand.normal(0, .35)), 1400, 14000)), 1)      # a harder pluck is a brighter pluck, and no two are the same
        put(s.b[inst], x, t, g * LEVEL[inst], p); s.notes.append((round(s.t0 + t, 4), round(len(x) / SR if inst != 'lyre' else min(len(x) / SR, 1.2), 2), inst, q, round(float(g), 2)))
    def play_bass(s):                                  # one string at a time: the hand stops each note as the next begins
        s.basses.sort()
        for i, (t, q, g, sec) in enumerate(s.basses):
            d = min(sec, (s.basses[i + 1][0] if i + 1 < len(s.basses) else s.len) - t - .20); d = round(max(.02, d), 2); put(s.b['bass'], bass(q, d), t, g * LEVEL['bass']); s.notes.append((round(s.t0 + t, 4), round(d + .16, 2), 'bass', q, round(float(g), 2)))
    def wind(s, beat):                                 # nothing new after the wind-down; the slowing itself is done on the mixed band, room and all
        s.play_bass(); s.basses = []; s.split = int(round(s.rel(beat) * SR)); i = s.split + int(WIND * SR) + 9; stop = s.t0 + s.rel(beat) + WIND
        for x in s.b.values(): x[i:] = 0
        s.notes = [(t, min(d, stop - t), *z) for t, d, *z in s.notes]
    def pad(s, notes, b0, b1, g=1., **kw): pad(s.b['pad'], notes.split(), s.rel(b0), s.rel(b1), g * LEVEL['pad'], **kw); s.notes += [(round(s.t0 + s.rel(b0), 4), round(s.rel(b1) - s.rel(b0), 2), 'pad', q, g) for q in notes.split()]
    def shake(s, b0, b1, vel, vel1=None, step=.25, accent=(1, .42, .62, .5)):
        for i in range(round((b1 - b0) / step)):
            b = b0 + i * step; k = vel + ((vel1 if vel1 is not None else vel) - vel) * i * step / (b1 - b0); put(s.b['perc'], shaker(int(i % 2), v=int(rng.integers(6))), s.rel(b) + s.late(b, False) - .016, k * accent[i % 4] * rng.uniform(.85, 1.1) * LEVEL['perc'] * 1.1, .42)
    def tap(s, beats, vel, f=587.33, pan=-.38):
        for b in beats: put(s.b['perc'], wood(f, v=int(rng.integers(5))), s.rel(b) + s.late(b, False), vel * rng.uniform(.85, 1.1) * LEVEL['perc'], pan)
    def drums(s, b0, text, vel, step=.25):             # D low, t high, s slap
        for i, c in enumerate(text.replace('|', '').split()):
            root = max([x for x in s.low if x[0] <= b0 + i * step + .01] or [(0, 146.83)])[1]; root *= 2 ** np.ceil(np.log2(92 / root))    # tuned to the bass note under it, so the two never rub
            if c != '.': put(s.b['perc'], drum(round(root * (1 if c == 'D' else 2), 2), c == 's', v=int(rng.integers(4))), s.rel(b0 + i * step) + s.late(b0 + i * step, c == 'D'), vel * {'D': 1.5, 't': .62, 's': .7}[c] * rng.uniform(.88, 1.08) * LEVEL['perc'], {'D': 0, 't': -.22, 's': -.22}[c])
    def claps(s, beats, vel):
        for b in beats: put(s.b['perc'], clap(v=int(rng.integers(4))), s.rel(b) + s.late(b, False), vel * LEVEL['perc'])

def compose():                                         # hands over one finished section at a time
    # open: a few notes under the straw reaching her lips; the lyre joins on the cut to the whole arm (beat 7)
    s = Section('open')
    s.pad('D3 A3 F#4', 0, 4.9, .8, up=1.2); s.pad('G3 B3 F#4', 5, 8.9, .8); s.pad('B3 D4 A4', 9, 12.9, .85); s.pad('A3 D4 E4 B4', 13, 16.8, .9, down=.35)
    s.seq('kal', 0, .5, 'A4 B4 | D5! . . E5, F#5 . . . | D5 . B4, A4! . . .', .62); s.seq('kal', 5, .5, 'A5, . . .', .34)
    s.seq('kal', 9, .5, 'F#5 . . E5, D5 . B4, . | A4 . B4 . . E5, F#5! A5', .56)
    s.seq('lyre', 1, .5, 'D3+A3 . . . . . . . G3 . . .', .5); s.seq('lyre', 7, .5, 'G3! D4, B4 A4, | B3! F#4, . D5 A4, . F#4 . | A3! E4, . B4 A4, . E4 D4,', .58)
    s.seq('bass', 7, 2, 'G2 B2 . A2 . ', .5, sec=1.1)
    # people: the lyre plays one fixed pattern, over and over; only the harmony moves, as she leans, sits higher, becomes Baraka
    yield s; s = Section('people'); fixed = 'A4! . D4, B4 A3 . A4! D4, F#4 . A3, E4! D4, . F#4 B3,'
    for b in (0, 4, 8, 12): s.seq('lyre', b, .25, fixed, .60 + .02 * b / 4)
    s.seq('lyre', 16, .25, 'A4! . D4, B4 A3 . A4 . . . A3, E4 . . . .', .56)
    s.pad('D3 A3 F#4', 0, 3.9, .7); s.pad('G3 D4 B4', 4, 7.9, .75); s.pad('E3 B3 G4', 8, 11.8, .75); s.pad('B3 D4 F#4 A4', 12, 15.8, .8); s.pad('A3 D4 E4 G4', 16, 19.8, .85, down=.4)
    s.seq('bass', 0, .5, 'D2! . . D3, . A2 . F#2, | G2! . . G2, . D3 . B2, | E2! . . E3, . B2 . D3, | B2! . . B2, . F#2 . G2, | A2! . . . . . . .', .62, sec=.42)
    s.seq('kal', 6.75, .25, 'B4 . D5 A4! . . .', .55); s.seq('kal', 10.5, .25, 'E5 . G5 A5! . . .', .55); s.seq('kal', 14.25, .25, 'D6! B5 . A5 F#5, . .', .55); s.seq('kal', 18.5, .5, 'E5 . .', .4)
    s.shake(1, 16, .45, .75); s.tap(range(0, 16), .42); s.drums(0, '. . . . . . . . . . . . . . . . | D . . t . . D . . . t . D . t . | D . . t . . D . . . t . D . t . | D . . t . . D . . . t . D . t t', .5)
    # learn: night. One muted string, then more hands as the tries pile up. Red leans on a tritone, yellow floats, green turns major,
    # and on beat 20 everything falls away and leaves one line
    yield s; s = Section('learn')
    s.pad('B3 F#4', 0, 7.6, .55, up=1.5); s.pad('E3 G3 B3 C#4', 8, 11.3, .95, up=.35, bright=.1, rise=.3); s.pad('G3 B3 D4 F#4 C#5', 11.5, 15.7, .95, up=.3, bright=.35, rise=.5); s.pad('F#3 A3 D4 F#4 A4', 15.8, 18.9, 1.05, up=.25, bright=.5, rise=.75); s.pad('A3 D4 E4 A4 B4', 18.9, 19.9, 1.15, up=.3, down=.12, bright=.75, rise=1.); s.pad('D3 A3', 20, 23.7, .5, up=.6, down=.5)
    s.seq('lyre', 1, .5, 'B3 B3, B3 B3, B3 B3, | B3! B3, F#4 B3, B3 B3, F#4 B3,', .42, mute=True)
    s.seq('lyre', 8, .25, 'G3! E4, B3 C#4, G3 E4, B3 G4, G3! E4, B3 C#4, E4 C#4, | B3! D4 F#4, D4 B3 D4, C#5 F#4, B3! D4, F#4 D4, B4 F#4, D4 B3, | C#5 F#4,', .56, mute=True)
    s.seq('lyre', 16, .25, 'F#3! A3 D4 F#4 A4! F#4 D4 A3 F#3! A3 D4 F#4 | A3! D4 E4 A4', .68)
    s.seq('kal', 5, .5, 'F#5, . . B4, . . ', .38); s.seq('kal', 8, .25, '. . . G4 . . C#5! . . . B4 . . .', .5); s.seq('kal', 11.5, .25, 'C#5! . F#5 . . D5 . . C#5 . . F#5 . B4 .', .52); s.seq('kal', 15.75, .25, 'A4 D5! . F#5 A5 . F#5 . D5 F#5! . A5 B5 | A5 B5 D6 E6', .60)
    s.seq('bass', 4, .5, 'B2 . . . B2 . . B2, | G2! . . G2, . . G2 | G2! . . . D3, . . G2 . | F#2! . F#2, . F#2 . | A2! A2,', .62, sec=.45)
    s.drums(4, 'D . . . . . . . D . . . . . . . | D . . . D . . . D . . . D . t . | D . . t D . . . D . . t D . t . | D . t . D . t t D . t . D t t s', .55); s.shake(6, 12, .12, .45); s.shake(12, 20, .45, 1.0); s.tap(np.arange(12, 19.9, .75), .4)
    s.seq('lyre', 20, .5, 'D3+A3! . . . . . . .', .60); s.seq('kal', 20, .5, 'D5! . E5, F#5 . A5! . .', .60, tight=True)
    # test: hold your breath. Almost nothing, so the beads are the music; three notes when all 14 are still in the cup
    yield s; s = Section('test'); s.pad('A3 E4', 0, 14.8, .56, up=.9, down=.5); s.pad('B4', 6, 14.8, .24, up=4, down=.5); s.seq('lyre', 0, 1, 'A3 . . E4, . .', .40)
    s.seq('kal', 15, .25, 'D5! F#5! A5!', .62, tight=True); s.seq('lyre', 15, .5, 'D3+A3! . .', .5); s.pad('D3 A3 F#4', 15, 16.8, .8, up=.12, down=.3)
    # sit: the lyre opens like curtains while she arrives in the chair
    yield s; s = Section('sit'); s.pad('G3 D4 A4 B4', 0, 2.9, 1., up=.35, bright=.1, rise=.5); s.pad('A3 C#4 E4 B4', 3, 4.9, 1., up=.3, down=.25, bright=.5, rise=.8)
    s.seq('lyre', 0, .25, 'G3! B3, D4 F#4, A4 B4, D5 F#5, G3 D4, B4 D5, | A3! C#4, E4 A4, B4 C#5, E5 A5', .60); s.seq('kal', 2, .5, 'B5, . . A5, C#6 E6,', .42); s.seq('bass', 0, 3, 'G2! A2!', .6, sec=1.2)
    # switch: dry, small and exact, in threes over the bar; full on the press; dead on the second press; then one hand comes back
    yield s; s = Section('switch'); s.seq('lyre', 0, .25, 'D4! . A4 . F#4, . A3! . F#4 . D4, . | B3! . G4 . D4, . G3! . D4 . B4, . | A3! . E4 . C#4, . A3! . E4 B4, C#5 E5', .60, mute=True, tight=True)
    s.seq('kal', 0, .5, '. F#5, A5 . D5, . | . B4, D5 . G5, . | . C#5, E5 . A5 .', .50); s.seq('bass', 0, 1.5, 'D2! A2 G2! D3 A2! E2', .60, sec=.22); s.tap(np.arange(0, 9, 1.5), .75); s.tap([1, 2, 4, 5, 7, 8, 8.5], .4, 880.); s.pad('D3 A3 D4', 0, 2.8, .35); s.pad('G3 B3 D4', 3, 5.8, .35); s.pad('A3 C#4 E4', 6, 8.8, .4, down=.2)
    s.seq('lyre', 9, .25, 'D3+D4! A4 F#4, B4 A3! A4 D4, F#4 G3! B4 D4, A4 A3! C#5 E4, G4', .74, tight=True); s.seq('kal', 9, .25, 'D6! . . A5 . . B5 . . A5 . F#5 G5 . A5! C#6', .60, tight=True); s.seq('bass', 9, .5, 'D2! . D3 A2 G2 . A2! C#3', .72, sec=.3)
    s.pad('D3 A3 F#4 A4', 9, 10.9, .7, up=.06, bright=.4); s.pad('G3 B3 D4', 11, 11.9, .7, up=.1, bright=.4); s.pad('A3 C#4 E4 G4', 12, 13.4, .75, up=.1, bright=.5, rise=.7); s.shake(9, 13, .8, .95); s.drums(9, 'D . . t . . D . s . t . D . t t', .8); s.tap([9, 10, 11, 12], .6)
    s.seq('lyre', 13, .25, 'A4, F#4, D4,', .55, tight=True); s.wind(13)
    s.seq('kal', BACK, .5, 'A4 B4 D5 E5', .46, tight=True); s.seq('lyre', 16, .5, 'A3 E4,', .36)
    # lips: the first tune again, thin and slow
    yield s; s = Section('lips'); s.seq('kal', 0, .5, 'F#5! . . E5, D5 . B4 . | A4! . . B4, D5 . . E5,', .52); s.seq('lyre', 0, .5, 'G3+D4 . . . B3, . . . | D3+A3 . . . F#4, . A4, .', .42); s.pad('G3 B3 D4 F#4', 0, 3.8, .8, up=.7); s.pad('D3 A3 E4 F#4', 4, 7.8, .8, down=.3)
    # made: everybody, in threes. The designs turn past (.5, 2, 3.5, 5, 6.5); then the ring never stops, and each model that crosses the light
    # lifts the chord and the top note one step (D, E, F#, G, A). The cut leaves only the pad and a run, and the arm bends on the home chord
    yield s; s = Section('made'); s.pad('D3 A3 D4 F#4', 0, 3.4, .8, up=.08, bright=.4); s.pad('G3 B3 D4 A4', 3.5, 6.4, .8, up=.12, bright=.45); s.pad('A3 C#4 E4 B4', 6.5, 7.95, .85, up=.12, bright=.45, rise=.6)
    s.seq('lyre', 0, .25, 'D3+D4! A4 F#4! B4, A4 F#4 D4, A4 D4! F#4 A4 B4, A4 F#4, | G3+D4! B4 G4, D4 B4 D5, G3+D4! B4 G4, A4 B4 D5, | A3+E4! C#5 E4, A4 C#5 E5', .64)
    s.seq('kal', 0, .25, 'F#5! . F#5! E5 D5 . B4 . A4! . . B4 D5 . | G5! . F#5 D5 . B4 | D5! . . E5 F#5 . | E5! . . F#5 . G5', .58)
    s.seq('bass', 0, .5, 'D2! . . D3, A2! . A2, | G2! . D3, G2! . D3, | A2! . E2,', .70, sec=.36); s.shake(0, 15, .68, 1.05); s.tap([.5, 2, 3.5, 5, 6.5], .8); s.tap([1, 3, 4, 6, 7], .35, 880.)
    s.drums(0, 'D . D . . . t . D . . t . . | D . . t . . D . t . . t | D . . t s t', .72); s.claps([1, 3, 5, 7, 8.75, 10.25, 11.75, 13.25], .72)
    for i, (ch, top, lo, run) in enumerate((('D3 A3 D4 F#4', 'A5', 'D2', 'A4 F#4, D4 A4 F#4,'), ('E3 B3 D4 G4', 'B5', 'E2', 'B4 G4, D4 B4 D5,'), ('F#3 A3 C#4 E4', 'C#6', 'F#2', 'C#5 A4, E4 C#5 E5,'), ('G3 B3 D4 A4', 'D6', 'G2', 'D5 B4, G4 D5 B4 C#5 D5'), ('A3 C#4 E4 B4', 'E6', 'A2', 'E5 . . A4, C#5 E5 F#5'))):
        b = XB[i]; last = i == 4; n = (16.45 if last else XB[i + 1] - .05) - b; v = .70 + .04 * i; s.pad(ch, b, b + n, .9 + .05 * i, up=.05, down=.12 if last else .25, bright=.45 + .08 * i, rise=1. if last else .6 + .08 * i); s.seq('lyre', b, .25, '+'.join(ch.split()) + '! ' + run, v + .04)
        s.hit('kal', top, b, v, tight=True); s.hit('kal', top[:-1] + str(int(top[-1]) - 1), b, v - .14, tight=True); s.hit('bass', lo, b, .84 + .03 * i, tight=True, sec=.55)
        if last: s.drums(b, 'D . t', .85)
        else: s.hit('bass', lo, b + 1, .5, sec=.2); s.seq('kal', b + .5, .25, ('F#5, . A5,', 'G5, . B5,', 'A5, . C#6,', 'B5, . D6,')[i], .46); s.drums(b, 'D . t s D t', .76 + .04 * i)
    s.pad('D3 A3 D4 F#4 A4', 16.5, 18.2, 1.1, up=.04, down=.3, bright=.9, rise=.25); s.seq('lyre', 16.5, .25, 'D3+A3+D4+F#4! A4 D5, F#5,', .82); s.hit('kal', 'F#6', 16.5, .82, tight=True); s.hit('kal', 'F#5', 16.5, .66, tight=True); s.hit('bass', 'D2', 16.5, .95, tight=True, sec=.95); s.drums(16.5, 'D', .95); s.claps([16.5], .7)
    s.seq('kal', 17, .25, 'A5, . D6,', .42); s.hit('kal', 'A5', 18, .50, tight=True)
    # end: it settles. The chord waits while the film says what has not been done yet, comes home on the name, and one last phrase
    yield s; s = Section('end'); s.pad('G3 B3 D4 F#4', 0, 3.9, .85, up=.6); s.pad('F#3 A3 D4 E4', 4, 7.8, .85); s.pad('E3 B3 D4 G4', 8, 9.4, .9, up=.35, bright=.1, rise=.3); s.pad('A3 D4 E4 B4', 9.5, 10.9, .9, up=.3, down=.3, bright=.3, rise=.5); s.pad('D3 A3 F#4 A4', 11, 14.9, 1., up=.25, down=.8, bright=.45, rise=.1); s.pad('D3 A3 D4', 15.2, 17.8, .75, up=.8, down=.7)
    s.seq('lyre', 0, .5, 'G3! D4, F#4 B4, . A4 F#4, . | F#3! D4, E4 A4, . F#4 D4, . | E3! B3 G4 | A3! E4 B4 | D3+A3+D4! . A4, F#4, . D4 . A3, | . . . . D3+A3+F#4! . . .', .52); s.seq('kal', 3.5, .5, 'D5, . . . . . A4, .', .34); s.seq('kal', 8, .5, 'B4 . D5 E5 . . F#5! . .', .50)
    s.seq('bass', 0, 1, 'G2 . . . F#2 . . . E2 . . D2! . . . . . D2 . ', .50, sec=1.3); s.seq('kal', 15, .5, 'A4 B4 | F#5! E5, | D5! . .', .64, tight=True)
    yield s

# how loud each section's music sits before it makes room for the voice (LUFS over the whole section)
FADER = dict(open=-24.5, people=-23.5, learn=-24., test=-32., sit=-24., switch=-23., lips=-25.5, made=-16.5, end=-22.5)

def room(seed, rt, pre, width=1., early=1.):           # a room of plaster and wood: early echoes from the walls, then a tail that darkens
    r = np.random.default_rng(seed); n = int(max(rt) * 1.05 * SR); t = np.arange(n) / SR; ir = np.zeros((n, 2)); w = r.normal(0, 1, (n, 2))
    for (lo, hi), T in zip(((160, 500), (500, 2200), (2200, 8000)), rt): ir += filt(w, 'bandpass', (lo, hi), 1) * np.exp(-6.91 * t / T)[:, None]
    ir *= np.clip((t - pre) / .012, 0, 1)[:, None]; ir /= np.sqrt((ir ** 2).sum(0)); L = np.array((5.2, 6.4, 3.1)); src, ear = np.array((2.2, 2.0, 1.1)), np.array((3.4, 4.2, 1.3))
    for a in range(-1, 2):
        for b in range(-1, 2):
            for c in range(-1, 2):
                k = abs(a) + abs(b) + abs(c)
                if not 0 < k < 3: continue
                img = np.array([2 * q * l + (x if q % 2 == 0 else -x) if q % 2 == 0 else 2 * q * l - x + (0 if q > 0 else 2 * l) for q, l, x in zip((a, b, c), L, src)]); d = img - ear; D = np.linalg.norm(d); i = int((D - 2.5) / 343 * SR)
                if i > 0: p = np.clip(d[0] / D * 1.2, -1, 1) * width; g = early * .62 ** k * 2.5 / D; ir[i, 0] += g * np.cos((p + 1) * np.pi / 4); ir[i + 7, 1] += g * np.sin((p + 1) * np.pi / 4)
    return filt(ir, 'highpass', 150, 1)
def level(x, like): return x * np.sqrt((like ** 2).mean() / ((x ** 2).mean() + 1e-15))
def bowl(seed=3, up=1.):                                     # the lyre's body: a wooden bowl under a skin
    r = np.random.default_rng(seed); t = np.arange(int(.30 * SR)) / SR; ir = np.zeros((len(t), 2))
    for f, a, d in ((118, .5, 22), (196, .9, 26), (287, 1., 30), (411, .8, 38), (556, .62, 46), (743, .5, 60), (1090, .34, 80), (1480, .22, 110), (2150, .12, 150)):
        for c in (0, 1): ir[:, c] += a * np.sin(2 * np.pi * f * up * r.uniform(.99, 1.01) * t + r.uniform(0, 6.28)) * np.exp(-t * d) * f ** .3
    ir *= np.minimum(1, t / .0008)[:, None]; return ir / np.sqrt((ir ** 2).sum(0))

NOTES = []
def make_music():
    dst, info, ir, body, box = Disk('dry'), {}, room(11, (1.5, 1.35, .75), .014), bowl(), bowl(9, 1.35); k = int(WIND * SR); u = np.arange(k) / k; slow = np.cumsum(1 - .55 * ease(u))
    for s in compose():
        s.play_bass(); CACHE.clear(); n = int(s.len * SR); g = dB(FADER[s.name] - loud(sum(v[:n] for v in s.b.values()))); info[s.name] = {q: round(loud(v[:n] * g), 1) for q, v in s.b.items()}; i0 = int(round(s.t0 * SR)); cut = s.split
        for a, b in ((0, cut + k), (cut + k, None)) if cut else ((0, None),):          # the stop press must kill the room as well, so each side of it has its own
            d = {q: v[a:b] * g for q, v in s.b.items()}; ly = .74 * d['lyre'] + .55 * level(conv(d['lyre'], body), d['lyre']); ly += .45 * filt(ly, 'highpass', 2400, 1); ka = d['kal'] + .35 * filt(d['kal'], 'highpass', 2400, 1) + .30 * level(conv(d['kal'], box), d['kal'])      # a little air on the plucks, and a wooden box under the tines
            y = ly + ka + d['bass'] + .9 * d['pad'] + d['perc']; send = .8 * ly + ka + .12 * d['bass'] + .6 * d['pad'] + .5 * d['perc']; del d, ly, ka; y += .36 * level(conv(send, ir), send); del send
            if b: y[cut:] = np.stack([ndimage.map_coordinates(y[cut - 9:, c], [slow + 8], order=3) for c in (0, 1)], 1) * ((1 - ease(u)) ** 1.2)[:, None]      # the band runs down with the arm: slower, lower, gone
            dst.add(i0 + a, y); del y
        NOTES.extend(s.notes); s.b = None; CACHE.clear()
    e = 20 * np.log10(glide(np.concatenate([env(dst.read(a - 144, b + 144).mean(1))[3:-3] for a, b in blocks(PADN)]), 12, 240) + 1e-6); c = dB(-np.maximum(0, e + 25) * (1 - 1 / 2.2)); hp = Flow('highpass', 38); out = Disk('music')      # hold the big downbeats down
    for a, b in blocks(PADN): out.write(a, hp(dst.read(a, b) * curve(c, a, b)))
    return out, info

# ------------------------------------------------------------------ effects: every one has a cause in the picture
CUES = []
def cue(name, t, snd=None): CUES.append(dict(name=name, picture=round(float(t), 4), sound=round(float(t if snd is None else snd), 4)))
def modal(modes, sec, seed, noise=.2, lp=6000, nd=60):
    r = np.random.default_rng(seed); n = int(sec * SR); t = np.arange(n) / SR; y = sum(a * np.sin(2 * np.pi * f * r.uniform(.985, 1.015) * t + r.uniform(0, 1)) * np.exp(-t * d) for f, a, d in modes)
    m = min(n, 700); y[:m] += filt(r.normal(0, 1, m), 'lowpass', lp, 1) * np.exp(-np.arange(m) / nd) * noise; y[:24] *= np.linspace(0, 1, 24); return fadeout(y / np.abs(y).max(), int(n * .2))
BEAD = [modal(((2350 + 90 * i, 1, 260), (3720 + 60 * i, .55, 340), (5200, .2, 480), (1240, .25, 120)), .06, 40 + i, .35, 5200, 30) for i in range(9)]              # glass on glass, in a cup
THREAD = [modal(((1180 + 46 * i, 1, 150), (2760 + 70 * i, .4, 230), (640, .3, 90)), .07, 60 + i, .3, 4200, 34) for i in range(14)]                                 # a wooden bead sliding home against the last
CLINK = [modal(((1433, .7, 11), (1439, .5, 12), (2212, 1, 14), (2221, .6, 15), (3108, .5, 21), (4390, .25, 32), (5610, .1, 45), (620, .35, 60)), .9, 80 + i, .25, 5000, 30) for i in range(3)]   # enamel on steel
def button(i, down):
    if down: return modal(((118, 1.25, 30), (176, .6, 42), (430, .55, 70), (960 + 30 * i, .30, 120), (2300, .10, 260)), .20, 100 + i, .55, 3200, 55)
    return modal(((205, .5, 60), (610, .7, 95), (1340 + 40 * i, .45, 150), (2700, .12, 260)), .11, 110 + i, .5, 3800, 40)
def air(sec, f, amp, seed, pan=(0, 0), width=.55):     # moving air: noise shaped in time and frequency, never a flat hiss. f, amp: functions of 0..1
    r = np.random.default_rng(seed); n = int(sec * SR) + 2048; ff, tt, Z = signal.stft(r.normal(0, 1, (2, n)), SR, nperseg=1024, noverlap=768); u = np.clip(tt / sec, 0, 1); fc = np.vectorize(f)(u); M = np.exp(-.5 * ((np.log2(np.maximum(ff, 20))[:, None] - np.log2(fc)[None]) / width) ** 2) * np.vectorize(amp)(u)[None] / np.sqrt(fc / 800)[None]
    y = signal.istft(Z * M, SR, nperseg=1024, noverlap=768)[1].T[:int(sec * SR)]; y /= np.sqrt((y ** 2).mean()) * 4 + 1e-9; p = np.interp(np.arange(len(y)) / len(y), (0, 1), pan); y *= np.stack([np.cos((p + 1) * np.pi / 4), np.sin((p + 1) * np.pi / 4)], 1); k = 480; y[:k] *= np.linspace(0, 1, k)[:, None]; return fadeout(y, k)
bump = lambda c, w0, w1: lambda u: np.exp(-.5 * ((u - c) / (w0 if u < c else w1)) ** 2)
def ring(x, r=.12):                                    # how fast the ring of models turns, 0 to 1, x of the way through its turn: the picture's own curve (turn_at in film_shots.py)
    u = x * x / (2 * r * (1 - r)) if x < r else 1 - (1 - x) ** 2 / (2 * r * (1 - r)) if x > 1 - r else (x - r / 2) / (1 - r); return float(min(1., x / r, (1 - x) / r) * (1 - .55 * np.cos(8 * np.pi * u)) / 1.55)

def joints():                                          # the joint angles exactly as the film plays them, as speed, 240 times a second
    fs = 240; t = np.arange(int(TL['total'] * fs)) / fs; q = np.full((len(t), 4), np.nan); R = {k: np.array((RUN2 if k == 'stop' else RUN)[k]['q']).reshape(-1, 4) for k in ('open', 'stop', 'exam')}; reps = [np.array(r['q']).reshape(-1, 4) for r in RUN['reps']]
    def read(v, x, fps): i = np.clip(x * fps, 0, len(v) - 1.001); return np.stack([np.interp(i, np.arange(len(v)), v[:, j]) for j in range(4)], 1)
    speed = np.zeros((len(t), 4))
    def lay(a, b, fn):
        m = np.flatnonzero((t >= a) & (t < b)); speed[m] = np.abs(np.gradient(fn(t[m]), axis=0)) * fs if len(m) > 2 else 0
    lay(0, 4.3, lambda x: read(R['open'], 4.07 - 1.15 + out3(x / 3.4) * 1.2, 30)); lay(4.3, S['people'], lambda x: read(R['open'], (x - 4.3) * .92, 30))
    for x0, x1, i in ((.6, 3.55, 0), (3.6, 5.4, 1), (5.4, 6.8, 2), (6.8, 8.0, 3), (8.0, 9.2, 4), (9.2, 10.4, 4), (12.2, 14.4, 5)): L = len(reps[i]) / 60; lay(S['learn'] + x0, S['learn'] + x1, lambda x, i=i, x0=x0, x1=x1, L=L: read(reps[i], np.minimum((x - S['learn'] - x0) * (L / (x1 - x0) if i < 5 else 1.9), L), 60))
    lay(EXAM, S['sit'], lambda x: read(R['exam'], x - EXAM, 60)); lay(GO, S['made'], lambda x: read(R['stop'], x - GO, 30)); m = (t >= STOP) & (t < STOP + WIND); speed[m] = np.maximum(speed[m], speed[(t > STOP - .12) & (t < STOP - .02)].mean(0) * (1 - ease((t[m] - STOP) / WIND))[:, None])      # it eases to rest over WIND, even if the recording stops sooner
    a = say('end', 1); q0, q1 = np.array([1.4244, 0, .55, -.55]), R['open'][0]; lay(a + .5, a + 2.5, lambda x: q0 + (q1 - q0) * ease((x - a - .75) / 1.5)[:, None]); lay(SHUT, BENT + .05, lambda x: .4 * np.radians([0, 24, 88, 64]) * ease((x - SHUT) / (BENT - SHUT))[:, None])      # the bend: the picture's three angles, at less than half speed so it stays soft
    return t, ndimage.gaussian_filter1d(speed, 2.2, axis=0), fs
def servo():                                           # four small motors: pitch and level follow each joint's real speed, silent at rest; the gears make both waver a little
    t, sp, fs = joints(); H = SR // 2; r = np.random.default_rng(21); w = np.random.default_rng(22); K = ((150, 250, -.25, .8), (118, 300, -.05, 1.), (140, 330, .12, 1.), (190, 420, .25, .6)); half = signal.butter(1, (700, 2600), 'bandpass', fs=H, output='sos'); zi = np.zeros((len(half), 2)); ph0 = np.zeros(4); n = PADN // 2; Y = np.zeros((n, 2), 'f4')
    def waver(sig): x = ndimage.gaussian_filter1d(w.normal(0, 1, len(t)), sig); return x / x.std()
    pw, aw = [.010 * waver(9) + .006 * waver(1.6) for _ in K], [.15 * waver(6) + .10 * waver(1.2) for _ in K]; knots = list(zip((0, .8), (4.2, .8), (4.4, .62), (S['learn'], .62), (S['learn'] + .1, .42), (S['learn'] + 3.4, .42), (S['learn'] + 5, .20), (S['learn'] + 11, .16), (S['test'], .3), (EXAM, .34), (S['sit'], .34), (S['switch'], 1), (S['lips'] - .05, 1), (S['lips'] + .1, .55), (S['made'] + 10, .55), (S['made'] + 10.1, .42), (S['end'] - .05, .42), (S['end'], .6), (S['out'], .6)))
    for i, e in blocks(n):
        T = np.arange(i, e) / H; hiss, zi = signal.sosfilt(half, r.normal(0, 1, e - i), zi=zi)
        for j, (f0, k, pan, g) in enumerate(K):
            v = np.interp(T, t, sp[:, j], right=0); a = np.clip((v - .015) / .9, 0, 1.6) ** .75 * np.maximum(.3, 1 + np.interp(T, t, aw[j])); f = (f0 + k * v) * (1 + np.interp(T, t, pw[j])); ph = ph0[j] + 2 * np.pi * np.cumsum(f) / H; ph0[j] = ph[-1]; x = np.sin(ph + .5 * np.sin(ph / 4)) + .42 * np.sin(2 * ph + .7) + .20 * np.sin(3 * ph) + .10 * np.sin(6 * ph + .3 * np.sin(ph / 2)); x = (x * (1 + .18 * np.sin(ph / 4)) * .5 + hiss * .20 * (1 + .5 * np.sin(ph / 2))) * a * g; Y[i:e, 0] += x * np.cos((pan + 1) * np.pi / 4); Y[i:e, 1] += x * np.sin((pan + 1) * np.pi / 4)
        Y[i:e] *= np.interp(T, *knots)[:, None]
    lp = Flow('lowpass', 3600)
    def read(a, b): i, e = a // 2 - 64, b // 2 + 64; y = np.pad(Y[max(0, i):e], ((max(0, -i), max(0, e - n)), (0, 0))); return lp(signal.resample_poly(y, 2, 1, axis=0)[128:128 + b - a]) * .055       # read in order, once
    return read

def bead_events():                                     # the recorded beads: a tick each time one has rubbed 7 mm along the rest, a click when two meet
    b = ndimage.gaussian_filter1d(np.array(RUN['exam']['b']).reshape(-1, 14, 3), 1.2, axis=0, mode='nearest'); fps = RUN['exam']['fps']; rel = np.gradient(b - b.mean(1, keepdims=True), axis=0) * fps; sp = np.linalg.norm(rel, axis=2); sp = np.maximum(0, sp - .0012); ev = []
    for j in range(14):
        path = np.cumsum(sp[:, j]) / fps / .007 + (j * .618) % 1; k = np.arange(1, int(path[-1]) + 1); i = np.interp(k, path, np.arange(len(path)))
        for x in i[i > 0]: ev.append((x / fps, float(np.interp(x, np.arange(len(sp)), sp[:, j])), j, 'rub'))
    iu = np.triu_indices(14, 1); d = np.linalg.norm(b[:, :, None] - b[:, None], axis=3)[:, iu[0], iu[1]]
    for k in range(d.shape[1]):
        c = d[:, k] < .01735; v = -np.gradient(d[:, k]) * fps
        for i in np.flatnonzero(c[1:] & ~c[:-1]) + 1: ev.append((i / fps, float(v[max(0, i - 2):i + 2].max()) * 2.2, int(iu[0][k]), 'meet'))
    side = b - b.mean(1, keepdims=True); return sorted((t, s, j, k, float(np.clip(side[int(t * fps), j, 0] / .03, -1, 1))) for t, s, j, k in ev)

LEARN = [(x, y if y <= 40 else PATHS['win'] if y == 2306 else PATHS['tries'] if y == 2320 else round(40 + (y - 40) * (PATHS['win'] - 40) / 2266)) for x, y in [(0, 0), (1.6, 3), (3.2, 40), (5.0, 420), (6.9, 980), (9.5, 1700), (11.6, 2306), (12.0, 2320)]]       # the same curve the picture draws the tries with: SHAPE and fitrun in film_shots.py
def swell(buf):                                        # each try of the run is one grain, at the moment its path starts, in the colour of its result
    kinds = np.array(PATHS['kinds']); x, n = zip(*LEARN); tb = np.interp(np.arange(len(kinds)), n, x); a = [say('learn', i) - S['learn'] for i in range(5)]; f = lambda t, i, j: ease((t - a[i] + .15) / .35) * (1 - ease((t - a[j] + .1) / .35)); red, yel, gre = f(tb, 1, 2), f(tb, 2, 3), f(tb, 3, 4)
    w = np.where(kinds == 0, .55 + 1.1 * red - .32 * np.maximum(yel, gre), np.where(kinds == 1, .9 + 1.7 * yel - .5 * np.maximum(red, gre), .5 - .28 * np.maximum(red, yel) + .85 * gre)); rate = np.gradient(tb); g = np.clip((rate / .02) ** .5, .30, 1.6); chord = np.searchsorted((4.8, 6.9, 9.5), tb)
    pool = [[('B3', 'D4', 'F#4'), ('E3', 'G3', 'C#4'), ('G3', 'B3', 'D4'), ('A3', 'D4', 'F#4')], [('F#4', 'B4', 'D5'), ('G4', 'B4', 'C#5'), ('B4', 'C#5', 'F#5'), ('A4', 'D5', 'E5')], [('F#5', 'B5', 'D6'), ('G5', 'B5', 'E6'), ('F#5', 'B5', 'D6'), ('F#5', 'A5', 'D6')]]; r = np.random.default_rng(8); G = {}
    for k in range(3):
        for q in sorted({q for c in pool[k] for q in c}):
            for v in range(5):                         # five of each, no two alike: a few cents apart, longer or shorter, a harder or softer touch
                t = np.arange(int((.09, .16, .26)[k] * SR)) / SR; fq = hz(q) * 2 ** (r.normal(0, 5) / 1200); y = np.sin(2 * np.pi * fq * t) + (.5, .22, .08)[k] * r.uniform(.6, 1.7) * np.sin(2 * np.pi * (2, 2, 2.76)[k] * r.uniform(.994, 1.006) * fq * t); y *= np.exp(-t * (55, 32, 17)[k] * r.uniform(.8, 1.35)) * np.minimum(1, t / ((.0015, .002, .004)[k] * r.uniform(.7, 1.6)))
                y[:200] += filt(r.normal(0, 1, 200), 'lowpass', 3800, 1) * np.exp(-np.arange(200) / 45) * np.minimum(1, np.arange(200) / 20) * r.uniform(.05, .20); G[k, q, v] = fadeout(y * (.9, .6, .42)[k], 700).astype('f4')
    for i in np.flatnonzero(tb > 1.5): k = kinds[i]; put(buf, G[k, pool[k][chord[i]][int(r.integers(3))], int(r.integers(5))], S['learn'] + tb[i], w[i] * g[i] * r.uniform(.5, 1.1) * .034, r.uniform(-.85, .85))
    return tb

def make_fx():
    motor = servo(); near = np.zeros((PADN, 2), 'f4'); r = np.random.default_rng(33)
    # open: the cup leaves the tray on the cut to the whole arm
    put(near, CLINK[0], 4.3 + .12, .065, .3); cue('open: cup leaves the tray', 4.3 + .12)
    # people: a sweep of light takes Shosho out and brings Baraka in; then the camera closes in
    c = say('people', 3); put(near, air(.90, lambda u: 700 + 1500 * u, bump(.48, .24, .21), 1, (-.4, .4)), c - .12, .10); cue('people: Baraka arrives in a sweep of light', c - .12)
    a, L = S['people'], S['learn'] - S['people']; at_ = [say('people', i) - a for i in (1, 2, 3)]      # the arm is drawn in light here, so it has breath and no motor
    put(near, air(1.5, lambda u: 700 + 1500 * ease(u), bump(.35, .16, .28), 40, (.25, .05), .5), a - .10, .075); cue('people: the arm turns to light', a - .10)
    put(near, air(L - .1, lambda u: 1250 + 260 * np.sin(9 * u) + 180 * np.sin(23 * u + 1), lambda u: ease(u * L / 1.2) * (1 - ease((u * L - L + 1.) / .9)) * (.42 + .10 * np.sin(31 * u) + sum(np.exp(-.5 * ((u * L - x - .35) / .30) ** 2) for x in at_)), 41, (.2, -.1), .34), a, .045); cue('people: the light breathes as each person moves', a)
    d = say('people', 4); put(near, air(2.6, lambda u: 260 + 260 * u, bump(.45, .24, .26), 2, (.2, -.1), .8), d - .1, .085); cue('people: camera closes in', d - .1)
    # learn: the tries
    swell(near); cue('learn: first tries draw', S['learn'] + 1.6); q = S['learn'] + 11.2
    put(near, air(9.6, lambda u: 420 + 1500 * u ** 1.5, lambda u: u ** 1.6 * (1 - ease((u - .955) / .045)), 3, (-.3, .3), .9), S['learn'] + 2., .11); put(near, air(1.5, lambda u: 2300 * (1 - u) ** 1.4 + 260, bump(.30, .18, .24), 4, (.35, 0), .7), q, .15); cue('learn: the paths fall away', q)
    # test: 14 beads thread on across the line, then the real beads in the real movement
    a, b = say('test', 1), say('test', 1, 'b'); thread = np.linspace(a, b, 14)
    for i, t in enumerate(thread): put(near, THREAD[i], t, .085 * r.uniform(.9, 1.1), -.35 + .7 * i / 13); cue(f'test: bead {i + 1}', t)
    last = -1
    for t, s, j, k, p in bead_events(): v = (last + 1 + int(r.integers(7))) % 9; last = v; put(near, BEAD[v], EXAM + t, .27 * np.clip(s / .022, .12, 1.) ** .8, .55 * p); cue(f'test: beads {k}', EXAM + t)
    cue('test: 14 of 14', KEPT)
    # sit: she arrives with a line of light
    put(near, air(1.85, lambda u: 500 + 2300 * u, bump(.55, .27, .2), 5, (-.15, .15), .6), S['sit'] + .35, .115); cue('sit: the line of light', S['sit'] + .35)
    # switch: choices light up (times measured from the filmed app; the last, after the stop, is barely there), then the button. The picture cuts to the arm on the press, so no air there
    for i, k in enumerate((.333, 1.233, 2.133, 3.033, 3.933, 4.833, 9.5)): t = S['switch'] + k; put(near, modal(((740, 1, 120), (1660, .3, 200)), .06, 130 + i, .2, 2600, 30), t, .030 if i < 6 else .010, -.25); cue('switch: a choice lights', t)
    for i, (t, g) in enumerate(((GO, .40), (STOP, .46), (RESUME, .24), (CLOSER, .24))): put(near, button(i, True), t, g, .12); put(near, button(i, False), t + .115, g * .42, .12); cue(('switch: press, bring the tea', 'switch: press, stop', 'lips: press, carry on', 'lips: press, come closer')[i], t)
    # made: the pictures turn in one by one. Then the ring never stops: one long rising breath, as fast and as slow as the ring itself
    for i, t in enumerate(STEPS[1:]): put(near, air(.62, lambda u: 210 + 160 * np.sin(np.pi * u), bump(.5, .19, .19), 10 + i, (.45, -.45), .7), t - .30, .10); cue(f'made: design {i + 2} turns in', t - .30)
    put(near, air(TURN[1] - TURN[0], lambda u: 300 * 2 ** (1.7 * u + .6 * ring(u)), lambda u: ring(u) ** .8 * (.65 + .5 * u), 14, (.3, -.3), .65), TURN[0], .15); cue('made: the ring starts to turn', TURN[0])
    put(near, air(LINE[1] - LINE[0], lambda u: 900 + 900 * u, bump(.5, .22, .22), 46, (.85, .1), .5), LINE[0], .09); put(near, air(LINE[3] - LINE[2], lambda u: 1700 + 900 * u, bump(.55, .22, .2), 47, (-.1, -.85), .5), LINE[2], .08); cue('made: the line of light slides in', LINE[0]); cue('made: the line of light leaves', LINE[2])
    for i, t in enumerate(CROSS): put(near, air(.5, lambda u, i=i: 1500 * 2 ** (.18 * i + .3 * u), bump(.5, .17, .22), 20 + i, (.25, -.25), .45), t - .25, .075); cue(f'made: model {i + 1} crosses the light', t)
    put(near, CLINK[1], CROSS[2], .13, -.05); cue('made: the light rings the kettle', CROSS[2])
    for i, t in enumerate(CUTS): q = 2960 * 2 ** ((0, 3, 7)[i] / 12); put(near, modal(((q, 1, 170), (q * 1.73, .5, 260), (q * .47, .3, 130)), .05, 150 + i, .5, 6500, 20), t, .13, (-.2, 0, .2)[i]); cue(f'made: cut at joint {i + 1}', t)
    g, h = PARTS; put(near, air(h - g + .06, lambda u: 700 + 900 * u, bump(.45, .2, .25), 44, (0, .3), .5), g, .075); put(near, air(SHUT - h + .04, lambda u: 1600 - 800 * u, bump(.72, .3, .12), 45, (.3, 0), .5), h, .085); cue('made: the parts slide apart', g)
    put(near, modal(((236, 1, 48), (590, .55, 85), (1720, .22, 190)), .14, 153, .35, 3600, 40), SHUT, .20); cue('made: the parts close', SHUT); cue('made: the arm bends', SHUT)
    # end: a line of light climbs the drawing and leaves the solid arm behind it, the cup arrives in its hand, and then the arm folds down to its tray
    e = say('end', 1); put(near, air(1.15, lambda u: 500 + 1900 * ease(u), bump(.5, .22, .20), 30, (.12, -.05), .55), e - .15, .12); cue('end: the line of light climbs the arm', e - .15); cue('end: the arm folds down', e + .75); u = np.linspace(0, 1, 3001); t = e - .2 + 1.5 * float(u[np.searchsorted(ease(u), .75)]); put(near, CLINK[2], t, .085, .15); cue('end: the cup appears', t)
    ir = room(12, (.55, .45, .3), .006, early=.8); carry = np.zeros((len(ir), 2)); hp, lo, hi, still, k, out = Flow('highpass', 60), Flow('lowpass', 900, 1), Flow('highpass', 120, 1), np.random.default_rng(77), None, Disk('fx')
    for a, b in blocks(PADN):
        m = motor(a, b); x = near[a:b]; wet = conv(.6 * x + .5 * m, ir, len(ir)); wet[:len(ir)] += carry; carry = wet[b - a:].copy(); q = hi(lo(still.normal(0, 1, (b - a, 2)))); k = k or dB(-66) / np.sqrt((q ** 2).mean())
        out.write(a, hp(m + x + .30 * wet[:b - a]) + q * k)                            # and a quiet room, so the stop is a silence and not a hole
    return out

# ------------------------------------------------------------------ voice: cleaned, evened out, never moved or re-pitched
def env(x): return np.sqrt(np.maximum(0, ndimage.uniform_filter1d(x.astype('f8') ** 2, SR // 1000 * 6)[::SR // 1000]))      # level, 1000 times a second
def glide(e, up, down):
    y = np.empty_like(e); s = 0.; au, ad = np.exp(-1 / up), np.exp(-1 / down)
    for i, v in enumerate(e): c = au if v > s else ad; s = c * s + (1 - c) * v; y[i] = s
    return y
def curve(y, a, b): return np.interp(np.arange(a, b), np.arange(len(y)) * (SR // 1000), y)[:, None]                         # a 1 kHz curve, read at the sample rate
def follow(x, up, down): return curve(glide(env(x), up, down), 0, len(x))[:, 0]                                            # a smooth level follower
def make_voice():
    V, lines = Disk('voice', 1), []
    for sh in TL['shots']:
        for y in sh['say']:
            x, sr = sf.read(FILM / 'voice' / y['f']); assert sr * 2 == SR; x = signal.resample_poly(x, 2, 1); x = np.concatenate([x, np.zeros(960)]); x = filt(x, 'highpass', 78, 2); X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR) + 1e-3
            eq = -1.8 * np.exp(-.5 * (np.log2(f / 270) / .55) ** 2) + 2.6 * np.exp(-.5 * (np.log2(f / 3300) / .75) ** 2); x = np.fft.irfft(X * dB(eq), len(x)); x *= dB(-20 - lufs(np.stack([x, x], 1)))
            full, ess = follow(x, 4, 90), signal.sosfiltfilt(sos('bandpass', (5200, 11000)), x); e = follow(ess, 2, 45); cut = np.clip(20 * np.log10((e + 1e-6) / (.030 + 0 * full)), 0, 7) * .75; x = x - ess * (1 - dB(-cut))
            lv = 20 * np.log10(follow(x, 7, 110) + 1e-6); over = lv + 24; gr = np.where(over < -3, 0, np.where(over > 3, over, (over + 3) ** 2 / 12)) * (1 - 1 / 2.4); x = x * dB(-gr); x *= dB(-16.4 - lufs(np.stack([x, x], 1)))
            for _ in range(4): c = (np.tan(np.pi * 190 / SR) - 1) / (np.tan(np.pi * 190 / SR) + 1); x = signal.lfilter([c, 1], [1, c], x)   # even out the lopsided peaks of speech
            x = limit(x[:, None], dB(-4.4))[:, 0]; n = 240; x[:n] *= np.linspace(0, 1, n); x[-n:] *= np.linspace(1, 0, n); i = int(round((sh['start'] + y['a']) * SR)); V.add(i, x[:, None]); lines.append((sh['start'] + y['a'], sh['start'] + y['b'], y['f'], float(gr.max()), float(cut.max())))
    return V, lines

# ------------------------------------------------------------------ mix
WANT = dict(learn0=19., learn1=17., learn2=15.5, learn3=13.5, learn4=14., end0=15., end1=15., end2=15., lips0=15., open0=15., open1=15., open2=15.)
def balance(voice, music, fx, lines):                  # ride the bed under each line until the voice is far enough above it, with slow hands
    def P(d, a, b): i, j = int(a * SR), int(b * SR); return 10 * np.log10((kweight(np.broadcast_to(d.read(i - SR, j), (j - i + SR, 2)))[SR:] ** 2).sum(1).mean() + 1e-12)
    depth, fdepth = [], []
    for a, b, name, *_ in lines:
        want = WANT.get(name[:-4], 13.8); v, m, f = P(voice, a, b), P(music, a, b), P(fx, a, b); fd = min(0., v - want - 6 - f); f += fd; room_ = 10 * np.log10(max(1e-12, 10 ** ((v - want) / 10) - 10 ** (f / 10))); depth.append(float(np.clip(room_ - m + 1.2, -16, -2.5))); fdepth.append(fd)   # +1.2: the carve takes about that much more
    def ride(d, up=.16, hold=.10, down=.48):
        g = np.zeros(PADN // 48); t = np.arange(len(g)) / 1000
        for (a, b, *_), x in zip(lines, d): g = np.minimum(g, x * np.where(t < a, ease((t - a + up + .05) / up), 1 - ease((t - b - hold) / down)))
        for (a, x), (b, y) in zip(((l[1], v) for l, v in zip(lines, d)), ((l[0], v) for l, v in zip(lines[1:], d[1:]))):
            if b - a < 1.0: m = (t > a) & (t < b); g[m] = np.minimum(g[m], max(x, y) + 3)    # between close lines it only breathes, it does not pump
        return dB(ndimage.gaussian_filter1d(g, 45))
    return ride(depth), ride(fdepth), np.clip(1 - ride([-60.] * len(lines)), 0, 1), depth, fdepth
def over(get, a, b): y = np.abs(signal.resample_poly(get(a - 200, b + 200).astype('f8'), 4, 1, axis=0)).max(1); return y[:len(y) // 4 * 4].reshape(-1, 4).max(1)[200:200 + b - a].astype('f4')      # the 4x oversampled peak around each sample
def reader(x): return lambda a, b: np.pad(x[max(0, a):b], ((max(0, -a), max(0, b - len(x))), (0, 0)))
def peaks(get, n): return np.concatenate([over(get, a, b) for a, b in blocks(n)])
def true_peak(x, n=None): return 20 * np.log10(peaks(*((x, n) if callable(x) else (reader(x), len(x)))).max())
def hold(pk, ceil):                                    # look-ahead limiter: the gain that keeps those peaks under the ceiling
    w = int(.004 * SR) | 1; g = np.minimum(1, ceil / np.maximum(pk, 1e-9)); g = ndimage.minimum_filter1d(g, 2 * w + 1); g = ndimage.uniform_filter1d(g, w); return ndimage.uniform_filter1d(g, w)
def limit(x, ceil): return x * hold(peaks(reader(x), len(x)), ceil)[:, None]

def main():
    log = lambda *a: print(f'{time.time() - T00:5.1f}s {peak_mb()[0]:4.0f} MB', *a, flush=True); log('ready'); voice, lines = make_voice(); log('voice, most compression %.1f dB, most de-ess %.1f dB' % (max(l[3] for l in lines), max(l[4] for l in lines))); music, info = make_music(); log('music'); fx = make_fx(); log('effects', len(CUES), 'cues')
    for k, v in info.items(): print('      ', k.ljust(7), v)
    gm, gf, talk, depth, fd = balance(voice, music, fx, lines); log('bed under each line, dB:', *(f'{l[2][:-4]}:{d:.0f}/{e:.0f}' for l, d, e in zip(lines, depth, fd))); mix, st, M = Disk('mix'), dict(voice=Disk('voice2'), music=Disk('music2'), fx=Disk('fx2')), 4800; band = sos('bandpass', (1100, 3900), 1)
    for a, b in blocks(N):
        t = np.arange(a, b) / SR; end = (np.minimum(1, t / .02) * np.cos(np.clip((t - (TL['total'] - .60)) / .585, 0, 1) * np.pi / 2) ** 2)[:, None]; m = music.read(a - M, b + M); m = m[M:-M] - signal.sosfiltfilt(band, m, axis=0)[M:-M] * (.16 + .44 * curve(talk, a, b)); x = dict(voice=np.repeat(voice.read(a, b), 2, 1) * end, music=m * curve(gm, a, b) * end, fx=fx.read(a, b) * curve(gf, a, b) * end)
        for k in x: st[k].write(a, x[k])
        mix.write(a, sum(x.values()))
    g = 0.; pk = peaks(mix.read, N); log('peaks')
    for i in range(4):
        c = hold(pk * dB(g), dB(-1.75)); play = lambda a, b: mix.read(a, b) * (c[a:b, None] * dB(g))
        if i < 3: g += -15.0 - lufs(play, N)
    r = np.random.default_rng(1)
    with sf.SoundFile(HERE / 'mix.wav', 'w', SR, 2, 'PCM_16') as f:
        for a, b in blocks(N):
            x = play(a, b)
            if b == N: x[-32:] *= np.linspace(1, 0, 32)[:, None]
            q = np.round(x * 32767 + r.random(x.shape) - r.random(x.shape)).clip(-32768, 32767).astype('i2')
            if b == N: q[-1] = 0
            f.write(q)
    for k, d in st.items():
        with sf.SoundFile(OUT / f'{k}.wav', 'w', SR, 2, 'PCM_24') as f:
            for a, b in blocks(N): f.write((d.read(a, b) * dB(g)).clip(-1, 1))
    (OUT / 'notes.json').write_text(json.dumps(NOTES), encoding='utf-8'); (HERE / 'cues.json').write_text(json.dumps(dict(unit='seconds of film time', bpm='100 at heart, 92 to 103 as it follows the picture', key='D major', beats={k: [[round(a, 4), b] for a, b in v] for k, v in TEMPO.items()}, cues=sorted(CUES, key=lambda c: c['picture'])), indent=1), encoding='utf-8')
    with sf.SoundFile(HERE / 'mix.wav') as f:
        def back(a, b): f.seek(max(0, a)); x = f.read(max(0, min(b, N) - max(0, a)), always_2d=True); return np.pad(x, ((max(0, -a), max(0, b - N)), (0, 0)))
        log(f'mix.wav {len(f) / SR:.5f}s  {lufs(back, N):.2f} LUFS  true peak {true_peak(back, N):.2f} dB  gain {g:+.1f} dB  most limiting {20 * np.log10(c.min()):.1f} dB')
    for d in (TMP / f'{k}.f4' for k in ('dry', 'music', 'fx', 'voice', 'mix', 'voice2', 'music2', 'fx2')): d.unlink(missing_ok=True)
    print('peak memory: %.0f MB in RAM, %.0f MB promised' % peak_mb())
if __name__ == '__main__': main()
