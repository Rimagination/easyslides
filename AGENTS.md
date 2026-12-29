# EasySlides project rules

## Installation-only requests

For “更新 EasySlides” or “update EasySlides”, follow `AGENT_UPDATE.md`.
An existing installation still needs a version check for an update request.

For “安装 EasySlides” or “install this plugin”, follow only
`AGENT_INSTALL.md`. Stop on the installer's one-line result. The presentation
workflow, full doctor, optional tools and development checks are out of scope
until the user asks to create a deck or work on the project.

## Production rules at kickoff (mandatory)

For new or substantially redesigned academic and teaching decks, record the
[production rules at kickoff](references/academic-orchestration.md#production-rules-at-kickoff)
before authoring pages or commissioning visuals. Include the agreed rules in
the initial handoff to any delegated author. Use the same rules for final QA.

## Official template policy (mandatory)

The official academic PPT template set is exactly these eight canonical IDs:

- `academic_general`
- `academic_classic`
- `academic_scqa`
- `defense_leftnav`
- `defense_topnav`
- `literature_minimal`
- `nsfc_defense`
- `thu_speech`

First confirm the production scheme. For new work, offer a scene-aware visual
style recommendation and alternatives unless the user has already chosen.
Recommend `academic_general` for ordinary academic reports; do not bind it
silently. Once it is chosen, confirm the theme color and theme image source
(existing template theme images or a newly generated topic-specific image),
and inspect discipline, presenter, presenter institution and date. Ask only
for unresolved information; respect explicit omissions and user-provided images.
Explicit templates take precedence.
Read `references/default-academic-template.md` for this default's working rules.

Only these eight templates may be selected by default for a new deck or template
reuse task. `nsfc_defense` is official even though its internal QA/package
status may still say `review`; package review status does not change its project
classification. `thu_speech` is the official Tsinghua speech template and is
selected through its five-shell functional-page contract.

All other template directories, distilled variants, source-faithful candidates,
and style packs are development assets. They are not part of the default
template library and require an explicit user request before restoration or use.
Their current archive is documented outside the repository on F drive.

## Naming rule (mandatory)

Template IDs use one consistent lowercase `snake_case` naming rule. Preserve the
canonical IDs exactly; do not invent fuzzy aliases, rename official templates,
or select a development asset because its visual name appears similar.

The machine-readable source of truth is
`templates/template_policy.json`, including `default_native_template_id`.
The package registry and capability registry
must not be interpreted as permission to use a template outside the official
eight-item set. `academic_paper_report` is the former ID of `academic_general`, retained only
for compatibility. The semantic renderer resolves the historical
`templates/layouts/academic_paper_report` and
`templates/development/academic_paper_report` paths in clean clones; local
Windows checkouts may also retain compatibility junctions. New work uses
`templates/layouts/academic_general`.
The former `academic_general` pack is preserved as `academic_classic`.

## Deck-wide pagination (mandatory, all templates and production routes)

Choose one pagination contract per deck: visible/omitted slides, physical or
logical numbering, total, format, fixed textbox, alignment, font family, size,
weight and color. Do not infer these independently for each page. Explicitly
record cover/ending omissions and any intentional contrasting-footer variant.
For ImageGen, send the exact page counter and footer placement alongside the
template reference on every call. For editable reconstruction, remove source
OCR counters and create one native counter from the deck contract. Preserve the
original reference images and document this normalization in visual review.
Run the shared PPTX text-layout validator and inspect rendered footers before
delivery. Inconsistent counters are blocking. Raster-only or unrecognized
counter formats require manual contract review; an automated pass alone does
not establish pagination compliance.

## Body figures

For academic and teaching decks, use the
[image acquisition and review rules](references/image-acquisition.md#research-led-visual-variety).
Review figure-to-content fit and legibility in the final PPTX renders. Check
the full sequence for unnecessary reuse, including nonadjacent pages.
Use the selected template's rules for placement and text grouping.
