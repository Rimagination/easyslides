#!/usr/bin/env python3
"""Validate exported PPTX text layout before delivery.

This is an exit-gate validator for issues that are easy to miss in SVG or
template-level checks: text overflow, stacked text boxes, off-slide text, and
font-size collapse. It intentionally uses conservative estimates so a warning
can be inspected before the deck ships.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from pptx import Presentation

try:
    from scripts import layout_metrics
except ImportError:  # pragma: no cover - direct script execution
    import layout_metrics

try:  # Pillow is listed in requirements, but keep the CLI useful without it.
    from PIL import ImageFont

    HAS_PIL = True
except Exception:  # pragma: no cover - depends on local environment
    ImageFont = None
    HAS_PIL = False


EMU_PER_INCH = layout_metrics.EMU_PER_INCH
PT_PER_INCH = layout_metrics.PT_PER_INCH
SCHEMA_VERSION = "easyslides.pptx_text_layout_report.v1"
MIN_READABLE_FONT_PT = 8.0
OVERFLOW_BLOCK_RATIO = 1.10
OVERLAP_BLOCK_RATIO = 0.65
OVERLAP_MIN_AREA_IN2 = 0.08
OFF_SLIDE_TOLERANCE_IN = 0.08
CONTROL_CONTAINER_MAX_HEIGHT_IN = 1.0
CONTROL_CENTER_TOLERANCE_IN = 0.05
ROUNDED_CONTROL_PRSTS = frozenset({
    "roundrect",
    "round1rect",
    "round2samerect",
    "round2diagrect",
    "wedgeroundrectcallout",
    "roundrectangularcallout",
})
AffineMatrix = tuple[float, float, float, float, float, float]
Point = tuple[float, float]
IDENTITY_MATRIX: AffineMatrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
PPTX_NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
}


@dataclass(frozen=True)
class TextBox:
    slide_number: int
    shape_index: int
    name: str
    text: str
    x: float
    y: float
    w: float
    h: float
    usable_w: float
    usable_h: float
    font_name: str
    font_size_pt: float
    line_spacing: float
    wrap: str = "square"

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    @property
    def area(self) -> float:
        return max(0.0, self.w) * max(0.0, self.h)

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2


@dataclass(frozen=True)
class ShapeBox:
    slide_number: int
    shape_index: int
    name: str
    x: float
    y: float
    w: float
    h: float
    fill: str | None = None
    prst: str | None = None
    has_custom_geom: bool = False
    is_rectangular_cust_geom: bool = False

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    @property
    def area(self) -> float:
        return max(0.0, self.w) * max(0.0, self.h)

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2


def _inches(value: int | float | None) -> float:
    return layout_metrics.emu_to_in(value)


def _matrix_multiply(left: AffineMatrix, right: AffineMatrix) -> AffineMatrix:
    return layout_metrics.matrix_multiply(left, right)


def _rotate_matrix(angle_deg: float, cx: float, cy: float) -> AffineMatrix:
    return layout_metrics.rotate_matrix(angle_deg, cx, cy)


def _transform_point(matrix: AffineMatrix, x: float, y: float) -> tuple[float, float]:
    return layout_metrics.transform_point(matrix, x, y)


def _transform_rect(
    matrix: AffineMatrix,
    x: float,
    y: float,
    w: float,
    h: float,
) -> tuple[float, float, float, float]:
    box = layout_metrics.transform_box(layout_metrics.Box(x, y, w, h), matrix)
    return box.x, box.y, box.width, box.height


def _xfrm_rect(xfrm: ET.Element | None) -> tuple[float, float, float, float] | None:
    off = xfrm.find("a:off", PPTX_NS) if xfrm is not None else None
    ext = xfrm.find("a:ext", PPTX_NS) if xfrm is not None else None
    if off is None or ext is None:
        return None
    return (
        _inches(off.attrib.get("x")),
        _inches(off.attrib.get("y")),
        _inches(ext.attrib.get("cx")),
        _inches(ext.attrib.get("cy")),
    )


def _xfrm_rotation_matrix(xfrm: ET.Element | None, rect: tuple[float, float, float, float]) -> AffineMatrix:
    if xfrm is None:
        return IDENTITY_MATRIX
    raw = xfrm.attrib.get("rot")
    if not raw:
        return IDENTITY_MATRIX
    try:
        angle_deg = float(raw) / 60000.0
    except ValueError:
        return IDENTITY_MATRIX
    if not angle_deg:
        return IDENTITY_MATRIX
    x, y, w, h = rect
    return _rotate_matrix(angle_deg, x + w / 2, y + h / 2)


def _group_child_matrix(grp: ET.Element) -> AffineMatrix:
    xfrm = grp.find("p:grpSpPr/a:xfrm", PPTX_NS)
    outer = _xfrm_rect(xfrm)
    ch_off = xfrm.find("a:chOff", PPTX_NS) if xfrm is not None else None
    ch_ext = xfrm.find("a:chExt", PPTX_NS) if xfrm is not None else None
    if outer is None or ch_off is None or ch_ext is None:
        return IDENTITY_MATRIX
    x, y, w, h = outer
    child_x = _inches(ch_off.attrib.get("x"))
    child_y = _inches(ch_off.attrib.get("y"))
    child_w = _inches(ch_ext.attrib.get("cx"))
    child_h = _inches(ch_ext.attrib.get("cy"))
    sx = w / child_w if child_w else 1.0
    sy = h / child_h if child_h else 1.0
    scale_translate: AffineMatrix = (sx, 0.0, 0.0, sy, x - child_x * sx, y - child_y * sy)
    return _matrix_multiply(_xfrm_rotation_matrix(xfrm, outer), scale_translate)


def _first_run_font(shape) -> tuple[str, float]:
    font_name = "Arial"
    font_size = 12.0
    for para in shape.text_frame.paragraphs:
        for run in para.runs:
            if run.font.name:
                font_name = run.font.name
            if run.font.size is not None:
                font_size = float(run.font.size.pt)
            if run.text:
                return font_name, font_size
    return font_name, font_size


def _line_spacing(shape, font_size: float) -> float:
    for para in shape.text_frame.paragraphs:
        value = para.line_spacing
        if isinstance(value, float):
            return max(value, 1.0)
        if value is not None:
            try:
                return max(float(value.pt) / max(font_size, 1.0), 1.0)
            except Exception:
                pass
    return 1.2


def _usable_dimensions(shape) -> tuple[float, float]:
    tf = shape.text_frame
    margin_left = _inches(tf.margin_left) if tf.margin_left is not None else 0.05
    margin_right = _inches(tf.margin_right) if tf.margin_right is not None else 0.05
    margin_top = _inches(tf.margin_top) if tf.margin_top is not None else 0.05
    margin_bottom = _inches(tf.margin_bottom) if tf.margin_bottom is not None else 0.05
    usable_w = max(0.01, _inches(shape.width) - margin_left - margin_right)
    usable_h = max(0.01, _inches(shape.height) - margin_top - margin_bottom)
    return usable_w, usable_h


def _iter_text_boxes(prs: Presentation) -> list[TextBox]:
    boxes: list[TextBox] = []
    for slide_number, slide in enumerate(prs.slides, start=1):
        for shape_index, shape in enumerate(slide.shapes, start=1):
            if not getattr(shape, "has_text_frame", False):
                continue
            text = shape.text_frame.text.strip()
            if not text:
                continue
            font_name, font_size = _first_run_font(shape)
            usable_w, usable_h = _usable_dimensions(shape)
            boxes.append(
                TextBox(
                    slide_number=slide_number,
                    shape_index=shape_index,
                    name=getattr(shape, "name", ""),
                    text=text,
                    x=_inches(shape.left),
                    y=_inches(shape.top),
                    w=_inches(shape.width),
                    h=_inches(shape.height),
                    usable_w=usable_w,
                    usable_h=usable_h,
                    font_name=font_name,
                    font_size_pt=font_size,
                    line_spacing=_line_spacing(shape, font_size),
                    wrap="none" if shape.text_frame.word_wrap is False else "square",
                )
            )
    return boxes


def _pptx_slide_order(pptx_path: Path) -> list[str]:
    with zipfile.ZipFile(pptx_path) as zf:
        pres = ET.fromstring(zf.read("ppt/presentation.xml"))
        rels = ET.fromstring(zf.read("ppt/_rels/presentation.xml.rels"))
        relmap = {
            rel.attrib["Id"]: rel.attrib["Target"]
            for rel in rels.findall("rel:Relationship", PPTX_NS)
            if rel.attrib.get("Id") and rel.attrib.get("Target")
        }
        ordered: list[str] = []
        for slide_id in pres.findall(".//p:sldId", PPTX_NS):
            rid = slide_id.attrib.get(f"{{{PPTX_NS['r']}}}id")
            target = relmap.get(rid or "")
            if target:
                ordered.append("ppt/" + target.lstrip("../"))
        return ordered


def _raw_text(sp: ET.Element) -> str:
    paragraphs: list[str] = []
    for paragraph in sp.findall(".//a:p", PPTX_NS):
        chunks = [node.text or "" for node in paragraph.findall(".//a:t", PPTX_NS)]
        text = "".join(chunks).strip()
        if text:
            paragraphs.append(text)
    return "\n".join(paragraphs).strip()


def _raw_font(sp: ET.Element) -> tuple[str, float]:
    font_name = "Arial"
    font_size = 12.0
    rpr = sp.find(".//a:rPr", PPTX_NS)
    if rpr is not None:
        sz = rpr.attrib.get("sz")
        if sz:
            try:
                font_size = float(sz) / 100.0
            except ValueError:
                pass
        latin = rpr.find("a:latin", PPTX_NS)
        if latin is not None and latin.attrib.get("typeface"):
            font_name = latin.attrib["typeface"]
    return font_name, font_size


def _raw_body_margins(sp: ET.Element) -> tuple[float, float, float, float]:
    body_pr = sp.find(".//a:bodyPr", PPTX_NS)
    if body_pr is None:
        return 0.05, 0.05, 0.05, 0.05

    def margin(name: str) -> float:
        value = body_pr.attrib.get(name)
        if value is None:
            return 0.05
        try:
            return max(0.0, layout_metrics.emu_to_in(float(value)))
        except (TypeError, ValueError):
            return 0.05

    return margin("lIns"), margin("rIns"), margin("tIns"), margin("bIns")


def _raw_alignment(sp: ET.Element) -> str:
    ppr = sp.find(".//a:pPr", PPTX_NS)
    return ppr.attrib.get("algn", "l") if ppr is not None else "l"


def _raw_body_anchor(sp: ET.Element) -> str:
    body_pr = sp.find(".//a:bodyPr", PPTX_NS)
    return str(body_pr.attrib.get("anchor") or "t").lower() if body_pr is not None else "t"


def _raw_body_wrap(sp: ET.Element) -> str:
    body_pr = sp.find(".//a:bodyPr", PPTX_NS)
    if body_pr is None:
        return "square"
    return str(body_pr.attrib.get("wrap") or "square").lower()


def _raw_shape_fill(sp: ET.Element) -> str | None:
    solid = sp.find("p:spPr/a:solidFill/a:srgbClr", PPTX_NS)
    if solid is not None and solid.attrib.get("val"):
        return f"#{solid.attrib['val'].upper()}"
    solid_scheme = sp.find("p:spPr/a:solidFill/a:schemeClr", PPTX_NS)
    if solid_scheme is not None and solid_scheme.attrib.get("val"):
        return solid_scheme.attrib["val"]
    return None


def _raw_shape_prst(sp: ET.Element) -> str | None:
    prst = sp.find("p:spPr/a:prstGeom", PPTX_NS)
    return prst.attrib.get("prst") if prst is not None else None


def _raw_shape_has_custom_geom(sp: ET.Element) -> bool:
    return sp.find("p:spPr/a:custGeom", PPTX_NS) is not None


def _pt_xy(elem: ET.Element | None) -> Point | None:
    if elem is None:
        return None
    try:
        x, y = float(elem.attrib["x"]), float(elem.attrib["y"])
    except (KeyError, TypeError, ValueError):
        return None
    return (x, y) if math.isfinite(x) and math.isfinite(y) else None


def _raw_shape_is_rectangular_cust_geom(sp: ET.Element) -> bool:
    """Return True if a:custGeom encodes a closed axis-aligned rectangle or rounded-rect control.

    Open curves and freeform scientific illustration paths return False so they
    are not mistaken for UI control containers, while closed rectangles and
    asymmetric rounded-rectangle custGeoms (e.g. convert_rect with rx != ry)
    remain subject to vertical-centering checks.
    """
    paths = sp.findall("p:spPr/a:custGeom/a:pathLst/a:path", PPTX_NS)
    if len(paths) != 1:
        return False
    cmds = list(paths[0])
    tags = [c.tag.rsplit("}", 1)[-1] for c in cmds]
    if "close" not in tags or not tags or tags[0] != "moveTo":
        return False
    close_idx = tags.index("close")
    if any(t != "close" for t in tags[close_idx:]):
        return False

    start = _pt_xy(cmds[0].find("a:pt", PPTX_NS))
    if start is None:
        return False

    lines: list[tuple[Point, Point]] = []
    curves: list[tuple[Point, Point, Point, Point]] = []
    points = [start]
    cur = start
    for cmd, tag in zip(cmds[1:close_idx], tags[1:close_idx]):
        segment_points = []
        for node in cmd.findall("a:pt", PPTX_NS):
            point = _pt_xy(node)
            if point is None:
                return False
            segment_points.append(point)
        if tag == "lnTo" and len(segment_points) == 1:
            (end,) = segment_points
            if cur != end:
                lines.append((cur, end))
        elif tag == "cubicBezTo" and len(segment_points) == 3:
            control1, control2, end = segment_points
            curves.append((cur, control1, control2, end))
        else:
            return False
        points.append(end)
        cur = end

    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    span_x, span_y = max_x - min_x, max_y - min_y
    if span_x <= 0 or span_y <= 0:
        return False
    # A wide rectangle's horizontal tolerance must not collapse its vertical corners.
    tol_x, tol_y = span_x * 0.02, span_y * 0.02

    def _same_point(a: Point, b: Point) -> bool:
        return abs(a[0] - b[0]) <= tol_x and abs(a[1] - b[1]) <= tol_y

    def _on_x_edge(x: float) -> bool:
        return abs(x - min_x) <= tol_x or abs(x - max_x) <= tol_x

    def _on_y_edge(y: float) -> bool:
        return abs(y - min_y) <= tol_y or abs(y - max_y) <= tol_y

    if not _same_point(cur, start):
        lines.append((cur, start))
    for p1, p2 in lines:
        horiz = abs(p1[1] - p2[1]) <= tol_y and _on_y_edge(p1[1])
        vert = abs(p1[0] - p2[0]) <= tol_x and _on_x_edge(p1[0])
        if not (horiz or vert):
            return False

    if not curves:
        corners: list[Point] = []
        for p in points:
            if not any(_same_point(p, q) for q in corners):
                corners.append(p)
        return len(corners) == 4 and all(_on_x_edge(p[0]) and _on_y_edge(p[1]) for p in corners)

    # A rounded rectangle has straight sides and one tangent arc at each corner.
    if len(curves) != 4 or not 1 <= len(lines) <= 4:
        return False
    arc_corners: set[tuple[bool, bool]] = set()
    for p1, control1, control2, p2 in curves:
        for axis, tol in ((0, tol_x), (1, tol_y)):
            low, high = sorted((p1[axis], p2[axis]))
            if any(not low - tol <= point[axis] <= high + tol for point in (control1, control2)):
                return False
        if (
            _on_y_edge(p1[1]) and _on_x_edge(p2[0])
            and abs(p1[1] - control1[1]) <= tol_y and abs(p2[0] - control2[0]) <= tol_x
        ):
            corner_x, corner_y = p2[0], p1[1]
        elif (
            _on_x_edge(p1[0]) and _on_y_edge(p2[1])
            and abs(p1[0] - control1[0]) <= tol_x and abs(p2[1] - control2[1]) <= tol_y
        ):
            corner_x, corner_y = p1[0], p2[1]
        else:
            return False
        arc_corners.add((corner_x - min_x > span_x / 2, corner_y - min_y > span_y / 2))
    return len(arc_corners) == 4


def _measure_text_width_pt(text: str, font_name: str, size_pt: float) -> float:
    font = _load_font(font_name, size_pt)
    return max(
        (
            sum(_char_width(ch, font, size_pt) for ch in line)
            for line in (text.splitlines() or [text])
        ),
        default=0.0,
    )


def _raw_visual_box(
    sp: ET.Element,
    text: str,
    x: float,
    y: float,
    w: float,
    h: float,
    font_name: str,
    font_size: float,
) -> tuple[float, float, float, float]:
    visual_w = max(0.01, _measure_text_width_pt(text, font_name, font_size) / PT_PER_INCH)
    line_count = max(1, len(text.splitlines()))
    visual_h = max(0.01, line_count * font_size * 1.2 / PT_PER_INCH)
    alignment = _raw_alignment(sp)
    if alignment == "ctr":
        visual_x = x + (w - visual_w) / 2
    elif alignment == "r":
        visual_x = x + w - visual_w
    else:
        visual_x = x
    anchor = _raw_body_anchor(sp)
    if anchor in {"ctr", "middle", "center"}:
        visual_y = y + (h - min(visual_h, h)) / 2
    elif anchor in {"b", "bottom"}:
        visual_y = y + h - min(visual_h, h)
    else:
        visual_y = y
    return visual_x, visual_y, visual_w, min(max(visual_h, 0.01), max(h, visual_h))


def _iter_shape_boxes_from_xml(pptx_path: str | Path) -> list[ShapeBox]:
    pptx_path = Path(pptx_path)
    boxes: list[ShapeBox] = []
    with zipfile.ZipFile(pptx_path) as zf:
        for slide_number, slide_name in enumerate(_pptx_slide_order(pptx_path), start=1):
            root = ET.fromstring(zf.read(slide_name))
            shape_index = 0

            def walk(parent: ET.Element, matrix: AffineMatrix) -> None:
                nonlocal shape_index
                for child in parent:
                    tag = child.tag.rsplit("}", 1)[-1] if "}" in child.tag else child.tag
                    if tag == "grpSp":
                        walk(child, _matrix_multiply(matrix, _group_child_matrix(child)))
                        continue
                    if tag != "sp":
                        walk(child, matrix)
                        continue
                    shape_index += 1
                    sp = child
                    if _raw_text(sp):
                        continue
                    xfrm = sp.find("p:spPr/a:xfrm", PPTX_NS)
                    rect = _xfrm_rect(xfrm)
                    if rect is None:
                        continue
                    x, y, w, h = _transform_rect(_xfrm_rotation_matrix(xfrm, rect), *rect)
                    x, y, w, h = _transform_rect(matrix, x, y, w, h)
                    c_nv_pr = sp.find("p:nvSpPr/p:cNvPr", PPTX_NS)
                    name = c_nv_pr.attrib.get("name", "") if c_nv_pr is not None else ""
                    boxes.append(
                        ShapeBox(
                            slide_number=slide_number,
                            shape_index=shape_index,
                            name=name or f"raw_xml_shape_{shape_index}",
                            x=x,
                            y=y,
                            w=w,
                            h=h,
                            fill=_raw_shape_fill(sp),
                            prst=_raw_shape_prst(sp),
                            has_custom_geom=_raw_shape_has_custom_geom(sp),
                            is_rectangular_cust_geom=_raw_shape_is_rectangular_cust_geom(sp),
                        )
                    )

            walk(root, IDENTITY_MATRIX)
    return boxes


def _iter_text_boxes_from_xml(pptx_path: str | Path) -> list[TextBox]:
    pptx_path = Path(pptx_path)
    boxes: list[TextBox] = []
    with zipfile.ZipFile(pptx_path) as zf:
        for slide_number, slide_name in enumerate(_pptx_slide_order(pptx_path), start=1):
            root = ET.fromstring(zf.read(slide_name))
            shape_index = 0

            def walk(parent: ET.Element, matrix: AffineMatrix) -> None:
                nonlocal shape_index
                for child in parent:
                    tag = child.tag.rsplit("}", 1)[-1] if "}" in child.tag else child.tag
                    if tag == "grpSp":
                        walk(child, _matrix_multiply(matrix, _group_child_matrix(child)))
                        continue
                    if tag != "sp":
                        walk(child, matrix)
                        continue
                    shape_index += 1
                    sp = child
                    text = _raw_text(sp)
                    if not text:
                        continue
                    xfrm = sp.find("p:spPr/a:xfrm", PPTX_NS)
                    rect = _xfrm_rect(xfrm)
                    if rect is None:
                        continue
                    x, y, w, h = rect
                    margin_left, margin_right, margin_top, margin_bottom = _raw_body_margins(sp)
                    font_name, font_size = _raw_font(sp)
                    visual_x, visual_y, visual_w, visual_h = _raw_visual_box(
                        sp, text, x, y, w, h, font_name, font_size
                    )
                    visual_x, visual_y, visual_w, visual_h = _transform_rect(
                        _xfrm_rotation_matrix(xfrm, rect),
                        visual_x,
                        visual_y,
                        visual_w,
                        visual_h,
                    )
                    visual_x, visual_y, visual_w, visual_h = _transform_rect(
                        matrix,
                        visual_x,
                        visual_y,
                        visual_w,
                        visual_h,
                    )
                    name = ""
                    c_nv_pr = sp.find("p:nvSpPr/p:cNvPr", PPTX_NS)
                    if c_nv_pr is not None:
                        name = c_nv_pr.attrib.get("name", "")
                    boxes.append(
                        TextBox(
                            slide_number=slide_number,
                            shape_index=shape_index,
                            name=name or f"raw_xml_shape_{shape_index}",
                            text=text,
                            x=visual_x,
                            y=visual_y,
                            w=visual_w,
                            h=visual_h,
                            usable_w=max(0.01, w - margin_left - margin_right),
                            usable_h=max(0.01, h - margin_top - margin_bottom),
                            font_name=font_name,
                            font_size_pt=font_size,
                            line_spacing=1.2,
                            wrap=_raw_body_wrap(sp),
                        )
                    )

            walk(root, IDENTITY_MATRIX)
    return boxes


def _shape_name(shape: ET.Element, fallback: str) -> str:
    c_nv_pr = shape.find(".//p:cNvPr", PPTX_NS)
    if c_nv_pr is not None and c_nv_pr.attrib.get("name"):
        return c_nv_pr.attrib["name"]
    return fallback


def _negative_extent_issues_from_xml(pptx_path: str | Path) -> list[dict[str, Any]]:
    pptx_path = Path(pptx_path)
    issues: list[dict[str, Any]] = []
    shape_tags = {"sp", "pic", "grpSp", "graphicFrame", "cxnSp"}
    with zipfile.ZipFile(pptx_path) as zf:
        for slide_number, slide_name in enumerate(_pptx_slide_order(pptx_path), start=1):
            root = ET.fromstring(zf.read(slide_name))
            shape_index = 0

            def walk(parent: ET.Element) -> None:
                nonlocal shape_index
                for child in parent:
                    tag = child.tag.rsplit("}", 1)[-1] if "}" in child.tag else child.tag
                    if tag in shape_tags:
                        shape_index += 1
                        xfrm = child.find(".//a:xfrm", PPTX_NS)
                        ext = xfrm.find("a:ext", PPTX_NS) if xfrm is not None else None
                        if ext is not None:
                            try:
                                cx = int(float(ext.attrib.get("cx", "0")))
                                cy = int(float(ext.attrib.get("cy", "0")))
                            except ValueError:
                                cx = cy = 0
                            if cx < 0 or cy < 0:
                                issues.append(
                                    {
                                        "code": "PPTX-INVALID-NEGATIVE-EXTENT",
                                        "severity": "blocking",
                                        "slide_number": slide_number,
                                        "shape_index": shape_index,
                                        "shape_name": _shape_name(child, f"raw_xml_shape_{shape_index}"),
                                        "message": "DrawingML shape has a negative a:ext cx/cy; PowerPoint may repair or corrupt the slide.",
                                        "details": {
                                            "slide_part": slide_name,
                                            "cx_emu": cx,
                                            "cy_emu": cy,
                                            "cx_in": round(_inches(cx), 3),
                                            "cy_in": round(_inches(cy), 3),
                                        },
                                    }
                                )
                    walk(child)

            walk(root)
    return issues


def _font_candidates(font_name: str) -> list[Path]:
    normalized = font_name.lower().replace(" ", "")
    names = [
        f"{normalized}.ttf",
        f"{normalized}.otf",
        "arial.ttf",
        "calibri.ttf",
        "aptos.ttf",
        "segoeui.ttf",
    ]
    roots = [
        Path("C:/Windows/Fonts"),
        Path("/System/Library/Fonts"),
        Path("/Library/Fonts"),
        Path("/usr/share/fonts/truetype"),
        Path("/usr/share/fonts"),
    ]
    return [root / name for root in roots for name in names]


def _load_font(font_name: str, size_pt: float):
    if not HAS_PIL:
        return None
    for path in _font_candidates(font_name):
        if path.exists():
            try:
                return ImageFont.truetype(str(path), max(1, int(round(size_pt))))
            except Exception:
                continue
    try:  # pragma: no cover - only used when no local font path is found
        return ImageFont.load_default()
    except Exception:
        return None


def _char_width(ch: str, font, size_pt: float) -> float:
    if font is not None:
        if hasattr(font, "getlength"):
            return float(font.getlength(ch))
        bbox = font.getbbox(ch)
        return float(bbox[2] - bbox[0]) if bbox else 0.0
    size_px = layout_metrics.pt_to_px(size_pt)
    return layout_metrics.px_to_pt(layout_metrics.estimate_text_width_px(ch, size_px))


def _measure_lines(text: str, font_name: str, size_pt: float, width_pt: float) -> int:
    if width_pt <= 0:
        return math.inf
    font = _load_font(font_name, size_pt)
    lines = 0
    for paragraph in text.splitlines() or [""]:
        current = 0.0
        saw_char = False
        for ch in paragraph:
            char_w = _char_width(ch, font, size_pt)
            if saw_char and current + char_w > width_pt:
                lines += 1
                current = 0.0
            current += char_w
            saw_char = True
        lines += 1
    return max(lines, 1)


def _explicit_line_count(text: str) -> int:
    return max(1, len(text.splitlines()) or 1)


def _measure_lines_for_box(box: TextBox, width_pt: float) -> int:
    if box.wrap == "none":
        return _explicit_line_count(box.text)
    return _measure_lines(box.text, box.font_name, box.font_size_pt, width_pt)


def _issue(code: str, message: str, box: TextBox, severity: str = "blocking", **details: Any) -> dict[str, Any]:
    return {
        "code": code,
        "severity": severity,
        "slide_number": box.slide_number,
        "shape_index": box.shape_index,
        "shape_name": box.name,
        "message": message,
        "details": {
            "text_preview": box.text[:120],
            "x": round(box.x, 3),
            "y": round(box.y, 3),
            "w": round(box.w, 3),
            "h": round(box.h, 3),
            "font_name": box.font_name,
            "font_size_pt": round(box.font_size_pt, 2),
            "wrap": box.wrap,
            **details,
        },
    }


def _overlap_area(a: TextBox, b: TextBox) -> float:
    dx = min(a.right, b.right) - max(a.x, b.x)
    dy = min(a.bottom, b.bottom) - max(a.y, b.y)
    if dx <= 0 or dy <= 0:
        return 0.0
    return dx * dy


def _shape_text_overlap_area(text: TextBox, shape: ShapeBox) -> float:
    dx = min(text.right, shape.right) - max(text.x, shape.x)
    dy = min(text.bottom, shape.bottom) - max(text.y, shape.y)
    if dx <= 0 or dy <= 0:
        return 0.0
    return dx * dy


def _horizontal_overlap_ratio(a: TextBox, b: ShapeBox) -> float:
    dx = min(a.right, b.right) - max(a.x, b.x)
    if dx <= 0:
        return 0.0
    return dx / max(min(a.w, b.w), 0.01)


def _point_in_shape(shape: ShapeBox, x: float, y: float) -> bool:
    return shape.x <= x <= shape.right and shape.y <= y <= shape.bottom


def _hex_luminance(fill: str | None) -> float | None:
    if not fill or not fill.startswith("#") or len(fill) != 7:
        return None
    try:
        r = int(fill[1:3], 16) / 255.0
        g = int(fill[3:5], 16) / 255.0
        b = int(fill[5:7], 16) / 255.0
    except ValueError:
        return None
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _is_control_container(shape: ShapeBox) -> bool:
    if shape.w <= 0 or shape.h <= 0:
        return False
    if shape.h < 0.14 or shape.h > CONTROL_CONTAINER_MAX_HEIGHT_IN:
        return False
    if shape.w < 0.25 or shape.w > 8.0:
        return False
    # Exempt open/non-rectangular freeform paths (a:custGeom) such as inline
    # scientific illustration curves while still checking closed rectangular /
    # asymmetric rounded-rectangle custGeoms and all preset geometry controls.
    if shape.has_custom_geom and not shape.is_rectangular_cust_geom:
        return False
    fill_luma = _hex_luminance(shape.fill)
    rounded = (shape.prst or "").lower() in ROUNDED_CONTROL_PRSTS
    dark_or_colored = bool(shape.fill) and (fill_luma is None or fill_luma < 0.92)
    return rounded or dark_or_colored


def _is_control_text_for_container(text: TextBox, shape: ShapeBox) -> bool:
    if text.h > shape.h * 1.20 or text.h < shape.h * 0.10:
        return False
    if _horizontal_overlap_ratio(text, shape) < 0.45 and not _point_in_shape(shape, text.cx, text.cy):
        return False
    if _shape_text_overlap_area(text, shape) <= 0:
        return False
    return True


def _is_bottom_caption(text: TextBox, shape: ShapeBox) -> bool:
    """Exclude image/card captions from the single-control center check."""
    if text.h > 0.30 or text.cy < shape.y + shape.h * 0.60:
        return False
    if abs(text.cx - shape.cx) > shape.w * 0.18:
        return False
    return text.bottom >= shape.bottom - 0.32


def _is_compound_card_text(text: TextBox, shape: ShapeBox, boxes: list[TextBox]) -> bool:
    """Return whether the shape contains multiple text roles, not one control label."""
    siblings = [
        candidate
        for candidate in boxes
        if candidate.slide_number == text.slide_number
        and candidate.shape_index != text.shape_index
        and _shape_text_overlap_area(candidate, shape) > 0
    ]
    return bool(siblings)


def _control_container_for_text(
    text: TextBox,
    shapes: list[ShapeBox],
    boxes: list[TextBox],
) -> ShapeBox | None:
    candidates: list[tuple[float, float, float, ShapeBox]] = []
    for shape in shapes:
        if shape.slide_number != text.slide_number:
            continue
        if not _is_control_container(shape):
            continue
        if not _is_control_text_for_container(text, shape):
            continue
        if _is_bottom_caption(text, shape) or _is_compound_card_text(text, shape, boxes):
            continue
        # Exported source templates can retain a partially overlapping control
        # behind a newly composed component. Prefer the shape that actually
        # contains the label before comparing its geometry to the label.
        text_coverage = _shape_text_overlap_area(text, shape) / max(text.area, 0.01)
        center_delta = abs(text.cy - shape.cy)
        candidates.append((-text_coverage, center_delta, shape.area, shape))
    if not candidates:
        return None
    _coverage, _delta, _area, shape = min(candidates, key=lambda item: item[:3])
    return shape


def _pagination_issues(prs: Presentation) -> list[dict[str, Any]]:
    """Check explicit native footer counters; never interpret body fractions as pages."""
    pattern = re.compile(r"(?:[Pp]age\s*)?(\d{1,3})(\s*/\s*)(\d{1,3})")
    entries = []
    issues = []
    def native_shapes(shapes, transform=(1, 1, 0, 0)):
        sx, sy, ox, oy = transform
        for shape in shapes:
            geometry = (ox + shape.left * sx, oy + shape.top * sy,
                        shape.width * sx, shape.height * sy)
            if hasattr(shape, 'shapes'):
                xfrm = shape._element.grpSpPr.xfrm
                if xfrm is not None and xfrm.chExt.cx and xfrm.chExt.cy:
                    gx, gy = geometry[2] / xfrm.chExt.cx, geometry[3] / xfrm.chExt.cy
                    yield from native_shapes(shape.shapes, (gx, gy,
                        geometry[0] - xfrm.chOff.x * gx, geometry[1] - xfrm.chOff.y * gy))
            else:
                yield shape, geometry
    for index, slide in enumerate(prs.slides, 1):
        for shape, geometry in native_shapes(slide.shapes):
            if not shape.has_text_frame or geometry[1] < prs.slide_height * .90:
                continue
            text = shape.text.strip()
            match = pattern.fullmatch(text)
            if not match:
                continue
            # Compare explicit DrawingML styling, including color and paragraph alignment.
            visual_attributes = {'sz', 'b', 'i', 'u', 'strike', 'spc', 'baseline', 'typeface', 'val', 'algn'}
            style = tuple(sorted(set((node.tag, tuple(sorted((k, v) for k, v in node.attrib.items()
                                                                          if k in visual_attributes)))
                          for node in shape._element.iter()
                          if node.tag.rsplit('}', 1)[-1] in
                          ('rPr', 'defRPr', 'latin', 'ea', 'srgbClr', 'schemeClr', 'pPr'))))
            signature = (re.sub(r'\d+', '#', text),
                         len(match[1]) if match[1].startswith('0') else 0, style, len(match[3]))
            entries.append((index, shape, match, signature, geometry))
    if not entries:
        return issues
    first, base, _, signature, base_geometry = entries[0]
    offset = int(entries[0][2][1]) - first
    total = int(entries[0][2][3])
    valid_totals = {len(prs.slides) + offset, max(e[0] for e in entries) + offset}
    seen = set()
    for index, shape, match, current, geometry in entries:
        reasons = []
        if index in seen: reasons.append('duplicate footer')
        seen.add(index)
        if int(match[1]) != index + offset: reasons.append('non-sequential counter')
        if int(match[3]) != total or total not in valid_totals: reasons.append('incorrect total')
        # A zero-padded format remains valid when the counter reaches two digits.
        normalized = (current[0], signature[1] if len(match[1]) == signature[1] else current[1], current[2], current[3])
        if normalized != signature: reasons.append('format or typography drift')
        if any(abs(a - b) > 914400 * .025 for a, b in zip(geometry, base_geometry)):
            reasons.append('footer geometry drift')
        if reasons:
            issues.append({'code': 'PAGE-NUMBER-INCONSISTENT', 'severity': 'blocking',
                           'slide_number': index, 'shape_name': shape.name,
                           'message': '; '.join(reasons)})
    for index in range(first, max(seen) + 1):
        if index not in seen:
            issues.append({'code': 'PAGE-NUMBER-MISSING', 'severity': 'blocking',
                           'slide_number': index, 'message': 'Missing native footer inside numbered sequence.'})
    return issues


def _is_page_number_like(box: TextBox) -> bool:
    text = box.text.strip()
    return len(text) <= 4 and text.replace("/", "").replace("-", "").isdigit()


def _is_short_label_like(box: TextBox) -> bool:
    text = box.text.strip().replace("\n", "")
    if not text or len(text) > 6:
        return False
    if any(ch.isspace() for ch in text):
        return False
    return True


def _is_vertical_stack_label(box: TextBox) -> bool:
    lines = [line.strip() for line in box.text.splitlines() if line.strip()]
    return 2 <= len(lines) <= 6 and all(len(line) == 1 for line in lines)


def _is_template_placeholder_text(text: str) -> bool:
    stripped = re.sub(r"\s+", "", text)
    if not stripped:
        return False
    if "请添加" in stripped:
        return True
    return "添加" in stripped and any(
        token in stripped for token in ("标题", "描述", "正文", "章节", "图片名称")
    )


def _is_side_label_bleed(box: TextBox, slide_w: float, slide_h: float) -> bool:
    return (
        box.x < 0
        and box.x >= -0.45
        and box.y >= -OFF_SLIDE_TOLERANCE_IN
        and box.bottom <= slide_h + OFF_SLIDE_TOLERANCE_IN
        and box.h >= slide_h * 0.60
        and box.w <= slide_w * 0.16
    )


def _is_wrapped_visual_edge_bleed(box: TextBox, slide_w: float, slide_h: float) -> bool:
    """Ignore one-line width estimates that exceed an otherwise in-slide box."""
    if box.wrap == "none" or box.x < 0 or box.y < 0:
        return False
    return (
        box.right > slide_w + OFF_SLIDE_TOLERANCE_IN
        and box.x + box.usable_w <= slide_w + OFF_SLIDE_TOLERANCE_IN
        and box.bottom <= slide_h + OFF_SLIDE_TOLERANCE_IN
    )


def validate_pptx_text_layout(pptx_path: str | Path, *, strict=False) -> dict[str, Any]:
    pptx_path = Path(pptx_path)
    prs = Presentation(str(pptx_path))
    slide_w = _inches(prs.slide_width)
    slide_h = _inches(prs.slide_height)
    boxes = _iter_text_boxes_from_xml(pptx_path)
    shapes = _iter_shape_boxes_from_xml(pptx_path) if boxes else []
    text_box_source = "raw_xml"
    if not boxes:
        boxes = _iter_text_boxes(prs)
        shapes = []
        text_box_source = "python-pptx_fallback"
    issues: list[dict[str, Any]] = _negative_extent_issues_from_xml(pptx_path)
    issues.extend(_pagination_issues(prs))
    if strict:
        try:
            from scripts.native_fit import inspect_slide
        except ModuleNotFoundError:
            from native_fit import inspect_slide
        for index, slide in enumerate(prs.slides, 1):
            issues.extend(inspect_slide(slide._element, index))

    for box in boxes:
        width_pt = box.usable_w * PT_PER_INCH
        height_in = max(box.usable_h, box.h) if box.wrap == "none" else box.usable_h
        height_pt = height_in * PT_PER_INCH
        lines_needed = _measure_lines_for_box(box, width_pt)
        # Imported source decks often store deliberate line breaks without an
        # explicit DrawingML line-spacing element. Those paragraphs use the
        # natural single-line height; estimate 1.2 spacing only for wrapped
        # text that has to be laid out by the validator.
        line_spacing = 1.0 if "\n" in box.text else box.line_spacing
        line_height = box.font_size_pt * line_spacing
        lines_available = max(1, math.floor(height_pt / max(line_height, 1.0) + 1e-6))
        overflow_ratio = lines_needed / max(lines_available, 1)

        if (
            overflow_ratio > OVERFLOW_BLOCK_RATIO
            and not _is_short_label_like(box)
            and not _is_vertical_stack_label(box)
        ):
            placeholder = _is_template_placeholder_text(box.text)
            issues.append(
                _issue(
                    "TEXT-OVERFLOW",
                    f"Text needs {lines_needed} line(s), but the box fits {lines_available}.",
                    box,
                    severity="warning" if placeholder else "blocking",
                    lines_needed=lines_needed,
                    lines_available=lines_available,
                    overflow_ratio=round(overflow_ratio, 2),
                    measured_with_pil=HAS_PIL,
                )
            )

        if box.font_size_pt < MIN_READABLE_FONT_PT and not _is_page_number_like(box):
            issues.append(
                _issue(
                    "TEXT-FONT-TOO-SMALL",
                    f"Font size {box.font_size_pt:.1f}pt is below the readable floor.",
                    box,
                    min_readable_font_pt=MIN_READABLE_FONT_PT,
                )
            )

        if (
            box.x < -OFF_SLIDE_TOLERANCE_IN
            or box.y < -OFF_SLIDE_TOLERANCE_IN
            or box.right > slide_w + OFF_SLIDE_TOLERANCE_IN
            or box.bottom > slide_h + OFF_SLIDE_TOLERANCE_IN
        ) and not _is_side_label_bleed(box, slide_w, slide_h) and not _is_wrapped_visual_edge_bleed(
            box, slide_w, slide_h
        ):
            placeholder = _is_template_placeholder_text(box.text)
            issues.append(
                _issue(
                    "TEXT-OFF-SLIDE",
                    "Text box extends outside the slide bounds.",
                    box,
                    severity="warning" if placeholder else "blocking",
                    slide_width=round(slide_w, 3),
                    slide_height=round(slide_h, 3),
                )
            )

        if len(box.text) > 24 and (box.usable_h < 0.35 or box.usable_w < 1.0):
            issues.append(
                _issue(
                    "TEXT-LABEL-TOO-LONG",
                    "A small label-like slot contains sentence-length text.",
                    box,
                    severity="warning",
                    text_length=len(box.text),
                )
            )

        control_container = _control_container_for_text(box, shapes, boxes)
        if control_container is not None:
            center_delta = abs(box.cy - control_container.cy)
            if center_delta > CONTROL_CENTER_TOLERANCE_IN:
                issues.append(
                    _issue(
                        "CONTROL-TEXT-VERTICAL-MISALIGN",
                        "Control-like text is not vertically centered in its containing shape.",
                        box,
                        container_shape_index=control_container.shape_index,
                        container_shape_name=control_container.name,
                        container_x=round(control_container.x, 3),
                        container_y=round(control_container.y, 3),
                        container_w=round(control_container.w, 3),
                        container_h=round(control_container.h, 3),
                        text_center_y=round(box.cy, 3),
                        container_center_y=round(control_container.cy, 3),
                        center_delta=round(center_delta, 3),
                        max_center_delta=CONTROL_CENTER_TOLERANCE_IN,
                    )
                )

    for i, left in enumerate(boxes):
        for right in boxes[i + 1 :]:
            if left.slide_number != right.slide_number:
                continue
            area = _overlap_area(left, right)
            if area < OVERLAP_MIN_AREA_IN2:
                continue
            ratio = area / max(min(left.area, right.area), 0.01)
            if ratio > OVERLAP_BLOCK_RATIO:
                placeholder_overlap = _is_template_placeholder_text(left.text) and _is_template_placeholder_text(right.text)
                issues.append(
                    {
                        "code": "TEXT-OVERLAP",
                        "severity": "warning" if placeholder_overlap else "blocking",
                        "slide_number": left.slide_number,
                        "shape_index": left.shape_index,
                        "shape_name": left.name,
                        "message": "Two text boxes strongly overlap; this usually means stacked text.",
                        "details": {
                            "other_shape_index": right.shape_index,
                            "other_shape_name": right.name,
                            "overlap_ratio": round(ratio, 2),
                            "overlap_area_in2": round(area, 3),
                            "text_preview": left.text[:80],
                            "other_text_preview": right.text[:80],
                        },
                    }
                )

    blocking_count = sum(1 for issue in issues if issue["severity"] == "blocking")
    return {
        "schema_version": SCHEMA_VERSION,
        "pptx_path": str(pptx_path),
        "status": "pass" if blocking_count == 0 else "fail",
        "slide_count": len(prs.slides),
        "text_box_count": len(boxes),
        "text_box_source": text_box_source,
        "blocking_count": blocking_count,
        "warning_count": sum(1 for issue in issues if issue["severity"] == "warning"),
        "issues": issues,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pptx", help="PPTX file to validate.")
    parser.add_argument("--report", help="Optional JSON report path.")
    parser.add_argument("--strict", action="store_true", help="Also measure native runs, table cells and sibling collisions")
    args = parser.parse_args(argv)

    report = validate_pptx_text_layout(args.pptx, strict=args.strict)
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    if args.report:
        Path(args.report).write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
