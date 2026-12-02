"""House Voice send path: async_send_briefing branches that the contract checks and push result handling."""
from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from custom_components.indeklima.const import CONF_HV_FALLBACK_SPEAKER, STATUS_GOOD
from custom_components.indeklima.house_voice import (
    HV_ALARM,
    HvItem,
    HvMemory,
    HvStatus,
    HouseSignal,
    async_send_briefing,
)

NOW = datetime(2026, 12, 1, 12, 0, 0)
MOD = "custom_components.indeklima.house_voice"
VALID = [HvItem(HV_ALARM, "Stuen er kritisk.")]


def _hass(has_service=True, response=None, side_effect=None):
    hass = MagicMock()
    hass.config.language = "da"
    hass.services.has_service.return_value = has_service
    hass.services.async_call = AsyncMock(return_value=response, side_effect=side_effect)
    # The sensor is read for its state and its speakers (contract v2.1, sections 6.1 and 3.4)
    hass.states.get = MagicMock(return_value=SimpleNamespace(
        state="ready",
        attributes={"speakers": [{"entity_id": "media_player.stue", "area": "Stuen", "online": True}]},
        last_changed=NOW,
    ))
    return hass


def _coordinator(texts=None):
    return SimpleNamespace(
        hv_texts={"k": "v"} if texts is None else texts,
        hv_hello=SimpleNamespace(registered=True),
        data={"rooms": {}},
        rooms=[],
        entry=SimpleNamespace(options={CONF_HV_FALLBACK_SPEAKER: "media_player.stue"}),
    )


async def _send(hass, items, *, dry_run=False, status=None, coordinator=None):
    status = status or HvStatus()
    with patch(f"{MOD}.build_signals", return_value=([], HouseSignal(level=STATUS_GOOD))), \
         patch(f"{MOD}.decide_items", return_value=items), \
         patch(f"{MOD}.HV_DRY_RUN", dry_run):
        await async_send_briefing(hass, coordinator or _coordinator(), HvMemory(), status, NOW)
    return status


async def test_nothing_is_sent_before_texts_are_loaded():
    hass = _hass()
    await async_send_briefing(hass, _coordinator(texts={}), HvMemory(), HvStatus(), NOW)
    hass.services.async_call.assert_not_called()


async def test_nothing_is_sent_when_nothing_to_say():
    hass = _hass()
    with patch(f"{MOD}.build_signals", return_value=([], HouseSignal(level=STATUS_GOOD))):
        await async_send_briefing(hass, _coordinator(), HvMemory(), HvStatus(), NOW)
    hass.services.async_call.assert_not_called()


async def test_packet_breaking_the_contract_is_logged_and_not_sent():
    hass = _hass()
    status = await _send(hass, [HvItem(HV_ALARM, "<b>markup</b>")])
    hass.services.async_call.assert_not_called()
    assert "breaks the contract" in status.last_error or "markup" in status.last_error


async def test_dry_run_builds_but_does_not_call_service():
    hass = _hass()
    status = await _send(hass, VALID, dry_run=True)
    hass.services.async_call.assert_not_called()
    assert status.last_error is None


async def test_missing_service_is_recorded_and_logged_once():
    hass = _hass(has_service=False)
    status = HvStatus()
    await _send(hass, VALID, status=status)
    await _send(hass, VALID, status=status)
    hass.services.async_call.assert_not_called()
    assert "is not registered" in status.last_error
    assert status.service_missing_logged is True


async def test_successful_push_sends_packet_and_counts_result():
    hass = _hass(response={"result": "spoken"})
    status = await _send(hass, VALID)
    hass.services.async_call.assert_awaited_once()
    args, kwargs = hass.services.async_call.call_args
    assert args[:2] == ("house_voice", "push_briefing")
    assert kwargs["blocking"] is True
    assert kwargs["return_response"] is True
    packet = args[2]["packet"]
    assert packet["lang"] == "da"
    assert args[2]["speakers"] == ["media_player.stue"]
    assert packet["items"] == [{"status": HV_ALARM, "text": "Stuen er kritisk."}]
    assert status.results == {"spoken": 1}


async def test_push_exception_is_recorded_not_raised():
    hass = _hass(side_effect=RuntimeError("house voice down"))
    status = await _send(hass, VALID)
    assert status.last_error == "house voice down"
    assert status.results == {}


async def test_no_push_without_an_answered_hello():
    hass = _hass()
    coordinator = _coordinator()
    coordinator.hv_hello = SimpleNamespace(registered=False)
    await _send(hass, VALID, coordinator=coordinator)
    hass.services.async_call.assert_not_called()


async def test_no_push_while_house_voice_is_away():
    hass = _hass()
    hass.states.get.return_value = SimpleNamespace(state="away", attributes={}, last_changed=NOW)
    await _send(hass, VALID)
    hass.services.async_call.assert_not_called()


class _Hello:
    """Stand-in for HouseVoiceHello: counts the hellos said again."""

    def __init__(self):
        self.registered = True
        self.hellos = 0

    def mark_unregistered(self):
        self.registered = False

    async def async_hello(self):
        self.hellos += 1
        self.registered = True


async def test_not_registered_says_hello_again_and_sends_once_more():
    hass = _hass()
    hass.services.async_call = AsyncMock(side_effect=[
        {"result": "rejected", "error": "not_registered"},
        {"result": "spoken"},
    ])
    coordinator = _coordinator()
    coordinator.hv_hello = _Hello()
    status = await _send(hass, VALID, coordinator=coordinator)
    assert hass.services.async_call.await_count == 2
    assert coordinator.hv_hello.hellos == 1
    assert status.results == {"spoken": 1}


async def test_second_not_registered_is_recorded_and_not_retried_again():
    hass = _hass()
    hass.services.async_call = AsyncMock(side_effect=[
        {"result": "rejected", "error": "not_registered"},
        {"result": "rejected", "error": "not_registered"},
    ])
    coordinator = _coordinator()
    coordinator.hv_hello = _Hello()
    status = await _send(hass, VALID, coordinator=coordinator)
    assert hass.services.async_call.await_count == 2
    assert status.results == {"rejected": 1}
