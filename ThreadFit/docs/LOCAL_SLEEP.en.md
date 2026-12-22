# Local sleep and wake-up

[简体中文](LOCAL_SLEEP.md) · [日本語](LOCAL_SLEEP.ja.md) · [Porting](PORT.md)

These are independent, optional paths for an existing garment. Current test platform is Windows x64 with AVX2, C++17 and Unity C#. Existing calls keep their defaults. The browser wardrobe and cutting demo use separate runtimes.

| Starting point | Entry point | Work saved |
| --- | --- | --- |
| Regular CPU panels | Call `Cloth.local_sleep(8)` once after creation | Reuse a stable part while neighboring parts keep moving |
| Positions already resident on the GPU | [ThreadFitStretch.cs](../unity/ThreadFitStretch.cs) and [ThreadFitStretch.compute](../unity/ThreadFitStretch.compute) | Visit all points once per tick, then recheck only the affected neighborhood |
| Reference-driven outfits, spatial winds or frequent contact | Keep a full baseline | Check input changes, final contacts, trajectory and actual cost |

## Instructions for a coding agent

Use the environment in [AGENTS.md](../AGENTS.md) from the ThreadFit subdirectory. Start with a full reference run. Synthetic tests need no character, baked motion or downloads.

```powershell
python -B -X utf8 build.py
python -B -X utf8 inspection/test_sleep.py
python -B -X utf8 inspection/bench_sleep.py
python -B -X utf8 check.py ../check-local-01 --bench
```

Use a new output folder. Benchmark arrays show disabled then enabled. Each row times 720 Python calls including submission of existing poses, CPU simulation and display positions. Pose generation, comparisons, normals, textures and drawing are excluded. Repeat on the host's actual garments with identical inputs, camera, quality settings and mesh density. Compare the rendered mesh, contact failures, median and P95 times. A still panel does not predict the cost of running.

### CPU

```python
from threadfit import Cloth

with Cloth(profile, mesh) as cloth:
    cloth.local_sleep(8)
    for inputs in motion:
        xyz = cloth.step(**inputs)
        # For diagnostics, cloth.sleeping() reports each part in solve order.
    cloth.local_sleep(0)
```

Use `profile` and `mesh` from the same `compile_outfit` call. The host supplies one keyword argument dictionary per step in `motion`. Keep submitting poses, colliders, support planes and wind every tick. Treat returned views as read-only. Copy arrays if you need history.

- C exposes `fit_local_sleep(handle, quiet_steps)` and `fit_sleeping(handle, part)`. In Unity call `LocalSleep(8)` once and `Step60` every tick. Query `Sleeping(i)` for diagnostics. Each configuration wakes all parts. 0 disables and releases the snapshot. Use 2 to 36000 ticks to enable it. Snapshots require 36 bytes per control point.
- A part needs zero measured speed and repeated byte-identical displacement, previous displacement and velocity with stable inputs. A three-tick guard flushes acceleration and interpolation history after changes. Low velocity or constant air alone does not certify rest.
- Pose, support, collider, wind, force, root motion, discontinuity and surface-policy changes invalidate reuse. Children stay awake while their supports are active. Keep separate instances synchronized [inside out](ORDERED.md). Visibility alone tells you nothing about support.
- Self-contact, pressure chambers, spatial flows, odd substep counts, nonzero detail settings, fitted references and worker pools retain conservative paths. A part may stay awake for the entire sequence. Do not freeze free corners using speed thresholds.

### GPU

Use a structured float3 `ComputeBuffer` of stride 12 with the same count and metre-space frame as the rest mesh. The wrapper builds symmetric edges from triangles, ignoring rest edges shorter than 0.024 mm. Mobility ranges from 0 for fixed vertices through 1 for free vertices. The default is 1. Synchronize seam copies in the host.

```csharp
// Setup
var stretch = new ThreadFit.ThreadFitStretch(shader, rest, triangles, mobility);
// Each tick, before final contact checks, seam reconciliation and normal generation
stretch.Solve(xyz, passes: 5, reuse: true);
// On teardown or topology change
stretch.Dispose();
```

This optional stage projects length limits. Replace the equivalent stage of an existing GPU pipeline. Applying a second correction on top of the CPU pass can change the material. Interleaved vertex buffers require an adapter. No external writes may occur between iterations. The first pass is always dense. Each correction marks the point and its one-ring neighbors for the next pass. At unmarked points both position buffers agree. Wind, collision, contacts and motion continue independently. Avoid a GPU round-trip to save a few checks.

- Compare `reuse: false` and `true` from identical inputs. On a third copy, `CheckSkips` advances the same stage and reads a synchronous counter. Use it only for validation. Preserve your garment's intended lengths and material limits.
- For Unity place the two runtime scripts and compute file outside Editor folders, then [ThreadFitSleepCheck.cs](../unity/ThreadFitSleepCheck.cs) in Editor. Invoke `ThreadFit.ThreadFitSleepCheck.Check` with graphics enabled. For the additional CPU check provide a matching DLL and set `THREADFIT_SLEEP_SAMPLE` to a generated two-panel Fabric.bytes file.
- Without the editor, compile [stretch_gpu.cpp](../inspection/stretch_gpu.cpp) from a VS x64 Native Tools prompt following its header. This independently tests D3D11 kernels and buffer order. Verify editor imports separately. Use GPU timestamps without diagnostics.

This folder contains reusable code and synthetic tests. It excludes the private character, garment-specific pose bases and the full internal GPU pipeline. Repeat validation on each target and compiler.
