# ThreadFit · Codex

## Integrating into an existing project

Read the host project's instructions first. Keep this checkout separate and use the bundled AC03 outfit for local study. See GUIDE.md, GUIDE.en.md or GUIDE.ja.md for demo controls and build steps. Run the reference checks below before adapting the user's model. If no target model is available, start the fitting room and give the user the local URL. Report what ran and stop at the demo.

When the user provides a model and motion, identify the host runtime and garment layers. Use ThreadFit/AGENTS.md and ThreadFit/docs/PORT.md for the generic API. Keep the user's meshes, textures, animations and originals intact. Fit anchors, free regions, style-specific folds, control-to-display mapping and moving colliders to that model. Supply support surfaces from inner layers to outer layers in the same tick. Never copy AC03 motion, private assets or hard-coded dimensions into the host.

Test the actual displayed clothing at rest, in motion, in wind, during stops and turns. Report clipping by layer, worst frames and missing cases. Measure active solve time and total CPU time separately in ms per frame, with the hardware, timestep and sample size. Distinguish a working reference demo from a verified host integration.

## AC03 study kit · 人物服装实验 · 衣装の学習

For the bundled outfit, read examples/ac03/sample/SAMPLE.md and examples/ac03/README.md (or .en.md, .ja.md) first. Use the current complete checkout. If the sample is missing, extract the [full ZIP](https://github.com/ycwdjb599-hub/ThreadFit/archive/refs/heads/main.zip) in a fresh folder. The MIT code and separately licensed example assets are in the same download. Keep the example assets, exported snapshots and renders local. Supply your own assets for redistribution.

From the repository root, use Node.js 24 with no npm install or native compilation. Inspect the scripts first. Run `node examples/ac03/replay.cjs` with no argument. Require the 41-block check and PASS 1500 ticks. Then run `node examples/ac03/study.cjs`. Report the fixed form check, wind response per layer, and actual intersections including any failures. For geometry add `--obj new-file.obj`. Never overwrite the user's work. For interactive use, `node examples/ac03/serve.cjs` prints its loopback URL. Keep it running if the user is trying it. Open that URL, verify the form, controls, run and brake when browser access is available. If Node is missing, the desktop Chrome/Edge file picker in examples/ac03/sample/run.html works without Node. Do not claim checks you could not run.

Trace sample.cjs → driver.cjs → src/Unified.cpp → sample/run.html. Separate reference motion, current body/foot contacts and live wind/inertia. Treat the additional solve and total CPU as different costs. Passing the example does not verify a different character. Do not transfer sample geometry or motion into a client's project.

## Native integration and cutting

Read README.md, README.en.md or README.ja.md, then ThreadFit/AGENTS.md for native and integration tests. Keep output in a fresh directory. Read the package's LICENSE and THIRD-PARTY.txt before distribution.

For character clothing start with examples/ac03/README.md (Chinese), README.en.md or README.ja.md in that directory. Inspect driver.cjs, src/Unified.cpp and ThreadFit/scenes.py. Use the generic runtime for a new garment, supply your own fit and data. Do not copy the example dimensions, tracks or mesh counts.

1. Open cut.html. Grab a free hem, pull and release. Swipe through the material in Cut mode, repeat on the suspended portion, inspect mesh edges at slow speed and verify that Grab never cuts. Confirm 1 → 2 → 3 independent pieces on simple full traversals. Check CPU per step separately from refresh rate and cut-time peaks. The procedural pattern is in ThreadFit/cut/art.js.
2. Build with Python 3.12. Run ThreadFit/cut/test.py --extended with Node.js 24. Update the module from the matching C++ source with Zig 0.13.0 if you edit the solver. The two-stage cut build generates the native Chinese page and then adds localized controls. The top-level build packs the localized file.
3. For another outfit, keep the original visual mesh and define the actual free folds, seam anchors, travel distance, local frames and support for each layer. Supply the host animation and matching collision proxies at each physics step. Use ThreadFit/docs/LAYERS.md and ORDERED.md. Validate the final displayed surfaces, static and moving, including deceleration, turns, crossed legs and wind. Report any unverified cases. Keep private source assets separate from the MIT core.
4. For a sheet or a quilt read ThreadFit/docs/BEDDING.md. Let the application control when fixed props and sleeping pieces wake.

新对话请先读对应语言的 README 和 ThreadFit/AGENTS.md。保留原工程。将通用算法、示例数据、接入适配分开。新服装要在新的体模和动作下核验实际显示网格，记录失败帧和计时范围。

新しいセッションでは対応する README と ThreadFit/AGENTS.md を読み、元のプロジェクトを保持します。汎用コードと素材、個別対応を分け、別の衣装は実際の体と動作で表示メッシュを検証します。失敗したフレームと計測範囲を記録してください。

## Optional sleep checks

If the host needs local sleep, read ThreadFit/docs/LOCAL_SLEEP.en.md after the baseline passes. Keep the same mesh, contact policy, timestep and inputs. Run both a fully active case and a mixed active/idle case. Report any output differences and wake failures. The existing browser demos do not exercise these native and compute paths.
