<div align="center" id="中文">

# <img src="assets/logo.png" width="38" alt="EasySlides 标识"> EasySlides

**EasySlides 是面向 AI Agent 的学术演示插件，可将论文和研究材料转为可编辑的 PPT，并保留原图与出处。**

[快速开始](#get-started) · [更新](#update) · [成稿](#examples) · [进阶用法](#advanced) · [模板](#templates) · [English](./README.en.md)

</div>

<a id="get-started"></a>

## 快速开始

**安装**　把这句话发给 Agent。

```text
请按以下说明为当前 Agent 快速安装 EasySlides。
https://easyslides.scansci.com/AGENT_INSTALL.md
```

<a id="use"></a>

**使用**　新开对话，上传论文 PDF 后发送。

```text
用 EasySlides 做一份 15 分钟的组会 PPT，
保留论文原图和出处，导出可编辑的 PPTX。
```

<a id="update"></a>

**更新**　已经装过旧版时，用这句话升级。

```text
请按以下说明将 EasySlides 升到最新版，
保留项目和配置，告诉我更新前后的版本。
https://easyslides.scansci.com/AGENT_UPDATE.md
```

<details>
<summary>查看安装要求、终端命令和备用下载方式</summary>

快速安装需要 Node.js 和 npm，无需克隆仓库。安装成功后显示 `installed` 或 `already_installed`。重复安装会沿用原版本，更新后显示 `updated` 或 `up_to_date`。安装或更新后新开对话即可使用。生成 PPTX 的 Python 环境在首次制作时检查。

DeepSeek Harness 也可以在「插件 → 添加插件 → npm」输入 `easyslides` 并启用。通过源码、插件市场或手工安装的用户按[原渠道更新](AGENT_UPDATE.md#早期安装)。

把[新版小安装包](https://easyslides.scansci.com/EasySlides-agent-install.zip)发给 Agent，指定按包里的 `AGENT_INSTALL.md` 安装或 `AGENT_UPDATE.md` 更新。也可直接发 GitHub 上的[安装说明](https://raw.githubusercontent.com/Rimagination/easyslides/main/AGENT_INSTALL.md)或[更新说明](https://raw.githubusercontent.com/Rimagination/easyslides/main/AGENT_UPDATE.md)。安装和升级运行包需要访问 npm。

- **首次安装**，在终端运行 `npx --yes --ignore-scripts easyslides@latest install codex`。没有 npx 时，下载 [install.mjs](https://easyslides.scansci.com/install.mjs)，运行 `node install.mjs bootstrap codex`。
- **更新快速安装的版本**，重新下载[最新安装器](https://easyslides.scansci.com/install.mjs)，在下载目录运行 `node install.mjs update codex`。有新版时先备份，已是最新版时跳过运行包下载。
- **其他 Agent**，将命令末尾的 `codex` 换成 `qoder`、`claude` 或 `agents`。DeepSeek Harness 需先完全退出桌面版，再用 `dsh plugin --profile desktop add easyslides@latest`。Web 用户把 `desktop` 换成 `web`。

[完整安装与环境说明](INSTALL.md "full repository and dependencies")

</details>

<a id="examples"></a>
<a id="why-easyslides"></a>

## 成稿示例

[《生物多样性与生产力》](https://easyslides.scansci.com/assets/decks/biodiversity-productivity-2017-native.pptx)是一份 16 页的组会汇报。第 4 页并排展示论文中的两幅图，标题和图注能在 PowerPoint 里直接修改，原图保留为图片。

<p align="center">
  <a href="site/assets/slides/work-09/slide-04.jpg"><img src="site/assets/slides/work-09/slide-04.jpg" width="680" alt="生物多样性与生产力第 4 页，对照原始散点图和模型结果，保留图注、样本信息与出处"></a>
</p>

[下载完整 PPTX](https://easyslides.scansci.com/assets/decks/biodiversity-productivity-2017-native.pptx) · [看方法页](site/assets/slides/work-09/slide-06.jpg) · [看结果页](site/assets/slides/work-09/slide-08.jpg) · [浏览在线展厅](https://easyslides.scansci.com/)

<a id="advanced"></a>

## 进阶用法

上传学位论文时，可以直接说“用 EasySlides 做一份 20 分钟的毕业答辩 PPT，重点讲我的研究方法和创新点。”有了成稿，还能在原对话里接着改。

### 同一篇论文，换个听众和时长

```text
把刚才的组会 PPT 改成 8 分钟的跨学科报告，
用一个实际问题开场，重点讲两项发现，
把统计模型的细节移到备用页。
```

如果页数有硬性要求，可以补一句“正文最多 8 页，参考文献和备用页另计”。做路演时还可以附上评分表，按评委关注的问题调整顺序。[页数与信息密度](workflows/story-preflight.md#先排必显内容) · [创意路演](workflows/creative-competition.md)

<a id="edit"></a>

### 只改老师批注的地方

```text
只把第 2 页表格中“河口站”6 月的数据改为 94.8，
把同页的“有效记录数”标成深绿色，
其他内容保持不变，另存为新文件。
```

可以只改文字、替换图片或更新某个单元格。如果文字嵌在图片里，可以指定要[重建的区域](#rebuild)。[定点修改说明](workflows/targeted-edit.md)

<a id="reuse"></a>

### 让新内容沿用课题组的模板

同时上传旧 PPTX 和这次的新材料。

```text
提取旧 PPT 的封面、目录和正文版式，
沿用课题组的配色、页眉和校徽，
用新论文做组会汇报，去掉旧稿的人名和内容。
```

[提取可复用模板](workflows/pptx-to-easyslides-template.md) · [用新内容填充模板](workflows/template-fill-pptx.md)

### 用项目申请书准备基金答辩

```text
用这份申请书做 10 分钟的国自然答辩 PPT，
用 nsfc_defense 模板和学校的深蓝色，
让每个科学问题都对应到研究内容和验证方法。
```

要先和合作者讨论框架，可以补一句“先列出每页标题、对应证据和讲述时间，等我确认提纲再制作”。[查看其他模板](#templates)

<a id="choose-path"></a>
<a id="rebuild"></a>

### 保留插画，让标题和箭头可编辑

需要经常修改文字、表格和形状时，直接选**原生可编辑**。希望先定整页的视觉效果时，可以提供参考图，或让支持生图的 Agent 生成页面，再选择整页或局部重建。

```text
参考我上传的示意图制作技术路线页，
保留中间的实验装置插画，
把标题、步骤名称和箭头做成可编辑对象。
```

下面两页都在讲《社会学习促进听觉学习》的第一项研究。左边用原生对象呈现实验设计，右边保留了实验插画。点击图片可下载对应的完整 PPTX。

| 原生制作 | 先生图，再重建 |
| :---: | :---: |
| [<img src="site/assets/slides/work-04/slide-07.jpg" width="380" alt="原生答辩页第 7 页，用文字和流程图呈现研究内容一">](https://easyslides.scansci.com/assets/decks/nih-r01-social-learning-nsfc-defense.pptx) | [<img src="site/assets/slides/work-06/slide-06.jpg" width="380" alt="重建版第 6 页，用插画说明同一项研究">](https://easyslides.scansci.com/assets/decks/nih-social-learning-image-rebuild-editable.pptx) |

图片重建通常需要更多时间和模型用量，生成图片的用量另计。[图片重建说明](workflows/slide-image-to-editable-pptx.md)

### 把 PPT 的制作过程录成视频

```text
用 PowerPoint 回放这份 PPT 的第 3 页，
让标题、图片和标注依次出现，
每步停留 2 秒，录成 MP4。
```

成稿回放需要 Windows 桌面版 PowerPoint 和 `pywin32`，录屏还需要 FFmpeg。[录屏、倍速与水印](workflows/powerpoint-replay.md)

<details>
<summary>把回放做成带署名的短视频，或直接运行命令</summary>

给 [video 技能](skills/video/SKILL.md) 的提示词也可以是“把刚才的录屏加速到两倍，右下角加上我的署名，另存为新视频”。

在仓库根目录运行下面的命令可以分别预览第 3 页、录制第 3 页、给录像加速并加上署名。回放在副本上进行，默认每步停留 3 秒。可重复指定 `--slide` 选择多页，省略它会回放整份。

```powershell
python scripts/easyslides.py powerpoint-demo "汇报.pptx" --slide 3
python scripts/easyslides.py powerpoint-demo "汇报.pptx" --slide 3 --delay 2 --record "录屏.mp4"
python scripts/easyslides.py replay-video edit "录屏.mp4" --out "成片.mp4" --speed 2 --music legato --watermark "视频由 @署名 使用Codex制作。" --watermark-style flourish
```

</details>

<a id="templates"></a>
<a id="choose-template"></a>

## 模板与配色

原生制作默认用 [`academic_general`](references/default-academic-template.md)。要换模板，直接在提示词里写英文名称，无需下载。

| 场合 | 原生模板 |
| --- | --- |
| 组会、学术报告 | `academic_general` 默认，可按证据自由排版 · `academic_classic` 经典学术 |
| 文献精读、讲清一个问题 | `literature_minimal` 简洁文献汇报 · `academic_scqa` 按情境、冲突、问题、回答展开 |
| 学位答辩 | `defense_leftnav` 左侧导航 · `defense_topnav` 顶部导航 |
| 基金答辩、学术演讲 | `nsfc_defense` 国自然基金答辩 · `thu_speech` 清华学术汇报 |

<details>
<summary>看 8 套原生模板的样页</summary>

| `academic_general`<br>默认增强学术 | `academic_classic`<br>经典通用学术 |
| :---: | :---: |
| [![academic_general](assets/readme/previews/template-academic-general.webp)](site/assets/slides/work-09/slide-09.jpg) | [![academic_classic](assets/readme/previews/template-academic-classic.webp)](assets/readme/template-academic-classic.png) |

| `academic_scqa`<br>SCQA 叙事 | `literature_minimal`<br>简洁文献汇报 |
| :---: | :---: |
| [![academic_scqa](assets/readme/previews/template-academic-scqa.webp)](assets/readme/template-academic-scqa.png) | [![literature_minimal](assets/readme/previews/template-literature-minimal.webp)](site/assets/slides/work-01/slide-08.jpg) |

| `defense_leftnav`<br>左侧导航答辩 | `defense_topnav`<br>顶部导航答辩 |
| :---: | :---: |
| [![defense_leftnav](assets/readme/previews/template-defense-leftnav.webp)](site/assets/slides/work-02/slide-08.jpg) | [![defense_topnav](assets/readme/previews/template-defense-topnav.webp)](site/assets/slides/work-03/slide-08.jpg) |

| `nsfc_defense`<br>国自然基金答辩 | `thu_speech`<br>清华学术汇报 |
| :---: | :---: |
| [![nsfc_defense](assets/readme/previews/template-nsfc-defense.webp)](site/assets/slides/work-04/slide-05.jpg) | [![thu_speech](assets/readme/previews/template-thu-speech.webp)](site/assets/slides/work-05/slide-08.jpg) |

</details>

<a id="choose-color"></a>

**颜色和图片可以分开指定。** 例如“主色用 `#0046A5`，封面用我上传的实验室照片”。默认模板也可选用 14 类学科主题图。需要新生成图片时，Agent 须具备生图能力。

<details>
<summary>看 4 组配色和 14 类学科主题图</summary>

| 学术深蓝 · 历史学 | 清华风紫 · 文学 |
| :---: | :---: |
| [![学术深蓝主题](assets/readme/previews/theme-academic-blue.webp)](assets/readme/theme-academic-blue.jpg) | [![清华风紫主题](assets/readme/previews/theme-academic-purple.webp)](assets/readme/theme-academic-purple.jpg) |

| 深绿色 · 农学 | 科技蓝 · 工学 |
| :---: | :---: |
| [![深绿色主题](assets/readme/previews/theme-academic-green.webp)](assets/readme/theme-academic-green.jpg) | [![科技蓝主题](assets/readme/previews/theme-technology-blue.webp)](assets/readme/theme-technology-blue.jpg) |

[查看全部配色](templates/layouts/academic_general/assets/theme_palette_preview.png)

<p align="center">
  <a href="assets/readme/discipline-themes.jpg"><img src="assets/readme/previews/discipline-themes.webp" width="640" alt="十四类学科主题图预览，点击查看大图"></a>
</p>

</details>

<details>
<summary>先生成图片再重建时，查看 14 套参考风格</summary>

| 参考风格 | 点击查看大图 |
| --- | --- |
| 国自然绿色<br>`nsfc_green` | [<img alt="国自然绿色图片参考风格" src="assets/readme/previews/reference-nsfc-green.webp" width="218">](templates/image_references/nsfc_green.png) |
| 国自然紫色<br>`nsfc_purple` | [<img alt="国自然紫色图片参考风格" src="assets/readme/previews/reference-nsfc-purple.webp" width="218">](templates/image_references/nsfc_purple.png) |
| 重点研发蓝色科技<br>`zdyf_blue` | [<img alt="重点研发蓝色科技图片参考风格" src="assets/readme/previews/reference-zdyf-blue.webp" width="218">](templates/image_references/rdp_blue_technology.png) |

[浏览全部 14 套图片参考风格](https://easyslides.scansci.com/?library=image#catalog)

</details>

<a id="docs"></a>

## 环境与文档

| 要做的事 | 需要什么 |
| --- | --- |
| 安装或升级 | Node.js 和 npm。[安装说明](AGENT_INSTALL.md) · [更新说明](AGENT_UPDATE.md) · [DeepSeek Harness](references/deepseek-harness.md) |
| 生成可编辑 PPTX | Python 3.10+ 和[运行依赖](INSTALL.md)。首次制作时由 Agent 检查。 |
| 从论文 PDF 提取原图 | MinerU Precision 或 PDFFigures2。也可以直接上传原图和图注。[提图说明](references/scientific-figure-extraction.md) |
| 渲染和检查整份 PPT | PowerPoint 或 LibreOffice。[预览与审阅](workflows/visual-review.md) |

未公开材料使用云端工具前，先确认允许上传。自动排版检查无法核实论文结论和数据。

[完整使用指南](https://easyslides.scansci.com/guide.html) · [全部工作流](workflows/index.md) · [架构](ARCHITECTURE.md) · [npm](https://www.npmjs.com/package/easyslides) · [更新记录](CHANGELOG.md)

## 许可与致谢

代码基于 MIT 许可开源，见 [LICENSE](LICENSE)。[第三方模板与图片](./README.en.md#license-and-credits "third-party templates and images require their own permissions")遵循各自许可。欢迎加入社区 [LINUX DO](https://linux.do/)。

<details>
<summary><strong>致谢项目</strong></summary>

[ppt-master](https://github.com/hugohe3/ppt-master) · [academic-pptx-skill](https://github.com/Gabberflast/academic-pptx-skill) · [humanize-ppt](https://github.com/LearnPrompt/humanize-ppt) · [guizang-ppt-skill](https://github.com/op7418/guizang-ppt-skill) · [paper-ppt-skill](https://github.com/xiao634zhang/paper-ppt-skill) · [literature-report-ppt-builder](https://github.com/fangyuanopus/literature-report-ppt-builder)

</details>

<a id="english"></a>

[Read in English →](./README.en.md)

## 作者名片

<p align="center">
  <a href="https://raw.githubusercontent.com/Rimagination/easygee/main/assets/readme/author-card.webp"><img src="https://raw.githubusercontent.com/Rimagination/easygee/main/assets/readme/author-card.webp" width="800" alt="川柏同学的名片，含 GitHub 账号 Rimagination 和微信二维码。点击查看原图。"></a>
</p>

## Star History

<p align="center">
  <a href="https://www.star-history.com/?repos=Rimagination%2Feasyslides&amp;type=date&amp;legend=top-left">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=Rimagination%2Feasyslides&amp;type=date&amp;legend=top-left&amp;theme=dark">
      <img src="https://api.star-history.com/svg?repos=Rimagination%2Feasyslides&amp;type=date&amp;legend=top-left&amp;theme=light" width="720" alt="GitHub Star 变化曲线 · Rimagination/easyslides">
    </picture>
  </a>
</p>

[查看交互版 Star History](https://www.star-history.com/?repos=Rimagination%2Feasyslides&type=date&legend=top-left)
