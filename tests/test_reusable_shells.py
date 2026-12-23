import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

from scripts.open_body import render_open_body
from scripts.reusable_shells import _compile
from scripts.semantic_template_renderer import load_template, render_slide, resolve_layout, SemanticTemplateError
from scripts.canonical_shells import build_canonical_shells

ROOT = Path(__file__).resolve().parents[1]
CANVAS = {"width": 1280, "height": 720}
BODY = {"x": 220, "y": 120, "width": 1000, "height": 500}
TEXT = {"id": "claim", "kind": "text", "text": "可编辑", "box": [0, 0, .45, .4]}


class ReusableShellTests(unittest.TestCase):
    def test_closing_can_center_on_band_without_detached_icons(self):
        root = ET.fromstring("""<svg xmlns="http://www.w3.org/2000/svg">
          <rect id="band" x="0" y="160" width="1280" height="400" fill="#112233"/>
          <text x="200" y="210" font-size="50">Thanks</text>
          <path d="M 24 623 L 39 623 L 32 638 Z"/>
          <text x="40" y="640" font-size="20">Name</text>
        </svg>""")
        layout = _compile(root, "ending", {"center_on": {"CLOSING": "band"}}, CANVAS, [])
        self.assertEqual(root[1].get("text-anchor"), "middle")
        self.assertEqual(float(root[1].get("x")), 640)
        self.assertEqual(root[2].get("data-visible-if-slot"), "FIELD_01")
        b = layout["slots"][0]["geometry"]
        self.assertEqual(b["y"] + b["height"]/2, 360)

    def test_numbered_agenda_requires_matching_rows(self):
        from scripts.pptx_template_distill import numbered_agenda
        slots = [{"kind": "text", "sample": value,
                  "geometry": {"x": x, "y": 100*i, "width": 50, "height": 24}}
                 for i, label in enumerate(("问题", "设计", "迭代"), 1)
                 for x, value in ((100, str(i)), (170, label))]
        self.assertEqual(numbered_agenda(slots), ("问题", "设计", "迭代"))
        self.assertFalse(numbered_agenda(slots[:-1]))

    def test_override_does_not_change_original_source_roles(self):
        pages = [dict(source_slide=i, story_role="content", id=f"p{i}") for i in range(1, 5)]
        shells = build_canonical_shells(pages, shell_rules={"toc": {"source_slide": 2}, "content": {"source_slide": 3}})
        self.assertEqual([r["story_role"] for r in shells], ["cover", "toc", "content", "ending"])
        self.assertEqual(shells[2]["source_slide"], 3)
        self.assertTrue(all(p["story_role"] == "content" for p in pages))
        with self.assertRaises(ValueError):
            build_canonical_shells(pages, shell_rules={"content": {"omit": True}})

    def test_explicit_identity_named_substitution_and_exclusion(self):
        svg = """<svg xmlns="http://www.w3.org/2000/svg">
          <text id="brand" x="10" y="40" font-size="24">Org</text>
          <text id="title" x="260" y="50" font-size="32">Old title</text>
          <image id="photo" href="assets/private.png" x="300" y="210" width="300" height="200"/>
          <text id="page" x="1190" y="701" font-size="20">7/9</text>
        </svg>"""
        rules = {"fixed": ["brand"], "slots": {"title": "QUESTION"}, "body_canvas": BODY}
        root = ET.fromstring(svg)
        layout = _compile(root, "content", rules, CANVAS, [])
        self.assertEqual([s["slot_id"] for s in layout["slots"]], ["QUESTION"])
        xml = ET.tostring(root, encoding="unicode")
        self.assertIn("Org", xml)
        self.assertIn('data-slot="QUESTION"', xml)
        for leak in ("private.png", "7/9", "Old title"):
            self.assertNotIn(leak, xml)
        for bad in ({"fixed": ["photo"]}, {"slots": {"photo": "IMAGE"}}, {"drop": ["typo"]}):
            with self.assertRaises(ValueError):
                _compile(ET.fromstring(svg), "content", {**rules, **bad}, CANVAS, [])

    def test_navigation_follows_active_payload(self):
        root = ET.fromstring("""<svg xmlns="http://www.w3.org/2000/svg">
          <rect x="0" y="0" width="184" height="720" fill="#112233"/>
          <rect x="0" y="146" width="184" height="42" fill="#FFFFFF"/>
          <text x="20" y="175" fill="#112233" font-size="20">One</text>
          <text x="20" y="245" fill="#FFFFFF" font-size="20">Two</text>
          <path d="M 0 162 L 12 162 L 6 170 Z" fill="#112233"/>
        </svg>""")
        layout = _compile(root, "content", {}, CANVAS, [])
        self.assertEqual(layout["navigation"]["positions"]["NAV_02"], 216)
        self.assertGreater(layout["body_canvas"]["x"], 184)
        self.assertEqual(root[-1].get("data-visible-if-slot"), "NAV_01")

    def test_open_body_is_scoped_and_retains_selectable_table(self):
        table = {"id": "results", "kind": "table", "box": [.5, 0, .5, 1],
                 "headers": ["组别", "次数"], "rows": [["甲", 8], ["乙", 3]]}
        background = {"id": "disk", "kind": "ellipse", "box": [0, 0, .45, .7]}
        nodes = render_open_body({"elements": [TEXT, background, table]}, BODY, str)
        self.assertEqual([n.get("id") for n in nodes], ["body-disk", "body-claim", "body-results"])
        self.assertEqual(nodes[2].get("data-pptx-table"), "true")
        self.assertEqual(float(nodes[1].get("data-pptx-box-x")), BODY["x"])
        for bad in ({"id": "claim"}, {"box": [0, 0, .2, .1]}, {"box": [.6, 0, .5, .5]},
                    {"text": "很长" * 100}, {"box": [float("nan"), 0, .1, .1]}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                render_open_body({"elements": [TEXT, {**TEXT, "id": "extra", "box": [.5, 0, .4, .3], **bad}]}, BODY, str)

    def test_official_template_only_uses_declared_canvas(self):
        template = load_template(ROOT / "templates/layouts/academic_general")
        slide = {"role": "content", "slot_payload": {"PAGE_TITLE": "测试", "CHAPTER_LABEL": "概念",
                 "KEY_MESSAGE": "待验证的构想", "PAGE_NUM": "1"},
                 "composition": {"kind": "open_body", "elements": [TEXT]}}
        layout = resolve_layout(template, slide)
        tree, _ = render_slide(template, layout, slide, plan_dir=ROOT, assets_dir=ROOT)
        claim = next(n for n in tree.iter() if n.get("id") == "body-claim")
        self.assertEqual(float(claim.get("data-pptx-box-y")), layout["body_canvas"]["y"])
        with self.assertRaises(SemanticTemplateError):
            render_slide(template, {**layout, "role": "cover"}, slide, plan_dir=ROOT, assets_dir=ROOT)
