# Liquid-Glass · 玻璃卡片、拖动预览与跨页视频烘焙

[crispyDanJuan/Liquid-Glass](https://github.com/crispyDanJuan/Liquid-Glass/tree/6aafc024d4ea18a553c312562034e66e3e3669ca) · 固定提交 `6aafc024d4ea18a553c312562034e66e3e3669ca` · 2026-12-07 · MIT

**源码导航**　[NativeGlassEngine.cs L1209-L1555](https://github.com/crispyDanJuan/Liquid-Glass/blob/6aafc024d4ea18a553c312562034e66e3e3669ca/plugin/csaddin/NativeGlassEngine.cs#L1209-L1555) · [Connect.cs L5084-L5120](https://github.com/crispyDanJuan/Liquid-Glass/blob/6aafc024d4ea18a553c312562034e66e3e3669ca/plugin/csaddin/Connect.cs#L5084-L5120) · [Connect.cs L751-L905](https://github.com/crispyDanJuan/Liquid-Glass/blob/6aafc024d4ea18a553c312562034e66e3e3669ca/plugin/csaddin/Connect.cs#L751-L905) · [PptAnimParser.cs L1397-L1440](https://github.com/crispyDanJuan/Liquid-Glass/blob/6aafc024d4ea18a553c312562034e66e3e3669ca/plugin/csaddin/PptAnimParser.cs#L1397-L1440) · [Transition.cs L822-L924](https://github.com/crispyDanJuan/Liquid-Glass/blob/6aafc024d4ea18a553c312562034e66e3e3669ca/plugin/csaddin/Transition.cs#L822-L924) · [Transition.cs L1269-L1525](https://github.com/crispyDanJuan/Liquid-Glass/blob/6aafc024d4ea18a553c312562034e66e3e3669ca/plugin/csaddin/Transition.cs#L1269-L1525) · [engine.js](https://github.com/crispyDanJuan/Liquid-Glass/blob/6aafc024d4ea18a553c312562034e66e3e3669ca/studio/engine.js) · [NOTICE.md](https://github.com/crispyDanJuan/Liquid-Glass/blob/6aafc024d4ea18a553c312562034e66e3e3669ca/NOTICE.md)

**复现目标**　在两页不同底图之间移动一块带文字的圆角玻璃，边缘保持清晰折射，正文位于效果上方。选用桌面 COM 加载项的 C# 软件渲染路径。它还附有独立 Studio 和浏览器实现，不能把 Studio、早期说明与此提交的实际调用混为一谈。Connect.RenderMany 先尝试 NativeGlassEngine，失败任务进入后备队列。以下依据源码，未执行安装程序或放映。

## 一、从 PowerPoint 得到可往返的卡片

- 读每个目标的 pt 几何、圆角、目标及旧材质图 ID，取一批对象的最低截断层级 z。HideForCapture 对其他玻璃保留低于 z 的对象，隐藏本批、过渡产物和上层。普通对象隐藏目标和 z 以上的对象。无定位对象时隐藏所有玻璃，仅保留宽和高都至少为页面 92% 的普通底图。记录可见性，导出 JPG 后恢复。一次共用底图时，多张不同 z 的卡片可能漏掉中间层，尤其应测交叠场景。
- 按导出像素/pt 将各卡片映到局部取样框，额外留出阴影空间。输出透明 PNG，去空边后使用裁切起点换回 pt。先嵌图，成功再清旧资源。图片在目标后，保存 LG_Kind 和 LG_Data，含材质、目标及页 ID、原框、四边外扩、形状、截取信息和旧填充。目标另外保存 LG_Applied、LG_OwnerKey、LG_Params、LG_Fill。目标保留原生文字，图片与目标仍是配对对象。
- 观察器周期 180 ms，按键观察 20 ms，快速跟随 25 ms。按下时若能得到去边卡片图，临时设为目标自身的图片填充并隐藏伴随图片，记录预览标志。否则按 (left−padL,top−padT,w+padL+padR,h+padT+padB) 调整伴随图片，四项误差都小于 0.25 pt 时跳过。松开或超出 8 s 保护期限就退出快速模式、恢复目标外观、对齐并显示图片。跟随帧是已有图，重新取景才改变折射。

## 二、CPU 光学核心

BGRA8 行并行，坐标原点左上，像素中心 (x+0.5,y+0.5)。下文默认值来自 CardSpec.FromDict 的缺字段回退，不代表 UI 各预设。所有距离用渲染 px，角度用弧度，C 表示 clamp 到 0..1，S(a,b,x) 为把 x 从 [a,b] 映到 [0,1] 后做三次平滑 t²(3−2t)。

### 轮廓与法线

对像素中心减卡片中心得 v，逆旋转得 p。半宽高 b，m=min(b)，半径 r=min(m,max(0,36))，圆角指数 n 默认 4，r>0.995m 时强制 2。令 q=abs(p)−b+r，a=max(q,0)，k=(a.xⁿ+a.yⁿ)^(1/n)，有符号距离 d=min(max(q.x,q.y),0)+k−r。两分量都正时再除以长度 |(a/k)^(n−1)|，n=4 时把该长度限制到 [0.8,1]，一般指数用 [0.75,1]。角部法线方向按 sign(p)·q^(n−1) 归一化，其余走 q 较大的一轴。旋回屏幕得到外法向 g。

椭圆分支令 j=|p/b|，用 (j−1)j/|p/b²| 近似距离，中心返回 −m。三角形顶点为 (0,−by)、(−bx,by)、(bx,by)，每条边用夹紧到线段的正交投影取最短距离，三条叉积一致表示内部，取负号。两种轮廓可用距离差分验证外法向。

### 折射和色散

```text
B = clamp(18,1,max(1,0.55m))
W = max(0.001, r>1 ? min(1.45B,0.95r) : 1.45B)
I = clamp(ior,1.05,2.4)                  默认 1.52
K = (thickness/40) · clamp((I−1)/0.52,0.25,2.2)  默认厚度 40
l = max(−d,0)       a = 1−C(l/W)        h = max(0.0001,1−a⁴)^0.25
slope = a^(1.15+edgeAngle)/(h³+0.28)    默认 edgeAngle=1.15
T = slope · edgeBend · 1.65 · K · refract     默认 0.85 和 1
si = T/√(1+T²)     st = si/I
bend = min(0.52m, B·1.18·min(2.2,0.55+0.45K·refract)·(si−st)/√max(0.04,1−st²))
base = 像素中心 − g·bend − v·0.013K
z = C(dispDepth)                         默认 0
reach = mix(6,max(3.4W,12),z)
split = min(dispersion·(7+15z)·K,0.45m)       默认 dispersion=0.35
Δ = split · (1−S(0.22reach,reach,l)) · (0.35+0.65min(slope,1.5))
```

Δ>0.05 px 时 R 取 base−gΔ，G 取 base，B 取 base+gΔ，否则同点。采样先乘目标纹理与原图的逐轴尺寸比再减 0.5，边界钳制并双线性读取。距离超过 max(W,reach,1.35B,2.7) 只需中心放大取样。切勿用每个通道的颜色乘数替代空间偏移。

磨砂半径大于 0.4 才启用。图像先 2 倍降采样，半径 ≥16 且两边 ≥16 时再减半。令比例 f=0.5 或 0.25，σ=max(0.75,0.62·半径·f)，三次盒式模糊。取不超过 √(4σ²+1) 的最大奇数 a，前三次中前 round((12σ²−3a²−12a−9)/(−4a−4)) 次核宽为 a，剩余用 a+2，分别做横纵滑窗。磨砂底片的边缘再混回高清底片，高清路径把 bend 放大至 1.35 倍，权重为 0.85(1−C(l/(1.35B)))^0.9。

### 明暗、颗粒和外影

1. 以 Rec.709 权重取样本亮度 Y，做 Y+(RGB−Y)·饱和度，磨砂/清晰的饱和度为 1.12/1.05，增益为 1.012/1.005，偏置为 0.004/0。去色比例乘在饱和度上，暗化乘 (1−0.62·暗化)，提亮向白插值 0.55·提亮。默认以 0.12 向白色乘 (0.40+0.95Y) 插值。有色染色额外计算 RGB 乘滤色系数，再向染色乘 (0.35+0.55Y) 过渡。滤色系数为 mix(白,染色,0.92C(1.15·tint))，过渡权为 0.85C(0.72·tint)。与前一路混合权为 C(1.4·(1−min(染色)))。
2. 令 f=1−S(0,B,l)，内暗乘 1−0.14·inner·f·(0.25+0.75C(gy))，inner 默认 0.5。j=g·(−0.55,−0.83)，A=max(j,0)^1.55，D=max(−j,0)^2.2。白光加 0.85[f^3.2(0.04+0.52A+0.24D)+(1−S(0,1.6,l))(0.12+0.68A+0.34D)+0.16max(−gy,0)(1−S(0,2.75,l))]。
3. 颗粒坐标为局部 p 按颗粒角旋转后逐轴乘 (0.14,0.075)/1.31，记为 u。晶格哈希先令 t=fract(格点·(123.34,456.21))，两轴各加 dot(t,t+45.32)，取两分量乘积小数部。四邻按平滑小数插值产生 V。RGB 同加 0.15·0.55·(0.62V(u)+0.38V(2.35u+7.3)−0.5)。
4. 主体 alpha=(1−S(−0.75,0.75,d))·opacity。d>0.75 时，改以 p.y−14 算阴影距离，负值归零得 t，透明度权重为 0.5·opacity·(0.45exp(−t²/392)+0.42exp(−t²/72))，再乘距画布边界 0..24 px 的平滑淡入，阴影 RGB 字节为 (3,4,9)。透明导出与整帧合成分开。

## 三、把普通动画和跨页切换拆成可渲染帧

**页内**　PptAnimParser 读 MainSequence，依次建单击组。每遇单击就把并行起点和已知结束时刻重置为 0。与上一项同时使用并行起点，上一项之后把起点更新为此前最大结束时刻。再加各自 delay。EffectType 1 跨度记零，其余 duration·(AutoReverse?2:1)·max(1,repeat)。按可见性记录每段开始时应隐藏的背景对象。加速 a、减速 b 约束在 0..1，和超 1 则一起归一。峰速 v=1/(1−(a+b)/2)，加速段进度 vt²/(2a)，中段 v(t−a/2)，减速段 1−v(1−t)²/(2b)，零长段跳过。

**跨页**　A、B 各收集一次玻璃端点。按 !! 显式名字、同源键、相同非空文本或非通用名称依次贪心配对。只各余一件时强配。多件时中心距离超过 max(300 pt,0.90·页对角线) 的忽略，形类不同加 0.25 倍对角线的代价，剩余候选按代价升序一对一选取。未配对者淡出或淡入，按终点 z 或仅有的起点 z 排序。相同文本的多张卡会有歧义。

```text
对第 i 帧，u=i/(N−1)，只有一帧则取 1
普通模式 e=u²(3−2u)
Morph 近似用三阶 Bézier (0,0),(.22,.02),(.35,1),(1,1)
在 [0,1] 二分 20 次反解 x(t)=u，再取 y(t) 得 e
首尾直接使用 A/B 底图，中间可读取剔除玻璃的原生切换视频或底图混合
根据 e 插值中心、宽高、光学参数、透明度，旋转走最短角
椭圆与矩形用有效半径和角指数过渡，三角形与其他形状之间用两层淡变
每帧在当帧背景上重新渲染玻璃并合成文字覆盖层，输出不透明 BGRA
最后一帧可重复填尾，整帧编码 MP4
```

码率按 clamp(宽·高·fps/4,8000000,28000000) 取值。保留目标页原切换类型、时长和参数，禁用原切换，选择目标页开场或中间桥接页承载视频。烘焙帧里的文字是图像覆盖层，编辑源仍需保留。跨页对应和两形状拓扑融合是两种需求，这套匹配没有直接完成液滴融合。

**检查点**　卡片宽 240、高 120、r=36，默认 B=18、W=26.1、中心 bend 与色散均为 0，边缘覆盖率 0.5。若首动作延迟 0.2 s、持续 1 s，并行项延迟 0.1 s、持续 2 s，下一项在上一组之后再延迟 0.3 s，应从 2.4 s 开始。跨页 u=0.5 时 Morph 进度约 0.744310，普通模式为 0.5。点检首尾背景、前景文字是否重影，以及删除视频后能否恢复原切换。

---

[返回调研目录](../README.md)
