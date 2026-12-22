// What one press means. A press can come from a key, a tap, or a switch adapter that types Space or Enter.
export const GUARD = 350; // ms after a stop in which nothing else is accepted, so one press can't stop the arm and also choose something
export interface Press { kind: 'key' | 'pointer'; key?: string; repeat?: boolean; onControl: boolean }
export interface Context { moving: boolean; oneSwitch: boolean; sheetOpen: boolean; sinceStop: number }
export type Meaning = 'stop' | 'choose' | 'ignore' | 'normal';
const QUIET = ['Shift', 'Control', 'Alt', 'Meta', 'CapsLock', 'AltGraph', 'NumLock', 'ContextMenu'];
export function meaning(p: Press, c: Context): Meaning {
  if (p.repeat) return c.moving || c.sinceStop < GUARD ? 'ignore' : 'normal';
  if (c.moving) return p.kind === 'key' && QUIET.includes(p.key ?? '') ? 'normal' : 'stop'; // anything at all stops the arm
  if (c.sinceStop < GUARD) return 'ignore';
  if (c.sheetOpen || p.onControl || !c.oneSwitch) return 'normal'; // a focused or tapped button always means itself
  return p.kind === 'pointer' || p.key === ' ' || p.key === 'Enter' ? 'choose' : 'normal';
}
