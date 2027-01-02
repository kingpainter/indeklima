# VERSION: 4.5.12
"""Plain-language status sentences for Indeklima, for the speech and status sensors."""
from __future__ import annotations

from typing import Any
from .const import STATUS_CRITICAL, STATUS_GOOD, STATUS_WARNING
from .house_voice_verdicts import HV_ALARM, HV_UNKNOWN, HV_WARN, _HV_RANK, _metric_cause, _room_config, _room_metrics, _room_verdict


# ── Plain-language status sentences (status_text sensors) ────────────────────
# The state of each status_text sensor is the sentence a voice assistant reads
# back when asked how a room or the house is doing. It uses the same translated
# phrases as the House Voice texts, so a spoken status and an answered status
# never disagree. The room's own status (good / warning / critical) decides the
# level. The measurements only name the causes.
_CAUSES_SHOWN = 2


def _room_causes(
    coordinator: Any,
    room: dict[str, Any],
    room_data: dict[str, Any],
    texts: dict[str, str],
) -> list[str]:
    """Cause phrase for each warn or alarm measurement in a room, worst first."""
    issues = sorted(
        (
            (status, metric)
            for metric, status in _room_metrics(coordinator, room, room_data)
            if status in (HV_WARN, HV_ALARM)
        ),
        key=lambda item: _HV_RANK[item[0]],
        reverse=True,
    )
    return [_metric_cause(metric, room_data, texts) for _, metric in issues]


def _limited_text(items: list[str], texts: dict[str, str]) -> str:
    """Join at most two items with 'and', then say how many more there are."""
    shown = items[:_CAUSES_SHOWN]
    text = f" {texts['and']} ".join(shown)
    if len(items) > len(shown):
        text += f" {texts['and']} {texts['and_more'].format(count=len(items) - len(shown))}"
    return text


def speech_room_answer(
    room_name: str,
    room_status: str,
    hv_status: str,
    causes: list[str],
    texts: dict[str, str],
) -> str:
    """Sentence for one room. The room status sets the level, the causes name the reason."""
    if room_status == STATUS_CRITICAL:
        if causes:
            return texts["answer_room_critical"].format(
                room=room_name, causes=_limited_text(causes, texts)
            )
        return texts["answer_room_critical_plain"].format(room=room_name)
    if room_status == STATUS_WARNING:
        return texts["answer_room_warning"].format(
            room=room_name,
            causes=_limited_text(causes or [texts["cause_generic"]], texts),
        )
    if hv_status == HV_UNKNOWN:
        return texts["answer_missing"].format(room=room_name)
    return texts["answer_ok"].format(room=room_name)


def speech_house_answer(
    house_status: str,
    issues: list[tuple[str, str]],
    has_missing: bool,
    texts: dict[str, str],
) -> str:
    """Sentence for the house. issues holds (room, cause) pairs, worst room first."""
    if house_status == STATUS_GOOD:
        return texts["answer_house_missing"] if has_missing else texts["answer_house_ok"]
    critical = house_status == STATUS_CRITICAL
    if not issues:
        return texts["answer_house_critical_plain" if critical else "answer_house_warning_plain"]
    fragments = [texts["answer_issue"].format(room=room, cause=cause) for room, cause in issues]
    key = "answer_house_critical" if critical else "answer_house_warning"
    return texts[key].format(issues=_limited_text(fragments, texts))


def _room_sentence(coordinator: Any, room_name: str, texts: dict[str, str]) -> str:
    """Current sentence for one room, read from the coordinator data."""
    room = _room_config(coordinator, room_name)
    room_data = (coordinator.data or {}).get("rooms", {}).get(room_name)
    if room_data is None:
        return texts["answer_missing"].format(room=room_name)
    hv_status, _ = _room_verdict(coordinator, room, room_data, texts)
    return speech_room_answer(
        room_name,
        room_data.get("status", STATUS_GOOD),
        hv_status,
        _room_causes(coordinator, room, room_data, texts),
        texts,
    )


def _house_issues(coordinator: Any, texts: dict[str, str]) -> tuple[list[tuple[str, str]], bool]:
    """(room, cause) pairs for every room that is not good, worst room first, and whether data is missing."""
    data = coordinator.data or {}
    rooms = data.get("rooms", {})
    issues: list[tuple[str, str]] = []
    has_missing = False
    ordered = sorted(
        coordinator.rooms,
        key=lambda room: rooms.get(room.get("name"), {}).get("severity", 0.0),
        reverse=True,
    )
    for room in ordered:
        room_name = room.get("name", "")
        room_data = rooms.get(room_name)
        if room_data is None:
            has_missing = True
            continue
        hv_status, _ = _room_verdict(coordinator, room, room_data, texts)
        if hv_status == HV_UNKNOWN:
            has_missing = True
        if room_data.get("status", STATUS_GOOD) != STATUS_GOOD:
            causes = _room_causes(coordinator, room, room_data, texts) or [texts["cause_generic"]]
            issues.extend((room_name, cause) for cause in causes)
    return issues, has_missing


def _house_sentence(coordinator: Any, texts: dict[str, str]) -> str:
    """Current sentence for the house: the worst rooms and their causes."""
    data = coordinator.data or {}
    issues, has_missing = _house_issues(coordinator, texts)
    return speech_house_answer(data.get("status", STATUS_GOOD), issues, has_missing, texts)
