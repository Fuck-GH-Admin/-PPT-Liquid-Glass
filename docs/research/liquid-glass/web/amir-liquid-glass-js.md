# Amir-Abushanab/liquid-glass-js ｜多形状融接、玻璃字与统一位移图

[固定源码](https://github.com/Amir-Abushanab/liquid-glass-js/tree/79a6eb89ab4ac0de2724a0f6f085f71b39796ab4) · `79a6eb89ab4ac0de2724a0f6f085f71b39796ab4`（2026-12-08） · [核心包 v0.6.2](https://github.com/Amir-Abushanab/liquid-glass-js/blob/79a6eb89ab4ac0de2724a0f6f085f71b39796ab4/packages/core/package.json) · [MIT](https://github.com/Amir-Abushanab/liquid-glass-js/blob/79a6eb89ab4ac0de2724a0f6f085f71b39796ab4/LICENSE)。

本篇复原两条入口。相邻按钮可以融成一块，方法是先合成几何轮廓，再求法线。文字、徽标甚至一张带透明度的位图可以覆上玻璃，方法是先把透明度变成两个尺度的高度场，再求坡度。两条路径共用 RGBA 数据格式，末端滤镜有几处关键差别。文中 Group 指同一折射面的多个几何输入，和编辑器里的对象分组是两件事。

## 1. 输入、默认值与空间约定

读 [glass-group.ts 的 mountGlassGroup](https://github.com/Amir-Abushanab/liquid-glass-js/blob/79a6eb89ab4ac0de2724a0f6f085f71b39796ab4/packages/core/src/glass-group.ts)、[layout.ts](https://github.com/Amir-Abushanab/liquid-glass-js/blob/79a6eb89ab4ac0de2724a0f6f085f71b39796ab4/packages/core/src/layout.ts) 和 [glass-morph.ts 的 GLASS_SURFACE_DEFAULTS](https://github.com/Amir-Abushanab/liquid-glass-js/blob/79a6eb89ab4ac0de2724a0f6f085f71b39796ab4/packages/core/src/glass-morph.ts)。

`target` 是要接受滤镜的整块内容，例如与底图对齐的背景副本。`SourceGraphic` 只包含这块内容，要让标签清晰，就把标签作为更高层的独立元素。`host` 存放隐藏的 SVG 滤镜。`items` 提供可测量的 DOM 元素，或回调返回一组 `(x,y,w,h,r)`。原点在 target 左上，右和下为正，长度单位为 CSS px。

| 参数 | 组合入口默认 | 用途 |
|---|---:|---|
| blend、depth | 24、10 px | 形状间距作用范围、边缘带宽 |
| profile、dome | erf、0 | 截面函数，组不使用单体的中心鼓起 |
| edge、glow、shade、specularRotation | 0.9、0.3、0、45° | 窄高光、宽光泽、背光减弱、光向角 |
| strength、chroma、blur、spec | 16 px、0.4、0.4 px、0.7 | SVG 采样倍率、色差、预模糊输入、高光增益 |
| mapScale、frac | 1、1 | 贴图分辨率比例、临时效果强度 |

宽高优先取 `offsetWidth/Height`，不可用时用外接框尺寸取整。令 target 屏幕外接框为 T、布局尺寸为 W,H，有有效尺寸时 `sx=T.w/W, sy=T.h/H`，无有效比值的轴取 1。元素屏幕框 I 换算成 `x=(I.left−T.left)/sx, w=I.w/sx`，纵向同理。可处理祖先平移和缩放，旋转变为外接框近似。只有左上角半径的 `parseFloat` 值被读取，取到 0 也会回落为短边一半，百分数没有按尺寸换算。要复原零圆角或独立标注半径可直接用回调。

## 2. 让两块玻璃先变成一个连续距离场

核心见 [group-map.ts 的 renderGroupDisplacementMap](https://github.com/Amir-Abushanab/liquid-glass-js/blob/79a6eb89ab4ac0de2724a0f6f085f71b39796ab4/packages/core/src/group-map.ts) 和 [displacement.ts 的 erf](https://github.com/Amir-Abushanab/liquid-glass-js/blob/79a6eb89ab4ac0de2724a0f6f085f71b39796ab4/packages/core/src/displacement.ts)。装载时取 `q=clamp(mapScale,0.25,1)`，画布为 `max(1,round(q·W)) × max(1,round(q·H))`。所有形状五元组乘 q，`k=max(0,blend)·q`，`D=depth·q`。接下来直到编码完毕都用贴图像素。

对点 p 与圆角矩形，取中心 c、半尺寸 h、`r=min(r,h.x,h.y)`。记 `v=abs(p−c)−(h−r)`，则

```text
dRect = length(max(v,0)) + min(max(v.x,v.y),0) − r
smin(a,b,k≤0) = min(a,b)
smin(a,b,k>0) = min(a,b) − max(k−abs(a−b),0)²/(4k)
```

距离负值在内。两个平行直边相距 g 时，中点到两边都为 g/2，合成值为 `g/2−k/4`。默认参数下，从 14、12 到 10 CSS px 的缝隙分别得到 +1、0、−1 CSS px。轮廓零线在约 12 px 对接。`blend=24` 并不意味着留 24 px 已能连起来。中点左右完全对称时法线可能退化为零，应同时检查距离符号和偏离中点的采样。

```text
画布每像素填 (128,128,128,255)
每个形状外接框向外扩 ceil(k+4)，左上取 floor，右下取 ceil，截到画布
按数组顺序寻找第一对有正面积交集的框
    用包围两者的框代替前者，把后者形状列表追加到前者，删去后者，从头再找
对每个非空框 C，宽 A 高 B
    分配 Float32 距离表 F[A+2,B+2]，四边各多 1 px
    对 F 的每格 i,j
        p = C.左上 + (i−0.5, j−0.5)
        d = +∞
        依 C 的形状列表顺序累积 d = smin(d,dRect(p,形状),k)
        F[i,j] = d
    对 C 内的每个像素 x,y，用 F[x+1,y+1] 及其四邻生成 RGBA
```

这样在相隔很远的两个按钮之间，大片空白区只付出初始化与 PNG 编码成本。距离表求值量约为各簇 `(A+2)(B+2)×簇中形状数` 的和。二次平滑最小值不满足结合律，例如 k=24，按顺序合并 0、0、10 得 −20/3，先合并后两个再与第一个合并得约 −7.064。重排列表会影响三块重叠处。

## 3. 从距离到折射方向和高光

令 `sat` 限制到 [0,1]，`pos(x)=max(0,x)`。跳过 `d≥0.5`，其余像素做如下计算。求差的 ±1 指贴图相邻像素。法线 N 朝外，所以向内部取样的向量带负号。

```text
c = min(1, 0.5−d)
G = (F右−F左, F下−F上)/2
N = G/length(G) 若 length(G)>0.0001，否则 (0,0)
若使用 circle
    t = sat(1+d/D) 若 D>0，否则 0
    m = c · (1−sqrt(1−t²))
若使用 erf
    E = 1/(D·√2) 若 D>0，否则 1e6
    m = c · (1+tanh(1.7724538509·(d+D)·E))/2
(U,V) = −m·N

θ = specularRotation·π/180
z = dot(N, (cos θ, sin θ))
b = sat(1+d/(3q))
h = glow·(|z|/√2)^1.5·m
h += b·edge·[pos(z)^1.5+(1−shade)·pos(−z)^1.5]
h −= b·shade·pos(−z)^1.5
S = c·h
```

这里按非负的光照参数写出。源码 `erf` 是双曲正切近似。`c` 衰减位移和高光，宽光泽因含 m 会乘两次覆盖率。降低 q 后高光窄带仍为 3 CSS px，抗锯齿羽化宽度则从 1 增至 `1/q` CSS px。q=0.5 时像素数约为原来的四分之一，网格背景能看出边缘的插值变形。

[map-encode.ts](https://github.com/Amir-Abushanab/liquid-glass-js/blob/79a6eb89ab4ac0de2724a0f6f085f71b39796ab4/packages/core/src/map-encode.ts) 规定所有像素 A=255。对 U,V 分别存 `round(255·(0.5+0.5·clamp(value,−1,1)))`，S 存 `round(128+127·clamp(S,−1,1))`。A 只表示贴图有效，不能把它拿来当轮廓。输出为 Canvas 的 PNG 数据 URL。

## 4. 另一种几何来源，字形和任意透明蒙版

见 [glyph-map.ts 的 buildAlphaDisplacementMap、buildGlyphDisplacementMap](https://github.com/Amir-Abushanab/liquid-glass-js/blob/79a6eb89ab4ac0de2724a0f6f085f71b39796ab4/packages/core/src/glyph-map.ts)。以下是与第 2、3 节并列的一条完整生成路线。输入为内容宽高、`dpr`、`bevel`、`dome`、`edge`、`glow`、`shade` 和绘图回调。

1. 边距 `M=ceil(max(3·bevel,marginBoost))+2` CSS px。文字的 boost 取 `max(0.2·字号,油墨超出布局框的最大量+2)`。画布边长为 `max(1,ceil((对应内容长度+2M)·dpr))`。清空、按 dpr 缩放上下文，在 (M,M) 内画内容。文字按字母基线，横向另加左内边距，纵向加实测基线，字距不受支持时逐字符推进。提取透明度 `A=alpha/255`。
2. 计算面积 `a=ΣA` 和总变差 `v=Σ(|A−右邻|+|A−下邻|)`，越界的边不累加。估计笔画宽 `t=2a/v`，v≤1e−6 时取 0。`want=max(0.5,bevel·dpr)`，`hi=t>0 ? min(t/3,M·dpr/3) : want`，`lo=min(t/8,hi)`，`σ=max(0.5,clamp(want,lo,hi))`。此估算会低估斜线和短笔画。
3. 窄场 `Hn=blur(A,σ)`。在窄场副本上再做 `blur(Hn,√8·σ)` 得宽场 Hw，目标总标准差为 3σ。每次模糊用三个奇数宽方框卷积近似。令 L 为不超过 `sqrt(4σ²+1)` 的最大奇数，`m=round((12σ²−3L²−12L−9)/(−4L−4))`。前三个核中前 m 个宽 L，其余宽 L+2，每个先水平后竖直滑动求均值，越界补零，分母保持完整核宽。宽场第二次模糊要以额外的 σ 重新算核。
4. 两个场各做中心差分，边缘缺失的邻点用本点代替，得到梯度 n 和 w，朝油墨内侧。`K=σ·√(2π)`，`(U,V)=(n+(dome/6)·w)·K`。这里不再取负号，宽梯度也乘同一个 K。超范围分量在编码时截断。
5. 若 `|n|≤1e−6`，令 S=0。否则令 `z=(n.x+n.y)/(√2·|n|)`、`e=sat(|n|·K)^1.5`，取 `S=e·(edge·[pos(z)+(1−shade)·pos(−z)]−shade·pos(−z))`。若此时 `|w|>1e−6`，再加 `glow·sat(3K·|w|)^1.5·|w.x+w.y|/(√2·|w|)`。按第 3 节 RGBA 格式编码，输出时撤销画布变换。

## 5. 贴图如何驱动显示

[glass-morph.ts](https://github.com/Amir-Abushanab/liquid-glass-js/blob/79a6eb89ab4ac0de2724a0f6f085f71b39796ab4/packages/core/src/glass-morph.ts) 的 `filterHTML` 使用 sRGB、用户空间长度。先铺不透明 128 中灰，再把贴图覆盖上去，按完整 pane 尺寸拉伸，不保持宽高比。文字分支通常把原点移至 (−M,−M)，用画布实际尺寸除以 dpr 显示。下面假设浏览器的局部单位为 CSS px，不涉及 WebKit 对部分 SVG viewBox 的额外换算。

- [预模糊量化](https://github.com/Amir-Abushanab/liquid-glass-js/blob/79a6eb89ab4ac0de2724a0f6f085f71b39796ab4/packages/core/src/blur-quantize.ts) 对 `blur<√2/2` 返回 0，否则 `d=max(3,2·round((sqrt(4·blur²+1)−1)/2)+1)`，d=3 用 √2，其余用 `d/(3√(2π)/4)`。所以默认 0.4 实际为 0。滤镜在整张输入上做这步，非零模糊会影响形状以外的区域。
- 对同一预模糊结果分别取 R/G/B 三个通道。`s=strength·clamp(frac,0,1.8)`，三个 scale 依次为 `s·(1+0.2·chroma)`、`s·(1+0.1·chroma)`、s。每次取样坐标 `p+scale·((Rmap,Gmap)/255−0.5)`。中灰 128 仍有 `scale/510` 的量化残差，strength 代表全幅，单侧最大位移约为其一半。
- [rgb-recombine.ts](https://github.com/Amir-Abushanab/liquid-glass-js/blob/79a6eb89ab4ac0de2724a0f6f085f71b39796ab4/packages/core/src/rgb-recombine.ts) 保留各自采样的透明度。令采样是预乘格式，合成 RGB 取各自通道，A 取三个 alpha 最大值。SVG 中先算预乘和，再用灰度 alpha 图做两次 lighten 得最大值，用 difference 求相加过程多出的 alpha，只减回多余 alpha。否则三个 0.4 相加会截成 1。
- 组合分支加上白色预乘高光，alpha 为 `sat((Bmap−128)/255·spec·frac)`。此版 group 虽能写出 B<128，末端 `filterHTML` 只有亮部相加，暗侧会少亮，却没有额外的乘暗步骤。
- [mount-alpha-glass.ts](https://github.com/Amir-Abushanab/liquid-glass-js/blob/79a6eb89ab4ac0de2724a0f6f085f71b39796ab4/packages/core/src/mount-alpha-glass.ts) 的字形分支按自身 strength 和 chroma 取样，默认坐标下无需 frac。加上 `pos((Bmap−128)/255)` 强度的可着色高光，再乘 `1−pos((128−Bmap)/255)`，最后对 SourceAlpha 做 in。这样字外的高光被截去，负高光确实能压暗背光侧。

## 6. 更新策略及可复核数据

组合入口给 target 及元素列表安装 ResizeObserver。位移或变换可能不触发布局尺寸变化，需要主动 `update()`。同帧只测量一次，以 target 尺寸、每个形状五元组各自 `round(2v)` 及 blend 判断是否变化。形状位置、融合宽度、深度、截面和光照分布变化要重制 PNG，strength、chroma、blur、spec 改 SVG 属性即可。重制时发起预解码，等新图可用后切换滤镜，代次已过期或已卸载则丢弃。变更滤镜 ID 与地图代次分开计数，避免动画中每次改属性都会让待提交的贴图失效。

下表是对默认组合入口的独立公式复算，q=1，左直边法线 (−1,0)，远离其他轮廓和圆角。取样位移是 m 经过 8 位量化后的值。可用一张 1 px 竖线测试正负方向。

| d（px） | m | RGBA | 红通道横移（px） | 蓝通道横移（px） |
|---:|---:|---|---:|---:|
| −0.5 | 0.91539 | 244,128,197,255 | +7.895 | +7.310 |
| −2 | 0.88135 | 240,128,163,255 | +7.624 | +7.059 |
| −10 | 0.50000 | 191,128,135,255 | +4.303 | +3.984 |
| −20 | 0.07539 | 137,128,129,255 | +0.644 | +0.596 |

验证字形时可画 12×120 的纯不透明竖条，周围透明，dpr=1、bevel=6。总面积 1440，差分总量 264，估计宽 10.909，σ 应被压到 3.636 px 左右。试把蒙版反相，梯度也应反向。平坦区域要回到中灰，不能让空图触发除零或把整块背景洗白。

证据为固定提交中的 TypeScript 与 SVG 组装逻辑及独立算例。未运行该包的跨浏览器回归测试。本文复原了组合和透明轮廓两条核心路径，单体对称透镜、组件交互动画和完整浏览器兼容分支不在复原范围内。

---

[返回调研目录](../README.md)
