# ThreadFit · Codex

Read README.md, README.en.md or README.ja.md, then ThreadFit/AGENTS.md for native and integration tests. Keep output in a fresh directory. Read the package's LICENSE and THIRD-PARTY.txt before distribution.

For character clothing start with examples/ac03/README.md (Chinese), README.en.md or README.ja.md in that directory. Inspect driver.cjs, src/Unified.cpp and ThreadFit/scenes.py. Use the generic runtime for a new garment, supply your own fit and data. Do not copy the example dimensions, tracks or mesh counts.

1. Open cut.html. Grab a free hem, pull and release. Swipe through the material in Cut mode, repeat on the suspended portion, inspect mesh edges at slow speed and verify that Grab never cuts. Confirm 1 → 2 → 3 independent pieces on simple full traversals. Check CPU per step separately from refresh rate and cut-time peaks. The procedural pattern is in ThreadFit/cut/art.js.
2. Build with Python 3.12. Run ThreadFit/cut/test.py --extended with Node.js 24. Update the module from the matching C++ source with Zig 0.13.0 if you edit the solver. The two-stage cut build generates the native Chinese page and then adds localized controls. The top-level build packs the localized file.
3. For another outfit, keep the original visual mesh and define the actual free folds, seam anchors, travel distance, local frames and support for each layer. Supply the host animation and matching collision proxies at each physics step. Use ThreadFit/docs/LAYERS.md and ORDERED.md. Validate the final displayed surfaces, static and moving, including deceleration, turns, crossed legs and wind. Report any unverified cases. Keep private source assets separate from the MIT core.
4. For a sheet or a quilt read ThreadFit/docs/BEDDING.md. Let the application control when fixed props and sleeping pieces wake.

新对话请先读对应语言的 README 和 ThreadFit/AGENTS.md。保留原工程。将通用算法、示例数据、接入适配分开。新服装要在新的体模和动作下核验实际显示网格，记录失败帧和计时范围。

新しいセッションでは対応する README と ThreadFit/AGENTS.md を読み、元のプロジェクトを保持します。汎用コードと素材、個別対応を分け、別の衣装は実際の体と動作で表示メッシュを検証します。失敗したフレームと計測範囲を記録してください。