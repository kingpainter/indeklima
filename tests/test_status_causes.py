# VERSION: 4.5.0
"""Tests for the causes attribute on the room status text sensors."""
from __future__ import annotations

from types import SimpleNamespace

from custom_components.indeklima import speech
from custom_components.indeklima.sensor import IndeklimaSpeechSensor


def _sensor(room_name: str | None, rooms: dict) -> IndeklimaSpeechSensor:
    sensor = IndeklimaSpeechSensor.__new__(IndeklimaSpeechSensor)
    sensor._room_name = room_name
    sensor.coordinator = SimpleNamespace(
        data={"rooms": rooms},
        hv_texts={},
        rooms=[{"name": "Soveværelset"}],
    )
    return sensor


def test_room_lists_its_causes(monkeypatch):
    monkeypatch.setattr(speech, "_room_causes", lambda coordinator, room, room_data, texts: ["fugtigheden er 72 %"])
    sensor = _sensor("Soveværelset", {"Soveværelset": {"status": "warning"}})
    assert sensor.extra_state_attributes == {"causes": ["fugtigheden er 72 %"]}


def test_room_without_data_has_no_causes():
    sensor = _sensor("Soveværelset", {})
    assert sensor.extra_state_attributes == {"causes": []}


def test_house_sensor_has_no_attributes():
    sensor = _sensor(None, {})
    assert sensor.extra_state_attributes is None
