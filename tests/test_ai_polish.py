# VERSION: 4.5.12
"""Tests for ai_polish.py: optional AI rewrite of House Voice texts. Off or failing AI must never change the result."""
from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.indeklima import ai_polish
from custom_components.indeklima.ai_polish import async_polish_texts
from custom_components.indeklima.const import CONF_HV_AI_ENTITY
from custom_components.indeklima.house_voice import _ai_entity


def _validate(text: str) -> list[str]:
    return ["contains an emoji"] if "🙂" in text else []


def _hass(response=None, exc: Exception | None = None) -> MagicMock:
    hass = MagicMock()
    hass.services.has_service = MagicMock(return_value=True)
    if exc is not None:
        hass.services.async_call = AsyncMock(side_effect=exc)
    else:
        hass.services.async_call = AsyncMock(return_value=response)
    return hass


@pytest.fixture(autouse=True)
def _clear_cache():
    ai_polish._CACHE.clear()
    yield
    ai_polish._CACHE.clear()


async def _run(hass, entity, text, max_length=255):
    return await async_polish_texts(hass, entity, [text], "da", max_length, _validate)


async def test_off_without_entity_never_calls_ai():
    hass = _hass({"data": "x"})
    assert await _run(hass, None, "Stuen er 22 grader.") == ["Stuen er 22 grader."]
    hass.services.async_call.assert_not_awaited()


async def test_missing_ai_service_returns_original():
    hass = _hass({"data": "x"})
    hass.services.has_service = MagicMock(return_value=False)
    assert await _run(hass, "ai_task.x", "Stuen er 22 grader.") == ["Stuen er 22 grader."]
    hass.services.async_call.assert_not_awaited()


async def test_accepts_rewrite_that_keeps_numbers():
    hass = _hass({"data": "Der er 22 grader i stuen."})
    assert await _run(hass, "ai_task.x", "Stuen er 22 grader.") == ["Der er 22 grader i stuen."]
    args = hass.services.async_call.call_args
    assert args.args[:2] == ("ai_task", "generate_data")
    assert args.args[2]["entity_id"] == "ai_task.x"
    assert args.kwargs["return_response"] is True


async def test_rejects_rewrite_that_changes_a_number():
    hass = _hass({"data": "Der er 24 grader i stuen."})
    assert await _run(hass, "ai_task.x", "Stuen er 22 grader.") == ["Stuen er 22 grader."]


async def test_rejects_rewrite_that_breaks_contract_rules():
    hass = _hass({"data": "Der er 22 grader 🙂"})
    assert await _run(hass, "ai_task.x", "Stuen er 22 grader.") == ["Stuen er 22 grader."]


async def test_rejects_empty_and_too_long_rewrite():
    assert await _run(_hass({"data": "   "}), "ai_task.x", "Stuen er 22 grader.") == ["Stuen er 22 grader."]
    assert await _run(_hass({"data": "x " * 200}), "ai_task.x", "Stuen er 22 grader.", max_length=50) == [
        "Stuen er 22 grader."
    ]


async def test_non_text_response_returns_original():
    assert await _run(_hass({"data": 5}), "ai_task.x", "Stuen er 22 grader.") == ["Stuen er 22 grader."]
    assert await _run(_hass(None), "ai_task.x", "Stuen er 22 grader.") == ["Stuen er 22 grader."]


async def test_error_returns_original():
    hass = _hass(exc=RuntimeError("entity removed"))
    assert await _run(hass, "ai_task.x", "Stuen er 22 grader.") == ["Stuen er 22 grader."]


async def test_timeout_returns_original_and_is_not_cached(monkeypatch):
    monkeypatch.setattr(ai_polish, "AI_TIMEOUT_SECONDS", 0.01)

    async def slow(*args, **kwargs):
        await asyncio.sleep(1)
        return {"data": "Der er 22 grader i stuen."}

    hass = MagicMock()
    hass.services.has_service = MagicMock(return_value=True)
    hass.services.async_call = slow
    assert await _run(hass, "ai_task.x", "Stuen er 22 grader.") == ["Stuen er 22 grader."]
    assert ai_polish._CACHE == {}


async def test_same_text_is_asked_once():
    hass = _hass({"data": "Der er 22 grader i stuen."})
    await _run(hass, "ai_task.x", "Stuen er 22 grader.")
    await _run(hass, "ai_task.x", "Stuen er 22 grader.")
    assert hass.services.async_call.await_count == 1


async def test_cache_is_bounded(monkeypatch):
    monkeypatch.setattr(ai_polish, "_CACHE_SIZE", 2)
    hass = _hass({"data": "x"})
    for n in range(5):
        await _run(hass, "ai_task.x", f"Stue {n} er {n} grader.")
    assert len(ai_polish._CACHE) == 2


def test_ai_entity_is_read_only_when_a_string_is_set():
    assert _ai_entity(SimpleNamespace(entry=SimpleNamespace(options={CONF_HV_AI_ENTITY: "ai_task.x"}))) == "ai_task.x"
    assert _ai_entity(SimpleNamespace(entry=SimpleNamespace(options={}))) is None
    assert _ai_entity(SimpleNamespace(entry=SimpleNamespace(options={CONF_HV_AI_ENTITY: ""}))) is None
    assert _ai_entity(MagicMock()) is None


async def test_main_menu_routes_ai_to_its_own_step():
    from custom_components.indeklima.options_flow import IndeklimaOptionsFlow

    flow = IndeklimaOptionsFlow.__new__(IndeklimaOptionsFlow)
    flow.async_step_ai = AsyncMock(return_value={"step_id": "ai"})
    assert await flow.async_step_main_menu({"menu": "ai"}) == {"step_id": "ai"}


async def test_ai_step_saves_choice_and_clears_it_when_empty():
    from custom_components.indeklima.options_flow import IndeklimaOptionsFlow

    flow = IndeklimaOptionsFlow.__new__(IndeklimaOptionsFlow)
    flow._config_entry = SimpleNamespace(options={CONF_HV_AI_ENTITY: "ai_task.x", "other": 1})
    flow.async_create_entry = MagicMock(return_value={"ok": True})

    await flow.async_step_ai({CONF_HV_AI_ENTITY: "ai_task.y"})
    assert flow.async_create_entry.call_args.kwargs["data"][CONF_HV_AI_ENTITY] == "ai_task.y"

    await flow.async_step_ai({})
    data = flow.async_create_entry.call_args.kwargs["data"]
    assert CONF_HV_AI_ENTITY not in data
    assert data["other"] == 1


def test_hub_status_shows_off_or_the_chosen_entity():
    from custom_components.indeklima.ai_status import IndeklimaAiSpeechStatus

    entry = SimpleNamespace(entry_id="e1", options={})
    sensor = IndeklimaAiSpeechStatus(entry)
    assert sensor.native_value == "off"
    assert sensor.unique_id == "e1_ai_speech"
    entry.options[CONF_HV_AI_ENTITY] = "ai_task.claude_ai_task"
    assert sensor.native_value == "ai_task.claude_ai_task"


async def test_budget_for_all_texts_is_shared(monkeypatch):
    monkeypatch.setattr(ai_polish, "AI_BUDGET_SECONDS", 0.05)
    monkeypatch.setattr(ai_polish, "AI_TIMEOUT_SECONDS", 0.05)
    calls = []

    async def slow(*args, **kwargs):
        calls.append(args)
        await asyncio.sleep(1)
        return {"data": "x"}

    hass = MagicMock()
    hass.services.has_service = MagicMock(return_value=True)
    hass.services.async_call = slow
    texts = ["Stuen er 22 grader.", "Køkken er 23 grader.", "Walk in er 21 grader."]
    out = await async_polish_texts(hass, "ai_task.x", texts, "da", 200, _validate)
    assert out == texts
    assert len(calls) == 1  # the first call used the whole budget; the rest were not asked


def test_hub_status_is_unavailable_when_the_ai_entity_is_missing():
    from custom_components.indeklima.ai_status import IndeklimaAiSpeechStatus

    entry = SimpleNamespace(entry_id="e2", options={CONF_HV_AI_ENTITY: "ai_task.gone"})
    sensor = IndeklimaAiSpeechStatus(entry)
    sensor.hass = MagicMock()
    sensor.hass.states.get = MagicMock(return_value=None)
    assert sensor.native_value == "unavailable"
    sensor.hass.states.get = MagicMock(return_value=object())
    assert sensor.native_value == "ai_task.gone"


async def test_status_listens_to_the_chosen_ai_entity(monkeypatch):
    from custom_components.indeklima import ai_status
    from custom_components.indeklima.ai_status import IndeklimaAiSpeechStatus

    track = MagicMock(return_value=lambda: None)
    monkeypatch.setattr(ai_status, "async_track_state_change_event", track)
    entry = SimpleNamespace(entry_id="e3", options={CONF_HV_AI_ENTITY: "ai_task.late"})
    sensor = IndeklimaAiSpeechStatus(entry)
    sensor.hass = MagicMock()
    await sensor.async_added_to_hass()
    assert track.call_args.args[1] == ["ai_task.late"]


async def test_status_does_not_listen_when_ai_is_off(monkeypatch):
    from custom_components.indeklima import ai_status
    from custom_components.indeklima.ai_status import IndeklimaAiSpeechStatus

    track = MagicMock()
    monkeypatch.setattr(ai_status, "async_track_state_change_event", track)
    sensor = IndeklimaAiSpeechStatus(SimpleNamespace(entry_id="e4", options={}))
    sensor.hass = MagicMock()
    await sensor.async_added_to_hass()
    track.assert_not_called()
