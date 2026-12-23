"""Render a free composition inside a template-owned body_canvas, in native units."""
from __future__ import annotations

import math
import re
from pathlib import Path
from xml.etree import ElementTree as ET
from PIL import Image

try:
    from scripts.academic_composition import TEXT_SIZES, _node, _table, _text, _wrap
    from scripts.layout_metrics import Box, contains, inset, overlap_area
except ModuleNotFoundError:
    from academic_composition import TEXT_SIZES, _node, _table, _text, _wrap
    from layout_metrics import Box, contains, inset, overlap_area


def _color(item, key, default):
    value = item.get(key, default)
    if not isinstance(value, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise ValueError(f"{key} must be a six-digit hex color")
    return value


def _box(bounds, values):
    if not isinstance(values, list) or len(values) != 4:
        raise ValueError("box requires [left, top, width, height] as fractions of body_canvas")
    x, y, w, h = map(float, values)
    if not all(math.isfinite(v) for v in (x, y, w, h)) or w <= 0 or h <= 0:
        raise ValueError("invalid element dimensions")
    box = Box(bounds.x + x * bounds.width, bounds.y + y * bounds.height,
              w * bounds.width, h * bounds.height)
    if not contains(bounds, box, tolerance=1e-6):
        raise ValueError("element crosses the protected body_canvas boundary")
    return box


def _decorative(item):
    return item.get("kind") in ("rect","ellipse","polygon") or (
        item.get("kind") == "image" and item.get("background") is True)


def check_local_layers(composition, plan_dir):
    """Validate authored PNG layers without resampling or modifying source pixels."""
    stacks = {}
    for item in composition.get("elements") or []:
        if not isinstance(item,dict) or "layer_stack" not in item:
            continue
        key = item["layer_stack"]
        if (not isinstance(key,str) or not key.strip() or item.get("kind") != "image"
                or not item.get("source_id") or item.get("background") is not True):
            raise ValueError("layer_stack requires a named stack of background images with source_id")
        if not isinstance(item.get("path"), str) or not item["path"].strip() or not item.get("box"):
            raise ValueError(f"{key} needs a file path and frame for each layer")
        path = (Path(plan_dir)/item["path"]).resolve()
        entries = stacks.setdefault(key, [])
        if entries and (item.get("box") != entries[0]["box"] or any(e["path"]==path for e in entries)):
            raise ValueError(f"{key} needs distinct layer files on the same frame")
        try:
            with Image.open(path) as img:
                if img.format != "PNG" or (entries and img.size != entries[0]["size"]):
                    raise ValueError(f"{key} requires PNG layers with identical pixel dimensions")
                low, high = img.convert("RGBA").getchannel("A").getextrema()
                if high == 0 or (entries and low == 255):
                    raise ValueError(f"{key} has an empty layer or an opaque overlay")
                entries.append(dict(path=path, size=img.size, box=item["box"]))
        except OSError as exc:
            raise ValueError(f"unreadable layer {path.name}") from exc
    if any(len(rows)<2 for rows in stacks.values()):
        raise ValueError("each layer_stack needs at least two image files")


def _type_size(item):
    role = item.get("role", "body")
    if role not in TEXT_SIZES:
        raise ValueError(f"unknown text role {role}")
    size = item.get("size_px", TEXT_SIZES[role])
    if not isinstance(size, (float, int)) or not TEXT_SIZES["caption"] <= size <= 240:
        raise ValueError("size_px must be between the caption size and 240 px")
    return size


def _place(elements, bounds):
    """Reserve locked frames first, then move only explicitly flexible content."""
    boxes, surfaces, occupied = {}, {}, {}
    for item in elements:
        if not isinstance(item, dict):
            raise ValueError("each element must be an object")
        key = item.get("id")
        if not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z][\w.-]*", key) or key in boxes:
            raise ValueError(f"missing, invalid or duplicate element id {key!r}")
        if item.get("placement", "fixed") not in ("fixed","down","right","auto"):
            raise ValueError(f"unknown placement for {key}")
        boxes[key] = _box(bounds, item.get("box"))
        if item.get("kind") == "rect":
            surfaces[key] = boxes[key]
    # Fixed objects may appear after the movable ones in paint order.
    for item in sorted(elements, key=lambda it: it.get("placement","fixed") != "fixed"):
        key, mode = item["id"], item.get("placement","fixed")
        box, region = boxes[key], bounds
        if _decorative(item):
            if mode != "fixed" or "inside" in item:
                raise ValueError(f"{key} is a background layer, not a movable foreground")
            continue
        if "inside" in item:
            padding = float(item.get("padding", 12))
            if not math.isfinite(padding) or padding < 0 or item["inside"] not in surfaces:
                raise ValueError(f"{key} needs a declared enclosing rectangle and nonnegative padding")
            region = inset(surfaces[item["inside"]], padding)
        if mode != "fixed":
            gap = float(item.get("gap", 8))
            if not math.isfinite(gap) or gap < 0:
                raise ValueError("gap must be nonnegative")
            w, h = min(box.width,region.width), box.height
            if item.get("kind") == "text":
                size = _type_size(item)
                if not size or not isinstance(item.get("text"), str) or not item["text"].strip():
                    raise ValueError(f"{key} requires a valid role and nonempty text")
                h = max(h, len(_wrap(item["text"],w,size))*size*1.3)
            xs = [max(box.x,region.x)]
            ys = [max(box.y,region.y)]
            if mode in ("right","auto"):
                xs.extend(f.right+gap for f in occupied.values() if mode == "auto" or f.right+gap >= box.x)
            if mode in ("down","auto"):
                ys.extend(f.bottom+gap for f in occupied.values() if mode == "auto" or f.bottom+gap >= box.y)
            if mode == "auto":
                xs += [region.x, region.right-w] + [f.x-gap-w for f in occupied.values()]
                ys += [region.y, region.bottom-h] + [f.y-gap-h for f in occupied.values()]
            def clear(b):
                return all(b.right+gap <= other.x+1e-6 or other.right+gap <= b.x+1e-6 or
                           b.bottom+gap <= other.y+1e-6 or other.bottom+gap <= b.y+1e-6
                           for other in occupied.values())
            candidates = (Box(x,y,w,h) for x in set(xs) for y in set(ys))
            placed = min((b for b in candidates if b.area and contains(region,b,1e-6) and clear(b)),
                         key=lambda b: ((b.x-box.x)**2+(b.y-box.y)**2,b.y,b.x), default=None)
            if placed is None:
                raise ValueError(f"{key} does not fit without moving locked objects")
            box = boxes[key] = placed
        if not contains(region,box,1e-6):
            raise ValueError(f"{key} crosses its container padding")
        for other, frame in occupied.items():
            if overlap_area(frame,box)>1e-5:
                raise ValueError(f"{key} overlaps {other}")
        occupied[key] = box
    if not occupied and not any(it.get("layer_stack") for it in elements):
        raise ValueError("open_body requires visible foreground content")
    return boxes


def render_open_body(composition, canvas, image_resolver):
    """Keep decorations below content. Return siblings so tables stay selectable."""
    elements = composition.get("elements")
    if not isinstance(elements, list) or not elements:
        raise ValueError("open_body requires a non-empty elements list")
    bounds = Box.from_mapping(canvas)
    if not bounds.area or not all(math.isfinite(v) for v in (bounds.x, bounds.y, bounds.right, bounds.bottom)):
        raise ValueError("invalid body_canvas")
    boxes = _place(elements, bounds)
    stage = ET.Element("stage")
    background = ET.Element("background")
    for item in elements:
        name = item["id"]
        kind = item.get("kind")
        try:
            box = boxes[name]
            x, y, w, h = box.x, box.y, box.width, box.height
            parent = background if _decorative(item) else stage
            color = _color(item, "color", "#102F4A")
            if kind == "text":
                if not isinstance(item.get("text"), str) or not item["text"].strip():
                    raise ValueError("missing text")
                _text(parent, x, y, w, h, item["text"], role=item.get("role", "body"),
                      size_px=_type_size(item),
                      color=color, bold=item.get("bold", False), align=item.get("align", "left"),
                      valign=item.get("valign", "middle"))
            elif kind == "table":
                _table(parent, x, y, w, h, item["headers"], item["rows"], color,
                       _color(item, "stripe", "#EEF5F9"))
            elif kind == "image":
                if not isinstance(item.get("path"), str) or not item["path"].strip():
                    raise ValueError("missing image path")
                _node(parent, "image", x=x, y=y, width=w, height=h, href=image_resolver(item["path"]),
                      preserveAspectRatio="xMidYMid meet", data_evidence_source=item.get("source_id", ""))
            elif kind == "rect":
                radius = float(item.get("radius",0))
                if not 0 <= radius <= min(w,h)/2:
                    raise ValueError("invalid corner radius")
                _node(parent, "rect", x=x, y=y, width=w, height=h, fill=color,
                      **({"rx":radius,"ry":radius} if radius else {}))
            elif kind == "ellipse":
                _node(parent, "ellipse", cx=box.cx, cy=box.cy, rx=w/2, ry=h/2, fill=color)
            elif kind == "polygon":
                points = item.get("points")
                if not isinstance(points, list) or len(points) < 3:
                    raise ValueError("polygon requires at least three points")
                path = []
                for px, py in points:
                    if not (0 <= px <= 1 and 0 <= py <= 1):
                        raise ValueError("polygon point outside its box")
                    path.append(f"{x + px*w:.3f} {y + py*h:.3f}")
                _node(parent, "path", d="M " + " L ".join(path) + " Z", fill=color)
            else:
                raise ValueError(f"unknown element kind {kind!r}")
            parent[-1].set("id", f"body-{name}")
            parent[-1].set("data-pptx-name", f"body-{name}")
        except (KeyError, ValueError, TypeError) as exc:
            raise ValueError(f"body element {name!r}: {exc}") from exc
    return [*background, *stage]
