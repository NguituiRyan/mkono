// node src/sim/live.test.mjs: the live arm. It first learns one movement for itself (setup 1 of RESULTS.md, seeds 5, 82 and 159), so it needs no other file and runs on a clean copy. The longer studies are in results.mjs.
import assert from 'node:assert/strict'; import load from '@mujoco/mujoco';
import { ArmSim, LIVE, SETTLE, duration, person } from './arm.ts'; import { Search } from './search.ts'; import { BEADS, DT, PASS, PAUSE, TRAY } from './world.ts';
const sim = new ArmSim(await load(), 'right'), p = person({ who: 'shosho', seat: 0, lean: 0, side: 'right' }), far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]), T0 = performance.now(), secs = () => ((performance.now() - T0) / 1000).toFixed(0);
const steps = (n, each) => { let s; for (let i = 0; i < n; i++) { s = sim.liveStep(DT); each?.(s, i); } return s; };
let failed = 0; const check = (name, fn) => { try { fn(); console.log('ok    ' + name); } catch (e) { failed++; console.log(`FAIL  ${name}\n      ${e.message}`); } };

const good = (x) => x.reach < PASS.reach * 0.8 && x.spill === 0 && x.touch === 0 && !x.bend && x.faceSpeed < PASS.faceSpeed * 0.9;
function learn() {
  const isl = [5, 82, 159].map((seed) => ({ seed, n: 0, s: new Search(seed) })), no = { beads: 0, stops: 0 }; let tries = 0;
  while (tries < 7200) for (const I of isl) {
    if (I.s.generation >= 60) I.s = new Search(I.seed + ++I.n * 7001);
    const g = I.s.ask(), r = g.map((x) => sim.attempt(p, x)); I.s.tell(r.map((x) => x.fit)); tries += 16; const b = r.reduce((a, x, j) => (x.fit > r[a].fit ? j : a), 0);
    if (good(r[b])) { const e = sim.exam(p, g[b]); if (e.passed) return { g: g[b], score: r[b], exam: e, tries, no }; no[e.stops ? 'stops' : 'beads']++; }
  }
  console.log(`FAIL  nothing passed in ${tries} tries (${no.beads} refused by the bead test, ${no.stops} by the Stop check), so nothing else can be tested`); process.exit(1);
}
const { g, score, exam, tries, no } = learn(), dur = duration(g), T = Math.round(dur / DT), pause = { lip: p.lip, ...PAUSE };
console.log(`learnt in ${tries} tries and ${secs()} s, a movement of ${dur.toFixed(2)} s. Refused before it: ${no.beads} by the bead test, ${no.stops} by the Stop check\n`, exam.stops);

// ---- the tea estimate and the contact checks, on a cup put somewhere by hand
/** What the checks read from the model, for a cup standing at `at` with these three axes as columns, and the rest of the arm far away. */
const put = (at, R) => { const xpos = new Float64Array(18).fill(5), xmat = new Float64Array(54); xpos.set(at, 15); xmat.set(R, 45); return { xpos, xmat, site_xpos: Float64Array.of(at[0], at[1], at[2] + 0.15) }; };
const UP = [1, 0, 0, 0, 1, 0, 0, 0, 1], forward = (a) => [Math.cos(a), 0, Math.sin(a), 0, 1, 0, -Math.sin(a), 0, Math.cos(a)], left = (a) => [1, 0, 0, 0, Math.cos(a), Math.sin(a), 0, -Math.sin(a), Math.cos(a)], hold = (R, n) => { sim.calm(); let over = 0; for (let i = 0; i < n; i++) over = sim.slosh(put([0, 0, 1], R)).over; return over; };
check('a cup held at 10 degrees leans the right way, by 0.36 of the limit', () => {
  const a = (10 * Math.PI) / 180; assert.equal(hold(forward(a), 1200), 0); assert.ok(Math.abs(sim.k.sx + Math.tan(a)) < 1e-3 && Math.abs(sim.k.sy) < 1e-9, `tilted forward, the surface leans ${sim.k.sx}, ${sim.k.sy}`); assert.ok(Math.abs(sim.rocking() - 0.3615) < 0.003, `${sim.rocking()} of the limit`);
  assert.equal(hold(left(a), 1200), 0); assert.ok(Math.abs(sim.k.sy + Math.tan(a)) < 1e-3 && Math.abs(sim.k.sx) < 1e-9, `tilted left, the surface leans ${sim.k.sx}, ${sim.k.sy}`);
});
check('a cup on its side or upside down counts as spilt', () => { for (const a of [90, 135, 180]) { assert.ok(hold(forward((a * Math.PI) / 180), 400) > 0, `${a} degrees`); assert.ok(sim.rocking() > 1, `${a} degrees`); } assert.equal(hold(UP, 400), 0); assert.ok(sim.rocking() < 1e-9); });
check('something at the rim of the cup is a touch, upright or tilted', () => {
  const dot = (x, y, z) => ({ keepOut: [{ a: [x, y, z], b: [x, y, z + 1e-6], r: 0.001 }] });
  assert.ok(sim.gap(put([0, 0, 1], UP), dot(0.032, 0, 1.083)) < 0, 'upright, at the rim'); assert.ok(sim.gap(put([0, 0, 1], UP), dot(0.05, 0, 1.083)) > 0, 'upright, 16 mm outside'); assert.ok(sim.gap(put([0, 0, 1], forward(Math.PI / 2)), dot(0.08, 0, 1)) < 0, 'on its side, in the mouth');
});
check('a cup that dips into the tray is a touch, and only over the tray', () => { const a = forward((20 * Math.PI) / 180), z = TRAY.top + 0.005, nobody = { keepOut: [] }; assert.ok(sim.gap(put([TRAY.x, TRAY.y, z], UP), nobody) > 0, 'level, 5 mm up'); assert.ok(sim.gap(put([TRAY.x, TRAY.y, z], a), nobody) < 0, 'tilted, 5 mm up'); assert.ok(sim.gap(put([TRAY.x + 1, TRAY.y, z], a), nobody) > 0, 'beside the tray'); });

// ---- the test before anyone sits down
check('the movement passed both parts of the test', () => { const s = exam.stops; assert.equal(exam.kept, BEADS); assert.equal(s.tried, 38); assert.equal(s.spilt + s.touched + s.fast + s.slow, 0); assert.ok(s.worst <= 1 && s.trip <= 1 && s.longest <= PASS.halt && s.pausedAt >= PASS.pause); });
check('a movement that asks a joint to go past its range is refused, and the further it goes the worse it scores', () => { assert.equal(sim.bend(g), 0); const h = [...g], k = [...g]; h[6] = 3; k[6] = 3.5; assert.ok(sim.bend(h) > 0 && sim.bend(k) > sim.bend(h) + 0.2, `${sim.bend(h)} and ${sim.bend(k)}`); assert.ok(sim.attempt(p, h).bend > 0); assert.ok(!sim.exam(p, h).passed); });
check('a Stop that takes longer than half a second is refused', () => { const was = PASS.halt; PASS.halt = exam.stops.longest - 0.001; try { const e = sim.exam(p, g); assert.ok(!e.passed && e.stops.slow === 1, JSON.stringify(e.stops)); } finally { PASS.halt = was; } });
check('a cup turned over in the bead test loses its beads, and Stop is never tried', () => { const h = [...g]; h[7] += 2.5; const e = sim.exam(p, h); assert.ok(e.kept < BEADS, `${e.kept} kept`); assert.ok(!e.passed && !e.stops); });
check('a Stop that yanks the arm is refused', () => { sim.liveStop = () => { const L = sim.live; L.u = 0; L.pace = L.to = 0; L.t = L.T = 0; }; try { const e = sim.exam(p, g); assert.equal(e.kept, BEADS); assert.ok(!e.passed && e.stops && e.stops.spilt + e.stops.touched + e.stops.fast > 0, JSON.stringify(e.stops)); } finally { delete sim.liveStop; } });
check('the test leaves a live trip exactly as it was', () => { const run = (test) => { const seen = [], see = (s) => seen.push([...s.q, ...s.slosh, s.s, s.tea, s.teaWorst, s.still]); sim.liveStart(g, pause); sim.liveGo(1); steps(Math.round(0.3 * T)); if (test) sim.exam(p, g); steps(20, see); sim.liveStop(); steps(200, see); return seen; }; assert.deepEqual(run(true), run(false)); });
check('a practice try is shown for as long as it is scored', () => { assert.equal(sim.replay(g, 200).joints.length / 4, Math.round((dur + SETTLE) / DT)); });

// ---- stopping
const line = []; sim.liveStart(g); sim.liveGo(1); steps(T + 120, (s) => line.push(s)); const outward = line.length; sim.liveGo(-1); steps(T + 120, (s) => line.push(s));
check('a trip nobody interrupts is the one that was practised, joint for joint', () => { const r = sim.replay(g, 200).joints; for (let i = 0; i < T; i++) line[i].q.forEach((v, j) => assert.ok(Math.abs(v - r[(i + 1) * 4 + j]) < 0.005, `step ${i}, joint ${j}: ${v}, practised ${r[(i + 1) * 4 + j]}`)); });
check('still counts up at the lips and at home, and is 0 on the way', () => { assert.ok(line[outward - 1].s === 1 && line[outward - 1].still > 0.15, 'at the lips'); assert.ok(line.at(-1).s === 0 && line.at(-1).still > 0.15, 'at home'); assert.equal(line[T >> 1].still, 0); });
const begin = (back, f) => { sim.liveStart(g); sim.liveGo(1); if (back) { steps(T + 120); sim.liveGo(-1); } return steps(Math.round(f * T)); };
check('a stop at any moment, going out or coming back, keeps the tea in and stays on the tested path', () => {
  let slow = 0, most = 0;
  for (const back of [false, true]) for (let f = 0.1; f < 0.96; f += 0.05) {
    begin(back, f); sim.liveStop(); let tea = 0, rest = 0, off = 0; steps(400, (s, i) => { tea = Math.max(tea, s.tea); if (s.speed >= 0.01) rest = (i + 1) * DT; if (i % 6 === 0) off = Math.max(off, Math.min(...line.map((x) => far(x.tip, s.tip)))); });
    const at = `${back ? 'back' : 'out'} at ${f.toFixed(2)}`; assert.ok(tea <= 1, `${at}: tea at ${tea.toFixed(2)} of the limit`); assert.ok(rest < 1.5, `${at}: ${rest.toFixed(2)} s to rest`); assert.ok(off < 0.01, `${at}: ${(off * 1000).toFixed(1)} mm off the path`); slow = Math.max(slow, rest); most = Math.max(most, tea);
  }
  console.log(`      slowest to rest ${slow.toFixed(2)} s, hardest rocking ${most.toFixed(2)} of the limit`);
});
check('carrying on and turning back from a stop keep the tea in', () => { for (const back of [false, true]) for (const f of [0.3, 0.5, 0.7]) for (const wait of [30, 300]) for (const dir of [1, -1]) { begin(back, f); sim.liveStop(); steps(wait); sim.liveGo(dir); let tea = 0; steps(300, (s) => { tea = Math.max(tea, s.tea); }); assert.ok(tea <= 1, `${back ? 'back' : 'out'} at ${f}, then ${dir}: ${tea.toFixed(2)}`); } });
const toPause = () => { sim.liveStart(g, pause); sim.liveGo(1); let s; for (let i = 0; i < 4 * T; i++) { s = sim.liveStep(DT); if (s.waiting && s.still >= 0.3) return s; } throw new Error('it never paused'); };
const midway = () => { begin(false, 0.4); sim.liveStop(); return steps(500); };
check('Stop wins straight after any kind of go, and the arm goes no further than its brake', () => {
  const kinds = { 'carry on': () => { midway(); sim.liveGo(1); }, 'come closer': () => { toPause(); sim.liveGo(1, true); }, 'turn back midway': () => { midway(); sim.liveGo(-1); }, 'turn back at the pause': () => { toPause(); sim.liveGo(-1); }, 'set off': () => { sim.liveStart(g, pause); sim.liveGo(1); }, 'go home': () => { sim.liveStart(g); sim.liveGo(1); steps(T + 200); sim.liveGo(-1); } };
  for (const [name, go] of Object.entries(kinds)) for (const n of [0, 1, 2, 20, 70, 100]) {
    go(); steps(n); const L = sim.live, u = L.u, pace = Math.abs(L.pace); sim.liveStop(); const most = n ? (pace * (L.T / 2 + DT)) / L.dur : 0, s = steps(500), at = `${name}, Stop after ${n} steps`;
    assert.ok(Math.abs(L.u - u) <= most + 1e-9, `${at}: went on by ${Math.abs(L.u - u)}, its brake allows ${most}`); assert.ok(s.still > 0.5 && !s.waiting && s.speed < 0.005, `${at}: not at rest`);
  }
});
check('a second Stop changes nothing', () => { const ends = [[], [0], [5], [1, 9]].map((more) => { begin(false, 0.5); sim.liveStop(); for (const n of more) { steps(n); sim.liveStop(); } steps(500 - more.reduce((a, n) => a + n, 0)); return sim.live.u; }); assert.ok(ends.every((u) => u === ends[0]), ends.join(' ')); });

// ---- the pause before the face
check('with the pause off, the arm never waits', () => { sim.liveStart(g); sim.liveGo(1); steps(T + 200, (s) => assert.equal(s.waiting, false)); });
check('with the pause on, it stops about 10 cm short, stays there until it has permission, then arrives gently', () => {
  let s = toPause(); const l = far(s.tip, p.lip); assert.ok(l >= PASS.pause && l < PAUSE.before + 0.02, `waited ${(l * 100).toFixed(1)} cm away`); s = steps(600); assert.ok(s.waiting && s.s < 1 && far(s.tip, p.lip) > l - 0.001, 'it did not stay');
  sim.liveGo(1, true); let face = 0; s = steps(2 * T, (x) => { face = Math.max(face, x.speed); }); assert.ok(s.s === 1 && !s.waiting && far(s.tip, p.lip) < PASS.reach, `ended ${(far(s.tip, p.lip) * 1000).toFixed(1)} mm away`); assert.ok(face < score.faceSpeed, 'the last part was no slower'); assert.equal(s.teaOver, 0); assert.ok(s.teaWorst <= 1);
});
check('from 13 cm to the lips, Carry on never moves the arm without permission', () => {
  let tested = 0;
  for (let mm = 130; mm > 0; mm -= 5) {
    sim.liveStart(g, pause); const u = sim.where(g, p.lip, mm / 1000); if (u > 1) break; sim.live.u = u; steps(400); sim.liveGo(1); const s = steps(300); tested++;
    assert.equal(sim.live.u, u, `${mm} mm: it moved`); assert.ok(s.waiting && s.still > 1, `${mm} mm: it did not ask`); sim.liveGo(1, true); steps(60); assert.ok(sim.live.u > u, `${mm} mm: permission did nothing`);
  }
  assert.ok(tested >= 23, `only ${tested} places tested`); // 130 to 20 mm at least: a movement that passed ends within 15 mm
});
check('turning toward the face again on the way home stops and asks', () => { sim.liveStart(g, pause); sim.live.u = 1; steps(400); sim.liveGo(-1); while (sim.live.u > (sim.live.nearGate + 1) / 2) steps(1); sim.liveGo(1); const s = steps(500); assert.ok(s.waiting && s.still > 0.5 && s.s < 1); });
check('Stop just before the pause keeps its own brake', () => {
  const go = () => { sim.liveStart(g, pause); sim.liveGo(1); }; go(); let n = 0; while (!steps(1).waiting) assert.ok(++n < 2 * T, 'it never began to pause'); // n: steps before the one where the arm starts to pause
  go(); assert.equal(steps(n).waiting, false); sim.liveStop(); const brake = sim.live.T; let s = steps(500, (x) => assert.equal(x.waiting, false)); assert.equal(sim.live.T, brake, 'the pause replaced it'); assert.ok(s.still > 0.5);
  go(); steps(n + 1); const left = sim.live.T - sim.live.t; sim.liveStop(); assert.ok(sim.live.T - sim.live.t <= left + 1e-9, 'Stop during the pause made it slower'); s = steps(500); assert.ok(s.still > 0.5 && !s.waiting);
});
check('no change of pace takes long to plan', () => { const change = ArmSim.prototype.change; let ahead = 0, most = 0; const real = sim.ahead; sim.ahead = function (...a) { ahead += (a[1] + LIVE.settle) / DT; return real.apply(this, a); }; sim.change = function (...a) { ahead = 0; change.apply(this, a); most = Math.max(most, ahead); }; try { for (let f = 0.1; f < 0.96; f += 0.05) { begin(false, f); sim.liveStop(); } } finally { delete sim.ahead; delete sim.change; } console.log(`      at most ${Math.round(most)} steps ahead`); assert.ok(most <= 1500, `${most} steps`); });
console.log(`\n${failed ? `${failed} FAILED` : 'all passed'}, ${secs()} s`); process.exit(failed ? 1 : 0);
