# VERSION: 4.5.13
"""Tests for summary.py: the daily room summary notification at 20:00."""
from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.indeklima import summary
from custom_components.indeklima.const import CONF_HV_AI_ENTITY, CONF_SUMMARY_ENABLED
from custom_components.indeklima.summary import (
    SUMMARY_HOUR,
    SUMMARY_NOTIFICATION_ID,
    async_schedule_daily_summary,
    async_send_daily_summary,
    room_order,
)

NOW = datetime(2026, 12, 30, 20, 0)


def _coordinator(data=None, options=None):
    return SimpleNamespace(
        rooms=[{"name": "Stuen"}, {"name": "Køkken"}],
        data=data,
        hv_texts={"summary_title": "Indeklima i dag"},
        entry=SimpleNamespace(options=options or {}),
    )


@pytest.fixture
def sentences(monkeypatch):
    monkeypatch.setattr(summary, "_room_sentence", lambda coordinator, name, texts: f"S-{name}")


def test_rooms_are_ordered_worst_first():
    coordinator = _coordinator(data={"rooms": {"Stuen": {"severity": 1.0}, "Køkken": {"severity": 5.0}}})
    assert room_order(coordinator) == ["Køkken", "Stuen"]


def test_rooms_keep_their_order_without_data():
    assert room_order(_coordinator(data=None)) == ["Stuen", "Køkken"]


async def test_summary_is_one_notification_with_one_line_per_room(sentences, monkeypatch):
    notify = MagicMock()
    monkeypatch.setattr(summary, "persistent_notification", notify)
    coordinator = _coordinator(data={"rooms": {"Stuen": {"severity": 1.0}, "Køkken": {"severity": 5.0}}})
    await async_send_daily_summary(MagicMock(config=SimpleNamespace(language="da")), coordinator, NOW)
    kwargs = notify.async_create.call_args.kwargs
    assert notify.async_create.call_args.args[1] == "- S-Køkken\n- S-Stuen"
    assert kwargs["title"] == "Indeklima i dag"
    assert kwargs["notification_id"] == SUMMARY_NOTIFICATION_ID


async def test_no_summary_without_data(sentences, monkeypatch):
    notify = MagicMock()
    monkeypatch.setattr(summary, "persistent_notification", notify)
    await async_send_daily_summary(MagicMock(config=SimpleNamespace(language="da")), _coordinator(data=None), NOW)
    notify.async_create.assert_not_called()


async def test_chosen_ai_polishes_each_line(sentences, monkeypatch):
    notify = MagicMock()
    monkeypatch.setattr(summary, "persistent_notification", notify)
    polish = AsyncMock(return_value=["A", "B"])
    monkeypatch.setattr(summary, "async_polish_texts", polish)
    coordinator = _coordinator(
        data={"rooms": {"Stuen": {"severity": 1.0}, "Køkken": {"severity": 5.0}}},
        options={CONF_HV_AI_ENTITY: "ai_task.x"},
    )
    await async_send_daily_summary(MagicMock(config=SimpleNamespace(language="da")), coordinator, NOW)
    assert polish.call_args.args[1] == "ai_task.x"
    assert notify.async_create.call_args.args[1] == "- A\n- B"


def test_schedule_runs_every_day_at_twenty(monkeypatch):
    track = MagicMock(return_value=lambda: None)
    monkeypatch.setattr(summary, "async_track_time_change", track)
    unsub = async_schedule_daily_summary(MagicMock(), SimpleNamespace(), _coordinator())
    kwargs = track.call_args.kwargs
    assert kwargs == {"hour": SUMMARY_HOUR, "minute": 0, "second": 0}
    assert SUMMARY_HOUR == 20
    assert callable(unsub)


async def test_daily_summary_skipped_when_switched_off(sentences, monkeypatch):
    notify = MagicMock()
    monkeypatch.setattr(summary, "persistent_notification", notify)
    coordinator = _coordinator(data={"rooms": {"Stuen": {"severity": 1.0}}}, options={CONF_SUMMARY_ENABLED: False})
    await async_send_daily_summary(MagicMock(config=SimpleNamespace(language="da")), coordinator, NOW)
    notify.async_create.assert_not_called()


async def test_daily_summary_is_on_by_default(sentences, monkeypatch):
    notify = MagicMock()
    monkeypatch.setattr(summary, "persistent_notification", notify)
    coordinator = _coordinator(data={"rooms": {"Stuen": {"severity": 1.0}}}, options={})
    await async_send_daily_summary(MagicMock(config=SimpleNamespace(language="da")), coordinator, NOW)
    notify.async_create.assert_called_once()
