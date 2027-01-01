"""The test suite must leave other programs' temp files alone."""

import getpass
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).parents[3]

MODULE = """
import subprocess, sys, tempfile
from pathlib import Path

def test_leaves_files_behind(tmp_path):
    shared = Path({shared!r})
    (shared / "tmp_other_program").mkdir()  # Someone else's, made in the meantime
    (shared / "tmp_other_file").touch()
    in_subprocess = [sys.executable, "-c", "import tempfile; print(tempfile.mkdtemp())"]
    child = subprocess.run(in_subprocess, capture_output=True, text=True, check=True)
    for ours in (tempfile.mkdtemp(), child.stdout.strip()):
        assert Path(ours).parent.name.startswith("madsci-tests-")
"""


@pytest.mark.timeout(120)
def test_only_own_temp_files_are_deleted(tmp_path: Path) -> None:
    """Run a small test module with this repository's conftest.py."""
    shared = tmp_path / "shared"
    shared.mkdir()
    # Other projects' tmp_path directories. pytest keeps the last three where it puts its own
    others = shared / f"pytest-of-{getpass.getuser()}"
    for number in range(5):
        (others / f"pytest-{number}").mkdir(parents=True)
    module = tmp_path / "test_module.py"
    module.write_text(MODULE.format(shared=str(shared)))
    env = {**os.environ, "TMPDIR": str(shared)}
    for name in ("PYTEST_DEBUG_TEMPROOT", "PYTEST_ADDOPTS"):
        env.pop(name, None)
    options = ["-c", "pyproject.toml", "-p", "conftest", "-p", "no:cacheprovider"]
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "pytest", *options, str(module)],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert (shared / "tmp_other_program").exists(), result.stdout
    assert (shared / "tmp_other_file").exists()
    assert len(list(others.glob("pytest-[0-9]"))) == 5
    assert result.returncode == 0, result.stdout
    assert not list(shared.glob("madsci-tests-*"))
