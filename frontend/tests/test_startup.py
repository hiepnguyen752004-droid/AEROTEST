"""Phase 1 acceptance: installed dependencies and real subprocess startup."""

import importlib
import importlib.metadata
import os
import subprocess
import sys

import pytest

from aerotest import __version__


@pytest.mark.parametrize("module_name", ["numpy", "pandas", "PySide6.QtWidgets", "pyqtgraph", "sqlite3"])
def test_required_dependency_imports(module_name: str) -> None:
    assert importlib.import_module(module_name) is not None


def test_installed_package_version() -> None:
    assert importlib.metadata.version("aerotest-workstation") == __version__


def test_application_version() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "aerotest", "--version"],
        capture_output=True, text=True, timeout=20, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert f"AeroTest {__version__}" in result.stdout


def test_qt_application_starts_and_processes_events() -> None:
    environment = os.environ.copy()
    environment["QT_QPA_PLATFORM"] = "offscreen"
    environment["PYQTGRAPH_QT_LIB"] = "PySide6"
    result = subprocess.run(
        [sys.executable, "-m", "aerotest", "--smoke-test"],
        env=environment, capture_output=True, text=True, timeout=30, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "event=gui_smoke_completed window_visible=True" in result.stderr


def test_application_rejects_unknown_arguments() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "aerotest", "--start-telemetry"],
        capture_output=True, text=True, timeout=20, check=False,
    )
    assert result.returncode == 2
    assert "unrecognized arguments" in result.stderr
