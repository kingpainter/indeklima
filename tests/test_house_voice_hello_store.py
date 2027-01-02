# VERSION: 4.5.10
"""Contract 8.3 step 4: an accepted hello stores the timestamp and rules from the answer."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from custom_components.indeklima.house_voice_hello import HouseVoiceHello

LATER = "custom_components.indeklima.house_voice_hello.async_call_later"


def _hass(answer):
    hass = MagicMock()
    attrs = {"supported_contracts": [1], "interval": 600}
    hass.states.get = MagicMock(return_value=SimpleNamespace(state="ready", attributes=attrs))
    hass.services.has_service = MagicMock(return_value=True)
    hass.services.async_call = AsyncMock(return_value=answer)
    hass.async_create_task = MagicMock()
    return hass


@patch(LATER)
async def test_accepted_hello_stores_timestamp_and_rules(later):
    rules = {"quiet_hours": {"start": "22:00", "end": "07:00"}}
    hello = HouseVoiceHello(
        _hass({"accepted": True, "timestamp": "2026-12-08T15:30:00+01:00", "rules": rules}),
        "Indeklima",
    )
    await hello.async_hello()
    assert hello.answer_timestamp == "2026-12-08T15:30:00+01:00"
    assert hello.answer_rules == rules


@patch(LATER)
async def test_rejected_hello_stores_nothing(later):
    hello = HouseVoiceHello(_hass({"accepted": False}), "Indeklima")
    await hello.async_hello()
    assert hello.answer_timestamp is None
    assert hello.answer_rules is None
