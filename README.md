<div align="center" id="中文">

<img src="assets/logo.png" alt="EasySlides Logo" width="68" height="68">

# EasySlides

**把论文 PDF 做成可编辑的组会 PPT。保留原图、图题和出处，方便讲解时回到原文。**

Turn a research paper into editable PowerPoint slides for a journal club, thesis defense or grant review. Keep the original figures and their sources.

<p>
  <a href="https://www.npmjs.com/package/easyslides"><img src="https://img.shields.io/npm/v/easyslides?style=flat-square&color=194A37" alt="npm 已发布版本"></a>
  <a href="https://easyslides.scansci.com/"><img src="https://img.shields.io/badge/在线展厅-easyslides.scansci.com-2563EB?style=flat-square" alt="在线展厅"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-53616E?style=flat-square" alt="License: MIT"></a>
</p>

[核心优势](#why-easyslides) · [效果展示](#examples) · [快速开始](#get-started) · [路线与流程](#choose-path) · [模板与视觉](#templates) · [文档](#docs) · [English](#english)

</div>

---

<a id="why-easyslides"></a>

## 核心优势

| 维度 | 通用 AI PPT | 纯生图 AI PPT | **EasySlides** |
| :--- | :--- | :--- | :--- |
| **原图与证据** | 易丢失原图与出处 | 易重绘导致数据失真 | MinerU / PDFFigures2 导出 300 dpi 论文原图，保留图题与出处 |
| **可编辑性** | 商业模板僵硬难改 | 整页死图无法改字 | DrawingML 原生交付，文字、原生表格、方法图与图表全可编辑 |
| **版式与自由度** | 商业卡片千篇一律 | 风格靠抽卡难统一 | 按阅读任务自动选版，支持保风格自由编排正文与单页先行验证 |
| **交付与扩展** | 缺渲染质检 | 难校验局部细节 | PowerPoint / LibreOffice 渲染复核，支持伴生绘图、校徽匹配与录屏成片 |

- **保风格、自由排**：默认模板 `academic_general` 支持按模板排或保留风格自由排正文；采用新布局时先验证一张代表页再铺开。
- **科研图件与规范**：优先保留论文原图，可协同 `easyplot` / `scansci-svg` 同步色板与槽位尺寸；遵循投影字号层级、两/三图动态分配空间，并接入 ScanSci Logos 自动配校徽。
- **PowerPoint 回放成片**：Windows PowerPoint 支持逐元素回放或实时录屏为 MP4，内置倍速、本地原创器乐配乐与花字水印（[录屏用法](workflows/powerpoint-replay.md)）。

<a id="examples"></a>

## 效果展示

| 原生可编辑（推荐主力） | 先生图，再重建为可编辑 PPT |
| :---: | :---: |
| [![原生路线示例：绿色学术论文汇报，比较两幅原图，文字和版式直接构建为可编辑对象](assets/readme/previews/native-editable.webp)](assets/readme/native-editable.png) | [![图片整页重建示例：蓝色研究计划汇报，保留复杂实验配图，重建标题、文字和简单结构](assets/readme/previews/image-rebuild.webp)](https://easyslides.scansci.com/?view=detail&work=5) |
| 文字、版式与图形原生可编辑，论文原图高清对照 | 先锁定整页视觉，再将文字与结构重建为可编辑对象 |

<details>
<summary><strong>展开查看：原生复杂方法页</strong>（矩阵、公式与多分支结构均为原生可编辑对象）</summary>

[![原生方法页：用矩阵、公式和分组表达 Duffy 2017 的三个统计分析分支](assets/readme/previews/native-method.webp)](assets/readme/native-method.png)

</details>

[浏览更多成稿](https://easyslides.scansci.com/) · [更新记录](CHANGELOG.md)

<a id="get-started"></a>

## 快速开始

**第一次用，先试一页。** 安装后，把论文和这段要求一起交给 Agent。

> 用论文中的图 2 做一页组会 PPT。保留原图和图号，用可编辑的文字写出研究问题和主要发现。标出仅凭这张图还不能支持的解释。

> Make one editable PPTX slide from Figure 2. Keep the original figure, cite the paper and put the main finding in an editable text box. Flag any interpretation the figure alone cannot support.

**DeepSeek Harness**：在「插件 → 添加插件 → npm」输入 `easyslides`，或运行：

```sh
dsh plugin --profile desktop add easyslides
```

**其他 Agent（Codex、Qoder 等）**：直接发送提示词（本地部署见 [INSTALL.md](INSTALL.md)）：

```text
帮我安装这个插件: https://github.com/Rimagination/easyslides
```

**安装后上传论文或材料，直接对话即可**：

```text
# 论文组会（原生默认模板，保风格自由排）
用 easyslides 把这篇论文做成 15–20 分钟的组会 PPT，保留 academic_general 风格并自由编排正文，深绿色主题。

# 基金 / 学位答辩（指定模板 + 校徽）
用 easyslides 基于这份材料做国自然答辩 PPT，使用 nsfc_defense 模板，汇报人张三，单位 XX 大学。

# 复用已有 PPT 模板
用 easyslides 提取我上传的旧 PPT 模板结构，把这篇新论文的内容套进去生成可编辑 PPT。
```

<a id="choose-path"></a>

## 制作路线与流程

开工前一次性对齐路线、模板、主题色、主题图及是否录屏（已有偏好不重复追问）→ 新布局先验一张样页 → 渲染复核后交付 `.pptx`。

| 路线 | 适用需求 | 编辑体验 | Token / 耗时 |
| :--- | :--- | :--- | :--- |
| **原生制作**（默认） | 组会、报告、答辩，需持续修改内容与排版 | 文字、表格、方法图全可编辑，支持模板版式或自由排 | 中 / 中 |
| **图片重建** | 先定页面视觉，再整页或局部转为可编辑元素 | 可选全图矢量重建，或保留复杂配图、仅重建文字与框架 | 高 / 长（生图另计） |
| **复用已有 PPT** | 沿用课题组/学校模板套新内容，或做配色检查 | 保留原有模板视觉结构与可编辑性 | 低–中 / 快 |

<a id="templates"></a>

## 模板与视觉

### 默认模板 `academic_general` 与学科主题图

按论文证据与阅读任务自动选版（数据汇合、方法矩阵、多图对照、条形图/点图、原生表格），自动匹配 **14 类学科主题图**并裁剪复用于封面、目录、页眉与结尾，也支持定制生图或自带图片。

<p align="center">
  <a href="assets/readme/discipline-themes.jpg"><img src="assets/readme/previews/discipline-themes.webp" width="640" alt="十四类学科主题图预览，点击查看大图"></a>
</p>

<a id="choose-color"></a>

**自定义主题色**（支持颜色名、HEX 色值或学校 VI；以下仅为示例，配色与学科不绑定，[查看整套示例](templates/layouts/academic_general/assets/theme_palette_preview.png)）：

| 学术深蓝 · 历史学 | 清华风紫 · 文学 | 深绿色 · 农学 | 科技蓝 · 工学 |
| :---: | :---: | :---: | :---: |
| [![学术深蓝主题](assets/readme/previews/theme-academic-blue.webp)](assets/readme/theme-academic-blue.jpg) | [![清华风紫主题](assets/readme/previews/theme-academic-purple.webp)](assets/readme/theme-academic-purple.jpg) | [![深绿色主题](assets/readme/previews/theme-academic-green.webp)](assets/readme/theme-academic-green.jpg) | [![科技蓝主题](assets/readme/previews/theme-technology-blue.webp)](assets/readme/theme-technology-blue.jpg) |

<a id="choose-template"></a>

### 8 套官方原生模板

| `academic_general`<br>默认增强学术 | `academic_classic`<br>经典通用学术 | `academic_scqa`<br>SCQA 叙事 | `literature_minimal`<br>简洁文献汇报 |
| :---: | :---: | :---: | :---: |
| [![academic_general](assets/readme/previews/template-academic-general.webp)](site/assets/slides/work-09/slide-09.jpg) | [![academic_classic](assets/readme/previews/template-academic-classic.webp)](assets/readme/template-academic-classic.png) | [![academic_scqa](assets/readme/previews/template-academic-scqa.webp)](assets/readme/template-academic-scqa.png) | [![literature_minimal](assets/readme/previews/template-literature-minimal.webp)](site/assets/slides/work-01/slide-08.jpg) |

| `defense_leftnav`<br>左侧导航答辩 | `defense_topnav`<br>顶部导航答辩 | `nsfc_defense`<br>国自然基金答辩 | `thu_speech`<br>清华学术汇报 |
| :---: | :---: | :---: | :---: |
| [![defense_leftnav](assets/readme/previews/template-defense-leftnav.webp)](site/assets/slides/work-02/slide-08.jpg) | [![defense_topnav](assets/readme/previews/template-defense-topnav.webp)](site/assets/slides/work-03/slide-08.jpg) | [![nsfc_defense](assets/readme/previews/template-nsfc-defense.webp)](site/assets/slides/work-04/slide-05.jpg) | [![thu_speech](assets/readme/previews/template-thu-speech.webp)](site/assets/slides/work-05/slide-08.jpg) |

<details>
<summary><strong>图片路线：13 套参考风格</strong>（点击展开精选预览，支持自带 PPT 或参考图）</summary>

| 国自然 · 绿色 (`nsfc_green`) | 国自然 · 紫色 (`nsfc_purple`) | 重点研发 · 蓝色科技 (`zdyf_blue`) |
| :---: | :---: | :---: |
| [![国自然绿色图片参考风格](assets/readme/previews/reference-nsfc-green.webp)](templates/image_references/nsfc_green.png) | [![国自然紫色图片参考风格](assets/readme/previews/reference-nsfc-purple.webp)](templates/image_references/nsfc_purple.png) | [![重点研发蓝色科技图片参考风格](assets/readme/previews/reference-zdyf-blue.webp)](templates/image_references/rdp_blue_technology.png) |

[浏览全部 13 套图片参考风格](https://easyslides.scansci.com/?library=image#catalog)

</details>

<a id="docs"></a>

## 文档与边界

[安装与环境](INSTALL.md) · [默认模板规则](references/default-academic-template.md) · [PDF 原图提取](references/scientific-figure-extraction.md) · [图片重建](workflows/slide-image-to-editable-pptx.md) · [录屏与回放](workflows/powerpoint-replay.md) · [全部工作流](workflows/index.md) · [架构](ARCHITECTURE.md) · [Harness 适配](references/deepseek-harness.md) · [更新记录](CHANGELOG.md)

<details>
<summary><strong>运行条件与能力边界</strong></summary>

- **运行环境**：需要 Python 3.10+；渲染预览需要 PowerPoint 或 LibreOffice，首次使用由 Agent 自动检查。
- **外部与伴生工具**：调研依赖宿主联网；生图依赖 ImageGen；PDF 取图依赖 MinerU Precision 或 PDFFigures2；科研绘图协同依赖本机可选伴生技能（`easyplot` / `scansci-svg`）；回放录屏依赖 Windows PowerPoint 与 FFmpeg。
- **审阅边界**：无看图能力的模型需人工或看图模型复核最终渲染；自动质检通过不代表科学结论已核实。
- **已有 PPT 与隐私**：支持模板蒸馏复用，自动美化以检查与配色为主；项目默认本地管理，云端工具按对应服务处理。

</details>

## 许可与致谢

代码基于 MIT 许可开源，见 [LICENSE](LICENSE)；第三方模板与图片遵循各自许可。社区交流：[LINUX DO](https://linux.do/)

<details>
<summary><strong>致谢项目</strong></summary>

感谢：[ppt-master](https://github.com/hugohe3/ppt-master) · [academic-pptx-skill](https://github.com/Gabberflast/academic-pptx-skill) · [humanize-ppt](https://github.com/LearnPrompt/humanize-ppt) · [guizang-ppt-skill](https://github.com/op7418/guizang-ppt-skill) · [paper-ppt-skill](https://github.com/xiao634zhang/paper-ppt-skill) · [literature-report-ppt-builder](https://github.com/fangyuanopus/literature-report-ppt-builder)

</details>

<a id="english"></a>

<details>
<summary><strong>English</strong></summary>

**EasySlides** turns research materials into **natively editable academic PPTX decks** for journal clubs, talks, defenses, and grant reviews.

- **Evidence & figures**: Extracts verified 300 dpi paper figures with coordinates and provenance (MinerU Precision / PDFFigures2), and syncs palettes/sizes with optional companion plotting skills (`easyplot`, `scansci-svg`).
- **Two editable routes**: Native authoring via DrawingML (default `academic_general` supports structured layouts or style-preserving free-body authoring with single-slide pre-check) or image-to-PPTX reconstruction, plus existing-PPTX template reuse.
- **Visual system & replay**: 8 official native templates, 14 discipline theme image packs, 13 image-reference styles, custom colors, ScanSci Logos matching, and Windows PowerPoint element-by-element replay or live recording with FFmpeg ([Guide](workflows/powerpoint-replay.md)).

Install `easyslides` via DeepSeek Harness npm plugins (`dsh plugin --profile desktop add easyslides`), or ask your agent to install `https://github.com/Rimagination/easyslides`. Real PPTX generation requires the full repository and dependencies; see [INSTALL.md](INSTALL.md) and [ARCHITECTURE.md](ARCHITECTURE.md).

[Showcase](https://easyslides.scansci.com/) · [Changelog](CHANGELOG.md) · [中文](#中文)

Credits are listed above; third-party templates and images require their own permissions. Code license: [MIT](LICENSE).

</details>
