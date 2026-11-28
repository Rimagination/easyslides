# Optional Companion Visual Skills

EasySlides is self-contained and never requires external skills. When optional
ecosystem skills such as `easyplot` (quantitative statistical plots) or
`scansci-svg` (scientific mechanism and apparatus schematics) are installed on
the host, `scripts/companion_skills.py` provides a deterministic discovery,
routing, 1:1 slide-slot sizing, and pre-embed SVG audit contract.

## Zero-Dependency Detection and Graceful Degradation

Probe optional companion skills (`easyslides.companion_skills.v1`) without
failing when they are absent:

```bash
python scripts/easyslides.py companion detect --json
```

`scripts/easyslides_doctor.py` also exposes the same informational record under
`checks.companion_skills` without adding warnings or blockers when companion
skills are not installed.

Discovery follows a deterministic order for each skill (`easyplot`, `scansci-svg`):

1. Explicit environment override (`EASYSLIDES_EASYPLOT_SKILL`, `EASYSLIDES_SCANSCI_SVG_SKILL`; must resolve to a `SKILL.md` file or directory containing `SKILL.md`)
2. Sibling repository directory (`<repo_parent>/<skill>/SKILL.md`)
3. `$CODEX_HOME/skills/<skill>/SKILL.md`, or `~/.codex/skills/<skill>/SKILL.md` when `CODEX_HOME` is unset
4. `~/.agents/skills/<skill>/SKILL.md`
5. `~/.skills-manager/skills/<skill>/SKILL.md`

For a host with a custom installation directory that the shell does not inherit,
pass the skill paths through the environment overrides in step 1.

If a skill is absent, routing degrades cleanly to `easyslides_native` (native
DrawingML compositions, `templates/charts/`, and preserved source figures).

## Visual Asset Routing and Schematic Labeling

```bash
python scripts/easyslides.py companion route <asset_kind> [--has-original-figure] [--scenario-profile <id>] --json
```

`--scenario-profile` is recorded as contextual passthrough metadata on the
routing payload; asset routing is governed by `has_original_figure`,
`asset_kind`, and detected companion availability. Both snake_case (`data_chart`)
and kebab-case (`data-chart`) names are accepted.

| Condition / `asset_kind` | Route (when installed) | Fallback / Guard |
| --- | --- | --- |
| `has_original_figure=true` | `preserve_original_figure` (`owner: easyslides`) | Always preserve primary empirical source figures; never redraw or overwrite them. |
| `data_chart`, `statistical_plot`, `analytical_curve`, `spatial_map` | `easyplot` | Degrades to `easyslides_native` when `easyplot` is absent. |
| `scientific_illustration`, `apparatus_schematic`, `mechanism_diagram`, `selective_rebuild` | `scansci-svg` | Degrades to `easyslides_native`; sets `require_schematic_label: true` so schematics are explicitly marked (e.g. "Mechanism schematic" / "机理示意"). |
| `conceptual_diagram`, `conceptual_curve_without_data`, `humanities_synthesis` | `scansci-svg` | Degrades to `easyslides_native`; sets `require_schematic_label: true` and `non_empirical_schematic: true` so conceptual/humanities theory visuals carry an explicit non-empirical caption (e.g. "Conceptual schematic, non-empirical" / "概念示意，非实测分布") instead of being mistaken for measured data. |
| `textual_flow`, `conceptual_matrix`, `scqa_argument` | `easyslides_native` | `restraint_enforced: true`. Keep purely textual, tabular, and SCQA argument layouts in native editable typography and tables rather than stacking decorative icon cards. |

## 1:1 Slide-Slot Projection Handoff

External plots and illustrations shrink into unreadable labels (7–11 pt) when
generated at print-paper defaults and then scaled into a 16:9 slide slot. Build
a handoff payload (`easyslides.companion_handoff.v1`) before invoking a
companion skill:

```bash
python scripts/easyslides.py companion handoff academic_general \
  --slot-width 640 --slot-height 400 --asset-kind data_chart --json
```

The command accepts any official template short name (`academic_general`,
`academic_classic`, `academic_scqa`, `defense_leftnav`, `defense_topnav`,
`literature_minimal`, `nsfc_defense`, `thu_speech`), registered aliases in
`templates/layouts/aliases.json` (such as `academic_paper_report` → `academic_general`),
or a template directory path. Note that `scripts/easyslides.py` executes
delegated commands with the repository root as working directory, so pass
absolute paths (or repository-relative paths) for custom directories and SVGs.

`handoff` reads semantic tokens (`primary`, `accent`, `text`, `background`,
`surface`, `border`) via `theme_tokens.py` and computes 1:1 physical sizing at
`96 px/in` (`width_in`, `height_in`, `width_mm`, `height_mm`, `aspect_ratio`) so
1 pt in the figure matches 1 pt on the projected slide.
For a deck with a named palette or custom colors, pass the same `--palette` and
repeat the same `--theme-token ROLE=#RRGGBB` overrides used for the deck build.

Default projection contract (`easyslides.companion_handoff.v1`):

- `recommended_dpi: 300`: crisp projection without 600 DPI downsize bloat.
- `min_tick_font_pt: 12.0`, `min_label_font_pt: 14.0`, `min_svg_text_px: 16.0`
  (authoring target: aim for `>= 16 px` in source SVGs so secondary labels stay
  comfortably above the `14 px` / `12 px` audit thresholds after layout fitting).
- `recommended_viewbox`: `"0 0 <slot_w> <slot_h>"`.
- `font_fallback_chain`: `["Microsoft YaHei", "DejaVu Sans", "Arial"]` to avoid
  missing CJK/Latin glyphs and chemical or math super/subscripts.
- `frameless_canvas: true`, `require_source_caption: true`,
  `slide_lightweight_output: true`, `forbid_tool_names_in_visible_copy: true`.

## SVG Pre-Embed Audit: Inline DrawingML vs. 300 DPI PNG

Audit companion SVGs (`easyslides.companion_svg_audit.v1`) at their actual slide
placement size before embedding (pass an absolute or repository-relative path):

```bash
python scripts/easyslides.py companion check-svg /abs/path/to/figure.svg \
  --slot-width 640 --slot-height 400 --json
```

SVGs containing `<!ENTITY` declarations or internal-subset `<!DOCTYPE ...[`
markup are rejected before XML parsing to prevent entity-expansion attacks,
while standard external-only W3C SVG DOCTYPE prologs (such as Matplotlib's
`<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" ...>`) are supported cleanly.

| Audit result | `recommended_embed_mode` | Action |
| --- | --- | --- |
| Clean SVG primitives (`<path>`, `<rect>`, `<circle>`, `<line>`, `<text>`, 2-stop gradients) | `inline_drawingml` | Embed inline through EasySlides' SVG-to-DrawingML pipeline for native editable text and shapes; keep the `.svg` source file. |
| Contains `<filter>`, `<mask>`, `<foreignObject>`, `rgba()`, `<marker>` (simple arrows simplify to DrawingML line-ends; custom markers drop), `<style>`, `<use>`, `<clipPath>`, `<pattern>`, `<textPath>`, `<animate>`, or multi-stop `<linearGradient>`/`<radialGradient>` | `rasterize_300dpi_png` | Export a 300 DPI PNG at 1:1 slot physical size for slide embedding and retain the `.svg` source file beside it for future edits. |
| The native exporter has no converter for a visual element (`unsupported_visuals` lists the paths). | `rasterize_300dpi_png` | Use a PNG or simplify the reported elements and rerun the audit for native editing. |

When `--slot-width` or `--slot-height` is provided, `check-svg` resolves the
canvas scale from `viewBox` or absolute root `width`/`height` (`px`, `pt`, `in`,
`cm`, `mm`, `pc`) and accumulates `<g transform="scale/matrix">` factors. It
reads both `font-size` and CSS `font:` shorthand (such as Matplotlib's
`style="font: 8.6px 'Arial'"`) across visible `<text>` and nested `<tspan>` runs:

- Missing/relative root dimensions (e.g. `width="100%"` with no `viewBox`) when
  a slot size is given → blocking (`COMPANION-SVG-SCALE-UNKNOWN`).
- `< 12.0 px` (`blocking_effective_px`) → blocking (`COMPANION-SVG-FONT-BLOCKING`, non-zero exit).
- `< 14.0 px` (`min_effective_px`) → warning (`COMPANION-SVG-FONT-WARNING`).
- Stylesheet-defined font sizing or scaling, or nested SVG viewports → warning
  (`COMPANION-SVG-FONT-REVIEW-REQUIRED`). Check text legibility at its actual slide size.
- Zero measurable `<text>` elements (e.g. text converted to `<path>`) → warning (`COMPANION-SVG-NO-MEASURABLE-TEXT`).

## Visible Copy Hygiene

Do not expose internal production tool names (`scansci-svg`, `easyplot`,
`easyslides`, `matplotlib`, `ggplot2`, `python-pptx`) in visible slide copy,
figure captions, or embedded SVG labels unless the deck itself is about that
tool. `companion check-svg` flags unintended leaks in embedded SVGs via
`COMPANION-SVG-TOOL-NAME-LEAK` (with `--allow-tool` for decks genuinely about
those tools).
