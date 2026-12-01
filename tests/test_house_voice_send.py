"""House Voice send path: async_send_briefing branches that the contract checks and push result handling."""
from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from custom_components.indeklima.const import STATUS_GOOD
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
    return hass


def _coordinator(texts=None):
    return SimpleNamespace(hv_texts={"k": "v"} if texts is None else texts)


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
    assert packet["items"] == [{"status": HV_ALARM, "text": "Stuen er kritisk."}]
    assert status.results == {"spoken": 1}


async def test_push_exception_is_recorded_not_raised():
    hass = _hass(side_effect=RuntimeError("house voice down"))
    status = await _send(hass, VALID)
    assert status.last_error == "house voice down"
    assert status.results == {}
