#!/usr/bin/env python3
"""Build and validate the EasySlides pre-execution clarification contract.

The chat layer asks the user the questions described here. This module keeps
the question catalog and the answer state machine deterministic so downstream
steps cannot silently replace an unresolved decision with a default.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from scripts.density_plan import check_preferences
    from scripts.style_recommender import (
        ROOT as REPO_ROOT,
        SPECIAL_STYLE_IDS,
        describe_selected_style,
        image_reference_style_map,
        infer_scenario,
        looks_delegated,
        official_native_template_ids,
        recommend_styles,
    )
except ModuleNotFoundError:
    from density_plan import check_preferences
    from style_recommender import (
        ROOT as REPO_ROOT,
        SPECIAL_STYLE_IDS,
        describe_selected_style,
        image_reference_style_map,
        infer_scenario,
        looks_delegated,
        official_native_template_ids,
        recommend_styles,
    )


SCHEMA_VERSION = "easyslides.clarification_request.v1"
MAX_QUESTIONS_PER_ROUND = 3
TERMINAL_STATUSES = {"confirmed", "cancelled"}


def _option(option_id: str, label: str, impact: str) -> dict[str, str]:
    return {"id": option_id, "label": label, "impact": impact}


def _question(
    question_id: str,
    field: str,
    prompt: str,
    options: list[dict[str, str]],
    recommended_option_id: str,
    why: str,
) -> dict[str, Any]:
    option_ids = {item["id"] for item in options}
    if recommended_option_id not in option_ids:
        raise ValueError(f"recommended option {recommended_option_id!r} is not defined for {question_id!r}")
    return {
        "id": question_id,
        "field": field,
        "prompt": prompt,
        "options": options,
        "recommended_option_id": recommended_option_id,
        "why": why,
        "blocking": True,
    }


QUESTION_CATALOG: dict[str, list[dict[str, Any]]] = {
    "new_deck": [
        _question(
            "purpose",
            "purpose",
            "这份 PPT 的主要用途是什么？",
            [
                _option("defense", "论文汇报/学术汇报", "强调研究问题、方法、证据链和结论。"),
                _option("thesis_defense", "毕业答辩/学位答辩", "强调章节导航、完整工作量、创新点与专家质询。"),
                _option("proposal_or_fund", "开题/基金申请", "强调研究缺口、科学问题、技术路线与可行性。"),
                _option("project_report", "项目/阶段汇报", "强调进展、风险、决策和下一步行动。"),
                _option("teaching", "教学/培训", "强调概念递进、例子和学习节奏。"),
                _option("outreach", "科普/公开分享", "降低术语密度，强化故事和直观解释。"),
                _option("creative_competition", "挑战杯或创意竞赛", "从评审标准、作品体验和可验证的创新点出发。"),
            ],
            "defense",
            "用途会决定内容结构、页间节奏和证据密度。",
        ),
        _question(
            "audience",
            "audience",
            "现场主要听众是哪一类？",
            [
                _option("committee", "评审/答辩委员会", "默认听众专业，突出方法可靠性和贡献。"),
                _option("peers", "同行/专业团队", "保留专业细节，强化比较和可复现性。"),
                _option("general", "非专业听众", "解释术语，减少公式和领域内缩写。"),
            ],
            "peers",
            "听众决定术语解释深度和页面信息密度。",
        ),
        _question(
            "story_policy",
            "story_policy",
            "内容组织采用哪种方式？",
            [
                _option("source_order", "基本保持原材料顺序", "优先保留来源结构，适合忠实转化。"),
                _option("restructure", "围绕核心结论重新组织", "允许调整顺序、合并和拆分页面。"),
                _option("extract_core", "只提取核心信息", "删减背景和次要证据，形成短版演示。"),
            ],
            "restructure",
            "这是页数、叙事和模板选择的关键分叉。",
        ),
        _question(
            "page_budget",
            "page_budget",
            "期望页面规模如何？",
            [
                _option("source_adaptive", "根据材料量自适应", "由证据量和叙事完整性决定页数。"),
                _option("short", "8–10 页短版", "适合快速汇报，内容需要高度压缩。"),
                _option("standard", "12–15 页标准版", "在完整性和演示节奏之间平衡。"),
                _option("deep", "16 页以上深度版", "允许展开方法、结果和补充证据。"),
            ],
            "source_adaptive",
            "页面规模会影响拆页、组件密度和内容取舍。",
        ),
        _question(
            "canvas_format",
            "canvas_format",
            "画布比例采用哪一种？",
            [
                _option("16:9", "16:9 宽屏", "适合现代会议室、线上分享和默认 EasySlides 模板。"),
                _option("4:3", "4:3 标准", "适合旧设备或明确要求传统比例的场景。"),
            ],
            "16:9",
            "比例会影响模板筛选和所有页面几何。",
        ),
    ],
    "paper_deck": [
        _question(
            "presentation_mode",
            "presentation_mode",
            "论文 PPT 的汇报深度是什么？",
            [
                _option("concise", "10 分钟以内精简版", "只保留问题、方法、核心结果和结论。"),
                _option("standard", "15–20 分钟标准版", "完整覆盖研究链条和主要证据。"),
                _option("deep", "深入研讨版", "展开方法细节、局限和补充结果。"),
            ],
            "standard",
            "汇报时长决定论文内容的压缩比例。",
        ),
        _question(
            "audience",
            "audience",
            "论文 PPT 的主要听众是哪一类？",
            [
                _option("specialists", "本领域专家", "可直接使用领域术语，突出方法和边界。"),
                _option("mixed", "跨领域研究者", "需要解释关键概念和研究意义。"),
                _option("general", "非专业听众", "以问题、现象和结果的直观理解为主。"),
            ],
            "mixed",
            "听众决定论文术语、图表和背景的解释深度。",
        ),
        _question(
            "evidence_scope",
            "evidence_scope",
            "论文中的证据如何取舍？",
            [
                _option("all_key", "保留所有关键图表", "强调完整证据链，页面数量可能增加。"),
                _option("selected", "只保留最能支撑结论的证据", "减少页面，突出主线。"),
                _option("methods_first", "方法和可复现性优先", "适合方法学报告或技术评审。"),
            ],
            "selected",
            "证据取舍会直接影响页数、图表资产和讲述重点。",
        ),
        _question(
            "story_policy",
            "story_policy",
            "论文叙事是否允许脱离原文顺序？",
            [
                _option("paper_order", "保持论文顺序", "按背景、方法、结果、讨论组织。"),
                _option("conclusion_first", "结论先行", "先给核心发现，再回溯证据和方法。"),
            ],
            "conclusion_first",
            "会影响 action title、目录和结果页排序。",
        ),
    ],
    "pptx_beautify": [
        _question(
            "preservation",
            "preservation",
            "美化时是否允许改变页面结构？",
            [
                _option("strict", "保留页数、顺序和可见文字", "只做保守的颜色、字体和间距修正。"),
                _option("layout_repair", "允许重排页面但不改变事实", "可以调整布局、拆分拥挤页面。"),
                _option("restructure", "允许重新组织内容", "将现有 PPT 当作材料重新生成。"),
            ],
            "strict",
            "这是美化路线和重构路线的关键分叉。",
        ),
        _question(
            "editing_scope",
            "editing_scope",
            "文字和图片可以修改到什么程度？",
            [
                _option("visual_only", "只改视觉，不改文字和图片", "最大限度保留原稿内容。"),
                _option("shorten_text", "允许压缩文字", "可解决溢出和密度问题，但不改事实。"),
                _option("replace_assets", "允许替换或补充图片", "可修复低质量图片和缺失视觉资产。"),
            ],
            "visual_only",
            "编辑范围决定是否需要内容确认和来源追踪。",
        ),
    ],
    "template_fill": [
        _question(
            "template_fidelity",
            "template_fidelity",
            "模板填充时，模板视觉需要保留到什么程度？",
            [
                _option("locked", "严格保持模板几何和视觉", "只替换已声明内容槽位。"),
                _option("adaptive", "保留风格但允许适配布局", "允许按内容密度选择相邻布局。"),
                _option("inspired", "只借鉴风格和组件", "允许重新设计页面结构。"),
            ],
            "locked",
            "决定使用原生填充、槽位投影还是重新生成。",
        ),
        _question(
            "page_policy",
            "page_policy",
            "页面数量和顺序是否可以变化？",
            [
                _option("preserve", "保持模板页面数量和顺序", "所有页面都要找到对应内容。"),
                _option("select", "可以选择部分模板页面", "只使用适合当前内容的页面。"),
                _option("extend", "允许增删和扩展页面", "可以形成完整的新叙事。"),
            ],
            "select",
            "会影响模板绑定、页面规划和最终导出页数。",
        ),
    ],
    "pptx_distill": [
        _question(
            "distill_goal",
            "distill_goal",
            "蒸馏 PPT 的主要目标是什么？",
            [
                _option("faithful_reuse", "忠实提取为可复用模板", "优先保留页面角色、几何和视觉语言。"),
                _option("component_library", "提取组件资产库", "优先识别卡片、图表、页眉和可组合模块。"),
                _option("both", "模板和组件库都要", "同时保留页面级模板和组件级资产。"),
            ],
            "both",
            "决定蒸馏产物的深度和 promotion gate 范围。",
        ),
        _question(
            "fidelity_scope",
            "fidelity_scope",
            "复杂视觉效果如何处理？",
            [
                _option("editable_first", "优先可编辑", "复杂效果允许近似，但文字和结构保持原生。"),
                _option("visual_first", "优先视觉一致", "复杂效果可使用受控栅格资产。"),
                _option("hybrid", "文字结构可编辑，复杂装饰保真", "在编辑性和视觉一致性之间折中。"),
            ],
            "hybrid",
            "决定 SVG/PPTX 转换策略和资产类型。",
        ),
    ],
    "native_enhance": [
        _question(
            "enhancement_scope",
            "enhancement_scope",
            "已有 PPT 需要增强哪些部分？",
            [
                _option("notes_media", "备注、音频、动画或切换", "保持可见页面稳定，只修改演示附加信息。"),
                _option("visual", "字体、颜色和视觉层级", "允许修改主题和页面视觉，但保留结构。"),
                _option("structure", "页面结构和内容也可调整", "必要时进入重构路线。"),
            ],
            "notes_media",
            "增强范围决定是否允许改变用户已经看到的页面。",
        ),
        _question(
            "visual_stability",
            "visual_stability",
            "现有页面是否需要保持视觉稳定？",
            [
                _option("locked", "必须保持可见页面稳定", "只做明确授权的附加修改。"),
                _option("improve", "允许修复明显布局问题", "可调整溢出、重叠和错位。"),
            ],
            "locked",
            "决定是 native append-only，还是进入 beautify/rebuild 路线。",
        ),
    ],
}

ROUTE_ALIASES = {
    "create": "new_deck",
    # Backward-compatible alias for pre-0.1.1 callers. The user-facing
    # canonical skill and route name is now `easyslides`.
    "academic-pptx": "new_deck",
    "easyslides": "new_deck",
    "paper": "paper_deck",
    "literature-report": "paper_deck",
    "beautify": "pptx_beautify",
    "template-fill-pptx": "template_fill",
    "distill": "pptx_distill",
    "pptx-to-easyslides-template": "pptx_distill",
    "enhance": "native_enhance",
}


class ClarificationError(ValueError):
    """Raised when clarification state cannot authorize execution."""


PRODUCTION_SCHEMES = {"direct_editable", "image_full_rebuild", "image_partial_rebuild"}
RECONSTRUCTION_MODES = {"full_vector", "preserve_complex_images"}
PRODUCTION_ROUTES = {"new_deck", "paper_deck", "template_fill", "image_reconstruction"}
REPLAY_RECORDING_QUESTION = _question(
    "recording", "recording",
    "要录制 PowerPoint 逐元素制作过程吗？当前方案采用成稿回放，标题、图和标注会逐个出现，默认无配音。",
    [
        _option("skip", "只交付 PPT", "按当前方案制作 PPT。"),
        _option("record", "录制成稿回放", "成稿通过检查后，在 PowerPoint 中逐元素回放并录成 MP4。"),
    ], "skip", "录屏是可选交付，用户可在看到录像后选择配乐和水印。",
)
LIVE_RECORDING_QUESTION = _question(
    "recording", "recording",
    "要实时录制 PowerPoint 逐元素制作过程吗？从第一次制作的空白页开始录，默认无配音。",
    [
        _option("skip", "只交付 PPT", "按当前方案制作 PPT。"),
        _option("live", "实时录制制作过程", "添加第一个元素前开始录制，另附 MP4。"),
    ], "skip", "实时录制需要在打开的 PowerPoint 中添加元素。",
)
PRODUCTION_QUESTION = _question(
    "production_scheme", "production_scheme", "选择 PPT 制作方案（消耗和耗时为相对估计）",
    [
        _option("direct_editable", "原生可编辑 PPT", "文字、图表和布局直接编辑；Token 消耗：中；耗时：中。"),
        _option("image_full_rebuild", "先生图，再转为可编辑 PPT", "先确定整页图片效果，再重建文字和结构；Token 消耗：高；耗时：长。生图用量另计。"),
    ], "direct_editable", "确认制作路线后再开始；不自动采用推荐项。",
)
RECONSTRUCTION_QUESTION = _question(
    "reconstruction_mode", "reconstruction_mode", "选择配图重建方式（仅估计选定范围的重建工作）",
    [
        _option("full_vector", "全图矢量重建", "Token 消耗：高至很高；耗时：长至很长。细节可能与原图有差异。"),
        _option("preserve_complex_images", "保留复杂配图", "Token 消耗：中；耗时：中。文字和简单结构可编辑。"),
    ], "preserve_complex_images", "两种方式均使用原生文本框；生图额外说明，用户确认后执行。",
)
ACADEMIC_PAPER_THEME_QUESTION = _question(
    "theme_palette", "theme_palette", "这份学术论文汇报希望使用什么主题色？也可输入自定义的 #RRGGBB。",
    [
        _option("academic_blue", "学术深蓝", "沉稳的深蓝色，沿用当前模板基调。"),
        _option("academic_purple", "清华风紫", "紫色主题，保留浅色背景和深色正文。"),
        _option("academic_green", "深绿色", "深绿色主题，适合自然和科研汇报。"),
        _option("technology_blue", "科技蓝", "更明亮的蓝色主题，适合技术类汇报。"),
    ], "academic_blue", "主题色会影响封面、目录、正文页眉及结束页；推荐项不会自动选定。",
)
ACADEMIC_PAPER_THEME_IDS = {option["id"] for option in ACADEMIC_PAPER_THEME_QUESTION["options"]}
ACADEMIC_PAPER_THEME_QUESTION["allow_custom_hex"] = True
THEME_IMAGE_SOURCES = {"template_assets", "generate_new", "user_provided"}
THEME_IMAGE_QUESTION = _question(
    "theme_image_source", "theme_image_source", "这份汇报的主题图采用哪种方式？",
    [
        _option("template_assets", "使用模板主题图", "复用 14 个学科门类的已有主题图，按材料匹配并裁剪；无需生图。"),
        _option("generate_new", "单独生成主题图", "根据本次汇报主题定制无文字主题图；会增加生图耗时和用量，具体另行说明。"),
    ], "template_assets", "主题图用于封面、目录、章标题裁剪和结尾；推荐项不自动选定，用户提供的图片优先。",
)
BODY_LAYOUT_QUESTION = _question(
    "body_layout_mode", "body_layout_mode", "你希望正文多大程度沿用模板？",
    [
        _option("template_layouts", "按模板现有版式排", "从模板已有的图文、对照和流程版式里选，适合有固定格式要求的汇报。"),
        _option("free_body", "保留模板风格，正文自由排", "沿用封面、页眉、配色、字号和页码，正文可按内容重排，例如放大主图或把多幅示意并列。"),
    ], "template_layouts", "提前确定正文可调整的范围。",
)
BODY_LAYOUT_MODES = {option["id"] for option in BODY_LAYOUT_QUESTION["options"]}
ACADEMIC_PAPER_THEME_PREVIEW = (
    Path(__file__).resolve().parents[1]
    / "templates/layouts/academic_general/assets/theme_palette_preview.png"
)
REPORT_OCCASION_QUESTION = _question(
    "report_occasion",
    "report_occasion",
    "这次论文汇报属于哪类场合？",
    [
        _option("group_meeting", "课题组内部分享 / 组会", "注重方法细节、论文原图与组内讨论。"),
        _option("conference_talk", "学术会议报告", "注重紧凑节奏、核心发现与清晰视觉表达。"),
        _option("formal_defense", "正式答辩 / 专家质询", "注重章节导航、完整证据链与评审问答准备。"),
        _option("proposal_review", "开题 / 基金评审", "注重研究缺口、科学问题、技术路线与可行性。"),
    ],
    "group_meeting",
    "场合会直接决定推荐的模板结构、视觉风格和论证密度。",
)
REFERENCE_USAGE_QUESTION = _question(
    "reference_usage",
    "reference_usage",
    "你希望保留这份参考 PPT / 模板的哪些特点？",
    [
        _option("exact_template_fill", "完整保留原模板，替换内容", "严格沿用原版式与几何，直接替换文字和图片。"),
        _option("keep_brand_redesign_body", "保留品牌、配色和固定元素，重新设计正文", "锁定页眉、页脚、品牌标识与配色，正文区按内容重新编排。"),
        _option("style_inspiration_only", "提炼视觉风格，允许自由发挥", "仅借鉴视觉氛围和配色语言，页面结构围绕新内容设计。"),
        _option("distill_reusable_template", "将其蒸馏成以后可以反复使用的模板", "拆分固定壳层、内容槽位与组件资产，沉淀为可复用模板。"),
        _option("faithful_editable_rebuild", "将现有页面重建为可编辑的 PowerPoint", "忠实保留现有页面视觉与结构，将文字和元素转为原生可编辑对象。"),
    ],
    "keep_brand_redesign_body",
    "保留程度决定了后续走模板填充、壳层复用、风格借鉴、蒸馏还是忠实重建流程。",
)
NATIVE_TEMPLATE_KEYS = ("template_id", "template", "template_path", "template_dir")
IMAGE_STYLE_KEYS = ("reference_style_id", "reference_image", "style_reference")
USER_REFERENCE_FILE_KEYS = ("reference_pptx", "user_template_path", "reference_file", "reference_deck", "reference_source")
STYLE_ROUTES = {"new_deck", "paper_deck"}
QUESTION_CATALOG["image_reconstruction"] = []
for _route in PRODUCTION_ROUTES:
    QUESTION_CATALOG[_route].insert(0, copy.deepcopy(PRODUCTION_QUESTION))


def require_production_decisions(decisions: dict[str, Any], *, expected_scheme: str | None = None) -> dict[str, Any]:
    if not isinstance(decisions, dict) or decisions.get("production_scheme") not in PRODUCTION_SCHEMES:
        raise ClarificationError("explicit production_scheme is required before production")
    scheme = decisions["production_scheme"]
    if expected_scheme and scheme != expected_scheme:
        raise ClarificationError(f"this entry point requires {expected_scheme}, got {scheme}")
    if scheme != "direct_editable" and decisions.get("reconstruction_mode") not in RECONSTRUCTION_MODES:
        raise ClarificationError("explicit reconstruction_mode is required before image reconstruction")
    return decisions


def planned_body_layout_mode(plan: dict[str, Any]) -> str | None:
    """Read the confirmed body layout decision from academic or general deck plans."""
    brief = plan.get("academic_brief")
    academic_mode = brief.get("body_layout_mode") if isinstance(brief, dict) else None
    mode = plan.get("body_layout_mode", academic_mode)
    if academic_mode is not None and mode != academic_mode:
        raise ClarificationError("body_layout_mode conflicts with academic_brief.body_layout_mode")
    if mode is not None and (not isinstance(mode, str) or mode not in BODY_LAYOUT_MODES):
        raise ClarificationError("invalid body_layout_mode")
    return mode


def canonical_route(route: str) -> str:
    value = str(route or "").strip()
    value = ROUTE_ALIASES.get(value, value)
    if value not in QUESTION_CATALOG:
        choices = ", ".join(sorted(QUESTION_CATALOG))
        raise ClarificationError(f"unknown clarification route {route!r}; choose one of: {choices}")
    return value


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _known_value(known: dict[str, Any], field: str) -> bool:
    value = known.get(field)
    if value is None or value is False:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict)):
        return bool(value)
    return True


def _question_ids(request: dict[str, Any]) -> list[str]:
    return [str(item["id"]) for item in request.get("question_bank", []) if isinstance(item, dict)]


def _uses_academic_paper_template(known: dict[str, Any]) -> bool:
    """Recognize the canonical template and the prior explicit-path location."""
    if known.get("template_id") in {"academic_general", "academic_paper", "academic_paper_report"}:
        return True
    expected_paths = ("templates/layouts/academic_general", "templates/layouts/academic_paper",
                      "templates/layouts/academic_paper_report",
                      "templates/development/academic_paper_report")
    for key in ("template", "template_path", "template_dir"):
        value = str(known.get(key) or "").strip().replace("\\", "/").rstrip("/")
        if any(value == expected or value.endswith("/" + expected) for expected in expected_paths):
            return True
    return False


def _valid_academic_paper_theme(value: Any) -> bool:
    return isinstance(value, str) and (
        value in ACADEMIC_PAPER_THEME_IDS or bool(re.fullmatch(r"#[0-9A-Fa-f]{6}", value))
    )


def _brief_question(field: str, prompt: str, *, inspect: bool = False) -> dict[str, Any]:
    return {"id": field, "field": field, "prompt": prompt,
            "input_type": "text", "blocking": True, "agent_inspection": inspect}


def _has_explicit_native_template(decisions: dict[str, Any]) -> bool:
    return any(_known_value(decisions, key) for key in NATIVE_TEMPLATE_KEYS)


def _has_explicit_image_style(decisions: dict[str, Any]) -> bool:
    return any(_known_value(decisions, key) for key in IMAGE_STYLE_KEYS)


def _has_user_reference_file(decisions: dict[str, Any]) -> bool:
    return any(_known_value(decisions, key) for key in USER_REFERENCE_FILE_KEYS)


def _has_resolved_style(decisions: dict[str, Any]) -> bool:
    return (
        _known_value(decisions, "visual_style")
        or _has_explicit_native_template(decisions)
        or _has_explicit_image_style(decisions)
        or _has_user_reference_file(decisions)
        or _known_value(decisions, "reference_usage")
    )


def _is_valid_visual_style_choice(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    return (
        value in SPECIAL_STYLE_IDS
        or value in set(official_native_template_ids())
        or value in image_reference_style_map()
    )


def _remove_question(request: dict[str, Any], question_id: str, *, clear_decision: bool = False) -> None:
    request["question_bank"] = [q for q in request["question_bank"] if q["id"] != question_id]
    if clear_decision:
        request.get("answers", {}).pop(question_id, None)
        request.get("decisions", {}).pop(question_id, None)
        request.get("answer_origins", {}).pop(question_id, None)


def _build_visual_style_question(request: dict[str, Any]) -> dict[str, Any]:
    rec = recommend_styles(
        request["route"],
        request["decisions"],
        show_all=bool(request.get("style_catalog_expanded")),
        title=str(request.get("title") or ""),
    )
    scheme = str(request["decisions"].get("production_scheme") or "direct_editable")
    prompt = (
        "这份 PPT 希望采用哪种视觉风格？（已按当前场景匹配推荐项与备选，可先看预览图）"
        if scheme in {"image_full_rebuild", "image_partial_rebuild"}
        else "这份原生可编辑 PPT 希望采用哪种模板或视觉风格？（默认推荐可直接使用，也可切换其他模板）"
    )
    question = _question(
        "visual_style",
        "visual_style",
        prompt,
        rec["options"],
        rec["recommended_id"],
        rec["recommendation_reason"],
    )
    question["scenario"] = rec["scenario"]
    question["style_library"] = rec["style_library"]
    question["recommendation_reason"] = rec["recommendation_reason"]
    question["catalog_total"] = rec["catalog_total"]
    question["expanded"] = rec["expanded"]
    question["delegated"] = rec["delegated"]
    return question


def _sync_style_selection_state(request: dict[str, Any]) -> None:
    """Keep visual_style, template_id, reference_style_id, and reference_usage aligned."""
    if not request.get("style_intake"):
        return
    decisions = request["decisions"]
    scheme = decisions.get("production_scheme")
    scenario = infer_scenario(request["route"], decisions, title=str(request.get("title") or ""))
    request["inferred_scenario"] = scenario

    if request["route"] == "paper_deck":
        occasion_known = any(
            _known_value(decisions, key)
            for key in ("report_occasion", "scenario_profile", "academic_goal", "purpose")
        )
        if (not occasion_known and not _has_resolved_style(decisions)
                and "report_occasion" not in _question_ids(request)):
            request["question_bank"].append(copy.deepcopy(REPORT_OCCASION_QUESTION))
        elif occasion_known and "report_occasion" not in request.get("answers", {}):
            _remove_question(request, "report_occasion")

    # Scenario C: user explicitly supplied their own PPT/reference file.
    if _has_user_reference_file(decisions) and not _known_value(decisions, "visual_style"):
        if not _has_explicit_native_template(decisions) and not _has_explicit_image_style(decisions):
            decisions["visual_style"] = "user_template"
            request["style_selection"] = {"source": "user_reference_file", "scenario": scenario}

    # Resolve any already-chosen visual_style into canonical downstream fields.
    chosen = decisions.get("visual_style")
    if chosen == "show_more_styles":
        request["style_catalog_expanded"] = True
        decisions.pop("visual_style", None)
        request.get("answers", {}).pop("visual_style", None)
        request.get("answer_origins", {}).pop("visual_style", None)
        chosen = None

    official_ids = set(official_native_template_ids())
    image_map = image_reference_style_map()

    if chosen in official_ids:
        decisions["template_id"] = chosen
        decisions.pop("reference_style_id", None)
        origin = request.get("answer_origins", {}).get("visual_style", {}).get("by", "")
        source = "recommended_confirmed" if "recommended" in origin else "user_selected"
        request["template_selection"] = {"source": source, "template_id": chosen, "scenario": scenario}
        request["style_selection"] = {"source": "official_native_templates", "template_id": chosen, "scenario": scenario}
    elif chosen in image_map:
        decisions["reference_style_id"] = chosen
        decisions.pop("template_id", None)
        request.pop("template_selection", None)
        entry = image_map[chosen]
        request["style_selection"] = {
            "source": "image_reference_library",
            "reference_style_id": chosen,
            "scenario": scenario,
            "preview": entry.get("preview", ""),
            "image": entry.get("image", ""),
        }
    elif chosen == "custom_design":
        decisions.pop("template_id", None)
        decisions.pop("reference_style_id", None)
        request.pop("template_selection", None)
        request["style_selection"] = {"source": "custom_design", "scenario": scenario}
    elif chosen == "user_template":
        request["style_selection"] = {"source": "user_template", "scenario": scenario}

    # If scheme changed away from native/image after a prior style answer, keep compatibility clean.
    if scheme in {"image_full_rebuild", "image_partial_rebuild"} and chosen in official_ids:
        decisions.pop("template_id", None)
        request.pop("template_selection", None)
    elif scheme == "direct_editable" and chosen in image_map:
        decisions.pop("reference_style_id", None)

    # Manage Scenario C follow-up questions for user-provided PPT/template/reference.
    wants_user_ref = chosen == "user_template" or _has_user_reference_file(decisions)
    if wants_user_ref:
        if not _has_user_reference_file(decisions) and "reference_source" not in _question_ids(request):
            request["question_bank"].append(
                _brief_question(
                    "reference_source",
                    "请提供参考 PPT、模板或参考图的文件路径或文件名，以便读取分析其版式与风格。",
                )
            )
        elif _has_user_reference_file(decisions) and "reference_source" not in request.get("answers", {}):
            _remove_question(request, "reference_source")
        if "reference_usage" not in _question_ids(request) and not _known_value(decisions, "reference_usage"):
            request["question_bank"].append(copy.deepcopy(REFERENCE_USAGE_QUESTION))
    else:
        _remove_question(request, "reference_source", clear_decision=True)
        _remove_question(request, "reference_usage", clear_decision=True)

    # Dynamically maintain the scenario-aware visual_style question once production_scheme is known.
    style_resolved_externally = (
        _has_explicit_native_template(decisions)
        or _has_explicit_image_style(decisions)
        or _has_user_reference_file(decisions)
        or _known_value(decisions, "visual_style")
    )
    if scheme in PRODUCTION_SCHEMES and not style_resolved_externally:
        style_q = _build_visual_style_question(request)
        existing_idx = next(
            (i for i, q in enumerate(request["question_bank"]) if q.get("id") == "visual_style"),
            None,
        )
        if existing_idx is None:
            request["question_bank"].append(style_q)
        elif "visual_style" not in request.get("answers", {}):
            request["question_bank"][existing_idx] = style_q
    elif "visual_style" not in request.get("answers", {}):
        _remove_question(request, "visual_style")

    # In academic mode with style_intake, replace the vague style_intent free-text question
    # with the structured visual_style / reference_usage flow and record a factual summary
    # ONLY AFTER the user has explicitly made a style decision (never silently beforehand).
    if request.get("academic_intake"):
        if "style_intent" not in request.get("answers", {}):
            _remove_question(request, "style_intent")
        style_ready = style_resolved_externally and (
            not wants_user_ref or _known_value(decisions, "reference_usage")
        )
        if style_ready and not _known_value(decisions, "style_intent"):
            decisions["style_intent"] = describe_selected_style(decisions)
            request.setdefault("answer_origins", {})["style_intent"] = {
                "by": "derived:visual_style",
                "at": _now(),
            }


def _add_native_template_dependencies(request: dict[str, Any]) -> None:
    """Apply template-specific intake only after the template is confirmed.

    For newer style_intake requests, visual_style lets the user confirm or
    change the recommended template instead of silently locking academic_general.
    Older saved requests without style_intake retain legacy behavior.
    """
    if not request.get("native_template_intake"):
        return
    decisions = request["decisions"]
    if decisions.get("template_id") in {"academic_paper", "academic_paper_report"}:
        decisions["template_id"] = "academic_general"
    scheme = decisions.get("production_scheme")
    if (
        not request.get("style_intake")
        and scheme == "direct_editable"
        and request["route"] in {"new_deck", "paper_deck"}
        and not _has_explicit_native_template(decisions)
    ):
        policy_path = Path(__file__).resolve().parents[1] / "templates/template_policy.json"
        policy = json.loads(policy_path.read_text(encoding="utf-8"))
        template_id = policy["default_native_template_id"]
        if template_id not in policy["official_template_ids"]:
            raise ClarificationError("native default must be an official template")
        decisions["template_id"] = template_id
        request["template_selection"] = {"source": "project_default", "template_id": template_id}

    uses_academic_general = (
        _uses_academic_paper_template(decisions)
        and scheme not in {"image_full_rebuild", "image_partial_rebuild"}
    )
    if not uses_academic_general:
        request.pop("theme_confirmation_required", None)
        for qid in ("theme_palette", "theme_image_source", "body_layout_mode", "presentation_identity"):
            if qid not in request.get("answers", {}):
                _remove_question(request, qid)
        return

    request["theme_confirmation_required"] = True
    if _known_value(decisions, "theme_palette") and not _valid_academic_paper_theme(decisions["theme_palette"]):
        raise ClarificationError("unknown academic paper report theme_palette")
    questions = [copy.deepcopy(ACADEMIC_PAPER_THEME_QUESTION)]
    if request.get("theme_image_intake"):
        if _known_value(decisions, "theme_image_path") and not _known_value(decisions, "theme_image_source"):
            decisions["theme_image_source"] = "user_provided"
        if (_known_value(decisions, "theme_image_source")
                and decisions["theme_image_source"] not in THEME_IMAGE_SOURCES):
            raise ClarificationError("unknown theme_image_source")
        questions.append(copy.deepcopy(THEME_IMAGE_QUESTION))
    if request.get("body_layout_intake") and scheme == "direct_editable":
        questions.append(copy.deepcopy(BODY_LAYOUT_QUESTION))
    questions.append(_brief_question(
        "presentation_identity",
        "检查材料与对话中的学科、汇报人、汇报人学校和日期，记录来源；不要采用论文作者单位。"
        "缺失或冲突项集中向用户补问，可明确省略；将已识别信息和明确省略项一并记录。",
        inspect=True,
    ))
    for question in questions:
        if question["id"] not in _question_ids(request) and not _known_value(decisions, question["field"]):
            request["question_bank"].append(question)
    if (
        not request.get("style_intake")
        and request.get("academic_intake")
        and not _competition(request)
        and not _known_value(decisions, "style_intent")
    ):
        decisions["style_intent"] = "使用 academic_general 默认学术模板，按材料选择版式；用户选择优先。"
        request["question_bank"] = [q for q in request["question_bank"] if q["id"] != "style_intent"]


ACADEMIC_QUESTIONS = [
    _brief_question("academic_goal", "这次汇报的主题、场合是什么，希望听众听完理解或决定什么？"),
    _question("source_policy", "source_policy", "这次汇报的内容从哪里来？", [
        _option("supplied_only", "仅基于提供的材料", "读取原文和原图，不补充外部研究。"),
        _option("research", "请先调研", "先确定检索范围，再收集论文和原始图文资料。"),
        _option("hybrid", "材料加补充调研", "以提供的材料为基础，在约定范围内补充。"),
    ], "supplied_only", "决定证据来源；推荐不代表授权。"),
    _brief_question("audience", "听众是谁，对这个领域熟悉到什么程度，主要关心什么？"),
    _brief_question("talk_timing", "希望讲多久，是否包括问答？用于现场讲述还是独立阅读？"),
    _brief_question("style_intent", "希望是什么视觉风格，有指定的模板或参考图吗？也可以授权我推荐。"),
    _brief_question("content_boundaries", "哪些内容或原图必须保留，有哪些不能展示或不能改动？没有特殊限制也请说明。"),
]


DENSITY_QUESTIONS = [
    _question("delivery_mode", "delivery_mode", "这份稿子会怎样使用？", [
        _option("live", "现场讲述", "让观众跟上讲述和图示。"),
        _option("reading", "独立阅读", "把必要解释和证据留在页面上。"),
        _option("hybrid", "现场和会后阅读兼用", "同时核对讲述时间与页面完整性。"),
    ], "live", "使用方式影响每页容量。"),
    _brief_question("talk_timing", "扣除问答和演示，净讲述时间有多久？可填 5分钟、90秒或不限。"),
    _brief_question("page_budget", "封面单独保留，计入总页数。全稿页数有硬性要求吗？可填 5、最多5页、3-5 页，或按材料自适应。"),
    _brief_question("content_boundaries", "哪些内容和图表必须直接上屏，哪些可以放在备注？有禁止展示或改动的内容吗？"),
    _question("density_preference", "density_preference", "你希望正文页承载多少信息？", [
        _option("auto", "跟随内容变化", "展示页精简，论证和数据页集中呈现。"),
        _option("visual", "偏重视觉展示", "以单一主视觉为主，通常需要更多页。"),
        _option("balanced", "图文均衡", "一个判断配一组解释和证据。"),
        _option("dense", "高密度评审", "多图、参数表或综合对照，仍需保证可读。"),
    ], "auto", "构图偏好独立于模板和配色。"),
]
DENSITY_FIELDS = [q["field"] for q in DENSITY_QUESTIONS]


def _check_density(decisions):
    try:
        check_preferences(decisions)
    except ValueError as exc:
        raise ClarificationError(str(exc)) from exc


COMPETITION_JUDGING_QUESTION = _question(
    "judging_focus",
    "judging_focus",
    "评委最需要被哪一点说服？也可直接补充评分细则或现场演示限制。",
    [
        _option("research_originality", "科研发现的原创性", "突出科学问题、原创机理与可核验的实验发现。"),
        _option("tech_hardware_breakthrough", "技术装置或工程突破", "突出核心设备结构、关键参数突破与现场实测成果。"),
        _option("application_value", "项目应用与社会价值", "突出真实痛点、落地场景、用户反馈与可推广性。"),
    ],
    "tech_hardware_breakthrough",
    "说服重心会同时决定路演叙事主线和视觉风格推荐。",
)
COMPETITION_JUDGING_QUESTION["allow_free_text"] = True

COMPETITION_BRIEF = {
    "judging_focus": "评委最需要被哪一点说服？有评分细则或现场演示限制吗？",
    "project_proof": "哪一步能现场演示或拿出证据，哪些还只是设想？",
    "creative_direction": "你想用哪种开场和关键画面打动评委？也可以授权我根据证据选择。",
}


def _story_questions(request):
    if not request.get("story_intake") or _competition(request):
        return {}
    decisions = request.get("decisions", {})
    if decisions.get("story_policy") in ("source_order", "paper_order", "preserve"):
        return {}
    fields = {}
    if not decisions.get("academic_goal"):
        fields["takeaway"] = "听众离开时，你最希望他们记住什么，或做出什么决定？"
    fields["strongest_objection"] = "听众最可能质疑哪一点？哪份证据能回应，哪些地方还没有把握？"
    fields["story_direction"] = "你希望采用哪条叙事主线？也可以授权我根据材料决定。"
    return fields


def _competition(request: dict[str, Any]) -> bool:
    decisions = request.get("decisions", {})
    if request.get("route") != "new_deck":
        return False
    if decisions.get("scenario_profile", decisions.get("purpose")) == "creative_competition":
        return True
    return infer_scenario(request["route"], decisions, title=str(request.get("title") or "")) == "creative_competition"


def _add_competition_dependencies(request: dict[str, Any]) -> None:
    if not _competition(request):
        request["question_bank"] = [q for q in request["question_bank"] if q["id"] not in COMPETITION_BRIEF]
        for field in COMPETITION_BRIEF:
            request.get("answers", {}).pop(field, None)
        return
    for field, prompt in COMPETITION_BRIEF.items():
        if field not in _question_ids(request) and not _known_value(request["decisions"], field):
            if field == "judging_focus" and request.get("style_intake"):
                request["question_bank"].append(copy.deepcopy(COMPETITION_JUDGING_QUESTION))
            else:
                request["question_bank"].append(_brief_question(field, prompt))


def _add_academic_dependencies(request: dict[str, Any]) -> None:
    if not request.get("academic_intake"):
        return
    policy = request["decisions"].get("source_policy")
    questions = []
    if policy in {"research", "hybrid"}:
        questions.append(_brief_question("research_scope", "调研聚焦什么问题、哪些领域和年份？希望覆盖到什么深度，有来源限制吗？"))
    if policy in {"supplied_only", "hybrid"}:
        questions.append(_brief_question("material_inventory", "检查已提供文件的内容、角色、原图及来源定位；记录缺失或不可读的材料。", inspect=True))
    inactive = {"research_scope", "material_inventory"} - {q["id"] for q in questions}
    request["question_bank"] = [q for q in request["question_bank"] if q["id"] not in inactive]
    for field in inactive:
        request.get("answers", {}).pop(field, None)
        request["decisions"].pop(field, None)
        request.get("answer_origins", {}).pop(field, None)
    for question in questions:
        if question["id"] not in _question_ids(request) and not _known_value(request["decisions"], question["field"]):
            request["question_bank"].append(question)


def _invalid_academic_text(decisions: dict[str, Any]) -> list[str]:
    fields = {q["field"] for q in ACADEMIC_QUESTIONS if q.get("input_type") == "text"}
    fields.update({"research_scope", "material_inventory", "presentation_identity"})
    return [field for field in fields if field in decisions and
            (not isinstance(decisions[field], str) or not decisions[field].strip())]


def _unanswered_ids(request: dict[str, Any]) -> list[str]:
    answers = request.get("answers", {})
    return [question_id for question_id in _question_ids(request) if question_id not in answers]


def _question_priority(request: dict[str, Any]) -> list[str]:
    decisions = request.get("decisions", {})
    if request.get("style_intake") and not (
            _has_explicit_native_template(decisions) or _has_explicit_image_style(decisions)):
        first = [
            "production_scheme",
            "reconstruction_mode",
            "purpose",
            "report_occasion",
            "academic_goal",
            "judging_focus",
            "visual_style",
            "reference_source",
            "reference_usage",
            "theme_palette",
            "theme_image_source",
            "body_layout_mode",
            "presentation_identity",
        ]
    else:
        first = ['production_scheme', 'reconstruction_mode', 'theme_palette', 'theme_image_source', 'body_layout_mode', 'presentation_identity']
    if request.get("density_intake"):
        return first + ['purpose', 'presentation_mode', 'academic_goal', 'source_policy',
                        'material_inventory', 'research_scope', 'audience', *DENSITY_FIELDS]
    if request.get('academic_intake'):
        return first + ['academic_goal', 'source_policy', 'material_inventory', 'research_scope',
                        'audience', 'talk_timing', 'style_intent', 'content_boundaries']
    return first + ['purpose', 'presentation_mode', 'audience']


def _current_question_ids(request: dict[str, Any], unanswered: list[str]) -> list[str]:
    if "story_direction" in unanswered and any(k not in ("story_direction","recording") for k in unanswered):
        unanswered = [k for k in unanswered if k != "story_direction"]
    if _competition(request) and any(key not in ("creative_direction", "recording") for key in unanswered):
        unanswered = [key for key in unanswered if key != "creative_direction"]
    if request.get("recording_intake"):
        # Ask about capture on its own after the deck decisions, even in a batched UI.
        unanswered = [item for item in unanswered if item != "recording"] or unanswered
    return unanswered[:MAX_QUESTIONS_PER_ROUND]


def _refresh_round(request: dict[str, Any]) -> dict[str, Any]:
    if request.get("density_intake"):
        decisions = request["decisions"]
        if decisions.get("delivery_mode") == "reading" and not _known_value(decisions, "talk_timing"):
            decisions["talk_timing"] = "独立阅读"
            request["question_bank"] = [q for q in request["question_bank"] if q["id"] != "talk_timing"]
        elif decisions.get("delivery_mode") != "reading" and decisions.get("talk_timing") == "独立阅读":
            decisions.pop("talk_timing")
            request["answers"].pop("talk_timing", None)
            if "talk_timing" not in _question_ids(request):
                request["question_bank"].append(copy.deepcopy(DENSITY_QUESTIONS[1]))
        _check_density(decisions)
    _sync_style_selection_state(request)
    _add_native_template_dependencies(request)
    _add_academic_dependencies(request)
    _add_competition_dependencies(request)
    if request.get("story_intake"):
        fields = _story_questions(request)
        for key in {"takeaway","strongest_objection","story_direction"} - fields.keys():
            if key in _question_ids(request):
                request["question_bank"] = [q for q in request["question_bank"] if q["id"] != key]
                request["answers"].pop(key, None)
                request["decisions"].pop(key, None)
        for key, prompt in fields.items():
            if key not in _question_ids(request) and not _known_value(request["decisions"], key):
                request["question_bank"].append(_brief_question(key, prompt))
    scheme = request.get("decisions", {}).get("production_scheme")
    if scheme in PRODUCTION_SCHEMES - {"direct_editable"} and not request["decisions"].get("reconstruction_mode"):
        if "reconstruction_mode" not in _question_ids(request):
            request["question_bank"].insert(0, copy.deepcopy(RECONSTRUCTION_QUESTION))
    priority = _question_priority(request)
    request['question_bank'].sort(key=lambda q: priority.index(q['id']) if q['id'] in priority else len(priority))
    unanswered = _unanswered_ids(request)
    by_id = {str(item["id"]): item for item in request.get("question_bank", []) if isinstance(item, dict)}
    current_ids = _current_question_ids(request, unanswered)
    request["questions"] = [copy.deepcopy(by_id[item]) for item in current_ids]
    request["pending_question_ids"] = unanswered
    request["blocking_question_ids"] = _question_ids(request)
    if not unanswered:
        request["status"] = "confirmed"
        request["confirmed_at"] = request.get("confirmed_at") or _now()
    else:
        request["status"] = "needs_confirmation"
        request.pop("confirmed_at", None)
    request["updated_at"] = _now()
    return request


def build_clarification_request(
    route: str,
    *,
    known: dict[str, Any] | None = None,
    title: str | None = None,
    academic: bool = False,
    story: bool = False,
    density: bool = False,
    offer_recording: bool = False,
    recording_mode: str = "replay",
) -> dict[str, Any]:
    canonical = canonical_route(route)
    known_fields = known or {}
    planned_body_layout_mode(known_fields)
    if "production_scheme" in known_fields and known_fields["production_scheme"] not in PRODUCTION_SCHEMES:
        raise ClarificationError("invalid production_scheme")
    if "reconstruction_mode" in known_fields and known_fields["reconstruction_mode"] not in RECONSTRUCTION_MODES:
        raise ClarificationError("invalid reconstruction_mode")
    if "visual_style" in known_fields and not _is_valid_visual_style_choice(known_fields["visual_style"]):
        raise ClarificationError("invalid visual_style")
    if "recording" in known_fields and known_fields["recording"] not in ("record", "live", "skip"):
        raise ClarificationError("recording must be record, live, or skip")
    if recording_mode not in ("replay", "live"):
        raise ClarificationError("recording mode must be replay or live")
    catalog = QUESTION_CATALOG[canonical]
    if academic:
        invalid = _invalid_academic_text(known_fields)
        if invalid:
            raise ClarificationError(f"academic text fields require non-empty strings: {', '.join(sorted(invalid))}")
        replaced = {q["field"] for q in ACADEMIC_QUESTIONS}
        catalog = ACADEMIC_QUESTIONS + [q for q in catalog if q["field"] not in replaced]
        if known_fields.get("source_policy") not in {None, "supplied_only", "research", "hybrid"}:
            raise ClarificationError("invalid source_policy")
    density = density and canonical in ("new_deck", "paper_deck")
    if density:
        catalog = DENSITY_QUESTIONS + [q for q in catalog if q["field"] not in DENSITY_FIELDS]
        story = True
    recording_intake = offer_recording and canonical in PRODUCTION_ROUTES
    if recording_intake:
        recording_question = LIVE_RECORDING_QUESTION if recording_mode == "live" else REPLAY_RECORDING_QUESTION
        catalog = [*catalog, recording_question]
    question_bank = [
        copy.deepcopy(question)
        for question in catalog
        if not _known_value(known_fields, str(question["field"]))
    ]
    request: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "status": "needs_confirmation" if question_bank else "confirmed",
        "route": canonical,
        "title": title or "EasySlides execution clarification",
        "created_at": _now(),
        "updated_at": _now(),
        "questions": [],
        "question_bank": question_bank,
        "pending_question_ids": [],
        "blocking_question_ids": [],
        "answers": {},
        "decisions": copy.deepcopy(known_fields),
        "assumptions": [],
        "academic_intake": academic,
        "native_template_intake": canonical in {"new_deck", "paper_deck", "template_fill"},
        "theme_image_intake": canonical in {"new_deck", "paper_deck", "template_fill"},
        "body_layout_intake": canonical in {"new_deck", "paper_deck"},
        "style_intake": canonical in STYLE_ROUTES,
    }
    if recording_intake:
        request["recording_intake"] = recording_mode
    if story and canonical in ("new_deck", "paper_deck"):
        request["story_intake"] = True
    if density:
        request["density_intake"] = True
    return _refresh_round(request)


def validate_clarification_request(request: dict[str, Any]) -> dict[str, Any]:
    issues: list[dict[str, str]] = []
    if not isinstance(request, dict):
        return {"schema_version": SCHEMA_VERSION, "status": "fail", "issues": [{"code": "REQUEST-TYPE", "message": "request must be an object"}]}
    if request.get("schema_version") != SCHEMA_VERSION:
        issues.append({"code": "REQUEST-SCHEMA", "message": f"schema_version must be {SCHEMA_VERSION}"})
    try:
        canonical = canonical_route(str(request.get("route", "")))
        if canonical != request.get("route"):
            issues.append({"code": "REQUEST-ROUTE", "message": "route must use its canonical id"})
    except ClarificationError as exc:
        issues.append({"code": "REQUEST-ROUTE", "message": str(exc)})

    bank = request.get("question_bank")
    answers = request.get("answers")
    if not isinstance(bank, list) or not bank:
        if request.get("status") != "confirmed":
            issues.append({"code": "REQUEST-QUESTIONS", "message": "question_bank must be non-empty until confirmed"})
        bank = bank if isinstance(bank, list) else []
    if not isinstance(answers, dict):
        issues.append({"code": "REQUEST-ANSWERS", "message": "answers must be an object"})
        answers = {}

    ids: set[str] = set()
    ordered_ids: list[str] = []
    option_map: dict[str, set[str]] = {}
    for index, question in enumerate(bank):
        path = f"question_bank[{index}]"
        if not isinstance(question, dict):
            issues.append({"code": "QUESTION-TYPE", "message": f"{path} must be an object"})
            continue
        question_id = str(question.get("id", ""))
        if not question_id or question_id in ids:
            issues.append({"code": "QUESTION-ID", "message": f"{path}.id must be unique and non-empty"})
        ids.add(question_id)
        if question_id:
            ordered_ids.append(question_id)
        if question.get("input_type") == "text":
            option_map[question_id] = set()
            continue
        options = question.get("options")
        option_ids: set[str] = set()
        if not isinstance(options, list) or len(options) < 2:
            issues.append({"code": "QUESTION-OPTIONS", "message": f"{path}.options must contain at least two choices"})
        else:
            for option in options:
                if not isinstance(option, dict) or not option.get("id") or not option.get("label"):
                    issues.append({"code": "OPTION-SHAPE", "message": f"{path}.options contains an invalid choice"})
                    continue
                option_ids.add(str(option["id"]))
        recommended = question.get("recommended_option_id")
        if recommended not in option_ids:
            issues.append({"code": "QUESTION-RECOMMENDATION", "message": f"{path}.recommended_option_id must name an option"})
        option_map[question_id] = option_ids

    for question_id, answer in answers.items():
        if question_id not in ids:
            issues.append({"code": "ANSWER-QUESTION", "message": f"answer refers to unknown question {question_id!r}"})
        elif next((q.get("input_type") for q in bank if q.get("id") == question_id), None) == "text":
            if not isinstance(answer, str) or not answer.strip():
                issues.append({"code": "ANSWER-TEXT", "message": "free-text answers must be non-empty strings"})
        elif (
            answer not in option_map.get(question_id, set())
            and not (question_id == "production_scheme" and answer in PRODUCTION_SCHEMES)
            and not (question_id == "theme_image_source" and answer in THEME_IMAGE_SOURCES)
            and not (question_id == "visual_style" and _is_valid_visual_style_choice(answer))
            and not (
                next((q.get("allow_free_text") for q in bank if q.get("id") == question_id), False)
                and isinstance(answer, str)
                and bool(answer.strip())
            )
            and not (
                next((q.get("allow_custom_hex") for q in bank if q.get("id") == question_id), False)
                and _valid_academic_paper_theme(answer)
            )
        ):
            issues.append({"code": "ANSWER-OPTION", "message": f"answer {answer!r} is not valid for {question_id!r}"})

    unanswered = [question_id for question_id in ordered_ids if question_id not in answers]
    status = request.get("status")
    try:
        planned_body_layout_mode(request.get("decisions", {}))
    except ClarificationError as exc:
        issues.append({"code": "BODY-LAYOUT-CHOICE-INVALID", "message": str(exc)})
    if request.get("density_intake"):
        brief = request.get("decisions", {})
        for field in DENSITY_FIELDS:
            if field not in unanswered and not _known_value(brief, field):
                issues.append({"code": "DENSITY-BRIEF", "message": f"missing {field}"})
        try:
            check_preferences(brief)
        except ValueError as exc:
            issues.append({"code": "DENSITY-BRIEF", "message": str(exc)})
    for field in _story_questions(request):
        value = request.get("decisions", {}).get(field)
        if field not in unanswered and (not isinstance(value, str) or not value.strip()):
            issues.append({"code": "STORY-BRIEF", "message": f"missing story decision {field}"})
    if _competition(request):
        for key in COMPETITION_BRIEF:
            value = request.get("decisions", {}).get(key)
            if key not in unanswered and (not isinstance(value, str) or not value.strip()):
                issues.append({"code": "COMPETITION-BRIEF", "message": f"missing competition decision {key}"})
    if (request.get("theme_confirmation_required")
            and not _valid_academic_paper_theme(request.get("decisions", {}).get("theme_palette"))
            and "theme_palette" not in unanswered):
        issues.append({"code": "THEME-CHOICE-MISSING", "message": "the selected template requires a confirmed theme palette"})
    if status == "confirmed" and request.get("route") in PRODUCTION_ROUTES:
        try:
            require_production_decisions(request.get("decisions", {}))
        except ClarificationError as exc:
            issues.append({"code": "PRODUCTION-CHOICE-MISSING", "message": str(exc)})
    if status == "confirmed" and request.get("style_intake"):
        decisions = request.get("decisions", {})
        if not _has_resolved_style(decisions):
            issues.append({"code": "STYLE-CHOICE-MISSING", "message": "confirmed deck request requires an explicit style or template decision"})
        if (decisions.get("visual_style") == "user_template" or _has_user_reference_file(decisions)) and not _known_value(decisions, "reference_usage"):
            issues.append({"code": "REFERENCE-USAGE-MISSING", "message": "user-supplied reference requires reference_usage decision"})
    if request.get("native_template_intake"):
        expected_native = copy.deepcopy(request)
        try:
            _add_native_template_dependencies(expected_native)
            for question in expected_native["question_bank"]:
                if question["id"] not in ids and not _known_value(request.get("decisions", {}), question["field"]):
                    issues.append({"code": "NATIVE-INTAKE-MISSING", "message": f"missing native requirement: {question['field']}"})
        except (ClarificationError, KeyError, OSError, ValueError) as exc:
            issues.append({"code": "NATIVE-INTAKE-INVALID", "message": str(exc)})
    for question in bank:
        if isinstance(question, dict) and question.get("id") in answers:
            if request.get("decisions", {}).get(question.get("field")) != answers[question["id"]]:
                issues.append({"code": "DECISION-ANSWER-MISMATCH", "message": "decisions must match explicit answers"})
    if status not in {"needs_confirmation", "confirmed", "cancelled"}:
        issues.append({"code": "REQUEST-STATUS", "message": "status must be needs_confirmation, confirmed, or cancelled"})
    if status == "confirmed" and unanswered:
        issues.append({"code": "REQUEST-UNANSWERED", "message": "confirmed request still has blocking questions"})
    if request.get("academic_intake"):
        for field in _invalid_academic_text(request.get("decisions", {})):
            issues.append({"code": "ACADEMIC-TEXT", "message": f"{field} requires a non-empty string"})
        expected = copy.deepcopy(request)
        _sync_style_selection_state(expected)
        _add_academic_dependencies(expected)
        required = {q["field"] for q in ACADEMIC_QUESTIONS + expected["question_bank"]}
        if request.get("style_intake"):
            required.discard("style_intent")
            if status == "confirmed":
                required.add("style_intent")
        for field in required:
            if not _known_value(request.get("decisions", {}), field) and field not in ids:
                issues.append({"code": "ACADEMIC-MISSING", "message": f"missing academic requirement: {field}"})
        policy = request.get("decisions", {}).get("source_policy")
        if policy is not None and policy not in {"supplied_only", "research", "hybrid"}:
            issues.append({"code": "ACADEMIC-POLICY", "message": "invalid source_policy"})
    if status == "needs_confirmation" and not unanswered:
        issues.append({"code": "REQUEST-STALE-STATUS", "message": "all questions are answered but status is not confirmed"})

    expected_pending = unanswered
    if request.get("pending_question_ids") != expected_pending:
        issues.append({"code": "REQUEST-PENDING", "message": "pending_question_ids does not match unanswered questions"})
    current_ids = [str(item.get("id")) for item in request.get("questions", []) if isinstance(item, dict)]
    expected_current = _current_question_ids(request, unanswered)
    if current_ids != expected_current:
        issues.append({"code": "REQUEST-ROUND", "message": "questions does not match the current clarification round"})

    return {
        "schema_version": "easyslides.clarification_report.v1",
        "status": "pass" if not issues else "fail",
        "request_status": status,
        "blocking_count": len(unanswered),
        "current_round_count": len(current_ids),
        "issues": issues,
    }


def answer_clarification_request(
    request: dict[str, Any],
    answers: dict[str, str],
    *,
    confirmed_by: str = "user",
) -> dict[str, Any]:
    report = validate_clarification_request(request)
    if report["status"] != "pass":
        raise ClarificationError("cannot answer an invalid clarification request")
    if request.get("status") in TERMINAL_STATUSES:
        raise ClarificationError(f"cannot answer a {request['status']} request")

    by_id = {str(item["id"]): item for item in request["question_bank"]}
    next_answers = dict(request.get("answers", {}))
    recommended_used: set[str] = set()
    for question_id, option_id in answers.items():
        if question_id not in by_id:
            raise ClarificationError(f"unknown question id: {question_id}")
        if by_id[question_id].get("input_type") == "text":
            if not isinstance(option_id, str) or not option_id.strip():
                raise ClarificationError(f"empty text answer for {question_id}")
            next_answers[question_id] = option_id
            continue
        valid_options = {str(option["id"]) for option in by_id[question_id]["options"]}
        if option_id in {"recommended", "recommendation", "按推荐"}:
            option_id = str(by_id[question_id]["recommended_option_id"])
            recommended_used.add(question_id)
        if (
            option_id not in valid_options
            and not (question_id == "production_scheme" and option_id in PRODUCTION_SCHEMES)
            and not (question_id == "theme_image_source" and option_id in THEME_IMAGE_SOURCES)
            and not (question_id == "visual_style" and _is_valid_visual_style_choice(option_id))
            and not (
                by_id[question_id].get("allow_free_text")
                and isinstance(option_id, str)
                and bool(option_id.strip())
            )
            and not (by_id[question_id].get("allow_custom_hex") and _valid_academic_paper_theme(option_id))
        ):
            raise ClarificationError(f"invalid option {option_id!r} for question {question_id!r}")
        next_answers[question_id] = option_id

    if request.get("density_intake"):
        _check_density({**request["decisions"], **next_answers})
    request["answers"] = next_answers
    decisions = dict(request.get("decisions", {}))
    for question in request["question_bank"]:
        question_id = str(question["id"])
        if question_id in next_answers:
            decisions[str(question["field"])] = next_answers[question_id]
    request["decisions"] = decisions
    origins = request.setdefault("answer_origins", {})
    for question_id in answers:
        origin_by = f"{confirmed_by}:recommended" if question_id in recommended_used else confirmed_by
        origins[question_id] = {"by": origin_by, "at": _now()}
    request["last_answered_by"] = confirmed_by
    return _refresh_round(request)


def amend_clarification_request(
    request: dict[str, Any],
    answers: dict[str, str],
    *,
    amended_by: str = "user:amendment",
    reason: str | None = None,
) -> dict[str, Any]:
    """Record an explicit post-confirmation user amendment with an audit trail."""
    if not answers:
        raise ClarificationError("amend requires at least one --answer FIELD=VALUE pair")
    report = validate_clarification_request(request)
    if report["status"] != "pass":
        raise ClarificationError("cannot amend an invalid clarification request")
    if request.get("status") != "confirmed":
        raise ClarificationError(f"cannot amend a {request.get('status')} request; use answer before confirmation")

    updated = copy.deepcopy(request)
    if updated.get("density_intake"):
        for item in DENSITY_QUESTIONS:
            key = item["id"]
            if key in answers and key not in _question_ids(updated):
                updated["question_bank"].append(copy.deepcopy(item))
                updated["answers"][key] = updated["decisions"].get(key)
    by_id = {str(item["id"]): item for item in updated["question_bank"]}
    next_answers = dict(updated.get("answers", {}))
    changes: dict[str, dict[str, Any]] = {}
    for question_id, option_id in answers.items():
        if question_id not in by_id:
            raise ClarificationError(f"unknown question id: {question_id}")
        question = by_id[question_id]
        if question.get("input_type") == "text":
            if not isinstance(option_id, str) or not option_id.strip():
                raise ClarificationError(f"empty text answer for {question_id}")
            resolved_value = option_id
        else:
            valid_options = {str(option["id"]) for option in question["options"]}
            if option_id in {"recommended", "recommendation", "按推荐"}:
                option_id = str(question["recommended_option_id"])
            if (
                option_id not in valid_options
                and not (question_id == "production_scheme" and option_id in PRODUCTION_SCHEMES)
                and not (question_id == "theme_image_source" and option_id in THEME_IMAGE_SOURCES)
                and not (question_id == "visual_style" and _is_valid_visual_style_choice(option_id))
                and not (
                    question.get("allow_free_text")
                    and isinstance(option_id, str)
                    and bool(option_id.strip())
                )
                and not (question.get("allow_custom_hex") and _valid_academic_paper_theme(option_id))
            ):
                raise ClarificationError(f"invalid option {option_id!r} for question {question_id!r}")
            resolved_value = option_id
        previous = next_answers.get(question_id)
        next_answers[question_id] = resolved_value
        changes[str(question["field"])] = {"from": previous, "to": resolved_value}

    updated["answers"] = next_answers
    decisions = dict(updated.get("decisions", {}))
    for question in updated["question_bank"]:
        question_id = str(question["id"])
        if question_id in next_answers:
            decisions[str(question["field"])] = next_answers[question_id]
    updated["decisions"] = decisions
    now = _now()
    origins = updated.setdefault("answer_origins", {})
    for question_id in answers:
        origins[question_id] = {"by": amended_by, "at": now}
    # A revised argument needs a fresh direction. Cosmetic changes do not.
    story_inputs = {"academic_goal", "purpose", "audience", "story_policy", "takeaway",
                    "strongest_objection", "judging_focus", "project_proof", "content_boundaries",
                    "source_policy", "research_scope", "material_inventory"}
    if updated.get("density_intake"):
        story_inputs.update(DENSITY_FIELDS)
    if updated.get("story_intake") and any(
        changes[k]["from"] != changes[k]["to"] for k in story_inputs & changes.keys()
    ):
        for key in ("story_direction", "creative_direction"):
            if key not in answers and key in decisions:
                changes[key] = {"from": decisions.pop(key), "to": None}
                next_answers.pop(key, None)
                origins.pop(key, None)
    updated["last_answered_by"] = amended_by
    amendments = updated.setdefault("amendments", [])
    record: dict[str, Any] = {"at": now, "by": amended_by, "changes": changes}
    if reason:
        record["reason"] = reason
    amendments.append(record)
    return _refresh_round(updated)


def require_confirmed(request_path: str | Path) -> dict[str, Any]:
    path = Path(request_path)
    if not path.exists():
        raise ClarificationError(f"clarification request not found: {path}")
    try:
        request = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ClarificationError(f"cannot read clarification request: {path}") from exc
    report = validate_clarification_request(request)
    if report["status"] != "pass" or request.get("status") != "confirmed":
        raise ClarificationError(
            f"clarification is not confirmed: {path} ({report['blocking_count']} blocking question(s) remain)"
        )
    return request


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build and validate the EasySlides clarification gate.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    catalog = subparsers.add_parser("catalog", help="Print route-specific question templates.")
    catalog.add_argument("--route", default=None, help="Optional route id or alias.")

    init = subparsers.add_parser("init", help="Create a clarification request.")
    init.add_argument("--route", required=True, help="Route id or alias.")
    init.add_argument("--out", required=True, type=Path)
    init.add_argument("--known-json", type=Path, help="JSON object of values already explicitly supplied by the user.")
    init.add_argument("--title")
    init.add_argument("--academic", action="store_true", help="Enable evidence-aware academic intake for a new content task.")
    init.add_argument("--story", action="store_true", help="Resolve the takeaway, objection and narrative direction for new decks.")
    init.add_argument("--density", action="store_true", help="Include story, page limits, reading mode, timing and required content.")
    init.add_argument("--offer-recording", action="store_true",
                      help="Ask separately about optional PowerPoint recording on new presentation routes.")
    init.add_argument("--recording-mode", choices=("replay", "live"), default="replay",
                      help="Capture mode offered with --offer-recording. Live requires visible PowerPoint authoring.")

    validate = subparsers.add_parser("validate", help="Validate a clarification request.")
    validate.add_argument("request", type=Path)
    next_question = subparsers.add_parser('next', help='Prepare one native chat question from unresolved choices; does not answer or open a browser.')
    next_question.add_argument('request', type=Path)

    answer = subparsers.add_parser("answer", help="Apply selected options to a request and advance its round.")
    answer.add_argument("request", type=Path)
    answer.add_argument("--answer", action="append", default=[], help="Answer as QUESTION_ID=OPTION_ID. Repeatable.")
    answer.add_argument("--by", default="user", help="Answer source label.")

    amend = subparsers.add_parser("amend", help="Record an explicit post-confirmation user amendment with an audit trail.")
    amend.add_argument("request", type=Path)
    amend.add_argument("--answer", action="append", default=[], help="Amendment as QUESTION_ID=VALUE. Repeatable.")
    amend.add_argument("--by", default="user:amendment", help="Amendment source label.")
    amend.add_argument("--reason", default=None, help="Optional short reason for the amendment.")

    require = subparsers.add_parser("require", help="Exit successfully only when a request is confirmed.")
    require.add_argument("request", type=Path)

    styles = subparsers.add_parser("styles", help="List scenario-matched style recommendations and preview image paths.")
    styles.add_argument("--route", default="new_deck", help="Route id or alias.")
    styles.add_argument("--scenario", default=None, help="Optional scenario profile or purpose.")
    styles.add_argument("--scheme", default="direct_editable", choices=("direct_editable", "image_full_rebuild", "image_partial_rebuild"))
    styles.add_argument("--judging-focus", default=None, help="Optional competition judging focus.")
    styles.add_argument("--all", action="store_true", help="Show the complete style catalog instead of curated picks.")
    return parser


def next_clarification_question(request: dict[str, Any]) -> dict[str, Any]:
    """Read-only chat adapter: one unresolved question, never a browser handoff."""
    report = validate_clarification_request(request)
    if report['status'] != 'pass':
        raise ClarificationError('repair invalid clarification state before asking the next question')
    if request.get('status') == 'cancelled':
        return {'status': 'cancelled', 'questions': []}
    questions = request.get("questions", [])
    if not questions:
        return {'status': 'ready_for_summary', 'questions': [], 'decisions': request['decisions']}
    question = questions[0]
    planning = (" 先按必显信息试排，单独保留封面等功能页，说明总页数、正文密度、净讲述用时、合页取舍和未解决的限制。"
                if request.get("density_intake") else "")
    if question["id"] == "story_direction":
        return {"status": "needs_answer", "question_id": question["id"], "field": question["field"],
                "instruction": "结合听众、目标、质疑和真实证据，说明推荐的开场、论证顺序、取舍和结尾。只有存在实质分歧时才给备选。记录用户认可的方案或明确授权。" + planning,
                "questions": [{"title": question["prompt"]}]}
    if question["id"] == "creative_direction":
        return {"status": "needs_answer", "question_id": question["id"], "field": question["field"],
                "instruction": "结合评审标准和已有证据，先提出两个不同的开场和关键画面，再请用户选择或授权。" + planning,
                "questions": [{"title": question["prompt"]}]}
    if question.get('input_type') == 'text':
        return {'status': 'needs_material_inspection' if question.get('agent_inspection') else 'needs_answer',
                'question_id': question['id'], 'field': question['field'],
                'instruction': question['prompt'],
                'questions': [] if question.get('agent_inspection') else [{'title': question['prompt']}]}
    options = sorted(question['options'], key=lambda o: o['id'] != question['recommended_option_id'])
    labels = [f"{o['label']}{'（推荐）' if o['id'] == question['recommended_option_id'] else ''}：{o['impact']}" for o in options]
    title = question['prompt']
    if question['id'] in ('production_scheme', 'reconstruction_mode'):
        title += ' Token 与耗时为相对估计，随任务复杂度变化；如需生图，另有生成阶段和用量。'
    result = {'status': 'needs_answer', 'question_id': question['id'], 'field': question['field'],
              'option_ids': [o['id'] for o in options],
              'questions': [{'title': title, 'options': labels}]}
    if question['id'] == 'visual_style':
        previews = []
        for option in options:
            rel = str(option.get('preview') or '').strip()
            if rel and (REPO_ROOT / rel).is_file():
                previews.append({
                    'option_id': option['id'],
                    'label': option['label'],
                    'relative_path': rel,
                    'path': (REPO_ROOT / rel).as_posix(),
                    'alt': f"{option['label']} 风格预览",
                })
        if previews:
            result['previews'] = previews
        if question.get('recommendation_reason'):
            result['recommendation_reason'] = question['recommendation_reason']
        if question.get('style_library'):
            result['style_library'] = question['style_library']
        if question.get('scenario'):
            result['scenario'] = question['scenario']
        if question.get('delegated'):
            result['instruction'] = (
                "用户希望精简提问、由你给出有依据的方案：先内联展示主推风格和备选方向预览图，"
                "说明推荐理由，用户确认或回复按推荐后直接推进。"
            )
        else:
            result['instruction'] = (
                "先内联展示候选风格预览图与推荐理由，再请用户选择；选查看更多可展开完整风格库，"
                "用户提供自有模板或参考稿时转入保留范围确认。"
            )
    if question['id'] == 'theme_palette' and ACADEMIC_PAPER_THEME_PREVIEW.is_file():
        result['preview'] = {
            'path': ACADEMIC_PAPER_THEME_PREVIEW.as_posix(),
            'alt': '四种主题色与学科配图示意，配色和图片可自由组合。',
        }
    return result


def _parse_answers(values: list[str]) -> dict[str, str]:
    answers: dict[str, str] = {}
    for value in values:
        if "=" not in value:
            raise ClarificationError(f"answer must use QUESTION_ID=OPTION_ID syntax: {value}")
        question_id, option_id = value.split("=", 1)
        if not question_id.strip() or not option_id.strip():
            raise ClarificationError(f"answer contains an empty id: {value}")
        answers[question_id.strip()] = option_id.strip()
    return answers


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "catalog":
            if args.route:
                route = canonical_route(args.route)
                print(json.dumps({"route": route, "questions": QUESTION_CATALOG[route]}, ensure_ascii=False, indent=2))
            else:
                print(json.dumps(QUESTION_CATALOG, ensure_ascii=False, indent=2))
            return 0
        if args.command == "init":
            known = _read_json(args.known_json) if args.known_json else {}
            request = build_clarification_request(args.route, known=known, title=args.title,
                                                  academic=args.academic, story=args.story, density=args.density, offer_recording=args.offer_recording,
                                                  recording_mode=args.recording_mode)
            _write_json(args.out, request)
            print(json.dumps(request, ensure_ascii=False, indent=2))
            return 0
        if args.command == "validate":
            report = validate_clarification_request(_read_json(args.request))
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0 if report["status"] == "pass" else 2
        if args.command == 'next':
            print(json.dumps(next_clarification_question(_read_json(args.request)), ensure_ascii=False, indent=2))
            return 0
        if args.command == "answer":
            request = _read_json(args.request)
            updated = answer_clarification_request(request, _parse_answers(args.answer), confirmed_by=args.by)
            _write_json(args.request, updated)
            print(json.dumps(updated, ensure_ascii=False, indent=2))
            return 0
        if args.command == "amend":
            request = _read_json(args.request)
            updated = amend_clarification_request(
                request,
                _parse_answers(args.answer),
                amended_by=args.by,
                reason=args.reason,
            )
            _write_json(args.request, updated)
            print(json.dumps(updated, ensure_ascii=False, indent=2))
            return 0
        if args.command == "require":
            request = require_confirmed(args.request)
            print(json.dumps({"status": "pass", "route": request["route"], "decisions": request["decisions"]}, ensure_ascii=False, indent=2))
            return 0
        if args.command == "styles":
            decisions: dict[str, Any] = {"production_scheme": args.scheme}
            if args.scenario:
                decisions["scenario_profile"] = args.scenario
            if args.judging_focus:
                decisions["judging_focus"] = args.judging_focus
            payload = recommend_styles(canonical_route(args.route), decisions, show_all=args.all)
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0
    except (ClarificationError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "fail", "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
