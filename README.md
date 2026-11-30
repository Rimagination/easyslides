<div align="center" id="中文">

<img src="assets/logo.png" alt="EasySlides Logo" width="72" height="72">

# EasySlides

**面向科研汇报的 Agent 插件：从论文与研究材料，直接生成真正可编辑的学术 PPT。**

论文组会 · 学术报告 · 学位答辩 · 基金汇报（国自然 / 重点研发） · 汇报过程一键成片

<p>
  <a href="https://www.npmjs.com/package/easyslides"><img src="https://img.shields.io/npm/v/easyslides?style=flat-square&color=194A37" alt="npm 已发布版本"></a>
  <a href="https://easyslides.scansci.com/"><img src="https://img.shields.io/badge/在线展厅-easyslides.scansci.com-2563EB?style=flat-square" alt="在线展厅"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-53616E?style=flat-square" alt="License: MIT"></a>
</p>

[核心优势](#why-easyslides) · [效果展示](#examples) · [特色能力](#highlights) · [路线与流程](#choose-path) · [快速开始](#get-started) · [模板与视觉](#templates) · [文档](#docs) · [English](#english)

</div>

---

<a id="why-easyslides"></a>

## 为什么选择 EasySlides？

科研汇报同时要求**「证据严谨」「投影可读」「后期好改」**，而大多数 AI PPT 工具只能顾及一头。EasySlides 打通了从论文解析、版式决策、DrawingML 原生输出到渲染级质检的完整工程链路：

| 对比维度 | 通用 AI PPT 工具 | 纯生图派 AI PPT | **EasySlides** |
| :--- | :--- | :--- | :--- |
| **论文原图与证据** | 容易泛化改写，丢失原图与文献出处 | 倾向重绘原图，实验数据与坐标轴易失真 | **原图优先 + 溯源**：通过 MinerU / PDFFigures2 按版面坐标导出 300 dpi 原图，保留图题与出处 |
| **可编辑程度** | 商业模板僵硬，复杂方法图难以调整 | 整页死图，改一个数字或公式都需重画 | **原生 PPTX 交付**：文字、公式、原生表格、方法图与图表均可在 PowerPoint 中直接编辑 |
| **版式与自由度** | 套商业卡片壳，整套页面千篇一律 | 风格靠抽卡，跨页字号与对齐难以统一 | **按证据选版 + 自由排**：默认模板按阅读任务选构图，支持**保风格自由编排正文**，严格遵循投影可读字号层级 |
| **交付质量保障** | 生成即结束，常有遮挡、溢出与套话 | 难以做精细的排版和文字完整性校验 | **单页先行 + 渲染质检**：新布局先验单页，交付前经 PowerPoint / LibreOffice 实际渲染复核并拦截残留工具名 |

---

<a id="examples"></a>

## 效果展示

提供**「原生可编辑」**与**「先生图、再重建」**两条生产路线，均输出可编辑 `.pptx`（保留的论文实验原图维持高清原图）：

| 原生可编辑路线（推荐主力） | 先生图，再重建为可编辑 PPT |
| :---: | :---: |
| [![原生路线示例：绿色学术论文汇报，比较两幅原图，文字和版式直接构建为可编辑对象](assets/readme/previews/native-editable.webp)](assets/readme/native-editable.png) | [![图片整页重建示例：蓝色研究计划汇报，保留复杂实验配图，重建标题、文字和简单结构](assets/readme/previews/image-rebuild.webp)](https://easyslides.scansci.com/?view=detail&work=5) |
| 文字、版式与矢量图形直接生成原生对象，两幅论文原图高清对照 | 先用生图锁定视觉大片感，再将标题、文字与结构重建为可编辑元素 |

<details>
<summary><strong>展开查看：默认模板 <code>academic_general</code> 生成的原生复杂方法页</strong>（矩阵、公式、多分支结构均原生可编辑）</summary>

<br>

[![原生方法页：用矩阵、公式和分组表达 Duffy 2017 的三个统计分析分支](assets/readme/previews/native-method.webp)](assets/readme/native-method.png)

</details>

> **[浏览更多完整成稿案例 → easyslides.scansci.com](https://easyslides.scansci.com/)** · [查看版本更新记录](CHANGELOG.md)

---

<a id="highlights"></a>

## 核心特性一览

| 特性 | 解决什么问题 |
| :--- | :--- |
| **保风格、自由排 + 单页先行验证** | 使用默认模板 `academic_general` 时，既可按模板预设版式排，也可**保留封面/页眉/配色风格并自由编排正文**，复杂示意图仍为 PowerPoint 原生对象；采用新布局或新画法时**先验证一张代表性正文页**，确认后再铺开整套。 |
| **科研原图提取 × 伴生绘图协同** | 优先保留材料中的科学原图（结构化识别图/表区域，拒绝目测乱裁），调研型课件按观察目的选图并提示重复用图；本机装有 `easyplot` / `scansci-svg` 等伴生技能时，自动同步模板色板、1:1 槽位尺寸与投影最小字号，检查 SVG 导出适配度。 |
| **为大屏投影打磨的学术细节** | 严格区分 28 / 20 / 18 / 16 pt 投影可读字号，不靠缩字塞内容；图文页自动段落分组，两图/三图对照按图注与说明实际高度动态分配空间；规范书写「内容性图名 (Author et al., year)」，文献页脚仅首次引用出现；自动接入 **ScanSci Logos** 匹配汇报人校徽与机构标识。 |
| **PowerPoint 回放 / 实时录制一键出片** | Windows 桌面版 PowerPoint 可对成稿进行**逐元素回放**（支持实时录制的路线也可从空白页开始录制），并通过 FFmpeg 录制成 MP4；内置后期命令，一键调整倍速、**本地合成原创器乐配乐**（史诗 / 合奏 / 连奏）并叠加描边花字水印。[查看录屏用法 →](workflows/powerpoint-replay.md) |

---

<a id="choose-path"></a>
<a id="workflow"></a>

## 制作路线与协作流程

### 1. 按场景选路线

| 路线 / 场景 | 适用需求 | 编辑体验 | 相对 Token / 耗时 |
| :--- | :--- | :--- | :--- |
| **原生制作**（默认） | 论文组会、学术报告、答辩；需要持续修改文字、图表和编排 | 文字、原生表格、方法图、量化图表全可编辑；支持「模板版式」或「保风格自由排」 | 中 / 中 |
| **图片重建** | 先锁定高视觉表现的页面风格，再将整页或局部转为可编辑 PPT | 可选「全图矢量重建」或「保留复杂配图、仅重建文字与框架」 | 高 / 长（生图用量另计） |
| **已有 PPT 复用 / 蒸馏** | 沿用课题组或学校已有 PPT 模板套新内容，或做配色与排版检查 | 保留原有模板视觉结构与可编辑性 | 低–中 / 快 |

### 2. 四步完成汇报

开工前，Agent 会先一次性对齐关键偏好，**你在提示词里已经说明的信息不会重复追问**：

1. **发材料，定目标**：上传论文 PDF / 研究资料 / 已有 PPT，说明汇报场合与时长。
2. **一次确认方案**：约定制作路线、模板与排版范围、主题色、主题图来源（14 类学科图 / 定制生成 / 自带图）、图件来源、页码及是否需要附带录屏回放。
3. **单页验证 → 整套生成**：按每页阅读任务自动组合版式（多图对照、数据汇合、方法矩阵、条形图/点图对比、原生表格）；涉及新布局时先确认一张正文样页。
4. **渲染质检与交付**：通过 PowerPoint / LibreOffice 实际渲染复核对齐、投影可读性、备注母版兼容性与残留工具名，交付 `.pptx`（及可选回放 MP4）。

---

<a id="get-started"></a>

## 快速开始

### 第一步：安装插件

**DeepSeek Harness（推荐，一键安装）**

在「插件 → 添加插件 → npm」中输入 `easyslides`，或执行命令：

```sh
dsh plugin --profile desktop add easyslides
```

**其他 Agent（Codex、Qoder 等）**

直接发送以下提示词：

```text
帮我安装这个插件: https://github.com/Rimagination/easyslides
```

> 需要手动配置本地 Python 环境或打包 Qoder 插件 ZIP？请查看 [安装与环境指南 (INSTALL.md)](INSTALL.md)。

### 第二步：上传材料，直接开跑

- **论文组会（原生模板，保风格自由排）**
  ```text
  用 easyslides 把这篇论文做成 15–20 分钟的组会 PPT：走原生路线，保留 academic_general 风格并自由编排正文，主题色用深绿色，优先保留论文原图。
  ```
- **基金 / 学位答辩（指定模板 + 机构校徽）**
  ```text
  用 easyslides 基于这份材料做一份国自然答辩 PPT，使用 nsfc_defense 模板，汇报人张三，单位 XX 大学。
  ```
- **复用已有 PPT 模板**
  ```text
  用 easyslides 提取我上传的旧 PPT 的模板结构，把这篇新论文的内容套进去生成一份新的可编辑 PPT。
  ```
- **成稿顺带生成展示视频（Windows + PowerPoint）**
  ```text
  用 easyslides 把这篇论文做成原生学术 PPT，完成后附带一份 PowerPoint 逐元素回放录屏，2 倍速并配连奏风格背景音乐。
  ```

---

<a id="templates"></a>

## 模板与视觉系统

### 默认增强模板：`academic_general`

未指定其他模板时，原生路线默认采用 `academic_general`。它按论文证据与每页阅读任务自动组合版式（数据汇合、矩阵模型、流程结构、主图配解读、多图对照、同量尺条形图/点图对比、原生表格），并支持切换到**保风格自由编排**模式。

- **14 类学科主题图**：自动按材料学科匹配并裁剪复用于封面、目录、章页眉与结尾（有图时自动清理备用装饰，确保回放画面干净）；也支持生成专属主题图或使用自带图片。

<p align="center">
  <a href="assets/readme/discipline-themes.jpg"><img src="assets/readme/previews/discipline-themes.webp" width="680" alt="十四类学科主题图预览，点击查看大图"></a>
</p>

<a id="choose-color"></a>

- **自定义主题色**：支持颜色名称、HEX 色值或学校 / 课题组 VI 规范。**以下仅为效果示例，配色与学科不绑定**：

| 学术深蓝 · 历史学 | 清华风紫 · 文学 | 深绿色 · 农学 | 科技蓝 · 工学 |
| :---: | :---: | :---: | :---: |
| [![学术深蓝主题：考古遗址配图与深蓝标题横幅](assets/readme/previews/theme-academic-blue.webp)](assets/readme/theme-academic-blue.jpg) | [![清华风紫主题：书桌阅读配图与紫色标题横幅](assets/readme/previews/theme-academic-purple.webp)](assets/readme/theme-academic-purple.jpg) | [![深绿色主题：农业试验田配图与绿色标题横幅](assets/readme/previews/theme-academic-green.webp)](assets/readme/theme-academic-green.jpg) | [![科技蓝主题：晶圆与精密设备配图、亮蓝色标题横幅](assets/readme/previews/theme-technology-blue.webp)](assets/readme/theme-technology-blue.jpg) |

<p align="right"><a href="templates/layouts/academic_general/assets/theme_palette_preview.png">查看整套配色示例 →</a></p>

<a id="choose-template"></a>

### 8 套官方原生模板

覆盖常规学术报告、文献精读、SCQA 叙事、学位答辩与基金评审（点击缩略图查看大图）：

| `academic_general`<br>默认增强学术模板 | `academic_classic`<br>经典通用学术版式 | `academic_scqa`<br>SCQA 逻辑叙事 | `literature_minimal`<br>简洁文献汇报 |
| :---: | :---: | :---: | :---: |
| [![academic_general](assets/readme/previews/template-academic-general.webp)](site/assets/slides/work-09/slide-09.jpg) | [![academic_classic](assets/readme/previews/template-academic-classic.webp)](assets/readme/template-academic-classic.png) | [![academic_scqa](assets/readme/previews/template-academic-scqa.webp)](assets/readme/template-academic-scqa.png) | [![literature_minimal](assets/readme/previews/template-literature-minimal.webp)](site/assets/slides/work-01/slide-08.jpg) |

| `defense_leftnav`<br>左侧章节导航答辩 | `defense_topnav`<br>顶部章节导航答辩 | `nsfc_defense`<br>国自然基金答辩 | `thu_speech`<br>清华学术汇报风格 |
| :---: | :---: | :---: | :---: |
| [![defense_leftnav](assets/readme/previews/template-defense-leftnav.webp)](site/assets/slides/work-02/slide-08.jpg) | [![defense_topnav](assets/readme/previews/template-defense-topnav.webp)](site/assets/slides/work-03/slide-08.jpg) | [![nsfc_defense](assets/readme/previews/template-nsfc-defense.webp)](site/assets/slides/work-04/slide-05.jpg) | [![thu_speech](assets/readme/previews/template-thu-speech.webp)](site/assets/slides/work-05/slide-08.jpg) |

### 图片路线：13 套参考风格

选择「先生图、再重建」路线时，可直接选用内置的 13 套参考风格，或提供自己的 PPT / 参考图（以下为 3 套精选预览）：

| 国自然 · 绿色 (`nsfc_green`) | 国自然 · 紫色 (`nsfc_purple`) | 重点研发 · 蓝色科技 (`zdyf_blue`) |
| :---: | :---: | :---: |
| [![国自然绿色图片参考风格](assets/readme/previews/reference-nsfc-green.webp)](templates/image_references/nsfc_green.png) | [![国自然紫色图片参考风格](assets/readme/previews/reference-nsfc-purple.webp)](templates/image_references/nsfc_purple.png) | [![重点研发蓝色科技图片参考风格](assets/readme/previews/reference-zdyf-blue.webp)](templates/image_references/rdp_blue_technology.png) |

<p align="right"><a href="https://easyslides.scansci.com/?library=image#catalog">浏览全部 13 套图片参考风格 →</a></p>

---

<a id="docs"></a>

## 文档与能力边界

| 文档 | 内容说明 |
| :--- | :--- |
| [安装与环境配置](INSTALL.md) | DeepSeek Harness、Qoder 插件包、本地 Python 运行时与诊断命令 |
| [默认模板规则](references/default-academic-template.md) | `academic_general` 的证据选版、自由正文编排、字号层级与学术细节 |
| [PDF 原图提取](references/scientific-figure-extraction.md) | MinerU Precision / PDFFigures2 结构化取图与来源核验 |
| [图片重建工作流](workflows/slide-image-to-editable-pptx.md) | 先生图再重建（整页 / 局部、全矢量 / 保留复杂配图）规范 |
| [PowerPoint 回放与录屏](workflows/powerpoint-replay.md) | 逐元素回放、实时录制、倍速剪辑、原创器乐配乐与花字水印 |
| [全部工作流索引](workflows/index.md) | 调研、模板蒸馏与填充、美化、视觉复核、配音等独立工作流 |
| [系统架构](ARCHITECTURE.md) | Skill / Workflow / Scripts / Templates 四层设计与 DrawingML 管线 |
| [DeepSeek Harness 适配](references/deepseek-harness.md) · [更新记录](CHANGELOG.md) | 宿主集成说明与版本迭代详情 |

<details>
<summary><strong>运行条件与能力边界（建议首次使用前了解）</strong></summary>

- **基础环境**：需要 Python 3.10+；渲染预览需要 PowerPoint 或 LibreOffice。首次使用由 Agent 自动检查环境。
- **外部与伴生工具**：联网调研依赖宿主工具；生图依赖可用的 ImageGen；PDF 结构化取图依赖 MinerU Precision 或 PDFFigures2；统计绘图 / 机制插图协同依赖本机已安装的可选伴生技能（如 `easyplot` / `scansci-svg`）；录屏与后期剪辑依赖 Windows 桌面版 PowerPoint 与 FFmpeg。
- **视觉与学术复核**：无图像输入能力的模型需由人工或看图模型完成最终渲染复核；自动质检通过仅代表版式与结构合规，**不代表科学结论已核实**。
- **已有 PPT 处理**：支持模板蒸馏与复用；自动美化以规范检查与配色为主，复杂重排需逐项处理。
- **文件隐私**：项目文件默认在本地管理；提交云端外部工具的材料遵循对应服务的处理政策。

</details>

---

## 许可与致谢

代码基于 **MIT 协议**开源，见 [LICENSE](LICENSE)；第三方模板与图片资产遵循各自原始许可。

社区链接：[LINUX DO](https://linux.do/)

<details>
<summary><strong>致谢项目</strong></summary>

感谢：[ppt-master](https://github.com/hugohe3/ppt-master) · [academic-pptx-skill](https://github.com/Gabberflast/academic-pptx-skill) · [humanize-ppt](https://github.com/LearnPrompt/humanize-ppt) · [guizang-ppt-skill](https://github.com/op7418/guizang-ppt-skill) · [paper-ppt-skill](https://github.com/xiao634zhang/paper-ppt-skill) · [literature-report-ppt-builder](https://github.com/fangyuanopus/literature-report-ppt-builder)

</details>

---

<a id="english"></a>

<details>
<summary><strong>English Overview</strong></summary>

### EasySlides — Editable Academic Slides from Research Materials

**EasySlides** is an agent plugin for journal clubs, research talks, thesis defenses, and grant reviews. Built on a unified SVG/DrawingML backend, it turns papers and research materials into **natively editable `.pptx` decks** with render-level quality checks.

#### Key Capabilities
- **Evidence-first & figure-faithful**: Extracts verified 300 dpi paper figures with layout coordinates and provenance (via MinerU Precision / PDFFigures2) instead of redrawing experimental data. Optional companion skills (`easyplot`, `scansci-svg`) sync template palettes, slot geometry, and projection-safe font sizes.
- **Native editable or image-to-PPTX**: Default `academic_general` supports both structured layouts and **style-preserving free-body authoring**, validating a representative slide before scaling across the deck. Image-route users can lock visuals first and reconstruct editable text and vectors (full-slide or partial).
- **Academic visual system**: 8 official native templates, 14 discipline theme image packs, 13 image-reference styles, custom theme colors, automatic institution emblem matching via ScanSci Logos, and existing-PPTX template distillation/reuse.
- **PowerPoint replay & video export**: On Windows, desktop PowerPoint can replay finished native slides element-by-element (or capture live authoring from a blank slide) into MP4 via FFmpeg, with built-in speed adjustment, locally synthesized original instrumental soundtracks, and styled watermarks ([Guide](workflows/powerpoint-replay.md)).

#### Quick Start
- **DeepSeek Harness**: Install `easyslides` via npm plugins, or run `dsh plugin --profile desktop add easyslides`.
- **Other agents (Codex, Qoder, etc.)**: Ask your agent to install `https://github.com/Rimagination/easyslides`.
- Upload a paper and request a deck; EasySlides confirms your route, template scope, theme color, theme image, and optional replay recording before authoring. Real PPTX generation requires the full repository and dependencies; see [INSTALL.md](INSTALL.md) for local setup (Python 3.10+, PowerPoint/LibreOffice for previews).

[Online Showcase](https://easyslides.scansci.com/) · [Changelog](CHANGELOG.md) · [Architecture](ARCHITECTURE.md) · [中文](#中文)

Credits are listed above; third-party templates and images require their own permissions. Code license: [MIT](LICENSE).

</details>
