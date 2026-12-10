# AndrewPrifer/liquid-dom ｜WebGPU 多玻璃融合、双层折射与自适应着色

[仓库快照](https://github.com/AndrewPrifer/liquid-dom/tree/dd342ab663d718e8b4edf4cd39983b9a873360a7) · `dd342ab663d718e8b4edf4cd39983b9a873360a7`（2026-09-06） · [@liquid-dom/core 0.1.1](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/package.json) · [MIT，Andras Prifer](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/LICENSE)

同一容器内的玻璃先融成一张表面，分属不同容器的玻璃则按绘制顺序彼此叠加。内嵌内容和背景可共用坡度，却采用不同的折射率和采样深度。这个区分解释了为什么玻璃能连起来、背后网格能弯曲，而按钮上的字依然清晰。

本文按固定版本的 [渲染核心](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/renderer/core.ts) 与 [WGSL 着色器](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/shaders.ts) 重排计算顺序。目标是复建一个有底图、多个变换后的玻璃、可选文字贴图的静态画面，并据此复现动态更新。宿主也可以用 CPU 浮点数组代替 GPU 纹理。

## 1. 场景对象与每帧顺序

[scene.ts](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/scene.ts) 的 Scene 管理 Container 与 Html。Container 内的 Glass 定义几何，各 Glass 还可有 Html 内容。普通 Group 传播变换，StackingContext 让子树在父层次中有独立排序位置。每个排序上下文以 zIndex 升序、遍历顺序为次关键字，按需递归展开。对场景层、容器内各玻璃、玻璃内各内容分别做一次。

[包说明](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/README.md) 区分了浏览器 Renderer 与可接收外部纹理的 WebGpuGlassCore。该提交的 DOM 捕获路径依赖实验性 HTML-in-Canvas、`layoutsubtree`、paint 事件和 `copyElementImageToTexture`，仓库列明 Chrome 对应开关。以下复建可直接提供输入图，不要求拥有这套 DOM 捕获能力。浏览器 Renderer 的有效 DPR 取设备值与 maxDpr 的较小者，后者默认 2。设备画幅四舍五入，最小 1×1。

```text
current = 输入底图，准备相同尺寸的 next
依次访问场景层，跳过 opacity≤0
    外层 Html → 按逆变换求局部采样，用图像 alpha×节点 opacity 合入 current，交换缓冲
    Container →
        按局部绘制顺序打包有效形状及内容，准备重叠面积网格
        blurred = 按背景半径模糊 current
        若半径为 0 且即将画阴影，复制 current 到独立纹理用作 blurred
        slopeField = 生成合并表面的预乘坡度图，再以专用半径模糊
        如开启亮度跟踪且无待完成的读回，向小纹理输出样本
        如启用阴影，先合入 current，交换缓冲
        用此时的 current、此前的 blurred、slopeField 与内容图集画入 next
        提交并交换，在需要时发起异步统计
将 current 输出
```

玻璃边缘以外的清晰底色可以带有本容器阴影，折射和反射读取的是阴影生成前的模糊底图。上层容器会看到下层的玻璃和阴影。零模糊时专门复制的理由是阴影步骤会交换缓冲区，随后渲染玻璃若仍引用原纹理，会同时读写同一张图。

### 默认值与单位

以下为该提交 [Container 构造属性](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/scene.ts#L652-L751)。长度类均以 CSS px 输入，进全局着色器前乘 DPR。角度均为弧度，透明度与颜色通道通常为 0…1。

| 计算环节 | 默认设置 |
|---|---|
| 单形几何 | cornerRadius 0，cornerSmoothing 0.6 |
| 多形交互 | spacing 12，法线与面积限制默认开启，网格 cellSize 100，acceleration 0.35 |
| 表面 | convex，bezelWidth 14，thickness 90，displacementFactor 1 |
| 背景与内容 | ior 1.5，contentIor 1，contentDepth 0，dispersion 0 |
| 模糊 | 背景 8，坡度场 6，阴影 24 |
| 镜面 | lightDirection −π/4，正反强度均 1，宽 1，falloff 1，sharpness 2，白光 opacity 0.45，reflectionOffset 18 |
| 合成 | 白色 tint，alpha 0.15，黑色阴影 alpha 0.12，偏移 (0,10)，扩张 0，整体 opacity 1 |

下文 p 为设备像素中心，横向向右、纵向向下，uv=p/画幅。纹理采样均用双线性、边界钳制，单独给出范围判断的内容贴图除外。`sat` 是限制到 [0,1]，`H(t)=sat(t)²·(3−2·sat(t))`，`S(a,b,t)=H((t−a)/(b−a))`。`mix(A,B,t)=A+(B−A)t`。

## 2. 单形距离与坐标变换

读 [matrix.ts](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/matrix.ts)、[corner-smoothing.ts](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/corner-smoothing.ts)、[着色器的 shapeDistance、shapeGradient](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/shaders.ts#L196-L266)。

1. 列向量约定下单节点矩阵为 `T(x,y)·T(origin)·R(θ)·Scale(sx,sy)·T(−origin)`。向下为正，因此正角视觉顺时针。由外至内连乘，再把输出坐标乘 DPR，得到映射本地 CSS 坐标到设备坐标的 M。宽高非正，或 `|det(M₂×₂)|<10⁻⁶` 时跳过。
2. `l=M⁻¹p` 为相对左上的本地坐标，h 为半尺寸，`a=min(h.x,h.y)`，`r=clamp(radius,0,a)`。半径大于 10⁻⁴ 时允许的平滑度上限为 `max(a/radius−1,0)`，否则为 0。`e=2+(2/0.6)·min(sat(cornerSmoothing),上限)`。因此在空间足够时默认 e=4，胶囊端部半径取满时 e 回到 2。
3. `v=abs(l−h)−h+r`，`w=max(v,0)`，本地距离 `d₀=(w.xᵉ+w.yᵉ)^(1/e)+min(max(v.x,v.y),0)−r`。把 d₀ 乘 M 线性部分两列长度的较小值，该乘数至少为 10⁻⁴。旋转与等比缩放时直观，超椭圆角和非等比缩放时该值只是近似距离。
4. 逐形状计算外向法线 `N=normalize((d(p+X)−d(p−X),d(p+Y)−d(p−Y)))`，X、Y 是一个设备像素的水平、垂直偏移。模长小于 10⁻⁴ 回落为 (0,−1)。合并后的梯度也用相同回落。这里没有先求合并距离再做差分。

## 3. 多玻璃为什么会连接，又为什么不会无限变胖

每个点带三元组 (d,N,A)，A 是附近被其他形状占据的面积比例。在同一 Container 内，第一块直接作为当前值，再用后续每块依次更新。两重限制分别回应两个问题。两条边是否相对？附近是否已经被大量覆盖？

### 3.1 先估计局部面积覆盖率

来源为 [sdf.ts](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/sdf.ts#L281-L432)、[core.ts 的 packShapes](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/renderer/core.ts#L595-L705) 及 [shapeSubmergedArea](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/shaders.ts#L268-L330)。关闭面积限制或只有一块形状时跳过。

- 每个形状按本地 CSS 长宽均分网格，一轴格数为 `clamp(ceil(length/max(1,cellSize)),1,12)`。每格及整体外框的四角由 M 变换成设备空间四边形。这里用的是四边形外框，未扣除圆角。
- 对每格先按轴对齐外接框排除不相交的其他玻璃。剩下的用对方四边形逐边裁剪本格，保留位于每条内半平面的点与穿越线段产生的交点，用鞋带公式算面积。忽略面积不超过 10⁻⁴ 的交片。交片数 ≤8 时对各非空子集再求交并用容斥法累计并集面积，奇加偶减。超过 8 时直接相加并截在格面积以内。格面积过小时记 0，否则用并集面积除以格面积并限至 [0,1]。多块密集堆叠会让近似值偏大。
- 对片元求 `g=sat(l/(2h))·(列数,行数)−0.5`。以 `floor(g+0.5)` 为中心取 5×5 格。读取格索引时钳制，权重的距离仍用原格号减 g 得 δ。令 `w=exp(−dot(δ,δ)/2)·H(2(2.5−|δ.x|))·H(2(2.5−|δ.y|))`，归一化加权得到 A。总权重过低时读中心。这样从一个格移动到下一格，融合半径会连续变化。

### 3.2 再计算两块的平滑并集

[normalGateForSamples、conservativeSmoothUnionResult 与 smoothUnion](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/shaders.ts#L332-L455) 的等价流程如下。令 L、R 为两个三元组，`ε=0.0001`，`a=sat(acceleration)`，hard 取较小 d 的完整三元组，相等时选左。

```text
x = acos(clamp(dot(NL,NR),−1,1)) / π
gate = x+x²−x³，若关闭法线限制则取 1
k₀ = spacing × DPR × gate
若 k₀≤ε，返回 hard
w = sat(0.5 + (dR−dL)/(2k₀))
A = mix(AR, AL, w)
k = k₀ · (1−H(A))，若关闭面积限制则取 k₀
若 k≤ε，返回 hard

u = sat(1−|dL−dR|/k)
若 u≤ε，距离与法线取 hard，面积仍用上面的 A
否则
    v = u−a·u·(1−u)²
    v′ = 1−a·[(1−u)²−2u·(1−u)]
    d = min(dL,dR)−k·v²/4
    b = sat(v·v′/2)
    左法线的权重 = dL≤dR 时取 1−b，否则取 b
    N = 归一化加权法线，接近零则向上
    返回 (d,N,A)
```

同向、垂直、相对法线的 gate 依次为 0、0.625、1。两条平行直边相对、无重叠时，在缝隙中点 `d=g/2−k/4`，g 为间隙。DPR=1、默认 spacing 时，g=6 正好达到几何连接点。相同距离、相同法线的重叠边缘却不再被向外推。若覆盖率为 0.5，k 减半。`acceleration` 改变过渡中段，等距时的最大修正仍是 k/4。注意这套运算一般不满足结合律，三块以上要保持原次序。

## 4. 坡度预处理和双层折射

[截面函数](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/shaders.ts#L457-L496)、[坡度预处理](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/shaders.ts#L517-L544)、[玻璃主程序](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/shaders.ts#L666-L865) 共用上面的距离。令 `pixel=max(|∂d/∂x|+|∂d/∂y|,0.75)`，在 GPU 是 fwidth 的近似写法。CPU 可用相邻设备像素差。`F=1−S(0,1.4,d)` 为覆盖率，`B=max(bezelWidth·DPR,2·pixel)`，`t=sat(max(−d,0)/B)`。

- 凸面令 `u=1−t`，`h=√max(1−u⁴,0.0001)`，`s=2u³/h`。s 是对归一化位置 t 的解析导数形式，端点用安全下限。
- 凹面使用 `1−h,−s`。虽然源码函数名有 circle，实际是上式的翻转。
- 唇边 lip 用 `f=t³(6t²−15t+10)`，`f′=30t²(1−t)²`。高度 `hL=mix(h,1−h,f)`，坡度 `sL=(1−2f)·s+(1−2h)·f′`。少了第二项会丢失中间过渡。

用选定截面的 s 和 h，倒角带以内超过 B 的位置坡度置零，高度用 t=1 的值。`s₀=min(s,tan(1.4835298))` 只限正侧，凹面可能出现很大的负坡度。把 `(F·N.x·s₀,F·N.y·s₀,0,F)` 写入 rgba16float，按第 5 节用 displacementBlur 模糊。取回时若 A>10⁻⁴，`slope=RG/A`，否则为零。这步除法避免轮廓外的空值稀释坡度。得到三维单位法线 `n=normalize((slope.x,slope.y,1))`。

```text
计算一层的 3 个采样偏移（折射率 i，深度 Z）
    I = (0,0,−1)
    i₀ = max(i,1.0001)
    δ = max(dispersion,0)
    对 R、G、B 分别令 η = 1 / max(i₀ + [δ,0,−δ]对应项,1.0001)
        c = dot(n,I)
        T = η·I − (η·c + sqrt(1−η²·(1−c²)))·n
        Δ = T.xy / max(−T.z,0.0001) · Z · displacementFactor
        F≤0 时返回零偏移
背景用 ior，Z = thickness·DPR + B·h
内部内容用 contentIor，Z = contentDepth·DPR
```

背景从 `blurred((p+Δ)/画幅)` 分离三通道，再拼成颜色 Rf。该实现红通道增加折射率，蓝通道减少，保留这个顺序才能匹配色边。内容深度默认 0，因此无论玻璃多厚，文字取样点都不会因为这层折射而移动。`debugDisplacement` 直接把绿色通道的偏移编码为 `(0.5+0.01Δx,0.5+0.01Δy,0)`，按 F 和整体透明度混合到底色，跳过正常着色。

## 5. 自适应模糊实际在适应什么

[adaptive-blur.ts](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/renderer/adaptive-blur.ts)、[gpu-targets.ts](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/renderer/gpu-targets.ts)、[采样核](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/shaders.ts#L39-L141) 共同实现按半径自动选择分辨率的流程。它不会因为背景更复杂而自行提高模糊强度。背景、坡度与投影各自拥有按格式分离的纹理链。背景采用宿主指定的纹理格式，坡度要能存负数，阴影用 rgba8unorm。

1. 每一层准备两张同分辨率纹理，从原图开始，每轴向上取整减半，至少 1，直至 1×1。输入半径 `r=CSS半径·DPR`。非正或非有限值直接返回源。否则取 `L=clamp(ceil(log₂(r/6)),0,最大层号)`，`r′=r/2ᴸ`。
2. 从第 0 层逐级缩到第 L 层。每个目标像素的归一化 uv 对应源图中的位置，沿两轴各偏 ±0.5 个**源像素**，取四个组合样本的均值。
3. 在第 L 层先横后纵滤波。横向步长 `b=(r′/6)/当前宽度`，纵向换为当前高度。中心权重 0.13702282。两侧各取三点，下面的权重每侧各用一次。钳制 uv，使用线性插值。每个方向只有七次纹理读取，合计权重约 1.00000001。

| 离中心的距离 | 每侧权重 |
|---:|---:|
| 1.4584295 × b | 0.23933733 |
| 3.4039848 × b | 0.13944030 |
| 5.3518057 × b | 0.052710965 |

4. 逐层线性放大回原分辨率。坡度必须保持预乘直到最后。不要在中间层先除 alpha。

半径 6、8、24、25 分别得到 (L,r′)=(0,6)、(1,4)、(2,6)、(3,3.125)，假设层数充足。偶数整除尺寸下，折合每个全分辨率像素的读取次数约为 `(8/3)·(1−4⁻ᴸ)+14·4⁻ᴸ`。例如 L=0 为 14，L=1 为 5.5，L=2 为 3.375。这是 [项目性能笔记](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/ADAPTIVE_BLUR_PERF.md) 的静态模型，不能直接解释为实测帧率。跨层切换时模糊外观可能有不连续感。

## 6. 阴影、文字、反射和细边的合成顺序

### 阴影先写清晰图

[阴影程序](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/shaders.ts#L550-L592) 在 `p−offset·DPR` 重新算融合距离，再减 `spread·DPR` 得 dₛ。以 `1−S(0,max(fwidth(dₛ),0.75),dₛ)` 为遮罩，按阴影半径模糊。`a=sat(遮罩·shadowColor.a·sat(opacity))`，RGB 在旧场景与阴影颜色之间按 a 线性插值，保留原 alpha。关闭阴影时跳过。

### 先给背景着色，再加内容

先得 `C=mix(Rf,tint.rgb,tint.a)`。遍历每块 Glass 及其内容，逐层做以下操作。

1. 用当前点对该单形的距离 dᵢ，令 `b=max(spacing·DPR,pixel)`，`mask=1−S(b,b+pixel,dᵢ)`。允许内容在融合区略微延伸，最后才由整块玻璃的 F 约束。
2. 对 RGB 各自取 `p+Δ内容`，经形状逆矩阵、内容逆矩阵回到本地坐标 l。超出已成功复制的范围就返回透明黑。图集坐标逐轴为 `(图块起点+1+l·设备长度/CSS长度)/图集长度`。1 是防串色的留边。复制范围的 CSS 长度为 `已复制设备长度/请求设备长度×CSS长度`。参考 [dom-content-sync.ts](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/renderer/dom-content-sync.ts) 与 [content.ts](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/renderer/content.ts)。
3. 从三个采样取各自的颜色分量，`α=max(αR,αG,αB)·sat(Html.opacity)·mask`，用 `mix(C,内容颜色,α)` 更新 C。子内容用独立图集，不跟随背景的模糊。若该内容本身另设滤波，使用其处理后的图块。

### 彩色边缘与白色高光分别控制

`Y(c)=dot(c,(0.2126,0.7152,0.0722))`。用未经坡度模糊的二维融合外法线 N 求反射颜色 `E=blurred((p+N·reflectionOffset·DPR)/画幅)`。只在反射源够亮、折射底色够暗时明显反射，边缘色为

```text
r = S(0.2,0.85,Y(E)) · [1−S(0.35,0.85,Y(Rf))]
edgeColor = mix(Rf,E,r)
```

令 `dₚ=d/max(length((∂d/∂x,∂d/∂y)),0.25)`，把非理想距离场的数值修正到近似屏幕像素，防止融合处极细线被拉粗。`j=max(−dₚ,0)`，`W=max(specularWidth·DPR,0.0001)`，若设 hairline 则 W=1 个设备像素。

```text
band = [1−S(0,1,dₚ)] · [1−S(W,W+1,j)]
v = sat(j/max(W,1))
z = dot(N,(sin(lightDirection),−cos(lightDirection)))
P = sat(max(z,0)^sharpness · (strength−falloff·v²))
Q = sat(max(−z,0)^sharpness · (oppositeStrength−falloff·v²))
J = sat((P+Q)·band)

D = 当前清晰图，已含本层阴影
若 F>0
    K = mix(D,C,F)
    K = mix(K,edgeColor,J) + (1,1,1)·J·specularOpacity
否则 K = D
输出 = (mix(D,K,sat(opacity)),1)
```

把 specularOpacity 降为 0 会去掉白光，彩色反射边仍在。把 strength 与 oppositeStrength 一并清零，才会同时去掉两种贡献。最后输出 alpha 固定为 1，若希望单独导出透明玻璃层，需要另行定义颜色与透明度的拆分。

## 7. 自适应 tint 由统计接口与应用策略两段组成

### 渲染器负责测量

[METRICS_SHADER](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/shaders.ts#L868-L896)、[metrics.ts](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/renderer/metrics.ts)、[读回状态机](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/src/renderer/backdrop-metrics-state.ts) 的细节如下。

- 用 `setBackdropMetricsTracking(container,true)` 显式启用。每个被跟踪容器的所有外框顶点给出设备空间总外接框，等分成 32×32，取各格中心。每点必须在画幅内，且融合距离 `d≤−bezelWidth·DPR` 才记为有效。读取的是未加本层阴影、着色、内容和折射的模糊背景，alpha 写 1 或 0 表示有效性。
- RGBA8 纹理按每行 256 字节复制到 8192 字节缓冲区，只有每行前 128 字节是像素。跳过 A/255≤0.5 的样本。RGB 各除 255，按上述 Y 算亮度。源码把这种输入称为线性值，CPU 解析器未单独做 sRGB 解码。替换底图和纹理格式时要明确实际颜色空间。
- RGB 各求均值，亮度求均值并排序。P10、P50、P90 分别在索引 `(n−1)·p` 的相邻值之间线性插值。没有有效样本则返回 null。形状厚度不足两倍倒角宽度、形状过于分散或超出画幅，都可能使可用样本过少。
- 每个容器如已有等待中的读取，本帧不继续排队。`getBackdropMetrics` 给出上一次完成的结果。提交后异步 map，若容器已离开场景或取消跟踪，丢弃结果。切勿让当前帧等待 GPU 返回统计。

### 应用可选用的调色策略

[ADAPTIVE_TINT.md](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/ADAPTIVE_TINT.md) 给的是应用层示例。仅开启统计不会自动改颜色。下面保留该示例的参数，初始 `current=target=0.2`，`observed=pending=空`，示例 tint alpha=0.7，与容器出厂值 0.15 区分。

```text
每帧开始，读取该容器最近一次可用统计
若存在
    L = P50
    m = 0.1 + 0.75 · S(0.08,0.92,L)
    若 L≥0.5，则 m = max(m,L)
    若 observed 为空或 |m−observed|>0.01
        observed = pending = m
        到期时间 = 当前毫秒 + 300
若 pending 非空且已到期
    target = pending
    pending = 空
current += (target−current)·(1−exp(−本帧耗时毫秒/500))
tint = (current,current,current,0.7)
渲染
```

亮度低时选暗色，亮时选亮色。中位数能降低小亮点带来的波动，但不直接保证文字对比度。300 ms 是防抖延迟，500 ms 是指数响应时间常数，过了 500 ms 只完成约 63.2% 的变化。开关亮度下限的 0.5 附近存在小跳变，可以用该条件判断复建版是否严格跟随示例。

## 8. 分段验算与复原边界

以下为独立代公式复算，未在 WebGPU 设备上测帧率或做逐像素截图比较。

| 输入 | 预期检查点 |
|---|---|
| 两形法线相对，覆盖率均 0，k=12，距离差 6 | u=0.5，v=0.45625，距离向内减 0.624492，较远法线权重约 0.248086 |
| 隔离右直边 N=(1,0)，DPR=1，禁用坡度模糊，默认其他光学参数，向内 7 px | t=0.5，h≈0.968246，s≈0.258199，三维法线 x=0.25，背景绿通道横向采样偏移约 −8.84769 px，调试图红通道约 0.41152 |
| 同一条件，向内 14 px，再检查字体 | 背景偏移为 0，内容在两次测试所有位置均为 0 偏移，因为 contentDepth=0 |
| 四个有效亮度 0、1/3、2/3、1 | 均值和 P50 为 0.5，P10=0.1，P90=0.9。示例调色目标为 0.5，从 0.2 开始，在目标生效后累计缓动 500 ms 得约 0.38964 |
| 红底容器在下，第二容器跨越其边界 | 上层折射能看到已经着色的下层。把两形挪入同一容器后只做一次背景折射，几何会按融合规则连接 |

本篇覆盖 `@liquid-dom/core` 的场景合成、SDF、坡度、色散、高光、投影、模糊与亮度反馈。具体宿主的 DOM 复制时机、指针派发、React 和 Three.js 绑定不参与上述图像方程。还要留意 [命中测试约定](https://github.com/AndrewPrifer/liquid-dom/blob/dd342ab663d718e8b4edf4cd39983b9a873360a7/packages/core/README.md#L219-L221)，视觉上新生的连接区不自动成为任一 Glass 的可点击区域。

---

[返回调研目录](../README.md)
