# VERSION: 4.5.15
"""House Voice contract v2.3: dry_run in the push, the dry_run result and unknown_speaker (sections 3.3 and 5)."""
from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from homeassistant.exceptions import HomeAssistantError
from custom_components.indeklima import house_voice
from custom_components.indeklima.const import CONF_HV_FALLBACK_SPEAKER, STATUS_GOOD
from custom_components.indeklima.house_voice import (
    HouseSignal,
    RoomSignal,
    HvBriefing,
    HvItem,
    HvMemory,
    HvStatus,
    async_send_briefing,
)

NOW = datetime(2026, 12, 2, 21, 0)
ITEMS = [HvItem("alarm", "Stue er i kritisk tilstand.")]


def _hass(response: object = None, side_effect: list | None = None) -> MagicMock:
    hass = MagicMock()
    hass.config.language = "da"
    hass.services.has_service.return_value = True
    hass.services.async_call = AsyncMock(return_value=response, side_effect=side_effect)
    sensor = SimpleNamespace(
        state="ready",
        attributes={"speakers": [{"entity_id": "media_player.stue", "area": "Stue", "online": True}]},
        last_changed=NOW,
    )
    hass.states.get = MagicMock(side_effect=lambda entity_id: sensor if entity_id == "sensor.house_voice_state" else None)
    return hass


def _coordinator() -> SimpleNamespace:
    return SimpleNamespace(
        hv_texts={"k": "v"},
        rooms=[],
        data={},
        hv_hello=SimpleNamespace(registered=True),
        entry=SimpleNamespace(options={CONF_HV_FALLBACK_SPEAKER: "media_player.stue"}),
    )


@pytest.fixture
def live(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sending is on, and the packet is fixed so only the push is under test."""
    monkeypatch.setattr(house_voice, "build_signals", lambda coordinator, texts: ([], HouseSignal(level=STATUS_GOOD)))
    def decide(rooms, house, memory, now, speakers_for=None, cooldown_seconds=None):  # noqa: ANN001, ANN202
        speakers = tuple(speakers_for(None)) if speakers_for else ()
        return HvBriefing(None, list(ITEMS), speakers)

    monkeypatch.setattr(house_voice, "decide_briefing", decide)


async def test_dry_run_result_is_counted_and_is_not_an_error(live: None) -> None:
    hass = _hass(response={"result": "dry_run", "text": "Stue er i kritisk tilstand."})
    status = HvStatus()
    await async_send_briefing(hass, _coordinator(), HvMemory(), status, NOW)
    assert status.results == {"dry_run": 1}
    assert status.last_error is None


async def test_push_has_no_dry_run_field_by_default(live: None) -> None:
    hass = _hass(response={"result": "spoken"})
    await async_send_briefing(hass, _coordinator(), HvMemory(), HvStatus(), NOW)
    payload = hass.services.async_call.call_args.args[2]
    assert "dry_run" not in payload


async def test_contract_dry_run_flag_is_sent_with_the_push(live: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(house_voice, "HV_CONTRACT_DRY_RUN", True)
    hass = _hass(response={"result": "dry_run", "text": "Stue er i kritisk tilstand."})
    status = HvStatus()
    await async_send_briefing(hass, _coordinator(), HvMemory(), status, NOW)
    payload = hass.services.async_call.call_args.args[2]
    assert payload["dry_run"] is True
    assert payload["speakers"] == ["media_player.stue"]
    assert status.results == {"dry_run": 1}


async def test_unknown_speaker_chooses_again_and_sends_once(live: None, monkeypatch: pytest.MonkeyPatch) -> None:
    hass = _hass(side_effect=[{"result": "rejected", "error": "unknown_speaker"}, {"result": "spoken"}])
    choices = iter([["media_player.gone"], ["media_player.stue"]])
    monkeypatch.setattr(house_voice, "_speakers_for_briefing", lambda hass, coordinator, now, room: next(choices))
    status = HvStatus()
    await async_send_briefing(hass, _coordinator(), HvMemory(), status, NOW)
    assert hass.services.async_call.await_count == 2
    second_payload = hass.services.async_call.call_args.args[2]
    assert second_payload["speakers"] == ["media_player.stue"]
    assert status.results == {"spoken": 1}


async def test_unknown_speaker_with_the_same_choice_is_recorded_not_retried(live: None, monkeypatch: pytest.MonkeyPatch) -> None:
    hass = _hass(side_effect=[{"result": "rejected", "error": "unknown_speaker"}])
    monkeypatch.setattr(house_voice, "_speakers_for_briefing", lambda hass, coordinator, now, room: ["media_player.stue"])
    status = HvStatus()
    await async_send_briefing(hass, _coordinator(), HvMemory(), status, NOW)
    assert hass.services.async_call.await_count == 1
    assert status.results == {"rejected": 1}
    assert status.last_error == "unknown_speaker"


async def test_unknown_speaker_with_the_same_choice_waits_one_cooldown(live: None, monkeypatch: pytest.MonkeyPatch) -> None:
    # G3: no retry in the next 30 s cycle with the same speaker choice. It waits one cooldown.
    hass = _hass(side_effect=[{"result": "rejected", "error": "unknown_speaker"}, {"result": "spoken"}])
    monkeypatch.setattr(house_voice, "_speakers_for_briefing", lambda hass, coordinator, now, room: ["media_player.stue"])
    memory = HvMemory()
    await async_send_briefing(hass, _coordinator(), memory, HvStatus(), NOW)
    await async_send_briefing(hass, _coordinator(), memory, HvStatus(), NOW + timedelta(seconds=30))
    assert hass.services.async_call.await_count == 1
    await async_send_briefing(hass, _coordinator(), memory, HvStatus(), NOW + timedelta(seconds=house_voice.HV_COOLDOWN_SECONDS))
    assert hass.services.async_call.await_count == 2


async def test_no_speakers_waits_one_cooldown(monkeypatch: pytest.MonkeyPatch) -> None:
    # G3: no_speakers is not retried in the next cycle either.
    monkeypatch.setattr(
        house_voice,
        "build_signals",
        lambda coordinator, texts: ([RoomSignal("Stue", True, "Stue er i kritisk tilstand.")], HouseSignal(level=STATUS_GOOD)),
    )
    hass = _hass(side_effect=[{"result": "rejected", "error": "no_speakers"}, {"result": "spoken"}])
    memory = HvMemory()
    await async_send_briefing(hass, _coordinator(), memory, HvStatus(), NOW)
    await async_send_briefing(hass, _coordinator(), memory, HvStatus(), NOW + timedelta(seconds=30))
    assert hass.services.async_call.await_count == 1
    assert "Stue" not in memory.fingerprints
    await async_send_briefing(hass, _coordinator(), memory, HvStatus(), NOW + timedelta(seconds=house_voice.HV_COOLDOWN_SECONDS))
    assert hass.services.async_call.await_count == 2
    assert "Stue" in memory.fingerprints


# ── 2.21.2: a situation counts as announced only when House Voice speaks it ──────────────────


def _real_decisions(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sending is on, and one critical room is the situation. decide_items is the real one."""
    monkeypatch.setattr(
        house_voice,
        "build_signals",
        lambda coordinator, texts: (
            [RoomSignal("Stue", True, "Stue er i kritisk tilstand.")],
            HouseSignal(level=STATUS_GOOD),
        ),
    )


async def test_spoken_keeps_the_room_announced(monkeypatch: pytest.MonkeyPatch) -> None:
    _real_decisions(monkeypatch)
    hass = _hass(response={"result": "spoken"})
    memory = HvMemory()
    await async_send_briefing(hass, _coordinator(), memory, HvStatus(), NOW)
    assert "Stue" in memory.fingerprints


async def test_dry_run_is_not_counted_as_announced(monkeypatch: pytest.MonkeyPatch) -> None:
    _real_decisions(monkeypatch)
    hass = _hass(response={"result": "dry_run", "text": "Stue er i kritisk tilstand."})
    memory = HvMemory()
    await async_send_briefing(hass, _coordinator(), memory, HvStatus(), NOW)
    assert "Stue" not in memory.fingerprints
    assert memory.last_sent == {}


async def test_rejected_packet_is_tried_again_after_the_cooldown(monkeypatch: pytest.MonkeyPatch) -> None:
    # no_speakers waits one cooldown (G3), so the next try is after the cooldown, not the next cycle.
    _real_decisions(monkeypatch)
    hass = _hass(side_effect=[{"result": "rejected", "error": "no_speakers"}, {"result": "spoken"}])
    memory = HvMemory()
    await async_send_briefing(hass, _coordinator(), memory, HvStatus(), NOW)
    await async_send_briefing(hass, _coordinator(), memory, HvStatus(), NOW + timedelta(seconds=30))
    assert hass.services.async_call.await_count == 1
    await async_send_briefing(hass, _coordinator(), memory, HvStatus(), NOW + timedelta(seconds=house_voice.HV_COOLDOWN_SECONDS))
    assert hass.services.async_call.await_count == 2
    assert "Stue" in memory.fingerprints


async def test_dry_run_waits_one_cooldown_before_the_next_push(monkeypatch: pytest.MonkeyPatch) -> None:
    _real_decisions(monkeypatch)
    hass = _hass(response={"result": "dry_run", "text": "Stue er i kritisk tilstand."})
    memory = HvMemory()
    await async_send_briefing(hass, _coordinator(), memory, HvStatus(), NOW)
    await async_send_briefing(hass, _coordinator(), memory, HvStatus(), NOW + timedelta(seconds=30))
    assert hass.services.async_call.await_count == 1


async def test_dry_run_is_tried_again_after_the_cooldown(monkeypatch: pytest.MonkeyPatch) -> None:
    _real_decisions(monkeypatch)
    hass = _hass(response={"result": "dry_run", "text": "Stue er i kritisk tilstand."})
    memory = HvMemory()
    await async_send_briefing(hass, _coordinator(), memory, HvStatus(), NOW)
    later = NOW + timedelta(seconds=house_voice.HV_COOLDOWN_SECONDS)
    await async_send_briefing(hass, _coordinator(), memory, HvStatus(), later)
    assert hass.services.async_call.await_count == 2


async def test_field_rejection_waits_one_cooldown(monkeypatch: pytest.MonkeyPatch) -> None:
    _real_decisions(monkeypatch)
    hass = _hass(response={"result": "rejected", "error": "items[0].text"})
    memory = HvMemory()
    await async_send_briefing(hass, _coordinator(), memory, HvStatus(), NOW)
    await async_send_briefing(hass, _coordinator(), memory, HvStatus(), NOW + timedelta(seconds=30))
    assert hass.services.async_call.await_count == 1


async def test_dry_run_mode_attribute_is_recorded(monkeypatch: pytest.MonkeyPatch) -> None:
    _real_decisions(monkeypatch)
    hass = _hass(response={"result": "spoken"})
    hass.states.get = MagicMock(return_value=SimpleNamespace(
        state="ready",
        attributes={"dry_run_mode": True, "speakers": [{"entity_id": "media_player.stue", "area": "Stue", "online": True}]},
        last_changed=NOW,
    ))
    status = HvStatus()
    await async_send_briefing(hass, _coordinator(), HvMemory(), status, NOW)
    assert status.dry_run_mode is True


async def test_failed_push_is_tried_again_in_the_next_cycle(monkeypatch: pytest.MonkeyPatch) -> None:
    _real_decisions(monkeypatch)
    hass = _hass(side_effect=[HomeAssistantError("house voice down"), {"result": "spoken"}])
    memory = HvMemory()
    await async_send_briefing(hass, _coordinator(), memory, HvStatus(), NOW)
    assert "Stue" not in memory.fingerprints
    await async_send_briefing(hass, _coordinator(), memory, HvStatus(), NOW)
    assert hass.services.async_call.await_count == 2
