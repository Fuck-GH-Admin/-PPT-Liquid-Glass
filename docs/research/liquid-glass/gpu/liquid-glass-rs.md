# liquid-glass-rs ｜ 用可核验的曲线重建玻璃边缘、阴影和拖拽液滴

在一张棋盘格上放大透明面板，最先应该检查的是边缘十几个像素内的采样位置。这个项目用同一条标量曲线生成主折射、外侧折射、色散和边缘渗色。它还提供一组一维测试数据，适合在写完着色器之前验证符号与量纲。

| 项目 | 对照位置 |
|---|---|
| 源码快照 | [frixaco/liquid-glass-rs](https://github.com/frixaco/liquid-glass-rs/tree/8fb76ecc7f197196dd59bda7e266b5c3755f2f07)，2026-10-04，`8fb76ecc7f197196dd59bda7e266b5c3755f2f07` |
| 曲线与面板 | [glass.wgsl 第 12–76 行](https://github.com/frixaco/liquid-glass-rs/blob/8fb76ecc7f197196dd59bda7e266b5c3755f2f07/src/glass.wgsl#L12-L76) 和 [主合成第 177–234 行](https://github.com/frixaco/liquid-glass-rs/blob/8fb76ecc7f197196dd59bda7e266b5c3755f2f07/src/glass.wgsl#L177-L234) |
| 动效 | [导航场及合成](https://github.com/frixaco/liquid-glass-rs/blob/8fb76ecc7f197196dd59bda7e266b5c3755f2f07/src/glass.wgsl#L78-L146)、[弹簧状态机](https://github.com/frixaco/liquid-glass-rs/blob/8fb76ecc7f197196dd59bda7e266b5c3755f2f07/src/navigation.rs#L10-L113) |
| 宿主 | [参数初值](https://github.com/frixaco/liquid-glass-rs/blob/8fb76ecc7f197196dd59bda7e266b5c3755f2f07/src/main.rs#L25-L46)、[绘制顺序](https://github.com/frixaco/liquid-glass-rs/blob/8fb76ecc7f197196dd59bda7e266b5c3755f2f07/src/main.rs#L330-L370)、[缩小纹理](https://github.com/frixaco/liquid-glass-rs/blob/8fb76ecc7f197196dd59bda7e266b5c3755f2f07/src/blit.wgsl) |
| 证据 | [原作者样本](https://github.com/frixaco/liquid-glass-rs/blob/8fb76ecc7f197196dd59bda7e266b5c3755f2f07/research/native-probe.json)、[上游计算测试](https://github.com/frixaco/liquid-glass-rs/blob/8fb76ecc7f197196dd59bda7e266b5c3755f2f07/tests/native_equations.rs)、[上游验证记录](https://github.com/frixaco/liquid-glass-rs/blob/8fb76ecc7f197196dd59bda7e266b5c3755f2f07/research/VALIDATION.md) |
| 许可 | 项目代码 [MIT](https://github.com/frixaco/liquid-glass-rs/blob/8fb76ecc7f197196dd59bda7e266b5c3755f2f07/LICENSE)，字体另见 [OFL](https://github.com/frixaco/liquid-glass-rs/blob/8fb76ecc7f197196dd59bda7e266b5c3755f2f07/assets/OFL.txt)。这里分析公开 Rust / WGSL 实现，未取用系统二进制或私有素材。 |

## 1. 准备可采样的场景

用不透明的渐变、细线、矩形和彩色圆组成背景，单独渲染到 sRGB 纹理。面板自己的标题留到最后绘制。以左上为原点，横向向右、纵向向下。显示器大小为 W × H 个物理像素，设计画布为 1120 × 760，取 s = min(W/1120, H/760)。像素中心 X 映射为

```text
p = (X - (W,H)/2) / s + (560,380)
uv(q) = ((q - (560,380))*s + (W,H)/2) / (W,H)
```

默认面板中心为 (560,370)，半宽高 (220,145)，圆角 42。圆形模式取半径 155。强度 S = 1，滚轮每单位增减 0.08，截到 [0,2.5]。光源指针默认 (420,180)。面板参数均为设计单位。设 C(x) 为截到 [0,1]，mix(a,b,t) 为线性插值，向量乘除默认逐通道。

背景总层数为 1 + floor(log₂(max(W,H)))。每一级用上一级的双线性采样缩小到半尺寸，最低边长 1。颜色纹理为 Rgba8UnormSrgb，纹理读取进入线性 RGB，最终写入时进行 sRGB 编码。在层内和层间使用线性过滤，边界夹取。定义 B(q,r) 在 uv(q) 处采样，LOD 使用物理半径 z = r × s。

- z < 2 时 LOD = max(0, log₂(1 + z/2))。
- z ≥ 2 时 LOD = log₂(z)。

两段在 z = 2 相接。不要把 r 当成高斯核标准差。CPU 模拟时先把背景解码成线性颜色，再构建金字塔。若追求逐像素一致，逐级模拟 sRGB 量化。

## 2. 从有符号距离得到三个可独立调试的函数

令 q = abs(p − 面板中心) − 半宽高 + 圆角。圆角矩形距离 d = length(max(q,0)) + min(max(q.x,q.y),0) − 圆角，内部 d < 0。对 p 的 x、y 各加减 1 取距离差，除以 max(梯度长度, 10⁻⁶) 得外法向 n。w = max(fwidth(d),0.0001)，CPU 近似可取相邻屏幕像素距离差的绝对值之和。覆盖率 M = C(0.5 − d/w)。

### 2.1 边缘位移

```text
L(d,A,H) = A × (1 − sqrt(t × (2 − t)))
t = C(−d/H)
```

H 指玻璃边缘向内的作用带宽，A 是最外缘位移。WGSL 的第三个实参实际传 1/H。采样位置为 p **加上** n × L，取样点向外侧移动。d ≤ −H 时位移消失。该曲线在边界处变化很快，直接用低分辨率位移图会抹平细节。

### 2.2 投影与接触暗环

用以下函数近似一维累计遮光量，先限制输入再算多项式。

```text
t = clamp(x,−2,2)
u = t²
P(x) = 0.5 + t × (−0.560546875 + u × (0.168212890625
       + u × (−0.034454345703125 + 0.0029544830322265625 × u)))
```

把采样点向上偏移 12 得 ds = field(p − (0,12))，阴影于是向下。底色 B(p,0) 依次乘以下两项，第二项采用两条相距 2.5 的曲线相减，以保留靠近轮廓的窄暗环。

```text
1 − 0.20 × (1 − M) × C(P(ds/18))
1 − 0.20 × C(P(ds×0.70710677/3) − P((ds+2.5)×0.70710677/3))
```

### 2.3 双向高光

Hk 为高光带宽，b 为方向阈值，a 为峰形参数，l 为从面板中心指向指针的单位向量，长度分母下限 0.001。定义 K(d,n,l,Hk,b,a,w) 如下。

```text
f = 1 − C(−d/Hk)
band = (0.25 × indicator(f ≠ 0) + 0.75 × f) × C((d+Hk)/w+0.5) × C(0.5−d/w)
对 v = dot(n,l) 与 −dot(n,l) 分别计算
    u = C((v − b) / max(1−b,10⁻⁶)) × band
    contribution = u / max(1 + a × (1−u),10⁻⁶)
K = 两项贡献之和
```

对每个颜色通道 c 用 c × (1 + bias × K × (3 − 2c))。原本为零的通道仍为零。这里可能超过 1，应在最终输出才做截断。主面板采用 Hk = 2.6，b = 0.12，a = 0.7，bias = 0.7。

## 3. 完整面板着色顺序

选取 clear、frosted、tinted 三种风格之一，基准半径 R 依次为 1.2、14、5，均再乘用户模糊倍率，默认 1。先按上节得到底色及投影。d ≥ 1 时可跳过面板内处理。下面的伪代码把上游分散的参数合并成一条流水线。

```text
D = L(d,28S,25)
u = d + D
r = R × (1 − 0.20 C((u+40)/22) − 0.30 C((u+18)/15) − 0.35 C((u+3)/15))
center = p + D n
step = n × L(d,1.25,16)
face = 谱采样(center,step,r)
outer = B(p + n × L(d,43S,18), r)
face = mix(face, outer, 0.30 C((d+16)/16))

Y = dot(face, (0.2126,0.7152,0.0722))
U = Y + 1.13 × (face − Y)
clear   取 T = 0.96 U + (0.035,0.042,0.035)
frosted 取 T = 0.76 U + (0.18,0.19,0.17)
tinted  取 T = (0.60,0.81,0.66) U + (0.024,0.14,0.07)
face = mix(face,T,0.86)

bleed = B(p + n × L(d,38S,12), 2)
v = 0.30 + 0.70 C(dot(face,(0.2125,0.7154,0.0721)))
face = mix(face,bleed,0.48 × v⁴ × C((d+10)/10)²)
face = 应用双向高光(face)
out = mix(带投影的底色,face,M)
绘制清晰前景内容与导航，最后截到 [0,1] 并输出 alpha = 1
```

谱采样在 center + t × step 做七次 B 读取。下面的权重已计入上游最终的归一化系数，各列之和为 1。

| t | R | G | B |
|---|---:|---:|---:|
| 1 | 1/2 | 0 | 0 |
| 2/3 | 1/3 | 1/9 | 0 |
| 1/3 | 1/6 | 2/9 | 0 |
| 0 | 0 | 1/3 | 0 |
| −1/3 | 0 | 2/9 | 1/6 |
| −2/3 | 0 | 1/9 | 1/3 |
| −1 | 0 | 0 | 1/2 |

一个容易遗漏的细节是主强度 S 不缩放色散步长。即使 S = 0，高光、着色、模糊和色散仍可能存在。常色背景可用来检查归一化，线性斜坡可验证方向。红色和蓝色的等效采样中心分别为 +7/9 和 −7/9 个 step。

## 4. 弹簧液滴与拖尾

导航胶囊中心 (560,632)，半宽高 (210,28)，圆角 28，三个页签中心横坐标为 428、560、692。按下须落入胶囊。拖动只更新目标横坐标，限制为 [392,728]，纵坐标保持 632。首次按下若显示度 a < 0.01，直接把液滴移到目标并清空速度，按下时 a 至少为 0.12。释放按**目标**最近的页签吸附，保留 0.20 秒。取消回到原选项且清空停留计时。

每帧 dt 限于 [0,0.05] 秒，分 max(1,ceil(240dt)) 步，每步 h 为 dt 除以步数。用半隐式欧拉法先更新速度后更新位置。每个子步的显示度采用指数趋近。

```text
v += h × (620 × (target − x) − 34 v)
x += h × v
linger = max(0, linger − h)
a += (indicator(按住或 linger > 0) − a) × (1 − exp(−22 h))
```

松开且计时归零、a < 0.002 时强制静止并回到目标。速度量纲为设计单位每秒。把当前像素相对液滴中心的向量投影到速度方向及其垂线，得局部坐标 z。速率 V ≤ 1 时用水平轴以免抖动。

```text
t = min(V/1500, 0.48)
r = 38 × (0.66 + 0.34a)
radii = r × (1+t, 1/sqrt(1+t))
body = (length(z/radii)−1) × min(radii.x,radii.y)
tail = length(z+(min(0.023V,29),0)) − 0.71r
dDrop = min(body,tail) − 2.5 × max(1−abs(body−tail)/10,0)²
```

使用 ±0.5 的中心差分求液滴外法向。以 H = 15、A = 10 产生局部折射，在新位置求导航外形覆盖率，混合半径 2 的场景与重画后的导航表面。叠 10% 的浅绿或深绿并应用 K，参数依次为光源方向 (−0.6,−0.8)、2.2、0.06、0.45、1/s，偏置 0.55。以 a × C(0.5 − s × dDrop) 混合，再给 abs(dDrop + 0.65) − 0.7 做一圈方向性白边。主液滴只在 x ∈ [300,820]、y ∈ [562,696] 内计算。此法以形变近似惯性，椭圆面积会随速度增加，无法保证液量守恒。

## 5. 可复查的数值验证

本次按上述公式用独立的双精度标量计算读取上游 JSON 的 distance 和 apple 字段，对全 75 组数据重算。没有使用其中的 expected 作为计算输入。上游探针取值和默认 UI 有差异。

| 模式 | 测试量 | 样本数 | 重算最大绝对误差 | 最大误差处 d | 上游容差 |
|---|---|---:|---:|---:|---:|
| refraction | (d + 128 + L(d,24,24))/256 | 26 | 7.49130 × 10⁻⁶ | −18.5 | 10⁻⁴ |
| shadow | 0.5 P(d/12) | 23 | 2.27900 × 10⁻⁴ | 3.5 | 10⁻³ |
| highlight | c = (d+128)/256，n = l = (1,0)，Hk = 8，b = 0.12，a = 0.7，w = 1，bias = 0.7 | 26 | 4.34636 × 10⁻⁸ | −0.5 | 10⁻⁴ |

无外部样本也可检查 L(−12.5,28,25) ≈ 3.751288694，P(0) = 0.5，P(1) ≈ 0.076166153。高光测试 d = −0.5 时结果约为 1.142771168，提前截断会让该项失败。液滴 a = 1、V = 0 时半径应为 38，速率达到 720 后拉伸因子封顶，尾部偏移仍可继续增加。

这里验证的是三个独立标量函数。原作者的样本来源、整帧外观和设备表现没有独立复测。面板配色、动画、场景背景和解析圆角轮廓属于该项目的实现选择。透明背景需要另行处理预乘 alpha。其余引擎能复现这些数值，并不能据此断言整套系统视觉完全一致。

---

[返回调研目录](../README.md)
