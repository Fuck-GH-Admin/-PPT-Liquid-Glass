# 琉璃 LIULI · PPT Liquid Glass

**v0.4-dev** 为 WPS 演示和 Windows PowerPoint 的文本框、闭合形状生成玻璃材质。每个组件生成独立的原生组合。上层是可编辑的原对象，下层是从实际背景算出的静态折射层或循环 GIF。拖动、缩放、复制、对齐都可以直接操作整个组。

[本轮功能与验证记录](docs/V04.md) · [Linux / Windows WPS](wps/README.md) · [Windows PowerPoint](office/README.md) · [可编辑测试稿](demo/v04/groups.pptx) · [四个可导入样式](demo/v04/styles.json)

## 先试一次

1. 给页面放一张有明暗变化的底图，再放两个文本框。多选后从「琉璃预设」或「琉璃材质库」选水晶。选择窗格应出现两个独立组。
2. 选中任一组，点「材质工作台」或「材质编辑器」。浏览器打开本机页面。在底图与材质之间切换，调整厚度、折射率、光向、边宽和颜色。点「应用到选区」才更新文稿。
3. 想看动效时，在工作台的「应用方式」选择「分裂与融合」。拖动进度条检查中间帧，点「应用循环动图」。也可以直接点功能区的「分裂与融合」。动画在组件内播放，正文固定在原位。
4. **文字可读性默认关闭。** 需要时点同名按钮，再点关闭。它只调整玻璃衬底。普通文本框和经典材质使用此功能时会转为水晶。
5. 改完背景或位置后刷新页面，让上层读取已经更新的下层。WPS 可主动开启当前页停稳刷新。PowerPoint 提供所选、当前页、全部页刷新。

渲染器在本机运行。放映使用嵌入的静态图片或动图。切换动静模式、替换 GIF 或移除会涉及拆组，若已有动画或触发器会受影响，插件会保留原组件并提示。旋转、翻转、嵌套设计组及已拆散组件的光学重算尚未开放。

![水晶材质在同一底图上比较折射、细轮廓倒角与文字衬底](demo/v04/optics.jpg)

![使用实际渲染器生成的分裂与融合动画，已合成展示背景](demo/v04/fusion.gif)

## 不启动 Office，直接试工作台

在仓库根目录执行以下命令。Windows 用户也可将解释器换成虚拟环境中的 `.venv\Scripts\python.exe`。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python demo/v04/try_studio.py --style 4
```

`--style 1` 至 `4` 对应银蓝标题、照片旁注、数据卡白字深衬和银蓝分合。应用后在工作目录新建唯一的 `liuli-*` 目录，保存演示底图、透明材质和可导入 JSON。取消不会导出文件。要在插件内使用，点「我的样式 → 导入样式」，选 [styles.json](demo/v04/styles.json)。

## Windows 安装 / 编译

本节适用于 Windows 桌面版 Microsoft PowerPoint，要求 Python 3.10+ 及加载项许可。WPS 用户请看 [WPS 安装步骤](wps/README.md)。

1. 将整个源码目录复制到 Windows（不用复制服务器 .venv）。建议先用副本。
2. 在 PowerShell 中运行 `.\install.ps1`。脚本仅写当前用户 LocalAppData/PptLiquidGlass/v0.1、用户 VBA 设置，并安装 Python 虚拟环境依赖。沿用原安装目录以兼容已有设置。
3. 脚本通过 PowerPoint COM 导入 VBA 模块，保存原始 PPAM，再注入 RibbonX，最后注册加载项。若 Office 拒绝 VBProject 导入，请使用下述手工路径。建议保持现有策略，避免关闭全局宏安全。
4. 功能区出现“液态玻璃”后，选中原生文本框或闭合形状，点“材质工作台”或“琉璃预设”。
5. 选中组或组内成员后可以换材质、刷新、移除。淡入、缩放和呼吸动画作用于整组。升级时请用本次的 VBA 模块重新生成 PPAM。

手工路径（不需要让外部程序自动访问 VBA 项目）：在 PowerPoint 新建空白文稿，Alt+F11 打开 VBA 编辑器，手工导入 office/LiquidGlass.bas，保存为 PowerPoint 加载项（*.ppam），然后运行 .\install.ps1 -RawAddin "C:\path\LiquidGlass.raw.ppam"。若仅构建不加载，附加 -BuildOnly，随后在文件 > 选项 > 加载项 > PowerPoint 加载项中选择生成的 LiquidGlass.ppam。宏及加载项的信任决定仍由用户和 Office 策略控制。

## 验证

本轮代码通过渲染、编辑器、真实 Chromium、WPS 对象模拟与桥接集成测试。Windows PowerPoint 和 WPS 新版原生组、撤销、保存重开与放映仍需要实机检查。参见 [分层验证记录](docs/V04.md) 和 [GitHub Actions](https://github.com/Fuck-GH-Admin/-PPT-Liquid-Glass/actions/runs/48609800757)。

```bash
python3 -m unittest discover -s tests -v
node tests/test_wps.js
node tests/test_wps_bridge.js
python3 tools/audit_groups.py demo/v04/groups.pptx --expect 2 --require-tags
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
