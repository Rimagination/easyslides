"""Edit specific native PPTX objects without re-exporting the deck."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED, BadZipFile

from lxml import etree as ET
from PIL import Image
from pptx import Presentation

try:
    from scripts import template_fill_pptx as package
    from scripts.native_fit import inspect_slide, NS
except ImportError:
    import template_fill_pptx as package
    from native_fit import inspect_slide, NS


def _xml(data):
    return ET.fromstring(data, ET.XMLParser(resolve_entities=False, no_network=True))


def _serialize(node):
    return ET.tostring(node, xml_declaration=True, encoding="UTF-8", standalone=True)


def _digest(path):
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
        return digest.hexdigest()


def _refs(z):
    package._check_unique_part_names(z)
    parts = ("ppt/presentation.xml", "ppt/_rels/presentation.xml.rels")
    entries = {part: z.read(part) for part in parts}
    refs = package._slide_refs(entries)
    count = len(_xml(entries[parts[0]]).findall("p:sldIdLst/p:sldId", NS))
    if count != len(refs) or len({v[0] for v in refs.values()}) != count:
        raise ValueError("unresolved or shared slide part")
    return refs


def _objects(node, groups=()):
    for shape in node:
        info = shape.find("*/p:cNvPr", NS)
        if info is None:
            continue
        name = info.get("name", "")
        tag = ET.QName(shape).localname
        kind = {"grpSp": "group", "pic": "picture", "sp": "shape"}.get(tag, tag)
        table = shape.find("a:graphic/a:graphicData/a:tbl", NS)
        if table is not None:
            kind = "table"
        yield dict(shape_id=int(info.get("id")), name=name, group_path=list(groups), kind=kind), shape
        if tag == "grpSp":
            yield from _objects(shape, (*groups, name))


def _text(body):
    return "\n".join("".join("\n" if child.tag == "{%s}br" % NS["a"]
                              else child.findtext("a:t", "", NS) for child in para)
                     for para in body.findall("a:p", NS))


def inspect_deck(source, slide=None):
    source = Path(source)
    rows = []
    with ZipFile(source) as z:
        refs = _refs(z)
        if slide is not None and slide not in refs:
            raise ValueError(f"no slide {slide}")
        for page, (part, _) in refs.items():
            if slide is not None and slide != page:
                continue
            root = _xml(z.read(part))
            shapes = []
            for item, shape in _objects(root.find("p:cSld/p:spTree", NS)):
                body = shape.find("p:txBody", NS)
                if body is not None:
                    item["text"] = _text(body)
                if item["kind"] == "table":
                    item["rows"] = [[_text(c.find("a:txBody", NS)) for c in r.findall("a:tc", NS)]
                                    for r in shape.findall("a:graphic/a:graphicData/a:tbl/a:tr", NS)]
                shapes.append(item)
            rows.append(dict(slide=page, part=part, objects=shapes))
    return dict(source_sha256=_digest(source), slide_count=len(refs), slides=rows)


def _child(parent, name, before=()):
    found = parent.find("a:"+name, NS)
    if found is None:
        found = ET.Element("{%s}%s" % (NS["a"], name))
        idx = next((i for i, node in enumerate(parent) if ET.QName(node).localname in before), len(parent))
        parent.insert(idx, found)
    return found


def _color(value):
    if not isinstance(value, str) or not re.fullmatch("#?[0-9a-fA-F]{6}", value):
        raise ValueError("expected a six-digit RGB color")
    return value.lstrip("#").upper()


def _set_font(run, style):
    props = _child(run, "rPr", ("t",))
    for name, value in style.items():
        if name in ("bold", "italic"):
            if not isinstance(value, bool):
                raise ValueError(f"{name} must be a boolean")
            props.set("b" if name == "bold" else "i", str(int(value)))
        elif name == "size_pt":
            if isinstance(value, bool) or not 1 <= float(value) <= 400:
                raise ValueError("size_pt outside 1–400 pt")
            props.set("sz", str(round(float(value)*100)))
        elif name == "color":
            for child in list(props):
                if ET.QName(child).localname in {"solidFill","noFill","gradFill","blipFill","pattFill","grpFill"}:
                    props.remove(child)
            fill = ET.Element("{%s}solidFill" % NS["a"])
            props.insert(int(props.find("a:ln", NS) is not None), fill)
            _child(fill, "srgbClr").set("val", _color(value))
        elif name in ("font", "latin", "east_asian"):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("font name must be nonempty")
            tail = ("cs","sym","hlinkClick","hlinkMouseOver","rtl","extLst")
            if name != "east_asian":
                _child(props, "latin", ("ea", *tail)).set("typeface", value)
            if name != "latin":
                _child(props, "ea", tail).set("typeface", value)
        else:
            raise ValueError(f"unsupported font property {name!r}")


def _rewrite(body, edit):
    """Address a unique range across formatted runs, never across a break or field."""
    old = _text(body)
    if "expected" in edit and edit["expected"] != old:
        raise ValueError("expected text no longer matches")
    match = edit.get("match")
    if "match" in edit and (not isinstance(match, str) or not match):
        raise ValueError("match must be a nonempty string")
    if match is not None and not {"text", "style"} & edit.keys():
        raise ValueError("match requires a text or style change")
    replace, style = edit.get("text"), edit.get("style", {})
    if "text" in edit and (not isinstance(replace, str) or re.search(r"[\r\n\v]", replace)):
        raise ValueError("replacement must be one line of text")
    if match is None and "text" not in edit:
        if style:
            runs = body.findall("a:p/a:r", NS)
            if not runs:
                raise ValueError("no editable text runs")
            for run in runs:
                _set_font(run, style)
        return
    if match is None and not old:
        paragraphs = body.findall("a:p", NS)
        if len(paragraphs) != 1 or paragraphs[0].find("a:fld", NS) is not None:
            raise ValueError("cannot fill an ambiguous or dynamic text field")
        run = _child(paragraphs[0], "r", ("endParaRPr",))
        _child(run, "t").text = replace
        if style:
            _set_font(run, style)
        return
    target = match or old
    start = old.find(target)
    if start < 0 or old.find(target, start+1) >= 0 or "\n" in target:
        raise ValueError("text range missing, ambiguous, or spans a paragraph/break")
    end, offset, inserted = start + len(target), 0, False
    for para in body.findall("a:p", NS):
        for run in list(para):
            kind = ET.QName(run).localname
            if kind == "br":
                offset += 1
                continue
            text = run.findtext("a:t", "", NS)
            lo, hi = max(0, start-offset), min(len(text), end-offset)
            offset += len(text)
            if lo >= hi:
                continue
            if kind != "r":
                raise ValueError("dynamic fields cannot be replaced as ordinary text")
            parts = [(text[:lo], False),
                     (text[lo:hi] if replace is None else ("" if inserted else replace), True),
                     (text[hi:], False)]
            inserted = True
            pos = para.index(run)
            para.remove(run)
            for value, selected in parts:
                if value:
                    piece = deepcopy(run)
                    piece.find("a:t", NS).text = value
                    if selected and style:
                        _set_font(piece, style)
                    para.insert(pos, piece)
                    pos += 1
        offset += 1
    if not inserted:
        raise ValueError("target has no editable text")


def _align(body, edit):
    if "align" in edit:
        value = {"left":"l", "center":"ctr", "right":"r"}.get(edit["align"])
        if not value:
            raise ValueError("align must be left, center or right")
        for para in body.findall("a:p", NS):
            _child(para, "pPr", ("r","fld","br","endParaRPr")).set("algn", value)
    if "valign" in edit:
        value = {"top":"t", "middle":"ctr", "bottom":"b"}.get(edit["valign"])
        if not value:
            raise ValueError("valign must be top, middle or bottom")
        parent = body.getparent()
        props = (_child(parent, "tcPr", ("extLst",)) if ET.QName(parent).localname == "tc"
                 else _child(body, "bodyPr", ("lstStyle","p")))
        props.set("anchor", value)


def _borders(cell, edges):
    codes = {"left":"lnL", "right":"lnR", "top":"lnT", "bottom":"lnB"}
    if not isinstance(edges, dict) or not edges or set(edges)-set(codes):
        raise ValueError("borders requires left/right/top/bottom")
    props = _child(cell, "tcPr", ("extLst",))
    for edge, spec in edges.items():
        old = props.find("a:"+codes[edge], NS)
        if old is not None:
            props.remove(old)
        line = ET.Element("{%s}%s" % (NS["a"], codes[edge]))
        prior = list(codes.values())[:list(codes).index(edge)]
        props.insert(sum(ET.QName(c).localname in prior for c in props), line)
        if spec is None:
            _child(line, "noFill")
        else:
            if not isinstance(spec, dict) or set(spec) != {"color","width_pt"} or not 0 < float(spec["width_pt"]) <= 20:
                raise ValueError("border needs color and width_pt, or null to hide")
            line.set("w", str(round(float(spec["width_pt"])*12700)))
            _child(_child(line, "solidFill"), "srgbClr").set("val", _color(spec["color"]))


def _cells(shape, edit):
    rows = [r.findall("a:tc", NS) for r in shape.findall("a:graphic/a:graphicData/a:tbl/a:tr", NS)]
    if not rows or not rows[0] or any(len(r) != len(rows[0]) for r in rows):
        raise ValueError("inconsistent table dimensions")
    def select(field, cells):
        if field not in edit:
            return range(len(cells))
        key = edit[field]
        if type(key) is int and 1 <= key <= len(cells):
            return [key-1]
        if isinstance(key, str):
            hits = [i for i, c in enumerate(cells) if _text(c.find("a:txBody", NS)) == key]
            if len(hits) == 1:
                return hits
        raise ValueError(f"{field} must be an unambiguous label or a 1-based position")
    if edit.get("table") is True:
        if {"row", "column"} & edit.keys():
            raise ValueError("choose the table or a range")
    elif not {"row", "column"} & edit.keys() or "table" in edit:
        raise ValueError("select row, column, both, or table=true")
    rr, cc = select("row", [r[0] for r in rows]), select("column", rows[0])
    if len(rr)*len(cc) != 1 and {"text","expected","match"} & edit.keys():
        raise ValueError("text replacement or range matching requires one cell")
    for i in rr:
        for j in cc:
            cell = rows[i][j]
            if any(cell.get(attr) in ("1","true") for attr in ("hMerge","vMerge")):
                if len(rr)*len(cc) == 1:
                    raise ValueError("merged cell continuation, select its top-left cell")
                continue
            yield cell


def _picture(shape, part, relpath, z, changes, path):
    blip = shape.find("p:blipFill/a:blip", NS)
    if blip is None or blip.get("{%s}link" % NS["r"]) or len(blip) or not blip.get("{%s}embed" % NS["r"]):
        raise ValueError("only plain embedded bitmap pictures can be replaced")
    with Image.open(path) as img:
        fmt = img.format
        img.verify()
    if fmt not in ("PNG","JPEG"):
        raise ValueError("use PNG or JPEG for picture replacement")
    ext = "png" if fmt == "PNG" else "jpeg"
    data = path.read_bytes()
    name = f"ppt/media/edit_{hashlib.sha256(data).hexdigest()}.{ext}"
    if name in z.namelist() and z.read(name) != data:
        raise ValueError("picture part already occupied")
    if name not in z.namelist():
        changes[name] = data
    def part_xml(key):
        return _xml(changes[key] if key in changes else z.read(key))
    ct = part_xml("[Content_Types].xml")
    if not any(x.get("Extension","").lower() == ext and x.get("ContentType") == "image/"+ext for x in ct):
        if not any(x.get("PartName") == "/"+name for x in ct):
            ET.SubElement(ct, "{%s}Override" % package.CONTENT_TYPE_NS, PartName="/"+name, ContentType="image/"+ext)
            changes["[Content_Types].xml"] = _serialize(ct)
    rels = part_xml(relpath)
    rid = f"rId{package._max_numeric_rid(rels)+1}"
    ET.SubElement(rels, "{%s}Relationship" % package.PACKAGE_REL_NS, Id=rid,
                  Target=package._relative_target(part, name), Type=package.REL_TYPE_BASE+"image")
    blip.set("{%s}embed" % NS["r"], rid)
    changes[relpath] = _serialize(rels)


def _apply(root, edit, folder, part, relpath, z, changes):
    keys = set(edit)
    selectors = {"shape_id","name","group_path"}
    ranges = {"row","column","table"}
    changeset = {"style","text","align","valign","borders","image"}
    unknown = keys - selectors - ranges - changeset - {"slide","match","expected","scope"}
    if unknown or not changeset & keys:
        raise ValueError(f"missing operation or unknown properties {sorted(unknown)}")
    if "style" in edit and (not isinstance(edit["style"],dict) or not edit["style"]):
        raise ValueError("style must be a nonempty object")
    tree = root.find("p:cSld/p:spTree", NS)
    scope = edit.get("scope","object")
    if scope not in ("object","group","slide"):
        raise ValueError("unknown scope")
    if scope == "slide":
        if selectors & keys:
            raise ValueError("slide scope does not take an object selector")
        target = tree
    else:
        if not keys & {"name","shape_id"}:
            raise ValueError("supply shape_id or name")
        hits = [(item,shape) for item,shape in _objects(tree)
                if all(item[k] == edit[k] for k in selectors & keys)]
        if len(hits) != 1:
            raise ValueError(f"object selector matched {len(hits)} shapes")
        item, target = hits[0]
    if scope != "object":
        if keys - selectors - {"scope","slide","style"} or (scope == "group" and item["kind"] != "group"):
            raise ValueError("group and slide scope support text style only")
        bodies = [body for body in target.iter("{%s}txBody" % NS["p"]) if body.findall("a:p/a:r", NS)]
        if not bodies:
            raise ValueError("no text shapes in scope")
        for body in bodies:
            _rewrite(body, edit)
        return
    if "image" in edit:
        if item["kind"] != "picture" or keys - selectors - {"slide","image"}:
            raise ValueError("image requires a single picture selector")
        _picture(target, part, relpath, z, changes, folder / edit["image"])
    elif item["kind"] == "table":
        cells = list(_cells(target, edit))
        if not cells:
            raise ValueError("no editable cells")
        for cell in cells:
            body = cell.find("a:txBody", NS)
            _rewrite(body, edit)
            _align(body, edit)
            if "borders" in edit:
                _borders(cell, edit["borders"])
    else:
        body = target.find("p:txBody", NS)
        if body is None or keys & (ranges | {"borders"}):
            raise ValueError("selector or operation does not match a native text shape")
        _rewrite(body, edit)
        _align(body, edit)


def apply_edits(source, plan, output=None, *, plan_dir=None):
    source = Path(source).resolve()
    target = Path(output).resolve() if output else None
    if target and (target.suffix.lower() != ".pptx" or target.exists()):
        raise ValueError("output must be a new .pptx path")
    if not isinstance(plan, dict) or set(plan)-{"source_sha256","edits"}:
        raise ValueError("expected a plan with edits and optional source_sha256")
    digest = _digest(source)
    if plan.get("source_sha256", digest) != digest:
        raise ValueError("source changed since inspection")
    edits = plan.get("edits")
    if not isinstance(edits, list) or not edits:
        raise ValueError("non-empty edits list required")
    changes, pages, warnings = {}, {}, []
    with ZipFile(source) as z:
        refs = _refs(z)
        for i, edit in enumerate(edits, 1):
            page = edit.get("slide") if isinstance(edit, dict) else None
            if type(page) is not int or page not in refs:
                raise ValueError(f"edit {i}: invalid slide")
            part, relpath = refs[page]
            if page not in pages:
                pages[page] = _xml(z.read(part))
            try:
                _apply(pages[page], edit, Path(plan_dir or "."), part, relpath, z, changes)
            except (ValueError, TypeError, KeyError, OSError) as exc:
                raise ValueError(f"edit {i}, slide {page}: {exc}") from exc
        for page, root in pages.items():
            part = refs[page][0]
            before = _xml(z.read(part))
            if _serialize(before) == _serialize(root):
                raise ValueError(f"no effective changes on slide {page}")
            def index(issue):
                return (issue["code"], issue["object"])
            previous = {index(it): it["excess_pt"] for it in inspect_slide(before, page)}
            for issue in inspect_slide(root, page):
                if issue["excess_pt"] > previous.get(index(issue), 0) + .25:
                    if issue["severity"] == "blocking":
                        raise ValueError(f"slide {page}, {issue['object']}: {issue['code']} by {issue['excess_pt']} pt")
                    warnings.append(issue)
            changes[part] = _serialize(root)
        report = dict(status="pass", dry_run=target is None, source_sha256=digest,
                      changed_slides=sorted(pages), changed_parts=sorted(changes), warnings=warnings)
        if target:
            target.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=target.parent) as folder:
                staged = Path(folder)/"edited.pptx"
                with ZipFile(staged,"w",compression=ZIP_DEFLATED) as out:
                    out.comment = z.comment
                    for entry in z.infolist():
                        name = entry.filename
                        out.writestr(deepcopy(entry), changes[name] if name in changes else z.read(name))
                    for name in changes.keys()-set(z.namelist()):
                        out.writestr(name, changes[name])
                with ZipFile(staged) as check:
                    if _refs(check) != refs or check.testzip() is not None:
                        raise ValueError("invalid staged PPTX")
                    if any(check.read(key) != z.read(key) for key in z.namelist() if key not in changes):
                        raise ValueError("unexpected change outside the edit scope")
                if len(Presentation(str(staged)).slides) != len(refs) or _digest(source) != digest:
                    raise ValueError("source or slide structure changed")
                if target.exists():
                    raise ValueError("output already exists")
                staged.replace(target)
            report.update(output=str(target), output_sha256=_digest(target))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    inspect = sub.add_parser("inspect")
    inspect.add_argument("source", type=Path)
    inspect.add_argument("--slide",type=int)
    apply = sub.add_parser("apply")
    apply.add_argument("source", type=Path)
    apply.add_argument("plan", type=Path)
    dest = apply.add_mutually_exclusive_group(required=True)
    dest.add_argument("--out",type=Path)
    dest.add_argument("--dry-run",action="store_true")
    apply.add_argument("--preview-dir",type=Path,help="PowerPoint PNGs of changed slides only")
    try:
        args = parser.parse_args(argv)
        if args.command == "inspect":
            result = inspect_deck(args.source, args.slide)
        else:
            if args.preview_dir and args.dry_run:
                parser.error("preview needs --out")
            result = apply_edits(args.source, json.loads(args.plan.read_text(encoding="utf-8-sig")),
                                 args.out, plan_dir=args.plan.resolve().parent)
            if args.preview_dir:
                try:
                    from scripts.render_pptx_png import render_pptx_to_png
                except ModuleNotFoundError:
                    from render_pptx_png import render_pptx_to_png
                try:
                    result["preview"] = render_pptx_to_png(args.out, args.preview_dir,
                                                          renderer_backend="powerpoint", slides=result["changed_slides"])
                except (OSError, ValueError, RuntimeError) as exc:
                    result.update(status="preview_failed", error=str(exc))
    except (OSError, KeyError, ValueError, BadZipFile, ET.XMLSyntaxError) as exc:
        print(json.dumps(dict(status="fail", error=str(exc)), ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("status","pass") == "pass" else 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
