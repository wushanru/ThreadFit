# ThreadFit · 使用教程

[ThreadFit](README.zh-CN.md) · [English](GUIDE.en.md) · [日本語](GUIDE.ja.md)

**[在线裁布](https://threadfit-emi.pages.dev/cut?lang=zh)**　·　**[在线走跑与风场](https://threadfit-emi.pages.dev/run?lang=zh)**　·　[实验室首页](https://threadfit-emi.pages.dev/?lang=zh)

在浏览器里用刀划开一块布，或让一套分层服装跑动、转身、急停。两个示例展示布料如何响应接触、相对风和惯性。无需安装。走跑示例首次加载约 173 MB，建议使用桌面浏览器。

**[衣服怎么接入](examples/ac03/README.md)** · [Codex](AGENTS.md) · [C++](ThreadFit/runtime/src/ThreadFit.h) · [WASM](examples/ac03/driver.cjs)

走跑时先按住 Shift 和 WASD，再按空格急停。打开「多股风」，轮流隐藏长裙、红外套和腰带，比较它们的响应。点「体」显示无头体模和鞋。

## 下载人物和衣服，自己做实验

**[完整学习包 ZIP · 约 179 MB](https://github.com/ycwdjb599-hub/ThreadFit/archive/refs/heads/main.zip)**　含源码、裁布实验、去头体模、鞋、贴图、服装、动作参考与碰撞数据。与 GitHub 的 **Code → Download ZIP** 同一份。解压一次后，走跑实验可以断网使用。

1. 双击 `examples/ac03/sample/run.html`，用桌面 Chrome 或 Edge 选择它旁边的 `data` 文件夹。只选这个文件夹，数据留在本机。学习版默认显示体模和鞋。
2. 想看网格或自己接入，请读[分层实验和 Blender 导出](examples/ac03/README.md)。代码使用 MIT。人物和服装等[示例素材](examples/ac03/sample/SAMPLE.md)供本地学习，商业项目请换成自己的素材。
3. 只想复现实验时，把下面这段话发给 Codex。命令从解压后含 `AGENTS.md` 的目录运行。

```text
在新的空目录下载并解压 ThreadFit 完整学习包
https://github.com/ycwdjb599-hub/ThreadFit/archive/refs/heads/main.zip
如当前目录已有完整包，直接使用。先读根目录 AGENTS.md、examples/ac03/README.md 和 examples/ac03/sample/SAMPLE.md。
仅使用包内去头体模和服装。检查 Node.js 24，在仓库根目录运行 node examples/ac03/replay.cjs 和 node examples/ac03/study.cjs。报告数据校验、1500 步复测、静风与侧风的三层位移。失败时保留真实报错。
用 node examples/ac03/serve.cjs 启动本机示例，给我可打开的本地链接。说明体模如何驱动衣服、哪些层跟随姿态、哪些层参与实时解算、换自己的衣服要重做什么。区分实际测试和未验证项。不要上传示例或覆盖原工程。
```

## 裁布实验

解压后可以直接双击 [cut.html](cut.html)。需要 WebGL 2 与 WebAssembly SIMD。

1. 选择「牵引」，在未固定的布面上按住左键，拖动并松开。用一小段快速拖动可以拨动布边。夹点不会跟着移动。
2. 选择「划切」，从一侧布外划到另一侧，再划穿悬挂的部分。刀沿拖动轨迹直接切割。拉动布面请选择「牵引」。
3. 试试「演示斜切与慢放」。打开物理网格，空格暂停，按句号逐步查看。右键旋转，滚轮缩放。按 R 重新悬挂。
4. 面料菜单包含轻纱、真丝、棉布、麻布、牛仔、冬衣、床单和两档被子。切换材质保留切口。换面料对比前重置，使用相同风速和风向。
5. 布边以金色显示。标准模式为 5 个子步，精细模式为 12 个子步。布片多时精细接触开销上升。休眠布片仍可唤醒。极短或复杂刀路可能被网格检查拒绝。

## 如何复用

- 通用运行时为 [ThreadFit 0.4.0-rc.6](ThreadFit/README.md)。C++17 核心、材质、映射、分层接触、Unity 桥接和测试源码在 ThreadFit 下。网页版裁剪是独立 WASM 模块，来自 ThreadFit/cut。花鸟图案由 art.js 在本机程序绘制。
- [局部休眠](ThreadFit/docs/LOCAL_SLEEP.md) 可选。原生 CPU 路径能让独立的稳定部件暂时停止求解。Unity GPU 路径可以跳过同一步中未受影响的重复布长检查。原有网页示例保持原样。
- 交给 Codex 时，从 [AGENTS.md](AGENTS.md) 开始。新服装需要自己的版型、绑定区、活动余量、材质、碰撞体和动作输入。贴身层优先跟随体模，袖口和下摆留出运动空间。多件服装要明确内外关系，按同一物理步传递支撑面。
- 使用项目根目录的命令重建到全新目录。Python 3.12 可直接用内置 WASM 生成页面。Node.js 24 用于测试。重新编译模块使用 Zig 0.13.0。通用 Windows 原生库还需 MSVC、SDK 与 NumPy，详见 ThreadFit 子目录。网页运行无需这些构建工具。

```powershell
python -B build.py ../demo-build
python -B ThreadFit/cut/test.py --extended
python -B ThreadFit/cut/make.py ../cut-rebuilt.html --zig /path/to/zig.exe
```

MIT 覆盖代码，允许商用和修改，分发时保留 [LICENSE](LICENSE)。WASM 相关第三方声明见 [THIRD-PARTY.txt](THIRD-PARTY.txt)。网页不含外部分析或网络 API。托管时保留文件名及相对路径。
