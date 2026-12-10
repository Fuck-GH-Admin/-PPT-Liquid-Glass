# Liquido · 用三张透明度遮罩给字形与任意图案加玻璃

[renancaraujo/liquido](https://github.com/renancaraujo/liquido) · 固定提交 [`ea6880246db6624eeedacb9666d39071dc9fad70`](https://github.com/renancaraujo/liquido/tree/ea6880246db6624eeedacb9666d39071dc9fad70)（2025-06-20）· [MPL-2.0](https://github.com/renancaraujo/liquido/blob/ea6880246db6624eeedacb9666d39071dc9fad70/LICENSE)

该 Flutter 实验把字形、容器或任意子控件画成遮罩，用两种模糊半径分别控制折射和边缘明暗。它无需距离变换或曲线法线。代价是折射方向受包围盒中心支配，字形内孔和凹边看起来会与真实透镜不同。本篇为固定源码静态复建，数值自检来自公式，未在 Impeller 真机验证。

## 1. 先准备四个输入

[`glass.dart`](https://github.com/renancaraujo/liquido/blob/ea6880246db6624eeedacb9666d39071dc9fad70/lib/src/glass.dart#L179-L445) 提供三条入口。默认容器用纯黑实心超椭圆圆角轮廓，圆角参数 30 逻辑单位，可改形状。文字入口用真实字体和排版重新绘制黑色字形，移除背景、阴影、装饰色，把相同文字以透明方式留在内容位置维持布局。自定义入口独立接收遮罩和前景。**玻璃文字**的字形内部显示折射结果，**带文字的玻璃**则应使用容器遮罩，把文字留到最后绘制。

[`RenderGlass` 与 `_GlassFilterLayer`](https://github.com/renancaraujo/liquido/blob/ea6880246db6624eeedacb9666d39071dc9fad70/lib/src/glass_render_object_widget.dart#L530-L625) 先排版实际前景，再将遮罩紧约束到同一大小。将逻辑矩形的 x、y、宽、高乘设备像素比 ρ 传给着色器。遮罩绘制画布缩放 ρ，纹理宽高对 `ρ × 逻辑尺寸` 向下取整。每次进入这一组合路径均重新构造三张遮罩，释放旧图像。其余浮点参数由 Dart 直接传值，没有把背景 `blurSigma` 再乘 ρ。

| 槽 | 记号 | 语义 | 用途 |
|---|---|---|---|
| 0 | B | 引擎提供的背景纹理，尺寸 S | 最终颜色采样 |
| 1 | M | 原始遮罩 | 是否进入效果分支，只检查 alpha>0 |
| 2 | E | M 由宿主按 `refractionBorder` 做双轴模糊 | 控制边缘折射幅度 |
| 3 | L | M 独立按 sigma=5 做模糊 | 控制亮度补偿、高光、暗边 |

后两张均由 M 对应的原始内容单独生成。取样只用 alpha，RGB 不影响光学。`L` 不叠加 `E` 的模糊。在独立光栅实现中，可先向外填透明像素再卷积裁回，避免实心遮罩被边缘复制变成全 1。Flutter 的滤镜受画布缩放影响，调试时先取 ρ=1。

[参数默认值](https://github.com/renancaraujo/liquido/blob/ea6880246db6624eeedacb9666d39071dc9fad70/lib/src/glass_options.dart#L182-L193) 为 `blurSigma=10`、对比度与饱和度均为 1、颗粒和亮度补偿均为 0、中心与边缘倍率均为 1、`refractionBorder=0`，不着色、无外阴影。默认实心区几乎无额外边缘位移。可将折射边带调为 4，模糊调为 0，观察纯位移。

## 2. 从遮罩到取样位置

对照 [`inMaskRegion`](https://github.com/renancaraujo/liquido/blob/ea6880246db6624eeedacb9666d39071dc9fad70/shaders/liquido_impeller.frag#L122-L163)。把归一化过程分成组件和底图两种坐标，所有向量除法逐分量执行。令 p 为片元像素坐标，o、s 是组件左上位置和尺寸，S 是整张输入纹理的像素尺寸。`sat` 限制到 [0,1]，`lerp(a,b,t)=a+(b−a)t`。

```text
u = p / S
v = (p − o) / s
if v outside [0,1]² or alpha(M,v) <= 0:
    preserve backdrop                                    # 下文的确定性修正
c = (o + 0.5·s) / S
r = length(v − 0.5)
t = sat(1 − r)
t = t²·(3 − 2·t)
k = lerp(1/edgeScale, 1/centerScale, t)
u0 = c + (u − c)·k
e = min(sat(1 − alpha(E,v))^0.9, 0.7) · 1.42857 · r^0.1
a = −atan2(v.y − 0.5, v.x − 0.5)
u1 = u0 + 0.08·e·(−cos(a), sin(a))
color = grainBlur(B, u1)
l = 1 − alpha(L,v)
apply tint, brightness, highlight and shadow (section 4)
```

倍率使用倒数，因此倍率大于 1 时取样点向中心靠拢，视觉上放大。`r` 没有除以中心到边缘的距离。右侧中点 r=0.5 时，倍率插值 t 仍为 0.5。0.08 按整张输入纹理 UV 解释，最大位移量随输入分辨率和宽高比变化。在非正方形组件里，归一化后指向中心的方向，换回物理像素后未必指向真正中心。

## 3. 复建颗粒与模糊

对应 [`noise`、`blurAndOtherStuff`](https://github.com/renancaraujo/liquido/blob/ea6880246db6624eeedacb9666d39071dc9fad70/shaders/liquido_impeller.frag#L31-L112)。令 `N(x)` 为二维值噪声。每个整数格点 p 的散列先计算 `q=fract(p⊙(123.34,456.21))`，之后把标量 `dot(q,q+45.32)` 加到 q 两轴，再取新 q 两分量乘积的小数部分。对周围四格点的散列值，以局部小数 f 经过 `f²(3−2f)` 后的分量作双线性插值。若要比对图案，需固定浮点精度及 uv 对齐。

令 I 为颗粒强度，`z=1.2·u1⊙S`，从三倍频层计算颗粒量。

```text
n = N(z)
n0 = 0.5 + 0.5·sign(n−0.5)·abs(2n−1)^0.9
g = I·[0.7n0 + 0.3·(0.4N(2z)+0.3N(4z))]
```

- `blurSigma<0.1` 时，只取 `B(u1).rgb+0.2g`，保留 `B(u1).a`，跳过模糊路径内的对比度及饱和度。但后面的着色和灯光仍执行。
- 否则枚举整数二维偏移 `i∈[−6,6]²`。设 `a=(i/6+u1)⊙S`，`j=2·(N(0.2a),N(0.2a+(3.14,2.71)))−1`。像素偏移 `Δ=(i+8.4g·j)·blurSigma/6`。
- 权重 `w=exp[−5·dot(i,i)/36·(0.8+0.4I·N(0.6a))]`。跳过 `w≤0.001`，累加 `w·B(u1+Δ/S).rgb^2.2` 并除以有效权重和。最大 169 个候选点。`blurSigma` 在此决定格点间距，不能直接当作标准高斯核的 σ。
- 对结果 C 执行 `C=0.5+contrastBoost·(C−0.5)`，计算 `Y=dot(C,(0.299,0.587,0.114))`，接着 `C=Y+saturationBoost·(C−Y)`。最后 `C=[C·(1+0.1g²)]^(1/2.2)+0.2g+0.025`。alpha 取中心 `B(u1).a`，周围透明度不参与平均。

此处的 0.025 是源码中两个常数之和。即使颗粒强度为零，模糊开启与关闭的亮度仍有台阶。原函数形参接收边缘强度，但没有在内部使用它，不能据此推断模糊半径随边缘变化。

## 4. 着色与边缘明暗

取上一步 RGB 为 C。按下列顺序逐步原位更新，不要先把阴影和高光合成一个权重。

1. 每通道以 x 为原色、b 为 tint 色。若 `b<0.5`，柔光值为 `x−(1−2b)x(1−x)`，否则为 `x+(2b−1)(sqrt(x)−x)`。按 `tintAlpha·(1+e)` 从 C 混到柔光值。此权重可能超过 1。
2. 亮度参数 Bc 产生系数 `π·abs(Bc)·(1+l)/9`。Bc 非负时向白色 1 插值，负时向 −1 插值。负值路径确实以 −1 为目标，黑色 0 会得到较弱的暗化。
3. 令 `k=0.5·l·r`。先以 `k·sat(sin((a+π/1.8)·1.8))` 向白色插值，再以 `k·sat(cos((a−π/2.7)·2))` 向黑色插值。
4. 选用 [外阴影路径](https://github.com/renancaraujo/liquido/blob/ea6880246db6624eeedacb9666d39071dc9fad70/lib/src/glass_render_object_widget.dart#L289-L348) 时，用遮罩限制前景，平移与模糊另一份遮罩并用阴影色填充，最后减掉原始遮罩内部的阴影，留下轮廓外部分。独立实现对应覆盖率近似为 `blur(M shifted)·(1−M)`。

## 5. 检查点与原实现边界

| 输入 | 应观察到 |
|---|---|
| `S=(400,200)`，组件占满底图，`v=(0.9,0.5)`，`alpha(E)=0.5`，两倍率 1 | `e≈0.698523`，u1.x≈0.844118，向左取 22.3527 px |
| I=0，模糊开启 | 169 个候选位置中有 165 个通过权重门限 |
| 纯灰输入 0.5，其他默认参数，`alpha(L)=1`，完全不透明 | 模糊路径约 0.525，关闭模糊时 0.5 |
| 字母 O 的中心孔洞 | 目标行为是显示原底图。用其检查遮罩外分支是否被可靠初始化 |
| 宽度翻倍但组件与贴图等比例缩放 | 在 E 的 alpha 保持不变的对应位置，x 向折射像素距离也翻倍 |

**复建时需显式决定的修正。** [原片元入口](https://github.com/renancaraujo/liquido/blob/ea6880246db6624eeedacb9666d39071dc9fad70/shaders/liquido_impeller.frag#L165-L178) 未给局部输出颜色初值，遮罩外路径可能无赋值。可靠实现应先填原底图，独立透明层则填透明黑。原版只使用 `M.a>0` 作为门限，建议抗锯齿时再以 M.a 混合，并把该改动记为差异。中心处手动令径向位移为零，避免 `atan2(0,0)`。不要传零倍率。过大的对比度、饱和度会产生负值，实用移植可在非整数幂前夹到非负。底图边界由纹理采样器控制，源码未自行指定越界策略，独立测试宜从双线性夹取开始。

独立重建的关键是三张遮罩、两种坐标系、固定 UV 比例、颗粒扰动与后处理的先后关系。它允许同一套逻辑处理文本和图案，但只能从模糊 alpha 得知边缘强弱，无法推导每个孔洞的真实外法线。

---

[返回调研目录](../README.md)
