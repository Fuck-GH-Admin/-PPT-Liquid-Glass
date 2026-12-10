# Liquid Glass Studio ｜ 连续圆角、液态融合与沿轮廓分布的明暗边

| 项目 | 校勘基准 |
|---|---|
| 仓库 | [iyinchao/liquid-glass-studio](https://github.com/iyinchao/liquid-glass-studio/tree/36e8ef2e512886605c488ad760f1899b909b64ee)，2026-11-22，`36e8ef2e512886605c488ad760f1899b909b64ee` |
| 许可 | [MIT](https://github.com/iyinchao/liquid-glass-studio/blob/36e8ef2e512886605c488ad760f1899b909b64ee/LICENSE) |
| 范围 | WebGPU 最终画面。上游另有 WebGL 调试步骤。这里以 WGSL 的实际采样和混色为准。 |
| 证据 | 逐段检查 TypeScript 的几何构造、缓冲布局和 WGSL 四个通道。下文数值为独立公式复算，未在显卡实测。 |

本项目最有价值的细节是同一边缘的两种描述。第一种是有符号距离场，负责内外、折射方向和融合。第二种是按局部弧长编号的折线，负责控制暗边沿轮廓覆盖多少。通过两者，可以让长直边上的亮暗连续变化，两个物体相遇时也能保留融合颈部的柔和过渡。

## 1. 输入、单位和通道

对照 [控件默认值](https://github.com/iyinchao/liquid-glass-studio/blob/36e8ef2e512886605c488ad760f1899b909b64ee/src/Controls.tsx#L90-L316)、[每帧参数](https://github.com/iyinchao/liquid-glass-studio/blob/36e8ef2e512886605c488ad760f1899b909b64ee/src/App.tsx#L631-L723)、[渲染入口](https://github.com/iyinchao/liquid-glass-studio/blob/36e8ef2e512886605c488ad760f1899b909b64ee/src/App.tsx#L398-L411)、[GPU 资源及缓冲布局](https://github.com/iyinchao/liquid-glass-studio/blob/36e8ef2e512886605c488ad760f1899b909b64ee/src/utils/GPUUtils.ts#L444-L579)。以下 `C(x)` 表示截到 0…1，`mix(a,b,t)=a+(b−a)t` 默认不截断权重，`S(a,b,x)` 为 smoothstep，令 `q=C((x−a)/(b−a))` 后返回 `q²(3−2q)`。

- 物理像素宽高为 W、H，设备像素比为 s。像素中心的插值 UV 从左上角向右、向下，几何坐标 P 取 `(frag.x,H−frag.y)`，向上为正。几何位置差统一除以 H 后算距离。距离 d 为负时处在玻璃内，向内的 CSS 像素数为 `D=−dH/s`。
- 中心圆默认开启，半径 100 CSS px，`d₁=(|P−(W,H)/2|−100s)/H`。关闭时取 1。矩形中心 M 取弹簧输出的物理坐标，静帧可直接指定。宽高各 200 CSS px，运动时各自乘 `1+|本轴弹簧速度|×10/100`，速度按相邻位置变化除以毫秒间隔。圆角半径取短边一半的 50%，平滑度为 1。按上述逻辑算出 CSS 尺寸再乘 s/H。
- 半精度浮点 RGBA 作为中间结果。图片以 rgba8unorm 上传，默认不在采样时做 sRGB 解码。采样采用双线性、边界夹取、LOD 0。若复刻其缓冲布局，折射距离在字节 156，轮廓点数为偏移 180 的有符号整数，两组圆角参数在 192 和 208，224 起为 128 组 vec4f，总计 2272 字节。
- 通道顺序为背景与阴影、纵向高斯、横向高斯、最终材质。最后一遍需要同时保留第一遍的清晰背景 B 和第三遍的模糊背景 U，输出已带背景，alpha 为 1。

## 2. 连续圆角的构造

[CPU 端 buildSmoothCorners 与 smoothQuarter](https://github.com/iyinchao/liquid-glass-studio/blob/36e8ef2e512886605c488ad760f1899b909b64ee/src/utils/smoothShapeUtils.ts) 和 [着色器 continuousRoundedRectSDF](https://github.com/iyinchao/liquid-glass-studio/blob/36e8ef2e512886605c488ad760f1899b909b64ee/src/shaders-wgsl/lib/sdf.wgsl#L68-L117) 共同决定形状。以下公式先在 CSS 像素中构造，记矩形半宽、半高为 a、b，半径 r 限在 0…min(a,b)。对第一象限求解即可，另三象限按绝对值对称。

横纵两个轴分别计算过渡参数。半轴长度为 A 时，从最大角 `θ=π×平滑度/4` 开始，算出单位半径下的四元组。

```text
δ = 2 sin²(θ/2)
c = δ / tan θ
u = 3δ² / (2 sin³ θ)
e = 3u + c − sin θ
K = (u,c,δ,e)
T(t) = (u(6t − 3t²) + c t³, δ t³)      0 ≤ t ≤ 1
```

当 θ 小于 0.0001 弧度时四项都为零。若 e 超过 `max(A/r−1,0)`，在零与最大角之间二分 32 次取仍能装下的最大角。横纵轴得到的角度可以不同。设 `x₀=max(0,a−r(1+eₓ))`，`y₀=max(0,b−r(1+eᵧ))`。沿右边中点逆时针走到上边中点的路径如下。

| 区段 | 位置 |
|---|---|
| 右侧直线 | 从 (a,0) 到 (a,y₀) |
| 右侧过渡 | 令 (X,Y)=Tᵧ(t)，t 从 0 到 1，位置 (a−rY,y₀+rX) |
| 剩余圆弧 | 圆心 (a−r,b−r)，半径 r，极角 θᵧ 到 π/2−θₓ |
| 上侧过渡 | 令 (X,Y)=Tₓ(t)，t 从 1 回 0，位置 (x₀+rX,b−rY) |
| 上侧直线 | (x₀,b) 到 (0,b) |

smoothing 为零时，曲线简化为两条直线接普通圆角。半径为零时直接使用矩形。曲线起点曲率为零，终点曲率为 1/r，在大圆角和反光很强的情况下可以避免直线转圆弧瞬间跳变。

### 最近距离与内外符号

在片元中取 `p=abs((P−M)/H)`，半尺寸、r 和直线长度也转成同一单位。半径低于 1e−7 时令 `v=p−halfSize`，返回 `min(max(v.x,v.y),0)+length(max(v,0))`。否则以 r 为单位缩放。逐段保留距离平方最小的候选以及其外向投影，投影小于零时取负，末尾开根乘 r 还原。

- 直线投影限制在线段内，外法向分别为 (1,0)、(0,1)。圆弧取径向最近点，方向超出角度区间时截到端点。圆心本身取靠右侧的端点。外法向为候选点相对圆心的方向。
- 上方过渡在除以 r 之前使用查询点 `q=((p.x−x₀)/r,(b−p.y)/r)`，右侧过渡用 `((p.y−y₀)/r,(a−p.x)/r)`。各量先统一单位。若 q 到包围盒 `[0, 3u+c] × [0, δ]` 的距离下界已不优于现有候选，可跳过这段曲线。
- [transitionDistance](https://github.com/iyinchao/liquid-glass-studio/blob/36e8ef2e512886605c488ad760f1899b909b64ee/src/shaders-wgsl/lib/sdf.wgsl#L20-L66) 的粗搜和牛顿迭代很重要，过渡段内侧可能有多个驻点。可按下列步骤实现。

```text
将 T 按 t 等分成 8 段弦
逐段用正交投影求最近点，分母至少 1e−12，段内比例截至 [0,1]
设获胜段序号 j 从 0 开始，比例为 z
t = (j+z)/8
lo = max(0,(j−1)/8)    hi = min(1,(j+2)/8)
重复至多 10 次
    V = T(t)−q
    A = (6u(1−t)+3ct², 3δt²)
    B = (−6u+6ct, 6δt)
    f = dot(V,A)
    df = dot(A,A)+dot(V,B)
    若 f > 0 则 hi=t，否则 lo=t
    trial = t−f/max(df,1e−8)
    若 |trial−t| < 5e−7 则退出
    若 df ≤ 0 或 trial 不在开区间 (lo,hi)，用区间中点替代
    t = trial
在 t、0、1 三个位置中选最近
符号由 dot(q−T(t), (A.y,−A.x)) 决定，A 要在最终位置重算
```

### 两个距离场合并

矩形得 d₂。默认 `k=0.05`，单位是画布高度比例。令 `h=C(0.5+0.5(d₂−d₁)/k)`，`d=mix(d₂,d₁,h)−k h(1−h)`。当 k≤0 时直接取较小距离，d₁≤d₂ 时 h=1，其余为 0。暗边中圆关闭时强制 h=0。两个原始零等值线相交时，合并后 d 为 −k/4，H=1000 且 s=1 时相交点已经在内部 12.5 CSS px。先分开渲染两块再叠加会缺失这一段新轮廓。

## 3. 准备带阴影的两张底图

[fragment-bg](https://github.com/iyinchao/liquid-glass-studio/blob/36e8ef2e512886605c488ad760f1899b909b64ee/src/shaders-wgsl/fragment-bg.wgsl#L77-L128) 使用居中铺满裁切。令画布与图片宽高比分别为 A、B₀。若 A>B₀，只把 uv.y 相对 0.5 的距离乘 B₀/A，反之只把 x 的距离乘 A/B₀。照片未准备好时用 20 CSS px 一格、亮度 1 与 0.75 相间的棋盘。

默认投影偏移 o=(0,−10) CSS px。以 `P−s·o` 重新算合并距离 dₛ。背景每通道减去 `0.6×0.15×exp(−|dₛ|H/(25s))`。这是一条在轮廓两侧衰减的影带，最深处每通道减 0.09。保存 B。

按 [核生成函数](https://github.com/iyinchao/liquid-glass-studio/blob/36e8ef2e512886605c488ad760f1899b909b64ee/src/utils/index.ts#L1-L11)、[纵向](https://github.com/iyinchao/liquid-glass-studio/blob/36e8ef2e512886605c488ad760f1899b909b64ee/src/shaders-wgsl/fragment-bg-vblur.wgsl)、[横向](https://github.com/iyinchao/liquid-glass-studio/blob/36e8ef2e512886605c488ad760f1899b909b64ee/src/shaders-wgsl/fragment-bg-hblur.wgsl) 顺次卷积。半径 R 默认 1，控件范围 1…200，取整像素步长，无额外 DPR 倍数。权重 `wᵢ=exp(−0.5(i/(R/3))²)`，用 `w₀+2Σᵢ₌₁…ᴿ wᵢ` 除每项，两遍后得到 U。

## 4. 折射、色散与高光

[法线和通道采样](https://github.com/iyinchao/liquid-glass-studio/blob/36e8ef2e512886605c488ad760f1899b909b64ee/src/shaders-wgsl/fragment-main.wgsl#L64-L110)、[最终分支](https://github.com/iyinchao/liquid-glass-studio/blob/36e8ef2e512886605c488ad760f1899b909b64ee/src/shaders-wgsl/fragment-main.wgsl#L210-L322)、[安全反正弦](https://github.com/iyinchao/liquid-glass-studio/blob/36e8ef2e512886605c488ad760f1899b909b64ee/src/shaders-wgsl/lib/math.wgsl)。默认厚度 T=20 CSS px，折射距离 l=0.05，折射率 n=1.4，色散 z=7，染色 t 为白，透明度 α=0。若 d≥0.005 可直接用 B，其他位置执行下列过程。

```text
i = asin(C((1−D/T)²))
j = asin(clamp(sin(i)/n,−1,1))
E = 若 D ≥ T 则 0，否则 tan(i−j)
若 E ≤ 0
    颜色 = mix(U(uv),t,0.8α)
否则
    ∇d = 用 P 的 x、y 各前后 1 个物理像素做中心差分，每轴差值除 2
    N = ∇d × 1000√2
    O = −N × E × l × s × (H/W,−1)
    m = 若开启模糊边缘则 1，否则 D/T
    依次取通道 c 和系数 w 为 (R,1+0.02z)、(G,1)、(B,1−0.02z)
        V[c] = mix(B(uv+wO)[c],U(uv+wO)[c],m)
    颜色 = mix(V,t,0.8α)
    在该颜色上添加下述两层光
```

注意 N 保留长度。即使是平直边，长度也约为 1414.21/H。只有取角度时才需要单位法线。O 的 y 号已处理上、下坐标方向差异。边缘模糊默认开启，关闭时靠轮廓处较锐利，外缘的负 D 可能导致 m<0。六次纹理读取让同一偏移位置的清晰图与模糊图先混合再组成 RGB。

两种光分别使用函数 `F(R,h)=C((1−D/1500×(500/R)²+h)⁵)`，默认 R=30、h=0.2。移植时宜把五次方写成整数连乘，以免负底数的浮点 pow 在不同着色语言下产生差异。两个权重独立，只有 E>0 的分支添加。

1. 菲涅耳亮边强度 f=0.2。取 `LCH(mix(白色,t,0.5α))`，亮度 L 加 `20Ff` 并截到 [0,100]，转回 sRGB 后按 `0.7Ff|N|` 混入当前颜色。
2. 方向眩光。设用户角 φ 默认为 0，控件的度数转弧度。法线角度 ψ 用 atan2(y,x) 转到 [0,2π)，长度不足 1e−8 时取 0。设 `A=2(ψ−π/4+φ)`，无需再次取模。若 1.5π<A<3.5π 或 A<−0.5π，取侧面倍率 p=1.2×0.8，其他情形取 1.2。计算 `J=C(((0.5+0.5 sin A)×p×0.9)^(0.1+2×0.5))`。记眩光的 F 为 G。从 `LCH(mix(V,t,0.5α))` 取色，将 L 加 150JG 截到 [0,120]，彩度加 30JG，色相不变。转回 sRGB 后，按 `JG|N|` 混入已带亮边的颜色。这个权重允许超过 1。

### 颜色空间的精确约定

[颜色工具](https://github.com/iyinchao/liquid-glass-studio/blob/36e8ef2e512886605c488ad760f1899b909b64ee/src/shaders-wgsl/lib/color.wgsl) 使用 D65 Lab 的柱坐标。sRGB 每通道 x≤0.04045 时除以 12.92，其余取 `((x+0.055)/1.055)^2.4`。线性 RGB 列向量左乘下方矩阵，再逐项除白点 (0.95045592705,1,1.08905775076)。

```text
 0.4124   0.3576   0.1805
 0.2126   0.7152   0.0722
 0.0193   0.1192   0.9505
```

各分量大于 0.00885645167 时开立方，否则乘 7.78703703704 加 0.13793103448。得到 x′、y′、z′ 后取 L=116y′−16，a=500(x′−y′)，b=200(y′−z′)，彩度为 hypot(a,b)，色相为 atan2(b,a)。反向用彩度乘 cos、sin 还原 a、b，先得 y′=(L+16)/116，再得 x′=y′+a/500、z′=y′−b/200。各分量超过 0.206897 时立方，其余用 0.12841854934×(分量−0.137931034)，再乘回白点。XYZ 转回线性 RGB 的矩阵按行如下。

```text
 3.2406255   −1.537208   −0.4986286
−0.9689307    1.8757561   0.0415175
 0.0557101   −0.2040211   1.0569959
```

对线性通道 y≤0.0031308 取 12.92y，其余取 `1.055y^(1/2.4)−0.055`。过早把负值或大于 1 的中间值截断会改变亮边色相。

## 5. 沿弧长变化的暗边

[buildRectangleContour](https://github.com/iyinchao/liquid-glass-studio/blob/36e8ef2e512886605c488ad760f1899b909b64ee/src/utils/contourUtils.ts) 按宽高、半径、平滑度四元组缓存，平移或调整照明无需重建。每条有效过渡曲线和圆弧各均分 64 段，加入直线端点，去掉距离上一点不超过 1e−6 CSS px 的点。累积折线弧长，第一象限的总长为 Q。

先用一条弦拟合整个象限，对每个内部样点按其相对弧长在弦上插值，计算插值位置与真实样点的欧氏距离。选择全体误差最大的点将对应弦拆成两段，直到最大误差≤0.1 CSS px 或达到 32 段。按逆时针镜像成闭合路径，去除重复端点，写入最多 128 组 `(局部x,局部y,全周累计弧长/(4Q),1/Q)`。弧长取压缩前的数据。

[片元计算](https://github.com/iyinchao/liquid-glass-studio/blob/36e8ef2e512886605c488ad760f1899b909b64ee/src/shaders-wgsl/fragment-main.wgsl#L114-L206) 先在分支前求 `g=max(length((dpdx(d),−dpdy(d))),1e−6)`，近似内侧实际深度 `Dᵣ=max(−d/(gs),0)`。暗边宽度 w=1 CSS px，柔度 b=max(0,0.5/s)，强度 0.6。仅当点数>1、宽和强度为正且 `|d|/(gs)<w+b+2/s` 时搜索轮廓。

1. 对矩形局部像素 `(P−M)/s` 投影到每条弦，投影分母为弦长平方且至少 1e−6，比例截至 [0,1]。在最近弦上插值全周比例 f，闭合段末端加 1 再插值。矩形相位向量 `R=(cos(4πf),sin(4πf))`。
2. 定义 `B₂(v,m)=(v.x²−v.y²,2v.xv.y)/max(m,1e−12)`。圆的局部像素向量 v 取相对圆心的 CSS 像素差，圆相位为 `B₂(v,|v|²)`。先按融合权重 h 将 R 混向圆相位，得到 Uₐ。
3. 对 d₁、d₂ 分别用前后 1 物理像素做中心差分得到 g₁、g₂。令 `Uₙ=B₂(mix(g₂,g₁,h),mix(|g₂|,|g₁|,h)²)`。取 `V=mix(Uₐ,Uₙ,0.25)`。这里保留相消，若融合颈部梯度方向相反，归一化会放大噪声。
4. 计算 `p=acos(clamp(dot(V,(cos 2φ,−sin 2φ)),−1,1))/π`。覆盖率 A=0.75，过渡长度 `l=max(0.67A,mix(1/Q,2/(100π),h)/s,1e−5)`，沿弧强度 `r=1−S(max(A−l,0),max(A,1e−5),p)`。A<1e−5 或未进入轮廓搜索时令 r=0。
5. 径向暗度 `m=0.6r[1−S(max(w−b,0),w+b,Dᵣ)]`。宽度小于 0.0001 时关闭。当前 RGB 乘 1−m，再按 `S(−0.001,0.001,d)` 混回原始带阴影的 B。这一步同时裁出明暗边，外轮廓无第二层独立透明度。

## 6. 复算锚点和排错顺序

默认静态矩形 r=50，两轴 θ=π/4，u≈0.36396103，c=δ≈0.29289322，e≈0.67766953，直线半长 x₀=y₀≈16.11652 CSS px。关闭圆，H=1000、s=1，在右直边中央向内取样。法线长度约 √2，绿色向左位移如下，色散默认使红、蓝的位移分别为它的 1.14、0.86 倍。

| D，CSS px | E | 绿通道位移绝对值，物理 px |
|---:|---:|---:|
| 0 | 0.97979590 | 69.28203 |
| 5 | 0.18604331 | 13.15525 |
| 10 | 0.07327663 | 5.18144 |
| 15 | 0.01788497 | 1.26466 |
| 20 | 0 | 0 |

先检查零等值线和角部切线，再输出 E、N、各通道 UV 和暗边相位。D=5 时默认 F≈0.00154646，若亮边一路延伸到 D=20，应检查五次幂和范围平方。最后让圆跨过右边中点，观察闭合弦处暗边是否跳变、相消区是否出现针状闪烁。

该实现固定组合一个圆与一个矩形。合并距离、最终抗锯齿和法线强度受 H 影响，模糊半径又直接使用纹理像素。跨尺寸输出时要分别验证这些量。最耗时的部分可能是重复的曲线求距和暗边邻域内逐段搜索，实际占比需要 GPU 计时确认。

---

[返回调研目录](../README.md)
