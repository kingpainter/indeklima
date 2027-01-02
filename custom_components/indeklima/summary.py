# VERSION: 4.5.13
"""Daily summary: one line per room, sent as a Home Assistant notification at 20:00.

The lines are the same status sentences as the status sensors, worst room first. The notification is
replaced each day, so there is only ever one. The optional AI polish works line by line, as for speech.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

import voluptuous as vol
from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_time_change

from .ai_polish import async_polish_texts
from .const import CONF_SUMMARY_ENABLED
from .house_voice import (
    HV_CONTRACT_DRY_RUN,
    HV_DOMAIN,
    HV_MAX_ITEMS,
    HV_MAX_TEXT_LENGTH,
    HV_SERVICE,
    HV_WARN,
    HvItem,
    _ai_entity,
    _record_result,
    _test_briefing_speaker,
    _text_problems,
    build_packet,
)
from .speech import _room_sentence

SUMMARY_HOUR = 20
SUMMARY_NOTIFICATION_ID = "indeklima_daily_summary"


def room_order(coordinator: Any) -> list[str]:
    """Room names, worst first (highest severity). Rooms without data keep their configured order."""
    rooms_data = (coordinator.data or {}).get("rooms", {})
    names = [str(room.get("name", "")) for room in coordinator.rooms]
    return sorted(names, key=lambda name: rooms_data.get(name, {}).get("severity", 0.0), reverse=True)


def summary_lines(coordinator: Any, texts: dict[str, str]) -> list[str]:
    """One status sentence per room, worst room first."""
    return [_room_sentence(coordinator, name, texts) for name in room_order(coordinator)]


def summary_enabled(coordinator: Any) -> bool:
    """The daily notification is on unless it is switched off in options (on by default)."""
    options: Any = getattr(getattr(coordinator, "entry", None), "options", None) or {}
    return bool(options.get(CONF_SUMMARY_ENABLED, True))


async def async_send_daily_summary(hass: HomeAssistant, coordinator: Any, now: datetime) -> None:
    """Build the summary and show it as a notification. Skipped when it is switched off or has no data yet."""
    if not summary_enabled(coordinator):
        return
    texts = coordinator.hv_texts if isinstance(getattr(coordinator, "hv_texts", None), dict) else {}
    if not texts or not coordinator.data or not coordinator.rooms:
        return
    lines = summary_lines(coordinator, texts)
    entity = _ai_entity(coordinator)
    if entity is not None:
        language = (hass.config.language or "en").lower().split("-")[0]
        lines = await async_polish_texts(hass, entity, lines, language, HV_MAX_TEXT_LENGTH, _text_problems)
    message = "\n".join(f"- {line}" for line in lines)
    persistent_notification.async_create(
        hass,
        message,
        title=texts.get("summary_title") or "Indeklima",
        notification_id=SUMMARY_NOTIFICATION_ID,
    )


def async_schedule_daily_summary(hass: HomeAssistant, entry: ConfigEntry, coordinator: Any) -> Callable[[], None]:
    """Run the summary every day at SUMMARY_HOUR:00 local time. Returns the unsubscribe function."""

    async def _run(now: datetime) -> None:
        await async_send_daily_summary(hass, coordinator, now)

    return async_track_time_change(hass, _run, hour=SUMMARY_HOUR, minute=0, second=0)


async def async_send_house_status(hass: HomeAssistant, coordinator: Any, status: Any, now: datetime) -> str:
    """Send the room lines to House Voice as one packet, on request (the switch and any Alexa routine).

    It goes around decide_briefing, so the cooldown and the Indeklima side of quiet hours do not
    apply. House Voice still applies its own quiet hours. Returns the outcome, for the log.
    """
    hello = getattr(coordinator, "hv_hello", None)
    if hello is None or not hello.registered:
        return "not connected to House Voice, nothing sent"
    texts = coordinator.hv_texts if isinstance(getattr(coordinator, "hv_texts", None), dict) else {}
    if not texts or not coordinator.data or not coordinator.rooms:
        return "no data yet, nothing sent"
    speaker = _test_briefing_speaker(hass, coordinator)
    if speaker is None:
        return "no online speaker, nothing sent"
    if not hass.services.has_service(HV_DOMAIN, HV_SERVICE):
        return f"{HV_DOMAIN}.{HV_SERVICE} is not registered, nothing sent"
    language = (hass.config.language or "en").lower().split("-")[0]
    lines = summary_lines(coordinator, texts)
    entity = _ai_entity(coordinator)
    if entity is not None:
        lines = await async_polish_texts(hass, entity, lines, language, HV_MAX_TEXT_LENGTH, _text_problems)
    items = [HvItem(HV_WARN, line) for line in lines if not _text_problems(line)][:HV_MAX_ITEMS]
    if not items:
        return "nothing valid to say, nothing sent"
    payload: dict[str, Any] = {"packet": build_packet(items, language), "speakers": [speaker]}
    if HV_CONTRACT_DRY_RUN:
        payload["dry_run"] = True
    try:
        response = await hass.services.async_call(HV_DOMAIN, HV_SERVICE, payload, blocking=True, return_response=True)
    except (HomeAssistantError, vol.Invalid) as err:  # a failed push must not break Home Assistant
        status.last_error = str(err)
        return f"failed: {err}"
    _record_result(status, response, now)
    return status.last_result or status.last_error or "no result"
