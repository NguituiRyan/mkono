import { ARM } from '../sim/world.ts';
/** The simple shapes the physics gives the arm, for showing in "How it's made". Copied from the model text in sim/arm.ts; a flow test checks that they still match. Metres. */
export const SHAPES = { base: { r: 0.05, half: 0.015 }, upper: { r: 0.03, len: ARM.upper }, fore: { r: 0.025, len: ARM.fore }, hand: { r: 0.014, len: 0.05 } };
