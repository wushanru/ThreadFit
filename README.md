# ThreadFit · 实时布料实验室

[English](README.en.md) · [日本語](README.ja.md)

**[在线裁布](https://ycwdjb599-hub.github.io/ThreadFit/cut.html?lang=zh)**　·　**[在线走跑与风场](https://ycwdjb599-hub.github.io/ThreadFit/run.html?lang=zh)**　·　[实验室首页](https://ycwdjb599-hub.github.io/ThreadFit/?lang=zh)

在浏览器里用刀划开一块布，或让一套分层服装跑动、转身、急停。两个示例展示布料如何响应接触、相对风和惯性。无需安装。走跑示例首次加载约 173 MB，建议使用桌面浏览器。

**[衣服怎么接入](examples/ac03/README.md)** · [Codex](AGENTS.md) · [C++](ThreadFit/runtime/src/ThreadFit.h) · [WASM](examples/ac03/driver.cjs)

走跑时先按住 Shift 和 WASD，再按空格急停。打开「多股风」，轮流隐藏长裙、红外套和腰带，比较它们的响应。点「体」显示无头体模和鞋。

主分支提供 MIT 源码，包括实例驱动、服装解算、裁片映射和接触检查。走跑示例结合参考动作表面与实时追加解算。网页服装、贴图、无头体模和动作数据受[单独条款](https://ycwdjb599-hub.github.io/ThreadFit/SAMPLE.md)约束，未打入主分支。

## 裁布实验

解压后可以直接双击 [cut.html](cut.html)。需要 WebGL 2 与 WebAssembly SIMD。

1. 选择「牵引」，在未固定的布面上按住左键，拖动并松开。用一小段快速拖动可以拨动布边。夹点不会跟着移动。
2. 选择「划切」，从一侧布外划到另一侧，再划穿悬挂的部分。刀沿拖动轨迹直接切割。拉动布面请选择「牵引」。
3. 试试「演示斜切与慢放」。打开物理网格，空格暂停，按句号逐步查看。右键旋转，滚轮缩放。按 R 重新悬挂。
4. 面料菜单包含轻纱、真丝、棉布、麻布、牛仔、冬衣、床单和两档被子。切换材质保留切口。换面料对比前重置，使用相同风速和风向。
5. 布边以金色显示。标准模式为 5 个子步，精细模式为 12 个子步。布片多时精细接触开销上升。休眠布片仍可唤醒。极短或复杂刀路可能被网格检查拒绝。



## 如何复用

- 通用运行时为 [ThreadFit 0.4.0-rc.5](ThreadFit/README.md)。C++17 核心、材质、映射、分层接触、Unity 桥接和测试源码在 ThreadFit 下。网页版裁剪是独立 WASM 模块，来自 ThreadFit/cut。花鸟图案由 art.js 在本机程序绘制。
- 交给 Codex 时，从 [AGENTS.md](AGENTS.md) 开始。新服装需要自己的版型、绑定区、活动余量、材质、碰撞体和动作输入。贴身层优先跟随体模，袖口和下摆留出运动空间。多件服装要明确内外关系，按同一物理步传递支撑面。
- 使用项目根目录的命令重建到全新目录。Python 3.12 可直接用内置 WASM 生成页面。Node.js 24 用于测试。重新编译模块使用 Zig 0.13.0。通用 Windows 原生库还需 MSVC、SDK 与 NumPy，详见 ThreadFit 子目录。网页运行无需这些构建工具。

```powershell
python -B build.py ../demo-build
python -B ThreadFit/cut/test.py --extended
python -B ThreadFit/cut/make.py ../cut-rebuilt.html --zig /path/to/zig.exe
```

MIT 覆盖代码，允许商用和修改，分发时保留 [LICENSE](LICENSE)。WASM 相关第三方声明见 [THIRD-PARTY.txt](THIRD-PARTY.txt)。网页不含外部分析或网络 API。托管时保留文件名及相对路径。