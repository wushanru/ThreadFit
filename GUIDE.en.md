# ThreadFit · Guide

[ThreadFit](README.md) · [简体中文](GUIDE.md) · [日本語](GUIDE.ja.md)

**[Cut & pull](https://threadfit-emi.pages.dev/cut?lang=en)**　·　**[Run with wind](https://threadfit-emi.pages.dev/run?lang=en)**　·　[Open Cloth Lab](https://threadfit-emi.pages.dev/?lang=en)

Cut a sheet in your browser or make a layered outfit run, turn and brake. Inspect how contact, relative airflow and inertia move the cloth. No installation. The motion demo loads about 173 MB on its first visit. Desktop recommended.

**[Garment guide](examples/ac03/README.en.md)** · [Codex](AGENTS.md) · [C++](ThreadFit/runtime/src/ThreadFit.h) · [WASM](examples/ac03/driver.cjs)

Hold Shift with WASD, then brake with Space. Select Mix and toggle the skirt, coat and sash in Layers. Form shows the headless body and shoes.

## Study the outfit on its form

**[Complete study kit · ZIP, about 179 MB](https://github.com/ycwdjb599-hub/ThreadFit/archive/refs/heads/main.zip)** includes the code, cutting lab, headless form, shoes, textures, clothes, motion references and collision data. This is the same download as **Code → Download ZIP**. The extracted demo works offline.

1. In desktop Chrome or Edge open `examples/ac03/sample/run.html` and select only the adjacent `data` folder. Files stay local. The form and shoes start visible in this edition.
2. See the [layer experiment and Blender export](examples/ac03/README.en.md). Code is MIT. The [example assets](examples/ac03/sample/SAMPLE.md) are for local study. Use your own assets for commercial projects.
3. To reproduce the demo on its own, paste this into Codex. Run commands from the extracted directory containing `AGENTS.md`.

```text
Download and extract the complete ThreadFit study kit in a fresh folder
https://github.com/ycwdjb599-hub/ThreadFit/archive/refs/heads/main.zip
Reuse an existing complete checkout if available. Read AGENTS.md, examples/ac03/README.en.md and examples/ac03/sample/SAMPLE.md.
Use only the included headless form and outfit. Check Node.js 24. At the repo root run node examples/ac03/replay.cjs and node examples/ac03/study.cjs. Report data checks, the 1500-tick result and the three layer displacements in still air versus crosswind. Preserve any error.
Start node examples/ac03/serve.cjs and give me the loopback URL. Explain the form mapping, pose-driven and simulated layers, and what a different outfit needs. Separate tested results from unverified claims. Keep assets local and preserve my project.
```

## Cutting lab

Open the extracted [cut.html](cut.html) offline in a browser with WebGL 2 and WebAssembly SIMD.

1. Select **Grab**, drag any free part of the cloth and release. A short, brisk drag flicks the edge. Clipped points stay put.
2. Select Cut and drag from outside one edge across the other. Repeat through the hanging piece. Cutting follows the path directly. Grab only pulls.
3. Try **Watch a slow-motion cut**. Turn on the physics mesh, press Space to pause and period to advance one step. Right-drag to orbit, scroll to zoom, press R to rehang.
4. Switch between nine presets for gauze, silk, cotton, hemp, denim, winter wear, a sheet and two quilts. Changing material preserves cuts. Reset before comparing fabrics with the same wind.
5. Gold lines mark cloth edges. Standard contact takes five substeps, fine contact takes twelve and costs more with many pieces. Resting pieces can wake. The mesh validator may reject extremely short or difficult cuts.

## Reuse

- [ThreadFit 0.4.0-rc.6](ThreadFit/README.md) contains the C++17 runtime, materials, mappings, ordered contact, the Unity bridge and tests. ThreadFit/cut is a separate WebAssembly module. The print is drawn locally by art.js.
- [Local sleep](ThreadFit/docs/LOCAL_SLEEP.en.md) Optional. Stable parts can rest independently in the native CPU solver. The Unity GPU pass can skip unaffected length checks within a tick. The web demos keep their own runtime.
- Give a new Codex session [AGENTS.md](AGENTS.md). For a new outfit, supply the pattern, attachment zones, travel limits, materials, colliders and motion. Fit tight layers to the form and leave room for loose cuffs and hems. Pass inner support surfaces to outer garments within the same physics step.
- Run the commands below from this directory using fresh output paths. Python 3.12 repacks the bundled WASM. Tests use Node.js 24. To recompile the modules, use Zig 0.13.0. Native Windows builds also need MSVC, the SDK and NumPy. See the ThreadFit subdirectory for the native setup. These tools are unnecessary for playing the demos.

```powershell
python -B build.py ../demo-build
python -B ThreadFit/cut/test.py --extended
python -B ThreadFit/cut/make.py ../cut-rebuilt.html --zig /path/to/zig.exe
```

The code uses the [MIT license](LICENSE). Preserve the license and copyright notice when redistributing. See [THIRD-PARTY.txt](THIRD-PARTY.txt) for WebAssembly notices. No analytics or external API is needed. Preserve relative paths when hosting.
