# Codex 服装迁移合同

两个独立实例或外接变形器共用同一体模时，增加 [逐层接触与对照组验收](ORDERED.md)。明确职责并留一份失败记录。

先看 [多层穿衣与接触检查](CONTACT.md)。区分服装本身的初始合身度、运行时的控制网格接触和最终可见面的检查。每次换人物或改变裁片时复测。

## 一件衣服一次的工作

取新角色的局部坐标与静止穿衣姿势。使用米、秒、右手 Z 向上。把衣服分为固定部位、与骨骼共同变形的部位、自由活动的布面。不要让求解器自动猜缝线、材质或厚度。每一片布提供以下数据。

- control 为连续的 H×W×3 网格，至少 3×3。H 从固定边往下，W 沿横向。在肩、腰或绳结指定 pin，0 固定，1 自由，中间值过渡。reach 控制相对基础姿势允许的位移，单位米。closed=True 连接筒形首末列，最后一列不能重复。纯布面用闭合或开口规则网格即可。
- planes 形如 H×W×4。每个点给局部单位外法线和允许向内移动的余量。零法线停用。两个叠放的布片分别建网格，外层 parent 填先前的内层序号，links 把外层控制点映射到内层主显示点，-1 跳过。余量为初始距离减去保留厚度。这个模型在局部法线方向上传递内层位移。大翻折或自由切向滑移超出原映射时需要重新评估对应关系。不能替代任意曲面之间的连续三角形检测。
- 有贴图和装饰的高密网格不用拆掉。threadfit_materials.compile_panel 支持 bind、triangles、uv、driver 及 texture_uv。uv 是展开后对应控制网的材料坐标，范围 [0,1]。texture_uv 可保留原贴图坐标。有重叠 UV 岛时禁止直接用贴图 UV 当材料坐标。多片先按材料分片，再在 codec 中组装。内层在前。特殊开襟的进风口使用 adapter.py 的 inlets，额外限伸见 threadfit_wardrobe/cook.py。
- 面料可选 gauze、silk、cotton、linen、denim、winter、sheet、quilt、comforter。参数是游戏近似值。换材质后重新生成物理资产，拓扑没变时可沿用屏幕网格映射。模型没有从任意 FBX 自动生成版型的能力。

## 无样例依赖的最小接入

将下面片段保存在包根目录的新脚本中。它执行一次烹制和 180 个实时步。文件名和输出目录可改。自有网格就替换 x 和 pin。

```python
import numpy as np
from threadfit import Panel, compile_outfit, Cloth
r,c=np.mgrid[:24,:17]
x=np.stack([.026*(c-8),.17+.005*r,1.5-.03*r],axis=-1)
pin=np.ones(r.shape);pin[0]=0
files=compile_outfit('../trial01',[Panel(x,pin,'cotton')])
with Cloth(*files) as item:
    for frame in range(180):
        v=item.step(root=(0,-2 if frame<95 else 0,0),air=(.6,0,0))[0]
        assert np.isfinite(v).all()
    result=v.copy()
```

## 每步更新

1. 固定物理步长 1/60 s。骨骼更新后提供 poses={层号: 当前局部蒙皮位置}，数组大小等于该层 bind 数量。移动挂点时基础面也要连续随动。保持固定点与原骨架同坐标，禁止把上一帧解算过的位置当作下帧基础面。移动接触面用 planes={层号: N×4} 随 poses 同时提交。人体可使用每帧更新的 capsules，每个胶囊为 [ax,ay,az,ra,bx,by,bz,rb]，局部空间，至多 64 个。
2. 位置差乘以步频得到世界根速度 root，rotation 为局部到世界的正交 3×3 矩阵。也可调用 step_at(previous_position, position, rotation=R, ...)。相邻旋转自动计算角速度。显式 angular 则传局部 rad/s，pivot 是局部旋转中心。连续换向、急停都要保留历史。瞬移调用 discontinuity()，姿势跳变调用 reset()。
3. air 为世界速度。多股风时省略 air，改传 streams，每股 [vx,vy,vz,gx,gy,gz,bias]。前三个世界分量，后三个梯度跟随局部衣服。局部权重 smoothstep(0,1,dot(g,x)+bias)。均匀风最后四项 [0,0,0,1]，最多 4 股，每股不超过 18 m/s。惯性和迎风可独立切换。惯性初值 .45 和 .40，见 Cloth.inertia。基础姿势自带静态垂坠，额外重力需显式 force。
4. step 返回各层实际位置的原生视图。下一步会覆盖，close 会失效，留档必须 .copy()。有 UV 拆点和刚性件时按 ThreadFit.h 的 fit_draw_read 取实际发布的网格。信任边界为自己生成的二进制。不要加载来历不明的原生库或二进制资产。
5. 新动作通常只提供姿态。已有局部布面轨迹时创建后、第一帧前可启用 reference_mode()，再 reference_body(points) 和 step(poses=...)，仅追加扰动。已经计算的力不要再叠加。自定义动作演示没有读取轨迹文件。

## 性能与验证

维护每个实例的句柄。默认 Cloth 使用加速版。批量调度使用 Crowd、View 和 DistanceQueue。Crowd 的速度、角速度、风均为各自的局部系，转入一次即可。相机分级示例看 portable_panel.py 和 check.py 的 crowd_test。priority 指定近景主角。显示映射需为每层生成，近景直接用完整网格，远景只读取被 mask 选中的输出。保留高低档共同生效的过渡帧。输出坐标表只在全精度路径完整。可选 optional/Fast.cpp 为原生 OpenGL 上传和绘制辅助，使用方负责上下文与着色器，无需为普通 Unity 接入构建。

验收要核对独立资产与输入，不能只看例子播放。最低检查包括有限值、固定点漂移、经纬相对伸长、动态碰撞距离与层间最小间距、静风与强风、急停和转向对照。逐点检查不能排除三角形间或两帧之间的穿透。报告中写明测量方式。
