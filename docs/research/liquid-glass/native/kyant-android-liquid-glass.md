# Kyant Backdrop · 给可移动组件装上局部透镜

[项目](https://github.com/Kyant0/AndroidLiquidGlass/blob/e09a0cb02de6d566c9de0070fcd3329d759ea005/README.md) · [Kyant0/AndroidLiquidGlass](https://github.com/Kyant0/AndroidLiquidGlass) · 固定提交 [`e09a0cb02de6d566c9de0070fcd3329d759ea005`](https://github.com/Kyant0/AndroidLiquidGlass/tree/e09a0cb02de6d566c9de0070fcd3329d759ea005)（2026-12-02）· [Apache-2.0](https://github.com/Kyant0/AndroidLiquidGlass/blob/e09a0cb02de6d566c9de0070fcd3329d759ea005/LICENSE)

关注点是 Compose 的背景图层复用、组件坐标变换、圆角矩形边缘折射和七点色散。下面重建仓库自带 `LiquidButton` 的静态视觉路径，接着说明按压和多层输出。源码在固定提交逐项核对，数值例来自公式计算。本文没有在 Android 或 Skiko 上运行实机。

## 1. 从能看见差异的画面开始

准备一张宽度大于按钮的底图，每隔 8 px 画一条 1 px 深色竖线，另放一条不对称斜线。在上层居中画 144 × 48 的胶囊，按密度 1 px/dp 测试。关掉色散、深度、着色和按压。底图线条在玻璃中央仍接近原位置，在最外缘向内取样，文字始终清晰。把组件右移 16 px，换入另一段底图，斜线应连续跟随世界坐标。

[按钮示例 `LiquidButton.kt`](https://github.com/Kyant0/AndroidLiquidGlass/blob/e09a0cb02de6d566c9de0070fcd3329d759ea005/app/src/commonMain/kotlin/com/kyant/backdrop/catalog/components/LiquidButton.kt#L35-L121) 给出的组合是胶囊、饱和度 1.5、模糊半径 2 dp、折射带 12 dp、位移幅度 24 dp。按钮高度 48 dp，水平内边距 16 dp，内容间距 8 dp。示例没有写死宽度。底层 `lens` 函数要求调用方传入两个像素长度，上述值属于按钮示例。设像素密度为 ρ，所有 dp 长度乘 ρ 后统一计算。比如 3 倍密度下，折射带和位移幅度分别变为 36 与 72 px。

## 2. 源图怎样跟随移动的控件

1. [`LayerBackdropModifier.kt`](https://github.com/Kyant0/AndroidLiquidGlass/blob/e09a0cb02de6d566c9de0070fcd3329d759ea005/backdrop/src/commonMain/kotlin/com/kyant/backdrop/backdrops/LayerBackdropModifier.kt#L51-L68) 在源内容正常绘制后，把指定的背景绘制过程录进可重放的图层。布局完成时存储源图层坐标，节点卸载时清空。定义源图层时必须明确它含有哪些内容。
2. [`LayerBackdrop.drawBackdrop`](https://github.com/Kyant0/AndroidLiquidGlass/blob/e09a0cb02de6d566c9de0070fcd3329d759ea005/backdrop/src/commonMain/kotlin/com/kyant/backdrop/backdrops/LayerBackdrop.kt#L46-L67) 取得组件原点相对源图层的偏移 Δ。若坐标缺失则跳过。重放背景时先抵消定义在组件上的部分图层变换，再平移 −Δ。因而局部像素 u 显示的源像素为 u+Δ，而非每个按钮都从背景左上角取同一块。
3. [`InverseLayerScope`](https://github.com/Kyant0/AndroidLiquidGlass/blob/e09a0cb02de6d566c9de0070fcd3329d759ea005/backdrop/src/commonMain/kotlin/com/kyant/backdrop/internal/InverseLayerScope.kt#L51-L66) 仅补偿平面旋转和横纵缩放。以左上角为基点，零旋转使用倒数缩放。有旋转时按源码存储次序构造 `a=cosθ·sx, b=sinθ·sy, c=−sinθ·sx, d=cosθ·sy`，写入 `[d,−b;−c,a]/(ad−bc)`。行列向量约定需与目标图形库一致，行列式为零时跳过。平移由位置关系处理。上层非平凡变换下若走窗口位置差的异常回退，源码也标记了可能错位。
4. [`DrawBackdropNode`](https://github.com/Kyant0/AndroidLiquidGlass/blob/e09a0cb02de6d566c9de0070fcd3329d759ea005/backdrop/src/commonMain/kotlin/com/kyant/backdrop/DrawBackdropModifier.kt#L254-L347) 把背景写入离屏图层，并按形状裁切。依次绘制后景回调、已滤镜处理的背景、表面颜色、真实子内容及前景回调。可额外导出的背景只录制后景、材质、表面与前景回调，跳过真实子内容。因此另一透镜可以采到第一块玻璃的光学结果，同时不重复折射第一块的文字。这里说的是这条显式导出路径，普通合成截图会包含所有已绘制内容。
5. [`BackdropEffectScope.kt`](https://github.com/Kyant0/AndroidLiquidGlass/blob/e09a0cb02de6d566c9de0070fcd3329d759ea005/backdrop/src/commonMain/kotlin/com/kyant/backdrop/BackdropEffectScope.kt#L38-L73) 比较尺寸、密度、字体缩放及布局方向，更新效果时清零留边与效果链。按名称缓存着色器对象，参数随当前实例重新写入。缓存程序对象和缓存某帧底图是两种不同的优化。

**留边细节。** [`Blur.kt`](https://github.com/Kyant0/AndroidLiquidGlass/blob/e09a0cb02de6d566c9de0070fcd3329d759ea005/backdrop/src/commonMain/kotlin/com/kyant/backdrop/effects/Blur.kt) 在边缘模式非 Clamp 或已有先前效果时，令留边 `P=max(P,blurRadius)`。[`Lens.kt`](https://github.com/Kyant0/AndroidLiquidGlass/blob/e09a0cb02de6d566c9de0070fcd3329d759ea005/backdrop/src/commonMain/kotlin/com/kyant/backdrop/effects/Lens.kt#L16-L59) 再令 `P=max(P−H,0)`。示例中先做饱和度，故 P 先为 2，随后归零。离屏层宽高取组件宽高的整数部分再各加 `2 floor(P)`，绘图时平移 P，图层回放原点取 `−floor(P)`。着色器用浮点 −P 修正轮廓坐标，采样仍在离屏纹理空间。多倍缩放时需专门检查小数留边的亚像素差。

## 3. 复建透镜

处理 [`ColorFilter.kt`](https://github.com/Kyant0/AndroidLiquidGlass/blob/e09a0cb02de6d566c9de0070fcd3329d759ea005/backdrop/src/commonMain/kotlin/com/kyant/backdrop/effects/ColorFilter.kt#L29-L75) 中的颜色矩阵时，归一化 RGB 可写成

`Y=0.213R+0.715G+0.072B`  
`C′=contrast·(Y+saturation·(C−Y)−0.5)+0.5+brightness`。

alpha 不变。随后调用双轴同半径模糊，边界默认夹取。源实现把精确卷积核交给平台，不宜假定跨平台高斯采样逐像素一致。做独立重建时可用双线性夹取和近似高斯模糊，先禁用模糊核对位移。

[光学代码 `Shaders.kt`](https://github.com/Kyant0/AndroidLiquidGlass/blob/e09a0cb02de6d566c9de0070fcd3329d759ea005/backdrop/src/commonMain/kotlin/com/kyant/backdrop/internal/Shaders.kt#L21-L158) 使用像素坐标，原点左上、y 向下。令 q 为含留边的采样像素中心，h 为组件半宽高，`p=q−(P,P)−h`。按左上、右上、右下、左下传入四个半径，按 p 所在象限选 r。x=0 属右，y=0 属上。普通角形状先处理 RTL，单个半径上限是短边一半。胶囊用短边一半。仅支持源码能取得四角参数的形状族。

### 距离与方向分开算

令 `k(p,r)=abs(p)−h+r`，圆角矩形有符号距离为

`D=length(max(k,0))+min(max(k.x,k.y),0)−r`。

负值在内。外侧最终由轮廓裁切。**位移大小用真实 r，方向另用放大的 r。** 取 `rg=min(1.5r,h.x,h.y)`，用 rg 重算 k。k 有任一分量非负时，梯度为 `sign(p)⊙unit(max(k,0))`。否则沿 k 较大的那一轴取带符号单位向量，相等时选 x 轴。深度开关开启时，给梯度加 `unit(p)` 再归一化。该开关改变方向，并未引入折射率。

设边带厚度 H、正的最大偏移 A。`δ=−D` 大于等于 H 时直接返回未畸变的输入。其余像素按圆弧函数计算位移。以下等价伪代码把 Kotlin 向着色器传入的负号写在采样点上。

```text
lens(q):
    p = q − P − h
    r = corner(p)
    δ = −roundedDistance(p, h, r)
    if δ >= H: return sample(q)
    z = 1 − max(0,δ) / H
    M = A · (1 − sqrt(max(0, 1 − z²)))
    n = gradient(p, h, min(1.5·r, h.x, h.y))
    if depth: n = n + unit(p)
    v = −M · unit(n)
    b = q + v
    if noDispersion: return sample(b)
    w = v · (p.x/h.x) · (p.y/h.y)
    use seven samples at b + λ·w as listed below
```

`H≤0` 或 `A≤0` 时上层不安装该效果。零向量归一化是原公式的数值风险，独立实现可约定零向量返回零，或选择邻域法线。对形状外像素也要保留最后的裁切，着色器本身把外侧当作最大偏移处理。

### 七点色散

每行在 `b+λw` 读取同一底图，只将指定通道乘权重累加。alpha 取七点算术平均。权重由上游算式化简。

| λ | R | G | B |
|---|---:|---:|---:|
| 1 | 2/7 | 0 | 0 |
| 2/3 | 2/7 | 1/7 | 0 |
| 1/3 | 2/7 | 2/7 | 0 |
| 0 | 0 | 2/7 | 0 |
| −1/3 | 0 | 2/7 | 1/3 |
| −2/3 | 0 | 0 | 1/3 |
| −1 | 1/7 | 0 | 1/3 |

每列和均为 1，纯色区必须保持原色。由于 `w` 含两个坐标的乘积，横轴与纵轴上没有色散，相邻象限的红蓝相对方向互换。输入由图形引擎提供，源码不另做线性光转换。透明素材要保持与引擎相同的预乘约定。

## 4. 轮廓、阴影和交互

- [默认高光](https://github.com/Kyant0/AndroidLiquidGlass/blob/e09a0cb02de6d566c9de0070fcd3329d759ea005/backdrop/src/commonMain/kotlin/com/kyant/backdrop/highlight/Highlight.kt) 宽 0.5 dp，模糊半径为宽的一半。按 [实际绘制逻辑](https://github.com/Kyant0/AndroidLiquidGlass/blob/e09a0cb02de6d566c9de0070fcd3329d759ea005/backdrop/src/commonMain/kotlin/com/kyant/backdrop/highlight/HighlightModifier.kt#L87-L165) 取 `2·ceil(min(widthPx,min(h)))` 的居中描边，再裁进轮廓内，额外给离屏层四周留 1 px。因而密度 1 下宽度虽写成 0.5 dp，未模糊前内侧有约 1 px。
- [方向与混合](https://github.com/Kyant0/AndroidLiquidGlass/blob/e09a0cb02de6d566c9de0070fcd3329d759ea005/backdrop/src/commonMain/kotlin/com/kyant/backdrop/highlight/HighlightStyle.kt#L44-L99) 使用角度 45°、指数 1，亮度 `|dot(gradient, (cosθ,sinθ))|^exponent`，默认白色、画笔色 alpha 0.5、图层 alpha 1、加法混合。环境高光模式依点积正负改为亮或暗，使用普通覆盖。高光作用在描边区域。默认[外阴影](https://github.com/Kyant0/AndroidLiquidGlass/blob/e09a0cb02de6d566c9de0070fcd3329d759ea005/backdrop/src/commonMain/kotlin/com/kyant/backdrop/shadow/Shadow.kt) 黑色 alpha 0.1、半径 24 dp、向下偏移 4 dp。
- 示例启用 tint 时，先以 Hue 混合着色，再叠相同 RGB、alpha 0.75 的色层，最后可另加 surfaceColor。默认两种颜色均未指定。
- 按下进度 t 时基础缩放 `1+t·4ρ/height`。设拖动向量 u、短边 m、长边 L、方位 θ。逐轴平移 `m·tanh(0.05u/m)`。x 轴在基础缩放上加 `(4ρ/height)·|cosθ·u.x/L|·min(width/height,1)`，y 轴用 sin、u.y 和反比宽高。此处 t 与 u 是手势处理器输出。组件大小改变与背景反变换应同步。

## 5. 可复算的检查点

| 测试 | 预期 |
|---|---|
| 无深度、无色散，H=12，A=24，向内距离 0、3、6、9、12 px | 位移量依次为 24、8.125492、3.215390、0.762100、0 px |
| 144 × 48 胶囊局部坐标 (72,6)，P=0 | 顶侧法线 (0,−1)，底图取 (72,9.215390)，位移方向朝内。坐标为连续值 |
| 同一点开启色散 | x 位于中轴，七个采样点完全重合 |
| 在均匀底图上关闭高光阴影和着色 | 两种透镜均返回相同纯色，饱和度测试宜用灰色避开矩阵影响 |
| 48 px 高按钮，按压 t=1，u=0，ρ=1 | 双轴比例 1.083333，平移 0 |

**适用范围。** [Android 平台检查](https://github.com/Kyant0/AndroidLiquidGlass/blob/e09a0cb02de6d566c9de0070fcd3329d759ea005/backdrop/src/androidMain/kotlin/com/kyant/backdrop/Platform.kt) 把普通 RenderEffect 与运行时着色器分开，分别检查 S 和 Tiramisu。前者支持并不证明后者启用。遇到无四角信息的形状，镜头路径抛出不支持异常。由此得到的模型是便宜、可调的边缘位移模型，不能由 A 反推玻璃厚度或折射率。

---

[返回调研目录](../README.md)
