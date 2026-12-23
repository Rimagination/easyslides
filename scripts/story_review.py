"""Review the title sequence, evidence dependencies and visual rhythm before production."""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

try:
    from scripts.academic_composition import FUNCTIONAL_ROLES, body_geometry, resolve_composition
    from scripts.clarification_gate import require_confirmed
    from scripts.density_plan import review_density
except ModuleNotFoundError:
    from academic_composition import FUNCTIONAL_ROLES, body_geometry, resolve_composition
    from clarification_gate import require_confirmed
    from density_plan import review_density


def _structure(slide):
    composition = slide.get("composition")
    if not isinstance(composition, dict):
        return slide.get("content_shape") or slide.get("layout_id") or ""
    if composition.get("kind") == "open_body":
        frames = body_geometry(composition.get("elements", []))
        return ("open", tuple(sorted((kind, y, w, h) for kind, x, y, w, h in frames)))
    kind, placement = resolve_composition(composition)
    return (kind, "side" if placement in ("left","right") else placement)


def story_review(plan, *, request=None):
    problems, sequence, seen, signatures = [], [], set(), []
    titles, structures = defaultdict(list), defaultdict(list)
    decisions = plan.get("academic_brief") or plan.get("decisions") or {}
    strict = bool(request and request.get("story_intake"))
    preserve = decisions.get("story_policy") in ("source_order","paper_order","preserve")
    def flag(code, message, path, blocking=False):
        problems.append(dict(code=code, message=message, path=path,
                             severity="error" if blocking else "warning"))
    if strict and (decisions != request["decisions"] or
                   any(plan[key] != decisions for key in ("decisions", "academic_brief") if key in plan)):
        flag("STORY-DECISIONS", "The plan differs from the confirmed brief.", "decisions", True)
    if strict:
        for key in ("production_scheme","template_id","reconstruction_mode","scenario_profile",
                    "theme_palette","theme_image_source","theme_image_path"):
            if key in plan and key in decisions and plan[key] != decisions[key]:
                flag("STORY-CONFLICT",f"{key} differs from the brief",key,True)
    sources = plan.get("source_map", [])
    if not isinstance(sources, list):
        flag("STORY-SOURCES", "source_map must be a list", "source_map", True)
        sources = []
    source_ids = {s["id"] for s in sources if isinstance(s,dict) and isinstance(s.get("id"),str)}
    slides = plan.get("slides")
    if not isinstance(slides,list) or not slides:
        flag("STORY-EMPTY","No planned pages","slides",True)
        slides = []
    for i, slide in enumerate(slides, 1):
        path = f"slides[{i-1}]"
        if not isinstance(slide,dict):
            flag("STORY-SLIDE","Expected a page object",path,True)
            continue
        page = str(slide.get("page") or f"P{i:02d}")
        if page in seen:
            flag("STORY-PAGE",f"Duplicate page {page}",path,True)
        deps = slide.get("depends_on",[])
        if not isinstance(deps,list) or any(not isinstance(p,str) or p not in seen for p in deps):
            flag("STORY-ORDER",f"{page} depends on a missing or later page",path,True)
        seen.add(page)
        if slide.get("role") in FUNCTIONAL_ROLES:
            continue
        title = str(slide.get("action_title") or (slide.get("slot_payload") or {}).get("PAGE_TITLE") or "").strip()
        gain = str((slide.get("page_brief") or {}).get("information_gain") or slide.get("claim") or "").strip()
        refs = slide.get("evidence_sources", [])
        evidence = [s["source_id"] for s in refs if isinstance(s,dict)
                    and isinstance(s.get("source_id"),str) and s["source_id"].strip()] if isinstance(refs,list) else []
        if (not isinstance(refs,list) or len(evidence) != len(refs)
                or (strict or "source_map" in plan) and not set(evidence) <= source_ids):
            flag("STORY-SOURCE", f"{page} has invalid or undeclared sources", path+".evidence_sources", True)
        sequence.append(dict(page=page,title=title,information_gain=gain,evidence=evidence,depends_on=deps))
        if preserve:
            continue
        if not title or not gain:
            flag("STORY-GAIN",f"{page} needs an action title and a distinct contribution",path,strict)
        if not evidence and (slide.get("concept_only") is not True or plan.get("authoring_contract") == "academic_native.v1"):
            flag("STORY-EVIDENCE", f"{page} needs source references or an explicit concept_only mark",path,strict)
        if title:
            key = re.sub(r"\W+","",title).casefold()
            if key and key == re.sub(r"\W+","",gain).casefold():
                flag("STORY-RESTATEMENT",f"{page} repeats its title as the entire contribution",path)
            titles[key].append(page)
        if slide.get("comparison_group"):
            signatures.clear()
            continue
        try:
            shape = _structure(slide)
        except (ValueError,KeyError,TypeError,AttributeError):
            flag("STORY-LAYOUT",f"Check the composition on {page}",path)
            continue
        if shape:
            structures[str(shape)].append(page)
            signatures.append((page,shape))
            if len(signatures)>=4:
                a,b,c,d = [value for _,value in signatures[-4:]]
                if a==c and b==d and a!=b and (len(signatures)==4 or signatures[-5][1]!=b):
                    flag("STORY-ALTERNATING",f"Alternating layouts from {signatures[-4][0]} to {page}. Review evidence and vary the next exhibit.",path)
    for pages in titles.values():
        if len(pages)>1:
            flag("STORY-REPEATED-TITLE",f"Repeated title on {', '.join(pages)}","slides")
    for key,pages in structures.items():
        if len(pages)>=3:
            hint = ("Compare related figures together, or try a full-width figure when its aspect permits."
                    if "figure_analysis" in key else "Consider a comparison, demonstration or annotated exhibit if supported.")
            flag("STORY-REPEATED-LAYOUT",f"Similar structure on {', '.join(pages)}. {hint}","slides")
    extra = {}
    if "content_units" in plan or request and request.get("density_intake"):
        extra["density"] = review_density(plan)
        problems.extend(extra["density"]["issues"])
    return dict(status="fail" if any(i["severity"]=="error" for i in problems) else "pass",
                direction=decisions.get("creative_direction") or decisions.get("story_direction") or decisions.get("story_policy"),
                sequence=sequence, issues=problems, **extra)


def review_project(plan, folder, *, always=False, expected_scheme=None):
    path = Path(folder)/"clarification_request.json"
    request = None
    if path.is_file() and json.loads(path.read_text(encoding="utf-8-sig")).get("story_intake"):
        request = require_confirmed(path)
    if request is None and not always and "content_units" not in plan:
        return None
    if request and expected_scheme and request["decisions"].get("production_scheme") != expected_scheme:
        raise ValueError("production scheme differs from confirmed story brief")
    return story_review(plan,request=request)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan",type=Path)
    args = parser.parse_args()
    try:
        result = review_project(json.loads(args.plan.read_text(encoding="utf-8-sig")), args.plan.parent, always=True)
    except (OSError,ValueError,RuntimeError,AttributeError,TypeError) as exc:
        result = dict(status="fail",error=str(exc))
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if result["status"]=="pass" else 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
