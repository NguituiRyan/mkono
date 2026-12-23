# Mkono

**Mkono** ("arm" in Swahili) is a robot arm for a wheelchair that learns how to bring one particular person their tea, without spilling it or touching them. It practises on an empty chair first, and the person runs all of it with a single switch.

**Try it:** https://mkono.rytrix.co.ke (phone or laptop, nothing to install)

![Mkono](media/cover.png)

This is a simulation. The arm hasn't been built, and it isn't a medical device. People who would use it still need to try it.

## How it works

- The physics is [MuJoCo](https://mujoco.org), running in the browser. The arm tries a movement, is scored on spills, touches and how close the straw ends up to the lips, keeps the better tries and goes again.
- Before anybody sits down, the arm carries 14 loose beads instead of tea. Lose one, and it fails.
- Then it is stopped at 38 moments, on the way there and on the way back. If one of those stops would spill the tea, the movement isn't used.
- One switch does everything: choices light up in turn, a press picks one, and any press stops the arm. It slows down along the path it practised, so stopping doesn't throw the tea out.
- About 10 cm from the lips it waits, until the person says "Come closer".

## What was measured

All in simulation, on 23 December 2026. The full tables are in [app/src/sim/RESULTS.md](app/src/sim/RESULTS.md).

| Test | Result |
|---|---|
| Eight setups: both people, either side, cushions to 8 cm, leaning | All passed, 14 of 14 beads, after 1,088 to 1,696 tries |
| Straw to lips | 4 to 12 mm |
| Stop pressed at 324 moments | None went over the spill limit. The first version did at 155 of them |
| Time until the straw is still, in those stops | 0.34 s at most, in simulated time. On a busy laptop the page's own clock showed 0.31 to 0.53 s |
| Cup and tea from 60 to 350 g, after practising with 160 g | 50 of 54 trips passed |
| Person slumps after set-up | 1 degree: 14 of 18 passed. 2 degrees: 8 of 18. 3 degrees: none |

The arm can't see or feel anything. If the person moves after set-up, it doesn't know, and if something solid is in the way it keeps pushing. Spills are an estimate of how tea rocks in a cup, not a simulation of liquid. The estimate is strict: loose beads stayed in the cup even through the worst stops of the first version.

## What is here

| Folder | What it holds |
|---|---|
| `app/` | The demo: Vite, React, three.js and MuJoCo. `npm install`, then `npm run dev`. |
| `blender/` | The five designs, made by script, and the scenes of the film. |
| `print/` | The basket hand as a solid for a 3D printer. Not printed yet. |
| `film/` | The film: recorded runs of the simulator, narration, and render tools. |
| `media/` | Pictures, and each Blender design next to its Meshy model. |

Every movement in the film is a recorded run from the simulator. `film/record_all.mjs` runs the practice again and keeps every try.

## Made with

- **[Meshy](https://www.meshy.ai)** turned the five Blender designs into the finished, textured models: `arm.glb`, `chair.glb`, `kettle.glb`, `shosho.glb` and `baraka.glb` in `app/public/models/`. All five came from Meshy's free plan, so they are shared under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with credit to Meshy. They were then cleaned up in Blender, and the arm was split into moving parts. The arm's three joint barrels, the rim of its foot, the floor and collar that hold the cup, and the tubes to the wheelchair's footplates were rebuilt there.
- **Blender** for the designs, the clean-up and the film.
- **Claude Code** (Anthropic) wrote most of the code, working with Ryan Nguitui.
- **Kokoro**, a computer voice, reads the narration.

The code is under the [MIT License](LICENSE). The models, fonts, GSAP and the film's pictures and sound have their own terms, listed in [NOTICE.md](NOTICE.md).

By Ryan Nguitui. Demo built by [Rytrix](https://rytrix.co.ke).
