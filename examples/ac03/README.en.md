# How the layered outfit works

[简体中文](README.md) · [English](README.en.md) · [日本語](README.ja.md)

[StepGame.tick](driver.cjs) · [ac_pose](src/Unified.cpp) · [BlendContact](src/BlendContact.inl) · [Inertia](src/Inertia.inl) · [Wind](src/Wind.inl) · [Audit](src/Audit.inl)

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

## Reproduce the reference

This directory contains the actual driver, specialized C++ source and checksums. The main branch excludes body and clothing data. With authorized local example data, run `node examples/ac03/replay.cjs <offline-run.html-or-static-directory>` from the root using Node.js 24. It checks 16 inputs and samples positions and normals every 15 ticks across a 1,500-tick route. The cape above works independently.
[Panel](../../ThreadFit/threadfit.py) · [Outfit.step](../../ThreadFit/threadfit_wardrobe/live.py) · [courier](../../ThreadFit/scenes.py) · [materials](../../ThreadFit/threadfit_materials/materials.json) · [fitting](../../ThreadFit/docs/PORT.md) · [layers](../../ThreadFit/docs/LAYERS.md) · [ordered contact](../../ThreadFit/docs/ORDERED.md) · [performance](../../ThreadFit/docs/PERFORMANCE.md)
