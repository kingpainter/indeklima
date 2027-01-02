# VERSION: 4.5.12
"""Every Python file in the integration and in tests/ carries the version on line 1 (rule 4b.2)."""
from __future__ import annotations

from pathlib import Path

from custom_components.indeklima.const import __version__

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = ("custom_components/indeklima", "tests")


def _python_files() -> list[Path]:
    files: list[Path] = []
    for folder in FOLDERS:
        files.extend(sorted((ROOT / folder).glob("*.py")))
    return files


def test_every_python_file_has_the_version_on_line_one() -> None:
    expected = f"# VERSION: {__version__}"
    missing = [
        str(path.relative_to(ROOT))
        for path in _python_files()
        if path.read_text(encoding="utf-8").splitlines()[:1] != [expected]
    ]
    assert missing == []
