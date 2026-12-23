// "How it's made": the flat picture Meshy was given, next to the model that came back, and the arm cut at its joints. The 3D part is drawn by scene/made.ts on the same canvas, behind this.
import { useEffect, useRef, useState } from 'react';
import { MODELS, MODEL_NAME, STEP_NAME, madeTag, madeWords, nextModel, nextStep, showModel, stepsOf } from '../flow/made.ts';
import type { Made, MadeAct, Model } from '../flow/made.ts';
import type { Box } from '../scene/types.ts';

const file = (m: Model) => `${import.meta.env.BASE_URL}made/${m}.webp`; // made by tools/pictures.py
const ALT: Record<Model, string> = {
  arm: 'A flat picture of a cream robot arm standing straight, with brass joints and rows of beads.', chair: 'A flat picture of a blue wheelchair with a green seat.', kettle: 'A flat picture of a cream and blue enamel kettle.',
  shosho: 'A flat picture of a grandmother in a patterned dress and headwrap, sitting.', baraka: 'A flat picture of a schoolboy in a red jumper, sitting.',
};
const CAPTION = 34; // pixels kept free under the model for its name

export default function MadeView({ v, lit, go, place, turn }: { v: Made; lit: MadeAct | null; go(v: Made | null): void; place(b: Box): void; turn(dx: number, dy: number): void }) {
  const spot = useRef<HTMLDivElement>(null), panel = useRef<HTMLElement>(null), hold = useRef<{ x: number; y: number } | null>(null), [turned, setTurned] = useState(false), flat = v.step === 'picture', steps = stepsOf(v.model);
  useEffect(() => { panel.current?.focus({ preventScroll: true }); }, []); // the button that opened this view is gone, so start the keyboard here
  useEffect(() => { // the model stands in the middle of whatever space the picture and the panel leave
    const el = spot.current!, fit = () => { const r = el.getBoundingClientRect(); place({ x: r.left, y: r.top, w: r.width, h: Math.max(1, r.height - CAPTION) }); }, seen = new ResizeObserver(fit);
    fit(); seen.observe(el); addEventListener('resize', fit); return () => { seen.disconnect(); removeEventListener('resize', fit); };
  }, [place]);
  useEffect(() => {
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') go(null); else if (!flat && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) { e.preventDefault(); turn(e.key === 'ArrowLeft' ? -24 : 24, 0); setTurned(true); } };
    addEventListener('keydown', key); return () => removeEventListener('keydown', key);
  }, [go, turn, flat]);
  return (<div className="made">
    <div className={`madebox ${flat ? '' : 'solid'}`}
      onPointerDown={(e) => { if (flat) return; hold.current = { x: e.clientX, y: e.clientY }; e.currentTarget.setPointerCapture(e.pointerId); }}
      onPointerMove={(e) => { const h = hold.current; if (!h) return; const dx = e.clientX - h.x, dy = e.clientY - h.y; turn(dx, dy); hold.current = { x: e.clientX, y: e.clientY }; if (!turned && Math.abs(dx) + Math.abs(dy) > 2) setTurned(true); }}
      onPointerUp={() => { hold.current = null; }} onPointerCancel={() => { hold.current = null; }}>
      {v.step !== 'cut' && <figure key={v.model} className={`given ${flat ? '' : 'beside'}`}><img src={file(v.model)} alt={ALT[v.model]} draggable={false} /><figcaption>{flat ? 'The picture given to Meshy' : 'Given to Meshy'}</figcaption></figure>}
      <div className="spot" ref={spot}>{!flat && <p className="name">{madeTag(v.model)}</p>}{!flat && !turned && <p className="drag">Drag to turn it</p>}</div>
    </div>
    <main className="plate panel" ref={panel} tabIndex={-1} aria-label="How it’s made">
      <div className="steps" role="group" aria-label="Steps" style={{ gridTemplateColumns: `repeat(${steps.length}, 1fr)` }}>
        {steps.map((k, i) => <button key={k} aria-pressed={k === v.step} className={`${k === v.step ? 'main' : ''} ${lit === 'step' && k === nextStep(v) ? 'lit' : ''}`} onClick={() => go({ ...v, step: k })}>{i + 1}. {STEP_NAME[k]}</button>)}
      </div>
      <div className="story"><p>{madeWords(v)}</p>{v.step === 'cut' && <p className="shapes"><i aria-hidden="true" />The shapes the physics uses</p>}</div>
      <div className="strip" role="group" aria-label="The five models">
        {MODELS.map((m) => <button key={m} aria-pressed={m === v.model} className={`${m === v.model ? 'on' : ''} ${lit === 'model' && m === nextModel(v) ? 'lit' : ''}`} onClick={() => go(showModel(m))}><img src={file(m)} alt="" draggable={false} /><span>{MODEL_NAME[m]}</span></button>)}
      </div>
    </main>
  </div>);
}
