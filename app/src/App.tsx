import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { NAME, leanWords, moving, seatWords } from './flow/machine.ts';
import type { Act, State } from './flow/machine.ts';
import { useMkono } from './flow/useMkono.ts';
import type { Settings } from './flow/useMkono.ts';

const num = (n: number) => n.toLocaleString('en-GB');
const BEAD = ['#D9381E', '#F6EBD3', '#17409A', '#F2A81D', '#1F7A4D'];

function words(s: State): { title: string; body: ReactNode; say: string } {
  const n = NAME[s.setup.who];
  switch (s.phase) {
    case 'setup': return { title: 'Who is the tea for?', body: <>Set how they sit, so Mkono knows where the lips are. Then {n} steps away while it practises.</>, say: 'Who is the tea for? Set how they sit, then start practising.' };
    case 'practice': return s.g ? { title: 'That one worked', body: 'Next, the same movement with loose beads in the cup.', say: `Found a movement that works after ${num(s.tries)} tries.` } : { title: 'Practising on an empty chair', body: s.slow ? 'This one is taking longer than usual.' : <>The blue shape is the space {n} will take up. Touching it is a fail, and so is spilling.</>, say: s.slow ? 'This one is taking longer than usual.' : `Practising on an empty chair, before ${n} sits down.` };
    case 'exam': return s.examOver && s.exam ? { title: 'Passed the bead test', body: <>Now {n} can sit down.</>, say: `Passed. ${s.exam.kept} of 14 beads kept.` } : { title: 'The bead test', body: '14 loose beads instead of tea. Losing one is a fail.', say: 'The bead test. 14 loose beads instead of tea.' };
    case 'ready': return { title: `${n} is back`, body: 'The arm waits for a signal.', say: `${n} is back. The arm waits for a signal.` };
    case 'coming': return { title: 'Bringing the tea', body: 'Any key or tap stops it.', say: 'Bringing the tea. Any key or tap stops it.' };
    case 'leaving': return { title: 'Taking it back', body: 'Any key or tap stops it.', say: 'Taking it back. Any key or tap stops it.' };
    case 'stopped': return { title: 'Stopped', body: s.stopMs === null ? 'Holding still.' : <>It came to rest {(s.stopMs / 1000).toFixed(2)} seconds after the press.</>, say: 'Stopped.' };
    case 'atLips': return { title: 'Take your time', body: <>The cup stays until {n} says so.</>, say: `The cup is here. It stays until ${n} says so.` };
    case 'done': return { title: `${n} had tea`, body: <>Mkono practised {num(s.tries)} times on an empty chair first, and spilt {num(s.spilt)} of them.</>, say: `${n} had tea.` };
  }
}

const ROW: Partial<Record<Act, string>> = { person: 'Who', seat: 'Seat', lean: 'Posture', side: 'Arm' };
function rowValue(a: Act, s: State) { return a === 'person' ? `${NAME[s.setup.who]}, ${s.setup.who === 'shosho' ? 'a grandmother' : 'a schoolboy'}` : a === 'seat' ? seatWords(s.setup.seat) : a === 'lean' ? leanWords(s.setup.lean) : `On the ${s.setup.side}`; }

function Results({ s }: { s: State }) {
  const e = s.exam, over = s.examOver && e; if (s.phase !== 'exam' || !e) return null;
  return (<div className="results"><div className="beads" aria-hidden="true">{Array.from({ length: 14 }, (_, i) => <i key={i} className={over ? (i < e.kept ? 'in' : 'out') : ''} style={{ background: BEAD[i % 5] }} />)}</div>
    {over && <ul><li><b>{e.kept} of 14</b> beads kept</li><li>Stops <b>{Math.max(1, Math.round(e.reach * 1000))} mm</b> from the lips</li><li><b>{e.touch === 0 ? 'Never' : 'Once'}</b> touched the space where they sit</li></ul>}</div>);
}
function Counters({ s }: { s: State }) {
  if (s.phase !== 'practice') return null;
  return <dl className="counters"><div><dt>Tries</dt><dd>{num(s.tries)}</dd></div><div><dt>Spilt</dt><dd className="spilt">{num(s.spilt)}</dd></div><div><dt>Touched</dt><dd className="touched">{num(s.touched)}</dd></div>{s.failed > 0 && <p>Failed the bead test {s.failed === 1 ? 'once' : `${s.failed} times`}.</p>}</dl>;
}

function Sheet({ title, onClose, children }: { title: string; onClose(): void; children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => { const before = document.activeElement as HTMLElement | null; box.current?.querySelector<HTMLElement>('button,input,a')?.focus(); const k = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); if (e.key === 'Tab') { const f = [...box.current!.querySelectorAll<HTMLElement>('button,input,a')]; const i = f.indexOf(document.activeElement as HTMLElement); if (e.shiftKey ? i <= 0 : i === f.length - 1) { e.preventDefault(); f[e.shiftKey ? f.length - 1 : 0].focus(); } } }; addEventListener('keydown', k); return () => { removeEventListener('keydown', k); before?.focus?.(); }; }, [onClose]);
  return <div className="veil"><div className="plate sheet" role="dialog" aria-modal="true" aria-label={title} ref={box}><div className="sheet-head"><h2>{title}</h2><button className="small" onClick={onClose}>Close</button></div>{children}</div></div>;
}
function Options({ settings, set }: { settings: Settings; set(s: Settings): void }) {
  return (<div className="options"><label className="tick"><input type="checkbox" checked={settings.oneSwitch} onChange={(e) => set({ ...settings, oneSwitch: e.target.checked })} /><span><b>One switch</b>Choices light up in turn. One key, tap or switch picks the lit one.</span></label>
    <fieldset disabled={!settings.oneSwitch}><legend>How fast they light up</legend>{(['slow', 'medium', 'fast'] as const).map((p) => <label key={p} className="pick"><input type="radio" name="pace" checked={settings.pace === p} onChange={() => set({ ...settings, pace: p })} /><span>{p[0].toUpperCase() + p.slice(1)}</span></label>)}</fieldset>
    <label className="tick"><input type="checkbox" checked={settings.calm} onChange={(e) => set({ ...settings, calm: e.target.checked })} /><span><b>Less movement</b>The camera cuts instead of gliding, and splashes are smaller.</span></label></div>);
}
const Facts = () => (<ul className="facts">
  <li>Mkono learns by trial and error. A search tries movements in batches, keeps the better ones and tries again. It isn’t a neural network.</li>
  <li>The arm’s weight, motors and joints are simulated by MuJoCo, a robotics physics engine, inside this page. Nothing you do here leaves your device.</li>
  <li>While it practises, spills come from a quick estimate of how tea rocks in a cup. The final test simulates 14 real loose beads, one by one.</li>
  <li>This is a simulation. The arm hasn’t been built, and it isn’t a medical device.</li>
  <li>Shosho and Baraka are made up. People with disabilities haven’t tested Mkono yet, and that has to come before anything is built.</li>
  <li>The arm, wheelchair, people and kettle were designed in Blender and turned into 3D models with Meshy (CC BY 4.0).</li>
</ul>);
const Credit = () => <a className="credit" href="https://rytrix.co.ke" target="_blank" rel="noopener">Built by Rytrix</a>;

export default function App() {
  const canvas = useRef<HTMLCanvasElement>(null), [open, setOpen] = useState<'how' | 'options' | null>(null), close = useRef(() => setOpen(null)).current, m = useMkono(canvas, open !== null), { s, boot, list, index } = m, w = words(s), go = moving(s.phase);
  return (<div className={`app ${go ? 'moving' : ''} ${m.settings.calm ? 'calm' : ''}`} data-phase={s.phase}>
    <canvas ref={canvas} aria-label={`3D picture: ${w.say}`} role="img" />
    <header><div className="mark"><h1>Mkono</h1><p>A robot arm that learns the person it serves</p></div><nav><button className="small" onClick={() => setOpen('options')}>Options</button><button className="small" onClick={() => setOpen('how')}>How it works</button></nav></header>
    {boot.at === 'ok' && <main className="plate panel" key={s.phase === 'exam' ? 'exam' : s.phase}>
      <div className="text"><h2>{w.title}</h2><p>{w.body}</p></div><Counters s={s} /><Results s={s} />
      <div className="actions">{list.map((c, i) => { const lit = i === index, row = ROW[c.act] && s.phase === 'setup'; return <button key={c.act} className={`${row ? 'row' : ''} ${c.act === 'stop' ? 'stop' : ''} ${i === list.length - 1 && s.phase === 'setup' ? 'main' : ''} ${i === 0 && s.phase !== 'setup' && c.act !== 'quit' ? 'main' : ''} ${lit ? 'lit' : ''}`} onClick={() => m.act(c.act)}>{row ? <><span className="what">{ROW[c.act]}</span><span className="value">{rowValue(c.act, s)}</span></> : c.label}</button>; })}</div>
    </main>}
    {boot.at === 'loading' && <div className="plate boot" role="status"><h2>Setting the table</h2><p>Loading the arm and its physics.</p><div className="bar"><i style={{ width: `${Math.max(4, boot.progress * 100)}%` }} /></div></div>}
    {boot.at === 'broken' && <div className="plate boot" role="alert"><h2>Mkono couldn’t start</h2><p>{boot.why}</p><button className="main" onClick={() => location.reload()}>Try again</button></div>}
    <footer>{m.scanning && index >= 0 && <p className="hint"><span className="wide">Press space or tap to choose</span><span className="thin">Space or tap:</span> <b>{s.phase === 'setup' && ROW[list[index].act] ? `the next ${{ person: 'person', seat: 'seat height', lean: 'posture', side: 'arm side' }[list[index].act as 'person']}` : list[index].label}</b></p>}<Credit /></footer>
    <div className="sr" aria-live="polite">{boot.at === 'ok' ? w.say : ''}</div>
    {open === 'how' && <Sheet title="How it works" onClose={close}><Facts /></Sheet>}{open === 'options' && <Sheet title="Options" onClose={close}><Options settings={m.settings} set={m.setSettings} /></Sheet>}
  </div>);
}
