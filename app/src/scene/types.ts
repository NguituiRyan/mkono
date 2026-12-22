import type { Setup } from '../sim/world.ts';
/** What the interface may ask of the 3D picture. Implemented in stage.ts. */
export interface StageApi {
  /** Resolves when the models are on screen. onProgress gets 0..1. */
  load(onProgress?: (p: number) => void): Promise<void>;
  setSetup(s: Setup): void;
  /** hidden: empty chair. ghost: an outline of the space the person will take up. here: the person is in the chair. */
  setPerson(mode: 'hidden' | 'ghost' | 'here'): void;
  /** Four joint angles, plus how far the tea has tilted. */
  setArm(q: ArrayLike<number>, slosh?: readonly [number, number]): void;
  /** Resting pose over the tray. */
  restArm(): void;
  /** Tea left in the cup, 0..1. */
  setTea(level: number): void;
  /** Bead positions, x y z for each of the 14, or null to put the tea back. */
  setBeads(p: ArrayLike<number> | null): void;
  /** Draws the route the straw took. result decides the colour. */
  addTrail(path: number[], result: 'spilt' | 'touched' | 'clean' | 'passed'): void;
  clearTrails(): void;
  /** A splash of tea from wherever the cup is now. */
  splash(): void;
  setView(v: 'whole' | 'arm' | 'face'): void;
  setCalm(reducedMotion: boolean): void;
  resize(): void;
  dispose(): void;
}
