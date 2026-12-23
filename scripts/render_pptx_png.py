#!/usr/bin/env python3
"""Render a PPTX deck to per-slide PNG files for visual QA."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable, Iterable

try:
    from scripts.artifact_receipt import fingerprint
except ModuleNotFoundError:
    from artifact_receipt import fingerprint

try:
    from scripts.office.soffice import get_soffice_env
except ImportError:  # pragma: no cover - direct script execution
    from office.soffice import get_soffice_env


SCHEMA_VERSION = "easyslides.pptx_render_png_report.v1"
POWERPOINT_RENDER_SCRIPT = Path(__file__).resolve().parent / "office" / "render_powerpoint.ps1"
Runner = Callable[..., subprocess.CompletedProcess]


def _existing_executable(value: str | Path | None) -> str | None:
    if not value:
        return None
    candidate = Path(value)
    if candidate.is_file():
        return str(candidate)
    return shutil.which(str(value))


def _registry_powerpoint_paths() -> list[str]:
    if os.name != "nt":
        return []
    try:
        import winreg
    except ImportError:
        return []

    locations = (
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\POWERPNT.EXE"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\POWERPNT.EXE"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths\POWERPNT.EXE"),
    )
    paths: list[str] = []
    for hive, key_path in locations:
        try:
            with winreg.OpenKey(hive, key_path) as key:
                value, _ = winreg.QueryValueEx(key, None)
        except OSError:
            continue
        if value:
            paths.append(str(value))
    return paths


def _find_powerpoint_executable(explicit: str | Path | None = None) -> str | None:
    """Find PowerPoint used by the native COM renderer."""
    candidates: list[str | Path] = []
    if explicit:
        candidates.append(explicit)
    for command in ("POWERPNT.EXE", "powerpnt.exe", "powerpnt"):
        resolved = shutil.which(command)
        if resolved:
            candidates.append(resolved)
    candidates.extend(_registry_powerpoint_paths())

    program_roots = {
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")),
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")),
    }
    for root in program_roots:
        for office_dir in ("Office16", "Office15", "Office14"):
            candidates.extend(
                (
                    root / "Microsoft Office" / "root" / office_dir / "POWERPNT.EXE",
                    root / "Microsoft Office" / office_dir / "POWERPNT.EXE",
                )
            )

    for candidate in candidates:
        path = _existing_executable(candidate)
        if path:
            return path
    return None


def _find_powershell_executable(explicit: str | Path | None = None) -> str | None:
    candidates: list[str | Path] = []
    if explicit:
        candidates.append(explicit)
    for command in ("powershell.exe", "pwsh.exe", "powershell", "pwsh"):
        resolved = shutil.which(command)
        if resolved:
            candidates.append(resolved)
    candidates.append(
        Path(os.environ.get("WINDIR", r"C:\Windows"))
        / "System32"
        / "WindowsPowerShell"
        / "v1.0"
        / "powershell.exe"
    )
    for candidate in candidates:
        path = _existing_executable(candidate)
        if path:
            return path
    return None


def _find_soffice_executable(explicit: str | Path | None = None) -> str | None:
    if explicit:
        # Keep explicit paths injectable for tests and remote runners.
        return str(explicit)
    return shutil.which("soffice") or shutil.which("libreoffice")


def _slide_number(path: Path) -> int:
    match = re.search(r"(\d+)", path.stem)
    return int(match.group(1)) if match else 10**9


def _parse_slides_spec(spec: str | Iterable[int] | None) -> list[int] | None:
    """Parse 1-based slide selection such as '1,14' or '2-4,10'."""
    if spec is None:
        return None
    if isinstance(spec, str):
        text = spec.strip()
        if not text:
            return None
        parsed: set[int] = set()
        for raw_token in text.split(","):
            token = raw_token.strip()
            if not token:
                continue
            if "-" in token:
                parts = token.split("-", 1)
                start, end = int(parts[0].strip()), int(parts[1].strip())
                if start < 1 or end < start:
                    raise ValueError(f"Invalid slide range: {token!r}")
                parsed.update(range(start, end + 1))
            else:
                idx = int(token)
                if idx < 1:
                    raise ValueError(f"Slide index must be >= 1: {token!r}")
                parsed.add(idx)
        return sorted(parsed) if parsed else None
    parsed_iter = sorted({int(item) for item in spec})
    if any(idx < 1 for idx in parsed_iter):
        raise ValueError("Slide indices must be >= 1")
    return parsed_iter or None


def _build_contact_sheet(
    slide_paths: list[Path],
    output_path: Path,
    *,
    cols: int = 4,
    thumb_width: int = 480,
) -> Path:
    """Assemble rendered slide PNGs into a labeled contact-sheet grid."""
    if not slide_paths:
        raise ValueError("Cannot build contact sheet from an empty slide list.")
    from PIL import Image, ImageDraw

    cols = max(1, min(int(cols), len(slide_paths)))
    rows = (len(slide_paths) + cols - 1) // cols
    gap = 16
    pad = 20
    with Image.open(slide_paths[0]) as first:
        aspect = first.height / max(1, first.width)
    thumb_height = max(1, int(round(thumb_width * aspect)))
    sheet_w = pad * 2 + cols * thumb_width + (cols - 1) * gap
    sheet_h = pad * 2 + rows * thumb_height + (rows - 1) * gap
    canvas = Image.new("RGB", (sheet_w, sheet_h), (242, 245, 248))
    draw = ImageDraw.Draw(canvas)
    for idx, slide_path in enumerate(slide_paths):
        r, c = divmod(idx, cols)
        x = pad + c * (thumb_width + gap)
        y = pad + r * (thumb_height + gap)
        with Image.open(slide_path) as img:
            resized = img.convert("RGB").resize((thumb_width, thumb_height), Image.Resampling.LANCZOS)
        canvas.paste(resized, (x, y))
        draw.rectangle([x, y, x + thumb_width - 1, y + thumb_height - 1], outline=(203, 213, 225), width=1)
        slide_no = _slide_number(slide_path)
        label = f"P{slide_no:02d}" if slide_no < 10**9 else slide_path.stem
        draw.rectangle([x + 6, y + 6, x + 52, y + 28], fill=(15, 23, 42))
        draw.text((x + 12, y + 10), label, fill=(255, 255, 255))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, "PNG")
    return output_path


def _slide_pngs(output_dir: Path) -> list[Path]:
    return [
        path
        for path in output_dir.iterdir()
        if path.is_file()
        and path.suffix.lower() == ".png"
        and path.name.lower() != "contact_sheet.png"
    ]


def _clear_prior_slide_pngs(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for path in _slide_pngs(output_dir):
        path.unlink()


def _normalize_slide_pngs(output_dir: Path) -> list[Path]:
    files = sorted(_slide_pngs(output_dir), key=_slide_number)
    normalized: list[Path] = []
    for index, path in enumerate(files, start=1):
        target = output_dir / f"slide_{index:03d}.png"
        if path.resolve() != target.resolve():
            if target.exists():
                target.unlink()
            path.rename(target)
        normalized.append(target)
    return normalized


def _convert_pptx_to_pdf(
    pptx_path: Path,
    temp_dir: Path,
    *,
    runner: Runner,
    soffice_executable: str | None,
) -> Path:
    executable = _find_soffice_executable(soffice_executable)
    if executable is None:
        raise FileNotFoundError("LibreOffice executable not found: install soffice/libreoffice or add it to PATH.")
    command = [
        executable,
        "--headless",
        "--convert-to",
        "pdf",
        "--outdir",
        str(temp_dir),
        str(pptx_path),
    ]
    result = runner(command, capture_output=True, text=True, env=get_soffice_env())
    pdf_path = temp_dir / f"{pptx_path.stem}.pdf"
    if result.returncode != 0 or not pdf_path.exists():
        raise RuntimeError("LibreOffice PDF conversion failed.")
    return pdf_path


def _render_with_powerpoint(
    pptx_path: Path,
    output_dir: Path,
    *,
    dpi: int,
    runner: Runner,
    powershell_executable: str | None = None,
    slides: list[int] | None = None,
) -> list[Path]:
    powershell = _find_powershell_executable(powershell_executable)
    if not powershell:
        raise FileNotFoundError("PowerShell executable not found: required for Microsoft PowerPoint COM rendering.")
    if not POWERPOINT_RENDER_SCRIPT.is_file():
        raise FileNotFoundError(f"PowerPoint render helper not found: {POWERPOINT_RENDER_SCRIPT}")

    command = [
        powershell,
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(POWERPOINT_RENDER_SCRIPT),
        "-PptxPath",
        str(pptx_path),
        "-OutputDir",
        str(output_dir),
        "-Dpi",
        str(dpi),
    ]
    if slides:
        command.extend(["-Slides", ",".join(str(idx) for idx in slides)])
    completed = runner(command, capture_output=True, text=True)
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "unknown PowerPoint error").strip()
        raise RuntimeError(f"Microsoft PowerPoint PNG export failed: {detail}")

    if slides:
        files = sorted(_slide_pngs(output_dir), key=_slide_number)
    else:
        files = _normalize_slide_pngs(output_dir)
    if not files:
        raise RuntimeError("Microsoft PowerPoint PNG export completed without producing slide images.")
    return files


def _select_renderer_backend(
    renderer_backend: str,
    powerpoint_executable: str | None,
    soffice_executable: str | None,
) -> str:
    if renderer_backend not in {"auto", "powerpoint", "soffice"}:
        raise ValueError(f"Unsupported renderer backend: {renderer_backend}")
    if renderer_backend == "powerpoint":
        if not _find_powerpoint_executable(powerpoint_executable):
            raise FileNotFoundError("Microsoft PowerPoint executable not found.")
        return "powerpoint"
    if renderer_backend == "soffice":
        if not _find_soffice_executable(soffice_executable):
            raise FileNotFoundError("LibreOffice executable not found: install soffice/libreoffice or add it to PATH.")
        return "soffice"

    # An explicit --soffice path keeps the legacy command deterministic.
    if soffice_executable:
        return "soffice"
    if _find_powerpoint_executable(powerpoint_executable):
        return "powerpoint"
    if _find_soffice_executable():
        return "soffice"
    raise FileNotFoundError(
        "No PPTX renderer found: install Microsoft PowerPoint or LibreOffice, or pass an explicit renderer path."
    )


def _render_pdf_with_pdftoppm(
    pdf_path: Path,
    output_dir: Path,
    *,
    dpi: int,
    runner: Runner,
    pdftoppm_executable: str,
    slides: list[int] | None = None,
) -> list[Path]:
    if slides:
        with tempfile.TemporaryDirectory(prefix="easyslides-pdftoppm-") as stage_raw:
            stage = Path(stage_raw)
            for idx in slides:
                command = [
                    pdftoppm_executable,
                    "-png",
                    "-r",
                    str(dpi),
                    "-f",
                    str(idx),
                    "-l",
                    str(idx),
                    str(pdf_path),
                    str(stage / f"p{idx:03d}"),
                ]
                result = runner(command, capture_output=True, text=True)
                if result.returncode != 0:
                    raise RuntimeError(f"pdftoppm PNG rendering failed for slide {idx}.")
                produced = sorted(stage.glob(f"p{idx:03d}*.png"))
                if produced:
                    shutil.copy2(produced[0], output_dir / f"slide_{idx:03d}.png")
        return sorted(_slide_pngs(output_dir), key=_slide_number)

    command = [
        pdftoppm_executable,
        "-png",
        "-r",
        str(dpi),
        str(pdf_path),
        str(output_dir / "slide"),
    ]
    result = runner(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError("pdftoppm PNG rendering failed.")
    return _normalize_slide_pngs(output_dir)


def _render_pdf_with_pymupdf(
    pdf_path: Path,
    output_dir: Path,
    *,
    dpi: int,
    slides: list[int] | None = None,
) -> list[Path]:
    try:
        import fitz  # type: ignore
    except ImportError as exc:
        raise FileNotFoundError("pdftoppm is unavailable and PyMuPDF is not installed.") from exc

    doc = fitz.open(pdf_path)
    total = len(doc)
    if slides:
        out_of_range = [idx for idx in slides if idx < 1 or idx > total]
        if out_of_range:
            doc.close()
            raise ValueError(f"Requested slide index out of range (1..{total}): {out_of_range}")
    scale = dpi / 72
    matrix = fitz.Matrix(scale, scale)
    target_set = set(slides) if slides else None
    files: list[Path] = []
    for index, page in enumerate(doc, start=1):
        if target_set is not None and index not in target_set:
            continue
        pix = page.get_pixmap(matrix=matrix, alpha=False)
        path = output_dir / f"slide_{index:03d}.png"
        pix.save(path)
        files.append(path)
    doc.close()
    return sorted(_slide_pngs(output_dir), key=_slide_number) if slides else files


def render_pptx_to_png(
    pptx_path: str | Path,
    output_dir: str | Path,
    *,
    slides: list[int] | str | None = None,
    contact_sheet: str | Path | None = None,
    contact_cols: int = 4,
    **options,
) -> dict[str, Any]:
    """Only attest to the pages produced by this invocation."""
    selected = _parse_slides_spec(slides)
    if not selected:
        return _render_pages(pptx_path, output_dir, contact_sheet=contact_sheet, contact_cols=contact_cols, **options)
    output = Path(output_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        stage = Path(tmp)
        report = _render_pages(pptx_path, stage, slides=selected, **options)
        pages = [stage / f"slide_{i:03d}.png" for i in selected]
        if not all(p.is_file() and p.stat().st_size for p in pages):
            raise RuntimeError("renderer did not produce every requested page")
        files = [output / p.name for p in pages]
        for page, dest in zip(pages, files):
            page.replace(dest)
    report.update(output_dir=str(output), files=[p.name for p in files], slide_count=len(files),
                  render_identities=[fingerprint(p) for p in files])
    if contact_sheet:
        report["contact_sheet"] = str(_build_contact_sheet(files, Path(contact_sheet).resolve(), cols=contact_cols))
    _write_json(output / "render_receipt.json", report)
    return report


def _render_pages(
    pptx_path: str | Path,
    output_dir: str | Path,
    *,
    dpi: int = 144,
    runner: Runner = subprocess.run,
    soffice_executable: str | None = None,
    pdftoppm_executable: str | None = None,
    renderer_backend: str = "auto",
    powerpoint_executable: str | None = None,
    powershell_executable: str | None = None,
    slides: list[int] | str | None = None,
    contact_sheet: str | Path | None = None,
    contact_cols: int = 4,
) -> dict[str, Any]:
    pptx = Path(pptx_path).resolve()
    output = Path(output_dir).resolve()
    if not pptx.exists():
        raise FileNotFoundError(f"PPTX not found: {pptx}")
    selected_slides = _parse_slides_spec(slides)
    input_identity = fingerprint(pptx)
    receipt_path = output / 'render_receipt.json'
    _write_json(receipt_path, {'status': 'running', 'pptx_identity': input_identity})
    if selected_slides:
        output.mkdir(parents=True, exist_ok=True)
    else:
        _clear_prior_slide_pngs(output)

    backend = _select_renderer_backend(renderer_backend, powerpoint_executable, soffice_executable)
    fallback_reason: str | None = None
    files: list[Path]
    if backend == "powerpoint":
        try:
            files = _render_with_powerpoint(
                pptx,
                output,
                dpi=dpi,
                runner=runner,
                powershell_executable=powershell_executable,
                slides=selected_slides,
            )
            renderer = "powerpoint"
        except Exception as exc:
            if renderer_backend != "auto":
                raise
            fallback_soffice = _find_soffice_executable()
            if not fallback_soffice:
                raise
            fallback_reason = str(exc)
            if not selected_slides:
                _clear_prior_slide_pngs(output)
            backend = "soffice"

    if backend == "soffice":
        with tempfile.TemporaryDirectory(prefix="easyslides-render-") as temp_dir_raw:
            temp_dir = Path(temp_dir_raw)
            pdf_path = _convert_pptx_to_pdf(
                pptx,
                temp_dir,
                runner=runner,
                soffice_executable=soffice_executable,
            )
            pdftoppm = pdftoppm_executable or shutil.which("pdftoppm")
            if pdftoppm:
                files = _render_pdf_with_pdftoppm(
                    pdf_path,
                    output,
                    dpi=dpi,
                    runner=runner,
                    pdftoppm_executable=pdftoppm,
                    slides=selected_slides,
                )
                renderer = "pdftoppm"
            else:
                files = _render_pdf_with_pymupdf(
                    pdf_path,
                    output,
                    dpi=dpi,
                    slides=selected_slides,
                )
                renderer = "pymupdf"

    report: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "status": "pass" if files else "fail",
        "pptx_path": str(pptx),
        "output_dir": str(output),
        "backend": backend,
        "renderer": renderer,
        "dpi": dpi,
        "slide_count": len(files),
        "files": [path.name for path in files],
    }
    if selected_slides:
        report["rendered_slides"] = selected_slides
    if fallback_reason:
        report["fallback_reason"] = fallback_reason
    if contact_sheet and files:
        sheet_path = _build_contact_sheet(files, Path(contact_sheet).resolve(), cols=contact_cols)
        report["contact_sheet"] = str(sheet_path)
    if fingerprint(pptx) != input_identity:
        raise ValueError('PPTX changed while rendering; rerender the stable artifact')
    report['pptx_identity'] = input_identity
    report['render_identities'] = [fingerprint(path) for path in files]
    _write_json(receipt_path, report)
    return report


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pptx", help="PPTX file to render.")
    parser.add_argument("--out", required=True, help="Output directory for slide_###.png files.")
    parser.add_argument("--dpi", type=int, default=144)
    parser.add_argument("--report", help="Optional render report JSON path.")
    parser.add_argument(
        "--renderer",
        choices=("auto", "powerpoint", "soffice"),
        default="auto",
        help="Rendering backend; auto prefers native PowerPoint on Windows and falls back to LibreOffice.",
    )
    parser.add_argument("--powerpoint", help="Optional POWERPNT.EXE path.")
    parser.add_argument("--powershell", help="Optional PowerShell executable path.")
    parser.add_argument("--soffice", help="Explicit soffice/libreoffice executable path.")
    parser.add_argument("--pdftoppm", help="Explicit pdftoppm executable path.")
    parser.add_argument("--slides", help="Optional 1-based slide indices/ranges to render incrementally (e.g. '1,14' or '2-4,10').")
    parser.add_argument("--contact-sheet", help="Optional PNG path for an assembled thumbnail contact sheet.")
    parser.add_argument("--contact-cols", type=int, default=4, help="Columns per row in --contact-sheet (default: 4).")
    parser.add_argument("--quiet", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = render_pptx_to_png(
            args.pptx,
            args.out,
            dpi=args.dpi,
            renderer_backend=args.renderer,
            powerpoint_executable=args.powerpoint,
            powershell_executable=args.powershell,
            soffice_executable=args.soffice,
            pdftoppm_executable=args.pdftoppm,
            slides=args.slides,
            contact_sheet=args.contact_sheet,
            contact_cols=args.contact_cols,
        )
    except Exception as exc:
        report = {"schema_version": SCHEMA_VERSION, "status": "fail", "error": str(exc)}
        if args.report:
            _write_json(Path(args.report), report)
        if not args.quiet:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        return 2

    if args.report:
        _write_json(Path(args.report), report)
    if not args.quiet:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
