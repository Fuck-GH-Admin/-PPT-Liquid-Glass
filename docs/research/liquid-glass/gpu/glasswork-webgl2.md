# glasswork ｜ 一个轮廓内的第二枚透镜

这个算法适合复现可滑动的玻璃导航条。外条负责最终轮廓，内部的选中项像一枚会移动的透镜。两者分别生成距离场，位移相加后仅对同一幅底图做一次主采样。内透镜伸出导航条时，伸出部分会被裁掉。这里专门复现 WebGL2 版本，Flutter 和 SkSL 的纹理约定应各自校验。

| 证据 | 阅读入口 |
|---|---|
| 快照 | [smirki/glasswork](https://github.com/smirki/glasswork/tree/70d6cb88e3045b4f38712194058b3f842749f9a5)，2026-08-04，`70d6cb88e3045b4f38712194058b3f842749f9a5` |
| 参数与数据装配 | [settings.ts](https://github.com/smirki/glasswork/blob/70d6cb88e3045b4f38712194058b3f842749f9a5/packages/web/src/settings.ts#L21-L79)、[setShapes 与 render](https://github.com/smirki/glasswork/blob/70d6cb88e3045b4f38712194058b3f842749f9a5/packages/web/src/glasswork.ts#L178-L264)、[packUniforms](https://github.com/smirki/glasswork/blob/70d6cb88e3045b4f38712194058b3f842749f9a5/packages/web/src/glasswork.ts#L490-L587) |
| 片元着色器 | [场与梯度](https://github.com/smirki/glasswork/blob/70d6cb88e3045b4f38712194058b3f842749f9a5/shaders/glasswork.webgl2.frag#L103-L169)、[法向与采样](https://github.com/smirki/glasswork/blob/70d6cb88e3045b4f38712194058b3f842749f9a5/shaders/glasswork.webgl2.frag#L177-L282)、[边光](https://github.com/smirki/glasswork/blob/70d6cb88e3045b4f38712194058b3f842749f9a5/shaders/glasswork.webgl2.frag#L291-L369)、[主流程](https://github.com/smirki/glasswork/blob/70d6cb88e3045b4f38712194058b3f842749f9a5/shaders/glasswork.webgl2.frag#L392-L518) |
| 像素约定 | [纹理过滤](https://github.com/smirki/glasswork/blob/70d6cb88e3045b4f38712194058b3f842749f9a5/packages/web/src/gl.ts#L155-L174)、[纹理上传](https://github.com/smirki/glasswork/blob/70d6cb88e3045b4f38712194058b3f842749f9a5/packages/web/src/glasswork.ts#L465-L480) |
| 许可及沿革 | [MIT](https://github.com/smirki/glasswork/blob/70d6cb88e3045b4f38712194058b3f842749f9a5/LICENSE)，[NOTICE](https://github.com/smirki/glasswork/blob/70d6cb88e3045b4f38712194058b3f842749f9a5/NOTICE.md) 记录了 SDF、倒角光照、形状参数打包和折射限幅等技术来源。 |

## 1. 最小输入与执行顺序

准备 320 × 100 CSS 像素画布，底图用 8 像素黑白棋盘格，并在顶部涂一条红线以检测翻转。准备 body 为位置 (12,18)、大小 (296,64)、圆角 32 的圆角矩形，lens 为位置 (22,24)、大小 (90,52)、圆角 26 的选中项。可把 lens 的 x 改为 114 或 206。上述为本篇测试布局。每帧显式调用一次 render，宿主自行决定重绘时机。底图按画布整幅拉伸，需等比裁剪时先处理输入。

| 参数 | 默认值 | 单位和含义 |
|---|---:|---|
| thickness / refractiveIndex / refractStrength | 14 / 1.5 / 1 | 主倒角深度以 CSS 像素计，后两项无量纲 |
| blend / chromaticAberration | 16 / 0 | 同角色融合带宽以 CSS 像素计，色散为位移比例 |
| lightAngle / lightIntensity / ambientStrength | −1.2 / 1 / 1 | 弧度，Y 向下，默认光线指向右上 |
| rimWidth / saturation | 2.5 / 1.3 | 边光宽度为 CSS 像素，饱和度为倍率 |
| lensThickness / lensStrength / lensBrightness | 8 / 0.9 / 0.13 | 内透镜倒角宽度、折射与边光倍率、向白色提亮的比例 |
| tint | (42,42,46,74)/255 | RGB 及调色权重，与最终覆盖率分开 |

navigation 预设把 thickness、blend 改为 16、18。control 改为 10、10，同时折射率改为 1.45。合并参数时单独按字段合并 tint。

1. 丢弃宽或高不大于零及 NaN 的项。将 body 放前、lens 放后，各自保持输入顺序，再截取前四项。四个槽位由两类共享。若已有四个 body，lens 不会渲染。
2. 根据 DPR = s 把几何、厚度、融合半径、边光宽度转换为物理像素。组外包框向外留 2 个 CSS 像素。每个形状提交中心、完整宽高、限制到 [0,短边/2] 的圆角和角色。覆盖带宽 aa = max(s,0.5)。
3. 将纹理按原行序上传，不翻转、不预乘 alpha。WebGL 物理像素中心 p = (gl_FragCoord.x, H − gl_FragCoord.y)。UV = clamp(p/(W,H),0,1)。放大缩小均双线性，两轴夹取，无 mipmap。首次或尺寸变化分配纹理，同尺寸更新内容。着色器直接计算采样通道，不另加线性化。
4. 默认 over 模式先画底图再画玻璃。若希望单独拿到前景，将玻璃画到透明目标。着色器最终输出为预乘 RGBA。

## 2. 两个有符号距离场

令 C 为截到 [0,1]，S(a,b,x) = t²(3−2t)，其中 t = C((x−a)/(b−a))。矩形局部量 q = abs(p−中心)−尺寸/2+r。单体距离为 length(max(q,0)) + min(0,max(q.x,q.y)) − r，内部为负。

同角色从第一个距离开始依次折叠。若 k = blend × s ≤ 0 取较小距离，否则

```text
union(a,b,k) = min(a,b) − max(k − |a−b|,0)²/(4k)
```

body 与 lens 分开折叠，缺省距离为 10⁹。归约顺序不可任意调整，平滑并集一般没有结合律。仅用 body 距离 d 产生最终覆盖率 M = 1 − S(−aa/2,aa/2,d)。外包框外或 M < 0.004 直接返回透明。没有 body 时不显示任何内容。

在 p±(1,0)、p±(0,1) 各计算两场，分别用中心差分除 2 得梯度。每个梯度长度大于 10⁻⁴ 时归一化，否则设零。采样间隔始终为 1 个物理像素，DPR 不乘进差分间隔。先合并再求梯度可以避免相接处保留重叠描边。

## 3. 法向、折射和色散

对任意一个场，给定梯度 g、距离 d、厚度 T、折射率 I、全局折射倍率 F。若 d ≥ 0 或 T ≤ 0 则 h = 1，否则 h = C(−d/T)。二维法向分量 A = g × sqrt(max(0,1−h²))，三维法向为 (A.x,A.y,h)。取入射方向 (0,0,−1)，把 GLSL refract 展开可直接求二维位移，省去构造第三分量。

```text
若 h ≥ 1 或 F ≤ 0，返回零位移
e = 1 / max(I,1)
v = e h − sqrt(1 − e² × (1−h²))
D = A × v × T × min(F,1.2) × (1−h)
```

在右边缘内侧 g 指向右，但 v 为负，故取样点向左。源码在精确边界 d = 0 令 h = 1，因而边缘处位移跳为零。若用 h = C(−d/T) 覆盖全部位置，会错误地把外侧像素也折射。

```text
D = 主场位移
若 lens 距离 < 10⁸ 且 lensThickness、lensStrength 都大于零
    D += lensStrength × 内场位移
    ML = 1 − S(−aa/2,aa/2,内场距离)
以 thickness + lensThickness 的物理像素值为向量长度上限，等比截短 D
主色 = 读取 p + D
```

主、内场的位移都使用同一个 F。位移总上限包含内透镜厚度，即使没有启用内透镜。色散量大于零时令 δ = D × chromaticAberration。当 |δ| < 0.35 物理像素时跳过色散。超过 3 像素则等比缩短到 3。否则分别从 p + D + δ、p + D − δ 取 R、B，G 仍来自主采样。全程最多三次读取。这个模型没有二次折射的中间纹理，也没有模糊步骤。

## 4. 带背景色的窄边光

用色散后、染色前的 RGB 记作 B。先求边光目标色 J(B)，并让两场共用。设 Y = dot(B,(0.2126,0.7152,0.0722))，sB = 1 − min(B)/max(B)，max(B) 为零时 sB 取零。Y ≤ 0.001 直接得到白色。其余情况把 B/Y 的亮度归到 1，再以灰色 1 为中心把色差乘 1.3，上限截为 1。用 S(0,0.6,Y) × S(0,0.4,sB) 从白色插到这个归一化颜色。灰背景边光接近白色，彩色背景保留色相。

给定某场倒角法向的二维部分 A，物理边光宽度 w = max(rimWidth × s,0.5)，方向 l = (cos θ,sin θ)，强度 I₀ 与环境量 E。下式返回边光混合比例。

```text
若 I₀ < 0.01 且 E < 0.01，返回 0
decay = 1 / (1 + 0.89 (d/w)²)
decay *= (1−S(1.5w,3w,max(−d,0))) × (1−S(0,w,max(d,0)))
x = C(1+d/w)
shape = C(1.111 × (1 − sqrt(max(0,1−x²))))
若 decay 或 shape 小于 0.004，返回 0
b = dot(A,l)
light = max(b,0) + 0.8 max(−b,0)
alpha = C(3 I₀ × light^1.5 + 0.45 E) × decay × shape
```

只看有理衰减项会高估边光范围。d ≤ −w 时 shape 已经变为零。内场使用 0.85 I₀ 和 0.6 E，最后权重还乘 lensStrength，源码未再次截断这一乘积。

## 5. 颜色合成与输出

按以下次序叠加，灰度函数使用上面的 Y。即使上游技术致谢文件提到其他染色方式，这个 WebGL2 文件的 applyTint 实际是普通线性混合。

```text
color = mix(B, tint.rgb, C(tint.a))
若有透镜，color = mix(color, 白色, ML × C(lensBrightness))
color = mix(color, J(B), 主边光比例)
若有透镜，color = mix(color, J(B), 内边光比例 × lensStrength)
color += 0.03 × E × J(B)
color = C(mix(灰度(color),color,saturation))
输出 (M × color, M)
```

混合因子采用 ONE、ONE_MINUS_SRC_ALPHA。如果再用 SRC_ALPHA，边缘前景贡献变成 M²。最终 alpha 由主轮廓覆盖率决定，底图 alpha 没有参与输出。透明底图、外置阴影和内部文字层应单独验证。需要直通道 PNG 时对 M > 0 的像素先除以 M。

## 6. 重建检查与局限

- 同类形状相距 8 像素、s = 1、k = 16 时，中点 a = b = 4，合并距离为 0，覆盖率为 0.5。若间距降至 6，合并距离为 −1，覆盖率为 1。若其中一个改为 lens，中点仍在主轮廓之外。
- 本次独立重算 I = 1.5、F = 1、T = 14、g = (1,0) 的 x 位移。d 依次为 −3.5、−7、−10.5，结果约为 −6.070425、−2.929022、−0.920289。d = 0 与 d = −14 都应为 0，d 从内侧逼近 0 时极限为 −10.434984。
- 取 D = (−10,0)，色散 0.03 时只采一次，0.5 时额外采样应落在原像素左侧 13 和 7 个物理像素处。纯灰背景的 J 恒为白色。
- 同中心两个 body 的距离均为 d，合并后变成 d − k/4，会向外扩张 4 像素。默认外包框只多留 2 像素，这种极端布局可能被硬裁掉。复现时保留原行为，比较修正时可按平滑并集最坏扩张量加留白。
- 证据为固定版本的宿主与着色器代码以及独立标量计算。本次没有在浏览器或移动 GPU 上运行原项目。仅支持轴对齐圆角矩形与其退化形，不能直接表示任意凹轮廓。

---

[返回调研目录](../README.md)
