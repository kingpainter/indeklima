# VERSION: 2.22.1
"""Plain-language status sentences (status_text sensors).

The sentences are built by pure functions, so they are tested with a small
text table instead of a Home Assistant instance. The key test checks that the
house_voice phrases are the same in strings.json, en.json and da.json.
"""
from __future__ import annotations

import json
from pathlib import Path

from custom_components.indeklima.const import STATUS_CRITICAL, STATUS_GOOD, STATUS_WARNING
from custom_components.indeklima.sensor import (
    HV_OK,
    HV_UNKNOWN,
    speech_house_answer,
    speech_room_answer,
)

TEXTS = {
    "answer_ok": "Everything is ok in {room}.",
    "answer_missing": "There is missing data for {room}.",
    "answer_room_warning": "{room} has {causes}.",
    "answer_room_critical": "{room} is in critical condition, because there is {causes}.",
    "answer_room_critical_plain": "{room} is in critical condition.",
    "cause_generic": "elevated values",
    "answer_issue": "{room} has {cause}",
    "answer_house_ok": "The indoor climate in the house is good.",
    "answer_house_missing": "There is missing data for some rooms.",
    "answer_house_warning": "The indoor climate in the house needs attention: {issues}.",
    "answer_house_critical": "The indoor climate in the house is poor: {issues}.",
    "answer_house_warning_plain": "The indoor climate in the house needs attention.",
    "answer_house_critical_plain": "The indoor climate in the house is poor.",
    "and": "and",
    "and_more": "{count} more",
}


def test_room_ok_when_good_and_all_known() -> None:
    assert speech_room_answer("Stue", STATUS_GOOD, HV_OK, [], TEXTS) == "Everything is ok in Stue."


def test_room_missing_when_good_but_a_sensor_is_unknown() -> None:
    assert (
        speech_room_answer("Stue", STATUS_GOOD, HV_UNKNOWN, [], TEXTS)
        == "There is missing data for Stue."
    )


def test_room_warning_names_the_cause() -> None:
    assert (
        speech_room_answer("Stue", STATUS_WARNING, HV_OK, ["too much CO2"], TEXTS)
        == "Stue has too much CO2."
    )


def test_room_warning_without_cause_uses_generic_phrase() -> None:
    assert speech_room_answer("Stue", STATUS_WARNING, HV_OK, [], TEXTS) == "Stue has elevated values."


def test_room_critical_names_the_cause() -> None:
    assert (
        speech_room_answer("Stue", STATUS_CRITICAL, HV_OK, ["too much CO2"], TEXTS)
        == "Stue is in critical condition, because there is too much CO2."
    )


def test_room_critical_without_cause_is_plain() -> None:
    assert (
        speech_room_answer("Stue", STATUS_CRITICAL, HV_OK, [], TEXTS)
        == "Stue is in critical condition."
    )


def test_room_names_at_most_two_causes() -> None:
    causes = ["too much CO2", "too much VOC", "too much formaldehyde"]
    assert (
        speech_room_answer("Stue", STATUS_WARNING, HV_OK, causes, TEXTS)
        == "Stue has too much CO2 and too much VOC and 1 more."
    )


def test_house_good_and_all_known() -> None:
    assert speech_house_answer(STATUS_GOOD, [], False, TEXTS) == "The indoor climate in the house is good."


def test_house_good_but_some_data_missing() -> None:
    assert speech_house_answer(STATUS_GOOD, [], True, TEXTS) == "There is missing data for some rooms."


def test_house_warning_names_rooms_and_causes() -> None:
    issues = [("Stue", "too much CO2"), ("Kitchen", "too much VOC")]
    assert (
        speech_house_answer(STATUS_WARNING, issues, False, TEXTS)
        == "The indoor climate in the house needs attention: "
        "Stue has too much CO2 and Kitchen has too much VOC."
    )


def test_house_critical_with_more_than_two_issues() -> None:
    issues = [("Stue", "too much CO2"), ("Kitchen", "too much VOC"), ("Bedroom", "a mold risk")]
    assert (
        speech_house_answer(STATUS_CRITICAL, issues, False, TEXTS)
        == "The indoor climate in the house is poor: "
        "Stue has too much CO2 and Kitchen has too much VOC and 1 more."
    )


def test_house_critical_without_issues_is_plain() -> None:
    assert speech_house_answer(STATUS_CRITICAL, [], False, TEXTS) == "The indoor climate in the house is poor."


def test_house_phrases_match_in_all_translation_files() -> None:
    root = Path(__file__).resolve().parents[1] / "custom_components" / "indeklima"
    keys = {}
    for name in ("strings.json", "translations/en.json", "translations/da.json"):
        data = json.loads((root / name).read_text(encoding="utf-8"))
        keys[name] = set(data["house_voice"])
    assert keys["strings.json"] == keys["translations/en.json"] == keys["translations/da.json"]
    for phrase in ("answer_ok", "answer_missing", "answer_house_ok", "and_more"):
        assert phrase in keys["strings.json"]
