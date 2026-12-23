"""Plan ordered, indivisible on-screen units before choosing a visual style."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import unicodedata
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

try:
    from scripts.academic_composition import FUNCTIONAL_ROLES
    from scripts.layout_metrics import estimate_text_width_px
except ModuleNotFoundError:
    from academic_composition import FUNCTIONAL_ROLES
    from layout_metrics import estimate_text_width_px


# Planning estimates, never a substitute for the renderer's measured fit.
BASE = {"claim": 1, "metric": 1, "figure": 3, "method": 2, "table": 4}
TARGET = {"visual": 2, "balanced": 4, "dense": 6}
PRESETS = {"source_adaptive": (1, None), "short": (8, 10),
           "standard": (12, 15), "deep": (16, None)}
CAPACITY = 8


def page_limits(value):
    text = re.sub(r"\s", "", str(value)).removesuffix("页").replace("–", "-").replace("≤", "<=")
    if text in ("自适应", "按材料自适应", "不限"):
        text = "source_adaptive"
    if text in PRESETS:
        return (*PRESETS[text], False)
    match = re.fullmatch(r"(<=|最多|不超过)?([1-9]\d*)(?:-([1-9]\d*))?", text)
    if match:
        cap, first, last = match.groups()
        if not (cap and last) and int(first) <= int(last or first):
            return (1 if cap else int(first), int(last or first), True)
    raise ValueError("页数请用固定值 5、上限 <=5、区间 3-5 或 source_adaptive")


def talk_seconds(value):
    text = re.sub(r"\s", "", str(value)).lower()
    if text in {"不限", "不限制", "无", "不限时", "无时限", "none", "阅读", "独立阅读"}:
        return None
    match = re.fullmatch(r"(\d+(?:\.\d+)?)(分钟|分|min|m|秒|s)?", text)
    if match:
        seconds = float(match[1]) * (1 if match[2] in ("秒", "s") else 60)
        if math.isfinite(seconds) and seconds > 0:
            return math.ceil(seconds)
    raise ValueError("请填写扣除问答后的净讲述时间，如 5分钟、90秒，或填不限")


def check_preferences(brief):
    if "page_budget" in brief:
        page_limits(brief["page_budget"])
    if "talk_timing" in brief and brief.get("delivery_mode") != "reading":
        talk_seconds(brief["talk_timing"])
    if brief.get("delivery_mode", "live") not in ("live", "reading", "hybrid"):
        raise ValueError("delivery_mode must be live, reading or hybrid")
    if brief.get("density_preference", "auto") not in (*TARGET, "auto"):
        raise ValueError("density_preference must be auto, visual, balanced or dense")


def _shell(role):
    if role in ("title", "cover"):
        return "cover"
    return role if isinstance(role, str) and role in FUNCTIONAL_ROLES else None


def _units(plan):
    units = {}
    raw = plan.get("content_units")
    if not isinstance(raw, list) or not raw:
        raise ValueError("先按讲述顺序列出必显信息 content_units，包含封面、图注和结论")
    for i, row in enumerate(raw):
        if not isinstance(row, dict):
            raise ValueError(f"content_units[{i}] must be an object")
        key, text, kind = row.get("id"), row.get("text"), row.get("kind", "claim")
        if not isinstance(key, str) or not key.strip() or key in units:
            raise ValueError(f"content_units[{i}] needs a unique string id")
        shell = _shell(row.get("role")) or _shell(kind)
        if shell == "cover" and i != 0:
            raise ValueError("封面只占第一项，标题、副标题与署名用同一项的 anchors 核对")
        if _shell(kind):
            kind = "claim"
        anchors = row.get("anchors", [text])
        if (not isinstance(text, str) or not text.strip() or not isinstance(kind, str) or kind not in BASE
                or not isinstance(anchors, list) or not anchors
                or not all(isinstance(v, str) and v.strip() for v in anchors)):
            raise ValueError(f"{key} needs visible text, supported kind and nonempty anchors")
        lines = sum(max(1, math.ceil(estimate_text_width_px(line, 24) / 480)) for line in text.splitlines())
        # Functional pages consume physical pages and speaking time, never body capacity.
        load = 0 if shell else BASE[kind] + lines - 1
        seconds = row.get("seconds", 8 * max(1, load))
        if type(seconds) is not int or seconds < 0 or any(
            type(row.get(k, False)) is not bool for k in ("standalone", "keep_with_next")
        ):
            raise ValueError(f"{key} needs integer seconds >= 0 and boolean page constraints")
        if load > CAPACITY:
            raise ValueError(f"{key} 单项已超过 L4，先按论点或表格分段，保留必显内容")
        units[key] = dict(row, kind=kind, load=load, seconds=seconds, anchors=anchors,
                          shell=shell, standalone=bool(shell or row.get("standalone")))
    return units


def _blocks(rows):
    """Keep evidence with its qualifier, or a figure with its interpretation."""
    blocks, group = [], []
    for row in rows:
        group.append(row)
        if row.get("keep_with_next"):
            continue
        load = sum(r["load"] for r in group)
        standalone = any(r.get("standalone") for r in group)
        if load > CAPACITY or standalone and len(group) > 1:
            raise ValueError(f"同页约束冲突，请复核 {[r['id'] for r in group]} 的分组或内容长度")
        blocks.append(dict(members=group, topic=row.get("topic"), load=load, standalone=standalone))
        group = []
    if group:
        raise ValueError("最后一项不能要求与下一项同页")
    return blocks


def _family(rows, load):
    kinds = [r["kind"] for r in rows]
    if "table" in kinds:
        return "evidence_matrix"
    if "method" in kinds and "metric" in kinds:
        return "synthesis"
    if "method" in kinds:
        return "method_diagram"
    if kinds.count("figure") > 1:
        return "figure_comparison"
    if "figure" in kinds:
        return "figure_analysis"
    if kinds.count("metric") >= 2:
        return "paired_comparison"
    return "hero" if load <= 2 else "synthesis"


def _page(rows, number, reading):
    load = sum(r["load"] for r in rows)
    shell = rows[0]["shell"] if len(rows) == 1 else None
    level = f"L{(load+1)//2}" if 0 < load <= CAPACITY else "overflow"
    return dict(page=f"P{number:02d}", unit_ids=[r["id"] for r in rows], load=load,
                role=shell or "content", density=None if shell else level, layout_hint=shell or _family(rows, load),
                seconds=0 if reading else sum(r["seconds"] for r in rows))


def _partition(rows, target, lower, upper):
    """Shortest path over contiguous groups. Prefer topic boundaries and a varied rhythm."""
    n = len(rows)
    # State at each cut: number of pages -> (cost, previous cut).
    paths = [{0: (0, None)}] + [{} for _ in rows]
    for end in range(1, n + 1):
        load = 0
        for start in range(end - 1, -1, -1):
            item = rows[start]
            load += item["load"]
            if load > CAPACITY or (end - start > 1 and item.get("standalone")):
                break
            penalty = (load - target) ** 2 if load else 0
            if end < n and rows[end-1].get("topic") and rows[end-1]["topic"] == rows[end].get("topic"):
                penalty += 8
            for count, (cost, _) in paths[start].items():
                if count >= upper:
                    continue
                best = paths[end].get(count+1)
                if not best or best[0] > cost + penalty:
                    paths[end][count+1] = (cost + penalty, start)
            if item.get("standalone"):
                break
    choices = [(cost, count) for count, (cost, _) in paths[n].items() if lower <= count <= upper]
    if not choices:
        return []
    _, count = min(choices)
    pages = []
    while count:
        start = paths[n][count][1]
        pages.append([r for block in rows[start:n] for r in block["members"]])
        n, count = start, count-1
    return pages[::-1]


def _normalized(s):
    return "".join(unicodedata.normalize("NFKC", str(s)).split())


def missing_anchors(row, text):
    normalized = "\n".join(_normalized(line) for line in str(text).splitlines())
    def present(anchor):
        needle = _normalized(anchor)
        left = r"(?<![\d.])" if needle[0].isdigit() else ""
        right = r"(?!\d|\.\d)" if needle[-1].isdigit() else ""
        pattern = re.escape(needle)
        return re.search(left + pattern + right, normalized) or re.search(
            left + pattern + right, normalized.replace("\n", ""))
    return [a for a in row.get("anchors", [row["text"]]) if not present(a)]


def _copy(value):
    if isinstance(value, dict):
        metadata = {"id", "source_id", "box", "kind", "path", "notes", "speaker_notes",
                    "color", "size_px", "background", "placement", "role", "layer_stack"}
        return "\n".join(_copy(v) for k, v in value.items() if k not in metadata)
    if isinstance(value, list):
        return "\n".join(map(_copy, value))
    return str(value)


def _pptx_text(path):
    """Read real slide order, not notes, alternative text or numeric file order."""
    import posixpath
    with ZipFile(path) as z:
        rels = ET.fromstring(z.read("ppt/_rels/presentation.xml.rels"))
        targets = {r.get("Id"): posixpath.normpath(posixpath.join("ppt", r.get("Target"))).lstrip("/")
                   for r in rels}
        slides = ET.fromstring(z.read("ppt/presentation.xml")).find("{*}sldIdLst")
        texts = []
        for slide in slides:
            rid = next(v for k, v in slide.attrib.items() if k.endswith("}id"))
            xml = ET.fromstring(z.read(targets[rid]))
            texts.append("\n".join("".join(t.text or "" for t in p.iterfind(".//{*}t"))
                                   for p in xml.iterfind(".//{*}p")))
        return texts


def review_density(plan, *, visible=None):
    """With slides, audit author decisions. Without slides, propose a split."""
    issues = []
    def issue(code, message, path="content_units", severity="error"):
        issues.append(dict(code="DENSITY-"+code, severity=severity, path=path, message=message))

    brief = plan.get("academic_brief") or plan.get("decisions") or {}
    try:
        check_preferences(brief)
        units = _units(plan)
        blocks = _blocks(list(units.values()))
        lo, hi, hard = page_limits(brief.get("page_budget", "source_adaptive"))
        reading = brief.get("delivery_mode") == "reading"
        limit = None if reading else talk_seconds(brief.get("talk_timing", "不限"))
    except ValueError as exc:
        issue("INPUT", str(exc))
        return dict(status="fail", issues=issues, pages=[])
    rows = list(units.values())
    target = TARGET.get(brief.get("density_preference"), 6 if reading else 4)
    # Greedy maximal prefixes minimize page count for ordered, indivisible items.
    minimum, used = 0, CAPACITY
    for row in blocks:
        if row.get("standalone") or used + row["load"] > CAPACITY:
            minimum += 1
            used = 0
        used = CAPACITY if row.get("standalone") else used + row["load"]
    upper = min(hi or len(blocks), len(blocks))
    groups = _partition(blocks, target, lo, upper) if minimum <= upper and lo <= len(blocks) else []
    if not groups:
        issue("BUDGET", f"保持当前必显信息与分组，预计可排 {minimum}–{len(blocks)} 页。"
              "请调整页数、改用同尺度对照或将长表分段，不能自动删项或缩字。",
              "page_budget", "error" if hard else "warning")
        nearest = minimum if minimum > upper else len(blocks)
        groups = _partition(blocks, target, nearest, nearest)
    suggested = [_page(g, i, reading) for i, g in enumerate(groups, 1)]
    pages = suggested
    if "slides" in plan:
        pages = []
        assigned = []
        slides = plan["slides"]
        if not isinstance(slides, list) or not slides:
            issue("PAGES", "slides must contain planned pages", "slides")
            slides = []
        if len(slides) < lo or hi and len(slides) > hi:
            issue("COUNT", f"实际 {len(slides)} 页，与页数要求 {brief['page_budget']} 不符",
                  "slides", "error" if hard else "warning")
        if visible is not None and len(visible) != len(slides):
            issue("OUTPUT", "交付页数和计划不一致", "slides")
        for i, slide in enumerate(slides):
            path = f"slides[{i}].unit_ids"
            ids = slide.get("unit_ids") if isinstance(slide, dict) else None
            if not isinstance(ids, list) or not ids or any(not isinstance(k, str) or k not in units for k in ids):
                issue("UNIT", "每页需要非空的已知 unit_ids", path)
                continue
            assigned.extend(ids)
            group = [units[k] for k in ids]
            if group[-1].get("keep_with_next"):
                issue("SPLIT", f"{ids[-1]} 必须和下一项同页", path)
            page = _page(group, i+1, reading)
            if _shell(slide.get("role")) != _shell(page["role"]):
                issue("SHELL", "封面等功能页需单独列项并匹配角色，不能并入正文", path)
            page["page"] = slide.get("page") or page["page"]
            pages.append(page)
            if page["load"] > CAPACITY or len(ids) > 1 and any(r.get("standalone") for r in group):
                issue("CAPACITY", f"{page['page']} 超过 L4 或合并了独立页，请按建议分页重排", path)
            if visible is not None:
                copy = visible[i] if i < len(visible) else ""
            else:
                copy = _copy([slide.get(k, "") for k in ("slot_payload", "composition", "on_screen")])
            for row in group:
                missing = missing_anchors(row, copy)
                if missing:
                    issue("VISIBLE", f"{page['page']} 缺少必显文字 {missing}", path)
        if assigned != list(units):
            missing = [key for key in units if key not in assigned]
            issue("COVERAGE", f"按已确认顺序逐项分配一次。漏项 {missing}，另请检查重复与顺序", "slides")
    elif visible is not None:
        issue("PAGES", "核查成稿前先在计划中分配 slides[].unit_ids", "slides")
    seconds = 0 if reading else sum(r["seconds"] for r in rows)
    if limit and seconds > limit:
        estimated = any("seconds" not in r for r in plan["content_units"])
        issue("TIME", f"预计讲述 {seconds} 秒，超过净时长 {limit} 秒。合并页面不会减少讲述内容，"
              "请核实逐项用时、压缩讲解或延长时长。", "talk_timing", "warning" if estimated else "error")
    if any(all(p["load"] >= 7 for p in pages[i:i+3]) for i in range(len(pages)-2)):
        issue("RHYTHM", "连续三页达到 L4，请检查投影可读性和转场。", "slides", "warning")
    return dict(status="fail" if any(i["severity"] == "error" for i in issues) else "pass",
                issues=issues, minimum_pages=minimum, maximum_pages=len(blocks),
                reserved_pages=sum(bool(r["shell"]) for r in rows),
                content_pages=sum(p["role"] == "content" for p in pages),
                total_seconds=seconds, limit_seconds=limit, time_estimated=not reading and any(
                    "seconds" not in r for r in plan["content_units"]),
                pages=pages, suggested=suggested)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--pptx", type=Path, help="Verify visible text anchors in an editable PowerPoint file")
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
        result = review_density(plan, visible=_pptx_text(args.pptx) if args.pptx else None)
    except (OSError, ValueError, BadZipFile, ET.ParseError, KeyError, TypeError, AttributeError, StopIteration) as exc:
        result = dict(status="fail", error=str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "pass" else 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
