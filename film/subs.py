"""Subtitles from the voice clock. python film/subs.py [out.srt]"""
import json, os, sys
D = os.path.dirname(os.path.abspath(__file__)); T = json.load(open(D + '/data/timeline.json', encoding='utf-8')); L = []
for s in T['shots']:
    for y in s['say']:
        t = y['t'].replace("'", '’'); a, b = s['start'] + y['a'], s['start'] + y['b']; w = t.split()
        if len(t) > 62:                                   # two cues, cut at the punctuation nearest the middle
            k = min((i for i in range(2, len(w) - 1)), key=lambda i: abs(len(' '.join(w[:i])) - len(t) / 2) - (14 if w[i - 1][-1] in ',.' else 0)); f = len(' '.join(w[:k])) / len(t)
            L += [[a, a + (b - a) * f, ' '.join(w[:k])], [a + (b - a) * f, b, ' '.join(w[k:])]]
        else: L.append([a, b, t])
for i, c in enumerate(L): c[1] = min(max(c[1] + .35, c[0] + 1.0), L[i + 1][0] - .04 if i + 1 < len(L) else T['total'] - .2)
def st(x): m = round(x * 1000); return f'{m // 3600000:02d}:{m // 60000 % 60:02d}:{m // 1000 % 60:02d},{m % 1000:03d}'
def fold(t):
    if len(t) <= 42: return t
    w = t.split(); k = min(range(1, len(w)), key=lambda i: abs(len(' '.join(w[:i])) - len(t) / 2)); return ' '.join(w[:k]) + '\n' + ' '.join(w[k:])
out = sys.argv[1] if len(sys.argv) > 1 else D + '/mkono-film.srt'
open(out, 'w', encoding='utf-8', newline='\n').write('\n'.join(f'{i}\n{st(a)} --> {st(b)}\n{fold(t)}\n' for i, (a, b, t) in enumerate(L, 1)))
bad = [t for a, b, t in L if len(t) / (b - a) > 20 or b <= a]; print(len(L), 'cues; too fast:', bad)
