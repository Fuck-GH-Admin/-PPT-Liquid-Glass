# sohumsuthar/liquid-glass · 从背景亮度标定到等宽玻璃折射带

[sohumsuthar/liquid-glass](https://github.com/sohumsuthar/liquid-glass/tree/fb0e2dd45c1c76f2385dabffbb448c1099cd19cc) · 固定提交 `fb0e2dd45c1c76f2385dabffbb448c1099cd19cc` · 2026-08-28 · MIT

**源码导航**　[PHYSICS.md](https://github.com/sohumsuthar/liquid-glass/blob/fb0e2dd45c1c76f2385dabffbb448c1099cd19cc/PHYSICS.md) · [glass-optics.mjs L36-L184](https://github.com/sohumsuthar/liquid-glass/blob/fb0e2dd45c1c76f2385dabffbb448c1099cd19cc/lib/glass-optics.mjs#L36-L184) · [generate-displacement-map.mjs](https://github.com/sohumsuthar/liquid-glass/blob/fb0e2dd45c1c76f2385dabffbb448c1099cd19cc/scripts/generate-displacement-map.mjs) · [LiquidGlassFilter.jsx](https://github.com/sohumsuthar/liquid-glass/blob/fb0e2dd45c1c76f2385dabffbb448c1099cd19cc/components/LiquidGlassFilter.jsx) · [useLiquidLens.jsx](https://github.com/sohumsuthar/liquid-glass/blob/fb0e2dd45c1c76f2385dabffbb448c1099cd19cc/hooks/useLiquidLens.jsx) · [liquid-glass-core.css L118-L235](https://github.com/sohumsuthar/liquid-glass/blob/fb0e2dd45c1c76f2385dabffbb448c1099cd19cc/css/liquid-glass-core.css#L118-L235)

**复现范围**　分别重建面板中心的亮度传递、玻璃边框的位移函数、静态 SVG 与按元素尺寸重建两条显示路径。PHYSICS.md 的截图测量来自项目作者。本次独立运行了固定版 glass-optics.mjs 的纯函数，实测值见下表，未复测原平台和浏览器合成截图。

## 一、用两块背景标定面板中心

在没有文字、阴影和边框的面板中心取样，比较同一块背景被覆盖前后的灰度。原项目对深色常规面板给出近似关系 Yout=0.58·Yin+34，Y 以 0 至 255 表示。可以在自己的渲染器中重建这两个自由度。先把背景乘亮度 β，再以 α 混入白色，得到

~~~text
Yout = (1−α)·β·Yin + 255·α
m = (Yout2−Yout1)/(Yin2−Yin1)
b = Yout1−m·Yin1
α = b/255
β = m/(1−α)
~~~

建议至少一块深灰、一块亮灰，再留一块中灰检验残差。若全取黑底，只能可靠估计截距。在原设置 α=0.134、β=0.67 时，斜率约 0.58022，截距 34.17。取 Yin 为 0、128、255，简化模型给出约 34.17、108.44、182.13。为防色差随亮度同时被压扁，项目用斜率的倒数约 1.72 调高饱和度。上述模型忽略 CSS 对比度、截断、模糊、描边和色彩空间。作者举出的单点 L=9→37 与拟合直线有残差，不能作为精确等式。

| 分支 | 模糊 | 饱和度 | 亮度 | 对比度 | 叠色 |
| --- | --- | --- | --- | --- | --- |
| 深色 Clear | 6 px | 143% | 0.75 | 1.02 | 白 0.067 |
| 深色 Regular | 10 px | 172% | 0.67 | 1.02 | 白 0.134 |
| 浅色 Clear | 同 Clear | 同 Clear | 同 Clear | 同 Clear | 白 0.4 |
| 浅色 Regular | 同 Regular | 同 Regular | 同 Regular | 同 Regular | (248,248,250) 0.66 |

容器裁切圆角，默认半径 22 px。底层 effect 先在 backdrop-filter 依次做 blur、saturate、brightness、contrast，再用该层自己的 filter 引用 SVG 位移。tint 是上方独立图层，光泽和内容再叠加。部分说明仍提到将 URL 直接写进 backdrop-filter，复现以此提交 liquid-glass-core.css 的实际规则为准。宏面板默认用大滤镜 ID，普通卡片用小滤镜 ID，轻量模式可单独关闭内卡片折射。

## 二、一维位移函数

用 x 表示从外轮廓向内走过的边框比例，0 在边缘，1 在平面起点。取参考折射率 n=1.5168，基底厚度 t₀=0.35。默认高度函数 f(x)=(1−(1−x)⁴)^(1/4)，可切换为 sqrt(1−(1−x)²)。斜率由中心差分得出，端点截到 [0,1]，分母使用真实采样跨度。步长 0.0001，不能在 0 直接代入无穷导数。

~~~text
θ = atan(f'(x))
θt = asin(sin(θ)/n)
ci = cos(θ)                      ct = cos(θt)
Rs = (ci−n·ct)/(ci+n·ct)
Rp = (n·ci−ct)/(n·ci+ct)
F = (Rs²+Rp²)/2
d(x) = (t₀+f(x)) × tan(θ−θt) × (1−F)
~~~

sin(θ)/n ≥1 时反射函数直接取 1。关闭 fresnelFade 时去掉末项。默认掠射处强反射压低了最外侧位移，最大偏折出现在边缘略向内处。这里是对位移幅度的艺术调节，不能把它解释为严格的反射和透射能量计算。

用 i=0…255，共 256 点，计算 d(i/255)，将未归一化峰值 peak 单独保存。用 Float32 存数组，再整表除以 peak。任意位置 x 映射到 255·clamp(x,0,1)，用相邻两项做线性插值。固定提交的纯函数给出 peak=0.5236499180，归一化表的最高项 i=13，即边框内约 5.1%。单独生成边缘反射曲线的函数默认使用 33 点。

| x | 直接求 d | 归一化 LUT 插值 |
| --- | ---: | ---: |
| 0 | 0.001628 | 0.003108 |
| 0.05 | 0.523535 | 0.999455 |
| 0.10 | 0.459482 | 0.877439 |
| 0.25 | 0.222726 | 0.425348 |
| 0.50 | 0.057007 | 0.108872 |
| 0.75 | 0.006899 | 0.013177 |
| 1 | 0 | 0 |

## 三、把剖面扫过圆角矩形

令 W、H 为纹理宽高，r 为圆角半径，B 为折射带宽。对像素中心 p=(x+0.5,y+0.5) 计算外正内负的距离。

~~~text
q = abs(p − (W,H)/2) − (W,H)/2 + r
S = length(max(q,0)) + min(max(q.x,q.y),0) − r
u = −S
~~~

只有 0<u<B 时才需产生位移。沿 x、y 方向各取前后 0.75 px 的 S 差，组成向外的归一化梯度 N，零长度按除数 1 处理。m=sampleLUT(u/B)。按 R=round(128−127·Nx·m)、G=round(128−127·Ny·m) 编码并限幅到字节。其余像素 R、G 为 128，B 通道恒为 128，A 为 255。左边缘的 N 朝左，因而 R>128，采样落到更靠右的背景。

SVG 按 scale·(通道/255−0.5) 确定位移。字节 128 并非精确零，残留 scale/510 的偏差，例如 scale=14.72 时约 0.029 px。源位移用 sRGB 读数，错误地转为线性光会把整张中性图变成大位移。独立 CPU 版本可直接用浮点向量，若目标是匹配原图则保留量化。

## 四、静态拉伸和每个对象单独生成

**静态**　生成 512×512 PNG，半径和边框宽均为 48，通道深度 127。滤镜和图元单位均用 objectBoundingBox，feImage 覆盖 0 到 1，preserveAspectRatio=none，默认 scale=0.1。理论值约 2.008×0.52365×48/512=0.09858。这里 2.008 近似 255/127。宽高各自按对象尺寸伸缩。660×72 的导航条得到左右约 61.875 px、上下约 6.75 px 的边框。调 scale 只会改偏移量，不能解决宽度差。PHYSICS.md 末尾的 16/512 示例写有约 0.3，若目标仍是单位尺寸的峰值比例，按其公式应约 0.03286。本次以生成脚本和 Hook 为准。

**逐元素**　React Hook 默认 B=14、refraction=1、dispersion=8、maxTexture=1024。ResizeObserver 触发后同帧合并到一次 requestAnimationFrame，若尺寸取整未变或为零则跳过。无 hover 或粗指针环境会直接返回。半径取显式值、计算样式或 22，半径和 B 均限制到 min(W,H)/2。降采样因子 k=max(1,max(W,H)/1024)，纹理尺寸分别 round(W/k)、round(H/k) 且至少 2，半径与 B 同除以 k。编码后转为内联图像，SVG 用 userSpaceOnUse，图像拉回 W×H。scale 由**降采样前**的 B 算出，即 2.008×peak×B×refraction，示例为 14.7208465。

**色散**　nR=1.5143、nG=1.5168、nB=1.5224。各通道位移倍率为 1+strength·((n通道−1)/(nG−1)−1)。strength=8 的实算倍率为 (0.9613003,1,1.0866873)。分别位移原画，用颜色矩阵仅保留相应通道，再用 screen 两两合成。对于不透明且互斥的颜色通道，该操作等效于相加。透明边缘需核对 Alpha。静态组件默认不开色散，Hook 默认开启。位移的分色与按三套折射率重新生成整条 LUT 有细微区别。

## 五、像素测试和排错

纯函数输入为 W=660、H=72、r=22、B=14、默认 LUT，取零起算第 36 行。运行 renderDisplacementMap 的实际结果如下。全部 G=128。

| x | 0 | 1 | 2 | 3 | 4 | 7 | 10 | 13 | 14 | 330 | 659 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| R | 251 | 236 | 205 | 182 | 166 | 139 | 130 | 128 | 128 | 128 | 5 |

左右首尾和为 256，中心无明显位移。将 W 改成 1320 后 Hook 会触发降采样，左端物理带宽仍约 14 px，细小误差来自圆整和上采样。若画面全局漂移，先排查 sRGB、中性值和坐标单位。若背景颜色压得过暗，单独关闭位移、反射和文字，对照第一节的中灰点。只有这两项分开成立，才有意义凭观感调整边缘光泽。

---

[返回调研目录](../README.md)
