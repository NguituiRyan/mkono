# Mkono film: the spec

GOAL: someone watching thinks "I want that arm to exist", and remembers thousands of glowing paths collapsing into one.
OUTPUT: 1920x1080, 30 fps, 88.467 s = 2,654 frames. Repo `NguituiRyan/mkono`, branch `film`.
STORY: Shosho would like her tea. Everybody sits differently, so the arm has to learn her. It practises on an empty chair, proves it with beads, and only then does she sit down.

## Look: enamelware and beads
- **World:** Blender, Cycles. A room with teal and cream walls, red polished floor, a big window. Warm morning light, except the practice, which is at night.
- **Colours:** cream `#F3E4C4` (type), cobalt `#17409A` (enamel rims), tomato `#D9381E`, mustard `#F2A81D` (the one stressed word), leaf `#1F7A4D`, ink `#14213D`. In the practice shot only: red `#FF3B1F` spilt, yellow `#FFB01F` touched, green `#2BFF8A` clean.
- **Type:** Bricolage Grotesque (display, 700 to 800, tight) and Atkinson Hyperlegible Next (reading, 34 px or more). Files in `film/hf/assets/fonts/`.
- **The motif is a beaded thread.** Every callout is a thin cream thread (3 to 4 px, a slight natural sag) from a bead on the thing it names to a label. Counting is done with beads threading on. Beads are glossy with a cobalt, tomato, mustard, leaf or cream body, like the beads on the arm.
- Titles land and then hold dead still. The world moves behind them. Text is cream with a soft ink shadow, straight onto the picture. Never a box or card behind it, except the end card's calm area.
- Keep the bottom 130 px free of text: subtitles go there.

BANNED: glass cards, HUD brackets, neon grids, purple gradients, lens flares, click rings drawn in 2D, everything fading and sliding up, titles that drift after landing, emoji, invented screens or numbers, and any claim that the arm is real, tested on people, safe or medical.

## Facts (nothing else may be claimed)
- 1,360 tries in the recorded run (23 Dec): 884 spilt, 53 touched and didn't spill, 423 did neither. Try number 1,347 is the one it keeps. Order and kind of every try: `film/data/paths.json` `kinds` (0 spilt, 1 touched, 2 neither).
- With Shosho's movement unchanged, the straw misses the lips by 8 cm when she leans (8.2), 8 cm when she sits on a cushion (8.1), and 14 cm when Baraka, 11, sits there (13.6).
- The exam is 14 loose beads. In the recorded run all 14 stay in.
- After a press, the arm is at rest 0.32 s later: "stopped in about 0.3 s". It slows along the path it practised.
- The same 47 stops, in simulation, counted with our estimate of the tea: the first version went over the spill limit in 38, this one in 0 (`stops47.mjs`, 23 Dec). Always show both numbers, and say it's simulated.
- The two arm sections are 30 cm and 28 cm long.
- The app is real and live: mkono.rytrix.co.ke. The tablet shows the live app being used.
- The five models: a robot arm, a wheelchair, a kettle, Shosho, Baraka. Designed in Blender, turned into finished models by Meshy.
- It is a simulation. The arm hasn't been built, and it isn't a medical device.

## Clock
The voice is the clock. `film/data/timeline.json` holds every shot's start and end, and each line's start `a` and end `b` in seconds from the start of its shot. Voice files are in `film/voice/`. Times below are inside the shot.

| Shot | Film time | Picture | Titles and callouts |
|---|---|---|---|
| open | 0 to 10.4 | Close on the straw at Shosho's lips, sun, dust. Only the kettle steams: the tea she drinks is warm, not hot. Cut at 4.3 to the whole arm making the trip. | Nothing for the first 4 s: the picture does it. Then the name **Mkono**, large, 4.5 to 6.9. On the voice: **without spilling** (7.14), **without touching** (8.2). |
| people | 10.4 to 22.467 | The real arm rests on the tray. An arm of light holds one fixed movement, so no cup misses near a real face. An amber dot marks the lips. She leans (3.05), sits on a cushion (4.94), becomes Baraka (7.09). The camera closes in from 9.4. | A thread from `tip` to `lip`, with the gap: **8 cm off**, **8 cm off**, **14 cm off**. "Baraka, 11" by his shoulder. On the last line: **One fixed movement won't do.** |
| learn | 22.467 to 36.867 | Night. All 1,360 tries draw in the air while the camera circles. Red, yellow, green as they are named. From 11.3 they fall away and one gold path stays. | A live count of tries and of each kind, read from `kinds` at the same try number the picture shows. Words as well as colours: **spilt**, **touched**, **neither**. End: **Try 1,347**. |
| test | 36.867 to 47.233 | Down into a clear cup of 14 beads. The movement runs in real time from 3.35 to 9.0. | Count 1 to 14 on "Fourteen loose beads" (2.80 to 4.95), each number on its own bead (`b0` to `b13`). While it moves: **Lose one, and it fails.** At 9.05: **14 of 14**. |
| sit | 47.233 to 50.167 | Morning returns and Shosho appears in the chair with a line of light. | None. |
| switch | 50.167 to 60.467 | Through her own eyes: the real app on a tablet at the left edge of her tray, and one big button below it, within her reach. Cut on the first press (5.283) to the arm at work, with the button in front. Presses at 5.283, 7.733 and 10.4. The stop eases along the tested path. | **One switch.** Then a thread to the tablet: "The real app". At 5.283 "Bring the tea". At 7.733 the arm eases to a stop and **Stopped** hangs off the wrist. No time is printed until it has been measured. |
| stops (planned, not built) | 4.8 s after switch, two bars; everything later moves by 4.8 s | No Blender frames: the last picture of the switch shot, softly out of focus, moving very slowly. The arm is standing still at that moment. | 47 beads on a thread. On the voice, 38 of them turn red and drop: **38 of 47**. Then all 47 come back and stay: **0 of 47**. Small, for the whole shot: "Same 47 stops, simulated. Tea estimated." Voice: "The first version spilt the tea in thirty-eight of forty-seven stops. This one, in none." |
| lips | 60.467 to 65.267 | Profile against the window. The cup stays. | None. Let it breathe. |
| made | 65.267 to 76.633 | Five plinths turn past, each with the flat picture given to Meshy (steps .4, 1.3, 2.2, 3.1, 4.0). A line of light comes in (4.45), the ring turns back (4.75 to 8.9), and each picture goes in on the left and comes out on the right as Meshy's 3D model (4.95, 5.91, 6.83, 7.74, 8.9). It ends on the arm: rings at its three joints (9.28), the parts slide apart (9.48) and close (10.22), and it bends (to 11.07). | "One picture" left of the light, "Meshy's 3D model" right of it. Then "Cut at the joints", "so it can bend". |
| end | 76.633 to 88.467 | The arm drawn in light, because it isn't built (0 to 4.8). The solid arm on its tray (4.9 on). Then the set moves right and holds. | 0.6 to 4.4: threads measuring **30 cm** and **28 cm**, and "A simulation. Not built yet." From 6.87: **Mkono**, "It learns the person it serves.", mkono.rytrix.co.ke. Small, and readable for at least 2.5 s: "This is a simulation. The arm hasn't been built, and it isn't a medical device." and "Made with Blender, Meshy (models CC BY 4.0), MuJoCo and Claude Code. Voice: Kokoro, a computer voice." |

## Picture files
- Each shot is rendered on GitHub by `film/shots.blender.json` and arrives as `film/hf/assets/3d/<shot>.mp4` (1440x810 or larger, no titles in it) and `<shot>-track.json`.
- A track is `{"<frame>": {"<point>": [x, y, depth]}}` in 1920x1080 pixels. Points: open `tip elbow`; people `tip lip shoulder`; learn `lip`; test `b0..b13 cup`; switch `s0..s3` (tablet corners) `btn tip wrist`; lips `tip`; made `line top j1 j2 j3`; end `sh el wr cup`.

## Sound
Kokoro on top. Our own music and effects, made by script (nothing downloaded, so no licence is needed). Real causes only: servo, enamel, beads, button, air on the light line. Final file `film/audio/mix.wav`, 48 kHz stereo, exactly 88.467 s, about -15 LUFS, true peak -1.5 dB or lower.
