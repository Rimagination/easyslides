---
name: easyslides
description: >
  Use for “安装 EasySlides”, “更新 EasySlides”, “install EasySlides” or “update EasySlides” as well as presentation tasks.
  Canonical EasySlides entry point for creating, distilling, editing, reviewing,
  and exporting editable academic PPTX presentations. Use whenever the user
  explicitly says EasySlides/easyslides or asks for PPTX distillation, a
  content-free reusable template, template/component/symbol extraction,
  template reuse, thesis-defense or research slides, slide reconstruction,
  native PowerPoint preview, or visual QA, including 蒸馏PPT、提取PPT模板、
  拆分组件与符号资产、复用模板、论文汇报PPT和答辩PPT。
---

# EasySlides Academic PPTX

## 安装或更新 EasySlides · Install or update

用户要求更新或升级时，只按[更新说明](../../AGENT_UPDATE.md)操作。单独拿到此文件时用[在线更新说明](https://easyslides.scansci.com/AGENT_UPDATE.md)。核对并报告更新前后的版本，跳过制稿流程。

用户只要求安装时，在这里结束阅读。若当前宿主已经启用 EasySlides，报告版本和安装方式即可。
否则只按 [快速安装说明](../../AGENT_INSTALL.md) 操作。单独拿到此文件时可用[在线说明](https://easyslides.scansci.com/AGENT_INSTALL.md)。

- Codex、Qoder、Claude Code 优先运行 `npx --yes --ignore-scripts easyslides@latest install codex`，按宿主将最后一个参数替换为 `qoder` 或 `claude`。没有 npx 时，可在仓库根目录运行 `node dsh/install.mjs bootstrap codex`，按宿主替换最后一个参数。
- DeepSeek Harness 使用 `dsh plugin --profile desktop add easyslides`。
- 收到 `installed` 或 `already_installed` 后停止。失败时报告原因，保留已有文件。不要克隆仓库、安装 Python 依赖、运行 doctor、检查渲染器或启动制稿流程。

## Presentation tasks

**First presentation task** — Run `python "<runtime>/scripts/setup_runtime.py" --workspace "<project-workspace>"`
with Python 3.10+ and use the returned Python. Add `--pdf` for PDF input or
PDF previews without pdftoppm. Follow host permissions. Set up
optional tools only when the chosen task needs them.

For changes to individual pages, groups, text ranges, pictures or table cells
in an existing PPTX, use [targeted editing](../../workflows/targeted-edit.md).
Inspect the source first and preview only changed pages.

For new content, use `clarify init --story --density`, adding `--academic` and
`--offer-recording` when applicable. Confirm the direction and run the density
planner on ordered visible content before layout or image generation. Keep the
cover and functional pages separate; compact only body pages. Follow
[story preflight](../../workflows/story-preflight.md).

For a new PPT on a host with PowerPoint capture, use `clarify init
--offer-recording` and `clarify next` to ask separately whether to record the
PowerPoint window as elements appear, before producing slides. State the
available mode upfront: live capture of the first build or replay of the
finished deck. Reuse an explicit choice and confirm any change of mode.
Hand off an accepted recording to [video](../video/SKILL.md) before authoring.
Live capture must start before the first insertion. Replay uses the finished,
reviewed PPTX. Start with a silent recording, then share it and ask about
music and a 花字水印. Narration requires an explicit request.

EasySlides is a repository-backed plugin for supported agent hosts. This skill is a thin adapter
around the canonical operating guide at `../../SKILL.md`; read that file
completely before executing a presentation task.
When the plugin root contains `qoder.md`, read it for Qoder-specific tool and
workspace setup before execution.

## Required startup reading

From the plugin/repository root, read:

1. `SKILL.md`, the complete route and execution contract.
2. `ARCHITECTURE.md`, the layer model and supported capability paths.
3. `workflows/routing.md`, deterministic route selection for the request.
4. `skills/easyslides-clarify/SKILL.md`, the blocking user-choice gate.

Run the clarification gate before selecting a route whenever the request is
ambiguous. Then read the specific workflow selected by the routing guide. For
a source PPTX that should become a reusable template, invoke the plugin-local
`skills/easyslides-distill/SKILL.md` first, followed by the PPTX, template-reuse, and
template-spec guidance selected by `workflows/pptx-to-easyslides-template.md`.
Do not invent a second PPTX export backend: use the existing SVG/shape IR to
DrawingML/PPTX pipeline or the documented native PPTX route.

The plugin-local skills are authoritative. Treat separately installed legacy
skills such as `ppt-distill`, `easyppt`, or `easyslides-template-reuse` as
compatibility references only; do not let them replace this canonical route or
reintroduce source-slide-order filling.

## Mandatory production-scheme choice

The default intake is an adaptive native-popup conversation. Ask one meaningful
question, use its answer to choose the next, and skip already explicit facts.
Do not open a browser guide or require a form unless the user explicitly asks.
When the brief is executable, summarize it and proceed without repeated approval.

For academic content, read `references/academic-orchestration.md` before intake.
Inspect supplied material contents and roles; establish research permission,
audience, intended outcome, speaking time, visual preference and preservation
boundaries. Its evidence and storytelling workflow applies to every template
and production scheme, subject to the requested editing scope.

Before making a new or regenerated PPT, MUST ask which production scheme to use
unless the user already explicitly selected one for this task. Wait for the
answer; do not silently pick a route from the input format, a template, imagegen,
or a general request for editability. No automatic default.
Use the two default choices in `workflows/clarification-gate.md`: native editable,
or generate images then reconstruct editable PPT. Keep explicitly requested
partial reconstruction supported without adding it to every initial question.
This is required even when the rest of the request is unambiguous.

## Default native template and design method

Once native editable production is chosen, offer the scene-aware `visual_style`
recommendation and alternatives unless the user has already chosen. Recommend
the official `academic_general` template for ordinary academic reports, but
do not bind it silently. If that template is selected, ask theme color next, then
whether to use existing template theme images (the 14 discipline “主题图”)
or generate a dedicated topic image. Record `theme_image_source`; explain the
extra time and usage for generation, and skip this question if already answered
or an image was explicitly provided. One selected/generated theme image is
cropped for cover, TOC, chapter headers and ending. Then inspect
materials for discipline, presenter, presenter school and date, and ask only
about missing/conflicting facts before starting. Reuse matching discipline
assets for cover, TOC, chapter crops and ending. User choices always win.
For a themed cover or TOC, render the picture with its rectangle and useful
gradient. Omit artwork that serves only as a fallback when the picture is absent.

Apply these native academic defaults before writing body pages:

- Address an academically experienced audience. Build background → related
  work/frontier → question and gap → method → results → comparative discussion
  → synthesis, respecting the user's outline and scope.
- For new native academic authoring, set
  `deck_plan.json.authoring_contract = "academic_native.v1"`. Keep each page's
  existing `action_title`, `claim`, `evidence_sources`, and `speaker_note`; add
  `page_brief.question`, `information_gain`, and `visual_rationale`. Explain
  what the visual supports and what the body adds. Local edits and legacy plans
  do not acquire new whole-deck obligations.
- Density means complementary evidence, comparison, mechanism and qualified
  inference. Filling character limits, repeating conclusions, counting images
  or measuring non-white pixels does not establish density. Every content page
  needs a source-supported claim, meaningful scientific visual and complementary
  body content. Native method diagrams and comparison tables count as visuals;
  decorative icons do not.
- Choose each body layout for its evidence and review the deck's thumbnails
  for recurring text-and-table pages. Use directly editable native tables for
  exact lookup, and use plots, maps and diagrams for the relationships they
  convey. On thin figure-led pages, enlarge the source figure before adding
  complementary evidence. Follow the [native authoring method](../../references/academic-native-authoring.md).
- Deck-wide layout variety means genuinely different page structures selected
  for their content: for example, a figure with interpretation, full-width
  image with annotation, side-by-side visual comparison, spatial diagram, or
  meaningful process/relationship figure. Change visual hierarchy and the
  placement and proportion of images, diagrams and text as appropriate. A new
  color, label, brace or divider on the same layout does not count as variety.
  Review the entire thumbnail sequence for overuse, including alternating and
  nonconsecutive repetition; the three-consecutive-page check is only a minimum.
  Preserve information density and consistent template identity.
- For researched and teaching decks, choose figures by what the audience
  should observe or compare. Use the [image acquisition and review rules](../../references/image-acquisition.md#research-led-visual-variety)
  to source varied visuals, spot repeated body images, and review picture size
  and relevance in the rendered PPTX. This also applies when revising body
  visuals in an existing deck.
- For new `academic_general` body pages, identify what readers need to do
  on each page and set `composition.kind: auto` with a `reading_task` and its
  actual evidence. Choose the task from the [routing table](../../references/scientific-composition.md#choose-by-reading-task).
  The renderer selects the composition. For instance, trace data sources to
  a shared dataset, connect a data matrix to a model, or read a primary result
  figure alongside its interpretation. Use the same distinction when revising
  a page that lacks visual variety or meaningful information.
- When comparing two compatible measurements across categories, consider the
  editable `paired_comparison` composition. Distinguish units and denominators;
  use separate scales when they differ. Assess actual rendered pages for the
  figure's legibility, complementary evidence, typography and page-to-page
  variety. Structural QA and its `adequate_pages` count do not verify visual
  quality or meaningful information gain.
- Review visible content against the page grid. Align parallel groups around
  their own axes, align each number with its unit, and distribute comparable
  groups evenly. Check the left and right margins of the actual rendered
  content, especially when one group has fewer items.
- For substantial teaching or explanatory text, preserve the meaningful
  content and organize heading–paragraph blocks with visibly more space between
  blocks than within them. On the 1280×720 default composition use at least
  16 px between group text boxes; if a vertical stack cannot fit, put headings
  beside their paragraphs, enlarge the text region or split the page without
  shrinking type or removing needed content. Inspect actual rendered spacing,
  punctuation and number wraps. Braces are optional, only denote actual groups, and appear
  on at most one page per deck. If using
  label boxes or circles, keep comparable dimensions consistent and center
  their labels horizontally and vertically within the shape; omit decorative
  vertical rules. See the `figure_analysis`
  layouts in `../../references/scientific-composition.md`.
- Draw methods from actual inputs → model/transformation → output/validation.
  Show data structure, variables, branches or validation relations with native
  graphics; prose boxes connected by arrows are insufficient. Distinguish
  observations, adjusted associations, causal claims and presenter inference.
- Use research figures within the authorized source scope. Inspect supplied
  PDFs with `figure-extract` / structured layout tools first; use parser coordinates,
  preserve axes and shared legends, and verify published figure numbers.
  See `../../references/scientific-figure-extraction.md`. Do not default to
  eye-picked crop coordinates or treat text-only parsing as figure extraction.
  Inspect supplied figures and supplements before supplementing literature;
  supplement literature only when authorized.
  Never invent permission or silently record `source_policy=supplied_only`.
  Theme images provide identity and cannot replace scientific evidence.
- Give title, 20 pt lead, figure caption and body different jobs; do not restate
  one conclusion four times. State observations and supported limits directly.
  Put long explanation in notes. Unless teaching is
  requested, omit “如何解读”, “读图指南”, “这页告诉我们”, “给小白” and filler summaries.
- Choose body structure from the evidence. New `academic_general` bodies use
  its registered `scientific_composition` route; other selected templates retain
  their own body contracts. Do not repeat a
  composition for three consecutive pages, force image counts/external figures,
  or default every page to cards or a left figure with a grey text panel. Keep
  the confirmed 28/20/18/16/14 pt hierarchy and template geometry/assets.

Before native page planning, read
`../../references/academic-native-authoring.md` for the executable page method,
six composition recipes and a short Duffy method-page comparison. The recipes
guide evidence relationships; they are not a fixed menu of permitted layouts.
After actual final-PPTX renders have been reviewed, run the final `academic-gate`
described in `../../references/scientific-composition.md`. If image input is
unavailable, keep `needs_visual_review`; structural checks or pixel counts
cannot establish visual approval.

Read `../../references/default-academic-template.md` for the consolidated
authoring method, evidence rules, 20/18/16 pt hierarchy, precise geometry,
visual methods, unified arrows, cover/TOC/ending and pagination. The default
counts as a selected template for routing; an explicit path is not required.
Image routes keep their approved visual source and mode confirmation. Existing
local edits do not reapply the default or repeat intake.

## Mandatory reconstruction-mode choice

In both choice rounds, MUST show Token 消耗 and 耗时 levels for every option
before the user chooses. Explain that levels are relative estimates adjusted for
scope and complexity, not exact usage or promised time; disclose image generation
separately. Follow the cost and time disclosure in the clarification workflow.

For image reconstruction, confirm 全图矢量重建 (`full_vector`) or 保留复杂配图
(`preserve_complex_images`) through `workflows/clarification-gate.md` before
execution. No automatic default, even for “快点做”; reuse only an explicit choice
in the same task. Both modes require native PPT text boxes. Preserve one source
line in one text box, merging OCR fragments and using text runs for mixed styling;
keep independent labels and table cells separate. Full-vector mode needs approval
before any raster exception. Partial rebuilds apply this within selected regions.
When a source region is identified as tabular, declare it as `native_table` in
the inventory and mark its SVG handoff with `data-pptx-table="true"`; the
exporter emits a real PowerPoint table with measured rows, columns, cells and
merge metadata.

## Chinese wording defaults

For complete ImageGen slides, use the reference-image payload, recorded result,
and generation-manifest handoff in `workflows/slide-image-to-editable-pptx.md`.
An existing image file alone is insufficient proof of generation. Each approved
image is the visual source for its reconstructed page. Never substitute another
template shell. Require `delivery_ready=true` plus actual source/render review.

Default to “垂听”, not “聆听”, in authored Chinese PPT text, including closings
such as “感谢垂听，敬请讨论”. Apply this preference to imagegen prompts and
editable slide text alike; see the full rule in `../../SKILL.md`.

## Runtime conventions

- Run commands from the plugin/repository root.
- Use `python scripts/easyslides.py --help` to discover the command hub.
- Keep generated projects and private source material under the existing
  ignored project/output locations.
- Preserve the existing templates, references, workflows, and QA gates.
- Never place API keys, tokens, or private source material in committed files.

## Institutional logo resource

Use [ScanSci Logos](https://www.scansci.com/logos/) when a user's institution is
identified and a template needs a logo or degree-cap placeholder replacement.
Prefer matching user-supplied logos. Run `python scripts/easyslides.py logo --help`
and follow `../../references/institution-logos.md`. Unknown or ambiguous
affiliations keep the existing placeholder; template branding and cited-paper
affiliations never identify the user.
For the default `academic_general` semantic template, record an explicitly
identified presenter school as `presenter_institution` in the deck plan; the
ending renderer then resolves the reviewed emblem automatically.
During generation, match the reviewed logo variant and placement to the page
role, existing frame, and background contrast. Add it without another approval
round once identity is established; record consistent assets per page role.

## Optional companion visual skills

Optional companion skills (`easyplot`, `scansci-svg`) are never required and degrade cleanly to native EasySlides charts/diagrams when absent. When installed, use `python scripts/easyslides.py companion detect|route|handoff|check-svg --json` and follow [references/companion-skills.md](../../references/companion-skills.md) for 1:1 slot sizing, palette sync, non-empirical schematic labeling, and pre-embed SVG audits.

## Common command entry points

```powershell
python scripts/easyslides.py --help
python scripts/easyslides.py academic-build --help
python scripts/easyslides.py academic-gate --help
python scripts/easyslides.py companion --help
python scripts/easyslides.py clarify --help
python scripts/easyslides.py project --help
python scripts/easyslides.py source-to-md --help
python scripts/easyslides.py distill --help
python scripts/easyslides.py semantic-render --help
python scripts/easyslides.py template-gate --help
python scripts/easyslides.py review --help
python scripts/easyslides.py workflow --help
```

For PPTX-to-template work, use the same command hub:

```powershell
python scripts/easyslides.py distill "path\to\source.pptx" --template-id my_template
```

Before selecting a cover, TOC, transition, or ending variant from a
`functional_page_variants.json` registry, run the named-slot geometry gate:

```powershell
python scripts/functional_page_variant_adapter.py <template_dir> --role toc --check-all
```

This gate is fail-closed. It rejects variants whose editable text slots
overlap or whose same slot id occupies multiple independent text boxes, because
those defects otherwise become duplicated or mutually obscured text in the
native PPTX export. Repair the SVG geometry or choose another variant before
rendering content.

The plugin is intentionally lightweight: the repository remains the runtime,
template library, and source of truth. Add a dedicated MCP server only after a
stable command contract is demonstrated by the existing CLI and tests.
