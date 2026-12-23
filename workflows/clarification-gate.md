---
description: Blocking user-choice intake before EasySlides presentation execution.
---

# Clarification Gate Workflow

Run this workflow before selecting a presentation route or starting visual
execution. It applies to new decks, paper-to-PPT work, template filling,
PPTX beautification, PPTX distillation, and native enhancement.

## Default: adaptive conversational interview

For new content, use [story preflight](story-preflight.md) and add
`--story --density` to initialization. Skip new-content questions for
[targeted edits](targeted-edit.md).

Use native popup questions in the current conversation. Do not open the browser
or send the user to a form unless they explicitly ask. Follow the conversation
protocol in `skills/easyslides-clarify/SKILL.md`; a catalog supplies possible
questions, not a mandatory questionnaire. Inspect available materials first.

For academic work, also read `references/academic-orchestration.md`: it defines
the evidence-aware brief, conditional research/file questions and handoffs into
existing source maps and deck plans. Resolve those contextual requirements even
when `clarify next` reports `ready_for_summary`; that status covers only the
option catalog. Storytelling is shared planning, independent of visual templates.
Record the [production rules at kickoff](../references/academic-orchestration.md#production-rules-at-kickoff)
in that same brief for academic and teaching decks. Pass them with the task
before a delegated author starts producing pages or visuals.

For new presentations on a host that supports PowerPoint capture, include
`--offer-recording` with `clarify init`. After the main PPT decisions, use
`clarify next` to ask the recording question on its own and state the actual
capture mode. Resolve it before producing slides and reuse explicit choices.
Follow [the video workflow](powerpoint-replay.md) for mode selection and for
the follow-up after the raw MP4 is saved.

Maintain a compact brief: purpose/outcome, audience, sources and supplementation
permission, duration/page budget, production scheme, applicable reconstruction
mode, reference template and protected content/regions. Ask only unresolved,
consequential questions, normally one per turn. If the request is complete,
skip the interview. Once the route is clear, select the matching catalog and
carry explicit facts through `--known-json`.

Examples of follow-up reasoning:

- “做一个论文汇报” → ask who will listen and what the report is for if unknown;
  inspect the supplied paper before asking which evidence matters.
- “给跨专业组员讲，10 分钟” → prioritize explanation and a short narrative;
  ask whether the priority is understanding the method or evaluating its value.
  Do not ask again for audience/duration or invent a precise slide count.
- “所有图都要，但只有五分钟” → explain the conflict and ask whether to put
  secondary figures in backup slides or extend the talk; do not silently drop them.
- “整页重建，保留复杂配图，12 页，严格参考这张图” → skip route/mode/count/template
  questions; only resolve missing source materials or research permission.
- “只改备注，页面别动” → preserve visible slides; no generation-method question.

Use `clarify next <request.json>` to prepare one unresolved catalog question for
the native popup. It never records an answer or opens a browser. The agent
adapts wording and adds contextual follow-ups; a validated catalog alone cannot
establish that the actual brief is complete. Save a faithful free-text answer
as a known fact instead of forcing an unrelated option ID.

Present sample images and editable renders inline or as attachments by default.
Ask for feedback with the same native question tool. Sample-direction acceptance
does not replace final QA. HTML comparison pages are opt-in auxiliary artifacts.

## Mandatory production-scheme choice

For every new or regenerated PPT, if the user has not explicitly selected a
production scheme for the same task, the assistant MUST ask the following
question and wait for the user's answer before outlining slides, writing a deck
plan, calling imagegen, reconstructing SVGs, or generating PPTX.

> 你希望采用哪种方案制作这份 PPT？
> 1. **原生可编辑 PPT（推荐）**：直接制作，方便修改文字、图表和布局。Token 消耗：中；耗时：中。
> 2. **先生图，再转为可编辑 PPT**：先确定整页图片效果，再重建文字和结构；配图处理方式需进一步选择。Token 消耗：高；耗时：长。生图用量另计。

These are the two normal intake choices. Explicit partial-image reconstruction
remains `image_partial_rebuild` with a scoped mode choice; do not add a third
initial option to every new-deck interview.

No automatic default. A recommendation or preselected UI option is not user
consent. Silence, urgency, complete source materials, or a familiar template
must not bypass this question. A generic request for an editable PPT or imagegen
alone does not distinguish the schemes (imagegen alone is not a scheme choice).
Do not infer a choice from source file type, a reference screenshot, or a
preference used in another task.

An explicit route request such as “按原来的原生可编辑路线”, “把整页图片重建为
可编辑 PPT”, or “保留原图，只重建我圈出的元素” already supplies the choice.
Do not repeat this question for subsequent edits, previews, or exports in the
same task. Pure review, thumbnail export, narration-only changes, and template
asset distillation do not create a new deck and do not trigger this choice.

Once answered, echo the selected scheme and retain it as `production_scheme`
in the task's confirmed decisions (`direct_editable`, `image_full_rebuild`, or
`image_partial_rebuild`). If `clarification_request.json` is used, store it in
`decisions` and carry it through `--known-json` when opening later route-specific
clarification rounds. Record only explicit user choices. The CLI inserts the
scheme question, adds the reconstruction-mode question for an image route, and
rejects a confirmed request without these decisions. The build and image-init
entry points check the recorded choices before creating outputs.

## Scene-aware style choice

For new and paper decks, offer a scenario-matched `visual_style` recommendation
and previews after confirming the production scheme. Respect explicit templates
and references; user-supplied references also require a `reference_usage`
decision. Existing requests without `style_intake` keep their legacy behavior.

## Native default, color and identity

After a native choice, recommend `academic_general` as the default when
appropriate; use it after the user confirms the style. Older requests without
`style_intake` retain the prior automatic default. Explicit templates take precedence;
raw PPTX template-fill and existing-slide edits keep their selected source.

Ask color next (academic blue, purple, dark green, technology blue or custom
hex), skipping known choices or explicit delegation. Reuse the saved palette
example instead of regenerating samples.
Choose the theme-image source after color: use template theme images, or
generate a dedicated topic image. Call the 14 discipline assets “主题图”.
Record `theme_image_source` (`template_assets` / `generate_new`); disclose
generation time and usage. An explicit user image skips the question and uses
`user_provided` with `theme_image_path`. Reuse one image across page crops;
do not substitute template assets for an unfulfilled custom-image request.

Inspect discipline, presenter, presenter school and date from messages and
materials. `presentation_identity`
is an inspection task with no popup payload. Only unresolved/conflicting facts
are put to the user, in one compact follow-up where possible. Respect omissions.
Never use paper authors' affiliations as presenter identity. Match the existing
discipline assets and supplied or reviewed ScanSci emblem. Read
`references/default-academic-template.md` before native planning.

Sequence: production choice → native default → color → theme-image choice →
applicable body layout choice → source-located identity and material inspection
plus necessary follow-ups → evidence and production.
Read-only inspection may happen before questions. Do not repeat intake on edits
or reopen an approved task because a default changed.

## Native body layout choice

For a new presentation on the native editable route with `academic_general`,
ask once when the user has yet to specify how closely the body should follow
the template. Describe the two visible outcomes in the native popup.

> **你希望正文多大程度沿用模板？**
> 1. **按模板现有版式排**。从模板已有的图文、对照和流程版式里选，适合有固定格式要求的汇报。
> 2. **保留模板风格，正文自由排**。沿用封面、页眉、配色、字号和页码，正文可按内容重排，例如放大主图或把多幅示意并列。

Record `body_layout_mode` as `template_layouts` or `free_body`. When the
conversation already establishes the choice, seed it through `--known-json`
and proceed. If the user needs a visual explanation, show existing examples
when available. Preserve the decision in `academic_brief` for academic plans
or at the top level of other deck plans. Include it in the initial authoring
handoff and use the [free body contract](../references/scientific-composition.md#free-body-layout)
when the user chooses that scope. The other templates and existing approved
tasks keep their applicable intake and layout rules.

## Mandatory reconstruction-mode choice

After image reconstruction is selected, MUST ask which treatment to use and
wait for the user's answer before reconstruction when it is unspecified:

> 配图希望怎样重建？
> 1. **全图矢量重建**：配图和结构重建为可编辑矢量，细节可能有差异。Token 消耗：高至很高；耗时：长至很长。
> 2. **保留复杂配图**：复杂配图保留原图，文字与简单结构重建，通常更接近原图。Token 消耗：中；耗时：中。

Neither mode is an automatic default. “可编辑”, “整页重建”, and “快点做”
do not select a reconstruction mode. Reuse an explicit choice only in the same
task; record `reconstruction_mode` as `full_vector` or `preserve_complex_images`.
For partial reconstruction, apply this choice only within the selected regions;
untouched source areas stay unchanged. Ask once for a deck unless page exceptions
are requested. This choice may share the initial clarification round.

In both modes all text within the reconstruction scope MUST become native PPT
text boxes. Preserve one source line in one text box; use text runs for mixed
color, bold, or fonts, never separate boxes merely because OCR split the line.
Separate genuinely independent labels or table cells even on the same baseline.
Merge OCR fragments in reading order and check baseline, spacing, cell boundaries,
and alignment. Do not convert text to outlines or leave duplicated raster text.
Full-vector mode cannot silently fall back to raster images or an embedded bitmap
inside SVG. Explain fidelity limits and ask approval for any raster exception.

## Mandatory cost and time disclosure

MUST show both Token 消耗 and 耗时 levels alongside every option in both
choice rounds, before the user chooses. The sample levels are relative planning
estimates, not measured token counts, fixed prices, or delivery-time promises.
State this caveat briefly in the question. Adjust levels for page count, source
availability, region count, illustration complexity, reuse and revision rounds.
The second-round levels describe reconstruction work within the selected scope;
do not add qualitative levels as if they were numeric costs. If source images
still need generation, disclose that additional stage separately. Image-generation
usage/charges are not equivalent to text-token usage; do not invent conversion
rates or exact counts. Urgency never bypasses choice or this disclosure.

## What else must be clarified

Ask only when the user's wording leaves multiple reasonable choices that affect
the result:

- purpose, audience, occasion, or presentation duration;
- source-of-truth material and content scope;
- preserve versus restructure page order and visible wording;
- page budget, canvas format, or template fidelity;
- editable-first versus visual-fidelity-first treatment;
- whether text, images, or page structure may be changed.

Do not block on harmless implementation details. Record those as assumptions.

## Question format

Prefer one question per round; use at most three for independent issues. For
decisions, provide two to four choices, a recommendation and their impact;
for missing facts or source files, allow a direct free-text answer. Use
the route-specific catalog in `scripts/clarification_gate.py`.

Good question:

> 这份 PPT 是否允许重排页面？
> 1. 保留页数、顺序和可见文字
> 2. 允许重排但不改变事实（推荐）
> 3. 允许重新组织内容

Bad question:

> 请再详细描述一下你想要什么。

## Blocking and confirmation

The user may answer with option numbers, ids, a combination of choices, or
`按推荐`. Echo the resulting decision summary before execution. A missing,
conflicting, or unanswered blocking choice keeps the workflow at
`needs_confirmation`.

An explicit answer confirms that choice. Echo it and continue without asking
the user to confirm the echo. On “继续”, recover the persisted choices and last
valid artifacts, then execute the next incomplete stage. Ask again only for a
new result-affecting decision or an actual conflict. Dependency checks, font
measurement, filename selection and ordinary local QA are implementation work.

Do not create or modify final slide files while the gate is unresolved. The
state is stored in `<project>/clarification_request.json` and can be checked:

```powershell
python scripts/easyslides.py clarify validate <project>/clarification_request.json
python scripts/easyslides.py clarify require <project>/clarification_request.json
```

`confirm_ui.py` may package the confirmed decisions into a local review page;
it does not replace the chat clarification step.
