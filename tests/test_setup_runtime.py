"""First-use setup is bounded, optional and isolated from plugin installation."""
from pathlib import Path
import sys
from unittest.mock import patch

import pytest

from scripts import setup_runtime as setup


def test_ready_python_needs_no_download(tmp_path):
    with patch.object(setup, "check") as check, patch.object(setup, "run") as run:
        result = setup.prepare(tmp_path)
    check.assert_called_once_with(Path(sys.executable), pdf=False)
    run.assert_not_called()
    assert result["installed"] is False
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("uv", [None, "uv"])
def test_missing_core_uses_local_venv_and_only_native_dependencies(tmp_path, uv):
    with patch.object(setup, "check", side_effect=[RuntimeError("missing"), None]) as check, \
            patch.object(setup.shutil, "which", return_value=uv), patch.object(setup, "run") as run:
        result = setup.prepare(tmp_path)
    env = tmp_path.resolve() / ".easyslides-venv"
    python = Path(result["python"])
    assert python.is_relative_to(env) and result["installed"]
    assert str(env) in run.call_args_list[0].args[0]
    command, timeout = run.call_args.args
    assert str(python) in command and timeout <= 150
    assert ("--no-build" if uv else "--only-binary=:all:") in command
    assert "python-pptx>=0.6.21" in command
    assert not any(arg.startswith(("scipy", "openai", "google-genai", "edge-tts", "nbconvert")) for arg in command)
    assert not any(arg.startswith("PyMuPDF") for arg in command)
    check.assert_called_with(python, pdf=False)


def test_pdf_support_is_opt_in():
    assert set(setup.requirements(pdf=True)) - set(setup.requirements(pdf=False)) == {"PyMuPDF>=1.24.3,<2"}


def test_unmanaged_directory_is_untouched(tmp_path):
    env = tmp_path / ".easyslides-venv"
    env.mkdir()
    (env / "keep").write_text("own data")
    with patch.object(setup, "run") as run, pytest.raises(ValueError, match="preserved"):
        setup.prepare(tmp_path)
    run.assert_not_called()
    assert (env / "keep").read_text() == "own data"
