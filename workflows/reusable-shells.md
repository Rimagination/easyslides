# 将用户的 PPTX 蒸馏成可复用页面

先区分任务。沿用原稿逐页换字走 `template-fill`。需要让新材料改变页数、顺序和正文构图时，走下面的蒸馏流程。每个来源使用独立的英文小写下划线 ID。请把原件保留在工作区之外或单独的输入目录。

## 1. 导入并分开看两份结果

```powershell
python scripts/easyslides.py distill source.pptx --template-id my_source --source-dir output/study --template-dir output/proof/my_source --json
```

- `output/proof/my_source` 是保留原图文的对照稿。对照原生渲染确认转码没有丢掉母版、旋转、阴影、遮罩或字形。
- JSON 中的 `reusable.template_dir` 指向 `output/study/reusable/my_source`。这里的 `layouts.json`、`body_variants.json`、`slot_contracts.json` 和 SVG 供语义渲染器试填。`blocked` 时先处理原因，不要把上次生成的目录当成本次结果。
- 先读 `shell_review.json`。缺标题、首尾页身份存疑、没有正文框架或只能借用别的页型时，逐页核实。若来源是一组独立卡片，回到组件提取流程。整页截图需要单独重建文字和图形。图片内的文字、转曲字和特殊效果要看原始渲染。
- 默认保留封面、内容、结束三类。目录、章节页按证据增加。样例和源页清单始终留在来源范围内。候选包不进入官方八个模板，也不提供自动晋级。

## 2. 把判断写进来源目录

在 `layouts.json` 找每个角色的 `decisions` 和 `slots`，按来源 SVG 的对象 ID 核对。ID 对应最内层形状，组合中每个子形状需单独核对。固定图形保留位置。文字改成有几何边界和容量的命名字段。图片默认待替换，确认属于标识或背景才固定。正文区域里的旧材料从候选 SVG 删除。

下面是一份 `output/study/shell_rules.json` 示例。页码从 1 起，形状 ID 必须换成当前源文件中的值。只写需要改判的部分。

```json
{
  "cover": {"fixed": ["shape-9"], "slots": {"shape-11": "PRESENTER"}},
  "chapter": {"omit": true},
  "content": {
    "source_slide": 4,
    "fixed": ["layout-shape-13"],
    "drop": ["shape-67"],
    "body_canvas": {"x": 240, "y": 126, "width": 1010, "height": 530}
  }
}
```

`fixed` 会保留该形状里的原文字或图片，须逐项确认可复用。`drop` 删除源对象。`slots` 将单个文本或图片绑定到指定大写名称。内容页的 `body_canvas` 使用来源 SVG 的绝对坐标，应避开所有固定对象和要替换的栏头、导航、脚注。自动识别优先考虑两侧长栏、上下通栏和标题。斜线、环形导航和异形留白须手调。可用 `source_slide` 指定证据，也可对确属误判的目录或章节使用 `omit`。

```powershell
python scripts/easyslides.py distill source.pptx --template-id my_source --source-dir output/study --template-dir output/proof/my_source --from-existing-source --json
```

当结束页只保留主标题时，可在 `ending` 规则里加入 `"center_on": {"CLOSING": "shape-2"}`，将标题居中放进指定矩形。仅适用于没有变换的功能页文字框。保留副标题时沿用原稿的组合位置。

默认读取来源目录的规则，也可传 `--shell-rules path.json`。重跑时之前的候选稿移入 `reusable_history`。切换原始文件应重新导入到独立目录。

## 3. 换材料验证

```powershell
$draft = 'output/study/reusable/my_source'
python scripts/easyslides.py semantic-render $draft "$draft/sample_plan.json" --check-all --json
python scripts/easyslides.py semantic-render $draft plan.json --out output/trial/svg_output
python scripts/svg_to_pptx.py output/trial --only native -t none -a none -o output/trial.pptx
python scripts/validate_pptx_text_layout.py output/trial.pptx
```

`sample_plan.json` 仅测试字段能否绑定。正式试填用两组无关主题，改变总页数、顺序和图表比例。每页用 `slot_payload` 填写声明过的字段。若 `navigation.positions` 存在，指定 `active_nav` 为有内容的 `NAV_02` 等字段，高亮、文字颜色和匹配的图标随之变化。自由区域见[正文构图](creative-competition.md)。

试填默认全稿隐藏页码，去除可识别的原生底部计数。需要页码的成稿另行确定整套编号合同，用同一原生字段和样式逐页复核。用 PowerPoint 核对未填字段、空图标、页脚、原稿残留、文字边界、表格、徽标和可编辑性。视觉检查、跨材料验证和原有晋级门槛仍然有效。
