# VERSION: 4.5.11
"""Regression tests for the 4.5.11 fixes: quiet hours, room ID collisions and LED alarm state."""
from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.indeklima.base import CoordinatorBase
from custom_components.indeklima.const import (
    CONF_DEHUMIDIFIER,
    CONF_DEHUMIDIFIER_LED,
    DEHUM_MODE_MANUAL,
    DEHUM_MODE_OFF,
    room_id_taken,
)
from custom_components.indeklima.control import CoordinatorControl


def _quiet(start: int, end: int, hour: int) -> bool:
    fake = SimpleNamespace(_get_quiet_hours=lambda room: (start, end))
    now = datetime(2027, 1, 1, hour, 0, tzinfo=timezone.utc)
    with patch("custom_components.indeklima.base.dt_util.now", return_value=now):
        return CoordinatorBase._is_quiet_hours(fake, {})


@pytest.mark.parametrize(
    ("start", "end", "hour", "expected"),
    [
        (22, 7, 23, True),   # crosses midnight, evening
        (22, 7, 3, True),    # crosses midnight, night
        (22, 7, 7, False),   # end hour is not quiet
        (22, 7, 12, False),
        (9, 17, 10, True),   # daytime window
        (9, 17, 17, False),  # end hour is not quiet
        (9, 17, 8, False),
        (5, 5, 5, False),    # equal start and end means no quiet hours
        (5, 5, 12, False),
    ],
)
def test_quiet_hours_windows(start, end, hour, expected):
    assert _quiet(start, end, hour) is expected


def test_room_id_taken_by_stored_id_and_by_name():
    rooms = [{"name": "Køkken", "room_id": "koekken"}, {"name": "Stue"}]
    assert room_id_taken(rooms, "koekken") is True
    assert room_id_taken(rooms, "stue") is True
    assert room_id_taken(rooms, "bad") is False
    assert room_id_taken([], "stue") is False


def _control_coord(hass: MagicMock) -> CoordinatorControl:
    coord = CoordinatorControl.__new__(CoordinatorControl)
    coord.hass = hass
    coord._dehumidifier_state = {}
    coord._led_blink_unsubs = {}
    return coord


@pytest.mark.asyncio
async def test_dehumidifier_start_and_stop_keep_led_alarm_state():
    hass = MagicMock()
    hass.services.async_call = AsyncMock()
    hass.states.get = MagicMock(return_value=None)
    hass.async_create_task = MagicMock()
    coord = _control_coord(hass)
    blink_unsub = MagicMock()
    coord._led_blink_unsubs["Bad"] = blink_unsub
    coord._dehumidifier_state["Bad"] = {
        "mode": DEHUM_MODE_OFF,
        "unsub_timer": None,
        "led_alarm_active": True,
        "recovery_count": 0,
        "led_color": "red",
    }
    room = {"name": "Bad", CONF_DEHUMIDIFIER: "switch.affugter", CONF_DEHUMIDIFIER_LED: "light.led"}

    with patch("custom_components.indeklima.control.async_call_later", return_value=MagicMock()):
        await coord._async_start_dehumidifier(room, DEHUM_MODE_MANUAL)
        state = coord._dehumidifier_state["Bad"]
        assert state["led_alarm_active"] is True
        assert state["mode"] == DEHUM_MODE_MANUAL
        assert state["unsub_timer"] is not None

        await coord._async_stop_dehumidifier(room)
        state = coord._dehumidifier_state["Bad"]
        assert state["led_alarm_active"] is True
        assert state["recovery_count"] == 0
        assert state["led_color"] == "red"
        assert state["mode"] == DEHUM_MODE_OFF

    # The blink timer belongs to the alarm and is not touched by a start or stop
    assert coord._led_blink_unsubs["Bad"] is blink_unsub
    blink_unsub.assert_not_called()
