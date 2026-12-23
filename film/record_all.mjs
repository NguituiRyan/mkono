// Every single try of the film's practice run (same seeds as record.mjs, which has to run first), plus how far Shosho's movement misses other people.
// node film/record_all.mjs [--sim <folder>]   (from the project folder; the same --sim as for record.mjs)
import { readFileSync, writeFileSync } from 'node:fs'; import { createRequire } from 'node:module'; import { resolve } from 'node:path'; import { pathToFileURL } from 'node:url';
const at = process.argv.indexOf('--sim'), SIM = at > 0 ? pathToFileURL(resolve(process.argv[at + 1]) + '/') : new URL('../app/src/sim/', import.meta.url), from = (f) => import(new URL(f, SIM).href);
const { ArmSim, person } = await from('arm.ts'), { Search } = await from('search.ts'), { PASS, TEA } = await from('world.ts'), rec = JSON.parse(readFileSync(new URL('./data/run.json', import.meta.url), 'utf8')), RUN = rec.hero;
if (!(TEA >= 2) || rec.tea !== TEA) { console.error(`run.json was recorded with tea estimate ${rec.tea ?? 1} and the simulator in ${SIM.pathname} has ${TEA ?? 1}. Both have to be the corrected one: run record.mjs first, with the same --sim.`); process.exit(1); }
const req = createRequire(new URL('../../package.json', SIM)), load = (await import(pathToFileURL(req.resolve('@mujoco/mujoco')).href)).default;
const sim = new ArmSim(await load(), 'right'), S = (who, seat, lean) => ({ who, seat, lean, side: 'right' });
const p = person(S('shosho', 0, 0)), isl = [0, 1, 2].map((k) => ({ s: new Search(4242 + k * 9176), n: 0, seed: 4242 + k * 9176 })), P = 48, paths = [], kinds = [], reach = []; let g0, win, tries = 0;
out: for (let it = 0; it < 200; it++) for (const I of isl) {
  if (I.s.generation >= 60) I.s = new Search(I.seed + ++I.n * 7001); const g = I.s.ask(), r = g.map((x) => sim.attempt(p, x, true)); I.s.tell(r.map((x) => x.fit)); const b = r.reduce((a, x, i) => (x.fit > r[a].fit ? i : a), 0), x = r[b]; tries += 16;
  for (const q of r) { const n = q.path.length / 3; for (let i = 0; i < P; i++) { const f = (i / (P - 1)) * (n - 1), a = Math.floor(f), c = Math.min(n - 1, a + 1), t = f - a; for (let k = 0; k < 3; k++) paths.push(q.path[a * 3 + k] * (1 - t) + q.path[c * 3 + k] * t); } kinds.push(q.spill > 0 ? 0 : q.touch > 0 ? 1 : 2); reach.push(q.reach); }
  if (x.reach < PASS.reach * 0.8 && x.spill === 0 && x.touch === 0 && !x.bend && x.faceSpeed < PASS.faceSpeed * 0.9 && sim.exam(p, g[b]).passed) { g0 = g[b]; win = tries - 16 + b; break out; }
}
const c = [0, 1, 2].map((k) => kinds.filter((x) => x === k).length); console.log({ tries, spilt: c[0], touched_only: c[1], clean: c[2], win, published: { tries: RUN.tries, spilt: RUN.spilt, touched: RUN.touched } }); if (!g0 || tries !== RUN.tries || c[0] !== RUN.spilt || g0.some((v, i) => v !== RUN.g[i])) throw new Error('not the same run');
writeFileSync(new URL('./data/paths.f32', import.meta.url), Buffer.from(new Float32Array(paths).buffer));
const miss = Object.fromEntries([['lean', S('shosho', 0, 8)], ['seat', S('shosho', 0.08, 0)], ['boy', S('baraka', 0, 0)]].map(([n, s]) => { const q = person(s), a = sim.attempt(q, g0, true); return [n, { reach: a.reach, touch: a.touch, lip: q.lip ?? null }]; })); console.log(miss);
writeFileSync(new URL('./data/paths.json', import.meta.url), JSON.stringify({ tea: TEA, tries, points: P, win, kinds, reach: reach.map((v) => Math.round(v * 1e4) / 1e4), miss }));
