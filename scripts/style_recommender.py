#!/usr/bin/env python3
"""Scene-aware style recommendation and preview lookup for EasySlides."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_POLICY_PATH = ROOT / "templates" / "template_policy.json"
IMAGE_REGISTRY_PATH = ROOT / "templates" / "image_references" / "registry.json"

SPECIAL_STYLE_IDS = {"custom_design", "user_template", "show_more_styles"}

NATIVE_TEMPLATE_META: dict[str, dict[str, str]] = {
    "academic_general": {
        "label": "通用学术汇报",
        "impact": "默认推荐模板，支持多主题色与学科主题图，方便展示论文原图、数据图表和研究结论。",
        "preview": "assets/readme/previews/template-academic-general.webp",
    },
    "literature_minimal": {
        "label": "极简文献解读",
        "impact": "蓝白克制、留白舒展，适合精简组会或单篇文献精读。",
        "preview": "assets/readme/previews/template-literature-minimal.webp",
    },
    "academic_scqa": {
        "label": "SCQA 问题导向",
        "impact": "蓝青结构化框架，适合强逻辑论证、技术答辩与阶段评审。",
        "preview": "assets/readme/previews/template-academic-scqa.webp",
    },
    "academic_classic": {
        "label": "经典学术蓝",
        "impact": "沉稳中性科研版式，适合常规学术交流、课程汇报和研究进展。",
        "preview": "assets/readme/previews/template-academic-classic.webp",
    },
    "defense_topnav": {
        "label": "学术蓝顶部导航答辩",
        "impact": "顶部动态章节导航，进度一目了然，适合正式毕业答辩和专家质询。",
        "preview": "assets/readme/previews/template-defense-topnav.webp",
    },
    "defense_leftnav": {
        "label": "紧凑左侧导航答辩",
        "impact": "左侧目录高亮且支持多配色，适合长章节硕博答辩。",
        "preview": "assets/readme/previews/template-defense-leftnav.webp",
    },
    "nsfc_defense": {
        "label": "国自然/基金高密度答辩",
        "impact": "适合项目申报、开题和结题汇报中的密集论证、技术路线与成果汇总。",
        "preview": "assets/readme/previews/template-nsfc-defense.webp",
    },
    "thu_speech": {
        "label": "紫蓝图导演讲风",
        "impact": "大图与强视觉节奏，适合大会主旨演讲、公开汇报或形象展示。",
        "preview": "assets/readme/previews/template-thu-speech.webp",
    },
}

DELEGATION_HINTS = (
    "你看着办",
    "看着办",
    "你决定",
    "你来定",
    "你来选",
    "授权你",
    "帮我挑",
    "帮我选",
    "直接推荐",
    "做得高级",
    "高级一点",
)


def load_template_policy(root: Path = ROOT) -> dict[str, Any]:
    return json.loads((root / "templates" / "template_policy.json").read_text(encoding="utf-8"))


def official_native_template_ids(root: Path = ROOT) -> list[str]:
    policy = load_template_policy(root)
    return list(policy.get("official_template_ids", []))


def default_native_template_id(root: Path = ROOT) -> str:
    policy = load_template_policy(root)
    template_id = str(policy["default_native_template_id"])
    if template_id not in policy["official_template_ids"]:
        raise ValueError("default_native_template_id must be in official_template_ids")
    return template_id


def load_image_reference_styles(root: Path = ROOT) -> list[dict[str, Any]]:
    registry_path = root / "templates" / "image_references" / "registry.json"
    data = json.loads(registry_path.read_text(encoding="utf-8-sig"))
    items: list[dict[str, Any]] = []
    for entry in data.get("templates", []):
        if not isinstance(entry, dict) or not entry.get("id"):
            continue
        preview_rel = f"templates/image_references/{entry['preview']}" if entry.get("preview") else ""
        image_rel = f"templates/image_references/{entry['image']}" if entry.get("image") else ""
        items.append(
            {
                "id": str(entry["id"]),
                "label": str(entry.get("name") or entry["id"]),
                "impact": str(entry.get("style_summary") or "图片参考库视觉风格。"),
                "preview": preview_rel,
                "image": image_rel,
                "slide_count": entry.get("slide_count"),
                "kind": "image_reference",
            }
        )
    return items


def image_reference_style_map(root: Path = ROOT) -> dict[str, dict[str, Any]]:
    return {item["id"]: item for item in load_image_reference_styles(root)}


def looks_delegated(decisions: dict[str, Any]) -> bool:
    if decisions.get("delegate_style") or decisions.get("style_mode") == "delegate":
        return True
    text = " ".join(
        str(decisions.get(key) or "")
        for key in ("style_intent", "academic_goal", "creative_direction")
    )
    return any(hint in text for hint in DELEGATION_HINTS)


def infer_scenario(
    route: str,
    decisions: dict[str, Any],
    *,
    title: str = "",
) -> str:
    profile = str(decisions.get("scenario_profile") or "").strip()
    if profile in {
        "creative_competition",
        "thesis_defense",
        "proposal_or_fund",
        "single_paper_report",
        "multi_paper_review",
        "conference_talk",
        "lab_progress",
        "workshop_training",
    }:
        return "single_paper_report" if profile == "multi_paper_review" else profile

    purpose = str(decisions.get("purpose") or "").strip()
    if purpose in {
        "creative_competition",
        "thesis_defense",
        "proposal_or_fund",
        "project_report",
        "teaching",
        "outreach",
    }:
        return purpose

    occasion = str(decisions.get("report_occasion") or "").strip()
    if occasion == "formal_defense":
        return "thesis_defense"
    if occasion == "proposal_review":
        return "proposal_or_fund"
    if occasion == "conference_talk":
        return "conference_talk"
    if occasion == "group_meeting":
        return "single_paper_report"

    corpus = " ".join(
        str(x or "")
        for x in (
            decisions.get("academic_goal"),
            decisions.get("judging_focus"),
            decisions.get("takeaway"),
            decisions.get("style_intent"),
            title,
        )
    )
    if any(k in corpus for k in ("挑战杯", "创意竞赛", "竞赛路演", "国赛", "互联网+", "大创", "路演")):
        return "creative_competition"
    if any(k in corpus for k in ("毕业答辩", "学位答辩", "硕士答辩", "博士答辩", "硕博答辩", "正式答辩", "盲审")):
        return "thesis_defense"
    if any(k in corpus for k in ("国自然", "重点研发", "基金", "开题", "申报", "结题")):
        return "proposal_or_fund"
    if any(k in corpus for k in ("学术会议", "大会报告", "会议报告", "主旨演讲")):
        return "conference_talk"
    if any(k in corpus for k in ("组会", "文献汇报", "文献解读", "论文汇报", "论文精读")):
        return "single_paper_report"

    if route == "paper_deck":
        return "single_paper_report"
    return "general_academic"


def _with_preview(option: dict[str, Any], root: Path) -> dict[str, Any]:
    out = dict(option)
    rel = str(out.get("preview") or "").strip()
    if rel and (root / rel).is_file():
        out["preview"] = rel
        out["preview_exists"] = True
    else:
        out.pop("preview", None)
        out["preview_exists"] = False
    return out


def _native_option(template_id: str, root: Path, *, impact_override: str | None = None) -> dict[str, Any]:
    meta = NATIVE_TEMPLATE_META.get(
        template_id,
        {"label": template_id, "impact": "官方原生可编辑模板。", "preview": ""},
    )
    return _with_preview(
        {
            "id": template_id,
            "label": meta["label"],
            "impact": impact_override or meta["impact"],
            "kind": "native_template",
            "template_id": template_id,
            "preview": meta.get("preview", ""),
        },
        root,
    )


def _image_option(entry: dict[str, Any], root: Path, *, impact_override: str | None = None) -> dict[str, Any]:
    return _with_preview(
        {
            "id": entry["id"],
            "label": entry["label"],
            "impact": impact_override or entry["impact"],
            "kind": "image_reference",
            "reference_style_id": entry["id"],
            "preview": entry.get("preview", ""),
            "image": entry.get("image", ""),
        },
        root,
    )


def _competition_focus_kind(decisions: dict[str, Any]) -> str:
    focus = str(decisions.get("judging_focus") or "").strip()
    if focus == "tech_hardware_breakthrough" or any(
        k in focus for k in ("装置", "设备", "技术", "工程", "硬件", "原型", "突破")
    ):
        return "tech_hardware_breakthrough"
    if focus == "application_value" or any(
        k in focus for k in ("应用", "社会", "商业", "落地", "场景", "用户", "体验")
    ):
        return "application_value"
    if focus == "research_originality" or any(
        k in focus for k in ("科研", "原创", "机理", "科学", "发现", "论文")
    ):
        return "research_originality"
    return "general"


def recommend_styles(
    route: str,
    decisions: dict[str, Any],
    *,
    show_all: bool = False,
    title: str = "",
    root: Path = ROOT,
) -> dict[str, Any]:
    """Return scenario-matched style options, recommendation, and preview paths."""
    scenario = infer_scenario(route, decisions, title=title)
    scheme = str(decisions.get("production_scheme") or "direct_editable")
    delegated = looks_delegated(decisions)
    style_hint = str(decisions.get("style_intent") or "")

    if scheme in {"image_full_rebuild", "image_partial_rebuild"}:
        return _recommend_image_styles(
            scenario,
            decisions,
            show_all=show_all,
            delegated=delegated,
            style_hint=style_hint,
            root=root,
        )
    return _recommend_native_styles(
        scenario,
        decisions,
        show_all=show_all,
        delegated=delegated,
        style_hint=style_hint,
        root=root,
    )


def _recommend_native_styles(
    scenario: str,
    decisions: dict[str, Any],
    *,
    show_all: bool,
    delegated: bool,
    style_hint: str,
    root: Path,
) -> dict[str, Any]:
    official_ids = official_native_template_ids(root)
    default_id = default_native_template_id(root)

    curated: list[str]
    recommended_id: str
    reason: str
    include_custom = False
    impact_overrides: dict[str, str] = {}

    if scenario == "thesis_defense":
        curated = ["defense_topnav", "defense_leftnav", default_id, "nsfc_defense"]
        recommended_id = "defense_topnav"
        reason = "正式答辩需要清晰的章节进度和专家质询定位，优先推荐导航型答辩模板，同时保留通用学术汇报模板作为开放版面备选。"
    elif scenario == "proposal_or_fund":
        curated = ["nsfc_defense", default_id, "defense_topnav", "academic_scqa"]
        recommended_id = "nsfc_defense"
        reason = "开题与基金申报需要集中展示研究缺口、技术路线和前期成果，优先推荐高密度申报模板，也可选通用学术或导航版式。"
    elif scenario == "creative_competition":
        focus_kind = _competition_focus_kind(decisions)
        include_custom = True
        if focus_kind == "tech_hardware_breakthrough":
            recommended_id = "custom_design"
            curated = ["academic_scqa", default_id, "thu_speech"]
            impact_overrides["academic_scqa"] = "原生可编辑技术答辩，突出设备结构、方案对比与实测结果。"
            impact_overrides[default_id] = "通用学术汇报＋原生自由正文，保留稳定页眉并在正文区按装置自由构图。"
            reason = "面向技术装置突破的竞赛原生稿，推荐根据项目主题定制专属视觉（结合自由正文），或选用技术答辩与图导路演风。"
        elif focus_kind == "research_originality":
            recommended_id = default_id
            curated = [default_id, "academic_scqa", "thu_speech"]
            reason = "面向科研原创性的竞赛汇报，推荐通用学术汇报配合自由正文展示核心实验证据，或直接定制专属项目视觉。"
        else:
            recommended_id = "custom_design"
            curated = [default_id, "thu_speech", "academic_scqa"]
            reason = "竞赛路演需要强辨识度和场景感，推荐按项目主题定制原生视觉风格，也可在通用学术、图导演讲或技术答辩风格中挑选。"
    elif scenario == "project_report":
        curated = ["academic_scqa", default_id, "academic_classic", "thu_speech"]
        recommended_id = "academic_scqa"
        reason = "项目与阶段汇报强调问题、进展和下一步决策，优先推荐 SCQA 问题导向，同时保留通用学术汇报与经典学术蓝。"
    elif scenario == "conference_talk":
        curated = [default_id, "thu_speech", "literature_minimal", "academic_classic"]
        recommended_id = default_id
        reason = "学术会议报告需要图表突出、阅读节奏利落，优先推荐通用学术汇报，也可切换为大图演讲风或极简蓝白风。"
    elif scenario in {"teaching", "outreach"}:
        include_custom = True
        curated = [default_id, "thu_speech", "literature_minimal"]
        recommended_id = default_id
        reason = "教学与公开分享需要清晰的视觉引导和舒展留白，推荐使用通用学术汇报或图导演讲风，也支持按主题定制。"
    else:
        # single_paper_report, lab_progress, general_academic
        curated = [default_id, "literature_minimal", "academic_scqa", "academic_classic"]
        recommended_id = default_id
        reason = "根据论文与科研汇报需求，默认推荐使用通用学术汇报模板，方便展示论文原图与研究结论；你也可以切换为极简、SCQA 或自有模板。"

    if delegated and scenario != "creative_competition":
        include_custom = True
        reason = f"已结合当前场景筛选 1 个主推方向和多个差异明显的原生风格供一次性选定：{reason}"

    if "极简" in style_hint and "literature_minimal" in official_ids:
        recommended_id = "literature_minimal"
    elif "导航" in style_hint and "defense_topnav" in official_ids:
        recommended_id = "defense_topnav"
    elif "紫" in style_hint and "清华" in style_hint and "thu_speech" in official_ids:
        recommended_id = "thu_speech"

    curated = [tid for tid in curated if tid in official_ids]
    ordered_ids = list(curated)
    if show_all:
        for tid in official_ids:
            if tid not in ordered_ids:
                ordered_ids.append(tid)
        include_custom = True

    options: list[dict[str, Any]] = [
        _native_option(tid, root, impact_override=impact_overrides.get(tid))
        for tid in ordered_ids
    ]
    if include_custom:
        custom_opt = {
            "id": "custom_design",
            "label": "根据项目主题定制专属视觉风格",
            "impact": "围绕你的研究对象与证据定制配色和原生自由正文版式，不拘泥于固定模板壳层。",
            "kind": "custom_design",
            "preview_exists": False,
        }
        if recommended_id == "custom_design":
            options.insert(0, custom_opt)
        else:
            options.append(custom_opt)

    options.append(
        {
            "id": "user_template",
            "label": "使用自己的模板或参考稿",
            "impact": "上传或指定你喜欢的 PPT/模板，下一步再决定原样填充、保留壳层、借鉴风格或蒸馏复用。",
            "kind": "user_template",
            "preview_exists": False,
        }
    )
    if not show_all and len(ordered_ids) < len(official_ids):
        options.append(
            {
                "id": "show_more_styles",
                "label": f"查看更多官方模板（全部 {len(official_ids)} 套）",
                "impact": "展开其余官方原生模板及预览图后再决定。",
                "kind": "action",
                "preview_exists": False,
            }
        )

    if recommended_id not in {opt["id"] for opt in options}:
        recommended_id = options[0]["id"]

    return {
        "scenario": scenario,
        "production_scheme": "direct_editable",
        "style_library": "official_native_templates",
        "catalog_total": len(official_ids),
        "expanded": show_all,
        "delegated": delegated,
        "recommended_id": recommended_id,
        "recommendation_reason": reason,
        "options": options,
    }


def _recommend_image_styles(
    scenario: str,
    decisions: dict[str, Any],
    *,
    show_all: bool,
    delegated: bool,
    style_hint: str,
    root: Path,
) -> dict[str, Any]:
    all_styles = load_image_reference_styles(root)
    by_id = {item["id"]: item for item in all_styles}

    curated: list[str]
    recommended_id: str
    reason: str
    impact_overrides: dict[str, str] = {}

    if scenario == "creative_competition":
        focus_kind = _competition_focus_kind(decisions)
        if focus_kind == "application_value":
            curated = ["competition_deep_blue", "zdyf_blue", "afm_dark_blue"]
            recommended_id = "custom_design"
            reason = "面向项目应用与现场价值的路演，推荐结合真实场景定制全新视觉风格；若偏重硬科技展示，也可选用国赛深蓝科技风。"
        else:
            curated = ["competition_deep_blue", "zdyf_blue", "afm_dark_blue"]
            recommended_id = "competition_deep_blue"
            impact_overrides["competition_deep_blue"] = "国赛深蓝科技风，突出设备结构、技术突破与实测成果（青色光带＋金色关键数据）。"
            reason = "面向竞赛与技术突破的整页生图重建，优先推荐国赛深蓝科技风，也可按项目主题定制全新视觉或参考用户优秀作品。"
    elif scenario == "thesis_defense":
        curated = [
            "defense_academic_blue_topnav",
            "defense_dark_blue_leftnav",
            "defense_burgundy_leftnav",
            "proposal_blue_white",
        ]
        recommended_id = "defense_academic_blue_topnav"
        reason = "毕业答辩的整页生图重建优先推荐带章节导航的答辩参考风格，便于评委跟踪进度。"
    elif scenario == "proposal_or_fund":
        curated = ["nsfc_dark_blue", "zdyf_blue", "nsfc_bright_blue_white", "proposal_blue_white"]
        recommended_id = "nsfc_dark_blue"
        reason = "基金与项目申报优先推荐国自然和重点研发系列视觉参考，适合密集技术路线与成果汇总。"
    elif scenario in {"single_paper_report", "conference_talk", "project_report", "lab_progress"}:
        curated = ["afm_dark_blue", "nsfc_bright_blue_white", "nsfc_white_blue", "competition_deep_blue"]
        recommended_id = "afm_dark_blue"
        reason = "科研与论文汇报的图片重建路线推荐深蓝科研报告或清爽蓝白图文分区，也可选择高冲击力的深蓝科技路演风或定制设计。"
    else:
        curated = ["afm_dark_blue", "competition_deep_blue", "nsfc_bright_blue_white", "defense_academic_blue_topnav"]
        recommended_id = "afm_dark_blue"
        reason = "为你挑选了辨识度不同的图片风格参考，可先看预览图再决定，或授权根据项目主题原创全新视觉。"

    if delegated:
        reason = f"已结合场景整理主推风格与几个差异明显的视觉方向（附预览图），确认后即可进入样页验证：{reason}"

    if any(k in style_hint for k in ("深蓝科技", "国赛", "挑战杯")) and "competition_deep_blue" in by_id:
        recommended_id = "competition_deep_blue"
    elif "酒红" in style_hint and "defense_burgundy_leftnav" in by_id:
        recommended_id = "defense_burgundy_leftnav"
    elif "紫" in style_hint and "nsfc_purple" in by_id:
        recommended_id = "nsfc_purple"
        if "nsfc_purple" not in curated:
            curated.insert(0, "nsfc_purple")
    elif "绿" in style_hint and "nsfc_green" in by_id:
        recommended_id = "nsfc_green"
        if "nsfc_green" not in curated:
            curated.insert(0, "nsfc_green")

    curated = [sid for sid in curated if sid in by_id]
    ordered_ids = list(curated)
    if show_all:
        for item in all_styles:
            if item["id"] not in ordered_ids:
                ordered_ids.append(item["id"])

    options: list[dict[str, Any]] = [
        _image_option(by_id[sid], root, impact_override=impact_overrides.get(sid))
        for sid in ordered_ids
    ]
    custom_opt = {
        "id": "custom_design",
        "label": "根据项目主题定制全新视觉风格",
        "impact": "不套用固定参考图，围绕主题、受众和真实证据原创主视觉与配色体系。",
        "kind": "custom_design",
        "preview_exists": False,
    }
    if recommended_id == "custom_design":
        options.insert(0, custom_opt)
    else:
        options.append(custom_opt)

    options.append(
        {
            "id": "user_template",
            "label": "参考用户已有的参考图或优秀作品",
            "impact": "提供你喜欢的参考 PPT 或画面截图，下一步决定忠实重建还是仅借鉴风格。",
            "kind": "user_template",
            "preview_exists": False,
        }
    )
    if not show_all and len(ordered_ids) < len(all_styles):
        options.append(
            {
                "id": "show_more_styles",
                "label": f"查看更多图片风格参考（全部 {len(all_styles)} 套）",
                "impact": "展开全部 14 套图片参考库风格及预览图后再选定。",
                "kind": "action",
                "preview_exists": False,
            }
        )

    if recommended_id not in {opt["id"] for opt in options}:
        recommended_id = options[0]["id"]

    return {
        "scenario": scenario,
        "production_scheme": decisions.get("production_scheme", "image_full_rebuild"),
        "style_library": "image_reference_library",
        "catalog_total": len(all_styles),
        "expanded": show_all,
        "delegated": delegated,
        "recommended_id": recommended_id,
        "recommendation_reason": reason,
        "options": options,
    }


def describe_selected_style(
    decisions: dict[str, Any],
    *,
    root: Path = ROOT,
) -> str:
    """Summarize an explicitly selected style for academic_brief.style_intent."""
    style = str(decisions.get("visual_style") or "").strip()
    template_id = str(decisions.get("template_id") or "").strip()
    ref_style_id = str(decisions.get("reference_style_id") or "").strip()
    ref_usage = str(decisions.get("reference_usage") or "").strip()

    if ref_usage:
        usage_labels = {
            "exact_template_fill": "完整保留原模板，替换内容",
            "keep_brand_redesign_body": "保留品牌、配色和固定元素，重新设计正文",
            "style_inspiration_only": "提炼视觉风格，允许自由发挥",
            "distill_reusable_template": "蒸馏为可反复使用的模板",
            "faithful_editable_rebuild": "将现有页面重建为可编辑的 PowerPoint",
        }
        return f"使用用户参考稿：{usage_labels.get(ref_usage, ref_usage)}"
    if template_id:
        meta = NATIVE_TEMPLATE_META.get(template_id, {})
        label = meta.get("label", template_id)
        return f"使用官方原生模板 {template_id}（{label}）"
    if ref_style_id:
        entry = image_reference_style_map(root).get(ref_style_id, {})
        label = entry.get("label", ref_style_id)
        return f"使用图片风格参考 {ref_style_id}（{label}）"
    if style == "custom_design":
        return "根据项目主题定制专属视觉风格"
    if style == "user_template":
        return "使用用户自有模板或参考稿"
    return style or "按已确认视觉风格执行"
