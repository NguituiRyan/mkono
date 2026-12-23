// The arm in MuJoCo, plus everything that judges a movement. Runs in a worker in the app and in plain Node for the tests.
import { ARM, BEADS, CUP, DT, KETTLE, MOTORS, PASS, PAUSE, TRAY, distToCapsule, personFor, sideSign } from './world.ts';
import type { Person, Setup, Side, V3 } from './world.ts';

/* eslint-disable @typescript-eslint/no-explicit-any */
export const N = 9; // numbers the search may change: 4 joint bends midway, 4 at the end, 1 for how long to take
export type Genome = number[];
/** bend: how far the movement asks the joints to turn past what they may, in radians, the four added up. 0: it stays inside. */
export interface Score { fit: number; reach: number; spill: number; faceSpeed: number; touch: number; bend: number; dur: number; path?: number[] }
/** The Stop check: Stop pressed at every 5% of the real trip, going out with the pause before the face, and coming back.
 *  tried: how many times Stop was pressed. worst: the most the tea rocked after a press; 1 is where it spills. longest: the longest the arm took to stand still, in seconds. trip: the most the tea rocked on the same trip when nobody pressed Stop.
 *  spilt, touched, fast: how often, after a press or on the trip itself, the tea went over its limit, the arm touched the person or the kettle, or the straw was too quick near the face.
 *  slow: how often the arm took longer than PASS.halt to stand still after a press. travel: the furthest the straw still got from where it was at a press, in metres.
 *  pausedAt: how far from the lips the straw stood at the pause, in metres; 0 if it never got that far.
 *  ok: none of those happened, the arm paused no nearer than PASS.pause, reached the lips and came home. The check ends at the first thing that goes wrong, so a refused movement has fewer presses. */
export interface Stops { tried: number; spilt: number; touched: number; fast: number; slow: number; worst: number; longest: number; travel: number; trip: number; pausedAt: number; ok: boolean }
/** kept: beads that never left the cup. stops: only there when the bead part was passed. passed: both parts. */
export interface Exam { kept: number; reach: number; faceSpeed: number; touch: number; stops?: Stops; passed: boolean; dur: number; fps: number; joints: Float32Array; beads: Float32Array }
/** One moment of the live arm. s: how far along the movement, 0..1. speed: the straw, in m/s.
 *  tea: how far the tea is rocking now, by the same estimate the practice uses; 1 is where it spills. teaWorst: the most it has rocked since liveStart. teaOver: seconds spent past the spill limit since liveStart (0 = by the estimate, nothing spilt).
 *  waiting: the arm is stopping, or standing, before the face and needs permission, liveGo(1, true), to come closer. still: for how many seconds the movement's clock has stood still with all four joints slower than 0.02 rad/s; 0 while anything moves. */
export interface Live { q: number[]; slosh: [number, number]; tip: V3; s: number; speed: number; tea: number; teaWorst: number; teaOver: number; waiting: boolean; still: number }
/** Off unless given. The arm stops itself when the straw is `before` metres from `lip`, waits for liveGo(1, true), then does the last part at `pace` times the practised pace. */
export interface Pause { lip: V3; before: number; pace: number }
interface Clock { g: Genome | null; dur: number; u: number; pace: number; from: number; to: number; t: number; T: number; gate: number; nearGate: number; last: number; armed: boolean; waiting: boolean }

const cupX = ARM.cup, straw = (s: number): V3 => [CUP.strawOut * Math.cos(1), -s * CUP.strawOut * Math.sin(1), CUP.strawUp]; // straw leans back toward the person
export const strawTipLocal = (side: Side) => straw(sideSign(side));

function xml(side: Side, beads: boolean) {
  const s = sideSign(side), n = 10, w = (CUP.r * Math.tan(Math.PI / n) + 0.002).toFixed(4);
  let wall = '', loose = '';
  if (beads) {
    for (let i = 0; i < n; i++) { const a = (2 * Math.PI * i) / n; wall += `<geom type="box" size=".003 ${w} ${CUP.h / 2}" pos="${CUP.r * Math.cos(a)} ${CUP.r * Math.sin(a)} ${CUP.h / 2}" euler="0 0 ${(a * 180) / Math.PI}" mass=".006"/>`; }
    for (let i = 0; i < BEADS; i++) loose += `<body pos="0 0 ${2 + i * 0.05}"><freejoint/><geom type="sphere" size=".0085" mass=".005" condim="3" friction=".3 .005 .0001" contype="2" conaffinity="3"/></body>`;
  }
  const off = 'contype="0" conaffinity="0"', turn = (j: number) => { if (!MOTORS.range) return ''; const [a, b] = MOTORS.range[j]; return ` range="${j === 0 && s > 0 ? `${-b} ${-a}` : `${a} ${b}`}"`; };
  const motors = ['yaw', 'sh', 'el', 'wr'].map((name, j) => `<position joint="${name}" kp="${MOTORS.kp[j]}" kv="${MOTORS.kv[j]}" forcerange="${-MOTORS.most[j]} ${MOTORS.most[j]}"/>`).join('');
  return `<mujoco><compiler angle="degree"/><option timestep="${DT}" iterations="5" ls_iterations="5" integrator="implicitfast"/>
<default><joint armature=".01" damping=".3"/><geom contype="1" conaffinity="2" solref=".01 1"/></default><worldbody>
<geom type="box" size="${TRAY.half[0]} ${TRAY.half[1]} .01" pos="${TRAY.x} ${TRAY.y} ${TRAY.top - 0.01}"/><geom type="plane" size="5 5 .1"/>
<body pos="${ARM.x} ${s * ARM.y} ${ARM.z}"><joint name="yaw" axis="0 0 1"${turn(0)}/><geom type="cylinder" size=".05 .015" mass=".4" ${off}/>
<body pos="0 0 ${ARM.shoulder}"><joint name="sh" axis="0 1 0"${turn(1)}/><geom type="capsule" fromto="0 0 0 0 0 ${ARM.upper}" size=".03" mass=".35" ${off}/>
<body pos="0 0 ${ARM.upper}"><joint name="el" axis="0 1 0"${turn(2)}/><geom type="capsule" fromto="0 0 0 0 0 ${ARM.fore}" size=".025" mass=".25" ${off}/>
<body pos="0 0 ${ARM.fore}"><joint name="wr" axis="0 1 0"${turn(3)}/><geom type="capsule" fromto="0 0 0 .05 0 0" size=".014" mass=".08" ${off}/>
<body pos="${cupX} 0 ${-ARM.cupDrop}"><geom type="cylinder" size="${CUP.r} .003" mass="${beads ? 0.03 : 0.16}" ${beads ? '' : off}/>${wall}<site name="straw" pos="${straw(s).join(' ')}"/></body></body></body></body></body>${loose}</worldbody>
<actuator>${motors}</actuator></mujoco>`;
}

/** Joint angles that hold a level cup with its base at (x, y, z). Only used for the resting pose over the tray, never as a hint to the search. */
export function restPose(side: Side): number[] {
  const s = sideSign(side), dx = TRAY.x + 0.02 - ARM.x, dy = 0.02 * s - s * ARM.y, yaw = Math.atan2(dy, dx);
  const r = Math.hypot(dx, dy) - cupX, z = TRAY.top + 0.012 + ARM.cupDrop - (ARM.z + ARM.shoulder), d = Math.hypot(r, z), A = ARM.upper, B = ARM.fore;
  const el = Math.PI - Math.acos((A * A + B * B - d * d) / (2 * A * B)), sh = Math.atan2(r, z) - Math.acos((A * A + d * d - B * B) / (2 * A * d));
  return [yaw, sh, el, -sh - el];
}
const ease = (u: number) => u * u * u * (10 - 15 * u + 6 * u * u);
export const duration = (g: Genome) => 2.4 + 2.5 / (1 + Math.exp(-g[8])); // never quicker than 2.4 seconds: this is going to someone's face
export function aim(Q0: number[], g: Genome, u: number, out: { [i: number]: number }) {
  const s = ease(Math.max(0, Math.min(1, u))), b = 4 * s * (1 - s), m = Math.sign(Q0[0]); // left and right are mirror images, so the base turns by mirrored amounts
  for (let j = 0; j < 4; j++) out[j] = Q0[j] + (g[4 + j] * s + g[j] * b) * (j ? 1 : m);
}
const CUP_BODY = 5; // the cup is the fifth body in the model, after the four joints; the beads come after it
const SPINE = [0.012, 0.032, 0.053, 0.073], ROUND = 0.036; // the cup for the contact checks: four balls along its own axis, metres above its base, and their radius
const W = 23, Z = 0.12, LIMIT = Math.tan((26 * Math.PI) / 180); // tea as a small pendulum: how fast it rocks, how soon it settles, the lean at which a full cup spills. The cup counts as full on the way back too, which errs on the strict side
const LEAST = 2; // m/s² of push toward the cup's floor. With less than this the cup is falling, on its side or upside down, and the tea counts as spilt
export const SETTLE = 0.5; // seconds a practice try is still watched after the movement has ended, both when it is scored and when it is shown
const soft = (x: number) => x * x * (3 - 2 * x);
/** How the live arm changes pace. Times in seconds. calm: the most the tea may rock while the pace changes, as a share of the spill limit. lengths: how long a change of pace may take, the only ones it tries. stop, start, pause: the shortest of those for each kind.
 *  settle: how long it looks on after the change. nearPause: from this many metres before the pause, going on needs permission. */
export const LIVE = { calm: 0.8, lengths: [0.1, 0.15, 0.2, 0.3, 0.45, 0.6, 0.85, 1.2], stop: 0.1, start: 0.6, pause: 0.6, settle: 0.45, nearPause: 0.03 };

export class ArmSim {
  readonly Q0: number[]; private fm: any; private fd: any; private bm: any; private bd: any; private bq?: Float64Array; private bv?: Float64Array;
  /** Two more copies of the arm. pd: for looking ahead. cd: for the Stop check. Neither is ever the live arm. */
  private pd: any; private cd: any;
  /** The tea. sx, sy: which way its surface leans, seen from the cup (forward and to the left, as slopes; a level cup at rest has none). c, v: where the middle of the tea was and how fast it moved. p: where the straw was. lost: above 0 while the cup can't hold tea at all, more the further over it is. */
  private k = { sx: 0, sy: 0, vx: 0, vy: 0, lost: 0, p: null as V3 | null, c: null as V3 | null, v: null as V3 | null };
  readonly mj: any; readonly side: Side;
  constructor(mj: any, side: Side) { this.mj = mj; this.side = side; this.Q0 = restPose(side); this.fm = mj.MjModel.from_xml_string(xml(side, false)); this.fd = new mj.MjData(this.fm); }
  free() { this.pd?.delete?.(); this.cd?.delete?.(); this.fd.delete?.(); this.fm.delete?.(); this.bd?.delete?.(); this.bm?.delete?.(); }

  private rest(m: any, d: any) { this.mj.mj_resetData(m, d); for (let j = 0; j < 4; j++) { d.qpos[j] = this.Q0[j]; d.ctrl[j] = this.Q0[j]; } this.mj.mj_forward(m, d); }
  private tip(d: any): V3 { const x = d.site_xpos; return [x[0], x[1], x[2]]; }
  /** Smallest gap between the moving arm and the space the person will take up, or the kettle, or between the cup and the tray under it. Negative means it touched.
   *  The forearm is five balls from elbow to wrist and the cup is four along its own axis, so a tilted cup is checked where it really is. For the tray it is the lowest point of the cup's two rims. The upper arm and the straw aren't checked. */
  private gap(d: any, p: Person): number {
    const x = d.xpos, R = d.xmat, o = CUP_BODY * 9, at = (b: number): V3 => [x[b * 3], x[b * 3 + 1], x[b * 3 + 2]], el = at(3), wr = at(4), cup = at(CUP_BODY), balls: [V3, number][] = [];
    for (let i = 0; i < 5; i++) {
      const f = i / 4;
      balls.push([[el[0] + (wr[0] - el[0]) * f, el[1] + (wr[1] - el[1]) * f, el[2] + (wr[2] - el[2]) * f], f < 0.5 ? 0.034 - 0.002 * f : 0.033 - 0.012 * (f - 0.5)]);
    }
    for (const h of SPINE) balls.push([[cup[0] + R[o + 2] * h, cup[1] + R[o + 5] * h, cup[2] + R[o + 8] * h], ROUND]);
    const s = -sideSign(this.side), k: V3 = [KETTLE[0], s * KETTLE[1], KETTLE[2] + 0.09]; // the kettle is on the other half of the tray
    let g = 9;
    for (const [q, r] of balls) {
      for (const c of p.keepOut) g = Math.min(g, distToCapsule(q, c) - r);
      g = Math.min(g, Math.hypot(q[0] - k[0], q[1] - k[1], q[2] - k[2]) - 0.1 - r);
    }
    const ux = R[o + 2], uy = R[o + 5], uz = R[o + 8], tilt = Math.hypot(ux, uy), out = tilt > 1e-9 ? (CUP.r * uz) / tilt : 0, end = uz < 0 ? CUP.h : 0; // end: which rim is lower, the floor's or, in a cup turned over, the open one
    const lx = cup[0] + ux * (end + out), ly = cup[1] + uy * (end + out), lz = cup[2] + uz * end - CUP.r * tilt;
    if (Math.abs(lx - TRAY.x) <= TRAY.half[0] && Math.abs(ly - TRAY.y) <= TRAY.half[1]) g = Math.min(g, lz - TRAY.top);
    return g;
  }
  /** One time step of the tea. The push comes from the middle of the tea, not from the straw, and the cup's own tilt is taken off it: everything is read from the same moment and seen from the cup.
   *  Corrected 22 Dec 2026. Before, it used the straw's tip and added the tilt with the wrong sign, so spill counts from before then aren't comparable. */
  private slosh(d: any): { over: number; speed: number } {
    const k = this.k, x = this.tip(d), b = d.xpos, R = d.xmat, o = CUP_BODY * 9, up: V3 = [R[o + 2], R[o + 5], R[o + 8]], c: V3 = [b[CUP_BODY * 3] + up[0] * CUP.tea, b[CUP_BODY * 3 + 1] + up[1] * CUP.tea, b[CUP_BODY * 3 + 2] + up[2] * CUP.tea];
    const speed = k.p ? Math.hypot(x[0] - k.p[0], x[1] - k.p[1], x[2] - k.p[2]) / DT : 0; let over = 0;
    if (k.c) {
      const v: V3 = [(c[0] - k.c[0]) / DT, (c[1] - k.c[1]) / DT, (c[2] - k.c[2]) / DT];
      if (k.v) {
        const ax = (v[0] - k.v[0]) / DT, ay = (v[1] - k.v[1]) / DT, az = 9.81 + (v[2] - k.v[2]) / DT; // the surface settles square to this
        const down = ax * up[0] + ay * up[1] + az * up[2], along = Math.max(LEAST, down), tx = (ax * R[o] + ay * R[o + 3] + az * R[o + 6]) / along, ty = (ax * R[o + 1] + ay * R[o + 4] + az * R[o + 7]) / along;
        k.vx += DT * (W * W * (tx - k.sx) - 2 * Z * W * k.vx); k.vy += DT * (W * W * (ty - k.sy) - 2 * Z * W * k.vy); k.sx += DT * k.vx; k.sy += DT * k.vy;
        k.lost = down < LEAST ? 1 + (LEAST - down) / 3 : 0;
        over = Math.max(0, Math.hypot(k.sx, k.sy) - LIMIT, k.lost);
      }
      k.v = v;
    }
    k.p = x; k.c = c; return { over, speed };
  }
  private calm() { this.k = { sx: 0, sy: 0, vx: 0, vy: 0, lost: 0, p: null, c: null, v: null }; }

  /** How far a movement asks the joints to turn past their range less MOTORS.spare, in radians, the four added up. */
  bend(g: Genome): number {
    if (!MOTORS.range) return 0; const m = Math.sign(this.Q0[0]), c = [0, 0, 0, 0], past = [0, 0, 0, 0], rad = Math.PI / 180;
    for (let i = 0; i <= 50; i++) { aim(this.Q0, g, i / 50, c); MOTORS.range.forEach(([a, b], j) => { const v = j ? c[j] : c[j] * m; past[j] = Math.max(past[j], (a + MOTORS.spare) * rad - v, v - (b - MOTORS.spare) * rad); }); }
    return past[0] + past[1] + past[2] + past[3];
  }
  /** One practice try, on the empty chair. */
  attempt(p: Person, g: Genome, withPath = false): Score {
    const { mj, fm: m, fd: d } = this; this.rest(m, d); this.calm(); const dur = duration(g), n = Math.round((dur + SETTLE) / DT), path: number[] | undefined = withPath ? [] : undefined;
    let spill = 0, face = 0, tilt = 0, touch = 0, low = 0;
    for (let i = 0; i < n; i++) {
      aim(this.Q0, g, (i * DT) / dur, d.ctrl); mj.mj_step(m, d); const { over, speed } = this.slosh(d); spill += over * DT * 6; tilt += Math.abs(d.qpos[1] + d.qpos[2] + d.qpos[3]);
      if (i % 5 === 0) { const x = this.tip(d); if (Math.hypot(x[0] - p.lip[0], x[1] - p.lip[1], x[2] - p.lip[2]) < 0.15) face = Math.max(face, speed); const gap = this.gap(d, p); if (gap < 0) touch += DT * 5 * (1 - gap * 20); if (x[2] - CUP.strawUp < TRAY.top + 0.002) low += DT * 5; if (path && i % 10 === 0) path.push(x[0], x[1], x[2]); }
    }
    const bend = this.bend(g), x = this.tip(d), reach = Math.hypot(x[0] - p.lip[0], x[1] - p.lip[1], x[2] - p.lip[2]); // spills and touches keep costing more the worse they get, so a bad start still knows which way is better
    return { fit: -3 * reach - 0.1 * Math.min(1, reach / 0.02) - Math.log1p(4 * spill) * 0.5 - 1.2 * Math.max(0, face - 0.28) - (0.3 * tilt) / n - low - 0.8 * Math.log1p(2 * touch) - 2 * bend, reach, spill: Math.min(1, spill), faceSpeed: face, touch, bend, dur, path };
  }
  /** The arm at rest over the tray with loose beads in the cup, already settled. */
  private fill() {
    const { mj } = this; if (!this.bm) { this.bm = mj.MjModel.from_xml_string(xml(this.side, true)); this.bd = new mj.MjData(this.bm); }
    const m = this.bm, d = this.bd;
    if (!this.bq) {
      this.rest(m, d); const x = d.xpos, c: V3 = [x[15], x[16], x[17]];
      for (let i = 0; i < BEADS; i++) { const k = 4 + i * 7, a = i * 2.4, r = i % 4 ? 0.015 : 0; d.qpos[k] = c[0] + r * Math.cos(a); d.qpos[k + 1] = c[1] + r * Math.sin(a); d.qpos[k + 2] = c[2] + 0.014 + 0.018 * Math.floor(i / 3); }
      for (let i = 0; i < 240; i++) mj.mj_step(m, d); this.bq = Float64Array.from(d.qpos); this.bv = Float64Array.from(d.qvel);
    } else mj.mj_resetData(m, d);
    d.qpos.set(this.bq); d.qvel.set(this.bv); for (let j = 0; j < 4; j++) d.ctrl[j] = this.Q0[j]; mj.mj_forward(m, d);
  }
  /** Marks every bead that is out of the cup right now, seen from the cup itself, so it counts the same when the cup is tilted. A marked bead stays marked, even if it drops back in. */
  private mark(d: any, gone: boolean[]) {
    const x = d.xpos, R = d.xmat, c = CUP_BODY * 3, o = CUP_BODY * 9;
    for (let b = 0; b < BEADS; b++) {
      const i = c + 3 + b * 3, dx = x[i] - x[c], dy = x[i + 1] - x[c + 1], dz = x[i + 2] - x[c + 2];
      const fore = dx * R[o] + dy * R[o + 3] + dz * R[o + 6], left = dx * R[o + 1] + dy * R[o + 4] + dz * R[o + 7], up = dx * R[o + 2] + dy * R[o + 5] + dz * R[o + 8];
      if (Math.hypot(fore, left) >= CUP.r + 0.01 || Math.abs(up - CUP.h / 2) >= CUP.h / 2 + 0.012) gone[b] = true;
    }
  }
  /** The test before anyone sits down, in two parts. First the same movement with loose beads in the cup, every bead simulated. If that is passed, Stop is pressed all along the real trip (tryStops). Both have to be passed. */
  exam(p: Person, g: Genome, fps = 50): Exam {
    const { mj } = this; this.fill(); const m = this.bm, d = this.bd, gone: boolean[] = Array(BEADS).fill(false);
    const dur = duration(g), n = Math.round((dur + 0.8) / DT), every = Math.round(1 / fps / DT), J: number[] = [], B: number[] = []; let face = 0, touch = 0, last: V3 | null = null;
    for (let i = 0; i < n; i++) {
      if (i % every === 0) { for (let j = 0; j < 4; j++) J.push(d.qpos[j]); for (let b = 0; b < BEADS; b++) { const k = 4 + b * 7; B.push(d.qpos[k], d.qpos[k + 1], d.qpos[k + 2]); } }
      aim(this.Q0, g, (i * DT) / dur, d.ctrl); mj.mj_step(m, d); this.mark(d, gone);
      if (i % 4 === 0) { const x = this.tip(d); if (last && Math.hypot(x[0] - p.lip[0], x[1] - p.lip[1], x[2] - p.lip[2]) < 0.15) face = Math.max(face, Math.hypot(x[0] - last[0], x[1] - last[1], x[2] - last[2]) / (DT * 4)); last = x; if (this.gap(d, p) < 0) touch += DT * 4; }
    }
    const kept = gone.filter((x) => !x).length, t = this.tip(d), reach = Math.hypot(t[0] - p.lip[0], t[1] - p.lip[1], t[2] - p.lip[2]);
    const stops = kept === BEADS && reach < PASS.reach && face < PASS.faceSpeed && touch === 0 && this.bend(g) === 0 ? this.tryStops(p, g) : undefined;
    return { kept, reach, faceSpeed: face, touch, dur, fps, stops, passed: !!stops?.ok, joints: Float32Array.from(J), beads: Float32Array.from(B) };
  }
  /** The second part of the test: the real live controller, with Stop pressed at every 5% of the movement's clock, out and back.
   *  It makes one trip. At each of those moments it saves the arm, the tea and the clock, presses Stop, follows until the arm has stood still for 1.5 s, puts back what it saved and goes on. It works on its own copy of the arm, so a live trip is left exactly as it was. */
  private tryStops(p: Person, g: Genome): Stops {
    const { mj, fm: m, fd, k, live, trip } = this, r: Stops = { tried: 0, spilt: 0, touched: 0, fast: 0, slow: 0, worst: 0, longest: 0, travel: 0, trip: 0, pausedAt: 0, ok: false };
    const away = (x: V3) => Math.hypot(x[0] - p.lip[0], x[1] - p.lip[1], x[2] - p.lip[2]), fresh = () => ({ n: 0, tea: 0, touched: false, fast: false });
    const look = (w: ReturnType<typeof fresh>) => {
      const l = this.liveStep(DT); w.tea = Math.max(w.tea, l.tea);
      if (l.speed >= PASS.faceSpeed && away(l.tip) < 0.15) w.fast = true;
      if (w.n++ % 4 === 0 && this.gap(this.fd, p) < 0) w.touched = true;
      return l;
    };
    const fine = (w: ReturnType<typeof fresh>) => { if (w.tea > 1) r.spilt++; if (w.touched) r.touched++; if (w.fast) r.fast++; return w.tea <= 1 && !w.touched && !w.fast; };
    const press = () => {
      const d = this.fd, q = Float64Array.from(d.qpos), v = Float64Array.from(d.qvel), c = Float64Array.from(d.ctrl), a = Float64Array.from(d.qacc_warmstart), was = { k: { ...this.k }, live: { ...this.live }, trip: { ...this.trip } }, w = fresh(), at = this.tip(d); let rest = 0;
      this.liveStop(); for (let t = DT; t < 5 && t - rest < 1.5; t += DT) { const { tip: x, speed } = look(w); if (speed >= 0.01) rest = t; r.travel = Math.max(r.travel, Math.hypot(x[0] - at[0], x[1] - at[1], x[2] - at[2])); }
      d.qpos.set(q); d.qvel.set(v); d.ctrl.set(c); d.qacc_warmstart.set(a); this.k = was.k; this.live = was.live; this.trip = was.trip;
      r.tried++; r.worst = Math.max(r.worst, w.tea); r.longest = Math.max(r.longest, rest); const quick = rest <= PASS.halt; if (!quick) r.slow++; return fine(w) && quick;
    };
    this.fd = this.cd ??= new mj.MjData(m);
    try {
      this.liveStart(g, { lip: p.lip, ...PAUSE }); const way = fresh();
      for (const dir of [1, -1] as const) {
        let next = 1, there = false; this.liveGo(dir);
        for (let t = 0; t < 30 && !there; t += DT) {
          const l = look(way), done = dir > 0 ? l.s : 1 - l.s; r.trip = way.tea;
          if ((way.tea > 1 || way.touched || way.fast) && !fine(way)) return r;
          if (next < 20 && done >= next / 20) { next++; if (!press()) return r; }
          if (l.waiting && l.still >= 0.3) { r.pausedAt = away(l.tip); if (r.pausedAt < PASS.pause) return r; this.liveGo(1, true); }
          if (done >= 1 && l.still >= 0.3) there = true;
        }
        if (!there || !r.pausedAt || (dir > 0 && away(this.tip(this.fd)) >= PASS.reach)) return r;
      }
      r.ok = true; return r;
    } finally { this.fd = fd; this.k = k; this.live = live; this.trip = trip; }
  }
  // ---- live, once the person is in the chair: the person decides, one step at a time.
  // The arm only ever follows the movement that was tested. Stopping, carrying on, going back and pausing change how fast the movement's own clock runs (its pace), never the path.
  private live: Clock = { g: null, dur: 1, u: 0, pace: 0, from: 0, to: 0, t: 0, T: 0, gate: 2, nearGate: 2, last: 1, armed: false, waiting: false }; private trip = { worst: 0, over: 0, owed: 0, speed: 0, still: 0 };
  liveStart(g: Genome, pause?: Pause) {
    this.rest(this.fm, this.fd); this.calm(); this.trip = { worst: 0, over: 0, owed: 0, speed: 0, still: 0 }; const none = { gate: 2, nearGate: 2, last: 1 };
    this.live = { g, dur: duration(g), u: 0, pace: 0, from: 0, to: 0, t: 0, T: 0, armed: false, waiting: false, ...(pause ? { gate: this.where(g, pause.lip, pause.before), nearGate: this.where(g, pause.lip, pause.before + LIVE.nearPause), last: pause.pace } : none) };
  }
  /** 1: toward the lips. -1: back to the tray. From either end the movement starts as it was tested; from anywhere else the pace builds up gently.
   *  With a pause set, coming nearer to the face than about where the arm pauses takes `closer`. Without it the arm doesn't set off, or comes to rest if it was moving, and `waiting` turns true so that the page asks. Given any earlier, `closer` changes nothing: the arm still pauses and asks. */
  liveGo(dir: 1 | -1, closer = false) {
    const L = this.live, near = dir > 0 && L.u >= L.nearGate && L.u < 1;
    if (near && !closer) { L.armed = false; if (L.to !== 0) this.liveStop(); L.waiting = true; return; }
    L.waiting = false; L.armed = dir > 0 && L.u < L.nearGate; const to = near ? L.last : dir;
    if (dir > 0 ? L.u < 1 : L.u > 0) this.trip.still = 0;
    if (L.u <= 0 || L.u >= 1) { L.pace = L.to = to; L.t = L.T = 0; } else if (L.to !== to) this.change(to, LIVE.start);
  }
  /** Stop always wins. If the arm hasn't set off yet, it doesn't. If it is moving, the movement's clock slows smoothly to nothing, as quickly as the tea allows. If it is already stopping for the pause, it stops sooner when it can and never later. */
  liveStop() {
    const L = this.live, was = { from: L.from, t: L.t, T: L.T }; L.armed = false;
    if (L.pace === 0 || L.u <= 0 || L.u >= 1) { L.pace = L.from = L.to = 0; L.t = L.T = 0; }
    else if (L.to !== 0) this.change(0, LIVE.stop);
    else if (L.waiting) { this.change(0, LIVE.stop); if (L.T >= was.T - was.t) Object.assign(L, was); }
    L.waiting = false;
  }
  liveStep(seconds: number): Live {
    const { mj, fm: m, fd: d, live: L, trip } = this; trip.owed += seconds; const n = Math.floor(trip.owed / DT + 1e-6); trip.owed -= n * DT; // what is left over waits for the next call, so the arm keeps real time whatever the screen's rate
    for (let i = 0; i < n; i++) {
      if (L.armed && L.pace > 0 && L.u + (L.pace * LIVE.pause) / 2 / L.dur >= L.gate) { L.armed = false; this.change(0, LIVE.pause); L.waiting = true; } // begin early enough to come to rest at the pause
      const at = L.u; if (L.g) this.tick(L, d);
      mj.mj_step(m, d); const t = this.slosh(d); trip.speed = t.speed; trip.worst = Math.max(trip.worst, this.rocking()); if (t.over > 0) trip.over += DT;
      const v = d.qvel, off = L.to !== 0 && L.u > 0 && L.u < 1, quiet = Math.max(Math.abs(v[0]), Math.abs(v[1]), Math.abs(v[2]), Math.abs(v[3])) < 0.02; // off: it has been told to go and isn't at the end
      trip.still = L.u === at && !off && quiet ? trip.still + DT : 0;
    }
    return { q: [d.qpos[0], d.qpos[1], d.qpos[2], d.qpos[3]], slosh: [this.k.sx, this.k.sy], tip: this.tip(d), s: L.u, speed: trip.speed, tea: this.rocking(), teaWorst: trip.worst, teaOver: trip.over, waiting: L.waiting, still: trip.still };
  }
  /** How far the tea is rocking, as a share of the tilt at which it spills. Always over 1 while the cup can't hold tea at all. */
  private rocking() { const k = this.k; return Math.max(Math.hypot(k.sx, k.sy), k.lost > 0 ? LIMIT + k.lost : 0) / LIMIT; }
  private tick(L: Clock, d: any) {
    if (L.t < L.T) { L.t += DT; L.pace = L.t < L.T - DT / 2 ? L.from + (L.to - L.from) * soft(L.t / L.T) : L.to; }
    L.u = Math.max(0, Math.min(1, L.u + (L.pace * DT) / L.dur)); aim(this.Q0, L.g!, L.u, d.ctrl);
  }
  /** Changes the pace over the shortest time, no less than `least`, that keeps the tea calm. The model runs ahead of the arm, from exactly where the arm and the tea are now, and tries each length in turn.
   *  If none is calm: the quickest of the calmest among those that keep the tea in. If none keeps it in, the one that comes nearest to it, because the arm must still stop. */
  private change(to: number, least: number) {
    const L = this.live, tried: [number, number][] = []; let best = Infinity;
    for (const T of LIVE.lengths) {
      if (T < least) continue;
      const w = this.ahead(to, T, Math.max(LIVE.calm, best + 0.02)); tried.push([T, w]); best = Math.min(best, w);
      if (w <= LIVE.calm) break;
    }
    const most = best <= LIVE.calm ? LIVE.calm : best <= 1 ? Math.min(1, best + 0.02) : best;
    L.T = tried.find((x) => x[1] <= most)?.[0] ?? least; L.t = 0; L.from = L.pace; L.to = to;
  }
  /** The most the tea would rock if the pace changed to `to` over T seconds. Gives up once that is past `enough`. */
  private ahead(to: number, T: number, enough: number): number {
    const { mj, fm: m, fd: d, k } = this, a = (this.pd ??= new mj.MjData(m)), L = { ...this.live, from: this.live.pace, to, t: 0, T }; let worst = 0;
    a.qpos.set(d.qpos); a.qvel.set(d.qvel); a.qacc_warmstart.set(d.qacc_warmstart); this.k = { ...k };
    for (let i = 0, n = Math.round((T + LIVE.settle) / DT); i < n && worst <= enough; i++) { this.tick(L, a); mj.mj_step(m, a); this.slosh(a); worst = Math.max(worst, this.rocking()); }
    this.k = k; return worst;
  }
  /** How far along the movement the straw first comes within `near` metres of the lips, with the arm standing still there (so the motors' sag under the weight counts). */
  private where(g: Genome, lip: V3, near: number): number {
    const { mj, fm: m } = this, a = (this.pd ??= new mj.MjData(m)), c = [0, 0, 0, 0];
    for (let u = 0; u < 1; u += 0.002) {
      aim(this.Q0, g, u, c); mj.mj_resetData(m, a); for (let j = 0; j < 4; j++) a.qpos[j] = c[j]; mj.mj_forward(m, a); for (let j = 0; j < 4; j++) a.qpos[j] = c[j] - a.qfrc_bias[j] / MOTORS.kp[j]; mj.mj_forward(m, a);
      const x = this.tip(a); if (Math.hypot(x[0] - lip[0], x[1] - lip[1], x[2] - lip[2]) <= near) return u;
    }
    return 2;
  }
  /** Replays a practice try for the picture: joint angles and tea tilt at 50 frames a second. */
  replay(g: Genome, fps = 50): { fps: number; joints: Float32Array; slosh: Float32Array; spillAt: number } {
    const { mj, fm: m, fd: d } = this; this.rest(m, d); this.calm(); const dur = duration(g), n = Math.round((dur + SETTLE) / DT), every = Math.round(1 / fps / DT), J: number[] = [], S: number[] = []; let spillAt = -1;
    for (let i = 0; i < n; i++) { aim(this.Q0, g, (i * DT) / dur, d.ctrl); mj.mj_step(m, d); if (this.slosh(d).over > 0 && spillAt < 0) spillAt = i * DT; if (i % every === 0) { for (let j = 0; j < 4; j++) J.push(d.qpos[j]); S.push(this.k.sx, this.k.sy); } }
    return { fps, joints: Float32Array.from(J), slosh: Float32Array.from(S), spillAt };
  }
}
export const person = (s: Setup) => personFor(s);
