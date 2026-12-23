from scripts.clarification_gate import (
    answer_clarification_request, build_clarification_request, next_clarification_question,
    validate_clarification_request,
)
from scripts.style_recommender import recommend_styles
from pathlib import Path


def ids(rec):
    return [o["id"] for o in rec["options"]]


def test_startup_documents_require_a_visual_style_choice():
    root = Path(__file__).resolve().parents[1]
    for name in ("SKILL.md", "skills/easyslides/SKILL.md",
                 "skills/easyslides-clarify/SKILL.md", "workflows/routing.md",
                 "references/academic-orchestration.md"):
        assert "visual_style" in (root / name).read_text(encoding="utf-8")
    assert "用户没有指定模板时直接选用" not in (root / "references/default-academic-template.md").read_text(encoding="utf-8")
    assert "未指定模板时使用 `academic_general`" not in (root / "workflows/story-preflight.md").read_text(encoding="utf-8")


def test_group_meeting_recommends_default_and_lists_alternatives():
    rec = recommend_styles("paper_deck", {"production_scheme": "direct_editable", "report_occasion": "group_meeting"})
    assert rec["recommended_id"] == "academic_general"
    assert {"literature_minimal", "user_template", "show_more_styles"} <= set(ids(rec))
    assert rec["options"][0]["preview_exists"]


def test_thesis_defense_recommends_navigation_template():
    rec = recommend_styles("new_deck", {"production_scheme": "direct_editable", "purpose": "thesis_defense"})
    assert rec["recommended_id"] == "defense_topnav"
    assert "academic_general" in ids(rec)


def test_competition_native_offers_custom_and_image_uses_deep_blue():
    d = {"production_scheme": "direct_editable", "purpose": "creative_competition",
         "judging_focus": "tech_hardware_breakthrough"}
    assert recommend_styles("new_deck", d)["recommended_id"] == "custom_design"
    d["production_scheme"] = "image_full_rebuild"
    rec = recommend_styles("new_deck", d)
    assert rec["recommended_id"] == "competition_deep_blue"
    assert rec["style_library"] == "image_reference_library"
    assert rec["options"][0]["preview"].endswith("competition_deep_blue_preview.jpg")


def test_show_all_expands_catalog():
    rec = recommend_styles("new_deck", {"production_scheme": "image_full_rebuild"}, show_all=True)
    assert len([o for o in rec["options"] if o["kind"] == "image_reference"]) == 14


def test_style_is_never_silently_defaulted_in_academic_flow():
    req = build_clarification_request("paper_deck", academic=True, known={
        "production_scheme": "direct_editable", "report_occasion": "group_meeting",
    })
    assert "style_intent" not in req["decisions"]
    assert "visual_style" in req["pending_question_ids"]
    q = next(x for x in req["question_bank"] if x["id"] == "visual_style")
    assert q["recommended_option_id"] == "academic_general"


def test_user_can_choose_other_template_and_it_drives_followups():
    req = build_clarification_request("new_deck", known={
        "production_scheme": "direct_editable", "purpose": "thesis_defense"})
    assert next_clarification_question(req)["question_id"] == "visual_style"
    first = next_clarification_question(req)
    assert first["option_ids"][0] == "defense_topnav"
    req = answer_clarification_request(req, {"visual_style": "defense_leftnav"})
    assert req["decisions"]["template_id"] == "defense_leftnav"
    assert "theme_palette" not in req["pending_question_ids"]


def test_show_more_styles_reopens_with_full_catalog():
    req = build_clarification_request("new_deck", known={
        "production_scheme": "direct_editable", "purpose": "defense"})
    req = answer_clarification_request(req, {"visual_style": "show_more_styles"})
    q = next(x for x in req["questions"] if x["id"] == "visual_style")
    assert {o["id"] for o in q["options"]} >= {"nsfc_defense", "thu_speech", "academic_classic"}


def test_image_route_gets_style_previews():
    req = build_clarification_request("new_deck", known={
        "production_scheme": "image_full_rebuild", "reconstruction_mode": "preserve_complex_images",
        "purpose": "creative_competition", "judging_focus": "tech_hardware_breakthrough"})
    q = next_clarification_question(req)
    while q["question_id"] != "visual_style":
        req = answer_clarification_request(req, {q["question_id"]: "recommended"} if "option_ids" in q else {q["question_id"]: "x"})
        q = next_clarification_question(req)
    assert q["previews"][0]["option_id"] == "competition_deep_blue"
    req = answer_clarification_request(req, {"visual_style": "competition_deep_blue"})
    assert req["decisions"]["reference_style_id"] == "competition_deep_blue"
    assert "template_id" not in req["decisions"]


def test_user_reference_asks_how_to_use_it():
    req = build_clarification_request("new_deck", known={
        "production_scheme": "direct_editable", "reference_pptx": "my.pptx", "purpose": "defense"})
    assert req["decisions"]["visual_style"] == "user_template"
    q = next_clarification_question(req)
    assert q["question_id"] == "reference_usage"
    assert "distill_reusable_template" in q["option_ids"]
    req = answer_clarification_request(req, {"reference_usage": "distill_reusable_template"})
    assert validate_clarification_request(req)["status"] == "pass"


def test_delegation_gets_recommendation_instruction():
    req = build_clarification_request("new_deck", known={
        "production_scheme": "direct_editable", "purpose": "defense", "style_intent": "你看着办，做得高级一点"})
    q = next_clarification_question(req)
    assert q["question_id"] == "visual_style" and "推荐" in q["instruction"]
