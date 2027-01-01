"""Tests for scripts/export_openapi.py."""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "export_openapi.py"


@pytest.fixture
def export_openapi():
    """The script, loaded as a module."""
    spec = importlib.util.spec_from_file_location("export_openapi", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_check_fails_when_a_manager_cannot_be_exported(export_openapi, monkeypatch):
    """A manager that can't start must not be skipped."""
    lab_manager = export_openapi.MANAGERS[0]
    broken = ("Broken Manager", "madsci.does_not_exist", "BrokenManager", "broken.json")
    monkeypatch.setattr(export_openapi, "MANAGERS", [lab_manager, broken])
    monkeypatch.setattr("sys.argv", ["export_openapi.py", "--check"])

    with pytest.raises(SystemExit) as exit_info:
        export_openapi.main()
    assert exit_info.value.code == 1


def test_check_fails_when_a_spec_is_out_of_date(export_openapi, monkeypatch, tmp_path):
    """The check passes for a fresh spec, and fails once the spec differs."""
    monkeypatch.setattr(export_openapi, "MANAGERS", export_openapi.MANAGERS[:1])
    monkeypatch.setattr(export_openapi, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr("sys.argv", ["export_openapi.py"])
    export_openapi.main()

    monkeypatch.setattr("sys.argv", ["export_openapi.py", "--check"])
    export_openapi.main()

    (tmp_path / "lab-manager.json").write_text("{}")
    with pytest.raises(SystemExit) as exit_info:
        export_openapi.main()
    assert exit_info.value.code == 1
