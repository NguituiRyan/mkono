// Shared layout for the physics and the picture. Metres. x = the way the chair faces, y = the person's left, z = up.
export type V3 = [number, number, number];
export type Who = 'shosho' | 'baraka';
export type Side = 'left' | 'right';
export interface Setup { who: Who; seat: number; lean: number; side: Side } // seat: extra cushion height (m). lean: sideways, degrees, + is to their left
export interface Capsule { a: V3; b: V3; r: number }
export interface Person { lip: V3; head: V3; keepOut: Capsule[] }

export const TRAY = { x: 0.47, y: 0, half: [0.17, 0.33] as const, top: 0.745 };
export const ARM = { x: 0.36, y: 0.26, z: 0.745, shoulder: 0.05, upper: 0.30, fore: 0.28, cup: 0.098, cupDrop: 0.045 };
export const CUP = { r: 0.034, h: 0.085, strawUp: 0.15, strawOut: 0.07 };
export const KETTLE: V3 = [0.55, 0.19, 0.745]; // y flips with the side the arm is on
export const BEADS = 14;
export const PASS = { reach: 0.015, faceSpeed: 0.35 }; // metres, metres per second
export const DT = 0.005;
export const sideSign = (s: Side) => (s === 'left' ? 1 : -1);

const HIP: V3 = [0, 0, 0.62];
const BODY: Record<Who, { lip: V3; head: V3; keepOut: Capsule[] }> = {
  shosho: { lip: [0.112, 0, 1.13], head: [-0.005, 0, 1.185], keepOut: [
    { a: [-0.02, 0, 1.17], b: [-0.045, 0, 1.29], r: 0.115 }, { a: [-0.07, 0, 0.68], b: [-0.075, 0, 0.95], r: 0.15 },
    ...[1, -1].flatMap((s): Capsule[] => [{ a: [-0.075, s * 0.15, 0.935], b: [-0.045, s * 0.215, 0.79], r: 0.062 }, { a: [-0.045, s * 0.215, 0.77], b: [0.16, s * 0.1, 0.728], r: 0.045 }])] },
  baraka: { lip: [0.118, 0, 0.995], head: [0.01, 0, 1.045], keepOut: [
    { a: [0, 0, 1.03], b: [-0.02, 0, 1.09], r: 0.108 }, { a: [-0.06, 0, 0.62], b: [-0.055, 0, 0.825], r: 0.115 },
    ...[1, -1].flatMap((s): Capsule[] => [{ a: [-0.055, s * 0.105, 0.83], b: [-0.03, s * 0.17, 0.71], r: 0.05 }, { a: [-0.03, s * 0.17, 0.7], b: [0.12, s * 0.1, 0.675], r: 0.038 }])] },
};
/** Lean about the hips, then lift by the cushion. The picture uses exactly the same transform. */
export function place(p: V3, s: Setup): V3 {
  const a = (-s.lean * Math.PI) / 180, y = p[1] - HIP[1], z = p[2] - HIP[2];
  return [p[0], HIP[1] + y * Math.cos(a) - z * Math.sin(a), HIP[2] + y * Math.sin(a) + z * Math.cos(a) + s.seat];
}
export function personFor(s: Setup): Person {
  const b = BODY[s.who];
  return { lip: place(b.lip, s), head: place(b.head, s), keepOut: b.keepOut.map((c) => ({ a: place(c.a, s), b: place(c.b, s), r: c.r })) };
}
export function distToCapsule(p: V3, c: Capsule): number {
  const ab = [c.b[0] - c.a[0], c.b[1] - c.a[1], c.b[2] - c.a[2]], ap = [p[0] - c.a[0], p[1] - c.a[1], p[2] - c.a[2]];
  const t = Math.max(0, Math.min(1, (ab[0] * ap[0] + ab[1] * ap[1] + ab[2] * ap[2]) / (ab[0] ** 2 + ab[1] ** 2 + ab[2] ** 2)));
  return Math.hypot(ap[0] - ab[0] * t, ap[1] - ab[1] * t, ap[2] - ab[2] * t) - c.r;
}
