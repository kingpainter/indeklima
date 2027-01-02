# VERSION: 4.5.11
"""Tests for the House Voice test briefing button (v2.22.0)."""
from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from homeassistant.const import EntityCategory

from custom_components.indeklima.button import IndeklimaHouseVoiceTestBriefing
from custom_components.indeklima.const import CONF_HV_FALLBACK_SPEAKER, DOMAIN
from custom_components.indeklima.house_voice import HvStatus, async_send_test_briefing
from custom_components.indeklima.house_voice_verdicts import load_hv_texts
from custom_components.indeklima.house_voice_hello import HouseVoiceHello

NOW = datetime(2026, 12, 4, 20, 0)
ONLINE = [
    {"entity_id": "media_player.stue", "area": "Stuen", "online": True},
    {"entity_id": "media_player.kokken", "area": "Køkken", "online": True},
]


def _hass(speakers=ONLINE, language="da"):
    hass = MagicMock()
    hass.config.language = language
    hass.services.has_service.return_value = True
    hass.services.async_call = AsyncMock(return_value={"result": "spoken"})
    sensor = SimpleNamespace(state="ready", attributes={"speakers": speakers}, last_changed=NOW)
    hass.states.get = MagicMock(
        side_effect=lambda entity_id: sensor if entity_id == "sensor.house_voice_state" else None
    )
    return hass


def _coordinator(registered=True, fallback=None, texts=None):
    hello = HouseVoiceHello(MagicMock(), "Indeklima")
    hello.registered = registered
    options = {CONF_HV_FALLBACK_SPEAKER: fallback} if fallback else {}
    hv_texts = texts if texts is not None else load_hv_texts("en")
    return SimpleNamespace(hv_hello=hello, entry=SimpleNamespace(options=options), hv_status=HvStatus(), hv_texts=hv_texts)


def _button(coordinator, hass):
    button = IndeklimaHouseVoiceTestBriefing(coordinator, SimpleNamespace(entry_id="entry1"))
    button.hass = hass
    return button


def test_button_is_on_the_hub_and_is_diagnostic():
    button = _button(_coordinator(), _hass())
    assert button._attr_unique_id == "entry1_hv_test_briefing"
    assert button._attr_device_info["identifiers"] == {(DOMAIN, "entry1_hub")}
    assert button._attr_entity_category == EntityCategory.DIAGNOSTIC


def test_unavailable_until_house_voice_accepts_the_hello():
    coordinator = _coordinator(registered=False)
    button = _button(coordinator, _hass())
    assert button.available is False
    coordinator.hv_hello.registered = True
    assert button.available is True


def test_unavailable_when_there_is_no_hello_object():
    coordinator = SimpleNamespace(hv_hello=None, entry=SimpleNamespace(options={}), hv_status=HvStatus())
    assert _button(coordinator, _hass()).available is False


async def test_test_briefing_goes_to_the_fallback_speaker():
    hass = _hass()
    status = HvStatus()
    outcome = await async_send_test_briefing(
        hass, _coordinator(fallback="media_player.kokken", texts=load_hv_texts("da")), status, NOW
    )
    args = hass.services.async_call.call_args.args
    assert args[:2] == ("house_voice", "push_briefing")
    assert args[2]["speakers"] == ["media_player.kokken"]
    packet = args[2]["packet"]
    assert packet["source"] == "indeklima"
    assert packet["lang"] == "da"
    assert packet["items"] == [{"status": "warn", "text": "Dette er en testbriefing fra Indeklima."}]
    assert outcome == "spoken"
    assert status.results == {"spoken": 1}


async def test_test_briefing_uses_the_first_online_speaker_without_fallback():
    hass = _hass()
    await async_send_test_briefing(hass, _coordinator(), HvStatus(), NOW)
    assert hass.services.async_call.call_args.args[2]["speakers"] == ["media_player.stue"]


async def test_offline_fallback_is_not_used():
    hass = _hass()
    await async_send_test_briefing(hass, _coordinator(fallback="media_player.gone"), HvStatus(), NOW)
    assert hass.services.async_call.call_args.args[2]["speakers"] == ["media_player.stue"]


async def test_test_briefing_is_english_when_home_assistant_is_english():
    hass = _hass(language="en")
    await async_send_test_briefing(hass, _coordinator(), HvStatus(), NOW)
    packet = hass.services.async_call.call_args.args[2]["packet"]
    assert packet["lang"] == "en"
    assert packet["items"][0]["text"] == "This is a test briefing from Indeklima."


async def test_test_briefing_is_danish_when_home_assistant_is_danish():
    hass = _hass(language="da")
    await async_send_test_briefing(hass, _coordinator(texts=load_hv_texts("da")), HvStatus(), NOW)
    packet = hass.services.async_call.call_args.args[2]["packet"]
    assert packet["lang"] == "da"
    assert packet["items"][0]["text"] == "Dette er en testbriefing fra Indeklima."


async def test_nothing_is_sent_when_not_connected():
    hass = _hass()
    outcome = await async_send_test_briefing(hass, _coordinator(registered=False), HvStatus(), NOW)
    hass.services.async_call.assert_not_called()
    assert outcome.startswith("not connected")


async def test_nothing_is_sent_without_an_online_speaker():
    hass = _hass(speakers=[{"entity_id": "media_player.stue", "area": "Stuen", "online": False}])
    outcome = await async_send_test_briefing(hass, _coordinator(), HvStatus(), NOW)
    hass.services.async_call.assert_not_called()
    assert outcome.startswith("no online speaker")


async def test_pressing_the_button_sends_the_test_briefing():
    hass = _hass()
    coordinator = _coordinator(fallback="media_player.kokken")
    await _button(coordinator, hass).async_press()
    hass.services.async_call.assert_awaited_once()
    assert coordinator.hv_status.results == {"spoken": 1}
