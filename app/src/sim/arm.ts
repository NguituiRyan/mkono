// The arm in MuJoCo, plus everything that judges a movement. Runs in a worker in the app and in plain Node for the tests.
import { ARM, BEADS, CUP, DT, KETTLE, PASS, TRAY, distToCapsule, personFor, sideSign } from './world.ts';
import type { Person, Setup, Side, V3 } from './world.ts';

/* eslint-disable @typescript-eslint/no-explicit-any */
export const N = 9; // numbers the search may change: 4 joint bends midway, 4 at the end, 1 for how long to take
export type Genome = number[];
export interface Score { fit: number; reach: number; spill: number; faceSpeed: number; touch: number; dur: number; path?: number[] }
export interface Exam { kept: number; reach: number; faceSpeed: number; touch: number; passed: boolean; dur: number; fps: number; joints: Float32Array; beads: Float32Array }
export interface Live { q: number[]; slosh: [number, number]; tip: V3; s: number; speed: number }

const cupX = ARM.cup, straw = (s: number): V3 => [CUP.strawOut * Math.cos(1), -s * CUP.strawOut * Math.sin(1), CUP.strawUp]; // straw leans back toward the person
export const strawTipLocal = (side: Side) => straw(sideSign(side));

function xml(side: Side, beads: boolean) {
  const s = sideSign(side), n = 10, w = (CUP.r * Math.tan(Math.PI / n) + 0.002).toFixed(4);
  let wall = '', loose = '';
  if (beads) {
    for (let i = 0; i < n; i++) { const a = (2 * Math.PI * i) / n; wall += `<geom type="box" size=".003 ${w} ${CUP.h / 2}" pos="${CUP.r * Math.cos(a)} ${CUP.r * Math.sin(a)} ${CUP.h / 2}" euler="0 0 ${(a * 180) / Math.PI}" mass=".006"/>`; }
    for (let i = 0; i < BEADS; i++) loose += `<body pos="0 0 ${2 + i * 0.05}"><freejoint/><geom type="sphere" size=".0085" mass=".005" condim="3" friction=".3 .005 .0001" contype="2" conaffinity="3"/></body>`;
  }
  const off = 'contype="0" conaffinity="0"';
  return `<mujoco><compiler angle="degree"/><option timestep="${DT}" iterations="5" ls_iterations="5" integrator="implicitfast"/>
<default><joint armature=".01" damping=".3"/><geom contype="1" conaffinity="2" solref=".01 1"/></default><worldbody>
<geom type="box" size="${TRAY.half[0]} ${TRAY.half[1]} .01" pos="${TRAY.x} ${TRAY.y} ${TRAY.top - 0.01}"/><geom type="plane" size="5 5 .1"/>
<body pos="${ARM.x} ${s * ARM.y} ${ARM.z}"><joint name="yaw" axis="0 0 1"/><geom type="cylinder" size=".05 .015" mass=".4" ${off}/>
<body pos="0 0 ${ARM.shoulder}"><joint name="sh" axis="0 1 0"/><geom type="capsule" fromto="0 0 0 0 0 ${ARM.upper}" size=".03" mass=".35" ${off}/>
<body pos="0 0 ${ARM.upper}"><joint name="el" axis="0 1 0"/><geom type="capsule" fromto="0 0 0 0 0 ${ARM.fore}" size=".025" mass=".25" ${off}/>
<body pos="0 0 ${ARM.fore}"><joint name="wr" axis="0 1 0"/><geom type="capsule" fromto="0 0 0 .05 0 0" size=".014" mass=".08" ${off}/>
<body pos="${cupX} 0 ${-ARM.cupDrop}"><geom type="cylinder" size="${CUP.r} .003" mass="${beads ? 0.03 : 0.16}" ${beads ? '' : off}/>${wall}<site name="straw" pos="${straw(s).join(' ')}"/></body></body></body></body></body>${loose}</worldbody>
<actuator><position joint="yaw" kp="60" kv="5" forcerange="-12 12"/><position joint="sh" kp="90" kv="7" forcerange="-15 15"/><position joint="el" kp="60" kv="5" forcerange="-10 10"/><position joint="wr" kp="20" kv="1.5" forcerange="-5 5"/></actuator></mujoco>`;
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
const W = 23, Z = 0.12, LIMIT = Math.tan((26 * Math.PI) / 180); // tea as a small pendulum: how fast it rocks, how soon it settles, the tilt at which it spills

export class ArmSim {
  readonly Q0: number[]; private fm: any; private fd: any; private bm: any; private bd: any; private bq?: Float64Array; private bv?: Float64Array;
  private k = { sx: 0, sy: 0, vx: 0, vy: 0, p: null as V3 | null, v: null as V3 | null };
  readonly mj: any; readonly side: Side;
  constructor(mj: any, side: Side) { this.mj = mj; this.side = side; this.Q0 = restPose(side); this.fm = mj.MjModel.from_xml_string(xml(side, false)); this.fd = new mj.MjData(this.fm); }
  free() { this.fd.delete?.(); this.fm.delete?.(); this.bd?.delete?.(); this.bm?.delete?.(); }

  private rest(m: any, d: any) { this.mj.mj_resetData(m, d); for (let j = 0; j < 4; j++) { d.qpos[j] = this.Q0[j]; d.ctrl[j] = this.Q0[j]; } this.mj.mj_forward(m, d); }
  private tip(d: any): V3 { const x = d.site_xpos; return [x[0], x[1], x[2]]; }
  /** Smallest gap between the moving arm and the space the person will take up. Negative means it touched them. */
  private gap(d: any, p: Person): number {
    const x = d.xpos, at = (b: number): V3 => [x[b * 3], x[b * 3 + 1], x[b * 3 + 2]], el = at(3), wr = at(4), cup = at(5), mid: V3 = [(el[0] + wr[0]) / 2, (el[1] + wr[1]) / 2, (el[2] + wr[2]) / 2];
    cup[2] += CUP.h / 2; let g = 9;
    for (const c of p.keepOut) g = Math.min(g, distToCapsule(el, c) - 0.034, distToCapsule(mid, c) - 0.033, distToCapsule(wr, c) - 0.027, distToCapsule(cup, c) - 0.044);
    const s = -sideSign(this.side), k: V3 = [KETTLE[0], s * KETTLE[1], KETTLE[2] + 0.09]; // the kettle is on the other half of the tray
    for (const [q, r] of [[el, 0.034], [mid, 0.033], [wr, 0.027], [cup, 0.044]] as [V3, number][]) g = Math.min(g, Math.hypot(q[0] - k[0], q[1] - k[1], q[2] - k[2]) - 0.1 - r);
    return g;
  }
  private slosh(d: any): { over: number; speed: number } { // one time step of the tea
    const k = this.k, x = this.tip(d), q = d.qpos; let over = 0, speed = 0;
    if (k.p) {
      const v: V3 = [(x[0] - k.p[0]) / DT, (x[1] - k.p[1]) / DT, (x[2] - k.p[2]) / DT]; speed = Math.hypot(...v);
      if (k.v) {
        const ax = (v[0] - k.v[0]) / DT, ay = (v[1] - k.v[1]) / DT, gz = Math.max(2, 9.81 + (v[2] - k.v[2]) / DT), yaw = q[0], tilt = Math.max(-1.2, Math.min(1.2, q[1] + q[2] + q[3]));
        const tx = (ax * Math.cos(yaw) + ay * Math.sin(yaw)) / gz + Math.tan(tilt), ty = (-ax * Math.sin(yaw) + ay * Math.cos(yaw)) / gz;
        k.vx += DT * (W * W * (tx - k.sx) - 2 * Z * W * k.vx); k.vy += DT * (W * W * (ty - k.sy) - 2 * Z * W * k.vy); k.sx += DT * k.vx; k.sy += DT * k.vy;
        over = Math.max(0, Math.hypot(k.sx, k.sy) - LIMIT);
      }
      k.v = v;
    }
    k.p = x; return { over, speed };
  }
  private calm() { this.k = { sx: 0, sy: 0, vx: 0, vy: 0, p: null, v: null }; }

  /** One practice try, on the empty chair. */
  attempt(p: Person, g: Genome, withPath = false): Score {
    const { mj, fm: m, fd: d } = this; this.rest(m, d); this.calm(); const dur = duration(g), n = Math.round((dur + 0.5) / DT), path: number[] | undefined = withPath ? [] : undefined;
    let spill = 0, face = 0, tilt = 0, touch = 0, low = 0;
    for (let i = 0; i < n; i++) {
      aim(this.Q0, g, (i * DT) / dur, d.ctrl); mj.mj_step(m, d); const { over, speed } = this.slosh(d); spill += over * DT * 6; tilt += Math.abs(d.qpos[1] + d.qpos[2] + d.qpos[3]);
      if (i % 5 === 0) { const x = this.tip(d); if (Math.hypot(x[0] - p.lip[0], x[1] - p.lip[1], x[2] - p.lip[2]) < 0.15) face = Math.max(face, speed); const gap = this.gap(d, p); if (gap < 0) touch += DT * 5 * (1 - gap * 20); if (x[2] - CUP.strawUp < TRAY.top + 0.002) low += DT * 5; if (path && i % 10 === 0) path.push(x[0], x[1], x[2]); }
    }
    const x = this.tip(d), reach = Math.hypot(x[0] - p.lip[0], x[1] - p.lip[1], x[2] - p.lip[2]); // spills and touches keep costing more the worse they get, so a bad start still knows which way is better
    return { fit: -3 * reach - 0.1 * Math.min(1, reach / 0.02) - Math.log1p(4 * spill) * 0.5 - 1.2 * Math.max(0, face - 0.28) - (0.3 * tilt) / n - low - 0.8 * Math.log1p(2 * touch), reach, spill: Math.min(1, spill), faceSpeed: face, touch, dur, path };
  }
  /** The test before anyone sits down: the same movement with loose beads in the cup, every bead simulated. */
  exam(p: Person, g: Genome, fps = 50): Exam {
    const { mj } = this; if (!this.bm) { this.bm = mj.MjModel.from_xml_string(xml(this.side, true)); this.bd = new mj.MjData(this.bm); }
    const m = this.bm, d = this.bd;
    if (!this.bq) {
      this.rest(m, d); const x = d.xpos, c: V3 = [x[15], x[16], x[17]];
      for (let i = 0; i < BEADS; i++) { const k = 4 + i * 7, a = i * 2.4, r = i % 4 ? 0.015 : 0; d.qpos[k] = c[0] + r * Math.cos(a); d.qpos[k + 1] = c[1] + r * Math.sin(a); d.qpos[k + 2] = c[2] + 0.014 + 0.018 * Math.floor(i / 3); }
      for (let i = 0; i < 240; i++) mj.mj_step(m, d); this.bq = Float64Array.from(d.qpos); this.bv = Float64Array.from(d.qvel);
    } else mj.mj_resetData(m, d);
    d.qpos.set(this.bq); d.qvel.set(this.bv); for (let j = 0; j < 4; j++) d.ctrl[j] = this.Q0[j]; mj.mj_forward(m, d);
    const dur = duration(g), n = Math.round((dur + 0.8) / DT), every = Math.round(1 / fps / DT), J: number[] = [], B: number[] = []; let face = 0, touch = 0, last: V3 | null = null;
    for (let i = 0; i < n; i++) {
      if (i % every === 0) { for (let j = 0; j < 4; j++) J.push(d.qpos[j]); for (let b = 0; b < BEADS; b++) { const k = 4 + b * 7; B.push(d.qpos[k], d.qpos[k + 1], d.qpos[k + 2]); } }
      aim(this.Q0, g, (i * DT) / dur, d.ctrl); mj.mj_step(m, d);
      if (i % 4 === 0) { const x = this.tip(d); if (last && Math.hypot(x[0] - p.lip[0], x[1] - p.lip[1], x[2] - p.lip[2]) < 0.15) face = Math.max(face, Math.hypot(x[0] - last[0], x[1] - last[1], x[2] - last[2]) / (DT * 4)); last = x; if (this.gap(d, p) < 0) touch += DT * 4; }
    }
    const x = d.xpos, c: V3 = [x[15], x[16], x[17]]; let kept = 0;
    for (let b = 0; b < BEADS; b++) { const k = 4 + b * 7; if (Math.hypot(d.qpos[k] - c[0], d.qpos[k + 1] - c[1]) < CUP.r + 0.01 && Math.abs(d.qpos[k + 2] - c[2] - CUP.h / 2) < CUP.h / 2 + 0.012) kept++; }
    const t = this.tip(d), reach = Math.hypot(t[0] - p.lip[0], t[1] - p.lip[1], t[2] - p.lip[2]);
    return { kept, reach, faceSpeed: face, touch, dur, fps, passed: kept === BEADS && reach < PASS.reach && face < PASS.faceSpeed && touch === 0, joints: Float32Array.from(J), beads: Float32Array.from(B) };
  }
  // ---- live, once the person is in the chair: the person decides, one step at a time
  private live = { g: null as Genome | null, u: 0, dir: 0, hold: false };
  liveStart(g: Genome) { this.rest(this.fm, this.fd); this.calm(); this.live = { g, u: 0, dir: 0, hold: false }; }
  liveGo(dir: 1 | -1) { this.live.dir = dir; this.live.hold = false; }
  /** Stop: every joint is told to stay where it is right now. */
  liveStop() { this.live.hold = true; for (let j = 0; j < 4; j++) this.fd.ctrl[j] = this.fd.qpos[j]; }
  liveStep(seconds: number): Live {
    const { mj, fm: m, fd: d, live: L } = this; let speed = 0;
    for (let i = 0, n = Math.max(1, Math.round(seconds / DT)); i < n; i++) {
      if (L.g && !L.hold) { L.u = Math.max(0, Math.min(1, L.u + (L.dir * DT) / duration(L.g))); aim(this.Q0, L.g, L.u, d.ctrl); }
      mj.mj_step(m, d); speed = this.slosh(d).speed;
    }
    return { q: [d.qpos[0], d.qpos[1], d.qpos[2], d.qpos[3]], slosh: [this.k.sx, this.k.sy], tip: this.tip(d), s: L.u, speed };
  }
  /** Replays a practice try for the picture: joint angles and tea tilt at 50 frames a second. */
  replay(g: Genome, fps = 50): { fps: number; joints: Float32Array; slosh: Float32Array; spillAt: number } {
    const { mj, fm: m, fd: d } = this; this.rest(m, d); this.calm(); const dur = duration(g), n = Math.round((dur + 0.4) / DT), every = Math.round(1 / fps / DT), J: number[] = [], S: number[] = []; let spillAt = -1;
    for (let i = 0; i < n; i++) { aim(this.Q0, g, (i * DT) / dur, d.ctrl); mj.mj_step(m, d); if (this.slosh(d).over > 0 && spillAt < 0) spillAt = i * DT; if (i % every === 0) { for (let j = 0; j < 4; j++) J.push(d.qpos[j]); S.push(this.k.sx, this.k.sy); } }
    return { fps, joints: Float32Array.from(J), slosh: Float32Array.from(S), spillAt };
  }
}
export const person = (s: Setup) => personFor(s);
