"""Turn measured PPTX shell exemplars into local, content-free semantic drafts."""
from __future__ import annotations

import json
import math
import re
import shutil
import tempfile
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from xml.etree import ElementTree as ET

try:
    import scripts.layout_metrics as lm
    from scripts.template_contract_pack import write_contract_pack
except ModuleNotFoundError:
    import layout_metrics as lm
    from template_contract_pack import write_contract_pack

NS = "http://www.w3.org/2000/svg"
XLINK = "{http://www.w3.org/1999/xlink}href"
TITLE = dict(cover="TITLE", ending="CLOSING", chapter="CHAPTER_TITLE",
             toc="TOC_TITLE", content="PAGE_TITLE")
COUNTER = re.compile(r"(?:第\s*)?\d{1,3}(?:\s*[/／]\s*\d{1,3})?\s*页?")


def _read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _save(path, payload):
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _bounds(node):
    tag = lm.local_name(node.tag)
    f = lambda key: lm.parse_float(node.get(key))
    if tag == "text":
        return lm.measure_svg_text_box(node)
    if tag in ("image", "rect", "svg"):
        return lm.Box(f("x"), f("y"), f("width"), f("height"))
    if tag in ("circle", "ellipse"):
        rx, ry = f("rx") or f("r"), f("ry") or f("r")
        return lm.Box(f("cx") - rx, f("cy") - ry, 2*rx, 2*ry)
    if tag == "line":
        return lm.Box(min(f("x1"), f("x2")), min(f("y1"), f("y2")),
                      abs(f("x1")-f("x2")), abs(f("y1")-f("y2")))
    if tag in ("polygon", "polyline"):
        return lm.numeric_pair_bounds(node.get("points"))
    if tag == "path" and re.fullmatch(r"[MLCQZ\s0-9.,+-]+", node.get("d", "")):
        return lm.numeric_pair_bounds(node.get("d"))
    return None


def _objects(root):
    """Use the nearest source shape ID, including for nested PowerPoint groups."""
    records = []
    def visit(parent, owner, matrix):
        for child in list(parent):
            tag = lm.local_name(child.tag)
            key = child.get("id") or owner
            transform = lm.matrix_multiply(matrix, lm.parse_transform_matrix(child.get("transform")))
            if tag == "g":
                visit(child, key, transform)
            elif tag in ("defs", "style"):
                continue
            elif tag in ("title", "desc", "metadata"):
                parent.remove(child)
            else:
                if tag == "svg" and len(list(child.iter(f"{{{NS}}}image"))) == 1:
                    tag = "image"
                box = _bounds(child)
                if box:
                    box = lm.transform_box(box, transform)
                records.append((parent, child, key or f"object-{len(records)+1}", tag, box))
    visit(root, "", lm.IDENTITY_MATRIX)
    return records


def _body_canvas(objects, width, height):
    """Reserve rails on both sides, header, footer, and wide horizontal rules."""
    left, right, top, bottom = 0, width, height*.13, height*.93
    for _, node, _, tag, b in objects:
        if not b or tag not in ("rect", "line") or (tag == "rect" and node.get("fill") == "none"):
            continue
        if b.height >= .72*height and b.width < .36*width:
            if b.x <= .02*width:
                left = max(left, b.right)
            elif b.right >= .98*width:
                right = min(right, b.x)
        if b.width > .65*width and b.height < .3*height:
            if b.y <= .025*height or (tag == "line" and b.y < .22*height):
                top = max(top, b.bottom)
            if b.bottom >= .98*height or (tag == "line" and b.y > .83*height):
                bottom = min(bottom, b.y)
    header_limit = top
    for _, _, _, tag, b in objects:
        if tag == "text" and b and left < b.cx < right and b.y < header_limit and b.bottom < .30*height:
            top = max(top, b.bottom)
    pad = round(.02*width)
    return lm.Box(left+pad, round(top+pad, 3), right-left-2*pad, round(bottom-top-pad, 3))


def _text_slot(node, slot_id, box):
    font = lm.parse_float(node.get("font-size"), 20)
    if font <= 0:
        raise ValueError(f"invalid font size on {slot_id}")
    # Some importers emit a vertical Chinese heading as one tspan per glyph.
    spans = list(node)
    stacked = (len(spans) > 1 and box.height > box.width * 1.5
               and all(lm.local_name(n.tag) == "tspan" and len(lm.element_text(n)) == 1 for n in spans)
               and all(lm.parse_float(n.get("dy")) > 0 for n in spans[1:]))
    node[:] = []
    node.text = "{{" + slot_id + "}}"
    node.set("data-pptx-textbox", "true")
    node.set("data-pptx-no-wrap", "true")
    for k, value in zip("xywh", (box.x, box.y, box.width, box.height)):
        if not node.get("data-pptx-box-"+k):
            node.set("data-pptx-box-"+k, str(round(value, 2)))
    step = round(lm.parse_float(spans[1].get("dy"))) if stacked else math.ceil(font * 1.25)
    step = max(1, step)
    return dict(max_lines=max(1, int(box.height / step)),
                max_chars_per_line=max(1, math.ceil(box.width / font)),
                measured_width_px=box.width, measured_font_px=font,
                line_height=step, require_explicit_line_breaks=True, stacked_glyphs=stacked,
                overflow_policy="shorten_or_split")


def _navigation(objects, slots):
    """Recognize one contrasting selection bar on a vertical menu."""
    labels = {s["slot_id"]: lm.Box.from_mapping(s["geometry"]) for s in slots
              if s["slot_id"].startswith("NAV_")}
    if len(labels) < 2:
        return None
    bars = []
    for parent, n, _, tag, b in objects:
        if tag != "rect" or not b or n not in parent or n.get("transform") or n.get("fill") in ("none", None):
            continue
        hits = [key for key, label in labels.items() if lm.point_inside(b, label.cx, label.cy)]
        if len(hits) == 1 and b.width >= labels[hits[0]].width:
            bars.append((n, b, hits[0]))
    if len(bars) != 1:
        return None
    bar, box, active = bars[0]
    colors = {n.get("data-slot"): n.get("fill") for _, n, _, _, _ in objects if n.get("data-slot") in labels}
    others = {color for key, color in colors.items() if key != active}
    if len(others) != 1 or not colors[active] or None in others or colors[active] in others:
        return None
    bar.set("data-nav-highlight", "true")
    for _, node, _, tag, b in objects:
        if tag == "path" and b and b.width < box.width*.3 and box.x <= b.cx <= box.right:
            for key, label in labels.items():
                if label.y <= b.cy <= label.bottom and node.get("fill") == colors[key]:
                    node.set("data-nav-icon", key)
                    node.set("data-visible-if-slot", key)
    return dict(default=active, active_color=colors[active], inactive_color=others.pop(),
                positions={key: round(box.y + label.cy - labels[active].cy, 3) for key, label in labels.items()})


def _bind_footer_icons(objects, slots, fixed, height):
    """Hide a small adjacent glyph when the author omits its metadata field."""
    for slot in slots:
        if slot["kind"] != "text" or slot["required"]:
            continue
        label = lm.Box.from_mapping(slot["geometry"])
        if label.y < height*.72:
            continue
        for parent, node, key, tag, b in objects:
            if (key in fixed or node not in parent or tag != "path" or not b
                    or b.height > label.height*1.25 or b.width > label.height*1.5
                    or abs(b.cy-label.cy) > label.height*.35):
                continue
            if -2 <= label.x-b.right <= label.height*.4:
                node.set("data-visible-if-slot", slot["slot_id"])


def _center_titles(root, objects, slots, bindings):
    """Opt-in re-centering for a title whose companion fields were removed."""
    parents = {child: parent for parent in root.iter() for child in parent}
    for slot_id, frame_id in bindings.items():
        labels = [s for s in slots if s["slot_id"] == slot_id and s["kind"] == "text"]
        frames = [b for _, n, k, t, b in objects if k == frame_id and t == "rect" and n in parents]
        if len(labels) != 1 or len(frames) != 1:
            raise ValueError(f"center_on needs one text slot {slot_id} and one rectangle {frame_id}")
        slot, frame = labels[0], frames[0]
        node = next(n for n in root.iter() if n.get("data-slot") == slot_id)
        ancestor = node
        while ancestor is not None:
            if ancestor.get("transform"):
                raise ValueError("center_on requires an untransformed text frame")
            ancestor = parents.get(ancestor)
        b = lm.Box.from_mapping(slot["geometry"])
        centered = lm.Box(frame.cx - b.width/2, frame.cy - b.height/2, b.width, b.height)
        if not lm.contains(frame, centered) or any(
            other is not slot and other["kind"] == "text"
            and lm.overlap_area(centered, lm.Box.from_mapping(other["geometry"])) > 0
            for other in slots
        ):
            raise ValueError(f"cannot center {slot_id} within {frame_id} without overflow or overlap")
        slot.update(geometry=asdict(centered), center_on=frame_id)
        node.attrib.update({"text-anchor": "middle", "x": str(centered.cx),
                            "y": str(centered.cy + slot["measured_font_px"] * .35),
                            "data-pptx-box-x": str(centered.x), "data-pptx-box-y": str(centered.y),
                            "data-pptx-valign": "middle"})


def _compile(root, role, rule, canvas, review):
    objects = _objects(root)
    width, height = canvas["width"], canvas["height"]
    page = lm.Box(0, 0, width, height)
    body = None
    if role == "content":
        body = (_body_canvas(objects, width, height) if "body_canvas" not in rule
                else lm.Box.from_mapping(rule["body_canvas"]))
        if (not all(math.isfinite(v) for v in asdict(body).values())
                or not body.area or not lm.contains(page, body)):
            raise ValueError("invalid content body_canvas")
    elif "body_canvas" in rule:
        raise ValueError("only content accepts body_canvas")
    if not all(isinstance(rule.get(k, []), list) and all(isinstance(v, str) for v in rule.get(k, []))
               for k in ("fixed", "drop")) or not isinstance(rule.get("slots", {}), dict):
        raise ValueError("fixed and drop must be lists of source IDs and slots must be an object")
    fixed, drop = set(rule.get("fixed", [])), set(rule.get("drop", []))
    names = rule.get("slots", {})
    unknown = (fixed | drop | set(names)) - {obj[2] for obj in objects}
    if unknown or fixed & drop or (fixed | drop) & set(names):
        raise ValueError(f"{role} has unknown or conflicting source IDs {sorted(unknown)}")
    if set(rule) - {"fixed", "drop", "slots", "body_canvas", "source_slide", "center_on"}:
        raise ValueError(f"unknown rule for {role}")
    if "center_on" in rule and (role == "content" or not isinstance(rule["center_on"], dict)):
        raise ValueError("center_on requires a slot-to-rectangle map on a functional page")
    slots, decisions, counts = [], [], Counter()
    def outside(b):
        return b and (body is None or b.bottom <= body.y or b.y >= body.bottom
                      or b.right <= body.x or b.x >= body.right)
    def eligible(b):
        return b and (not body or (b.bottom <= body.y and body.x <= b.cx <= body.right))
    titles = [(n, b) for _, n, key, tag, b in objects if tag == "text" and eligible(b)
              and key not in (fixed | drop) and lm.element_text(n).strip()]
    title = max(titles, key=lambda pair: (lm.parse_float(pair[0].get("font-size")), -pair[1].y),
                default=(None, None))[0]
    if title is None:
        review.append(f"{role}:no_measured_title")
    elif role in ("cover", "ending", "chapter"):
        font = lm.parse_float(title.get("font-size"))
        if font < .045 * height or len(titles) > 8:
            review.append(f"{role}:weak_role_evidence")
    if body and not any(outside(obj[4]) for obj in objects):
        review.append("content:no_detected_frame_check_component_collection")
    for parent, node, key, tag, b in objects:
        is_content = tag in ("image", "text")
        requested = key in names and is_content
        action = "fixed"
        if key in drop:
            action = "drop"
        elif key in fixed:
            if body and not outside(b) and not (b and lm.contains(b, page, 1)):
                raise ValueError(f"fixed {key} intersects body_canvas, adjust the region")
        elif requested:
            if body and not outside(b):
                raise ValueError(f"slot {key} intersects body_canvas, adjust the region")
            action = "slot"
        elif body and not outside(b):
            if not (tag == "rect" and b and lm.contains(b, page, 1)):
                action = "clear_body"
        elif is_content:
            action = "slot"
        if tag == "text" and b and b.cy > .90*height and COUNTER.fullmatch(lm.element_text(node).strip()):
            action = "remove_counter"
        if action == "slot" and (not b or not b.area):
            action = "drop"
            review.append(f"{role}:{key}:no_geometry")
        if action == "slot":
            if requested:
                slot_id = names[key]
            elif tag == "image":
                counts["image"] += 1
                slot_id = f"IMAGE_{counts['image']:02d}"
            elif node is title:
                slot_id = TITLE[role]
            else:
                prefix = "FIELD"
                if body:
                    prefix = "NAV" if b.right <= body.x or b.x >= body.right else "HEADER" if b.cy < body.y else "FOOTER"
                elif role == "toc":
                    prefix = "INDEX" if lm.element_text(node).strip().isdigit() else "SECTION"
                elif role == "cover" and b.cy < height*.75 and not counts["SUBTITLE"]:
                    prefix = "SUBTITLE"
                counts[prefix] += 1
                slot_id = prefix if prefix == "SUBTITLE" else f"{prefix}_{counts[prefix]:02d}"
            if not isinstance(slot_id, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]*", slot_id) or any(s["slot_id"] == slot_id for s in slots):
                raise ValueError(f"{role} has invalid or duplicate slot {slot_id!r}")
            node.set("data-slot", slot_id)
            slot = dict(slot_id=slot_id, source_id=key, kind=tag, required=node is title,
                        geometry=asdict(b))
            if tag == "text":
                slot.update(_text_slot(node, slot_id, b))
            else:
                image = next(n for n in node.iter() if lm.local_name(n.tag) == "image")
                image.attrib.pop(XLINK, None)
                image.set("href", "{{" + slot_id + "}}")
                slot["image_fit"] = "source_frame"
                review.append(f"{role}:{key}:check_identity_or_replace_image")
            slots.append(slot)
        elif action != "fixed":
            parent.remove(node)
        decisions.append(dict(source_id=key, kind=tag, action=action))
    if set(names.values()) - {s["slot_id"] for s in slots}:
        raise ValueError(f"{role} contains unbound manual slots")
    for node in root.iter():
        node.attrib.pop("data-name", None)
    for parent in reversed(list(root.iter())):
        for child in list(parent):
            if lm.local_name(child.tag) == "g" and not len(child):
                parent.remove(child)
    _center_titles(root, objects, slots, rule.get("center_on", {}))
    result = dict(slots=slots, decisions=decisions)
    if body:
        result.update(body_canvas=asdict(body), body_renderer="open_body")
        nav = _navigation(objects, slots)
        if nav:
            result["navigation"] = nav
    elif role in ("cover", "ending"):
        _bind_footer_icons(objects, slots, fixed, height)
    return result


def _copy_fixed_assets(root, source, target):
    for image in root.iter(f"{{{NS}}}image"):
        href = image.get("href") or image.get(XLINK) or ""
        if href.startswith("{{"):
            continue
        asset = (source / href).resolve()
        if not asset.is_relative_to((source / "assets").resolve()) or not asset.is_file():
            raise ValueError("unresolved or external fixed image, check the source shape")
        out = target / "assets" / asset.name
        if asset.suffix == ".bin":
            with asset.open("rb") as stream:
                signature = stream.read(8)
            if signature.startswith(b"\x89PNG"):
                out = out.with_suffix(".bin.png")
            elif signature.startswith(b"\xff\xd8\xff"):
                out = out.with_suffix(".bin.jpg")
            else:
                raise ValueError(f"unsupported fixed image format {asset.name}")
        out.parent.mkdir(exist_ok=True)
        shutil.copy2(asset, out)
        image.attrib.pop(XLINK, None)
        image.set("href", "assets/" + out.name)


def compile_reusable(template_dir: Path, workspace: Path, rules: dict) -> dict:
    """Build separately from the faithful projections, never register or promote."""
    data = _read(template_dir / "layouts.json")
    target = workspace / "reusable" / data["template_id"]
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and not (target / "shell_review.json").is_file():
        raise ValueError(f"refusing to replace an unmanaged directory {target}")
    roles = {layout["role"] for layout in data["layouts"]}
    unbound = [key for key in set(rules) - roles if rules[key] != {"omit": True}]
    if unbound:
        raise ValueError(f"unknown shell roles {sorted(unbound)}")
    review, sample = [], []
    ET.register_namespace("", NS)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / target.name
        stage.mkdir()
        for layout, shell in zip(data["layouts"], data["shells"]):
            role = layout["role"]
            if shell["fallback_source_role"]:
                review.append(f"{role}:fallback_exemplar")
            root = ET.parse(template_dir / layout["svg"]).getroot()
            layout.update(_compile(root, role, rules.get(role, {}), data["canvas"], review))
            _copy_fixed_assets(root, template_dir, stage)
            ET.ElementTree(root).write(stage / layout["svg"], encoding="utf-8")
            data["slot_models"][role] = layout["slots"]
            slide = dict(role=role, layout_id=role, slot_payload={
                s["slot_id"]: "例" for s in layout["slots"] if s["kind"] == "text"
            })
            if role == "content":
                slide["composition"] = {"kind": "open_body", "elements": [
                    {"id": "claim", "kind": "text", "box": [0, 0, 1, 1], "text": "示例", "align": "center"}
                ]}
            sample.append(slide)
        data["pagination"] = {"visible": False, "omitted_roles": sorted(roles), "review_required": True}
        data["status"] = "review"
        data["render_intent"] = "semantic_draft"
        data["text_fit_policy"]["overflow_strategy_order"] = ["shorten", "change_composition", "split"]
        _save(stage / "layouts.json", data)
        _save(stage / "page_catalog.json", {"pages": data["pages"]})
        _save(stage / "sample_plan.json", {"slides": sample})
        shutil.copy2(template_dir / "source_page_roster.json", stage / "source_page_roster.json")
        body = next(row["body_canvas"] for row in data["layouts"] if row["role"] == "content")
        variants = _read(template_dir / "body_variants.json")
        variants.update(coordinate_space="body_canvas", content_area=body)
        for variant in variants["variants"]:
            variant.update(coordinate_space="body_canvas", clear_region=body, composition_scene="open_body")
        _save(stage / "body_variants.json", variants)
        _save(stage / "shell_review.json", {"status": "review", "issues": review,
                                            "required_checks": ["fixed_artwork", "pagination", "two_unrelated_decks"]})
        previous = None
        if target.exists():
            # Keep any manual edits and additional files outside the next draft.
            archive = workspace / "reusable_history"
            archive.mkdir(exist_ok=True)
            previous = Path(tempfile.mkdtemp(dir=archive)) / target.name
            target.rename(previous)
        try:
            stage.rename(target)
            write_contract_pack(target)
        except Exception:
            if target.exists():
                target.rename(stage)
            if previous:
                previous.rename(target)
            raise
    return {"status": "review", "template_dir": str(target), "review_items": review,
            "sample_plan": str(target / "sample_plan.json")}
