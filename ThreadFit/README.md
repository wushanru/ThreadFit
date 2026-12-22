# ThreadFit 0.4.0-rc.6

[局部休眠与唤醒](docs/LOCAL_SLEEP.md) · [English](docs/LOCAL_SLEEP.en.md) · [日本語](docs/LOCAL_SLEEP.ja.md)　CPU 可按部件复用稳定状态，Unity GPU 可按邻域跳过重复布长检查。沿用原接口时，CPU 休眠默认关闭。

**有多件衣服时先看 [独立衣件与身体的接触](docs/ORDERED.md)。** 新增三件程序生成的试衣样例、跨实例的实时支撑与最终显示复查。按内外顺序单向传递，允许脱离与滑动，外层不对内层做对等反推。`inspection/run_dress.py` 可以从头生成两组 300 步的成功与失败对照。动态裁剪使用单独的实验模块。

MIT · Windows x64 · AVX2 · C++17 · Python 3.12 + NumPy · Unity C# bridge

**Codex 从 [AGENTS.md](AGENTS.md) 开始。** 做床单或被子直接接着读 [docs/BEDDING.md](docs/BEDDING.md)。做服装读 [docs/PORT.md](docs/PORT.md)。

代码与例子都可以从源码生成。核心不带预编译 DLL、角色资源、成衣、游戏数据或录制顶点。演示是一个新的双层披风与一床薄被。工程提供运行时、材质参数、接触、约束、相对风、惯性、LOD 和 Unity 连接代码。衣服的初始版型和自由区由接入者提供。

**新接入角色先读 [建立层间映射和检查截面](docs/LAYERS.md) 与 [接触指南](docs/CONTACT.md)。** [Unity](docs/UNITY.md) 有可运行的双层披风、床被、带活动距离的三层布和交叉边测试。对已有版型减少控制点见 [性能与复测](docs/PERFORMANCE.md)。需要裁衣、纸艺或悬布切割时单独读 [裁剪模块](cut/README.md)，该目录附带可从源码重编的独立 Cut.wasm。JavaScript 模块只在这个可选实验里使用。

```powershell
python -B build.py
python -B -X utf8 check.py ../my-new-test --bench
```

The CPU solver expects fitted fabric surfaces, local positions in metres and a fixed time step. The default pose already carries its own weight. Supply explicit gravity for loose bedding. The source package contains no production character assets. See [LICENSE](LICENSE).

### 切开布以后如何互相碰撞

使用 [动态裁剪与精细接触](cut/README.md)。两张未缝合的布片放在同一解算世界。精细档包含 16 组可由 Blender 复查的切开落布测试。逐层穿衣请从 [服装层间接触](docs/LAYERS.md) 开始。普通穿衣不需要构建裁剪模块。
