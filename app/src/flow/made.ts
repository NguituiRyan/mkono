// "How it's made": which model is on show, which step, and what one switch can pick there. Pure, like machine.ts.
export const MODELS = ['arm', 'chair', 'kettle', 'shosho', 'baraka'] as const;
export type Model = (typeof MODELS)[number];
export type MadeStep = 'picture' | 'model' | 'cut';
export interface Made { model: Model; step: MadeStep }
export type MadeAct = 'step' | 'model' | 'close';
export const MODEL_NAME: Record<Model, string> = { arm: 'Arm', chair: 'Chair', kettle: 'Kettle', shosho: 'Shosho', baraka: 'Baraka' };
export const STEP_NAME: Record<MadeStep, string> = { picture: 'One picture', model: 'Meshy’s model', cut: 'Cut to move' };
const THE: Record<Model, string> = { arm: 'The arm', chair: 'The wheelchair', kettle: 'The kettle', shosho: 'Shosho', baraka: 'Baraka' };
/** The quiet name tag next to each model, in the room and in this view. */
export const madeTag = (m: Model) => `${m === 'chair' ? 'Wheelchair' : MODEL_NAME[m]}, made with Meshy`;

/** Only the arm has to bend, so only the arm was cut. */
export const stepsOf = (m: Model): MadeStep[] => (m === 'arm' ? ['picture', 'model', 'cut'] : ['picture', 'model']);
const after = <T,>(list: readonly T[], v: T) => list[(list.indexOf(v) + 1) % list.length];
export const nextStep = (v: Made) => after(stepsOf(v.model), v.step);
export const nextModel = (v: Made) => after(MODELS, v.model);
export const showModel = (model: Model): Made => ({ model, step: 'picture' }); // every model starts where Meshy started, with its picture

/** Three choices light up in turn. Each one is a real button on the screen: the next step, the next model, and Close. */
export const madeChoices = (v: Made): { act: MadeAct; label: string }[] => [{ act: 'step', label: STEP_NAME[nextStep(v)] }, { act: 'model', label: MODEL_NAME[nextModel(v)] }, { act: 'close', label: 'Close' }];
export const pickMade = (v: Made, a: MadeAct): Made | null => (a === 'step' ? { ...v, step: nextStep(v) } : a === 'model' ? showModel(nextModel(v)) : null);

export function madeWords({ model, step }: Made): string {
  if (step === 'picture') return `${THE[model]} started as this one flat picture, which was given to Meshy.`;
  if (step === 'cut') return 'A script measured the joints and cut the model there. Its three joints, the rim of its foot, and the floor and collar that hold the cup were then rebuilt in Blender.';
  return model === 'arm' ? 'Meshy 6 Lite turned that picture into this 3D model, all in one piece, then coloured it. Some parts were repaired afterwards: see step 3.' : model === 'chair' ? 'Meshy 6 Lite turned that picture into this 3D model, then coloured it. The tubes that hold the footplates were rebuilt afterwards in Blender.' : 'Meshy 6 Lite turned that picture into this 3D model, then coloured it. After shrinking and repairs, all five models come to about 153,000 triangles.';
}
