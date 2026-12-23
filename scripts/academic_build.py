#!/usr/bin/env python3
"""Single-process build pipeline for native semantic academic decks.

Chains deck-plan contract validation, execution lock refresh, batch-checked
atomic semantic SVG rendering, speaker-notes sync, native DrawingML PPTX
export, and the structural visual-measure gate in one Python invocation.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

try:
    from scripts.academic_qa_gate import run_academic_qa_file
    from scripts.deck_execution_lock import build_deck_execution_lock
    from scripts.deck_plan_contract import validate_deck_plan_file
    from scripts.semantic_template_renderer import (
        SemanticTemplateBatchError,
        SemanticTemplateError,
        SlotCapacityBatchError,
        render_deck,
    )
    from scripts.svg_to_pptx.pptx_builder import create_pptx_with_native_svg
    from scripts.svg_to_pptx.pptx_discovery import find_notes_files
    from scripts.visual_measure_gate import (
        build_parser as build_visual_measure_parser,
        build_visual_measure_report,
        collect_gate_reports,
    )
except ModuleNotFoundError:  # pragma: no cover - direct script execution
    from academic_qa_gate import run_academic_qa_file
    from deck_execution_lock import build_deck_execution_lock
    from deck_plan_contract import validate_deck_plan_file
    from semantic_template_renderer import (
        SemanticTemplateBatchError,
        SemanticTemplateError,
        SlotCapacityBatchError,
        render_deck,
    )
    from svg_to_pptx.pptx_builder import create_pptx_with_native_svg
    from svg_to_pptx.pptx_discovery import find_notes_files
    from visual_measure_gate import (
        build_parser as build_visual_measure_parser,
        build_visual_measure_report,
        collect_gate_reports,
    )


SCHEMA_VERSION = "easyslides.academic_build_report.v1"


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _resolve_template_dir(plan: dict[str, Any], explicit: Path | None) -> Path:
    if explicit is not None:
        return explicit.resolve()
    brief = plan.get("academic_brief") or plan.get("decisions") or {}
    template_id = str(plan.get("template_id") or brief.get("template_id") or "academic_general").strip()
    candidate = REPO_ROOT / "templates" / "layouts" / template_id
    if candidate.is_dir():
        return candidate.resolve()
    return (REPO_ROOT / "templates" / "layouts" / "academic_general").resolve()


def _sync_speaker_notes(project_dir: Path, plan: dict[str, Any], manifest: dict[str, Any]) -> int:
    slides = [row for row in plan.get("slides", []) if isinstance(row, dict)]
    assignments = manifest.get("assignments", [])
    if len(slides) != len(assignments):
        return 0
    notes_dir = project_dir / "notes"
    notes_dir.mkdir(parents=True, exist_ok=True)
    total_chunks: list[str] = []
    written = 0
    for assignment, slide in zip(assignments, slides):
        svg_name = str(assignment.get("svg") or "")
        if not svg_name:
            continue
        stem = Path(svg_name).stem
        note = str(slide.get("speaker_note") or "").strip()
        (notes_dir / f"{stem}.md").write_text(note + "\n", encoding="utf-8")
        total_chunks.append(f"# {stem}\n\n{note}\n")
        written += 1
    if total_chunks:
        (notes_dir / "total.md").write_text("\n".join(total_chunks), encoding="utf-8")
    return written


def run_academic_build(
    project_dir: Path,
    *,
    template_dir: Path | None = None,
    output_pptx: Path | None = None,
    svg_dir: Path | None = None,
    check_only: bool = False,
    sync_notes: bool = True,
    transition: str | None = "fade",
    verbose: bool = False,
) -> dict[str, Any]:
    project = project_dir.resolve()
    plan_path = project / "deck_plan.json"
    if not plan_path.is_file():
        return {
            "schema_version": SCHEMA_VERSION,
            "status": "fail",
            "stage": "load_plan",
            "error": f"deck_plan.json not found: {plan_path}",
        }

    plan = json.loads(plan_path.read_text(encoding="utf-8-sig"))
    resolved_template = _resolve_template_dir(plan, template_dir)
    resolved_svg_dir = (svg_dir or (project / "svg_output")).resolve()

    contract_report = validate_deck_plan_file(plan_path, repo_root=REPO_ROOT)
    if contract_report.get("status") == "fail":
        return {
            "schema_version": SCHEMA_VERSION,
            "status": "fail",
            "stage": "deck_plan_contract",
            "issue_count": contract_report.get("issue_count", len(contract_report.get("issues", []))),
            "issues": contract_report.get("issues", []),
        }

    academic_report = run_academic_qa_file(plan_path, repo_root=REPO_ROOT)
    if academic_report.get("status") == "fail":
        return {
            "schema_version": SCHEMA_VERSION,
            "status": "fail",
            "stage": "academic_qa_gate",
            "error_count": academic_report.get("error_count", 0),
            "issues": academic_report.get("issues", []),
        }

    lock_path = project / "deck_execution_lock.json"
    lock_payload = build_deck_execution_lock(plan, repo_root=REPO_ROOT)
    if not check_only:
        _write_json(lock_path, lock_payload)

    try:
        render_result = render_deck(
            resolved_template,
            plan_path,
            resolved_svg_dir,
            dry_run=check_only,
        )
    except (SemanticTemplateBatchError, SlotCapacityBatchError) as exc:
        return {
            "schema_version": SCHEMA_VERSION,
            "status": "fail",
            "stage": "semantic_render",
            "error_count": len(exc.errors),
            "errors": exc.errors,
        }
    except SemanticTemplateError as exc:
        return {
            "schema_version": SCHEMA_VERSION,
            "status": "fail",
            "stage": "semantic_render",
            "error_count": 1,
            "errors": [{"message": str(exc)}],
        }

    if check_only:
        return {
            "schema_version": SCHEMA_VERSION,
            "status": render_result.get("status", "fail"),
            "check_only": True,
            "template_id": render_result.get("template_id"),
            "slide_count": render_result.get("slide_count", 0),
            "error_count": render_result.get("error_count", 0),
            "errors": render_result.get("errors", []),
            "academic_warnings": academic_report.get("warning_count", 0),
        }

    synced_notes = _sync_speaker_notes(project, plan, render_result) if sync_notes else 0

    svg_files = [resolved_svg_dir / str(item["svg"]) for item in render_result["assignments"]]
    notes_map = find_notes_files(project, svg_files)
    if output_pptx is None:
        resolved_pptx = (project / "exports" / f"{project.name}.pptx").resolve()
    elif output_pptx.is_absolute():
        resolved_pptx = output_pptx
    else:
        resolved_pptx = (project / output_pptx).resolve()
    resolved_pptx.parent.mkdir(parents=True, exist_ok=True)

    exported = create_pptx_with_native_svg(
        output_path=resolved_pptx,
        use_native_shapes=True,
        svg_files=svg_files,
        canvas_format="ppt169",
        verbose=verbose,
        transition=None if transition == "none" else transition,
        notes=notes_map,
        enable_notes=bool(notes_map),
    )
    if not exported:
        return {
            "schema_version": SCHEMA_VERSION,
            "status": "fail",
            "stage": "svg_to_pptx",
            "error": f"Failed to export PPTX: {resolved_pptx}",
        }

    measure_report_path = project / "reports" / "visual_measure_report.json"
    measure_args = build_visual_measure_parser().parse_args(
        ["--pptx", str(resolved_pptx), "--strict-text", "--report", str(measure_report_path)]
    )
    gates = collect_gate_reports(measure_args)
    measure_report = build_visual_measure_report(gates)
    _write_json(measure_report_path, measure_report)

    ok = measure_report.get("status") != "fail"
    return {
        "schema_version": SCHEMA_VERSION,
        "status": "pass" if ok else "fail",
        "stage": "complete" if ok else "visual_measure_gate",
        "project": str(project),
        "template_id": render_result.get("template_id"),
        "slide_count": render_result.get("slide_count", 0),
        "synced_notes": synced_notes,
        "svg_dir": str(resolved_svg_dir),
        "pptx_path": str(resolved_pptx),
        "visual_measure_report": str(measure_report_path),
        "visual_measure_status": measure_report.get("status"),
        "blocking_count": measure_report.get("blocking_count", 0),
        "warning_count": measure_report.get("warning_count", 0),
        "academic_warnings": academic_report.get("warning_count", 0),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Project directory containing deck_plan.json.")
    parser.add_argument("--template", type=Path, default=None, help="Optional template directory override.")
    parser.add_argument("--out", "-o", type=Path, default=None, help="Output PPTX path (default: <project>/exports/<project>.pptx).")
    parser.add_argument("--svg-dir", type=Path, default=None, help="Optional SVG output directory (default: <project>/svg_output).")
    parser.add_argument("--check-only", action="store_true", help="Batch-validate contract and all slides without writing files.")
    parser.add_argument("--no-sync-notes", action="store_true", help="Do not overwrite notes/*.md from deck_plan.json speaker_note.")
    parser.add_argument("-t", "--transition", default="fade", help="Slide transition effect (default: fade, use 'none' to disable).")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = run_academic_build(
        args.project,
        template_dir=args.template,
        output_pptx=args.out,
        svg_dir=args.svg_dir,
        check_only=args.check_only,
        sync_notes=not args.no_sync_notes,
        transition=args.transition,
        verbose=args.verbose,
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif report["status"] == "pass":
        if args.check_only:
            print(f"[OK] Check passed for {report['slide_count']} slides ({report['template_id']}).")
        else:
            print(f"[OK] Built {report['slide_count']} slides -> {report['pptx_path']} (blocking={report['blocking_count']}).")
    else:
        print(f"[FAIL] Stage {report.get('stage')}:")
        for err in report.get("errors") or report.get("issues") or []:
            page = err.get("page") or err.get("path") or ""
            print(f"  - {f'[{page}] ' if page else ''}{err.get('message') or err}")
        if report.get("error"):
            print(f"  - {report['error']}")
    return 0 if report["status"] == "pass" else 2


if __name__ == "__main__":
    raise SystemExit(main())
