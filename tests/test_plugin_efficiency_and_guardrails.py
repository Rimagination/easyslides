"""Tests for EasySlides speedups, batch diagnostics, incremental render, amend, and anti-bypass guards."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest
from PIL import Image
from pptx import Presentation
from pptx.enum.text import MSO_ANCHOR
from pptx.util import Inches

from scripts.academic_build import run_academic_build
from scripts.academic_native_gate import _discover_render_receipt, _discover_review_path, main as academic_gate_main
from scripts.clarification_gate import (
    ClarificationError,
    amend_clarification_request,
    answer_clarification_request,
    build_clarification_request,
    validate_clarification_request,
)
from scripts.render_pptx_png import _build_contact_sheet, _parse_slides_spec, render_pptx_to_png
from scripts.semantic_template_renderer import (
    SemanticTemplateBatchError,
    SlotCapacityBatchError,
    render_deck,
)
from scripts.svg_to_pptx.pptx_cli import check_academic_template_bypass

ROOT = Path(__file__).resolve().parents[1]
ACADEMIC_GENERAL = ROOT / "templates" / "layouts" / "academic_general"


def _minimal_valid_plan() -> dict:
    return {
        "schema_version": "easyslides.deck_plan.v1",
        "template_id": "academic_general",
        "authoring_contract": "academic_native.v1",
        "scenario_profile": "single_paper_report",
        "theme_palette": "technology_blue",
        "academic_brief": {
            "production_scheme": "direct_editable",
            "template_id": "academic_general",
            "theme_palette": "technology_blue",
            "source_policy": "supplied_only",
        },
        "source_map": [
            {"id": "paper", "type": "pdf", "path": "sources/paper.pdf", "title": "Test Paper", "citation": "Doe et al., 2025"}
        ],
        "slides": [
            {
                "page": "P01",
                "role": "cover",
                "layout_id": "cover_blue_band",
                "rhythm": "breathing",
                "action_title": "Test Cover",
                "claim": "Cover",
                "evidence_sources": [{"source_id": "paper", "locator": "p. 1", "kind": "paper_section"}],
                "speaker_note": "Cover note.",
                "slot_payload": {"TITLE": ["Test Deck"], "DATE": "2026年11月"},
            },
            {
                "page": "P02",
                "role": "content",
                "layout_id": "scientific_composition",
                "content_shape": "scientific_composition",
                "rhythm": "dense",
                "action_title": "第一页验证测试结论成立",
                "claim": "验证测试结论一。",
                "evidence_sources": [{"source_id": "paper", "locator": "Table 1, p. 2", "kind": "table"}],
                "speaker_note": "Slide 2 note.",
                "page_brief": {
                    "question": "问题一是什么？",
                    "information_gain": "给出第一项对照。",
                    "visual_rationale": "表格呈现精确数值。",
                },
                "slot_payload": {
                    "CHAPTER_LABEL": "研究背景",
                    "PAGE_TITLE": "第一页验证测试结论成立",
                    "KEY_MESSAGE": "简洁单行提示句。",
                    "SOURCE": "Doe et al., 2025",
                },
                "composition": {
                    "kind": "auto",
                    "reading_task": "lookup_values",
                    "headers": ["方法", "指标"],
                    "rows": [["方法A", "95.2"], ["方法B", "88.1"]],
                    "caption": "方法对照表 (Doe et al., 2025)",
                },
            },
            {
                "page": "P03",
                "role": "content",
                "layout_id": "scientific_composition",
                "content_shape": "scientific_composition",
                "rhythm": "anchor",
                "action_title": "第二页验证条形对比成立",
                "claim": "验证测试结论二。",
                "evidence_sources": [{"source_id": "paper", "locator": "Table 2, p. 3", "kind": "table"}],
                "speaker_note": "Slide 3 note.",
                "page_brief": {
                    "question": "问题二是什么？",
                    "information_gain": "给出第二项比较。",
                    "visual_rationale": "条形图比较幅度。",
                },
                "slot_payload": {
                    "CHAPTER_LABEL": "实验结果",
                    "PAGE_TITLE": "第二页验证条形对比成立",
                    "KEY_MESSAGE": "简洁单行结果提示。",
                },
                "composition": {
                    "kind": "auto",
                    "reading_task": "compare",
                    "unit": "BLEU",
                    "series": [{"label": "模型A", "value": 28.4}, {"label": "模型B", "value": 25.1}],
                    "caption": "翻译质量对比 (Doe et al., 2025)",
                },
            },
            {
                "page": "P04",
                "role": "ending",
                "layout_id": "ending_blue_band",
                "rhythm": "breathing",
                "action_title": "结束页",
                "claim": "致谢",
                "evidence_sources": [{"source_id": "paper", "locator": "Full paper", "kind": "paper_section"}],
                "speaker_note": "感谢垂听。",
                "slot_payload": {"THANK_YOU": "感谢垂听，敬请讨论", "DATE": "2026年11月"},
            },
        ],
    }


def test_semantic_render_batch_collects_all_slide_errors_and_preserves_output_atomically(tmp_path):
    plan = _minimal_valid_plan()
    # Break TWO different slides simultaneously: P02 KEY_MESSAGE overflow + P03 bar label pixel overflow.
    plan["slides"][1]["slot_payload"]["KEY_MESSAGE"] = "超" * 60
    plan["slides"][2]["composition"]["series"][0]["label"] = "非常非常非常长而且会超出宽度上限的模型名称标签"
    plan_path = tmp_path / "deck_plan.json"
    plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    out_dir = tmp_path / "svg_output"
    out_dir.mkdir()
    sentinel = out_dir / "01_cover_blue_band.svg"
    sentinel.write_text("<svg>sentinel</svg>", encoding="utf-8")

    # 1. dry_run (--check-all) reports BOTH errors and never touches out_dir.
    check = render_deck(ACADEMIC_GENERAL, plan_path, out_dir, dry_run=True)
    assert check["status"] == "fail"
    assert check["error_count"] == 2
    assert {err["page"] for err in check["errors"]} == {"P02", "P03"}
    assert any("visual_len=" in err["message"] for err in check["errors"])
    assert any("px" in err["message"] for err in check["errors"])
    assert sentinel.read_text(encoding="utf-8") == "<svg>sentinel</svg>"

    # 2. Normal render raises SemanticTemplateBatchError with BOTH errors and keeps out_dir intact.
    with pytest.raises(SemanticTemplateBatchError) as exc_info:
        render_deck(ACADEMIC_GENERAL, plan_path, out_dir)
    assert len(exc_info.value.errors) == 2
    assert sentinel.read_text(encoding="utf-8") == "<svg>sentinel</svg>"
    assert not (out_dir / "02_scientific_composition.svg").exists()


def test_semantic_render_batch_slot_capacity_errors_subclass_slot_capacity_error(tmp_path):
    plan = _minimal_valid_plan()
    plan["slides"][1]["slot_payload"]["CHAPTER_LABEL"] = "超过五个字的章标题"
    plan["slides"][2]["slot_payload"]["CHAPTER_LABEL"] = "另一个超过五个字"
    plan_path = tmp_path / "deck_plan.json"
    plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    with pytest.raises(SlotCapacityBatchError) as exc_info:
        render_deck(ACADEMIC_GENERAL, plan_path, tmp_path / "svg_output")
    assert len(exc_info.value.errors) == 2


def test_clarify_amend_allows_post_confirmation_update_with_audit_trail():
    req = build_clarification_request("new_deck", known={"production_scheme": "direct_editable"})
    pending = {q["id"]: q["recommended_option_id"] for q in req["question_bank"] if q["id"] not in req["answers"] and "recommended_option_id" in q}
    # Fill remaining free-text/non-option answers if any (e.g. presentation_identity)
    for q in req["question_bank"]:
        if q["id"] not in req["answers"] and q["id"] not in pending:
            pending[q["id"]] = "测试值"
    # Answer in rounds until confirmed
    while req["status"] != "confirmed":
        round_answers = {}
        for q in req["questions"]:
            qid = q["id"]
            if q.get("input_type") == "text":
                round_answers[qid] = "学科：工学；汇报人：省略；单位：省略；日期：2026年11月"
            else:
                round_answers[qid] = q["recommended_option_id"]
        req = answer_clarification_request(req, round_answers, confirmed_by="user:test")

    # Normal answer must still reject confirmed requests.
    with pytest.raises(ClarificationError, match="cannot answer a confirmed request"):
        answer_clarification_request(req, {"theme_palette": "technology_blue"})

    # Amend succeeds, updates decision, keeps status confirmed, and appends audit record.
    amended = amend_clarification_request(
        req,
        {"theme_palette": "technology_blue", "presentation_identity": "学科：工学；汇报人：川柏同学；单位：省略；日期：2026年11月"},
        amended_by="user:message",
        reason="用户补充汇报人并改为科技蓝",
    )
    assert amended["status"] == "confirmed"
    assert amended["decisions"]["theme_palette"] == "technology_blue"
    assert "川柏同学" in amended["decisions"]["presentation_identity"]
    assert len(amended["amendments"]) == 1
    assert amended["amendments"][0]["reason"] == "用户补充汇报人并改为科技蓝"
    assert validate_clarification_request(amended)["status"] == "pass"


def test_academic_build_resolves_confirmed_template():
    from scripts.academic_build import _resolve_template_dir

    assert _resolve_template_dir({"academic_brief": {"template_id": "defense_topnav"}}, None).name == "defense_topnav"
    assert _resolve_template_dir({"decisions": {"template_id": "defense_leftnav"}}, None).name == "defense_leftnav"
    assert _resolve_template_dir({"template_id": "academic_general", "academic_brief": {"template_id": "defense_topnav"}}, None).name == "academic_general"


def test_academic_build_one_shot_check_and_export(tmp_path):
    project = tmp_path / "demo_proj"
    project.mkdir()
    plan = _minimal_valid_plan()
    (project / "deck_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    check = run_academic_build(project, check_only=True)
    assert check["status"] == "pass"
    assert check["slide_count"] == 4
    assert not (project / "svg_output").exists()

    built = run_academic_build(project)
    assert built["status"] == "pass"
    assert built["slide_count"] == 4
    assert built["synced_notes"] == 4
    assert built["blocking_count"] == 0
    assert Path(built["pptx_path"]).is_file()
    assert (project / "deck_execution_lock.json").is_file()
    assert (project / "reports" / "visual_measure_report.json").is_file()


def test_academic_gate_auto_discovers_receipt_and_review(tmp_path):
    project = tmp_path / "proj"
    reports = project / "reports"
    reports.mkdir(parents=True)
    receipt = reports / "rendered_png_report.json"
    receipt.write_text("{}", encoding="utf-8")
    review = reports / "visual_review.json"
    review.write_text("{}", encoding="utf-8")

    assert _discover_render_receipt(project) == receipt
    assert _discover_review_path(project) == review


def test_render_pptx_png_slides_parser_and_contact_sheet(tmp_path):
    assert _parse_slides_spec("1,14") == [1, 14]
    assert _parse_slides_spec("2-4,1,4") == [1, 2, 3, 4]
    assert _parse_slides_spec("") is None
    with pytest.raises(ValueError):
        _parse_slides_spec("0")
    with pytest.raises(ValueError):
        _parse_slides_spec("5-2")

    # Create 3 tiny slide PNGs and stitch a contact sheet.
    slides = []
    for idx, color in enumerate([(20, 60, 120), (40, 120, 80), (120, 40, 60)], start=1):
        p = tmp_path / f"slide_{idx:03d}.png"
        Image.new("RGB", (320, 180), color).save(p, "PNG")
        slides.append(p)
    sheet = _build_contact_sheet(slides, tmp_path / "contact_sheet.png", cols=2, thumb_width=160)
    assert sheet.is_file()
    with Image.open(sheet) as img:
        assert img.width > 320 and img.height > 180

    # Incremental powerpoint mock preserves untouched slide PNGs and passes -Slides.
    pptx_file = tmp_path / "deck.pptx"
    pptx_file.write_bytes(b"fake-pptx")
    out_dir = tmp_path / "rendered"
    out_dir.mkdir()
    untouched = out_dir / "slide_002.png"
    Image.new("RGB", (320, 180), (10, 10, 10)).save(untouched, "PNG")
    untouched_hash = hashlib.sha256(untouched.read_bytes()).hexdigest()

    seen_cmd: list[str] = []

    def fake_runner(cmd, **kwargs):
        seen_cmd.extend(cmd)
        idx_arg = cmd[cmd.index("-Slides") + 1]
        stage = Path(cmd[cmd.index("-OutputDir") + 1])
        for token in idx_arg.split(","):
            Image.new("RGB", (320, 180), (90, 90, 90)).save(stage / f"slide_{int(token):03d}.png", "PNG")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    report = render_pptx_to_png(
        pptx_file,
        out_dir,
        renderer_backend="powerpoint",
        powerpoint_executable=sys.executable,
        powershell_executable=sys.executable,
        runner=fake_runner,
        slides="1,3",
        contact_sheet=tmp_path / "grid.png",
    )
    assert report["status"] == "pass"
    assert "-Slides" in seen_cmd
    assert seen_cmd[seen_cmd.index("-Slides") + 1] == "1,3"
    assert report["rendered_slides"] == [1, 3]
    assert report["files"] == ["slide_001.png", "slide_003.png"]
    assert hashlib.sha256(untouched.read_bytes()).hexdigest() == untouched_hash
    assert Path(report["contact_sheet"]).is_file()


def test_svg_to_pptx_academic_bypass_guardrail_flags_card_soup_and_passes_clean_deck(tmp_path):
    # 1. Clean semantic-rendered academic_general project -> 0 warnings.
    clean_proj = tmp_path / "clean"
    clean_proj.mkdir()
    (clean_proj / "deck_plan.json").write_text(json.dumps(_minimal_valid_plan(), ensure_ascii=False), encoding="utf-8")
    built = run_academic_build(clean_proj)
    assert built["status"] == "pass"
    clean_svgs = sorted((clean_proj / "svg_output").glob("*.svg"))
    assert check_academic_template_bypass(clean_proj, clean_svgs) == []

    # 2. Hand-written card-soup SVG bypassing semantic-render -> flags all 3 signals.
    dirty_proj = tmp_path / "dirty"
    svg_dir = dirty_proj / "svg_output"
    svg_dir.mkdir(parents=True)
    (dirty_proj / "deck_plan.json").write_text(
        json.dumps({"template_id": "academic_general", "authoring_contract": "academic_native.v1"}),
        encoding="utf-8",
    )
    rects = "".join(f'<rect x="20" y="{i*70}" width="300" height="60" rx="8" fill="#EEF5F9"/>' for i in range(7))
    texts = "".join(f'<text x="30" y="{i*20}" font-size="12">密密麻麻的小字卡片说明段落{i}</text>' for i in range(5))
    bad_svg = svg_dir / "01_slide.svg"
    bad_svg.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">{rects}{texts}</svg>', encoding="utf-8")

    warnings = check_academic_template_bypass(dirty_proj, [bad_svg])
    assert len(warnings) == 3
    assert any("render_manifest.json" in w for w in warnings)
    assert any("rounded-card" in w for w in warnings)
    assert any("undersized body text" in w for w in warnings)

    # 3. Non-academic project stays unaffected.
    other_proj = tmp_path / "other"
    other_svg_dir = other_proj / "svg_output"
    other_svg_dir.mkdir(parents=True)
    other_svg = other_svg_dir / "01_slide.svg"
    other_svg.write_text(bad_svg.read_text(encoding="utf-8"), encoding="utf-8")
    assert check_academic_template_bypass(other_proj, [other_svg]) == []
