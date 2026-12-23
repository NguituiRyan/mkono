// Every state the visitor can be in, and what they may choose there. Pure, so it can be tested without a screen.
import type { Exam, Genome } from '../sim/arm.ts';
import type { Setup } from '../sim/world.ts';
export type Phase = 'setup' | 'practice' | 'exam' | 'ready' | 'coming' | 'near' | 'stopped' | 'atLips' | 'leaving' | 'done';
export type Act = 'person' | 'seat' | 'lean' | 'side' | 'practise' | 'quit' | 'sit' | 'bring' | 'change' | 'stop' | 'carryOn' | 'takeBack' | 'comeCloser' | 'finished' | 'drinkMore' | 'again' | 'made';
export interface Choice { act: Act; label: string }
/** The best practice try so far, exactly as the physics scored it. reach: where the straw ended, in metres from the lips. */
export interface Best { fit: number; reach: number; spill: number; touch: number }
/** The tea on the live trip so far, by the physics worker’s estimate. worst: how far it rocked, where 1 is the spill limit. over: seconds past that limit. */
export interface Tea { worst: number; over: number }
export interface State { phase: Phase; setup: Setup; tries: number; spilt: number; touched: number; failed: number; best: Best | null; g: Genome | null; exam: Exam | null; examOver: boolean; dir: 1 | -1; /** "Come closer" has been said, so the arm doesn't wait near the face a second time. */ closer: boolean; stopMs: number | null; tea: Tea | null; /** The straw got to the lips on this trip. */ drank: boolean; slow: boolean; cups: number }
export type Event =
  | { e: 'act'; act: Act } | { e: 'set'; patch: Partial<Setup> } | { e: 'round'; tries: number; spilt: number; touched: number; best: Best } | { e: 'failedTest' } | { e: 'passed'; g: Genome; exam: Exam }
  | { e: 'showTest' } | { e: 'testOver' } | { e: 'stoppedIn'; ms: number } | { e: 'tea'; tea: Tea } | { e: 'near' } | { e: 'arrived' } | { e: 'home' } | { e: 'slow' };

export const SEATS = [0, 0.02, 0.04, 0.06, 0.08], LEANS = [-8, -4, 0, 4, 8];
export const NAME = { shosho: 'Shosho', baraka: 'Baraka' } as const;
export const leanWords = (d: number) => (d === 0 ? 'Upright' : `${Math.abs(d) > 4 ? 'Leans' : 'Leans a little'} ${d > 0 ? 'left' : 'right'}`);
export const seatWords = (m: number) => (m === 0 ? 'No cushion' : `${Math.round(m * 100)} cm cushion`);
/** What the practice panel says about the best try. Every number comes from the physics. */
export const bestWords = (b: Best) => `${b.reach >= 0.0995 ? Math.round(b.reach * 100) : (b.reach * 100).toFixed(1)} cm from the lips`;
export const bestFault = (b: Best) => (b.spill > 0 ? 'but it spilt' : b.touch > 0 ? 'but it touched' : 'and nothing spilt');
/** The tea result of a trip or a stop. Only the estimate that came with the live arm, and a spill is always said. */
export const teaWords = (t: Tea) => (t.worst > 1 ? `By the estimate, the tea would have spilt${t.over >= 0.05 ? `. It was past the limit for ${t.over.toFixed(2)} seconds` : ''}.` : `By the estimate, nothing spilt. The tea rocked up to ${Math.floor(t.worst * 100)}% of the way to spilling.`);
const next = <T,>(list: readonly T[], v: T) => list[(list.indexOf(v) + 1) % list.length];

export const start: State = { phase: 'setup', setup: { who: 'shosho', seat: 0, lean: 0, side: 'right' }, tries: 0, spilt: 0, touched: 0, failed: 0, best: null, g: null, exam: null, examOver: false, dir: 1, closer: false, stopMs: null, tea: null, drank: false, slow: false, cups: 0 };
export const moving = (p: Phase) => p === 'coming' || p === 'leaving';
/** Stop was pressed and the arm is still coming to rest. Until it has, every press means Stop again. */
export const settling = (s: State) => s.phase === 'stopped' && s.stopMs === null;
const TRIP: readonly Phase[] = ['coming', 'near', 'stopped', 'atLips', 'leaving', 'done'];
export const onTrip = (p: Phase) => TRIP.includes(p);

const MADE: Choice = { act: 'made', label: 'How it’s made' }; // opens a view of its own (flow/made.ts) and leaves everything here as it was
export function choices(s: State): Choice[] {
  const name = NAME[s.setup.who];
  switch (s.phase) {
    case 'setup': return [{ act: 'person', label: name }, { act: 'seat', label: seatWords(s.setup.seat) }, { act: 'lean', label: leanWords(s.setup.lean) }, { act: 'side', label: `Arm on the ${s.setup.side}` }, { act: 'practise', label: 'Start practising' }, MADE];
    case 'practice': return s.g ? [] : s.slow ? [{ act: 'practise', label: 'Start practising again' }, { act: 'quit', label: 'Change the person' }] : [{ act: 'quit', label: 'Stop practising' }];
    case 'exam': return s.examOver ? [{ act: 'sit', label: `${name} sits down` }, { act: 'change', label: 'Change the person' }] : [];
    case 'ready': return [{ act: 'bring', label: 'Bring the tea' }, { act: 'change', label: 'Change the person' }];
    case 'coming': case 'leaving': return [{ act: 'stop', label: 'Stop' }];
    case 'near': return [{ act: 'comeCloser', label: 'Come closer' }, { act: 'takeBack', label: 'Take it back' }];
    case 'stopped': return s.dir === 1 ? [{ act: 'carryOn', label: 'Carry on' }, { act: 'takeBack', label: 'Take it back' }] : [{ act: 'carryOn', label: 'Carry on back' }, { act: 'bring', label: 'Bring it here' }];
    case 'atLips': return [{ act: 'finished', label: 'I’m done' }, { act: 'drinkMore', label: 'Keep drinking' }];
    case 'done': return [{ act: 'again', label: s.drank ? 'More tea' : 'Try again' }, { act: 'change', label: 'Someone else' }, MADE];
  }
}
const fresh = { tries: 0, spilt: 0, touched: 0, failed: 0, best: null, g: null, exam: null, examOver: false, stopMs: null, tea: null, drank: false, slow: false, cups: 0 };

export function step(s: State, ev: Event): State {
  switch (ev.e) {
    case 'set': return s.phase === 'setup' ? { ...s, setup: { ...s.setup, ...ev.patch } } : s;
    case 'round': return s.phase === 'practice' && !s.g ? { ...s, tries: s.tries + ev.tries, spilt: s.spilt + ev.spilt, touched: s.touched + ev.touched, best: s.best && s.best.fit >= ev.best.fit ? s.best : ev.best } : s;
    case 'failedTest': return s.phase === 'practice' ? { ...s, failed: s.failed + 1 } : s;
    case 'passed': return s.phase === 'practice' ? { ...s, g: ev.g, exam: ev.exam, slow: false } : s;
    case 'slow': return s.phase === 'practice' && !s.g ? { ...s, slow: true } : s;
    case 'showTest': return s.phase === 'practice' && s.g ? { ...s, phase: 'exam', examOver: false } : s;
    case 'testOver': return s.phase === 'exam' ? { ...s, examOver: true } : s;
    case 'stoppedIn': return s.phase === 'stopped' && s.stopMs === null ? { ...s, stopMs: ev.ms } : s;
    case 'near': return s.phase === 'coming' && !s.closer ? { ...s, phase: 'near' } : s; // holding still a little way from the face
    case 'arrived': return s.phase === 'coming' ? { ...s, phase: 'atLips', drank: true } : s;
    case 'tea': return onTrip(s.phase) && !(s.tea && s.tea.worst > ev.tea.worst) ? { ...s, tea: ev.tea } : s; // the worst so far never gets better
    case 'home': return s.phase === 'leaving' ? { ...s, phase: 'done', cups: s.cups + (s.drank ? 1 : 0) } : s;
    case 'act': {
      if (!choices(s).some((c) => c.act === ev.act)) return s; // only what is on offer
      switch (ev.act) {
        case 'person': return { ...s, setup: { ...s.setup, who: s.setup.who === 'shosho' ? 'baraka' : 'shosho' } };
        case 'seat': return { ...s, setup: { ...s.setup, seat: next(SEATS, s.setup.seat) } };
        case 'lean': return { ...s, setup: { ...s.setup, lean: next(LEANS, s.setup.lean) } };
        case 'side': return { ...s, setup: { ...s.setup, side: s.setup.side === 'left' ? 'right' : 'left' } };
        case 'practise': return { ...s, ...fresh, phase: 'practice' };
        case 'quit': case 'change': return { ...s, ...fresh, phase: 'setup' };
        case 'sit': case 'again': return { ...s, phase: 'ready', stopMs: null, tea: null, drank: false };
        case 'bring': return { ...s, phase: 'coming', dir: 1, closer: false, stopMs: null };
        case 'comeCloser': return { ...s, phase: 'coming', dir: 1, closer: true, stopMs: null };
        case 'takeBack': case 'finished': return { ...s, phase: 'leaving', dir: -1, stopMs: null };
        case 'stop': return { ...s, phase: 'stopped', stopMs: null };
        case 'carryOn': return { ...s, phase: s.dir === 1 ? 'coming' : 'leaving', stopMs: null };
        case 'drinkMore': case 'made': return s;
      }
    }
  }
}
