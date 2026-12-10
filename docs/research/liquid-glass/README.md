# 液态玻璃实现调研与复现实验

2026-12-11 · 第一轮 · **32 份独立项目与教程报告，2 份可复跑实验，1 份开发建议**。每份报告以对应源码快照为准。本轮只新增研究资料和文档入口。原有[五项开发路线图](../../DEVELOPMENT_ROADMAP.md)继续作为功能约定。

## 从哪里开始

| 想解决的问题 | 建议阅读顺序 |
| --- | --- |
| 多层卡片生成后能否像 Ctrl+G 那样移动、缩放、进组改字 | [双层组合](powerpoint/canary.md) → [文字与底图的分工](powerpoint/powerpointlabs.md) → [原样备份](powerpoint/pangmen.md) |
| 哪种折射能看清背景，又不破坏标题栏 | [截面查表](web/kube-css-svg.md) → [等宽边缘与亮度标定](rendering/sohum-calibration.md) → [实测折返曲线](native/liquidglass-source-maps.md) |
| 为什么旋转、自由形状、细线和镂空字容易出错 | [坐标标定](powerpoint/liquidslide.md) → [亚像素距离场](gpu/kp-liquidglass.md) → [本仓库的细线反例](experiments/liuli-baseline.md) |
| 两块玻璃交叠、相靠、融合，分别怎么画 | [分层取景](gpu/liquidgl.md) → [融合条件](web/andrewprifer-liquid-dom.md) → [颜色归属](native/flutter-liquid-glass-matte.md) |
| 背景动了、自己没动，何时需要重算 | [局部重绘](rendering/kwin.md) → [宿主事务](gpu/liquid-glass-for-adobe.md) → [当前引擎的实测结果](experiments/liuli-baseline.md) |
| 已经准备讨论下一版功能 | [调研后的开发建议与双端验收](SYNTHESIS.md) |

## 01　演示文稿的真实对象、捕获与恢复

| 项目 | 这篇能重建什么 | 许可或边界 |
| --- | --- | --- |
| [01 · LiquidSlide](powerpoint/liquidslide.md) | 旋转形状的标定、自由路径采样、背景裁切、图片填充和预览回写 | MIT，组合只参与中间导出 |
| [02 · crispyDanJuan / Liquid-Glass](powerpoint/crispydanjuan.md) | C# CPU 折射、图片与原生文字对齐、拖动预览、时间线和跨页视频 | MIT，注意第三方声明 |
| [03 · LiquidMorph Free](powerpoint/liquidmorph-free.md) | 背景补边、移动停稳、WebView2 任务协议和视频端点 | 仓库 MIT，外部材质引擎缺失 |
| [04 · Canary1113 / PowerPointAddIn](powerpoint/canary.md) | 清晰与模糊双底图、原生倒角投影、角色标签、组合与恢复 | 未找到通用许可，仅研究公开流程 |
| [05 · PowerPointLabs](powerpoint/powerpointlabs.md) | 磨砂选区、旋转逆采样、拆分文字、染色和不同类型的 Group 路径 | GPL-2.0，占位符有例外 |
| [06 · 旁门工具箱](powerpoint/pangmen.md) | 单页包提取、下层指纹、亚像素轮廓、光效层、异步预览和双备份 | GPL-3.0，光学部分另标 MIT 来源 |

## 02　网页滤镜、基础光学与几何交互

| 项目 | 这篇能重建什么 | 许可或边界 |
| --- | --- | --- |
| [07 · Kube 交互教程](web/kube-css-svg.md) | 从截面斜率推导折射表，沿直边与圆角扫出矢量位移和亮边 | 公开教程，无仓库通用许可 |
| [08 · shuding / liquid-glass](web/shuding-liquid-glass.md) | 二维鼠标胶囊、位移编码及三维棱锥内部反射 | MIT |
| [09 · rdev / liquid-glass-react](web/rdev-liquid-glass-react.md) | 贴图通道、分色、双层反光和指针弹性 | MIT，贴图拟合为独立近似 |
| [10 · gentpan / liquidglass](web/gentpan-liquidglass.md) | 同一张 RGBA 图存多类光学信息、底图对位、异步刷新 | MIT |
| [11 · Amir-Abushanab / liquid-glass-js](web/amir-liquid-glass-js.md) | 统一坐标中的多形状融合、图片透明度、玻璃字 | MIT |
| [12 · AndrewPrifer / liquid-dom](web/andrewprifer-liquid-dom.md) | 相向法线与面积限制、内容深度、分层折射、模糊和亮度反馈 | MIT，区分运行代码与应用示例 |
| [13 · OverShifted / LiquidGlass](web/overshifted-liquid-glass.md) | 超椭圆隐式距离、低成本径向变形、取样折返 | MIT，OpenGL 桌面示例，用作简化对照 |

## 03　GPU 渲染、图像编辑与动画工具

| 项目 | 这篇能重建什么 | 许可或边界 |
| --- | --- | --- |
| [14 · liquidGL v3](gpu/liquidgl.md) | 页面快照、动态图层、增量绘制、透镜堆叠与回采 | MIT 限指定源码，排除演示资源 |
| [15 · Liquid Glass Studio](gpu/liquid-glass-studio.md) | 连续圆角、轮廓弧长、折射采样、分色和高光调色 | MIT |
| [16 · glasswork](gpu/glasswork-webgl2.md) | 内外两套透镜、局部嵌套、按背景颜色调窄边 | MIT，另有 NOTICE |
| [17 · liquid-glass-rs](gpu/liquid-glass-rs.md) | 以数值曲线还原阴影、边光、透镜和拖动液滴 | MIT，字体另计 |
| [18 · Glass Effect WebGPU](gpu/glass-effect-webgpu.md) | 分层与融合两套模式、几何与材质归属、四种截面 | README 和包清单声明冲突 |
| [19 · Liquid Glass for Adobe](gpu/liquid-glass-for-adobe.md) | Rust 像素链、Photoshop 可逆取景和双层重绘、Illustrator 与 AE 分支 | MIT，宿主行为未实测 |
| [20 · KP_LiquidGlass](gpu/kp-liquidglass.md) | 跳跃洪泛距离近似、偏移阴影、焦散、26 点模糊和计算后端差异 | MIT 与 PolyForm Noncommercial 声明冲突，仅作机制研究 |

## 04　移动端、桌面与游戏引擎

| 项目 | 这篇能重建什么 | 许可或边界 |
| --- | --- | --- |
| [21 · Kyant Backdrop](native/kyant-android-liquid-glass.md) | Compose 的源层坐标复用、透镜、七点色散及触摸响应 | Apache-2.0 |
| [22 · Liquido](native/liquido-flutter-mask.md) | 从字形或图案提取遮罩，三张 Alpha 图近似边缘和折射 | MPL-2.0 |
| [23 · Flutter Liquid Glass](native/flutter-liquid-glass-matte.md) | 低分辨率几何、保直边融合、材质编号、全尺寸着色 | 渲染子包 Apache-2.0 |
| [24 · shayann07 / liquidglass](native/liquidglass-source-maps.md) | 18 点来源位置曲线、明暗响应、清晰度、静止与按压差异 | Apache-2.0，另有 NOTICE |
| [25 · Theseus](native/theseus-metal-frost.md) | UIKit 截图补边、三档模糊、Metal 中正反方向折射 | Apache-2.0 |
| [26 · Godot Volumetric Liquid Glass](native/godot-volumetric-liquid-glass.md) | 平面拟合和三维双界面透射、测试口径及失败样本 | MIT，另有第三方说明 |
| [27 · ClassIsland LiquidGlass](native/classisland-liquidglass-d3d11.md) | 屏幕捕获、D3D11 统计纹理、变化历史和文字自适应 | MIT，CPU 与默认 GPU 路径不同 |

## 05　物理材质、标定与磨砂滤波

| 项目 | 这篇能重建什么 | 许可或边界 |
| --- | --- | --- |
| [28 · Three.js](rendering/three-transmission.md) | 屏幕空间透射、厚度吸收、粗糙度金字塔、色散、环境反射查找表 | MIT，固定 WebGL 分支 |
| [29 · Drei](rendering/drei-transmission.md) | 多样本随机厚度、流动噪声、背面与共享缓冲 | MIT，底层材质版本敏感 |
| [30 · sohumsuthar / liquid-glass](rendering/sohum-calibration.md) | 面板亮度标定、菲涅耳衰减、等宽透镜和色散倍率 | MIT，含原版纯函数输出 |
| [31 · Dual Kawase Blur](rendering/dual-kawase-qt.md) | Qt 离屏多级模糊、采样核、图像方向及 CPU/GPU 计时边界 | GPL-3.0，以输出像素为步长 |
| [32 · KDE KWin Blur](rendering/kwin.md) | 下层变化传播、局部拷贝、保留原底图、圆角合成与噪声 | blur.cpp 标 GPL-2.0-or-later，以输入像素为步长 |

## 06　怎样验证复现结果

[独立数值复算](experiments/probes.md)包含一份只依赖 NumPy 的可执行脚本，覆盖位移曲线、投影、色散、选区模糊和两种多级滤波。[LIULI 基线实验](experiments/liuli-baseline.md)直接调用当前共享 Python 内核，检查框外背景、长标题栏与宽面连接细笔画三个场景。各报告里的数值明确区分上游记录、独立推算、原函数输出和同一输入的交叉对照。

建议复现时始终留下四个中间结果。先比较裁切框和覆盖率，再比法线与位移向量，接着用红绿分别编码横纵位置的底图读回采样点，最后用纯灰梯度检查透射与高光。这样可以在没有原项目运行环境时定位差异。若原算法用内正距离而手头内核用外正距离，同时检查法线符号。图中“透明度”与“不透明度”、图像像素与页面点数、预乘与非预乘颜色不能混用。

## 07　检索边界与去重

本轮以 PowerPoint、WPS、PPAM、VSTO、背景模糊、液态玻璃、毛玻璃、liquid glass、frosted glass、refraction、displacement、SDF、Dual Kawase 等词做中英文检索，再按仓库引用追溯上游。纳入范围覆盖演示加载项、浏览器、移动端、GPU、桌面合成、Adobe、游戏引擎和可执行教程。逐篇固定源码提交，遇到说明与调用路径不一致时分别交代。每份文档聚焦可复建的核心分支，不声称仅凭文字可以逐字节复制源码、外部贴图、闭源引擎或驱动输出。

以下候选不另计为独立实现。

- [supdeme / LiquidMorphFree](https://github.com/supdeme/LiquidMorphFree/tree/5a345897f6e666da667ab83ebda51f4c2480aad4) 有上游同步流程，合并到第 03 篇。[OpenGlass](https://github.com/naturaldesignapp/openglass/tree/67ba840edda9489e220c94f1ebd991afcc8603f4) 的位移图与独立亮边、[Reimagined Glass](https://github.com/Jason-JP-Yang/Reimagined-Glass/tree/a5e73ef15e3b8f08a7c270304aa71e08fca80d81) 的任意轮廓与 SDF 分支，与第 07、10、11、12、15、30 篇已覆盖的核心问题重叠，保留为交叉阅读。
- [PPspliT](https://github.com/maxonthegit/PPspliT/tree/3340c48574d16634d1419861380f74f0f3388758) 面向按放映事件拆页。它有动画工程参考价值，本轮以玻璃材料、背景取样、组件操作和光学动画为范围，未把通用动画管理工具单列为玻璃实现。
- 第 01、06、12 篇有上游关系。第 28、29 篇属于引擎和扩展层。第 31、32 篇共用核权重但采用不同坐标和刷新策略。32 是研究对象数，不能当作 32 份互相独立的算法验证。

在上述范围内，后续检索的候选以相同着色器封装、贴图替换、同步镜像或纯成品展示居多。本轮在主要机制已有可读实现、额外候选未补上关键缺口处收束。仍缺少能直接证明 Linux WPS 与 Windows PowerPoint 均支持组内就地更新、保存重开且完整保持动画的现成项目。这一缺口需要真实宿主实验。

**证据边界**　未执行第三方安装包，未在各原生宿主和显卡上重跑整套项目。每篇的源码链接供核对和追溯。许可栏仅记录固定快照中的声明，素材、第三方依赖与宿主 SDK 分开处理。本轮未向插件引入外部源文件、二进制或素材。
