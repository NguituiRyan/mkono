// The film: recorded runs of the simulator, played on the same 3D stage as the demo, one exact frame at a time. Not part of the public build.
import '@fontsource-variable/bricolage-grotesque';
import '@fontsource-variable/atkinson-hyperlegible-next';
import '../index.css';
import './film.css';
import { createStage } from '../scene/stage.ts';
import { personFor } from '../sim/world.ts';
import type { Setup, V3 } from '../sim/world.ts';
import runRaw from '../../../film/data/run.json?raw';
import timeRaw from '../../../film/data/timeline.json?raw';
interface Track { q: number[]; sl: number[]; s: number[] } interface Rep { q: number[]; sl: number[]; spillAt: number; fps: number }
interface Run { hero: { tries: number; spilt: number; touched: number; dur: number; rounds: { tries: number; spilt: number; touched: number; trails: { k: 'spilt' | 'touched' | 'clean'; p: number[] }[] }[]; reach: number; kept: number }; exam: { q: number[]; b: number[]; fps: number }; open: Track; stop: Track; reps: Rep[]; lean: Track; seat: Track; boy: Track; miss: number; rest: number }
interface Shot { id: string; start: number; end: number; say: { t: string; a: number; b: number }[] }
const run = JSON.parse(runRaw) as Run, line = JSON.parse(timeRaw) as { total: number; shots: Shot[]; press: { go: number; stop: number; resume: number } }, FPS = 30;
const pics = import.meta.glob('../../../film/made/*.{png,jpg}', { eager: true, query: '?url', import: 'default' }) as Record<string, string>, pic = (n: string) => Object.entries(pics).find(([k]) => k.includes(`/${n}.`))![1];
let sd = 7; Math.random = () => { sd = (sd + 0x6d2b79f5) | 0; let t = Math.imul(sd ^ (sd >>> 15), 1 | sd); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; // the same splashes every time
const $ = (i: string) => document.getElementById(i)!, st = createStage($('c') as HTMLCanvasElement, true), num = (n: number) => n.toLocaleString('en-GB');
const A: Setup = { who: 'shosho', seat: 0, lean: 0, side: 'right' }, ease = (x: number) => { const k = Math.max(0, Math.min(1, x)); return k * k * (3 - 2 * k); }, mix = (a: V3, b: V3, k: number) => a.map((v, i) => v + (b[i] - v) * k) as V3;
type Cam = { e: V3; t: V3; f: number; x?: number }; const move = (a: Cam, b: Cam, k: number) => { const e = ease(k); st.shoot(mix(a.e, b.e, e), mix(a.t, b.t, e), a.f + (b.f - a.f) * e, (a.x ?? 0) + ((b.x ?? 0) - (a.x ?? 0)) * e); };
const pose = (tr: { q: number[]; sl?: number[] }, f: number) => { const n = tr.q.length / 4, i = Math.max(0, Math.min(n - 1, Math.floor(f))), j = Math.min(n - 1, i + 1), k = Math.max(0, Math.min(1, f - i)); st.setArm([0, 1, 2, 3].map((a) => tr.q[i * 4 + a] * (1 - k) + tr.q[j * 4 + a] * k), tr.sl ? [tr.sl[i * 2], tr.sl[i * 2 + 1]] : [0, 0]); };
let html = ''; const ui = (h: string) => { if (h !== html) { html = h; $('ui').innerHTML = h; } };
const scene = (s: Setup, m: 'here' | 'ghost') => { st.setSetup(s); st.setPerson(m); st.setBeads(null); st.clearTrails(); st.setTea(1); };
const button = (t: string, c = '') => `<button class="${c}">${t}</button>`, panel = (h: string, p: string, rest: string) => `<main class="plate panel"><div class="text"><h2>${h}</h2><p>${p}</p></div>${rest}</main>`, sw = (down: boolean) => `<div class="sw ${down ? 'down' : ''}"><b><span>One switch</span></b><div class="base"></div><div class="cap"></div></div>`;
const face = (s: Setup, near = 0): Cam => { const u = personFor(s).lip[2]; return { e: mix([1.5, u + 0.16, -0.98], [1.08, u + 0.07, -0.66], near), t: mix([0.24, u - 0.13, -0.02], [0.25, u - 0.05, 0.0], near), f: 32 }; };
const wide: Cam = { e: [2.95, 1.5, 1.6], t: [0.14, 0.76, 0.02], f: 32 }, armView: Cam = { e: [1.95, 1.62, 1.42], t: [0.22, 0.93, 0.06], f: 32 };

type Play = { in(): void; at(t: number, s: Shot): void }; let part = -1; const cut = (n: number, f: () => void) => { if (part !== n) { part = n; f(); } };
const PLAY: Record<string, Play> = {
  open: { in() { scene(A, 'here'); }, at(t, s) { const b = s.say[1].a; pose(run.open, (t - b - 0.55) * FPS); if (t < b - 0.1) move({ ...wide, e: [3.2, 1.45, 1.35] }, { ...wide, e: [2.8, 1.45, 1.05] }, t / b); else move(face(A), face(A, 1), (t - b) / (s.end - s.start - b - 0.5)); } },
  people: { in() { part = -1; }, at(t, s) {
    const [a, b, c, d, e] = s.say, L: Setup = { ...A, lean: 8 }, C: Setup = { ...A, seat: 0.08 }, B: Setup = { ...A, who: 'baraka' }, go = (tr: Track, land: number) => pose(tr, (t - land) * FPS + tr.s.findIndex((x) => x >= 1) + 4);
    if (t < b.a - 0.15) { cut(0, () => { scene(A, 'here'); ui(''); }); st.restArm(); move({ ...wide, e: [2.6, 1.3, 1.5], t: [0.14, 0.85, 0.02] }, { ...wide, e: [2.4, 1.3, 1.35], t: [0.14, 0.88, 0.02] }, (t - a.a) / 3); }
    else if (t < c.a - 0.15) { cut(1, () => scene(L, 'here')); go(run.lean, c.a - 0.6); move({ ...face(L), e: [1.9, 1.3, -0.5] }, { ...face(L), e: [1.8, 1.28, -0.48] }, (t - b.a) / 2); }
    else if (t < d.a - 0.15) { cut(2, () => scene(C, 'here')); go(run.seat, d.a - 0.6); move({ e: [2.0, 1.15, -1.15], t: [0.18, 0.9, 0], f: 32 }, { e: [1.9, 1.15, -1.1], t: [0.18, 0.92, 0], f: 32 }, (t - c.a) / 2); }
    else if (t < e.a - 0.25) { cut(3, () => scene(B, 'here')); go(run.boy, e.a - 0.75); move(face(B), face(B, 0.25), (t - d.a) / 2.4); }
    else { cut(4, () => scene(B, 'ghost')); go(run.open, e.a + 0.9); const u = personFor(B).lip[2]; move({ e: [1.5, u + 0.3, -0.95], t: [0.25, u, 0], f: 32 }, { e: [1.4, u + 0.28, -0.9], t: [0.25, u, 0], f: 32 }, (t - e.a) / 3); ui(t > e.a + 1.0 ? `<div class="tag" style="left:70px;top:70px"><b>Shosho’s movement, Baraka’s chair</b>It misses his lips by ${Math.round(run.miss * 100)} cm.</div>` : ''); }
  } },
  learn: (() => { let shown = 0, rep = -1, t0 = 0, wet = false; return { in() { scene(A, 'ghost'); shown = 0; rep = -1; }, at(t, s) {
    const R = run.hero.rounds, N = R.length, begin = s.say[0].a + 1.1, k = Math.max(0, Math.min(1, (t - begin) / (s.say[4].b + 0.25 - begin))), want = Math.ceil(k * N);
    while (shown < want) { const r = R[shown++]; for (const q of r.trails) st.addTrail(q.p, q.k); if (shown === N) st.addTrail(r.trails.at(-1)!.p, 'passed'); }
    const cur = run.reps[Math.max(0, rep)], len = cur.q.length / 4 / cur.fps / 2; if (t >= begin && (rep < 0 || t - t0 > len + 0.12)) { if (k < 1 || rep < 5) { rep = k >= 0.97 ? 5 : Math.min(4, Math.floor(k * 5)); t0 = t; wet = false; } }
    if (rep >= 0) { const p = run.reps[rep], x = (t - t0) * 2; pose(p, x * p.fps); if (!wet && p.spillAt >= 0 && x >= p.spillAt) { wet = true; st.splash(); } } else st.restArm();
    const o = t / 14; move({ ...armView, e: [2.15, 1.55, 1.15], x: 230 }, { ...armView, e: [1.8, 1.7, 1.6], x: 230 }, o); const r = R[Math.max(0, shown - 1)], z = shown ? r : { tries: 0, spilt: 0, touched: 0 }, on = (i: number) => (t >= s.say[i].a - 0.05 ? 'on' : '');
    ui(panel('Practising on an empty chair', `The blue shape is the space ${'Shosho'} will take up.`, `<dl class="counters"><div><dt>Tries</dt><dd>${num(z.tries)}</dd></div><div><dt>Spilt</dt><dd class="spilt">${num(z.spilt)}</dd></div><div><dt>Touched</dt><dd class="touched">${num(z.touched)}</dd></div></dl><div class="keys"><p class="${on(1)}"><i style="background:#D9381E"></i>Spilt the tea</p><p class="${on(2)}"><i style="background:#F2A81D"></i>Touched her space</p><p class="${on(3)}"><i style="background:#1F7A4D"></i>Neither</p></div>`));
  } }; })(),
  test: { in() { scene(A, 'ghost'); }, at(t, s) {
    const e = run.exam, n = e.q.length / 4, f = Math.max(0, Math.min(n - 1, Math.round((t - s.say[0].b) * e.fps))), over = f >= n - 1; pose(e, f); st.setBeads(e.b.slice(f * 42, f * 42 + 42)); move({ e: [1.5, 1.24, 0.72], t: [0.42, 0.97, 0.0], f: 32, x: 210 }, { e: [1.3, 1.36, 0.62], t: [0.3, 1.1, 0.0], f: 32, x: 210 }, (t - s.say[0].b) / 4.6);
    ui(panel(over ? 'Passed the bead test' : 'The bead test', over ? 'Now Shosho can sit down.' : '14 loose beads instead of tea.', `<div class="results"><div class="beads">${Array.from({ length: 14 }, (_, i) => `<i class="${over ? 'in' : ''}" style="background:${['#D9381E', '#F6EBD3', '#17409A', '#F2A81D', '#1F7A4D'][i % 5]}"></i>`).join('')}</div>${over ? `<ul><li><b>${run.hero.kept} of 14</b> beads kept</li><li>Stops <b>${Math.round(run.hero.reach * 1000)} mm</b> from the lips</li></ul>` : ''}</div>`));
  } },
  sit: { in() { scene(A, 'ghost'); part = -1; }, at(t, s) { if (t > s.say[0].b - 0.55) cut(1, () => st.setPerson('here')); move({ ...wide, e: [2.7, 1.4, 1.5] }, { ...wide, e: [2.62, 1.4, 1.42] }, t / 3); } },
  switch: { in() { scene(A, 'here'); part = -1; }, at(t, s) {
    const P = line.press, stopAt = P.go + P.stop, lit = t < s.say[1].a ? -1 : t < s.say[1].a + 0.85 ? 1 : t < s.say[1].a + 1.7 ? 0 : t < P.go - 0.75 ? 1 : 0, down = (t > P.go - 0.1 && t < P.go + 0.22) || (t > stopAt - 0.08 && t < stopAt + 0.26);
    pose(run.stop, (t - P.go) * FPS); if (t < P.go + 0.45) move({ ...wide, e: [2.75, 1.45, 1.35], x: 190 }, { ...wide, e: [2.55, 1.42, 1.2], x: 190 }, t / 6); else move({ ...face(A), x: 170 }, { ...face(A, 0.35), x: 170 }, (t - P.go) / 5);
    ui((t < P.go ? panel('Shosho is back', 'The arm waits for a signal.', `<div class="actions">${button('Bring the tea', `main ${lit === 0 ? 'lit' : ''}`)}${button('Change the person', lit === 1 ? 'lit' : '')}</div>`) : t < stopAt ? panel('Bringing the tea', 'Any key or tap stops it.', `<div class="actions">${button('Stop', 'stop')}</div>`) : panel('Stopped', t < stopAt + run.rest ? 'Holding still.' : `It came to rest ${run.rest.toFixed(2)} seconds after the press.`, `<div class="actions">${button('Carry on', `main ${t > stopAt + 0.5 ? 'lit' : ''}`)}${button('Take it back')}</div>`)) + sw(down));
  } },
  lips: { in() { scene(A, 'here'); }, at(t, s) {
    const sws = line.shots.find((x) => x.id === 'switch')!, g = t + (s.start - sws.start) - line.press.go, i = Math.max(0, Math.floor(g * FPS)), there = (run.stop.s[Math.min(i, run.stop.s.length - 1)] ?? 0) >= 1; pose(run.stop, g * FPS); st.setTea(1 - Math.max(0, t - 2.6) * 0.09); move({ ...face(A, 0.35), x: 170 }, { ...face(A, 0.85), x: 170 }, t / 4.5);
    ui((there ? panel('Take your time', 'The cup stays until Shosho says so.', `<div class="actions">${button('I’m done', `main ${t % 1.7 > 0.85 ? 'lit' : ''}`)}${button('Keep drinking', t % 1.7 > 0.85 ? '' : 'lit')}</div>`) : panel('Bringing the tea', 'Any key or tap stops it.', `<div class="actions">${button('Stop', 'stop')}</div>`)) + sw(t < 0.22));
  } },
  made: { in() {}, at(t, s) { const N = ['arm', 'chair', 'kettle', 'shosho', 'baraka'], b = s.say[1].a; ui(`<div class="made"><h3>Blender design</h3><div class="row">${N.map((n, i) => `<figure style="opacity:${ease((t - 0.35 - i * 0.55) / 0.35)}"><img src="${pic(`b-${n}`)}"></figure>`).join('')}</div><div class="dark"><h3 style="opacity:${ease((t - b + 0.1) / 0.3)}">Meshy model</h3><div class="row">${N.map((n, i) => `<figure style="opacity:${ease((t - b - i * 0.3) / 0.3)}"><img class="soft" src="${pic(`m-${n}`)}"></figure>`).join('')}</div></div></div>`); } },
  end: { in() { scene(A, 'here'); }, at(t, s) { const e = s.say[2].a; st.restArm(); move({ ...wide, e: [2.6, 1.35, 0.9], t: [0.14, 0.82, 0.02] }, { ...wide, e: [3.3, 1.5, 1.7], t: [0.14, 0.72, 0.02], x: 380 }, t / (e + 0.6)); const o = ease((t - e + 0.15) / 0.4); ui(o > 0 ? `<div class="title" style="opacity:${o}"><h1>Mkono</h1><p>It learns the person it serves.</p><small>Models: Blender and Meshy. Physics: MuJoCo.<br>Code and Blender scripts: Claude Code.<br>Voice: Kokoro, a computer voice.<br>Made by Ryan Nguitui, Kenya.</small></div>` : ''); } },
};

let cur = -1, prev = -1;
/** Frames must be asked for in order inside a shot; a shot may be entered at its first frame. */
async function frame(f: number) {
  const T = f / FPS, i = Math.max(0, line.shots.findIndex((s) => T < s.end - 1e-6)), s = line.shots[i]; if (i !== cur) { cur = i; part = -1; ui(''); PLAY[s.id].in(); }
  const t = T - s.start; PLAY[s.id].at(t, s); const w = s.say.find((x) => t >= x.a - 0.08 && t < x.b + 0.28), c = w && s.id !== 'end' ? w.t : w && !w.t.startsWith('Mkono. It') ? w.t : ''; $('cap').innerHTML = c ? `<span>${c}</span>` : ''; st.frame(f === prev + 1 ? 1 / FPS : 0); prev = f;
  await Promise.all([...document.images].map((m) => m.decode().catch(() => 0))); return s.id;
}
async function cover() {
  scene(A, 'here'); const n = run.open.s.findIndex((x) => x >= 1) + 12; pose(run.open, n); const u = personFor(A).lip[2]; st.shoot([1.66, u + 0.1, -0.94], [0.3, u - 0.06, 0.02], 32, 340); $('cap').innerHTML = '';
  ui('<div style="position:absolute;left:88px;top:58px"><h1 style="font-size:224px;line-height:.86;color:#17409A;letter-spacing:-.045em">Mkono</h1><p style="font-size:45px;line-height:1.2;margin-top:22px;white-space:nowrap">A robot arm that learns the person it serves</p></div>'); st.frame(0); st.frame(0); prev = -1; cur = -1;
}
/** One close look at each model, working in the scene: the "in your work" half of each Meshy pair. */
function pair(n: string) {
  const B: Setup = { ...A, who: 'baraka' }, at = (tr: Track, k: number) => pose(tr, tr.s.findIndex((x) => x >= k) + (k >= 1 ? 12 : 0)), ua = personFor(A).lip[2], ub = personFor(B).lip[2]; ui(''); $('cap').innerHTML = ''; prev = cur = -1;
  if (n === 'arm') { scene(A, 'ghost'); at(run.open, 0.45); st.shoot([1.75, 1.35, 1.15], [0.4, 0.98, 0.1], 27); } if (n === 'chair') { scene(A, 'ghost'); st.restArm(); st.shoot([2.7, 1.35, 1.75], [0.12, 0.6, 0], 27); }
  if (n === 'kettle') { scene(A, 'here'); at(run.open, 1); st.shoot([1.7, 1.2, -0.75], [0.5, 0.88, -0.12], 21); } if (n === 'shosho') { scene(A, 'here'); at(run.open, 1); st.shoot([1.9, ua + 0.05, -0.75], [0.12, ua - 0.24, 0], 32); } if (n === 'baraka') { scene(B, 'here'); at(run.boy, 1); st.shoot([1.8, ub + 0.12, -0.8], [0.14, ub - 0.2, 0], 32); }
  st.frame(0); st.frame(0);
}
(window as unknown as Record<string, unknown>).__film = { cover, pair, ready: Promise.all([st.load(), document.fonts.ready, document.fonts.load("750 40px 'Bricolage Grotesque Variable'"), document.fonts.load("400 40px 'Atkinson Hyperlegible Next Variable'")]).then(() => true), frame, line, fps: FPS };
