# VERSION: 2.22.2
"""House Voice speaker choice: which speaker a briefing goes to (contract v2.1, section 3.4)."""
from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock

from custom_components.indeklima.const import (
    CONF_HV_FALLBACK_SPEAKER,
    CONF_ROOM_PIR,
    CONF_ROOM_SPEAKER,
    STATUS_CRITICAL,
    STATUS_GOOD,
)
from custom_components.indeklima.house_voice import _speakers_for_briefing
from custom_components.indeklima.house_voice_hello import HV_STATE_ENTITY

NOW = datetime(2026, 12, 1, 12, 0, 0)
SPEAKERS = [
    {"entity_id": "media_player.kitchen", "area": "Kitchen", "online": True},
    {"entity_id": "media_player.stue", "area": "Stue", "online": True},
    {"entity_id": "media_player.stue_2", "area": "Stue", "online": True},
    {"entity_id": "media_player.bad", "area": "Bad", "online": False},
]


def _hass(extra: dict | None = None):
    states = {HV_STATE_ENTITY: SimpleNamespace(state="ready", attributes={"speakers": SPEAKERS}, last_changed=NOW)}
    states.update(extra or {})
    hass = MagicMock()
    hass.states.get = MagicMock(side_effect=lambda entity_id: states.get(entity_id))
    return hass


def _coord(rooms: list[dict], problems: dict[str, float] | None = None, fallback: str | None = None):
    problems = problems or {}
    rooms_data = {
        room["name"]: {
            "status": STATUS_CRITICAL if room["name"] in problems else STATUS_GOOD,
            "severity": problems.get(room["name"], 0.0),
        }
        for room in rooms
    }
    options = {CONF_HV_FALLBACK_SPEAKER: fallback} if fallback else {}
    return SimpleNamespace(data={"rooms": rooms_data}, rooms=rooms, entry=SimpleNamespace(options=options))


def test_room_speaker_is_matched_by_area_name():
    hass = _hass()
    coord = _coord([{"name": "Kitchen"}], {"Kitchen": 70.0}, fallback="media_player.stue")
    assert _speakers_for_briefing(hass, coord, NOW, coord.rooms[0]["name"]) == ["media_player.kitchen"]


def test_override_speaker_wins_over_area_match_when_online():
    hass = _hass()
    room = {"name": "Kitchen", CONF_ROOM_SPEAKER: "media_player.stue"}
    coord = _coord([room], {"Kitchen": 70.0})
    assert _speakers_for_briefing(hass, coord, NOW, coord.rooms[0]["name"]) == ["media_player.stue"]


def test_offline_override_falls_back_to_area_match():
    hass = _hass()
    room = {"name": "Kitchen", CONF_ROOM_SPEAKER: "media_player.bad"}
    coord = _coord([room], {"Kitchen": 70.0})
    assert _speakers_for_briefing(hass, coord, NOW, coord.rooms[0]["name"]) == ["media_player.kitchen"]


def test_ambiguous_area_uses_no_speaker_and_no_fallback():
    # Two speakers in the room's area: no guess, and the hub fallback is not used (decision 19).
    hass = _hass()
    coord = _coord([{"name": "Stue"}], {"Stue": 70.0}, fallback="media_player.kitchen")
    assert _speakers_for_briefing(hass, coord, NOW, coord.rooms[0]["name"]) == []


def test_empty_when_no_room_speaker_and_no_online_fallback():
    hass = _hass()
    coord = _coord([{"name": "Stue"}], {"Stue": 70.0}, fallback="media_player.bad")
    assert _speakers_for_briefing(hass, coord, NOW, coord.rooms[0]["name"]) == []


def test_empty_when_house_voice_state_is_missing():
    hass = MagicMock()
    hass.states.get = MagicMock(return_value=None)
    coord = _coord([{"name": "Kitchen"}], {"Kitchen": 70.0}, fallback="media_player.stue")
    assert _speakers_for_briefing(hass, coord, NOW, coord.rooms[0]["name"]) == []


def test_room_with_presence_inside_window_uses_its_speaker():
    pir = "binary_sensor.kitchen_pir"
    hass = _hass({pir: SimpleNamespace(state="off", last_changed=NOW - timedelta(seconds=300))})
    room = {"name": "Kitchen", CONF_ROOM_PIR: pir}
    coord = _coord([room], {"Kitchen": 70.0}, fallback="media_player.stue")
    assert _speakers_for_briefing(hass, coord, NOW, coord.rooms[0]["name"]) == ["media_player.kitchen"]


def test_room_with_presence_outside_window_goes_to_fallback():
    pir = "binary_sensor.kitchen_pir"
    hass = _hass({pir: SimpleNamespace(state="off", last_changed=NOW - timedelta(seconds=700))})
    room = {"name": "Kitchen", CONF_ROOM_PIR: pir}
    coord = _coord([room], {"Kitchen": 70.0}, fallback="media_player.stue")
    assert _speakers_for_briefing(hass, coord, NOW, coord.rooms[0]["name"]) == ["media_player.stue"]


def test_room_with_presence_sensor_on_uses_its_speaker():
    pir = "binary_sensor.kitchen_pir"
    hass = _hass({pir: SimpleNamespace(state="on", last_changed=NOW)})
    room = {"name": "Kitchen", CONF_ROOM_PIR: pir}
    coord = _coord([room], {"Kitchen": 70.0}, fallback="media_player.stue")
    assert _speakers_for_briefing(hass, coord, NOW, coord.rooms[0]["name"]) == ["media_player.kitchen"]


def test_unavailable_presence_sensor_counts_as_occupied():
    pir = "binary_sensor.kitchen_pir"
    hass = _hass({pir: SimpleNamespace(state="unavailable", last_changed=NOW - timedelta(days=1))})
    room = {"name": "Kitchen", CONF_ROOM_PIR: pir}
    coord = _coord([room], {"Kitchen": 70.0}, fallback="media_player.stue")
    assert _speakers_for_briefing(hass, coord, NOW, coord.rooms[0]["name"]) == ["media_player.kitchen"]


def test_house_overview_goes_to_the_fallback_speaker():
    # G1: the house packet has no room text, so it goes to the fallback, never to a room's speaker.
    hass = _hass()
    rooms = [{"name": "Kitchen"}, {"name": "Stue"}]
    coord = _coord(rooms, {"Kitchen": 40.0, "Stue": 80.0}, fallback="media_player.kitchen")
    assert _speakers_for_briefing(hass, coord, NOW, None) == ["media_player.kitchen"]


def test_room_briefing_goes_to_its_own_speaker_not_the_worst_room():
    # G1: each room's alarm goes to that room's speaker, whatever the other rooms look like.
    hass = _hass()
    rooms = [{"name": "Kitchen"}, {"name": "Stue"}]
    coord = _coord(rooms, {"Kitchen": 40.0, "Stue": 80.0}, fallback="media_player.kitchen")
    assert _speakers_for_briefing(hass, coord, NOW, "Kitchen") == ["media_player.kitchen"]
    # Stue has two speakers: nothing is guessed, and the fallback is not used
    assert _speakers_for_briefing(hass, coord, NOW, "Stue") == []
