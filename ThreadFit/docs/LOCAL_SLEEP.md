# 局部休眠与唤醒

[English](LOCAL_SLEEP.en.md) · [日本語](LOCAL_SLEEP.ja.md) · [接入顺序](PORT.md)

适用于已有服装网格和驱动的项目。构建与运行时目标为 Windows x64、AVX2、常规固定步长。两个功能彼此独立，原有接入默认保持不变。网页走跑样例、裁布和此模块分开维护。

| 已有条件 | 推荐入口 | 能减少的工作 |
| --- | --- | --- |
| 普通 CPU 衣片或道具 | 在创建后调用一次 `Cloth.local_sleep(8)` | 对完整物理状态持续相同的独立部件，复用上次求解结果 |
| 已有 GPU 顶点流和可替换的布长修正 | [ThreadFitStretch.cs](../unity/ThreadFitStretch.cs) 与 [ThreadFitStretch.compute](../unity/ThreadFitStretch.compute) | 首轮全量检查，后续只重算可能受影响的点 |
| 参考运动、外部支撑、多股空间风或接触频繁 | 保留全量基线并先实测 | 碰撞、轨迹、外力及最终显示仍需验证 |

## 给 Codex 的验收步骤

从 ThreadFit 子目录执行，使用 [AGENTS.md](../AGENTS.md) 的 Python 环境。测试不依赖角色或录制缓存。先保留一份未启用局部休眠的对照。

```powershell
python -B -X utf8 build.py
python -B -X utf8 inspection/test_sleep.py
python -B -X utf8 inspection/bench_sleep.py
python -B -X utf8 check.py ../check-local-01 --bench
```

最后一个目录必须是新目录。耗时数组从左到右为关闭和开启。基准每行取 720 步，计入 Python 提交姿态、CPU 解算和显示位置重建，排除造姿、比较、法线、贴图和绘制。它测试的是程序生成的平面布。接自己的人物后，保持相同的摆幅、风场、网格、精度和动作，另测实际显示网格、穿透、计时中位数和 P95。不要用静止场景的收益推算跑动开销。

### CPU 用法

```python
from threadfit import Cloth

with Cloth(profile, mesh) as cloth:
    cloth.local_sleep(8)
    for inputs in motion:
        xyz = cloth.step(**inputs)
        # 调试时可读 cloth.sleeping()，按部件顺序返回布尔值
    cloth.local_sleep(0)
```

`profile` 和 `mesh` 来自同一份 `compile_outfit` 输出。`motion` 是宿主逐步提供的参数字典序列。姿态、支撑平面、碰撞胶囊和风仍按时提交。不要修改返回的原生视图，需要保留历史时复制数组。

- 原生 C 入口为 `fit_local_sleep(handle, quiet_steps)` 和 `fit_sleeping(handle, layer)`。Unity 桥接在创建后调用 `LocalSleep(8)`，继续每步调用 `Step60`，通过 `Sleeping(i)` 读取结果。重配会唤醒全部部件。0 关闭，2 至 36000 开启，建议先用 8。配置时分配每控制点 36 字节快照，关闭后释放。
- 只有在完全相同的输入下，连续若干步的位移、前一位移与速度逐字节相同且测得零速度才会复用。变化后还要等待三步，排空姿态加速度等历史。重力、持续风或速度小都不足以单独触发。休眠期间仍检查每步输入。
- 新姿态、支撑面、碰撞胶囊、风、外力、根运动、瞬移或表面策略变化会使对应结果失效。父层仍活动时，依赖它的外层继续求解。多实例间接触必须由宿主按[从内到外](ORDERED.md)逐步提交，不能从显隐状态推断接触。
- 对自碰撞、开口压差、活跃空间风、奇数子步、非零细节级别、专用参考驱动和工作池等走保守路径。输入持续变化时可能一次都不会休眠。为保持正确性，勿自行加速度阈值冻结衣角。

### GPU 用法

仅在已有 GPU 网格流上试用。C# 封装会从三角形建立双向邻接，保留每个显示顶点。初始长度小于 0.024 毫米的边跳过。使用同一米制局部坐标，给固定点传 0、自由点传 1，中间值表示可动比例。默认权重全为 1。UV 接缝由宿主焊接或同步，首次接入先查重复顶点。

```csharp
// 初始化一次。xyz 是 count 与 rest 相同、步幅 12 的 float3 ComputeBuffer
var stretch = new ThreadFit.ThreadFitStretch(shader, rest, triangles, mobility);
// 每步放在最终碰撞、缝合复查与法线重建之前
stretch.Solve(xyz, passes: 5, reuse: true);
// 结束或改拓扑时
stretch.Dispose();
```

这个步骤会修正长度，只在替代同类阶段时使用。对已有 CPU 修正的服装，不应重复施加。不能直接传任意交错顶点流。不得在迭代中写入外部位置。首轮访问所有点，发生修正的点标记自身和一圈邻点。随后未标记点的两份位置相同，可以跳过。每个物理步重新从全量开始。该阶段独立于刚体、风场、自碰撞与层间碰撞。不要把网格回读到 CPU 来节省 GPU 检查。

- 同一输入分别用 `reuse: false` 和 `true` 比较。用 `CheckSkips` 在第三份相同输入上查跳过次数，它会推进该阶段并同步读回计数，只供验收。新衣服要沿用自己的裁片比例和约束参数。
- 在 Unity 将两个运行时脚本和 compute 文件放入普通目录，将 [ThreadFitSleepCheck.cs](../unity/ThreadFitSleepCheck.cs) 放入 Editor。在有图形设备的编辑器运行 `ThreadFit.ThreadFitSleepCheck.Check`。需要同时验证 CPU 时，提供匹配 DLL 和环境变量 `THREADFIT_SLEEP_SAMPLE` 指向两块独立平面布的 Fabric.bytes。
- 无编辑器可在 VS x64 Native Tools 的工作目录按 [stretch_gpu.cpp](../inspection/stretch_gpu.cpp) 文件顶部说明，编译并直接运行 D3D11 测试。此项验证着色器数学和读写顺序，无法验证编辑器资源导入。GPU 计时用时间戳，避开诊断回读。

本模块只发布通用实现与合成测试。私有角色、服装特定的姿态基底生成以及完整 GPU 管线不在模块内。不同网格、驱动和编译器上都需复测。
