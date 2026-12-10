# PowerPointLabs · 把选区背后的画面做成可编辑磨砂组件

[PowerPointLabs/PowerPointLabs](https://github.com/PowerPointLabs/PowerPointLabs/tree/79e6be4882b736a0cb4828e06a96286de9b3aed6) · 固定提交 `79e6be4882b736a0cb4828e06a96286de9b3aed6` · 2020-05-16 · GPL-2.0

**源码导航**　[EffectsLabBlur.cs L39-L161](https://github.com/PowerPointLabs/PowerPointLabs/blob/79e6be4882b736a0cb4828e06a96286de9b3aed6/PowerPointLabs/PowerPointLabs/EffectsLab/EffectsLabBlur.cs#L39-L161) · [EffectsLabBlur.cs L206-L298](https://github.com/PowerPointLabs/PowerPointLabs/blob/79e6be4882b736a0cb4828e06a96286de9b3aed6/PowerPointLabs/PowerPointLabs/EffectsLab/EffectsLabBlur.cs#L206-L298) · [EffectsLabSettings.cs](https://github.com/PowerPointLabs/PowerPointLabs/blob/79e6be4882b736a0cb4828e06a96286de9b3aed6/PowerPointLabs/PowerPointLabs/EffectsLab/EffectsLabSettings.cs) · [EffectsLabUtil.cs L19-L60](https://github.com/PowerPointLabs/PowerPointLabs/blob/79e6be4882b736a0cb4828e06a96286de9b3aed6/PowerPointLabs/PowerPointLabs/EffectsLab/EffectsLabUtil.cs#L19-L60) · [CropToShape.cs L79-L178](https://github.com/PowerPointLabs/PowerPointLabs/blob/79e6be4882b736a0cb4828e06a96286de9b3aed6/PowerPointLabs/PowerPointLabs/CropLab/CropToShape.cs#L79-L178) · [GraphicsUtil.cs L250-L260](https://github.com/PowerPointLabs/PowerPointLabs/blob/79e6be4882b736a0cb4828e06a96286de9b3aed6/PowerPointLabs/PowerPointLabs/Utils/GraphicsUtil.cs#L250-L260)

**研究边界**　复原 Effects Lab 中的 Blur Selected，以及它调入的 Crop Lab。另两个按钮 Blur Remainder 和 Blur Background 会走效果页构建分支，不在这条调用链里。证据为下列固定版本的源码，未在 Windows 或 WPS 运行。仓库采用 GPL-2.0，下面给出行为规格和独立推导的检查值。

## 读懂最后要生成什么

一张页面有照片、标题框和任意形状，用户选择标题框、普通圆角矩形或自由形状。消除选区本身，导出其余画面，只为这次选区做一张磨砂全页图。对每个目标，取同位置的子图并让 PowerPoint 负责原生形状的裁切。文字保留为可编辑形状。显式使用 Group 的分支如下。

| 输入 | 下层 | 可选中层 | 上层 | 最终对象 |
| --- | --- | --- | --- | --- |
| 文本框 | 新矩形内的磨砂图 | 黑色染色层 | 隐藏填充和线条的原文本框 | 一组 |
| 占位符 | 新矩形内的磨砂图 | 同上 | 原占位符 | 返回多个名称，未组合 |
| 有非空白文字的普通形状 | 原形状删字后换填充 | 同上 | 复制并去底的文字形状 | 一组 |
| 无字形状 | 原形状换填充 | 有则生成 | 无 | 有染色才组合 |
| 嵌套组 | 递归拆成成员后各走自己的分支 | 依设置 | 依成员 | 不保留原组树 |

因此图层数、对象身份以及是否仍是原始标题框，都需要按分支判断。选择一个组作为输入并不意味着结果仍只有一个组。

## 一、导出时排除选区

入口 ExecuteBlurSelected 支持子选区、形状和文字选区。先检查非空，成员必须属于占位符、文本框、自选图形、任意多边形或组。组内的叶子在解组时再次检查。多选时先临时合组，以便记下统一的 Left、Top。单选直接记录。用 PPLClipboard 的 LockAndRelease 包住以下步骤。

1. Cut 所选范围，使目标本身不出现在下一张图里。
2. 调用 GraphicsUtil.ExportSlide 输出临时 blur.png。导出宽高是页面点数乘 PictureExportingRatio 后取整，静态初值是 330/72，压缩设置可切换到 96/72。
3. 在原路径调用 BlurImage 处理 PNG，再从剪贴板 Paste 到当前页。
4. 将粘贴范围移回刚才的位置。若曾临时合组，则先解除这层组。把所有形状放入列表，遇组则拆组并将子项追加到列表末尾，遇损坏对象尝试修正。最终只对合法叶子运行合成。
5. 收集各分支返回的新名字，以 Shapes.Range 构造并选中完整结果。异常在外层记录并显示，失败返回空。

这是一种一次截图服务整个选区的办法。未选中的、更靠前的贴纸也会出现在截图中。两个同时选中的相交卡片会一起从图中消失，靠上的卡片也取不到下面那块被选中的卡片。剪贴板锁保护的是剪贴板访问，这里看不到完整的文稿事务回滚。临时文件也是固定名称，重入执行要额外隔离。

## 二、模糊百分比的实际含义

默认自定义值 30，IsTintSelected 默认 false。百分比等于零直接跳过 BlurImage 的图像处理，后续裁切、写回乃至染色照常执行。非零时以 C# 正整型除法和默认 Math.Round 为准。

~~~text
degree = 50 + floor(percent / 2)
h1 = round(1100 - 10.89 × degree)
w1 = round(h1 × W0 / H0)
small = ImageProcessor.Resize(original, w1, h1)
soft = small.GaussianBlur(5)
output = Resize(soft, W0, H0, Stretch)
~~~

5 是交给 ImageProcessor 的实参，此处不把它换算为某个同名库的 σ。复原到像素级还需锁定同一图像库、默认缩小插值、浮点舍入和编码参数。算法利用更低分辨率放大同一固定模糊核的视觉范围。高值时不宜用百分比线性乘常数替代。

| 输入百分比 | degree | 16∶9 工作图宽×高 | 结果解释 |
| --- | --- | --- | --- |
| 0 | 不进入 | 沿用原图 | 只做裁切 |
| 30 或 31 | 65 | 697×392 | 相邻奇偶可能完全相同 |
| 50 | 75 | 503×283 | 先四舍五入高，再按比例算宽 |
| 100 | 100 | 20×11 | 只剩大色块 |

## 三、从整页坐标回到局部纹理

形状未旋转时，令 r 为同一次导出使用的比例，源矩形是 (Left·r, Top·r, Width·r, Height·r)。KiCut 创建相同整数宽高的 32 位 ARGB 位图，调用 DrawImage 把源矩形画到从原点开始的整张小图。源和目标矩形用整数截断。默认 magnifyRatio=1。不要在这里额外估算屏幕缩放。

形状已旋转时，获取 PPShape 的 ActualTopLeft 并乘 r，记为 a。将全页图画到同尺寸的临时画布，使用高质量双三次。按 GDI+ 的默认矩阵顺序先调用 Translate(−a.x,−a.y)，再调用 RotateAt(−θ,a)。几何等价于将原图点 p 映为 R(−θ)·(p−a)，再自 (0,0) 裁取未旋转宽高乘 r。逆向采样写法更容易检查，局部点 u 对应底图 a+R(θ)·u。之后形状自己的旋转会重新把纹理置于原来的方向。

KiCut 还允许放大。令 s=1/magnifyRatio。源宽高取 w·s、h·s。原版源左上角的 x、y 各加 (1−s)·w/2，纵向也用了宽度。矩形在非默认放大时会发生偏移。比如 200×80 放大两倍，实际偏移 (50,50)，严格居中为 (50,20)。这个差别在默认参数下为零。

将小图保存为 currentFillInBg.png，调用目标的 Fill.UserPicture，然后关闭 Line.Visible。此处显式传 isInPlace=true，因此保留被填充的对象。通用函数另有复制后删除原形状的返回分支，不能误用到这里。

## 四、合成与分组的细节

- 文本框或占位符先置顶、关闭填充与线。按原几何和旋转角创建矩形，移到其正下方并写入图片。添加染色层时，它被移到矩形正上方，仍在正文下。占位符直接返回成员名，普通文本框才调用 Group。
- 普通形状若有非空白文字，先移到前面，原位复制一份，关闭副本的底和线，移到原形状正上方。无论有没有文字，都对底形执行 DeleteText 后写图。最终名字数量大于 1 时发起 Group，否则直接返回唯一名字。
- GenerateOverlayShape 一般原位复制已去字的磨砂底形，若输入是图片则另做同尺寸同旋转的矩形。设实心黑色、透明度 0.8、无边线。取中灰 150 作中心像素，忽略颜色空间差异，叠黑后约 120。文字不该变暗。

## 五、最短的复现实验

在 960×540 pt 页面放每 24 pt 一条的棋盘格，放左上 (72,36)、宽高 (144,72) 的文本框。若 r=330/72，整图约 4400×2475，源区约 (330,165,660,330)。压缩档 r=96/72 时整图约 1280×720，源区约 (96,48,192,96)。两档底纹网格交点均应在相同页面坐标。旋转 30° 重做，用带方向箭头的底图验证旋转符号。

再加入一条横跨选区的前景线、一个两层嵌套组和一个占位符，分别记录结果对象数、文字是否双份、上层线条是否被烤入底图。移动成品时图片随对象移动，原逻辑中没有重算新位置的监听。剪切粘贴后也不能假定动画目标、原图层顺序和自定义标签全部保持。最有价值的独立验证是对已组合对象内部的材质子形状再次执行 UserPicture，检查两个宿主能否不拆组更新。该验证超出上游已经实现的流程。

---

[返回调研目录](../README.md)
