# 数据来源

轨道日报使用公开文章、论文索引、统计发布与招聘信息。版面会标明原始来源和内容类型，点击卡片链接可查证原页。

- **AI 与科研。** 官方企业或研究机构更新、麻省理工学院新闻、arXiv 预印本。预设关键词包含多模态、3D Gaussian Splatting、三维重建和水下视觉。 [默认 RSS 列表](../config/rss-feeds.json)
- **船舶与海事。** 从公开 RSS 聚合检索航运、船舶制造、轮机、绿色燃料和海洋工程，并按媒体来源和主题筛选。 [筛选逻辑](../app/edition/desk_sources.py)
- **国内外新闻。** 中国新闻网、国家统计局、联合国新闻、BBC 中文、美联储和欧洲央行等渠道。澎湃新闻和财联社热点作为补充。 [默认 RSS 列表](../config/rss-feeds.json)
- **对口就业。** 从招聘方官网、高校就业网站和政府招考公告采集公开信息。用工类型和城市来自原页，待核实项目会标明。 [采集逻辑](../app/edition/careers.py)

配图可以来自新闻或论文原页、经选择的资料照片，以及公开页面截图。点图片标注可查看对应来源。首次更新耗时会随外部站点和模型而变化。

项目首页采用虚构演示数据。示例页面中的城市图为 NASA Johnson Space Center 的公有领域照片。 [照片和授权](https://commons.wikimedia.org/wiki/File:Shanghai,_China%E2%80%94the_nation%27s_largest_city_(iss073e0420094).jpg)

示例机房照片由 Intelligentguy89 发布，原图采用 CC BY-SA 3.0。截图中的这部分画面做过裁切，沿用同一许可。 [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) · [照片和署名](https://commons.wikimedia.org/wiki/File:RCoE_-_computer_-_Server_Room.jpg)
