# PowerPointAddIn · 背景填充、原生浮雕与可还原双层组合

[Canary1113/PowerPointAddIn](https://github.com/Canary1113/PowerPointAddIn/tree/9d32c415b698dfd067101edd0e24a82a83033e6b) · 固定提交 `9d32c415b698dfd067101edd0e24a82a83033e6b` · 2026-05-24 · 未识别到仓库级开源许可证，仅作公开实现研究

**源码导航**　[LiquidGlassEffectService.cs L94-L322](https://github.com/Canary1113/PowerPointAddIn/blob/9d32c415b698dfd067101edd0e24a82a83033e6b/PowerPointAddIn/Effects/LiquidGlassEffectService.cs#L94-L322) · [LiquidGlassEffectService.cs L325-L549](https://github.com/Canary1113/PowerPointAddIn/blob/9d32c415b698dfd067101edd0e24a82a83033e6b/PowerPointAddIn/Effects/LiquidGlassEffectService.cs#L325-L549) · [BackgroundImageService.cs L24-L69](https://github.com/Canary1113/PowerPointAddIn/blob/9d32c415b698dfd067101edd0e24a82a83033e6b/PowerPointAddIn/Effects/BackgroundImageService.cs#L24-L69) · [BackgroundImageService.cs L129-L295](https://github.com/Canary1113/PowerPointAddIn/blob/9d32c415b698dfd067101edd0e24a82a83033e6b/PowerPointAddIn/Effects/BackgroundImageService.cs#L129-L295) · [PowerPointShapeContext.cs](https://github.com/Canary1113/PowerPointAddIn/blob/9d32c415b698dfd067101edd0e24a82a83033e6b/PowerPointAddIn/Effects/PowerPointShapeContext.cs) · [NavbarAnimationService.cs L44-L112](https://github.com/Canary1113/PowerPointAddIn/blob/9d32c415b698dfd067101edd0e24a82a83033e6b/PowerPointAddIn/Effects/NavbarAnimationService.cs#L44-L112)

**复现范围**　Windows C# 加载项的 Background Blur、Standard、Layered、Recover 四个操作，另附独立的导航栏动画。这个例子把重计算放到换底图时，玻璃本体用 Office 形状表达。需要一张铺满整页的背景照片做对照。以下是源码还原与算例，没有实机结论。

## 先理解两张底图的顺序

按从后往前的顺序排列，第一层是幻灯片本身的模糊背景，第二层是铺满页面、尽量锁定、置于所有普通形状后方的清晰照片，第三层是使用 `Fill.Background()` 的底形，第四层是半透明着色形状。这里的关键是第三层取**幻灯片背景**。它可以把第一层的模糊照片重新露出来，位置由宿主管理。第二层挡住了玻璃外的模糊照片。颜色蒙版只负责偏色。

因此一张图可以服务许多块玻璃。光学局限也容易验证。把红线作为独立形状放在玻璃下方、清晰照片上方，红线不会成为模糊背景照片的内容。移动卡片也不会生成弯折的格线。单独使用玻璃命令、没有先制作模糊的页面背景，结果取决于原来的背景填充。

### 1. 制备底图

1. 在有形状选区的窗口只接受一张普通或链接图片。从其 Parent 获取所在 Shapes 容器。从活动演示文稿读取页面宽高 W、H，单位 pt。
2. 用所选形状的 Export 请求 PNG，参数为 round(4W)、round(4H)，各不小于 1，模式 ppScaleXY。文件名用两个独立 GUID 避免同名。注意这是所选图片的导出，非整张幻灯片的可见合成。后续滤镜读实际文件尺寸。
3. 将导出图按两轴整数除以 2，最小为 1，用高质量双三次缩放。令工作模糊量为 30/2，σ=max(0.5,15/2.5)=6，核半径 ceil(3σ)=18，核共 37 项。令 w[i]=exp(−i²/(2σ²))，i 从 −18 到 18，再除以整核权重和。
4. 用 32 位 ARGB 的行跨度访问 BGRA 四个通道。先水平后垂直卷积，索引钳制到最近边界，每趟都对每个通道 Math.Round 后夹到字节范围。中间图为字节，不保留浮点到最后。再次以高质量双三次放大到导出图大小，保存为另一张 PNG。大图上的等效 σ 约 12 px，不含两次重采样。
5. 清除此前带 PPTAssistantForeground=1 的前景图，删除选择的源图片。将清晰导出图以内嵌方式插入 (0,0,W,H)，设置上述标签，尝试锁定且移到最后。调用所属页面上下文的 SetBackgroundPicture 写入模糊图。模板表面和普通幻灯片的上下文需区分。

例如 W=960、H=540，若导出尺寸符合请求，原图 3840×2160，工作图 1920×1080。工作图单像素最内层读取 37×2 个位置。可用一张左右黑白各半的图查看边界是否被错误地环绕采样。源图纵横比与页面不符时，要确认铺满操作造成的拉伸。这个命令会更改原页面和删除所选图片，宜用副本复现。

## 2. 玻璃生成器

选区允许多个对象，逐一处理。跳过组、宽或高小于 6 pt 的对象、线条、两种图片、媒体、两种 OLE、图表、表格、SmartArt 和画布。通过排除条件不代表宿主一定支持后续所有属性。没有对象能处理时抛错。常用外观参数如下。

| 部位 | 设置 |
| --- | --- |
| 底形 | 填充可见、Background、无边线，Glow.Radius=0、Glow.Transparency=1、SoftEdge.Radius=0 |
| 投影 | 外阴影、msoShadow25、尺寸 101%、透明度 0.80、RGB(115,115,115) |
| 顶部浮雕 | 开启 ThreeD，圆形倒角，内缩 10 pt、深 1 pt、轮廓宽 0，材质 msoMaterialSoftEdge |
| 染色层 | OLE 格式的用户选色，实色，透明度 0.75，关闭边线、投影、发光、柔化和 3D |

标准模式只存原样、设置底形、加浮雕和投影、记录 Standard/Single，整个过程只有一个对象。多层模式的执行顺序决定选择边界和外观。

~~~text
先在原形状记录原样，设为底形并加投影
k ← 不带连字符的 GUID
底形改名为 PPTAssistant Base 加空格及 k，标记 Layered / Base / k
复制底形得到染色层，命名 PPTAssistant Overlay 加空格及 k
重设实色、移除效果，将 Left Top Width Height 逐项对齐底形
移除复制来的原样标签，覆盖角色为 Layered / Overlay / k
在同一 Shapes 容器按两个新名字取 Range 并调用 Group()
组名设为 PPTAssistant Glass 加空格及 k
只在组上加圆形浮雕，关闭组投影，标记 Layered / Group / k
~~~

底形保留投影，组投影关闭以免重叠。复制操作可能引入默认偏移，四项几何对齐不可省略。原实现没有显式清除副本里的文字，含文字形状可能出现两份字。可用半透明文字或在组内只修改一次文字检查。也没有将多个选中对象合成一个大组，每个通过过滤的对象各自产生一个组合。

## 3. 元数据和恢复逻辑

四个状态键是 PPTAssistantGlass=1、PPTAssistantGlassKind、PPTAssistantGlassRole、PPTAssistantGlassGroupKey。原样键共享 PPTAssistantOriginal 前缀，记录 Name、FillVisible、FillColor、FillTransparency、LineVisible、LineColor、LineTransparency、LineWeight。仅当原来可见才存相应颜色等属性。布尔值用 1/0，数字以不依赖地区的小数格式保存。已有原名称则不重复覆盖快照。写入先删旧键。

恢复组合先看类型与 Layered/Group 标识，兼容以 PPTAssistant Glass 开头的组名。执行 Ungroup，遍历成员，按角色或名称前缀找到第一组 Base 和 Overlay。找不齐就抛错，此时已经拆组。找到后删除 Overlay，对 Base 执行标准恢复。原文判断角色时没有检查 GroupKey 一致性。标准玻璃还接受旧外观识别，需无边线、开启阴影和 3D、顶部圆倒角且内缩和深度分别在 10 和 1 的 0.01 容差内。

标准恢复清除投影、3D 和柔光，按快照恢复填充及线条，尝试恢复原名，清掉两类标签。颜色恢复会执行 Solid。渐变节点、图片填充、原阴影、描边样式以及原主题引用都没有完整存入。恢复前后文字、外观、名称大小写和动画应分别核对，尤其注意宿主对标签值大小写的处理。

## 4. 独立的导航条动效

此命令从主序列逆序删除目标的已有动画，再写三条 WithPrevious、加减速均为零的效果。水平右移 0.5 秒，路径终点 x=max(0.001,对象宽/页面宽)，y=0，按固定小数点最多 6 位书写。同步放大 0.25 秒到 125%，第二个缩放延迟 0.25 秒、历时 0.25 秒，乘回 80%。120 pt 对 960 pt 时横向终点是 0.125，复合比例 1.25×0.8=1。没有逐帧对任意背景计算光线。

## 5. 最小验收与易错点

- 给两块普通形状同时生成多层玻璃。选择窗格应有两个组，每个能单独拖动，两个成员的位置和宽高一致。同一个 k 在三处都出现，第二组使用不同的 k。
- 只选一个标准对象和一个多层组进行恢复。预期恢复两个底形并移除一个染色副本。再在演示副本上故意改掉一个角色和名称，观察拆组之后抛错的次序。
- 在无文字的纯蓝色底图上叠白色染色层，忽略浮雕和颜色管理，中心按 25% 白色与 75% 蓝色混合，约为 (64,64,255)。若接近 (191,191,255)，很可能把 Transparency 当成不透明度。
- 单独试运动、改文字、保存再打开和原样恢复。源代码没有针对已有动画迁移、重复组键冲突、原生分组失败回滚提供完整保护。可借鉴的是分层与角色协议，不能据此承诺任意对象无损往返。

---

[返回调研目录](../README.md)
