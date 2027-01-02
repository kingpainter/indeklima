# VERSION: 4.5.13
"""House Voice cooldown setting (plan B8): read from entry.options, kept between 15 min and 12 h."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from custom_components.indeklima.house_voice import (
    HouseSignal,
    HvMemory,
    RoomSignal,
    decide_briefing,
    hv_cooldown_seconds,
    interpret_response,
)

NOW = datetime(2026, 12, 1, 12, 0, 0)
NO_HOUSE = HouseSignal("good")


def test_the_default_is_two_hours():
    assert hv_cooldown_seconds({}) == 7200


@pytest.mark.parametrize(
    ("minutes", "seconds"),
    [(30, 1800), (15, 900), (1, 900), (720, 43200), (9999, 43200), ("45", 2700)],
)
def test_the_setting_is_read_and_kept_in_range(minutes, seconds):
    assert hv_cooldown_seconds({"hv_cooldown_minutes": minutes}) == seconds


@pytest.mark.parametrize("raw", ["soon", None])
def test_a_broken_setting_gives_the_default(raw):
    assert hv_cooldown_seconds({"hv_cooldown_minutes": raw}) == 7200


def test_a_short_cooldown_lets_a_changed_room_be_spoken_sooner():
    first = RoomSignal("Køkken", True, "Første tekst.")
    changed = RoomSignal("Køkken", True, "Ny tekst.")
    memory = HvMemory()
    assert decide_briefing([first], NO_HOUSE, memory, NOW, None, 900) is not None
    later = NOW + timedelta(minutes=20)
    assert decide_briefing([changed], NO_HOUSE, memory, later, None, 7200) is None
    assert decide_briefing([changed], NO_HOUSE, memory, later, None, 900) is not None


def test_the_result_wait_uses_the_setting():
    outcome = interpret_response({"result": "dry_run"}, NOW, 1800)
    assert outcome is not None
    assert outcome.wait_until == NOW + timedelta(seconds=1800)
