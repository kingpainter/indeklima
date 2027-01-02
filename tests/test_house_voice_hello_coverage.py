# VERSION: 4.5.11
"""Coverage tests for house_voice_hello.py: stop, interval handling, the timer
callback, contract refusal, a missing register service and failed hellos."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.exceptions import HomeAssistantError
from custom_components.indeklima.house_voice_hello import (
    HV_DEFAULT_INTERVAL,
    HV_MAX_INTERVAL,
    HV_MIN_INTERVAL,
    HV_STATE_ENTITY,
    HouseVoiceHello,
)

LATER = "custom_components.indeklima.house_voice_hello.async_call_later"


def _state(value: str, **attributes) -> MagicMock:
    state = MagicMock()
    state.state = value
    state.attributes = attributes
    return state


def _hass(state: MagicMock | None, response=None) -> MagicMock:
    hass = MagicMock()
    hass.states.get = MagicMock(return_value=state)
    hass.services.has_service = MagicMock(return_value=True)
    hass.services.async_call = AsyncMock(return_value=response)
    hass.async_create_task = MagicMock()
    return hass


def _ready(**extra) -> MagicMock:
    return _state("ready", supported_contracts=[1], **extra)


def _hello(hass: MagicMock) -> HouseVoiceHello:
    return HouseVoiceHello(hass, "Indeklima")


# ── Stop and unregister ──────────────────────────────────────────────────────


def test_async_stop_cancels_timer_and_listener_and_clears_registration():
    hello = _hello(_hass(_ready()))
    hello.registered = True
    timer = MagicMock()
    listener = MagicMock()
    hello._unsub_timer = timer
    hello._unsub_state = listener

    hello.async_stop()

    timer.assert_called_once()
    listener.assert_called_once()
    assert hello._unsub_timer is None
    assert hello._unsub_state is None
    assert hello._stopped is True
    assert hello.registered is False


def test_mark_unregistered_clears_registration():
    hello = _hello(_hass(_ready()))
    hello.registered = True
    hello.mark_unregistered()
    assert hello.registered is False


async def test_stopped_hello_does_nothing():
    hass = _hass(_ready(), response={"accepted": True})
    hello = _hello(hass)
    hello._stopped = True

    await hello.async_hello()

    hass.services.async_call.assert_not_awaited()
    assert hello.registered is False


# ── Interval ─────────────────────────────────────────────────────────────────


def test_interval_default_when_sensor_missing():
    assert _hello(_hass(None)).interval() == HV_DEFAULT_INTERVAL


def test_interval_default_when_attribute_missing():
    assert _hello(_hass(_state("ready"))).interval() == HV_DEFAULT_INTERVAL


def test_interval_default_when_attribute_is_not_a_number():
    assert _hello(_hass(_ready(interval="abc"))).interval() == HV_DEFAULT_INTERVAL


def test_interval_is_read_and_clamped_to_allowed_range():
    assert _hello(_hass(_ready(interval="120"))).interval() == 120
    assert _hello(_hass(_ready(interval=5))).interval() == HV_MIN_INTERVAL
    assert _hello(_hass(_ready(interval=99999))).interval() == HV_MAX_INTERVAL


# ── Sensor validity ──────────────────────────────────────────────────────────


def test_sensor_valid_only_for_states_from_section_6_1():
    assert _hello(_hass(None))._sensor_valid() is False
    assert _hello(_hass(_state("unknown")))._sensor_valid() is False
    assert _hello(_hass(_state("ready")))._sensor_valid() is True
    assert _hello(_hass(_state("away")))._sensor_valid() is True


# ── Timer callback ───────────────────────────────────────────────────────────


def test_timer_callback_schedules_a_new_hello():
    hass = _hass(_ready())
    hello = _hello(hass)
    hello._unsub_timer = MagicMock()

    hello._on_timer(MagicMock())

    assert hello._unsub_timer is None
    hass.async_create_task.assert_called_once()
    coro = hass.async_create_task.call_args[0][0]
    coro.close()


# ── Hello outcomes ───────────────────────────────────────────────────────────


async def test_accepted_hello_registers_and_schedules_next_one():
    hass = _hass(_ready(interval=300), response={"accepted": True})
    hello = _hello(hass)

    with patch(LATER, return_value=MagicMock()) as later:
        await hello.async_hello()

    assert hello.registered is True
    assert later.call_args.args[1] == 300


async def test_refused_hello_retries_after_interval():
    hass = _hass(_ready(interval=300), response={"accepted": False})
    hello = _hello(hass)

    with patch(LATER, return_value=MagicMock()) as later:
        await hello.async_hello()

    assert hello.registered is False
    assert later.call_args.args[1] == 300


async def test_contract_not_supported_marks_unregistered_and_logs_once():
    hass = _hass(_state("ready", supported_contracts=[2]))
    hello = _hello(hass)
    hello.registered = True

    await hello.async_hello()

    assert hello.registered is False
    assert hello._contract_refused is True
    hass.services.async_call.assert_not_awaited()


async def test_missing_register_service_marks_unregistered():
    hass = _hass(_ready())
    hass.services.has_service = MagicMock(return_value=False)
    hello = _hello(hass)
    hello.registered = True

    await hello.async_hello()

    assert hello.registered is False
    hass.services.async_call.assert_not_awaited()


async def test_failed_hello_is_logged_and_does_not_raise():
    hass = _hass(_ready())
    hass.services.async_call = AsyncMock(side_effect=HomeAssistantError("boom"))
    hello = _hello(hass)
    hello.registered = True

    await hello.async_hello()

    assert hello.registered is False


async def test_missing_sensor_marks_unregistered_and_logs_waiting_once():
    hass = _hass(None)
    hello = _hello(hass)
    hello.registered = True

    await hello.async_hello()
    assert hello.registered is False
    assert hello._waiting_logged is True

    await hello.async_hello()
    assert hello._waiting_logged is True
    hass.services.async_call.assert_not_awaited()


async def test_start_watches_sensor_and_says_hello_when_ready():
    hass = _hass(_ready(), response={"accepted": True})
    hello = _hello(hass)

    with patch(
        "custom_components.indeklima.house_voice_hello.async_track_state_change_event",
        return_value=MagicMock(),
    ) as track, patch(LATER, return_value=MagicMock()):
        await hello.async_start()

    assert track.call_args.args[1] == [HV_STATE_ENTITY]
    assert hello.registered is True
