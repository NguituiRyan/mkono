// node src/sim/bench.test.mjs <shard> <shards>: how many tries a random start needs before a movement meets the practice bar
import load from '@mujoco/mujoco'; import { ArmSim, person } from './arm.ts'; import { Search } from './search.ts'; import { PASS } from './world.ts';
const [, , shard = '0', shards = '1', cap = '60', secs = '50'] = process.argv, mj = await load(), sims = { left: new ArmSim(mj, 'left'), right: new ArmSim(mj, 'right') }, T0 = performance.now(), out = []; let tries = 0;
const people = [['shosho', 0, 0], ['baraka', 0, 0], ['shosho', 0.08, -8], ['baraka', 0.06, 8]];
for (let i = +shard; i < 40; i += +shards) { if (performance.now() - T0 > +secs * 1000) break; const [who, seat, lean] = people[i % 4], side = i % 3 ? 'right' : 'left', p = person({ who, seat, lean, side }), s = new Search(1000 + i * 77); let hit = 0, last;
  while (s.generation < +cap && !hit) { const g = s.ask(), r = g.map((x) => sims[side].attempt(p, x)); tries += 16; s.tell(r.map((x) => x.fit)); last = r.reduce((a, x) => (x.fit > a.fit ? x : a)); if (r.some((x) => x.reach < PASS.reach * 0.8 && x.spill === 0 && x.touch === 0 && x.faceSpeed < PASS.faceSpeed * 0.9)) hit = s.generation * 16; }
  out.push(`${i}:${who[0]}${hit || `X(r${(last.reach * 100).toFixed(0)} s${last.spill.toFixed(1)} f${last.faceSpeed.toFixed(2)} t${last.touch.toFixed(1)})`}`); }
console.log(out.join(' ') + ` | ${(tries / (performance.now() - T0) * 1000).toFixed(0)} tries/s`);
