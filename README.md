# Liquid Glass for PowerPoint · v0.1

Windows Microsoft PowerPoint 原生 PPAM 加载项的源码原型。目标是将现有文本框转为具有真正底图折射特征的玻璃效果，并提供原生动画和材质动画。

## 玻璃效果调研与开发规划

[32 份项目与教程复现文档](docs/research/liquid-glass/README.md) · [LIULI 内核实验](docs/research/liquid-glass/experiments/liuli-baseline.md) · [调研后的开发建议](docs/research/liquid-glass/SYNTHESIS.md) · [五项功能路线图](docs/DEVELOPMENT_ROADMAP.md)

## 先看效果

- demo/preview.html：本地浏览器直接打开，可切换真实渲染出的透明、磨砂、科技蓝、流动材质及原始底图。
- demo/LiquidGlass-demo.pptx：4 页，前三页静态材质，第 4 页嵌入循环 GIF；全部玻璃上的文字均为原生 PowerPoint 文本。
- demo/preview.jpg：静态渲染效果图。
- demo/flow.gif：30 帧、15 fps、循环材质素材。

## 技术实现

1. VBA 读取当前选中的单个未旋转、未分组的文本框或矩形文本形状。
2. 暂时复制当前幻灯片，只保留该文本框之下的内容，删除该框旧的插件玻璃层，再按幻灯片尺寸导出 PNG；复制页在导出后删除。
3. Python/NumPy/Pillow 以圆角矩形有符号距离场计算边缘法线，采用折射角近似、双线性底图采样、色散、模糊和定向边缘高光生成透明 PNG；动态模式生成透明循环 GIF。
4. 插入嵌入式图片到原文字正下方，仅隐藏原文字的填充/线条，不栅格化文本。通过 shape ID 和标签管理生成层。移除时恢复原填充、线条的可见性；已有字体及排版不被修改。
5. 原生动画按钮给玻璃层与文本框添加配对 PowerPoint 动画（单击/与上一动画同时）。可在动画窗格编辑。
6. RibbonX 提供透明、磨砂、科技蓝、流动、淡入、缩放、呼吸缩放、参数、刷新、移除入口。

这是原创快照折射实现，没有复制 Apple 私有代码，也没有直接把网页 CSS 当作 PowerPoint 材质。光学参考方向：shuding/liquid-glass（MIT）、圆角矩形 SDF、Snell 折射定律；Office 原生接口参考：
- https://learn.microsoft.com/en-us/office/vba/api/powerpoint.sequence.addeffect
- https://learn.microsoft.com/en-us/office/vba/api/powerpoint.shape.zorder
- https://learn.microsoft.com/en-us/office/vba/api/powerpoint.ppsaveasfiletype

## Windows 安装 / 编译

需要 Windows 桌面版 Microsoft PowerPoint、Python 3.10+、正常宏/加载项许可。并非 WPS、macOS、网页版的现成插件。
1. 将整个源码目录复制到 Windows（不用复制服务器 .venv）。先备份需修改的 PPT。
2. 在 PowerShell 中运行 .\install.ps1。脚本仅写当前用户 LocalAppData/PptLiquidGlass/v0.1、用户 VBA 设置，并安装 Python 虚拟环境依赖；不会自动降低 Office 安全策略。
3. 脚本通过 PowerPoint COM 导入 VBA 模块，保存原始 PPAM，再注入 RibbonX，最后注册加载项。若 Office 拒绝 VBProject 导入，请使用下述手工路径；不建议关闭全局宏安全。
4. 功能区出现“液态玻璃”后，选择文本框，点击材质按钮；可用参数按钮调节折射强度、半径、模糊、色调、原生动画时长、循环周期。
5. 选择玻璃对应的原文本框，刷新/移除；添加动画请用插件按钮同步玻璃与文本，或在动画窗格手工配对。

手工路径（不需要让外部程序自动访问 VBA 项目）：在 PowerPoint 新建空白文稿，Alt+F11 打开 VBA 编辑器，手工导入 office/LiquidGlass.bas，保存为 PowerPoint 加载项 (*.ppam)，然后运行 .\install.ps1 -RawAddin "C:\path\LiquidGlass.raw.ppam"。若仅构建不加载，附加 -BuildOnly，随后在文件 > 选项 > 加载项 > PowerPoint 加载项中选择生成的 LiquidGlass.ppam。宏及加载项的信任决定仍由用户和 Office 策略控制。

## 服务器测试、再生成

    .venv/bin/python -m unittest discover -s tests -v
    .venv/bin/python src/demo.py

## 兼容性与验收

已在 Windows 10 的 PowerPoint LTSC 2021（16.0.14334.20974）上通过 VBA 手工导入、PPAM 构建与加载、静态玻璃和椭圆水晶玻璃验收。该环境的默认 Office 策略要求走手工导入路径。
- 静态与动态素材为嵌入的底图快照，不是 Office 放映实时着色器。移动文本框、改变尺寸或背景后需刷新；背景对象在放映中移动时不会重新折射。
- 静态 PNG 和 GIF 为与原文字独立的下层图片。移动时先移动文字再刷新；直接手动给文字加动画不会自动绑定玻璃；刷新会替换图片层，其动画需重新添加。移除玻璃恢复原填充/线条的可见性，不自动删除用户原有文本动画。
- GIF 为 256 色、单比特透明，可能有轻微色带/边缘锯齿；视 PowerPoint 版本而定，编辑模式可能仅显示首帧，放映模式才循环。
- 仅支持普通文本框和矩形/圆角矩形文本形状；不支持组内对象、旋转对象、超出幻灯片边界的对象。
- 实际安装后需检查：选中文本、应用/刷新/移除；对照原页面前后图层；确认其他文字与母版不变；原生淡入/缩放/呼吸配对；保存普通 PPTX 后关闭再打开；在未装插件的 PowerPoint 中播放嵌入素材；核实未误留临时复制页。

## 项目文件

src/glass.py —— 实际光学渲染器  
src/demo.py —— 演示图片、GIF、PPTX 生成器  
office/LiquidGlass.bas —— 原生 PowerPoint 插件业务逻辑  
office/customUI.xml —— RibbonX 中文功能区  
office/build_ribbon.py —— PPAM RibbonX 打包  
install.ps1 —— Windows 安装及编译脚本  
tests/ —— Python 测试和打包检查

## v0.2-dev：Linux WPS 优先、PowerPoint 双端适配

WPS JS 适配器源码在 wps/，本地渲染桥在 src/bridge.py，开发安装与真机验收范围见 wps/README.md。PowerPoint 的 VBA/PPAM 适配器共用同一个 Python 渲染核心和 PPTX 嵌入素材。

## v0.3-dev · LIULI material library

The shared material renderer is now in src/materials.py, with 12 presets,
independent optical parameters and arbitrary closed-shape masks. New WPS
and PowerPoint adapter callbacks and per-shape material metadata are
included as experimental integrations. See demo/liuli/README.md for the
parameter contract, actual 3-slide/18-sample catalog, instructions and
test limitations. Previous materials and the earlier clarity benchmark
are retained.
