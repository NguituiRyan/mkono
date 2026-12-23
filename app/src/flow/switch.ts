// What one press means. A press can come from a key, a tap, or a switch adapter that types Space or Enter.
export const GUARD = 350; // ms after a stop in which nothing else is accepted, so one press can't stop the arm and also choose something
export interface Press { kind: 'key' | 'pointer'; key?: string; repeat?: boolean; onControl: boolean }
export interface Context { moving: boolean; oneSwitch: boolean; sheetOpen: boolean; /** Tries are being counted, and stopping would throw them away. */ practising: boolean; sinceStop: number }
export type Meaning = 'stop' | 'choose' | 'ignore' | 'normal';
export function meaning(p: Press, c: Context): Meaning {
  if (p.repeat) return c.moving || c.sinceStop < GUARD ? 'ignore' : 'normal';
  if (c.moving) return 'stop'; // anything at all stops the arm, Shift, Ctrl and Alt included
  if (c.sinceStop < GUARD) return 'ignore';
  if (c.sheetOpen || p.onControl || !c.oneSwitch) return 'normal'; // a focused or tapped button always means itself
  if (p.kind === 'pointer') return c.practising ? 'normal' : 'choose'; // a stray tap on the picture must not wipe the practice; the button, Space, Enter and a switch still end it
  return p.key === ' ' || p.key === 'Enter' ? 'choose' : 'normal';
}
