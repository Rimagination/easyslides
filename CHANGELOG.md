# Changelog

## 1.2.7 — 2026-12-29

- 增加 npm 安装命令，支持 Codex、Qoder、Claude Code 和通用 Agent Skills。DeepSeek Harness 继续使用内置插件管理器。
- 安装时直接使用预打包的脚本和模板，识别已启用的插件，保留同名用户文件。安装完成后只输出一行结果。
- 首次制作时复用可用的 Python 环境，缺少依赖时使用工作区虚拟环境。PDF 支持按需启用。

## 1.2.6 — 2026-12-23

- 修复复用带备注幻灯片时的 PPTX 重名部件和备注关联问题（#12）。
- 新稿按场景推荐并确认原生模板或图片风格；用户可选择其他模板或自带参考。
- 增加叙事和信息密度预检，封面与功能页独立保留，正文按页数和时间安排。
- 支持对已有 PPTX 的页面、文本、图片、组和表格单元格进行定点编辑与增量预览。
- 蒸馏时另建可审阅的可复用模板草稿，保留源模板证据与固定元素；增加竞赛图片风格参考。
- 改进原生文字间距、文字版式检查及 Windows 命令行 UTF-8 输出。

## 1.2.5 — 2026-11-30

- 新增单进程一键构建命令 `easyslides.py academic-build`（支持 `--check-only`），一次串联计划契约、执行锁、全量批量校验与原子渲染、讲者备注同步、原生 DrawingML PPTX 导出与版式门禁。
- 语义模板渲染 `semantic-render` 新增 `--check-all` 干跑与临时目录原子落盘，一次性报告全部页面的槽位与像素级超限指标，失败时不污染已有 `svg_output/`。
- `render_pptx_png.py` 与 PowerPoint 渲染脚本新增 `--slides` 增量渲染指定页与 `--contact-sheet` 缩略图总览拼接；`academic-gate` 自动发现默认渲染回执与视觉评审报告；`clarify amend` 支持确认后安全补充/修订字段并记录审计轨迹。
- `svg_to_pptx.py` 新增 `academic_general` 防绕过护栏与 `--strict-academic-template`，检测并拦截绕过语义渲染器手写圆角卡片堆砌与过小字号正文的偏航稿；在 `SKILL.md` 置顶官方原生态学术流水线并将卡片库明确标注为显式启用项，同时补充 1280×720 精确容量速查表。
- 开工阶段增加信息密度规划说明，并精简改版 `README.md` 结构与版面展示。

## 1.2.4 — 2026-11-29

- 新建原生 `academic_general` 演示文稿时，可选择按模板现有版式排，或保留模板风格并自由编排正文。已有明确偏好时跳过询问，正文示意图可保留为 PowerPoint 原生对象。
- 开工时先约定模板范围、图件来源、投影可读性和页码。采用新布局或新画法时，先验证一张代表性正文页，成稿按同一套规则检查。
- 学术横幅封面的主标题和副标题作为一个整体居中，保留模板规定的字号层级。
- 图文页增加清晰的段落分组。两图和三图对照页按图注和说明的实际高度分配空间。
- 调研型课件先按观察目的选图，检查投影可读性与跨页复用。重复引用同一图片文件时提示复核。
- 优先保留材料中的科学原图。可选伴生技能按图件类型接手统计绘图或机制插图，并检查 SVG 对投影和原生导出的适配。
- 修复原生 PPTX 的讲者备注母版兼容性，减少图形与文字版式检查的误报，并提示成稿里出现的制作工具名。
- 新建原生演示文稿可选择附上 PowerPoint 成稿回放。支持实时录制的制作方式也可从空白页开始录制。

## 1.2.3 — 2026-11-18

- 默认原生学术模板按每页阅读任务与实际证据选版式。可复用数据汇合、矩阵与模型、流程、主图配解读和原图对照。
- 数量比较支持同量尺条形图、排序点图、配对点图和独立量尺。论文宽图可在上方展开，其他原图可与解读并排。精确查值用原生表格。
- 汇合页沿各分支和页面中轴排齐数字与单位。封面和目录填入主题图后移除备用装饰，目录保留右缘白色渐变。

## 1.2.2 — 2026-11-16

### Native academic authoring

- Make expert-level page arguments, complementary scientific evidence and
  source permissions explicit in the default skill and DSH bootstrap.
- Add registered native scientific body compositions, inherited slot contracts,
  no-shrink text frames and unified block arrows; keep captions and table columns
  aligned and author-year citations together.
- Extract research figures with MinerU Precision / configured PDFFigures2,
  reuse machine layout coordinates, retain source/provenance and never treat
  text-only parsing as successful figure extraction.
- Check actual exported text-frame centres and require genuine final-render
  review. A host without image input reports `needs_visual_review`.
- Lower single-line `academic_general` cover titles while preserving two-line
  placement; keep native textboxes and template previews synchronized. Refresh
  README theme examples and identify this default template's recent enhancements
  separately from the other native templates.
- Resolve historical template paths without machine-local junctions and keep
  registry layout counts and compiled-IR availability accurate.

- Add a Qoder Plugin manifest, host guide and privacy-safe ZIP builder using the
  shared runtime. Include marketplace listing copy and separate local upload
  from public submission and platform review.
- Add a DeepSeek Harness bundle with the npm name `easyslides`, native skill
  registration, shared runtime and existing academic defaults. Stage releases
  through the privacy-safe bundle builder and an npm file allowlist; package
  installation has no lifecycle hooks. Local packing does not publish to npm.

## 1.2.1 - 2026-10-12

### 机构 Logo 与智能搭配

- 接入 [ScanSci Logos](https://www.scansci.com/logos/)，新增 `logo` 命令：按已确认的机构名称或官方域名获取标识，保存透明图片及来源记录。
- Agent 在明确识别用户机构后主动添加 Logo，按页面角色、槽位比例和背景对比度选择校徽、横版标识、竖版标识或字标，并保持同类页面一致。
- 优先使用用户提供的机构标识；未知或歧义机构、资源缺失及网络失败保留占位。用户指定的标识版本保持精确，Agent 自选版本缺失时最多尝试一次默认标识。

### 原生表格与文档

- 保留 PowerPoint 原生表格编辑和对齐，修复表格列宽读取。
- README 增加 PPT 预览、生态与交通示例，并改进可复制的制作提示。

## 1.2.0 - 2026-09-12

### 学术需求与制作流程

- 默认通过对话中的原生弹窗逐步澄清需求；网页引导保留为用户主动选择的辅助入口。
- 新增 `clarify init --academic`：记录汇报目标、听众、时长、风格和内容边界，按材料来源追加调研范围或文件检查。支持自由文本及答案来源记录。
- 未完成的学术需求阻止计划校验；计划中的 `academic_brief` 必须与已确认决策一致。旧项目与局部编辑保留原有入口。
- 学术叙事编排覆盖不同模板与制作路线，保留用户大纲及已确认图片页；README 提供三条路线的一句话案例。

### 重建与质量检查

- 完整图片生成增加参考图、来源与结果记录，支持跨批次选页复用；交付检查绑定实际产物，避免用旧输出冒充新结果。
- 加强文字行完整性、页码一致性、对齐与重建范围检查，改进官方模板的文字布局及组件选择。
- 强化论文材料与原图交接、内容密度和学术证据检查。
- 修复 PPTX 绝对幻灯片路径的对齐检查兼容性；发布模板按仓库 LF 换行约定重新编译。

### 能力边界

- 联网资料搜集依赖宿主工具，EasySlides 未内置 Deep Research 引擎；完整图片生成仍依赖可用的 ImageGen。
- 学术门禁检查记录完整性，科学结论、材料理解和图片保真仍需内容审查与实际渲染验证。

### 延续修复

- 修复 `literature_minimal` 目录页、章节页的可选 Logo：未提供时移除整个框组，提供时绑定框内图片；补充原生 PPTX 导出与编辑保存测试（[#1](https://github.com/Rimagination/easyslides/issues/1)）。
- 修复组内文字槽位与作者、日期等行内槽位的填充，保留外框、字体和固定标签。
- Both renderers now bind grouped image slots without replacing their frames. Raw templates still require placeholder filling before export; `*_svg.pptx` is the image-reference copy, while the primary `.pptx` contains editable shapes.

## 1.1.0 - 2026-09-10

### 面向用户

- 制作前选择：直接生成可编辑 PPT、AI 生图后整页重建、AI 生图后局部重建。选项同时说明相对 Token 消耗和耗时。
- 重建前选择：全图矢量重建或保留复杂配图。重建范围内的文字使用原生文本框，同一逻辑行保持完整。
- 展厅区分 7 种原生模板与 13 种图片参考样式；按需加载选中的整套缩略图。
- 以用户确认的 imagegen 原图为预览及批注依据，局部重建保留未选区域。

### 修正

- 补全打包所需的模板策略、索引和图片参考库；排除本地材料、缓存和案例输出。
- 加强制作方案确认、文字覆盖、原生可编辑性和局部范围验收；旧 OCR 碎片需按原图核对为完整文字行。
- 修复配色传递、图片资产绑定、文献模板能力声明及环境诊断中的误报。

### 升级与限制

- 旧图片重建项目中，含 Layer C 文字的页面需补充 `source_text_lines` 后再运行生产 QA，详见 [重建工作流](workflows/slide-image-to-editable-pptx.md)。
- 新的页面生图依赖宿主提供可调用的 Codex `imagegen`；仅安装技能不能证明工具可用。已有确认图片可以直接进入重建。
- 已在 Windows PowerPoint 验证代表性页面的渲染与编辑保存。跨平台渲染、字体替换及 Codex 内置批注新提交仍需对应环境验证；不承诺逐像素一致。
- Token、生图额度等精确统计不可获取时会明确说明，不用账户总百分比推算单次消耗。

### English Summary

Three user-selected production methods, two explicit reconstruction modes, seven native templates, thirteen image-reference styles, source-line text validation, and portable plugin packaging. Existing reconstruction projects must add source-reviewed `source_text_lines` before production QA. AI generation remains host-dependent; visual fidelity and font portability have documented limits.
