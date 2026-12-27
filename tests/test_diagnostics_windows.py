# VERSION: 2.22.3
"""Diagnostics paths for window/door sensors, which the existing diagnostics tests do not reach."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

from custom_components.indeklima.const import DOMAIN, get_room_id
from custom_components.indeklima.diagnostics import (
    async_get_config_entry_diagnostics,
    async_get_device_diagnostics,
)

ROOM = {
    "name": "Stue",
    "window_sensors": [
        {"entity_id": "binary_sensor.vindue", "is_outdoor": True},
        "binary_sensor.doer",   # legacy plain string -> outdoor, not found in HA
        42,                     # neither dict nor string -> skipped
    ],
}


def _hass():
    hass = MagicMock()
    states = {"binary_sensor.vindue": MagicMock(state="on")}
    hass.states.get.side_effect = lambda entity_id: states.get(entity_id)
    return hass


def _entry():
    return SimpleNamespace(
        entry_id="e1",
        data={"rooms": [ROOM]},
        options={},
        runtime_data=None,
    )


async def test_config_entry_diagnostics_reports_window_sensors():
    result = await async_get_config_entry_diagnostics(_hass(), _entry())

    windows = result["sensor_availability"]["Stue"]["window_sensors"]
    assert len(windows) == 2
    assert windows[0] == {
        "entity_id": "binary_sensor.vindue",
        "is_outdoor": True,
        "available": True,
        "state": "on",
    }
    assert windows[1] == {
        "entity_id": "binary_sensor.doer",
        "is_outdoor": True,
        "available": False,
        "state": "not_found",
    }


async def test_device_diagnostics_reports_room_window_sensors():
    room_id = get_room_id(ROOM)
    device = SimpleNamespace(
        identifiers={(DOMAIN, f"e1_room_{room_id}")},
        sw_version="2.19.1",
    )

    result = await async_get_device_diagnostics(_hass(), _entry(), device)

    assert result["device_type"] == "room"
    assert result["room_name"] == "Stue"
    windows = result["configured_sensors"]["window_sensors"]
    assert len(windows) == 2
    assert windows[0]["entity_id"] == "binary_sensor.vindue"
    assert windows[0]["available"] is True
    assert windows[0]["current_state"] == "on"
    assert windows[1]["entity_id"] == "binary_sensor.doer"
    assert windows[1]["available"] is False
    assert windows[1]["current_state"] == "not_found"
