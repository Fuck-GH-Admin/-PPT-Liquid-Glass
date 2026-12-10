# liquidglass · 用实测的采样位置重建折返、清晰度与明暗响应

[shayann07/liquidglass](https://github.com/shayann07/liquidglass) · 固定提交 [`9effb52bcb9d36e8048666b935f9d4ac46b99b47`](https://github.com/shayann07/liquidglass/tree/9effb52bcb9d36e8048666b935f9d4ac46b99b47)（2026-11-18）· [Apache-2.0](https://github.com/shayann07/liquidglass/blob/9effb52bcb9d36e8048666b935f9d4ac46b99b47/LICENSE) · [第三方说明](https://github.com/shayann07/liquidglass/blob/9effb52bcb9d36e8048666b935f9d4ac46b99b47/NOTICE)

这个项目最值得单独研究的是一套校准方法。它把“边缘这条亮线从哪里来”拆成两个可量化的问题。先确定屏幕上的像素对应背景中的哪一行，再确定这行在玻璃中能保留多少明暗和色彩。本文重建 Kotlin 共享着色器中 `GlassStyle.inApp` 和 `toolbar` 的实测静止胶囊路径，并给出拖动折返和按住透镜的差别。关掉触点变形、轮廓组合、外描边、动态对比度等独立效果，保留边缘定向高光。仓库还有多端移植、变形动力学和文字语义分层，本文未覆盖其余全部分支。

## 1. 把实测、拟合与实现分开

作者的[早期测量记录](https://github.com/shayann07/liquidglass/blob/9effb52bcb9d36e8048666b935f9d4ac46b99b47/docs/research/reference-measurements.md#L1-L84)区分了 1170 × 2532、3 px/pt 的静态截图与 720 × 1558 的压缩视频。单像素剖面优先从原尺寸静帧读。视频适合看按下和释放分别经历几帧，编码、缩放和帧采样都会改变边缘。早期记录里一个深色条在黑底上的响应约 20/255，透过它的背景对比保留约 64%。用简单覆盖模型 `Yout=(1−a)Yin+aT` 解释这两点会得到 `a=0.36`、`T=20/0.36≈55.56` 级。它能解释两点，无法决定中灰的曲线和细线的衰减。当前版本有独立的细节项和色调弯曲项。

本篇表格来自[实际运行的查表函数](https://github.com/shayann07/liquidglass/blob/9effb52bcb9d36e8048666b935f9d4ac46b99b47/liquidglass/src/commonMain/kotlin/com/wexpa/liquidglass/GlassRestMap.kt#L47-L120)。最外 6 个结点取自 Safari 胶囊，作者报告有 890 个显示位置与源位置的对应样本，其余结点来自 Photos 工具条的拟合。[预设入口](https://github.com/shayann07/liquidglass/blob/9effb52bcb9d36e8048666b935f9d4ac46b99b47/liquidglass/src/commonMain/kotlin/com/wexpa/liquidglass/GlassStyle.kt#L1103-L1191)会用 `towardLab` 重新赋值，后一次赋值优先。直接读取 `inAppEarlier` 中旧的底色和细节比例会得到另一套结果。项目报告的设备、误差和样本数量在本次没有独立复测。这是一套能重建该开源实现的有效模型，无法据此断定系统内部使用了同一种材质。

## 2. 可复现实验与坐标约定

设背景为已合成的不透明 sRGB 图，颜色按 0 到 1 的编码值计算。画一个宽 600、高 144 px 的胶囊，四角半径 R=72 px，设备密度 ρ=3 px/dp。每个输出像素以中心采样。长边水平，y 向下。手动给定折射带 W=0.6R=43.2 px。所有位置偏移均在源像素坐标系完成。令 `S(a,b,x)` 为先把 `t=(x−a)/(b−a)` 限制到 0..1 再计算 `t²(3−2t)` 的平滑函数。下文统一写成 a<b。

1. 将像素坐标减去组件中心得 p，组件半尺寸 h。按象限选左上、右上、右下、左下圆角值 r，限制到短半轴 H。令 `q=abs(p)−h+r`。圆角的有符号距离 `d=length(max(q,0))+min(max(q.x,q.y),0)−r`，内部为负。深度 `z=max(−d,0)`，覆盖率 `A=clamp(0.5−d,0,1)`。A=0 可直接跳过。这里故意用 1 px 线性抗锯齿。
2. 两个 q 分量都为正，外法线 n 为 `sign(p)·normalize(q)`，这里的乘法逐分量进行。否则选 q 较大的轴，按 p 对应分量符号朝外，符号零取正。超椭圆角可把长度改为 `L=(qx^m+qy^m)^(1/m)`，以 `((qx/L)^(m−1),(qy/L)^(m−1))` 单位化求法线。本文 m=2。解析法线适用于无融合且 W<0.75H 的普通形状。更宽的带可能碰到中轴，备用路径以 `ε=clamp(0.3W,1,16)` 在 x、y 分别做 ±ε 距离差得 g，`n=g/max(|g|,10⁻⁵)`，再给位移乘 `S(0.15,0.8,|g|/(2ε))`。解析路径此系数为 1。
3. 圆角权重 `C=S(−max(0.2r,1),0,min(qx,qy))`。实测表额外使用 `Crest=mix(C,1,S(0.9,1,min(r1,r2,r3,r4,H)/H))`。因此完整胶囊的直边与圆头都用同一张表。普通小圆角面板只在拐角附近使用。漏掉此步，横穿胶囊的文字会在直边接近圆头时突然拐弯。

参见[解析法线](https://github.com/shayann07/liquidglass/blob/9effb52bcb9d36e8048666b935f9d4ac46b99b47/liquidglass/src/commonMain/kotlin/com/wexpa/liquidglass/GlassNormalSource.kt#L18-L73)、[覆盖与备用法线](https://github.com/shayann07/liquidglass/blob/9effb52bcb9d36e8048666b935f9d4ac46b99b47/liquidglass/src/commonMain/kotlin/com/wexpa/liquidglass/GlassShaderSource.kt#L370-L439)、[直线和圆角的权重](https://github.com/shayann07/liquidglass/blob/9effb52bcb9d36e8048666b935f9d4ac46b99b47/liquidglass/src/commonMain/kotlin/com/wexpa/liquidglass/GlassSourceMapSource.kt#L60-L84)。上述圆角几何是所选分支，融合轮廓和大范围穹顶另有专门计算。

## 3. 从屏幕深度查到背景深度

显示深度 `z` 向内为正。定义 `u=clamp(z/W,0,1)`。查表返回 `v=s/W`，其中 s 为对应的源深度。下表把源码无量纲数折回参考图像素，便于逐行画图验证。两列为一组，单位都是参考 px。运行时两列都除以 43.2，绝不能把输出列当作位移。

| 屏幕 z | 背景 s | 屏幕 z | 背景 s | 屏幕 z | 背景 s |
|---:|---:|---:|---:|---:|---:|
|0.5|61.000|6|37.839|15|28.586|
|1.5|53.100|7|35.557|19|27.767|
|2.5|48.200|8|33.880|23|28.075|
|3.5|44.300|9.5|32.050|27|29.458|
|4.5|41.800|11|30.728|31.5|32.196|
|5.5|39.400|13|29.459|36|36.000|

按列组连续读。小于第一个输入，维持第一个输出。到倒数第二个输入前逐段线性插值。最后一段用三次 Hermite，进入时沿前一段的斜率，离开时斜率刚好为 1。其后 `v=u`。这样进入清晰中心时位置和一阶导数都不会跳。另一个半径只需重新计算 W，继续按相同 u 查无量纲表。这项尺度外推属于作者的设计选择。最外 1.5 px 的消隐仍按实际像素执行。

```text
function lookup(u):
    x = 43.2 * u
    if x < 0.5: return 61 / 43.2
    if x >= 36: return u
    if x < 31.5:
        choose adjacent rows (a,b),(c,d) with a <= x < c
        return mix(b,d,(x-a)/(c-a)) / 43.2
    h = 4.5
    t = (x-31.5) / h
    m = (32.196-29.458) / h
    s = (2*t³-3*t²+1)*32.196 + (t³-2*t²+t)*h*m
    s += (-2*t³+3*t²)*36 + (t³-t²)*h
    return s / 43.2
```

`z=19` 附近源深度最小。在此前 v 随 u 下降，背景方向颠倒。之后 v 上升，同一条线可按正向再次出现。按单调曲线平滑整张表会丢掉这种双像。源码把 Kotlin 表转换成着色器文本，CPU 检验和 GPU 采样共享一套定义。表中的舍入误差与原始六位小数常量约在 0.001 参考 px 以内。

## 4. 三种状态与取样方向

[状态映射实现](https://github.com/shayann07/liquidglass/blob/9effb52bcb9d36e8048666b935f9d4ac46b99b47/liquidglass/src/commonMain/kotlin/com/wexpa/liquidglass/GlassSourceMapSource.kt#L31-L120)和[位移及色散执行顺序](https://github.com/shayann07/liquidglass/blob/9effb52bcb9d36e8048666b935f9d4ac46b99b47/liquidglass/src/commonMain/kotlin/com/wexpa/liquidglass/GlassShaderSource.kt#L524-L603)综合起来如下。先取形成度 f、按住程度 l 在 0..1 之间，材质完全出现，额外镜面、底部缩带和只折射端部的选项先关闭。

| 状态 | 归一化源深度 v |
|---|---|
| 静止 | 直线候选 `J=u+0.06(1−u)²`。若显式 edgeFold=a>0 则换成 `u+a(1−u)³`。静止值为 `mix(J,lookup(u),Crest)`。 |
| 拖动形成折返 | 完全形成值 F 在 `u<0.28` 时为 `0.71+1.2857(0.28−u)`，在 `[0.28,0.52)` 为 0.70，在 `[0.52,0.9)` 为 `0.71+0.5(u−0.52)`，之后为 u。用 f 将静止值过渡到 F。源码两处约 0.01 的台阶需要保留。 |
| 按住透镜 | 材质路径 `v=u+l·(1−S(0.25,0.75,u))·(0.3u−0.29)`。文字的连续版本将区间缩为 0.45..0.55。旧硬切对应函数在 u<0.5 时取 `1.3u−0.29`，否则取 u。三者在中带的响应不同。 |

```text
shift = (z < W) ? W*v - z : 0
if mode != held: shift = max(0,shift)
shift *= axisFade * S(0,1.5,z)
green = base - n*shift
bend = clamp(abs(shift)/W,0,1)
```

`base` 为当前输出像素在背景中的位置。顶部法线 (0,−1)，正 shift 向下读取。按住模式允许负 shift，录制范围必须包含形状外侧。拖动折返的色散区权重 `M=f·(1−S(0.24,0.32,u))`。令 `δ=4·aberration·abs(shift)·M`，R、B 沿同一法线取样深度偏移分别为 `max(0,shift+δ)`、`max(0,shift−δ)`。按住材质把 M 换为 l，交换红蓝的正负并把下限放宽至 `−max(pad,W)`。若 `rimSoft·bend>0.05`，每个通道在其原采样处及沿法线正负 `rimSoft·bend` 的两点等权平均。静止测试取色散和 rimSoft 均为 0。

## 5. 同一张背景，两种频率，两个坐标

[宽核读取](https://github.com/shayann07/liquidglass/blob/9effb52bcb9d36e8048666b935f9d4ac46b99b47/liquidglass/src/commonMain/kotlin/com/wexpa/liquidglass/GlassShaderSource.kt#L338-L345)使用未折射坐标 base，在源图 1/4 尺寸的模糊副本中读取。可把它单独存成纹理。原项目将其拼在清晰图下方，纵坐标加起始行。目标高斯标准差为 15.5 dp，ρ=3 对应原图 46.5 px、四分之一图 11.625 px。独立实现若用可分离高斯，可取每侧 ceil(3σ) 的核并按权重和归一化，这是本文给出的近似。将输入向外多取至少 3σ，超出真实背景则延伸边缘。清晰图和模糊图采样先限制到各自有效区域，预乘色在 α>0.004 时除以 α，否则使用指定基底色。

[细节副本](https://github.com/shayann07/liquidglass/blob/9effb52bcb9d36e8048666b935f9d4ac46b99b47/liquidglass/src/commonMain/kotlin/com/wexpa/liquidglass/GlassShaderSource.kt#L264-L271)在折射后的 green 取样。取 `r=(ρ/3)u`，小于 0.25 px 用中心，否则只取水平和竖直各 ±r 的四点均值，无中心项。对 ρ=3、u=1 的水平或竖直周期 P 正弦条纹，振幅保留率是 `(1+cos(2π/P))/2`。这能在不执行大核卷积的前提下验证细节核。项目在宽核模式只加回锐利颜色相对中心样本的差，整张锐图混回会使边界出现生硬台阶。

```text
B = wideGaussian(base)
Q = original(green)
sharp = combineRGB(redSample, greenSample, blueSample)
w = S(0.02,0.10,max(k,abs(c)))
soft = mix(sharp,fourTapOrCenter(green,r),w)
D = soft + (sharp-Q)*(1-u)²
X = B + k*(D-B) + c*abs(D-B)
```

上述实现限定宽核 σ≥2 px，参见[实际混合路径](https://github.com/shayann07/liquidglass/blob/9effb52bcb9d36e8048666b935f9d4ac46b99b47/liquidglass/src/commonMain/kotlin/com/wexpa/liquidglass/GlassShaderSource.kt#L605-L663)。Tint 滑杆在 0、50、100 间分段线性插值。以下四项来自[材质常量及拟合说明](https://github.com/shayann07/liquidglass/blob/9effb52bcb9d36e8048666b935f9d4ac46b99b47/liquidglass/src/commonMain/kotlin/com/wexpa/liquidglass/GlassMaterial.kt#L61-L112)。弯曲项和抬升项用 8 位灰度级列出，应用前除以 255。

| 外观与 Tint | 细节 k | 单侧增益 c | 色层透明覆盖强度 a | 弯曲 b×255 | 抬升 L×255 |
|---|---:|---:|---:|---:|---:|
| 深 0 |0.663|−0.336|0.401|101.6|31.72|
| 深 50 |0.277|−0.220|0.3985|101.01|31.72|
| 深 100 |0|0|0.703|49.8|31.72|
| 浅 0 |0.664|0.334|0.382|0|5.5|
| 浅 50 |0.273|0.220|0.498|0|5.5|
| 浅 100 |0|0|0.682|0|5.5|

深色 50 时正向细节只保留 `k+c=0.057`，负向细节保留 `k−c=0.497`。同一灰底上的白字和黑字穿透率明显不同。把 k 当成统一透明度无法复原这一点。

## 6. 灰度、色度与边缘合成

设深色目标 T=0，浅色 T=1。分通道计算 `P=(1−a)X+aT+b·x(1−x)+L`，其中 `x=clamp(X,0,1)`。取 `y=dot(x,(0.2126,0.7152,0.0722))`，`dC=x−y`。按[色度常量](https://github.com/shayann07/liquidglass/blob/9effb52bcb9d36e8048666b935f9d4ac46b99b47/liquidglass/src/commonMain/kotlin/com/wexpa/liquidglass/GlassMaterial.kt#L160-L183)和[实际修正](https://github.com/shayann07/liquidglass/blob/9effb52bcb9d36e8048666b935f9d4ac46b99b47/liquidglass/src/commonMain/kotlin/com/wexpa/liquidglass/GlassShaderSource.kt#L705-L742)逐通道调整。

```text
dark:  g0=(1.317,1.256,1.314)   g1=(-0.427,-0.351,-0.429)
light: g0=(0.988,0.952,0.979)   g1=(-0.076, 0.028,-0.045)
weight = min(abs(c)/0.22,1)
P += weight*dC*(g0+g1*y-(1-a)-b*(1-y-x))
```

灰色像素 dC=0，所以可先验证灰阶，再看彩色。该模型基于 sRGB 编码值拟合，在另一个颜色空间直接套同一表会改变观感。尤其要避免对已线性化图像再套此曲线。

选[应用内预设](https://github.com/shayann07/liquidglass/blob/9effb52bcb9d36e8048666b935f9d4ac46b99b47/liquidglass/src/commonMain/kotlin/com/wexpa/liquidglass/GlassStyle.kt#L1152-L1166)的高光，光向取正上方。带宽 V=1.33ρ，峰位 P₀=0.25V。在 ρ=3 时 P₀≈0.998 px，大于 0.5 px，使用珠状高光曲线 `H=S(0,P₀,z)·(1−S(P₀,V,z))`。双向光等强，主高光为 `0.25H·|n.y|⁶`。将此项等量加在三个通道，暂关其他发光和暗边。最终输出 `(A·clamp(RGB,0,1), A)`，在预乘模式合成。若测试较低密度使 P₀<0.5 px，项目会切到倒角函数，关闭外描边时带宽曲线为 `1−S(0,V,z)`。详见[高光及轮廓](https://github.com/shayann07/liquidglass/blob/9effb52bcb9d36e8048666b935f9d4ac46b99b47/liquidglass/src/commonMain/kotlin/com/wexpa/liquidglass/GlassShaderSource.kt#L744-L868)和[输出](https://github.com/shayann07/liquidglass/blob/9effb52bcb9d36e8048666b935f9d4ac46b99b47/liquidglass/src/commonMain/kotlin/com/wexpa/liquidglass/GlassShaderSource.kt#L907-L915)。

## 7. 可以独立检查的数值和图案

| 输入 | 预期 | 不符合时先检查 |
|---|---|---|
| R=72，静止，z=0.5 px | 表给出 s≈61，实际偏移约 `60.5×7/27=15.685` px，实际源深度 16.185 px | 是否漏掉最外 1.5 px 的消隐 |
| 同上，z=19 px | 源深度 27.767，向内偏移 8.767 px | 是否误用绝对源深度做偏移 |
| 同上，z=36 px | 位移归零，左右斜率向 1 接合 | 是否使用最后一段 Hermite |
| 形成度 1，u=0.4 | 读取 0.70W，向内 0.30W | 是否混入了静止表 |
| 按住度 1，u=0.1 | v=−0.16，向外 0.26W，W=43.2 时约 11.232 px | 是否把负偏移裁为 0 |
| 中心纯灰 0.5，Tint 50 | 深色约 133.664/255，浅色约 196.495/255 | 抬升和曲率单位、色域 |
| 四点核单独输出，P=2、4、6、8 px | 分别保留 0%、50%、75%、85.36% 的正弦振幅 | 核是否混入中心点、波长和半周期是否混用 |

建议按顺序导出深度、查表值、最终位移、细节副本、宽核、弯曲后灰阶、高光与最终合成。再画一条沿 y 移动的横线，在相同显示行记录其响应峰值。若只见一次线条，先查采样方向和是否误将映射单调化。换不同的纯灰阶后，位移应保持不变。由此可以把几何偏差和材质偏差分开判断。

以上数值是该分支的公式推算，未在真实设备上逐像素比对。跨后端的模糊边界、项目其他预设、原生显示色域和运动期间的评分不在验证范围内。移植源码时要同时检查本项目的许可及 NOTICE 中列明的依赖和来源。

---

[返回调研目录](../README.md)
