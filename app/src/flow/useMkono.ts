// Side effects: starts the practice, plays movements on the arm, and passes the person's choices to the live arm.
import { useCallback, useEffect, useReducer, useRef, useState } from 'react';
import type { RefObject } from 'react';
import { createStage } from '../scene/stage.ts';
import type { StageApi } from '../scene/types.ts';
import { Team } from '../sim/team.ts';
import type { Round } from '../sim/team.ts';
import { choices, moving, start, step } from './machine.ts';
import type { Act, State } from './machine.ts';
import { meaning } from './switch.ts';

export interface Settings { oneSwitch: boolean; pace: 'slow' | 'medium' | 'fast'; calm: boolean }
export const PACE = { slow: 2200, medium: 1400, fast: 900 };
const KEY = 'mkono-settings';
function readSettings(): Settings { const calm = matchMedia('(prefers-reduced-motion: reduce)').matches; try { return { oneSwitch: true, pace: 'medium', calm, ...JSON.parse(localStorage.getItem(KEY) ?? '{}') }; } catch { return { oneSwitch: true, pace: 'medium', calm }; } }
const wait = (ms: number) => new Promise((ok) => setTimeout(ok, ms));
const frame = () => new Promise<void>((ok) => { let hit = false; const go = () => { if (!hit) { hit = true; ok(); } }; requestAnimationFrame(go); setTimeout(go, 60); }); // still moves on in a background tab

export function useMkono(canvas: RefObject<HTMLCanvasElement | null>, sheetOpen: boolean) {
  const [s, send] = useReducer(step, start), [boot, setBoot] = useState<{ at: 'loading' | 'ok' | 'broken'; progress: number; why?: string }>({ at: 'loading', progress: 0 }), [settings, setSettings] = useState(readSettings), [index, setIndex] = useState(0), [turn, setTurn] = useState(0);
  const team = useRef<Team>(null), stage = useRef<StageApi>(null), now = useRef<State>(s), conf = useRef(settings), sheet = useRef(sheetOpen), at = useRef(0), stoppedAt = useRef(-1e9), tea = useRef(1), run = useRef(0);
  now.current = s; conf.current = settings; sheet.current = sheetOpen; at.current = index;
  const act = useCallback((a: Act) => { if (a === 'stop') stoppedAt.current = performance.now(); if (a === 'drinkMore') tea.current = Math.min(1, tea.current + 0.45); send({ e: 'act', act: a }); }, []);

  // ---- start up
  useEffect(() => {
    const st = createSafely(), tm = new Team(); team.current = tm; stage.current = st.stage; let gone = false;
    function createSafely(): { stage: StageApi | null; why?: string } { try { return { stage: createStage(canvas.current!) }; } catch { return { stage: null, why: 'This browser can’t draw 3D pictures, which Mkono needs.' }; } }
    if (!st.stage) setBoot({ at: 'broken', progress: 0, why: st.why });
    else Promise.all([st.stage.load((p) => !gone && setBoot({ at: 'loading', progress: p * 0.8 })), tm.ready]).then(() => { if (!gone) setBoot({ at: 'ok', progress: 1 }); }, (e) => { console.warn(e); if (!gone) setBoot({ at: 'broken', progress: 0, why: 'Something Mkono needs didn’t load. The connection may have dropped.' }); });
    const size = new ResizeObserver(() => st.stage?.resize()); size.observe(canvas.current!);
    tm.onState = (l) => {
      const p = now.current.phase; st.stage?.setArm(l.q, l.slosh);
      if (p === 'coming' && l.s >= 1 && l.speed < 0.02) send({ e: 'arrived' }); else if (p === 'leaving' && l.s <= 0 && l.speed < 0.02) send({ e: 'home' }); else if (p === 'stopped' && l.speed < 0.01) send({ e: 'stoppedIn', ms: performance.now() - stoppedAt.current });
    };
    return () => { gone = true; size.disconnect(); tm.dispose(); st.stage?.dispose(); };
  }, [canvas]);
  useEffect(() => { try { localStorage.setItem(KEY, JSON.stringify(settings)); } catch { /* private window */ } stage.current?.setCalm(settings.calm); }, [settings]);

  // ---- what each phase does
  const ok = boot.at === 'ok';
  useEffect(() => { if (ok) stage.current!.setSetup(s.setup); }, [ok, s.setup]);
  useEffect(() => {
    if (!ok) return; const st = stage.current!, tm = team.current!, id = ++run.current, alive = () => run.current === id;
    const play = async (joints: Float32Array, fps: number, speed: number, each: (i: number) => void) => { const n = joints.length / 4, t0 = performance.now(); for (;;) { if (!alive()) return; const f = Math.min(n - 1, ((performance.now() - t0) / 1000) * fps * speed), i = Math.floor(f), j = Math.min(n - 1, i + 1), k = f - i; const q = [0, 1, 2, 3].map((a) => joints[i * 4 + a] * (1 - k) + joints[j * 4 + a] * k); st.setArm(q); each(i); if (f >= n - 1) return; await frame(); } };
    if (s.phase === 'setup') { tm.halt(); tm.endLive(); st.setBeads(null); st.clearTrails(); st.setTea(1); st.setPerson('here'); st.setView('whole'); st.restArm(); }
    if (s.phase === 'practice') {
      st.clearTrails(); st.setTea(1); st.setPerson('ghost'); st.setView('arm'); let latest: Round | null = null; const began = performance.now(), slow = setTimeout(() => alive() && send({ e: 'slow' }), 60000);
      tm.learn(s.setup, {
        onRound: (r) => { latest = r; if (!alive()) return; send({ e: 'round', tries: r.tries, spilt: r.spilt, touched: r.touched }); for (const x of [r.sample, r.best]) if (x.path) st.addTrail(x.path, x.spill > 0 ? 'spilt' : x.touch > 0 ? 'touched' : 'clean'); },
        onFailed: () => alive() && send({ e: 'failedTest' }), onPassed: (g, exam) => { clearTimeout(slow); if (alive()) send({ e: 'passed', g, exam }); },
      });
      void (async () => {
        for (let n = 0; alive(); n++) {
          while (alive() && !latest) await wait(60); if (!alive()) return; const won = now.current.g, r = latest as unknown as Round, g = won ?? (n < 2 ? r.sampleG : r.bestG), rep = await tm.replay(s.setup.side, g); let wet = false;
          await play(rep.joints, rep.fps, 2, (i) => { const f = Math.min(i, rep.slosh.length / 2 - 1); if (rep.spillAt >= 0 && !wet && i / rep.fps >= rep.spillAt) { wet = true; st.splash(); } void f; }); if (!alive()) return; await wait(180);
          if (won && performance.now() - began > 9000) { send({ e: 'showTest' }); return; }
        }
      })();
      return () => { clearTimeout(slow); if (!now.current.g) tm.halt(); };
    }
    if (s.phase === 'exam' && s.exam && s.g) {
      const e = s.exam, g = s.g; st.clearTrails(); st.setView('arm');
      void (async () => { await wait(500); if (!alive()) return; await play(e.joints, e.fps, 1, (i) => st.setBeads(e.beads.subarray(i * 42, i * 42 + 42))); if (!alive()) return; send({ e: 'testOver' }); })(); void g;
    }
    if (s.phase === 'ready') { st.setBeads(null); st.clearTrails(); st.setPerson('here'); st.setView('whole'); tea.current = 1; st.setTea(1); st.restArm(); tm.live(s.setup, s.g!); }
    if (s.phase === 'coming' || s.phase === 'leaving') { if (s.phase === 'coming') st.setView('face'); tm.go(s.dir); }
    if (s.phase === 'stopped') tm.stop();
    if (s.phase === 'done') st.setView('whole');
    if (s.phase === 'atLips') void (async () => { let t = performance.now(); while (alive()) { const n = performance.now(); tea.current = Math.max(0.3, tea.current - ((n - t) / 1000) * 0.11); t = n; st.setTea(tea.current); await frame(); } })();
    return () => { run.current++; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ok, s.phase]);

  // ---- one switch: walk through the choices, and read every press
  const list = choices(s), scanning = ok && settings.oneSwitch && !sheetOpen && list.length > 0 && !moving(s.phase);
  useEffect(() => { setIndex(0); }, [s.phase, s.slow, s.examOver]);
  useEffect(() => { if (!scanning) return; const t = setInterval(() => { if (!document.hidden) setIndex((i) => (i + 1) % choices(now.current).length); }, PACE[settings.pace]); return () => clearInterval(t); }, [scanning, settings.pace, s.phase, s.examOver, s.slow, turn]);
  const press = useCallback(() => { const c = choices(now.current)[at.current]; if (c) { act(c.act); setTurn((v) => v + 1); } }, [act]);
  useEffect(() => {
    if (!ok) return; let swallow = false;
    const isControl = (t: EventTarget | null) => t instanceof Element && !!t.closest('button,a,input,select,label,[role=dialog]');
    const read = (kind: 'key' | 'pointer', e: KeyboardEvent | MouseEvent) => meaning({ kind, key: (e as KeyboardEvent).key, repeat: (e as KeyboardEvent).repeat, onControl: isControl(e.target) }, { moving: moving(now.current.phase), oneSwitch: conf.current.oneSwitch, sheetOpen: sheet.current, sinceStop: performance.now() - stoppedAt.current });
    const kill = (e: Event) => { e.preventDefault(); e.stopPropagation(); };
    const key = (e: KeyboardEvent) => { const m = read('key', e); if (m === 'stop') { kill(e); act('stop'); } else if (m === 'ignore') kill(e); else if (m === 'choose') { kill(e); press(); } };
    const down = (e: PointerEvent) => { swallow = false; if (read('pointer', e) === 'stop') { swallow = true; kill(e); act('stop'); } };
    const click = (e: MouseEvent) => { if (swallow) { swallow = false; kill(e); return; } if (e.detail === 0) return; const m = read('pointer', e); if (m === 'ignore') kill(e); else if (m === 'choose') { kill(e); press(); } }; // detail 0: a click made by the keyboard
    addEventListener('keydown', key, true); addEventListener('pointerdown', down, true); addEventListener('click', click, true); return () => { removeEventListener('keydown', key, true); removeEventListener('pointerdown', down, true); removeEventListener('click', click, true); };
  }, [ok, act, press]);
  useEffect(() => { (window as unknown as Record<string, unknown>).__mkono = { get phase() { return now.current.phase; }, get state() { return now.current; }, choices: () => choices(now.current).map((c) => c.label), choose: (l: string) => { const c = choices(now.current).find((x) => x.label === l); if (c) act(c.act); return !!c; }, press }; }, [act, press]);
  return { s, boot, settings, setSettings, act, list, index: scanning ? Math.min(index, list.length - 1) : -1, scanning };
}
