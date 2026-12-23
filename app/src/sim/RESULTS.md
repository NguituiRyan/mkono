# What we measured

All of this is simulation (MuJoCo 4.2.0, steps of 5 ms). No arm has been built. Repeat it from `app/` with `node src/sim/results.mjs --fresh`; it writes this file. "Rocking" is our estimate of the tea as a small pendulum, where 1 is a 26° tilt of the tea, the point where we count it as spilt.

Every number here uses tea estimate 2, the one since 22 Dec 2026: the tea is pushed from its own middle and the cup's tilt is taken off. The estimate before it had two mistakes (it used the straw's tip, and added the tilt the wrong way round), so spill counts from before then can't be compared with these.

## What failed

- 4 of 54 trips with a lighter or heavier cup missed a pass mark.
- 32 of 54 trips to somebody who had slumped missed the lips or touched them.

## The film's practice

Shosho, no cushion, upright, arm on the right. Seeds 4242, + 9176 and + 18352. Passed after 1360 tries: 884 spilt and 321 touched the person's space, the kettle or the tray (a try can do both). Refused on the way: 0 by the bead test and 0 by the Stop check. Fingerprint of every score and path: `c061d2b7d60cc9aa`.

## Does the tea estimate agree with loose beads?

60 tries from that practice, spread evenly over the run, each done again with 14 loose beads in the cup. A bead that ever left the cup counts as lost.

|  | Kept every bead | Lost at least one |
| --- | --- | --- |
| Spilt, by the estimate | 22 | 8 |
| Dry, by the estimate | 30 | 0 |

The hardest rocking that kept every bead: 13.89. The gentlest that lost one: 2.93. Beads aren't tea: they pile up and rub, so this shows whether the estimate errs on the strict side and not that it is right.

## Eight people and places

The app's own way of learning: three searches, each starting afresh after 60 rounds. Seeds: 5 + 1013 × (row − 1), then + 77 and + 154. A movement has to pass two tests: the beads, then the Stop check, where Stop is pressed at every 5% of the real trip, out with the pause and back, and the arm has to stand still within 0.5 s of every press. It also has to keep every joint 5° away from its stops.

The 0.5 s rule and the joint stops are from 23 Dec 2026. With the code before them (commit 0e6e34c) the movement for row 3 took up to 1.18 s to stand still, and after one press on the way out the straw still moved 16 cm, from 26 to 18 cm from the lips. The new rules refuse that movement.

|  | Who, cushion, lean, arm | Passed | Tries | Refused first: beads / Stop check | From the lips, mm | Speed near the face, m/s | Beads kept |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | shosho, 0 cm, 0°, right | yes | 1296 | 0 / 0 | 11.1 | 0.25 | 14 of 14 |
| 2 | baraka, 6 cm, 8°, right | yes | 1536 | 0 / 0 | 4.1 | 0.22 | 14 of 14 |
| 3 | shosho, 8 cm, -8°, left | yes | 1616 | 0 / 0 | 5.7 | 0.23 | 14 of 14 |
| 4 | baraka, 0 cm, 0°, left | yes | 1232 | 0 / 0 | 8.8 | 0.24 | 14 of 14 |
| 5 | shosho, 3 cm, 8°, right | yes | 1696 | 0 / 0 | 10.4 | 0.29 | 14 of 14 |
| 6 | baraka, 8 cm, -8°, right | yes | 1376 | 0 / 0 | 6.9 | 0.16 | 14 of 14 |
| 7 | shosho, 0 cm, 0°, left | yes | 1424 | 0 / 0 | 11.5 | 0.18 | 14 of 14 |
| 8 | baraka, 6 cm, 8°, left | yes | 1088 | 0 / 0 | 7.9 | 0.17 | 14 of 14 |

| Stop check of the movement that passed | Stops pressed | Worst rocking after one | Longest to rest, s | Straw moves on, furthest, cm | Worst rocking, nobody pressing | Stands at the pause, cm from the lips |
| --- | --- | --- | --- | --- | --- | --- |
| film | 38 | 0.73 | 0.34 | 4.3 | 0.41 | 9.8 |
| 1 | 38 | 0.64 | 0.31 | 4.1 | 0.38 | 10.0 |
| 2 | 38 | 0.62 | 0.31 | 3.0 | 0.32 | 10.0 |
| 3 | 38 | 0.62 | 0.33 | 5.1 | 0.42 | 10.0 |
| 4 | 38 | 0.74 | 0.30 | 3.1 | 0.70 | 10.0 |
| 5 | 38 | 0.78 | 0.34 | 5.6 | 0.39 | 9.9 |
| 6 | 38 | 0.55 | 0.30 | 3.6 | 0.50 | 10.0 |
| 7 | 38 | 0.62 | 0.30 | 3.7 | 0.27 | 9.9 |
| 8 | 38 | 0.59 | 0.29 | 2.7 | 0.50 | 9.9 |

## Stopping

9 movements (the film's and the ones above), a stop every 5% of the way, going out and coming back. Old: every joint told to stay where it was. New: the movement slows along its own path, as quickly as the model says it can with the rocking under 0.8. These trips have no pause before the face, so the arm comes in at full pace.

|  | Old stop | New stop |
| --- | --- | --- |
| Everywhere: stops tested | 324 | 324 |
| went over the spill limit | 155 | 0 |
| worst rocking (1 = spills) | 21.63 | 0.78 |
| time to rest, middle / longest, s | 0.20 / 0.26 | 0.26 / 0.34 |
| straw moves on, middle / furthest, cm | 1.0 / 1.7 | 2.1 / 5.6 |
| furthest off the tested path, mm | 14.0 | 2.4 |
| touched the person, the kettle or the tray | 0 | 0 |
| straw too quick near the face | 0 | 0 |
| Straw within 15 cm of the lips: stops tested | 113 | 113 |
| went over the spill limit | 54 | 0 |
| worst rocking (1 = spills) | 10.21 | 0.78 |
| time to rest, middle / longest, s | 0.22 / 0.25 | 0.26 / 0.34 |
| straw moves on, middle / furthest, cm | 1.1 / 1.7 | 1.9 / 5.1 |
| furthest off the tested path, mm | 14.0 | 1.7 |
| touched the person, the kettle or the tray | 0 | 0 |
| straw too quick near the face | 0 | 0 |

Before it slows down or sets off again the arm thinks ahead, over at most 360 steps of the model. On the laptop that ran this, at low priority beside other work, that took 1.1 ms in the middle case and 166 ms in the slowest of 612. A phone will be slower, and we haven't timed one.

The moment that was worst for the old stop, again with 14 loose beads: the old stop kept them all in 9 of 9 movements, the new one in 9. This is a second check, separate from the tea estimate.

| Going on, or back, after a stop | Old | New |
| --- | --- | --- |
| 1.5 s after the press: over the spill limit | 28 of 144 | 0 of 144 |
| 1.5 s after the press: worst rocking | 5.12 | 0.70 |
| 0.15 s after, then stopped again: over the spill limit | 139 of 144 | 0 of 144 |
| 0.15 s after, then stopped again: worst rocking | 21.63 | 0.78 |

## A pause before the face

Off unless the app asks. The arm stops itself about 10 cm from the lips, waits for permission, then finishes at 0.5 of the practised pace. A movement is refused if the straw would stand nearer than 7.0 cm at the pause.

| Movement | Pauses at, cm | Ends, mm: straight / paused | Near the face, m/s | Worst rocking, out | Worst rocking, back | Beads at the lips | Beads back home | Passed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| film | 9.8 | 11.4 / 11.4 | 0.31 / 0.26 | 0.41 / 0.41 | 0.41 / 0.41 | 14 / 14 | 14 / 14 | yes / yes |
| 1 | 10.0 | 11.1 / 11.1 | 0.25 / 0.24 | 0.37 / 0.37 | 0.38 / 0.38 | 14 / 14 | 14 / 14 | yes / yes |
| 2 | 10.0 | 4.0 / 4.0 | 0.22 / 0.21 | 0.28 / 0.32 | 0.27 / 0.27 | 14 / 14 | 14 / 14 | yes / yes |
| 3 | 10.0 | 5.8 / 5.8 | 0.24 / 0.24 | 0.43 / 0.41 | 0.42 / 0.42 | 14 / 14 | 14 / 14 | yes / yes |
| 4 | 10.0 | 8.7 / 8.7 | 0.24 / 0.22 | 0.70 / 0.70 | 0.70 / 0.70 | 14 / 14 | 14 / 14 | yes / yes |
| 5 | 9.9 | 10.4 / 10.4 | 0.29 / 0.25 | 0.39 / 0.39 | 0.39 / 0.39 | 14 / 14 | 14 / 14 | yes / yes |
| 6 | 10.0 | 7.0 / 7.0 | 0.16 / 0.15 | 0.50 / 0.49 | 0.50 / 0.50 | 14 / 14 | 14 / 14 | yes / yes |
| 7 | 9.9 | 11.5 / 11.5 | 0.18 / 0.15 | 0.26 / 0.26 | 0.27 / 0.27 | 14 / 14 | 14 / 14 | yes / yes |
| 8 | 9.9 | 7.8 / 7.8 | 0.17 / 0.17 | 0.51 / 0.50 | 0.50 / 0.50 | 14 / 14 | 14 / 14 | yes / yes |

## A lighter or heavier cup

Learned with 160 g of cup and tea. The arm isn't told that the weight changed. Stops at 30 to 70% of the way, out and back.

| Cup and tea, g | Trips passed | From the lips, worst, mm | Worst rocking, out | back | after a stop |
| --- | --- | --- | --- | --- | --- |
| 60 | 9 of 9 | 14.5 | 0.68 | 0.68 | 0.90 |
| 100 | 9 of 9 | 13.2 | 0.69 | 0.69 | 0.79 |
| 160 | 9 of 9 | 11.5 | 0.70 | 0.70 | 0.78 |
| 220 | 9 of 9 | 13.3 | 0.72 | 0.72 | 0.79 |
| 290 | 7 of 9 | 16.2 | 0.74 | 0.74 | 0.81 |
| 350 | 7 of 9 | 18.7 | 0.75 | 0.75 | 0.83 |

## The person slumps sideways after the test

| Slump | Still passed | From the lips, mm | Touched them |
| --- | --- | --- | --- |
| 1°, either way | 14 of 18 | 2.9 to 20.3 | 0 |
| 2°, either way | 8 of 18 | 6.7 to 29.2 | 0 |
| 3°, either way | 0 of 18 | 15.5 to 38.0 | 0 |

## Motors and pushing

|  | Base | Shoulder | Elbow | Wrist |
| --- | --- | --- | --- | --- |
| Torque limit, Nm | 4 | 7 | 5 | 2.5 |
| Most asked for in practice, wild tries and Stop checks included, Nm | 4.00 | 7.00 | 5.00 | 2.50 |
| Most asked for in a bead test, Nm | 0.34 | 1.51 | 1.37 | 0.44 |
| Most asked for in a trip there and back, Nm | 0.34 | 1.44 | 1.36 | 0.63 |
| Holding still at full stretch, Nm | 0.00 | 2.89 | 0.93 | 0.07 |
| Joint used in practice, wild tries included, degrees | -2 to 182 | -92 to 91 | -2 to 162 | -182 to 3 |
| Joint used by the movements that passed, degrees | 40 to 130 | -50 to 21 | 88 to 151 | -167 to -71 |
| Joint can turn, degrees | 0 to 180 | -90 to 90 | 0 to 160 | -180 to 0 |

The limits are 2.4 times what the shoulder needs to hold the cup at full stretch, and at least 2.1 times the most any joint was asked for on a learned trip with a cup of up to 350 g. Wild practice tries do run into the torque limits and the joint stops. A movement that passed stays at least 5° inside every stop.

| Greatest steady push at the cup, N | With these limits | With the old ones (12, 15, 10, 5 Nm) |
| --- | --- | --- |
| Any direction, anywhere on the way | 54.6 | 121.5 |
| Any direction, straw within 15 cm of the lips | 48.5 |  |
| Toward the face, straw within 15 cm of the lips | 26.1 | 62.8 |

That is what the motors could do. What the arm really does when something solid is in the way 5 cm before the lips and nobody presses: it pushes up to 24.1 N and goes on pushing with 24.1 N (with the pause and the slower finish, 24.3 N and 24.3 N). It doesn't notice and it doesn't stop by itself.

## What the arm can't sense

It knows the angles of its own four joints and nothing else. It goes to where the head was when the person was set up, and doesn't see the head move. It doesn't feel touch or force. It doesn't know how full or how hot the cup is, or whether there is a cup at all; the tea is an estimate worked out from the arm's own movement, for a chair standing still on level ground.
