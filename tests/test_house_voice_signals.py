# VERSION: 2.22.2
"""House Voice build_signals: turns one coordinator cycle into the rooms and the house the decisions use."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

from custom_components.indeklima.const import STATUS_GOOD
from custom_components.indeklima.house_voice import RoomSignal, build_signals

SENSOR = "custom_components.indeklima.sensor"


def _coordinator(data):
    return SimpleNamespace(
        data=data,
        rooms=[{"name": "Stue"}, {"name": "Soveværelse"}],
        hv_texts={},
    )


def test_critical_rooms_get_sentence_and_others_do_not():
    data = {
        "status": "warning",
        "rooms": {"Stue": {"status": "critical"}, "Soveværelse": {"status": "good"}},
    }
    with patch(f"{SENSOR}._room_sentence", return_value="Stuen er kritisk.") as room_sentence, \
         patch(f"{SENSOR}._house_issues", return_value=([("Stue", "co2")], None)), \
         patch(f"{SENSOR}._house_sentence", return_value="Huset er i warning."):
        rooms, house = build_signals(_coordinator(data), {})

    assert rooms == [
        RoomSignal("Stue", True, "Stuen er kritisk."),
        RoomSignal("Soveværelse", False, ""),
    ]
    room_sentence.assert_called_once()  # only the critical room gets a sentence
    assert house.level == "warning"
    assert house.text == "Huset er i warning."
    assert house.issues == frozenset({("Stue", "co2")})


def test_missing_data_defaults_to_good_house_and_no_critical_rooms():
    with patch(f"{SENSOR}._room_sentence") as room_sentence, \
         patch(f"{SENSOR}._house_issues", return_value=([], None)), \
         patch(f"{SENSOR}._house_sentence", return_value=""):
        rooms, house = build_signals(_coordinator(None), {})

    assert [room.critical for room in rooms] == [False, False]
    room_sentence.assert_not_called()
    assert house.level == STATUS_GOOD
    assert house.issues == frozenset()
