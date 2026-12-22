import { describe, expect, it } from 'vitest';
import { choices, start, step } from './machine.ts';
import type { Act, State } from './machine.ts';
import { meaning } from './switch.ts';
const act = (s: State, a: Act) => step(s, { e: 'act', act: a }), exam = { kept: 14, reach: 0.008, faceSpeed: 0.2, touch: 0, passed: true, dur: 3, fps: 50, joints: new Float32Array(), beads: new Float32Array() };
const learnt = () => step(step(step(act(start, 'practise'), { e: 'round', tries: 16, spilt: 9, touched: 2 }), { e: 'passed', g: [1], exam }), { e: 'showTest' });
describe('the visit', () => {
  it('goes from practice to tea and back, and only the person ends it', () => {
    let s = step(learnt(), { e: 'testOver' }); expect(s.phase).toBe('exam'); s = act(s, 'sit'); expect(s.phase).toBe('ready'); s = act(s, 'bring'); s = step(s, { e: 'arrived' }); expect(s.phase).toBe('atLips');
    expect(act(s, 'drinkMore').phase).toBe('atLips'); s = act(s, 'finished'); expect(s.phase).toBe('leaving'); s = step(s, { e: 'home' }); expect(s).toMatchObject({ phase: 'done', cups: 1, tries: 16, spilt: 9 });
  });
  it('never seats anyone before the bead test has been passed', () => { expect(act(act(start, 'practise'), 'sit').phase).toBe('practice'); expect(step(act(start, 'practise'), { e: 'showTest' }).phase).toBe('practice'); expect(act(learnt(), 'sit').phase).toBe('exam'); });
  it('stops, then carries on the same way or goes back', () => { let s = act(act(step(learnt(), { e: 'testOver' }), 'sit'), 'bring'); s = act(s, 'stop'); expect(s.phase).toBe('stopped'); expect(step(s, { e: 'arrived' }).phase).toBe('stopped'); expect(act(s, 'carryOn').phase).toBe('coming'); const b = act(act(s, 'takeBack'), 'stop'); expect(b.phase).toBe('stopped'); expect(act(b, 'carryOn').phase).toBe('leaving'); });
  it('forgets the lesson when the person changes', () => { const s = act(act(step(learnt(), { e: 'testOver' }), 'sit'), 'change'); expect(s).toMatchObject({ phase: 'setup', g: null, tries: 0 }); });
  it('steps through every seat height and comes round again', () => { let s = start; const seen = new Set<number>(); for (let i = 0; i < 5; i++) { seen.add(s.setup.seat); s = act(s, 'seat'); } expect(seen.size).toBe(5); expect(s.setup.seat).toBe(0); });
  it('always leaves something to choose, except while the test plays', () => { for (const p of ['setup', 'practice', 'ready', 'coming', 'stopped', 'atLips', 'leaving', 'done'] as const) expect(choices({ ...start, phase: p }).length).toBeGreaterThan(0); });
});
describe('one switch', () => {
  const c = { moving: false, oneSwitch: true, sheetOpen: false, sinceStop: 1e9 }, key = (k: string, o = {}) => ({ kind: 'key' as const, key: k, onControl: false, ...o }), tap = { kind: 'pointer' as const, onControl: false };
  it('stops on any key or tap while the arm moves, switch mode on or off, even over a button', () => { for (const oneSwitch of [true, false]) { const m = { ...c, moving: true, oneSwitch }; for (const p of [key('x'), key(' '), key('Tab'), key('Escape'), tap, { ...tap, onControl: true }, key('Enter', { onControl: true })]) expect(meaning(p, m)).toBe('stop'); } });
  it('ignores modifier keys and held-down keys', () => { expect(meaning(key('Shift'), { ...c, moving: true })).toBe('normal'); expect(meaning(key(' ', { repeat: true }), { ...c, moving: true })).toBe('ignore'); });
  it('does nothing else with the press that stopped the arm', () => { expect(meaning(key(' '), { ...c, sinceStop: 200 })).toBe('ignore'); expect(meaning(tap, { ...c, sinceStop: 349 })).toBe('ignore'); expect(meaning(key(' '), { ...c, sinceStop: 351 })).toBe('choose'); });
  it('lets a focused button mean itself', () => { expect(meaning(key('Enter', { onControl: true }), c)).toBe('normal'); });
  it('chooses with space, enter or a tap, and only in switch mode', () => { for (const p of [key(' '), key('Enter'), tap]) { expect(meaning(p, c)).toBe('choose'); expect(meaning(p, { ...c, oneSwitch: false })).toBe('normal'); expect(meaning(p, { ...c, sheetOpen: true })).toBe('normal'); } expect(meaning(key('a'), c)).toBe('normal'); });
});
