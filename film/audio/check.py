"""Measures film/audio/mix.wav and its stems, because nobody checking it can hear it. python film/audio/check.py [old.wav]
Prints loudness, voice against bed, clicks, the stop, sync and tuning, and draws film/out/audio/check.png."""
import json, sys
import numpy as np, soundfile as sf
from scipy import ndimage, signal
import score as M
from score import SR, S, TL, OUT, HERE, lufs, loud, true_peak, kweight
db = lambda x: 20 * np.log10(np.maximum(x, 1e-7)); order = [s['id'] for s in TL['shots']]; ends = {s['id']: s['end'] for s in TL['shots']}
lines = [(s['start'] + y['a'], s['start'] + y['b'], y['f'][:-4]) for s in TL['shots'] for y in s['say']]; cut = lambda x, a, b: x[int(a * SR):int(b * SR)]

def basics(x, name):
    i = np.argmax(np.abs(x).max(1)); print(f'{name}: {len(x)} samples = {len(x) / SR:.5f} s, {lufs(x):.2f} LUFS, true peak {true_peak(x):.2f} dB, samples at full scale {int((np.abs(x) >= .9999).sum())}, DC {np.abs(x.mean(0)).max():.1e}, L/R correlation {np.corrcoef(x[:, 0], x[:, 1])[0, 1]:.2f}, mono loss {lufs(np.repeat(x.mean(1, keepdims=True), 2, 1)) - lufs(x):+.1f} LU')
    print('   per shot LUFS:', '  '.join(f'{k} {lufs(cut(x, S[k], ends[k])):.1f}' for k in order))
def band_share(x, lo=200): f, p = signal.welch(x.mean(1), SR, nperseg=8192); return 10 * np.log10(p[f >= lo].sum() / p.sum())
def phone(x): return signal.sosfilt(signal.butter(3, 350, 'highpass', fs=SR, output='sos'), np.repeat(x.mean(1, keepdims=True), 2, 1), axis=0)

mix, _ = sf.read(HERE / 'mix.wav'); st = {k: sf.read(OUT / f'{k}.wav')[0] for k in ('voice', 'music', 'fx')}; bed = st['music'] + st['fx']; print = __import__('functools').partial(print, flush=True); print(sf.info(HERE / 'mix.wav').subtype, SR); basics(mix, 'mix')
if len(sys.argv) > 1 and '--' not in sys.argv[1]: basics(sf.read(sys.argv[1], always_2d=True)[0], 'old')
for k in ('music', 'fx'): print(f'   {k} per shot LUFS:', '  '.join(f'{q} {loud(cut(st[k], S[q], ends[q])):.1f}' for q in order))
P = lambda x, a, b: 10 * np.log10((cut(x, a, b) ** 2).sum(1).mean() + 1e-12); kv, kb = kweight(st['voice']), kweight(bed); mid = signal.butter(2, (1000, 4000), 'bandpass', fs=SR, output='sos'); mv, mb = signal.sosfilt(mid, st['voice'], axis=0), signal.sosfilt(mid, bed, axis=0); pv, pb = phone(st['voice']), phone(bed)
vb = [(n, P(kv, a, b) - P(kb, a, b), P(mv, a, b) - P(mb, a, b), P(pv, a, b) - P(pb, a, b)) for a, b, n in lines]; print('voice over bed, dB (loudness | 1-4 kHz | phone):', '  '.join(f'{n} {x:.0f}|{y:.0f}|{z:.0f}' for n, x, y, z in vb)); print(f'   lowest {min(v[1] for v in vb):.1f} ({min(vb, key=lambda v: v[1])[0]}), median {np.median([v[1] for v in vb]):.1f}; lowest in 1-4 kHz {min(v[2] for v in vb):.1f}; lowest on a phone {min(v[3] for v in vb):.1f}')
print(f"   music width: side {10 * np.log10(((st['music'][:, 0] - st['music'][:, 1]) ** 2).mean() / ((st['music'][:, 0] + st['music'][:, 1]) ** 2).mean()):.1f} dB of mid; voice side {np.abs(st['voice'][:, 0] - st['voice'][:, 1]).max():.0e}"); print(f"   voice line loudness spread {np.ptp([loud(cut(st['voice'], a, b)) for a, b, _ in lines]):.1f} dB; music energy above 200 Hz {band_share(st['music']):.1f} dB of all, mix {band_share(mix):.1f}")
w = int(.05 * SR); quiet = lambda a, b: db(np.sqrt(np.array([(cut(st['music'], x, x + .05) ** 2).mean() for x in np.arange(a, b, .05)]))); q = quiet(M.STOP - .5, M.STOP + 1.3); print(f'stop: music {q[:9].max():.0f} dBFS just before, {quiet(M.STOP + .05, M.at("switch", 14.4) - .05).max():.0f} dBFS loudest from 50 ms after to {M.at("switch", 14.45) - M.STOP:.2f} s after; first music again at +{M.at("switch", 14.5) - M.STOP:.3f} s; bed with effects in that gap {quiet(0, .1)[0]:.0f}'.split('; bed')[0], f'; whole bed there {db(np.sqrt((cut(bed, M.STOP + .30, M.at("switch", 14.45)) ** 2).mean())):.0f} dBFS')
edges = [x for a, b, _ in lines for x in (a, b)] + [M.STOP, *(S[k] for k in order)]
for n, x in st.items():                                # a click is a corner far sharper than the few milliseconds around it
    d = np.abs(np.diff(x, 3, axis=0)).max(1); k = d / (ndimage.uniform_filter1d(d, 481) + 2e-5); at_edges = max(edges, key=lambda t: k[max(0, int(t * SR) - 60):int(t * SR) + 60].max()); i = int(np.argmax(k)); print(f'corners, {n}: sharpest {k[i]:.0f}x its surroundings at {i / SR:.3f} s; at the edits no more than {k[max(0, int(at_edges * SR) - 60):int(at_edges * SR) + 60].max():.0f}x ({at_edges:.3f} s)', end='; ')
print(); print('first and last 5 ms peak:', f'{db(np.abs(mix[:240]).max()):.0f}, {db(np.abs(mix[-240:]).max()):.0f} dBFS')

def onset(x, t, w=.045, back=.03):                     # when the sound really starts to jump near t: the steepest rise of a 1.3 ms level, then back to 30% of the way up
    a = int((t - w) * SR); e = np.sqrt(ndimage.uniform_filter1d((x[max(0, a):int((t + w + .02) * SR)] ** 2).sum(1), 64)); base = np.median(e[:int(back * SR / 2)]); i = int(np.argmax(np.gradient(ndimage.gaussian_filter1d(e, 40)))); pk = e[i:i + 480].max(); j = i
    while j > 0 and e[j] > base + .3 * (pk - base): j -= 1
    return max(0, a) / SR + j / SR, db(pk) - db(base + 1e-6)
def clean(x, lo=300): return signal.sosfiltfilt(signal.butter(2, lo, 'highpass', fs=SR, output='sos'), x, axis=0)
mu, ef, hi = clean(st['music']), clean(st['fx']), clean(st['fx'], 3000); B = M.at
hits = [('open: cut to the whole arm', 4.3, B('open', 7)), ('cut to people', S['people'], B('people', 0)), ('Baraka is there (sweep half way)', M.say('people', 3) + .2, B('people', 12)), ('cut to learn', S['learn'], None), ('red', M.say('learn', 1) - .15, B('learn', 8)), ('yellow', M.say('learn', 2) + .02, B('learn', 11.5)), ('green', M.say('learn', 3) + .02, B('learn', 15.75)), ('one path left', S['learn'] + 12, B('learn', 20)), ('cut to test', S['test'], B('test', 0)), ('14 of 14', M.KEPT, B('test', 15)), ('cut to sit', S['sit'], B('sit', 0)), ('cut to switch', S['switch'], B('switch', 0)), ('press: bring the tea', M.GO, B('switch', 9)), ('press: stop (music ends)', M.STOP, None), ('cut to lips', S['lips'], B('lips', 0)), ('cut to made', S['made'], B('made', 0))] + [(f'design {i + 1} turns in', t, B('made', b)) for i, (t, b) in enumerate(zip(M.STEPS, (.5, 2, 3.5, 5, 6.5))) if i] + [(f'wipe {i + 1}', t, B('made', 8 + 2 * i)) for i, t in enumerate(M.WIPES)] + [('cut to end', S['end'], B('end', 0)), ('That comes next', M.say('end', 1), B('end', 8)), ('Mkono (name)', M.say('end', 2), B('end', 11))]
print('music against picture, ms (beat, then measured attack):')
for n, t, b in hits:
    if b is None: print(f'   {n}: {t:.3f}'); continue
    o, r = onset(mu, b); print(f'   {n}: {t:.3f}  beat {1000 * (b - t):+.0f}  attack {1000 * (o - t):+.0f}' + ('' if r > 6 else '  (soft)'))
C = json.loads((HERE / 'cues.json').read_text())['cues']; err = []; print('effects against picture, ms, attacks measured in the effects stem:')
for c in C:
    if any(x in c['name'] for x in ('sweep', 'camera', 'fall away', 'line of light', 'solid arm', 'turns in', 'tries draw', '14 of 14', 'beads', 'wipe')): continue
    o, r = onset(hi if 'cup' in c['name'] or 'kettle' in c['name'] else ef, c['picture'], .03); err.append(1000 * (o - c['picture'])) if r > 6 else None; print(f"   {c['name']}: {c['picture']:.3f} {1000 * (o - c['picture']):+.1f}{'' if r > 6 else ' (masked)'}", end=';')
print(f'\n   worst {max(err, key=abs):+.1f} ms over {len(err)}'); ev = M.bead_events(); print(f'   beads: {len(ev)} ticks, {sum(e[3] == "meet" for e in ev)} meetings; busiest half second starts {M.EXAM + .5 * np.argmax(np.histogram([e[0] for e in ev], np.arange(0, 6.1, .5))[0]) - S["test"]:.1f} s into the shot')
_, sp, fs = M.joints(); e = np.sqrt(ndimage.uniform_filter1d((st['fx'] ** 2).sum(1), SR // 10))[::SR // fs][:len(sp)]; duck = 1; m = slice(int(4.8 * fs), int(10.2 * fs)); print(f'   motor level follows joint speed, correlation from 4.8 to 10.2 s: {np.corrcoef(e[m], sp[m].sum(1))[0, 1]:.2f}')
bad = []
for fn, notes in ((M.lyre, 'D3 G3 A3 B3 D4 F#4 A4 B4 D5 F#5 A5'), (M.kalimba, 'A4 B4 D5 F#5 A5 D6 F#6')):
    for n in notes.split():
        x = fn(n, False, v=0); x = x if x.ndim == 1 else x[:, 0]; f0 = M.hz(n); X = np.abs(np.fft.rfft(x[2000:] * np.hanning(len(x) - 2000), 2 ** 20)); f = np.fft.rfftfreq(2 ** 20, 1 / SR); j = (f > f0 * .97) & (f < f0 * 1.03); bad.append((1200 * np.log2(f[j][np.argmax(X[j])] / f0), n, fn(n, False) is None))
print('tuning, cents off equal temperament:', '  '.join(f'{n} {c:+.1f}' for c, n, _ in bad))
L = [(t, t + min(d, .6), M.hz(q), i, q) for t, d, i, q, g in json.loads((OUT / 'notes.json').read_text()) if M.hz(q) < 185]; rub = [(a[4], b[4], round(max(a[0], b[0]), 2), round(min(a[1], b[1]) - max(a[0], b[0]), 2)) for x, a in enumerate(L) for b in L[x + 1:] if min(a[1], b[1]) - max(a[0], b[0]) > .12 and .5 < abs(12 * np.log2(a[2] / b[2])) < 2.6]
print(f'low notes under 185 Hz: {len(L)}; pairs closer than a minor third that sound together for more than 0.12 s: {len(rub)}', rub[:12]); print('steady tones under 200 Hz, by section (Hz: dB):', '  '.join(k + ' ' + ','.join(f'{f[i]:.0f}:{10 * np.log10(p[i] / p.max()):.0f}' for i in sorted([i for i in signal.find_peaks(p)[0] if f[i] < 200 and p[i] > p.max() * .05], key=lambda i: -p[i])[:4]) for k in ('people', 'learn', 'switch', 'made', 'end') for f, p in [signal.welch(cut(st['music'], S[k], ends[k]).mean(1), SR, nperseg=32768)]))

if '--quick' in sys.argv: sys.exit()
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fig, ax = plt.subplots(6, 1, figsize=(30, 22), sharex=True, gridspec_kw=dict(height_ratios=(1, 1, 1, 1, 3, 1.6))); T = lambda n: np.arange(n) * 240 / SR
for a, (n, x, c) in zip(ax, (('mix', mix, '#14213D'), ('voice', st['voice'], '#1F7A4D'), ('music', st['music'], '#17409A'), ('effects', st['fx'], '#D9381E'))): y = x.mean(1); y = y[:len(y) // 240 * 240].reshape(-1, 240); a.fill_between(T(len(y)), y.min(1), y.max(1), color=c, lw=0); a.set_ylabel(n); a.set_ylim(*((-1, 1) if n in ('mix', 'voice') else (-.4, .4)))
f, t, Z = signal.stft(mix.mean(1), SR, nperseg=4096, noverlap=2048); ax[4].pcolormesh(t, f[1:], db(np.abs(Z[1:])), vmin=-95, vmax=-25, cmap='magma', shading='auto', rasterized=True); ax[4].set_yscale('log'); ax[4].set_ylim(40, 16000); ax[4].set_ylabel('mix, Hz')
g = int(.4 * SR); lv = lambda k: -.691 + 10 * np.log10(ndimage.uniform_filter1d((k ** 2).sum(1), g)[::2400] + 1e-9)
for k, c, n in ((kv, '#1F7A4D', 'voice'), (kb, '#17409A', 'music + effects')): ax[5].plot(np.arange(len(lv(k))) * .05, lv(k), c=c, label=n, lw=2)
ax[5].set_ylim(-60, -8); ax[5].legend(loc='lower left'); ax[5].set_ylabel('loudness, 0.4 s'); ax[5].grid(alpha=.3)
for a in ax:
    for k in order: a.axvline(S[k], c='k' if a is not ax[4] else 'w', lw=1.6)
    for x in (M.GO, M.STOP, M.RESUME, M.KEPT, *M.WIPES, *M.STEPS, 4.3, S['learn'] + 12): a.axvline(x, c='#F2A81D', lw=.9, ls='--')
for k in order: ax[0].text(S[k] + .1, 1.05, k, fontsize=16)
ax[5].set_xticks(range(0, 89, 2)); ax[5].set_xlim(0, TL['total']); plt.tight_layout(); plt.savefig(OUT / 'check.png', dpi=62); print('picture', OUT / 'check.png')
