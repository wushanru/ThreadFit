# 多件独立衣物怎样在同一步接触

先看这张表。服装给出缝线、贴身区和哪一片在外。运行时读取当前身体和每一件内层的实际形状。**只给不同对象各挂一个解算器，各对象不会自动发现彼此。**

| 情况 | 用什么 | 先交给它什么 |
|---|---|---|
| 贴身内衬、腰封、衣领 | 蒙皮或小幅附加形变，仍可作支撑 | 每步跟随骨架的表面 |
| 裙裤与躯干、大腿、膝、小腿、鞋 | 普通模式的运动胶囊，必要时再放入局部皮肤三角面 | 同一步更新胶囊两端和半径，脚面与鞋尖单列 |
| 同一份成衣里有稳定对应关系的衣片 | [裁片映射](LAYERS.md)中的 `parent`、`links`、`planes` | 同接触区内的展开坐标与余量 |
| 独立加载的裙、外套、披肩或外部变形器 | Python `runtime.layers.Layers` 或 Unity `ThreadFitLayers` | 由内到外的局部顺序、真实三角形、可动权重、当前外向 |
| 已贴合的参考动画 | `fit_reference_mode` 与 `fit_reference_body` 或已验收的活动距离 | 本身合身的动态基底。这个约束主要限制新增偏移，无法判别封闭体的内外 |
| 同一片布折叠到自身 | 可选 `Panel.self_contact`，另做独立三角面检查 | 真实折回段、足够的活动余量与适合网格的厚度 |
| 动态剪开、拓扑改变 | [裁剪模块](../cut/README.md) | 更新切口和片区。固定拓扑的衣层组要在换网格时重建 |

## 1　复查别人只拿到压缩包时能做什么

在包根按 [AGENTS.md](../AGENTS.md) 先构建。以下命令需要本地 Blender 5.3.1。若命令行找不到 blender，传可执行文件完整路径。输出目录应当是新目录。快速复查可去掉 `--full`。

```powershell
python -B inspection/test_layers.py Accelerated
python -B -X utf8 inspection/run_dress.py ../review01 --blender blender --full
```

打开 `../review01/standard.html` 和 `variant.html`。这是测量回放，左上可切换四种处理，右边一直是最终结果。红色标记三角面交叉，隐藏某件衣服仅便于观察，统计仍针对全部衣物。身体由躯干、髋、双侧大腿、小腿和鞋组成。例子没有手臂、手指或头发，不能据此判断袖口抓握是否通过。`dress.py` 每次新建三个实例，只输入当前姿态、环境风、速度与胶囊。两个版型的布长、材质分配、网格、抬膝、屈身、转身与风场不同。

| 每组 300 步中出现相交的步数 | 只有蒙皮 | 各件独立解算 | 只在末端推开 | 同步支撑后未复查 | 同步支撑并复查 |
|---|---:|---:|---:|---:|---:|
| standard | 51 | 227 | 110 | 42 | 0 |
| variant | 53 | 248 | 198 | 20 | 0 |

以上是本机加速版的复查值。每步 1/60 秒，体模、长裙、开襟衫、肩披共六对，另查每件衣物内部不共享顶点的三角面。服装与身体还有解析胶囊距离检查。数值可能随编译器变化。若基准无任何相交，需先检查是否真的加载了错误示范。若只有修复组通过，仍需验自己的衣服。

- `standard-separate` 和 `variant-separate` 读取同样的骨架与风，故意关闭实时层间支撑，保留末端修正。生成器的开关是 `--finish-only`。
- `standard-fewer` 与 `variant-fewer` 用更少的物理点驱动原显示网格。比较器按相同材质坐标逐点计算三维位置差，单位是米。靠近缝线删错一排也会改变更外层的运动。
- `deliberately-coarse` 故意过度减点。一次测试从 1475 降至 867，裙子活动区点位偏差 P95 约 25.8 毫米，最大约 80.9 毫米。三角外壳未报交叉，解析胶囊仍检出一帧穿入约 0.12 毫米。此组保留失败用于教学，不要作为近景配置。
- 本例的检查线为固定点漂移低于 0.01 毫米、最终显示三角形边长相对初始姿态增幅低于 10%，减点后各活动区位置差 P95 低于 3 毫米且最大低于 25 毫米。它们针对这两个测试夹具。自己的项目应根据材料和视距制定标准，并报告超限点。

## 2　先选接触区，再定顺序

把角色拆到可以明确说出“哪里在外面”。样例的四个槽依次为身体、裙、开襟衫、披肩。按区域指定身体到三个衣件、裙到衫和披肩、衫到披肩，形成六条有向关系。腰头内的衬衣与腰头外的下摆需要分区。交叉手臂、翻起的披风和腰封两侧可能没有统一顺序。不能只按整件衣服的名字排序或让同一组三角面同时作两层。对互相调换顺序的区域使用独立碰撞方案。

- 按米统一角色局部空间和本次固定步。不要把不同物体的局部坐标原样混在一起。非均匀缩放下先烘入几何并正确转换外向。分开记录控制点、显示点、UV 拆点。重排、换装、改拓扑后重建映射。
- `panel` 用最终三角面和稠密顶点数，整数索引。`movable` 在 0 到 1 间，0 表示此层末端修正不能动。`weld` 只连同一物理缝点的重复渲染点，给同一代表点相同的活动权重和外向。不要焊死门襟、裙褶两面或仅在空间重合的点。
- `contact(inner,outer)` 要求较小的编号在内。`gap` 是沿允许推开方向留的间距，`search` 是能发现错层的有限范围。`max_push` 是单个外层整个步骤的总修正上限，多个内层共享它。每一件需要支撑的外层都提供与当前姿态一起旋转的分区外向，方向接近单位长并一致。袖子按手臂截面算，不能全身套用一根径向。薄衫贴身不等于需要大幅摆动。
- 普通模式可以用 `Planes` 更新控制点接触平面。它会替换上一步的控制平面。已有手工锚面时应明确合并或分区，避免静默覆盖。参考模式拒绝这种动态平面输入，此时先验证蒙皮本身，再送最终表面到层组。它不会自动获得普通模式的逐步支撑。

## 3　接入顺序要可审计

Python 的可运行例子在 [dress.py](../inspection/dress.py) 的 `trial`，Unity 完整调用见 [ThreadFitDressCheck.cs](../unity/ThreadFitDressCheck.cs) 的 `Run`。C 接口在 `runtime/src/ThreadFit.h` 和 `ThreadFitSurfaces.h`。从正式包编译，避免混用旧 DLL。下面是每个固定步的顺序。

1. 骨架与蒙皮先完成，鞋底、鞋尖、大腿等碰撞体更新到相同时间。计算角色速度、角速度、旋转中心和环境风。姿态与所有输入共用局部空间。
2. 每组调用一次 `Begin(tick)`。`Put(0,tick,body)` 提交当步体模，随后提交随身的固定衣片。不要把角色身上的多个自由物体合到一个远大于身体的外壳。
3. 对每个独立实例从内到外处理。先将上一物理步的偏移采到控制点。`Planes` 会先完成前面各层的修正，按本步内层实际三角形和预测切向位移求外层支撑平面。`reach` 为采样距离，`padding` 是控制层预留的余量。外向和位置随骨架更新。收到的第 4 分量为控制参考位置处的有符号间距。
4. 通过 Python `cloth.step(poses={0:skin},planes={0:planes},...)` 或 Unity `Pose(part,skin,planes)` 后 `Step60` 求解一次。`skin` 按显示顶点顺序，`planes` 按控制点顺序。完成影响形状的本层修饰，再 `Put` 此层。多部件同实例仅执行一次步进，内部依赖优先用编译期支撑映射。不能为了遍历槽位让同一件衣服走两步时间。
5. `Solve` 完成剩余的同帧检查，修正不同支持面共同要求的位移。Python `read` 返回最终位置。Unity 自动提交的实例需 `Publish` 一次。外部数组的槽用 `Read` 取回后自行更新渲染和法线。若效果器继续修改最终位置，应把它移到对应 `Put` 之前，或对修改后的真正显示网格再次检查。

控制点比显示点少时，加载一次 `ids, rest, bind = cloth.control_map(part)`。方向、上一物理步的偏移取 `axis[ids]` 和 `actor.d[part][ids]`。控制参考位置为 `rest + (skin[ids] - bind)`。若完全同点直接取 `skin[ids]`。Unity 对应 `ControlMap` 和 `Displacement`。这样能避免把显示网格的前 N 个点硬塞给稀疏控制层。余量、外向、焊接表和层次关系仍由衣物提供。

```python
# 角色初始化时已建好 g、声明四个槽与六条关系，准备三个单片实例。
g.begin(tick, passes=3, smooth=8, slope=.045)
g.put(0, tick, body)
for slot, cloth, skin, axis, mapping, reach in pieces_from_inside:
    ids, rest, bind = mapping
    guide = rest + (skin[ids] - bind)
    planes = g.planes(slot, tick, guide, axis[ids],
                      offset=cloth.actor.d[0][ids], reach=reach, padding=.009)
    raw = cloth.step(poses={0: skin}, planes={0: planes}, **current_inputs)[0]
    g.put(slot, tick, raw, axis)
report = g.solve()
outer = g.read(3)
```

原生每个句柄唯一写入方，`tick` 在一次序列中严格递增。`Planes` 之前必须提交所有低编号槽，每槽每步只提交一次。`Reset` 只清空组的时间状态，角色瞬移或换装还需处理物理解算器本身的历史。外部数组的实际时间和坐标系必须由调用方核验。普通模式通过逐步支撑影响物理，最后的显示修正不回写力或速度。

## 4　判断为什么仍然会穿

| 看到什么 | 下一步 |
|---|---|
| 蒙皮阶段已经大面积相交 | 检查中性裁片、预留长度、真实折回布量、骨权重与动作变形空间。先纠正基底。 |
| 某个衣片自己正常，穿上第二件后失败 | 查看 `links.csv` 有无该对，强制对照关闭实时支撑的失败组。核对同一步、单位、方向和实际提交的顶点。 |
| 手、鞋或躯干漏出 | 看每步胶囊是否遗漏、落后或偏小。对曲面单独核算，三角近似可能漏掉弧面。 |
| `after` 或 `remaining` 非零 | 查看 `blocked` 固定区与 `limited` 预算，查看 `degenerate` 退化和外向异常。先检查可行性，避免用大位移硬推开。 |
| 接口显示 `ok` 或 `InBandClear`，画面仍穿 | 它只检查声明的方向与搜索带。用最终顶点逐对检查，特别查深穿、未注册的层、边穿面、翻转、错序及后加饰边。 |
| 看上去没有碰撞但布像橡胶 | 同看横纵边和两条斜线，检查弯腰时的活动距离与固定缝。允许使用 `Panel.bias_guard=True` 和 `cloth.surface_policy(part,32,weights)`，Unity 为 `SurfacePolicy`。权重对应主显示点，不含 UV 拆点。固定点为零。只对普通模式按需启用。 |
| 布片卡成一整块 | 查层的活动区、余量和焊接表。不要把不同层的重合顶点焊到一起，也不要把所有片统一过度阻尼。 |

`timing.csv` 分开记录步进、层组与合计。这个计时包含调用和拷贝，排除例子建立、姿态文件读取、离线检查、游戏逻辑与 GPU。`geometry.json`、`intersections.csv`、`self.csv`、`round2.csv` 覆盖最终几何、独立不共享顶点的自交和解析体模距离。距离检查针对等半径胶囊，远离身体的正间距截到 +12 毫米，负值表示相交。`difference.json` 统计同输入下的位置偏差。不要把位置差、间距、穿透深度和耗时混用。

**适用边界**　这里实现了有确定内外顺序的单向接触。外层可以离开并沿内层滑动。内层不会收到对等的反推或跨实例的双向摩擦。它没有全局连续的三角面自碰撞保证。开放边、层次互换、被双腿夹住的长裙、快速穿越和缝在一起的接触面要另测。遇到循环层序或被夹死的区域，先分区，必要时使用双向接触求解器。

延伸阅读可看 [EA 的实时布料预测接触](https://media.contentapi.ea.com/content/dam/eacom/frostbite/files/gdc2018-chrislewin-clothselfcollisionwithpredictivecontacts.pdf) 中接触特征与自碰撞的处理，以及 [Bridson 等对布料碰撞与摩擦的研究](https://graphics.stanford.edu/papers/cloth-sig02/)。本包的检查数字均来自随附程序。

## 5　Unity 从全新输入独立核验

1. 已运行第 1 节。新测试工程使用 Windows x64。按 [Unity 指南](UNITY.md) 放置本次编译的 `Accelerated.dll`。将 `unity/ThreadFitRuntime.cs`、`unity/ThreadFitLayers.cs` 和旧单对接口 `unity/ThreadFitLayerPair.cs` 放到同一程序集。将 `unity/ThreadFitDressCheck.cs` 放进 `Assets/Editor`。只在自己的独立测试工程上执行。
2. `inspection/dress_inputs.py` 写入的 `inputs.bin` 只有姿态、方向、材料行程、权重、胶囊与风等输入。Unity 读取每件的 `partN.bytes` 与 `partN.mesh.bytes`。下列命令假定已将 `$unity` 与 `$project` 设为编辑器可执行文件和空闲测试工程的绝对路径。使用全新输出名。

```powershell
$env:THREADFIT_DRESS = (Resolve-Path ../review01/standard).Path
$env:THREADFIT_CAPTURE = Join-Path (Resolve-Path ../review01).Path "unity-standard.xyz"
$log = Join-Path (Resolve-Path ../review01).Path "unity-standard.log"
& $unity -batchmode -nographics -projectPath $project -executeMethod ThreadFit.ThreadFitDressCheck.Run -quit -logFile $log | Out-Null
Select-String -LiteralPath $log -Pattern "THREADFIT OK|Exception:|error CS"
python -B inspection/dress_inputs.py "$env:THREADFIT_DRESS" --compare "$env:THREADFIT_CAPTURE"
```

3. 查成功记录与每个位置的实际差值。对 `variant`、`standard-fewer` 和 `variant-fewer` 重复，并更换日志和输出文件名。比较器以 0.1 毫米为测试容差。Python 为 Z 向上，Unity 为 Y 向上。边界处反射 Y/Z 后三角绕序翻转，角速度的符号也随反射变化。Unity 侧接口直接传本地 Unity 坐标。这里只验证求解数据、Unity Mesh 写入与时间顺序，不含相机绘制。
