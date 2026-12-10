# Theseus · 从背景捕获到三档模糊与双向折射

[valzevul/Theseus](https://github.com/valzevul/Theseus) · 固定提交 [`71ca1c127a4e7fe3387361f160c4890dbd427f66`](https://github.com/valzevul/Theseus/tree/71ca1c127a4e7fe3387361f160c4890dbd427f66)（2026-10-17）· [Apache-2.0](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/LICENSE)

这篇重建 Swift/UIKit 与 Metal 之间的完整一条渲染路径。选 `LensChain.glass` 和 `GlassRim.regular`，版本选择项目称为 `iOS27` 的分支，外观先用浅色，Tint 谱值 a=0.5，额外品牌色 alpha 为零。采用单个横向胶囊，关闭形变、合并、文字层、独立的轮廓修正、色散和手势。按照仓库中的算法可以单独实现这一条路径。项目内的系统版本名是预设标识，本次未在真实设备验证其与系统逐像素一致。

## 1. 先取得可用于折射的背景

假设组件为 200 × 48 pt，1 pt 对应 P=3 个渲染像素。P 取图层的 contentsScale 乘以渲染缩放。以实际组件短边 S=48 pt 计算所有材质参数，捕获边距不计入短边。

[形状和绘制范围](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Core/TheseusConfiguration.swift#L1076-L1097)给普通玻璃向外扩 0.8 pt，至少留横向 10 pt、纵向 17 pt。另算投影标准差 `σs=0.699·clamp(4+(S−64)·5/24,4,24)`，横向下限为 `ceil(2σs+0.8)`，纵向为 `ceil(8.03+2σs+0.8)`，再取各自较大值。示例按最小边距得到 220 × 82 pt，像素尺寸 660 × 246。这里的边距兼顾描边和投影，不能保证覆盖任意位移或宽核的全部支撑域。越界取样需要明确处理。

[捕获矩形的转换](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Rendering/TheseusRenderer.swift#L983-L1019)先把玻璃所在父图层的矩形转到背景视图。只有父层或源层动画仍在进行且两棵呈现树都可取时，用当前呈现位置。静止用模型坐标，否则可能慢一个提交周期。将矩形转换后的宽高分别除以转换前值，两轴边距各乘对应比值。宽或高为零时该轴比值取 1。先在原父坐标系生硬地加固定屏幕像素会导致缩放时背景错位。

[CaptureCompensation](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Rendering/CaptureCompensation.swift#L21-L102)处理 UIKit 软件截图不能正确还原的视图。跳过隐藏和 alpha≤0.01 的元素。系统模糊层用浅色 0.97 或深色 0.20 的中性灰代替，覆盖强度 0.75。遇嵌套 Metal 内容优先用可用快照或占位层，处理模板图标的着色，并在捕获后恢复临时改动。这个近似会影响重叠玻璃的输入。独立实现可用单独的背景画布，始终排除正在绘制的玻璃及其前景，以免生成递归残影。

[CaptureEdges.extend](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Rendering/CaptureEdges.swift#L6-L52)填充截到窗口外的透明区。先用源视图 bounds 与窗口转换后的 bounds 求交，再和请求矩形求交。空交集直接返回。有效交集相对于请求矩形的像素范围如下，右、下界开区间。

```text
x0 = clamp(ceil((covered.left - region.left) * P),0,width-1)
x1 = clamp(floor((covered.right-region.left) * P),x0+1,width)
y0,y1 = 同法计算
for y in [y0,y1):
    用该行 x0 像素铺满其左边
    用该行 x1-1 像素铺满其右边
复制已铺满的第 y0 行到其上各行
复制已铺满的第 y1-1 行到其下各行
```

每行起始地址按 bytesPerRow 计算。先补左右再整行复制，上下四个角也就填好了。采样器地址模式同时设为边缘延伸。仅设置采样器不能消除纹理内部已有的透明黑区。

## 2. 三张图共享同一个模糊起点

[预设参数和标准差计算](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Core/TheseusConfiguration.swift#L822-L885)中普通玻璃采用 `σ(r)=sqrt((9.6r)²+0.33²)`，单位 pt。0.33 表示项目估计的捕获柔化量。轮廓上的 r=0.5，向内 1 pt 降为 0.025，中心为 0.05。最细图 F 取最小值，即 0.408044 pt。粗图 C 取最大值，即 4.811330 pt。填充图 B 的目标是 14.6 pt。中心目标约 0.582495 pt。

1. [第一对模糊通道](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Rendering/TheseusRenderer.swift#L387-L425)在全分辨率以 `R=min(ceil(3PσF),质量上限)`，实际 `σ=min(PσF,R/2)` 计算 F。这里 σ 已转成像素。权重只存中心和正侧，`wᵢ=exp(−i²/(2σ²))`，除以 `w₀+2Σᵢ₌₁ᴿwᵢ`。半径或 σ 非正时使用单位核。重复参数复用缓存。[核权重](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Rendering/BlurKernelCalculator.swift#L16-L66)和[双向卷积](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Shaders/TheseusShaders.metal#L365-L418)按两轴分别取对称纹素。这条 GlassRim 路径将 encodedAverage 设为 1，直接平均编码后的颜色。
2. [追加模糊](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Rendering/TheseusRenderer.swift#L532-L598)只在 `σC>σF+0.01 pt` 时执行。若 `PσC≥8 px`，先为 F 生成 mipmap，取第 2 级，宽高各约 1/4。该级的 σ 用 `P/4·sqrt(σC²−σF²)`。低于阈值在全尺寸用 P 乘同一根式。两种方案的区别仅在粗图。不要再用完整 σC 对已模糊的 F 卷积。
3. 只要填充混合或覆盖权重大于零，就需要 B。已有 1/4 尺寸 C 时从 C 继续，否则从 F 的第 2 级开始。设起点 σ 为 σ₀，增量为 `P/4·sqrt(max(14.6²−σ₀²,0))`。追加模糊每轴半径至少 1，取 `ceil(3σ增量)`，核 σ 下限 0.01 纹素。先纵后横，临时纹理由池提供。没有让全尺寸 C 直接充当低分辨率 B 的前驱。

P=3 且质量上限充足时，F 使用 σ=1.22413 px、半径 4。C 走 1/4 图，新增 σ=3.59550 纹素、半径 11。B 从 C 新增 σ=10.33834 纹素、半径 32。三个尺度对应三组不同的采样步长。mipmap 自身滤波与核截断意味着合成标准差只是设计目标。若第一层受质量上限限制，后级仍按照预设的标准差相减。

## 3. 轮廓分成绘制外沿和光学边界

[主片元函数的距离分支](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Shaders/TheseusShaders.metal#L1036-L1085)里胶囊使用负数圆角半径作为形状开关。下面选择普通圆头，关闭连续角补偿。取 p 为相对中心的渲染像素坐标，y 向下。光学框半尺寸 h 为实际组件宽高的一半乘 P。绘制外沿半尺寸为 `h+(0.8P,0.8P)`。定义胶囊距离

```text
D(p,h) = length((p.x - clamp(p.x, -h.x+h.y,h.x-h.y), p.y)) - h.y
dist = D(p,h+0.8P)
frameD = dist + 0.8P
z = max(-D(p,h),0)
```

此处仅适用于横向胶囊。主体采用 frameD，光学深度 z 向内为正。早期剔除、轮廓外层抗锯齿采用 dist。把两者混成一个距离会推偏亮线。法线分两种。

- 用最近中轴点到 p 的单位向量 n₀，计算像素覆盖时取 `fw=max(|n₀.x|+|n₀.y|,0.0001)`。中轴退化点可取 (0,1)，该处折射衰减已经为零。
- [nativeGlassNormal](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Shaders/TheseusShaders.metal#L604-L622)另外引入椭圆朝向。此处胶囊半径等于短半轴，源码用于一般形状的 1.528665 放大项在该分支退回原半径。令 `e=(p.x,p.y·h.x/h.y)`。若 `e·e>10⁻⁸`，折射与高光法线 `n=normalize(mix(n₀,normalize(e),0.5))`，否则用 n₀。即使处于一条直边，远离中心的高光方向也会渐变。

## 4. 一个像素，两条相反的折射路径

[镜片参数](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Core/TheseusConfiguration.swift#L631-L653)、[按尺寸换算](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Rendering/TheseusRenderer.swift#L831-L886)与[实际采样循环](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Shaders/TheseusShaders.metal#L1123-L1208)一起决定结果。玻璃普通分支把色散设为零，循环只跑一次。选择折射份额 1。定义 `fall(x)=1−sqrt(max(x(2−x),0))` 对 0≤x<1 有效，x≥1 返回零。

| 量 | 以 pt 计算 | S=48 pt |
|---|---|---:|
| 内向振幅 I | min(0.5S,60) | 24 |
| 内向带宽 H | min(0.25S,20) | 12 |
| 外向振幅 O | max(16,S/4) | 16 |
| 外向带宽 J | max(16,S/5) | 16 |

设 `p0` 为当前像素在捕获纹理中的位置，以下位置用像素。若后端以 UV 采样，两轴差值分别除纹理宽高，四分之一图沿用同一归一化 UV。

```text
u = (frameD < 0) ? P*I*fall(z/max(P*H,1)) : 0
inside = frost(p0-n*u, z+u, p0, true)
if frameD < 0 and z < P:
    v = P*O*fall(z/max(P*J,1))
    outside = frost(p0+n*v, z-v, p0, false)
    inside = mix(inside,outside,0.6*clamp(1-z/P,0,1))
body = face(inside)
```

内向取样使用 `z+u`，外向取样用 `z−v`。这是沿法线近似的源深度，直接把两者都设为 z 会改变最外圈的清晰度。尤其当 z<P 时，外向光线可能落在组件外，要求粗图充分覆盖。填充图固定在 p0，外向分支跳过填充。

## 5. 按源深度取用三档纹理

[glassFrostTap](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Shaders/TheseusShaders.metal#L708-L731)使用深度连续控制。sat 表示裁到 0..1，a 为 0..1 的 Tint 谱值。

```text
frost(q,d,p0,filled):
    if d < 0: r = 1
    else if d < P: r = mix(0.5,0.025,d/P)
    else: r = mix(0.025,0.05,sat((d-P)/max(P*S/2-P,1)))
    m = sat((P*σ(r)-P*σF)/max(P*(σC-σF),0.001))
    T = mix(F(q),C(q),m)
    if not filled: return T
    L = B(p0)
    M = dark ? min(T,L) : max(T,L)
    b = min(0.9,0.675+0.45*a)
    return mix(mix(T,M,b),L,a)
```

min/max 逐通道。参数公式见[配置中的 frost](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Core/TheseusConfiguration.swift#L942-L954)。例如 a=0.5、T=0.2、L=0.8，浅色先得到 0.74，再得到 0.77。深色先保留 0.2，再得到 0.5。这是明暗细节保留率不同的直接原因。F 和 C 之间对标准差做线性权重混合，所得图像一般不等价于单次可变 σ 高斯。

[面色矩阵](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Shaders/TheseusShaders.metal#L681-L693)和[常量](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Core/TheseusConfiguration.swift#L913-L939)作用于上一步返回值。令 `Y(c)=dot(c,(0.2126,0.7152,0.0722))`，先把输入 c 限到 0..1。下面用黑位 B₀、白位 W₀、饱和度 s、亮度上限 K、填色 J 和覆盖 b。

| 外观 | B₀，W₀，s，K | J，b |
|---|---|---|
| 浅 | 0.4，1.03，1.2，0.94 | 白色，a≤0.5 时 0.4a，否则 0.2+0.6(a−0.5) |
| 深 | 0.125，1.125，1.3，0.5625+0.03·max(0,0.5−a) | 灰度 0.25·abs(a−0.5)，覆盖 max(0,a−0.5) |

```text
y = Y(c)
t = sat(1-(1-K)*y)
v = B₀ + (W₀-B₀)*t*y + t*(1+0.3*(1-t))*(c-y)
face = mix(Y(v)+s*(v-Y(v)),J,b)
```

若 c 为中灰 0.5、外观浅且 a=0.5，t=0.97，v=0.70555，最终 0.76444。这里先作亮度弯曲再保留色差，过早裁剪会损失亮色。Metal 版最后合成才裁剪输出。

## 6. 内暗环、侧带、投影与定向亮线

以下重建[边缘参数与合成函数](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Shaders/TheseusShaders.metal#L637-L679)、[最终合成](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Shaders/TheseusShaders.metal#L733-L815)及[轮廓外分支](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Shaders/TheseusShaders.metal#L1571-L1580)。默认不加品牌着色。

1. 覆盖率 `A=sat(0.5−frameD/fw)`。内暗环把光学框向下平移 7.98 pt，求新距离 Dᵣ。令 `G(x)=1/(1+exp(−1.702x))`。暗环强度 `R=sat(1.024[G(−Dᵣ/(5.36P))−G((−4.05P−Dᵣ)/(5.36P))])`。主体乘 `1−0.06R`。两条软边界做差就能得到有厚度的环。
2. 投影向下平移 8.03 pt 计算距离 Dₛ。`x=Dₛ/max(Pσs,0.5)`。x≥2 时清零，否则强度为 `amount·0.5·erfc(x/√2)`，源码以多项式近似。`amount=0.3·mix(0.04,深色取0.6或浅色取0.4,sat((S−64)/96))`。见[不透明度](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Core/TheseusConfiguration.swift#L797-L816)和[偏移及模糊](https://github.com/valzevul/Theseus/blob/71ca1c127a4e7fe3387361f160c4890dbd427f66/Sources/Theseus/Core/TheseusConfiguration.swift#L1029-L1035)。S=48 时等于 0.012。
3. 令 back 为原背景，在 −1 px<frameD<3P 范围取半分辨率观感的近似 H，其余 H=back。近似也可直接按原函数用最近点采 5×5，权重为向量 [1,4,6,4,1] 的外积除以 256。这里先转线性光再平均，最后转回 sRGB。`c=cos(浅色1.85005或深色1.30900)`，`E=(1−A)·sat((0.5333P−frameD)/fw+0.5)`。针对 n.x 与 −n.x 各算 `v=sat((方向值−c)/(1−c))E`，两次 `v/(1+0.5(1−v))` 求和得侧带强度 b。
4. 外侧颜色 `O=(1−drop)·mix(H,min(face(H),H),b)`。先混合 `C=mix(O,body·(1−0.06R),A)`，再 `C=C·(1−0.3b(3−2C))+(1−A)(1−drop)(1−b)(back−H)`。最后一项把低通引起的背景清晰度损失补回来。在 A=b=drop=0 时必须返回 back。
5. 令 s=−frameD。亮度函数输入高度 h、角度门限 c、重映射系数 k、曲率 m 和朝向 f。令 `t=sat(s/h)`，`profile=m<0 ? 1−t : mix(t<1?1:0,1−t,m)`。算 `v=sat(s/fw+0.5)·sat((h−s)/fw+0.5)·profile·sat((f−c)/(1−c))`，返回 `v/(1+k(1−v))`。分别对 f=±n.y 累加窄线 (P,0.173648,0,0.75) 和宽光 (8P,0.615661,11.333333,−1) 的结果得到 l。目标高光色 `V=clamp(0.9117·mix(Y(C),C,1.2905)+0.1471,−0.75,1)`。输出 `sat(C+l(V−C))`。
6. 玻璃函数内部已经合成过背景，返回不透明颜色。到绘制外沿才按羽化宽度 w 使用 `sat(0.5−dist/w)`，w=0 时硬切。绘制范围外只输出黑色投影及其 alpha。把主体再按 A 混一次会在细边出现双重透明。需要独立可移动资产时，保留原始背景和捕获位置，才有条件重算这一层。

## 7. 复建检查

- 裁剪实验取宽 10、高 6、有效区域 [2,8)×[1,4) 的源图。填充后左上角应等于原 (2,1)，右下角等于原 (7,3)。若只补了行的中间部分，四角会发黑。
- 48 pt 短边上，向内 6 pt 时 `fall(0.5)=0.133975`，内向偏移 3.21539 pt，外向权重为零。向内 0.5 pt 时，外向权重 0.3。若光学参数保持不变，把 P 从 2 换成 3，位移的 pt 值不应变。
- 取常色输入，三张模糊图应完全相等。用前述中灰值检查 face，随后把窄线、宽光、内暗环、侧带按次序打开。纹理空白区仅靠照明也应出现上下亮、两侧暗的轮廓。
- 对细条纹单独输出 F、C、B。若 B 跟随折射变形，检查填充图是否误用了 q。若仅在大倍率时 C 突然糊成一片，检查第 2 级纹理的 σ 是否漏除 4。

本文的数值检查由公式推算。没有运行 Xcode、Metal 或真机。项目还支持另一套版本预设、连续圆角、形状融合、前景图层及专用手势镜片。本文只选择普通玻璃胶囊的指定分支，不能将其颜色矩阵或投影参数直接当成所有模式的通用值。

---

[返回调研目录](../README.md)
