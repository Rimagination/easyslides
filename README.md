<div align="center" id="中文">

<img src="assets/logo.png" alt="EasySlides Logo" width="68" height="68">

# EasySlides

**简体中文** · [English](./README.en.md)

**把论文 PDF 做成可编辑的组会 PPT。保留原图、图题和出处，方便讲解时回到原文。**

<p>
  <a href="https://www.npmjs.com/package/easyslides"><img src="https://img.shields.io/npm/v/easyslides?style=flat-square&color=194A37" alt="npm 已发布版本"></a>
  <a href="https://easyslides.scansci.com/"><img src="https://img.shields.io/badge/在线展厅-easyslides.scansci.com-2563EB?style=flat-square" alt="在线展厅"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-53616E?style=flat-square" alt="License: MIT"></a>
</p>

[快速安装](#get-started) · [更新到最新版](#update) · [效果展示](#examples) · [制作路线](#choose-path) · [模板与视觉](#templates) · [文档](#docs)

</div>

<a id="get-started"></a>

## 快速安装

**Codex、Qoder、Claude Code 等用户**，复制下面这句话发给正在使用的 Agent。

```text
请帮我安装这个插件：EasySlides。按 https://raw.githubusercontent.com/Rimagination/easyslides/main/AGENT_INSTALL.md 给当前 Agent 快速安装，装好后告诉我版本和安装方式就行。
```

**Codex 用户**也可以直接在终端运行这一条命令。

```sh
npx --yes --ignore-scripts easyslides@latest install codex
```

**DeepSeek Harness 用户**，在「插件 → 添加插件 → npm」输入 `easyslides` 并启用，或运行 `dsh plugin --profile desktop add easyslides`。

快速安装需要 Node.js 和 npm。Agent 直接使用 npm 发布包，无需克隆仓库。Codex 优先注册原生插件，缺少插件命令时使用用户级 Skill。**看到 `installed` 或 `already_installed` 就可以新开会话。** Python 和预览工具留到首次制作时检查。

**打不开 GitHub？** [下载小安装包](https://easyslides.scansci.com/EasySlides-agent-install.zip) 发给 Agent，告诉它“按压缩包里的 AGENT_INSTALL.md 安装 EasySlides”。安装时仍需访问 npm。

<details>
<summary>自己运行安装命令</summary>

在终端只运行当前 Agent 对应的一条命令。

| 使用的 Agent | 命令 |
| --- | --- |
| Codex | `npx --yes --ignore-scripts easyslides@latest install codex` |
| Qoder | `npx --yes --ignore-scripts easyslides@latest install qoder` |
| Claude Code | `npx --yes --ignore-scripts easyslides@latest install claude` |
| 通用 Agent Skills | `npx --yes --ignore-scripts easyslides@latest install agents` |

没有 npx 时，下载 [install.mjs](https://easyslides.scansci.com/install.mjs)，用 Node.js 和 npm 运行 `node install.mjs bootstrap codex`，其他 Agent 替换最后一个参数。

[Agent 安装说明](AGENT_INSTALL.md) · [环境与源码安装](INSTALL.md "full repository and dependencies")

</details>

<a id="update"></a>

## 更新到最新版

**已经装过 EasySlides？** 把这句话发给正在使用的 Agent。

```text
请按 https://raw.githubusercontent.com/Rimagination/easyslides/main/AGENT_UPDATE.md 把当前 Agent 的 EasySlides 更新到最新版。保留我的项目和配置，告诉我更新前后的版本。
```

重复运行 `install` 会沿用已安装的版本。快速安装的用户可以让 Agent 直接更新，已是最新版时会跳过下载。看到 `updated` 或 `up_to_date` 后，新开会话即可。

<details>
<summary>手动更新或打不开 GitHub</summary>

- **之前用过快速安装**，下载[新版安装器](https://easyslides.scansci.com/install.mjs)，在下载目录执行 `node install.mjs update codex`。Qoder、Claude Code、通用 Skills 将最后一个参数换成 `qoder`、`claude`、`agents`。更新器先备份旧版，再切换到 npm 最新稳定版。
- **DeepSeek Harness** 完全退出桌面版后，在终端运行 `dsh plugin --profile desktop add easyslides@latest`。Web 用户将 `desktop` 换成 `web`。
- **源码、插件市场或手工安装**，按[原安装方式更新](AGENT_UPDATE.md#早期安装)。有自定义改动时先保留原文件。
- **打不开 GitHub**，把[新版小安装包](https://easyslides.scansci.com/EasySlides-agent-install.zip)发给 Agent，告诉它“按压缩包里的 AGENT_UPDATE.md 更新 EasySlides”。

</details>

---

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

### 第一次用，先试一页

制作 PPTX 需要 Python 3.10+ 和[运行依赖](INSTALL.md)。渲染预览需要 PowerPoint 或 LibreOffice。提取论文原图需要 MinerU Precision 或 PDFFigures2。使用云端服务前，确认论文和资料可以交给该服务处理。

附上有图 2 的论文 PDF，把下面这句话交给已安装插件的 Agent。

```text
用论文中的图 2 做一页组会 PPT。保留原图和图号，用可编辑的文字写出研究问题和主要发现。标出仅凭这张图还不能支持的解释。
```

打开生成的 `.pptx`，试着修改主要发现的文字。对照论文原页，检查图号、图题和来源，确认没有把推测写成图中事实。

## 使用案例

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

<a id="why-easyslides"></a>

## 核心优势

- **原图与证据**。用 MinerU Precision 或 PDFFigures2 提取 300 dpi 论文图件，保留图题和出处。
- **原生对象**。用 DrawingML 构建可编辑的文字、表格、方法图和图表。提取的论文原图保持原貌。

- **保风格、自由排**：默认模板 `academic_general` 支持按模板排或保留风格自由排正文；采用新布局时先验证一张代表页再铺开。
- **科研图件与规范**：优先保留论文原图，可协同 `easyplot` / `scansci-svg` 同步色板与槽位尺寸；遵循投影字号层级、两/三图动态分配空间，并接入 ScanSci Logos 自动配校徽。
- **PowerPoint 回放成片**：Windows PowerPoint 支持逐元素回放或实时录屏为 MP4，内置倍速、本地原创器乐配乐与花字水印（[录屏用法](workflows/powerpoint-replay.md)）。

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
<summary><strong>图片路线：14 套参考风格</strong>（点击展开精选预览，支持自带 PPT 或参考图）</summary>

| 国自然 · 绿色 (`nsfc_green`) | 国自然 · 紫色 (`nsfc_purple`) | 重点研发 · 蓝色科技 (`zdyf_blue`) |
| :---: | :---: | :---: |
| [![国自然绿色图片参考风格](assets/readme/previews/reference-nsfc-green.webp)](templates/image_references/nsfc_green.png) | [![国自然紫色图片参考风格](assets/readme/previews/reference-nsfc-purple.webp)](templates/image_references/nsfc_purple.png) | [![重点研发蓝色科技图片参考风格](assets/readme/previews/reference-zdyf-blue.webp)](templates/image_references/rdp_blue_technology.png) |

[浏览全部 14 套图片参考风格](https://easyslides.scansci.com/?library=image#catalog)

</details>

## 许可与致谢

代码基于 MIT 许可开源，见 [LICENSE](LICENSE)；[第三方模板与图片](./README.en.md#license-and-credits "third-party templates and images require their own permissions")遵循各自许可。社区交流：[LINUX DO](https://linux.do/)

<details>
<summary><strong>致谢项目</strong></summary>

感谢：[ppt-master](https://github.com/hugohe3/ppt-master) · [academic-pptx-skill](https://github.com/Gabberflast/academic-pptx-skill) · [humanize-ppt](https://github.com/LearnPrompt/humanize-ppt) · [guizang-ppt-skill](https://github.com/op7418/guizang-ppt-skill) · [paper-ppt-skill](https://github.com/xiao634zhang/paper-ppt-skill) · [literature-report-ppt-builder](https://github.com/fangyuanopus/literature-report-ppt-builder)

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
