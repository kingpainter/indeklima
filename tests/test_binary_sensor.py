"""Tests for the House Voice connection binary sensor (v2.20.1)."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

from homeassistant.components.binary_sensor import BinarySensorDeviceClass

from custom_components.indeklima.binary_sensor import IndeklimaHouseVoiceConnected
from custom_components.indeklima.const import DOMAIN
from custom_components.indeklima.house_voice_hello import HouseVoiceHello


def _hello() -> HouseVoiceHello:
    return HouseVoiceHello(MagicMock(), "Indeklima")


def _sensor(hello: HouseVoiceHello | None) -> IndeklimaHouseVoiceConnected:
    coordinator = SimpleNamespace(hv_hello=hello)
    entry = SimpleNamespace(entry_id="entry1")
    return IndeklimaHouseVoiceConnected(coordinator, entry)


def test_off_when_hello_object_does_not_exist_yet():
    assert _sensor(None).is_on is False


def test_follows_registered_state():
    hello = _hello()
    sensor = _sensor(hello)
    assert sensor.is_on is False
    hello.registered = True
    assert sensor.is_on is True
    hello.registered = False
    assert sensor.is_on is False


def test_is_connectivity_on_the_hub_device():
    sensor = _sensor(_hello())
    assert IndeklimaHouseVoiceConnected._attr_device_class == BinarySensorDeviceClass.CONNECTIVITY
    assert sensor._attr_unique_id == "entry1_hv_connected"
    assert sensor._attr_device_info["identifiers"] == {(DOMAIN, "entry1_hub")}


async def test_state_is_written_when_hello_changes_and_listener_is_removed():
    hello = _hello()
    sensor = _sensor(hello)
    sensor.async_write_ha_state = MagicMock()
    sensor.async_on_remove = MagicMock()

    await sensor.async_added_to_hass()
    hello.registered = True
    assert sensor.async_write_ha_state.call_count == 1
    hello.registered = False
    assert sensor.async_write_ha_state.call_count == 2

    # Removing the entity takes its listener away, so no more writes
    remove_listener = sensor.async_on_remove.call_args[0][0]
    remove_listener()
    hello.registered = True
    assert sensor.async_write_ha_state.call_count == 2


def test_setting_the_same_state_does_not_notify():
    hello = _hello()
    calls = []
    hello.add_listener(lambda: calls.append(1))
    hello.registered = False
    assert calls == []
    hello.registered = True
    hello.registered = True
    assert calls == [1]
