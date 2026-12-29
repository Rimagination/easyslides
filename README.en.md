<div align="center" id="english">

<img src="assets/logo.png" alt="EasySlides Logo" width="68" height="68">

# EasySlides

[简体中文](./README.md) · **English**

**Turn a paper PDF into an editable PowerPoint presentation for a journal club, thesis defense or grant review.** Keep the original figures, captions and citations so your audience can trace a claim back to the paper.

<p>
  <a href="https://www.npmjs.com/package/easyslides"><img src="https://img.shields.io/npm/v/easyslides?style=flat-square&color=194A37" alt="npm release"></a>
  <a href="https://easyslides.scansci.com/"><img src="https://img.shields.io/badge/Showcase-easyslides.scansci.com-2563EB?style=flat-square" alt="Showcase"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-53616E?style=flat-square" alt="License: MIT"></a>
</p>

[Quick install](#get-started) · [Update](#update) · [Examples](#examples) · [Production paths](#choose-path) · [Templates](#templates) · [Documentation](#docs)

</div>

<a id="get-started"></a>

## Quick install

**Using Codex, Qoder, Claude Code or another agent?** Copy this prompt into your agent.

```text
Install EasySlides for this agent using https://raw.githubusercontent.com/Rimagination/easyslides/main/AGENT_INSTALL.md and stop after reporting the installed version and mode.
```

**Codex users** can also run this command directly in a terminal.

```sh
npx --yes --ignore-scripts easyslides@latest install codex
```

**DeepSeek Harness** users can add `easyslides` in Plugins → Add Plugin → npm and enable it, or run `dsh plugin --profile desktop add easyslides`.

Quick installation uses Node.js and npm to fetch the prebuilt release. No clone is needed. Codex uses its native plugin commands when available and falls back to a user Skill when they are missing. **After `installed` or `already_installed`, start a new chat.** Python and preview tools are checked when you first make slides.

If GitHub is unreachable, [download the small installer ZIP](https://easyslides.scansci.com/EasySlides-agent-install.zip) and ask your agent to follow the enclosed AGENT_INSTALL.md. Installation still requires npm access.

<details>
<summary>Install from the terminal</summary>

Run only the command for your agent.

| Agent | Command |
| --- | --- |
| Codex | `npx --yes --ignore-scripts easyslides@latest install codex` |
| Qoder | `npx --yes --ignore-scripts easyslides@latest install qoder` |
| Claude Code | `npx --yes --ignore-scripts easyslides@latest install claude` |
| Shared Agent Skills | `npx --yes --ignore-scripts easyslides@latest install agents` |

Without npx, download [install.mjs](https://easyslides.scansci.com/install.mjs) and run `node install.mjs bootstrap codex` with Node.js and npm. Substitute your agent for the last argument.

[Agent instructions](AGENT_INSTALL.md) · [Environment and source setup](INSTALL.md)

</details>

<a id="update"></a>

## Update to the latest version

**Already using EasySlides?** Send this prompt to your current agent.

```text
Use https://raw.githubusercontent.com/Rimagination/easyslides/main/AGENT_UPDATE.md to update EasySlides for this agent to the latest version. Keep my projects and settings and report the versions before and after the update.
```

Running `install` again keeps the existing version. For quick installs, the updater skips the package download when already current. Start a new chat after `updated` or `up_to_date`.

<details>
<summary>Update manually or without GitHub access</summary>

- **Quick install** — download the [current installer](https://easyslides.scansci.com/install.mjs) and run `node install.mjs update codex` in the download folder. Substitute `qoder`, `claude` or `agents` for the last argument as needed. The updater backs up the old runtime before switching to the latest stable npm release.
- **DeepSeek Harness** — fully quit Desktop and run `dsh plugin --profile desktop add easyslides@latest` in a terminal. For Web, replace `desktop` with `web`.
- **Source, marketplace or manual install** — follow the [original installation channel](AGENT_UPDATE.md#早期安装) and preserve custom changes.
- **GitHub unavailable** — send the [latest installer ZIP](https://easyslides.scansci.com/EasySlides-agent-install.zip) to your agent and ask it to update EasySlides using the enclosed AGENT_UPDATE.md.

</details>

---

<a id="examples"></a>

## Slide previews

| Native editable slides | Image-first reconstruction |
| :---: | :---: |
| [![Green academic slide comparing two original paper figures with editable text and layout](assets/readme/previews/native-editable.webp)](assets/readme/native-editable.png) | [![Blue proposal slide retaining a complex illustration and rebuilding the title, text and basic structure](assets/readme/previews/image-rebuild.webp)](https://easyslides.scansci.com/?view=detail&work=5) |
| Edit text, layout and graphic objects directly. Compare the original figures side by side. | Set the visual design first, then rebuild selected text and structure as editable objects. |

<details>
<summary>See a native methods slide with editable matrices, equations and branches</summary>

[![Three statistical analysis branches from Duffy 2017](assets/readme/previews/native-method.webp)](assets/readme/native-method.png)

</details>

[Browse the showcase](https://easyslides.scansci.com/) · [Changelog](CHANGELOG.md)

### Try one slide first

Creating a deck requires Python 3.10+ and the [runtime dependencies](INSTALL.md). Use PowerPoint or LibreOffice for rendered previews and MinerU Precision or PDFFigures2 for extracting paper figures. Check whether your material can be processed by a cloud service before using it.

Attach a PDF containing a Figure 2 and ask the agent to create a single slide.

```text
Make one editable PPTX slide from Figure 2. Preserve the original figure and its number,
cite the paper and write the research question and main finding in editable text boxes.
Flag interpretations the figure alone cannot support.
```

Open the `.pptx` and edit the finding. Compare the figure, caption and citation with the PDF. Check whether the slide separates evidence from interpretation.

## Example prompts

```text
# Journal club
Use EasySlides to prepare a 15–20 minute journal club talk from this paper.
Keep the academic_general style, use a deep green theme and arrange the body freely.

# Grant defense
Build an NSFC defense deck from this material using nsfc_defense.
Use the presenter and university listed on the title page.

# Reuse an existing presentation
Extract the structure of my previous deck and use it for an editable talk on this new paper.
```

<a id="choose-path"></a>

## Production paths

Agree on the path, template, color, theme imagery and recording needs before production. Verify a representative slide before applying a new layout to the entire deck. Review the rendered pages before delivery.

| Path | When to use it | Editable elements | Relative cost and time |
| --- | --- | --- | --- |
| Native authoring | Talks and defenses requiring ongoing revision | Text, tables and methods diagrams in template or free layouts | Moderate |
| Image reconstruction | Set the visual design before editing | Rebuild vectors throughout or retain complex images and rebuild text and structure | Higher, plus image generation |
| Reuse an existing PPTX | Follow an institutional style or review colors | Existing template structure and editable elements | Low to moderate, usually faster |

<a id="why-easyslides"></a>

## What the deck contains

- **Evidence.** Extract 300 dpi paper figures with source coordinates, captions and citations using MinerU Precision or PDFFigures2.
- **Native objects.** DrawingML supports editable text, tables, diagrams and charts. Extracted paper figures retain their original appearance.
- **Layouts.** With `academic_general`, use the template grid or preserve its visual style while arranging the body freely. Validate a sample slide first.
- **Figures and branding.** Coordinate palettes and figure dimensions with `easyplot` or `scansci-svg`. Allocate space for two or three figures, set a readable type hierarchy and match institutional logos with ScanSci Logos.
- **Video.** Windows PowerPoint supports element-by-element replay or a live MP4 recording with speed controls, local instrumental music and styled watermarks. See [replay instructions](workflows/powerpoint-replay.md).

<a id="docs"></a>

## Documentation and limits

[Installation](INSTALL.md) · [Default template](references/default-academic-template.md) · [Figure extraction](references/scientific-figure-extraction.md) · [Image reconstruction](workflows/slide-image-to-editable-pptx.md) · [Recording](workflows/powerpoint-replay.md) · [All workflows](workflows/index.md) · [Architecture](ARCHITECTURE.md) · [DeepSeek Harness](references/deepseek-harness.md) · [Changelog](CHANGELOG.md)

- Research requires network access through the host. Image generation uses ImageGen. The companion plotting skills are optional. Recording requires Windows PowerPoint and FFmpeg.
- Ask a human or vision-capable model to inspect the rendered slides when the authoring model cannot see them. Automated layout checks cannot establish scientific validity.
- Existing presentations support template extraction and reuse. Automatic improvement focuses on checks and color adjustments. Projects are managed locally by default. Cloud tools process data under their respective service terms.

<a id="templates"></a>

## Templates and visual design

### Default academic template

`academic_general` can select layouts for evidence synthesis, method matrices, figure comparisons, bar and dot plots or native tables. Choose from 14 sets of discipline-specific theme images for cover pages, agendas, headers and closing slides, generate a custom image or supply your own.

<p align="center">
  <a href="assets/readme/discipline-themes.jpg"><img src="assets/readme/previews/discipline-themes.webp" width="640" alt="Preview 14 discipline themes, click to enlarge"></a>
</p>

<a id="choose-color"></a>

**Theme colors.** Specify a color name, HEX value or university brand palette. The examples below are independent of discipline. [View all swatches](templates/layouts/academic_general/assets/theme_palette_preview.png).

| Academic blue · History | Purple · Literature | Deep green · Agriculture | Technology blue · Engineering |
| :---: | :---: | :---: | :---: |
| [![Academic blue](assets/readme/previews/theme-academic-blue.webp)](assets/readme/theme-academic-blue.jpg) | [![Tsinghua purple](assets/readme/previews/theme-academic-purple.webp)](assets/readme/theme-academic-purple.jpg) | [![Deep green](assets/readme/previews/theme-academic-green.webp)](assets/readme/theme-academic-green.jpg) | [![Technology blue](assets/readme/previews/theme-technology-blue.webp)](assets/readme/theme-technology-blue.jpg) |

<a id="choose-template"></a>

### Eight official native templates

| `academic_general`<br>Default | `academic_classic`<br>Classic | `academic_scqa`<br>SCQA | `literature_minimal`<br>Literature review |
| :---: | :---: | :---: | :---: |
| [![academic_general](assets/readme/previews/template-academic-general.webp)](site/assets/slides/work-09/slide-09.jpg) | [![academic_classic](assets/readme/previews/template-academic-classic.webp)](assets/readme/template-academic-classic.png) | [![academic_scqa](assets/readme/previews/template-academic-scqa.webp)](assets/readme/template-academic-scqa.png) | [![literature_minimal](assets/readme/previews/template-literature-minimal.webp)](site/assets/slides/work-01/slide-08.jpg) |

| `defense_leftnav`<br>Side navigation | `defense_topnav`<br>Top navigation | `nsfc_defense`<br>NSFC defense | `thu_speech`<br>Tsinghua talk |
| :---: | :---: | :---: | :---: |
| [![defense_leftnav](assets/readme/previews/template-defense-leftnav.webp)](site/assets/slides/work-02/slide-08.jpg) | [![defense_topnav](assets/readme/previews/template-defense-topnav.webp)](site/assets/slides/work-03/slide-08.jpg) | [![nsfc_defense](assets/readme/previews/template-nsfc-defense.webp)](site/assets/slides/work-04/slide-05.jpg) | [![thu_speech](assets/readme/previews/template-thu-speech.webp)](site/assets/slides/work-05/slide-08.jpg) |

<details>
<summary>Preview image references or use your own slide deck or reference image</summary>

| NSFC green (`nsfc_green`) | NSFC purple (`nsfc_purple`) | R&D blue (`zdyf_blue`) |
| :---: | :---: | :---: |
| [![NSFC green](assets/readme/previews/reference-nsfc-green.webp)](templates/image_references/nsfc_green.png) | [![NSFC purple](assets/readme/previews/reference-nsfc-purple.webp)](templates/image_references/nsfc_purple.png) | [![Blue research program](assets/readme/previews/reference-zdyf-blue.webp)](templates/image_references/rdp_blue_technology.png) |

[Browse all 14 image styles](https://easyslides.scansci.com/?library=image#catalog)

</details>

## License and credits

Code is released under the [MIT License](LICENSE). Third-party templates and images require their own permissions. Community discussion is available on [LINUX DO](https://linux.do/).

<details>
<summary>Acknowledgements</summary>

[ppt-master](https://github.com/hugohe3/ppt-master) · [academic-pptx-skill](https://github.com/Gabberflast/academic-pptx-skill) · [humanize-ppt](https://github.com/LearnPrompt/humanize-ppt) · [guizang-ppt-skill](https://github.com/op7418/guizang-ppt-skill) · [paper-ppt-skill](https://github.com/xiao634zhang/paper-ppt-skill) · [literature-report-ppt-builder](https://github.com/fangyuanopus/literature-report-ppt-builder)

</details>

## About the author

<p align="center">
  <a href="https://raw.githubusercontent.com/Rimagination/easygee/main/assets/readme/author-card.webp"><img src="https://raw.githubusercontent.com/Rimagination/easygee/main/assets/readme/author-card.webp" width="800" alt="Contact card for 川柏同学 with GitHub handle Rimagination and a WeChat QR code. Open the full-size image."></a>
</p>

## Star History

<p align="center">
  <a href="https://www.star-history.com/?repos=Rimagination%2Feasyslides&amp;type=date&amp;legend=top-left">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=Rimagination%2Feasyslides&amp;type=date&amp;legend=top-left&amp;theme=dark">
      <img src="https://api.star-history.com/svg?repos=Rimagination%2Feasyslides&amp;type=date&amp;legend=top-left&amp;theme=light" width="720" alt="GitHub star history for Rimagination/easyslides">
    </picture>
  </a>
</p>

[Open the interactive Star History chart](https://www.star-history.com/?repos=Rimagination%2Feasyslides&type=date&legend=top-left)
