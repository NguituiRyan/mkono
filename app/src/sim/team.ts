// The app's side of the background threads. The interface talks to this and never to MuJoCo directly.
import type { Exam, Genome, Live, Score } from './arm.ts';
import type { Setup, Side } from './world.ts';
export interface Round { tries: number; spilt: number; touched: number; best: Score; bestG: Genome; sample: Score; sampleG: Genome; fresh: number }
export interface Replay { fps: number; joints: Float32Array; slosh: Float32Array; spillAt: number }
export interface LearnHandlers { onRound(r: Round): void; /** The first movement to pass the bead test. Learning has already stopped. */ onPassed(g: Genome, e: Exam): void; /** A movement met the practice bar but failed the bead test. Learning carries on. */ onFailed(e: Exam): void }
export class Team {
  private crew: Worker[] = []; private job = 0; private handlers?: LearnHandlers; private waiting = new Map<number, (r: Replay) => void>(); private next = 1;
  /** Resolves when the physics has loaded; rejects if it cannot (very old browser). */
  readonly ready: Promise<void>; onState?: (s: Live) => void;
  constructor(size = Math.max(1, Math.min(3, (navigator.hardwareConcurrency || 4) - 1))) {
    this.ready = Promise.all(Array.from({ length: size }, (_, i) => new Promise<void>((ok, no) => {
      const w = new Worker(new URL('./worker.ts', import.meta.url), { type: 'module' }); this.crew.push(w); w.onerror = (e) => no(new Error(e.message));
      w.onmessage = ({ data: m }) => {
        if (m.t === 'ready') ok(); else if (m.t === 'broken') no(new Error(m.message)); else if (m.t === 'state' && i === 0) this.onState?.(m);
        else if (m.t === 'replay') { this.waiting.get(m.id)?.(m); this.waiting.delete(m.id); }
        else if (m.job !== this.job) return; else if (m.t === 'round') this.handlers?.onRound(m);
        else if (m.t === 'exam') { if (m.exam.passed) { this.halt(); this.handlers?.onPassed(m.g, m.exam); } else this.handlers?.onFailed(m.exam); }
      };
    }))).then(() => undefined);
  }
  learn(setup: Setup, handlers: LearnHandlers, seed = (Math.random() * 1e9) | 0) { this.job++; this.handlers = handlers; this.crew.forEach((w, i) => w.postMessage({ t: 'learn', job: this.job, setup, seed: seed + i * 77 })); }
  halt() { this.job++; this.crew.forEach((w) => w.postMessage({ t: 'halt' })); }
  /** Joint angles for one practice try, to play back on screen. */
  replay(side: Side, g: Genome): Promise<Replay> { const id = this.next++, w = this.crew[this.crew.length - 1]; return new Promise((ok) => { this.waiting.set(id, ok); w.postMessage({ t: 'replay', id, side, g }); }); }
  /** Start the live arm at rest over the tray. States then arrive through onState about 60 times a second. */
  live(setup: Setup, g: Genome) { this.crew[0].postMessage({ t: 'live', setup, g }); }
  go(dir: 1 | -1) { this.crew[0].postMessage({ t: 'go', dir }); }
  stop() { this.crew[0].postMessage({ t: 'stop' }); }
  endLive() { this.crew[0].postMessage({ t: 'end' }); }
  dispose() { this.crew.forEach((w) => w.terminate()); }
}
