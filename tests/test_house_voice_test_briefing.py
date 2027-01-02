# VERSION: 4.5.15
"""House Voice test briefing (plan B7): one fixed packet to one speaker, no effect on real briefings."""
from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from custom_components.indeklima.const import CONF_HV_FALLBACK_SPEAKER
from custom_components.indeklima.house_voice_verdicts import load_hv_texts
from custom_components.indeklima.house_voice import (
    HV_STATE_ENTITY,
    HvStatus,
    async_send_test_briefing,
)

NOW = datetime(2026, 12, 1, 12, 0, 0)
SPEAKERS = [
    {"entity_id": "media_player.kitchen", "area": "Kitchen", "online": True},
    {"entity_id": "media_player.stue", "area": "Stue", "online": True},
    {"entity_id": "media_player.bad", "area": "Bad", "online": False},
]


def _hass(speakers=SPEAKERS, language="da", response=None):
    hass = MagicMock()
    hass.config.language = language
    state = SimpleNamespace(state="ready", attributes={"speakers": speakers})
    hass.states.get = MagicMock(side_effect=lambda entity_id: state if entity_id == HV_STATE_ENTITY else None)
    hass.services.has_service = MagicMock(return_value=True)
    hass.services.async_call = AsyncMock(return_value=response if response is not None else {"result": "spoken"})
    return hass


def _coordinator(fallback=None, registered=True, texts=None):
    options = {CONF_HV_FALLBACK_SPEAKER: fallback} if fallback else {}
    hv_texts = texts if texts is not None else load_hv_texts("en")
    return SimpleNamespace(
        hv_texts=hv_texts,
        hv_hello=SimpleNamespace(registered=registered),
        entry=SimpleNamespace(options=options),
    )


async def test_nothing_is_sent_when_not_connected():
    hass = _hass()
    result = await async_send_test_briefing(hass, _coordinator(registered=False), HvStatus(), NOW)
    hass.services.async_call.assert_not_called()
    assert "not connected" in result


async def test_nothing_is_sent_when_no_speaker_is_online():
    hass = _hass(speakers=[{"entity_id": "media_player.bad", "online": False}])
    result = await async_send_test_briefing(hass, _coordinator(), HvStatus(), NOW)
    hass.services.async_call.assert_not_called()
    assert "no online speaker" in result


async def test_the_fallback_speaker_is_used_when_online():
    hass = _hass()
    await async_send_test_briefing(hass, _coordinator(fallback="media_player.stue"), HvStatus(), NOW)
    payload = hass.services.async_call.call_args.args[2]
    assert payload["speakers"] == ["media_player.stue"]


async def test_the_first_online_speaker_is_used_when_the_fallback_is_offline():
    hass = _hass()
    await async_send_test_briefing(hass, _coordinator(fallback="media_player.bad"), HvStatus(), NOW)
    payload = hass.services.async_call.call_args.args[2]
    assert payload["speakers"] == ["media_player.kitchen"]


async def test_one_warn_item_with_the_danish_text():
    hass = _hass(language="da")
    await async_send_test_briefing(hass, _coordinator(texts=load_hv_texts("da")), HvStatus(), NOW)
    payload = hass.services.async_call.call_args.args[2]
    items = payload["packet"]["items"]
    assert len(items) == 1
    assert items[0]["status"] == "warn"
    assert items[0]["text"] == "Dette er en testbriefing fra Indeklima."
    assert payload["packet"]["lang"] == "da"


async def test_a_language_without_text_falls_back_to_english():
    hass = _hass(language="fr")
    await async_send_test_briefing(hass, _coordinator(), HvStatus(), NOW)
    payload = hass.services.async_call.call_args.args[2]
    assert payload["packet"]["items"][0]["text"] == "This is a test briefing from Indeklima."


async def test_the_result_is_recorded_in_the_status():
    hass = _hass(response={"result": "spoken"})
    status = HvStatus()
    result = await async_send_test_briefing(hass, _coordinator(), status, NOW)
    assert status.results == {"spoken": 1}
    assert result == "spoken"


async def test_a_rejection_is_recorded_and_returned():
    hass = _hass(response={"result": "rejected", "error": "unknown_speaker"})
    status = HvStatus()
    result = await async_send_test_briefing(hass, _coordinator(), status, NOW)
    assert status.results == {"rejected": 1}
    assert result == "rejected"
