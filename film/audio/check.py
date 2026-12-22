"""Measures film/audio/mix.wav and its stems, because nobody checking it can hear it. python film/audio/check.py [old.wav] [--quick]
Prints loudness, voice against bed, clicks, the stop, sync and tuning, and draws film/out/audio/check.png.
It reads ten seconds at a time and keeps only small curves (100 levels a second), so it stays well under 500 MB."""
import json, os, sys
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')     # one thread's worth of buffers, not twelve
import numpy as np, soundfile as sf
from scipy import ndimage, signal
import score as M
from score import SR, S, N, TL, OUT, HERE, blocks
print = __import__('functools').partial(print, flush=True)
db = lambda x: 20 * np.log10(np.maximum(x, 1e-7)); order = [s['id'] for s in TL['shots']]; ends = {s['id']: s['end'] for s in TL['shots']}
lines = [(s['start'] + y['a'], s['start'] + y['b'], y['f'][:-4]) for s in TL['shots'] for y in s['say']]; HOP = 480

class Wav:                                             # a sound file read in windows; silence past either end
    def __init__(s, path): s.f = sf.SoundFile(path); s.n = len(s.f); assert s.f.samplerate == SR
    def __call__(s, a, b):
        i, j = max(0, a), max(0, min(b, s.n)); s.f.seek(min(i, s.n)); x = s.f.read(max(0, j - i), dtype='f4', always_2d=True); x = np.repeat(x, 2, 1) if x.shape[1] == 1 else x; return x if (i, j) == (a, b) else np.pad(x, ((i - a, b - j), (0, 0)))
    def cut(s, a, b): return s(int(a * SR), int(b * SR))
class Bed:                                             # everything but the voice
    n = N
    def __call__(s, a, b): return st['music'](a, b) + st['fx'](a, b)
    def cut(s, a, b): return s(int(a * SR), int(b * SR))
class K:                                               # K-weighting that carries on from block to block
    def __init__(s): s.z = [np.zeros((2, 2)), np.zeros((2, 2))]
    def __call__(s, x):
        for i, (b, a) in enumerate(M.KW): x, s.z[i] = signal.lfilter(b, a, x, axis=0, zi=s.z[i])
        return x
def hops(x): p = (x.astype('f8') ** 2).sum(1); p = np.pad(p, (0, -len(p) % HOP)); return p.reshape(-1, HOP).sum(1)                                                # energy, 100 times a second
def energy(get, *chain):                               # one curve of 100 energies a second, after the given filters
    out = []
    for a, b in blocks(get.n):
        x = get(a, b)
        for f in chain: x = f(x)
        out.append(hops(x))
    return np.concatenate(out)
def mean(e, a, b): return 10 * np.log10(e[int(round(a * 100)):int(round(b * 100))].mean() / HOP + 1e-12)
def gated(e, a=0, b=1e9):                              # integrated loudness from such a curve
    e = e[int(round(a * 100)):int(min(len(e), round(b * 100)))]; c = np.concatenate([[0], np.cumsum(e)]); p = (c[40::10] - c[:-40:10][:len(c[40::10])]) / (40 * HOP); p = p[p > 1e-7]; return -.691 + 10 * np.log10(p[p > p.mean() / 10].mean()) if len(p) else -99.
mono = lambda x: np.repeat(x.mean(1, keepdims=True), 2, 1)
def share(get, lo=200): p = sum(signal.welch(get(a, b).mean(1), SR, nperseg=8192)[1] * (b - a) for a, b in blocks(get.n) if b - a >= 8192); f = np.fft.rfftfreq(8192, 1 / SR); return 10 * np.log10(p[f >= lo].sum() / p.sum())

def basics(get, name):
    s = np.zeros(2); xy = np.zeros((2, 2)); full = 0
    for a, b in blocks(get.n): x = get(a, b).astype('f8'); s += x.sum(0); xy += x.T @ x; full += int((np.abs(x) >= .9999).sum())
    k = energy(get, K()); c = xy / get.n - np.outer(s, s) / get.n ** 2; print(f'{name}: {get.n} samples = {get.n / SR:.5f} s, {gated(k):.2f} LUFS, true peak {M.true_peak(get, get.n):.2f} dB, samples at full scale {full}, DC {np.abs(s / get.n).max():.1e}, L/R correlation {c[0, 1] / np.sqrt(c[0, 0] * c[1, 1]):.2f}, mono loss {gated(energy(get, mono, K())) - gated(k):+.1f} LU')
    print('   per shot LUFS:', '  '.join(f'{q} {gated(k, S[q], ends[q]):.1f}' for q in order))

mix = Wav(HERE / 'mix.wav'); st = {k: Wav(OUT / f'{k}.wav') for k in ('voice', 'music', 'fx')}; bed = Bed(); print(mix.f.subtype, mix.f.samplerate); basics(mix, 'mix')
old = [a for a in sys.argv[1:] if not a.startswith('--')]
if old: basics(Wav(old[0]), 'old')
for k in ('music', 'fx'): e = energy(st[k], K()); print(f'   {k} per shot LUFS:', '  '.join(f'{q} {mean(e, S[q], ends[q]) - .691:.1f}' for q in order))
kv, kb = energy(st['voice'], K()), energy(bed, K()); mid = lambda: M.Flow('bandpass', (1000, 4000)); mv, mb = energy(st['voice'], mid()), energy(bed, mid()); ph = lambda: M.Flow('highpass', 350, 3); pv, pb = energy(st['voice'], mono, ph()), energy(bed, mono, ph())
vb = [(n, mean(kv, a, b) - mean(kb, a, b), mean(mv, a, b) - mean(mb, a, b), mean(pv, a, b) - mean(pb, a, b)) for a, b, n in lines]; print('voice over bed, dB (loudness | 1-4 kHz | phone):', '  '.join(f'{n} {x:.0f}|{y:.0f}|{z:.0f}' for n, x, y, z in vb)); print(f'   lowest {min(v[1] for v in vb):.1f} ({min(vb, key=lambda v: v[1])[0]}), median {np.median([v[1] for v in vb]):.1f}; lowest in 1-4 kHz {min(v[2] for v in vb):.1f}; lowest on a phone {min(v[3] for v in vb):.1f}')
side = lambda x: x[:, :1] - x[:, 1:]; both = lambda x: x[:, :1] + x[:, 1:]; print(f"   music width: side {10 * np.log10(energy(st['music'], side).sum() / energy(st['music'], both).sum()):.1f} dB of mid; voice side {np.sqrt(energy(st['voice'], side).max() / HOP):.0e}"); print(f"   voice line loudness spread {np.ptp([mean(kv, a, b) for a, b, _ in lines]):.1f} dB; music energy above 200 Hz {share(st['music']):.1f} dB of all, mix {share(mix):.1f}")
level = lambda get, a, b: db(np.sqrt([(get.cut(t, t + .05) ** 2).mean() for t in np.arange(a, b, .05)])); back, last = M.at('switch', M.BACK) - M.STOP, M.at('switch', M.BACK - .05); u = M.WIND
print(f"stop: music {level(st['music'], M.STOP - .5, M.STOP - .06).max():.0f} dBFS just before, {level(st['music'], M.STOP + u * .4, M.STOP + u * .55).max():.0f} half way through the {u:.2f} s wind-down, {level(st['music'], M.STOP + u + .02, last - .05).max():.0f} at its loudest from there to +{last - M.STOP:.2f} s; whole bed in that gap {db(np.sqrt((bed.cut(M.STOP + u + .05, last) ** 2).mean())):.0f} dBFS; first music again at +{back:.3f} s")

edges = [x for a, b, _ in lines for x in (a, b)] + [M.STOP, *(S[k] for k in order)]
def corner(get, a, b): x = get(a - 600, b + 603).astype('f8'); d = np.abs(np.diff(x, 3, axis=0)).max(1); return (d / (ndimage.uniform_filter1d(d, 481) + 2e-5))[600:600 + b - a]
for n, get in st.items():                              # a click is a corner far sharper than the few milliseconds around it
    top = max((float(k.max()), a + int(k.argmax())) for a, b in blocks(get.n) for k in [corner(get, a, b)]); e = max((float(corner(get, max(0, int(t * SR) - 60), int(t * SR) + 60).max()), t) for t in edges); print(f'corners, {n}: sharpest {top[0]:.0f}x its surroundings at {top[1] / SR:.3f} s; at the edits no more than {e[0]:.0f}x ({e[1]:.3f} s)')
print('first and last 5 ms peak:', f'{db(np.abs(mix(0, 240)).max()):.0f}, {db(np.abs(mix(mix.n - 240, mix.n)).max()):.0f} dBFS')

def onset(get, t, lo=300, w=.045, back=.03):           # when the sound really starts to jump near t: the steepest rise of a 1.3 ms level, then back to 30% of the way up
    a, pad = int((t - w) * SR), SR // 2; x = signal.sosfiltfilt(M.sos('highpass', lo), get(a - pad, int((t + w + .02) * SR) + pad).astype('f8'), axis=0)[pad:-pad]; e = np.sqrt(np.maximum(0, ndimage.uniform_filter1d((x ** 2).sum(1), 64))); base = np.median(e[:int(back * SR / 2)]); i = int(np.argmax(np.gradient(ndimage.gaussian_filter1d(e, 40)))); pk = e[i:i + 480].max(); j = i
    while j > 0 and e[j] > base + .3 * (pk - base): j -= 1
    return (a + j) / SR, float(db(pk) - db(base + 1e-6))
B, say, Lr = M.at, M.say, S['learn']
hits = [('open: cut to the whole arm', 4.3, B('open', 7)), ('cut to people', S['people'], B('people', 0)), ('Baraka half drawn', say('people', 3) + .30, B('people', 12)), ('red', say('learn', 1) - .15, B('learn', 8)), ('yellow', say('learn', 2) + .02, B('learn', 11.5)), ('green', say('learn', 3) + .02, B('learn', 15.75)), ('one path left', Lr + 12, B('learn', 20)), ('cut to test', S['test'], B('test', 0)), ('14 of 14', M.KEPT, B('test', 15)), ('cut to sit', S['sit'], B('sit', 0)), ('cut to switch', S['switch'], B('switch', 0)), ('press: bring the tea', M.GO, B('switch', 9)), ('cut to lips', S['lips'], B('lips', 0)), ('cut to made', S['made'], B('made', 0))] + [(f'design {i + 1} turns in', t, B('made', b)) for i, (t, b) in enumerate(zip(M.STEPS, (.5, 2, 3.5, 5, 6.5))) if i] + [(f'model {i + 1} on the light', t, B('made', b)) for i, (t, b) in enumerate(zip(M.CROSS, M.XB))] + [('the arm closes and bends', M.SHUT, B('made', 16.5)), ('the bend settles', M.BENT, B('made', 18))] + [('cut to end', S['end'], B('end', 0)), ('That comes next', say('end', 1), B('end', 8)), ('Mkono (name)', say('end', 2), B('end', 11))]
far = []; print(f'music against picture, ms (beat, then measured attack). The stop press is at {M.STOP:.3f}, the cut to learn at {Lr:.3f}; neither has a note:')
for n, t, b in hits:
    o, r = onset(st['music'], b); e = 1000 * (o - t); print(f'   {n}: {t:.3f}  beat {1000 * (b - t):+.0f}  attack {e:+.0f}' + ('' if r > 6 else '  (soft)')); far += [f'{n} {e:+.0f}{"" if r > 6 else " (soft attack; beat %+.0f)" % (1000 * (b - t))}'] if abs(e) > 40 else []
C = json.loads((HERE / 'cues.json').read_text())['cues']; err = []; print('effects against picture, ms, attacks measured in the effects stem:')
for c in C:
    if any(x in c['name'] for x in ('sweep', 'camera', 'fall away', 'line of light', 'folds', 'turns in', 'tries draw', '14 of 14', 'beads', 'crosses', 'ring starts', 'apart', 'bends', 'to light', 'breathes')): continue
    o, r = onset(st['fx'], c['picture'], 3000 if any(x in c['name'] for x in ('cup', 'kettle', 'joint')) else 300, .03); e = 1000 * (o - c['picture']); err += [(e, c['name'])] if r > 6 else []; far += [f"{c['name']} {e:+.0f}"] if r > 6 and abs(e) > 40 else []; print(f"   {c['name']}: {c['picture']:.3f} {e:+.1f}{'' if r > 6 else ' (masked)'}", end=';')
w = max(err, key=lambda x: abs(x[0])); print(f'\n   worst {w[0]:+.1f} ms ({w[1]}) over {len(err)}'); print('MORE THAN 40 ms OFF:', '; '.join(far) or 'none'); ev = M.bead_events(); print(f'   beads: {len(ev)} ticks, {sum(e[3] == "meet" for e in ev)} meetings; busiest half second starts {M.EXAM + .5 * np.argmax(np.histogram([e[0] for e in ev], np.arange(0, 6.1, .5))[0]) - S["test"]:.1f} s into the shot')
_, sp, fs = M.joints(); a, b = int(4.8 * fs), int(10.2 * fs); h = SR // fs; e = np.sqrt(ndimage.uniform_filter1d((st['fx'](a * h - SR, b * h + SR).astype('f8') ** 2).sum(1), SR // 10))[SR:-SR][::h]; print(f'   motor level follows joint speed, correlation from 4.8 to 10.2 s: {np.corrcoef(e, sp[a:b].sum(1))[0, 1]:.2f}')

cents = []
for fn, notes in ((M.lyre, 'D3 G3 A3 B3 D4 F#4 A4 B4 D5 F#5 A5'), (M.kalimba, 'A4 B4 D5 F#5 A5 D6 F#6')):
    for n in notes.split(): x = fn(n, False, v=1); x = x if x.ndim == 1 else x[:, 0]; f0 = M.hz(n); X = np.abs(np.fft.rfft(x[2000:] * np.hanning(len(x) - 2000), 2 ** 19)); f = np.arange(len(X)) * SR / 2 ** 19; j = (f > f0 * .97) & (f < f0 * 1.03); cents.append(f'{n} {1200 * np.log2(f[j][np.argmax(X[j])] / f0):+.1f}')
print('tuning, cents off equal temperament:', '  '.join(cents))
L = [(t, t + min(d, .6), M.hz(q), i, q) for t, d, i, q, g in json.loads((OUT / 'notes.json').read_text()) if M.hz(q) < 185]; rub = [(a[4], b[4], round(max(a[0], b[0]), 2), round(min(a[1], b[1]) - max(a[0], b[0]), 2)) for x, a in enumerate(L) for b in L[x + 1:] if min(a[1], b[1]) - max(a[0], b[0]) > .12 and .5 < abs(12 * np.log2(a[2] / b[2])) < 2.6]
print(f'low notes under 185 Hz: {len(L)}; pairs closer than a minor third that sound together for more than 0.12 s: {len(rub)}', rub[:12])

if '--quick' not in sys.argv:
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    def shape(get): y = [get(a, b).mean(1) for a, b in blocks(get.n)]; y = np.concatenate([np.stack([f(v[:len(v) // 240 * 240].reshape(-1, 240), axis=1) for f in (np.min, np.max)]) for v in y], 1); return np.arange(y.shape[1]) * 240 / SR, y[0], y[1]
    F = np.geomspace(40, 16000, 260); spec = []; win = np.hanning(4096) / 1024; bins = np.fft.rfftfreq(4096, 1 / SR)
    for a, b in blocks(mix.n):                         # one spectrum every 50 ms, kept on 260 log-spaced rows
        x = mix(a - 2048, b + 2048).mean(1); spec += [np.interp(F, bins, np.abs(np.fft.rfft(x[i:i + 4096] * win))) for i in range(0, b - a, 2400)]
    fig, ax = plt.subplots(6, 1, figsize=(30, 22), sharex=True, gridspec_kw=dict(height_ratios=(1, 1, 1, 1, 3, 1.6)))
    for a, (n, get, c) in zip(ax, (('mix', mix, '#14213D'), ('voice', st['voice'], '#1F7A4D'), ('music', st['music'], '#17409A'), ('effects', st['fx'], '#D9381E'))): a.fill_between(*shape(get), color=c, lw=0); a.set_ylabel(n); a.set_ylim(*((-1, 1) if n in ('mix', 'voice') else (-.4, .4)))
    ax[4].pcolormesh(np.arange(len(spec)) * .05, F, db(np.array(spec).T), vmin=-95, vmax=-25, cmap='magma', shading='nearest', rasterized=True); ax[4].set_yscale('log'); ax[4].set_ylim(40, 16000); ax[4].set_ylabel('mix, Hz')
    for k, c, n in ((kv, '#1F7A4D', 'voice'), (kb, '#17409A', 'music + effects')): ax[5].plot(np.arange(len(k)) * .01, -.691 + 10 * np.log10(ndimage.uniform_filter1d(k, 40) / HOP + 1e-9), c=c, label=n, lw=2)
    ax[5].set_ylim(-60, -8); ax[5].legend(loc='lower left'); ax[5].set_ylabel('loudness, 0.4 s'); ax[5].grid(alpha=.3)
    for a in ax:
        for k in order: a.axvline(S[k], c='k' if a is not ax[4] else 'w', lw=1.6)
        for x in (M.GO, M.STOP, M.RESUME, M.KEPT, *M.CROSS, *M.STEPS, M.CUTS[0], M.SHUT, M.BENT, M.STOP + M.WIND, 4.3, Lr + 12): a.axvline(x, c='#F2A81D', lw=.9, ls='--')
    for k in order: ax[0].text(S[k] + .1, 1.05, k, fontsize=16)
    ax[5].set_xticks(range(0, 89, 2)); ax[5].set_xlim(0, TL['total']); plt.tight_layout(); plt.savefig(OUT / 'check.png', dpi=62); print('picture', OUT / 'check.png')
print('peak memory: %.0f MB in RAM, %.0f MB promised' % M.peak_mb())
