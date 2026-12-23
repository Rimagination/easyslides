import unittest
from xml.etree import ElementTree as ET

from scripts.pptx_to_svg.txbody_to_svg import _build_run


A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"


class PptxToSvgTextFillTests(unittest.TestCase):
    def test_group_paint_only_reaches_shapes_declaring_group_fill(self):
        from scripts.pptx_to_svg.emu_units import Xfrm, NS
        from scripts.pptx_to_svg.shape_walker import GROUP, SHAPE, ShapeNode
        from scripts.pptx_to_svg.slide_to_svg import AssemblyContext, _convert_group
        def node(kind, paint, children=None):
            tag = "grpSpPr" if kind == GROUP else "spPr"
            geom = "" if kind == GROUP else '<a:prstGeom prst="rect"/>'
            xml = ET.fromstring(f'<p:{kind} xmlns:p="{NS["p"]}" xmlns:a="{A_NS}">'
                                f'<p:{tag}>{geom}{paint}</p:{tag}></p:{kind}>')
            return ShapeNode(kind, xml, Xfrm(0,0,100,50), children=children or [])
        inherited = node(SHAPE, "<a:grpFill/>")
        clear = node(SHAPE, "<a:noFill/>")
        nested = node(GROUP, "<a:grpFill/>", [inherited, clear])
        outer = node(GROUP, '<a:solidFill><a:srgbClr val="0D5DBE"/></a:solidFill>', [nested])
        ctx = AssemblyContext(None, None, None)
        svg = _convert_group(outer, ctx, top_level=True)
        self.assertEqual(svg.count('fill="#0D5DBE"'), 1)
        self.assertIn('fill="none"', svg)
        self.assertIsNone(ctx.group_fill)

    def test_gradient_text_fill_uses_first_resolved_stop_instead_of_default_black(self):
        rpr = ET.fromstring(
            f"""<a:rPr xmlns:a="{A_NS}" sz="3600">
  <a:gradFill>
    <a:gsLst>
      <a:gs pos="0"><a:srgbClr val="EBA967"/></a:gs>
      <a:gs pos="100000"><a:srgbClr val="FBECDD"/></a:gs>
    </a:gsLst>
    <a:lin ang="0"/>
  </a:gradFill>
</a:rPr>"""
        )

        run = _build_run("Title", rpr, None, None, {}, default_fill="#000000")

        self.assertEqual(run.fill, "#EBA967")
        self.assertEqual(run.fill_opacity, 1.0)


if __name__ == "__main__":
    unittest.main()
