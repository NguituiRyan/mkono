"""A quick look at a camera angle without Blender: the models drawn as coloured dots, in a few seconds and little memory. import pv; see sample()"""
import json, struct, io, math, numpy as np
from PIL import Image
CT = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}; NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
ARM = dict(x=.36, y=-.26, z=.745, shoulder=.05, upper=.30, fore=.28, cup=.098, drop=.045)
def glb(name, n=60000): # {part: (points, colours)}
    b = open(f"film/assets/{name}.glb", "rb").read(); L = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + L]); B = 28 + L; out = {}; tex = {}
    def acc(i): a = j["accessors"][i]; v = j["bufferViews"][a["bufferView"]]; o = B + v.get("byteOffset", 0) + a.get("byteOffset", 0); c = NC[a["type"]]; return np.frombuffer(b, CT[a["componentType"]], a["count"] * c, o).reshape(-1, c)
    for d in j["nodes"]:
        if "mesh" not in d: continue
        P, K = [], []
        for p in j["meshes"][d["mesh"]]["primitives"]:
            x = acc(p["attributes"]["POSITION"]).astype("f4"); I = acc(p["indices"]).reshape(-1, 3) if "indices" in p else None; uv = acc(p["attributes"]["TEXCOORD_0"]) if "TEXCOORD_0" in p["attributes"] else None
            if I is not None: # points spread over the surface, not only the corners
                a, e, f = x[I[:, 0]], x[I[:, 1]], x[I[:, 2]]; w = np.linalg.norm(np.cross(e - a, f - a), axis=1); r = np.random.default_rng(1); q = r.choice(len(I), n, p=w / w.sum()); u, v = r.random((2, n)); s = u + v > 1; u[s], v[s] = 1 - u[s], 1 - v[s]; t = I[q]
                mix = lambda y: y[t[:, 0]] * (1 - u - v)[:, None] + y[t[:, 1]] * u[:, None] + y[t[:, 2]] * v[:, None]; x = mix(x); uv = mix(uv) if uv is not None else None
            m = j["materials"][p["material"]]["pbrMetallicRoughness"] if "material" in p else {}; c = np.tile(np.array(m.get("baseColorFactor", [.8, .8, .8, 1])[:3]) * 255, (len(x), 1))
            if "baseColorTexture" in m and uv is not None:
                k = m["baseColorTexture"]["index"]; t = j["textures"][k]; t = t.get("source", t.get("extensions", {}).get("EXT_texture_webp", {}).get("source"))
                if t not in tex: v = j["bufferViews"][j["images"][t]["bufferView"]]; im = Image.open(io.BytesIO(b[B + v.get("byteOffset", 0):B + v.get("byteOffset", 0) + v["byteLength"]])).convert("RGB"); im.thumbnail((512, 512)); tex[t] = np.asarray(im)
                T = tex[t]; c = T[(np.clip(uv[:, 1] % 1, 0, .999) * T.shape[0]).astype(int), (np.clip(uv[:, 0] % 1, 0, .999) * T.shape[1]).astype(int)]
            P.append(x); K.append(c)
        out[d["name"]] = (np.concatenate(P), np.concatenate(K).astype("u1"))
    return out
def rot(ax, a): c, s = math.cos(a), math.sin(a); return np.array({"x": [[1, 0, 0], [0, c, -s], [0, s, c]], "y": [[c, 0, s], [0, 1, 0], [-s, 0, c]], "z": [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[ax])
def T(R=np.eye(3), t=(0, 0, 0)): M = np.eye(4); M[:3, :3] = R; M[:3, 3] = t; return M
def put(p, M): return p @ M[:3, :3].T + M[:3, 3]
def box(size, col, n=14000):
    s = np.array(size) / 2; r = np.random.default_rng(2); x = r.uniform(-1, 1, (n, 3)); ar = np.array([s[1] * s[2], s[0] * s[2], s[0] * s[1]]); k = r.choice(3, n, p=ar / ar.sum()); x[np.arange(n), k] = np.sign(x[np.arange(n), k]); return x * s, np.tile(np.array(col, "u1"), (n, 1))
def disc(R, h, col, n=5000): r = np.random.default_rng(3); a = r.uniform(0, 6.283, n); q = R * np.sqrt(r.random(n)); return np.stack([q * np.cos(a), q * np.sin(a), h * np.sqrt(np.clip(1 - (q / R) ** 2, 0, 1))], 1), np.tile(np.array(col, "u1"), (n, 1))
def armM(q): # world matrices of the arm's parts and the cup, for joint angles q
    b = T(t=(ARM["x"], ARM["y"], ARM["z"])); u = b @ T(rot("z", q[0])) @ T(t=(0, 0, ARM["shoulder"])) @ T(rot("y", q[1])); f = u @ T(t=(0, 0, ARM["upper"])) @ T(rot("y", q[2])); h = f @ T(t=(0, 0, ARM["fore"])) @ T(rot("y", q[3])); return dict(base=b, upper=u, fore=f, hand=h, cup=h @ T(t=(ARM["cup"], 0, -ARM["drop"])))
def look(items, eye, target, lens, out, w=800, h=450, bg=(24, 84, 74), marks={}):
    eye, target = np.array(eye, float), np.array(target, float); f = target - eye; f /= np.linalg.norm(f); r = np.cross(f, (0, 0, 1)); r /= np.linalg.norm(r); u = np.cross(r, f); F = lens / 36 * w
    img = np.tile(np.array(bg, "u1"), (h, w, 1)); Z = np.full((h, w), 1e9, "f4")
    for p, c in items:
        d = p - eye; z = d @ f; ok = z > .03; x = (w / 2 + F * (d @ r)[ok] / z[ok]); y = (h / 2 - F * (d @ u)[ok] / z[ok]); z = z[ok]; c = c[ok]; s = 2 if len(p) else 1
        for dx in range(-1, 2):
            for dy in range(-1, 2):
                X, Y = (x + dx).astype(int), (y + dy).astype(int); g = (X >= 0) & (X < w) & (Y >= 0) & (Y < h); X, Y, zz, cc = X[g], Y[g], z[g] + .002 * (abs(dx) + abs(dy)), c[g]; o = np.argsort(-zz); X, Y, zz, cc = X[o], Y[o], zz[o], cc[o]; k = zz < Z[Y, X]; Z[Y[k], X[k]] = zz[k]; img[Y[k], X[k]] = cc[k]
    from PIL import ImageDraw; im = Image.fromarray(img); D = ImageDraw.Draw(im)
    for n, p in marks.items(): d = np.array(p) - eye; z = d @ f; X, Y = w / 2 + F * (d @ r) / z, h / 2 - F * (d @ u) / z; D.ellipse((X - 4, Y - 4, X + 4, Y + 4), outline=(255, 255, 0), width=2); D.text((X + 6, Y - 6), n, fill=(255, 255, 0))
    im.save(out); return im
