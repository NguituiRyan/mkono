"""Before and after pictures of the repaired models, drawn with numpy (a depth buffer and one light). No Blender, no browser, no graphics card.

    python blender/look.py arm    before/arm.glb   after/arm.glb   out.png          the foot and the elbow, at rest, at the lips and at the furthest bends
    python blender/look.py cup    before/arm.glb   after/arm.glb   out.png          the basket with the cup in it: side, above, below, and the empty basket
    python blender/look.py chair  before/chair.glb after/chair.glb out.png person.glb height
    python blender/look.py model  one.glb          -               out.png          one model from six sides; the insides of surfaces are magenta

Left column before, right column after. These check shapes and edges; they aren't what the app or the film looks like."""
import os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from repair import CUP, acc, load, picture, soup, turned
W, H = 520, 400
def rot(ax, a): c, s = np.cos(a), np.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]] if ax == 'y' else [[c, -s, 0], [s, c, 0], [0, 0, 1]])
def model(path): # [(node, soup, texture, colour)]
    j, b = load(path); seen = {}; out = []
    for n in j['nodes']:
        for q in j['meshes'][n['mesh']]['primitives']:
            p = j['materials'][q['material']].get('pbrMetallicRoughness', {}); t = p.get('baseColorTexture'); k = t and t['index']
            if t and k not in seen: seen[k] = picture(j, b, t)
            S = soup(j, b, q); S[..., :3] += n.get('translation', [0, 0, 0]); out.append((n['name'], S, seen.get(k), np.array(p.get('baseColorFactor', [1, 1, 1, 1])[:3]) ** (1 / 2.2)))
    return out
def posed(M, q): # the same turns as app/src/scene/stage.ts
    R1 = rot('z', q[0]) @ rot('y', q[1]); t1 = np.array([0, 0, .05]); R2 = R1 @ rot('y', q[2]); t2 = t1 + R1 @ [0, 0, .30]; R3 = R2 @ rot('y', q[3]); t3 = t2 + R2 @ [0, 0, .28]; X = {'base': (np.eye(3), np.zeros(3)), 'upper': (R1, t1), 'fore': (R2, t2), 'hand': (R3, t3)}
    return [(S, *X[n], tex, col) for n, S, tex, col in M], X
def cup(): # the drawn cup, as in stage.ts
    p = [(0, 0), (0, .029), (.004, .0325), (.02, .034), (.085, .0352), (.085, .0328), (.02, .031), (.005, .028), (.005, 0)]; S = turned([((0, 0), p)], 'z', 48); S[..., :3] += [CUP['x'], 0, CUP['z']]; return S
def draw(items, eye, at, fov, back=None, light=(.5, .1, 1.)):
    eye, at = np.array(eye, float), np.array(at, float); f = at - eye; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r); u = np.cross(r, f); k = H / 2 / np.tan(np.radians(fov) / 2); Z = np.full((H, W), np.inf); C = np.ones((H, W, 3), np.float32) * np.array([.10, .42, .36], np.float32); L = np.array(light, float); L /= np.linalg.norm(L)
    for S, R, t, tex, col in items:
        P = S[..., :3] @ R.T + t; d = P - eye; z = d @ f; ok = z.min(1) > .01; P, d, z, N, uv = P[ok], d[ok], z[ok], S[ok][..., 3:6] @ R.T, S[ok][..., 6:8]; T = np.stack([W / 2 + k * (d @ r) / z, H / 2 - k * (d @ u) / z], 2); lo = np.ceil(T.min(1) - .5).astype(int); hi = np.floor(T.max(1) - .5).astype(int)
        area = (T[:, 1, 0] - T[:, 0, 0]) * (T[:, 2, 1] - T[:, 0, 1]) - (T[:, 2, 0] - T[:, 0, 0]) * (T[:, 1, 1] - T[:, 0, 1]); m = (hi[:, 0] >= 0) & (lo[:, 0] < W) & (hi[:, 1] >= 0) & (lo[:, 1] < H) & (hi >= lo).all(1) & (np.abs(area) > 1e-9)
        for i in np.nonzero(m)[0]:
            x0, y0, x1, y1 = max(lo[i, 0], 0), max(lo[i, 1], 0), min(hi[i, 0] + 1, W), min(hi[i, 1] + 1, H); a, b, c = T[i]; xs = np.arange(x0, x1) + .5; ys = (np.arange(y0, y1) + .5)[:, None]
            w1 = ((xs - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (ys - a[1])) / area[i]; w2 = ((b[0] - a[0]) * (ys - a[1]) - (xs - a[0]) * (b[1] - a[1])) / area[i]; w0 = 1 - w1 - w2; g = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
            if not g.any(): continue
            q = w0 / z[i, 0] + w1 / z[i, 1] + w2 / z[i, 2]; s = Z[y0:y1, x0:x1]; g &= 1 / np.where(q > 0, q, 1e-9) < s
            if not g.any(): continue
            s[g] = 1 / q[g]; front = area[i] < 0
            if back is not None and not front: C[y0:y1, x0:x1][g] = back; continue
            w = np.stack([w0[g] / z[i, 0], w1[g] / z[i, 1], w2[g] / z[i, 2]], 1) / q[g][:, None]; n = w @ N[i]; n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12; n = n if front else -n; v = w @ uv[i]; o = col[None]
            if tex is not None: h_, w_ = tex.shape[:2]; o = tex[(np.mod(v[:, 1], 1) * h_).astype(int) % h_, (np.mod(v[:, 0], 1) * w_).astype(int) % w_] / 255.
            C[y0:y1, x0:x1][g] = np.clip(o * (np.clip(n @ L, 0, None) * .6 + np.clip(n @ -f, 0, None) * .3 + .25)[:, None], 0, 1)
    return Image.fromarray((C * 255).astype(np.uint8))
def sheet(rows, out):
    n = max(map(len, rows)); s = Image.new('RGB', (n * W, len(rows) * H))
    for y, r in enumerate(rows):
        for x, im in enumerate(r): s.paste(im, (x * W, y * H))
    s.save(out); print('look: wrote', out, s.size)
REST, LIPS, FAR, BACK = (1.0744, .3743, 2.5321, -2.9059), (2.17, -.48, 1.40, -1.04), (1.6, 1.46, 1.9, -3.36), (2.37, -1.31, 2.18, -.87)

if __name__ == '__main__':
    what, a, b, out = sys.argv[1:5]; I, O = np.eye(3), np.zeros(3)
    if what == 'arm':
        two = [model(a), model(b)]; rows = []
        for q, eye, joint, fov in ((REST, (.55, .32, .20), 'upper', 17), (REST, (.45, -.42, .20), 'upper', 17), (LIPS, (.45, .42, .16), 'upper', 17), (FAR, (.50, .36, .20), 'upper', 17), (BACK, (.50, .30, .20), 'upper', 17), (LIPS, (.42, .42, .12), 'fore', 15), (REST, (.30, -.50, -.10), 'fore', 15), (LIPS, (.30, .50, -.12), 'hand', 13)):
            r = []
            for M in two: P, X = posed(M, q); at = X[joint][1] - ([0, 0, .015] if joint == 'upper' else [0, 0, 0]); r.append(draw(P, at + np.array(eye), at, fov))
            rows.append(r)
        sheet(rows, out)
    elif what == 'cup':
        rows = []; c = (cup(), I, O, None, np.array([.93, .88, .78]))
        for eye, full in (((.30, -.36, .10), 1), ((.16, -.20, .42), 1), ((.20, -.30, -.30), 1), ((.12, -.16, .42), 0)): rows.append([draw([(S, I, O, t, k) for n, S, t, k in M if n == 'hand'] + [c] * full, np.array(eye) + [.09, 0, -.01], (.09, 0, -.01), 21) for M in (model(a), model(b))])
        sheet(rows, out)
    elif what == 'chair':
        who, h = model(sys.argv[5]), float(sys.argv[6]); rows = []
        for eye, at, fov in (((1.5, -1.0, .55), (.33, 0, .20), 25), ((1.6, .0, .30), (.33, 0, .20), 25), ((.40, -1.5, .22), (.33, 0, .22), 24)): rows.append([draw([(S, I, np.array([0, 0, h if n == 'feet' else 0]), t, k) for n, S, t, k in M] + [(S, I, O, t, k) for n, S, t, k in who], eye, at, fov) for M in (model(a), model(b))])
        sheet(rows, out)
    else:
        M = model(a); P = np.concatenate([S[..., :3].reshape(-1, 3) for _, S, _, _ in M]); c = (P.min(0) + P.max(0)) / 2; far = np.linalg.norm(P.max(0) - P.min(0)) * 1.75; views = [(1, .5, .35), (1, -.5, .35), (-1, .6, .3), (.2, 1, .1), (.6, -.5, -.6), (.3, .3, 1)]
        ims = [draw([(S, I, O, t, k) for _, S, t, k in M], c + far * np.array(v) / np.linalg.norm(v), c, 33, back=(1, 0, 1)) for v in views]; sheet([ims[:3], ims[3:]], out)
