"""Checks a repaired model against the one it came from, and works out the footplate heights. numpy and Pillow only.

    python blender/repair_check.py arm   before/arm.glb   after/arm.glb
    python blender/repair_check.py chair before/chair.glb after/chair.glb
    python blender/repair_check.py feet  after/chair.glb shosho.glb baraka.glb

Every line says ok or FAULT; the exit code is 1 when there is a FAULT."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from repair import CT, CUP, JOINT, NC, NODES, RAISE, acc, load, points, soup
bad = []
def tell(ok, text): print(('ok     ' if ok else 'FAULT  ') + text, flush=True); ok or bad.append(text)
def parts(path): j, b = load(path); return j, b, {n['name']: {j['materials'][q['material']]['name']: soup(j, b, q) for q in j['meshes'][n['mesh']]['primitives']} for n in j['nodes']}
def sound(path, names): # the file itself
    j, b = load(path); tell([n['name'] for n in j['nodes']] == names, f'nodes {[n["name"] for n in j["nodes"]]}'); tell(all(not set(n) - {'mesh', 'name'} for n in j['nodes']), 'every node sits at zero, without turning or scaling')
    for i, a in enumerate(j['accessors']):
        v = j['bufferViews'][a['bufferView']]; size = np.dtype(CT[a['componentType']]).itemsize * NC[a['type']] * a['count']; good = size <= v['byteLength'] and v['byteOffset'] + v['byteLength'] <= len(b) and v['byteOffset'] % 4 == 0
        if not good: tell(False, f'accessor {i} runs out of its data')
    tris = {}
    for n in j['nodes']:
        for q in j['meshes'][n['mesh']]['primitives']:
            P, N, U, I = (acc(j, b, k) for k in (q['attributes']['POSITION'], q['attributes']['NORMAL'], q['attributes']['TEXCOORD_0'], q['indices'])); a = j['accessors'][q['attributes']['POSITION']]; tris[n['name']] = tris.get(n['name'], 0) + len(I) // 3
            if not (I.max() < len(P) and np.isfinite(P).all() and np.isfinite(U).all() and np.abs(np.linalg.norm(N, axis=1) - 1).max() < .01 and np.allclose(P.min(0), a['min']) and np.allclose(P.max(0), a['max'])): tell(False, f'{n["name"]}: numbers out of range')
    tell(True, f'all {len(j["accessors"])} accessors read in full; triangles {tris}, {sum(tris.values())} in all; {os.path.getsize(path)} bytes'); return j, b
def same_pictures(x, y):
    def raw(p): j, b = load(p); return [b[(v := j['bufferViews'][m['bufferView']]).get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']] for m in j['images']]
    tell(raw(x) == raw(y), 'textures unchanged, byte for byte')
def edges(S): # edges used once (open) and more than twice, as (n, 2, 3) points
    P = np.round(S[:, :, :3].reshape(-1, 3) * 1e5).astype(np.int64); u, i = np.unique(P, axis=0, return_inverse=True); i = i.reshape(-1, 3); i = i[(i[:, 0] != i[:, 1]) & (i[:, 1] != i[:, 2]) & (i[:, 0] != i[:, 2])]; E = np.sort(np.concatenate([i[:, [0, 1]], i[:, [1, 2]], i[:, [2, 0]]]), 1); e, n = np.unique(E, axis=0, return_counts=True); return u[e[n == 1]] / 1e5, u[e[n > 2]] / 1e5
def holes(E, tol=.0003): # the open edges with no other open edge within 0.3 mm of their middle; the rest are seams between texture patches that touch
    if not len(E): return np.zeros(0, bool)
    from scipy.spatial import cKDTree
    t = np.linspace(.04, .96, 24)[None, :, None]; P = (E[:, None, 0] * (1 - t) + E[:, None, 1] * t).reshape(-1, 3); own = np.repeat(np.arange(len(E)), 24); d, i = cKDTree(P).query(E.mean(1), k=40); d[own[i] == np.arange(len(E))[:, None]] = 9; return d.min(1) > tol
def length(E): return float(np.linalg.norm(E[:, 0] - E[:, 1], axis=1).sum()) if len(E) else 0.

def arm(x, y):
    j, b = sound(y, [n for n, _ in NODES]); same_pictures(x, y); _, _, A = parts(x); _, _, B = parts(y); m = j['asset']['extras']['mkono_mm']; Z = dict(NODES); own = {'upper': 0, 'fore': 1, 'hand': 2}
    for k, _ in NODES: p, q = (np.concatenate([s[..., :3].reshape(-1, 3) for s in D[k].values()]) for D in (A, B)); d = np.abs(np.r_[p.min(0) - q.min(0), p.max(0) - q.max(0)]).max() * 1000; tell(d < 6, f'{k}: outer size moved by at most {d:.1f} mm; before {np.round(p.min(0), 3)} {np.round(p.max(0), 3)}, after {np.round(q.min(0), 3)} {np.round(q.max(0), 3)}')
    def showing(D, new): # open edges that can be seen: not inside a barrel, not under the turntable
        out = {}
        for k in D:
            E = edges(np.concatenate([s for n, s in D[k].items() if n not in ('core', 'foot', 'joint')]))[0]; c = E.mean(1) + [0, 0, Z[k]] if len(E) else np.zeros((0, 3)); hid = np.zeros(len(E), bool)
            for t in range(3): f = m['barrels'][t]; hid |= (np.hypot(c[:, 0], c[:, 2] - JOINT[t]) < f['R'] / 1000 - .0006) & (np.abs(c[:, 1]) < f['L'] / 1000)
            if k == 'base': r = np.hypot(c[:, 0], c[:, 1]); hid |= (c[:, 2] < .0) | ((np.abs(c[:, 2] - m['foot']['cut'] / 1000) < 1e-4) & new) # the trimmed edge, which the new rim starts from
            h = ~hid & holes(E); out[k] = (E[h], c[h])
        return out
    a, e = showing(A, False), showing(B, True)
    for k in e: tell(length(e[k][0]) < max(.012, .15 * length(a[k][0])), f'{k}: holes in sight wider than 0.3 mm, edge length before {length(a[k][0]) * 1000:.0f} mm, after {length(e[k][0]) * 1000:.0f} mm' + (f', around {np.round(np.median(e[k][1], 0), 3)}' if len(e[k][1]) else ''))
    for k, t in own.items(): # a barrel that is truly round about the joint looks the same at every angle, so checking it once covers the whole range
        S = B[k]['joint']; V = np.unique(np.round(S[..., :3].reshape(-1, 3), 6), axis=0); f = m['barrels'][t]; h = np.hypot(V[:, 0], V[:, 2]); drum = V[(h > f['R'] / 1000 - 1e-4) & (h < f['R'] / 1000 + 1e-4) & (np.abs(V[:, 1]) < f['L'] / 1000)]; tell(len(drum) > 40 and np.ptp(np.hypot(drum[:, 0], drum[:, 2])) < 2e-5, f'{k}: barrel round about its joint to {np.ptp(np.hypot(drum[:, 0], drum[:, 2])) * 1000 if len(drum) else -1:.3f} mm, {len(drum)} points'); o, n = edges(S); tell(len(o) == 0, f'{k}: new parts closed, {len(o)} open edges')
        E = edges(np.concatenate([s for n, s in B[k].items() if n != 'joint']))[0]; r = np.hypot(E[..., 0], E[..., 2]); near = r.max(1) < .97 * f['R'] / 1000; tell(near.sum() > 20 and r[near].min() > .80 * f['R'] / 1000, f'{k}: neck ends {near.sum()} edges inside its own barrel')
    f = m['foot']; D = m['barrels'][0]; V = points(B['upper']['joint'], 200000)[0] + [0, 0, JOINT[0]]
    # the foot is round and so is the drum, so one position stands for every turn and every bend: take the furthest corner between turntable and rim
    q = V[(V[:, 2] > f['turntable'] / 1000) & (V[:, 2] < f['rim'] / 1000)]; q = q[np.abs(q[:, 1]) < D['L'] / 1000 + 1e-4]; worst = f['wall'] - np.hypot(q[:, 0], q[:, 1]).max() * 1000; tell(worst > 0, f'foot: the drum clears the rim by {worst:.1f} mm at every angle'); V = V[(V[:, 2] > f['turntable'] / 1000) & (V[:, 2] < f['rim'] / 1000)]; print(f'       white end discs reach {np.hypot(V[:, 0], V[:, 1]).max() * 1000:.1f} mm against a wall at {f["wall"]:.1f} mm (over it, they dip into the rim on a clean line)')
    H = B['hand']['joint'][..., :3]; H = np.concatenate([H.reshape(-1, 3), points(B['hand']['joint'], 200000)[0], points(B['hand']['Material_0'], 300000)[0]]); H = H[H[:, 0] > .045]; r = np.hypot(H[:, 0] - CUP['x'], H[:, 1]); z = H[:, 2]
    under = z[(r < .028) & (z < .02)].max(); tell(abs(under - CUP['z']) < .0004, f'cup: its floor is {(CUP["z"] - under) * 1000:.2f} mm under it'); side = (z > CUP['z'] + .001) & (z < CUP['z'] + CUP['h']); tell(abs(r[side].min() - CUP['r']) < .0002, f'cup: the nearest thing beside it is at {r[side].min() * 1000:.2f} mm, its own side is at {CUP["r"] * 1000:.1f} mm')
    ang = np.degrees(np.arctan2(H[:, 1], H[:, 0] - CUP['x'])) % 360; touch = [bool((side & (np.abs(ang - w) < 8) & (r < CUP['r'] + .0002)).any()) for w in (60, 180, 300)]; tell(all(touch), f'cup: held by the collar at 60, 180 and 300 degrees {touch}'); above = z > m['ring'][4] / 1000 + .0056; tell(not above.any() or r[above].min() > CUP['rim'] + .001, f'cup: way in from above is {r[above].min() * 1000 if above.any() else 99:.1f} mm wide in radius, its widest point is {CUP["rim"] * 1000:.1f} mm; it stands {(CUP["z"] + CUP["h"]) * 1000 - m["ring"][4] - m["ring"][5]:.0f} mm above the ring for a helper to hold')

def chair(x, y):
    sound(y, ['chair', 'feet']); same_pictures(x, y); _, _, A = parts(x); _, _, B = parts(y); n = sum(len(s) for s in A['chair'].values()); k = len(B['chair']['Material_0']) + len(B['feet']['Material_0']); tell(abs(n - k) < 60,f'Meshy faces: {n} before, {k} after, shared between chair and feet')
    p = A['chair']['Material_0'][..., :3].reshape(-1, 3); q = np.concatenate([s[..., :3].reshape(-1, 3) for d in B.values() for s in d.values()]); tell(np.abs(np.r_[p.min(0) - q.min(0), p.max(0) - q.max(0)]).max() < .0005, f'size unchanged {np.round(q.min(0), 3)} {np.round(q.max(0), 3)}'); f = B['feet']['Material_0'][..., :3].reshape(-1, 3); print(f'       footplates {np.round(f.min(0), 3)} {np.round(f.max(0), 3)}')
    for d in B: o, _ = edges(B[d]['joint']); tell(len(o) == 0, f'{d}: new tubes closed, {len(o)} open edges')
    T, F = (B[d]['joint'][..., :3].reshape(-1, 3) for d in ('feet', 'chair'))
    for s in (1, -1):
        t, c = T[T[:, 1] * s > 0], F[F[:, 1] * s > 0]; x0, y0 = (t[t[:, 2] > t[:, 2].max() - .002][:, :2].min(0) + t[t[:, 2] > t[:, 2].max() - .002][:, :2].max(0)) / 2; sl = c[np.hypot(c[:, 0] - x0, c[:, 1] - y0) < .0145]; top = t[:, 2].max(); tell(top + RAISE[0] > sl[:, 2].min() + .01, f'{"left" if s > 0 else "right"}: inner tube reaches {top:.3f} m, sleeve {sl[:, 2].min():.3f} to {sl[:, 2].max():.3f} m, so it stays inside from {RAISE[0]} to {RAISE[1]} m')

def feet(c, *people): # the lowest raise at which a shoe touches a plate, for each person and each sideways lean; the cushion height is added on top
    _, _, C = parts(c); G = points(C['feet']['Material_0'], 300000)[0]; J = C['feet']['joint'][..., :3].reshape(-1, 3); cell = .004; grid = lambda P: np.floor((P[:, :2] + 1) / cell).astype(int); top = {}
    for (x, y), z in zip(map(tuple, grid(G)), G[:, 2]): top[(x, y)] = max(top.get((x, y), -9), z)
    for path in people:
        name = os.path.basename(path)[:-4]; _, _, P = parts(path); S = next(iter(P[name].values())); S = S[S[:, :, 2].min(1) < S[..., 2].min() + .30]; X = points(S, 400000)[0]; row = {}
        for lean in (0, -8, -4, 4, 8):
            a = np.radians(-lean); Y = X.copy(); y, z = X[:, 1], X[:, 2] - .62; Y[:, 1] = y * np.cos(a) - z * np.sin(a); Y[:, 2] = .62 + y * np.sin(a) + z * np.cos(a); L = Y[Y[:, 2] < Y[:, 2].min() + .16]; low = {}
            for k, z in zip(map(tuple, grid(L)), L[:, 2]): low[k] = min(low.get(k, 9), z)
            d = {s: np.array([low[k] - top[k] for k in low if k in top and (k[1] * cell - 1) * s > 0]) for s in (1, -1)}; row[lean] = {s: (float(np.percentile(v, 1)) if len(v) > 15 else None) for s, v in d.items()}
            if not lean:
                have = [v for v in row[0].values() if v is not None]
                if not have: tell(False, f'{name}: no shoe is over a plate; person {np.round(L.min(0), 3)} {np.round(L.max(0), 3)}, plates {np.round(G.min(0), 3)} {np.round(G.max(0), 3)}'); break
                h = min(have); tell(all(v is not None for v in row[0].values()), f'{name}: both shoes are over a plate, {[len(v) for v in d.values()]} cells of 4 mm'); tell(RAISE[0] <= h and h + .08 <= RAISE[1], f'{name}: FOOTPLATE HEIGHT {h:.4f} m (left shoe alone {row[0][1]}, right {row[0][-1]}); with the thickest cushion {h + .08:.3f} m, the tubes allow {RAISE[1]} m')
                for s, v in d.items():
                    if len(v): print(f'       {"left" if s > 0 else "right"} sole at that height: {np.percentile(v - h, 5) * 1000:.1f} / {np.median(v - h) * 1000:.1f} / {np.percentile(v - h, 90) * 1000:.1f} mm over the plate (5 / 50 / 90 in 100 cells)')
                for s in (1, -1): t = J[J[:, 1] * s > 0]; x0, y0 = (t.min(0) + t.max(0))[:2] / 2; g = np.hypot(Y[:, 0] - x0, Y[:, 1] - y0).min(); tell(g > .011, f'{name}: leg and shoe pass the {"left" if s > 0 else "right"} tube {g * 1000 - 10:.0f} mm away')
        print('       with a lean (degrees: height that touches first)', {k: round(min(x for x in v.values() if x is not None), 4) if any(x is not None for x in v.values()) else None for k, v in row.items()})

if __name__ == '__main__': {'arm': arm, 'chair': chair, 'feet': feet}[sys.argv[1]](*sys.argv[2:]); print('repair_check:', f'{len(bad)} FAULT' if bad else 'all ok'); sys.exit(bool(bad))
