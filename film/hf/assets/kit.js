// The film's drawing kit: beads, thread, enamel letters, tracks. Everything here is a function of film time and nothing else.
(function () {
  "use strict";
  const MK = window.MK, FPS = MK.fps, TAU = Math.PI * 2;
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, k) => a + (b - a) * k;
  const ramp = (t, a, b) => clamp((t - a) / (b - a));
  const E = {
    io: (u) => ((u = clamp(u)), u * u * u * (10 - 15 * u + 6 * u * u)),
    out3: (u) => 1 - Math.pow(1 - clamp(u), 3),
    out5: (u) => 1 - Math.pow(1 - clamp(u), 5),
    in2: (u) => ((u = clamp(u)), u * u),
    in3: (u) => ((u = clamp(u)), u * u * u),
    whip: (u) => ((u = clamp(u)), u < 0.5 ? 4 * u * u * u : 1 - Math.pow(2 - 2 * u, 3) / 2),
  };
  const ring = (tau, hz, damp) => (tau <= 0 ? 0 : Math.exp(-damp * tau) * Math.sin(TAU * hz * tau)); // what is left of a knock, tau seconds later
  const COL = { cream: "F3E4C4", cobalt: "17409A", tomato: "D9381E", mustard: "F2A81D", leaf: "1F7A4D", ink: "14213D", spilt: "FF3B1F", touched: "FFB01F", clean: "2BFF8A" };
  const ORDER = ["tomato", "cream", "cobalt", "mustard", "leaf"]; // the order of the 14 beads in the cup
  const lin = (h) => [0, 2, 4].map((i) => { const c = parseInt(h.slice(i, i + 2), 16) / 255; return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); });
  const enc = (v) => { v = v < 0 ? 0 : v > 0.72 ? 0.72 + 0.28 * (1 - Math.exp(-(v - 0.72) / 0.28)) : v; return 255 * (v <= 0.0031308 ? v * 12.92 : 1.055 * Math.pow(v, 1 / 2.4) - 0.055); };

  // ---------- light: the room's window, seen in everything glossy
  const norm = (v) => { const l = Math.hypot(v[0], v[1], v[2]); return [v[0] / l, v[1] / l, v[2] / l]; };
  const WIN = norm([-0.52, 0.62, 0.59]), WU = norm([WIN[2], 0, -WIN[0]]), WV = [WIN[1] * WU[2] - WIN[2] * WU[1], WIN[2] * WU[0] - WIN[0] * WU[2], WIN[0] * WU[1] - WIN[1] * WU[0]];
  const soft = (x, e) => clamp(x / e + 0.5);
  function env(x, y, z, sharp) { // radiance from a direction: x right, y up, z to the camera
    let r = 0.2 + 0.26 * y, g = 0.17 + 0.2 * y, b = 0.13 + 0.16 * y;
    if (y < 0) { r = 0.2 + 0.1 * y; g = 0.17 + 0.13 * y; b = 0.13 + 0.1 * y; }
    const d = x * WIN[0] + y * WIN[1] + z * WIN[2];
    if (d > 0.2) {
      const u = (x * WU[0] + y * WU[1] + z * WU[2]) / d, v = (x * WV[0] + y * WV[1] + z * WV[2]) / d;
      const k = soft(0.36 - Math.abs(u), sharp) * soft(0.46 - Math.abs(v), sharp) * (1 - 0.85 * soft(0.028 - Math.abs(u), sharp)) * (1 - 0.85 * soft(0.028 - Math.abs(v), sharp));
      r += 17 * k; g += 16.2 * k; b += 14.6 * k;
    }
    const s = 0.42 * Math.exp(-Math.pow((x - 0.9) / 0.34, 2) - Math.pow((y + 0.1) / 0.6, 2)); // cool light from the far side of the room
    return [r + s * 0.8, g + s * 0.95, b + s * 1.1];
  }
  const lampOf = (mode) => (mode.startsWith("lamp") ? 1 : 0);

  // ---------- one bead: a glass ball with a hole through it, lit per pixel, kept as a small picture
  const beads = new Map();
  function beadSprite(color, bin, size, mode) {
    const key = color + bin + "/" + size + mode, hit = beads.get(key);
    if (hit) return hit;
    const c = document.createElement("canvas"); c.width = c.height = size;
    const x = c.getContext("2d"), im = x.createImageData(size, size), D = im.data, base = lin(COL[color] || color), R = size / 2 - 1, lamp = 0.62 * lampOf(mode), solid = mode.endsWith("solid");
    const th = (bin / 32) * TAU, ph = 0.52, ax = Math.cos(th) * Math.cos(ph), ay = -Math.sin(th) * Math.cos(ph), az = Math.sin(ph);
    for (let j = 0; j < size; j++) for (let i = 0; i < size; i++) {
      const u = (i + 0.5 - size / 2) / R, v = -(j + 0.5 - size / 2) / R, rr = u * u + v * v, q = (j * size + i) * 4;
      if (rr > 1.06) continue;
      const nz = Math.sqrt(Math.max(0, 1 - rr)), a = clamp((1 - Math.sqrt(rr)) * R + 0.5);
      const key1 = Math.max(0, u * WIN[0] + v * WIN[1] + nz * WIN[2]), wrap = clamp(0.22 + 0.78 * key1), sky = 0.5 + 0.5 * v;
      const through = Math.pow(clamp(-(u * -0.64 + v * 0.77) * 0.9), 2.2) * 0.42 * (1 - 0.4 * nz); // light gathered on the far side of the glass
      const fr = 0.045 + 0.955 * Math.pow(1 - nz, 5), rf = env(2 * nz * u, 2 * nz * v, 2 * nz * nz - 1, 0.045);
      const kr = wrap * wrap * 1.02 + sky * 0.2 + through + lamp * 0.85, kg = wrap * wrap * 0.99 + sky * 0.19 + (1 - sky) * 0.03 + through + lamp * 0.85, kb = wrap * wrap * 0.92 + sky * 0.2 + through + lamp * 0.85;
      let r = base[0] * kr + (1 - sky) * 0.05 * base[0], g = base[1] * kg, b = base[2] * kb;
      const occ = 0.62 + 0.38 * nz; r = r * occ + rf[0] * fr; g = g * occ + rf[1] * fr; b = b * occ + rf[2] * fr;
      const h = u * ax + v * ay + nz * az; // the hole the thread goes into
      if (h > 0.93 && !solid) { const k = soft(h - 0.962, 0.012), lip = soft(h - 0.945, 0.012) * (1 - k); r = lerp(r, 0.012, k * 0.9) + lip * 0.1; g = lerp(g, 0.01, k * 0.9) + lip * 0.09; b = lerp(b, 0.012, k * 0.9) + lip * 0.07; }
      D[q] = enc(r); D[q + 1] = enc(g); D[q + 2] = enc(b); D[q + 3] = 255 * a;
    }
    x.putImageData(im, 0, 0); beads.set(key, c); return c;
  }
  let shade = null;
  function shadowSprite() { if (shade) return shade; shade = document.createElement("canvas"); shade.width = shade.height = 128; const x = shade.getContext("2d"), g = x.createRadialGradient(64, 64, 6, 64, 64, 64); g.addColorStop(0, "rgba(12,18,36,.62)"); g.addColorStop(0.45, "rgba(12,18,36,.34)"); g.addColorStop(1, "rgba(12,18,36,0)"); x.fillStyle = g; x.fillRect(0, 0, 128, 128); return shade; }
  const glows = new Map();
  function glowSprite(color) { let c = glows.get(color); if (c) return c; c = document.createElement("canvas"); c.width = c.height = 128; const x = c.getContext("2d"), g = x.createRadialGradient(64, 64, 4, 64, 64, 64), h = COL[color] || color, n = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16)).join(","); g.addColorStop(0, `rgba(${n},.55)`); g.addColorStop(0.35, `rgba(${n},.2)`); g.addColorStop(1, `rgba(${n},0)`); x.fillStyle = g; x.fillRect(0, 0, 128, 128); glows.set(color, c); return c; }
  /** ang: the direction the thread runs, in radians. */
  function bead(ctx, x, y, r, color, ang = 0, o = {}) {
    const al = o.alpha ?? 1; if (al <= 0.003 || r < 0.4) return;
    const px = 2 * r, size = px <= 26 ? 48 : px <= 60 ? 96 : px <= 120 ? 192 : px <= 260 ? 320 : 512, bin = ((Math.round((ang / TAU) * 32) % 32) + 32) % 32, mode = (o.mode || "") + (o.hole === 0 ? "solid" : "");
    const was = ctx.globalAlpha;
    if (o.shadow !== 0) { const s = r * 1.55, k = o.shadow ?? 1; ctx.globalAlpha = was * al * 0.8 * k; ctx.drawImage(shadowSprite(), x + r * 0.22 - s, y + r * 0.5 - s, 2 * s, 2 * s); }
    if (o.glow) { const s = r * 4.2; ctx.globalAlpha = was * al * o.glow; const g = ctx.globalCompositeOperation; ctx.globalCompositeOperation = "lighter"; ctx.drawImage(glowSprite(color), x - s, y - s, 2 * s, 2 * s); ctx.globalCompositeOperation = g; }
    ctx.globalAlpha = was * al; ctx.imageSmoothingQuality = "high"; const k = r * (size / (size - 2));
    ctx.drawImage(beadSprite(color, bin, size, mode), x - k, y - k, 2 * k, 2 * k);
    if (r > 11 && o.cord !== 0) { // the thread, going into the hole in front
      const cx = Math.cos(ang), cy = Math.sin(ang); ctx.lineCap = "butt"; ctx.lineWidth = o.w || 3.6; ctx.strokeStyle = "#" + COL.cream; ctx.beginPath(); ctx.moveTo(x + cx * r * 0.855, y + cy * r * 0.855); ctx.lineTo(x + cx * r * 1.1, y + cy * r * 1.1); ctx.stroke();
    }
    ctx.globalAlpha = was;
  }

  // ---------- thread
  function path(pts) { // pts: [[x,y],...] -> something you can walk along
    const L = [0]; for (let i = 1; i < pts.length; i++) L.push(L[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
    const len = L[L.length - 1];
    return { pts, len, at(d) { let i = 1; if (d >= len) i = pts.length - 1; else while (i < pts.length - 1 && L[i] < d) i++; const a = pts[i - 1], b = pts[i], s = L[i] - L[i - 1] || 1, w = (d - L[i - 1]) / s; return { x: a[0] + (b[0] - a[0]) * w, y: a[1] + (b[1] - a[1]) * w, a: Math.atan2(b[1] - a[1], b[0] - a[0]) }; } };
  }
  /** A slack thread between two points: it hangs by `sag` pixels in the middle and `swing` pushes the belly sideways. */
  function hang(ax, ay, bx, by, sag, swing = 0, n = 44, skew = 0.5) {
    const cx = lerp(ax, bx, skew) + swing, cy = lerp(ay, by, skew) + 2 * sag, p = [];
    for (let i = 0; i <= n; i++) { const s = i / n, q = 1 - s; p.push([q * q * ax + 2 * q * s * cx + s * s * bx, q * q * ay + 2 * q * s * cy + s * s * by]); }
    return path(p);
  }
  function thread(ctx, p, o = {}) {
    const from = o.from ?? 0, to = Math.min(o.to ?? p.len, p.len), w = o.w || 3.6, al = o.alpha ?? 1; if (to - from < 1 || al <= 0.003) return;
    const n = Math.max(2, Math.ceil((to - from) / 14)), P = []; for (let i = 0; i <= n; i++) P.push(p.at(from + ((to - from) * i) / n));
    const run = (dx, dy) => { ctx.beginPath(); P.forEach((q, i) => (i ? ctx.lineTo(q.x + dx, q.y + dy) : ctx.moveTo(q.x + dx, q.y + dy))); };
    const was = ctx.globalAlpha; ctx.save(); ctx.lineJoin = "round"; ctx.lineCap = o.cap || "round"; ctx.globalAlpha = was * al;
    if (o.shadow !== 0) { const g = ctx.globalAlpha; ctx.strokeStyle = "rgb(12,18,36)"; [[w + 9, 0.07], [w + 5, 0.1], [w + 2, 0.16]].forEach(([lw, k]) => { ctx.globalAlpha = g * k * (o.shadow ?? 1); ctx.lineWidth = lw; run(2.5, 6); ctx.stroke(); }); ctx.globalAlpha = g; }
    ctx.strokeStyle = o.color || "#" + COL.cream; ctx.lineWidth = w; run(0, 0); ctx.stroke();
    ctx.strokeStyle = "rgba(92,58,30,.42)"; ctx.lineWidth = w * 0.34; run(w * 0.1, w * 0.33); ctx.stroke();
    ctx.setLineDash([w * 0.55, w * 0.95]); ctx.lineCap = "butt"; ctx.strokeStyle = "rgba(120,78,40,.3)"; ctx.lineWidth = w * 0.8; ctx.lineDashOffset = 0; run(0, 0); ctx.stroke(); ctx.setLineDash([]);
    ctx.strokeStyle = "rgba(255,252,240,.75)"; ctx.lineWidth = w * 0.26; run(-w * 0.08, -w * 0.28); ctx.stroke(); ctx.restore(); ctx.globalAlpha = was;
  }
  function knot(ctx, x, y, r, alpha = 1) { bead(ctx, x, y, r, "cream", Math.PI / 2, { alpha, cord: 0 }); }

  // ---------- enamel letters: the name, made like the cup: cream enamel, cobalt rim, the window in the gloss
  function edt(f, w, h) { // squared distance to the nearest zero
    const n = Math.max(w, h), v = new Int32Array(n), z = new Float64Array(n + 1), g = new Float64Array(n), out = new Float64Array(n), INF = 1e12;
    const pass = (len, get, set) => { let k = 0; v[0] = 0; z[0] = -INF; z[1] = INF; for (let i = 0; i < len; i++) g[i] = get(i);
      for (let q = 1; q < len; q++) { let s; do { const r = v[k]; s = (g[q] + q * q - g[r] - r * r) / (2 * (q - r)); } while (s <= z[k] && --k > -1); k++; v[k] = q; z[k] = s; z[k + 1] = INF; }
      k = 0; for (let q = 0; q < len; q++) { while (z[k + 1] < q) k++; out[q] = (q - v[k]) * (q - v[k]) + g[v[k]]; } for (let q = 0; q < len; q++) set(q, out[q]); };
    for (let x = 0; x < w; x++) pass(h, (i) => f[i * w + x], (i, d) => (f[i * w + x] = d));
    for (let y = 0; y < h; y++) pass(w, (i) => f[y * w + i], (i, d) => (f[y * w + i] = d));
    return f;
  }
  const names = new Map();
  function enamel(text, px) {
    const key = text + px; if (names.has(key)) return names.get(key);
    const S = 1.5, m = document.createElement("canvas").getContext("2d"), font = `800 ${px * S}px "Bricolage Grotesque"`; m.font = font; m.letterSpacing = "0px";
    const rim = 0.044 * px * S, bev = 0.05 * px * S, pad = Math.ceil(rim + 6), track = -0.012 * px * S, cream = lin(COL.cream), cob = lin(COL.cobalt), H = Math.ceil(px * S * 1.16), base = Math.ceil(px * S * 0.86);
    const glyphs = []; let pen = 0;
    [...text].forEach((ch, i) => {
      const w0 = m.measureText(text.slice(0, i + 1)).width - m.measureText(text.slice(0, i)).width, W = Math.ceil(w0) + 2 * pad, h = H + 2 * pad, c = document.createElement("canvas"); c.width = W; c.height = h;
      const x = c.getContext("2d", { willReadFrequently: true }); x.font = font; x.fillStyle = "#fff"; x.fillText(ch, pad, base + pad);
      const im = x.getImageData(0, 0, W, h), A = im.data, N = W * h, fo = new Float64Array(N), fi = new Float64Array(N);
      for (let k = 0; k < N; k++) { const a = A[k * 4 + 3] / 255; fo[k] = a >= 0.5 ? 0 : 1e9; fi[k] = a >= 0.5 ? 1e9 : 0; }
      edt(fo, W, h); edt(fi, W, h);
      const D = new Float32Array(N), T = new Float32Array(N);
      for (let k = 0; k < N; k++) { const a = A[k * 4 + 3] / 255, s = a > 0.02 && a < 0.98 ? a - 0.5 : a >= 0.5 ? Math.sqrt(fi[k]) - 0.5 : 0.5 - Math.sqrt(fo[k]); T[k] = s; D[k] = s + rim; }
      const hgt = (k) => { const d = clamp(D[k] / bev), e = 1 - d; return bev * 0.9 * Math.sqrt(Math.max(0, 1 - e * e)) - 0.22 * bev * soft(0.5 - Math.abs(T[k]) / (0.02 * px * S), 0.9); }; // a rolled edge, and a fine groove where the two enamels meet
      const Z = new Float32Array(N); for (let k = 0; k < N; k++) Z[k] = hgt(k);
      for (let y = 1; y < h - 1; y++) for (let xx = 1; xx < W - 1; xx++) {
        const k = y * W + xx, q = k * 4, al = clamp(D[k] + 0.5); if (al <= 0) { A[q + 3] = 0; continue; }
        const gx = (Z[k + 1] - Z[k - 1] + 0.5 * (Z[k + 1 - W] - Z[k - 1 - W] + Z[k + 1 + W] - Z[k - 1 + W])) / 4, gy = (Z[k + W] - Z[k - W] + 0.5 * (Z[k + W - 1] - Z[k - W - 1] + Z[k + W + 1] - Z[k - W + 1])) / 4;
        const gxw = (pen + xx) / S / 900 - 0.42, gyw = y / h - 0.5; // the faces are very slightly domed, so the sheen crosses the whole name
        const n = norm([-gx * 0.95 + gxw * 0.18, gy * 0.95 - gyw * 0.26, 1]), nz = n[2], f = clamp(T[k] + 0.5);
        const kd = Math.max(0, n[0] * WIN[0] + n[1] * WIN[1] + nz * WIN[2]), wr = 0.3 + 0.95 * kd, fr = 0.05 + 0.95 * Math.pow(1 - nz, 4), rf = env(2 * nz * n[0], 2 * nz * n[1], 2 * nz * nz - 1, 0.12), sk = 0.08 * (0.5 - gyw), q0 = (pen + xx) / S / px - 0.55 * (gyw + 0.5), sheen = 0.17 * Math.min(1, soft(0.21 - Math.abs(q0 - 0.92), 0.02) + soft(0.05 - Math.abs(q0 - 1.24), 0.02) + 0.7 * soft(0.1 - Math.abs(q0 - 2.2), 0.02)) * f * clamp(D[k] / bev - 0.6);
        for (let c3 = 0; c3 < 3; c3++) { const b = lerp(cob[c3] * 1.12, cream[c3] * 0.93, f); A[q + c3] = enc(b * (wr + sk) * (c3 === 2 ? 0.97 : 1) + rf[c3] * fr * 0.8 + sheen); }
        A[q + 3] = 255 * al;
      }
      for (let k = 0; k < N; k++) { const y = (k / W) | 0, xx = k % W; if (y < 1 || y > h - 2 || xx < 1 || xx > W - 2) A[k * 4 + 3] = 0; }
      x.putImageData(im, 0, 0);
      const sh = document.createElement("canvas"), P = 60; sh.width = W + 2 * P; sh.height = h + 2 * P; const sx = sh.getContext("2d");
      sx.filter = `blur(${10 * S}px)`; sx.drawImage(c, P, P); sx.filter = `blur(${4 * S}px)`; sx.globalAlpha = 0.7; sx.drawImage(c, P, P); sx.filter = "none"; sx.globalAlpha = 1; sx.globalCompositeOperation = "source-in"; sx.fillStyle = "rgb(12,18,36)"; sx.fillRect(0, 0, sh.width, sh.height);
      glyphs.push({ ch, face: c, shadow: sh, P: P / S, x: (pen - pad) / S, y: -(base + pad) / S, w: W / S, h: h / S, adv: w0 / S }); pen += w0 + track;
    });
    const out = { glyphs, width: (pen - track) / S, px, mid: 0.27 * px }; names.set(key, out); return out;
  }
  function glyph(ctx, g, x, y, rot = 0, px = 0, py = 0, alpha = 1) { // x, y: the pen and baseline; px, py: what it swings about
    ctx.save(); ctx.translate(x + px, y + py); ctx.rotate(rot); ctx.translate(-px, -py); const a = ctx.globalAlpha; ctx.imageSmoothingQuality = "high";
    ctx.globalAlpha = a * 0.62 * alpha; ctx.drawImage(g.shadow, g.x0 - g.P + 5, g.y - g.P + 13, g.w + 2 * g.P, g.h + 2 * g.P);
    ctx.globalAlpha = a * alpha; ctx.drawImage(g.face, g.x0, g.y, g.w, g.h); ctx.restore();
  }
  /** The name, strung on a thread. Letters slide in from the right, one after another, and stop against each other. */
  function strungName(ctx, t, o) {
    const N = enamel(o.text, o.px), cy = o.y - N.mid, out = o.out ? E.in3(ramp(t, o.out, o.out + 0.36)) : 0; if (t < o.at - 0.35 || out >= 1) return;
    const far = 2010 - o.x, pull = out * (far + 260), land = (i) => o.at + 0.16 + i * 0.075, d = (i) => far + 200 + i * 70;
    const come = (i) => { const u = ramp(t, land(i) - 0.46, land(i)); return d(i) * Math.pow(1 - u, 2.1); };
    const x0 = o.x - o.lead, slack = 10 * E.out5(ramp(t, o.at - 0.3, o.at)), shake = N.glyphs.reduce((s, g, i) => s + 5 * ring(t - land(i), 6.5, 11), 0);
    const line = hang(x0 + pull, cy + 2, 2010, cy - 150, slack + shake + 14, 0, 44, 0.55), y = (x) => { const k = clamp((x - x0 - pull) / (2010 - x0 - pull)); return line.at(k * line.len).y; };
    const show = E.out3(ramp(t, o.at - 0.35, o.at)); thread(ctx, line, { from: line.len * (1 - show), w: 4.4 });
    const stop = o.beads || ["tomato", "mustard"]; let bx = x0 + pull; stop.forEach((c, i) => { const x = bx + (1 - show) * far; bead(ctx, x, y(x), o.bead, c, line.at(0).a + 0.02, { w: 4.4 }); bx += o.bead * 2.02; });
    N.glyphs.forEach((g, i) => { g.x0 = 0; const dx = come(i) + pull; if (dx > far + 400) return; const u = ramp(t, land(i) - 0.46, land(i)), tilt = (u < 1 ? 0.16 * (1 - u) : 0) - 0.075 * ring(t - land(i), 3.6, 9) - 0.2 * out; g.x0 = 0; glyph(ctx, g, o.x + g.x + dx, o.y + (o.follow ? 0 : 0), tilt, g.w / 2, -N.mid - 0.1 * o.px, 1); });
  }

  // ---------- the cuts move the whole picture, so the callouts must know: shot -> how it is scaled and shifted at time t (seconds in the shot)
  const C = MK.clock, raw = (shot, name, t) => {
    const T = MK.tracks[shot] && MK.tracks[shot][name]; if (!T || !T.length) return null;
    const f = clamp(t * FPS, 0, T.length - 1), a = Math.floor(f + 1e-6), b = Math.min(a + 1, T.length - 1), w = clamp(f - a), p = T[a], q = T[b];
    return { x: lerp(p[0], q[0], w), y: lerp(p[1], q[1], w), z: lerp(p[2], q[2], w) };
  };
  const LEAN = { // the picture leans in on one thing, and the next shot is already that close: [from, point, to, point, scale out, scale in]
    open: { to: "people", p: "tip", q: "tip", out: 1.3, in: 1.15 }, sit: { to: "switch", p: [960, 470], q: [960, 430], out: 1.12, in: 1.09 }, switch: { to: "lips", p: "lip", q: "lip", out: 1.42, in: 1.13 }, // her lips: the arm has stopped high up, near the top edge
  }, LIN = 0.36, LOUT = 0.42, WA = 0.25, WB = 0.27, LIPS = { switch: [1092, 318], lips: [1049, 463] }; // where they are at that cut, for a track without them
  const at = (shot, p, t) => { const q = Array.isArray(p) ? p : p === "lip" && !raw(shot, p, t) ? LIPS[shot] : null; return (q ? { x: q[0], y: q[1] } : raw(shot, p, t)) || { x: 960, y: 540 }; };
  /** 0 to 1: how far the camera has dropped from the practice down into the cup, at film time g. */
  const drop = (g) => { const c = C.test[0], u = clamp((g - (c - WA)) / (WA + WB)), m = WA / (WA + WB); return u < m ? 0.5 * Math.pow(u / m, 3) : 1 - 0.5 * Math.pow((1 - u) / (1 - m), 3); };
  function cam(shot, t) {
    const dur = C[shot][1] - C[shot][0]; let s = 1, x = 0, y = 0;
    const L = LEAN[shot], from = Object.keys(LEAN).find((k) => LEAN[k].to === shot);
    if (L && t > dur - LIN) { const u = E.in3((t - dur + LIN) / LIN), p = at(shot, L.p, t), q = at(L.to, L.q, 0); s = 1 + (L.out - 1) * u; x = lerp(p.x, q.x, u) - s * p.x; y = lerp(p.y, q.y, u) - s * p.y; }
    if (from && t < LOUT) { const F = LEAN[from], u = 1 - E.out3(t / LOUT), p = at(shot, F.q, t); s = 1 + (F.in - 1) * u; x = p.x - s * p.x; y = p.y - s * p.y; }
    if (shot === "learn") y -= 1080 * drop(C.learn[0] + t); if (shot === "test") y += 1080 * (1 - drop(C.test[0] + t));
    if (s > 1) { x = clamp(x, 1920 * (1 - s), 0); y = clamp(y, 1080 * (1 - s), 0); } // the edge of the picture never shows
    return { s, x, y };
  }

  // ---------- tracks: where a point of the 3D shot is in the picture
  function pt(shot, name, t) { const p = raw(shot, name, t); if (!p) return null; const c = cam(shot, t); return { x: c.x + c.s * p.x, y: c.y + c.s * p.y, z: p.z / c.s }; }
  /** 1 while a point is in the picture, falling to 0 as it goes `m` pixels outside. */
  const seen = (p, m = 110) => (p ? E.io(1 - Math.max(0, -p.x, p.x - 1920, -p.y, p.y - 1080) / m) : 0);

  // ---------- the numbers the picture shows
  const LT = MK.learn, kinds = MK.kinds;
  const tries = (t) => { if (t <= LT[0][0]) return LT[0][1]; for (let i = 1; i < LT.length; i++) if (t <= LT[i][0]) return lerp(LT[i - 1][1], LT[i][1], (t - LT[i - 1][0]) / (LT[i][0] - LT[i - 1][0])); return LT[LT.length - 1][1]; };
  const shown = (t) => Math.min(kinds.length, Math.ceil(tries(t) - 1e-6)); // a path is in the air once the run has passed its number
  const timeOf = (n) => { for (let i = 1; i < LT.length; i++) if (n <= LT[i][1]) return lerp(LT[i - 1][0], LT[i][0], (n - LT[i - 1][1]) / (LT[i][1] - LT[i - 1][1])); return LT[LT.length - 1][0]; };
  const sums = [0, 1, 2].map((k) => { const s = new Int32Array(kinds.length + 1); for (let i = 0; i < kinds.length; i++) s[i + 1] = s[i] + (kinds.charCodeAt(i) - 48 === k ? 1 : 0); return s; });
  const fmt = (n) => String(n).replace(/\B(?=(\d{3})+$)/g, ",");

  // ---------- frames
  const scenes = [], bufs = [];
  let ready = false;
  function paint(s, local) {
    const c = document.getElementById(s.canvas), x = c && (c._x || (c._x = c.getContext("2d")));
    if (x) { x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.globalCompositeOperation = "source-over"; x.clearRect(0, 0, c.width, c.height); }
    const w = document.getElementById(s.id + "-world"); if (w) { const k = cam(s.id, local); w.style.transform = k.s === 1 && !k.y ? "none" : `translate(${k.x.toFixed(2)}px, ${k.y.toFixed(2)}px) scale(${k.s.toFixed(5)})`; }
    if (s.dom) s.dom(local); if (!s.draw || !x) return;
    const fast = (s.blur || []).find(([a, b]) => local >= a && local <= b); if (!fast) return s.draw(local, x);
    // A real shutter for the few moments that move fast: the frame is the average of 2, 4, 8, 16 or 32 moments inside it,
    // halved pair by pair so that soft shadows stay smooth.
    const levels = Math.round(Math.log2(fast[2] || 8)), open = (fast[3] || 0.5) / FPS;
    const buf = (n) => { if (!bufs[n]) { const b = document.createElement("canvas"); b.width = 1920; b.height = 1080; bufs[n] = b.getContext("2d"); } return bufs[n]; };
    const clear = (y) => { y.setTransform(1, 0, 0, 1, 0, 0); y.globalAlpha = 1; y.globalCompositeOperation = "source-over"; y.clearRect(0, 0, 1920, 1080); };
    const mix = (n, from, to) => { const y = buf(n); clear(y); if (n === 0) return s.draw(local + ((from + to) / 2) * open, y); const m = (from + to) / 2;
      [[from, m], [m, to]].forEach(([p, q]) => { mix(n - 1, p, q); y.globalCompositeOperation = "lighter"; y.globalAlpha = 0.5; y.drawImage(buf(n - 1).canvas, 0, 0); }); };
    mix(levels, -0.5, 0.5); x.drawImage(buf(levels).canvas, 0, 0);
  }
  function render(time) { for (const s of scenes) { const l = time - s.start, on = l >= -1e-4 && l <= s.dur + 1e-4; if (on || s.was !== false) { if (on) paint(s, l); s.was = on; } } }
  const fonts = document.fonts.load('800 200px "Bricolage Grotesque"', "Mkono").then(() => { ready = true; enamel("Mkono", 210); render(window.__hfThreeTime || 0); });
  window.__hf = window.__hf || {}; (window.__hf.buildReady = window.__hf.buildReady || {}).mk = fonts;
  window.addEventListener("hf-seek", (e) => { const t = e.detail.time; if (ready) render(t); else if (e.detail.waitUntil) e.detail.waitUntil(fonts.then(() => render(t))); });
  /** o: {canvas, draw(t, ctx), dom(t), blur:[[from,to]]}; t is seconds from the start of the shot. */
  function scene(id, o) { const c = MK.clock[id] || [0, MK.clock.end[1]]; scenes.push(Object.assign({ id, start: c[0], dur: c[1] - c[0] }, o)); if (ready) render(window.__hfThreeTime || 0); }

  /** Title words landing one by one. how: function(tween target, time) adds the move to the timeline. */
  const el = (id) => document.getElementById(id);
  /** A small label hung on a thread from the thing it names. o: {id: the text, p: the thing's point, x, y: the end of the thread, at, out, c: bead colour, sag}. No point, no label. */
  function tag(ctx, t, o) {
    const n = el(o.id); if (n) n.style.visibility = o.p ? "inherit" : "hidden"; if (!o.p) return;
    const on = E.out3(ramp(t, o.at, o.at + 0.3)), off = E.in3(ramp(t, o.out, o.out + 0.22)), v = seen(o.p); if (on <= 0 || off >= 1 || v <= 0) return;
    const L = hang(o.p.x, o.p.y, o.x, o.y, (o.sag ?? 22) + 5 * ring(t - o.at - 0.16, 2.8, 4.5), 0, 40); thread(ctx, L, { from: L.len * off, to: L.len * on, alpha: v, w: 3.2 });
    if (off <= 0) bead(ctx, o.p.x, o.p.y, 10.5 * E.out3(ramp(t, o.at - 0.06, o.at + 0.08)), o.c, L.at(0).a, { alpha: v, cord: 0 });
    bead(ctx, o.x, o.y, 6, "cream", 0, { cord: 0, hole: 0, alpha: v * ramp(t, o.at + 0.16, o.at + 0.26) * (1 - ramp(t, o.out, o.out + 0.1)) });
  }
  /** Its text swings once on the end of the thread, and is still. right: the text stands to the right of the thread's end. */
  function tagText(tl, sel, at, out, right) {
    gsap.set(sel, { opacity: 0 });
    tl.fromTo(sel, { opacity: 0, rotation: right ? 11 : -11, transformOrigin: (right ? "0%" : "100%") + " 24px" }, { opacity: 1, rotation: 0, duration: 0.42, ease: "back.out(2.2)" }, at + 0.14).to(sel, { opacity: 0, duration: 0.16, ease: "power1.in" }, out);
  }
  const FALL = C.learn[1] - C.learn[0] - 0.5; // the gold bead lets go
  window.Mk = { FALL, MK, FPS, TAU, E, COL, ORDER, clamp, lerp, ramp, ring, bead, path, hang, thread, knot, enamel, glyph, strungName, pt, cam, drop, seen, tries, shown, timeOf, sums, fmt, scene, el, soft, tag, tagText };
})();
