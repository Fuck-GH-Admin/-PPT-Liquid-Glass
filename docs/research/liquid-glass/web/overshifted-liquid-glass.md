# OverShifted/LiquidGlass ｜用超椭圆与径向压缩近似玻璃边缘

[固定提交](https://github.com/OverShifted/LiquidGlass/tree/3797fa541c1f026c521a75885ee271f03bdf9f0f) · `3797fa541c1f026c521a75885ee271f03bdf9f0f`（2026-05-23） · [MIT，Sepehr Kalanaki](https://github.com/OverShifted/LiquidGlass/blob/3797fa541c1f026c521a75885ee271f03bdf9f0f/LICENSE)。图像资源另有来源说明，复建测试用自制格纹即可。依赖的 [OverEngine 子模块](https://github.com/OverShifted/LiquidGlass/blob/3797fa541c1f026c521a75885ee271f03bdf9f0f/.gitmodules) 固定在 `1a460cade8d0162a0040b871cda2e23ba66c4547`。

这个 OpenGL 示例把折射简化为一项径向缩放。一次预模糊后，玻璃内部每个片元只再读一次背景。沿物体中心到当前像素的方向，越接近边缘，采样点越往中心拉。加上有方向的明暗与微弱噪声，就能看到玻璃边。该方案可作为低成本预览的对照。预模糊仍须处理整幅底图，耗时需要按真实分辨率测量。

## 1. 哪组参数才生效

对照 [LiquidGlass.h](https://github.com/OverShifted/LiquidGlass/blob/3797fa541c1f026c521a75885ee271f03bdf9f0f/src/LiquidGlass.h)、[构造与 UploadAllUniforms](https://github.com/OverShifted/LiquidGlass/blob/3797fa541c1f026c521a75885ee271f03bdf9f0f/src/LiquidGlass.cpp#L11-L118)、[主着色器](https://github.com/OverShifted/LiquidGlass/blob/3797fa541c1f026c521a75885ee271f03bdf9f0f/assets/shaders/BatchRenderer2D.glsl#L72-L186)。初始化和手动重载时 C++ 重新上传参数。直接拷贝着色器内的初始值会得到另一种效果。

| 参数 | 宿主启动值 | 功能 |
|---|---|---|
| n = powerFactor | 3 | 超椭圆指数，界面范围 1.001…6 |
| a、b、c、d | 0.7、2.3、5.2、6.9 | 控制衰减幅度和快慢 |
| γ = fPower | 1 | 径向缩放幂，界面范围 −1.5…6，着色器独立初值为 3 |
| blurDownscaleFactor、blurIters、blurRadius | 0.5、1、2 | 模糊尺寸比例、水平与垂直的成对次数、偏移倍率 |
| noise | 0.06 | 灰度噪声峰峰值，着色器独立初值为 0.1 |
| glowWeight、glowBias | 0.25、0 | 明暗变化和整体偏置 |
| glowEdge0、glowEdge1 | 0.5、−0.5 | 实际上传顺序，存在可移植性问题，见第 4 节 |

## 2. 两张背景与坐标对位

[OnUpdate](https://github.com/OverShifted/LiquidGlass/blob/3797fa541c1f026c521a75885ee271f03bdf9f0f/src/LiquidGlass.cpp#L190-L252) 先把背景画到全尺寸帧缓冲，再把它送去模糊，最后把原图铺满屏幕，仅在玻璃区域读模糊图。两图都用槽位 5，在不同批次分别绑定。着色器分支 2 是普通全屏拷贝，分支 1 才是玻璃。

相机采用正交投影，初始窗口 1600×900，纵向世界尺寸 15，每世界单位 60 px。玻璃中心初始在画面中央，宽高均 3.5，投影约 210×210 px。背景图片按 10 个世界单位宽居中并保持原始比例，其余部分为 RGB=(0.1,0.1,0.1) 的清屏色。单测也可直接把一张同尺寸测试图当作已画好的背景帧。

[相机投影](https://github.com/OverShifted/OverEngine/blob/1a460cade8d0162a0040b871cda2e23ba66c4547/OverEngine/src/OverEngine/Scene/SceneCamera.cpp) 与 [四边形顶点写入](https://github.com/OverShifted/OverEngine/blob/1a460cade8d0162a0040b871cda2e23ba66c4547/OverEngine/src/OverEngine/Renderer/Renderer2D.cpp#L220-L255) 给出精确变换。OpenGL 屏幕左下为原点，y 向上。局部 UV 从左下 (0,0) 到右上 (1,1)，令 `p=2uv−1`。四边形左下和右上投影到标准化设备坐标后记 A、B，取 `M=(A+B)/2`、`H=(B−A)/2`。局部采样点 q 对应背景 UV 为 `0.5·(M+H⊙q)+0.5`，⊙ 为逐轴相乘。

若改写成二维图像处理，可直接用屏幕像素中心 C 和半宽高 h。输出位置 `P=C+h⊙p`，输入位置 `P′=C+h⊙q`。用左上原点的图像时将纵轴翻转一次到计算坐标，最后翻回图像行号。注意光照角和噪声坐标也要做转换。示例四边形旋转为 0，只传中心与两个轴的尺寸，一般旋转需改传完整二维基向量。

### 预模糊

[BlurPass.h](https://github.com/OverShifted/LiquidGlass/blob/3797fa541c1f026c521a75885ee271f03bdf9f0f/src/BlurPass.h) 搭配 [Blur.glsl](https://github.com/OverShifted/LiquidGlass/blob/3797fa541c1f026c521a75885ee271f03bdf9f0f/assets/shaders/Blur.glsl)。主着色器另有若干模糊辅助函数，实际玻璃分支并未调用它们。

- 默认用两张 800×450 暂存图。每轮取输入图的尺寸为 resolution，先水平写中间图，后垂直写最终图。第一轮输入为全分辨率底图，第二轮起用上一轮的缩小结果。两步共用本轮开始时上传的 resolution，第一轮纵向也除以 900。迭代次数为零时用零方向拷贝到缩小图，仍会发生缩放。
- 中心权重 0.1964825502，两侧各取三点，离中心的距离依次为 `(1.411764706,3.294117647,5.176470588)×blurRadius/对应轴resolution`，每侧权重依次为 0.2969069647、0.0944703979、0.0103813624。每个方向七次双线性纹理读取。
- [帧缓冲实现](https://github.com/OverShifted/OverEngine/blob/1a460cade8d0162a0040b871cda2e23ba66c4547/OverEngine/src/Platform/OpenGL/OpenGLFrameBuffer.cpp#L30-L53) 的彩色纹理是 RGBA8，缩放均用 GL_LINEAR。该处没有显式设置 wrap，按 OpenGL 初始状态会重复纹理。若上层没有额外覆盖，模糊核越过屏幕边界会读到对边。选择钳制可避免串色，但会改变原始边界条件。

## 3. 超椭圆距离与径向函数

设 `x=|p.x|, y=|p.y|`，固定半径 r=1。超椭圆隐函数 `F=xⁿ+yⁿ−1`，对它做一阶线性化，沿梯度走到零等值线的估计距离为

```text
D = F / (n·sqrt(x^(2n−2)+y^(2n−2)) + 0.00001)
若 D>0，保留原背景
s = −D
f = 1 − b·(c·e)^(−d·s−a)
q = p · f^γ
```

e 为自然对数的底。D 是无量纲的近边界距离近似。原点分母仅余 10⁻⁵，s 可达 100000，这不表示玻璃真的有那么厚。正常参数下指数项衰减为 0，中心仍稳定。长宽比变化会让同一个 D 对应不同屏幕像素宽度。

把函数改写成 `f=1−A·exp(−ks)`，其中 `A=b·(ce)^(−a)≈0.3601798`，`k=d·ln(ce)≈18.2757445`。默认在边缘 f≈0.6398202，深入约 0.054717 个归一化单位后压缩量降至边缘的 1/e。只有 A、k 两个组合量决定 f，四个滑块并非四个独立形变自由度。可以预存 A、k，再按 s 求一次指数。γ=0 且 f>0 时原坐标取样，γ<0 使采样点向外扩张，需留足背景范围。

## 4. 一次取样、噪声与有方向的边缘

参考 [LiquidGlass、Glow 与 rand](https://github.com/OverShifted/LiquidGlass/blob/3797fa541c1f026c521a75885ee271f03bdf9f0f/assets/shaders/BatchRenderer2D.glsl#L110-L201)。以下伪代码接在上节 q 之后，假定玻璃和背景使用同一个左下原点。`fract(x)=x−floor(x)`。

```text
u = (C+h⊙q)/屏幕尺寸
任一分量小于 0 或大于 1 → 返回不透明洋红色
color = 双线性读取预模糊底图(u)
z = 屏幕片元中心 P · 0.001
noiseValue = fract(sin(dot(z,(12.9898,78.233)))·43758.5453) − 0.5
α = atan2(p.y,p.x)，中心可令 α=0
t = clamp((s−edge0)/(edge1−edge0),0,1)
g = t²·(3−2t)
m = 1 + glowBias + glowWeight·sin(α−0.5)·g
输出 RGB = (color.rgb + noise·noiseValue)·m
输出 A = color.a
```

- 噪声是三个通道相同的屏幕固定颗粒。亮度乘法只作用于 RGB，亮侧更亮，逆侧会变暗。没有独立的环境反射贴图、分通道色散或投影。轮廓通过 discard 硬裁剪，默认 aa=1，边缘可能出现台阶。
- **边缘函数的可移植性。** 源码调用 `smoothstep(edge0,edge1,s)`，而宿主默认 0.5>−0.5。GLSL 规范对这种次序不保证结果。上面的手写三次式复现常见的反向插值，也可明确写成 `1−smoothstep(−0.5,0.5,s)`。默认 s=0 时 g=0.5，s≥0.5 时 g=0。两端相等需额外约定阶跃。此处是为了产生确定性参考值所做的处理。
- **参数边界。** 若 c=0 而幂为负，或 f 为负而调用浮点 pow，结果可能无效。要让函数在整个区域保持可解释，可限制 `c·e>1、d≥0、0≤A<1`，并在采样前检查有限值。这是复建建议，原始界面没有完全阻止越界。

规范依据为 [Khronos GLSL 4.60 的内建数学函数](https://registry.khronos.org/OpenGL/specs/gl/GLSLangSpec.4.60.html) 与 [纹理重复的初始约定](https://registry.khronos.org/OpenGL/specs/gl/glspec13.pdf#page=146)。

## 5. 数值自测及低成本预览的取舍

取右半横轴 p=(x,0)，屏幕半宽 105 px。默认指数，关闭模糊和噪声以检查采样方向。下表为对连续坐标代公式计算，x=1 是数学边界，不一定恰好有片元中心落在那里。

| x | s | f | q.x | 样本偏移 px |
|---:|---:|---:|---:|---:|
| 0.50 | 1.166651 | 1.000000 | 0.500000 | 约 0 |
| 0.80 | 0.254165 | 0.996539 | 0.797231 | −0.291 |
| 0.90 | 0.111522 | 0.953080 | 0.857772 | −4.434 |
| 0.95 | 0.052678 | 0.862465 | 0.819341 | −13.719 |
| 1.00 | 0 | 0.639820 | 0.639820 | −37.819 |

把 x 从 0 到 1 按 10⁻⁵ 步长扫描，q.x 在 x≈0.89954 达到约 0.857774，随后回落。因此最外圈会把某些纹理再采一次并反转顺序。用有编号的细竖线能看到折返。这也是该简化方案的核心局限，靠边的小字可能重复映射。把 γ 改到 −1，右边界向外偏约 59.11 px，若背景空间不足会触发洋红提示。以默认反向插值核算右缘 m≈0.94007，左缘 m≈1.05993，可检查明暗方向是否反了。

证据包括主仓和固定引擎子模块的渲染路径、规范约束及独立数值扫描。未在 OpenGL 实机编译、跑性能或比较具体驱动的反向 smoothstep 行为。

---

[返回调研目录](../README.md)
