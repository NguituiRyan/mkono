// Side effects: starts the practice, plays movements on the arm, and passes the person's choices to the live arm.
import { useCallback, useEffect, useReducer, useRef, useState } from 'react';
import type { RefObject } from 'react';
import { createStage } from '../scene/stage.ts';
import type { Box, StageApi } from '../scene/types.ts';
import { Team } from '../sim/team.ts';
import type { Round } from '../sim/team.ts';
import { PAUSE } from '../sim/world.ts';
import { choices, moving, onTrip, settling, start, step } from './machine.ts';
import type { Act, State } from './machine.ts';
import { madeChoices, pickMade, showModel } from './made.ts';
import type { Made, MadeAct, Model } from './made.ts';
import { GUARD, meaning } from './switch.ts';

export interface Settings { oneSwitch: boolean; pace: 'slow' | 'medium' | 'fast'; calm: boolean }
export const PACE = { slow: 2200, medium: 1400, fast: 900 };
const KEY = 'mkono-settings';
function readSettings(): Settings { const calm = matchMedia('(prefers-reduced-motion: reduce)').matches; try { return { oneSwitch: true, pace: 'medium', calm, ...JSON.parse(localStorage.getItem(KEY) ?? '{}') }; } catch { return { oneSwitch: true, pace: 'medium', calm }; } }
const wait = (ms: number) => new Promise((ok) => setTimeout(ok, ms));
const frame = () => new Promise<void>((ok) => { let hit = false; const go = () => { if (!hit) { hit = true; ok(); } }; requestAnimationFrame(go); setTimeout(go, 60); }); // still moves on in a background tab

export function useMkono(canvas: RefObject<HTMLCanvasElement | null>, sheetOpen: boolean) {
  const [s, send] = useReducer(step, start), [boot, setBoot] = useState<{ at: 'loading' | 'ok' | 'broken'; progress: number; why?: string }>({ at: 'loading', progress: 0 }), [settings, setSettings] = useState(readSettings), [index, setIndex] = useState(0), [turn, setTurn] = useState(0), [made, setMade] = useState<Made | null>(null);
  const team = useRef<Team>(null), stage = useRef<StageApi>(null), now = useRef<State>(s), conf = useRef(settings), sheet = useRef(sheetOpen), at = useRef(0), stoppedAt = useRef(-1e9), pressedAt = useRef(-1e9), stopId = useRef(0), tea = useRef(1), run = useRef(0), view = useRef<Made | null>(null), since = useRef(0);
  now.current = s; conf.current = settings; sheet.current = sheetOpen; at.current = index; view.current = made;
  const act = useCallback((a: Act) => { if (a === 'made') { setMade(showModel('arm')); return; } if (a === 'quit' && performance.now() - since.current < 500) return; /* the second half of a double tap on Start practising */ if (a === 'stop') { const t = performance.now(); if (team.current) stopId.current = team.current.stop(); /* straight to the arm, without waiting for the screen */ pressedAt.current = t; if (now.current.phase !== 'stopped' && t - stoppedAt.current > GUARD) stoppedAt.current = t; } send({ e: 'act', act: a }); }, []);

  // ---- start up
  useEffect(() => {
    const st = createSafely(), tm = new Team(); team.current = tm; stage.current = st.stage; let gone = false;
    function createSafely(): { stage: StageApi | null; why?: string } { try { return { stage: createStage(canvas.current!) }; } catch { return { stage: null, why: 'This browser can’t draw 3D pictures, which Mkono needs.' }; } }
    if (!st.stage) setBoot({ at: 'broken', progress: 0, why: st.why });
    else Promise.all([st.stage.load((p) => !gone && setBoot({ at: 'loading', progress: p * 0.8 })), tm.ready]).then(() => { if (!gone) setBoot({ at: 'ok', progress: 1 }); }, (e) => { console.warn(e); if (!gone) setBoot({ at: 'broken', progress: 0, why: 'Something Mkono needs didn’t load. The connection may have dropped.' }); });
    const size = new ResizeObserver(() => st.stage?.resize()); size.observe(canvas.current!);
    tm.onState = (l) => {
      const c = now.current, p = c.phase, t = performance.now(); st.stage?.setArm(l.q, l.slosh);
      const quiet = l.still >= 0.15; // the arm's own count, in its own time: every joint has been at rest that long
      if (p === 'coming' && l.s >= 1 && quiet) send({ e: 'arrived' }); else if (p === 'coming' && l.waiting && quiet) send({ e: 'near' }); else if (p === 'leaving' && l.s <= 0 && quiet) send({ e: 'home' });
      if (settling(c) && l.heard >= stopId.current && quiet) send({ e: 'stoppedIn', ms: Math.max(0, t - l.still * 1000 - stoppedAt.current) }); // only once the arm has answered this very press and has stayed still; the time shown is when it first came to rest
      const spilt = l.teaWorst > 1 && !(c.tea && c.tea.worst > 1); // a spill shows at once, even on the move; the rest waits until the arm is still
      if (onTrip(p) && (spilt || (!moving(p) && (!c.tea || l.teaWorst - c.tea.worst > 0.005 || l.teaOver - c.tea.over > 0.005)))) { if (spilt) st.stage?.splash(); send({ e: 'tea', tea: { worst: l.teaWorst, over: l.teaOver } }); }
    };
    return () => { gone = true; size.disconnect(); tm.dispose(); st.stage?.dispose(); };
  }, [canvas]);
  useEffect(() => { try { localStorage.setItem(KEY, JSON.stringify(settings)); } catch { /* private window */ } stage.current?.setCalm(settings.calm); }, [settings]);

  // ---- what each phase does
  const ok = boot.at === 'ok';
  useEffect(() => { if (ok) stage.current!.setMade(made); }, [ok, made]);
  const placeMade = useCallback((b: Box) => stage.current?.placeMade(b), []), turnMade = useCallback((dx: number, dy: number) => stage.current?.turnMade(dx, dy), []), setTag = useCallback((k: Model, el: HTMLElement | null) => stage.current?.setTag(k, el), []);
  useEffect(() => { if (ok) stage.current!.setSetup(s.setup); }, [ok, s.setup]);
  useEffect(() => {
    if (!ok) return; since.current = performance.now(); const st = stage.current!, tm = team.current!, id = ++run.current, alive = () => run.current === id;
    const play = async (joints: Float32Array, fps: number, speed: number, each: (i: number) => void, tea?: Float32Array) => { const n = joints.length / 4; let t = 0, was = performance.now(); for (;;) { if (!alive()) return; const at = performance.now(); if (!view.current) t += at - was; was = at; /* waits while "How it's made" is open */ const f = Math.min(n - 1, (t / 1000) * fps * speed), i = Math.floor(f), j = Math.min(n - 1, i + 1), k = f - i; const q = [0, 1, 2, 3].map((a) => joints[i * 4 + a] * (1 - k) + joints[j * 4 + a] * k); st.setArm(q, tea && [tea[i * 2] * (1 - k) + tea[j * 2] * k, tea[i * 2 + 1] * (1 - k) + tea[j * 2 + 1] * k]); each(i); if (f >= n - 1) return; await frame(); } };
    if (s.phase === 'setup') { tm.halt(); tm.endLive(); st.setBeads(null); st.clearTrails(); st.setTea(1); st.setPerson('here'); st.setView('whole'); st.restArm(); }
    if (s.phase === 'practice') {
      st.clearTrails(); st.setTea(1); st.setPerson('ghost'); st.setView('arm'); let latest: Round | null = null; const began = performance.now(), slow = setTimeout(() => alive() && send({ e: 'slow' }), 60000);
      tm.learn(s.setup, {
        onRound: (r) => { latest = r; if (!alive()) return; send({ e: 'round', tries: r.tries, spilt: r.spilt, touched: r.touched, best: { fit: r.best.fit, reach: r.best.reach, spill: r.best.spill, touch: r.best.touch } }); for (const x of [r.sample, r.best]) if (x.path) st.addTrail(x.path, x.spill > 0 ? 'spilt' : x.touch > 0 ? 'touched' : 'clean'); },
        onFailed: () => alive() && send({ e: 'failedTest' }), onPassed: (g, exam) => { clearTimeout(slow); if (alive()) send({ e: 'passed', g, exam }); },
      });
      void (async () => {
        for (let n = 0; alive(); n++) {
          while (alive() && !latest) await wait(60); if (!alive()) return; const won = now.current.g, r = latest as unknown as Round, g = won ?? (n < 2 ? r.sampleG : r.bestG), rep = await tm.replay(s.setup.side, g); let wet = false;
          await play(rep.joints, rep.fps, 2, (i) => { if (rep.spillAt >= 0 && !wet && i / rep.fps >= rep.spillAt) { wet = true; st.splash(); } }, rep.slosh); if (!alive()) return; if (rep.spillAt >= 0 && !wet) st.splash(); /* spilt after the last picture */ await wait(180);
          if (won && performance.now() - began > 9000 && !view.current) { send({ e: 'showTest' }); return; }
        }
      })();
      return () => { clearTimeout(slow); if (!now.current.g) tm.halt(); };
    }
    if (s.phase === 'exam' && s.exam && s.g) {
      const e = s.exam, g = s.g; st.clearTrails(); st.setView('arm');
      void (async () => { await wait(500); if (!alive()) return; await play(e.joints, e.fps, 1, (i) => st.setBeads(e.beads.subarray(i * 42, i * 42 + 42))); if (!alive()) return; send({ e: 'testOver' }); })(); void g;
    }
    if (s.phase === 'ready') { st.setBeads(null); st.clearTrails(); st.setPerson('here'); st.setView('whole'); tea.current = 1; st.setTea(1); st.restArm(); tm.live(s.setup, s.g!, PAUSE); /* it stops itself a little way from the lips and waits for a press */ }
    if (s.phase === 'coming' || s.phase === 'leaving') { if (s.phase === 'coming') st.setView('face'); tm.go(s.dir, s.closer); /* without "Come closer" the arm never goes past its waiting place */ }
    if (s.phase === 'stopped') stopId.current = tm.stop(); // again, in case the press got to the arm before the start it was meant to stop
    if (s.phase === 'done') st.setView('whole');
    if (s.phase === 'atLips') void (async () => { let t = performance.now(); while (alive()) { const n = performance.now(); tea.current = Math.max(0.05, tea.current - ((n - t) / 1000) * 0.07); /* it only ever goes down: nobody refills the cup up here */ t = n; st.setTea(tea.current); await frame(); } })();
    return () => { run.current++; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ok, s.phase]);

  // ---- one switch: walk through the choices, and read every press
  const list = settling(s) ? [] : choices(s) /* nothing to choose until the arm is still */, shown: { act: Act | MadeAct; label: string }[] = made ? madeChoices(made) : list, making = made !== null, scanning = ok && settings.oneSwitch && !sheetOpen && shown.length > 0 && !moving(s.phase), count = useRef(0); count.current = shown.length;
  useEffect(() => { setIndex(0); }, [s.phase, s.slow, s.examOver, making]);
  useEffect(() => { if (!scanning) return; const t = setInterval(() => { if (!document.hidden) setIndex((i) => (i + 1) % Math.max(1, count.current)); }, PACE[settings.pace]); return () => clearInterval(t); }, [scanning, settings.pace, s.phase, s.examOver, s.slow, turn, making]);
  const press = useCallback(() => { const v = view.current; if (v) { const c = madeChoices(v)[at.current]; if (c) { setMade(pickMade(v, c.act)); setTurn((n) => n + 1); } return; } const c = choices(now.current)[at.current]; if (c) { act(c.act); setTurn((n) => n + 1); } }, [act]);
  useEffect(() => {
    if (!ok) return; let swallow = false, fromX = 0, fromY = 0;
    const isControl = (t: EventTarget | null) => t instanceof Element && !!t.closest('button,a,input,select,label,[role=dialog]');
    const read = (kind: 'key' | 'pointer', e: KeyboardEvent | MouseEvent) => meaning({ kind, key: (e as KeyboardEvent).key, repeat: (e as KeyboardEvent).repeat, onControl: isControl(e.target) }, { moving: moving(now.current.phase) || settling(now.current), oneSwitch: conf.current.oneSwitch, sheetOpen: sheet.current, practising: now.current.phase === 'practice' && !view.current, sinceStop: performance.now() - pressedAt.current });
    const kill = (e: Event) => { e.preventDefault(); e.stopPropagation(); };
    const key = (e: KeyboardEvent) => { const m = read('key', e); if (m === 'stop') { kill(e); act('stop'); } else if (m === 'ignore') kill(e); else if (m === 'choose') { kill(e); press(); } };
    const up = (e: KeyboardEvent) => { if (e.key === 'PrintScreen' && read('key', e) === 'stop') { kill(e); act('stop'); } }; // Windows only reports this key when it is let go
    const down = (e: PointerEvent) => { swallow = false; fromX = e.clientX; fromY = e.clientY; if (read('pointer', e) === 'stop') { swallow = true; kill(e); act('stop'); } };
    const click = (e: MouseEvent) => { if (swallow) { swallow = false; kill(e); return; } if (e.detail === 0 || (view.current && Math.hypot(e.clientX - fromX, e.clientY - fromY) > 10)) return; /* turning the model is not a press */ const m = read('pointer', e); if (m === 'ignore') kill(e); else if (m === 'choose') { kill(e); press(); } }; // detail 0: a click made by the keyboard
    addEventListener('keydown', key, true); addEventListener('keyup', up, true); addEventListener('pointerdown', down, true); addEventListener('click', click, true); return () => { removeEventListener('keydown', key, true); removeEventListener('keyup', up, true); removeEventListener('pointerdown', down, true); removeEventListener('click', click, true); };
  }, [ok, act, press]);
  useEffect(() => { (window as unknown as Record<string, unknown>).__mkono = { get phase() { return now.current.phase; }, get state() { return now.current; }, choices: () => choices(now.current).map((c) => c.label), choose: (l: string) => { const c = choices(now.current).find((x) => x.label === l); if (c) act(c.act); return !!c; }, press }; }, [act, press]);
  return { s, boot, settings, setSettings, act, list, lit: scanning ? shown[Math.min(index, shown.length - 1)] : null, made, setMade, placeMade, turnMade, setTag };
}
