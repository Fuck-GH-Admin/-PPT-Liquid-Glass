# WPS 演示 Linux / Windows 适配器 · v0.2-dev

使用 WPS 桌面 JS 加载项，而不是 VBA。Python 渲染核心与 PowerPoint 加载项共用；通过本机 HTTP 接口传递 PNG，返回渲染结果。仅回环地址、有随机会话令牌、限制请求尺寸；不读取任意路径，不向公网提供服务，不上传演示文稿。

## Linux 开发安装（尚未真实 WPS 验收）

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

这是适配器源码 overlay，不是已经完成的 WPS 安装包。Linux 服务器无法验证用户桌面 WPS 的版本、加载许可、JS Core、导出 PNG、GIF 放映或动画支持。开发调试方式和正式 publish 发布方式分开；不要手动覆盖用户的 publish.xml、oem.ini 或降低安全策略。
WPS API 参考：Slide.Export、SlideRange.Duplicate、Shapes.AddPicture、Sequence.AddEffect、FileSystem.readAsBinaryString/writeAsBinaryString。版本差异需要真机确认；暂未实现参数面板和对象移动后自动刷新。不要在等待渲染时改动当前幻灯片内容；底图快照不是实时 shader。

若上一次渲染服务被强制退出而遗留 liquidglass-local.js，请确认旧服务已退出，再删除该本地生成的配置文件后重启。不要将配置文件发布到共享网络。
