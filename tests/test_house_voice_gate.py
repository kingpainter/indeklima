# VERSION: 4.5.12
"""House Voice state gate (plan B5): quiet hours are silent, away suggests a mobile push."""
from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.indeklima.house_voice import (
    HV_GATE_MOBILE,
    HV_GATE_SILENT,
    HV_GATE_SPEAK,
    HvMemory,
    HvStatus,
    async_send_briefing,
    hv_state_gate,
)

NOW = datetime(2026, 12, 1, 12, 0, 0)


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        ("ready", HV_GATE_SPEAK),
        (None, HV_GATE_SPEAK),
        ("quiet_hours", HV_GATE_SILENT),
        ("away", HV_GATE_MOBILE),
    ],
)
def test_each_state_gives_its_action(state, expected):
    assert hv_state_gate(state) == expected


def _hass(state_value: str):
    hass = MagicMock()
    hass.states.get = MagicMock(return_value=SimpleNamespace(state=state_value, attributes={}))
    hass.services.async_call = AsyncMock()
    return hass


def _coordinator():
    return SimpleNamespace(hv_hello=SimpleNamespace(registered=True), hv_texts={"x": "y"})


async def test_away_sends_nothing_and_suggests_a_mobile_push():
    hass = _hass("away")
    status = HvStatus()
    await async_send_briefing(hass, _coordinator(), HvMemory(), status, NOW)
    hass.services.async_call.assert_not_called()
    assert status.mobile_suggested == "away"


async def test_quiet_hours_sends_nothing_and_suggests_no_mobile_push():
    hass = _hass("quiet_hours")
    status = HvStatus()
    await async_send_briefing(hass, _coordinator(), HvMemory(), status, NOW)
    hass.services.async_call.assert_not_called()
    assert status.mobile_suggested is None


async def test_quiet_hours_clears_an_earlier_mobile_suggestion():
    hass = _hass("quiet_hours")
    status = HvStatus(mobile_suggested="away")
    await async_send_briefing(hass, _coordinator(), HvMemory(), status, NOW)
    assert status.mobile_suggested is None
