import type { Made, Model } from '../flow/made.ts';
import type { Setup } from '../sim/world.ts';
/** The colour of each practice path. The scene draws with these and the key on the panel shows the same ones. Green is light so that it stands out from the teal wall. */
export const TRAIL = { spilt: '#D9381E', touched: '#F2A81D', clean: '#4CC27A' } as const;
/** A place on the canvas, in CSS pixels from its top left corner. */
export interface Box { x: number; y: number; w: number; h: number }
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
  /** Draws the route the tip of the straw took. result decides the colour. */
  addTrail(path: number[], result: 'spilt' | 'touched' | 'clean' | 'passed'): void;
  clearTrails(): void;
  /** A splash of tea from wherever the cup is now. */
  splash(): void;
  setView(v: 'whole' | 'arm' | 'face'): void;
  setCalm(reducedMotion: boolean): void;
  /** "How it's made": shows one model instead of the room, or null to go back. The room keeps its place meanwhile. */
  setMade(v: Made | null): void;
  /** Where that model should stand. */
  placeMade(b: Box): void;
  /** A drag across it, in CSS pixels. */
  turnMade(dx: number, dy: number): void;
  /** A small name tag that the scene keeps next to its model in the room. null takes it away. */
  setTag(k: Model, el: HTMLElement | null): void;
  resize(): void;
  dispose(): void;
}
