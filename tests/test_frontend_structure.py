# VERSION: 4.5.14
"""Checks that the lazy card loader and the card modules point at files that exist."""
from __future__ import annotations

import re
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1] / "custom_components" / "indeklima" / "frontend"
CARDS = FRONTEND / "cards"


def test_loader_references_existing_card_modules():
    loader = (FRONTEND / "indeklima-cards.js").read_text(encoding="utf-8")
    files = re.findall(r'file:\s*"([^"]+\.js)"', loader)
    assert len(files) == 4, files
    for name in files:
        assert (CARDS / name).is_file(), name


def test_card_modules_import_existing_shared_files():
    modules = sorted(CARDS.glob("*.js"))
    assert modules, "no card modules found"
    for path in modules:
        text = path.read_text(encoding="utf-8")
        for rel in re.findall(r'from "(\./[^"]+\.js)"', text):
            assert (path.parent / rel).is_file(), f"{path.name} imports {rel}"
