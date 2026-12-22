# Mkono

**Mkono** ("arm" in Swahili) is a robot arm for a wheelchair that learns how to bring one particular person their tea, without spilling it or touching them. It practises on an empty chair first, and the person runs all of it with a single switch.

**Try it:** https://mkono.rytrix.co.ke (phone or laptop, nothing to install)

![Mkono](media/cover.png)

This is a simulation. The arm hasn't been built, and it isn't a medical device. People who would use it still need to try it.

## How it works

- The physics is [MuJoCo](https://mujoco.org), running in the browser. The arm tries a movement, is scored on spills, touches and how close the straw ends up to the lips, keeps the better tries and goes again.
- Before anybody sits down, the arm carries 14 loose beads instead of tea. Lose one, and it fails.
- One switch does everything: choices light up in turn, a press picks one, and any press stops the arm.

## What is here

| Folder | What it holds |
|---|---|
| `app/` | The demo: Vite, React, three.js and MuJoCo. `npm install`, then `npm run dev`. |
| `blender/` | The five designs, made by script, and the scenes of the film. |
| `film/` | The film: recorded runs of the simulator, narration, and render tools. |
| `media/` | Pictures, and each Blender design next to its Meshy model. |

Every movement in the film is a recorded run from the simulator. `film/record_all.mjs` runs the practice again and keeps every try.

## Made with

- **[Meshy](https://www.meshy.ai)** turned the five Blender designs into the finished, textured models: `arm.glb`, `chair.glb`, `kettle.glb`, `shosho.glb` and `baraka.glb` in `app/public/models/`. All five came from Meshy's free plan, so they are shared under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with credit to Meshy. They were then cleaned up in Blender, and the arm was split into moving parts.
- **Blender** for the designs, the clean-up and the film.
- **Claude Code** (Anthropic) wrote most of the code, working with Ryan Nguitui.
- **Kokoro**, a computer voice, reads the narration.

The code is under the [MIT License](LICENSE). The models, fonts, GSAP and the film's pictures and sound have their own terms, listed in [NOTICE.md](NOTICE.md).

By Ryan Nguitui. Demo built by [Rytrix](https://rytrix.co.ke).
