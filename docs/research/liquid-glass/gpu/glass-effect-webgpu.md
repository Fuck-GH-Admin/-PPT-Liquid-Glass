# Glass Effect WebGPU ｜ 叠放与融合、四种镜面截线和可拖动的多实例材质

| 项目 | 校勘基准 |
|---|---|
| 仓库 | [jeantimex/glass-effect-webgpu](https://github.com/jeantimex/glass-effect-webgpu/tree/b237df16b1dba5392a6ec1df9f58e99c91be46d5)，2026-06-05，`b237df16b1dba5392a6ec1df9f58e99c91be46d5` |
| 许可状态 | [README](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/README.md#L125) 标为 MIT，[包清单](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/package.json#L14) 标为 ISC，所查版本根目录未发现单独 LICENSE。两处口径冲突，本篇只记录可独立复算的算法和行为。直接复用代码前需另行核实。 |
| 证据 | 交叉检查 WebGPU 提交顺序、实例打包、片元入口以及按压交互。位移表由独立标量公式复算，未运行原页面。 |

该项目将“几块玻璃各自折射上一层”和“若干轮廓熔成一个表面”做成两条独立渲染路径。两个策略对透明材质、遮挡关系和接缝的影响很容易通过黑白格验证。以下以每帧实际开启的多实例分支为主，使用静态图片输入作为可复现基线。

## 1. 数据从哪里来

[实例默认值](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/webgpu/glass-instance.ts#L66-L114)、[全局默认值](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/webgpu/defaults.ts)、[BasicShapePreset](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/presets/basic-shape.ts)、[resetCirclePresetCircles](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/webgpu/renderer.ts#L639-L692) 代表不同阶段。复刻时应明确用哪一组参数。本文数字以独立新建实例为例。

| 参数 | 实例构造缺省 | 全局构造缺省 | Basic Shape 预设中的配置 |
|---|---:|---:|---:|
| 倒角输入宽度 b、厚度 T | 45、10 | 45、10 | 60、50 |
| 折射率 n、位移倍率 λ | 1.5、1 | 1.5、1 | 1.5、1 |
| 位移上限系数 m | 3 | 0.8 | 0.8 |
| 镜面角、饱和度 | 135°、1.2 | 60°、4 | 60°、4 |
| 投影浓度、柔度、Y 偏移 | 0.25、24、8 | 0.1、30、15 | 0.1、30、15 |
| 色散强度、基数 | 0.2、1 | 0.2、0.4 | 预设未单列 |
| 圆的 size | 0.8 | 0.8 | 0.8 |
| 矩形宽高 | 200×100 | 420×96 | 180×100 |

尤其要检查重置过程。该提交的 reset 根据全局配置组装 baseConfig，未把所有字段转交给实例，例如 surfaceType 和 maxDisplacementScale。后续的 [控件事件](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/glass/control-panel.ts#L357-L361) 会主动写入实例。不要只依据控件的初始文字推断 GPU 缓冲区。

每帧输入为物理画布 W×H，设备像素比 s，左上角为原点，向下为正。实例中心保存为宽高比例，打包时乘 W、H。[圆](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/webgpu/circle-instance.ts#L34-L54) 的半径 `R=0.35 min(W,H) size`。[矩形](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/webgpu/rectangle-instance.ts#L53-L63) 上传前宽高、圆角半径乘 s，size 固定为 1。倒角输入 b、厚度、阴影柔度和偏移在实例写入时保持原值。高光宽度与融合距离在着色器内乘 s。

[每实例写入](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/webgpu/glass-instance.ts#L349-L427) 与 [WGSL 存储结构](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/glass/shaders/glass.wgsl#L116-L218) 对应，每个实例 64 个 float32，最多 8 个，合计 2048 字节。下表为浮点槽序号，从零开始。

| 槽位 | 关键字段 |
|---|---|
| 0…7 | 中心 x/y、size、形状类型、矩形宽高、半径、占位 |
| 8…15 | 截面、b、T、n、放大量、λ、m、占位 |
| 16…23 | 投影强度、柔度、偏移 x/y、模糊量、类型、渐变量、渐变类型 |
| 24…31 | 高光强度、角度弧度、饱和度、类型、染色 RGB、运行时染色不透明度 |
| 32…43 | 图标类型、不透明度、缩放、RGB、两个占位、色散开关、强度、基数、占位 |
| 44…51 | 层号、活动标记、缩放 x/y、按压不透明度、高光厚度、柔度、占位 |
| 52…63 | 填零 |

全局参数另见 [createGlassUniformData](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/webgpu/uniforms.ts)。绑定 0 为全局参数，1 和 2 是背景纹理与采样器，3 和 4 是图标与采样器，5 和 6 保留左右图标，7 为实例区，8 为模糊纹理数组。

## 2. 先决定合成策略

### 策略 0，逐层成像

[renderCirclePresetStack](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/webgpu/renderer.ts#L979-L1108) 从数组前八项取实例，将活动实例放到最后，其余按原索引顺序。活动实例使用交互缩放，其余恢复 (1,1)。每遍全屏绘制一个实例，阶段之间有严格的输入依赖。

```text
src = 原始背景纹理
按既定顺序遍历实例 i
    把 i 写入实例槽 0，当前数量设为 1，策略设为 0
    除最后一项外，dst 取与画布一样大的独立中间纹理
    最后一项的 dst 取显示目标
    将 src 和 i 自己的图标绑定，绘制全屏四顶点，提交
    若尚有下一遍
        从 dst 的第 0 级逐级缩小生成完整 mip 链
        src = dst
恢复活动索引、缩放和交互开关
```

上层可把下层的图标、高光和阴影一起折射。绘制目标和当前背景必须分离。这里有两个细节值得单测。其一，活动项会被置顶，选中顺序可以改画面。其二，这种递归读取依赖 `use_image_bg`。当程序使用内置网格，片元会直接重算网格而绕开绑定的上一步纹理，此时不能假定所有叠放都能保留下层。

### 策略 1，一次融合

[主调度](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/webgpu/renderer.ts#L887-L977) 先同步实例，再绑定同一份背景和全部实例，一次绘制整屏。[距离、阴影和材质归属](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/glass/shaders/glass.wgsl#L883-L1023) 的求解如下。约定 d<0 为形状内部，`C(x)` 为截到 [0,1]，`mix(a,b,t)=a+(b−a)t`，`S(a,b,x)` 为以 `t=C((x−a)/(b−a))` 计算 `t²(3−2t)`。

- 活动实例取 `p=(P−center)/(scaleX,scaleY)`，其他实例取 `p=P−center`。圆的 d 为 |p|−R。矩形令半尺寸 h=(宽,高)/2，`r=min(圆角半径,h.x,h.y)`，`q=abs(p)−h+r`，`d=length(max(q,0))+min(max(q.x,q.y),0)−r`。非等比缩放后该量仍按缩放前的局部距离计。
- 从第一个 d 开始顺序归并。若当前项与前一项层号相同，用 `k=40s`、`h=C(0.5+0.5(d当前−d累计)/k)`，更新为 `mix(d当前,d累计,h)−k h(1−h)`。若层号不同则取 min。着色器判断相邻层号，累计值仍包含此前各层。例如层号 [0,1,1] 处理第三项时，第一项也可能参与平滑。改变输入顺序可能产生不同轮廓。
- 材质从所有原始 d 中取最小者，严格小于才换，平手选最早。内部最深者可能距离中心更远。颜色、厚度、图标和阴影参数不会随 h 连续插值，两块不同颜色的物体即使外轮廓光滑，内部也可能见到分界。主分支用一个图标纹理绑定，单次融合时没有按索引逐项切换图标纹理。
- 令 D=−d累计。策略 0 的 D 用本遍唯一实例的距离。外法线 N 取横纵向各向正方向 1 个物理像素的前向差分后归一化。融合模式对合并后的场取差分。零梯度处原函数直接 normalize，独立实现可增加极小长度保护并标为稳定性改动。

## 3. 内外分支和四种镜面截线

[片元入口](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/glass/shaders/glass.wgsl#L1178-L1290) 与 [截线和折射函数](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/glass/shaders/glass.wgsl#L226-L291) 是本节依据。

D<0 时输出背景加阴影。对每个自身 d>0 的实例，取偏移后 `dₛ=dᵢ(P−offset)`，柔度 `B=max(shadowBlur,1)`，该项阴影为 `opacity×S(B,−B/2,dₛ)`，最终取最大值，乘黑色混入背景。若目标语言不接受反向 smoothstep，按上文 t 的明确定义计算。内部走独立分支，不重复叠加这次的阴影。

D≥0 时先处理放大。参考长度 L 为圆的 R 或矩形短边的一半。放大量 M 默认 0，|M|<0.001 时 Pₘ=P，否则 `Pₘ=P−(P−center)M/L`。实际倒角深度 B 和折射位移尺度 a 分别取下表值。

| 形状 | B | a |
|---|---:|---:|
| 圆 | bL/110 | L/110 |
| 矩形 | min(b,L) | 1 |

当 D≥B，直接对 Pₘ 使用下节的背景采样、染色与图标，渐变参数 x=1，跳过折射和镜面反射。仅在 0≤D<B 时取 `x=D/B`。角部或小圆 B 与输入 b 可能不同，截线实际高度计算仍用 b。

定义 `F(x)=√(1−(1−x)²)`，`Q(x)=(1−(1−x)⁴)^(1/4)`，`w=x³(10−15x+6x²)`。四种无量纲高度为

| 类型编号 | H(x) |
|---|---|
| 0 凸圆 | F(x) |
| 1 凸超椭圆 | Q(x) |
| 2 凹面 | 1−F(x) |
| 3 卷边 | (1−w)Q(2x)+w(1.1−F(x)) |

类型 3 的 2x 可达 2，勿把 Q 的输入提前截到 1。为避免负底数 pow 的后端差异，可用两次平方计算四次幂。斜率以数值差分获得，随后做二维截面上的折射，独立于平面方向 N。

```text
x₀ = max(x−0.001,0)    x₁ = min(x+0.001,1)
g = (H(x₁)−H(x₀))/max(x₁−x₀,1e−6)
(nx,ny) = (−g,−1)/√(g²+1)
η = 1/n
k = 1−η²(1−ny²)
若 k < 0，令原始位移为 0
否则
    f = η ny + √k
    (u,v) = (−f nx, η−f ny)
    若 |v| < 0.001，令原始位移为 0
    否则 原始位移 = (u/v) × (H(x)b + T)
δ = min(原始位移 × λ × 0.5 × a, B × m)
```

这里的 min 只限制正位移。若对凹面也套对称上下限，会改变边缘外扩幅度。色散开启时 `z=强度×基数`，红、绿、蓝采样位置依次为 `Pₘ−Nδ(1−z)`、`Pₘ−Nδ`、`Pₘ−Nδ(1+z)`。关闭后三个通道共用中间位置。输出 alpha 固定为 1，轮廓内外直接分支。

## 4. 模糊和叠色的实际调用链

[背景纹理创建](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/webgpu/texture-loader.ts#L44-L58)、[逐级缩小](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/webgpu/texture-loader.ts#L85-L158)、[取样函数](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/glass/shaders/glass.wgsl#L370-L440) 和 [渐变模糊与网格](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/glass/shaders/glass.wgsl#L750-L815) 可用于复核。

1. 图片使用 rgba8unorm，级数为 `floor(log₂(max(宽,高)))+1`，每一级在上一级上双线性采样生成。画布与图片宽高比为 A、B。先将样本位置除以 W、H。若 A>B，仅将 y 相对 0.5 的距离乘 B/A，反之将 x 的距离乘 A/B。超出图片夹取边缘，层内与跨层均线性过滤。
2. 渐变模式 0 的权重 r=1−x。模式 1 用像素到中心的 Y 差和半高 H₀，取 `y=C((P.y−center.y+H₀)/(2H₀))`，`r=max(1−S(0,0.18,y), S(0.82,1,y))`。H₀ 为圆半径或矩形半高，使用未折射的原位置。目标模糊值为 `q=基础量+50×渐变量×r`，两项默认均为 0。
3. 图片分支把 level 0 和 LOD=0.1q 的背景按全局 blurOpacity 混合，默认 1。虽然另有半径 0、8、16、32、64 的五层模糊纹理生成器，实际调用的 sample_image_gaussian 用的是 mip 层。依函数名实现为高斯卷积会产生明显差别。
4. 可选程序化网格先用 `t=C((P.x/W+P.y/H)/2)` 沿对角线把灰度 0.78、0.70、0.76 在 t=0、0.5、1 分段线性插值，按 `min(1,0.01q)` 混向三者均值。两轴坐标分别减 `时间秒×40+gridOffset` 后除 105 并向下取整，和为偶数取 0.78，奇数取 0.71。按 0.92 混入格子灰度，再乘整体亮度。原函数计算的 grid_line 没有进入最终颜色。

[染色](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/glass/shaders/glass.wgsl#L293-L336) 使用亮度向量 (0.299,0.587,0.114)。染色 t 默认白，强度 α 默认 0。若染色亮度<0.5，主题色 h=C(0.9V−0.3)，否则 h=C(1.03V+0.2)，V 为背景采样。应用两次混合 `V=mix(mix(V,h,α),t,α)`。

[图标](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/glass/shaders/glass.wgsl#L627-L645) 默认关闭。开启时按 `图标UV=(P−中心)/(2L×图标缩放)+0.5` 读取 0 级，出界跳过。取 RGBA 四分量的最大值乘图标不透明度，按此权重混入指定图标色。图标相对原始像素贴附，不随当前层折射走。

[镜面反射](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/glass/shaders/glass.wgsl#L446-L499) 只在倒角段最后执行。方向 `p=|dot((N.x,−N.y),(cosφ,sinφ))|`，收窄量 `t=0.08+0.92p²`，宽度 `w=max(厚度×t,0.001)s`，柔边 `f=max(柔度×t,0)s`。厚度与柔度默认均为 2。超过 w+f 强度 I 为零，否则

```text
u = C(D/w)
I = (p × √(1−(1−u)²) × (1−S(w,w+f,D)))²
```

两种镜面类型使用相同强度公式。类型 0 先由亮度 Y 得到增饱和色 `Y+(V−Y)×饱和度`，按 I 混回原色。类型 1 略过此步。最后均按 `I×0.8` 混入白色。柔度为零时原公式 smoothstep 两端相同，移植应明确取硬截止。精确轮廓 D=0 时 I=0，高光峰向内偏移一个 w。

## 5. 拖动时的形变

[指针事件](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/glass/interaction.ts#L98-L175)、[更新目标并写回](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/glass/render-loop.ts#L27-L117)、[弹簧积分器](https://github.com/jeantimex/glass-effect-webgpu/blob/b237df16b1dba5392a6ec1df9f58e99c91be46d5/src/glass/springs.ts#L30-L81)。令液态开关开启，按压、拖动、释放系数和速度倍率均为 1。

- 按下时，把液态弹簧 ℓ 的值提至至少 0.72，速度加 2.6。释放时提至至少 0.58，速度减 3 并把指针速度清零。该弹簧始终向 0 恢复，刚度 300、阻尼 13。
- 移动事件测 CSS 像素差除以 `max(事件间隔秒,1/120)`。每帧 Δt 至多 0.05 秒，速度乘 `exp(−Δt×频率)`，拖动频率 5.5，松开后 12。令 `aᵢ=min(0.00016|vᵢ|,0.24)`。两轴形变目标为 `1+0.12ℓ+aₓ−0.45aᵧ`、`1−0.08ℓ+aᵧ−0.45aₓ`，刚度 300、阻尼 15。
- 所有弹簧分步积分，每步 h≤1/120 秒，速度倍率为 ω。先做 `v+=h[K(target−x)ω²−c v ω]`，再做 `x+=hv`。按压时染色透明度的目标切到 pressedGlassBgOpacity，平时回到普通值，刚度 800、阻尼 50。
- 每帧 applySpringValues 明确开启实例模式，写回变形和活动实例的运行时染色透明度。部分全局弹簧虽计算了目标，例如折射倍率和高光强度，回写时仍用用户参数。多实例片元又直接读取实例属性。复刻时需沿最终数据流核查哪些变化真正生效。

## 6. 最小可证伪用例

令矩形 b=45、T=10、L≥45、λ=1、m=3、n=1.5。下表为已含 0.5 倍率的 δ，单位为物理像素。按实数计算四次幂和一阶数值差分，单精度着色器在端点附近可能略有偏差。

| x | 凸圆 | 凸超椭圆 | 凹面 | 卷边 |
|---:|---:|---:|---:|---:|
| 0 | 5.34708 | 5.54570 | −29.40896 | 5.55272 |
| 0.25 | 6.68745 | 4.60747 | −4.24396 | −3.85701 |
| 0.50 | 4.55086 | 1.18466 | −1.48955 | −8.67504 |
| 0.75 | 2.28853 | 0.14353 | −0.48824 | −3.40227 |

当 z=0.2，凸圆 x=0.5 的三色位移约为 3.64069、4.55086、5.46103。若把 n 改为 1，四种曲线都应回到零位移。高光对齐 p=1、s=1 时，D=0、2、3、4 对应强度 0、1、0.25、0。

另取两个同层圆，各自距中点的有符号距离为 +8，s=1，融合后中点 d=8−10=−2，会出现液桥。改为异层，应仍为 +8。再把两圆分别设成红、蓝高不透明度，沿中垂线两边比较最近实例的切换，检验几何与材质归属是否独立。改为叠放并使用照片或标线图，切换活动实例后观察最终哪一层图标被上层折射。这几项同时能识别错误的层间纹理复用、平滑权重和色散方向。

---

[返回调研目录](../README.md)
