// Records real runs of the simulator for the film. node film/record.mjs  (from the project folder; needs app/node_modules)
import { readFileSync, writeFileSync } from 'node:fs'; import { createRequire } from 'node:module'; import { pathToFileURL } from 'node:url';
const req = createRequire(new URL('../app/package.json', import.meta.url)), load = (await import(pathToFileURL(req.resolve('@mujoco/mujoco')).href)).default;
const { ArmSim, person } = await import('../app/src/sim/arm.ts'), { Search } = await import('../app/src/sim/search.ts'), { PASS } = await import('../app/src/sim/world.ts');
const mj = await load(), sim = new ArmSim(mj, 'right'), FPS = 30, r4 = (a, k = 1e4) => Array.from(a, (v) => Math.round(v * k) / k), kind = (x) => (x.spill > 0 ? 'spilt' : x.touch > 0 ? 'touched' : 'clean');
function learn(setup, seed, keep) { // the same strategy as the app: three searches side by side, the first to pass the bead test wins
  const p = person(setup), isl = [0, 1, 2].map((k) => ({ s: new Search(seed + k * 9176), n: 0, seed: seed + k * 9176 })), rounds = []; let tries = 0, spilt = 0, touched = 0;
  for (let it = 0; it < 200; it++) for (const I of isl) {
    if (I.s.generation >= 60) I.s = new Search(I.seed + ++I.n * 7001); const g = I.s.ask(), r = g.map((x, i) => sim.attempt(p, x, keep && i < 2)); I.s.tell(r.map((x) => x.fit)); const b = r.reduce((a, x, i) => (x.fit > r[a].fit ? i : a), 0), x = r[b];
    tries += 16; spilt += r.filter((q) => q.spill > 0).length; touched += r.filter((q) => q.touch > 0).length;
    if (keep) rounds.push({ tries, spilt, touched, trails: [r[0], ...g.filter((_, i) => i && r[i].touch > 0 && r[i].spill === 0).slice(0, 1).map((y) => sim.attempt(p, y, true)), sim.attempt(p, g[b], true)].map((q) => ({ k: kind(q), p: r4(q.path, 1e3) })), sample: g[0], best: g[b] });
    if (x.reach < PASS.reach * 0.8 && x.spill === 0 && x.touch === 0 && x.faceSpeed < PASS.faceSpeed * 0.9) { const e = sim.exam(p, g[b], FPS * 2); if (e.passed) return { g: g[b], e, tries, spilt, touched, rounds }; }
  }
  throw new Error('no pass');
}
function live(g, plan, secs) { // plan: [[time, 'go' | 'stop' | 'back']]
  sim.liveStart(g); const q = [], sl = [], s = []; let k = 0, stopped = null; for (let f = 0; f < secs * FPS; f++) { while (k < plan.length && f / FPS >= plan[k][0] - 1e-6) { const a = plan[k++][1]; if (a === 'stop') sim.liveStop(); else sim.liveGo(a === 'go' ? 1 : -1); } const l = sim.liveStep(1 / FPS); q.push(...r4(l.q)); sl.push(...r4(l.slosh)); s.push(Math.round(l.s * 1e3) / 1e3); } return { q, sl, s };
}
const TL = JSON.parse(readFileSync(new URL('./data/timeline.json', import.meta.url), 'utf8')).press;
const S = (who, seat, lean) => ({ who, seat, lean, side: 'right' }), out = {}, hero = learn(S('shosho', 0, 0), 4242, true);
out.hero = { tries: hero.tries, spilt: hero.spilt, touched: hero.touched, dur: hero.e.dur, reach: hero.e.reach, faceSpeed: hero.e.faceSpeed, kept: hero.e.kept, rounds: hero.rounds.map(({ sample, best, ...r }) => r) };
out.exam = { q: r4(hero.e.joints), b: r4(hero.e.beads), fps: FPS * 2 };
out.open = live(hero.g, [[0, 'go']], 8); out.stop = live(hero.g, [[0, 'go'], [TL.stop, 'stop'], [TL.resume, 'go']], TL.resume + 6);
sim.liveStart(hero.g); sim.liveGo(1); sim.liveStep(TL.stop); sim.liveStop(); let rest = 0; while (sim.liveStep(0.005).speed > 0.01 && rest < 2) rest += 0.005; out.rest = rest;
const N = hero.rounds.length; out.reps = [[0, 'sample'], [0.08, 'sample'], [0.25, 'best'], [0.5, 'best'], [0.75, 'best']].map(([f, w]) => hero.rounds[Math.floor(f * N)][w]).concat([hero.g]).map((g) => { const r = sim.replay(g, FPS * 2); return { q: r4(r.joints), sl: r4(r.slosh), spillAt: r.spillAt, fps: r.fps }; });
for (const [n, s, seed] of [['lean', S('shosho', 0, 8), 11], ['seat', S('shosho', 0.08, 0), 12], ['boy', S('baraka', 0, 0), 13]]) { const l = learn(s, seed, false); out[n] = { ...live(l.g, [[0, 'go']], 5), tries: l.tries, setup: s }; }
const pb = person(S('baraka', 0, 0)), miss = sim.attempt(pb, hero.g); out.miss = miss.reach;
writeFileSync(new URL('./data/run.json', import.meta.url), JSON.stringify(out)); console.log({ tries: out.hero.tries, spilt: out.hero.spilt, touched: out.hero.touched, dur: out.hero.dur, reach: out.hero.reach, kept: out.hero.kept, miss: out.miss, rest: out.rest, others: [out.lean.tries, out.seat.tries, out.boy.tries], rounds: N });
