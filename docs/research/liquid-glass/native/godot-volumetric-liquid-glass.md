# Volumetric Liquid Glass · Godot 同一组件的平面拟合和双界面体折射

[1234igor/volumetric-liquid-glass](https://github.com/1234igor/volumetric-liquid-glass) · 固定提交 [`b4740edc54f47e22efc4c3fbb3e778489ac8948d`](https://github.com/1234igor/volumetric-liquid-glass/tree/b4740edc54f47e22efc4c3fbb3e778489ac8948d)（2026-09-27）· [MIT](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/LICENSE) · [第三方说明](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/THIRD-PARTY.md) · [图像清单](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/IMAGE-LICENSES.md)

**实现中有两套光学模型，只有平面面板有 SwiftUI 对照数据。** 面板加 Side 视角才选择 canonical 着色器，其他组合均选择 volumetric。把普通玻璃平面的原生对照分数用于评价旋转球体、圆环或组合体会高估证据。本文把两套算法各自重建到可以输出单帧的程度，再说明仓库已有的验证和失败项。项目说明指定 Godot 4.7 和 GL Compatibility。此次阅读了固定提交中的脚本、着色器与存档指标，另按公式计算了中心射线的数值。未在 Godot 或 macOS 原生端重新截图。

## 1. 场景树和模式分派

[控制脚本](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/addons/volumetric_liquid_glass/volumetric_glass_layer.gd#L117-L224)在背景之后、普通控件之前放置全视口 Control。子节点顺序是整视口 BackBufferCopy、全视口 Volume、局部 CanonicalShadow、局部 CanonicalGlass、最上面的 SideContents。两条材质路径均在屏幕原图上采样，阴影和文字不参与之前的背景抓取。若目标框架没有同步屏幕副本，先单独渲染底图到带 mipmap 的纹理。

| 形状与视角 | 材质 | 捕获 | 可见内容 | 逐帧相位 |
|---|---|---|---|---|
| Panel + Side | 任意有效玻璃 | 开 | 阴影、平面玻璃、标签 | 关 |
| Panel + Side | Identity | 关 | 保留标签 | 关 |
| 其他任何组合 | 任意有效玻璃 | 开 | Volume | 仅在启用动画时开 |
| 其他任何组合 | Identity | 关 | 三个光学层及侧面标签均隐藏 | 关 |

identity 同时禁用指针拦截。默认是 Orb、Clear、Three Quarter，动画和交互均未启用。Regular、Clear、Regular Tinted、Clear Tinted 分别编码为 `(clear,tinted)=(0,0),(1,0),(0,1),(1,1)`。下文记 clear 为 C，tinted 为 T，交互能量 E∈[0,1]，暖度 w 默认 0.75，C=1 时宿主将 w 强制设为 0。`sat` 表示裁到 [0,1]，`mix(a,b,f)=(1−f)a+fb`。UV 原点在屏幕左上。两套着色器均为无光照 CanvasItem，明暗由代码主动计算。

## 2. Canonical 平面面板

### 2.1 形状、背景坐标和阴影

[几何配置](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/addons/volumetric_liquid_glass/volumetric_glass_layer.gd#L227-L246)默认矩形左上 (380,602)，大小 440 × 96，单位是宿主的逻辑坐标。正面文字层共享矩形。四角 r=34，限制到短边一半。令 `P=窗口 content_scale_factor`，`s=1/宿主尺寸` 为逐分量倒数。局部 UV 决定形状，SCREEN_UV 决定从背景哪里读。不能混用两者。

```text
p = (UV - 0.5) * size
q = abs(p) - size/2 + r
D(p) = length(max(q,0)) + min(max(q.x,q.y),0) - r
z = -D(p)
g = (D(p+(0.5,0))-D(p-(0.5,0)), D(p+(0,0.5))-D(p-(0,0.5)))
n = g / max(length(g),0.0001)
e = (z >= 0) ? sat(1-z/(15+C)) : 0
lens = e²*(3-2e)
uv = clamp(SCREEN_UV - n*mix(3.2,26,C)*lens*P*s,0.001,0.999)
```

[局部投影](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/addons/volumetric_liquid_glass/glass_shadow.gdshader#L10-L22)单独绘制。面板左上往左上各多留 54，右下另加 (54,30)，最终投影画布为 548 × 180。将圆角矩形中心下移 8 再求距离 Dₛ。画黑色，alpha 为 `0.22·exp(−max(Dₛ+6,0)²/(2·12²))`。向内收 6 让阴影根部离开玻璃边缘。投影自身并未用反向遮罩裁空内区，内部依赖前一层之上的玻璃覆盖。

### 2.2 扩散与色彩变换

[采样核和体色](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/addons/volumetric_liquid_glass/canonical_liquid_glass.gdshader#L22-L97)先区分两种背景处理。Clear 以 LOD 0 取一次。Regular 在 LOD 2.35 取九点，水平、垂直步长为 4Ps，中心 0.28，四个轴向各 0.12，四角各 0.06，合计为 1。每个偏移坐标单独裁在 [0.001,0.999]。记返回 RGB 为 b。LOD 使用带线性 mip 过滤的屏幕纹理。自行生成 mip 链时应对所有通道采用相同下采样规则。

颜色矩阵以下按每行 `(R系数,G系数,B系数,8位偏移)` 表示。前三列乘 0..1 的 RGB，最后一列先除 255 再加。四张矩阵来自该提交的[拟合系数](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/addons/volumetric_liquid_glass/canonical_liquid_glass.gdshader#L68-L113)。保留中间的负值和大于 1 的分量，到最终输出时再裁剪。

| 矩阵 | 输出 | R | G | B | 偏移 |
|---|---|---:|---:|---:|---:|
| 清玻璃前置 A | R |0.724344|−0.171892|0.127461|40.8984|
| A | G |0.069654|0.514368|0.096509|39.1233|
| A | B |0.067487|−0.101700|0.723461|34.4699|
| 普通玻璃后置 B | R |1.677902|−0.618335|−0.180438|6.82167|
| B | G |−0.178502|1.112136|−0.101458|29.125513|
| B | B |−0.077173|−0.230698|1.197948|25.698877|
| 清玻璃染色 D | R |0.053004|0.209435|−0.008474|176.3245|
| D | G |0.099248|0.323315|−0.025185|−50.8425|
| D | B |0.100361|0.345083|−0.016379|−22.3261|
| 普通玻璃染色 F | R |0.054469|0.190262|0.026954|211.7142|
| F | G |0.178054|0.507345|−0.211269|−95.3155|
| F | B |0.155782|0.465979|−0.131520|−55.3333|

```text
Y = dot(b,(0.2126,0.7152,0.0722))
c = C ? A(b) : 1.01*(Y+1.05*(b-Y))+2/255
L = sat(0.5-0.5*(n.x+n.y))
bright = C ? e^6*(0.12+0.58*L) : e^5*(0.06+0.18*L)
dark = e^4*(1-L)*mix(0.04,0.13,C)
tint = 0.56*(1-C)+e^1.7*mix(0.025,0.008,C)+0.025*E
c = mix(c,(1,1-17*w/255,1-42*w/255),tint)
c = mix(c,white,bright)*(1-dark)
if C == 0: c = mix(c,B(c),1-e²)
if T == 1: c = C ? D(c) : F(c)
c = mix(c,white,E*(0.055+0.12*e^2.2))
return (sat(c),sat(z*P))
```

片元颜色采用常规直通 alpha。在宿主切换 Identity 时整层已隐藏。自测取上边缘、无交互、P=2，Regular 向内 7.5 个逻辑单位时 e=lens=0.5，采样向下偏 3.2 个渲染单位。Clear 向内 8 时偏 26。z=0 的几何边界处 alpha 恰为零。若在局部坐标上直接加背景偏移，移动面板会锁住同一片背景。

## 3. Volumetric 的三维场景

### 3.1 相机与屏幕射线

[预设和输入](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/addons/volumetric_liquid_glass/volumetric_glass_layer.gd#L155-L181)设定 yaw 和 pitch，单位为弧度。Side 为 (0,0)，Three Quarter 为 (0.65,−0.18)，Grazing 为 (1.13,0.10)，Top 为 (0.42,0.78)。相机距离根据形状覆盖着色器内的初值。以下长度改用三维场景单位。垂直视场 42°，令 `t=tan(21°)`，`a=视口宽/高`。

```text
O = distance * (sin(yaw)*cos(pitch), sin(pitch), cos(yaw)*cos(pitch))
F = normalize(-O)
R = normalize(cross(F,(0,1,0)))
U = normalize(cross(R,F))
xy = (2*UV.x-1,1-2*UV.y)
ray(xy) = normalize(F + R*xy.x*a*t + U*xy.y*t)
```

[拖动和滚轮](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/addons/volumetric_liquid_glass/volumetric_glass_layer.gd#L249-L275)按下时 E=1，释放 E=0。拖动横向每单位使 yaw 减 0.008，纵向使 pitch 减 0.006，限制在 ±1.18。滚轮每次 ±0.25，距离限在 2.8..8。切换形状或视角重新应用预设。动画以 `phase=(phase+0.55Δ秒) mod 2π` 更新，只进入内部亮带。Panel + Side 即使收到拖动，仍由模式枚举选择平面路径。

### 3.2 四个体积的距离函数

[体积几何](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/addons/volumetric_liquid_glass/volumetric_liquid_glass.gdshader#L25-L88)统一用负值表示内部。球 S(p,c,r)=长度(p−c)−r。三维圆角盒 Box 的 q=abs(p)−h+r，求正部向量长度，加 `min(max(qx,qy,qz),0)−r`。软并集 `J(A,B,k)` 先令 `h=sat(0.5+0.5(B−A)/k)`，返回 `mix(B,A,h)−k·h(1−h)`。

| 形状 | 相机距离 | 包围球半径 | 距离场 |
|---|---:|---:|---|
| Panel |6.5|2.50|Box(p,(2.20,0.48,0.25),0.22) |
| Orb |5.1|1.25|`max(S(p,0,1.18),−S(p,(0.38,0.42,0.82),0.34))`，减去偏心小球挖凹口 |
| Torus |5.2|1.60|`length((length(p.xz)−1.13,p.y))−0.38`，环面轴为 y |
| Cluster |5.7|2.00|`J(J(A,B,0.42),C,0.34)`，三个子形状见下 |

组合体 A 为球心 (−0.72,0.05,0.08)、半径 0.82 的球。B 为球心 (0.58,0.28,−0.12)、半径 0.93 的球。C 为中心 (0.10,−0.62,0.28)、半尺寸 (0.78,0.46,0.58)、圆角 0.34 的盒。软并集有顺序依赖。每个表面法线以 ε=0.0015 对 x、y、z 三个轴分别作正负距离差，合成向量后单位化。

## 4. 找到两个界面

[入口和出口循环](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/addons/volumetric_liquid_glass/volumetric_liquid_glass.gdshader#L90-L124)都在场景坐标中进行。单位方向 d，包围球半径 b。入口先求包围球近交点，避免对大量空像素做全循环。

```text
entry(O,d):
    p = dot(O,d)
    Δ = p²-dot(O,O)+b²
    if Δ < 0: return miss
    l = max(-p-sqrt(Δ),0)
    repeat at most 72 times:
        h = SDF(O+d*l)
        if h < 0.0016: return l
        l += max(0.78*h,0.007)
        if l > 14: break
    return miss

exit(Q,d):
    l = 0.008
    repeat at most 56 times:
        h = SDF(Q+d*l)
        if h > 0.0016 and l > 0.018: return l
        l += max(0.72*abs(h),0.005)
        if l > 7: break
    return miss
```

入口没命中时，执行第二次入口查询，NDC 改成 `xy−(−0.022,−0.035)`。命中则输出透明度 0.15 的黑色，否则全透明。虽然注释提到软阴影与抗锯齿，实际阴影是二值命中，内部记录的最近距离没有用于最终 alpha。重建原图时不要先对阴影做平面高斯，也不要擅自把入口条件变成 abs(h)<阈值。最小步长可能让采样点略微进入物体。

## 5. 空气进入玻璃，再从玻璃射出

[折射及投影](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/addons/volumetric_liquid_glass/volumetric_liquid_glass.gdshader#L126-L178)与[体积主函数](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/addons/volumetric_liquid_glass/volumetric_liquid_glass.gdshader#L191-L256)结合使用。定义安全折射函数 Rf(I,N,η)，I 指向界面，N 与 I 相向。令 `q=dot(N,I)`、`k=1−η²(1−q²)`。若 k≥0，候选向量为 `ηI−(ηq+sqrt(k))N`。k<0 或候选长度小于 0.001 时退回反射 `I−2qN`，否则单位化候选向量。

1. 在入口 `A=O+d·entry(O,d)` 计算外法线 N₁。绿色折射率 `n=1.49+0.025C`。内部方向 `g=Rf(d,N₁,1/n)`。为避免重复命中同一表面，从 `Q=A−0.006N₁` 开始查询出口。失败时用 0.12 作为内部射线长度。出口 `B=Q+g·lengthExit`，法线 N₂，厚度 `H=max(|B−A|,0.01)`。
2. 分别取折射率 `nᵣ=n−0.0030`、`nɢ=n`、`nᵦ=n+0.0035`。每个通道的出射方向为 `oᵢ=Rf(Rf(d,N₁,1/nᵢ),−N₂,nᵢ)`。三个通道共享绿色的出口点和法线。红蓝没有独立追踪出口，且全反射只改方向，没有继续多次追踪内部反弹。
3. 每个通道从 B 向固定相机深度 6.2 投影。`l=max((6.2−dot(B−O,F))/max(dot(oᵢ,F),0.025),0)`，`V=B+l·oᵢ−O`。`Z=max(dot(V,F),0.001)`。屏幕坐标为 `(0.5+dot(V,R)/(2Zta),0.5−dot(V,U)/(2Zt))`，每轴限制到 0.001..0.999。若出口已经比背景平面更远，l 变为零，此时按出口本身投影。这一边界在远相机、厚物体和面板上都可能出现。
4. 让红蓝向绿色收敛，`uvᵢ=mix(uvɢ,uvᵢ,0.48)`。取 LOD `2.4(1−C)` 的 RGB 分量组装折射图 J。U₀ 为同一 LOD 的未变形背景。入射余弦 `c=sat(dot(−d,N₁))`，`F₀=((n−1)/(n+1))²`，`f=F₀+(1−F₀)(1−c)⁵`。透射底色 `K=mix(U₀,J,clamp(0.42+0.20C+0.22f,0,0.84))`。这个混合限制中心畸变，即使轮廓附近也最多采用 84% 的弯曲背景。

## 6. 体吸收、反射、亮带和染色

[最终着色](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/addons/volumetric_liquid_glass/volumetric_liquid_glass.gdshader#L258-L285)按以下次序执行。所有三元颜色乘除均逐通道，不能先将色块合并成标量浓度。

| 参数 | Regular | Clear | 有色覆盖规则 |
|---|---|---|---|
| 体色 M | (1,1−0.07w,1−0.17w) | 白 | 改为 (1,0.08,0.12) |
| 吸收系数 μ | (0.034,0.052,0.084) | (0.010,0.016,0.026) | 改为 (0.018,0.72,0.58) |
| 散射系数 s | 0.14 | 0.018 | 保持原值 |
| 反射权重常数 b | 0.36 | 0.54 | 保持原值 |
| 镜面幂 m | 72 | 150 | 保持原值 |

```text
τ = exp(-μ*H)
color = K*τ + M*(1-τ)*s
ns = (dot(N₁,R),-dot(N₁,U))
v = clamp(SCREEN_UV+ns*(0.018+0.035*f),0.001,0.999)
color = mix(color,1.04*screen(v,LOD=1.6),b*f)
L = normalize((-0.45,0.72,0.58))
spec = max(dot(N₁,normalize(L-d)),0)^m
band = 0.5+0.5*sin(12*H+2.1*A.x-1.8*A.y+phase)
caustic = max(dot(-N₂,L),0)^5 * band * (1-0.3333*sum(τ))
color += (1,0.97,0.92)*(spec*(0.24+0.9*f)+0.28*caustic)
if T:
    dye = color*(1.12,0.54,0.60)+(0.055,0.004,0.006)
    color = mix(color,dye,0.78-0.18*C)
color = mix(color,white,E*(0.045+0.16*f))
return (sat(color),1)
```

吸收随厚度指数变化，局部亮带由正弦函数调制，反射来自附近的屏幕背景。这里的焦散是局部亮度近似，没有将光线散布并积累到真实背景表面。命中玻璃物体时输出 alpha=1，透感来自已合成的环境色。若把渲染结果直接放到另一张底图上，内部仍会保留原图。

## 7. 无需原始截图的数值检查

选择 Orb + Side + Clear，设 UV=(0.5,0.5)，交互和动画关闭。O=(0,0,5.1)，射线 (0,0,−1)，凹口中心到光轴的距离约 0.566，大于凹口半径 0.34，故该射线走完整球体。

| 检查位置 | 理论或按上述循环计算的结果 |
|---|---|
| 包围球入口 | 5.1−1.25=3.85 |
| 真正表面解析入口 | 3.92 |
| 原步进算法入口 | 3.923612，略进入球内 |
| 由 Q 出发的出口步长总和 | 约 2.354174 |
| 出口 z 和实际厚度 | 约 −1.183786，2.360174 |
| 三通道投影 | 皆为 (0.5,0.5)，正入射没有色散偏移 |
| Clear 正入射 Fresnel | 约 0.041931，Regular 约 0.038725 |
| Clear 无染色的 τ | (0.976675,0.962941,0.940480) |

这个算例也暴露了固定背景深度的问题。出口相机深度约 6.284，大于 6.2，额外投影行程裁成 0。中心因对称看不出影响，偏离中心时应额外导出投影行程图和红蓝 UV 差图。Torus 的环轴为 y，Side 沿 z 正视环的侧壁，中心可能命中环壁。检验穿孔时应把相机转向接近环轴，再检查中心透空。

## 8. 上游存档怎样判读

[集成脚本](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/validation/godot/scripts/addon_integration.gd#L15-L70)检查了默认分支、前景跟随、半径限制、Identity 和恢复。一个简单的回归例是尺寸 40 × 20、请求圆角 48，实际传给平面材质应为 10。Identity 后继续保留标签，但捕获、处理和指针拦截均应关闭。

[体积的评分脚本](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/validation/tools/compose-volume-evidence.py#L32-L40)先对原背景和结果取 RGB 绝对差，转灰度，大于 2 计作变化。根据[存档数值](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/validation/captures/volume-metrics.json)，有效材质需全帧 8 位平均绝对差至少 1，改变像素至少 5%，Identity 要求分别不超过 0.25 和 1%，不同视角之间平均差至少 0.5。例如 Clear 球体改变 17.7498% 像素，平均差 3.2028。此测试可以发现着色器失效、视角没有变化或旁路仍在绘制，不能证明光学逼真度。

[SwiftUI 对照实现](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/validation/reference-swiftui/Sources/LiquidGlassReference/main.swift#L131-L203)只针对平面。上游在 2400 × 1600 的图像上比较 sRGB，得分为 `100·(1−RGB平均绝对误差/255)`。[平面存档](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/validation/captures/side-projection-metrics.json)给出的玻璃裁剪区得分如下，有效材质目标为 95，Identity 为 98.5。全窗目标另设为 99.4。

| 背景 | Regular | Clear | Regular Tinted | Clear Tinted | Identity |
|---|---:|---:|---:|---:|---:|
| 港口 |94.93|95.23|96.81|96.68|99.16|
| 夜景 |93.80|96.11|97.16|97.74|98.81|
| 棱镜 |94.81|95.34|96.75|96.89|98.96|
| 建筑 |96.48|95.56|97.37|96.44|99.52|

Regular 在前三张背景未达到裁剪区阈值。港口的同一次结果全窗 99.4954、玻璃裁剪 94.93、控件框内 92.0103，说明大面积未变化的背景会抬高全窗分数。重建时应同时记录全图、玻璃、边缘环带和文字覆盖区。[上游验证说明](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/validation/README.md)明确写出全量对照会停在已知失败项。基础检查入口为 `validation/tools/check.sh`，单做体积取证可运行 `validation/tools/capture-volume-matrix.sh` 和 `python3 validation/tools/compose-volume-evidence.py`。这些是原仓库的复测入口，本次未执行。

## 9. 代码、参考程序和图片来源

根目录 [LICENSE](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/LICENSE) 标出作者及 MIT 文本。[THIRD-PARTY.md](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/THIRD-PARTY.md)另行说明 SwiftUI、AppKit 参考程序使用 Apple 公开 API，项目独立于 Apple。[IMAGE-LICENSES.md](https://github.com/1234igor/volumetric-liquid-glass/blob/b4740edc54f47e22efc4c3fbb3e778489ac8948d/IMAGE-LICENSES.md#L1-L16)区分了 Bernard Spragg 的港口照片及项目生成的夜景、棱镜、建筑图。港口素材标注 CC0 1.0，其他三张标为项目拥有权利范围内的 MIT。README 和验证截图仍涉及各自底图。本文未打包这些资产。若复用原代码和图像，应同时核对这三处说明，并保留适用的版权及许可文本。

---

[返回调研目录](../README.md)
