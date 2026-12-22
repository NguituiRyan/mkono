// Every state the visitor can be in, and what they may choose there. Pure, so it can be tested without a screen.
import type { Exam, Genome } from '../sim/arm.ts';
import type { Setup } from '../sim/world.ts';
export type Phase = 'setup' | 'practice' | 'exam' | 'ready' | 'coming' | 'stopped' | 'atLips' | 'leaving' | 'done';
export type Act = 'person' | 'seat' | 'lean' | 'side' | 'practise' | 'quit' | 'sit' | 'bring' | 'change' | 'stop' | 'carryOn' | 'takeBack' | 'finished' | 'drinkMore' | 'again';
export interface Choice { act: Act; label: string }
export interface State { phase: Phase; setup: Setup; tries: number; spilt: number; touched: number; failed: number; g: Genome | null; exam: Exam | null; examOver: boolean; dir: 1 | -1; stopMs: number | null; slow: boolean; cups: number }
export type Event =
  | { e: 'act'; act: Act } | { e: 'set'; patch: Partial<Setup> } | { e: 'round'; tries: number; spilt: number; touched: number } | { e: 'failedTest' } | { e: 'passed'; g: Genome; exam: Exam }
  | { e: 'showTest' } | { e: 'testOver' } | { e: 'stoppedIn'; ms: number } | { e: 'arrived' } | { e: 'home' } | { e: 'slow' };

export const SEATS = [0, 0.02, 0.04, 0.06, 0.08], LEANS = [-8, -4, 0, 4, 8];
export const NAME = { shosho: 'Shosho', baraka: 'Baraka' } as const;
export const leanWords = (d: number) => (d === 0 ? 'Upright' : `${Math.abs(d) > 4 ? 'Leans' : 'Leans a little'} ${d > 0 ? 'left' : 'right'}`);
export const seatWords = (m: number) => (m === 0 ? 'No cushion' : `${Math.round(m * 100)} cm cushion`);
const next = <T,>(list: readonly T[], v: T) => list[(list.indexOf(v) + 1) % list.length];

export const start: State = { phase: 'setup', setup: { who: 'shosho', seat: 0, lean: 0, side: 'right' }, tries: 0, spilt: 0, touched: 0, failed: 0, g: null, exam: null, examOver: false, dir: 1, stopMs: null, slow: false, cups: 0 };
export const moving = (p: Phase) => p === 'coming' || p === 'leaving';

export function choices(s: State): Choice[] {
  const name = NAME[s.setup.who];
  switch (s.phase) {
    case 'setup': return [{ act: 'person', label: name }, { act: 'seat', label: seatWords(s.setup.seat) }, { act: 'lean', label: leanWords(s.setup.lean) }, { act: 'side', label: `Arm on the ${s.setup.side}` }, { act: 'practise', label: 'Start practising' }];
    case 'practice': return s.g ? [] : s.slow ? [{ act: 'practise', label: 'Start practising again' }, { act: 'quit', label: 'Change the person' }] : [{ act: 'quit', label: 'Stop practising' }];
    case 'exam': return s.examOver ? [{ act: 'sit', label: `${name} sits down` }, { act: 'change', label: 'Change the person' }] : [];
    case 'ready': return [{ act: 'bring', label: 'Bring the tea' }, { act: 'change', label: 'Change the person' }];
    case 'coming': case 'leaving': return [{ act: 'stop', label: 'Stop' }];
    case 'stopped': return s.dir === 1 ? [{ act: 'carryOn', label: 'Carry on' }, { act: 'takeBack', label: 'Take it back' }] : [{ act: 'carryOn', label: 'Carry on back' }, { act: 'bring', label: 'Bring it here' }];
    case 'atLips': return [{ act: 'finished', label: 'I’m done' }, { act: 'drinkMore', label: 'Keep drinking' }];
    case 'done': return [{ act: 'again', label: 'More tea' }, { act: 'change', label: 'Someone else' }];
  }
}
const fresh = { tries: 0, spilt: 0, touched: 0, failed: 0, g: null, exam: null, examOver: false, stopMs: null, slow: false, cups: 0 };

export function step(s: State, ev: Event): State {
  switch (ev.e) {
    case 'set': return s.phase === 'setup' ? { ...s, setup: { ...s.setup, ...ev.patch } } : s;
    case 'round': return s.phase === 'practice' && !s.g ? { ...s, tries: s.tries + ev.tries, spilt: s.spilt + ev.spilt, touched: s.touched + ev.touched } : s;
    case 'failedTest': return s.phase === 'practice' ? { ...s, failed: s.failed + 1 } : s;
    case 'passed': return s.phase === 'practice' ? { ...s, g: ev.g, exam: ev.exam, slow: false } : s;
    case 'slow': return s.phase === 'practice' && !s.g ? { ...s, slow: true } : s;
    case 'showTest': return s.phase === 'practice' && s.g ? { ...s, phase: 'exam', examOver: false } : s;
    case 'testOver': return s.phase === 'exam' ? { ...s, examOver: true } : s;
    case 'stoppedIn': return s.phase === 'stopped' && s.stopMs === null ? { ...s, stopMs: ev.ms } : s;
    case 'arrived': return s.phase === 'coming' ? { ...s, phase: 'atLips' } : s;
    case 'home': return s.phase === 'leaving' ? { ...s, phase: 'done', cups: s.cups + 1 } : s;
    case 'act': {
      if (!choices(s).some((c) => c.act === ev.act)) return s; // only what is on offer
      switch (ev.act) {
        case 'person': return { ...s, setup: { ...s.setup, who: s.setup.who === 'shosho' ? 'baraka' : 'shosho' } };
        case 'seat': return { ...s, setup: { ...s.setup, seat: next(SEATS, s.setup.seat) } };
        case 'lean': return { ...s, setup: { ...s.setup, lean: next(LEANS, s.setup.lean) } };
        case 'side': return { ...s, setup: { ...s.setup, side: s.setup.side === 'left' ? 'right' : 'left' } };
        case 'practise': return { ...s, ...fresh, phase: 'practice' };
        case 'quit': case 'change': return { ...s, ...fresh, phase: 'setup' };
        case 'sit': case 'again': return { ...s, phase: 'ready', stopMs: null };
        case 'bring': return { ...s, phase: 'coming', dir: 1, stopMs: null };
        case 'takeBack': case 'finished': return { ...s, phase: 'leaving', dir: -1, stopMs: null };
        case 'stop': return { ...s, phase: 'stopped', stopMs: null };
        case 'carryOn': return { ...s, phase: s.dir === 1 ? 'coming' : 'leaving', stopMs: null };
        case 'drinkMore': return s;
      }
    }
  }
}
