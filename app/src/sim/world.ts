// Shared layout for the physics and the picture. Metres. x = the way the chair faces, y = the person's left, z = up.
export type V3 = [number, number, number];
export type Who = 'shosho' | 'baraka';
export type Side = 'left' | 'right';
export interface Setup { who: Who; seat: number; lean: number; side: Side } // seat: extra cushion height (m). lean: sideways, degrees, + is to their left
export interface Capsule { a: V3; b: V3; r: number }
export interface Person { lip: V3; head: V3; keepOut: Capsule[] }

export const TRAY = { x: 0.47, y: 0, half: [0.17, 0.33] as const, top: 0.745 };
export const ARM = { x: 0.36, y: 0.26, z: 0.745, shoulder: 0.05, upper: 0.30, fore: 0.28, cup: 0.098, cupDrop: 0.045 };
export const CUP = { r: 0.034, h: 0.085, strawUp: 0.15, strawOut: 0.07, tea: 0.035 }; // tea: the middle of a full cup, above its base
export const KETTLE: V3 = [0.55, 0.19, 0.745]; // y flips with the side the arm is on
export const BEADS = 14;
export const PASS = { reach: 0.015, faceSpeed: 0.35, pause: 0.07, halt: 0.5 }; // metres, metres per second, metres, seconds. pause: at the pause before the face the straw may stand no nearer to the lips than this. halt: in the Stop check, the longest the arm may take from the press until the straw is slower than 1 cm/s
export const PAUSE = { before: 0.1, pace: 0.5 }; // the pause before the face, when the app asks for it: metres from the lips, then the share of the practised pace for the last part
export const DT = 0.005;
/** Which tea estimate this code uses. 1: until 22 Dec 2026, pushed by the straw's tip, with the cup's tilt added the wrong way round. 2: pushed from the middle of the tea, with the tilt taken off. Recordings and results carry this number, because spill counts from different estimates can't be compared. */
export const TEA = 2;
/** The four motors, base to wrist. kp, kv: how stiffly they hold and how much they damp. most: the torque limit in Nm.
 *  range: how far each joint can turn, in degrees, for an arm on the right (the base is mirrored on the left); null means no stops are modelled. No joint turns more than half a circle, so a cable along the arm never winds up.
 *  Base: from straight ahead, past the tray and the person's front, to straight behind. Shoulder: 90 either way from upright. Elbow: from straight to 20 short of folded flat. Wrist: 90 either way from in line with the forearm, which is -90.
 *  spare: how many degrees before its stops a movement has to stay. A movement that asks for more scores worse the further it goes, and is never accepted.
 *  Set 23 Dec 2026. Before, the limits were 12, 15, 10 and 5 Nm and the joints had no stops. */
export const MOTORS: { kp: number[]; kv: number[]; most: number[]; range: [number, number][] | null; spare: number } = { kp: [60, 90, 60, 20], kv: [5, 7, 5, 1.5], most: [4, 7, 5, 2.5], range: [[0, 180], [-90, 90], [0, 160], [-180, 0]], spare: 5 };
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
