# 琉璃 LIULI · PPT Liquid Glass

**v0.6-dev** 为 WPS 演示和 Windows PowerPoint 的文本框、闭合形状生成玻璃材质。每个组件生成独立的原生组合。上层是可编辑的原对象，下层是从实际背景算出的静态折射层或循环 GIF。拖动、缩放、复制、对齐都可以直接操作整个组。

[下载六页液态玻璃效果稿](demo/v06/liquid.pptx) · [四组同图对照](demo/v06/compare.jpg) · [光学原理与验证](docs/V06.md) · [Linux / Windows WPS](wps/README.md) · [Windows PowerPoint](office/README.md)

## 先看效果

直接放映 [liquid.pptx](demo/v06/liquid.pptx)，无须安装加载项。第 2 页左侧沿用 v0.5 原稿的蓝色配方。第 3 至 5 页分别看白底细线、暗部高光和照片纹理。每页右侧均为默认液态玻璃。第 6 页停留两秒，看两张卡片连接再复原。

![新旧玻璃的蓝银底、浅色线条、暗色光带、照片对照](demo/v06/compare.jpg)

![双卡粘连时文字留在原位](demo/v06/pair.gif)

[上版原生动画样稿](demo/v05/motion.pptx) · [七个动画入口和双卡操作](docs/V05.md) · [旧版分合样稿](demo/v04/groups.pptx)

## 把玻璃加到自己的文稿

1. 在有底图的页面多选两个文本框，点「液态玻璃」。选择窗格应出现两个独立组。选中一个组点「材质工作台」，在静态模式点「新旧对照」，拖动分界线看同一位置的水晶与液态玻璃。选用后仍可调整、撤销，点「应用到选区」才修改原稿。**文字可读性默认关闭**，点同名按钮添加衬底，再点关闭。
2. 旋转静态组后点「刷新所选」。改完底图后点「刷新当前页」。WPS 可开启停稳刷新。PowerPoint 可刷新全部页。
3. 想让几张卡片共用材质，选中后点「关联样式」。之后调好其中一张，点「同步同款」，同一文稿的关联静态组一起更新，保留各自的文字衬底。
4. 要让两张卡片相连，在给它们加原生动画前，选中两个图层相邻、未旋转的静态琉璃文本框组，点「双卡粘连」。插件保留原页，在下一页把 GIF 和两段原生文字组合。只想让一张卡自己分开再合拢，可用「分裂与融合」。
5. 单选一组点「水滴浮入」，多选点「错峰浮入」。其他五项在「更多动画」。静态组、动图组和双卡成品都可以整组入场。PowerPoint 另有「试播样稿」，用当前安装的加载项在新文稿里演示七种操作。

「琉璃预设」中保留原有 12 种材质，刷新旧组件会沿用其预设。普通文本框的液态玻璃会在原框内留出投影空间，闭合异形保留蒙版轮廓。

渲染器在本机运行。静态玻璃直接换图，移动或旋转后重新取景。原生动画播放期间沿用编辑时的折射。切换动静模式、替换 GIF 或移除涉及拆组，若会影响已有动画或触发器，插件会保留原组件并提示。翻转、嵌套设计组、已拆散组件和旋转动图暂不支持重算。

![水晶材质在同一底图上比较折射、细轮廓倒角与文字衬底](demo/v04/optics.jpg)

![使用实际渲染器生成的分裂与融合动画，已合成展示背景](demo/v04/fusion.gif)

## 不启动 Office，直接试工作台

在仓库根目录执行以下命令。Windows 用户也可将解释器换成虚拟环境中的 `.venv\Scripts\python.exe`。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python demo/v04/try_studio.py --style 4
```

`--style 1` 至 `4` 对应银蓝标题、照片旁注、数据卡白字深衬和银蓝分合。应用后在工作目录新建唯一的 `liuli-*` 目录，保存演示底图、透明材质和可导入 JSON。取消不会导出文件。插件工作台已内置这四种常用样式，也可下载 [styles.json](demo/v04/styles.json) 用于导入。

## Windows 安装 / 编译

本节适用于 Windows 桌面版 Microsoft PowerPoint，要求 Python 3.10+ 及加载项许可。WPS 用户请看 [WPS 安装步骤](wps/README.md)。

1. 将整个源码目录复制到 Windows（不用复制服务器 .venv）。建议先用副本。
2. 在 PowerShell 中运行 `.\install.ps1`。脚本仅写当前用户 LocalAppData/PptLiquidGlass/v0.1、用户 VBA 设置，并安装 Python 虚拟环境依赖。沿用原安装目录以兼容已有设置。
3. 脚本通过 PowerPoint COM 导入 VBA 模块，保存原始 PPAM，再注入 RibbonX，最后注册加载项。若 Office 拒绝 VBProject 导入，请使用下述手工路径。建议保持现有策略，避免关闭全局宏安全。
4. 功能区出现“液态玻璃”后，选中原生文本框或闭合形状，点“液态玻璃”或“材质工作台”。
5. 选中组或组内成员后可以换材质、刷新、移除。原生动画作用于整组。升级时请用本次的 VBA 模块重新生成 PPAM。

手工路径（不需要让外部程序自动访问 VBA 项目）：在 PowerPoint 新建空白文稿，Alt+F11 打开 VBA 编辑器，手工导入 office/LiquidGlass.bas，保存为 PowerPoint 加载项（*.ppam），然后运行 .\install.ps1 -RawAddin "C:\path\LiquidGlass.raw.ppam"。若仅构建不加载，附加 -BuildOnly，随后在文件 > 选项 > 加载项 > PowerPoint 加载项中选择生成的 LiquidGlass.ppam。宏及加载项的信任决定仍由用户和 Office 策略控制。

## 验证

[v0.6 回归](https://github.com/Fuck-GH-Admin/-PPT-Liquid-Glass/actions/runs/48727317067)通过 113 项 Python 测试、18 组 WPS 对象模拟、真实 HTTP 渲染联调和 Chromium 工作台操作。v0.5 已在 Linux WPS 和 PowerPoint LTSC 2021 完成[实机验证](docs/V05.md)。最新光学效果尚待两端实机复验。请用原始 PPTX，LibreOffice 另存可能移除插件标签。详见[本轮复现和验证记录](docs/V06.md)。

```bash
python3 -m unittest discover -s tests -v
node tests/test_wps.js
node tests/test_wps_bridge.js
python3 tools/audit_groups.py demo/v06/liquid.pptx --expect 9 --expect-animated 0 --expect-pairs 1 --require-tags
python3 tools/audit_groups.py demo/v05/motion.pptx --expect 10 --expect-animated 8 --expect-pairs 1 --expect-linked 2 --require-tags
```

## 玻璃效果调研与开发规划

[32 份项目与教程复现文档](docs/research/liquid-glass/README.md) · [LIULI 内核实验](docs/research/liquid-glass/experiments/liuli-baseline.md) · [调研后的开发建议](docs/research/liquid-glass/SYNTHESIS.md) · [五项功能路线图](docs/DEVELOPMENT_ROADMAP.md)

## 早期演示与兼容性记录

- demo/preview.html：本地浏览器直接打开，可切换真实渲染出的透明、磨砂、科技蓝、流动材质及原始底图。
- demo/LiquidGlass-demo.pptx：4 页，前三页静态材质，第 4 页嵌入循环 GIF；全部玻璃上的文字均为原生 PowerPoint 文本。
- demo/preview.jpg：静态渲染效果图。
- demo/flow.gif：30 帧、15 fps、循环材质素材。

旧版已在 Windows 10 的 PowerPoint LTSC 2021（16.0.14334.20974）上通过 VBA 手工导入、PPAM 构建与加载、静态玻璃和椭圆水晶玻璃验收。该环境按 Office 策略走手工导入路径。Linux WPS 演示 12.1.2.29183 已验证的旧版用例见 [WPS 记录](wps/README.md)。早期演示保留当时的图层结构。

[原有 12 种材质样张](demo/liuli/README.md) · [单页演示](demo/ONE-SLIDE-TEST.md) · [早期逐帧实验](demo/MORPH-BAKE.md)

原创快照折射参考了 [shuding/liquid-glass](https://github.com/shuding/liquid-glass)、圆角矩形 SDF 和 Snell 定律。PowerPoint 接口参考 [Sequence.AddEffect](https://learn.microsoft.com/en-us/office/vba/api/powerpoint.sequence.addeffect)、[Shape.ZOrder](https://learn.microsoft.com/en-us/office/vba/api/powerpoint.shape.zorder) 和 [PpSaveAsFileType](https://learn.microsoft.com/en-us/office/vba/api/powerpoint.ppsaveasfiletype)。
