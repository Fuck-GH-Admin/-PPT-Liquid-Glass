# KWin Blur · 局部背景缓存、重绘范围与圆角磨砂

[KDE/kwin](https://github.com/KDE/kwin/tree/3bd85975a5a5ffdf6c11e8f317735d92d5d614c9) · 固定提交 `3bd85975a5a5ffdf6c11e8f317735d92d5d614c9` · 2026-11-26 · blur.cpp 文件头为 GPL-2.0-or-later，其他文件逐项看声明

**源码导航**　[blur.cpp L211-L345](https://github.com/KDE/kwin/blob/3bd85975a5a5ffdf6c11e8f317735d92d5d614c9/src/plugins/blur/blur.cpp#L211-L345) · [blur.cpp L469-L667](https://github.com/KDE/kwin/blob/3bd85975a5a5ffdf6c11e8f317735d92d5d614c9/src/plugins/blur/blur.cpp#L469-L667) · [blur.cpp L770-L934](https://github.com/KDE/kwin/blob/3bd85975a5a5ffdf6c11e8f317735d92d5d614c9/src/plugins/blur/blur.cpp#L770-L934) · [blur.kcfg](https://github.com/KDE/kwin/blob/3bd85975a5a5ffdf6c11e8f317735d92d5d614c9/src/plugins/blur/blur.kcfg) · [downsample.frag](https://github.com/KDE/kwin/blob/3bd85975a5a5ffdf6c11e8f317735d92d5d614c9/src/plugins/blur/shaders/downsample.frag) · [upsample.frag](https://github.com/KDE/kwin/blob/3bd85975a5a5ffdf6c11e8f317735d92d5d614c9/src/plugins/blur/shaders/upsample.frag) · [onscreen_rounded.frag](https://github.com/KDE/kwin/blob/3bd85975a5a5ffdf6c11e8f317735d92d5d614c9/src/plugins/blur/shaders/onscreen_rounded.frag) · [sdf.glsl](https://github.com/KDE/kwin/blob/3bd85975a5a5ffdf6c11e8f317735d92d5d614c9/src/opengl/sdf.glsl)

**复现范围**　窗口下方的背景何时捕获、怎样按受影响区域更新，以及 GPU 模糊后如何只覆盖指定形状。固定 KDE 镜像提交的 OpenGL 路径，KWin 是桌面合成器。这里只复建模糊插件，不涵盖完整窗口系统。附录有 CPU 核复算，未在 KWin 上截帧。

## 1. 何时读背景

窗口加入、移除、属性或装饰变化时更新记录。按窗口保存模糊区域，按当前渲染视图进一步保存纹理和 FBO，按渲染设备加载着色器。先完成下层场景绘制，到当前窗口的 drawWindow 时先调用 blur，最后再让后续链条绘制窗口内容。这个时间点天然排除了本窗口文字和前景控件，也允许更下层的窗口已经被处理。

内容区域和装饰区域各是可选值。X11 属性的基数为 0 或 1 时按空区域请求，其他合法值以 x、y、宽、高每四个一组。存在非空 Wayland 表面模糊区时取对应区域，内部窗口还可提供 kwin_blur 属性。带透明装饰且支持背景模糊时合入边框区域。二者都不存在便移除对象记录。

- 已有请求但内容区域为空，表示覆盖整个内容矩形。有装饰时按内容左上角平移请求区域，无装饰时按 buffer 与 frame 的左上角之差平移，再与内容矩形相交。最后合入装饰区。
- 桌面窗口跳过。全屏效果期间或窗口经过变换时，受强制模糊标志控制。此快照的缩放判据是横纵比都不同于 1，另外还查平移和 PAINT_WINDOW_TRANSFORMED 标记，不能简化成只看任一轴。
- 更新区域时也把 m_expandSize 交给背景效果项，指定被不透明区域遮盖的下层重绘应向外多考虑多少。这个值与最终取样纹理尺寸分开管理。

## 2. 四套坐标与局部更新

设 R 是实际请求的矩形集合，先按窗口绘制时的缩放和平移变换，再加窗口位置。B 是 R 的外接矩形取整，作为局部图像坐标原点。Bₛ 由 B 乘视口缩放并取整，供最终绘制。B𝒹 是 B 经视口映射到设备坐标后的取整结果，额外包含设备原点差异。

1. 对每个设备重绘矩形 C，先减 B𝒹 的左上角得到局部剪裁。对每一段 Rᵢ，减 B 的左上角、乘视口比例并取整。求两者交集，非空交集组成 effectiveShape。无穷重绘区域直接使用全部局部形状。没有交集就退出。
2. 纹理格式尽量跟随当前目标，无可用目标纹理时用 RGBA8。若尺寸、格式或层数改变，重建 F[0…L]，第 i 张尺寸为 B.size/2^i。全部启用 GL_LINEAR 和 GL_CLAMP_TO_EDGE，清为透明。分配或帧缓冲失败则退出。
3. 计算 dirtyRegion=把设备重绘区向内映射回逻辑坐标后与 B 相交。只把这些小矩形从正在绘制的背景拷到 F[0]，目标位置减 B 的左上角。未变部分来自该窗口在同一视图的旧纹理。
4. 准备首组六个顶点覆盖完整 B，另为每个 effectiveShape 矩形创建两个三角形。离屏降采样和升采样绘制首组六个顶点，最后上屏只画后面的局部矩形。纹理 v 坐标按 1−局部 y/高度 处理。

**重要区别**　局部更新的是初始拷贝和最后绘制。中间多级滤波仍覆盖本窗口的整张局部底图。m_expandSize 用于重绘传播，实际 F[0] 的大小仍是 B.size。不要把该值当成提前给每张纹理增加的固定透明边框。

### 一个空间例子

忽略设备原点差，视口比例为 2，B=(100,60,200,100)，C=(240,160,60,20)，请模糊整个矩形。上屏局部矩形为 (40,40,60,20)。需要从逻辑画面拷贝 (120,80,30,10)，放在 F[0] 的 (20,20)。若将后一个坐标误用为屏幕坐标，增量更新会偏一倍。再测试一个带孔的矩形集合，外接框内的孔不能被最后一次绘制填满。

## 3. 强度如何映射为两种变量

配置初值为 BlurStrength=15、NoiseStrength=5、Saturation=150。四个层数档对应偏移区间 [1,2]、[2,3]、[2,5]、[3,8]，重绘扩展分别为 10、20、50、150。总共 15 个强度。按各区间长度占总长 10 的比例分配档数，向上取整，若最后超出余数则截去。每档内从 j=1 起取 min+(max−min)·j/档数。

| 强度 | 下采样次数 L | offset | 重绘扩展 |
| --- | ---: | --- | ---: |
| 1、2 | 1 | 1.5、2 | 10 |
| 3、4 | 2 | 2.5、3 | 20 |
| 5 至 9 | 3 | 2.6、3.2、3.8、4.4、5 | 50 |
| 10 至 15 | 4 | 3+5j/6，j 从 1 到 6 | 150 |

例如从强度 4 到 5 时 offset 反而变小，整体模糊由金字塔层数和每层偏移共同决定。默认第 15 档为 L=4、offset=8。

## 4. 滤波与末级合成

每次以**读入的纹理宽高** w、h 构造 halfpixel=(0.5/w,0.5/h)。令 T(i,j) 是以当前归一化纹理坐标加 (i,j)⊙halfpixel×offset 所得的双线性读数。D 为 (±1,±1) 四个对角读数和，A 为 (±2,0) 与 (0,±2) 四个轴向读数和。由 F[i−1] 向 F[i] 写 (4T(0,0)+D)/8。再从 F[L] 倒推至 F[1]，每次写 (2D+A)/12。最后从 F[1] 用一样的升采样核直接画到屏幕，保留 F[0] 中尚未模糊的背景。

饱和度 s=配置百分数/100，亮度 Y=0.2126R+0.7152G+0.0722B。最后的颜色矩阵等效于 s·RGB+(1−s)·Y，传入对比度 1。窗口自身不透明度与绘制数据的不透明度相乘为 o，最终混合量 m=o²。普通矩形在 m<1 时用常量 Alpha 混合。圆角变体把窗口框变到设备空间，再减去 Bₛ 左上角，取中心与半宽高，四角半径也按视口缩放并取整。

~~~text
p = fragmentPosition − center
r = 按 p 所在象限选左上、右上、左下、右下的圆角半径
q = abs(p) − halfExtents + r
f = min(max(q.x,q.y),0) + length(max(q,0)) − r
coverage = 1 − clamp(0.5 + f / fwidth(f),0,1)
premultipliedOutput = filteredRGBA × colorMatrix × m × coverage
~~~

圆角变体使用 ONE 与 ONE_MINUS_SRC_ALPHA。若 o=0.8，轮廓线上 f=0，忽略其他 Alpha 时贡献为 0.64×0.5=0.32。窗口自身随后才绘制，文字不会被该核模糊。最后的噪声为可选加法层。强度大于 0 时，生成 256×256 灰度图，每个字节取随机数模强度，按 max(1,主屏逻辑 DPI/96) 缩放，最近邻、重复平铺。用窗口片元坐标除噪声图尺寸读红通道，复制到 RGB，Alpha 取零。默认字节是 0 至 4，均值偏正，不能按零均值噪声还原。

## 5. 复现和反例

[独立采样检查](../experiments/probes.md)设 offset=2、L=3 来隔离步长单位，手动组合不对应界面预置档。256×256 单亮点的水平扩散标准差为 11.979149，而使用目标尺寸的 [Qt 实现](dual-kawase-qt.md)为 9.526279。两者都能保持常量色。比较时要关掉饱和度调整、噪声和圆角。

再让一条细线经过玻璃下方、从可见区域滑到边框附近。每一帧都做一次局部更新和一次清空缓存后的整幅更新，相减检查残影。若出现矩形接缝，依次检查视口原点、坐标向内取整、换视图后重用旧 FBO、模糊影响范围不足以及错误地把上一次模糊输出写回 F[0]。即便在没有图形接口的实现中，这个对照也可以验证增量刷新是否正确。

---

[返回调研目录](../README.md)
