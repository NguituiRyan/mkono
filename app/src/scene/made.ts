// The picture behind "How it's made": one Meshy model on an enamel plate, turning slowly. It shares the renderer, the models and their materials with the room, so opening it loads nothing new.
import * as T from 'three';
import { restPose } from '../sim/arm.ts';
import { ARM } from '../sim/world.ts';
import type { Made, Model } from '../flow/made.ts';
import { SHAPES } from './shapes.ts';
import type { Box } from './types.ts';

export interface ArmParts { base: T.Object3D; upper: T.Object3D; fore: T.Object3D; hand: T.Object3D }

const FOOT = 0.045, GAP = 0.1; // the foot reaches this far below the arm's own zero; how far each cut opens
const deg = Math.PI / 180;
// Where the camera stood for the picture Meshy was given: around, and up. The model first appears from that same angle, so the picture seems to turn solid.
const SHOT: Record<Model, [number, number]> = { arm: [-66, 6.5], chair: [-49, 14.3], kettle: [-71.8, 15.3], shosho: [-30.6, 8.4], baraka: [-30.6, 8.4] };
const [, shoulder, elbow, wrist] = restPose('right');
const STRAIGHT = [0, 0, 0], REST = [shoulder, elbow, wrist], REACH = [-0.1, 1.55, -1.45];
const smooth = (a: number, b: number, t: number) => { const k = Math.max(0, Math.min(1, (t - a) / (b - a))); return k * k * (3 - 2 * k); };
const LOOP = 17; // seconds: whole, apart, together, then bending with the shapes shown

/** Where the cut arm is at time t. apart 0..1, shapes 0..1, bend: three joint angles. */
function moment(t: number, calm: boolean): { apart: number; shapes: number; bend: number[]; reach: number } {
  if (calm) return t % 9 < 4 ? { apart: 1, shapes: 0, bend: STRAIGHT, reach: 0 } : { apart: 0, shapes: 1, bend: REACH, reach: 1 }; // two still pictures, no gliding
  const k = t % LOOP, a = smooth(6.6, 8.2, k), b = smooth(9, 10.8, k), c = smooth(11.8, 13.4, k), d = smooth(14.2, 15.8, k), mix = (p: number[], q: number[], x: number) => p.map((v, i) => v + (q[i] - v) * x);
  return { apart: smooth(0.7, 2, k) - smooth(3.9, 5.2, k), shapes: smooth(5.4, 6.2, k) - smooth(15.9, 16.6, k), bend: mix(mix(mix(mix(STRAIGHT, REACH, a), REST, b), REACH, c), STRAIGHT, d), reach: a - d };
}

function backdrop() { // cream above, teal below, a cobalt line between: the wall of the room
  const c = document.createElement('canvas'); c.width = 4; c.height = 1024; const g = c.getContext('2d')!; g.fillStyle = '#f0dfba'; g.fillRect(0, 0, 4, 1024); g.fillStyle = '#17409a'; g.fillRect(0, 176, 4, 9); const down = g.createLinearGradient(0, 185, 0, 1024); down.addColorStop(0, '#2d7c78'); down.addColorStop(1, '#1f5f5e'); g.fillStyle = down; g.fillRect(0, 185, 4, 839);
  const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; return t;
}

export function createMadeScene(env: T.Texture | null, arm: ArmParts, others: Record<Exclude<Model, 'arm'>, T.Object3D>) {
  const scene = new T.Scene(); scene.background = backdrop(); scene.environment = env; scene.environmentIntensity = 0.5;
  const cam = new T.PerspectiveCamera(30, 1, 0.2, 200);
  const sun = new T.DirectionalLight(0xffe9cc, 2.9); sun.position.set(-1.7, 3, 2.3); sun.target.position.set(0, 0.45, 0); sun.castShadow = true; sun.shadow.mapSize.set(1024, 1024); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.012; sun.shadow.radius = 5; Object.assign(sun.shadow.camera, { left: -1.4, right: 1.4, top: 1.5, bottom: -1.2, near: 0.5, far: 8 });
  scene.add(sun, sun.target, new T.HemisphereLight(0xfff4df, 0x6d8f8a, 0.95));

  // ---- the plate it stands on: cream enamel with a cobalt rim. One metre across the radius, scaled to fit each model
  const plate = new T.Group(); scene.add(plate); const enamel = new T.MeshStandardMaterial({ color: 0xf3e4c4, roughness: 0.25 }), cobalt = new T.MeshStandardMaterial({ color: 0x17409a, roughness: 0.25 });
  const disc = new T.Mesh(new T.CylinderGeometry(1, 0.94, 0.06, 96), enamel); disc.position.y = -0.03; disc.receiveShadow = true; const rim = new T.Mesh(new T.TorusGeometry(1, 0.026, 14, 120), cobalt); rim.rotation.x = Math.PI / 2; rim.position.y = -0.012; rim.receiveShadow = true; plate.add(disc, rim);

  // ---- the models, all brought to one unit tall. `spin` turns about the upright; inside it, z is up as everywhere else in the app
  const spin = new T.Group(); scene.add(spin);
  const show: Partial<Record<Model, { o: T.Object3D; r: number }>> = {};
  const stand = (o: T.Object3D, k: number, r: number) => { const g = new T.Group(); g.rotation.x = -Math.PI / 2; g.scale.setScalar(k); g.add(o); g.visible = false; spin.add(g); return { o: g, r: r * k }; };
  for (const n of ['chair', 'kettle', 'shosho', 'baraka'] as const) {
    const o = others[n].clone(); o.visible = true; o.position.set(0, 0, 0); o.rotation.set(0, 0, 0); o.getObjectByName('feet')?.position.set(0, 0, 0); const b = new T.Box3().setFromObject(o), s = b.getSize(new T.Vector3()), c = b.getCenter(new T.Vector3()); o.position.set(-c.x, -c.y, -b.min.z); show[n] = stand(o, 1 / s.z, Math.hypot(s.x, s.y) / 2);
  }
  const base = new T.Group(), upper = new T.Group(), fore = new T.Group(), hand = new T.Group(), tall = FOOT + ARM.shoulder + ARM.upper + ARM.fore + 0.027; base.position.z = FOOT; base.add(arm.base.clone(), upper); upper.add(arm.upper.clone(), fore); fore.add(arm.fore.clone(), hand); hand.add(arm.hand.clone());
  show.arm = stand(base, 1 / tall, 0.17);
  // the physics shapes: drawn over the model, so they can be seen inside it
  const glass = new T.MeshStandardMaterial({ color: 0x2f6bff, roughness: 0.3, transparent: true, opacity: 0, depthTest: false, depthWrite: false }), shapes: T.Mesh[] = [];
  const shape = (into: T.Object3D, geo: T.BufferGeometry) => { const m = new T.Mesh(geo, glass); m.renderOrder = 5; into.add(m); shapes.push(m); return m; };
  shape(base, new T.CylinderGeometry(SHAPES.base.r, SHAPES.base.r, SHAPES.base.half * 2, 48)).rotation.x = Math.PI / 2;
  for (const [g, s] of [[upper, SHAPES.upper], [fore, SHAPES.fore]] as const) { const m = shape(g, new T.CapsuleGeometry(s.r, s.len, 10, 32)); m.rotation.x = Math.PI / 2; m.position.z = s.len / 2; }
  { const s = SHAPES.hand, m = shape(hand, new T.CapsuleGeometry(s.r, s.len, 10, 28)); m.rotation.z = Math.PI / 2; m.position.x = s.len / 2; }

  let v: Made | null = null, turnBy = 0, up = 0.2, t = 0, idle = 0, box: Box = { x: 0, y: 0, w: 1, h: 1 }, W = 1, H = 1;
  function pose(m: ReturnType<typeof moment>) {
    upper.position.z = ARM.shoulder + GAP * m.apart; fore.position.z = ARM.upper + GAP * m.apart; hand.position.z = ARM.fore + GAP * m.apart;
    [upper, fore, hand].forEach((g, i) => { g.rotation.y = m.bend[i]; }); glass.opacity = 0.5 * m.shapes; for (const s of shapes) s.visible = m.shapes > 0.01;
  }
  return {
    scene, cam,
    show(next: Made | null) {
      if (next && (next.model !== v?.model || next.step === 'picture')) { const [a, e] = SHOT[next.model]; turnBy = (-90 - a) * deg; up = e * deg; }
      if (next && (next.model !== v?.model || next.step !== v.step)) { t = 0; idle = next.step === 'model' ? -1 : 0; } // hold the picture's own angle for a moment, then start turning
      v = next; for (const k of Object.keys(show) as Model[]) show[k]!.o.visible = !!next && next.step !== 'picture' && k === next.model; plate.visible = !!next && next.step !== 'picture';
    },
    place(b: Box) { box = b; },
    size(w: number, h: number) { W = w; H = h; },
    turn(dx: number, dy: number) { turnBy += dx * 0.011; up = Math.max(0.02, Math.min(1.05, up + dy * 0.008)); idle = -2.5; },
    tick(dt: number, calm: boolean) {
      if (!v) return; t += dt; idle += dt; if (!calm && idle > 0 && v.step !== 'picture') turnBy += dt * 0.4 * Math.min(1, idle); // about 16 seconds a turn
      const cut = v.step === 'cut', m = cut ? moment(t, calm) : { apart: 0, shapes: 0, bend: STRAIGHT, reach: 0 }; pose(m); spin.rotation.y = turnBy;
      const wide = show[v.model]!.r, foot = Math.max(0.32, wide + 0.05), tallNow = 1 + (3 * GAP * m.apart) / tall, round = Math.max(foot, wide + (cut ? 0.4 * m.reach : 0)); plate.scale.setScalar(foot);
      // stand just far enough back for the whole model to fit in the free space, and centre it there
      const high = tallNow * Math.cos(up) + 2 * foot * Math.sin(up), px = Math.max(40, Math.min((box.h * 0.88) / high, (box.w * 0.92) / (2 * round))), away = H / 2 / Math.tan((cam.fov * deg) / 2) / px + round * 0.6;
      cam.aspect = W / H; cam.setViewOffset(W, H, W / 2 - (box.x + box.w / 2), H / 2 - (box.y + box.h / 2), W, H); cam.position.set(0, tallNow / 2 + Math.sin(up) * away, Math.cos(up) * away); cam.lookAt(0, tallNow / 2 - 0.02, 0); cam.updateProjectionMatrix();
    },
  };
}
