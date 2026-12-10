# ClassIsland LiquidGlass · Windows 实时背景、GPU 亮度统计与文字对比

[Gordonynh/LiquidGlass](https://github.com/Gordonynh/LiquidGlass) · 固定提交 [`f3019d113be94d95ec286571d2e8cb7647c21598`](https://github.com/Gordonynh/LiquidGlass/tree/f3019d113be94d95ec286571d2e8cb7647c21598)（2026-09-06）· [MIT](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/LICENSE) · [项目说明](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/README.md)

这是一款给 ClassIsland 2.1 状态栏更换背景的 Avalonia 插件。其独特之处在于，状态栏是顶层窗口，底下可能是另一个程序、壁纸或正在播放的课件。它要解决多屏定位、动态背景更新、玻璃和文字的互相遮挡，以及合成器跟不上渲染速度的问题。本文重建 Windows D3D11 主路径，并说明 CPU 外壳、失效恢复和可验证的算法差异。此次核对了固定提交的源码，数值例为公式计算，未在 Windows、ClassIsland 或真实多屏环境运行。

## 1. 先辨认实际执行的渲染路径

| 路径 | 入口和输入 | 轮廓 | 背景处理 |
|---|---|---|---|
| GPU 正常工作 | [GlassSource.Render](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassSource.cs#L954-L1133)，桌面纹理 | L⁴ 圆角，四次曲线剖面 | 向外三次位移，按梯度选 mip，混合半分辨率散射，并按背景统计调节 |
| GPU 尚无首张背景 | 同上，使用占位像素 | 同上 | 折射系数置零。当前没有真实背景可供判断色调 |
| 实际 CPU 回退 | [LiquidGlassBorder.Render](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/LiquidGlassBorder.cs#L1048-L1093)，未传入背景 | 欧式圆角，圆弧剖面 | 画透明外壳，缓存预乘位图 |
| CPU 函数可选路径 | [GlassRenderer.Render](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassRenderer.cs#L149-L206)，外部显式传入背景 | 同上 | 按 Snell 折射，采三色通道。默认回退调用没有提供这些参数 |

文件头的旧注释和一些设置说明仍提到两条路径等价、物理投影以及每帧检查。下文优先采用实际调用和算式。尤其要区分 GPU 总开关与位移系数。仅把 Lensing 设零不会在这条主循环中自动停掉桌面捕获。做展示或共享时应明确选择无需捕获的路径。

## 2. 宿主坐标、背景合法范围与资源生命周期

[坐标换算](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/LiquidGlassBorder.cs#L627-L675)对状态栏左上和右下角先转到顶层，再由 PointToScreen 转为实际屏幕像素。两角差得 W、H，各至少 2 px。`s=W/逻辑宽`，逻辑宽≤0.5 时退回顶层缩放。这里 s 包含显示器 DPI 和宿主已有的界面缩放。只读 DPI 会在应用层又缩放时抓错区域。此两角方案假定轴对齐与近似等比缩放，旋转形状需要完整矩阵。

GPU 共享输出纹理的投影留边 `pₛ=ceil(0.22H·3+0.10H)+2`，尺寸 `(W+2pₛ,H+2pₛ)`。合成器视图用逻辑尺寸，两边各加 `pₛ/s`，相对于挂载节点的偏移也各减去 `pₛ/s`。将物理纹理大小直接赋给视图会发生二次缩放。共享纹理为 BGRA8 UNorm，带渲染目标、着色资源及键控互斥标志，见[资源建立](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassSource.cs#L387-L429)。

[设备选择](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassSource.cs#L154-L215)尽量匹配 Avalonia 提供的显卡 LUID。捕获会话与设备、桌面副本由多个实例共享，每块玻璃另有裁剪、模糊、统计和共享输出。[选择显示器](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassSource.cs#L293-L342)按左上角落在哪个输出矩形判断，边界采用左闭右开、上闭下开。未命中时取首个输出。跨屏时重选。此实现没有把同时跨两个输出的长条精确拼接成一张源图，多个实例分布于不同屏幕也会争用当前的共享输出。

为避免本帧玻璃读到上一帧已经合成的自己，[宿主窗口排除设置](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/LiquidGlassBorder.cs#L958-L1012)在窗口可用后生效。[实际检查间隔](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/LiquidGlassBorder.cs#L677-L700)约为 500 ms。作者明确提醒该行为可能令状态栏在录屏、投屏或会议共享中消失。此方案会接触整台显示器上的其他应用内容，不能把其捕获范围等同于单页文档。重建算法本身时，使用手绘测试图或应用内的独立底图纹理即可验证其余全部材质流程。

## 3. 动态背景只更新必要区域

[Capture](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassSource.cs#L798-L946)对所有实例共享的桌面复制器限流，每 4 ms 最多查询一次。获取新帧的超时设为零，超时继续沿用上一张有效副本。没有实际呈现时间的更新只释放本次资源。其他获取错误使本次复制器作废，下次重建。拿到的系统纹理和元数据只在持有这帧时有效。先读取变化，再复制到自有纹理，再释放本帧。

```text
收到新桌面帧:
    若新尺寸不同，创建同尺寸的本地 GPU 副本，撤销首帧标记
    dirty = 变化矩形、移动矩形求包围框，元数据不足时按全屏处理
    如需求区域有效且登记时间距现在小于 1000 ms:
        region = dirty 与需求区域求交
    否则 region = dirty
    region = region 与当前屏幕求交
    若尚未铺过首帧:
        整屏复制，记录全屏变化
    否则若 region 非空:
        只复制 region 到相同位置，记录 region 变化
    有复制时将共享版本号加一，并把版本、变化矩形写入循环数组
    释放本帧
```

[需求区域登记](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassSource.cs#L618-L647)合并各实例的矩形，大约每 600 次登记重置一次包围范围。宿主[跳帧判定](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/LiquidGlassBorder.cs#L702-L750)在调用 Capture 后、任何静帧提前返回前登记需求，保守余量为 `int(4·设置厚度·s)+48`。因此完全静止时，已经跳过渲染的实例仍能接到后续变化。

[变化历史](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassSource.cs#L748-L792)容量 128。落后版本数≥128 就视为相交。否则检查自上次使用版本以来，是否有变化矩形与本组件上一次裁剪范围相交。已绘制超过 3 帧后，若桌面版本相同或未相交，同时位置、尺寸、厚度、位移、清晰度、压暗、色散、着色、投影、外观与圆角组成的签名未变化，且文字掩膜未标脏，则只推进已见版本，不提交新画面。

两处值得在复建中单独验证。[移动矩形合并](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassSource.cs#L707-L725)的最小坐标考虑来源点和目标左上，最大坐标只纳入目标右下。若窗口由右向左移动，来源右侧可能没有完全进入包围框。更严谨的实现可以另外纳入来源点加目标宽高。另一处是旧需求范围外的桌面副本可能长期未更新。窗口移到新区域时，主动补取新暴露部分可避免仅靠下一次内容变化来刷新。后两项是根据静态代码推导的风险和改进建议，未经实机复现。

## 4. 四种中间纹理及其顺序

设未限制的物理厚度 `T₀=设置厚度·s`，默认厚度 12 DIP。`σ=clamp(0.10T₀,1,3)` px。背景留边 `p=ceil(2T₀+2.5σ)+4`，与投影留边 pₛ 分开。[裁剪配置](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassSource.cs#L989-L1049)给出的源裁剪尺寸 `Q=(W+2p,H+2p)`。令屏幕起点为 a，显示器左上为 m，逐轴倍率 `r=桌面纹理实际尺寸/系统报告输出尺寸`，尺寸异常或 r 不在 0.25..8 时改用 1。纹理上裁剪原点为 `o=trunc((a−m)·r)−p`。

| 目标 | 尺寸和格式 | 计算方式 |
|---|---|---|
| 清晰裁剪图 F | Q，BGRA8，mip 级数为 `min(8,1+floor(log₂(max(Q))))` | 输出 UV 先转 `t=(o+UV·Q)/桌面尺寸`，按轴作 `1−abs((abs(t) mod 2)−1)` 镜像，再显式读桌面 LOD 0 |
| 临时横向图 | ceil(Q/2)，BGRA8 | 横向一维高斯。步长为半分辨率宽倒数，σ′=σ/2 |
| 散射图 G | ceil(Q/2)，BGRA8 | 接前图纵向高斯，步长为半分辨率高倒数，σ′ 同上 |
| 统计图 M | 64 × 16，R16G16 Float，完整 mip 链 | 从 F 读取亮度及其平方，逐级缩小到 1 × 1 |

[中间纹理创建](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassSource.cs#L432-L511)、[半分辨率步长](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassSource.cs#L529-L549)和[三个着色函数](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassHlsl.cs#L121-L182)共同决定这些数。每轴高斯取 `R=min(24,ceil(2.5·max(σ′,0.01)))`，i 从 −R 到 R，权重 `exp(−0.5i²/σ′²)` 除以全和。硬件采样器为线性放缩、线性 mip 插值，地址夹边。PSCrop 主动镜像，裁剪点 t.y=−0.02 时读 +0.02，位于屏幕顶部的玻璃才能继续读到背景纹理。

源码先执行两趟模糊，再生成 F 的 mip，随后生成 M 及其 mip。这里有一个可复现性细节。横向 PSBlur 对含 mip 的 F 使用隐式 LOD，而新一帧的 F mip 在模糊后才更新。若移植时观察到首帧模糊异常或上一帧残留，可在解除 F 的渲染目标绑定后先生成其 mip，或者让横向核显式读 LOD 0，再比较误差。这是本文建议的验证步骤，源码顺序保持如上。

## 5. 在显卡上计算整体明暗和变化幅度

[PSStats](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassHlsl.cs#L173-L182)以 `Y(c)=0.299R+0.587G+0.114B` 计算编码值亮度，写入双通道 `(Y,Y²)`。64 × 16 依次缩到 32 × 8、16 × 4、8 × 2、4 × 1、2 × 1、1 × 1。主着色器用中心 UV、LOD 20 请求最低级，硬件将其限到已有的末级。得到 m₁、m₂ 后，`μ=sat(m₁)`、`v=max(m₂−m₁²,0)`、`σY=sqrt(v)`。半精度舍入可能让方差略小于零，必须先截断。

这里的 σY 是亮度标准差。源码变量名为 bgRms。统计对象是含留边的原始裁剪图以 64 × 16 采样后的亮度，PSStats 用隐式纹理采样，可能已经经过 mip 预滤波。高频棋盘直接缩到灰色时会低估对比度。若需要精确的全图方差，可先按原分辨率算 Y² 再归约，代价与本文的固定小图方案不同。

[统计量的三个去向](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassHlsl.cs#L222-L248)和[亮度处理](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassHlsl.cs#L396-L428)如下。K 为清晰度，默认 1。暗色外观默认开启。

- 投影基强度 `a=(0.14+0.22·sat(σY/0.18))·(1−0.40μ)·shadowAlpha/0.20`，默认 shadowAlpha=0.20。背景反差越大，接触关系越重。
- 估计亮度跨度 `D=max(3.29σY,0.001)`。保留强度 `k=clamp(0.34/D,0.55+0.40·sat(K),1)`。将 RGB 各通道收缩到同一个均值 `μ+(RGB−μ)k`。3.29 倍只是假定近似正态分布时对 5% 到 95% 分位差的估计。
- 暗色外观才算 `d=sat((μ−0.45)/0.40)`，其他取零。将上一步结果乘 `1−0.42d`。最亮背景下仍保留 58% 的强度。这个乘法也影响文字判定的参考底色。

统计本身无需把图像送回 CPU。[ProbeGpu](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassSource.cs#L107-L140)每约 120 次调用另复制 1 × 1 像素到可读暂存区并测量 Map 等待时间。这个诊断值包含排队与同步影响，不能当成纯着色器耗时。文字掩膜和可选的诊断导出也是单独的数据路径。

## 6. L⁴ 轮廓、倒角法线与向外位移

[轮廓代码](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassHlsl.cs#L74-L107)与[主着色器几何和折射](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassHlsl.cs#L199-L301)用带留边的整张输出纹理作全屏三角形。像素在左上为原点。`sat` 表示截到 0..1，`S(a,b,x)` 是将 `(x−a)/(b−a)` 截到 0..1 后求 `t²(3−2t)`。

```text
x = UV*((W,H)+2pₛ)-pₛ
h = (W,H)/2
P = x-h
r = min(请求圆角,h.x,h.y)
T = clamp(T₀,0.5,min(r,h.x,h.y))
q = abs(P)-h+r
m = max(q,0)
l = (m.x^4 + m.y^4)^0.25
sd = min(max(q.x,q.y),0)+l-r
A = sat(0.5-sd)
z = -sd
```

默认胶囊取 r=H/2 后再受短半轴限制。若 q 有任一分量为正，外法线 `g=sign(P)·normalize((m/l)³)`。l<10⁻⁵ 时用 (sign(P.x),0)。两个 q 都非正时选较大的分量对应坐标轴，相等时选 y，符号零取正。L⁴ 的梯度一般不是单位向量，需做欧式归一化。输入零圆角时建议单独处理 T 上下限颠倒问题，本算例 r≥0.5。

倒角令 `w=sat((T+sd)/T)`，`u=max(1−w⁴,0)`，`b=max(sqrt(u^1.5+w⁶),10⁻⁵)`。法线水平占比 `c=w³/b`，垂直占比 `v=u^0.75/b`，三维法线为 `N=normalize((g·c,max(v,0.0001)))`。内部 w=0，法线几乎竖直，靠轮廓时法线侧倾。折射强度另有独立的有效带宽。

```text
B = max(T,1)
fall = (1-sat(z/B))³
guard = S(0,2.5*max(s,1),z)
δ = g * LensAmount * B * fall * guard * Lensing
uv0 = (p+x)/Q
uvR = uv0 + (1+Chromatic)*δ/Q
uvG = uv0 + δ/Q
uvB = uv0 + (1-Chromatic)*δ/Q
```

默认 LensAmount=1.6，Lensing=1，Chromatic=0.025。顶部 g 指向画面上方，取样位置向外移动。1.6 倍是公式里的比例，guard 和 fall 同时作用后，真实位移峰值明显更小。源码虽然把折射率 1.5 和背景距离 2.2 写入常量缓冲区，这条 GPU 位移式没有使用它们。要调整边缘聚拢效果应改变有效带宽、三次下降曲线、guard 或位移比例。

## 7. 抗混叠与雾度分开，再合成高光

[采样与散射](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassHlsl.cs#L327-L356)对清晰图采用 SampleGrad。先求绿色 UV 的屏幕横纵差分 dx、dy，三个通道都用同样的 dx、dy，在各自坐标读相应通道。CPU 复刻可用相邻输出像素估计变化，将两个 UV 差分别乘 Q 并求长度，取 `LOD=log₂(max(1,|dx·Q|,|dy·Q|))`，裁到有效 mip 范围，再在相邻层间插值。这是等向过滤近似。保留三个通道共同梯度可减轻彩边各自闪动。

以三处 UV 对模糊图 G 再取三色。令 `a₀=sat(1−K)`，`b=(1−exp(−0.05/max(v,0.30)))·S(0.35,1,w)`，`scatter=sat(a₀+(1−a₀)b)`。背景颜色 `C=mix(F三色,G三色,scatter)`。K=1 时平坦内部无额外散射，边缘理论上限约 15.35%。K=0 时全用 G。此后色调和投影会继续改变像素，所以平坦不等于最终输出与桌面逐字节相同。

[高光和暗边](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassHlsl.cs#L358-L428)先用统计压缩前的 C 算颜色，后调节亮度。以下常量为 [GPU 上传值](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassSource.cs#L1065-L1098)，在该固定提交内方向和强度写成常量。设置中的角度和强度在 CPU 调用中单独读取。

```text
l = Y(C)
S₀ = (max(C)-min(C))/max(max(C),0.0001)
target = 暗色 ? 1 : 0.85
J = target*C/max(l,0.0001)
J = mix(Y(J),J,1.3)
H = mix(target,J,S(0,0.6,l)*S(0,0.4,S₀))
L = (cos(-0.96),sin(-0.96))
f = dot(N.xy,L)
light = max(f,0)+0.8*max(-f,0)
rimBand = 1/(1+0.89*(sd/(1.5*max(s,1)))²)
rim = H*(0.7*light²*0.28+0.4*0.15)*rimBand*sat((T-5)/2)*sat(1.111*c)
shade = 0.16*S(0,0.6,c)*(1-c)
body = (μ+(C-μ)*k)*(1-0.42*d)
body = mix(body,white*(0.35+0.65*l),TintAmount*(0.25+0.35*c))
body = mix(Y(body),body,1.12)
lit = body*(1-shade)+rim
outRGB = sat(lit/max(1,max(lit)))
```

TintAmount 默认 0.05。这里的 `max(C)` 等是取三通道中最大分量。最后按通道共同峰值缩放，保持过亮区的色相。高光跟随背景饱和度，灰黑背景逐渐回到白色。最终代码没有再叠一个独立的 Schlick 菲涅耳项。

投影有两个软带。宽带中心下移 0.10H，半宽 `max(0.22H,1)`。接触带中心下移 s，半宽 `max(1.5s,1)`。对各自移位后的 SDF 求 `1−S(−半宽,半宽,sd移位)`，得到 soft 和 contact。`shadow=sat(a·(soft+0.5contact))·(1−A)`。A≤0 输出黑色及 shadow。其余按[直通 alpha 输出式](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassHlsl.cs#L499-L502)计算 `α=A+shadow·(1−A)`、`RGB=outRGB·A/max(α,0.0001)`。注意这里源码的 (1−A) 出现两次，改成仅一次会使抗锯齿区稍暗。透明外层再统一降低不透明度会叠出两套背景，出现重影。

## 8. 可选文字反色与失效回退

[默认设置](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Models/LiquidGlassSettings.cs#L120-L173)关闭文字自适应。宿主将文字子树光栅化为预乘 BGRA 掩膜。必须先验证确实拿到了笔画。README 中的 2% 描述与[当前源码](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/LiquidGlassBorder.cs#L360-L403)有差异，此提交实际进行两项检查。

1. 忽略最外两像素，中心 alpha>64/255，水平或竖直 ±2 px 四邻中至少一个 alpha≤64/255 才计为笔画。笔画像素数除以整张掩膜面积要达到 4%。
2. 上述笔画的最右 x 减最左 x 后除以掩膜宽度，至少达到 60%。这可以过滤只拍到一小块徽标的情况。[宿主](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/LiquidGlassBorder.cs#L775-L808)有效时清零丢失计数，持续无效达到 30 次才让视觉层回到文字后方。其间若显示通知，按通知的不透明度反向淡出玻璃。

[片元文字处理](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassHlsl.cs#L430-L497)先把 x 转到掩膜局部 UV。修正 alpha 为 `aₘ=sat((a−0.012)/0.988)`。当 aₘ>0.002 且 ±5·max(s,1) px 的四邻中有一处 alpha<0.5 时才改色，减少对整块色片内部的影响。取 G 在未折射 uv0 的中心权重 0.34，水平垂直 ±4·max(s,1) px 四点各 0.165。对结果乘压暗增益，再用 `y=dot(sat(rgb)^2.2,(0.2126,0.7152,0.0722))`。权重 `q=S(0.179128−0.045,0.179128+0.045,y)`。阈值来自 `(y+0.05)²=1.05·0.05`，这里用幂 2.2 近似线性化并在两侧软过渡，不能据此宣称符合某个对比度等级。

原字颜色 `src=sat(mask.rgb/max(aₘ,0.06))`，`u=src/max(Y(src),0.15)`。以 q 混合 `sat(0.98u)` 与 `sat(0.09u)`，最后以 aₘ 将它覆盖在玻璃颜色上。这个方法尽量保留有色图标原色相。纯黑字若原始 RGB 全为 0，乘任何增益仍为黑，迁移时要专门测试这种输入。

## 9. 合成器同步及 CPU 降级

[主绘制提交](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassSource.cs#L1100-L1132)用键 0 获取共享纹理，最长等待 1000 ms。主片元绑定 t0 散射图、t1 统计图、t2 清晰图、t3 文字掩膜或占位。写入共享目标后 Flush，finally 将键 1 交给消费端。[Avalonia 导入](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/LiquidGlassBorder.cs#L813-L840)在句柄变化时重新导入共享图像，消费端取键 1、用完归还键 0。异步等待期间禁止重复提交，恢复时检查控件是否仍存活。[实际节拍](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/LiquidGlassBorder.cs#L153-L160)为 `clamp(1000/clamp(目标Hz,5,120),8,100)` 毫秒，默认目标 30 Hz。等待合成器时依靠忙碌标志，当前函数没有用实测耗时重新设定节拍。

[CPU 渲染器](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassRenderer.cs#L65-L209)用欧式距离，倒角水平占比改为 `c=sat(1+sd/T)`，竖直为 `v=sqrt(1−c²)`。高光的定向部分乘 2，宽度固定 1.5，颜色为白或 0.85 灰。透明外壳用 `t=TintAmount·(0.25+0.35c)`，`f=c²·Chromatic/2`。RGB 为 `t·白色+rim−shade+(f,0,−f)`，透明度 `sat(t+rim+0.35f)A`，转预乘 BGRA 写入。当前宿主按逻辑宽高向上取整缓存位图，尺寸或 GlassParams 有变化才重算。

若调用者自行提供底图，CPU 还有另一条[折射函数](https://github.com/Gordonynh/LiquidGlass/blob/f3019d113be94d95ec286571d2e8cb7647c21598/Rendering/GlassRenderer.cs#L266-L311)。设 I=(0,0,−1)、η=1/max(折射率,1.01)、N=(g·c,v)。`k=1−η²(1−v²)`，通常 `D=ηI−(−ηv+√k)N`，负根时直接取 I。光路长度 `T(v+max(背景距离,0))/max(0.001,abs(D.z))`。水平和竖直位移为 D.xy 乘长度，逐轴夹在 ±1.6T。然后按 1+色散、1、1−色散分通道双线性读底图。该分支和 GPU 取样方向与参数均不同。

## 10. 可独立检查的输入与输出

以 200 × 40 DIP、有效缩放 s=2、胶囊、默认设置为例。

| 检查项 | 预期结果 |
|---|---|
| 输出几何 | W=400，H=80，T=24，投影边距 63，输出纹理 526 × 206 |
| 采样几何 | σ=2.4，背景边距 58，裁剪 516 × 196，半尺寸 258 × 98，半尺寸核半径 3 |
| 深度 0、2.5、5、6、12、24 px | 位移幅度依次约为 0、13.8033、19.0528、16.2、4.8、0 px |
| 深度 6 px | 水平法线份额 0.489372，竖直 0.872075，默认散射约 0.037334 |
| 统计图样本全为 0.5 | μ=0.5、σY=0、k=1、投影基强度 0.112、暗色增益 0.9475 |
| 统计图恰好一半 0、一半 1 | μ=0.5、σY=0.5、默认 k=0.95、投影基强度 0.288。测试应直接给统计图输入或用足够宽的条带 |
| 第 130 版仍在查询第 2 版 | 变化历史跨度为 128，保守判定相交 |
| 无桌面变化，参数不变 | 超过初始化阶段后跳过向合成器的更新，仍登记需求区域 |

另做三张故障图。用贴屏幕顶边的倾斜黑白线检查镜像延伸。用不同亮度的宽条和小字区分清晰度、统计压缩与文字遮罩。最后把玻璃移动到一块先前未被需求区域覆盖的静止画面，检查快照是否过期。三组实验分别定位采样边界、材质误差和缓存失效，避免将所有问题都归因于折射强度。

---

[返回调研目录](../README.md)
