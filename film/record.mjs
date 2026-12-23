// Records real runs of the simulator for the film, into film/data/run.json.
// node film/record.mjs [--sim <folder>]   (from the project folder)   --sim: the folder with arm.ts, search.ts and world.ts, next to its own app/node_modules. Without it: app/src/sim of this project.
// "tea" in the file is the number of the tea estimate it was recorded with (TEA in world.ts). Recordings without it are from the old estimate: refuse them.
// Real time: frame f is the arm exactly f / 30 seconds after the first press (exam and reps: f / 60 after the start), read between the two nearest steps of the simulator.
import { readFileSync, writeFileSync } from 'node:fs'; import { createRequire } from 'node:module'; import { resolve } from 'node:path'; import { pathToFileURL } from 'node:url';
const at = process.argv.indexOf('--sim'), SIM = at > 0 ? pathToFileURL(resolve(process.argv[at + 1]) + '/') : new URL('../app/src/sim/', import.meta.url), from = (f) => import(new URL(f, SIM).href);
const { ArmSim, person } = await from('arm.ts'), { Search } = await from('search.ts'), { DT, PASS, TEA } = await from('world.ts');
if (!(TEA >= 2)) { console.error(`The simulator in ${SIM.pathname} still has the old tea estimate and the old Stop, so nothing was recorded. Give the corrected one with --sim.`); process.exit(1); }
const req = createRequire(new URL('../../package.json', SIM)), load = (await import(pathToFileURL(req.resolve('@mujoco/mujoco')).href)).default;
const mj = await load(), sim = new ArmSim(mj, 'right'), FPS = 30, HZ = Math.round(1 / DT), r4 = (a, k = 1e4) => Array.from(a, (v) => Math.round(v * k) / k), kind = (x) => (x.spill > 0 ? 'spilt' : x.touch > 0 ? 'touched' : 'clean');
/** A track with w numbers for every step of the simulator, as frames at a steady rate. */
function frames(a, w, fps) { const n = a.length / w, out = []; for (let f = 0; (f * HZ) / fps <= n - 1 + 1e-9; f++) { const x = Math.min(n - 1, (f * HZ) / fps), i = Math.floor(x), j = Math.min(n - 1, i + 1), t = x - i; for (let k = 0; k < w; k++) out.push(a[i * w + k] * (1 - t) + a[j * w + k] * t); } return r4(out); }
function learn(setup, seed, keep) { // the same strategy as the app: three searches side by side, the first to pass the bead test and the Stop check wins
  const p = person(setup), isl = [0, 1, 2].map((k) => ({ s: new Search(seed + k * 9176), n: 0, seed: seed + k * 9176 })), rounds = []; let tries = 0, spilt = 0, touched = 0;
  for (let it = 0; it < 200; it++) for (const I of isl) {
    if (I.s.generation >= 60) I.s = new Search(I.seed + ++I.n * 7001); const g = I.s.ask(), r = g.map((x, i) => sim.attempt(p, x, keep && i < 2)); I.s.tell(r.map((x) => x.fit)); const b = r.reduce((a, x, i) => (x.fit > r[a].fit ? i : a), 0), x = r[b];
    tries += 16; spilt += r.filter((q) => q.spill > 0).length; touched += r.filter((q) => q.touch > 0).length;
    if (keep) rounds.push({ tries, spilt, touched, trails: [r[0], ...g.filter((_, i) => i && r[i].touch > 0 && r[i].spill === 0).slice(0, 1).map((y) => sim.attempt(p, y, true)), sim.attempt(p, g[b], true)].map((q) => ({ k: kind(q), p: r4(q.path, 1e3) })), sample: g[0], best: g[b] });
    if (x.reach < PASS.reach * 0.8 && x.spill === 0 && x.touch === 0 && !x.bend && x.faceSpeed < PASS.faceSpeed * 0.9) { const e = sim.exam(p, g[b], HZ); if (e.passed) return { g: g[b], e, tries, spilt, touched, rounds }; }
  }
  throw new Error('no pass');
}
function live(g, plan, secs) { // plan: [[time, 'go' | 'stop' | 'back']]. The real live arm, without the pause before the face; record_stop2.mjs has the run with it
  const q = [], sl = [], s = [], keep = (l) => { q.push(...l.q); sl.push(...l.slosh); s.push(l.s); return l; }; sim.liveStart(g); let k = 0, l = keep(sim.liveStep(0));
  for (let i = 0; i < Math.round(secs * HZ); i++) { while (k < plan.length && i >= Math.round(plan[k][0] * HZ)) { const a = plan[k++][1]; if (a === 'stop') sim.liveStop(); else sim.liveGo(a === 'go' ? 1 : -1); } l = keep(sim.liveStep(DT)); }
  if (l.teaOver > 0) throw new Error(`the tea spilt on the way (${JSON.stringify(plan)}, ${l.teaWorst.toFixed(2)} of the limit), so nothing was recorded`); return { q: frames(q, 4, FPS), sl: frames(sl, 2, FPS), s: frames(s, 1, FPS), worst: l.teaWorst };
}
const TL = JSON.parse(readFileSync(new URL('./data/timeline.json', import.meta.url), 'utf8')).press;
const S = (who, seat, lean) => ({ who, seat, lean, side: 'right' }), out = { tea: TEA }, hero = learn(S('shosho', 0, 0), 4242, true);
out.hero = { tries: hero.tries, spilt: hero.spilt, touched: hero.touched, dur: hero.e.dur, reach: hero.e.reach, faceSpeed: hero.e.faceSpeed, kept: hero.e.kept, stops: hero.e.stops, g: Array.from(hero.g), rounds: hero.rounds.map(({ sample, best, ...r }) => r) };
out.exam = { q: frames(hero.e.joints, 4, FPS * 2), b: frames(hero.e.beads, 42, FPS * 2), fps: FPS * 2 };
out.open = live(hero.g, [[0, 'go']], 8); out.stop = live(hero.g, [[0, 'go'], [TL.stop, 'stop'], [TL.resume, 'go']], TL.resume + 6);
sim.liveStart(hero.g); sim.liveGo(1); for (let i = 0; i < Math.round(TL.stop * HZ); i++) sim.liveStep(DT); sim.liveStop(); out.rest = 0; for (let i = 1; i <= 2 * HZ; i++) if (sim.liveStep(DT).speed >= 0.01) out.rest = i * DT; // seconds from the press to the last moment faster than 1 cm/s
const N = hero.rounds.length; out.reps = [[0, 'sample'], [0.08, 'sample'], [0.25, 'best'], [0.5, 'best'], [0.75, 'best']].map(([f, w]) => hero.rounds[Math.floor(f * N)][w]).concat([hero.g]).map((g) => { const r = sim.replay(g, HZ); return { q: frames(r.joints, 4, FPS * 2), sl: frames(r.slosh, 2, FPS * 2), spillAt: r.spillAt, fps: FPS * 2 }; });
for (const [n, s, seed] of [['lean', S('shosho', 0, 8), 11], ['seat', S('shosho', 0.08, 0), 12], ['boy', S('baraka', 0, 0), 13]]) { const l = learn(s, seed, false); out[n] = { ...live(l.g, [[0, 'go']], 5), tries: l.tries, setup: s }; }
const pb = person(S('baraka', 0, 0)), miss = sim.attempt(pb, hero.g); out.miss = miss.reach;
writeFileSync(new URL('./data/run.json', import.meta.url), JSON.stringify(out)); console.log({ tea: TEA, tries: out.hero.tries, spilt: out.hero.spilt, touched: out.hero.touched, dur: out.hero.dur, reach: out.hero.reach, kept: out.hero.kept, stops: out.hero.stops, miss: out.miss, rest: out.rest, others: [out.lean.tries, out.seat.tries, out.boy.tries], rounds: N });
