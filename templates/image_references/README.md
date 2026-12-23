# 图片参考模板库

此库为图片路线提供视觉参考，与原生可编辑 PPT 模板库独立。
`registry.json` 是图片参考清单；`index.html` 是本地浏览入口。
每个主 PNG 按顺序展示整套页面。原稿未编号时，预览沿用全稿省略页码的约定。
`*_preview.jpg` 仅用于浏览，生成时优先读取完整 PNG。

## 使用范围

### 存储与加载

- 素材随仓库和插件包保存在 `templates/image_references/`，使用目录内的相对路径，可直接复制到其他机器。
- 先只读 `registry.json` 的 ID、名称、`style_summary` 和 `version`，供用户选择。禁止预加载全部参考图，禁止为模板预先批量 OCR 或矢量化。
- 浏览器图库加载压缩预览图；模型在用户选定后只读取对应完整 PNG。沿用同一任务的明确选择，图片未变时避免重复附图；工具需要重新传入参考时仍正常传入，不承诺缓存免除图像 token。
- 每个模板保留一张完整 PNG、一张预览 JPG、一条索引。风格变化或参考图替换时提升 `version`；只改显示名不提升版本。保持既有配色版本，不合并删除。
- 索引中的 `source_filename` 仅记录来源文件名，无需原始 PPT 即可使用参考图。本机原始路径和缓存信息不随插件公开。
- 单页渲染属于本地缓存。原始 PPT、历史交付及主参考图不作为缓存删除。

- 先按制作方案确认规则询问用户，再让用户选图片参考模板或提供自己的参考图。
- 图片整页重建：参考图片样式 + 用户材料 → imagegen 逐页生成 → 用户预览确认 → 询问重建方式 → 可编辑 PPTX。
- 已有最终页面图片时直接重建，跳过 imagegen；局部重建使用用户确认的页面与批注区域。
- 图片模板只提供配色、版式、背景及图文组织参考。不得把示例的姓名、机构、标志、数据或研究结论当作用户内容。
- 矢量重建与保留复杂配图必须明确询问，两者都使用原生文本框，同一行文字不随意拆框。询问时展示 token 消耗和耗时等级。
- 此库不声明原生文字槽、SVG 布局或 DrawingML 模板能力，不加入 `template_policy.json`、`template_registry.json` 或原生模板选择列表。
- 内置图用于展示与风格参考，示例中的姓名、机构、数据及图示不构成用户的研究材料。
- 来源文件名见 `registry.json`。代码的 MIT 许可不代替第三方模板、标志或图片的素材授权；原始 PPT 与字体文件不随此库分发。
- 用户另行提供的模板默认仅保存在其本地工作区，未经确认不加入公共图库。

## 命名

显示名统一采用“用途-配色”，例如“重点研发-蓝色科技”“国自然-绿色”“科研报告-深蓝”。
不把示例研究主题写入显示名；内部 snake_case ID 与文件名保持稳定。

| ID | 显示名 |
|---|---|
| `zdyf_blue` | 重点研发-蓝色科技 |
| `nsfc_dark_blue` | 国自然-深蓝 |
| `nsfc_bright_blue_white` | 国自然-亮蓝白 |
| `nsfc_dark_blue_white` | 国自然-深蓝白 |
| `nsfc_white_blue` | 国自然-白蓝 |
| `nsfc_green` | 国自然-绿色 |
| `nsfc_red` | 国自然-红色 |
| `nsfc_purple` | 国自然-紫色 |
| `afm_dark_blue` | 科研报告-深蓝 |
| `defense_academic_blue_topnav` | 毕业答辩-学术蓝上导航 |
| `defense_dark_blue_leftnav` | 毕业答辩-深蓝左导航 |
| `defense_burgundy_leftnav` | 毕业答辩-酒红左导航 |
| `proposal_blue_white` | 开题答辩-蓝白 |
| `competition_deep_blue` | 国赛路演-深蓝科技 |

## 国赛路演-深蓝科技

选择 `competition_deep_blue` 后，按[竞赛工作流](../../workflows/creative-competition.md)处理证据、技术结构与演讲节奏。五页参考图来自本项目重建的公开技术案例。图形是示意，数据及技术归属见 [NASA 首次制氧说明](https://www.nasa.gov/news-release/nasas-perseverance-mars-rover-extracts-first-oxygen-from-red-planet/)与 [JPL 任务总结](https://www.jpl.nasa.gov/news/nasas-oxygen-generating-experiment-moxie-completes-mars-mission/)。新稿应换用当前项目内容与视觉对象。
