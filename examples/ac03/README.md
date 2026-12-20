# 从一套衣服看懂 ThreadFit

[简体中文](README.md) · [English](README.en.md) · [日本語](README.ja.md)

[StepGame.tick](driver.cjs) · [ac_pose](src/Unified.cpp) · [BlendContact](src/BlendContact.inl) · [Inertia](src/Inertia.inl) · [Wind](src/Wind.inl) · [Audit](src/Audit.inl)

## 先跑原样，再拆开看

[下载完整学习包](https://github.com/ycwdjb599-hub/ThreadFit/archive/refs/heads/main.zip)，解压后在仓库根目录操作。无需自己找模型、下载第二份数据或编译 C++。直接用 Chrome 或 Edge 打开 `examples/ac03/sample/run.html`，选择同级的 `data` 文件夹。也可以用下面的本机服务，打开它打印的地址。学习版默认显示体模和鞋，「体」可以隐藏它们。在线版默认仅显示衣物。

```sh
node examples/ac03/replay.cjs
node examples/ac03/study.cjs
node examples/ac03/study.cjs --obj ac03-side.obj
node examples/ac03/serve.cjs
```

前三条用 Node.js 24 内置模块。最后一条启动本机服务，按 Ctrl+C 停止。第三条是可选的网格导出，文件名必须未被使用。

- [replay.cjs](replay.cjs) 默认读取随包样例。先核验 18 项资源的 41 个分块，再核验解压后的 16 项解算输入。对站立、走跑、转身、急停和多股风共 1,500 步，每 15 步采样位置和法线，与 [expected.json](expected.json) 比较。成功打印 `PASS 1500 ticks`。缺块或校验失败时重新解压到新目录，保留失败文件名，勿改校验值。
- [study.cjs](study.cjs) 固定体模，以初始静风为基准，施加 5 m/s 的 +X 侧风，运行 120 步。记录三层显示点的平均和最大位移，单位毫米。体模必须保持不动。脚本还报告当前帧的 9 组相交检查。网页「暂停查穿模」另查 4 组真实体模接触。相交计数只描述当前姿态，不能代表整段。
- 在 Blender 导入 `ac03-side.obj`，按对象拆分，逐个隐藏外套、裙子、系带、腰部、中衣、鞋、外套饰边和体模。文件只含侧风末帧的几何，OBJ 使用米制、Y 向上。原始配色和动态效果在网页查看。此包提供运行时数据，没有头部、原始 Unity 工程、可编辑骨架或 Blender 工程。导出结果同样受[素材条款](sample/SAMPLE.md)约束。

### 从体模追到衣摆

| 资源 | 在实验中负责什么 |
|---|---|
| actor + t5 | 111,486 个显示点的体模和内衬，随 26,205 个代理点运动 |
| t0 / t1 / t2 | 长裙、外套、系带的参考面。物理控制点分别为 756、1,026、150 |
| t3 / t4 / t6 / t8 | 腰部、中衣、鞋和外套附属面，跟随姿态。r3、r4、r8 是解码基准 |
| t7 / t9 | 空槽和外套低迎风压力跑步参考 |
| profile / mesh / texture / wasm | 物理裁片、显示映射、纹理和求解程序，按版本配套使用 |

[加载器](sample.cjs)按[清单](sample/manifest.json)拼接分块。`study.cjs → form()` 用每个显示顶点对应的 3 个代理点及权重重建体模。`StepGame.tick → ac_pose → step → publish` 驱动同帧衣服。`ac_pose` 在动作切换时投影裙子与身体、鞋的接触，追加解算活跃时传入当前代理表面。切换体模可见性只改变画面。

**练习** 在工作副本里只把 `study.cjs` 的 `o.wind = 5` 改成 `2`，再试 `8`，保持姿势、风向和步数一致。比较各层数字和轮廓。做自己的衣服时先走下方双层披肩流程，重做版型、固定点、控制网格到显示网格的映射、碰撞体和动作。AC03 参考轨道只匹配这套衣服。

[在线试穿](https://ycwdjb599-hub.github.io/ThreadFit/run.html?lang=zh)　打开图层，先只看长裙，再添加外套和系带。静风直跑后按空格急停，看衣摆是否越过原来的垂线。接着用同一姿态切换前风、侧风和多股风。用「体」显示无头体模和鞋子，检查接触。隐藏体模只改变显示。

| 部分 | 这套衣服的处理 | 换衣服时怎么决定 |
|---|---|---|
| 中衣、贴身层 | 随姿态混合，保留支撑表面 | 贴身或被完全遮挡处先用蒙皮或贴图。确实有活动余量的袖口可另建布片 |
| 长裙，求解层 0 | 裙子参考面跟随步态，追加惯性与风，切换动作时修正身体和鞋的接触 | 腰口随骨架。褶子要用真实回折预留步幅，腿和鞋要分别跟随动作 |
| 红外套，层 1 | 单独计算衣摆，跑步有两套迎风压力参考 | 肩缝和扣点固定，敞开的衣角保持自由。外套需要接收内衬和裙子的支撑 |
| 系带，层 2 | 单独参与解算 | 结点跟随腰部，自由端有自己的长度和约束，不能把整条带子焊在外套上 |

## 一步如何计算

1. 物理按 60 Hz 运行。用同一时刻的姿态和根运动，混合 1 帧站立、93 帧行走、112 帧跑步的参考表面。姿态权重为 1 − walk − run、walk、run。第 9 号轨道另存 112 帧外套低风压参考。具体点数和帧数仅属于本例。
2. 在角色空间合并各股风。空气相对于布点的速度需要扣除角色平动、转动及布点自身速度。AC03 前进方向为负 Y，以下是运动迎风去重的关键计算，速度单位为米每秒。

```js
const ref = useWind ? Math.min(speed, Math.max(0, speed + localWindY)) : 0
const pressureTarget = (ref / 3.24) ** 2
const alreadyIncluded = runWeight * ref
```

无环境风、全速直跑时 ref 为 3.24。跑步权重为 1 时，参考面已经包含这部分迎风。无额外扰动时，追加解算可以休眠。顺风完全抵消时 ref 为 0。强迎风超过已有参考的部分、侧风、急停与转身继续按实时输入计算。驱动用 0.32 平滑追踪压力，真实根速度始终保留给惯性。新衣只有普通蒙皮时没有已包含的风量，不能照抄这项扣减。
3. 更新身体和鞋的接触代理，再算外力、约束和接触，最后更新高精显示网格。无负载超过 52 步开始收敛，100 步后可重置附加位移。动作、接触准备及显示仍耗时。不要把追加解算耗时当整帧耗时。

## 自己做一件

在仓库根目录运行下面的双层披肩例子。Windows x64、VS 2022 C++、Windows SDK、Python 3.12、NumPy，使用新输出目录。无需角色数据。

```powershell
cd ThreadFit
python -B build.py
python -B -X utf8 scenes.py ../new-courier --case courier --material linen
```

先看 scenes.py 的 cape 和 courier_pose。Panel.control 是米制局部坐标，Z 朝上。pin 为 0 表示固定，1 表示自由，接缝附近渐变。例中主披肩与短层共用肩区，短层用 parent 和 links 指向主层。每步向 Outfit.step 提交局部 poses、世界根速度 root、局部到世界旋转 rotation、环境风 streams 和随动 capsules。没有参考迎风时不要再把根速度减进环境风。不同实例按内到外顺序传递当步表面。

检查 new-courier/courier/metrics.json 中的固定点漂移、最大轴向拉伸、关联层间隙和接触结果。若初始已相交，先修版型和蒙皮。追加解算后才相交，核对碰撞覆盖和顺序。控制网格正确但画面穿插时，检查显示映射和厚度。暂停检查覆盖 13 组当前帧表面，不能证明整段或新角色零穿模。


[Panel](../../ThreadFit/threadfit.py) · [Outfit.step](../../ThreadFit/threadfit_wardrobe/live.py) · [courier](../../ThreadFit/scenes.py) · [materials](../../ThreadFit/threadfit_materials/materials.json) · [fitting](../../ThreadFit/docs/PORT.md) · [layers](../../ThreadFit/docs/LAYERS.md) · [ordered contact](../../ThreadFit/docs/ORDERED.md) · [performance](../../ThreadFit/docs/PERFORMANCE.md)
