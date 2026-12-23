import copy
import json
import pytest

from scripts.clarification_gate import (
    build_clarification_request, answer_clarification_request, next_clarification_question,
    amend_clarification_request, require_confirmed, ClarificationError,
)
from scripts.density_plan import review_density, _pptx_text
from scripts.story_review import story_review
from scripts.deck_execution_lock import build_deck_execution_lock, validate_deck_execution_lock
from scripts.image_acquisition import _review_full_slide_content, ImageAcquisitionError


def brief(**kwargs):
    return dict(dict(purpose="project_report", production_scheme="image_full_rebuild",
                     reconstruction_mode="full_vector", story_policy="source_order",
                     audience="peers", canvas_format="16:9", delivery_mode="live", talk_timing="2分钟",
                     density_preference="auto", page_budget="3", content_boundaries="保留所有实测值",
                     visual_style="custom_design"), **kwargs)


def outline(**kwargs):
    return dict(decisions=brief(**kwargs), content_units=[
        dict(id=str(i), text=f"要点{i}", topic=str(i), seconds=20, kind=k)
        for i, k in enumerate(["figure", "figure", "table", "metric", "method", "table"])])


def assigned(**kwargs):
    plan = outline(**kwargs)
    report = review_density(plan)
    plan["slides"] = [dict(p, on_screen=[plan["content_units"][int(k)]["text"] for k in p["unit_ids"]])
                      for p in report["suggested"]]
    return plan


def codes(result):
    return {i["code"] for i in result["issues"]}


def test_density_clarification_uses_prior_answers_and_reopens_changed_direction(tmp_path):
    known = brief(story_policy="restructure", takeaway="要点", strongest_objection="来源")
    known.pop("page_budget")
    req = build_clarification_request("new_deck", density=True, known=known)
    assert next_clarification_question(req)["field"] == "page_budget"
    with pytest.raises(ClarificationError):
        answer_clarification_request(req, {"page_budget": "0"})
    req = answer_clarification_request(req, {"page_budget": "最多5页", "story_direction": "按证据展开"})
    path = tmp_path/"clarification_request.json"
    path.write_text(json.dumps(req), encoding="utf8")
    assert require_confirmed(path)["density_intake"]
    changed = amend_clarification_request(req, {"density_preference": "dense"})
    assert next_clarification_question(changed)["field"] == "story_direction"
    assert "合页取舍" in next_clarification_question(changed)["instruction"]
    assert "story_direction" not in changed["decisions"]


def test_reading_skips_timing_but_reopens_for_live_delivery():
    known = brief(delivery_mode="reading")
    known.pop("talk_timing")
    req = build_clarification_request("new_deck", known=known, density=True)
    assert req["status"] == "confirmed"
    changed = amend_clarification_request(req, {"delivery_mode": "live"})
    assert next_clarification_question(changed)["field"] == "talk_timing"
    assert review_density(outline(delivery_mode="reading", talk_timing="1秒"))["total_seconds"] == 0


def test_paper_and_competition_can_share_capacity_intake():
    paper = build_clarification_request("paper_deck", academic=True, density=True)
    keys = paper["pending_question_ids"]
    for k in ("talk_timing", "content_boundaries", "page_budget", "delivery_mode", "density_preference"):
        assert keys.count(k) == 1
    req = build_clarification_request("new_deck", density=True, known=brief(purpose="creative_competition"))
    assert req["pending_question_ids"] == ["judging_focus", "project_proof", "creative_direction"]


def test_same_information_different_counts_and_independent_time_budget():
    for n in (3, 5):
        plan = outline(page_budget=n)
        before = copy.deepcopy(plan)
        report = review_density(plan)
        assert report["status"] == "pass" and len(report["pages"]) == n
        assert report["total_seconds"] == 120 and plan == before
        assert [k for p in report["pages"] for k in p["unit_ids"]] == [str(i) for i in range(6)]
    report = review_density(outline(page_budget="<=2", talk_timing="90秒"))
    assert report["minimum_pages"] == 3 and len(report["suggested"]) == 3
    assert codes(report) == {"DENSITY-BUDGET", "DENSITY-TIME"}
    assert report["status"] == "fail"
    assert review_density(outline(page_budget="3-4"))["status"] == "pass"


def test_layout_preferences_respect_fixed_shell_and_no_auto_shrinking():
    def count(style):
        plan = outline(page_budget="自适应", density_preference=style)
        plan["content_units"][0]["standalone"] = True
        pages = review_density(plan)["pages"]
        assert pages[0]["unit_ids"] == ["0"]
        return len(pages)
    assert count("visual") > count("dense")
    plan = outline()
    plan["content_units"][0]["text"] = "信息" * 200
    assert "DENSITY-INPUT" in codes(review_density(plan))


def test_qualifier_cannot_be_split_from_result():
    plan = outline(page_budget=2)
    plan["content_units"] = [dict(id=i, text=i, kind="method") for i in "abc"]
    plan["content_units"][0]["keep_with_next"] = True
    assert review_density(plan)["pages"][0]["unit_ids"] == ["a","b"]
    plan["slides"] = [dict(unit_ids=["a"], on_screen="a"), dict(unit_ids=["b","c"], on_screen="bc")]
    assert "DENSITY-SPLIT" in codes(review_density(plan))
    plan["content_units"][0]["standalone"] = True
    assert "DENSITY-INPUT" in codes(review_density(plan))


@pytest.mark.parametrize("style", ["visual", "auto", "balanced", "dense"])
def test_cover_is_reserved_even_when_over_budget(style):
    plan = outline(page_budget=2, density_preference=style)
    plan["content_units"] = [dict(id="intro", role="cover", text="火星制氧", seconds=8),
                             dict(id="a", text="需求", kind="figure"),
                             dict(id="b", text="技术", kind="table")]
    report = review_density(plan)
    assert report["status"] == "pass"
    assert report["reserved_pages"] == report["content_pages"] == 1
    cover, body = report["pages"]
    assert cover["unit_ids"] == ["intro"] and cover["density"] is None and cover["seconds"] == 8
    assert body["unit_ids"] == ["a","b"] and body["density"] == "L4"
    plan["decisions"]["page_budget"] = "最多1页"
    plan["slides"] = [dict(role="cover", unit_ids=["intro","a","b"], on_screen="火星制氧 需求 技术")]
    failed = review_density(plan)
    assert {"DENSITY-BUDGET", "DENSITY-SHELL", "DENSITY-CAPACITY"} <= codes(failed)
    assert failed["minimum_pages"] == 2 and failed["suggested"][0] == cover


def test_no_automatic_cover_for_body_only_projects_and_no_folding_into_chapter():
    plan = outline(page_budget=3)
    plan["content_units"] = [dict(id="a", text="需求"), dict(id="b", text="技术", role="chapter"),
                             dict(id="c", text="原理")]
    report = review_density(plan)
    assert [p["role"] for p in report["pages"]] == ["content","chapter","content"]
    assert report["minimum_pages"] == 3
    plan["content_units"][0]["keep_with_next"] = True
    assert "DENSITY-INPUT" in codes(review_density(plan))


def test_missing_value_cannot_be_hidden_in_an_image_name_or_longer_number():
    plan = outline(page_budget=1)
    plan.update(content_units=[dict(id="rate", text="12 克/小时")],
                slides=[dict(unit_ids=["rate"], composition=dict(path="12 克/小时", text="112 克/小时"))])
    assert "DENSITY-VISIBLE" in codes(review_density(plan))


def test_adaptive_timing_distinguishes_estimates_from_explicit_seconds():
    plan = outline(talk_timing="1分钟")
    plan["content_units"][0].pop("seconds")
    report = review_density(plan)
    assert report["status"] == "pass" and report["time_estimated"]
    assert "DENSITY-TIME" in codes(report)


def test_story_catches_missing_items_notes_and_lock_drift():
    plan = assigned()
    req = build_clarification_request("new_deck", known=plan["decisions"], density=True)
    assert story_review(plan, request=req)["status"] == "pass"
    lock = build_deck_execution_lock(plan)
    plan["slides"][0]["notes"] = plan["slides"][0].pop("on_screen")
    assert "DENSITY-VISIBLE" in codes(story_review(plan, request=req))
    plan["slides"][0]["unit_ids"].pop()
    assert "DENSITY-COVERAGE" in codes(story_review(plan, request=req))
    assert "EXEC-LOCK-STORY" in codes(validate_deck_execution_lock(plan, lock))
    plan.pop("content_units")
    assert "DENSITY-INPUT" in codes(story_review(plan, request=req))


def test_generated_batch_checks_its_physical_page_before_call(tmp_path):
    plan = assigned()
    req = build_clarification_request("new_deck", known=plan["decisions"], density=True)
    (tmp_path/"deck_plan.json").write_text(json.dumps(plan), encoding="utf8")
    (tmp_path/"clarification_request.json").write_text(json.dumps(req), encoding="utf8")
    item = dict(page=2, prompt=" ".join(plan["slides"][1]["on_screen"]))
    manifest = dict(items=[item], pagination={"total": 3})
    path = tmp_path/"generation"/"images.json"
    _review_full_slide_content(path, manifest)
    item["prompt"] = "省略必显文字"
    with pytest.raises(ImageAcquisitionError, match="DENSITY-VISIBLE"):
        _review_full_slide_content(path, manifest)


def test_pptx_audit_checks_physical_order_and_excludes_notes(tmp_path):
    from pptx import Presentation
    plan = assigned()
    doc = Presentation()
    for p in plan["slides"]:
        slide = doc.slides.add_slide(doc.slide_layouts[6])
        slide.shapes.add_textbox(0, 0, 500000, 500000).text = " ".join(p["on_screen"])
        slide.notes_slide.notes_text_frame.text = "要点0"
    out = tmp_path/"original.pptx"
    doc.save(out)
    assert review_density(plan, visible=_pptx_text(out))["status"] == "pass"
    order = doc.slides._sldIdLst
    order.append(order[0])
    doc.save(out)
    assert "DENSITY-VISIBLE" in codes(review_density(plan, visible=_pptx_text(out)))
