# LiquidMorph Free · 拖动停稳检测、图片更新与双端点动画

[gugeyutou-hash/LiquidMorphFree](https://github.com/gugeyutou-hash/LiquidMorphFree/tree/08423a06db97788895f4b3d35acc32b364ebde77) · 固定提交 `08423a06db97788895f4b3d35acc32b364ebde77` · 2026-11-25 · MIT

**源码导航**　[RibbonActions.cs L24-L113](https://github.com/gugeyutou-hash/LiquidMorphFree/blob/08423a06db97788895f4b3d35acc32b364ebde77/src/addin/RibbonActions.cs#L24-L113) · [GlassPipeline.cs L43-L227](https://github.com/gugeyutou-hash/LiquidMorphFree/blob/08423a06db97788895f4b3d35acc32b364ebde77/src/addin/GlassPipeline.cs#L43-L227) · [GlassOptions.cs](https://github.com/gugeyutou-hash/LiquidMorphFree/blob/08423a06db97788895f4b3d35acc32b364ebde77/src/addin/GlassOptions.cs) · [Host.cs L96-L164](https://github.com/gugeyutou-hash/LiquidMorphFree/blob/08423a06db97788895f4b3d35acc32b364ebde77/src/host/Host.cs#L96-L164) · [Connect.cs](https://github.com/gugeyutou-hash/LiquidMorphFree/blob/08423a06db97788895f4b3d35acc32b364ebde77/src/addin/Connect.cs) · [README.md L50-L86](https://github.com/gugeyutou-hash/LiquidMorphFree/blob/08423a06db97788895f4b3d35acc32b364ebde77/README.md#L50-L86)

**可以重建的部分**　Windows COM 中从形状到裁图、向 WebView2 传任务、停稳后重算、插入视频的整个外层控制逻辑。这里选 gugeyutou-hash 上游。supdeme 版本的[同步工作流](https://github.com/supdeme/LiquidMorphFree/blob/5a345897f6e666da667ab83ebda51f4c2480aad4/.github/workflows/sync-upstream.yml#L21-L27)直接指回此项目，未作为另一套算法计数。

**复现缺口**　固定提交的源码树不含 src/engine，README 的构建流程要求从发行包另取。以下仅归纳仓库公开的参数和协议，无法据此推出专有材质 18 的逐像素公式、视频编码器和路径曲线实现。MIT 范围以仓库原创加载项、宿主、文档及脚本为准。未下载或运行安装包。

## 从选区得到两张尺寸不同的图

记幻灯片为 W×H pt，左上角为原点。若从选区读，基础类型默认 5，自选图形的 1、7、9 分别保留，已有 LM_KIND 标签优先。无目标的居中新增入口用边长 170.08 pt 的正方形。

```text
p = max(0, min(40, x, y, W−x−w, H−y−h))
ρ = 2 px/pt
临时隐藏本对象，整页输出 round(ρW) × round(ρH)，无论成功失败恢复可见性
裁框 = round(ρ · (x−p, y−p, w+2p, h+2p))，再按实际位图边界截断
背景用 32 位 ARGB 的 backdrop.png，输出尺寸要求 round(ρw) × round(ρh)
圆角半径 = 0.12 · min(w,h)
```

外扩量全边共用，一条边碰边时四边同时失去留白。仅隐藏源对象，其他上层对象可能进入采样。复制引擎资源到独立目录后，写 UTF-8 request.json，数值保留至四位小数，表示宽高、留白、半径、形状、密度、目标像素及材质参数。

## 默认值来自构造器

不能直接抄字段声明。先执行 ApplyMaterial(18)，再覆盖阴影、染色、光角和边型。设 S(i,a,b)=a+(i−1)(b−a)/99。18 号材质开启折射及色散，白色，模糊为 0，Shadow=12，Tint=0，LightAngle=0，EdgeType=0。其余按下表还原。

| 字段 | 数值 |
|---|---|
| Strength、GlowWidth、Spread | S(20,0,10)、S(30,0.1,24)、S(20,1,30) |
| RefractionStrength、上限 | S(75,0,1.78787875)、1.78787875 |
| DispersionStrength | S(40,0,3) |
| PatternScale、Depth、Angle | 1、1、0 |

折射与色散开关序列化成 0 或 1，强度分字段。材质 5 的图案角除 100，6 和 16 原样传，其余乘 π/180。这是请求协议中的差异。

## 拖动后刷新状态机

RibbonActions 依赖 500 ms 窗体定时器，每次执行前暂停，结束后恢复。遍历当前页顶层 shape，类型为 13 且有 LM_KIND 才算目标。页面变化清空两个映射。位姿序列按区域无关格式用竖线连接 Left、Top、Width、Height，未包含旋转或底图摘要。下面的两个表都以当前页 shape ID 为键。

```text
若按住鼠标就返回
对每个合格图片
    old ← LM_RENDER_POSE，空时取 baseline[id]，仍空则记录现姿
    如果 pose == old，清掉 pending[id]，继续
    如果 pending[id] != pose，pending[id] ← pose，继续
    如果 baseline[id] == "failed:" + pose，跳过
    试着替换该对象，成功清 pending 和 baseline，失败只记此姿失败
    本次扫描结束
```

每拍最多重算一件。鼠标释放后通常需 0.5–1 秒才能触发第一件，另加渲染时间。若读到 A→B→B，只有第二个 B 确认稳定。失败姿势不会自动无限重试，用户改位置才有机会再次触发。原实现用同步子进程，不应把计时器频率当成渲染帧率。

插图用原对象的 pt 框，链接关闭、保存到文件开启。标签 LM_OPTIONS 为 UTF-8 JSON 转大写十六进制无分隔，另写 LM_KIND、LM_RENDER_POSE。阴影大于零就开宿主阴影，透明度 1−Shadow/100，模糊 7。移动刷新时先插入新图片，拷贝替代文字、旋转及除旧位姿外的标签，逐层后移到旧 z+1，恢复选择，再删旧图，新图继承名称。写入关键步骤异常即删新图。常规套用路径默认 ReplaceShape=true，调参路径也会删旧形状，只显式转存 A/B 位置与样式。**它没有保留原生文字组件组，不能假设原动画引用会跟着更换。**

## 动画与宿主传输

同一个对象分别存 LM_POINT_A/B 和 LM_STYLE_A/B。位置是四元组，样式同上述十六进制编码。缺端点样式回退当前样式，材质编号必须一致。18 号 Mode=motion，其余 materialMotion。传外观 A/B、页面、Path 的 DX/DY、可选两对缓动控制点、默认 30 fps、2 秒、阴影 (0,3,7)。全页像素尺寸逐轴 max(2,2·round(pt/2))，与静态的 2 倍密度不同。背景是仅隐藏所选对象的整页 PNG。

宿主将工作目录映至 WebView2 本地虚拟站点，载入 index.html。静态消息 RESULT: 后接 Base64；视频逐块以 VIDEO_CHUNK: 发送，宿主追加到临时 .part 并回 ACK，VIDEO_DONE 才关闭改名。错误消息或超时要处理未完成文件。宿主 120 秒，外层等待 180 秒。视频用 AddMediaObject2 按整页尺寸嵌入。未见该调用同时为原组附加完整的文本同步时间线。

**可复算样例**　960×540 pt 页，框 (20,80,200,100)，则 p=20，裁图 (0,120,480,280) px，交付 400×200 px，半径 12 pt，阴影透明度 0.88。背景上方放红条可查上层污染。仅旋转且四元组未变的图片应触发零次位姿刷新。未做桌面实测。

---

[返回调研目录](../README.md)
