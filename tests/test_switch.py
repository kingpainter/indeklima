# VERSION: 4.5.13
"""Tests for the house status switch and the on-demand house status send."""
from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from custom_components.indeklima import summary
from custom_components.indeklima.house_voice import HvStatus
from custom_components.indeklima.switch import IndeklimaHouseStatusSwitch

NOW = datetime(2026, 12, 31, 0, 40)


def _hello(registered: bool) -> SimpleNamespace:
    return SimpleNamespace(registered=registered, add_listener=lambda callback: (lambda: None))


def _coordinator(registered: bool = True) -> SimpleNamespace:
    return SimpleNamespace(
        hv_hello=_hello(registered),
        hv_status=HvStatus(),
        hv_texts={"summary_title": "Indeklima i dag"},
        data={"rooms": {"Stuen": {"severity": 1.0}, "Køkken": {"severity": 5.0}}},
        rooms=[{"name": "Stuen"}, {"name": "Køkken"}],
        entry=SimpleNamespace(options={}),
    )


def _hass(service_registered: bool = True) -> MagicMock:
    hass = MagicMock()
    hass.config.language = "da"
    hass.services.has_service = MagicMock(return_value=service_registered)
    hass.services.async_call = AsyncMock(return_value={"result": "spoken"})
    return hass


def _entity(coordinator: SimpleNamespace) -> IndeklimaHouseStatusSwitch:
    entity = IndeklimaHouseStatusSwitch(coordinator, SimpleNamespace(entry_id="abc"))
    entity.hass = MagicMock()
    entity.async_write_ha_state = MagicMock()
    return entity


async def test_switch_sends_once_and_stays_off(monkeypatch):
    send = AsyncMock(return_value="spoken")
    monkeypatch.setattr("custom_components.indeklima.switch.async_send_house_status", send)
    entity = _entity(_coordinator())
    await entity.async_turn_on()
    send.assert_awaited_once()
    assert entity.is_on is False
    entity.async_write_ha_state.assert_called()


def test_switch_available_follows_hello():
    assert _entity(_coordinator(registered=True)).available is True
    assert _entity(_coordinator(registered=False)).available is False


async def test_not_connected_sends_nothing():
    hass = _hass()
    outcome = await summary.async_send_house_status(hass, _coordinator(registered=False), HvStatus(), NOW)
    assert outcome.startswith("not connected")
    hass.services.async_call.assert_not_called()


async def test_no_online_speaker_sends_nothing(monkeypatch):
    monkeypatch.setattr(summary, "_test_briefing_speaker", lambda hass, coordinator: None)
    hass = _hass()
    outcome = await summary.async_send_house_status(hass, _coordinator(), HvStatus(), NOW)
    assert outcome.startswith("no online speaker")
    hass.services.async_call.assert_not_called()


async def test_one_item_per_room_is_sent(monkeypatch):
    monkeypatch.setattr(summary, "_test_briefing_speaker", lambda hass, coordinator: "kitchen")
    monkeypatch.setattr(summary, "_room_sentence", lambda coordinator, name, texts: f"{name} er fin.")
    hass = _hass()
    status = HvStatus()
    outcome = await summary.async_send_house_status(hass, _coordinator(), status, NOW)
    assert outcome == "spoken"
    payload = hass.services.async_call.call_args.args[2]
    assert payload["speakers"] == ["kitchen"]
    assert len(payload["packet"]["items"]) == 2


async def test_invalid_lines_are_dropped_and_empty_result_sends_nothing(monkeypatch):
    monkeypatch.setattr(summary, "_test_briefing_speaker", lambda hass, coordinator: "kitchen")
    monkeypatch.setattr(summary, "_room_sentence", lambda coordinator, name, texts: "<b>Stuen</b> er fin.")
    hass = _hass()
    outcome = await summary.async_send_house_status(hass, _coordinator(), HvStatus(), NOW)
    assert outcome.startswith("nothing valid")
    hass.services.async_call.assert_not_called()
