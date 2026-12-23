"""The basket hand as one closed solid in millimetres, for a 3D printer. numpy only.   python blender/print_hand.py after/arm.glb print/mkono-hand.stl

It isn't Meshy's surface: it is a solid rebuilt from the sizes measured on Meshy's hand (kept in the repaired arm.glb), with a floor, a collar on three spokes and a
flange with two 3.4 mm screw holes where the wrist would be. It hasn't been printed, and nothing here says how strong it is.
Axes as in the arm: x out from the wrist, z up. The solid is described by distances, then turned into triangles on a grid (marching tetrahedra)."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from repair import CUP, load
STEP, FLOOR, POST, FLANGE, GAP, COLLAR = 1.2, 3., 5., 6., .6, 3.2 # grid, floor thickness, post and spoke width, flange thickness, room left inside the collar for a rubber strip (mm)
j, _ = load(sys.argv[1]); m = j['asset']['extras']['mkono_mm']; cx, cy, R, Ry, zr, tr = m['ring']; lx, ly, Rl, Ryl, _ = m['low']; ax, z0 = CUP['x'] * 1000, CUP['z'] * 1000; cr = CUP['r'] * 1000; tr = max(tr, 3.); zf = z0 - FLOOR / 2; x0 = cx - R - 26 # the flange's outer face; m['ring'], m['low']: centre and half sizes, slightly oval
def box(p, c, h, r=1.): q = [np.abs(p[i] - c[i]) - (h[i] - r) for i in range(3)]; return np.sqrt(sum(np.maximum(v, 0) ** 2 for v in q)) + np.minimum(np.maximum(np.maximum(q[0], q[1]), q[2]), 0) - r
def oval(u, v, a, b): r = np.hypot(u, v); w = np.arctan2(v, u); k = np.hypot(np.cos(w) / a, np.sin(w) / b); return r - 1 / np.maximum(k, 1e-9) # close to the true distance, zero on the oval
def edge(a, b, r): a, b = a + r, b + r; return np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - r # where two faces meet, rounded
def solid(x, y, z): # below zero inside
    p = (x, y, z); d = np.sqrt(oval(x - cx, y - cy, R, Ry) ** 2 + (z - zr) ** 2) - tr; join = lambda a, b, k=1.5: np.minimum(a, b) - np.maximum(k - np.abs(a - b), 0) ** 2 / (4 * k) # soft joins, no sharp inside corners
    d = join(d, edge(oval(x - lx, y - ly, Rl + 2.5, Ryl + 2.5), np.abs(z - zf) - FLOOR / 2, 1.3))
    for i in range(8): a = np.pi / 8 + i * np.pi / 4; t = np.clip((z - zf) / (zr - zf), 0, 1); d = join(d, np.maximum(np.hypot(x - (lx + (cx - lx) * t + (Rl + (R - Rl) * t) * np.cos(a)), y - (ly + (cy - ly) * t + (Ryl + (Ry - Ryl) * t) * np.sin(a))) - POST / 2, np.maximum(zf - z, z - zr)))
    r = np.hypot(x - ax, y); d = join(d, edge(np.maximum(cr + GAP - r, r - cr - GAP - COLLAR), np.abs(z - zr) - 6, 1.4), 1.) # the collar round the cup, and its three spokes
    for a in (60, 180, 300): c, e = np.cos(np.radians(a)), np.sin(np.radians(a)); u = (x - ax) * c + y * e; d = join(d, np.maximum(np.maximum(np.hypot(-(x - ax) * e + y * c, z - zr) - POST / 2, cr + GAP + 1 - u), oval(x - cx, y - cy, R, Ry)), 1.)
    d = join(d, box(p, ((x0 + cx - R) / 2, 0, zr), ((cx - R - x0) / 2, 9, 8), 2.)); d = join(d, box(p, (x0 + FLANGE / 2, 0, zr), (FLANGE / 2, 22, 11), 1.5), 2.)
    for s in (-1, 1): d = np.maximum(d, np.minimum(1.7 - np.hypot(y - s * 15.5, z - zr), x0 + FLANGE + 6 - x)) # screw holes, through the flange only
    return np.maximum(d, np.minimum(cr + .2 - r, z - z0)) # the space for the cup itself stays free
def tetra(F, o): # marching tetrahedra: every grid cell is split the same way, so neighbours always meet edge to edge
    n = F.shape; idx = np.arange(F.size, dtype=np.int64).reshape(n); c = [F[a:n[0] - 1 + a, b:n[1] - 1 + b, e:n[2] - 1 + e] for e in (0, 1) for b in (0, 1) for a in (0, 1)]; lo, hi = c[0].copy(), c[0].copy()
    for k in c[1:]: np.minimum(lo, k, out=lo); np.maximum(hi, k, out=hi)
    q = idx[:-1, :-1, :-1][(lo < 0) & (hi > 0)]; off = np.array([a * n[1] * n[2] + b * n[2] + e for e in (0, 1) for b in (0, 1) for a in (0, 1)]); f = F.reshape(-1); T = np.concatenate([q[:, None] + off[list(t)] for t in ((0, 1, 3, 7), (0, 3, 2, 7), (0, 2, 6, 7), (0, 6, 4, 7), (0, 4, 5, 7), (0, 5, 1, 7))])
    s = f[T] < 0; T = np.take_along_axis(T, np.argsort(~s, 1, kind='stable'), 1); k = s.sum(1); at = lambda i: np.stack(np.unravel_index(i, n), -1) * float(STEP) + o; tri, want = [], [] # corners inside the solid first
    A = T[k == 1]; tri.append(np.stack([A[:, [0, 1]], A[:, [0, 2]], A[:, [0, 3]]], 1)); want.append(at(A[:, 1:]).mean(1) - at(A[:, 0]))
    A = T[k == 3]; tri.append(np.stack([A[:, [0, 3]], A[:, [1, 3]], A[:, [2, 3]]], 1)); want.append(at(A[:, 3]) - at(A[:, :3]).mean(1))
    A = T[k == 2]; w = at(A[:, 2:]).mean(1) - at(A[:, :2]).mean(1); a, b, c_, d = A[:, [0, 2]], A[:, [0, 3]], A[:, [1, 3]], A[:, [1, 2]]; tri += [np.stack([a, b, c_], 1), np.stack([a, c_, d], 1)]; want += [w, w]
    tri, want = np.concatenate(tri), np.concatenate(want); mid = at(tri).mean(2); flip = (np.cross(mid[:, 1] - mid[:, 0], mid[:, 2] - mid[:, 0]) * want).sum(1) < 0; tri[flip] = tri[flip][:, [0, 2, 1]]
    e = np.sort(tri, 2); u, i = np.unique(e[..., 0] * F.size + e[..., 1], return_inverse=True); a, b = u // F.size, u % F.size; t = np.clip(f[a] / (f[a] - f[b]), .03, .97)[:, None]; return at(a) + (at(b) - at(a)) * t, i.reshape(-1, 3)
lo = np.array([x0 - 3, -max(Ry, Ryl) - tr - 4 - abs(cy), z0 - FLOOR - 3]); hi = np.array([max(cx + R, lx + Rl) + tr + 4, max(Ry, Ryl) + tr + 4 + abs(cy), zr + 14]); g = [np.arange(a, b + STEP, STEP, dtype=np.float32) for a, b in zip(lo, hi)]; F = np.empty([len(v) for v in g], np.float32); y, z = np.meshgrid(g[1], g[2], indexing='ij')
for i, x in enumerate(g[0]): F[i] = solid(np.full_like(y, x), y, z) # one slice at a time, to stay small
F[np.abs(F) < 1e-4] = 1e-4; V, I = tetra(F, np.array([v[0] for v in g], float))
E = np.concatenate([I[:, [0, 1]], I[:, [1, 2]], I[:, [2, 0]]]); key = E[:, 0].astype(np.int64) * len(V) + E[:, 1]; back = E[:, 1].astype(np.int64) * len(V) + E[:, 0]; closed = len(np.unique(key)) == len(key) and np.array_equal(np.sort(key), np.sort(back)); lab = np.arange(len(V))
while True:
    old = lab.copy(); k = lab[I].min(1); [np.minimum.at(lab, I[:, c], k) for c in range(3)]; lab = lab[lab]
    if (lab == old).all(): break
pieces = len(np.unique(lab)); P = V[I]; vol = (np.cross(P[:, 0], P[:, 1]) * P[:, 2]).sum() / 6; N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); ar = np.linalg.norm(N, axis=1)
q = np.random.default_rng(5).choice(len(I), 20000, p=ar / ar.sum()); c = P[q].mean(1); n = N[q] / ar[q][:, None]; thick = np.full(len(q), np.nan); live = np.ones(len(q), bool) # straight in from the surface until it comes out again
for d in np.arange(.4, 40, .1):
    s = c - n * d; out = live & (solid(s[:, 0], s[:, 1], s[:, 2]) > 0); thick[out] = d; live &= ~out
os.makedirs(os.path.dirname(os.path.abspath(sys.argv[2])), exist_ok=True); r = np.zeros(len(I), np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])); r['n'] = N / np.maximum(ar, 1e-12)[:, None]; r['v'] = P
with open(sys.argv[2], 'wb') as f: f.write(b'Mkono basket hand, millimetres, not yet printed'.ljust(80)); f.write(np.uint32(len(I)).tobytes()); f.write(r.tobytes())
print(f'print_hand: {len(I)} triangles, size {np.round(V.max(0) - V.min(0), 1)} mm, volume {vol / 1000:.1f} cm3, closed {closed}, pieces {pieces}, {os.path.getsize(sys.argv[2]) / 1e6:.1f} MB'); print(f'  designed: floor {FLOOR} mm, posts {POST} mm, rings {2 * tr:.1f} mm, flange {FLANGE} mm, collar {COLLAR} mm, {GAP} mm left inside it for rubber'); print(f'  measured straight through the solid: thinnest 1 in 100 is {np.nanpercentile(thick, 1):.1f} mm, 1 in 10 is {np.nanpercentile(thick, 10):.1f} mm (rounded edges read thinner than the part)')
sys.exit(0 if closed and pieces == 1 and vol > 0 else 1)
