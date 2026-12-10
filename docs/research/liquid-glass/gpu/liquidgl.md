# liquidGL v3 ｜ 快照、透镜堆叠与增量绘制

这个库的代表性在于它能把一个文档快照、若干有顺序的透镜和动态内容组合起来。最有辨识度的两处细节是陡峭的十次幂边缘曲线，以及上层透镜能够折射已经画好的下层。这里以 v3 的 WebGPU 分支为主，另有 WebGL 着色器可作对照。

| 证据 | 快照位置 |
|---|---|
| 版本 | [naughtyduk/liquidGL](https://github.com/naughtyduk/liquidGL/tree/88f681ab7035fd55b04f63edff1841e32c4199e9)，2026-10-01，`88f681ab7035fd55b04f63edff1841e32c4199e9`，[包版本 3.0.0](https://github.com/naughtyduk/liquidGL/blob/88f681ab7035fd55b04f63edff1841e32c4199e9/package/package.json) |
| 快照 | [NaughtyDOM 的测量与绘制](https://github.com/naughtyduk/liquidGL/blob/88f681ab7035fd55b04f63edff1841e32c4199e9/scripts/liquidGL.js#L1938-L2219)、[captureSnapshot](https://github.com/naughtyduk/liquidGL/blob/88f681ab7035fd55b04f63edff1841e32c4199e9/scripts/liquidGL.js#L5713-L5825) |
| 绘制调度 | [render、_needsFrame、_renderFrame](https://github.com/naughtyduk/liquidGL/blob/88f681ab7035fd55b04f63edff1841e32c4199e9/scripts/liquidGL.js#L6085-L6417)、[交互与透镜范围](https://github.com/naughtyduk/liquidGL/blob/88f681ab7035fd55b04f63edff1841e32c4199e9/scripts/liquidGL.js#L6478-L6795) |
| 光学 | [WGSL](https://github.com/naughtyduk/liquidGL/blob/88f681ab7035fd55b04f63edff1841e32c4199e9/scripts/liquidGL.js#L3732-L3934)、[WebGL](https://github.com/naughtyduk/liquidGL/blob/88f681ab7035fd55b04f63edff1841e32c4199e9/scripts/liquidGL.js#L2998-L3175)、[阴影缓存](https://github.com/naughtyduk/liquidGL/blob/88f681ab7035fd55b04f63edff1841e32c4199e9/scripts/liquidGL.js#L2267-L2532) |
| 数据装配 | [WebGPU endFrame](https://github.com/naughtyduk/liquidGL/blob/88f681ab7035fd55b04f63edff1841e32c4199e9/scripts/liquidGL.js#L4899-L5110)、[半径](https://github.com/naughtyduk/liquidGL/blob/88f681ab7035fd55b04f63edff1841e32c4199e9/scripts/liquidGL.js#L7990-L8004)、[默认参数](https://github.com/naughtyduk/liquidGL/blob/88f681ab7035fd55b04f63edff1841e32c4199e9/scripts/liquidGL.js#L8706-L8733) |
| 许可 | [LICENSE](https://github.com/naughtyduk/liquidGL/blob/88f681ab7035fd55b04f63edff1841e32c4199e9/LICENSE) 明确把 MIT 用于 scripts 与 package 内的源代码，演示音频、字体等 assets 被排除。复现测试可自制底图。 |

## 1. 主流程与可独立运行的输入

最小实验使用一张带刻度的 1600 × 900 图片，设置快照倍率 1、屏幕倍率 1，放置两个局部相交的圆角矩形，分别为 (300,240,420,120,r=52) 和 (580,314,330,140,r=60)。这些数字是本篇校准场景。先关闭自动高光和淡入，再比较有无下层纹理的结果。

默认目标选择器为 .liquidGL，快照目标为 body。auto 按 WebGPU、WebGL2、WebGL、experimental-webgl 顺序尝试。显式指定 webgpu 时只尝试该路径。默认参数如下。

| 功能 | 默认值 | 单位 |
|---|---|---|
| resolution | 2 | 每 CSS 像素的快照像素数，初始化限制到 [0.1,3] |
| refraction / bevelDepth | 0.01 / 0.08 | **整张快照的 UV 位移** |
| bevelWidth | 0.15 | 相对透镜短边 |
| aberration / frost | 0 / 0 | 色散为位移倍率，磨砂半径为 frost × 4 纹素 |
| magnify / tint | 1 / 关闭 | 倍率截到 [0.001,3]，染色关闭时 (1,1,1,0) |
| specular / shadow / reveal | 开 / 开 / fade | 高光随秒数变化 |
| tilt / tiltFactor / tiltEase | 关 / 5 / 400 | 着色器接收角度，过渡以毫秒计 |
| interaction | none | fluid 时强度 0.5、半径 0.35、黏度 0.65 |

### 快照与去反馈

以快照目标的 scrollWidth、scrollHeight 为整幅文档尺寸 F。令最大纹理边长为 T，后端未报告时用 8192。实际光栅倍率取 min(resolution,T/F.x,T/F.y)，检查面积不超 T²。源码给坐标倍率另设 0.1 下限，超长页面若倍率低于 0.1 应重点检查映射偏差。

NaughtyDOM 先测量节点、变换、裁剪栈、文本区段与图像资源，按层叠顺序生成绘制命令，再栅格化到离屏画布。排除所有透镜、其独立阴影和交给内容层处理的根节点，同时排除渲染画布与带 data-liquid-ignore 的子树。整页根背景若透明，按 RGBA 与白底预合成。快照开始记录世代号，异步完成后若对象销毁或世代已变就丢弃。重建核心时可直接给定一张排除了所有玻璃的 RGBA 底图，省去 DOM 光栅器。

```text
snapshot = 底图像素
按渲染器层级排序，层级相同则按首次登记顺序
对每个可见渲染器
    计算状态签名及需要采样的场景范围
    若无变化且无活动动画，复用其上次输出
    否则在透明画布上载入更低渲染器的合成结果与内容层
    按自身透镜的 zIndex、登记顺序逐个绘制
        绘制置于透镜下的独立内容
        把可能采到的下层区域复制到只读纹理
        用 snapshot 和只读纹理求当前透镜
        绘制应保持清晰的上层内容
    发布输出并递增版本号
```

只读纹理与当前写入目标分开，避免读取尚在写入的像素。下层是预乘 alpha 颜色 L，底图为 B。对每个待采样的底图坐标 u，先求屏幕坐标 q = stackMapping.xy + u × stackMapping.zw。当 q 落在有效复制区域且区域宽度大于零时返回 L(q) + B(u) × (1 − L(q).a)，否则返回 B(u)。此处运算包括 alpha 分量。层叠作用发生在**每个采样点**，因而下层边缘也会被上层折射。

## 2. 三套坐标与边缘公式

屏幕 DPR 取 s = min(2,devicePixelRatio)，快照倍率记作 f，快照像素尺寸记作 Tsize。输入矩形 R 为 CSS 的左、上、宽、高。绘制视口对左右端点分别取整，记录未取整起点相对视口起点的残差 subpixel。WebGPU 片元插值 UV 的 y 在透镜局部向上。若不做视口扩张、裁剪和过扫描，局部残差可设零。

```text
box = R.size × s
lensUV = (插值UV × 实际绘制视口像素尺寸 − subpixel) / box
P0 = (lensUV − 0.5) × box
bounds.xy = (R.origin − 快照目标左上) × f / Tsize
bounds.zw = R.size × f / Tsize
stackMapping.xy = (快照目标左上 − 画布左上) × s / 画布像素尺寸
stackMapping.zw = Tsize / f × s / 画布像素尺寸
```

半径 r 取 CSS 左上圆角值的第一项，百分数相对短边，截到短边的一半，最后乘 s。令 P 为经交互扭曲后的局部点，默认 P = P0。b = box/2。S(a,b,x) 表示把 t = (x−a)/(b−a) 截到 [0,1] 后计算 t²(3−2t)。

```text
m = max(abs(P) − b + r, 0)
d = length(m) − r
coverage = 1 − S(−0.5,0.5,d)
edge = 1 − S(0, bevelWidth × min(box), −d)
A = refraction × edge + bevelDepth × edge^10
centerWeight = S(0.15,0.45,length(P)/box.y)
```

这个距离的中心区恒为 −r，缺少完整圆角矩形 SDF 的内部项。r 小于倒角宽度时中心区仍可能有残留位移。特别是 r = 0 时，整个矩形内部 d = 0，按该版本公式覆盖率只有 0.5。对零圆角做修正会改变基准图，应单独记录。bevelWidth 需保持正值以避免相同端点。

先设 n 为 normalize(P/box.y + (10⁻⁶,10⁻⁶))。若 length(m)>0，令 w = S(0,max(r/2,1),min(m.x,m.y))。w>0 时将 n 与 sign(P) × normalize(m) 按 w 插值并重新归一化，零坐标的符号按正处理。直边主要沿中心放射，双轴都进入圆角时才过渡到圆角法向。

```text
offset = n × A × centerWeight
tilt = 0.05 × (tan(tiltY × π/180), −tan(tiltX × π/180))
uv0 = (lensUV − 0.5) / magnify + 0.5
mapped = bounds.xy + (uv0.x, 1−uv0.y) × bounds.zw
candidate = mapped + offset − tilt
outside = max(−candidate.x, candidate.x−1, −candidate.y, candidate.y−1)
sampleUV = mix(mapped, candidate, 1−S(0,0.01,outside))
```

映射到底图时 y 翻转一次，offset 仍按源码的局部方向直接相加。offset 没有乘 bounds.zw。同一块透镜放在更宽的快照上，水平方向的像素位移会更大。越界 1% 以上恢复未折射坐标，接近边界则连续插值。余下采样点采用线性过滤和夹边。

## 3. 清晰、磨砂、色散与高光

δ = offset × aberration，使用淡化前的 offset，不含倾斜。正常底图纹素大小为 1/Tsize。有独立前置内容层时，源码把传入分辨率再乘 s/f。以下 read 均使用上一节的堆叠采样。

- frost ≤ 0 时，平均中心、上下左右各一纹素共 5 个 RGBA 值。若色散大于零，R 用 read(sampleUV − δ).r 覆盖，B 用 read(sampleUV + δ).b 覆盖，G 和 alpha 仍保留五点平均。
- frost > 0 时，用 16 个圆盘样本。令 H(z) = fract(sin(dot(z,(12.9898,78.233))) × 43758.5453123)。i 从 0 到 15，角度为 6.283185 H(插值UV+i)，半径为 4 frost × sqrt(H(插值UV−i))。沿该方向加半径个纹素，每一点分别按 −δ、0、+δ 取 R、GA、B。色散关闭时每点只需一次读取。最后平均。不同 GPU 的 sin 精度可能使噪点分布有别。
- 若折射结果 alpha < 0.1，整色退回 read(mapped)。染色采用 rgb × ((1−tint.a) + tint.a × tint.rgb)，保留 alpha。
- 用变形后的面板坐标 (P+b)/box 求两个高光中心的距离。两个中心分别为 0.5 + 0.6 × (sin(0.2t),cos(0.3t)) 和 0.5 + 0.6 × (sin(−0.4t+1.5),cos(0.25t−0.5))。加到三通道的能量为 0.1 × (1−S(0,0.4,d₁)) + 0.08 × (1−S(0,0.5,d₂))。这里用递增端点表达源码反向 smoothstep 的意图，复现时可规避逆序端点的可移植性问题。
- 淡入模式把 RGBA 同乘进度。最终 RGB 乘 coverage，alpha 为输入 alpha × coverage + 外阴影 alpha。用 ONE、ONE_MINUS_SRC_ALPHA 合成。默认普通阴影由 CSS 画下移 10、模糊 30、强度 0.1 的黑影，加 0.5 像素强度 0.05 的外描边。

## 4. 局部交互与动态失效

fluid 模式记录主指针的速度 v，只有同一指针相邻事件间隔在 (0,100) 毫秒内才计算，单位为 CSS 像素每毫秒。指针在圆角矩形内时，用归一化坐标跟踪其中心。设 η 为黏度、dt 为两次更新的毫秒差。

```text
follow = 1 − exp(−dt/(25+180η))
settle = 1 − exp(−dt/(80+620η))
amount = min(短边×0.12, |v|×45) × 强度 × exp(−事件距今毫秒数/70)
目标推移 = normalize(v) × amount / R.size
```

无速度或离开轮廓时目标推移归零。推移幅度增加时按 follow 插值，收回按 settle 插值。长度小于 10⁻⁵ 时归零。中心按 follow 更新，首次进入且上一帧推移很小时直接定位。把中心和推移都转换回局部像素，注意 y 反号。以推移中心为 c，推移向量为 V，局部变换为 P = P0 − V × (1−S(0,interactionRadius × min(box),|P0−c|))。重新在 P0 的 x、y 两侧各偏移 0.5 个物理像素，通过变形后的距离差求梯度。若梯度长度超过 10⁻⁴，按 min(|P−P0|,1) 把原方向混向归一化梯度，再次归一化。

流动阴影使用半 CSS 分辨率的轮廓图，留白 ceil(短边 × 0.6) + 60。画轮廓后水平、竖直各取 −15 到 15 的归一化高斯权重 exp(−i²/50)，下移 10 CSS 像素，采红通道乘 0.1 × (1−coverage) 并淡入。绘制范围同步外扩，避免拖出原框的边缘被剪掉。

状态签名包含视口、滚动、DPR、场景中所有透镜的几何与交互量、自身材质、下层版本及相关视频帧。签名不同或动画活跃才重绘。默认 specular 为真，透镜可见时会持续绘制。若要测静止缓存，先关高光。视频相关性采用扩大后的采样框。以 x 为例，CSS 半宽为

```text
w/(2 magnify) + max(1,4 frost)/min(f,s)
+ ((|refraction|+|bevelDepth|)(1+|aberration|) + 0.05|tan(tiltY)|) × Tsize.x/f
+ max(预计流动距离,当前横向推移距离)/magnify
```

预计流动距离为短边 × 0.12 × 强度，未启用时为零。y 轴对称处理并使用 tiltX。下层纹理复制同样依据采样范围，额外留一像素，并与已绘透镜总包围框及画布求交。只用玻璃可见矩形检测相交会漏掉边缘外侧的依赖。

## 5. 核验与边界

默认参数下独立重算 edge = 0、0.5、1 时 A 为 0、0.005078125、0.09。若 n 沿 x 且中心系数为 1，快照宽 1600 像素，对应 0、8.125、144 像素。若半径 52，短边 120，取直边内移 9 像素，倒角宽为 18，正好复现中间一项。候选 u = 1.005 且另一轴合法时，越界权重等于 0.5。若下层预乘颜色 (0.25,0,0,0.5) 叠在不透明蓝色上，read 应得到 (0.25,0,0.5,1)。

证据为固定版本静态源码和标量核算，未实测各浏览器。这里复现透镜着色、分层取样和更新调度。网页布局复刻、字体排版、视频解码与独立内容镜像依赖浏览器环境，不能根据这些公式保证任意 DOM 截图都与浏览器排版逐像素一致。

---

[返回调研目录](../README.md)
