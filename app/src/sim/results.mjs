// Every number in RESULTS.md. From app/:  node src/sim/results.mjs              does whatever is still missing, then writes RESULTS.md
//                                         node src/sim/results.mjs --fresh      forgets what it measured before and starts again. Do this after a change to this script.
//                                         node src/sim/results.mjs --for 50     starts nothing new after 50 seconds; run it again to carry on
//                                         node src/sim/results.mjs --only film  one part and nothing else (film, versus, learn, limits, stops, again, trip, stopbeads, load, slump, push, stretch)
// What it has measured so far is kept in app/node_modules/.cache/mkono-results.json, and forgotten by itself when arm.ts, search.ts or world.ts change, so numbers from two versions never mix. No randomness beyond the seeds written here.
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import load from '@mujoco/mujoco';
import { ArmSim, LIVE, SETTLE, aim, duration, person } from './arm.ts';
import { Search } from './search.ts';
import { BEADS, CUP, DT, MOTORS, PASS, PAUSE, TEA } from './world.ts';

const args = process.argv.slice(2), budget = args.includes('--for') ? +args[args.indexOf('--for') + 1] : Infinity, only = args.includes('--only') ? args[args.indexOf('--only') + 1] : '', T0 = performance.now();
const DIR = new URL('../../node_modules/.cache/', import.meta.url), FILE = new URL('mkono-results.json', DIR); mkdirSync(DIR, { recursive: true }); if (args.includes('--fresh')) rmSync(FILE, { force: true });
const CODE = createHash('sha256').update(['arm.ts', 'search.ts', 'world.ts'].map((f) => readFileSync(new URL(f, import.meta.url), 'utf8')).join('\n')).digest('hex');
let got = existsSync(FILE) ? JSON.parse(readFileSync(FILE, 'utf8')) : { code: CODE };
if (got.code !== CODE) { console.log('The robot has changed since the last measurements, so they are forgotten and everything starts again.'); got = { code: CODE }; }
const secs = () => (performance.now() - T0) / 1000;
const mj0 = await load(), spy = Object.create(mj0), peak = { nm: [0, 0, 0, 0], beads: [0, 0, 0, 0], lo: [9, 9, 9, 9], hi: [-9, -9, -9, -9] }; // the same physics, with the motors and joints watched
spy.mj_step = (m, d) => { mj0.mj_step(m, d); if (d === sims.right?.pd || d === sims.left?.pd) { plan.now++; return; } /* the arm only thinking ahead */ const f = d.actuator_force, q = d.qpos, t = m.nq > 4 ? peak.beads : peak.nm; for (let j = 0; j < 4; j++) { t[j] = Math.max(t[j], Math.abs(f[j])); peak.lo[j] = Math.min(peak.lo[j], q[j]); peak.hi[j] = Math.max(peak.hi[j], q[j]); } };
const clearPeak = () => { peak.nm.fill(0); peak.beads.fill(0); peak.lo.fill(9); peak.hi.fill(-9); }, sims = {}, simFor = (side) => (sims[side] ??= timed(new ArmSim(spy, side)));
const plan = { now: 0, ms: 0, steps: 0 }; // now: steps the arm has thought ahead so far. ms, steps: the longest it took to plan one change of pace since these were last set to 0
function timed(sim) { sim.change = (to, least) => { const t = performance.now(), n = plan.now; ArmSim.prototype.change.call(sim, to, least); plan.ms = Math.max(plan.ms, performance.now() - t); plan.steps = Math.max(plan.steps, plan.now - n); }; return sim; }
const good = (x) => x.reach < PASS.reach * 0.8 && x.spill === 0 && x.touch === 0 && !x.bend && x.faceSpeed < PASS.faceSpeed * 0.9, far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
function part(name, make) { if (got[name] !== undefined || (only && !name.startsWith(only))) return; if (secs() > budget) { console.log(`time is up after ${secs().toFixed(0)} s, next: ${name}. Run it again to carry on.`); process.exit(0); } const t = secs(); got[name] = make(); writeFileSync(FILE, JSON.stringify(got)); console.log(`${name} done in ${(secs() - t).toFixed(1)} s`); }

// ---- learning: the app's own strategy. Three searches side by side, a fresh start after 60 rounds, first to pass the test wins: the beads, then the Stop check.
const SETUPS = [['shosho', 0, 0, 'right'], ['baraka', 0.06, 8, 'right'], ['shosho', 0.08, -8, 'left'], ['baraka', 0, 0, 'left'], ['shosho', 0.03, 8, 'right'], ['baraka', 0.08, -8, 'right'], ['shosho', 0, 0, 'left'], ['baraka', 0.06, 8, 'left']].map(([who, seat, lean, side], i) => ({ who, seat, lean, side, seed: i * 1013 + 5 }));
function learn(setup, first, step, cap, each) {
  const sim = simFor(setup.side), p = person(setup), isl = [0, 1, 2].map((k) => ({ seed: first + k * step, n: 0, s: new Search(first + k * step) })); let tries = 0; const failed = { beads: 0, stops: 0 }; clearPeak();
  while (tries < cap) for (const I of isl) {
    if (I.s.generation >= 60) I.s = new Search(I.seed + ++I.n * 7001); const g = I.s.ask(), r = g.map((x) => sim.attempt(p, x, !!each)); I.s.tell(r.map((x) => x.fit)); tries += 16; each?.(r, g); const b = r.reduce((a, x, j) => (x.fit > r[a].fit ? j : a), 0);
    if (good(r[b])) { const e = sim.exam(p, g[b], 60); if (e.passed) return { passed: true, g: g[b], tries, failed, kept: e.kept, reach: e.reach, faceSpeed: e.faceSpeed, dur: e.dur, stops: e.stops, peak: structuredClone(peak) }; failed[e.stops ? 'stops' : 'beads']++; }
  }
  return { passed: false, tries, failed, peak: structuredClone(peak) };
}
const FILMED = { who: 'shosho', seat: 0, lean: 0, side: 'right' }, spread = (a, n) => (a.length <= n ? a : Array.from({ length: n }, (_, i) => a[Math.floor(((i + 0.5) * a.length) / n)]));
/** The film's practice run: seed 4242, the same strategy as film/record.mjs. sample: 30 tries that spilt by the estimate and 30 that didn't, spread evenly over the run, for the next part. */
part('film', () => {
  const h = createHash('sha256'), all = []; let spilt = 0, touched = 0;
  const l = learn(FILMED, 4242, 9176, 9600, (r, g) => r.forEach((q, i) => { h.update(Buffer.from(Float64Array.of(q.fit, q.reach, q.spill, q.faceSpeed, q.touch, q.dur, ...q.path).buffer)); if (q.spill > 0) spilt++; if (q.touch > 0) touched++; all.push({ g: Array.from(g[i]), spilt: q.spill > 0 }); }));
  return { ...l, spilt, touched, fingerprint: h.digest('hex'), sample: [true, false].flatMap((k) => spread(all.filter((x) => x.spilt === k), 30)) };
});
/** Is the tea estimate any good? The same practice tries again, once with the estimate and once with loose beads, for as long as the practice watches them. */
if (got.film) part('versus', () => got.film.sample.map(({ g, spilt }) => {
  const sim = simFor('right'), d = sim.fd, dur = duration(g), ctrl = Array.from({ length: Math.round((dur + SETTLE) / DT) }, (_, i) => { const c = [0, 0, 0, 0]; aim(sim.Q0, g, (i * DT) / dur, c); return c; }); let tea = 0;
  sim.rest(sim.fm, d); sim.calm(); for (const c of ctrl) { for (let j = 0; j < 4; j++) d.ctrl[j] = c[j]; mj0.mj_step(sim.fm, d); sim.slosh(d); tea = Math.max(tea, sim.rocking()); }
  if ((tea > 1) !== spilt) throw new Error('this try rocks differently than it did in practice'); return { spilt, tea, kept: beads({ setup: FILMED }, ctrl) };
}));
SETUPS.forEach((s, i) => part(`learn${i}`, () => learn(s, s.seed, 77, 7200)));
/** The most the motors and joints were ever asked for: every try of these nine practice runs, wild ones included, and every bead test and Stop check. Right-arm degrees. */
part('limits', () => {
  const runs = [['right', got.film], ...SETUPS.map((s, i) => [s.side, got[`learn${i}`]])].map(([side, r]) => ({ ...r.peak, lo: r.peak.lo.map((v, j) => (j === 0 && side === 'left' ? -r.peak.hi[0] : v)), hi: r.peak.hi.map((v, j) => (j === 0 && side === 'left' ? -r.peak.lo[0] : v)) })), most = (k) => [0, 1, 2, 3].map((j) => Math.max(...runs.map((r) => r[k][j]))), deg = (v) => (v * 180) / Math.PI;
  const r = { practice: most('nm'), beads: most('beads'), lo: [0, 1, 2, 3].map((j) => deg(Math.min(...runs.map((x) => x.lo[j])))), hi: most('hi').map(deg) }; console.log('asked of the motors, Nm:', r.practice, 'with beads:', r.beads, 'joints, degrees:', r.lo, r.hi, 'limits now:', MOTORS); return r;
});
const MOVES = () => [{ name: 'film', setup: FILMED, ...got.film }, ...SETUPS.map((setup, i) => ({ name: `${i + 1}`, setup, ...got[`learn${i}`] }))].filter((m) => m.passed && m.g);

// ---- the live arm
const live = (m, plan, end, pause, each) => { // plan: [[seconds, 'go' | 'back' | 'stop' | 'freeze']], where 'freeze' is the old stop: every joint told to stay where it is
  const sim = simFor(m.setup.side), n = Math.round(end / DT); sim.liveStart(m.g, pause); let k = 0;
  for (let i = 0; i < n; i++) {
    while (k < plan.length && i >= Math.round(plan[k][0] / DT)) { const a = plan[k++][1]; if (a === 'freeze') { sim.live.g = null; for (let j = 0; j < 4; j++) sim.fd.ctrl[j] = sim.fd.qpos[j]; } else if (a === 'stop') sim.liveStop(); else if (sim.live.g) sim.liveGo(a === 'go' ? 1 : -1); else { sim.live.g = m.g; const L = sim.live; L.pace = L.to = a === 'go' ? 1 : -1; L.t = L.T = 0; } } // after a freeze the old arm jumped straight back to full pace
    const s = sim.liveStep(DT); if (each(s, (i + 1) * DT, sim) === false) break;
  }
};
const nearest = (x, line) => line.reduce((a, y) => Math.min(a, far(x, y)), 9);
/** Stops during one learned movement: every 5% of the way out and of the way back, old stop and new stop at the same moments. */
function stops(m) {
  const p = person(m.setup), out = m.dur + 0.6, line = [], rows = []; live(m, [[0, 'go'], [out, 'back']], 2 * out, undefined, (s) => { line.push(s.tip); });
  for (const way of ['out', 'back']) for (let f = 0.1; f < 0.96; f += 0.05) for (const kind of ['freeze', 'stop']) {
    const press = (way === 'out' ? 0 : out) + f * m.dur, r = { way, f: +f.toFixed(2), kind, tea: 0, before: 0, rest: 0, travel: 0, off: 0, gap: 9, face: 0 }; let at = null, i = 0, prev = null; plan.ms = plan.steps = 0;
    live(m, [[0, 'go'], ...(way === 'back' ? [[out, 'back']] : []), [press, kind]], press + 1.6, undefined, (s, t, sim) => {
      if (t <= press + DT / 2) { r.before = s.teaWorst; prev = s; return; } if (!at) { at = prev.tip; r.speed = prev.speed; r.lips = far(at, p.lip); }
      r.tea = Math.max(r.tea, s.tea); r.travel = Math.max(r.travel, far(s.tip, at)); if (s.speed >= 0.01) r.rest = t - press; if (far(s.tip, p.lip) < 0.15) r.face = Math.max(r.face, s.speed); if (i++ % 4 === 0) { r.off = Math.max(r.off, nearest(s.tip, line)); r.gap = Math.min(r.gap, sim.gap(sim.fd, p)); }
    }); r.ms = plan.ms; r.steps = plan.steps; rows.push(r);
  }
  return rows;
}
for (const m of MOVES()) part(`stops:${m.name}`, () => stops(m));

// ---- going on after a stop, and pressing again before the arm has settled
function again(m) {
  const out = m.dur + 0.6, rows = [];
  for (const way of ['out', 'back']) for (const f of [0.3, 0.45, 0.6, 0.75]) for (const after of [1.5, 0.15]) for (const next of ['go', 'back']) for (const kind of ['freeze', 'stop']) {
    const press = (way === 'out' ? 0 : out) + f * m.dur, r = { way, f, after, next, kind, tea: 0 }; plan.ms = plan.steps = 0;
    live(m, [[0, 'go'], ...(way === 'back' ? [[out, 'back']] : []), [press, kind], [press + after, next], ...(after < 1 ? [[press + 2 * after, kind]] : [])], press + after + 1.2, undefined, (s, t) => { if (t <= press + (after < 1 ? 0 : after) + DT / 2) return; r.tea = Math.max(r.tea, s.tea); });
    r.ms = plan.ms; r.steps = plan.steps; rows.push(r);
  }
  return rows;
}
for (const m of MOVES()) part(`again:${m.name}`, () => again(m));

// ---- the whole trip, there and back, with nobody pressing anything, and the same trip with the pause before the face
/** The same joint targets again, with 14 loose beads in the cup instead of the tea estimate, counted as the bead test counts them. Returns how many never left the cup. */
function beads(m, ctrl) {
  const sim = simFor(m.setup.side), gone = Array(BEADS).fill(false); sim.fill();
  for (const c of ctrl) { for (let j = 0; j < 4; j++) sim.bd.ctrl[j] = c[j]; mj0.mj_step(sim.bm, sim.bd); sim.mark(sim.bd, gone); }
  return gone.filter((x) => !x).length;
}
function trip(m, paused) {
  const p = person(m.setup), sim = simFor(m.setup.side), ctrl = [], r = { out: 0, back: 0, face: 0, gap: 9, pausedAt: null, time: 0, reach: 9, kept: 0, worst: 9 }; clearPeak(); sim.liveStart(m.g, paused ? { lip: p.lip, ...PAUSE } : undefined); sim.liveGo(1); let home = false, s;
  for (let i = 0; i < 30 / DT; i++) {
    s = sim.liveStep(DT); ctrl.push([0, 1, 2, 3].map((j) => sim.fd.ctrl[j])); const l = far(s.tip, p.lip); if (!home) { r.out = Math.max(r.out, s.tea); if (l < 0.15) r.face = Math.max(r.face, s.speed); } else r.back = Math.max(r.back, s.tea); if (i % 4 === 0) r.gap = Math.min(r.gap, sim.gap(sim.fd, p));
    if (s.waiting && s.still > 1) { r.pausedAt = l; sim.liveGo(1, true); } // waited a second, then a press
    if (!home && s.s >= 1 && s.still > 0.3) { r.reach = l; r.time = i * DT; r.worst = s.teaWorst; r.kept = beads(m, ctrl); home = true; sim.liveGo(-1); continue; } if (home && s.s <= 0 && s.still > 0.3) break;
  }
  return { ...r, trip: s.teaWorst, over: s.teaOver, keptHome: beads(m, ctrl), nm: [...peak.nm], passed: r.reach < PASS.reach && r.face < PASS.faceSpeed && r.gap >= 0 && r.kept === BEADS && r.worst <= 1 && (!paused || (r.pausedAt !== null && r.pausedAt >= PASS.pause)) };
}
for (const m of MOVES()) part(`trip:${m.name}`, () => ({ straight: trip(m, false), paused: trip(m, true) }));
/** Beads through a stop: the moment when the old stop rocked the tea most, old and new. */
for (const m of MOVES()) part(`stopbeads:${m.name}`, () => {
  const w = got[`stops:${m.name}`].filter((r) => r.kind === 'freeze').reduce((a, r) => (r.tea > a.tea ? r : a)), out = m.dur + 0.6, press = (w.way === 'out' ? 0 : out) + w.f * m.dur, o = { way: w.way, f: w.f };
  for (const kind of ['freeze', 'stop']) { const ctrl = []; let tea = 0; live(m, [[0, 'go'], ...(w.way === 'back' ? [[out, 'back']] : []), [press, kind]], press + 1.6, undefined, (s, t, sim) => { ctrl.push([0, 1, 2, 3].map((j) => sim.fd.ctrl[j])); if (t > press) tea = Math.max(tea, s.tea); }); o[kind] = { kept: beads(m, ctrl), tea }; } return o;
});

// ---- the same movement with a lighter or heavier cup than it was learned with (160 g). The stop is still planned for 160 g: the arm doesn't know.
const LOADS = [60, 100, 160, 220, 290, 350];
for (const m of MOVES()) part(`load:${m.name}`, () => LOADS.map((grams) => {
  const p = person(m.setup), sim = simFor(m.setup.side), M = sim.fm, m0 = M.body_mass[5], I = [15, 16, 17].map((i) => M.body_inertia[i]), set = (k) => { M.body_mass[5] = m0 * k; for (let i = 0; i < 3; i++) M.body_inertia[15 + i] = I[i] * k; }, k = grams / 1000 / m0, stop = sim.liveStop;
  try {
    set(k); clearPeak(); const a = sim.attempt(p, m.g), out = m.dur + 0.6, r = { grams, reach: a.reach, touch: a.touch, face: a.faceSpeed, tea: 0, back: 0, stop: 0 }; live(m, [[0, 'go'], [out, 'back']], 2 * out, undefined, (s, t) => { if (t <= out) r.tea = s.teaWorst; else r.back = Math.max(r.back, s.tea); });
    sim.liveStop = function () { set(1); stop.call(this); set(k); }; for (const way of ['out', 'back']) for (const f of [0.3, 0.4, 0.5, 0.6, 0.7]) { const press = (way === 'out' ? 0 : out) + f * m.dur; live(m, [[0, 'go'], ...(way === 'back' ? [[out, 'back']] : []), [press, 'stop']], press + 1.4, undefined, (s, t) => { if (t > press) r.stop = Math.max(r.stop, s.tea); }); }
    return { ...r, nm: [...peak.nm], passed: a.reach < PASS.reach && a.touch === 0 && a.faceSpeed < PASS.faceSpeed && r.tea <= 1 };
  } finally { set(1); delete sim.liveStop; }
}));

// ---- the person slumps sideways after the test
for (const m of MOVES()) part(`slump:${m.name}`, () => [-3, -2, -1, 1, 2, 3].map((by) => { const a = simFor(m.setup.side).attempt(person({ ...m.setup, lean: m.setup.lean + by }), m.g); return { by, reach: a.reach, touch: a.touch, passed: a.reach < PASS.reach && a.touch === 0 }; }));

// ---- how hard it can push
const DIRS = Array.from({ length: 400 }, (_, i) => { const z = 1 - (2 * i + 1) / 400, a = i * 2.399963, r = Math.sqrt(1 - z * z); return [r * Math.cos(a), r * Math.sin(a), z]; });
function pose(sim, q) { // what it takes to hold still, and how each joint moves the middle of the cup, at one pose
  const M = sim.fm, a = (sim.pd ??= new mj0.MjData(M)), at = (v) => { mj0.mj_resetData(M, a); for (let j = 0; j < 4; j++) a.qpos[j] = v[j]; mj0.mj_forward(M, a); return [0, 1, 2].map((i) => a.xpos[15 + i] + (a.xmat[45 + i * 3 + 2] * CUP.h) / 2); };
  const x = at(q), hold = [0, 1, 2, 3].map((j) => a.qfrc_bias[j]), J = [0, 1, 2, 3].map((j) => { const v = [...q]; v[j] += 1e-5; return at(v).map((c, i) => (c - x[i]) / 1e-5); }); return { x, hold, J };
}
/** Most the cup can press along f, standing still, before the first motor reaches its limit. */
const press = ({ hold, J }, f, lim) => Math.min(...J.map((c, j) => { const k = c[0] * f[0] + c[1] * f[1] + c[2] * f[2]; return Math.abs(k) < 1e-6 ? Infinity : (lim[j] - Math.sign(k) * hold[j]) / Math.abs(k); }));
const OLD = [12, 15, 10, 5];
for (const m of MOVES()) part(`push:${m.name}`, () => {
  const p = person(m.setup), sim = simFor(m.setup.side), lim = [0, 1, 2, 3].map((j) => sim.fm.actuator_forcerange[j * 2 + 1]), qs = [], r = { lim, any: 0, anyOld: 0, near: 0, face: 0, faceOld: 0 }; live(m, [[0, 'go']], m.dur + 0.6, undefined, (s, t) => { if (Math.round(t / DT) % 10 === 0) qs.push([s.q, far(s.tip, p.lip)]); });
  const d = [0, 1, 2].map((i) => p.head[i] - p.lip[i]), n = Math.hypot(...d), into = d.map((v) => v / n);
  for (const [q, l] of qs) { const P = pose(sim, q), a = Math.max(...DIRS.map((f) => press(P, f, lim))); r.any = Math.max(r.any, a); r.anyOld = Math.max(r.anyOld, ...DIRS.map((f) => press(P, f, OLD))); if (l < 0.15) { r.near = Math.max(r.near, a); r.face = Math.max(r.face, press(P, into, lim)); r.faceOld = Math.max(r.faceOld, press(P, into, OLD)); } }
  // something solid in the way 5 cm before the lips, and nobody presses anything: how hard the cup presses on it
  const g0 = (paused) => { let wall = null, n = null, most = 0, end = 0, prev = null; sim.liveStart(m.g, paused ? { lip: p.lip, ...PAUSE } : undefined); sim.liveGo(1); for (let i = 0; i < 9 / DT; i++) { const s = sim.liveStep(DT), l = far(s.tip, p.lip); if (s.waiting && s.speed < 0.005) sim.liveGo(1, true); const P = wall || l < 0.06 ? pose(sim, s.q) : null; if (!wall && l < 0.05) { wall = P.x; const v = prev.map((c, k) => P.x[k] - c), h = Math.hypot(...v); n = v.map((c) => c / h); } if (wall) { const pen = P.x.reduce((a, c, k) => a + (c - wall[k]) * n[k], 0), v = P.x.reduce((a, c, k) => a + ((c - prev[k]) / DT) * n[k], 0), F = Math.max(0, 5000 * pen + 60 * v); most = Math.max(most, F); end = F; for (let j = 0; j < 4; j++) sim.fd.qfrc_applied[j] = -F * (P.J[j][0] * n[0] + P.J[j][1] * n[1] + P.J[j][2] * n[2]); } if (P) prev = P.x; } for (let j = 0; j < 4; j++) sim.fd.qfrc_applied[j] = 0; return { most, end }; };
  return { ...r, blocked: g0(false), blockedPaused: g0(true) };
});
part('stretch', () => { const sim = simFor('right'); return pose(sim, [0, Math.PI / 2, 0, 0]).hold; });

// ---- RESULTS.md, only from what was measured above. If a part is missing it writes nothing.
const NEED = ['film', 'versus', 'limits', 'stretch', ...SETUPS.map((_, i) => `learn${i}`), ...MOVES().flatMap((m) => ['stops', 'again', 'trip', 'stopbeads', 'load', 'slump', 'push'].map((k) => `${k}:${m.name}`))], missing = NEED.filter((k) => got[k] === undefined);
if (missing.length) { console.log('RESULTS.md not written, still missing:', missing.join(', ')); process.exit(0); }
const mm = (v) => (v * 1000).toFixed(1), cm = (v) => (v * 100).toFixed(1), x2 = (v) => v.toFixed(2), n1 = (v) => v.toFixed(1), max = (a, f) => Math.max(...a.map(f)), min = (a, f) => Math.min(...a.map(f)), mid = (a, f) => { const b = a.map(f).sort((p, q) => p - q); return (b[(b.length - 1) >> 1] + b[b.length >> 1]) / 2; }, row = (...c) => `| ${c.join(' | ')} |`, table = (head, rows) => [row(...head), row(...head.map(() => '---')), ...rows.map((r) => row(...r))].join('\n');
const M = MOVES(), all = (k) => M.flatMap((m) => got[`${k}:${m.name}`].map((r) => ({ ...r, move: m.name }))), S = all('stops'), A = all('again'), L = all('load'), U = all('slump'), TR = M.map((m) => ({ m, ...got[`trip:${m.name}`] })), SB = M.map((m) => ({ m, ...got[`stopbeads:${m.name}`] })), P = M.map((m) => ({ m, ...got[`push:${m.name}`] })), yes = (v) => (v ? 'yes' : '**no**'), F = got.film, NM = got.limits, V = got.versus;
const both = (rows, name) => { const o = rows.filter((r) => r.kind === 'freeze'), n = rows.filter((r) => r.kind === 'stop'), c = (f) => [f(o), f(n)]; return [
  [`${name}: stops tested`, ...c((r) => r.length)], ['went over the spill limit', ...c((r) => r.filter((x) => x.tea > 1).length)], ['worst rocking (1 = spills)', ...c((r) => x2(max(r, (x) => x.tea)))], ['time to rest, middle / longest, s', ...c((r) => `${x2(mid(r, (x) => x.rest))} / ${x2(max(r, (x) => x.rest))}`)], ['straw moves on, middle / furthest, cm', ...c((r) => `${cm(mid(r, (x) => x.travel))} / ${cm(max(r, (x) => x.travel))}`)], ['furthest off the tested path, mm', ...c((r) => mm(max(r, (x) => x.off)))], ['touched the person, the kettle or the tray', ...c((r) => r.filter((x) => x.gap < 0).length)], ['straw too quick near the face', ...c((r) => r.filter((x) => x.face >= PASS.faceSpeed).length)]]; };
const PLANS = [...S, ...A].filter((r) => r.kind === 'stop'), near = S.filter((r) => r.lips < 0.15), who = (m) => `${m.setup.who}, ${m.setup.seat * 100} cm, ${m.setup.lean}°, ${m.setup.side}`, bad = [];
if (!F.passed) bad.push(`The film's practice run found no passing movement in ${F.tries} tries.`); SETUPS.forEach((s, i) => { if (!got[`learn${i}`].passed) bad.push(`Setup ${i + 1} found no passing movement in ${got[`learn${i}`].tries} tries.`); });
const fails = (n, t) => { if (n) bad.push(`${n} ${t}`); }; fails(S.filter((r) => r.kind === 'stop' && r.tea > 1).length, 'of the new stops went over the spill limit.'); fails(S.filter((r) => r.kind === 'stop' && r.gap < 0).length, 'of the new stops touched the space the person takes up, the kettle or the tray.'); fails(S.filter((r) => r.kind === 'stop' && r.face >= PASS.faceSpeed).length, 'of the new stops had the straw too quick near the face.'); fails(V.filter((v) => !v.spilt && v.kept < BEADS).length, `of ${V.filter((v) => !v.spilt).length} practice tries that the estimate called dry lost a bead.`); fails(A.filter((r) => r.kind === 'stop' && r.tea > 1).length, 'times, going on or back after a new stop went over the spill limit.');
fails(TR.filter((t) => !t.straight.passed).length, 'uninterrupted trips missed a pass mark.'); fails(TR.filter((t) => !t.paused.passed).length, 'trips with the pause missed a pass mark.'); fails(TR.filter((t) => t.straight.back > 1).length, 'uninterrupted trips back went over the spill limit.'); fails(TR.filter((t) => t.straight.keptHome < BEADS || t.paused.keptHome < BEADS).length, 'movements lost a bead by the time the cup was home.'); fails(SB.filter((b) => b.stop.kept < BEADS).length, 'of the new stops lost a bead.'); fails(L.filter((r) => !r.passed).length, `of ${L.length} trips with a lighter or heavier cup missed a pass mark.`); fails(L.filter((r) => r.stop > 1).length, `of ${L.length} cup weights and movements spilt at one of their stops.`); fails(U.filter((r) => !r.passed).length, `of ${U.length} trips to somebody who had slumped missed the lips or touched them.`);
const version = JSON.parse(readFileSync(new URL('../../node_modules/@mujoco/mujoco/package.json', import.meta.url), 'utf8')).version;
writeFileSync(new URL('RESULTS.md', import.meta.url), `# What we measured

All of this is simulation (MuJoCo ${version}, steps of ${DT * 1000} ms). No arm has been built. Repeat it from \`app/\` with \`node src/sim/results.mjs --fresh\`; it writes this file. "Rocking" is our estimate of the tea as a small pendulum, where 1 is a 26° tilt of the tea, the point where we count it as spilt.

Every number here uses tea estimate ${TEA}, the one since 22 Dec 2026: the tea is pushed from its own middle and the cup's tilt is taken off. The estimate before it had two mistakes (it used the straw's tip, and added the tilt the wrong way round), so spill counts from before then can't be compared with these.

## What failed

${bad.length ? bad.map((b) => `- ${b}`).join('\n') : 'Nothing below missed its mark.'}

## The film's practice

Shosho, no cushion, upright, arm on the right. Seeds 4242, + 9176 and + 18352. ${F.passed ? `Passed after ${F.tries} tries` : `Nothing passed in ${F.tries} tries`}: ${F.spilt} spilt and ${F.touched} touched the person's space, the kettle or the tray (a try can do both). Refused on the way: ${F.failed.beads} by the bead test and ${F.failed.stops} by the Stop check. Fingerprint of every score and path: \`${F.fingerprint.slice(0, 16)}\`.

## Does the tea estimate agree with loose beads?

${V.length} tries from that practice, spread evenly over the run, each done again with ${BEADS} loose beads in the cup. A bead that ever left the cup counts as lost.

${table(['', 'Kept every bead', 'Lost at least one'], [[true, 'Spilt, by the estimate'], [false, 'Dry, by the estimate']].map(([k, name]) => { const r = V.filter((v) => v.spilt === k); return [name, r.filter((v) => v.kept === BEADS).length, r.filter((v) => v.kept < BEADS).length]; }))}

${V.some((v) => v.kept === BEADS) ? `The hardest rocking that kept every bead: ${x2(max(V.filter((v) => v.kept === BEADS), (v) => v.tea))}.` : 'No try kept every bead.'} ${V.some((v) => v.kept < BEADS) ? `The gentlest that lost one: ${x2(min(V.filter((v) => v.kept < BEADS), (v) => v.tea))}.` : 'No try lost one.'} Beads aren't tea: they pile up and rub, so this shows whether the estimate errs on the strict side and not that it is right.

## Eight people and places

The app's own way of learning: three searches, each starting afresh after 60 rounds. Seeds: 5 + 1013 × (row − 1), then + 77 and + 154. A movement has to pass two tests: the beads, then the Stop check, where Stop is pressed at every 5% of the real trip, out with the pause and back, and the arm has to stand still within ${PASS.halt} s of every press. It also has to keep every joint ${MOTORS.spare}° away from its stops.

The ${PASS.halt} s rule and the joint stops are from 23 Dec 2026. With the code before them (commit 0e6e34c) the movement for row 3 took up to 1.18 s to stand still, and after one press on the way out the straw still moved 16 cm, from 26 to 18 cm from the lips. The new rules refuse that movement.

${table(['', 'Who, cushion, lean, arm', 'Passed', 'Tries', 'Refused first: beads / Stop check', 'From the lips, mm', 'Speed near the face, m/s', 'Beads kept'], SETUPS.map((setup, i) => { const r = got[`learn${i}`]; return [i + 1, who({ setup }), yes(r.passed), r.tries, `${r.failed.beads} / ${r.failed.stops}`, r.passed ? mm(r.reach) : '', r.passed ? x2(r.faceSpeed) : '', r.passed ? `${r.kept} of ${BEADS}` : '']; }))}

${table(['Stop check of the movement that passed', 'Stops pressed', 'Worst rocking after one', 'Longest to rest, s', 'Straw moves on, furthest, cm', 'Worst rocking, nobody pressing', 'Stands at the pause, cm from the lips'], M.map((m) => [m.name, m.stops.tried, x2(m.stops.worst), x2(m.stops.longest), cm(m.stops.travel), x2(m.stops.trip), cm(m.stops.pausedAt)]))}

## Stopping

${M.length} movements (the film's and the ones above), a stop every 5% of the way, going out and coming back. Old: every joint told to stay where it was. New: the movement slows along its own path, as quickly as the model says it can with the rocking under ${LIVE.calm}. These trips have no pause before the face, so the arm comes in at full pace.

${table(['', 'Old stop', 'New stop'], [...both(S, 'Everywhere'), ...both(near, 'Straw within 15 cm of the lips')])}

Before it slows down or sets off again the arm thinks ahead, over at most ${Math.max(...PLANS.map((r) => r.steps))} steps of the model. On the laptop that ran this, at low priority beside other work, that took ${n1(mid(PLANS, (r) => r.ms))} ms in the middle case and ${max(PLANS, (r) => r.ms).toFixed(0)} ms in the slowest of ${PLANS.length}. A phone will be slower, and we haven't timed one.

The moment that was worst for the old stop, again with ${BEADS} loose beads: the old stop kept them all in ${SB.filter((b) => b.freeze.kept === BEADS).length} of ${SB.length} movements, the new one in ${SB.filter((b) => b.stop.kept === BEADS).length}. This is a second check, separate from the tea estimate.

${table(['Going on, or back, after a stop', 'Old', 'New'], [1.5, 0.15].flatMap((after) => { const r = (k) => A.filter((x) => x.after === after && x.kind === k), t = after > 1 ? '1.5 s after the press' : '0.15 s after, then stopped again'; return [[`${t}: over the spill limit`, ...['freeze', 'stop'].map((k) => `${r(k).filter((x) => x.tea > 1).length} of ${r(k).length}`)], [`${t}: worst rocking`, ...['freeze', 'stop'].map((k) => x2(max(r(k), (x) => x.tea)))]]; }))}

## A pause before the face

Off unless the app asks. The arm stops itself about ${PAUSE.before * 100} cm from the lips, waits for permission, then finishes at ${PAUSE.pace} of the practised pace. A movement is refused if the straw would stand nearer than ${cm(PASS.pause)} cm at the pause.

${table(['Movement', 'Pauses at, cm', 'Ends, mm: straight / paused', 'Near the face, m/s', 'Worst rocking, out', 'Worst rocking, back', 'Beads at the lips', 'Beads back home', 'Passed'], TR.map(({ m, straight: a, paused: b }) => [m.name, b.pausedAt === null ? 'never' : cm(b.pausedAt), `${mm(a.reach)} / ${mm(b.reach)}`, `${x2(a.face)} / ${x2(b.face)}`, `${x2(a.worst)} / ${x2(b.worst)}`, `${x2(a.back)} / ${x2(b.back)}`, `${a.kept} / ${b.kept}`, `${a.keptHome} / ${b.keptHome}`, `${yes(a.passed)} / ${yes(b.passed)}`]))}

## A lighter or heavier cup

Learned with 160 g of cup and tea. The arm isn't told that the weight changed. Stops at 30 to 70% of the way, out and back.

${table(['Cup and tea, g', 'Trips passed', 'From the lips, worst, mm', 'Worst rocking, out', 'back', 'after a stop'], LOADS.map((g) => { const r = L.filter((v) => v.grams === g); return [g, `${r.filter((v) => v.passed).length} of ${r.length}`, mm(max(r, (v) => v.reach)), x2(max(r, (v) => v.tea)), x2(max(r, (v) => v.back)), x2(max(r, (v) => v.stop))]; }))}

## The person slumps sideways after the test

${table(['Slump', 'Still passed', 'From the lips, mm', 'Touched them'], [1, 2, 3].map((d) => { const r = U.filter((v) => Math.abs(v.by) === d); return [`${d}°, either way`, `${r.filter((v) => v.passed).length} of ${r.length}`, `${mm(min(r, (v) => v.reach))} to ${mm(max(r, (v) => v.reach))}`, r.filter((v) => v.touch > 0).length]; }))}

## Motors and pushing

${table(['', 'Base', 'Shoulder', 'Elbow', 'Wrist'], [['Torque limit, Nm', ...MOTORS.most], ['Most asked for in practice, wild tries and Stop checks included, Nm', ...NM.practice.map(x2)], ['Most asked for in a bead test, Nm', ...NM.beads.map(x2)], ['Most asked for in a trip there and back, Nm', ...[0, 1, 2, 3].map((j) => x2(max(TR, (t) => Math.max(t.straight.nm[j], t.paused.nm[j]))))], ['Holding still at full stretch, Nm', ...got.stretch.map((v) => x2(Math.abs(v)))], ['Joint used in practice, wild tries included, degrees', ...[0, 1, 2, 3].map((j) => `${NM.lo[j].toFixed(0)} to ${NM.hi[j].toFixed(0)}`)], ['Joint used by the movements that passed, degrees', ...[0, 1, 2, 3].map((j) => { const v = M.flatMap((m) => Array.from({ length: 51 }, (_, i) => { const c = [0, 0, 0, 0]; aim(simFor(m.setup.side).Q0, m.g, i / 50, c); return ((c[j] * 180) / Math.PI) * (j === 0 && m.setup.side === 'left' ? -1 : 1); })); return `${Math.min(...v).toFixed(0)} to ${Math.max(...v).toFixed(0)}`; })], ['Joint can turn, degrees', ...[0, 1, 2, 3].map((j) => (MOTORS.range ? MOTORS.range[j].join(' to ') : 'no limit'))]])}

${(() => { const used = [0, 1, 2, 3].map((j) => Math.max(...TR.map((t) => Math.max(t.straight.nm[j], t.paused.nm[j])), ...L.map((r) => r.nm[j]))); return `The limits are ${n1(MOTORS.most[1] / Math.abs(got.stretch[1]))} times what the shoulder needs to hold the cup at full stretch, and at least ${n1(Math.min(...MOTORS.most.map((v, j) => v / used[j])))} times the most any joint was asked for on a learned trip with a cup of up to ${LOADS.at(-1)} g. Wild practice tries do run into the torque limits and the joint stops. A movement that passed stays at least ${MOTORS.spare}° inside every stop.`; })()}

${table(['Greatest steady push at the cup, N', 'With these limits', 'With the old ones (12, 15, 10, 5 Nm)'], [['Any direction, anywhere on the way', n1(max(P, (p) => p.any)), n1(max(P, (p) => p.anyOld))], ['Any direction, straw within 15 cm of the lips', n1(max(P, (p) => p.near)), ''], ['Toward the face, straw within 15 cm of the lips', n1(max(P, (p) => p.face)), n1(max(P, (p) => p.faceOld))]])}

That is what the motors could do. What the arm really does when something solid is in the way 5 cm before the lips and nobody presses: it pushes up to ${n1(max(P, (p) => p.blocked.most))} N and goes on pushing with ${n1(max(P, (p) => p.blocked.end))} N (with the pause and the slower finish, ${n1(max(P, (p) => p.blockedPaused.most))} N and ${n1(max(P, (p) => p.blockedPaused.end))} N). It doesn't notice and it doesn't stop by itself.

## What the arm can't sense

It knows the angles of its own four joints and nothing else. It goes to where the head was when the person was set up, and doesn't see the head move. It doesn't feel touch or force. It doesn't know how full or how hot the cup is, or whether there is a cup at all; the tea is an estimate worked out from the arm's own movement, for a chair standing still on level ground.
`); console.log(`RESULTS.md written after ${secs().toFixed(0)} s. ${bad.length ? 'Missed: ' + bad.join(' ') : 'Nothing missed its mark.'}`);
if (!F.passed || S.some((r) => r.kind === 'stop' && r.tea > 1)) process.exitCode = 1; // the two things that must always hold
