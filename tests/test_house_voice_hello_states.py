# VERSION: 4.5.15
"""House Voice hello on state changes (plan B6, contract sections 8.3 and 8.5)."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.exceptions import HomeAssistantError
from custom_components.indeklima.house_voice_hello import HouseVoiceHello

LATER = "custom_components.indeklima.house_voice_hello.async_call_later"


def _hass(state_value: str = "ready", interval: int = 600, has_service: bool = True):
    hass = MagicMock()
    attrs = {"supported_contracts": [1], "interval": interval}
    hass.states.get = MagicMock(return_value=SimpleNamespace(state=state_value, attributes=attrs))
    hass.services.has_service = MagicMock(return_value=has_service)
    hass.services.async_call = AsyncMock(return_value={"accepted": True})
    hass.async_create_task = MagicMock()
    return hass


def _state_event(state_value: str):
    return SimpleNamespace(data={"new_state": SimpleNamespace(state=state_value)})


@patch(LATER)
async def test_accepted_hello_registers_and_schedules_the_next_one(later):
    hass = _hass()
    hello = HouseVoiceHello(hass, "Indeklima")
    await hello.async_hello()
    assert hello.registered is True
    later.assert_called_once()
    assert later.call_args.args[1] == 600


async def test_invalid_sensor_at_start_sends_no_hello():
    hass = _hass("unavailable")
    hello = HouseVoiceHello(hass, "Indeklima")
    await hello.async_hello()
    hass.services.async_call.assert_not_called()
    assert hello.registered is False


def test_sensor_becoming_ready_starts_a_hello():
    hass = _hass()
    hello = HouseVoiceHello(hass, "Indeklima")
    hello._on_state_changed(_state_event("ready"))
    hass.async_create_task.assert_called_once()
    hass.async_create_task.call_args.args[0].close()


def test_sensor_becoming_unavailable_stops_the_timer_and_unregisters():
    hass = _hass()
    hello = HouseVoiceHello(hass, "Indeklima")
    hello.registered = True
    timer = MagicMock()
    hello._unsub_timer = timer
    hello._on_state_changed(_state_event("unavailable"))
    assert hello.registered is False
    timer.assert_called_once()
    hass.async_create_task.assert_not_called()


def test_a_state_change_while_registered_sends_no_hello():
    hass = _hass()
    hello = HouseVoiceHello(hass, "Indeklima")
    hello.registered = True
    hello._on_state_changed(_state_event("quiet_hours"))
    hass.async_create_task.assert_not_called()
    assert hello.registered is True


@patch(LATER)
async def test_refused_hello_is_not_registered_and_is_tried_at_the_next_interval(later):
    hass = _hass()
    hass.services.async_call = AsyncMock(return_value={"accepted": False})
    hello = HouseVoiceHello(hass, "Indeklima")
    await hello.async_hello()
    assert hello.registered is False
    later.assert_called_once()
    assert later.call_args.args[1] == 600


@patch(LATER)
async def test_failed_hello_stops_the_timer_and_does_not_register(later):
    hass = _hass()
    hass.services.async_call = AsyncMock(side_effect=HomeAssistantError("boom"))
    hello = HouseVoiceHello(hass, "Indeklima")
    await hello.async_hello()
    assert hello.registered is False
    later.assert_not_called()
