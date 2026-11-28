"""Regression tests for notesMaster theme isolation, layout validation, and QA leak checks."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

from scripts.academic_qa_gate import find_leaked_tool_names, run_academic_qa
from scripts.svg_to_pptx.pptx_builder import _ensure_notes_master, _rel_targets, create_pptx_with_native_svg
from scripts.svg_to_pptx.pptx_notes import create_notes_master_rels_xml
from scripts.validate_pptx_text_layout import validate_pptx_text_layout


ROOT = Path(__file__).resolve().parents[1]


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        env=dict(os.environ),
    )


class NotesMasterLayoutAndQaRegressionTests(unittest.TestCase):
    def test_notes_master_uses_independent_theme2_and_writes_notes_master_id_lst_in_compact_xml(self):
        svg = """<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 1280 720">
  <rect x="0" y="0" width="1280" height="720" fill="#FFFFFF"/>
  <text x="80" y="120" data-pptx-textbox="true" data-pptx-box-x="80" data-pptx-box-y="80"
        data-pptx-box-w="600" data-pptx-box-h="60" font-family="Arial" font-size="28" fill="#18212B">Slide Title</text>
</svg>"""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            svg_path = tmp_path / "slide_01.svg"
            svg_path.write_text(svg, encoding="utf-8")
            pptx_path = tmp_path / "notes_test.pptx"

            ok = create_pptx_with_native_svg(
                [svg_path],
                pptx_path,
                use_native_shapes=True,
                notes={"slide_01": "Speaker note verifying notesMaster independence."},
                enable_notes=True,
                verbose=False,
            )
            self.assertTrue(ok)

            # Without notes enabled, neither notesMaster1.xml nor theme2.xml is emitted.
            no_notes_pptx = tmp_path / "no_notes.pptx"
            self.assertTrue(
                create_pptx_with_native_svg([svg_path], no_notes_pptx, use_native_shapes=True, enable_notes=False, verbose=False)
            )
            with zipfile.ZipFile(no_notes_pptx, "r") as zf_nn:
                self.assertNotIn("ppt/notesMasters/notesMaster1.xml", zf_nn.namelist())
                self.assertNotIn("ppt/theme/theme2.xml", zf_nn.namelist())

            with zipfile.ZipFile(pptx_path, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("ppt/notesMasters/notesMaster1.xml", names)
                self.assertIn("ppt/notesMasters/_rels/notesMaster1.xml.rels", names)
                self.assertIn("ppt/theme/theme1.xml", names)
                self.assertIn("ppt/theme/theme2.xml", names)

                pres_xml = zf.read("ppt/presentation.xml").decode("utf-8")
                pres_rels = zf.read("ppt/_rels/presentation.xml.rels").decode("utf-8")
                notes_rels = zf.read("ppt/notesMasters/_rels/notesMaster1.xml.rels").decode("utf-8")
                content_types = zf.read("[Content_Types].xml").decode("utf-8")

            self.assertIn("<p:notesMasterIdLst", pres_xml)
            self.assertIn("<p:notesMasterId", pres_xml)
            self.assertIn('Target="../theme/theme2.xml"', notes_rels)
            self.assertNotIn('Target="../theme/theme1.xml"', notes_rels)
            self.assertIn("relationships/notesMaster", pres_rels)
            self.assertIn('PartName="/ppt/notesMasters/notesMaster1.xml"', content_types)
            self.assertIn('PartName="/ppt/theme/theme2.xml"', content_types)

            # Verify idempotency on repeated _ensure_notes_master calls (including single-quoted Content_Types).
            extract_dir = tmp_path / "idempotent"
            with zipfile.ZipFile(pptx_path, "r") as zf:
                zf.extractall(extract_dir)
            ct_single = (extract_dir / "[Content_Types].xml").read_text(encoding="utf-8").replace('"', "'")
            ct_after = _ensure_notes_master(extract_dir, ct_single)
            self.assertEqual(ct_after.count("/ppt/theme/theme2.xml"), 1)
            self.assertEqual(ct_after.count("/ppt/notesMasters/notesMaster1.xml"), 1)
            pres_after = (extract_dir / "ppt" / "presentation.xml").read_text(encoding="utf-8")
            self.assertEqual(pres_after.count("<p:notesMasterIdLst"), 1)

            # Validate full ECMA-376 roundtrip via scripts/office/unpack.py + pack.py --validate true.
            unpacked_dir = tmp_path / "unpacked"
            roundtrip_pptx = tmp_path / "roundtrip.pptx"
            unpack_res = _run_cli("scripts/office/unpack.py", str(pptx_path), str(unpacked_dir))
            self.assertEqual(unpack_res.returncode, 0, unpack_res.stdout + unpack_res.stderr)
            pack_res = _run_cli(
                "scripts/office/pack.py",
                str(unpacked_dir),
                str(roundtrip_pptx),
                "--original",
                str(pptx_path),
                "--validate",
                "true",
            )
            self.assertEqual(pack_res.returncode, 0, pack_res.stdout + pack_res.stderr)
            self.assertIn("All validations PASSED!", pack_res.stdout)

    def test_notes_master_clones_theme_rels_avoids_handout_theme_and_preserves_existing_rels(self):
        with tempfile.TemporaryDirectory() as tmp:
            extract_dir = Path(tmp) / "pkg"
            (extract_dir / "ppt" / "theme" / "_rels").mkdir(parents=True)
            (extract_dir / "ppt" / "slideMasters" / "_rels").mkdir(parents=True)
            (extract_dir / "ppt" / "handoutMasters" / "_rels").mkdir(parents=True)
            (extract_dir / "ppt" / "notesMasters" / "_rels").mkdir(parents=True)
            (extract_dir / "ppt" / "_rels").mkdir(parents=True)

            # [B1] theme1.xml with blipFill + theme1.xml.rels
            (extract_dir / "ppt" / "theme" / "theme1.xml").write_text(
                '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                '<a:blipFill><a:blip r:embed="rId1"/></a:blipFill></a:theme>',
                encoding="utf-8",
            )
            (extract_dir / "ppt" / "theme" / "_rels" / "theme1.xml.rels").write_text(
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/bg.png"/>'
                "</Relationships>",
                encoding="utf-8",
            )
            # [B2] handoutMaster owns theme2.xml -> notesMaster MUST allocate theme3.xml
            (extract_dir / "ppt" / "theme" / "theme2.xml").write_text("<a:theme/>", encoding="utf-8")
            (extract_dir / "ppt" / "slideMasters" / "_rels" / "slideMaster1.xml.rels").write_text(
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
                "</Relationships>",
                encoding="utf-8",
            )
            (extract_dir / "ppt" / "handoutMasters" / "_rels" / "handoutMaster1.xml.rels").write_text(
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme2.xml"/>'
                "</Relationships>",
                encoding="utf-8",
            )
            # [B3] Existing notesMaster1.xml.rels contains an image relationship that must be preserved
            (extract_dir / "ppt" / "notesMasters" / "_rels" / "notesMaster1.xml.rels").write_text(
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
                '  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>\n'
                '  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/notes_logo.png"/>\n'
                "</Relationships>",
                encoding="utf-8",
            )
            # [B3] Existing presentation.xml.rels has notesMaster2.xml (must NOT be hijacked)
            (extract_dir / "ppt" / "_rels" / "presentation.xml.rels").write_text(
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
                '  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesMaster" Target="notesMasters/notesMaster2.xml"/>\n'
                "</Relationships>",
                encoding="utf-8",
            )
            # [B3] presentation.xml with default namespace and handoutMasterIdLst (no sldMasterIdLst)
            (extract_dir / "ppt" / "presentation.xml").write_text(
                '<presentation xmlns="http://schemas.openxmlformats.org/presentationml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                "<handoutMasterIdLst><handoutMasterId r:id=\"rId9\"/></handoutMasterIdLst>"
                "<sldIdLst/></presentation>",
                encoding="utf-8",
            )
            ct = '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"></Types>'

            updated_ct = _ensure_notes_master(extract_dir, ct)

            self.assertTrue((extract_dir / "ppt" / "theme" / "theme3.xml").is_file())
            self.assertTrue((extract_dir / "ppt" / "theme" / "_rels" / "theme3.xml.rels").is_file())
            self.assertIn("../media/bg.png", (extract_dir / "ppt" / "theme" / "_rels" / "theme3.xml.rels").read_text(encoding="utf-8"))
            notes_rels = (extract_dir / "ppt" / "notesMasters" / "_rels" / "notesMaster1.xml.rels").read_text(encoding="utf-8")
            self.assertIn('Target="../theme/theme3.xml"', notes_rels)
            self.assertIn('Target="../media/notes_logo.png"', notes_rels)
            pres_rels = (extract_dir / "ppt" / "_rels" / "presentation.xml.rels").read_text(encoding="utf-8")
            self.assertIn('Id="rId2"', pres_rels)
            self.assertIn('Target="notesMasters/notesMaster1.xml"', pres_rels)
            pres_xml = (extract_dir / "ppt" / "presentation.xml").read_text(encoding="utf-8")
            self.assertIn('<notesMasterIdLst><notesMasterId r:id="rId2"/></notesMasterIdLst><handoutMasterIdLst>', pres_xml)
            self.assertIn('PartName="/ppt/theme/theme3.xml"', updated_ct)

    def test_notes_master_atomicity_no_theme_handling_and_dtd_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            # 1. Missing anchor in presentation.xml must fail BEFORE mutating presentation.xml.rels
            broken = Path(tmp) / "broken"
            (broken / "ppt" / "_rels").mkdir(parents=True)
            pres_rels_orig = '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>'
            (broken / "ppt" / "_rels" / "presentation.xml.rels").write_text(pres_rels_orig, encoding="utf-8")
            (broken / "ppt" / "presentation.xml").write_text(
                '<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"/>',
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                _ensure_notes_master(broken, '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
            self.assertEqual((broken / "ppt" / "_rels" / "presentation.xml.rels").read_text(encoding="utf-8"), pres_rels_orig)
            self.assertFalse((broken / "ppt" / "notesMasters").exists())

            # 2. Package without any theme*.xml emits empty notesMaster1.xml.rels (no dangling theme1.xml)
            no_theme = Path(tmp) / "no_theme"
            (no_theme / "ppt" / "_rels").mkdir(parents=True)
            (no_theme / "ppt" / "_rels" / "presentation.xml.rels").write_text(pres_rels_orig, encoding="utf-8")
            (no_theme / "ppt" / "presentation.xml").write_text(
                '<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><p:sldIdLst/></p:presentation>',
                encoding="utf-8",
            )
            _ensure_notes_master(no_theme, '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"></Types>')
            notes_rels = (no_theme / "ppt" / "notesMasters" / "_rels" / "notesMaster1.xml.rels").read_text(encoding="utf-8")
            self.assertNotIn("theme1.xml", notes_rels)
            self.assertNotIn("theme1.xml", create_notes_master_rels_xml(None))

            # 3. _rel_targets rejects DTD/ENTITY in untrusted rels files (including >20KB comment & BOM-less UTF-16BE)
            for name, payload in (
                ("bad.rels", b'<!DOCTYPE x [<!ENTITY e "1">]><Relationships/>'),
                ("long_bad.rels", b'<!-- ' + (b"x" * 22000) + b' --><!DOCTYPE x><Relationships/>'),
                ("u16be_bad.rels", '<!DOCTYPE x><Relationships/>'.encode("utf-16-be")),
            ):
                dtd_rels = Path(tmp) / name
                dtd_rels.write_bytes(payload)
                with self.assertRaises(ValueError, msg=name):
                    _rel_targets(dtd_rels, "http://example.com/theme")

            # 4. presentation.xml missing xmlns:r fails closed before mutating rels
            no_rns = Path(tmp) / "no_rns"
            (no_rns / "ppt" / "_rels").mkdir(parents=True)
            (no_rns / "ppt" / "_rels" / "presentation.xml.rels").write_text(pres_rels_orig, encoding="utf-8")
            (no_rns / "ppt" / "presentation.xml").write_text(
                '<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:sldIdLst/></p:presentation>',
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                _ensure_notes_master(no_rns, '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"></Types>')
            self.assertEqual((no_rns / "ppt" / "_rels" / "presentation.xml.rels").read_text(encoding="utf-8"), pres_rels_orig)

    def test_validate_pptx_text_layout_exempts_freeform_custgeom_but_catches_controls_and_asymmetric_roundrect(self):
        # 1. Open/freeform scientific illustration curve (a:custGeom) must NOT trigger control misalign.
        svg_freeform = """<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 1280 720">
  <path d="M 100 260 C 200 200, 320 200, 420 260 L 420 280 L 100 280 Z" fill="#D6E6F5"/>
  <text x="150" y="232" data-pptx-textbox="true" data-pptx-box-x="150" data-pptx-box-y="206"
        data-pptx-box-w="220" data-pptx-box-h="28" data-pptx-valign="top" font-family="Arial" font-size="18" fill="#18212B">Curve annotation</text>
</svg>"""
        # 2. Asymmetric rounded-rect (rx != ry -> a:custGeom from convert_rect) MUST still trigger blocking error.
        svg_asym_roundrect = """<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 1280 720">
  <rect x="96" y="96" width="384" height="68" rx="22" ry="10" fill="#0A4A7D"/>
  <text x="120" y="114" data-pptx-textbox="true" data-pptx-box-x="116" data-pptx-box-y="98"
        data-pptx-box-w="220" data-pptx-box-h="24" data-pptx-valign="top" font-family="Arial" font-size="20" fill="#FFFFFF">Asym Badge</text>
</svg>"""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            curve_svg = tmp_path / "curve.svg"
            curve_svg.write_text(svg_freeform, encoding="utf-8")
            curve_pptx = tmp_path / "curve.pptx"
            self.assertTrue(create_pptx_with_native_svg([curve_svg], curve_pptx, use_native_shapes=True, enable_notes=False, verbose=False))
            with zipfile.ZipFile(curve_pptx, "r") as zf:
                self.assertIn("<a:custGeom>", zf.read("ppt/slides/slide1.xml").decode("utf-8"))
            curve_report = validate_pptx_text_layout(curve_pptx)
            self.assertNotIn("CONTROL-TEXT-VERTICAL-MISALIGN", {i["code"] for i in curve_report["issues"]}, curve_report["issues"])

            asym_svg = tmp_path / "asym_roundrect.svg"
            asym_svg.write_text(svg_asym_roundrect, encoding="utf-8")
            asym_pptx = tmp_path / "asym_roundrect.pptx"
            self.assertTrue(create_pptx_with_native_svg([asym_svg], asym_pptx, use_native_shapes=True, enable_notes=False, verbose=False))
            with zipfile.ZipFile(asym_pptx, "r") as zf:
                self.assertIn("<a:custGeom>", zf.read("ppt/slides/slide1.xml").decode("utf-8"))
            asym_report = validate_pptx_text_layout(asym_pptx)
            self.assertEqual(asym_report["status"], "fail", asym_report["issues"])
            self.assertIn("CONTROL-TEXT-VERTICAL-MISALIGN", {i["code"] for i in asym_report["issues"]})

            # 3. Preset controls (rect, roundRect, ellipse badge, wedgeRoundRectCallout) MUST all fail when misaligned.
            for shape_type, name in (
                (MSO_SHAPE.RECTANGLE, "rect_control.pptx"),
                (MSO_SHAPE.ROUNDED_RECTANGLE, "roundrect_control.pptx"),
                (MSO_SHAPE.OVAL, "ellipse_badge.pptx"),
                (MSO_SHAPE.ROUNDED_RECTANGULAR_CALLOUT, "wedge_roundrect_callout.pptx"),
            ):
                with self.subTest(control=name):
                    prs = Presentation()
                    slide = prs.slides.add_slide(prs.slide_layouts[6])
                    btn = slide.shapes.add_shape(shape_type, Inches(1.0), Inches(1.0), Inches(4.0), Inches(0.7))
                    btn.fill.solid()
                    btn.fill.fore_color.rgb = RGBColor(10, 74, 125)
                    btn.line.fill.background()

                    tb = slide.shapes.add_textbox(Inches(1.2), Inches(1.03), Inches(2.2), Inches(0.25))
                    run = tb.text_frame.paragraphs[0].add_run()
                    run.text = "Button Label"
                    run.font.size = Pt(20)
                    run.font.name = "Arial"

                    ctrl_pptx = tmp_path / name
                    prs.save(ctrl_pptx)
                    ctrl_report = validate_pptx_text_layout(ctrl_pptx)
                    self.assertEqual(ctrl_report["status"], "fail", ctrl_report["issues"])
                    self.assertIn("CONTROL-TEXT-VERTICAL-MISALIGN", {i["code"] for i in ctrl_report["issues"]})

    def test_thin_custom_rectangle_still_blocks_off_center_text(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">'
            '<path d="M 100 210 L 856 210 L 856 225 L 100 225 Z" fill="#0A4A7D"/>'
            '<text x="130" y="213" fill="#FFFFFF" font-size="14" '
            'data-pptx-textbox="true" data-pptx-box-x="130" data-pptx-box-y="200" '
            'data-pptx-box-w="180" data-pptx-box-h="16">Band label</text></svg>'
        )
        with tempfile.TemporaryDirectory() as tmp:
            svg_path = Path(tmp) / "thin_control.svg"
            pptx_path = svg_path.with_suffix(".pptx")
            svg_path.write_text(svg, encoding="utf-8")
            self.assertTrue(create_pptx_with_native_svg([svg_path], pptx_path, use_native_shapes=True, enable_notes=False))
            report = validate_pptx_text_layout(pptx_path)

        self.assertEqual(report["status"], "fail", report["issues"])
        self.assertIn("CONTROL-TEXT-VERTICAL-MISALIGN", {item["code"] for item in report["issues"]})

    def test_closed_scientific_contour_with_four_beziers_is_not_a_control(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">'
            '<path d="M 220 100 C 254 94 330 111 350 135 C 337 156 250 173 220 170 '
            'C 173 181 105 150 100 135 C 130 118 175 124 220 100 Z" fill="#28786B"/>'
            '<text x="145" y="122" fill="#FFFFFF" font-size="18">North zone</text></svg>'
        )
        with tempfile.TemporaryDirectory() as tmp:
            svg_path = Path(tmp) / "scientific_contour.svg"
            pptx_path = svg_path.with_suffix(".pptx")
            svg_path.write_text(svg, encoding="utf-8")
            self.assertTrue(create_pptx_with_native_svg([svg_path], pptx_path, use_native_shapes=True, enable_notes=False))
            report = validate_pptx_text_layout(pptx_path)

        self.assertNotIn("CONTROL-TEXT-VERTICAL-MISALIGN", {item["code"] for item in report["issues"]})
        self.assertEqual(report["status"], "pass", report["issues"])

    def test_academic_qa_gate_catches_tool_name_leaks_and_exempts_topic_relevant_decks(self):
        win_path_sample = "C:" + "\\figs\\easyplot\\fig1.png"
        self.assertEqual(find_leaked_tool_names(f"Schema easyslides.component.v1 in figs/easyplot/fig1 {win_path_sample}"), [])
        self.assertEqual(find_leaked_tool_names("Generated by easyplot."), ["easyplot"])

        base_plan = {
            "schema_version": "easyslides.deck_plan.v1",
            "scenario_profile": "single_paper_report",
            "title": "Low-Rank Adaptation of Large Language Models",
            "source_map": [
                {
                    "id": "paper:main",
                    "type": "pdf",
                    "path": "sources/lora.pdf",
                    "title": "LoRA: Low-Rank Adaptation of Large Language Models",
                },
                {
                    "id": "fig:1",
                    "type": "figure",
                    "path": "source images/easyplot_fig1.png",
                    "title": "Figure 1. Rank sweep",
                    "parent_source": "paper:main",
                },
            ],
            "slides": [
                {
                    "page": "P01",
                    "role": "paper_identity",
                    "action_title": "Low-rank updates freeze pretrained weights while matching full fine-tuning",
                    "claim": "LoRA reduces trainable parameters by four orders of magnitude.",
                    "evidence_sources": [
                        {"source_id": "paper:main", "locator": "title page", "kind": "paper_metadata"}
                    ],
                    "layout_id": "auto/paper_identity",
                    "rhythm": "anchor",
                    "speaker_note": "Introduce the paper.",
                },
                {
                    "page": "P02",
                    "role": "key_results",
                    "action_title": "Rank r=4 matches full fine-tuning across benchmark tasks",
                    "claim": "Accuracy holds across tasks.",
                    "evidence_sources": [
                        {"source_id": "fig:1", "locator": "Figure 1", "kind": "figure"}
                    ],
                    "layout_id": "auto/key_results",
                    "rhythm": "dense",
                    "speaker_note": "Walk through Figure 1.",
                    "slot_payload": {"FIGURE": "source images/easyplot_fig1.png"},
                    "composition": {
                        "kind": "figure_analysis",
                        "figure": {
                            "path": "source images/easyplot_fig1.png",
                            "source_id": "fig:1",
                            "aspect_ratio": 1.6,
                            "caption": "Rank sweep chart generated by easyplot and scansci-svg (Hu et al., 2022)",
                        },
                        "facts": ["Rank r=4 preserves benchmark quality."],
                    },
                },
                {
                    "page": "P03",
                    "role": "references",
                    "action_title": "Source provenance remains auditable",
                    "claim": "All numbers trace to Hu et al. (2022).",
                    "evidence_sources": [
                        {"source_id": "paper:main", "locator": "references", "kind": "reference"}
                    ],
                    "layout_id": "auto/references",
                    "rhythm": "dense",
                    "speaker_note": "References.",
                },
                {
                    "page": "P04",
                    "role": "conclusions",
                    "action_title": "Low-rank adapters simplify multi-task deployment",
                    "claim": "Zero inference latency overhead after weight merge.",
                    "evidence_sources": [
                        {"source_id": "paper:main", "locator": "conclusion", "kind": "paper_section"}
                    ],
                    "layout_id": "auto/conclusions",
                    "rhythm": "breathing",
                    "speaker_note": "Conclude.",
                },
            ],
        }

        report = run_academic_qa(base_plan, repo_root=ROOT)
        leak_issues = [item for item in report["issues"] if item["code"] == "AQA-TOOL-NAME-LEAK"]
        self.assertEqual(len(leak_issues), 2, report["issues"])
        self.assertTrue(all(item["severity"] == "warning" for item in leak_issues))
        self.assertTrue(any("easyplot" in item["message"] for item in leak_issues))
        self.assertTrue(any("scansci-svg" in item["message"] for item in leak_issues))

        # Removing tool names from caption while keeping path with space 'source images/easyplot_fig1.png' passes cleanly.
        clean_plan = json.loads(json.dumps(base_plan))
        clean_plan["slides"][1]["composition"]["figure"]["caption"] = "Rank sweep performance (Hu et al., 2022)"
        clean_report = run_academic_qa(clean_plan, repo_root=ROOT)
        self.assertEqual(clean_report["status"], "pass", clean_report["issues"])
        self.assertNotIn("AQA-TOOL-NAME-LEAK", {i["code"] for i in clean_report["issues"]})

        # Topic-relevant deck mentioning matplotlib & ggplot2 in title/source_map exempts those tools.
        topic_plan = json.loads(json.dumps(clean_plan))
        topic_plan["title"] = "Comparing Matplotlib and ggplot2 Workflows"
        topic_plan["source_map"][0]["title"] = "Matplotlib Visualization Benchmark"
        topic_plan["slides"][1]["composition"]["figure"]["caption"] = (
            "Matplotlib and ggplot2 throughput comparison (Author et al., 2025)"
        )
        topic_report = run_academic_qa(topic_plan, repo_root=ROOT)
        self.assertNotIn(
            "AQA-TOOL-NAME-LEAK",
            {item["code"] for item in topic_report["issues"]},
            topic_report["issues"],
        )


if __name__ == "__main__":
    unittest.main()
