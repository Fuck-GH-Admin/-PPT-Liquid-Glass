# LiquidSlide · 将旋转形状的真实背景变成可重算的图片填充

[ZiChen-Whisper/LiquidSlide](https://github.com/ZiChen-Whisper/LiquidSlide/tree/a5cb8a0465b5f60344d9c068d7a3200ca66dd659) · 固定提交 `a5cb8a0465b5f60344d9c068d7a3200ca66dd659` · 2026-12-02 · MIT

**源码导航**　[PowerPointBridge.cs L152-L364](https://github.com/ZiChen-Whisper/LiquidSlide/blob/a5cb8a0465b5f60344d9c068d7a3200ca66dd659/src/LiquidSlide.ComAddin/PowerPointBridge.cs#L152-L364) · [LiquidSlideWindow.cs L98-L110](https://github.com/ZiChen-Whisper/LiquidSlide/blob/a5cb8a0465b5f60344d9c068d7a3200ca66dd659/src/LiquidSlide.ComAddin/LiquidSlideWindow.cs#L98-L110) · [RenderCoordinator.ts](https://github.com/ZiChen-Whisper/LiquidSlide/blob/a5cb8a0465b5f60344d9c068d7a3200ca66dd659/src/host/RenderCoordinator.ts) · [image.ts](https://github.com/ZiChen-Whisper/LiquidSlide/blob/a5cb8a0465b5f60344d9c068d7a3200ca66dd659/src/rendering/image.ts) · [geometry.ts](https://github.com/ZiChen-Whisper/LiquidSlide/blob/a5cb8a0465b5f60344d9c068d7a3200ca66dd659/src/domain/geometry.ts) · [settings.ts](https://github.com/ZiChen-Whisper/LiquidSlide/blob/a5cb8a0465b5f60344d9c068d7a3200ca66dd659/src/domain/settings.ts) · [ContourDistanceField.ts](https://github.com/ZiChen-Whisper/LiquidSlide/blob/a5cb8a0465b5f60344d9c068d7a3200ca66dd659/src/rendering/ContourDistanceField.ts) · [index.js L617-L1019](https://github.com/ZiChen-Whisper/LiquidSlide/blob/a5cb8a0465b5f60344d9c068d7a3200ca66dd659/vendor/liquid-dom/index.js#L617-L1019) · [slidePackage.ts](https://github.com/ZiChen-Whisper/LiquidSlide/blob/a5cb8a0465b5f60344d9c068d7a3200ca66dd659/src/mac/slidePackage.ts)

**复现目标**　在有背景照片、一个旋转的自由形状和上层文字的幻灯片中，预览时只改变面板，确认后只改变所选形状的图片填充。轮廓内的留白、空洞和边缘斜率都应对齐。本文以 Windows COM + WebView2 主路径为准，末段注明 Mac 分支。依据为固定版本源码与该版本附带的补丁，未运行 Office。

## 一次应用的时序

1. 面板绑定文稿窗口。要求在形状选择模式下仅选一个有面积的 AutoShape 或自由曲线。记录文稿会话 ID、SlideID、形状 ID、左上角、宽高、旋转、层级、页面宽高、调整值与轮廓。椭圆在宽高相对误差 ≤1% 时走正圆，圆角矩形读第一个调整柄，其余走任意轮廓。
2. 获取背景时遍历形状，逐一保存层级大于等于目标的 Visible 值并隐藏它们。按宽 2560 px、高 max(1, round(2560×页高/页宽)) 导出。即使导出失败也要逐个恢复原可见性和选区、清临时文件。这里会短暂改变原页可见性。记住原本隐藏的对象，别把它也打开。
3. 建立带外扩边距的局部底图，光学计算在形状自己的水平坐标系完成。只裁最终填充区域，先铺同一区域的底图再叠 GPU 输出，由 PowerPoint 对最终填充再次按原形状裁切。
4. 验证选中对象及几何快照仍相同，写临时 PNG，调用原形状的 `Fill.UserPicture`，图片亮度赋 clamp(0.5 + brightness/200,0,1)。序列化设置、清理同前缀 Tags、每 220 字符一块，后缀 00、01…，按序拼回。另有独立阴影命令，外阴影、黑色、透明度 0.95、模糊 20、Size 1.02、双偏移 0。描边单独移除。
5. **最终对象仍为一个形状**。代码中确实调用了 Group，但该组只服务于下一节的临时 SVG 标定，随后即删。文本框、多对象组和表格不能套用这个单形状入口。直接覆盖填充前另存副本，不能从材质参数还原任意旧图片填充。

## 自由形状的坐标标定

形状自身的透明边距可能属于其几何。若按可见像素裁紧，会把空白重新拉满。复制目标，旋转清零，清文字、线条、阴影、发光、软边、三维和反射，填不透明白。在同一个局部矩形下垫颜色为 #010203 的无效果实心矩形，送到后面。只组合这两件副本，导出 SVG。

解析 XML 时移去含 filter 的节点，查找唯一同色矩形，要求它是 g 的直接子元素且自身无 transform，读取其 x、y、width、height 作新 viewBox，删除标定框。删除父组的定位变换和裁切，保留其内部路径、定义与孔洞。设置 preserveAspectRatio=none，栅格目标尺寸为原 pt 宽高分别乘 min(8,4096/max(w,h)) 后向上取整。不存在唯一标定框、无路径或坐标不符即失败。几何缓存键含尺寸、翻转、类型、调整柄及自由曲线节点和线段类型。

## 局部底图与距离场

PowerPoint pt 乘 4/3 得 CSS px。令 s 为输出倍率，默认 2。外扩 P 为下式，量纲 CSS px。

```text
P = ceil(max(24, 2·blur, bezelWidth + 2·displacementBlur,
             abs(reflectionOffset) + bezelWidth, 0.35·thickness))
localOut = round(s · ((w,h) + 2P))
原页某底图像素 q → s · (localSize/2 + R(-θ) · (q/sourceScale - centerCss))
sourceScale = 导出位图尺寸 / 页面CSS尺寸，逐轴计算
```

局部画布不含 alpha，画布外无原图的部分要专门检查黑边。正圆半径取短边一半，圆角矩形取短边乘 clamp(调整值或 0.16667,0,0.5)。自定义轮廓生成负内正外距离场。令 E=(w,h)+2P+4、设备纹理最大边为 M，场倍率 f=min(2s,(M−2)/Ex,(M−2)/Ey,√(15000000/(Ex·Ey)))，低于 s 报错。四边各留 b=max(2,ceil(Pf))，图形按 f 倍栅格化。

```text
a = 覆盖率，0..1，至少一个像素 a≥0.5
A = 若 a=1 取 1e20，否则 max(a−0.5,0)^2
B = 若 a=0 取 1e20，否则 max(0.5−a,0)^2
D = sqrt(EDT²(B)) − sqrt(EDT²(A))
```

EDT² 在每行再每列做一维最小卷积 min_i(F[i]+(x−i)²)。用单调栈放候选 i 和生效起点。新位置 j 与栈顶 i 的交点为 (F[j]−F[i]+j²−i²)/(2(j−i))，不大于栈顶起点就弹栈重算，随后扫描每个 x 取当前有效抛物线。每 128 行或列让出一次事件循环。将浮点位保存到 r32uint，着色器按浮点解释四邻再双线性插值。局部 CSS 坐标 p 映为 pf+b−0.5，越界时在钳制点的距离上加越界长度，再除 f，最后按形状变换换成屏幕距离。

## 光学核与写回

本项目带本地改过的 Liquid DOM core 0.1.1，任意轮廓模式每容器只放一个 Glass。以下按其内置版本复建默认凸面。模糊均可先用同半径分离滤波核验证结构，精确像素比较需按内置多级滤波权重。几何长度进入 GPU 后乘 s。

- 默认背景模糊 3、倒角宽 36、厚度 90、位移倍率 1、斜率场模糊 6、IOR 1.3、色散 0.05、光向角 −π/4、双向高光强度均 0.8、宽 1、衰减 1、锐度 3、白光权重 0.5、反射偏移 18、白色染色 0.1、整体不透明度 1。
- 距离 d，外法向 n 为距离梯度归一化。覆盖 m=1−smoothstep(0,1.4,d)。宽 B=max(倒角宽,2·max(fwidth(d),0.75))。u=1−clamp(−d/B,0,1)，高 h=√max(1−u⁴,0.0001)，斜率 2u³/h，上限 tan(85°)。存 (n·斜率·m,m)，模糊后用前两通道除以模糊后的 m，分母 ≤0.0001 归零。这样轮廓附近不会被透明区稀释。
- N=normalize((模糊斜率.xy,1))，I=(0,0,−1)。对 R/G/B 分别使用折射率 1.35/1.30/1.25。令 η=1/折射率，c=N·I，T=ηI−(ηc+√(1−η²(1−c²)))N。像素采样位移为 T.xy/max(−T.z,0.0001)·(厚度+B·h)·位移倍率。在模糊底图逐通道采样，再按白色染色比例混合。
- 屏幕距离 e=d/max(长度(∂x d,∂y d),0.25)，向内距离 l=max(−e,0)。高光带为 [1−smoothstep(0,1,e)]·[1−smoothstep(W,W+1,l)]。方向 L=(sinθ,−cosθ)，两侧分别以 max(±n·L,0)^锐度 乘该侧强度减衰减项后的值，衰减项为 falloff·clamp(l/max(W,1),0,1)²。各项钳制 0..1，相加乘带宽遮罩得 H。
- 反射取外移 n·反射偏移的模糊背景。Y 用 0.2126/0.7152/0.0722。按 smoothstep(0.2,0.85,Y反射)·(1−smoothstep(0.35,0.85,Y折射)) 从未染色折射色过渡到反射色，得边色。内部先按 m 覆盖底图，再按 H 叠边色并加 0.5H 白光。整体按 opacity 混回原图。纹理读取到 CPU 时每行字节向上对齐 256，逐行剥离补齐，避免窄图错行。

## 预览事务、测试与变体

```text
每 250 ms 且面板可见、窗口激活、鼠标释放、无请求时获取轻量指纹
首次变更只记候选，下一次仍相同且和已发布值不同才通知面板
生成任务串行执行，阶段间丢弃过期请求
缓存键 = 形状快照 + 生效设置 + 底图内容
显式应用前再检查形状，允许强制重复应用，预览永不自动写回
```

单改背景且选中形状没变化，轮询未必发现。指纹相等不能证明底图未变。Mac 路径的 slidePackage.ts 将单页压缩包拆成临时副本，背景支路移除目标及上层，遮罩支路清掉所有对象、放大原几何为白形黑底，关闭母版形状，删除计时和切换，再交宿主取图。

**数值检查**　默认 P=54。宽 180 pt、高 72 pt 得 240×96 CSS px，局部纹理 696×408，裁出 480×192。读回局部 696×4=2784 字节，行跨度 2816。将形状旋转 90°，其局部右方对应原页下方。孤立覆盖率 0.75 且无更近种子时距离 −0.25 场像素。默认参数下完全平坦处三通道位移均为零。

**证据边界**　形状交互、SVG 导出和 Tags 的实际往返尚需目标 PowerPoint 验证。代码中的校验范围可复现，不能据此推断所有版本都保留原始字符串大小写。第三方来源见 [项目声明](https://github.com/ZiChen-Whisper/LiquidSlide/blob/a5cb8a0465b5f60344d9c068d7a3200ca66dd659/THIRD_PARTY_NOTICES.md)。

---

[返回调研目录](../README.md)
