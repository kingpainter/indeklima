# VERSION: 4.5.15
"""Tests for the remaining House Voice branches in sensor.py (air-quality hub verdict,
house-level unknowns and metric configuration)."""
from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

from custom_components.indeklima.const import (
    AIR_QUALITY_GOOD,
    AIR_QUALITY_POOR,
    AIR_QUALITY_UNHEALTHY,
    CONF_CO2_SENSORS,
    CONF_HUMIDITY_SENSORS,
    CONF_PM2_5_SENSORS,
    STATUS_GOOD,
)
from custom_components.indeklima.sensor import (
    HV_ALARM,
    HV_OK,
    HV_UNKNOWN,
    _global_hv,
    _hub_air_hv,
    _house_issues,
    _metric_cause,
    _room_metrics,
    load_hv_texts,
)


def _coord(rooms: list[dict[str, Any]], data: dict[str, Any] | None) -> MagicMock:
    coord = MagicMock()
    coord.rooms = rooms
    coord.data = data
    coord.co2_max = 1000.0
    coord.voc_max = 3.0
    coord.formaldehyde_max = 0.15
    coord._get_humidity_max = MagicMock(return_value=60.0)
    coord._calculate_air_quality = MagicMock(return_value=AIR_QUALITY_GOOD)
    coord.hv_texts = load_hv_texts("en")
    return coord


def _room(name: str, *keys: str) -> dict[str, Any]:
    return {"name": name, **{key: ["sensor.test"] for key in keys}}


def test_air_cause_names_the_air_quality_level():
    texts = load_hv_texts("en")
    cause = _metric_cause("air", {"air_quality": AIR_QUALITY_POOR}, texts)
    assert cause == texts["cause_air"].format(level=texts["level_poor"])


def test_room_metrics_lists_mold_humidity_and_air_for_configured_sensors():
    coord = _coord([], {})
    room = _room("Stue", CONF_HUMIDITY_SENSORS, CONF_PM2_5_SENSORS)
    room_data = {"humidity": 50.0, "pm2_5": 5.0, "air_quality": AIR_QUALITY_GOOD}
    names = [metric for metric, _ in _room_metrics(coord, room, room_data)]
    assert names == ["mold", "humidity", "air"]


def test_house_verdict_unknown_when_a_room_has_no_verdict():
    rooms = [_room("Stue", CONF_CO2_SENSORS)]
    coord = _coord(rooms, {"rooms": {"Stue": {"status": STATUS_GOOD}}})
    assert _global_hv(coord, coord.hv_texts)["hv_status"] == HV_UNKNOWN


def test_hub_air_skips_rooms_without_pm_sensors_and_is_ok():
    rooms = [_room("Stue", CONF_CO2_SENSORS), _room("Bad", CONF_PM2_5_SENSORS)]
    data = {"rooms": {"Bad": {"pm2_5": 5.0, "air_quality": AIR_QUALITY_GOOD}}, "averages": {}}
    coord = _coord(rooms, data)
    assert _hub_air_hv(coord, coord.hv_texts) == {"hv_status": HV_OK, "hv_text": ""}


def test_hub_air_unknown_for_pm_room_without_data():
    rooms = [_room("Bad", CONF_PM2_5_SENSORS)]
    coord = _coord(rooms, {"rooms": {}, "averages": {}})
    assert _hub_air_hv(coord, coord.hv_texts)["hv_status"] == HV_UNKNOWN


def test_hub_air_pm_average_drives_verdict_when_worse_than_rooms():
    rooms = [_room("Bad", CONF_PM2_5_SENSORS)]
    data = {
        "rooms": {"Bad": {"pm2_5": 5.0, "air_quality": AIR_QUALITY_GOOD}},
        "averages": {"pm2_5": 60.0},
    }
    coord = _coord(rooms, data)
    coord._calculate_air_quality = MagicMock(return_value=AIR_QUALITY_UNHEALTHY)
    result = _hub_air_hv(coord, coord.hv_texts)
    assert result["hv_status"] == HV_ALARM
    assert result["hv_text"] == coord.hv_texts["avg_air"].format(
        level=coord.hv_texts["level_unhealthy"]
    )


def test_house_issues_flags_missing_data_for_unknown_room():
    rooms = [_room("Stue", CONF_CO2_SENSORS)]
    coord = _coord(rooms, {"rooms": {"Stue": {"status": STATUS_GOOD}}})
    issues, has_missing = _house_issues(coord, coord.hv_texts)
    assert issues == []
    assert has_missing is True
