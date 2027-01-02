# VERSION: 4.5.15
"""Briefing packets for House Voice (contract v2.1, sections 3.4 and 4).

This module builds and validates packets. It does not send them. Sending,
change detection and cooldown are separate steps.

A packet is checked here before it is sent, so a broken packet is caught in
Indeklima's own log instead of coming back as `rejected` from House Voice.
"""
from __future__ import annotations

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .ai_polish import async_polish_texts
from .const import (
    CONF_HV_COOLDOWN_MINUTES,
    CONF_HV_FALLBACK_SPEAKER,
    CONF_HV_AI_ENTITY,
    DEFAULT_HV_COOLDOWN_MINUTES,
    CONF_ROOM_PIR,
    CONF_ROOM_SPEAKER,
    HV_PRESENCE_WINDOW_SECONDS,
    STATUS_CRITICAL,
    STATUS_GOOD,
    STATUS_WARNING,
)
from .house_voice_hello import HV_STATE_ENTITY

if TYPE_CHECKING:
    from .update import CoordinatorUpdate

_LOGGER = logging.getLogger(__name__)

HV_SOURCE = "indeklima"
HV_PACKET_VERSION = 1
HV_MAX_TEXT_LENGTH = 200
HV_MAX_ITEMS = 10
# Contract v2.7 section 4: lang is a two-letter ISO 639-1 code in lower case.
_LANG = re.compile(r"[a-z]{2}")

HV_ALARM = "alarm"
HV_WARN = "warn"
HV_OK = "ok"
HV_ITEM_STATUSES = (HV_ALARM, HV_WARN, HV_OK)

# House Voice speaks alarm first, then warn, then ok. The packet keeps that order.
_SPEAK_ORDER = {HV_ALARM: 0, HV_WARN: 1, HV_OK: 2}

# Characters that would be read aloud as symbols or that mark a placeholder.
_MARKUP_CHARS = frozenset("<>{}[]*#`|\\")
# Raw entity IDs of the domains Indeklima reads or drives.
_ENTITY_ID = re.compile(
    r"\b(?:sensor|binary_sensor|switch|light|person|button|climate|cover|input_boolean)\.\w+"
)
# A full stop, question mark or exclamation mark followed by more text is a second sentence.
_INNER_SENTENCE_END = re.compile(r"[.!?]\s+\S")


@dataclass(frozen=True)
class HvItem:
    """One sentence for House Voice: the status it is spoken with and the text."""

    status: str
    text: str


def build_packet(items: list[HvItem], lang: str) -> dict[str, Any]:
    """Return a version 1 packet. Items are ordered alarm, warn, ok; order within a level is kept."""
    ordered = sorted(items, key=lambda item: _SPEAK_ORDER.get(item.status, len(_SPEAK_ORDER)))
    return {
        "version": HV_PACKET_VERSION,
        "source": HV_SOURCE,
        "lang": lang,
        "items": [{"status": item.status, "text": item.text} for item in ordered],
    }


def _has_emoji(text: str) -> bool:
    """True if the text holds a character from the emoji blocks."""
    return any(0x2600 <= ord(char) <= 0x27BF or ord(char) >= 0x1F000 for char in text)


def _text_problems(text: str) -> list[str]:
    """Rules from contract section 4 that one item text can break."""
    problems: list[str] = []
    if len(text) > HV_MAX_TEXT_LENGTH:
        problems.append(f"is longer than {HV_MAX_TEXT_LENGTH} characters")
    if any(char in _MARKUP_CHARS for char in text):
        problems.append("contains markup or a placeholder")
    if "\n" in text or "\r" in text:
        problems.append("contains a line break")
    if _ENTITY_ID.search(text):
        problems.append("contains a raw entity ID")
    if _has_emoji(text):
        problems.append("contains an emoji")
    if _INNER_SENTENCE_END.search(text.strip()):
        problems.append("contains more than one sentence")
    return problems


def validate_packet(packet: dict[str, Any]) -> list[str]:
    """Return one error per broken rule. An empty list means the packet may be sent."""
    errors: list[str] = []
    if packet.get("version") != HV_PACKET_VERSION:
        errors.append("version must be 1")
    if not packet.get("source"):
        errors.append("source is missing")
    lang = packet.get("lang")
    if not isinstance(lang, str):
        errors.append("lang must be a string")
    elif not _LANG.fullmatch(lang):
        errors.append("lang must be two lowercase letters")

    items = packet.get("items")
    if not isinstance(items, list) or not items:
        errors.append("items must contain at least one item")
        return errors
    if len(items) > HV_MAX_ITEMS:
        errors.append(f"items must contain at most {HV_MAX_ITEMS} items")

    statuses: list[Any] = []
    for index, item in enumerate(items):
        where = f"items[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{where} must be an object")
            continue
        status = item.get("status")
        statuses.append(status)
        if status not in HV_ITEM_STATUSES:
            errors.append(f"{where}.status must be alarm, warn or ok")
        text = item.get("text")
        if not isinstance(text, str) or not text.strip():
            errors.append(f"{where}.text is empty")
            continue
        errors.extend(f"{where}.text {problem}" for problem in _text_problems(text))

    if statuses and all(status == HV_OK for status in statuses):
        errors.append("ok items must be sent together with alarm or warn items")
    return errors


# ── Decisions: what to speak now (contract section 2.2, timing) ─────────────
# Contract v2: send a packet only when the situation has changed, never the same
# message every minute. A situation is pending until it has been spoken once.
# Cooldown is the minimum gap between two packets for the same key (room or
# house). A rise in house status skips the cooldown.
HV_COOLDOWN_SECONDS = 7200  # default: DEFAULT_HV_COOLDOWN_MINUTES
HV_MIN_COOLDOWN_SECONDS = 15 * 60
HV_MAX_COOLDOWN_SECONDS = 12 * 60 * 60


def hv_cooldown_seconds(options: Any) -> int:
    """The cooldown from entry.options, in seconds, kept between 15 minutes and 12 hours. Default 2 hours."""
    try:
        minutes = int(options.get(CONF_HV_COOLDOWN_MINUTES, DEFAULT_HV_COOLDOWN_MINUTES))
    except (AttributeError, TypeError, ValueError):
        return HV_COOLDOWN_SECONDS
    return max(HV_MIN_COOLDOWN_SECONDS, min(HV_MAX_COOLDOWN_SECONDS, minutes * 60))

_LEVEL_RANK = {STATUS_GOOD: 0, STATUS_WARNING: 1, STATUS_CRITICAL: 2}


@dataclass(frozen=True)
class RoomSignal:
    """One room this cycle: whether it is critical and the sentence to speak then."""

    name: str
    critical: bool
    alarm_text: str = ""


@dataclass(frozen=True)
class HouseSignal:
    """The house this cycle: its status, its sentence and the (room, cause) pairs behind it."""

    level: str
    text: str = ""
    issues: frozenset[tuple[str, str]] = frozenset()


@dataclass
class HvMemory:
    """What has already been spoken, per key: None for the house overview, otherwise the room name.

    A fingerprint is what was spoken and to which speakers. Kept between cycles, not persisted.
    """

    fingerprints: dict[str | None, tuple[Any, ...]] = field(default_factory=dict)
    last_sent: dict[str | None, datetime] = field(default_factory=dict)
    house_level: str = STATUS_GOOD
    # Set after a result that is not spoken: no push before this time (see interpret_response).
    retry_after: datetime | None = None


def _cooldown_over(last: datetime | None, now: datetime, seconds: int = HV_COOLDOWN_SECONDS) -> bool:
    """True if no packet was sent for this key yet, or the cooldown has passed."""
    return last is None or now - last >= timedelta(seconds=seconds)


@dataclass(frozen=True)
class HvBriefing:
    """One push: the items it says, and the room they are for (None for the house overview).

    speakers is the choice made for this push, and base is the fingerprint without speakers.
    Neither is part of equality: a briefing is compared by what it says and for whom.
    """

    room: str | None
    items: list[HvItem]
    speakers: tuple[str, ...] = field(default=(), compare=False)
    base: tuple[Any, ...] = field(default=(), compare=False)


def _speakers_for_key(
    key: str | None,
    speakers_for: Callable[[str | None], list[str]] | None,
) -> list[str] | None:
    """The speakers for one key. None means no speaker, so the key is skipped.

    Without speakers_for nothing is chosen and nothing is skipped, which is how the decisions
    are tested on their own.
    """
    if speakers_for is None:
        return []
    chosen = speakers_for(key)
    return list(chosen) if chosen else None


def decide_briefing(
    rooms: list[RoomSignal],
    house: HouseSignal,
    memory: HvMemory,
    now: datetime,
    speakers_for: Callable[[str | None], list[str]] | None = None,
    cooldown_seconds: int = HV_COOLDOWN_SECONDS,
) -> HvBriefing | None:
    """Return this cycle's briefing, or None. Updates memory when a briefing is returned.

    One push is either one room's alarm or the house overview, never both. A room's text
    goes only to that room's speaker (contract section 6.4), so it is never in the house
    packet. Pending rooms are spoken one per cycle, which is about 30 s apart.

    A situation counts as spoken to a set of speakers (its fingerprint). A change of speakers
    is spoken again after the cooldown, the same as a change of the situation.
    """
    critical_now = {room.name for room in rooms if room.critical}
    # A room that left critical may be spoken again the next time it becomes critical.
    for key in [key for key in memory.fingerprints if key is not None and key not in critical_now]:
        del memory.fingerprints[key]

    house_active = house.level in (STATUS_WARNING, STATUS_CRITICAL)
    if not house_active:
        memory.fingerprints.pop(None, None)
    house_rose = _LEVEL_RANK.get(house.level, 0) > _LEVEL_RANK.get(memory.house_level, 0)
    memory.house_level = house.level

    if house_active:
        house_speakers = _speakers_for_key(None, speakers_for)
        if house_speakers is not None:
            house_base: tuple[Any, ...] = (house.level, tuple(sorted(house.issues)))
            fingerprint = (*house_base, tuple(house_speakers))
            due = memory.fingerprints.get(None) != fingerprint and (
                house_rose or _cooldown_over(memory.last_sent.get(None), now, cooldown_seconds)
            )
            if due:
                memory.fingerprints[None] = fingerprint
                memory.last_sent[None] = now
                level = HV_ALARM if house.level == STATUS_CRITICAL else HV_WARN
                return HvBriefing(None, [HvItem(level, house.text)], tuple(house_speakers), house_base)

    for room in rooms:
        if not room.critical:
            continue
        room_speakers = _speakers_for_key(room.name, speakers_for)
        if room_speakers is None:
            continue
        room_base: tuple[Any, ...] = (room.alarm_text,)
        fingerprint = (*room_base, tuple(room_speakers))
        if memory.fingerprints.get(room.name) == fingerprint:
            continue
        if not _cooldown_over(memory.last_sent.get(room.name), now, cooldown_seconds):
            continue
        memory.fingerprints[room.name] = fingerprint
        memory.last_sent[room.name] = now
        return HvBriefing(room.name, [HvItem(HV_ALARM, room.alarm_text)], tuple(room_speakers), room_base)
    return None


# ── Sending (contract sections 3.2, 3.3 and 5) ──────────────────────────────────────────────────
# Indeklima has no dry run switch of its own. House Voice's dry run mode (its integration page,
# contract v2.4 section 9, decision 14) decides whether speech happens: while it is on, House
# Voice answers dry_run to every push. The sensor shows it as the attribute dry_run_mode, which
# Indeklima records in HvStatus.dry_run_mode.
HV_DOMAIN = "house_voice"
HV_SERVICE = "push_briefing"
# Contract v2.3, section 3.3: when True, this push asks House Voice for a dry run.
HV_CONTRACT_DRY_RUN = False
HV_RESULTS = ("spoken", "dry_run", "dropped_quiet_hours", "dropped_nobody_home", "rejected")


@dataclass
class HvStatus:
    """What the last push did. Kept for diagnostics, not persisted."""

    results: dict[str, int] = field(default_factory=dict)
    last_result: str | None = None
    last_error: str | None = None
    last_pushed_at: datetime | None = None
    service_missing_logged: bool = False
    # Read from sensor.house_voice_state, attribute dry_run_mode (contract v2.4 section 6.2, from 4.5.0).
    dry_run_mode: bool = False
    # Set while House Voice is away: a mobile push would reach the user. Not sent yet (decision 4).
    mobile_suggested: str | None = None


def build_signals(
    coordinator: CoordinatorUpdate,
    texts: dict[str, str],
) -> tuple[list[RoomSignal], HouseSignal]:
    """Turn this cycle's coordinator data into the rooms and the house the decisions work on."""
    # Imported here: sensor.py imports the package, so a module-level import would be circular.
    from .sensor import _house_issues, _house_sentence, _room_sentence

    data = coordinator.data or {}
    rooms_data = data.get("rooms", {})
    rooms: list[RoomSignal] = []
    for room in coordinator.rooms:
        name = room.get("name", "")
        critical = rooms_data.get(name, {}).get("status") == STATUS_CRITICAL
        alarm_text = _room_sentence(coordinator, name, texts) if critical else ""
        rooms.append(RoomSignal(name, critical, alarm_text))
    issues, _ = _house_issues(coordinator, texts)
    house = HouseSignal(
        data.get("status", STATUS_GOOD),
        _house_sentence(coordinator, texts),
        frozenset(issues),
    )
    return rooms, house


def _record_result(status: HvStatus, response: Any, now: datetime) -> None:
    """Count the result of one push and log it. Dropped packets are logged, not retried."""
    result = response.get("result") if isinstance(response, dict) else None
    if result not in HV_RESULTS:
        status.last_error = f"unexpected response from House Voice: {response}"
        _LOGGER.warning("%s", status.last_error)
        return
    status.last_result = result
    status.results[result] = status.results.get(result, 0) + 1
    status.last_pushed_at = now
    if result == "rejected":
        status.last_error = str(response.get("error", ""))
        _LOGGER.warning("House Voice rejected the briefing: %s", status.last_error)
        return
    status.last_error = None
    if result == "spoken":
        _LOGGER.info("House Voice spoke the briefing")
    elif result == "dry_run":
        _LOGGER.info("House Voice dry run ok, nothing spoken: %s", response.get("text"))
    else:
        _LOGGER.info("House Voice dropped the briefing: %s", result)


# ── Speaker choice (contract section 3.4: the caller always names the speakers) ──
# Sensor states that drop every push (section 6.1).
HV_GATE_SPEAK = "speak"
HV_GATE_SILENT = "silent"  # quiet hours: House Voice decides, no mobile push (plan B5)
HV_GATE_MOBILE = "suggest_mobile"  # away: nobody is home to hear it, a mobile push is recommended


def hv_state_gate(state: str | None) -> str:
    """What the state of sensor.house_voice_state allows. Pure, so it can be tested without HA."""
    if state == "quiet_hours":
        return HV_GATE_SILENT
    if state == "away":
        return HV_GATE_MOBILE
    return HV_GATE_SPEAK


def _online_speakers(attributes: Any) -> list[dict[str, Any]]:
    """Speakers from sensor.house_voice_state that are online. Offline ones are never chosen."""
    speakers = attributes.get("speakers") or []
    return [
        speaker
        for speaker in speakers
        if isinstance(speaker, dict) and speaker.get("online") is True and speaker.get("entity_id")
    ]


def _in_area(speakers: list[dict[str, Any]], room_name: Any) -> list[dict[str, Any]]:
    """The speakers whose area is the room's name. Matching ignores case and surrounding spaces."""
    key = str(room_name or "").strip().casefold()
    if not key:
        return []
    return [speaker for speaker in speakers if str(speaker.get("area") or "").strip().casefold() == key]


def speakers_in_area(attributes: Any, room_name: Any) -> list[dict[str, Any]]:
    """The online speakers in the room's area, from the attributes of sensor.house_voice_state.

    Unlike _online_speakers, this does not require an entity_id, so the options flow counts the same
    speakers as before the refactor.
    """
    online = [
        speaker
        for speaker in (attributes.get("speakers") or [])
        if isinstance(speaker, dict) and speaker.get("online") is True
    ]
    return _in_area(online, room_name)


def _speaker_online(entity_id: str, speakers: list[dict[str, Any]]) -> bool:
    """True when the entity is in the list of online speakers."""
    return any(speaker.get("entity_id") == entity_id for speaker in speakers)


def _room_speaker(room: dict[str, Any], speakers: list[dict[str, Any]]) -> str | None:
    """The room's speaker: the chosen override if it is online, otherwise the one whose area is the room's name.

    Two speakers in the same area are ambiguous, so the room then needs an override.
    """
    override = room.get(CONF_ROOM_SPEAKER)
    if override and _speaker_online(override, speakers):
        return str(override)
    name = str(room.get("name") or "").strip().casefold()
    if not name:
        return None
    matches = [speaker["entity_id"] for speaker in _in_area(speakers, room.get("name"))]
    return matches[0] if len(matches) == 1 else None


def _room_active(hass: HomeAssistant, room: dict[str, Any], now: datetime) -> bool:
    """True when the room has no presence sensor, or it is on, or went off within the presence window.

    An unknown or unavailable sensor counts as active, so a broken sensor never silences a room.
    """
    sensor = room.get(CONF_ROOM_PIR)
    if not sensor:
        return True
    state = hass.states.get(sensor)
    if state is None or state.state in ("unknown", "unavailable"):
        return True
    if state.state == "on":
        return True
    return now - state.last_changed <= timedelta(seconds=HV_PRESENCE_WINDOW_SECONDS)


def _room_ambiguous(room: dict[str, Any], speakers: list[dict[str, Any]]) -> bool:
    """True when the room has no valid speaker override and more than one online speaker in its area.

    Then the room must not be guessed at and must not use the hub fallback: the user chooses the
    speaker in the options flow (contract v2.5, decision 19).
    """
    override = room.get(CONF_ROOM_SPEAKER)
    if override and _speaker_online(str(override), speakers):
        return False
    name = str(room.get("name") or "").strip().casefold()
    if not name:
        return False
    matches = _in_area(speakers, room.get("name"))
    return len(matches) > 1


def _speakers_for_briefing(hass: HomeAssistant, coordinator: Any, now: datetime, room_name: str | None) -> list[str]:
    """Choose the speaker for one briefing. An empty list means nothing is spoken.

    A room's briefing goes to that room's speaker when someone is there. Otherwise, and when
    the room has no speaker, the hub fallback speaker is used. The house overview (room_name
    None) always goes to the fallback speaker. An ambiguous room gets no speaker at all: the
    user chooses it in the options flow (decision 19), so the fallback is not used there.
    """
    state = hass.states.get(HV_STATE_ENTITY)
    if state is None:
        return []
    speakers = _online_speakers(state.attributes)
    room = None
    if room_name is not None:
        room = next((r for r in coordinator.rooms if r.get("name") == room_name), None)
    if room is not None and _room_active(hass, room, now):
        target = _room_speaker(room, speakers)
        if target:
            return [target]
        if _room_ambiguous(room, speakers):
            return []
    fallback = coordinator.entry.options.get(CONF_HV_FALLBACK_SPEAKER)
    if fallback and _speaker_online(fallback, speakers):
        return [fallback]
    return []


def _restore_memory(memory: HvMemory, snapshot: HvMemory) -> None:
    """Forget what a push tried to announce, so the same situation is tried again in the next cycle."""
    memory.fingerprints = snapshot.fingerprints
    memory.house_level = snapshot.house_level
    memory.last_sent = snapshot.last_sent


@dataclass(frozen=True)
class HvOutcome:
    """What the integration does after one push result (contract section 5.2)."""

    counts_as_spoken: bool
    # No push before this time. None means the next cycle may try again.
    wait_until: datetime | None


_CLOCK = re.compile(r"(\d{1,2}):(\d{2})")


def _quiet_hours_end(response: dict[str, Any], now: datetime) -> datetime | None:
    """The next time quiet hours end, from `rules` in a dropped_quiet_hours result. None if not readable."""
    rules = response.get("rules")
    quiet = rules.get("quiet_hours") if isinstance(rules, dict) else None
    end = quiet.get("end") if isinstance(quiet, dict) else None
    match = _CLOCK.fullmatch(end) if isinstance(end, str) else None
    if match is None:
        return None
    hour, minute = int(match.group(1)), int(match.group(2))
    if hour > 23 or minute > 59:
        return None
    end_at = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return end_at if end_at > now else end_at + timedelta(days=1)


def interpret_response(response: Any, now: datetime, cooldown_seconds: int = HV_COOLDOWN_SECONDS) -> HvOutcome | None:
    """Contract section 5.2 as a table. None for a response that is not a known result.

    Only spoken counts as announced. Every other result restores the memory, so the situation is
    tried again later. The wait is one cooldown, except after quiet hours: then the wait is at least
    until quiet hours end (rules). not_registered is the only result retried in the next cycle, after
    the hello has been said again (section 8.4).
    """
    if not isinstance(response, dict):
        return None
    result = response.get("result")
    cooldown_end = now + timedelta(seconds=cooldown_seconds)
    if result == "spoken":
        return HvOutcome(counts_as_spoken=True, wait_until=None)
    if result == "dry_run":
        return HvOutcome(counts_as_spoken=False, wait_until=cooldown_end)
    if result == "dropped_quiet_hours":
        quiet_end = _quiet_hours_end(response, now)
        wait = max(cooldown_end, quiet_end) if quiet_end is not None else cooldown_end
        return HvOutcome(counts_as_spoken=False, wait_until=wait)
    if result == "dropped_nobody_home":
        return HvOutcome(counts_as_spoken=False, wait_until=cooldown_end)
    if result == "rejected":
        if response.get("error") == "not_registered":
            return HvOutcome(counts_as_spoken=False, wait_until=None)
        # unknown_speaker (after its one retry), no_speakers and field errors
        return HvOutcome(counts_as_spoken=False, wait_until=cooldown_end)
    return None


def _ai_entity(coordinator: Any) -> str | None:
    """The AI task entity chosen in the options flow, or None when the polish is off."""
    options: Any = getattr(getattr(coordinator, "entry", None), "options", None)
    value = options.get(CONF_HV_AI_ENTITY) if hasattr(options, "get") else None
    return value if isinstance(value, str) and value else None


async def _polish_items(hass: HomeAssistant, coordinator: Any, items: list[HvItem], language: str) -> list[HvItem]:
    """Let the chosen AI rewrite the wording of each item. Status and order never change."""
    entity = _ai_entity(coordinator)
    if entity is None:
        return items
    texts = await async_polish_texts(
        hass, entity, [item.text for item in items], language, HV_MAX_TEXT_LENGTH, _text_problems
    )
    return [HvItem(item.status, text) for item, text in zip(items, texts, strict=True)]


async def async_send_briefing(
    hass: HomeAssistant,
    coordinator: CoordinatorUpdate,
    memory: HvMemory,
    status: HvStatus,
    now: datetime,
) -> None:
    """Decide, validate and push this cycle's briefing. Errors are logged, never raised.

    The memory of what was announced changes only when House Voice speaks the packet (or drops it
    for quiet hours or absence). Anything else restores it, so the situation is tried again.
    """
    hello = getattr(coordinator, "hv_hello", None)
    if hello is None or not hello.registered:
        return  # no answered hello yet: House Voice does not accept pushes from us (section 8.4)

    state = hass.states.get(HV_STATE_ENTITY)
    if state is not None:
        status.dry_run_mode = bool(state.attributes.get("dry_run_mode", False))
    state_name = state.state if state is not None else None
    gate = hv_state_gate(state_name)
    status.mobile_suggested = state_name if gate == HV_GATE_MOBILE else None
    if gate != HV_GATE_SPEAK:
        _LOGGER.info("House Voice is %s, briefing not sent", state_name)
        return

    texts = coordinator.hv_texts
    if not texts:
        return  # the sensor platform has not loaded the texts yet
    if memory.retry_after is not None and now < memory.retry_after:
        return  # a dry run or a field rejection: wait for the cooldown

    cooldown = hv_cooldown_seconds(getattr(getattr(coordinator, "entry", None), "options", None) or {})
    rooms, house = build_signals(coordinator, texts)
    # _restore_memory only puts back these three fields. Their values are tuples, datetimes and strings,
    # so copying the dicts is enough; a deep copy of the whole memory is not needed each cycle.
    snapshot = HvMemory(
        fingerprints=dict(memory.fingerprints),
        last_sent=dict(memory.last_sent),
        house_level=memory.house_level,
    )
    briefing = decide_briefing(
        rooms,
        house,
        memory,
        now,
        lambda key: _speakers_for_briefing(hass, coordinator, now, key),
        cooldown,
    )
    if briefing is None:
        return

    speakers = list(briefing.speakers)
    if not speakers:  # decide_briefing skips every key without a speaker, so this is a guard only
        _restore_memory(memory, snapshot)
        return

    language = (hass.config.language or "en").lower().split("-")[0]
    items = await _polish_items(hass, coordinator, list(briefing.items), language)
    packet = build_packet(items, language)
    errors = validate_packet(packet)
    if errors:
        _restore_memory(memory, snapshot)
        memory.retry_after = now + timedelta(seconds=cooldown)
        status.last_error = "; ".join(errors)
        _LOGGER.error("House Voice briefing not sent, it breaks the contract: %s", status.last_error)
        return

    if not hass.services.has_service(HV_DOMAIN, HV_SERVICE):
        _restore_memory(memory, snapshot)
        status.last_error = f"{HV_DOMAIN}.{HV_SERVICE} is not registered"
        if not status.service_missing_logged:
            status.service_missing_logged = True
            _LOGGER.warning("House Voice is not loaded; Indeklima keeps running without speech")
        return

    # Section 8.4: on not_registered, say hello again and send once more.
    # On unknown_speaker (section 5), choose the speakers again and send once more if they changed.
    # One retry at most.
    for attempt in range(2):
        payload: dict[str, Any] = {"packet": packet, "speakers": speakers}
        if HV_CONTRACT_DRY_RUN:
            payload["dry_run"] = True
        try:
            response = await hass.services.async_call(
                HV_DOMAIN,
                HV_SERVICE,
                payload,
                blocking=True,
                return_response=True,
            )
        except (HomeAssistantError, vol.Invalid) as err:  # a failed push must not break the sensor update
            _restore_memory(memory, snapshot)
            status.last_error = str(err)
            _LOGGER.error("House Voice push failed: %s", err)
            return
        error = response.get("error") if isinstance(response, dict) else None
        if attempt == 0 and error == "not_registered":
            hello.mark_unregistered()
            await hello.async_hello()
            if hello.registered:
                continue
            _restore_memory(memory, snapshot)
            status.last_error = "not_registered: House Voice did not accept the hello"
            return
        if attempt == 0 and error == "unknown_speaker":
            fresh = _speakers_for_briefing(hass, coordinator, now, briefing.room)
            if fresh and fresh != speakers:
                _LOGGER.info("House Voice does not know the speaker, choosing again")
                speakers = fresh
                memory.fingerprints[briefing.room] = briefing.base + (tuple(fresh),)
                continue
        _record_result(status, response, now)
        outcome = interpret_response(response, now, cooldown)
        if outcome is None or not outcome.counts_as_spoken:
            _restore_memory(memory, snapshot)
        if outcome is not None and outcome.wait_until is not None:
            memory.retry_after = outcome.wait_until
        return


# ── Test briefing (the hub button, only while House Voice is connected) ─────────────────────────
# The text itself is in translations/<language>.json as house_voice.test_briefing.
_TEST_BRIEFING_FALLBACK = "This is a test briefing from Indeklima."


def _test_briefing_speaker(hass: HomeAssistant, coordinator: Any) -> str | None:
    """The fallback speaker if it is online, otherwise the first online speaker. None if there is none."""
    state = hass.states.get(HV_STATE_ENTITY)
    speakers = _online_speakers(state.attributes) if state is not None else []
    fallback = coordinator.entry.options.get(CONF_HV_FALLBACK_SPEAKER)
    if fallback and _speaker_online(fallback, speakers):
        return str(fallback)
    return str(speakers[0]["entity_id"]) if speakers else None


async def async_send_test_briefing(
    hass: HomeAssistant,
    coordinator: Any,
    status: HvStatus,
    now: datetime,
) -> str:
    """Send one fixed test briefing to one speaker. Returns the outcome, for the log.

    It uses the same push and result handling as a real briefing. It does not change what was
    announced, so it cannot block the next real briefing.
    """
    hello = getattr(coordinator, "hv_hello", None)
    if hello is None or not hello.registered:
        return "not connected to House Voice, nothing sent"
    speaker = _test_briefing_speaker(hass, coordinator)
    if speaker is None:
        return "no online speaker, nothing sent"
    if not hass.services.has_service(HV_DOMAIN, HV_SERVICE):
        return f"{HV_DOMAIN}.{HV_SERVICE} is not registered, nothing sent"
    language = (hass.config.language or "en").lower().split("-")[0]
    texts = coordinator.hv_texts if isinstance(getattr(coordinator, "hv_texts", None), dict) else {}
    text = texts.get("test_briefing") or _TEST_BRIEFING_FALLBACK
    entity = _ai_entity(coordinator)
    if entity is not None:
        text = (await async_polish_texts(hass, entity, [text], language, HV_MAX_TEXT_LENGTH, _text_problems))[0]
    packet = build_packet([HvItem(HV_WARN, text)], language)
    payload: dict[str, Any] = {"packet": packet, "speakers": [speaker]}
    if HV_CONTRACT_DRY_RUN:
        payload["dry_run"] = True
    try:
        response = await hass.services.async_call(
            HV_DOMAIN,
            HV_SERVICE,
            payload,
            blocking=True,
            return_response=True,
        )
    except (HomeAssistantError, vol.Invalid) as err:  # a failed test must not break Home Assistant
        status.last_error = str(err)
        _LOGGER.error("House Voice test briefing failed: %s", err)
        return f"failed: {err}"
    _record_result(status, response, now)
    return status.last_result or status.last_error or "no result"
