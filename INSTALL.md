# EasySlides Installation

## Updating an existing installation

For an update, follow [AGENT_UPDATE.md](AGENT_UPDATE.md) for the original
installation method. For a quick install, download a fresh copy of
[install.mjs](https://easyslides.scansci.com/install.mjs) and run
`node install.mjs update codex` in its folder. Use the original target from
the table below. The npm 1.2.7 CLI only supports installation.

The updater checks npm first. It skips the runtime download when current,
backs up the previous runtime under `~/.easyslides/` before switching versions
and verifies the selected plugin or Skill. User Skills share one runtime.
The native Codex plugin has a separate cache, so run the Codex update for it
even if you already updated a Skill. Start a new chat after `updated` or
`up_to_date`.

## Fast Agent installation

**只安装插件时，仅读取 [AGENT_INSTALL.md](AGENT_INSTALL.md)，按当前宿主执行一次，看到结果即结束。**
The prebuilt npm runtime includes the scripts and official templates. Registration
does not require Python, an Office installation, API credentials or a test deck.

Starting with 1.2.7, run one command with Node.js and npm. Replace the last
argument with `qoder`, `claude`, `agents` or `--skills-dir "<directory>"` when needed.

```sh
npx --yes --ignore-scripts easyslides@latest install codex
```

If npx is unavailable, download [install.mjs](https://raw.githubusercontent.com/Rimagination/easyslides/main/dsh/install.mjs)
into a fresh temporary folder. Run **one** command there. A checkout can use
`node dsh/install.mjs bootstrap codex` directly.

| Host | Standalone command | Result |
| --- | --- | --- |
| Codex | `node install.mjs bootstrap codex` | Native plugin if the CLI supports it, otherwise a user Skill |
| Qoder | `node install.mjs bootstrap qoder` | Skill in `~/.qoder/skills` |
| Claude Code | `node install.mjs bootstrap claude` | Skill in `~/.claude/skills` |
| Shared Agent Skills | `node install.mjs bootstrap agents` | Skill in `~/.agents/skills` |
| Custom | `node install.mjs bootstrap --skills-dir "<directory>"` | Skill in the specified directory |
| DeepSeek Harness | `dsh plugin --profile desktop add easyslides` | DSH plugin |

The installer keeps a physical runtime in `~/.easyslides/agent`. It uses Codex's
own local marketplace commands to register and verify `easyslides@easyslides-npm`.
Skill mode creates one entry pointing at the persistent runtime. It leaves the
other skills available inside that runtime. Repeating an installation reuses
the installed version. This command does not upgrade or overwrite existing
installations. An unknown or disabled entry requires attention.

Stop on `installed` or `already_installed`. Start a new conversation to use the
plugin. Report a failure once with its cause. Do not try a source build or
install system software as a fallback.

### First presentation only

With Python 3.10+ run this from a writable presentation workspace, outside
the plugin. Use the interpreter returned by the command for subsequent scripts.

```sh
python "<runtime>/scripts/setup_runtime.py" --workspace .
```

It checks imports and a small in-memory PPTX round trip, reuses a working
interpreter, or installs the native PPTX subset into a local
`.easyslides-venv` using uv if available or pip. Add `--pdf` for PDF input or
for previews that convert PDF without pdftoppm. This can be added later to the
same environment. New PDF installs use the PyMuPDF 1.x document API to avoid
downloading the layout model runtime. Optional input formats,
remote image SDKs and audio tools are separate. Older packages without this
helper can use the dependency instructions in their own INSTALL.md.
Use `doctor` for production capabilities. A missing renderer can block a
reviewed delivery, and `needs_verification` requires review at production time.
Neither result calls for reinstalling the plugin.

## Qoder native ZIP (alternative)

Use `python scripts/build_qoder_plugin.py` to create
`build/easyslides-qoder-1.2.7.zip`. In Qoder, choose Plugins → Add plugin → Upload
Plugin and select this ZIP. Upload installs to the current device; a public
listing requires submission through Qoder's **My publications** page and review.
See [Qoder setup](references/qoder.md) and
[marketplace submission details](references/qoder-marketplace.md).

## DeepSeek Harness / npm

The published npm package is named **`easyslides`**. Open DeepSeek
Harness → Plugins → Add plugin, choose the npm registry and enter:

```text
easyslides
```

The equivalent CLI command is:

```sh
dsh plugin --profile desktop add easyslides
```

Use `--profile web` for a web profile. Enable the installed bundle when prompted.
An ordinary `npm install easyslides` downloads the package, but DSH's plugin
manager also adds and activates its configuration layer.

The bundle contains the four EasySlides skills, the Python runtime, eight
official native templates, fourteen discipline theme images and fourteen image
reference styles. It preserves the default `academic_general` template and the
production-scheme, theme-color and theme-image questions. It has no install-time
scripts and includes no user projects or source papers.

Requires DSH `>=0.2.2-rc.1 <0.3.0` and Node.js `>=24.9.0`. Making PPTX files
also requires Python 3.10+ and the runtime dependencies; on first use the agent
checks them and can install missing dependencies in a workspace-local virtual
environment. PowerPoint or LibreOffice is required for rendered previews;
image generation requires a supported host tool or configured backend. See
[DSH host details](references/deepseek-harness.md).

### Maintainer: build and try before publishing

```sh
npm install --ignore-scripts
npm test
python -m pytest tests/test_build_plugin_bundle.py tests/test_npm_package.py -q
npm pack --pack-destination build
dsh plugin --profile easyslides-test add ./build/easyslides-1.2.7.tgz
```

`npm pack` rebuilds a privacy-safe `runtime/` using the existing bundle builder;
only `dsh/`, `runtime/` and the standard npm manifest/README/license enter the
tarball. It does not publish. Publishing requires ownership of the npm name and
an authenticated maintainer, and is a separate action. Use the local tarball when
testing changes before publication.

## Installation Levels

### Level 1: Minimal Skill Install

Use this when an agent only needs to understand how EasySlides should be used.

Install or expose:

- `SKILL.md`
- `ARCHITECTURE.md`
- `workflows/`
- selected `references/` documents

Capabilities:

- Route tasks into EasySlides paths.
- Explain the architecture and required project workflow.
- Tell the user which commands should be run.

Limitations:

- Cannot generate PPTX.
- Cannot run QA gates.
- Cannot use templates, scripts, or local assets unless the repo is also
  present.

This level is documentation-only.

### Level 2: Full Local Runtime

For source development or explicitly requested full dependencies, use a
checkout or a complete portable bundle. Regular Agent installs already include
the packaged runtime. For a new source checkout:

```powershell
git clone --depth 1 https://github.com/Rimagination/easyslides.git
cd easyslides
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Verify the local runtime:

```powershell
python scripts/project_manager.py help
python scripts/image_reconstruction_pipeline.py --help
python scripts/easyslides.py doctor --json
```

Capabilities:

- Create local EasySlides projects.
- Import source material.
- Generate editable PPTX through the SVG/DrawingML backend.
- Reuse templates, page recipes, cards, icons, and chart modules.
- Run text, structure, asset, render, and visual QA gates.
- Run slide-image reconstruction projects.

Python 3.10 or newer is required. On macOS/Linux activate the environment with
`source .venv/bin/activate`. On Windows, requirements include the PowerPoint COM
bridge; Microsoft PowerPoint itself must be installed separately. LibreOffice
is the alternative renderer. `doctor` reports unavailable or unverified optional
capabilities explicitly; it does not generate images or consume an image quota.

### Portable Plugin Bundle

Maintainers can build a physical plugin directory without local materials:

```powershell
python scripts/build_plugin_bundle.py --out build/plugin-bundle/easyslides
```

Use a new output directory each time; existing directories are never replaced.
The bundle contains the runtime, four skills, eight native templates, thirteen
image-reference styles, and installation/license documents. It excludes private
source documents, local projects, browser caches, tests, and deck outputs.
Install its `requirements.txt` in a fresh environment and run the commands above
from the bundle root. Building a bundle does not register it in Codex, install
host tools, or publish anything online.

### Level 3: Developer Mode

Use this when editing EasySlides itself.

Start with Full Local Runtime, then run the broader test set relevant to your
change:

```powershell
python -m pip install pytest opencv-python-headless
python -m pytest
```

Useful targeted tests:

```powershell
python -m pytest tests/test_cli_entrypoints.py
python -m pytest tests/test_image_reconstruction_pipeline.py
python -m pytest tests/test_validate_pptx_text_layout.py
python -m pytest tests/test_visual_measure_gate.py
```

Developer mode includes:

- Full repository.
- Tests.
- Local generated examples in `projects/`, `outputs/`, and `tmp/`.
- Template and QA development.

Do not commit private source documents, generated decks, rendered previews, or
real credentials.

## Optional External Tools

### PowerPoint Replay and Recording

Step-by-step replay uses Windows desktop PowerPoint and `pywin32`. Install
FFmpeg for MP4 recording, and have both FFmpeg and FFprobe on PATH for MP4
editing. Original soundtrack presets use SciPy and a local General MIDI DLS
soundbank. See the [replay and recording workflow](workflows/powerpoint-replay.md).

Different workflows need different tools.

### PowerPoint / Office

Useful for:

- Manual inspection.
- COM-based rendering on Windows when LibreOffice is unavailable.
- Final compatibility checks.

### LibreOffice

Useful for:

- Headless PPTX rendering.
- CI-style render checks.

The wrapper is:

```powershell
python scripts/render_pptx_png.py <deck.pptx> --out <project>/reports/rendered_png
```

### Poppler

Useful when rendering via PDF intermediates. Install `pdftoppm` if your render
path depends on it.

### MinerU / PDFFigures2

Useful for scholarly paper ingestion with structured figures and tables.

Setup helper:

```powershell
python scripts/project_manager.py setup-pdf-tools --install
```

Strict paper workflows can use:

```powershell
python scripts/project_manager.py import-sources <project> <paper.pdf> --require-structured-pdf
```

### OCR / Image Backends

Slide-image reconstruction may benefit from OCR and image processing backends.
Keep API keys in environment variables or local `.env`; never commit real
tokens.

The optional annotation-assisted tracing scripts additionally need
`opencv-python-headless` and `vtracer`. These experiment helpers are separate
from the default SVG/DrawingML export and do not replace source-image review.

## Common Workflows

### Create A Normal Deck Project

```powershell
python scripts/project_manager.py init my_presentation --format ppt169
python scripts/project_manager.py import-sources projects/my_presentation <source_files...> --copy
python scripts/project_manager.py validate projects/my_presentation
```

After authoring SVG pages:

```powershell
python scripts/finalize_svg.py projects/my_presentation
python scripts/svg_to_pptx.py projects/my_presentation
```

### Create A Slide Image Reconstruction Project

```powershell
python scripts/project_manager.py init screenshot_case --format ppt169 --kind slide_image_reconstruction
python scripts/image_reconstruction_pipeline.py init projects/screenshot_case_ppt169_<date> slide_001.png --production-scheme <confirmed_scheme> --reconstruction-mode <confirmed_mode>
```

Ask the user first. `confirmed_scheme` is `image_full_rebuild` or
`image_partial_rebuild`; `confirmed_mode` is `full_vector` or
`preserve_complex_images`. Neither choice has an automatic default.

After assembly/export:

```powershell
python scripts/image_reconstruction_pipeline.py qa projects/screenshot_case_ppt169_<date> --pptx projects/screenshot_case_ppt169_<date>/pptx/output.pptx --rendered-dir projects/screenshot_case_ppt169_<date>/reports/rendered_png
```

Use strict pixel acceptance only when required:

```powershell
python scripts/image_reconstruction_pipeline.py qa projects/screenshot_case_ppt169_<date> --mode pixel-strict --pptx projects/screenshot_case_ppt169_<date>/pptx/output.pptx --rendered-dir projects/screenshot_case_ppt169_<date>/reports/rendered_png
```

## Skill Installation Boundary

Run `python scripts/easyslides.py doctor` for environment diagnostics.
`needs_verification` means a capability still needs a real invocation, such as
PowerPoint rendering. Installing `win32com` or an imagegen skill file alone does
not establish that the corresponding application/tool is callable. The host may
explicitly declare native imagegen with `EASYSLIDES_HOST_IMAGEGEN=1`; this declares
a handoff path and does not test generation or report an image quota.

If a platform asks to install "the EasySlides skill", be explicit about what is
being installed:

- Installing only `SKILL.md` installs the routing guide.
- Installing the full repository installs the runtime.
- Real PPTX generation requires the repository runtime or its complete portable bundle.

EasySlides is a project-backed skill. A prebuilt npm runtime contains the
project files needed for PPTX work.

## Environment And Secrets

- Use environment variables or local `.env`.
- Use `.env.example` only as a template.
- Do not commit API keys, tokens, private source documents, generated PPTX
  files, rendered previews, or unpacked Office XML.

## Troubleshooting

If a command cannot import modules:

```powershell
python -m pip install -r requirements.txt
```

If rendering fails:

- Check whether LibreOffice is installed and on `PATH`.
- Use PowerPoint COM on Windows when available.
- Run `python scripts/render_pptx_png.py --help`.

If image reconstruction QA fails:

- Inspect `reports/source_render_diff/source_render_contact.png`.
- Fix Layer A/B/C inventory before hiding issues in the final deck.
- Use `preserve_source_frame` for complex raster illustrations.
- Use masked source assets with transparent padding for closed shapes.

If text layout QA fails:

- Inspect `reports/text_layout_report.json`.
- Shorten text, split slides, or choose a larger slot.
- Do not shrink readable text below the configured floor.
