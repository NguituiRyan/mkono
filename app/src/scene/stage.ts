// The 3D picture. Everything lives in the same coordinates as the physics (x forward, y the person's left, z up) inside one turned group.
import * as T from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { Line2 } from 'three/examples/jsm/lines/Line2.js';
import { LineGeometry } from 'three/examples/jsm/lines/LineGeometry.js';
import { LineMaterial } from 'three/examples/jsm/lines/LineMaterial.js';
import { restPose, strawTipLocal } from '../sim/arm.ts';
import { ARM, BEADS, CUP, KETTLE, TRAY, personFor, sideSign } from '../sim/world.ts';
import type { Setup, V3, Who } from '../sim/world.ts';
import { createMadeScene } from './made.ts';
import type { ArmParts } from './made.ts';
import type { Made, Model } from '../flow/made.ts';
import { TRAIL } from './types.ts';
import type { Box, StageApi } from './types.ts';

const C = { cream: 0xf3e4c4, cobalt: 0x17409a, ink: 0x14213d, tomato: 0xd9381e, mustard: 0xf2a81d, leaf: 0x1f7a4d, chai: 0xa8683a, brass: 0xb8863b, wood: 0x7a4526, floor: 0x8f3a2a, wall: 0xf0dfba, dado: 0x2d7c78 };
const FOOTPLATES: Record<Who, number> = { shosho: -0.0316, baraka: 0.0812 }; // how far the footplates are raised for each person, in metres; the cushion is added on top. Measured by repair_check.py
const HIP = new T.Vector3(0, 0, 0.62), v3 = (p: ArrayLike<number>) => new T.Vector3(p[0], p[1], p[2]);
const std = (color: number, roughness = 0.6, metalness = 0, more: T.MeshStandardMaterialParameters = {}) => new T.MeshStandardMaterial({ color, roughness, metalness, ...more });

function matTexture() { // a round woven mat
  const c = document.createElement('canvas'); c.width = c.height = 1024; const g = c.getContext('2d')!, R = 512;
  const rings: [number, string][] = [[1, '#c9a26a'], [0.95, '#17409A'], [0.88, '#e9d3a1'], [0.8, '#D9381E'], [0.72, '#e9d3a1'], [0.62, '#1F7A4D'], [0.55, '#e9d3a1'], [0.36, '#F2A81D'], [0.28, '#e9d3a1'], [0.14, '#D9381E']];
  for (const [r, col] of rings) { g.fillStyle = col; g.beginPath(); g.arc(R, R, R * r, 0, 7); g.fill(); }
  g.fillStyle = '#e9d3a1'; for (const [r, n] of [[0.84, 44], [0.67, 34]] as const) for (let i = 0; i < n; i += 2) { g.beginPath(); g.arc(R, R, R * (r + 0.045), (i / n) * 2 * Math.PI, ((i + 1) / n) * 2 * Math.PI); g.arc(R, R, R * (r - 0.045), ((i + 1) / n) * 2 * Math.PI, (i / n) * 2 * Math.PI, true); g.fill(); }
  g.globalAlpha = 0.16; g.strokeStyle = '#3a2412'; g.lineWidth = 2; for (let r = 8; r < R; r += 9) { g.beginPath(); g.arc(R, R, r, 0, 7); g.stroke(); } g.globalAlpha = 0.1; for (let i = 0; i < 360; i++) { const a = (i / 360) * 2 * Math.PI; g.beginPath(); g.moveTo(R, R); g.lineTo(R + R * Math.cos(a), R + R * Math.sin(a)); g.stroke(); }
  const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8; return t;
}

/** `manual` is for the film: no clock of its own, every frame is asked for. */
export function createStage(canvas: HTMLCanvasElement, manual = false): StageApi & { frame(dt: number): void; shoot(e: V3, t: V3, fov: number, shift?: number): void } {
  const gl = new T.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: manual }); gl.outputColorSpace = T.SRGBColorSpace; gl.toneMapping = T.NeutralToneMapping; gl.toneMappingExposure = 1.0; gl.shadowMap.enabled = true; gl.shadowMap.type = T.PCFShadowMap;
  const scene = new T.Scene(); scene.background = new T.Color(C.wall); const pm = new T.PMREMGenerator(gl); scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture; scene.environmentIntensity = 0.42;
  const cam = new T.PerspectiveCamera(32, 1, 0.05, 30), W = new T.Group(); W.rotation.x = -Math.PI / 2; scene.add(W);
  const add = (geo: T.BufferGeometry, m: T.Material, p: V3 = [0, 0, 0], parent: T.Object3D = W, rot: V3 = [0, 0, 0]) => { const o = new T.Mesh(geo, m); o.position.set(...p); o.rotation.set(...rot); o.castShadow = o.receiveShadow = true; parent.add(o); return o; };
  const box = (s: V3, m: T.Material, p: V3, parent?: T.Object3D) => add(new T.BoxGeometry(...s), m, p, parent);

  // ---- light: morning sun from a window on the person's left
  const sun = new T.DirectionalLight(0xffe2b8, 3.1); sun.position.set(2.2, 3.1, -1.9); sun.target.position.set(0.1, 0.6, 0); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.012; sun.shadow.radius = 5; Object.assign(sun.shadow.camera, { left: -1.6, right: 1.6, top: 1.7, bottom: -1.3, near: 0.5, far: 8 }); scene.add(sun, sun.target, new T.HemisphereLight(0xfff4df, 0x9c5a44, 0.85));

  // ---- the room: red cement floor, two-tone wall, a blue window, a mat
  const room = new T.Group(); W.add(room); const wx = -1.25, plain = (w: number, h: number) => new T.PlaneGeometry(w, h);
  add(plain(26, 26), std(C.floor, 0.34, 0, { envMapIntensity: 0.7 }), [2, 0, 0], room).castShadow = false;
  const wall = (z: number, h: number, m: T.Material, x = wx) => { const o = box([0.02, 26, h], m, [x, 0, z + h / 2], room); o.castShadow = false; return o; };
  wall(0, 1.02, std(C.dado, 0.3)); wall(1.02, 3, std(C.wall, 0.9)); wall(1.0, 0.035, std(C.cobalt, 0.4), wx + 0.008); wall(0, 0.09, std(0x5a2418, 0.5), wx + 0.01);
  const win = new T.Group(); win.position.set(wx + 0.02, 1.02, 1.72); room.add(win); const blue = std(C.cobalt, 0.35), sky = new T.MeshBasicMaterial({ color: 0xdff0f2 });
  box([0.01, 0.8, 0.86], sky, [0, 0, 0], win).castShadow = false; for (const y of [-0.42, 0, 0.42]) box([0.05, y ? 0.05 : 0.03, 0.94], blue, [0.02, y, 0], win); for (const z of [-0.45, 0, 0.45]) box([0.05, 0.89, z ? 0.05 : 0.03], blue, [0.02, 0, z], win); box([0.13, 0.98, 0.035], std(C.cream, 0.5), [0.05, 0, -0.49], win);
  for (const s of [-1, 1]) { const sh = new T.Group(); sh.position.set(0.03, s * 0.45, 0); sh.rotation.z = s * -0.32; win.add(sh); box([0.03, 0.4, 0.92], blue, [0, s * 0.2, 0], sh); for (let i = 0; i < 9; i++) box([0.02, 0.31, 0.055], std(0x2a56b8, 0.4), [0.022, s * 0.2, -0.36 + i * 0.09], sh); }
  const pot = new T.Group(); pot.position.set(-0.86, -1.02, 0); room.add(pot); add(new T.CylinderGeometry(0.17, 0.125, 0.27, 40), std(0xb5532f, 0.85), [0, 0, 0.135], pot, [Math.PI / 2, 0, 0]); add(new T.TorusGeometry(0.17, 0.018, 12, 48), std(0xb5532f, 0.85), [0, 0, 0.265], pot);
  const leafShape = new T.Shape(); leafShape.moveTo(0, 0); leafShape.bezierCurveTo(0.09, 0.12, 0.08, 0.34, 0, 0.5); leafShape.bezierCurveTo(-0.08, 0.34, -0.09, 0.12, 0, 0); const leafGeo = new T.ShapeGeometry(leafShape, 14), pos = leafGeo.attributes.position; for (let i = 0; i < pos.count; i++) pos.setZ(i, -0.55 * pos.getY(i) ** 2 + 1.6 * pos.getX(i) ** 2); leafGeo.computeVertexNormals();
  for (let i = 0; i < 13; i++) { const o = add(leafGeo, std(i % 3 ? C.leaf : 0x2f9361, 0.5, 0, { side: T.DoubleSide }), [0, 0, 0.26 + (i % 4) * 0.045], pot); o.rotation.order = 'ZXY'; o.rotation.set(Math.PI / 2 - 0.2 - (i % 3) * 0.24, 0, i * 2.4); o.scale.setScalar(0.85 + (i % 5) * 0.11); }
  const mat = add(new T.CircleGeometry(0.86, 72), new T.MeshStandardMaterial({ map: matTexture(), roughness: 0.95 }), [0.1, 0, 0.004], room); mat.castShadow = false;

  // ---- chair, tray, kettle
  const brass = std(C.brass, 0.32, 0.9), cob = std(C.cobalt, 0.24); const chair = new T.Group(); W.add(chair);
  const shape = new T.Shape(), [hx, hy] = TRAY.half, r = 0.05; shape.moveTo(-hx + r, -hy); shape.lineTo(hx - r, -hy); shape.quadraticCurveTo(hx, -hy, hx, -hy + r); shape.lineTo(hx, hy - r); shape.quadraticCurveTo(hx, hy, hx - r, hy); shape.lineTo(-hx + r, hy); shape.quadraticCurveTo(-hx, hy, -hx, hy - r); shape.lineTo(-hx, -hy + r); shape.quadraticCurveTo(-hx, -hy, -hx + r, -hy);
  add(new T.ExtrudeGeometry(shape, { depth: 0.012, bevelEnabled: true, bevelSize: 0.004, bevelThickness: 0.004, bevelSegments: 3, curveSegments: 10 }), std(C.wood, 0.45), [TRAY.x, 0, TRAY.top - 0.016]); for (const s of [-1, 1]) { const b = add(new T.CylinderGeometry(0.009, 0.009, 0.34, 20), brass, [0.2, s * 0.225, TRAY.top - 0.026]); b.rotation.z = Math.PI / 2; }
  const cushion = add(new T.BoxGeometry(0.4, 0.39, 1, 1, 1, 1), std(C.mustard, 0.85), [0.02, 0, 0.545]); const kettle = new T.Group(); W.add(kettle);

  // ---- the arm: base stays put, then three parts that turn, one inside the next
  const base = new T.Group(), yaw = new T.Group(), upper = new T.Group(), fore = new T.Group(), hand = new T.Group(); W.add(base); base.add(yaw); upper.position.z = ARM.shoulder; yaw.add(upper); fore.position.z = ARM.upper; upper.add(fore); hand.position.z = ARM.fore; fore.add(hand);
  const cup = new T.Group(); cup.position.set(ARM.cup, 0, -ARM.cupDrop); hand.add(cup);
  const cupMat = std(C.cream, 0.2, 0, { side: T.DoubleSide });
  add(new T.LatheGeometry([[0, 0], [0.029, 0], [0.0325, 0.004], [CUP.r, 0.02], [CUP.r + 0.0012, CUP.h], [CUP.r - 0.0012, CUP.h], [CUP.r - 0.003, 0.02], [0.028, 0.005], [0, 0.005]].map((p) => new T.Vector2(p[0], p[1])), 56), cupMat, [0, 0, 0], cup, [Math.PI / 2, 0, 0]); add(new T.TorusGeometry(CUP.r, 0.0022, 12, 56), cob, [0, 0, CUP.h], cup);
  const tea = add(new T.CircleGeometry(CUP.r - 0.003, 48), std(C.chai, 0.12), [0, 0, 0.068], cup); tea.castShadow = false; let straw: T.Mesh | undefined;
  const beadGeo = new T.SphereGeometry(0.0085, 20, 14), beads = new T.InstancedMesh(beadGeo, std(0xffffff, 0.25), BEADS); beads.castShadow = true; beads.frustumCulled = false; beads.visible = false; [C.tomato, C.cream, C.cobalt, C.mustard, C.leaf].forEach((c, k, a) => { for (let i = k; i < BEADS; i += a.length) beads.setColorAt(i, new T.Color(c)); }); W.add(beads);

  // ---- the person, and the space kept clear for them
  const seatGroup = new T.Group(), people: Partial<Record<Who, T.Object3D>> = {}; seatGroup.position.copy(HIP); W.add(seatGroup); const inner = new T.Group(); inner.position.copy(HIP).negate(); seatGroup.add(inner);
  const ghost = new T.Group(); W.add(ghost); const ghostMat = new T.MeshBasicMaterial({ color: C.cobalt, transparent: true, opacity: 0.24, depthWrite: false }), lipMark = add(new T.TorusGeometry(0.017, 0.0042, 14, 40), new T.MeshBasicMaterial({ color: C.mustard }), [0, 0, 0]); lipMark.castShadow = false;
  const trails = new T.Group(); W.add(trails); const drops: { m: T.Mesh; v: T.Vector3; live: boolean }[] = [], stains: T.Mesh[] = [], dropGeo = new T.SphereGeometry(0.0062, 12, 8), stainGeo = new T.CircleGeometry(1, 24), chai = std(C.chai, 0.15), stainMat = std(0x7d451f, 0.12, 0, { transparent: true, opacity: 0.75, polygonOffset: true, polygonOffsetFactor: -2 });
  for (let i = 0; i < 48; i++) { const m = add(dropGeo, chai); m.visible = false; drops.push({ m, v: new T.Vector3(), live: false }); }

  let setup: Setup = { who: 'shosho', seat: 0, lean: 0, side: 'right' }, mode: 'hidden' | 'ghost' | 'here' = 'ghost', view: 'whole' | 'arm' | 'face' = 'whole', calm = false, dead = false, raf = 0, last = performance.now(), from = { p: new T.Vector3(3.3, 1.55, 1.9), t: new T.Vector3(0.12, 0.74, 0), k: 1, ps: new T.Vector3(), ts: new T.Vector3() };
  const eye = new T.Vector3(3.3, 1.55, 1.9), look = new T.Vector3(0.12, 0.74, 0);
  function aimCamera(jump = false) {
    const p = personFor(setup), s = sideSign(setup.side), up = p.lip[2], narrow = canvas.clientWidth < 760; // three's y is up, and its z is minus our y
    // whole: from the side the arm is not on. The resting arm folds up at mouth height, so from its own side the elbow hid Baraka's lips. Phones look a little higher, to keep the head clear of the buttons on top.
    const lift = narrow ? 0.08 : 0, to = { whole: { e: [2.95, 1.62 + lift, s * 1.75], t: [0.12, 0.72 + lift, -s * 0.02] }, arm: { e: [1.85, 1.62, -s * 1.38], t: [0.22, 0.93, -s * 0.08] }, face: { e: [1.42, up + 0.13, s * 0.92], t: [0.2, up - 0.1, s * 0.02] } }[view], pull = narrow ? 1.28 : 1;
    const t = new T.Vector3(...(to.t as V3)), e = new T.Vector3(...(to.e as V3)).sub(t).multiplyScalar(pull).add(t); from = { p: e, t, k: jump || calm ? 1 : 0, ps: eye.clone(), ts: look.clone() }; if (from.k === 1) { eye.copy(e); look.copy(t); }
  }
  function apply() {
    const p = personFor(setup), s = sideSign(setup.side); base.position.set(ARM.x, s * ARM.y, ARM.z); kettle.position.set(KETTLE[0], -s * KETTLE[1], KETTLE[2]); kettle.rotation.z = -s * 0.5; cushion.visible = setup.seat > 0; cushion.scale.z = Math.max(0.001, setup.seat); cushion.position.z = 0.545 + setup.seat / 2;
    const feet = loaded.chair?.getObjectByName('feet'); if (feet) feet.position.z = FOOTPLATES[setup.who] + setup.seat;
    seatGroup.position.z = HIP.z + setup.seat; seatGroup.rotation.x = (-setup.lean * Math.PI) / 180; for (const k of ['shosho', 'baraka'] as Who[]) if (people[k]) people[k]!.visible = mode === 'here' && k === setup.who;
    ghost.clear(); for (const c of p.keepOut) { const a = v3(c.a), b = v3(c.b), g = new T.Mesh(new T.CapsuleGeometry(c.r, a.distanceTo(b), 10, 28), ghostMat); g.position.copy(a).lerp(b, 0.5); g.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), b.sub(a).normalize()); ghost.add(g); }
    ghost.visible = mode === 'ghost'; lipMark.visible = mode === 'ghost'; lipMark.position.set(...p.lip); lipMark.rotation.set(0, Math.PI / 2, 0);
    straw?.removeFromParent(); const tip = strawTipLocal(setup.side), bend = new T.CatmullRomCurve3([[tip[0] * -0.25, tip[1] * -0.25, 0.008], [tip[0] * 0.1, tip[1] * 0.1, 0.085], [tip[0] * 0.24, tip[1] * 0.24, 0.115], [tip[0] * 0.62, tip[1] * 0.62, 0.136], tip].map(v3)); straw = add(new T.TubeGeometry(bend, 40, 0.0034, 12), std(C.tomato, 0.35), [0, 0, 0], cup); restArm();
  }
  const lean = (slope: number) => Math.max(-0.5, Math.min(0.5, Math.atan(slope)));
  function setArm(q: ArrayLike<number>, sl: readonly [number, number] = [0, 0]) { yaw.rotation.z = q[0]; upper.rotation.y = q[1]; fore.rotation.y = q[2]; hand.rotation.y = q[3]; tea.rotation.set(-lean(sl[1]), lean(sl[0]), 0); } // the lean is already measured from the cup
  function restArm() { setArm(restPose(setup.side)); }
  function splash() {
    const at = new T.Vector3(), q = new T.Quaternion(); W.updateMatrixWorld(true); cup.getWorldPosition(at); W.worldToLocal(at); cup.getWorldQuaternion(q); let n = calm ? 5 : 16;
    for (const d of drops) { if (d.live) continue; if (!n--) break; d.live = true; d.m.visible = true; d.m.position.copy(at).add(new T.Vector3((Math.random() - 0.5) * 0.05, (Math.random() - 0.5) * 0.05, 0.075)); d.v.set((Math.random() - 0.5) * 0.9, (Math.random() - 0.5) * 0.9, 0.35 + Math.random() * 0.8); d.m.scale.setScalar(0.7 + Math.random() * 0.8); }
  }
  let made: Made | null = null, making: ReturnType<typeof createMadeScene> | null = null, madeBox: Box = { x: 0, y: 0, w: canvas.clientWidth, h: canvas.clientHeight }; const loaded: Partial<Record<Exclude<Model, 'arm'>, T.Object3D>> = {}; let armParts: ArmParts | null = null;
  function tick(dt: number) {
    if (made && making) { making.tick(dt, calm); gl.render(making.scene, making.cam); return; }
    if (from.k < 1) { from.k = Math.min(1, from.k + dt / 1.5); const k = from.k * from.k * (3 - 2 * from.k); eye.lerpVectors(from.ps, from.p, k); look.lerpVectors(from.ts, from.t, k); }
    for (const d of drops) if (d.live) {
      d.v.z -= 9.81 * dt; d.m.position.addScaledVector(d.v, dt); const p = d.m.position, onTray = Math.abs(p.x - TRAY.x) < TRAY.half[0] && Math.abs(p.y) < TRAY.half[1], z = onTray ? TRAY.top + 0.0015 : 0.006;
      if (p.z <= z && d.v.z < 0) { d.live = false; d.m.visible = false; const st = stains.length < 90 ? add(stainGeo, stainMat) : stains.shift()!; st.castShadow = false; st.position.set(p.x, p.y, z + stains.length * 0.000004); st.scale.set(0.006 + Math.random() * 0.012, 0.006 + Math.random() * 0.009, 1); st.rotation.z = Math.random() * 3; stains.push(st); }
    }
    cam.position.copy(eye); cam.lookAt(look); gl.render(scene, cam); if (view === 'whole') placeTags();
  }
  // ---- name tags: "Shosho, made with Meshy". The camera stands on the side the arm is not on, so a right arm shows on the left of the picture; its tag goes further left, and the person's goes right
  const tags: Partial<Record<Model, HTMLElement | null>> = {}, spot = new T.Vector3();
  function placeTag(el: HTMLElement | null | undefined, side: number, gap: number, drop = 0) { // spot: the place to mark. side: -1 left of it, 1 right, 0 centred. gap: metres to leave. drop: pixels lower
    if (!el) return; const w = canvas.clientWidth, h = canvas.clientHeight, scale = h / 2 / Math.tan((cam.fov * Math.PI) / 360) / spot.distanceTo(eye), wide = el.offsetWidth; spot.project(cam);
    const x = ((spot.x + 1) / 2) * w + side * (gap * scale + 8) - ((1 - side) / 2) * wide, y = ((1 - spot.y) / 2) * h + drop; el.style.transform = `translate(${Math.round(Math.max(6, Math.min(w - wide - 6, x)))}px, ${Math.round(y)}px) translateY(-50%)`;
  }
  function placeTags() {
    const s = sideSign(setup.side), head = personFor(setup).head;
    spot.set(head[0], head[2], -head[1]); placeTag(tags[setup.who], -s, 0.16); fore.getWorldPosition(spot); placeTag(tags.arm, s, 0.05); // the elbow
    spot.set(-0.1, 0.3, s * 0.3); placeTag(tags.chair, -s, 0.3); spot.set(KETTLE[0], KETTLE[2], s * KETTLE[1]); placeTag(tags.kettle, 0, 0, 22); // the near wheel; just under the kettle
  }
  const loop = (now: number) => { if (dead) return; raf = requestAnimationFrame(loop); tick(Math.min(0.05, (now - last) / 1000)); last = now; };
  function resize() {
    const w = canvas.clientWidth, h = canvas.clientHeight; if (!w || !h) return; const narrow = w < 760; making?.size(w, h); gl.setPixelRatio(Math.min(devicePixelRatio, narrow ? 1.75 : 2)); gl.setSize(w, h, false); cam.aspect = w / h; cam.fov = narrow ? 40 : 32;
    if (narrow) cam.setViewOffset(w, h, 0, h * 0.21, w, h); else cam.setViewOffset(w, h, -Math.min(210, w * 0.16), 0, w, h); cam.updateProjectionMatrix(); trails.children.forEach((l) => ((l as Line2).material as LineMaterial).resolution.set(w, h)); aimCamera(from.k === 1);
  }
  gl.domElement.addEventListener('webglcontextlost', (e) => e.preventDefault());

  return {
    async load(onProgress) {
      const loader = new GLTFLoader(), names = ['arm', 'chair', 'kettle', 'shosho', 'baraka'] as const; let done = 0;
      await Promise.all(names.map(async (n) => {
        const g = (await loader.loadAsync(`${import.meta.env.BASE_URL}models/${n}.glb`)).scene; g.traverse((o) => { if ((o as T.Mesh).isMesh) { o.castShadow = o.receiveShadow = true; for (const m of [(o as T.Mesh).material].flat()) (m as T.MeshStandardMaterial).side = T.DoubleSide; } });
        if (n !== 'arm') loaded[n] = g;
        if (n === 'arm') { const part = (k: string) => { const o = g.getObjectByName(k)!; o.position.set(0, 0, 0); return o; }; const [b, u, f, h] = ['base', 'upper', 'fore', 'hand'].map(part); armParts = { base: b, upper: u, fore: f, hand: h }; base.add(b); upper.add(u); fore.add(f); hand.add(h); } else if (n === 'chair') chair.add(g); else if (n === 'kettle') kettle.add(g); else { people[n] = g; g.visible = false; inner.add(g); }
        onProgress?.(++done / names.length);
      }));
      apply(); resize(); aimCamera(true); tick(0); if (!manual) raf = requestAnimationFrame(loop);
    },
    setSetup(s) { const turned = s.side !== setup.side; setup = s; apply(); if (turned || view === 'face') aimCamera(); },
    setPerson(m) { mode = m; ghost.visible = lipMark.visible = m === 'ghost'; for (const k of ['shosho', 'baraka'] as Who[]) if (people[k]) people[k]!.visible = m === 'here' && k === setup.who; },
    frame: tick, shoot(e, t, fov, shift = 0) { from.k = 1; eye.set(...e); look.set(...t); const w = canvas.clientWidth, h = canvas.clientHeight; cam.fov = fov; cam.setViewOffset(w, h, -shift, 0, w, h); cam.updateProjectionMatrix(); },
    setArm, restArm, splash,
    setTea(l) { tea.position.z = 0.012 + 0.056 * l; tea.scale.setScalar(0.93 + 0.07 * l); },
    setBeads(p) { beads.visible = !!p; tea.visible = !p; if (cupMat.transparent !== !!p) { cupMat.transparent = !!p; cupMat.opacity = p ? 0.3 : 1; cupMat.depthWrite = !p; cupMat.needsUpdate = true; } if (p) { const m = new T.Matrix4(); for (let i = 0; i < BEADS; i++) beads.setMatrixAt(i, m.makeTranslation(p[i * 3], p[i * 3 + 1], p[i * 3 + 2])); beads.instanceMatrix.needsUpdate = true; } },
    addTrail(path, result) {
      if (path.length < 6) return; const geo = new LineGeometry(); geo.setPositions(path); const look = ({ spilt: [TRAIL.spilt, 0.42, 2], touched: [TRAIL.touched, 0.5, 2], clean: [TRAIL.clean, 0.85, 2.6], passed: [C.cobalt, 1, 6] } as const)[result];
      const l = new Line2(geo, new LineMaterial({ color: look[0], opacity: manual ? Math.min(1, look[1] * 1.35) : look[1], linewidth: look[2] * (manual ? 1.9 : 1), transparent: true, depthWrite: false })); (l.material as LineMaterial).resolution.set(canvas.clientWidth, canvas.clientHeight); trails.add(l);
      while (trails.children.length > 90) { const o = trails.children[0] as Line2; o.geometry.dispose(); (o.material as LineMaterial).dispose(); trails.remove(o); }
    },
    clearTrails() { for (const o of [...trails.children] as Line2[]) { o.geometry.dispose(); (o.material as LineMaterial).dispose(); trails.remove(o); } for (const s of stains.splice(0)) s.removeFromParent(); },
    setView(v) { view = v; aimCamera(); }, setCalm(c) { calm = c; }, resize,
    setMade(next) {
      if (next && !making && armParts) { making = createMadeScene(scene.environment, armParts, loaded as Record<Exclude<Model, 'arm'>, T.Object3D>); making.size(canvas.clientWidth, canvas.clientHeight); making.place(madeBox); }
      made = next; making?.show(next);
    },
    placeMade(b) { madeBox = b; making?.place(b); }, turnMade(dx, dy) { making?.turn(dx, dy); }, setTag(k, el) { tags[k] = el; },
    dispose() { dead = true; cancelAnimationFrame(raf); gl.dispose(); pm.dispose(); },
  };
}
