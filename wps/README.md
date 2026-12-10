# WPS 演示 Linux / Windows 适配器 · v0.2-dev

使用 WPS 桌面 JS 加载项，而不是 VBA。Python 渲染核心与 PowerPoint 加载项共用；通过本机 HTTP 接口传递 PNG，返回渲染结果。仅回环地址、有随机会话令牌、限制请求尺寸；不读取任意路径，不向公网提供服务，不上传演示文稿。

## Linux 开发安装

要求：支持 JS 加载项的 WPS 演示、Node.js、Python 3.10+，在普通用户账户执行；不要在服务器上运行 WPS GUI。
1. 将项目下载到本地。创建独立虚拟环境：
   python3 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
2. 使用官方 wpsjs 工具生成演示（wpp）、无前端框架的项目，例如 liquid-glass-wpp：
   npm install -g wpsjs
   wpsjs create liquid-glass-wpp
   选择演示、无框架。复制本目录 main.js 和 ribbon.xml 到生成项目对应文件，保留官方脚手架 package.json 与生成机制；如脚手架将回调放在 js/ 下，以其实际入口为准。
3. 在原项目目录启动本地渲染服务，将配置写到刚生成的加载项目录：
   .venv/bin/python src/bridge.py --config /完整路径/liquid-glass-wpp/liquidglass-local.js
   请勿提交/公开 liquidglass-local.js；每次启动生成新令牌。开发服务只在本机使用，避免暴露至局域网。
4. 另一个终端进入加载项脚手架，运行 wpsjs debug。加载项页面必须使用 http://127.0.0.1:端口 或 http://localhost:端口。不要使用公网域名；关闭后端后插件停止渲染。
5. 用 WPS 演示打开副本，选择普通未旋转的文本框，使用“液态玻璃”功能区。检查透明、磨砂、科技蓝、流动 GIF、刷新、移除、原生动画。Windows 同样可使用 WPS JS 方案。

官方加载项教程：https://open.wps.cn/documents/app-integration-dev/wps365/client/wpsoffice/wps-integration-mode/wps-addin-development/generate-the-first-wps-addin
官方部署说明：https://open.wps.cn/documents/app-integration-dev/wps365/client/wpsoffice/wps-integration-mode/wps-addin-development/wps-addin-development-instructions

## 状态与边界

已在 Linux WPS 演示 12.1.2.29183 通过开发加载、矩形透明玻璃、椭圆水晶玻璃、刷新、GIF 嵌入、配对淡入和移除验收。加载项以源码形式提供，正式发布使用 WPS 的 publish 流程。

适配器使用 Slide.Duplicate、Slide.Export、Shapes.AddPicture、Sequence.AddEffect 和 FileSystem.ReadFileAsArrayBuffer 等接口。等待渲染时请保留当前选区和幻灯片内容。移动对象或更换背景后请手动刷新。

若上一次渲染服务被强制退出而遗留 liquidglass-local.js，请确认旧服务已退出，再删除该本地生成的配置文件后重启。不要将配置文件发布到共享网络。
