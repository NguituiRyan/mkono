import { describe, expect, it } from 'vitest';
import { bestFault, bestWords, choices, moving, settling, start, step, teaWords } from './machine.ts';
import type { Act, State } from './machine.ts';
import { MODELS, madeChoices, madeWords, pickMade, showModel } from './made.ts';
import { meaning } from './switch.ts';
import { SHAPES } from '../scene/shapes.ts';
import armText from '../sim/arm.ts?raw';
const act = (s: State, a: Act) => step(s, { e: 'act', act: a }), exam = { kept: 14, reach: 0.008, faceSpeed: 0.2, touch: 0, passed: true, dur: 3, fps: 50, joints: new Float32Array(), beads: new Float32Array() }, far = { fit: -1.4, reach: 0.31, spill: 0.4, touch: 0 }, near = { fit: -0.2, reach: 0.042, spill: 0, touch: 0 };
const learnt = () => step(step(step(act(start, 'practise'), { e: 'round', tries: 16, spilt: 9, touched: 2, best: far }), { e: 'passed', g: [1], exam }), { e: 'showTest' });
describe('the visit', () => {
  it('goes from practice to tea and back, and only the person ends it', () => {
    let s = step(learnt(), { e: 'testOver' }); expect(s.phase).toBe('exam'); s = act(s, 'sit'); expect(s.phase).toBe('ready'); s = act(s, 'bring'); s = step(s, { e: 'arrived' }); expect(s.phase).toBe('atLips');
    expect(act(s, 'drinkMore').phase).toBe('atLips'); s = act(s, 'finished'); expect(s.phase).toBe('leaving'); s = step(s, { e: 'home' }); expect(s).toMatchObject({ phase: 'done', cups: 1, tries: 16, spilt: 9 });
  });
  it('never seats anyone before the bead test has been passed', () => { expect(act(act(start, 'practise'), 'sit').phase).toBe('practice'); expect(step(act(start, 'practise'), { e: 'showTest' }).phase).toBe('practice'); expect(act(learnt(), 'sit').phase).toBe('exam'); });
  it('stops, then carries on the same way or goes back', () => { let s = act(act(step(learnt(), { e: 'testOver' }), 'sit'), 'bring'); s = act(s, 'stop'); expect(s.phase).toBe('stopped'); expect(step(s, { e: 'arrived' }).phase).toBe('stopped'); expect(act(s, 'carryOn').phase).toBe('coming'); const b = act(act(s, 'takeBack'), 'stop'); expect(b.phase).toBe('stopped'); expect(act(b, 'carryOn').phase).toBe('leaving'); });
  it('can wait near the face until the person says so, and only once a trip', () => {
    const ready = act(step(learnt(), { e: 'testOver' }), 'sit'), near = step(act(ready, 'bring'), { e: 'near' }); expect(near.phase).toBe('near'); expect(moving(near.phase)).toBe(false); expect(choices(near).map((c) => c.label)).toEqual(['Come closer', 'Take it back']); expect(step(ready, { e: 'near' }).phase).toBe('ready');
    const closer = act(near, 'comeCloser'); expect(closer.phase).toBe('coming'); expect(moving(closer.phase)).toBe(true); expect(step(closer, { e: 'near' }).phase).toBe('coming'); expect(step(closer, { e: 'arrived' }).phase).toBe('atLips'); // any press stops a moving arm, whichever part of the trip it is on
    const on = act(act(closer, 'stop'), 'carryOn'); expect(on.phase).toBe('coming'); expect(step(on, { e: 'near' }).phase).toBe('coming');
    const home = act(near, 'takeBack'); expect(home).toMatchObject({ phase: 'leaving', dir: -1 }); expect(step(act(act(home, 'stop'), 'bring'), { e: 'near' }).phase).toBe('near');
  });
  it('says Stopped only once the arm is still, and only with the time measured on that press', () => { const s = act(act(act(step(learnt(), { e: 'testOver' }), 'sit'), 'bring'), 'stop'); expect(settling(s)).toBe(true); const still = step(s, { e: 'stoppedIn', ms: 412 }); expect(settling(still)).toBe(false); expect(still.stopMs).toBe(412); expect(step(still, { e: 'stoppedIn', ms: 900 }).stopMs).toBe(412); expect(settling(act(act(still, 'carryOn'), 'stop'))).toBe(true); });
  it('never hides tea that would have spilt', () => {
    let s = act(act(step(learnt(), { e: 'testOver' }), 'sit'), 'bring'); expect(s.tea).toBeNull(); s = step(s, { e: 'tea', tea: { worst: 0.996, over: 0 } }); expect(teaWords(s.tea!)).toContain('nothing spilt'); expect(teaWords(s.tea!)).toContain('99%');
    s = step(s, { e: 'tea', tea: { worst: 1.2, over: 0.31 } }); expect(teaWords(s.tea!)).toContain('would have spilt'); expect(teaWords(s.tea!)).toContain('0.31 seconds'); expect(teaWords({ worst: 1.001, over: 0.005 })).toBe('By the estimate, the tea would have spilt.');
    expect(step(s, { e: 'tea', tea: { worst: 0.4, over: 0 } }).tea!.worst).toBe(1.2); s = act(act(s, 'stop'), 'takeBack'); s = step(s, { e: 'home' }); expect(s.tea!.worst).toBe(1.2); expect(act(s, 'again').tea).toBeNull(); expect(step(act(s, 'again'), { e: 'tea', tea: { worst: 1.2, over: 1 } }).tea).toBeNull(); // a late word from the last trip
  });
  it('does not say someone had tea when the cup went back before the lips', () => { const s = step(act(step(act(act(step(learnt(), { e: 'testOver' }), 'sit'), 'bring'), { e: 'near' }), 'takeBack'), { e: 'home' }); expect(s).toMatchObject({ phase: 'done', drank: false, cups: 0 }); expect(choices(s)[0].label).toBe('Try again'); });
  it('forgets the lesson when the person changes', () => { const s = act(act(step(learnt(), { e: 'testOver' }), 'sit'), 'change'); expect(s).toMatchObject({ phase: 'setup', g: null, tries: 0 }); });
  it('keeps the best try so far, and only from what the physics sent', () => {
    const round = (best: typeof far) => ({ e: 'round' as const, tries: 16, spilt: 5, touched: 1, best }); let s = act(start, 'practise'); expect(s.best).toBeNull();
    s = step(s, round(far)); expect(bestWords(s.best!)).toBe('31 cm from the lips'); expect(bestFault(s.best!)).toBe('but it spilt'); s = step(s, round(near)); expect(bestWords(s.best!)).toBe('4.2 cm from the lips'); expect(bestFault(s.best!)).toBe('and nothing spilt');
    s = step(s, round(far)); expect(s.best).toBe(near); expect(s.tries).toBe(48); expect(act(s, 'quit').best).toBeNull();
  });
  it('steps through every seat height and comes round again', () => { let s = start; const seen = new Set<number>(); for (let i = 0; i < 5; i++) { seen.add(s.setup.seat); s = act(s, 'seat'); } expect(seen.size).toBe(5); expect(s.setup.seat).toBe(0); });
  it('always leaves something to choose, except while the test plays', () => { for (const p of ['setup', 'practice', 'ready', 'coming', 'near', 'stopped', 'atLips', 'leaving', 'done'] as const) expect(choices({ ...start, phase: p }).length).toBeGreaterThan(0); });
});
describe('how it is made', () => {
  it('is on offer to one switch before practising and after the tea, and changes nothing else', () => { for (const s of [start, { ...start, phase: 'done' as const }]) { expect(choices(s).at(-1)!.act).toBe('made'); expect(act(s, 'made')).toBe(s); } expect(choices(act(start, 'practise')).map((c) => c.act)).toEqual(['quit']); });
  it('goes through the steps and all five models with one switch, and closes', () => {
    let v = showModel('arm'); expect(v.step).toBe('picture'); const steps: string[] = []; for (let i = 0; i < 3; i++) { v = pickMade(v, 'step')!; steps.push(v.step); } expect(steps).toEqual(['model', 'cut', 'picture']);
    const seen = new Set<string>(); for (let i = 0; i < MODELS.length; i++) { seen.add(v.model); expect(v.step).toBe('picture'); expect(madeWords(v)).toContain('Meshy'); v = pickMade(v, 'model')!; } expect(seen.size).toBe(5); expect(v.model).toBe('arm');
    expect(pickMade(showModel('chair'), 'step')).toEqual({ model: 'chair', step: 'model' }); expect(pickMade({ model: 'chair', step: 'model' }, 'step')).toEqual({ model: 'chair', step: 'picture' }); // only the arm was cut
    expect(madeChoices(v).map((c) => c.act)).toEqual(['step', 'model', 'close']); expect(pickMade(v, 'close')).toBeNull();
  });
  it('shows the shapes the physics really uses', () => { // sim/arm.ts keeps them inside its model text
    const n = (x: number) => String(x).replace(/^0/, ''), { base, upper, fore, hand } = SHAPES;
    for (const line of [`type="cylinder" size="${n(base.r)} ${n(base.half)}"`, `0 0 \${ARM.upper}" size="${n(upper.r)}"`, `0 0 \${ARM.fore}" size="${n(fore.r)}"`, `fromto="0 0 0 ${n(hand.len)} 0 0" size="${n(hand.r)}"`]) expect(armText).toContain(line);
  });
});
describe('one switch', () => {
  const c = { moving: false, oneSwitch: true, sheetOpen: false, practising: false, sinceStop: 1e9 }, key = (k: string, o = {}) => ({ kind: 'key' as const, key: k, onControl: false, ...o }), tap = { kind: 'pointer' as const, onControl: false };
  it('stops on any key or tap while the arm moves, switch mode on or off, even over a button', () => { for (const oneSwitch of [true, false]) { const m = { ...c, moving: true, oneSwitch }; for (const p of [key('x'), key(' '), key('Tab'), key('Escape'), tap, { ...tap, onControl: true }, key('Enter', { onControl: true })]) expect(meaning(p, m)).toBe('stop'); } });
  it('stops on Shift, Ctrl, Alt and every other key that types nothing', () => { for (const k of ['Shift', 'Control', 'Alt', 'AltGraph', 'Meta', 'CapsLock', 'NumLock', 'ScrollLock', 'ContextMenu', 'Fn', 'F5', 'PrintScreen', 'AudioVolumeUp', 'Unidentified', 'Dead']) for (const oneSwitch of [true, false]) { expect(meaning(key(k), { ...c, moving: true, oneSwitch })).toBe('stop'); expect(meaning(key(k), { ...c, oneSwitch })).toBe('normal'); } });
  it('does not count a key that is still held down from before as a new press', () => { expect(meaning(key(' ', { repeat: true }), { ...c, moving: true })).toBe('ignore'); });
  it('does nothing else with the press that stopped the arm', () => { expect(meaning(key(' '), { ...c, sinceStop: 200 })).toBe('ignore'); expect(meaning(tap, { ...c, sinceStop: 349 })).toBe('ignore'); expect(meaning(key(' '), { ...c, sinceStop: 351 })).toBe('choose'); });
  it('keeps practising when the picture is tapped, but the button, space, enter and a switch still end it', () => { const m = { ...c, practising: true }; expect(meaning(tap, m)).toBe('normal'); expect(meaning({ ...tap, onControl: true }, m)).toBe('normal'); expect(meaning(key(' '), m)).toBe('choose'); expect(meaning(key('Enter'), m)).toBe('choose'); expect(meaning(tap, { ...m, moving: true })).toBe('stop'); });
  it('lets a focused button mean itself', () => { expect(meaning(key('Enter', { onControl: true }), c)).toBe('normal'); });
  it('chooses with space, enter or a tap, and only in switch mode', () => { for (const p of [key(' '), key('Enter'), tap]) { expect(meaning(p, c)).toBe('choose'); expect(meaning(p, { ...c, oneSwitch: false })).toBe('normal'); expect(meaning(p, { ...c, sheetOpen: true })).toBe('normal'); } expect(meaning(key('a'), c)).toBe('normal'); });
});
