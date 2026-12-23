"""Closes the joints of the prepared Meshy models. numpy and Pillow only, no Blender:

    python blender/repair.py <arm|chair> in.glb out.glb

build_web.py runs it on the arm and the chair after exporting them, and it can be run on a finished file. A repaired file is left alone.
It measures the model it is given and prints what it found; a number it could not measure is marked "assumed".
arm:   each barrel becomes one closed, truly round barrel with Meshy's own measurements and paint, centred on the physics joint, so it can turn to any
       angle. The necks and the foot are trimmed on smooth curves and closed. The basket gets a floor and a snug collar on three spokes that holds the cup at 34 mm.
chair: the footplates and their tubes become a second node, `feet`, with no translation. Its z is how far the plates are raised; its tubes slide in
       sleeves on the frame."""
import io, json, struct, sys
import numpy as np
CT = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}; NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
JOINT = (.05, .35, .63)                                  # joint heights with the arm straight up (ARM in app/src/sim/world.ts)
NODES = [('base', 0.), ('upper', .05), ('fore', .35), ('hand', .63)]
BARREL = [((0., .0482), .0435, (0., 1.), .0425), ((0., .3514), .0356, (0., 1.), .0392), ((.004, .6306), .0262, (1., 0.), .05)] # first guess: Meshy's axis (x, z), radius, which way the neck leaves it, half length
CUP = dict(x=.098, z=-.045, r=.0344, rim=.0362, h=.085)  # the drawn cup from the wrist joint: axis, underside, side at the collar's height, widest point, height
RAISE = (-.04, .17)                                      # how far the footplates may travel, metres
PAINT = dict(brass=(.74, .60, .35), cream=(.94, .91, .84), blue=(.12, .25, .65), wood=(.42, .22, .13))
say = lambda *a: print('repair:', *a, flush=True)

# ---------- reading and writing
def load(path):
    d = open(path, 'rb').read(); m, _, n = struct.unpack('<III', d[:12]); assert m == 0x46546C67 and n == len(d), 'not a whole GLB: ' + path; o = 12; j = b = None
    while o < len(d):
        n, t = struct.unpack('<II', d[o:o + 8]); c = d[o + 8:o + 8 + n]; o += 8 + n
        if t == 0x4E4F534A: j = json.loads(c)
        elif t == 0x4E4942: b = c
    return j, b
def acc(j, b, i):
    a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; k = NC[a['type']]
    return np.frombuffer(b, CT[a['componentType']], a['count'] * k, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, k)
def picture(j, b, tex): # a texture as an array, None when there is none
    from PIL import Image
    if tex is None: return None
    t = j['textures'][tex['index']]; i = t.get('source', t.get('extensions', {}).get('EXT_texture_webp', {}).get('source')); v = j['bufferViews'][j['images'][i]['bufferView']]; o = v.get('byteOffset', 0)
    return np.asarray(Image.open(io.BytesIO(b[o:o + v['byteLength']])).convert('RGB'))
def soup(j, b, q): # every triangle with its own corners: (n, 3, [position, normal, uv])
    a = q['attributes']; V = np.concatenate([acc(j, b, a[k]) for k in ('POSITION', 'NORMAL', 'TEXCOORD_0')], 1); return V[acc(j, b, q['indices']).reshape(-1)].reshape(-1, 3, 8).astype(np.float64)
def save(path, j, b, nodes): # nodes: [(name, [(material, soup)])]. Pictures are carried over byte for byte.
    out = bytearray(); J = {k: j[k] for k in ('asset', 'extensionsUsed', 'extensionsRequired', 'materials', 'textures', 'samplers') if k in j}; V, A, M = [], [], []
    def view(raw, target=None):
        while len(out) % 4: out.append(0)
        V.append({'buffer': 0, 'byteLength': len(raw), 'byteOffset': len(out), **({'target': target} if target else {})}); out.extend(raw); return len(V) - 1
    for name, prims in nodes:
        P = []
        for mat, S in prims:
            r = S.reshape(-1, 8).astype(np.float32) + np.float32(0); r[:, 3:6] /= np.linalg.norm(r[:, 3:6], axis=1, keepdims=True) + 1e-12
            t = r[:, :3].reshape(-1, 3, 3); r = r.reshape(-1, 3, 8)[((t[:, 0] != t[:, 1]).any(1)) & ((t[:, 1] != t[:, 2]).any(1)) & ((t[:, 0] != t[:, 2]).any(1))].reshape(-1, 8) # no triangles without area
            u, i = np.unique(r, axis=0, return_inverse=True); i = i.reshape(-1); at = {}
            for k, (x, y, t) in {'POSITION': (0, 3, 'VEC3'), 'NORMAL': (3, 6, 'VEC3'), 'TEXCOORD_0': (6, 8, 'VEC2')}.items():
                a = {'bufferView': view(u[:, x:y].tobytes(), 34962), 'componentType': 5126, 'count': len(u), 'type': t}
                if not x: a.update(min=[float(v) for v in u[:, :3].min(0)], max=[float(v) for v in u[:, :3].max(0)])
                A.append(a); at[k] = len(A) - 1
            short = len(u) < 65535; A.append({'bufferView': view(i.astype(np.uint16 if short else np.uint32).tobytes(), 34963), 'componentType': 5123 if short else 5125, 'count': len(i), 'type': 'SCALAR'}); P.append({'attributes': at, 'indices': len(A) - 1, 'material': mat})
        M.append({'name': name, 'primitives': P})
    J['images'] = []
    for m in j['images']: v = j['bufferViews'][m['bufferView']]; o = v.get('byteOffset', 0); J['images'].append(dict(m, bufferView=view(b[o:o + v['byteLength']])))
    while len(out) % 4: out.append(0)
    J.update(accessors=A, bufferViews=V, meshes=M, nodes=[{'mesh': i, 'name': n} for i, (n, _) in enumerate(nodes)], scenes=[{'name': 'Scene', 'nodes': list(range(len(nodes)))}], scene=0, buffers=[{'byteLength': len(out)}])
    t = json.dumps(J, separators=(',', ':')).encode(); t += b' ' * (-len(t) % 4)
    with open(path, 'wb') as f: f.write(struct.pack('<III', 0x46546C67, 2, 28 + len(t) + len(out))); f.write(struct.pack('<II', len(t), 0x4E4F534A) + t); f.write(struct.pack('<II', len(out), 0x4E4942)); f.write(out)

# ---------- measuring
def points(S, n=150000): # points spread evenly over the surface: position, uv
    P = S[:, :, :3]; a = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1); g = np.random.default_rng(7); f = g.choice(len(S), n, p=a / a.sum()); w = g.dirichlet((1, 1, 1), n)[..., None]; q = (S[f] * w).sum(1); return q[:, :3], q[:, 6:8]
def texel(img, uv): h, w = img.shape[:2]; return img[np.floor(np.mod(uv[:, 1], 1) * h).astype(int) % h, np.floor(np.mod(uv[:, 0], 1) * w).astype(int) % w] / 255.
def kind(c): return np.argmin(np.stack([np.linalg.norm(c - np.array(p), axis=1) for p in PAINT.values()], 1), 1) # 0 brass, 1 cream, 2 blue, 3 wood
def spot(uv, base, mr, what): # the most even spot of one paint in Meshy's texture, so that new parts match the old
    c, m = texel(base, uv), texel(mr, uv); q = np.nonzero(kind(c) == list(PAINT).index(what))[0]; assert len(q) > 20, 'no ' + what + ' paint found'
    mc, mm = np.median(c[q], 0), np.median(m[q], 0); h, w = base.shape[:2]; best = (9, None); pick = np.random.default_rng(3).choice(q, min(500, len(q)), replace=False)
    for x, y in zip(np.floor(np.mod(uv[pick, 0], 1) * w).astype(int), np.floor(np.mod(uv[pick, 1], 1) * h).astype(int)):
        if min(x, y) < 4 or x > w - 5 or y > h - 5: continue
        p, r = base[y - 3:y + 4, x - 3:x + 4].reshape(-1, 3) / 255., mr[y - 3:y + 4, x - 3:x + 4].reshape(-1, 3) / 255.; e = p.std(0).sum() + r[:, 1:].std(0).sum() + np.abs(p.mean(0) - mc).sum() + np.abs(r.mean(0) - mm)[1:].sum()
        if e < best[0]: best = (e, ((x + .5) / w, (y + .5) / h))
    assert best[1], 'no even spot of ' + what; say(f'{what} paint: colour {np.round(mc, 2)}, metal {mm[2]:.2f}, rough {mm[1]:.2f}, spot {np.round(best[1], 4)}, unevenness {best[0]:.3f}'); return best[1]
def circle(P): s = np.linalg.lstsq(np.c_[2 * P, np.ones(len(P))], (P ** 2).sum(1), rcond=None)[0]; return s[:2], float(np.sqrt(s[2] + s[0] ** 2 + s[1] ** 2))
def fit(X, guess): # Meshy's own barrel: axis (x, z) and radius
    c, r, neck, half = np.array(guess[0]), guess[1], np.array(guess[2]), guess[3]
    for tol in (.006, .003, .0015, .0012):
        d = X[:, [0, 2]] - c; h = np.linalg.norm(d, axis=1); m = (np.abs(h - r) < tol) & (np.abs(X[:, 1]) < .7 * half) & (d @ neck < .5 * h); assert m.sum() > 30, 'barrel not found'; c, r = circle(X[m][:, [0, 2]])
    d = np.abs(np.linalg.norm(X[m][:, [0, 2]] - c, axis=1) - r); return c, r, float(np.percentile(d, 95))
def shape(X, k, c, r, guess): # lengths and radii of the barrel's painted steps, from the clean sides of the barrel
    d = X[:, [0, 2]] - c; h = np.linalg.norm(d, axis=1); co = d @ np.array(guess[2]) / (h + 1e-9); y = np.abs(X[:, 1]); ok = (co < .64) & (co > -.42) & (h < 1.1 * r); half = guess[3]
    def get(name, v, q, lo, hi, other):
        if len(v) > 40:
            x = float(np.percentile(v, q))
            if lo < x < hi: say(f'   {name} {x * 1000:.1f} mm'); return x
        say(f'   {name} {other * 1000:.1f} mm (assumed)'); return other
    L = get('half length', y[ok & (k == 0) & (h > .93 * r)], 99, .8 * half, 1.25 * half, half)
    m = ok & (k == 1) & (y > L - .002); rc = get('white disc radius', h[m], 97, .5 * r, .92 * r, .72 * r); yc = get('white disc reach', y[m & (h < rc)], 97, L + .001, L + .014, L + .005)
    m = ok & (k == 2) & (y > yc - .003); rb = get('blue ring radius', h[m], 97, .18 * r, .85 * rc, .36 * r); yb = get('blue ring reach', y[m], 97, yc + .0005, yc + .014, yc + .004)
    m = (h < .5 * r) & (k == 3) & (y > yb - .003); rw = get('button radius', h[m], 97, .06 * r, .95 * rb, .18 * r); yw = get('button reach', y[m], 99.5, yb + .0005, yb + .016, yb + .004)
    return dict(R=r, L=L, rc=rc, yc=yc, rb=rb, yb=yb, rw=rw, yw=yw)

# ---------- cutting
def clip(S, f): # keeps the part of every triangle where f > 0, cut on f = 0. Also gives the cut edges.
    k = f > 0; n = k.sum(1); keep = [S[n == 3]]; cuts = [np.zeros((0, 2, 8))]
    for want in (1, 2): # turn the odd corner to the front
        m = n == want
        if not m.any(): continue
        T, g, kk = S[m], f[m], k[m]; o = (np.argmax(kk if want == 1 else ~kk, 1)[:, None] + np.arange(3)) % 3; r = np.arange(len(T))[:, None]; T, g = T[r, o], g[r, o]
        a, c = (T[:, 0] + (T[:, i] - T[:, 0]) * (g[:, 0] / (g[:, 0] - g[:, i]))[:, None] for i in (1, 2))
        if want == 1: keep.append(np.stack([T[:, 0], a, c], 1)); cuts.append(np.stack([a, c], 1))
        else: keep += [np.stack([a, T[:, 1], T[:, 2]], 1), np.stack([a, T[:, 2], c], 1)]; cuts.append(np.stack([c, a], 1))
    return np.concatenate(keep), np.concatenate(cuts)
def quads(a, b, c, d): return np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
def skirt(E, move): a, b = E[:, 0], E[:, 1]; c, d = b.copy(), a.copy(); c[:, :3] = move(b[:, :3]); d[:, :3] = move(a[:, :3]); return quads(b, a, d, c) # carries a cut edge on into the part it meets
def islands(S): # which connected piece each triangle belongs to
    _, F = np.unique(np.round(S[:, :, :3].reshape(-1, 3) * 1e5).astype(np.int64), axis=0, return_inverse=True); F = F.reshape(-1, 3); lab = np.arange(F.max() + 1)
    while True:
        old = lab.copy(); m = lab[F].min(1)
        for i in range(3): np.minimum.at(lab, F[:, i], m)
        lab = lab[lab]
        if (lab == old).all(): return lab[F[:, 0]]
def area(S): return np.linalg.norm(np.cross(S[:, 1, :3] - S[:, 0, :3], S[:, 2, :3] - S[:, 0, :3]), axis=1) / 2
def crumbs(S, least=3e-5): # drops loose scraps smaller than 0.3 square centimetres
    l = islands(S); u, i = np.unique(l, return_inverse=True); a = np.bincount(i, area(S)); say(f'   loose scraps dropped: {(a < least).sum()} of {len(u)} pieces, {a[a < least].sum() * 1e4:.2f} cm2'); return S[(a >= least)[i]]

# ---------- building
def turned(bands, axis, seg): # bands: [(uv, [(along, radius), ...])], one profile turned about an axis. Corners sharper than 40 degrees stay crisp.
    a = np.linspace(0, 2 * np.pi, seg + 1); a[-1] = 0; out = []; o = {'x': [0, 1, 2], 'y': [2, 0, 1], 'z': [1, 2, 0]}[axis]
    def ring(q, m, t, uv): c, s = np.cos(t), np.sin(t); R = np.stack([np.full_like(t, q[0]), q[1] * c, q[1] * s, np.full_like(t, m[0]), m[1] * c, m[1] * s], 1); return np.concatenate([R[:, o], R[:, [3 + k for k in o]], np.repeat([uv], len(t), 0)], 1)
    for uv, p in bands:
        p = np.array(p, float); p = p[np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > 1e-7]]; d = np.diff(p, axis=0); n = np.stack([-d[:, 1], d[:, 0]], 1); n /= np.linalg.norm(n, axis=1, keepdims=True); N0, N1 = n.copy(), n.copy()
        for i in range(len(n) - 1):
            if n[i] @ n[i + 1] > .766: N1[i] = N0[i + 1] = (n[i] + n[i + 1]) / np.linalg.norm(n[i] + n[i + 1])
        for i in range(len(d)): out.append(quads(ring(p[i + 1], N1[i], a[:-1], uv), ring(p[i], N0[i], a[:-1], uv), ring(p[i], N0[i], a[1:], uv), ring(p[i + 1], N1[i], a[1:], uv)))
    return np.concatenate(out)
def arc(c, r, a0, a1, n): t = np.radians(np.linspace(a0, a1, n + 1)); return [(c[0] + r * np.cos(x), c[1] + r * np.sin(x)) for x in t] # (along, radius)
def barrel(D, uv, seg, n): # brass drum, white disc, blue ring, wooden button, the same on both ends
    R, L, b = D['R'], D['L'], .13 * D['R']; e = min(.003, .45 * (D['yc'] - D['L'])); g = min(.0016, .4 * (D['yb'] - D['yc']), .5 * (D['rb'] - D['rw'])); t = np.radians(np.linspace(0, 90, n + 2))
    half = [('brass', [(0, R)] + arc((L - b, R - b), b, 90, 0, n) + [(L, D['rc'])]), ('cream', [(L, D['rc'])] + arc((D['yc'] - e, D['rc'] - e), e, 90, 0, n) + [(D['yc'], D['rb'])]),
            ('blue', [(D['yc'], D['rb'])] + arc((D['yb'] - g, D['rb'] - g), g, 90, 0, n) + [(D['yb'], D['rw'])]), ('wood', [(D['yb'] + (D['yw'] - D['yb']) * np.sin(x), D['rw'] * max(0., np.cos(x) - 1e-9)) for x in t])]
    half[3][1][-1] = (D['yw'], 0.)
    return turned([(uv[k], [(-y, r) for y, r in p[::-1]]) for k, p in half[::-1]] + [(uv[k], p) for k, p in half], 'y', seg)
def moved(S, t, R=None): T = S.copy(); T[..., :3] = (S[..., :3] if R is None else S[..., :3] @ R.T) + np.array(t); T[..., 3:6] = S[..., 3:6] if R is None else S[..., 3:6] @ R.T; return T
def rod(p, q, r, uv, seg, n=2, e=.0015): # a round bar with softened ends, from p to q
    p, q = np.array(p, float), np.array(q, float); L = np.linalg.norm(q - p); w = (q - p) / L; x = np.cross([0, 1, 0] if abs(w[1]) < .9 else [1, 0, 0], w); x /= np.linalg.norm(x)
    return moved(turned([(uv, [(0, 0)] + arc((e, r - e), e, 180, 90, n) + arc((L - e, r - e), e, 90, 0, n) + [(L, 0)])], 'z', seg), p, np.stack([x, np.cross(w, x), w], 1))

# ---------- the arm
def arm(j, b):
    P = {}
    for n in j['nodes']: P[n['name']] = np.concatenate([soup(j, b, q) for q in j['meshes'][n['mesh']]['primitives'] if j['materials'][q['material']]['name'] not in ('core', 'foot')])
    count = sum(map(len, P.values())); hq = count > 60000; seg, n = (96, 4) if hq else (48, 2); say(f'arm, {count} triangles from Meshy, {seg} sides on new round parts')
    m0 = j['materials'][0]; pbr = m0['pbrMetallicRoughness']; base, mr = picture(j, b, pbr['baseColorTexture']), picture(j, b, pbr['metallicRoughnessTexture'])
    for (k, z) in NODES: P[k][..., 2] += z # everything in one place, arm straight up
    owner = ('upper', 'fore', 'hand'); found = []; uv = {}
    for t, k in enumerate(owner):
        X, u = points(P[k]); c, r, off = fit(X, BARREL[t]); say(f'{k} barrel: axis x {c[0] * 1000:+.1f} mm, z {(c[1] - JOINT[t]) * 1000:+.1f} mm from the joint, radius {r * 1000:.1f} mm, out of round by {off * 1000:.2f} mm')
        q = kind(texel(base, u)); found.append((c, r, shape(X, q, c, r, BARREL[t])))
        if not t: uv = {w: spot(u, base, mr, w) for w in PAINT}
    new = {k: [] for k, _ in NODES}
    def neck(k, t, own): # trims part k on a curve 1 mm outside Meshy's barrel t, then carries the edge into the new barrel
        c, r, _ = found[t]; S = P[k]
        if own: S = S[(S[:, :, [0, 2]].mean(1) - c) @ np.array(BARREL[t][2]) > 0] # behind its own joint a part has nothing but the barrel and scraps of its neighbour
        S, E = clip(S, np.linalg.norm(S[:, :, [0, 2]] - c, axis=2) - (r + .001)); piv = np.array([0, JOINT[t]])
        def inward(p): q = p.copy(); d = p[:, [0, 2]] - piv; q[:, [0, 2]] = piv + d / np.linalg.norm(d, axis=1, keepdims=True) * .88 * r; return q
        P[k] = S; new[k].append(('neck', skirt(E, inward))); say(f'{k}: trimmed at joint {t + 1}, {len(E)} edge pieces, widest {np.abs(E[:, :, 1]).max() * 1000 if len(E) else 0:.1f} mm to a side')
    neck('upper', 0, True); neck('upper', 1, False); neck('fore', 1, True); neck('fore', 2, False); neck('hand', 2, True)
    for k in owner: say(k); P[k] = crumbs(np.concatenate([P[k]] + [s for _, s in new[k]])); new[k] = []
    for t, k in enumerate(owner): new[k].append(moved(barrel(found[t][2], uv, seg, n), (0, 0, JOINT[t])))
    # the foot: Meshy's outside up to one height, where its dome is whole, then a rim that eases its slightly oval outline into a round well with a sunk turntable, so the barrel can face any way
    S = P['base']; D = found[0][2]; wall, zc = .0500, .0165; mid = S[:, :, :3].mean(1); S = S[~((np.hypot(mid[:, 0], mid[:, 1]) < wall) & (mid[:, 2] > .002))] # what lies inside the well is hidden or torn
    while True:
        K, E = clip(S, zc - S[..., 2]); r = np.hypot(E[..., 0], E[..., 1]); w = np.degrees(np.arctan2(E[..., 1], E[..., 0])); w1 = w[:, 0] + (w[:, 1] - w[:, 0] + 180) % 360 - 180; g = np.arange(-180, 180, .5)[:, None]; lo, hi = np.minimum(w[:, 0], w1), np.maximum(w[:, 0], w1)
        open_ = (~(((g >= lo) & (g <= hi)) | ((g + 360 >= lo) & (g + 360 <= hi)) | ((g - 360 >= lo) & (g - 360 <= hi))).any(1)).sum()
        if len(E) > 30 and open_ <= 8 and r.min() > wall + .0018: break
        zc -= .0005; assert zc > .010, f'the foot has no whole outline: {len(E)} edges, {open_ / 2} degrees open, from {r.min()}'
    crest, b0 = zc + .0017, .0016; floor = crest - .0035; reach = float(np.hypot(np.sqrt(D['R'] ** 2 - (JOINT[0] - crest) ** 2), D['L']))
    say(f'foot: trimmed at z {zc * 1000:.1f} mm, outline of {len(E)} edges with {open_ / 2} degrees open, {r.min() * 1000:.1f} to {r.max() * 1000:.1f} mm out; well {wall * 1000:.1f} mm, rim z {crest * 1000:.1f}, turntable z {floor * 1000:.1f}; the barrel reaches {reach * 1000:.1f} mm at rim height')
    t = np.linspace(-np.pi, np.pi, 3 * seg + 1); o = np.argsort(w.reshape(-1)); h = np.interp(np.degrees(t), w.reshape(-1)[o], r.reshape(-1)[o], period=360); t[-1], h[-1] = t[0], h[0]; ux, uy = np.cos(t), np.sin(t); rows = [(h - .0010, zc - .0012, 1., .3), (h, zc, .8, .6)] # starts just under Meshy's skin, so no crack can show
    rows += [(wall + b0 + (h - wall - b0) * f, zc + (crest - zc) * e, m, 1.) for f, e, m in ((.62, .72, .45), (.25, .97, .15), (0, 1, 0))] + [(wall + b0 - b0 * np.sin(x), crest - b0 + b0 * np.cos(x), -np.sin(x), np.cos(x)) for x in np.radians(np.linspace(0, 90, n + 2))[1:]] + [(wall, floor - .001, -1., 0.)]
    V = [np.stack([ux * a, uy * a, np.full_like(t, b), ux * m, uy * m, np.full_like(t, e), np.full_like(t, uv['cream'][0]), np.full_like(t, uv['cream'][1])], 1) for a, b, m, e in rows]; new['base'] += [quads(p[:-1], p[1:], q[1:], q[:-1]) for p, q in zip(V, V[1:])]
    new['base'].append(turned([(uv['brass'], [(floor - .002, 0), (floor - .002, wall + .0005), (floor, wall + .0005), (floor, 0)])], 'z', 2 * seg)); say('base'); P['base'] = crumbs(K)
    # the basket: a floor under the cup and a snug wooden collar on three brass spokes against its side. Meshy's rings are slightly oval, so the floor is too
    X, u = points(P['hand']); X = X - np.array([0, 0, JOINT[2]]); q = kind(texel(base, u)); m = (q == 2) & (X[:, 0] > .036) & (np.abs(X[:, 2]) < .02); far = X[:, 0] > .036; zr = np.percentile(X[m, 2], [1, 50, 99]); tube = (zr[2] - zr[0]) / 2; zm = (zr[0] + zr[2]) / 2
    def oval(Y, t): # centre and half sizes of a ring's middle line
        y0, y1 = np.percentile(Y[:, 1], [.1, 99.9]); x1 = np.percentile(Y[:, 0], 99.9); s = np.abs(Y[:, 1] - (y0 + y1) / 2) > (y1 - y0) / 2 - t; cx = float(np.median(Y[s, 0])); return cx, float(y0 + y1) / 2, float(x1 - cx - t), float(y1 - y0) / 2 - t
    zl = np.percentile(X[far, 2], [.2]); low = far & (X[:, 2] < zl[0] + .009); tl = .0053; hi_, lo_ = oval(X[m], tube), oval(X[low], tl); z0 = CUP['z']
    say(f'basket ring: centre {hi_[0] * 1000:.1f}, half sizes {hi_[2] * 1000:.1f} by {hi_[3] * 1000:.1f} mm, z {zr[0] * 1000:.1f} to {zr[2] * 1000:.1f} mm; the cup stands {(z0 + CUP["h"] - zr[2]) * 1000:.1f} mm above it; foot ring: centre {lo_[0] * 1000:.1f}, half sizes {lo_[2] * 1000:.1f} by {lo_[3] * 1000:.1f} mm, lowest z {zl[0] * 1000:.1f} mm')
    plate = turned([(uv['brass'], [(z0 - .0030, 0), (z0 - .0030, 1), (z0 - .0008, 1), (z0 - .0008, 0)])], 'z', seg * 2); plate[..., 0] *= lo_[2]; plate[..., 1] *= lo_[3]
    mat = turned([(uv['wood'], [(z0 - .0010, 0), (z0 - .0010, .0325)] + arc((z0 - .0006, .0320), .0005, 90, 0, 2) + [(z0 - .0001, 0)])], 'z', seg); hand = [moved(plate, (lo_[0], lo_[1], 0)), moved(mat, (CUP['x'], 0, 0))]
    c0, c1, ch, ce = CUP['r'], CUP['r'] + .0042, .0055, .0016; collar = [(-ch, c0 + ce)] + arc((-ch + ce, c1 - ce), ce, 180, 90, n + 1) + arc((ch - ce, c1 - ce), ce, 90, 0, n + 1) + arc((ch - ce, c0 + ce), ce, 0, -90, n + 1) + arc((-ch + ce, c0 + ce), ce, -90, -180, n + 1); hand.append(moved(turned([(uv['wood'], collar)], 'z', 2 * seg), (CUP['x'], 0, zm)))
    d = X[far & (np.abs(X[:, 2] - zm) < .003)] - np.array([CUP['x'], 0, 0]); ang = np.degrees(np.arctan2(d[:, 1], d[:, 0])); dist = np.hypot(d[:, 0], d[:, 1])
    for w in (60, 180, 300):
        g = np.abs((ang - w + 180) % 360 - 180) < 4; end = float(np.percentile(dist[g], 2)) + .004; v = np.array([np.cos(np.radians(w)), np.sin(np.radians(w)), 0]); at = np.array([CUP['x'], 0, zm]); hand.append(rod(at + v * (c1 - .0015), at + v * end, .0028, uv['brass'], seg // 2)); say(f'spoke at {w} degrees: from the collar at {c1 * 1000:.1f} mm to the ring at {end * 1000 - 4:.1f} mm')
    new['hand'] += [moved(h, (0, 0, JOINT[2])) for h in hand]
    mm = lambda *v: [round(float(x) * 1000, 2) for x in v] # sizes in millimetres, kept in the file for repair_check.py and print_hand.py
    j['asset'] = dict(j['asset'], extras={'mkono_mm': {'barrels': [{k: mm(v)[0] for k, v in f[2].items()} for f in found], 'foot': dict(zip(('cut', 'rim', 'wall', 'turntable'), mm(zc, crest, wall, floor))), 'ring': mm(*hi_, zm, tube), 'low': mm(*lo_, zl[0])}})
    joint = {k: v for k, v in m0.items() if k != 'normalTexture'}; joint['name'] = 'joint'; j['materials'] = [m0, joint]; out = [] # new parts wear Meshy's paint, without its bumps
    for k, z in NODES:
        N = np.concatenate(new[k]); N[..., 2] -= z; P[k][..., 2] -= z; out.append((k, [(0, P[k]), (1, N)]))
    return out

# ---------- the chair
def chair(j, b):
    q = j['meshes'][j['nodes'][0]['mesh']]['primitives'][0]; S = soup(j, b, q); hq = len(S) > 60000; seg = 48 if hq else 24; m0 = j['materials'][0]; pbr = m0['pbrMetallicRoughness']; base, mr = picture(j, b, pbr['baseColorTexture']), picture(j, b, pbr['metallicRoughnessTexture'])
    lab = islands(S); u, i = np.unique(lab, return_inverse=True); P = S[:, :, :3]; lo = np.full((len(u), 3), 9.); hi = -lo; np.minimum.at(lo, i, P.min(1)); np.maximum.at(hi, i, P.max(1)); a = np.bincount(i, area(S)); say(f'chair, {len(S)} triangles in {len(u)} pieces')
    plate = (lo[:, 0] > .28) & (hi[:, 2] < .19) & (np.abs(lo[:, 1]) < .222) & (np.abs(hi[:, 1]) < .222); say('footplate pieces (low corner, high corner, cm2):', [(np.round(lo[k], 3).tolist(), np.round(hi[k], 3).tolist(), round(a[k] * 1e4, 1)) for k in np.nonzero(plate)[0] if a[k] > 5e-4])
    isf = plate[i]; F, C = S[isf], S[~isf]; side = np.sign(F[:, :, 1].mean(1)); assert all((area(F[side == s]).sum() > .02) for s in (1, -1)), 'the two footplates were not found as separate pieces'
    X, uvs = points(C, 400000); blue = kind(texel(base, uvs)) == 2; uv = spot(uvs[blue], base, mr, 'blue'); fixed, sliding = [], []; travel = []
    for s in (1, -1):
        G = F[side == s]; g = points(G, 60000)[0]; outer = float(np.percentile(np.abs(g[:, 1]), 99.5)); legs = blue & (X[:, 1] * s > .17) & (X[:, 0] > .265); L = X[legs]; rows = []
        for z in np.arange(.13, .43, .01): # the front leg, slice by slice
            m = np.abs(L[:, 2] - z) < .004
            if m.sum() > 25: p = L[m]; x1, x2 = np.percentile(p[:, 0], [2, 98]); y1, y2 = np.percentile(p[:, 1], [2, 98]); rows.append((z, (x1 + x2) / 2, (y1 + y2) / 2, (y2 - y1) / 2, (x2 - x1) / 2))
        rows = np.array(rows); assert len(rows) > 12, 'front leg not found'; rt = float(np.median(rows[:, 3])); rows = rows[np.abs(rows[:, 3] - rt) < .003]; leg = lambda z: (float(np.interp(z, rows[:, 0], rows[:, 1])), float(np.interp(z, rows[:, 0], rows[:, 2])))
        r1, r0 = min(max(rt, .008), .0135), None; r0 = .74 * r1; y = s * (outer - r1 - .003); gx = float(np.clip(leg(.33)[0], g[:, 0].min() + .02, g[:, 0].max() - .02)); m = (np.abs(g[:, 0] - gx) < .008) & (np.abs(g[:, 1] - y) < .008); zt = float(np.percentile(g[m, 2], 95)) if m.sum() > 10 else float(np.percentile(g[:, 2], 90))
        low = zt + RAISE[1] + .012; high = low + .11; rtop = low + .022 - RAISE[0]; say(f'{"left" if s > 0 else "right"}: leg tube {rt * 1000:.1f} mm radius at y {np.median(rows[:, 2]):.3f}, plate top z {zt:.3f} at x {gx:.3f} y {y:.3f}, sleeve z {low:.3f} to {high:.3f}, inner tube up to {rtop:.3f} (up to {rtop + RAISE[1]:.3f} when fully raised)')
        fixed.append(moved(turned([(uv, [(low, r0 + .0004)] + arc((low + .0012, r1 - .0012), .0012, 180, 90, 2) + arc((high - .0012, r1 - .0012), .0012, 90, 0, 2) + [(high, r0 + .0004), (low, r0 + .0004)])], 'z', seg), (gx, y, 0)))
        for z in (low + .02, high - .02): x2, y2 = leg(z); fixed.append(rod((gx, y, z), (x2, y2, z), .72 * r1, uv, seg)) # two brackets hold the sleeve to the leg
        sliding += [rod((gx, y, zt - .004), (gx, y, rtop), r0, uv, seg), rod((gx, y, zt - .003), (gx, y, zt + .006), 1.35 * r1, uv, seg)]; travel.append((low - zt, rtop - low))
    joint = {k: v for k, v in m0.items() if k != 'normalTexture'}; joint['name'] = 'joint'; j['materials'] = [m0, joint]; say('plates may be raised by', RAISE, 'm; the inner tube stays', [f'{(e + RAISE[0]) * 1000:.0f} mm' for _, e in travel], 'or more inside its sleeve')
    return [('chair', [(0, C), (1, np.concatenate(fixed))]), ('feet', [(0, F), (1, np.concatenate(sliding))])]

if __name__ == '__main__':
    what, src, out = sys.argv[1:4]; j, b = load(src)
    if any(m['name'] == 'joint' for m in j['materials']): say('already repaired, nothing changed, nothing written'); sys.exit(0)
    nodes = {'arm': arm, 'chair': chair}[what](j, b); save(out, j, b, nodes); say('wrote', out, [(k, sum(len(s) for _, s in p)) for k, p in nodes])
