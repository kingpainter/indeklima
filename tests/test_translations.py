# VERSION: 4.5.14
"""Translation files must stay in sync with strings.json (Home Assistant rules)."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).parent.parent / "custom_components" / "indeklima"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _keys(obj: dict, prefix: str = "") -> set[str]:
    out: set[str] = set()
    for k, v in obj.items():
        path = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out |= _keys(v, path)
        else:
            out.add(path)
    return out


def test_en_json_matches_strings_json() -> None:
    assert _load(ROOT / "strings.json") == _load(ROOT / "translations" / "en.json")


def test_da_json_has_no_keys_missing_from_strings() -> None:
    strings = _keys(_load(ROOT / "strings.json"))
    da = _keys(_load(ROOT / "translations" / "da.json"))
    assert da - strings == set()


def test_no_info_placeholders_left_in_strings() -> None:
    assert "{info}" not in (ROOT / "strings.json").read_text(encoding="utf-8")


def test_translation_keys_used_in_code_exist() -> None:
    used: set[str] = set()
    for path in ROOT.glob("*.py"):
        used |= set(re.findall(r'translation_key="([a-z_]+)"', path.read_text(encoding="utf-8")))
    selectors = _load(ROOT / "strings.json")["selector"]
    assert used <= set(selectors)


def test_frontend_keys_exist() -> None:
    js = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "frontend").rglob("*.js"))
    used = set(re.findall(r'_tr\("([a-z_0-9]+)"', js))
    frontend = _load(ROOT / "strings.json")["frontend"]
    assert used <= set(frontend), sorted(used - set(frontend))
