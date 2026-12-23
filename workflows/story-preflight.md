# 开工前敲定主线，生成前核对版式

新稿的原生和图片路线共用一次访谈。旧稿[定点修改](targeted-edit.md)、已批准图片的忠实重建和纯模板蒸馏直接按各自流程执行。插件处理新内容时带上 `--story --density`，旧脚本和已确认项目保留原有行为。

## 访谈与方案

1. 先读材料和用户已经给出的决定。先确认制作路径；未指定风格时按场景推荐并让用户选择，普通学术汇报可推荐 `academic_general`。选择该模板后遵守其主题和身份信息要求。把已知信息放入 `--known-json` 指定的文件。
2. 每次只问一个会影响结果的问题。新稿先问听众散场时应该记住什么，研究任务已有 `academic_goal` 时直接复用。接着针对材料中最弱的一环追问。例如“评委若认为效果来自样本差异，你手里有没有同条件对照？”没有证据就收窄断言或明确待验证。
3. 在 `story_direction` 这一步，给用户讲清推荐的开场、论证顺序、关键画面、取舍和结尾。只有用户选择或明确授权后才能记录方向。忠实沿用原稿或论文顺序时跳过主线改写。[创意竞赛](creative-competition.md)改问评分重点、可以展示的证据，并给两个有实质区别的开场和画面供选择。
4. 汇总已确认方案后再起草计划。保留同目录的 `clarification_request.json`，完整复制 `decisions` 至计划的 `academic_brief`，非学术项目可用 `decisions`。若方向发生实质变化，重新确认受影响的决定并更新计划。

```powershell
python scripts/easyslides.py clarify init --route new_deck --story --density --academic --out project/clarification_request.json
python scripts/easyslides.py clarify next project/clarification_request.json
python scripts/easyslides.py clarify require project/clarification_request.json
python scripts/easyslides.py story project/deck_plan.json
```

按[访谈技能](../skills/easyslides-clarify/SKILL.md)用 `clarify answer` 记录每次回复，直到没有待确认问题。论文转汇报用 `paper_deck`，非学术创意路演去掉 `--academic`。

## 先排必显内容

先检查材料和已给出的信息。用同一次访谈记录现场讲述、独立阅读或兼用（`delivery_mode` 为 live、reading 或 hybrid）、扣除问答和演示的净时长 `talk_timing`、含封面和结束页的 `page_budget`、必显内容和禁改项 `content_boundaries`、密度偏好 `density_preference`。阅读稿跳过时长问题。把“5 分钟含 1 分钟问答”记为 `4分钟` 并在摘要保留原话。遇到不明确的时间分配再确认。固定页数 `5`、上限 `<=5` 和范围 `3-5` 是硬约束，旧的 short、standard、deep 为建议，`source_adaptive` 随材料安排。auto、visual、balanced、dense 是偏好，均允许逐页变化。

由助手将必须上屏的内容整理成有序的 `content_units`。一个论点、数值、图、方法步骤或表各占一项。不要把整组图表记成一句话。与用户核对关键点和证据边界，无需用户填写 JSON。方向确认前可以先用暂定顺序试排，以下为最小输入示例。

```json
{
  "decisions": {"page_budget":"最多3页","delivery_mode":"live","talk_timing":"90秒","density_preference":"auto"},
  "content_units": [
    {"id":"title","role":"cover","text":"火星制氧","seconds":6},
    {"id":"rate","kind":"metric","text":"峰值制氧速率","anchors":["12 克/小时","峰值制氧速率"],"keep_with_next":true,"seconds":15},
    {"id":"scope","text":"峰值时氧气纯度","anchors":["峰值时氧气纯度","≥98%"],"seconds":10}
  ]
}
```

```powershell
python scripts/easyslides.py density project/inventory.json
python scripts/easyslides.py story project/deck_plan.json
python scripts/easyslides.py density project/deck_plan.json --pptx project/deck.pptx
```

1. 首次输入不含 `slides`。先为已有的封面、目录、章节、结束页等功能页各列一项，填写和幻灯片一致的 `role`。封面用 `cover`，通过该项的 `anchors` 核对标题、副标题与署名。功能页独占整页，计入总页数和用时，密度为 null。保留封面主视觉和留白，问题、数据和证据从正文开始。没有这些页时无需补齐。
2. 只对正文按 `suggested` 选择分组和密度。相同 `topic` 尽量相邻同页。`keep_with_next` 让证据和限定语同页，`standalone` 用于确需独占的正文。遇到页数冲突时说明最接近的可行方案，调整页数或重新组织证据前取得同意。时间紧张先压缩讲解，合页本身不会节约讲述时间。
3. 把完整决定和同一份 `content_units` 放入计划，逐页填写 `unit_ids`，每项按顺序分配一次。重复强调的标题或术语可以再出现。原生稿的必显文字放入 `slot_payload` 或 `composition`，图片稿写入各页 `on_screen` 并复制到对应提示词。每项 `anchors` 是需要逐字核对的短语，默认取 text。图表用可见图注、单位和关键读数，人工核对原图身份和数据关系。备注不能替代必显文字。
4. 全页生图清单放在项目根目录或直接子目录，每个批次沿用全稿页码合同。准备请求时逐页检查提示词。原生稿继续跑实际画布、字体和表格检查。成稿用上面的 `--pptx` 命令核对放映顺序和可编辑文字。它不读取备注、OCR 或照片像素。最终查看实渲图，防止遮挡和裁切。

### 密度如何估算

按每行约 480 像素、字号 24 像素折算文本，额外一行多计 1。claim、metric 起计 1，method 计 2，figure 计 3，table 计 4。L1 到 L4 分别容纳 1–2、3–4、5–6、7–8 个估算单位。独立阅读默认偏充实。缺少逐项 seconds 时每单位暂估 8 秒，估时超限提示复核。逐项时间已明确且超限时阻止开工。以上均为试排启发式，最终容量必须以真实页面为准。

| 构图建议 | 适用材料 |
|---|---|
| hero | 单个主张和核心视觉 |
| figure_analysis | 一张图配解释 |
| figure_comparison | 多图证据 |
| paired_comparison | 同条件多项指标对比 |
| method_diagram | 技术流程或机制 |
| evidence_matrix | 多列参数或表格 |
| synthesis | 综合结论与证据 |

构图建议与具体渲染器参数分开。先核对数据是否支持该图形，再匹配模板的槽位和 `selection.density_levels`。只有开放正文区可以自由改造。不要为凑页数补空白页、删掉已确认信息或降低字号。

## 先读一遍所有标题

每个内容页用 `action_title` 写判断，`page_brief.information_gain` 或 `claim` 写新增信息。用 `depends_on:["P02"]` 标出必要的前页。证据写入 `evidence_sources`，每个 `source_id` 指向 `source_map` 中的 `id`，保留具体页码或图号。只有允许纯构想的场景才能用 `concept_only:true`。学术证据要求继续生效。

运行 `story` 后读 `sequence`，判断开场是否带出问题、证据能否回应质疑、结尾是否回答开场。计划与确认项矛盾、引用不存在或依赖后页时先修正。重复标题、连续交替构图、跨页反复使用同一构图或仅左右镜像会提示复核。确实要保持同尺度比较时，在相关页写同一 `comparison_group` 并说明理由。程序无法判断论断的科学真实性或艺术表现力。

## 再检查尺寸

原生页先执行 `python scripts/easyslides.py semantic-render templates/layouts/academic_general project/deck_plan.json --check-all --json`。使用其他模板时替换为其真实目录。自带模板先按[功能页蒸馏](reusable-shells.md)确认固定元素、可替换槽位和正文区域。

在支持 `open_body` 的正文中，元素坐标相对 `body_canvas`。例如下列两个前景初始位置相同，第二项会在标题下方寻找空位。

```json
{
  "kind":"open_body",
  "elements":[
    {"id":"panel","kind":"rect","box":[0,0,0.48,0.9],"radius":20,"color":"#EBF4F3"},
    {"id":"headline","kind":"text","inside":"panel","box":[0.04,0.08,0.4,0.18],"text":"观察条件","bold":true},
    {"id":"detail","kind":"text","inside":"panel","box":[0.04,0.08,0.4,0.18],"placement":"down","gap":12,"text":"在相同光照下对照两组样本。"}
  ]
}
```

- 默认锁定位置。先为固定前景留位，再安排 `placement` 为 `down`、`right` 或 `auto` 的对象，后者可在周围寻找近邻空位。矩形内边距 `padding` 默认 12，间隙 `gap` 默认 8，单位为画布像素。无空间时调整构图或拆页，不擅自缩字。
- 表格外框先确定。根据正文测量列宽和行高，文字列左对齐、数值列右对齐，单元格垂直居中。导出后执行 `python scripts/validate_pptx_text_layout.py project/deck.pptx --strict`。测量有字体和坐标限制，仍须看实际渲染中的圆角、文字、图表与统一页脚。
- 已有分层素材时，在 `elements` 中按从底到顶的顺序加入多张 `kind:"image"`。共用相同的 `layer_stack` 名称和 `box`，每项写入不同 `id`、文件 `path`、证据 `source_id` 和 `background:true`。要求同像素尺寸的 PNG，上层必须有透明区域。逐层核对边缘、遮挡和出处。这里导入已有图层，未接入自动拆图服务。
- 图片整页重建在生成图片前先审计划，严格按顺序每页绑定一张已确认图片。局部重建保留选区的独立约束。所有路线沿用同一份全稿页码规范。
