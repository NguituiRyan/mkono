// One background thread. Three run side by side, each with its own search; one of them also drives the live arm.
import load from '@mujoco/mujoco';
import wasmUrl from '@mujoco/mujoco/mujoco.wasm?url';
import { ArmSim } from './arm.ts';
import type { Genome, Pause, Score } from './arm.ts';
import { Search } from './search.ts';
import { PASS, personFor } from './world.ts';
import type { Setup, Side } from './world.ts';

type In =
  | { t: 'learn'; job: number; setup: Setup; seed: number }
  | { t: 'halt' }
  | { t: 'replay'; id: number; side: Side; g: Genome }
  | { t: 'live'; setup: Setup; g: Genome; pause?: Omit<Pause, 'lip'> }
  | { t: 'go'; dir: 1 | -1; closer: boolean }
  | { t: 'stop'; id: number }
  | { t: 'end' };
const post = (m: unknown, move: Transferable[] = []) => (self as unknown as Worker).postMessage(m, move);
const mj = load({ locateFile: () => wasmUrl } as never);
const sims: Partial<Record<Side, ArmSim>> = {};
const simFor = async (side: Side) => (sims[side] ??= new ArmSim(await mj, side));
mj.then(() => post({ t: 'ready' }), (e: unknown) => post({ t: 'broken', message: String(e) }));

let job = 0, timer = 0;
const good = (x: Score) => x.reach < PASS.reach * 0.8 && x.spill === 0 && x.touch === 0 && !x.bend && x.faceSpeed < PASS.faceSpeed * 0.9;

async function learn(id: number, setup: Setup, seed: number) {
  const sim = await simFor(setup.side), p = personFor(setup); let s = new Search(seed), fresh = 0;
  while (job === id) {
    if (s.generation >= 60) s = new Search(seed + ++fresh * 7001);
    const g = s.ask(), r = g.map((x, i) => sim.attempt(p, x, i < 2)); s.tell(r.map((x) => x.fit));
    const b = r.reduce((a, x, i) => (x.fit > r[a].fit ? i : a), 0), best = r[b];
    if (!best.path) best.path = sim.attempt(p, g[b], true).path;
    post({ t: 'round', job: id, tries: g.length, spilt: r.filter((x) => x.spill > 0).length, touched: r.filter((x) => x.touch > 0).length, best, bestG: g[b], sample: r[0], sampleG: g[0], fresh });
    if (good(best)) { const e = sim.exam(p, g[b]); post({ t: 'exam', job: id, g: g[b], exam: e }, [e.joints.buffer, e.beads.buffer]); if (e.passed) return; }
    await new Promise((ok) => setTimeout(ok, 0)); // let a 'halt' through
  }
}
self.onmessage = async (ev: MessageEvent<In>) => {
  const m = ev.data;
  if (m.t === 'learn') { job = m.job; clearInterval(timer); void learn(m.job, m.setup, m.seed); }
  else if (m.t === 'halt') job = -1;
  else if (m.t === 'replay') { const r = (await simFor(m.side)).replay(m.g); post({ t: 'replay', id: m.id, ...r }, [r.joints.buffer, r.slosh.buffer]); }
  else if (m.t === 'live') {
    job = -1; clearInterval(timer); const sim = await simFor(m.setup.side); sim.liveStart(m.g, m.pause && { lip: personFor(m.setup).lip, ...m.pause }); let last = performance.now();
    timer = self.setInterval(() => { const now = performance.now(), dt = Math.min(0.05, (now - last) / 1000); last = now; post({ t: 'state', ...sim.liveStep(dt), heard }); }, 16);
    live = sim;
  } else if (m.t === 'go') live?.liveGo(m.dir, m.closer);
  else if (m.t === 'stop') { live?.liveStop(); heard = m.id; }
  else if (m.t === 'end') { clearInterval(timer); live = undefined; }
};
let live: ArmSim | undefined, heard = 0; // heard: the last Stop the arm has acted on, sent back with every state
