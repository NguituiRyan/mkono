// node src/sim/learn.test.mjs <shard> <shards> <seconds>: the app's real strategy. Three searches side by side, fresh start after 60 rounds, first to pass the bead test wins.
import load from '@mujoco/mujoco'; import { ArmSim, person } from './arm.ts'; import { Search } from './search.ts'; import { PASS } from './world.ts';
const [, , shard = '0', shards = '1', secs = '45'] = process.argv, mj = await load(), sims = { left: new ArmSim(mj, 'left'), right: new ArmSim(mj, 'right') }, T0 = performance.now(), out = []; let ok = 0, n = 0;
const people = [['shosho', 0, 0], ['baraka', 0.06, 8], ['shosho', 0.08, -8], ['baraka', 0, 0], ['shosho', 0.03, 8], ['baraka', 0.08, -8]];
for (let i = +shard; i < 60; i += +shards) {
  if (performance.now() - T0 > +secs * 1000) break; n++; const [who, seat, lean] = people[i % 6], side = i % 4 < 2 ? 'right' : 'left', p = person({ who, seat, lean, side }), sim = sims[side], isl = [0, 1, 2].map((k) => ({ s: new Search(i * 1013 + k * 77 + 5), k })); let win = null, tries = 0, exams = 0, failed = 0;
  while (!win && tries < 2400) { for (const I of isl) { if (I.s.generation >= 60) I.s = new Search(i * 1013 + ++I.k * 7001); const g = I.s.ask(), r = g.map((x) => sim.attempt(p, x)); I.s.tell(r.map((x) => x.fit)); const b = r.reduce((a, x, j) => (x.fit > r[a].fit ? j : a), 0), x = r[b]; if (!win && x.reach < PASS.reach * 0.8 && x.spill === 0 && x.touch === 0 && x.faceSpeed < PASS.faceSpeed * 0.9) { exams++; const e = sim.exam(p, g[b]); if (e.passed) win = e; else failed++; } } tries += 16; }
  if (win) ok++; out.push(`${who}/${side}/seat${seat}/lean${lean}: ${win ? `pass after ${tries} tries per search, exams ${exams}, ${win.dur.toFixed(1)}s, ${(win.reach * 100).toFixed(1)}cm, ${win.faceSpeed.toFixed(2)}m/s, beads ${win.kept}` : 'FAIL'}`);
}
console.log(out.join('\n') + `\nshard ${shard}: ${ok}/${n}`);
