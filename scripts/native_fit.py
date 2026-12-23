"""Conservative per-slide DrawingML geometry checks in points, without rasterization."""
from __future__ import annotations

from functools import lru_cache
from itertools import combinations
from pathlib import Path

from PIL import ImageFont

try:
    from scripts.layout_metrics import Box, char_width_px
except ModuleNotFoundError:
    from layout_metrics import Box, char_width_px


NS = {"a":"http://schemas.openxmlformats.org/drawingml/2006/main",
      "p":"http://schemas.openxmlformats.org/presentationml/2006/main",
      "r":"http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
EMU = 12700


@lru_cache(maxsize=128)
def _font(face, size, bold):
    name = face.lower().replace(" ", "")
    aliases = {"微软雅黑":"msyh", "microsoftyahei":"msyh", "宋体":"simsun", "黑体":"simhei"}
    name = aliases.get(name, name)
    if not name.isalnum():
        return None
    for stem in ([name+"bd", name+"b"] if bold else []) + [name]:
        for ext in (".ttc",".ttf",".otf"):
            path = Path("C:/Windows/Fonts") / (stem+ext)
            if path.is_file():
                try:
                    return ImageFont.truetype(str(path), max(1,round(size*2)))
                except OSError:
                    pass
    return None


@lru_cache(maxsize=8192)
def _advance(ch, face, size, bold):
    font = _font(face, size, bold)
    if font is not None and hasattr(font, "getlength"):
        w = font.getlength(ch)/2
        if ord(ch) < 128 or w >= size*.85:
            return w
    return char_width_px(ch, size, "700" if bold else "400")


def _measure(body, available, wrap):
    width = height = 0
    for p in body.findall("a:p", NS):
        defaults = p.find("a:pPr/a:defRPr", NS)
        span = line = 0
        for run in p:
            if run.tag == "{%s}br" % NS["a"]:
                height += max(line, 1)*1.14
                width, span, line = max(width,span), 0, 0
                continue
            text = run.findtext("a:t", "", NS)
            if not text:
                continue
            props = [r for r in (run.find("a:rPr", NS), defaults) if r is not None]
            size = float(next((r.get("sz") for r in props if r.get("sz")), 1800))/100
            bold = next((r.get("b") for r in props if "b" in r.attrib), "0") in ("true","1")
            def face(tag):
                return next((t.get("typeface","") for r in props for t in r.findall("a:"+tag, NS)), "")
            latin, ea = face("latin"), face("ea")
            for ch in text:
                advance = _advance(ch, (ea or latin) if ord(ch)>127 else latin, size, bold)
                if wrap and span and span+advance > available+.25:
                    width, height = max(width,span), height+line*1.14
                    span = line = 0
                span += advance
                line = max(line,size)
        height += line*1.14
        width = max(width,span)
    return width, height


def _text_box(body, frame, cell=None):
    props = body.find("a:bodyPr", NS)
    attrs = props.attrib if props is not None else {}
    if cell is None:
        left, right, top, bottom = [int(attrs.get(key+"Ins",default))/EMU
                                    for key,default in zip("lrtb",(91440,91440,45720,45720))]
    else:
        left, right, top, bottom = [int(cell.get("mar"+key,default))/EMU
                                    for key,default in zip("LRTB",(91440,91440,45720,45720))]
    w, h = frame.width-left-right, frame.height-top-bottom
    tw, th = _measure(body, w, attrs.get("wrap") != "none")
    align = body.find("a:p/a:pPr", NS)
    ax = {"ctr":.5, "r":1}.get(align.get("algn") if align is not None else "", 0)
    ay = {"ctr":.5, "b":1}.get((cell if cell is not None else attrs).get("anchor"), 0)
    return Box(frame.x+left+ax*(w-tw), frame.y+top+ay*(h-th), tw, th), tw-w, th-h


def _frame(node):
    xfrm = node.find("p:spPr/a:xfrm", NS)
    if xfrm is None:
        xfrm = node.find("p:xfrm", NS)
    if xfrm is None or int(xfrm.get("rot",0)) % 21600000:
        return None
    off, ext = xfrm.find("a:off", NS), xfrm.find("a:ext", NS)
    if off is None or ext is None:
        return None
    return Box(*(int(n.get(key,0))/EMU for n,key in [(off,"x"),(off,"y"),(ext,"cx"),(ext,"cy")]))


def inspect_slide(root, page):
    """Use sibling coordinates inside each group. Inferred ownership is advisory."""
    issues = []
    def issue(code, obj, amount, severity="blocking"):
        if amount > 1:
            issues.append(dict(slide=page, object=obj, code=code, excess_pt=round(amount,2),
                               severity=severity, message=f"{obj} {code} ({amount:.1f} pt)"))

    def table_cells(table, key):
        widths = [int(col.get("w"))/EMU for col in table.findall("a:tblGrid/a:gridCol", NS)]
        rows = table.findall("a:tr", NS)
        heights = [int(row.get("h"))/EMU for row in rows]
        for i,row in enumerate(rows):
            for j,cell in enumerate(row.findall("a:tc", NS)):
                body = cell.find("a:txBody", NS)
                if body is None or not body.findall(".//a:t", NS) or j>=len(widths):
                    continue
                if any(cell.get(k) in ("1","true") for k in ("hMerge","vMerge")):
                    continue
                frame = Box(0,0,sum(widths[j:j+int(cell.get("gridSpan",1))]),sum(heights[i:i+int(cell.get("rowSpan",1))]))
                props = cell.find("a:tcPr", NS)
                _, dw, dh = _text_box(body, frame, props.attrib if props is not None else {})
                issue("CELL-OVERFLOW",f"{key}[{i+1},{j+1}]",max(dw,dh))

    def visit(container):
        texts, surfaces = [], []
        for shape in container:
            meta = shape.find("*/p:cNvPr", NS)
            if meta is None:
                continue
            key = f"{meta.get('id')}/{meta.get('name','')}"
            if shape.tag == "{%s}grpSp" % NS["p"]:
                visit(shape)
                continue
            table = shape.find("a:graphic/a:graphicData/a:tbl", NS)
            if table is not None:
                table_cells(table,key)
                continue
            frame = _frame(shape)
            if not frame or not frame.area:
                continue
            body = shape.find("p:txBody", NS)
            if body is None or not any(t.text for t in body.findall("a:p/*/a:t", NS)):
                preset = shape.find("p:spPr/a:prstGeom", NS)
                if preset is not None and preset.get("prst") in ("roundRect","rect"):
                    surfaces.append((key, frame))
                continue
            props = body.find("a:bodyPr", NS)
            if props is not None and props.get("vert","horz") != "horz":
                continue
            visual, dw, dh = _text_box(body,frame)
            issue("TEXT-WIDTH",key,dw)
            issue("TEXT-HEIGHT",key,dh)
            texts.append((key,frame,visual))
        for key,frame,text in texts:
            for parent,surface in surfaces:
                if (abs(surface.x-frame.x)<1 and abs(surface.y-frame.y)<1
                        and abs(surface.height-frame.height)<2):
                    issue("LABEL-OUTSIDE-SURFACE",key+" / "+parent,
                          max(text.right-surface.right,surface.x-text.x),"warning")
        for (a,_,u),(b,_,v) in combinations(texts,2):
            dx = min(u.right,v.right)-max(u.x,v.x)
            dy = min(u.bottom,v.bottom)-max(u.y,v.y)
            if dy > .45*min(u.height,v.height):
                issue("TEXT-COLLISION",a+" / "+b,dx)
        for key,frame,_ in texts:
            aligned = [f for _,f,_ in texts if abs(f.width-frame.width)<1 and abs(f.x-frame.x)<1]
            if len(aligned)>=2:
                for other,f,_ in texts:
                    delta = abs(f.x-frame.x)
                    if (2<delta<=12 and abs(f.width-frame.width)<1
                            and min(t.y for t in aligned)<f.y<max(t.y for t in aligned)):
                        issue("POSSIBLE-COLUMN-DRIFT",other,delta,"warning")
                break
    visit(root.find("p:cSld/p:spTree", NS))
    return issues
