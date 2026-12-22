# 给接手 Codex 的执行说明

先从用户需求确定目标。复现实验用干净副本。使用现有模型时先检查坐标、拓扑、材质和场景接口，禁止把例子的角色尺寸写死到项目中。未经授权不要上传、替换原资产、清理旧目录或改变项目全局配置。

## 零上下文启动

1. 在有写权限的独立目录解压，切到含 build.py 的目录。Windows x64，AVX2，Visual Studio 2022 C++ x64 工具、Windows SDK，64 位 Python 3.12 与 NumPy 2.3.5 已测试。先执行 `python -c "import sys,numpy;print(sys.executable,numpy.__version__)"`。WindowsApps 的 python 可能是占位符。可用 py -3.12 或会话自带的 Python 可执行文件。缺 NumPy 时在获准的虚拟环境中安装 requirements.txt。不要在软件安装目录工作。
2. 用同一个解释器依次运行下列命令。运行目录里的 runtime、threadfit_materials、threadfit_wardrobe 必须来自本包，排除指向别的版本的 PYTHONPATH。构建脚本会在子进程内查找本机 VS。需要原生 OpenGL 流传输接口时给 build.py 加 --opengl，依赖 opengl32，普通例子不要求。
   
   ```powershell
   python -B build.py
   python -B -X utf8 check.py ../run01 --bench
   ```

3. build.py 必须生成 runtime/src 下的 ThreadFit、Crowd、Accelerated、Priority 四个 DLL。check.py 的目标目录必须不存在，重跑换 run02。最后应打印 PASS 并生成 report.json。不要把运行中途生成的 OBJ 当作通过。不要用 -O 消除断言。一个进程中不要替换已载入的 DLL。
4. check.py 自动跑九种面料、急停、转向、相对风、多风源、同速抵消、参考面、层间支撑、床被抬起回落、LOD。--bench 追加 50 块独立布面的全精度与分级 CPU 对照，含 CPU 端显示网格准备，不含 GPU、角色动画或游戏帧率。重点检查优先布片坐标差异和 P95。仅对本机、本次运行负责。
5. 每个示例的 Fabric.bytes 为物理资产，Fabric.mesh.bytes 为显示资产，Fabric.json 为网格说明。layer*.obj 是单帧，playback.npz 是测试输出。后两种文件不能作为实时程序输入。只做演示可用 `python -B -X utf8 scenes.py ../demo --case bed --material sheet` 或 --case courier。使用新的输出目录。

## 角色移植先走这一遍

**只要有多件独立服装或后加的外披，先读 [跨实例接触](docs/ORDERED.md)。** 分别创建多个求解器不会自动交换布面。先用 `python -B -X utf8 inspection/run_dress.py ../review01 --blender blender --full` 生成同一输入的正确组和失败组。由内到外提交同一步的接触面，独立核验实际显示结果。贴身区域允许固定，检查它是否仍能支撑外层。遇到参考姿态本身深穿、需要双向推挤、或内外顺序频繁翻转时，先报告限制和定位证据。此包不保证所有层次在任意动作下都不相交。

1. 先看 docs/LAYERS.md 和 docs/CONTACT.md，再看 docs/PORT.md。对相互支撑的两件衣服，用同一接触区的展开坐标调用 threadfit_materials.pattern.link_pattern 或提供等效支撑。每个动作区分原始蒙皮、物理解算和最后一道后处理。保存最差帧，用 inspection/probe_mesh.py 看实际截面。把身体、鞋、内衬、外衫、裙或裤、披风、飘带按实际接触区域列成表，写清谁支撑谁、哪些地方需要滑动和分离。腰封与贴身内衬默认跟随姿态。披风、袖口、裙摆等保留真实布量和独立运动空间。检查叠褶是否有真实折回段。不要改骨架动作来躲开碰撞。
2. 跑下面的基准。只检查自己的资产时把第二条路径换成目标 DRF3。`--require 0 1` 只适用于第 1 层直接依赖第 0 层且预期同时具备两类映射的情况。没有对应关系时给出错误。依赖外部程序的接触组改用动态验收，保留中间数据证明实际发生了接触。

   ```powershell
   python -B inspection/test_pattern.py
   python -B inspection/test_probe.py
   python -B inspection/test_contact.py
   python -B inspection/inspect_fit.py ../run01/courier/Fabric.bytes --require 0 1
   python -B inspection/test_reference.py
   python -B inspection/test_surfaces.py
   python -B inspection/test_retarget.py
   python -B inspection/test_sections.py
   python -B inspection/layers.py ../layers01
   blender -b --factory-startup -t 3 --python-exit-code 1 -P inspection/check_layers.py -- ../layers01 layers.html
   ```

   最后一条用 Blender 5.3.1 的独立 BVH 检查 240 帧和六组接触，生成可旋转的离线对照。按系统情况用 Blender 的实际可执行文件路径。缺少 Blender 时仍运行前面各项，把三角形检查列为待验。
3. 当前身体姿态、蒙皮和局部碰撞体需要由宿主逐步更新。贴合布面用参考模式时传当前点云或经核验的同帧活动距离。普通自由布用胶囊。试图只换体模且沿用旧的碰撞点、直接复用旧版型或只把穿出的网格隐藏，都不能证明接入成功。
4. 分别保存蒙皮后、布料后、所有后处理后的动态网格。覆盖抬腿、弯腰、摆臂、快跑、急停、转身、顶风和多股风。按同一时间轴检查躯干、腿、鞋和每个相邻衣层。用 inspection/contact.py 产出逐对对照，输出失败最多的帧。记录控制点、主显示点与渲染拆点，分别看固定点漂移、局部拉伸、持续穿插、轮廓突跳。移植验收需要新资产的实测。自带小样通过只证明运行环境可用。
5. 先验证原密度，随后按 docs/PERFORMANCE.md 逐片减少物理点。对比同机位同输入的位移、相交、风响应和耗时。运动中不能用暂停或休眠的开销冒充整步。禁止在游戏里逐帧读回 GPU 顶点做离线验收。

## 接新任务

- 服装、披风、窗帘或别人的新角色，读 docs/PORT.md。用不同拓扑、尺寸与动作输入验证。不要把复放原样例当作迁移成功。
- 床单、床被、摊晒，读 docs/BEDDING.md。固定场景物只提供碰撞，静止调度由场景项目决定。
- 裁衣、手持悬布和纸艺读 cut/README.md。近看切口与叠压时，在下刀前打开精细档。用 precision.mjs 和 precision.py 独立检查落布结果。常规服装不用构建裁剪模块。
- Unity 读 docs/UNITY.md。原生 C 接口见 runtime/src/ThreadFit.h。tests 的主入口是 check.py。Python 入口是 threadfit.py。成衣打开与切换见 threadfit_wardrobe/live.py。无需用外部资源或联网查找角色。
- 优先写项目侧适配代码。修改核心后必须复跑 check.py。保留原视觉网格、纹理与骨架。输出报告要列出实际命令、版本、独立输入、可交互或可视结果、碰撞检查范围、已知失败和 CPU 计时口径。不要承诺所有动作零穿模。

## 故障定位

- 找不到 cl.exe 或 Windows.h 时检查 VS x64 工具和 SDK。缺 DLL 先检查构建错误和架构。开发环境 PATH 特别长时用全新的 x64 Native Tools 命令行。
- wind 不动时先检查 pin 的方向、单位、风是否平行布面、控制网格顶点顺序与 reach。角色运动风自动计算，不要重复扣速度。
- 打开报 Invalid data 时确认 profile 与 mesh 来自同次生成，目录没有遗留 DLL。去掉不匹配的旧进程并换工作副本重新构建。
- 面积爆开时查瞬移、NaN、骨骼更新顺序和厘米误作米。贴身穿插先查静置状态与碰撞代理。每步只更新输入，不重复导出布料。

## 局部休眠验收

需要节省静止部件的开销时，先按 [局部休眠](docs/LOCAL_SLEEP.md) 保留关闭状态的基线，再分别验证全动、部分静止、停风、再来风、内层唤醒外层与移动碰撞体。保持网格和输入不变。用 inspection/test_sleep.py 比较位置、位移与统计，再用 inspection/bench_sleep.py 计时。GPU 数据已经在显存时才考虑替换对应布长修正。检查旧的网格是否还在做一遍同样的修正。
