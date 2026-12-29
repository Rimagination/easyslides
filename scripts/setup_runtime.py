#!/usr/bin/env python3
"""Prepare native PPTX support on first use. Add PDF support only when requested."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
CORE = {
    "python-pptx": "pptx", "pillow": "PIL.Image", "defusedxml": "defusedxml.minidom",
    "lxml": "lxml.etree", "requests": "requests", "flask": "flask",
}
if sys.platform == "win32":
    CORE["pywin32"] = "win32com.client"


def requirements(*, pdf: bool) -> list[str]:
    """Use the same version constraints as the complete installation."""
    specs = {}
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        name = re.split(r"[<>=;\s]", line.strip())[0].lower()
        if name in CORE:
            specs[name] = line.strip()
    if specs.keys() != CORE.keys():
        raise ValueError("Missing core dependencies in requirements.txt")
    # Our PDF tools use the document API only. PyMuPDF 2.x also pulls in the
    # layout/ONNX stack. Keep already-working 2.x environments (see check).
    return [*specs.values(), *(["PyMuPDF>=1.24.3,<2"] if pdf else [])]


def run(command: list[str], timeout: int) -> None:
    result = subprocess.run(command, capture_output=True, timeout=timeout,
                            encoding="utf-8", errors="replace")
    if result.returncode:
        detail = (result.stderr or result.stdout).strip().splitlines()
        raise RuntimeError(" ".join(detail[-3:])[:450] or "Python environment check failed")


def check(python: Path, *, pdf: bool) -> None:
    # Exercise the imports in the exact interpreter the agent will use.
    imports = ", ".join(CORE.values()) + (", pymupdf, fitz" if pdf else "")
    run([str(python), "-I", "-c",
         f"import sys, io, {imports}\n"
         "if sys.version_info < (3, 10): sys.exit('Python 3.10+ required')\n"
         "data = io.BytesIO()\n"
         "pptx.Presentation().save(data)\n"
         "pptx.Presentation(data)"], 20)


def prepare(workspace: Path, *, pdf: bool = False) -> dict:
    workspace = workspace.resolve(strict=True)
    if not workspace.is_dir() or workspace == ROOT or workspace.is_relative_to(ROOT / "scripts") or (
        (ROOT / "bundle_manifest.json").exists() and workspace.is_relative_to(ROOT)
    ):
        raise ValueError("Select a project workspace outside the installed runtime")
    env = workspace / ".easyslides-venv"
    python = env / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    if env.is_symlink() or env.resolve() != env:
        raise ValueError("Refusing a linked environment directory")
    if env.exists() and not ((env / "pyvenv.cfg").is_file() and python.is_file()):
        raise ValueError("Existing .easyslides-venv is incomplete, preserved")
    current = python if env.exists() else Path(sys.executable)
    try:
        check(current, pdf=pdf)
        return {"status": "ready", "python": str(current), "installed": False}
    except RuntimeError:
        pass

    specs = requirements(pdf=pdf)
    uv = shutil.which("uv")
    if not env.exists():
        command = [sys.executable, "-I", "-m", "venv", str(env)]
        if uv:
            command.append("--without-pip")
        run(command, 60)
    run([str(python), "-I", "-c",
         "import pathlib, sys\n"
         "if sys.prefix == sys.base_prefix or pathlib.Path(sys.prefix).resolve() != pathlib.Path(sys.argv[1]):\n"
         "    sys.exit('Expected a workspace-local Python virtual environment')", str(env)], 10)
    if uv:
        install = [uv, "pip", "install", "--python", str(python), "--no-build", "--quiet"]
    else:
        install = [str(python), "-I", "-m", "pip", "--require-virtualenv", "install", "--disable-pip-version-check",
                   "--quiet", "--no-input", "--no-compile", "--only-binary=:all:", "--timeout", "15", "--retries", "1"]
    run(install + specs, 150)
    check(python, pdf=pdf)
    return {"status": "ready", "python": str(python), "installed": True}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--pdf", action="store_true", help="Include PDF input or PDF preview conversion")
    args = parser.parse_args()
    try:
        if sys.version_info < (3, 10):
            raise ValueError("Python 3.10+ is required")
        print(json.dumps(prepare(args.workspace, pdf=args.pdf)))
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print("EasySlides setup failed: " + str(exc)[:500], file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
