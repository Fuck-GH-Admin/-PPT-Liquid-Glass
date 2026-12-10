# Flutter Liquid Glass · 低分辨率几何场、保直边融合与全分辨率着色

[whynotmake-it/flutter_liquid_glass](https://github.com/whynotmake-it/flutter_liquid_glass) · 固定提交 [`9292da98aa1b07953cab098b725a988546f22414`](https://github.com/whynotmake-it/flutter_liquid_glass/tree/9292da98aa1b07953cab098b725a988546f22414)（2026-11-27）· [渲染器子包](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/README.md) · [子包 Apache-2.0](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/LICENSE)

本文覆盖 `liquid_glass_renderer` 的真玻璃路径，以默认 direct 色彩模型、圆角矩形和椭圆为完整复建目标。项目另有连续超椭圆、拟合式颜色配置、回退绘制及 Flutter 组件适配。下面将这些扩展与默认路径分开。依据固定源码和独立代数自检，未编译 Flutter GPU 管线或复测作者的设备性能。

## 1. 为什么要拆成两遍

玻璃的几何求解在多形状融合时很贵，模糊过的成品又会丢掉反光细线。这里先低分辨率计算**带符号距离、方向、折射强度、局部短边**，最后在输出的每个真实像素上解码，重建 1 px 覆盖、折射曲线、阴影和高光。粗糙度、颜色或底图变化时，可复用几何场。这里的“可复用”指数据依赖允许，具体宿主还会因形状和绘制状态重新提交。

[默认光学设置](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/src/liquid_glass_settings.dart#L27-L40) 和 [外观](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/src/liquid_glass_appearance.dart#L19-L23) 如下。设 ρ 为像素密度，逻辑长度进入着色器前乘 ρ，色彩按显示空间分量处理。

| 参数 | 未命名构造器的值 | 作用 |
|---|---:|---|
| refractionHeight、refractionAmount | 20、60 | 倒角宽度 H 和最大偏移 A，均为逻辑长度 |
| refractionFitsShape | true | 小形状限制倒角宽度及最大偏移 |
| frost | 4.5 | 省略时还要按短边和屏幕倍率调整 |
| dispersion、backdropShrink | 0、0 | 色散和以材质中心为基点的背景缩小 |
| highlight、contourStrength、contourDirectionality | 0.6、0.43、0.77 | 高光、黑边、黑边的方向性 |
| bevelShadowStrength | 0.036 | 内侧倒角阴影 |
| tint、visibility、色彩模型 | 透明白、1、direct | [saturation=1、transmissionGamma=1、vibrancy=0](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/src/liquid_glass_color_model.dart#L478-L481) |
| [blend](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/src/liquid_glass_blend_group.dart#L15-L24) | 20 | 同一个融合组内的逻辑长度，独立组之间不使用软融合 |

## 2. 形状数据与坐标

[CPU 参数打包](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/src/rendering/liquid_glass_layer.dart#L1797-L1891) 给每个形状三个四元向量。首项是类型、局部宽高和局部圆角半径。第二项是局部到场景的二维线性变换 F 的逆矩阵，按行存储。第三项是变换后的中心 c、距离缩放 σ 和组标记。F 无量纲，c、宽高和圆角以物理像素计，宽高保持变换前数值。若用旋转后包围框作输入尺寸，会重复应用变换。`abs(det F)<10⁻⁸` 跳过。

设 T 为 F 四个元素平方和，σ 取最小奇异值

`σ=sqrt(max(0,(T−sqrt(max(0,T²−4(det F)²)))/2))`。

用 `x=F⁻¹(p−c)` 回到局部。场景距离 `d=σ·dLocal`，短半边 `m=σ·min(w,h)/2`，梯度使用 `σ·F⁻ᵀ·nLocal`。这在非均匀缩放下是保守近似，求出的梯度可以短于 1。不要过早归一化。

参见 [形状与法线代码](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/assets/shaders/gpu/sdf.glsl#L121-L233)。下文 `sat` 表示夹到 [0,1]，`mix(a,b,t)=a+(b−a)t`，`unit(0)` 在复建版约定为零。局部半轴记为 b。

- **圆角矩形，类型 3。** `r=min(radius,b.x,b.y)`，`q=abs(x)−b+r`。`dLocal=min(max(q.x,q.y),0)+length(max(q,0))−r`。若 q 两分量均正，法线取 `sign(x)⊙unit(q)`，其余取较大分量对应轴的有向单位向量，平局选 y，零坐标按正号处理。正常轮廓法线 n 用 r，光学法线 g 用 `min(1.5r,b.x,b.y)`。
- **椭圆，类型 2。** 令 `R=max(b,10⁻⁴)`，`P=abs(x)`，`q=R⊙(P−R)`。若 `q.x<q.y`，起始角 π/2，否则 0。执行五次牛顿更新。每次设 `u=R⊙(cosθ,sinθ)`，`v=R⊙(−sinθ,cosθ)`，`θ+=dot(P−u,v)/max(dot(P−u,u)+dot(v,v),10⁻⁶)`。最后重新计算 u 到 P 的距离，`dot(P/R,P/R)≤1` 取负。双法线均为 `unit(x/max(R²,10⁻⁴))`。
- **可选连续圆角，类型 1。** [额外的分段超椭圆求解](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/assets/shaders/gpu/sdf.glsl#L36-L120) 需要宿主提供角区参数。若仅复建本文两类形状，无需此分支。不可见形状类型 0 返回远距离 10⁹。
- 每个融合组首项标记 `−(K+1)`，其余为 K，其中 K=blend·ρ。着色器一批最多 16 项，必须保留原遍历顺序。

## 3. 只在相向边缘形成“液桥”

[`smoothUnionSample` 与 `sceneSample`](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/assets/shaders/gpu/sdf.glsl#L399-L479) 是这套实现最值得单独验证的部分。普通 smooth-min 在两个同向平边等距处会鼓出 K/4。这里把半径乘两法线之间弦长的一半。若两单位法线夹角为 θ，有效半径就是 `K·sin(θ/2)`。

```text
merge(a,b,K):
    if K <= 0: return smaller distance (ties choose a)
    k = K · min(1, length(a.n − b.n)/2)
    e = max(k − abs(a.d − b.d), 0)
    d = min(a.d,b.d) − e² / (4·max(k,0.0001))
    weight(t) = sat(0.5 + (b.d − a.d)/(2·max(t,0.0001)))
    m = mix(b.m,a.m,weight(K))
    n = mix(b.n,a.n,weight(k))
    g = mix(b.g,a.g,weight(k))
    return (d,m,n,g)
```

对组内按声明顺序折叠。遇到新组时将前组结果用硬最小距离合入整场，结束时补最后一组。半短边用原 K，法线用角度修正后的 k，混后不归一化。这样，桥的鞍点上相反法线会抵消，折射自然减弱。嵌套平滑最小值不满足结合律，多形状排序变化可能改变结果。

两个半径相同的圆水平排开，轮廓间隙 G。在轴线中点两距离均为 G/2，法线相反，因此合成距离为 `G/2−K/4`。K=20 时，间隙 8 得 −1，间隙 10 得 0，间隙 12 得 +1。若法线同向且都在边上，合成距离保持 0。该计算针对连续距离场，最终光栅化会受采样相位影响。

## 4. 几何纹理的编码与读取

[自动步长](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/src/matte_scale_flag.dart#L3-L14) 为 ρ≥2 时 s=4，否则 s=2，可强制 2 或 4。若最终几何矩形原点为 o，低分辨率纹理格点 (i,j) 取样位置是 `o+(i,j)·s+(0.5,0.5)`，半像素加在乘法之后。向右、向下各覆盖至最后一个输出像素之外的下一格。使用 RGBA16F，按 [几何片元程序](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/assets/shaders/gpu/geometry_fragment.glsl#L59-L99) 写入。

| 通道 | 数值 |
|---|---|
| R | `clamp(−d,−16000,16000)`，进入玻璃变为正值 |
| G、B | `unit(g)·sqrt(sat(length(g)))`，长度≤10⁻⁴ 时置零 |
| A | m，无透明度含义 |
| 远场整像素 | (−4096,0,0,0)，避免半精度无穷 |

采样时先由当前滤镜到几何场的仿射变换得到 p。几何矩形外直接返回透明黑。设 `j=(p−o−0.5)/s`，纹理尺寸为 L，以 `(j+0.5)/L` 双线性读取。记 R 为向内深度 z。材质覆盖 `α=sat(z+0.5)`。`GB` 向量长度小于 0.5 时，从 `(floor(j+0.5)+0.5)/L` 最近格点重读 GB，避免薄条两侧法线在线性插值时互相抵消。保留原先插值的 R 和 A。重新取得向量的长度 l，方向 N 为其单位向量。

**留意两种抵消。** 连续融合导致的短向量属于真实图形特征，插值相邻反方向导致的抵消属于采样问题。最近格点回退只能缓解后者，可能影响极窄桥处的真实消光。实测时让相同测试图形每次平移 0.25 px 查看稳定性。

## 5. 在真实像素上重建折射

[`lowResDisplacementMagnitude`](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/assets/shaders/liquid_glass_final_render_core.glsl#L530-L576) 和 [采样逻辑](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/assets/shaders/liquid_glass_final_render_core.glsl#L737-L862) 保留两套小形状行为。

1. 默认适配轮廓时 `H′=min(H,m/2)`、`A′=min(A,m)`。另一模式令 `k=min(1,m/max(H,0.001))`，再对 H 与 A 同乘 k。
2. 令 `x=1−sat(max(z,0)/max(H′,0.001))`。H′≤0.001 时位移为零，否则 `V=−N·clamp(A′·(1−sqrt(1−x²))·l,0,A)·visibility`。对默认 48 px 高胶囊且 ρ=1，有 H′=12，A′=24。
3. 背景整体缩小的采样增量为 `(p−材质中心)·(1/(1−shrink)−1)·visibility`，其中 shrink 夹在 0 到 0.75。若滤镜和几何场坐标系不同，先将中心差乘滤镜到几何场的逆基矩阵。
4. 当 `|dispersion|·max(A,0.001)≤0.25 px`，只采一次。否则用 `V·(1+dispersion/2)`、V、`V·(1−dispersion/2)` 分别采 RGB。背景缩小增量对三通道相同。无位移时优先按整像素读，避免双线性边缘误差。
5. [越界处理](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/assets/shaders/liquid_glass_final_render_core.glsl#L282-L325) 先把取样点变换到实际捕获的背景矩形，向内留半像素。若越界，对每轴区间 [lo,hi] 及其长度 t 使用 `clamp(lo+t−abs(t−abs(sample−lo)),lo,hi)`，再将修正量逆变换回滤镜坐标。归一化 UV 额外使用 `1−abs(mod(uv,2)−1)` 再夹到首尾像素中心。这能避免捕获区域外的透明黑被折进玻璃。

## 6. 默认颜色、内阴影、高光和轮廓

[模糊尺寸函数](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/src/liquid_glass_settings.dart#L418-L443) 对显式 frost 取非负值后直接使用。默认 frost=4.5 时，以短边逻辑长度 w 计算 `f=2.1+2.4S((w−63)/31)+1.1S((w−94)/24)+2.4sat((w−118)/32)`，其中 `S(x)=sat(x)²(3−2sat(x))`。最终逻辑 σ 为 `max(2.1,4.5·clamp(f/4.5,0,1.78),5.8/max(ρ,2))`。先准备经该模糊的背景。显式 frost=0 方便验证纯光学。

为复现 [direct 分支](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/assets/shaders/liquid_glass_final_render_core.glsl#L864-L885)，令 B 为已折射底图，T 为 tint，αt 为它的透明度通道。透射分量 `Cₜ=max(B,0)^max(γ,0.01)·(1−αt)`，基础颜色 `C=Cₜ+T·αt`。[饱和度处理](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/assets/shaders/render.glsl#L10-L22) 先算 `Y=dot(C,(0.2126,0.7152,0.0722))` 与 `ch=max(C)−min(C)`，再令 `C=sat(Y+(C−Y)·(saturation+0.4sat((ch−0.15)/0.65)))`。若 vibrancy>0，重新求色差并将其乘 vibrancy 等量加到三个通道后夹取。饱和度 1 并不保证彩色区原样返回。

以下简化自 [默认 uniform](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/src/rendering/liquid_glass_layer.dart#L621-L690) 与 [光照实现](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/assets/shaders/liquid_glass_final_render_core.glsl#L358-L511)，适用于 visibility=1 和默认光源 (0,1)，省略无效分支。令 `u=max(z,0)`，`f=−N.y`，`t=abs(N.x)`，`L=1.2ρ`。

- **倒角阴影。** 令 `b=6ρf`，`lead=b>0.0005 ? S(u/(2b)) : 1`，`wall=0.036·lead·(1−S((u−b)/(16ρ)))·(0.5+0.5S(0.5+0.5f))`。从 C 中扣去 `Cₜ·wall`，下限 0。阴影只吸收透射光。
- **高光。** `g=sat(0.6·0.252·(1−t)·[sat(1−u/L)+0.21sat(1−u/(4L))])`。设阴影后的颜色为 F，输出 `max(0,mix(F,1.6+2.85·(F−Y(F)),g))`。原代码不截断高于 1 的值。写 SDR 文件时再决定色域处理。
- **外边。** 默认边宽 `W=0.75ρ` 且偏移为零，所以内侧描边积分为零。令 `J(x)=v−v²/(2W)`，`v=clamp(x,0,W)`，外边覆盖为 `[J(−z+0.5)−J(−z−0.5)]·(110/255)·(0.23+0.77t)`。来源为 [描边积分](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/assets/shaders/liquid_glass_final_render_core.glsl#L248-L280)。W=0 直接返回零。
- **输出。** 用玻璃颜色乘材质覆盖 α，另加外边颜色乘外边覆盖，输出 alpha 取两覆盖之和。默认外边为黑色。覆盖和外边贡献都小于 0.01 时舍弃。若做淡入，有模糊时透过整体 alpha 衰减材质，无模糊时在已折射底图和着色结果之间插值，避免同一亮度连续乘两次可见度。

## 7. 异色融合和验证

[材质选择](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/assets/shaders/gpu/material_sdf.glsl#L33-L82) 另存两个最小原始形状距离和对应 ID，取 `w=sat(0.5+(次近距离−最近距离)/(2·max(融合宽度,0.001)))`。相同 ID 取 1。轻量路径先按预乘 alpha 混色，再除混合后的 alpha。完整路径[把两个 ID 及两份权重写入纹理](https://github.com/whynotmake-it/flutter_liquid_glass/blob/9292da98aa1b07953cab098b725a988546f22414/packages/liquid_glass_renderer/lib/assets/shaders/gpu/material_gradient_fragment.glsl#L72-L105)，ID 以 `(index+0.5)/16` 编码，最近点采样。权重双线性采样。第四通道永远是较小 ID 的权重。当两邻格中的最近和次近 ID 顺序交换时，用此稳定权重恢复当前主项占比。就算同处有三块玻璃，渐变也只取主要两项。这张图和决定轮廓的浮点几何纹理各自独立。

| 复算检查 | 预期 |
|---|---|
| F=diag(2,1)，左右侧单位法线 | σ=1，逆转置后长度 0.5，GB 储存长度约 0.707107 |
| s=4，o.x=0，格点 i=2 | 对应物理像素中心 8.5，逆推格点索引 2 |
| z 为 −0.5、0、0.5 | 覆盖依次为 0、0.5、1 |
| ρ=1，48 px 高胶囊，z=6，l=1 | 位移量 3.215390 px |
| ρ=1，顶边 z=0，N=(0,−1) | 高光混合权重 0.182952 |
| 默认 frost，ρ=2，短边 63、94、150 | 逻辑 σ 分别为 2.9、4.5、8 |
| ρ=1，A=60，色散 0.004 与 0.005 | 前者单点，后者三点 |

**实现边界。** 必须先把同组图形在几何域融合，再为统一轮廓着色。只对若干半透明成品进行交叉渐变会留下双边和重复高光。低分辨率纹理可以减少形状距离求值次数，最终着色仍是全分辨率工作，不能把步长 4 写成整套管线加速 16 倍。

---

[返回调研目录](../README.md)
