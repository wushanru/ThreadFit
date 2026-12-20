# How the layered outfit works

[简体中文](README.md) · [English](README.en.md) · [日本語](README.ja.md)

[StepGame.tick](driver.cjs) · [ac_pose](src/Unified.cpp) · [BlendContact](src/BlendContact.inl) · [Inertia](src/Inertia.inl) · [Wind](src/Wind.inl) · [Audit](src/Audit.inl)

## Reproduce first, then inspect

[Download the kit](https://github.com/ycwdjb599-hub/ThreadFit/archive/refs/heads/main.zip) and work from its extracted root. The data and built WASM are included. Open `examples/ac03/sample/run.html` in desktop Chrome or Edge and choose the adjacent `data` folder. Alternatively open the address printed by the local server below. Form and shoes start visible locally and hidden online.

```sh
node examples/ac03/replay.cjs
node examples/ac03/study.cjs
node examples/ac03/study.cjs --obj ac03-side.obj
node examples/ac03/serve.cjs
```

Use Node.js 24 with built-in modules only. Command three is optional and requires an unused filename. Stop the last command with Ctrl+C.

- [replay.cjs](replay.cjs) verifies 41 blocks across 18 resources and the 16 decoded solver inputs. It samples positions and normals every 15 ticks across 1,500 ticks of standing, walking, running, turning, braking and multiple winds. Look for `PASS 1500 ticks`. On corruption, note the filename and extract a fresh copy. Keep [expected.json](expected.json) intact.
- [study.cjs](study.cjs) fixes the form, takes the still-air pose and applies a 5 m/s crosswind toward +X for 120 ticks. It compares the mean and peak displacement in mm for three display layers and checks the form stayed still. It tests nine surface pairs at the final pose. Pause and inspect in the browser to add four checks against the visible form. A single frame cannot certify a route.
- Import `ac03-side.obj` into Blender with Split by Object. Toggle the form, skirt, coat, ties, waist, inner layer, shoes and coat trim. This is one geometry-only snapshot in metres, Y up. Use the demo for materials and motion. The runtime data omits the head, original Unity project, editable rig and Blender project. [Sample terms](sample/SAMPLE.md) also apply to exported geometry.

### From the form to the hem

| Resource | Purpose |
|---|---|
| actor + t5 | 111,486 form and lining vertices follow 26,205 carrier points |
| t0 / t1 / t2 | Skirt, coat and tie reference surfaces with 756, 1,026 and 150 controls |
| t3 / t4 / t6 / t8 | Pose-driven waist, inner layer, shoes and coat attachment. r3, r4, r8 are decoding bases |
| t7 / t9 | Empty slot and a lower-pressure running reference for the coat |
| profile / mesh / texture / wasm | Matched physical panels, display mapping, texture and solver |

The [loader](sample.cjs) assembles the [manifest](sample/manifest.json) blocks. `form()` in study.cjs rebuilds each body vertex from three weighted carrier vertices. Follow `StepGame.tick → ac_pose → step → publish`. During gait transitions ac_pose projects skirt contacts against the body and shoes. When live forces are active it passes current support points to the solver. Hiding the form only changes visibility.

**Exercise** In a working copy change only `o.wind = 5` in study.cjs to `2`, then `8`. Compare displacements and outlines at the same pose, direction and duration. For a new garment start with the two-layer cape below and rebuild the pattern, anchors, control-to-display mapping, collision proxies and motion. The AC03 tracks are specific to this outfit.

[Open motion and wind](https://ycwdjb599-hub.github.io/ThreadFit/run.html?lang=en). Show the skirt first. Add the coat and sash. Run in calm air, brake with Space, then compare front, side and mixed winds at a fixed pose. Toggle Form to inspect the body and shoes. Visibility does not disable contact.

| Region | AC03 | Authoring a new outfit |
|---|---|---|
| Lining | Pose-driven support | Skin tight regions. Give loose cuffs their own room to move. |
| Skirt, solver layer 0 | Gait reference plus inertia, wind and transition contact | Attach the waistband. Model folded length for stride. Move leg and shoe colliders. |
| Coat, layer 1 | Two running references with different wind pressure | Anchor shoulder seams and real fasteners. Keep open edges free. Feed skirt and lining support. |
| Sash, layer 2 | Independent response | Attach the knot. Give the ends their own length and constraints. |

## One tick

1. At 60 Hz, blend reference surfaces with weights 1 − walk − run, walk, run. AC03 uses one standing frame, 93 walk frames and 112 run frames. Track 9 holds another 112 low-pressure coat frames. Counts and topology belong to this example.
2. Combine the wind sources in the character frame. Account for translation, rotation and the cloth point's velocity. Forward is negative Y. The example avoids adding existing running airflow twice. Speeds are in m/s.

```js
const ref = useWind ? Math.min(speed, Math.max(0, speed + localWindY)) : 0
const pressureTarget = (ref / 3.24) ** 2
const alreadyIncluded = runWeight * ref
```

At full run in still air ref is 3.24. At unit running weight the reference already covers that motion-induced airflow. An equal tailwind makes ref zero. The solver handles additional headwind, side wind, stops and turns. The pressure follows its target with a factor of 0.32. Keep the full root motion for inertia. With ordinary skinning the included airflow is zero.
3. Update body and shoe supports, integrate live forces, solve constraints and contacts, then update the display mesh. After 52 quiet steps the extra displacement starts settling. At 100 quiet steps the additional solver can sleep. Motion and mesh work still cost time.

## Start from your own cloth

Run this two-layer cape from the repository root on Windows x64 with VS 2022 C++, Windows SDK, Python 3.12 and NumPy. Choose a fresh output folder. No character data is needed.

```powershell
cd ThreadFit
python -B build.py
python -B -X utf8 scenes.py ../new-courier --case courier --material linen
```

Read cape and courier_pose in scenes.py. Panel.control uses local metres with Z up. pin runs from 0 fixed to 1 free. Blend at the seam. The mantle maps to the main layer using parent and links. At each tick pass actor-local poses, world root velocity, local-to-world rotation, environmental streams and current capsules to Outfit.step. Avoid subtracting the root speed again. For separate instances pass current supports from inside out.

Inspect new-courier/courier/metrics.json for anchor drift, extension, gap and contact. If the garment intersects before simulation, check fit and weights. If it intersects after solving, check coverage and order. If only the display mesh intersects, inspect its mapping and thickness. The paused check covers 13 surface pairs in one frame. It cannot certify a whole motion or a different character.


[Panel](../../ThreadFit/threadfit.py) · [Outfit.step](../../ThreadFit/threadfit_wardrobe/live.py) · [courier](../../ThreadFit/scenes.py) · [materials](../../ThreadFit/threadfit_materials/materials.json) · [fitting](../../ThreadFit/docs/PORT.md) · [layers](../../ThreadFit/docs/LAYERS.md) · [ordered contact](../../ThreadFit/docs/ORDERED.md) · [performance](../../ThreadFit/docs/PERFORMANCE.md)
