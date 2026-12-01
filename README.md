<div align="center">
  <img src="docs/orbitbrief.png" alt="轨道日报的冰蓝轨道图标" width="104">
  <h1>轨道日报 · OrbitBrief</h1>
  <p>在 Mac 上读中文新闻、研究进展和对口岗位。每条内容都可以继续问 AI。</p>
</div>

<img src="docs/reader.png" alt="轨道日报的双栏阅读界面，左侧为 AI 要闻，右上角有刷新和 API 接入按钮" width="100%">

上图采用虚构条目演示界面。

## 能做什么

- **扫读十个版面。** AI、对口就业、3DGS 与三维视觉、船舶技术、视觉与航海，以及国内外时政民生、经济和国际事件。卡片依次展示简体中文标题、配图和摘要，并附原文链接。
- **顺手看岗位。** 当前预设覆盖央企、地方国企、外企、民企、科研机构、军队文职和公务员公告。就业卡显示单位层级、城市、实习或正式等类型，以及来源可确认的招聘状态。
- **只聊当前条目。** 点原文旁的 **AI**，可以追问这一条报道、论文或岗位。模型根据这条卡片和可取得的来源材料回答。
- **把今天留下来。** 点「立即刷新」，或等 Mac 本地时间每天上午 10 点开始采集。成功后打开桌面的「轨道日报日志」，即可查看按日期命名的 Markdown。一天多次刷新会补充当天文件。

## 安装

适用于 macOS 13 或更新版本，当前在 Apple 芯片的 Mac 上验证。准备好 Apple 命令行工具、`uv`，以及支持 JSON 输出的 OpenAI 兼容模型接口。安装器通过 `uv` 配置 Python 3.12 和依赖。使用 Chrome、Chromium、Edge 或 Brave 可启用网页截图。 [安装 uv](https://docs.astral.sh/uv/getting-started/installation/) · [Apple 命令行工具](https://developer.apple.com/documentation/xcode/installing-the-command-line-tools/)

1. 在 GitHub Desktop 克隆这个仓库。也可以在终端下载源码。

   ```bash
   git clone https://github.com/akxcarson/orbitbrief.git
   cd orbitbrief
   ```

2. 在仓库目录运行安装脚本。安装结束会打开桌面上的「轨道日报」。

   ```bash
   bash install.command
   ```

3. 在「API 接入」填写接口地址、模型名和自己的密钥，测试连接并保存。地址填写兼容接口的基础路径，远程服务使用 HTTPS，本机服务可使用 HTTP。再点「立即刷新」生成第一期。

首次刷新需要等待数据抓取和模型生成。每次刷新会按条目调用模型，请留意模型服务的额度。模型接口失效时，阅读页保留上一期完整日报。定时刷新需要 Mac 保持用户登录并联网，版面日期采用北京时间。

## API、桌面日志与维护

| 项目 | 位置 |
| --- | --- |
| 阅读页 | `http://127.0.0.1:18742/` |
| 本机安装 | `~/Library/Application Support/OrbitBrief/` |
| 每日日志 | 安装目录下的 `state/trendradar/logs/`，桌面有入口 |
| 订阅配置 | 安装目录下的 `state/trendradar/config/config.yaml` |
| 最近更新记录 | 安装目录下的 `state/trendradar/last-run.log` |

设置会写入当前用户专用的本机文件。页面只提示密钥是否已配置。条目对话仅在当前页面保留，栏目、摘要等处理所需的内容会发送给你选定的模型接口。阅读服务只监听本机环回地址。

更新代码后再次运行 `bash install.command`。运行以下命令可暂停自动更新，手动刷新仍可使用。

```bash
launchctl disable "gui/$(id -u)/io.orbitbrief.refresh"
launchctl bootout "gui/$(id -u)/io.orbitbrief.refresh"
```

重新启用时，执行 `launchctl enable "gui/$(id -u)/io.orbitbrief.refresh"`，再运行安装脚本。

## 来源和许可证

OrbitBrief 使用 [TrendRadar](https://github.com/sansan0/TrendRadar) 采集公开 RSS 和热榜，安装时固定其版本和依赖。新闻分类和招聘来源说明见 [数据来源](docs/data-sources.md)。代码以 [GPL-3.0](LICENSE) 发布。照片、论文和新闻素材的权利由相应来源保留。

欢迎在 Issues 提交复现步骤、macOS 版本及错误信息。分享诊断时请先移除 API 密钥和个人配置。
