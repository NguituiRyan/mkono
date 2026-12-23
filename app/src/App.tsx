import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { NAME, bestFault, bestWords, leanWords, moving, seatWords, settling, teaWords } from './flow/machine.ts';
import type { Act, State } from './flow/machine.ts';
import { useMkono } from './flow/useMkono.ts';
import type { Settings } from './flow/useMkono.ts';
import { madeTag, madeWords } from './flow/made.ts';
import type { MadeAct } from './flow/made.ts';
import { TRAIL } from './scene/types.ts';
import MadeView from './ui/Made.tsx';

const num = (n: number) => n.toLocaleString('en-GB');
const BEAD = ['#D9381E', '#F6EBD3', '#17409A', '#F2A81D', '#1F7A4D'];

function words(s: State): { title: string; body: ReactNode; say: string } {
  const n = NAME[s.setup.who], tea = s.tea ? ` ${teaWords(s.tea)}` : '', spill = s.tea && s.tea.worst > 1 ? tea : ''; // a spill is said at once, even while the arm moves
  switch (s.phase) {
    case 'setup': return { title: 'Who is the tea for?', body: <><span className="wide">Set how they sit, so Mkono knows where the lips are. Then {n} steps away while it practises.</span><span className="thin">This robot arm learns to bring them tea. Press <b>Start practising</b>.</span></>, say: 'Who is the tea for? This robot arm learns to bring them tea. Set how they sit, then start practising.' };
    case 'practice': return s.g ? { title: 'That one worked', body: 'Next, the same movement with loose beads in the cup.', say: `Found a movement that works after ${num(s.tries)} tries.` } : { title: 'Practising on an empty chair', body: s.slow ? 'This one is taking longer than usual.' : <>The blue shape is where {n} will sit. Each line is one try.</>, say: s.slow ? 'This one is taking longer than usual.' : `Practising on an empty chair, before ${n} sits down.` };
    case 'exam': return s.examOver && s.exam ? { title: 'Passed both tests', body: <>Now {n} can sit down.</>, say: `Passed both tests. ${s.exam.kept} of 14 beads kept.${s.exam.stops ? ` Stop was pressed at ${s.exam.stops.tried} moments, there and back. By the estimate, no tea spilt.` : ''}` } : { title: 'The bead test', body: '14 loose beads instead of tea. Losing one is a fail.', say: 'The bead test. 14 loose beads instead of tea.' };
    case 'ready': return { title: `${n} is back`, body: <span className="wide">The arm waits for a signal.</span>, say: `${n} is back. The arm waits for a signal. ${KNOWS} ${BLIND}` };
    case 'coming': return { title: 'Bringing the tea', body: 'Any key or tap stops it.', say: `Bringing the tea. Any key or tap stops it.${spill}` };
    case 'near': return { title: 'Nearly there', body: <>The arm waits here until {n} says so.</>, say: `Nearly there. The arm waits here until ${n} says so.` };
    case 'leaving': return { title: 'Taking it back', body: 'Any key or tap stops it.', say: `Taking it back. Any key or tap stops it.${spill}` };
    case 'stopped': return s.stopMs === null ? { title: 'Stopping', body: 'It slows down gently, to keep the tea in the cup.', say: `Stopping.${spill}` } : { title: 'Stopped', body: <>It came to rest {(s.stopMs / 1000).toFixed(2)} seconds after the press.</>, say: `Stopped.${tea}` };
    case 'atLips': return { title: 'Take your time', body: <>The straw stays there until {n} says so.</>, say: `The straw is at the lips. It stays there until ${n} says so.` };
    case 'done': { const title = s.drank ? `${n} had tea` : 'The cup is back'; return { title, body: <>Mkono practised {num(s.tries)} times on an empty chair first, and spilt the tea {s.spilt === 1 ? 'once' : `${num(s.spilt)} times`}.</>, say: `${title}.${tea}` }; }
  }
}

const ROW: Partial<Record<Act, string>> = { person: 'Who', seat: 'Seat', lean: 'Posture', side: 'Arm' };
function rowValue(a: Act, s: State) { return a === 'person' ? `${NAME[s.setup.who]}, ${s.setup.who === 'shosho' ? 'a grandmother' : 'a schoolboy'}` : a === 'seat' ? seatWords(s.setup.seat) : a === 'lean' ? leanWords(s.setup.lean) : `On the ${s.setup.side}`; }

/** What the arm can and can't sense, checked against the physics code. Said on the panel before the tea is brought, and in "How it works". */
const KNOWS = 'It knows the angles of its own four joints and nothing else. It goes to where the head was at set-up.';
const BLIND = 'It can’t see the head move, feel touch or force, or tell if something is in the way. It doesn’t know how full or hot the cup is, or if there’s a cup at all.';
const Limits = ({ s }: { s: State }) => (s.phase === 'ready' ? <p className="cant"><b>What it can’t sense.</b> {KNOWS} {BLIND}</p> : null);
/** The tea on this trip. A spill shows whatever the arm is doing; otherwise it waits for the end of a trip or a stop. */
function TeaResult({ s }: { s: State }) {
  if (!s.tea) return null; const spilt = s.tea.worst > 1, ended = s.phase === 'atLips' || s.phase === 'done' || (s.phase === 'stopped' && !settling(s));
  return spilt || ended ? <p className={`tea ${spilt ? 'spilt' : ''}`}>{teaWords(s.tea)}</p> : null;
}
function Results({ s }: { s: State }) {
  const e = s.exam, over = s.examOver && e; if (s.phase !== 'exam' || !e) return null;
  return (<div className="results"><div className="beads" aria-hidden="true">{Array.from({ length: 14 }, (_, i) => <i key={i} className={over ? (i < e.kept ? 'in' : 'out') : ''} style={{ background: BEAD[i % 5] }} />)}</div>
    {over && <ul><li><b>{e.kept} of 14</b> beads kept</li><li>Straw stops <b>{e.reach < 0.001 ? 'under 1' : Math.round(e.reach * 1000)} mm</b> from the lips</li>{e.touch === 0 && <li><b>Never</b> touched the space where they sit</li>}{e.stops?.ok && <li>Stop pressed at <b>{e.stops.tried}</b> moments, there and back. By the estimate, no tea spilt</li>}</ul>}</div>);
}
function Learning({ s }: { s: State }) {
  if (s.phase !== 'practice') return null;
  const times = (n: number) => (n === 1 ? 'once' : `${num(n)} times`), swatch = (k: keyof typeof TRAIL) => <i style={{ background: TRAIL[k] }} aria-hidden="true" />;
  return (<div className="learning">
    <ul className="key" aria-label="What the colour of each line means">
      <li>{swatch('spilt')}<span>Spilt{s.spilt > 0 && <>, <b>{times(s.spilt)}</b></>}</span></li>
      <li>{swatch('touched')}<span>Touched the blue shape or kettle{s.touched > 0 && <>, <b>{times(s.touched)}</b></>}</span></li>
      <li>{swatch('clean')}<span>Did neither</span></li>
    </ul>
    {s.best && <p className="best"><b>{num(s.tries)}</b> tries. Best so far: the straw ended <b>{bestWords(s.best)}</b>, {bestFault(s.best)}.</p>}
    {s.failed > 0 && <p>Failed the bead test or the Stop test {times(s.failed)}.</p>}
  </div>);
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
  <li>While it practises, spills come from a quick estimate of how tea rocks in a cup. So does the tea result when the arm brings the cup. That estimate assumes a still, level chair. The bead test simulates 14 loose beads, one by one.</li>
  <li>Before anyone sits down, Stop is also pressed all along the simulated trip, there and back. If the tea would spill or the arm would touch the person, that movement is thrown away.</li>
  <li>This is a simulation. The arm hasn’t been built, and it isn’t a medical device.</li>
  <li>What the arm can’t sense: {KNOWS} {BLIND} It can’t tell if the person is drinking.</li>
  <li>Someone else fills the cup, sets it in the holder and checks that the tea is warm, not hot. Here the cup is fixed in its holder, so slipping or falling out isn’t tested.</li>
  <li>Shosho and Baraka are made up. People with disabilities haven’t tested Mkono yet, and that has to come before anything is built.</li>
  <li>The arm, wheelchair, people and kettle were designed in Blender. Meshy 6 Lite turned one picture of each into a 3D model (CC BY 4.0).</li>
</ul>);
const Credit = () => <a className="credit" href="https://rytrix.co.ke" target="_blank" rel="noopener">Built by Rytrix</a>;

const NEXT: Partial<Record<Act, string>> = { person: 'the next person', seat: 'the next seat height', lean: 'the next posture', side: 'the other arm side' };
export default function App() {
  const canvas = useRef<HTMLCanvasElement>(null), credit = useRef<HTMLButtonElement>(null), byKeyboard = useRef(false), [open, setOpen] = useState<'how' | 'options' | null>(null), close = useRef(() => setOpen(null)).current;
  const m = useMkono(canvas, open !== null), { s, boot, list, lit, made } = m, w = words(s), go = moving(s.phase), setup = s.phase === 'setup', say = made ? madeWords(made) : w.say;
  const tapPicks = made || s.phase !== 'practice', label = lit && ((!made && setup && NEXT[lit.act as Act]) || lit.label);
  useEffect(() => { if (!made && byKeyboard.current) { byKeyboard.current = false; credit.current?.focus(); } }, [made]); // someone who came by keyboard goes back to where they were
  return (<div className={`app ${go ? 'moving' : ''} ${m.settings.calm ? 'calm' : ''}`} data-phase={s.phase}>
    <canvas ref={canvas} aria-label={`3D picture: ${say}`} role="img" />
    {boot.at === 'ok' && made && <MadeView v={made} lit={(lit?.act as MadeAct) ?? null} go={m.setMade} place={m.placeMade} turn={m.turnMade} />}
    <header><div className="mark"><h1>{made ? 'How it’s made' : 'Mkono'}</h1><p>{made ? 'Five models, each made by Meshy from one picture' : 'A robot arm that learns the person it serves'}</p></div>
      <nav>{made ? <button className={`small ${lit?.act === 'close' ? 'lit' : ''}`} onClick={() => m.setMade(null)}>Close</button> : <><button className="small" onClick={() => setOpen('options')}>Options</button><button className="small" onClick={() => setOpen('how')}>How it works</button></>}</nav></header>
    {boot.at === 'ok' && !made && (setup || s.phase === 'ready' || s.phase === 'done') && <div className="tags" aria-hidden="true">{(['arm', 'chair', 'kettle', s.setup.who] as const).map((k) => <p key={k} className={`tag ${k}`} ref={(el) => { m.setTag(k, el); }}>{madeTag(k)}</p>)}</div>}
    {boot.at === 'ok' && !made && <div className="dock">
      <button ref={credit} className={`small meshy ${lit?.act === 'made' ? 'lit' : ''}`} onClick={(e) => { byKeyboard.current = e.detail === 0; m.act('made'); }}>Models made with Meshy <b>See how</b></button>
      <main className="plate panel" key={s.phase}>
        <div className="text"><h2>{w.title}</h2><p>{w.body}</p></div><Learning s={s} /><Results s={s} /><TeaResult s={s} /><Limits s={s} />
        <div className="actions">{list.filter((c) => c.act !== 'made').map((c, i) => { const row = setup && ROW[c.act]; return <button key={c.act} className={`${row ? 'row' : ''} ${c.act === 'stop' ? 'stop' : ''} ${c.act === 'practise' || (i === 0 && !setup && c.act !== 'quit') ? 'main' : ''} ${c.act === lit?.act ? 'lit' : ''}`} onClick={() => m.act(c.act)}>{row ? <><span className="what">{row}</span><span className="value">{rowValue(c.act, s)}</span></> : c.label}</button>; })}</div>
      </main></div>}
    {boot.at === 'loading' && <div className="plate boot" role="status"><h2>Setting the table</h2><p>Loading the arm and its physics.</p><div className="bar"><i style={{ width: `${Math.max(4, boot.progress * 100)}%` }} /></div></div>}
    {boot.at === 'broken' && <div className="plate boot" role="alert"><h2>Mkono couldn’t start</h2><p>{boot.why}</p><button className="main" onClick={() => location.reload()}>Try again</button></div>}
    <footer>{label && <p className="hint"><span className="wide">{tapPicks ? 'Press space or tap to choose' : 'Press space to choose'}</span><span className="thin">{tapPicks ? 'Space or tap:' : 'Space:'}</span> <b>{label}</b></p>}<Credit /></footer>
    <div className="sr" aria-live="polite">{boot.at === 'ok' ? say : ''}</div>
    {open === 'how' && <Sheet title="How it works" onClose={close}><Facts /></Sheet>}{open === 'options' && <Sheet title="Options" onClose={close}><Options settings={m.settings} set={m.setSettings} /></Sheet>}
  </div>);
}
