# VERSION: 4.5.14
"""Offline evaluation set for the AI polish of House Voice speech (eval/house_voice_polish_cases.json).

These tests check the gate, not a model. A live run against a real AI entity is a separate step.
Only spoken sentences are in the set. The "Se panelet for detaljer." sentence belongs to the sensor text
(hv_text) and is never spoken, so it is not part of the set.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from custom_components.indeklima.ai_polish import _accepted
from custom_components.indeklima.house_voice import HV_MAX_TEXT_LENGTH, _text_problems

CASES = json.loads((Path(__file__).parent / "eval" / "house_voice_polish_cases.json").read_text(encoding="utf-8"))
NORMAL = CASES
WITH_NUMBERS = [c for c in NORMAL if re.search(r"\d", c["text"])]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_original_text_passes_the_contract_rules(case):
    assert _text_problems(case["text"]) == []


@pytest.mark.parametrize("case", NORMAL, ids=lambda c: c["id"])
def test_rewrite_that_keeps_the_words_is_accepted(case):
    rewrite = "Kort fortalt: " + case["text"]
    assert _accepted(rewrite, case["text"], HV_MAX_TEXT_LENGTH, _text_problems) == rewrite


@pytest.mark.parametrize("case", WITH_NUMBERS, ids=lambda c: c["id"])
def test_rewrite_that_drops_a_number_is_rejected(case):
    stripped = re.sub(r"\d[\d.,]*", "", case["text"]).replace("  ", " ").strip()
    assert _accepted(stripped, case["text"], HV_MAX_TEXT_LENGTH, _text_problems) is None


@pytest.mark.parametrize("case", NORMAL, ids=lambda c: c["id"])
def test_rewrite_with_an_emoji_is_rejected(case):
    assert _accepted(case["text"] + " 🙂", case["text"], HV_MAX_TEXT_LENGTH, _text_problems) is None


def test_case_set_has_twenty_cases_with_room_names():
    assert len(CASES) == 20
    assert all(isinstance(c["keep"], list) for c in CASES)
