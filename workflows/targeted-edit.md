# 定点修改已有 PPTX

适用于“只改第 2 页”“只调这个组合的字体”“把某个单元格右对齐”“只替换这张图”。保留原稿、页序、母版、备注及其余对象。跳过新稿问答、蒸馏和整稿重建。只在目标、范围或替换值有歧义时追问。

## 先定位，再写回

在插件根目录执行。命令从其他工作目录启动时，请传入绝对路径。页码按演示文稿内的物理顺序从 1 开始，包含隐藏页。若用户说的是页脚数字，先对照标题和内容定位。

```powershell
python scripts/easyslides.py edit inspect original.pptx --slide 2
python scripts/easyslides.py edit apply original.pptx edits.json --dry-run
python scripts/easyslides.py edit apply original.pptx edits.json --out edited.pptx --preview-dir preview
```

从清单中读取 `shape_id`、名称、组合路径、文字和表格。自由正文导出时会把元素 ID 保留在 PowerPoint 选择窗格中，例如 `metric` 变为 `body-metric`。再次修改前以实际清单为准。建议把返回的 `source_sha256` 放入计划顶层，防止检查后原稿被改动。示例中两个操作依次作用于同一页。

```json
{
  "edits": [
    {"slide":2, "name":"metric", "group_path":["definition"],
     "match":"有效记录数", "style":{"bold":true, "color":"006D65"}},
    {"slide":2, "name":"station-data", "row":"河口站", "column":"6 月",
     "expected":"94.6", "text":"94.8"}
  ]
}
```

| 目标 | 操作与边界 |
|---|---|
| 文本框或带字形状 | 用 `name` 或整数 `shape_id` 唯一定位，重名时补充从外到内的 `group_path`。用 `expected` 核对完整旧值。 |
| 一段文字 | `match` 必须只命中一次，允许跨字体片段，不能跨段落、换行或动态域。替换值 `text` 为单行，继承命中起点格式。只改字体时省略 `text`。 |
| 字体 | `style` 支持 `font`、`latin`、`east_asian`、`size_pt`、`bold`、`italic` 和六位 RGB `color`。 |
| 组合或整页 | `scope:"group"` 配合组合选择器，或 `scope:"slide"` 只指定页码，批量设置原生文字形状的 `style`。表格单独处理。页级操作也可能碰到固定页脚，需排除时逐一列出正文对象。 |
| 表格 | `row` 和 `column` 从 1 开始，也可用首列行名、首行列名。替换文字只选一个单元格。整行、整列或 `table:true` 可批量设置样式。合并单元格选左上角。 |
| 对齐与边框 | `align` 取 left、center 或 right，作用于整个目标的段落。`valign` 取 top、middle 或 bottom。表格用 `"borders":{"left":null,"bottom":{"width_pt":0.5,"color":"BED2CE"}}` 隐藏左线并设置底线。共享边需复核相邻单元格。 |
| 嵌入图片 | `image` 指向计划文件相对路径或绝对路径的 PNG、JPEG。仅替换选中的普通位图实例，保留裁切框和旧媒体。此操作不适合脱敏。 |

预检会阻止新增或加重的明确溢出。收到冲突时先缩短文字或征得允许扩大范围，避免擅动邻近对象。任一操作失败都不写出部分修改。成功后核对 `changed_slides`、`changed_parts`、警告及页脚。预览需桌面 PowerPoint，使用回执中列出的改动页。若 `preview_failed`，副本可能已生成，单独补做预览。无此环境时省略 `--preview-dir` 并说明未做视觉检查。

文字若已烘焙在图片里，先指出可编辑边界。需要拆图或重建时另行确认范围。图表数据、SmartArt、母版和动画重排不在此命令的编辑范围内。
