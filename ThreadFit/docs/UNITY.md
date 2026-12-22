# Unity 接入

新增[可选的局部休眠与 GPU 布长修正](LOCAL_SLEEP.md)。重新编译匹配的原生 DLL 后，普通部件可调用 LocalSleep(8)。GPU 修正使用独立计算着色器，按需接入。

从独立文件加载多件衣物时，另复制 `unity/ThreadFitLayers.cs` 到普通程序集，`unity/ThreadFitDressCheck.cs` 到 Editor 目录。先复现 [三件独立服装的输入与逐点对照](ORDERED.md)。`ThreadFitLayerPair` 保留旧的单对末端修正。`ThreadFitLayers` 负责本步的多个支撑面和多件衣物。

Windows x64、AVX2、Unity 6000.3.21f1 的独立工程已做原生调用测试。Unity C# 层是薄封装，只连接完整网格路径，材质、骨架、相机分级和场景生命周期仍由宿主控制。

1. 按 AGENTS.md 构建。复制 runtime/src/Accelerated.dll 到 Assets/Plugins/x86_64。复制 unity/ThreadFitRuntime.cs 和 unity/ThreadFitLayerPair.cs 到同一脚本程序集，unity/ThreadFitSmoke.cs 到 Assets/Editor。不要将编译器中间文件放入 Assets。
2. check.py 输出的 courier 和 bed 目录都有配对的 Fabric.bytes 与 Fabric.mesh.bytes。先验证可调用性。保留自动生成的 fitted 目录。将 THREADFIT_DATA 环境变量指向 check.py 的输出父目录，例如 D:\Test\run01。以环境变量启动新 Unity 进程，把工程路径换成工作副本。

```powershell
& $Unity -batchmode -quit -projectPath $Project -executeMethod ThreadFit.ThreadFitSmoke.Check -logFile $Log
```

日志需同时出现 THREADFIT OK edges、fitted、courier 和 bed。探针验证两个边交叉、固定点、三层参考姿态和并行、活动距离一致性、披风和床被，不验证相机或游戏渲染。示例仅接受已生成的可信数据。

3. 复制需要的那一对资源到项目并给宿主两个 TextAsset 字段 fabric、display。用 new ThreadFit.ThreadFitRuntime(fabric.bytes, display.bytes) 创建一次。为每个 Meshes[i] 建立 MeshFilter、MeshRenderer，指定自己的双面布料材质。实际面料参数在物理资产里。网格输出在第一次 Step60 后有效。
4. 使用 Unity 的米制、Y 向上局部轴。这个封装会交换 Y/Z 并自动处理角速度的反射。世界风先经 root.InverseTransformDirection 转一次。可用 SetWind(0, velocity)，关闭时写 Vector3.zero。SetCapsule(slot,a,ra,b,rb) 后用 Step60(capsuleCount:实际数量)。局部胶囊应按槽位稳定配对。输入前检查有限值与单位。
5. 自制人物先在每个固定子步采样当前骨架，用 Pose(layer, xyz) 更新局部蒙皮，保持原有顶点数和顺序，然后 Step60(rootVelocity, angularVelocity, pivot, capsuleCount)。传本地 m/s、rad/s 和旋转中心。根平移速度是两帧世界位置差乘 60 再变到当前局部。连续急停不能调用 Teleport，瞬移换姿势才重置。禁止重复扣迎面风。没有骨架的床被不必调用 Pose，平铺时 Force(new Vector3(0,-9.81f,0))。
6. 每个物理步长为 1/60 秒。不要在可变帧 Update 里无条件前进一步，按累计时间处理。一次渲染可以包含多步，只有最后一步需要 publish=true。OnDisable 或卸载时在主线程 Dispose，随后禁止使用旧网格与句柄。需要多层移动接触平面、多人 LOD、原生法线以外的顶点属性时按 ThreadFit.h 扩展宿主适配器。

## 碰撞接入

先按 [接触指南](CONTACT.md) 确定内外关系、区域和每层可动范围。见 `unity/ThreadFitSmoke.cs` 的 `CheckFitted` 和 `CheckEdges`。两件相互独立调用 Step60 的衣服不会自动碰撞。

- 自由裁片先构建控制点、主显示点的支撑映射。用 `SetCapsule` 和 `Step60(capsuleCount:...)` 更新躯干、四肢和鞋。快速擦过自由边时 `CapsuleLimits(layer)` 可选。先量长度代价，不能依靠强制外推解决过紧的裁片。
- 已有每帧贴合的参考衣面时，在首次 Pose 前 `UseFittedGuide()`。每个物理步按顺序传 `Pose`，可选 `Transition`，再 `SetReferenceBody` 和 `Step60`。这里的身体点是局部米制，Unity Y 向上。普通姿态空间下的身体胶囊不能原样叠加到参考模式的中性控制空间。没有参考布面的新角色先走普通模式。
- `MeasureTravel` 读当前身体采样下每个主显示点允许的附加位移。使用匹配数据回放时先清空实时身体，再在当前姿态更新完成后调用 `SetTravel`。每层长度由 `PrimaryCount` 给出。参考轨迹和活动距离不匹配会穿插。更新姿态后不可依赖上一步的距离。
- 用 `new ThreadFitLayerPair(ni, innerTriangles, no, outerTriangles)` 建立一对区域的索引。使用实际渲染的三角形，限制在有明确内外顺序的部位。控制点索引通常与渲染索引不同。保持拓扑不变则无需重复分配。切换服装或换拓扑就 Dispose 并重建。
- 最后一步 `Step60(publish:true)` 后可对同一 runtime 内的两张输出网格调用 `pair.Apply(runtime,innerMesh,outerMesh,escape,gap,search,mobility,weld)`。索引是 Meshes 的槽位。返回的统计不代表所有三角形都通过。更新网格法线时使用 Unity 的 RecalculateNormals，拆分 UV 或自定义切线的资产请使用项目自己的平滑组和切线生成流程。
- 外部夹片、蒙皮后处理、跨实例接触或独立配饰，改在外层最后一次写入后调用 `pair.Project(inner,outer,escape,result,gap,search,mobility,weld)`。所有数组使用同一坐标系，方向随当前姿态变换，result 可复用 outer。由宿主写回最终网格、更新法线和包围盒，再让下一层读取。不要把未写回的旧网格传给下一对。这里的修正只影响显示输出，持续接触仍需要物理层约束。
- `UseFittedGuide`、`LinkWorkers`、普通胶囊和额外表面接触分别按需启用。默认单实例串行。先读 [性能说明](PERFORMANCE.md)，确认 `WorkerStatus`。别同时给每个路人各建一个工作池。

诊断时逐帧导出最终网格，尤其是任何额外的袖口、下摆或披风脚本之后。按半蹲、抬腿、跨步、急停、转身建立例子。游戏内只保留有用的接触组。对独立的拍照渲染先更新姿态、材质和所有自定义同步行为，再按项目要求绘制。
