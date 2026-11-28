"""Unit and regression tests for optional companion visual skill integration."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import easyslides_doctor as doctor
from scripts.companion_skills import (
    COMPANION_SKILLS_SCHEMA,
    HANDOFF_SCHEMA,
    SVG_AUDIT_SCHEMA,
    audit_companion_svg,
    build_projection_handoff,
    detect_companion_skills,
    find_leaked_tool_names,
    route_visual_asset,
)


ROOT = Path(__file__).resolve().parents[1]
_HOST_SKILL_ENV_KEYS = ("EASYSLIDES_EASYPLOT_SKILL", "EASYSLIDES_SCANSCI_SVG_SKILL", "CODEX_HOME")


def _run_cli(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as isolated_home:
        child_env = {k: v for k, v in os.environ.items() if k not in _HOST_SKILL_ENV_KEYS}
        child_env["HOME"] = isolated_home
        child_env["USERPROFILE"] = isolated_home
        if env is not None:
            child_env.update(env)
        return subprocess.run(
            [sys.executable, *args],
            cwd=ROOT,
            text=True,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            env=child_env,
        )


def _touch_skill(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("---\nname: test\n---\n", encoding="utf-8")
    return path.resolve()


class CompanionSkillDetectionTests(unittest.TestCase):
    def test_missing_companion_skills_degrade_cleanly_without_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_repo = Path(tmp) / "workspace" / "easyslides"
            fake_repo.mkdir(parents=True)
            report = detect_companion_skills(environment={}, repo_root=fake_repo)

        self.assertEqual(report["schema_version"], COMPANION_SKILLS_SCHEMA)
        self.assertTrue(report["optional"])
        self.assertTrue(report["degraded_to_native"])
        self.assertEqual(report["available_skills"], [])
        for name in ("easyplot", "scansci-svg"):
            entry = report["skills"][name]
            self.assertFalse(entry["available"])
            self.assertEqual(entry["discovery_source"], "none")
            self.assertEqual(entry["native_fallback"], "easyslides_native")
            self.assertTrue(entry["fallback_guidance"])

    def test_env_and_sibling_detection_respect_deterministic_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_repo = root / "repos" / "easyslides"
            fake_repo.mkdir(parents=True)

            sibling_easyplot = _touch_skill(root / "repos" / "easyplot" / "SKILL.md")
            env_easyplot = _touch_skill(root / "override" / "easyplot" / "SKILL.md")
            sibling_scansci = _touch_skill(root / "repos" / "scansci-svg" / "SKILL.md")

            # Explicit env var overrides sibling; directory path also resolves SKILL.md.
            report_env = detect_companion_skills(
                environment={"EASYSLIDES_EASYPLOT_SKILL": str(env_easyplot.parent)},
                repo_root=fake_repo,
            )
            self.assertTrue(report_env["skills"]["easyplot"]["available"])
            self.assertEqual(report_env["skills"]["easyplot"]["discovery_source"], "env")
            self.assertEqual(Path(report_env["skills"]["easyplot"]["skill_path"]), env_easyplot)
            self.assertTrue(report_env["skills"]["scansci-svg"]["available"])
            self.assertEqual(report_env["skills"]["scansci-svg"]["discovery_source"], "sibling")
            self.assertEqual(Path(report_env["skills"]["scansci-svg"]["skill_path"]), sibling_scansci)

            # Without env var, sibling wins over CODEX_HOME and home paths.
            codex_home = root / "codex_home"
            _touch_skill(codex_home / "skills" / "easyplot" / "SKILL.md")
            report_sibling = detect_companion_skills(
                environment={"CODEX_HOME": str(codex_home)},
                repo_root=fake_repo,
            )
            self.assertEqual(report_sibling["skills"]["easyplot"]["discovery_source"], "sibling")
            self.assertEqual(Path(report_sibling["skills"]["easyplot"]["skill_path"]), sibling_easyplot)

    def test_invalid_env_override_rejects_arbitrary_files_and_flags_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_repo = root / "isolated" / "easyslides"
            fake_repo.mkdir(parents=True)
            not_a_skill = root / "random.txt"
            not_a_skill.write_text("not a skill", encoding="utf-8")

            report = detect_companion_skills(
                environment={"EASYSLIDES_EASYPLOT_SKILL": str(not_a_skill)},
                repo_root=fake_repo,
            )
            self.assertFalse(report["skills"]["easyplot"]["available"])
            self.assertTrue(report["skills"]["easyplot"].get("env_override_invalid"))

    def test_codex_home_agents_and_skills_manager_fallbacks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_repo = root / "isolated" / "easyslides"
            fake_repo.mkdir(parents=True)
            home_dir = root / "home"
            codex_home = root / "codex"

            codex_easyplot = _touch_skill(codex_home / "skills" / "easyplot" / "SKILL.md")
            agents_scansci = _touch_skill(home_dir / ".agents" / "skills" / "scansci-svg" / "SKILL.md")
            _touch_skill(home_dir / ".skills-manager" / "skills" / "scansci-svg" / "SKILL.md")

            report = detect_companion_skills(
                environment={"CODEX_HOME": str(codex_home), "HOME": str(home_dir)},
                repo_root=fake_repo,
            )
            self.assertEqual(report["skills"]["easyplot"]["discovery_source"], "codex_home")
            self.assertEqual(Path(report["skills"]["easyplot"]["skill_path"]), codex_easyplot)
            self.assertEqual(report["skills"]["scansci-svg"]["discovery_source"], "user_agents")
            self.assertEqual(Path(report["skills"]["scansci-svg"]["skill_path"]), agents_scansci)

            # Removing .agents falls back to .skills-manager (also test USERPROFILE).
            agents_scansci.unlink()
            report2 = detect_companion_skills(
                environment={"USERPROFILE": str(home_dir)},
                repo_root=fake_repo,
            )
            self.assertEqual(report2["skills"]["scansci-svg"]["discovery_source"], "skills_manager")
            self.assertFalse(report2["skills"]["easyplot"]["available"])

    def test_default_codex_home_is_checked_when_environment_omits_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill_file = _touch_skill(root / ".codex" / "skills" / "easyplot" / "SKILL.md")
            report = detect_companion_skills(
                environment={"USERPROFILE": str(root)}, repo_root=root / "repos" / "easyslides",
            )
        self.assertEqual(report["available_skills"], ["easyplot"])
        self.assertEqual(Path(report["skills"]["easyplot"]["skill_path"]), skill_file)


class VisualAssetRoutingTests(unittest.TestCase):
    def test_original_figure_is_always_preserved(self):
        for kind in ("data_chart", "mechanism_diagram", "humanities_synthesis"):
            decision = route_visual_asset(
                kind,
                has_original_figure=True,
                available_skills=["easyplot", "scansci-svg"],
            )
            self.assertEqual(decision["route"], "preserve_original_figure")
            self.assertEqual(decision["owner"], "easyslides")
            self.assertTrue(decision["preserve_original"])
            self.assertIsNone(decision["companion_skill"])

    def test_four_domain_routing_and_missing_skill_fallback(self):
        for kind in ("data_chart", "statistical_plot", "analytical_curve", "spatial_map"):
            hit = route_visual_asset(kind, available_skills=["easyplot", "scansci-svg"])
            self.assertEqual(hit["route"], "easyplot")
            self.assertEqual(hit["owner"], "easyplot")
            self.assertFalse(hit["fallback_used"])

            miss = route_visual_asset(kind, available_skills=[])
            self.assertEqual(miss["route"], "easyslides_native")
            self.assertEqual(miss["owner"], "easyslides")
            self.assertTrue(miss["fallback_used"])

        # Passing a single skill name string works without iterating characters.
        single_str = route_visual_asset("data-chart", available_skills="easyplot")
        self.assertEqual(single_str["route"], "easyplot")

        for kind in ("scientific_illustration", "apparatus_schematic", "mechanism_diagram", "selective_rebuild"):
            hit = route_visual_asset(kind, available_skills=["easyplot", "scansci-svg"])
            self.assertEqual(hit["route"], "scansci-svg")
            self.assertEqual(hit["owner"], "scansci-svg")
            self.assertTrue(hit["require_schematic_label"])
            self.assertFalse(hit["fallback_used"])

            miss = route_visual_asset(kind, available_skills=[])
            self.assertEqual(miss["route"], "easyslides_native")
            self.assertTrue(miss["require_schematic_label"])
            self.assertTrue(miss["fallback_used"])

    def test_conceptual_and_humanities_diagrams_route_to_scansci_with_non_empirical_label(self):
        for kind in ("conceptual_diagram", "conceptual_curve_without_data", "humanities_synthesis"):
            hit = route_visual_asset(
                kind,
                scenario_profile="multi_paper_review",
                available_skills=["easyplot", "scansci-svg"],
            )
            self.assertEqual(hit["route"], "scansci-svg")
            self.assertEqual(hit["owner"], "scansci-svg")
            self.assertTrue(hit["require_schematic_label"])
            self.assertTrue(hit["non_empirical_schematic"])
            self.assertFalse(hit["restraint_enforced"])
            self.assertFalse(hit["fallback_used"])

            miss = route_visual_asset(kind, available_skills=[])
            self.assertEqual(miss["route"], "easyslides_native")
            self.assertTrue(miss["require_schematic_label"])
            self.assertTrue(miss["non_empirical_schematic"])
            self.assertTrue(miss["fallback_used"])

    def test_pure_textual_and_matrix_kinds_stay_native(self):
        for kind in ("textual_flow", "conceptual_matrix", "scqa_argument"):
            decision = route_visual_asset(
                kind,
                scenario_profile="multi_paper_review",
                available_skills=["easyplot", "scansci-svg"],
            )
            self.assertEqual(decision["route"], "easyslides_native")
            self.assertEqual(decision["owner"], "easyslides")
            self.assertTrue(decision["restraint_enforced"])
            self.assertFalse(decision["fallback_used"])

    def test_unknown_asset_kind_raises_value_error(self):
        with self.assertRaises(ValueError):
            route_visual_asset("unknown_diagram_type", available_skills=[])


class ProjectionHandoffTests(unittest.TestCase):
    def test_all_eight_official_templates_resolve_palette_and_1to1_sizing(self):
        policy = json.loads((ROOT / "templates" / "template_policy.json").read_text(encoding="utf-8"))
        official_ids = policy["official_template_ids"]
        self.assertEqual(len(official_ids), 8)

        for template_id in official_ids:
            with self.subTest(template_id=template_id):
                handoff = build_projection_handoff(
                    template_id,
                    slot_width_px=640,
                    slot_height_px=400,
                    asset_kind="data_chart",
                    available_skills=["easyplot"],
                )
                self.assertEqual(handoff["schema_version"], HANDOFF_SCHEMA)
                self.assertEqual(handoff["template"]["template_id"], template_id)

                palette = handoff["palette"]
                for key in ("primary", "accent", "text", "background"):
                    self.assertRegex(palette[key], r"^#[0-9A-F]{6}$")

                slot = handoff["slot"]
                self.assertAlmostEqual(slot["width_in"], 640 / 96.0, places=4)
                self.assertAlmostEqual(slot["height_in"], 400 / 96.0, places=4)
                self.assertAlmostEqual(slot["width_mm"], (640 / 96.0) * 25.4, places=2)
                self.assertAlmostEqual(slot["height_mm"], (400 / 96.0) * 25.4, places=2)
                self.assertAlmostEqual(slot["aspect_ratio"], 1.6, places=4)

                contract = handoff["projection_contract"]
                self.assertEqual(contract["recommended_dpi"], 300)
                self.assertEqual(contract["min_tick_font_pt"], 12.0)
                self.assertEqual(contract["min_label_font_pt"], 14.0)
                self.assertEqual(contract["min_svg_text_px"], 16.0)
                self.assertEqual(contract["recommended_viewbox"], "0 0 640 400")
                self.assertEqual(
                    contract["font_fallback_chain"],
                    ["Microsoft YaHei", "DejaVu Sans", "Arial"],
                )
                self.assertTrue(contract["frameless_canvas"])
                self.assertTrue(contract["forbid_tool_names_in_visible_copy"])
                self.assertTrue(contract["require_source_caption"])
                self.assertTrue(contract["slide_lightweight_output"])
                self.assertEqual(handoff["routing"]["route"], "easyplot")

    def test_legacy_template_alias_resolves_to_academic_general(self):
        handoff = build_projection_handoff("academic_paper_report", available_skills=[])
        self.assertEqual(handoff["template"]["template_id"], "academic_general")


class CompanionSvgAuditTests(unittest.TestCase):
    def test_clean_svg_recommends_inline_drawingml_and_passes(self):
        svg = """<svg xmlns="http://www.w3.org/2000/svg" width="640" height="400" viewBox="0 0 640 400">
  <rect x="20" y="20" width="600" height="360" fill="#F5F7FA" stroke="#0A4A7D"/>
  <text x="40" y="80" font-size="18" fill="#18212B">Mechanism schematic (adapted from Smith et al., 2024)</text>
</svg>"""
        with tempfile.TemporaryDirectory() as tmp:
            svg_path = Path(tmp) / "clean.svg"
            svg_path.write_text(svg, encoding="utf-8")
            report = audit_companion_svg(svg_path, slot_width_px=640, slot_height_px=400)

        self.assertEqual(report["schema_version"], SVG_AUDIT_SCHEMA)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["recommended_embed_mode"], "inline_drawingml")
        self.assertEqual(report["fragile_features"], {})
        self.assertEqual(report["blocking_count"], 0)
        self.assertEqual(report["warning_count"], 0)

    def test_stylesheet_font_and_nested_svg_require_visual_review(self):
        cases = {
            "stylesheet": '<style>.tick { font-size: 8px; }</style><text class="tick">Tick</text>',
            "nested": '<svg width="320" height="200" viewBox="0 0 640 400">'
                      '<text font-size="20">Tick</text></svg>',
        }
        with tempfile.TemporaryDirectory() as tmp:
            for name, content in cases.items():
                with self.subTest(name=name):
                    path = Path(tmp) / f"{name}.svg"
                    path.write_text(
                        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 400">{content}</svg>',
                        encoding="utf-8",
                    )
                    report = audit_companion_svg(path, slot_width_px=640, slot_height_px=400)
                    self.assertEqual(report["status"], "warn")
                    self.assertIsNone(report["min_effective_px_found"])
                    self.assertIn("COMPANION-SVG-FONT-REVIEW-REQUIRED", {i["code"] for i in report["issues"]})

    def test_unsupported_svg_elements_use_exporter_check_without_site_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "linked.svg"
            path.write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 400">'
                '<a href="#detail"><text id="detail" font-size="20">Detail</text></a></svg>',
                encoding="utf-8",
            )
            result = _run_cli("-S", "scripts/companion_skills.py", "check-svg", str(path), "--json")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["recommended_embed_mode"], "rasterize_300dpi_png")
        self.assertEqual(report["unsupported_visuals"], ["/svg[1]/a"])

    def test_fragile_features_force_rasterize_300dpi_png(self):
        svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 400">
  <defs>
    <filter id="glow"><feGaussianBlur stdDeviation="3"/></filter>
    <mask id="m"><rect width="100" height="100" fill="#FFFFFF"/></mask>
    <clipPath id="cp"><rect width="100" height="100"/></clipPath>
    <pattern id="pat" width="10" height="10"><circle cx="5" cy="5" r="2"/></pattern>
    <marker id="arrow" markerWidth="8" markerHeight="8"><path d="M0,0 L8,4 L0,8 Z"/></marker>
    <linearGradient id="g3">
      <stop offset="0%" stop-color="#0A4A7D"/>
      <stop offset="50%" stop-color="#3B82F6"/>
      <stop offset="100%" stop-color="#FFFFFF"/>
    </linearGradient>
    <style>.label { fill: rgba(10, 20, 30, 0.8); }</style>
  </defs>
  <rect x="10" y="10" width="200" height="100" fill="url(#g3)" filter="url(#glow)" mask="url(#m)" clip-path="url(#cp)"/>
  <path d="M 20 140 L 120 140" stroke="#0A4A7D" marker-end="url(#arrow)"/>
  <use href="#m" x="200" y="10"/>
  <foreignObject x="10" y="160" width="100" height="40"><div xmlns="http://www.w3.org/1999/xhtml">Note</div></foreignObject>
  <text x="40" y="240" font-size="18">Readable label</text>
</svg>"""
        with tempfile.TemporaryDirectory() as tmp:
            svg_path = Path(tmp) / "fragile.svg"
            svg_path.write_text(svg, encoding="utf-8")
            report = audit_companion_svg(svg_path, slot_width_px=640, slot_height_px=400)

        self.assertEqual(report["recommended_embed_mode"], "rasterize_300dpi_png")
        self.assertTrue(report["keep_svg_source"])
        for feature in (
            "filter", "mask", "foreignObject", "marker", "style", "rgba",
            "multi_stop_gradient", "use", "clipPath", "pattern",
        ):
            self.assertIn(feature, report["fragile_features"])

    def test_slot_scaled_effective_font_sizes_trigger_warning_and_blocking(self):
        # 1280x800 SVG placed into 640x400 slot => scale = 0.5
        svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 800">
  <text x="40" y="80" font-size="32">Readable title</text>
  <text x="40" y="140" font-size="26">Medium sub-label</text>
  <text x="40" y="200" style="fill:#333; font-size: 18px;">Tiny micro-label</text>
  <text x="40" y="260" font-size="32"><tspan font-size="16"><tspan>Nested tiny</tspan></tspan></text>
</svg>"""
        with tempfile.TemporaryDirectory() as tmp:
            svg_path = Path(tmp) / "scaled.svg"
            svg_path.write_text(svg, encoding="utf-8")
            report = audit_companion_svg(svg_path, slot_width_px=640, slot_height_px=400)

        codes = {item["code"] for item in report["issues"]}
        self.assertEqual(report["status"], "fail")
        self.assertAlmostEqual(report["scale"], 0.5, places=4)
        self.assertIn("COMPANION-SVG-FONT-BLOCKING", codes)
        self.assertIn("COMPANION-SVG-FONT-WARNING", codes)
        self.assertEqual(report["blocking_count"], 2)
        self.assertEqual(report["warning_count"], 1)
        self.assertAlmostEqual(report["min_effective_px_found"], 8.0, places=2)

    def test_matplotlib_font_shorthand_group_transform_and_hidden_style_boundaries(self):
        svg = """<svg xmlns="http://www.w3.org/2000/svg" width="160mm" height="100mm" viewBox="0 0 640 400">
  <text x="40" y="60" style="fill: #222222; font: 8.6px 'Arial', 'Microsoft YaHei', sans-serif; text-anchor: middle">Tick 0.0</text>
  <text x="40" y="120" style="stroke-opacity: 0; font: italic 700 9pt/1.2 'DejaVu Sans'">Visible stroke-opacity-zero</text>
  <g transform="translate(10, 20) scale(0.3)">
    <text x="100" y="100" font-size="32">Shrunk by group transform</text>
  </g>
</svg>"""
        with tempfile.TemporaryDirectory() as tmp:
            svg_path = Path(tmp) / "matplotlib_shorthand.svg"
            svg_path.write_text(svg, encoding="utf-8")
            report = audit_companion_svg(svg_path, slot_width_px=640, slot_height_px=400)

        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["text_element_count"], 3)
        # 8.6px (blocking), 9pt=12.0px (warning, stroke-opacity:0 NOT hidden), 32*0.3=9.6px (blocking)
        self.assertEqual(report["blocking_count"], 2, report["issues"])
        self.assertEqual(report["warning_count"], 1, report["issues"])
        self.assertAlmostEqual(report["min_effective_px_found"], 8.6, places=2)

    def test_relative_root_dimensions_without_viewbox_block_when_slot_given(self):
        svg = """<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%">
  <text x="20" y="40" font-size="18">Relative canvas</text>
</svg>"""
        with tempfile.TemporaryDirectory() as tmp:
            svg_path = Path(tmp) / "percent_canvas.svg"
            svg_path.write_text(svg, encoding="utf-8")
            report = audit_companion_svg(svg_path, slot_width_px=640, slot_height_px=400)

        self.assertEqual(report["status"], "fail")
        self.assertIsNone(report["viewbox"])
        self.assertIn("COMPANION-SVG-SCALE-UNKNOWN", {i["code"] for i in report["issues"]})

    def test_absolute_mm_canvas_and_path_only_svg_warning_and_threshold_validation(self):
        svg_mm = """<svg xmlns="http://www.w3.org/2000/svg" width="160mm" height="100mm">
  <path d="M 0 0 L 100 100" stroke="#0A4A7D"/>
</svg>"""
        with tempfile.TemporaryDirectory() as tmp:
            svg_path = Path(tmp) / "path_only.svg"
            svg_path.write_text(svg_mm, encoding="utf-8")
            report = audit_companion_svg(svg_path, slot_width_px=640, slot_height_px=400)

            self.assertEqual(report["status"], "warn")
            self.assertEqual(report["text_element_count"], 0)
            self.assertIn("COMPANION-SVG-NO-MEASURABLE-TEXT", {i["code"] for i in report["issues"]})
            self.assertAlmostEqual(report["viewbox"]["width"], 160 * 96 / 25.4, places=1)

            with self.assertRaises(ValueError):
                audit_companion_svg(svg_path, min_effective_px=10.0, blocking_effective_px=12.0)

    def test_matplotlib_w3c_doctype_prolog_parses_and_blocks_8_6px_shorthand(self):
        # Exact Matplotlib backend_svg.svgProlog + real 8.6px CSS font shorthand.
        svg = (
            '<?xml version="1.0" encoding="utf-8" standalone="no"?>\n'
            '<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN"\n'
            '  "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">\n'
            '<svg xmlns:xlink="http://www.w3.org/1999/xlink" width="460.8pt" height="288pt" '
            'viewBox="0 0 460.8 288" xmlns="http://www.w3.org/2000/svg" version="1.1">\n'
            ' <g id="text_1"><text style="fill: #222222; font: 8.6px \'Arial\', \'Microsoft YaHei\', sans-serif; '
            'text-anchor: middle" x="100" y="100">0.0</text></g>\n'
            "</svg>\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "mpl_real.svg"
            p.write_text(svg, encoding="utf-8")
            report = audit_companion_svg(p, slot_width_px=640, slot_height_px=400)
        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["text_element_count"], 1)
        self.assertIn("COMPANION-SVG-FONT-BLOCKING", {i["code"] for i in report["issues"]})
        self.assertAlmostEqual(report["min_effective_px_found"], round(8.6 * (640 / 460.8), 2), places=2)

    def test_doctype_and_entity_declarations_are_rejected_including_utf16_and_long_comments(self):
        xxe_utf8 = b"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE svg [<!ENTITY xxe "expanded">]>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><text>&xxe;</text></svg>"""
        long_comment_xxe = (
            b'<?xml version="1.0" encoding="UTF-8"?>\n<!-- '
            + (b"pad " * 6000)
            + b'<svg/> -->\n<!DOCTYPE svg [<!ENTITY late "boom">]><svg/>'
        )
        bomless_utf16be_xxe = (
            '<?xml version="1.0" encoding="UTF-16BE"?>'
            '<!DOCTYPE svg [<!ENTITY boom "x">]>'
            '<svg xmlns="http://www.w3.org/2000/svg"/>'
        ).encode("utf-16-be")
        valid_utf16 = (
            '<?xml version="1.0" encoding="UTF-16"?>'
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 400">'
            '<text x="20" y="60" font-size="18">UTF-16 SVG label</text></svg>'
        ).encode("utf-16")
        xxe_utf16 = (
            '<?xml version="1.0" encoding="UTF-16"?>'
            '<!DOCTYPE svg [<!ENTITY boom "x">]>'
            '<svg xmlns="http://www.w3.org/2000/svg"/>'
        ).encode("utf-16")

        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp) / "xxe.svg"
            p1.write_bytes(xxe_utf8)
            with self.assertRaises(ValueError):
                audit_companion_svg(p1)
            cli_res = _run_cli("scripts/easyslides.py", "companion", "check-svg", str(p1), "--json")
            self.assertEqual(cli_res.returncode, 1)

            for name, payload in (
                ("xxe_u16.svg", xxe_utf16),
                ("xxe_u16be_nobom.svg", bomless_utf16be_xxe),
                ("long_comment_xxe.svg", long_comment_xxe),
            ):
                p_bad = Path(tmp) / name
                p_bad.write_bytes(payload)
                with self.assertRaises(ValueError, msg=name):
                    audit_companion_svg(p_bad)

            p3 = Path(tmp) / "valid_u16.svg"
            p3.write_bytes(valid_utf16)
            ok_report = audit_companion_svg(p3, slot_width_px=640, slot_height_px=400)
            self.assertEqual(ok_report["status"], "pass")
            self.assertEqual(ok_report["text_element_count"], 1)

    def test_tool_name_leak_detection_boundaries_and_exemption(self):
        win_path_sample = "C:" + "\\figs\\easyplot\\fig1.png"
        self.assertEqual(find_leaked_tool_names(f"Schema easyslides.component.v1 in figs/easyplot/fig1 {win_path_sample}"), [])
        self.assertEqual(find_leaked_tool_names("Generated by easyplot."), ["easyplot"])

        svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 400">
  <text x="20" y="60" font-size="18">Drawn with scansci-svg and Matplotlib.</text>
</svg>"""
        with tempfile.TemporaryDirectory() as tmp:
            svg_path = Path(tmp) / "leak.svg"
            svg_path.write_text(svg, encoding="utf-8")

            report = audit_companion_svg(svg_path, slot_width_px=640, slot_height_px=400)
            leaked = {item["tool_name"] for item in report["issues"] if item["code"] == "COMPANION-SVG-TOOL-NAME-LEAK"}
            self.assertEqual(leaked, {"scansci-svg", "matplotlib"})

            exempted = audit_companion_svg(
                svg_path,
                slot_width_px=640,
                slot_height_px=400,
                allowed_tools=["matplotlib"],
            )
            leaked_after = {
                item["tool_name"]
                for item in exempted["issues"]
                if item["code"] == "COMPANION-SVG-TOOL-NAME-LEAK"
            }
            self.assertEqual(leaked_after, {"scansci-svg"})


class CompanionCliAndDoctorTests(unittest.TestCase):
    def test_easyslides_cli_companion_subcommands_end_to_end(self):
        help_res = _run_cli("scripts/easyslides.py", "--help")
        self.assertEqual(help_res.returncode, 0, help_res.stdout + help_res.stderr)
        self.assertIn("companion", help_res.stdout)

        detect_res = _run_cli("scripts/easyslides.py", "companion", "detect", "--json")
        self.assertEqual(detect_res.returncode, 0, detect_res.stdout + detect_res.stderr)
        detect_data = json.loads(detect_res.stdout)
        self.assertEqual(detect_data["schema_version"], COMPANION_SKILLS_SCHEMA)

        route_res = _run_cli(
            "scripts/easyslides.py",
            "companion",
            "route",
            "scqa-argument",
            "--json",
        )
        self.assertEqual(route_res.returncode, 0, route_res.stdout + route_res.stderr)
        route_data = json.loads(route_res.stdout)
        self.assertEqual(route_data["route"], "easyslides_native")
        self.assertTrue(route_data["restraint_enforced"])

        hum_res = _run_cli(
            "scripts/easyslides.py",
            "companion",
            "route",
            "humanities-synthesis",
            "--json",
        )
        self.assertEqual(hum_res.returncode, 0, hum_res.stdout + hum_res.stderr)
        hum_data = json.loads(hum_res.stdout)
        self.assertTrue(hum_data["require_schematic_label"])
        self.assertTrue(hum_data["non_empirical_schematic"])

        handoff_res = _run_cli(
            "scripts/easyslides.py",
            "companion",
            "handoff",
            "nsfc_defense",
            "--slot-width",
            "720",
            "--slot-height",
            "450",
            "--theme-token",
            "primary=#A13D52",
            "--theme-token",
            "accent=#2B5784",
            "--json",
        )
        self.assertEqual(handoff_res.returncode, 0, handoff_res.stdout + handoff_res.stderr)
        handoff_data = json.loads(handoff_res.stdout)
        self.assertEqual(handoff_data["template"]["template_id"], "nsfc_defense")
        self.assertEqual(handoff_data["projection_contract"]["recommended_viewbox"], "0 0 720 450")
        self.assertEqual(handoff_data["palette"]["primary"], "#A13D52")
        self.assertEqual(handoff_data["palette"]["accent"], "#2B5784")

        with tempfile.TemporaryDirectory() as tmp:
            bad_svg = Path(tmp) / "tiny.svg"
            bad_svg.write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">'
                '<text x="20" y="40" font-size="16">Too tiny when scaled</text></svg>',
                encoding="utf-8",
            )
            check_res = _run_cli(
                "scripts/easyslides.py",
                "companion",
                "check-svg",
                str(bad_svg),
                "--slot-width",
                "640",
                "--slot-height",
                "360",
                "--json",
            )
        self.assertEqual(check_res.returncode, 1)
        check_data = json.loads(check_res.stdout)
        self.assertEqual(check_data["status"], "fail")

    def test_doctor_exposes_companion_skills_without_adding_warnings_or_blockers(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_repo = Path(tmp) / "isolated" / "easyslides"
            fake_repo.mkdir(parents=True)
            missing = detect_companion_skills(environment={}, repo_root=fake_repo)
        with (
            patch.object(doctor, "detect_companion_skills", return_value=missing),
            patch.object(doctor, "_powerpoint_check", return_value={"available": False}),
            patch.object(doctor, "_command_version", return_value={"available": True}),
            patch.object(doctor, "_module_check", return_value={"available": True}),
            patch.object(doctor, "_template_checks", return_value=[]),
        ):
            report_missing = doctor.build_report(host_native_imagegen=True, image_input="available")

        self.assertEqual(report_missing["status"], "pass")
        self.assertEqual(report_missing["blockers"], [])
        self.assertEqual(report_missing["warnings"], [])
        self.assertEqual(
            report_missing["checks"]["companion_skills"]["schema_version"],
            COMPANION_SKILLS_SCHEMA,
        )
        self.assertTrue(report_missing["checks"]["companion_skills"]["degraded_to_native"])


if __name__ == "__main__":
    unittest.main()
