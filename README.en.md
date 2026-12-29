<div align="center" id="english">

# <img src="assets/logo.png" width="38" alt="EasySlides logo"> EasySlides

**EasySlides is a plugin for AI agents that turns research papers and notes into editable PowerPoint slides while preserving original figures and citations.**

[Start](#get-started) · [Update](#update) · [Example](#examples) · [More uses](#advanced) · [Templates](#templates) · [中文](./README.md)

</div>

<a id="get-started"></a>

## Quick start

**Install** — send this prompt to your agent.

```text
Install EasySlides for this agent using
https://easyslides.scansci.com/AGENT_INSTALL.md
```

<a id="use"></a>

**Use** — open a new chat, attach a paper PDF and send this message.

```text
Use EasySlides to turn this paper into
an editable 15-minute journal club PPTX
with the original figures and citations.
```

<a id="update"></a>

**Update** — use this prompt if you already have an older version.

```text
Update EasySlides, preserve my projects
and settings, and report the old and new
versions using the instructions at
https://easyslides.scansci.com/AGENT_UPDATE.md
```

<details>
<summary>Requirements, terminal commands and alternative downloads</summary>

Quick installation requires Node.js and npm. Look for `installed` or `already_installed`. Repeating installation keeps the current version. An update returns `updated` or `up_to_date`. Start a new chat after installation or an update. Your agent checks Python when you first create slides.

In DeepSeek Harness, you can also add `easyslides` via Plugins → Add plugin → npm and enable it. For Git, marketplace or manual installs, [update through the original channel](AGENT_UPDATE.md#早期安装).

Send the [latest installer ZIP](https://easyslides.scansci.com/EasySlides-agent-install.zip) to your agent and ask it to follow AGENT_INSTALL.md or AGENT_UPDATE.md. GitHub also hosts the [installation](https://raw.githubusercontent.com/Rimagination/easyslides/main/AGENT_INSTALL.md) and [update](https://raw.githubusercontent.com/Rimagination/easyslides/main/AGENT_UPDATE.md) instructions. Downloading a release requires npm access.

- **Install** with `npx --yes --ignore-scripts easyslides@latest install codex`. Without npx, download [install.mjs](https://easyslides.scansci.com/install.mjs) and run `node install.mjs bootstrap codex`.
- **Update a quick install** with a fresh [installer](https://easyslides.scansci.com/install.mjs). Run `node install.mjs update codex` in its folder. It backs up the old runtime before switching and skips the download when current.
- **Other agents** can use `qoder`, `claude` or `agents` in place of `codex`. For DeepSeek Harness, fully quit Desktop and run `dsh plugin --profile desktop add easyslides@latest`. Replace `desktop` with `web` for a Web profile.

[Installation and environment guide](INSTALL.md)

</details>

<a id="examples"></a>
<a id="why-easyslides"></a>

## Example deck

[Biodiversity and Productivity](https://easyslides.scansci.com/assets/decks/biodiversity-productivity-2017-native.pptx) is a 16-slide journal club talk in Chinese. Slide 4 compares two original figures. You can edit the title and captions in PowerPoint while the figures remain images.

<p align="center">
  <a href="site/assets/slides/work-09/slide-04.jpg"><img src="site/assets/slides/work-09/slide-04.jpg" width="680" alt="Slide 4 compares the raw observations and model results with their captions, sample sizes and source"></a>
</p>

[Download the PPTX](https://easyslides.scansci.com/assets/decks/biodiversity-productivity-2017-native.pptx) · [Methods slide](site/assets/slides/work-09/slide-06.jpg) · [Results slide](site/assets/slides/work-09/slide-08.jpg) · [Gallery](https://easyslides.scansci.com/)

<a id="advanced"></a>

## More ways to use EasySlides

For a thesis, try “Use EasySlides to make a 20-minute defense talk highlighting my methods and original contributions.” Continue editing in the same chat or attach the deck in a new one.

### Adapt a talk for a different audience

```text
Turn our journal club slides into
an eight-minute interdisciplinary talk.
Open with a practical problem, focus on
two findings and move the statistical
model details to backup slides.
```

For a strict slide limit, add “Keep the main talk to eight slides, excluding references and backup slides.” For a pitch, attach the scoring rubric to guide the order of the talk. [Pacing and density](workflows/story-preflight.md#先排必显内容) · [Competition pitches](workflows/creative-competition.md)

<a id="edit"></a>

### Make only the requested changes

```text
On slide 2, set the June value for
Estuary Station to 94.8. Change the
“Valid records” label to dark green.
Keep everything else and save a copy.
```

Target native text, table cells and images. If text is embedded in an image, mark the area to [rebuild](#rebuild). [Targeted edits](workflows/targeted-edit.md)

<a id="reuse"></a>

### Reuse your lab’s template

Attach the old PPTX and the new material together.

```text
Use the cover, agenda and body layouts
from our previous lab talk for this new
paper. Keep the palette, headers and logo.
Remove the old names and content.
```

[Extract a reusable template](workflows/pptx-to-easyslides-template.md) · [Fill a template with new material](workflows/template-fill-pptx.md)

### Prepare a grant defense

```text
Use EasySlides to turn this proposal
into a ten-minute grant defense with
the nsfc_defense template and our
university’s navy blue. Match each
question to a study and a way to test it.
```

For a planning discussion, add “List the slides with titles, evidence and speaking time, then wait for me to approve the outline.” [Other templates](#templates)

<a id="choose-path"></a>
<a id="rebuild"></a>

### Keep the artwork and edit the labels

Choose **native editable slides** for text, tables and shapes you expect to revise. To settle the visual design first, supply a reference image or ask an image-capable agent to generate it. Rebuild the full slide or just the parts you want to edit.

```text
Make a methods slide from this diagram.
Keep the central apparatus illustration.
Make the title, step labels and arrows
editable in PowerPoint.
```

Both slides show the first study in a proposal on social learning and hearing. The native version lays out the experiment with editable objects. The reconstruction keeps the illustration. Select either image to download the deck.

| Native PowerPoint objects | Rebuilt from images |
| :---: | :---: |
| [<img src="site/assets/slides/work-04/slide-07.jpg" width="380" alt="Native slide 7 presents the first study using text and a diagram">](https://easyslides.scansci.com/assets/decks/nih-r01-social-learning-nsfc-defense.pptx) | [<img src="site/assets/slides/work-06/slide-06.jpg" width="380" alt="Slide 6 uses an illustration to explain the same study">](https://easyslides.scansci.com/assets/decks/nih-social-learning-image-rebuild-editable.pptx) |

Reconstruction typically takes more time and model usage. Budget separately for image generation. [Reconstruction options](workflows/slide-image-to-editable-pptx.md)

### Record a step-by-step PowerPoint replay

```text
Replay slide 3 in PowerPoint. Reveal
the title, images and labels in order
with two seconds between steps.
Record the result as an MP4.
```

Replay requires desktop PowerPoint on Windows with `pywin32`. Recording also needs FFmpeg. [Recording, speed and watermarks](workflows/powerpoint-replay.md)

<details>
<summary>Turn a recording into a short, signed video</summary>

Ask the [video skill](skills/video/SKILL.md) to “Double the playback speed, put my name in the lower right corner and save a new video.” The following commands preview slide 3, record it and then add speed and a credit. The replay runs on a copy. Repeat `--slide` for multiple slides or omit it for the whole deck.

```powershell
python scripts/easyslides.py powerpoint-demo talk.pptx --slide 3
python scripts/easyslides.py powerpoint-demo talk.pptx --slide 3 --delay 2 --record replay.mp4
python scripts/easyslides.py replay-video edit replay.mp4 --out final.mp4 --speed 2 --music legato --watermark "Presentation by @Name" --watermark-style flourish
```

</details>

<a id="templates"></a>
<a id="choose-template"></a>

## Templates and colors

Native presentations use [`academic_general`](references/default-academic-template.md) by default. To switch templates, mention its ID in your prompt. No separate download is needed.

| Occasion | Native templates |
| --- | --- |
| Journal club or research talk | `academic_general` adapts to the evidence by default. `academic_classic` gives a traditional layout. |
| Paper review or a problem-led talk | `literature_minimal` for a concise review. `academic_scqa` for situation, complication, question and answer. |
| Thesis defense | `defense_leftnav` for a sidebar. `defense_topnav` for navigation across the top. |
| Grant defense or formal lecture | `nsfc_defense` for a grant defense. `thu_speech` for a Tsinghua-style academic talk. |

<details>
<summary>Preview all eight native templates</summary>

| `academic_general`<br>Default | `academic_classic`<br>Classic |
| :---: | :---: |
| [![academic_general](assets/readme/previews/template-academic-general.webp)](site/assets/slides/work-09/slide-09.jpg) | [![academic_classic](assets/readme/previews/template-academic-classic.webp)](assets/readme/template-academic-classic.png) |

| `academic_scqa`<br>SCQA | `literature_minimal`<br>Literature review |
| :---: | :---: |
| [![academic_scqa](assets/readme/previews/template-academic-scqa.webp)](assets/readme/template-academic-scqa.png) | [![literature_minimal](assets/readme/previews/template-literature-minimal.webp)](site/assets/slides/work-01/slide-08.jpg) |

| `defense_leftnav`<br>Side navigation | `defense_topnav`<br>Top navigation |
| :---: | :---: |
| [![defense_leftnav](assets/readme/previews/template-defense-leftnav.webp)](site/assets/slides/work-02/slide-08.jpg) | [![defense_topnav](assets/readme/previews/template-defense-topnav.webp)](site/assets/slides/work-03/slide-08.jpg) |

| `nsfc_defense`<br>NSFC defense | `thu_speech`<br>Tsinghua talk |
| :---: | :---: |
| [![nsfc_defense](assets/readme/previews/template-nsfc-defense.webp)](site/assets/slides/work-04/slide-05.jpg) | [![thu_speech](assets/readme/previews/template-thu-speech.webp)](site/assets/slides/work-05/slide-08.jpg) |

</details>

<a id="choose-color"></a>

**Choose the color and imagery separately.** Try “Use `#0046A5` and my laboratory photo on the cover.” The default template also includes 14 discipline images. Creating new images requires an agent with image generation.

<details>
<summary>See four palettes and 14 discipline images</summary>

| Academic blue · History | Purple · Literature |
| :---: | :---: |
| [![Academic blue](assets/readme/previews/theme-academic-blue.webp)](assets/readme/theme-academic-blue.jpg) | [![Tsinghua purple](assets/readme/previews/theme-academic-purple.webp)](assets/readme/theme-academic-purple.jpg) |

| Deep green · Agriculture | Technology blue · Engineering |
| :---: | :---: |
| [![Deep green](assets/readme/previews/theme-academic-green.webp)](assets/readme/theme-academic-green.jpg) | [![Technology blue](assets/readme/previews/theme-technology-blue.webp)](assets/readme/theme-technology-blue.jpg) |

[See all color swatches](templates/layouts/academic_general/assets/theme_palette_preview.png)

<p align="center">
  <a href="assets/readme/discipline-themes.jpg"><img src="assets/readme/previews/discipline-themes.webp" width="640" alt="Preview 14 discipline themes, click to enlarge"></a>
</p>

</details>

<details>
<summary>Explore 14 reference styles for image-based slides</summary>

| Reference style | Open the preview |
| --- | --- |
| NSFC green<br>`nsfc_green` | [<img alt="NSFC green" src="assets/readme/previews/reference-nsfc-green.webp" width="218">](templates/image_references/nsfc_green.png) |
| NSFC purple<br>`nsfc_purple` | [<img alt="NSFC purple" src="assets/readme/previews/reference-nsfc-purple.webp" width="218">](templates/image_references/nsfc_purple.png) |
| Research program blue<br>`zdyf_blue` | [<img alt="Blue research program" src="assets/readme/previews/reference-zdyf-blue.webp" width="218">](templates/image_references/rdp_blue_technology.png) |

[Browse all 14 image styles](https://easyslides.scansci.com/?library=image#catalog)

</details>

<a id="docs"></a>

## Requirements and documentation

| Task | Requirements |
| --- | --- |
| Install or update | Node.js and npm. [Install](AGENT_INSTALL.md) · [Update](AGENT_UPDATE.md) · [DeepSeek Harness](references/deepseek-harness.md) |
| Create an editable PPTX | Python 3.10+ and [runtime dependencies](INSTALL.md), checked on first use. |
| Extract figures from a PDF | MinerU Precision or PDFFigures2. You can also attach the images and captions. [Figure extraction](references/scientific-figure-extraction.md) |
| Render a deck for review | PowerPoint or LibreOffice. [Visual review](workflows/visual-review.md) |

Check which cloud services you can use before uploading unpublished work. Layout checks cannot verify scientific findings or data.

[Full guide](https://easyslides.scansci.com/guide.html) · [Workflows](workflows/index.md) · [Architecture](ARCHITECTURE.md) · [npm](https://www.npmjs.com/package/easyslides) · [Changelog](CHANGELOG.md)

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
