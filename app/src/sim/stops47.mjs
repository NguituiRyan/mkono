// The 47 stops of the first judging round (22 Dec 2026): four learned movements, Stop pressed at the same 47 moments. With the old Stop, 42 went over the spill limit by the old tea estimate.
// That estimate had two mistakes (it used the straw's tip, and the cup's tilt with the wrong sign), so every version is measured here with the corrected one. It is written again below, from the joint angles alone, so it also checks the one in arm.ts.
// From app/, in this order:
//   node src/sim/stops47.mjs <folder with the old arm.ts, search.ts, world.ts>   learns the judge's four movements, keeps them, and stops them the old way. By the old estimate it must give 42 again, or the comparison means nothing.
//   node src/sim/stops47.mjs --same                                              this code's Stop on exactly those four movements
//   node src/sim/stops47.mjs                                                     this code's Stop on four movements this code learns for itself
// Passes only if none of the 47 goes over the limit in the 3 seconds after the press, the arm touches nothing that the same trip without a Stop doesn't touch, and the two estimates agree to 0.01. Simulation only: the tea is an estimate, a small pendulum that spills past 26 degrees.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import load from '@mujoco/mujoco';

const arg = process.argv[2], useSame = arg === '--same', folder = arg && !useSame ? pathToFileURL(resolve(arg) + '/') : new URL('./', import.meta.url), KEEP = new URL('../../node_modules/.cache/mkono-stops47.json', import.meta.url), from = (f) => import(new URL(f, folder).href);
const { ArmSim, person, duration } = await from('arm.ts'), { Search } = await from('search.ts'), { ARM, CUP, DT } = await from('world.ts');
const LIMIT = Math.tan((26 * Math.PI) / 180), AFTER = Math.round(3 / DT), mj = await load(), T0 = performance.now();

/** The corrected tea estimate, from the joint angles after each step. Returns how far the tea leans, as a share of the spill limit. */
function teaMeter() {
  const W = 23, Z = 0.12, UP = 0.035; let p = null, v = null, lost = false, sx = 0, sy = 0, vx = 0, vy = 0;
  return (q) => {
    const t = q[1] + q[2] + q[3], c = Math.cos(t), n = Math.sin(t), out = Math.sin(q[1]) * ARM.upper + Math.sin(q[1] + q[2]) * ARM.fore + ARM.cup * c + (UP - ARM.cupDrop) * n;
    const x = [out * Math.cos(q[0]), out * Math.sin(q[0]), Math.cos(q[1]) * ARM.upper + Math.cos(q[1] + q[2]) * ARM.fore - ARM.cup * n + (UP - ARM.cupDrop) * c], nv = p && x.map((a, i) => (a - p[i]) / DT);
    if (v) { const a = nv.map((b, i) => (b - v[i]) / DT), f = a[0] * Math.cos(q[0]) + a[1] * Math.sin(q[0]), l = a[1] * Math.cos(q[0]) - a[0] * Math.sin(q[0]), g = 9.81 + a[2], down = f * n + g * c, along = Math.max(2, down), tx = (f * c - g * n) / along, ty = l / along; lost = down < 2; // falling, on its side or upside down: the cup can't hold tea
      vx += DT * (W * W * (tx - sx) - 2 * Z * W * vx); vy += DT * (W * W * (ty - sy) - 2 * Z * W * vy); sx += DT * vx; sy += DT * vy; }
    if (nv) v = nv; p = x; const lean = Math.hypot(sx, sy) / LIMIT; return lost ? Math.max(2, lean) : lean;
  };
}
const good = (x) => x.reach < 0.012 && x.spill === 0 && x.touch === 0 && x.faceSpeed < 0.315;
/** One round of a search. Returns the movement if its best try is good and passes the bead test. */
const round = (sim, p, s) => { const g = s.ask(), r = g.map((x) => sim.attempt(p, x)); s.tell(r.map((x) => x.fit)); const b = r.reduce((a, x, j) => (x.fit > r[a].fit ? j : a), 0); return good(r[b]) && sim.exam(p, g[b]).passed ? g[b] : null; };
/** The first judge script: one search, started afresh every 60 rounds. */
function single(sim, p, seed) { let tries = 0; for (let k = 0; k < 6; k++) { const s = new Search(seed + k * 7001); while (s.generation < 60) { const g = round(sim, p, s); tries += 16; if (g) return { g, tries }; } } return { tries }; }
/** The second: three searches side by side. */
function three(sim, p, seed) { let tries = 0; const isl = [0, 1, 2].map((k) => new Search(seed + k * 77)); while (tries < 9600) for (const s of isl) { const g = round(sim, p, s); tries += 16; if (g) return { g, tries }; } return { tries }; }

// what the judge saw: tries, length of the movement, then rocking after each stop as a share of the spill limit
const MOVES = [
  { name: 'Shosho, seed 5', setup: { who: 'shosho', seat: 0, lean: 0, side: 'right' }, seed: 5, learn: single, digits: 2, window: 200, tries: 672, dur: 3.01, at: [0.3, 0.4, 0.5, 0.6, 0.7], old: [1.06, 2.62, 4.04, 4.25, 3.38] },
  { name: 'Shosho, seed 101', setup: { who: 'shosho', seat: 0, lean: 0, side: 'right' }, seed: 101, learn: three, digits: 1, window: 160, tries: 1808, dur: 3.4, old: [3.1, 4.3, 4.9, 4.8, 4.1, 3.3, 2.4, 2.0, 2.0, 2.5, 2.9, 3.0, 2.6, 1.8] },
  { name: 'Baraka, seat up 6 cm, leaning 8 degrees, arm on the left, seed 202', setup: { who: 'baraka', seat: 0.06, lean: 8, side: 'left' }, seed: 202, learn: three, digits: 1, window: 160, tries: 1024, dur: 3.8, old: [3.9, 5.2, 4.8, 3.7, 1.3, 0.9, 1.1, 1.0, 0.5, 1.9, 4.0, 4.7, 2.0, 1.3] },
  { name: 'Baraka, seed 404', setup: { who: 'baraka', seat: 0, lean: 0, side: 'right' }, seed: 404, learn: three, digits: 1, window: 160, tries: 1360, dur: 3.5, old: [1.8, 2.6, 3.1, 3.2, 2.9, 2.4, 2.1, 1.5, 1.3, 1.2, 1.1, 0.9, 0.7, 0.5] },
];
const every5 = () => { const a = []; for (let at = 0.2; at < 0.86; at += 0.05) a.push(at); return a; };
/** Steps before the press, counted the way each judge script did it. */
const before = (m, at, dur) => { if (m.window === 160) return Math.round((at * dur) / DT); let n = 0; for (let t = 0; t < at * dur; t += DT) n++; return n; };

const far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]), rows = []; let same = true, asJudged = true, apart = 0; const kept = {}, saved = useSame ? JSON.parse(readFileSync(KEEP, 'utf8')) : null;
for (const m of MOVES) {
  const p = person(m.setup), sim = new ArmSim(mj, m.setup.side), { g, tries } = saved ? saved[m.name] : m.learn(sim, p, m.seed);
  if (!g) { console.log(`${m.name}: nothing passed in ${tries} tries, so its stops can't be tested`); same = asJudged = false; continue; }
  const dur = duration(g), match = tries === m.tries && Math.abs(dur - m.dur) < (m.digits === 2 ? 0.0051 : 0.051); same &&= match; kept[m.name] = { g, tries }; const got = [];
  let free = 9; sim.liveStart(g); sim.liveGo(1); for (let k = 0, n = Math.round((dur + 0.5) / DT); k < n; k++) { sim.liveStep(DT); if (k % 4 === 0) free = Math.min(free, sim.gap(sim.fd, p)); } // the same trip with nobody pressing Stop
  (m.at ?? every5()).forEach((at, i) => {
    sim.liveStart(g); sim.liveGo(1); const meter = teaMeter(); let s, short = 0, long = 0, own = 0, rest = 0, travel = 0, gap = 9; for (let k = 0, n = before(m, at, dur); k < n; k++) { s = sim.liveStep(DT); meter(sim.fd.qpos); } const tip = [...s.tip], speed = s.speed; sim.liveStop();
    for (let k = 0; k < AFTER; k++) { s = sim.liveStep(DT); const mine = Math.hypot(...s.slosh) / LIMIT; if (k < m.window) short = Math.max(short, mine); own = Math.max(own, mine); long = Math.max(long, meter(sim.fd.qpos)); travel = Math.max(travel, far(s.tip, tip)); if (s.speed >= 0.01) rest = (k + 1) * DT; if (k % 4 === 0) gap = Math.min(gap, sim.gap(sim.fd, p)); }
    if (short.toFixed(m.digits) !== m.old[i].toFixed(m.digits)) asJudged = false; apart = Math.max(apart, Math.abs(own - long)); rows.push({ short, long, own, rest, travel, gap, free, speed }); got.push(long.toFixed(2));
  });
  console.log(`${m.name}: ${tries} tries, ${dur.toFixed(2)} s, ${match ? 'the same movement as the judge had' : `NOT the judge's movement (${m.tries} tries, ${m.dur} s)`}\n  ${got.join(' ')}`);
}
const over = (k) => rows.filter((r) => r[k] > 1).length, max = (k) => Math.max(...rows.map((r) => r[k])), mid = (k) => rows.map((r) => r[k]).sort((a, b) => a - b)[rows.length >> 1], any = rows.filter((r) => r.gap < 0).length, touched = rows.filter((r) => r.gap < 0 && (r.free >= 0 || r.gap < r.free - 0.002)).length; // touched: because of the Stop. any: also those the movement makes without one
console.log(`\n${rows.length} stops, ${((performance.now() - T0) / 1000).toFixed(0)} s, ${(process.memoryUsage().rss / 1e6).toFixed(0)} MB`);
console.log(`over the spill limit: ${over('long')} of ${rows.length} by the corrected estimate. Worst rocking ${max('long').toFixed(2)}, where 1 spills`);
console.log(`by the estimate inside this version of arm.ts: ${over('own')} (${over('short')} in the judge's shorter window). Largest difference between the two on one stop: ${apart.toFixed(3)}`);
console.log(`time to rest: middle ${mid('rest').toFixed(2)} s, longest ${max('rest').toFixed(2)} s. Straw still travels: middle ${(mid('travel') * 100).toFixed(1)} cm, most ${(max('travel') * 100).toFixed(1)} cm. Touched something (the person, the kettle or, in the new code, the tray): ${any}, of which ${touched} because of the Stop`);
const old42 = over('short') === 42 && asJudged; if (arg && !useSame) { if (same && old42) { mkdirSync(new URL('./', KEEP), { recursive: true }); writeFileSync(KEEP, JSON.stringify(kept)); } console.log(same && old42 ? 'gave the judge\'s 42 again, stop by stop: kept these four movements for --same' : 'did NOT give the judge\'s 42 again: nothing kept, and nothing here may be compared'); }
console.log(`the judge's four movements: ${same ? 'yes' : 'NO, so this is not like for like'}. The judge's old numbers, stop by stop: ${asJudged ? 'the same' : 'different'}`);
const pass = rows.length === 47 && over('long') === 0 && over('own') === 0 && touched === 0 && apart < 0.01; console.log(pass ? (same ? 'PASS' : 'PASS, but on other movements') : 'FAIL'); process.exit(pass ? 0 : 1);
