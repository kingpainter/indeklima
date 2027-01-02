# VERSION: 4.5.14
"""Packet building and validation for House Voice (contract v2, section 4)."""
from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.indeklima import house_voice
from custom_components.indeklima.const import CONF_HV_FALLBACK_SPEAKER
from custom_components.indeklima.house_voice import (
    HvBriefing,
    HvStatus,
    async_send_briefing,
    HV_COOLDOWN_SECONDS,
    HV_MAX_TEXT_LENGTH,
    HouseSignal,
    HvItem,
    HvMemory,
    RoomSignal,
    build_packet,
    decide_briefing,
    validate_packet,
)


def decide_items(rooms, house, memory, now):
    """Test helper: the items of decide_briefing, or None when nothing is spoken."""
    briefing = decide_briefing(rooms, house, memory, now)
    return briefing.items if briefing is not None else None


def _packet(*items: dict, **overrides: object) -> dict:
    """A valid packet with the given items; overrides replace top-level fields."""
    packet: dict = {"version": 1, "source": "indeklima", "lang": "da", "items": list(items)}
    packet.update(overrides)
    return packet


def _item(status: str = "warn", text: str = "Stuen har for meget CO₂.") -> dict:
    return {"status": status, "text": text}


def test_build_orders_alarm_warn_ok() -> None:
    packet = build_packet(
        [
            HvItem("ok", "Køkkenet er ok."),
            HvItem("warn", "Stuen har for meget CO₂."),
            HvItem("alarm", "Badeværelset er kritisk."),
        ],
        "da",
    )
    assert [item["status"] for item in packet["items"]] == ["alarm", "warn", "ok"]
    assert packet["version"] == 1
    assert packet["source"] == "indeklima"
    assert packet["lang"] == "da"


def test_build_keeps_order_within_a_level() -> None:
    packet = build_packet([HvItem("warn", "Første."), HvItem("warn", "Anden.")], "da")
    assert [item["text"] for item in packet["items"]] == ["Første.", "Anden."]


def test_valid_packet_has_no_errors() -> None:
    assert validate_packet(_packet(_item("alarm", "Stuen er i kritisk tilstand."), _item("ok", "Køkkenet er ok."))) == []


def test_wrong_version_is_rejected() -> None:
    assert "version must be 1" in validate_packet(_packet(_item(), version=2))


def test_missing_source_is_rejected() -> None:
    packet = _packet(_item())
    del packet["source"]
    assert "source is missing" in validate_packet(packet)


def test_empty_items_are_rejected() -> None:
    assert "items must contain at least one item" in validate_packet(_packet())


def test_unknown_status_names_the_field() -> None:
    assert "items[0].status must be alarm, warn or ok" in validate_packet(_packet(_item("info")))


def test_empty_text_names_the_field() -> None:
    assert "items[0].text is empty" in validate_packet(_packet(_item("warn", "   ")))


def test_ok_only_packet_is_rejected() -> None:
    assert "ok items must be sent together with alarm or warn items" in validate_packet(
        _packet(_item("ok", "Køkkenet er ok."))
    )


def test_too_long_text_is_rejected() -> None:
    text = "Stuen har for meget CO₂ " * 20
    errors = validate_packet(_packet(_item("warn", text)))
    assert any(f"longer than {HV_MAX_TEXT_LENGTH} characters" in error for error in errors)


def test_markup_or_placeholder_is_rejected() -> None:
    errors = validate_packet(_packet(_item("warn", "Stuen har {causes}.")))
    assert "items[0].text contains markup or a placeholder" in errors


def test_raw_entity_id_is_rejected() -> None:
    errors = validate_packet(_packet(_item("warn", "Tjek sensor.stue_co2 nu.")))
    assert "items[0].text contains a raw entity ID" in errors


def test_emoji_is_rejected() -> None:
    errors = validate_packet(_packet(_item("warn", "Stuen har for meget CO₂ 🔴")))
    assert "items[0].text contains an emoji" in errors


def test_two_sentences_in_one_item_are_rejected() -> None:
    errors = validate_packet(_packet(_item("warn", "Stuen har for meget CO₂. Køkkenet har for høj VOC.")))
    assert "items[0].text contains more than one sentence" in errors


def test_subscript_two_is_not_markup_or_emoji() -> None:
    assert validate_packet(_packet(_item("warn", "Stuen har for meget CO₂."))) == []


def test_ten_items_are_allowed_and_eleven_are_rejected() -> None:
    assert validate_packet(_packet(*[_item("warn", f"Rum {n} er varmt.") for n in range(10)])) == []
    errors = validate_packet(_packet(*[_item("warn", f"Rum {n} er varmt.") for n in range(11)]))
    assert "items must contain at most 10 items" in errors


@pytest.mark.parametrize("lang", ["da", "en"])
def test_two_lowercase_letters_are_a_valid_lang(lang: str) -> None:
    assert validate_packet(_packet(_item(), lang=lang)) == []


@pytest.mark.parametrize("lang", ["DA", "dan", "da-DK", "d", ""])
def test_other_lang_values_are_rejected(lang: str) -> None:
    assert "lang must be two lowercase letters" in validate_packet(_packet(_item(), lang=lang))


def test_missing_lang_is_rejected() -> None:
    packet = _packet(_item())
    del packet["lang"]
    assert "lang must be a string" in validate_packet(packet)


def test_line_break_in_text_is_rejected() -> None:
    errors = validate_packet(_packet(_item("warn", "Stuen har for meget CO₂\nKøkkenet er varmt")))
    assert "items[0].text contains a line break" in errors


# ── Decisions: what to speak now ───────────────────────────────────────────

T0 = datetime(2026, 12, 1, 18, 0)
COOLDOWN = timedelta(seconds=HV_COOLDOWN_SECONDS)
CRITICAL_ROOM = RoomSignal("Stue", True, "Stue er i kritisk tilstand.")
OK_ROOM = RoomSignal("Stue", False)
NO_HOUSE = HouseSignal("good")


def _warning_house(*issues: tuple[str, str]) -> HouseSignal:
    return HouseSignal(
        "warning",
        "Husets indeklima kræver opmærksomhed: stuen har for meget CO₂.",
        frozenset(issues),
    )


def test_critical_room_is_spoken_once() -> None:
    memory = HvMemory()
    assert decide_items([CRITICAL_ROOM], NO_HOUSE, memory, T0) == [HvItem("alarm", "Stue er i kritisk tilstand.")]
    assert decide_items([CRITICAL_ROOM], NO_HOUSE, memory, T0 + timedelta(minutes=1)) is None


def test_room_is_spoken_again_on_a_new_critical_episode_after_cooldown() -> None:
    memory = HvMemory()
    decide_items([CRITICAL_ROOM], NO_HOUSE, memory, T0)
    decide_items([OK_ROOM], NO_HOUSE, memory, T0 + timedelta(minutes=10))
    assert decide_items([CRITICAL_ROOM], NO_HOUSE, memory, T0 + timedelta(minutes=20)) is None
    assert decide_items([CRITICAL_ROOM], NO_HOUSE, memory, T0 + COOLDOWN) == [
        HvItem("alarm", "Stue er i kritisk tilstand.")
    ]


def test_house_causes_are_spoken_once_until_they_change() -> None:
    memory = HvMemory()
    house = _warning_house(("Stue", "for meget CO₂"))
    assert decide_items([OK_ROOM], house, memory, T0) == [HvItem("warn", house.text)]
    assert decide_items([OK_ROOM], house, memory, T0 + COOLDOWN) is None


def test_changed_house_causes_wait_for_the_cooldown() -> None:
    memory = HvMemory()
    decide_items([OK_ROOM], _warning_house(("Stue", "for meget CO₂")), memory, T0)
    changed = _warning_house(("Stue", "for meget CO₂"), ("Køkken", "for høj VOC"))
    assert decide_items([OK_ROOM], changed, memory, T0 + timedelta(minutes=5)) is None
    assert decide_items([OK_ROOM], changed, memory, T0 + COOLDOWN) == [HvItem("warn", changed.text)]


def test_rising_house_level_skips_the_cooldown() -> None:
    memory = HvMemory()
    decide_items([OK_ROOM], _warning_house(("Stue", "for meget CO₂")), memory, T0)
    critical = HouseSignal(
        "critical",
        "Husets indeklima er dårligt: stuen har for meget CO₂.",
        frozenset({("Stue", "for meget CO₂")}),
    )
    assert decide_items([OK_ROOM], critical, memory, T0 + timedelta(minutes=5)) == [HvItem("alarm", critical.text)]


def test_critical_room_is_not_in_the_house_packet() -> None:
    # 6.4: a room's text goes only to that room's speaker. The house packet is house text only.
    memory = HvMemory()
    house = HouseSignal(
        "critical",
        "Husets indeklima er dårligt: stuen har for meget CO₂.",
        frozenset({("Stue", "for meget CO₂")}),
    )
    assert decide_briefing([CRITICAL_ROOM], house, memory, T0) == HvBriefing(None, [HvItem("alarm", house.text)])
    # The room is then spoken on its own, in the next cycle, to its own speaker.
    assert decide_briefing([CRITICAL_ROOM], house, memory, T0 + timedelta(minutes=1)) == HvBriefing(
        "Stue", [HvItem("alarm", "Stue er i kritisk tilstand.")]
    )
    assert decide_briefing([CRITICAL_ROOM], house, memory, T0 + timedelta(minutes=2)) is None


def test_two_critical_rooms_are_spoken_one_per_cycle() -> None:
    # One packet goes to one speaker, so one room's text per cycle.
    memory = HvMemory()
    kitchen = RoomSignal("Køkken", True, "Køkkenet er kritisk.")
    stue = RoomSignal("Stue", True, "Stue er i kritisk tilstand.")
    assert decide_briefing([kitchen, stue], NO_HOUSE, memory, T0) == HvBriefing("Køkken", [HvItem("alarm", kitchen.alarm_text)])
    assert decide_briefing([kitchen, stue], NO_HOUSE, memory, T0 + timedelta(minutes=1)) == HvBriefing(
        "Stue", [HvItem("alarm", stue.alarm_text)]
    )
    assert decide_briefing([kitchen, stue], NO_HOUSE, memory, T0 + timedelta(minutes=2)) is None


def test_a_changed_speaker_is_spoken_again_after_the_cooldown() -> None:
    # B3: the fingerprint holds the speakers. A new speaker is a new push, but only after the cooldown.
    memory = HvMemory()
    first = decide_briefing([CRITICAL_ROOM], NO_HOUSE, memory, T0, lambda key: ["media_player.a"])
    assert first is not None
    assert first.speakers == ("media_player.a",)
    assert decide_briefing([CRITICAL_ROOM], NO_HOUSE, memory, T0 + timedelta(minutes=1), lambda key: ["media_player.a"]) is None
    assert decide_briefing([CRITICAL_ROOM], NO_HOUSE, memory, T0 + timedelta(minutes=1), lambda key: ["media_player.b"]) is None
    again = decide_briefing([CRITICAL_ROOM], NO_HOUSE, memory, T0 + COOLDOWN, lambda key: ["media_player.b"])
    assert again is not None
    assert again.speakers == ("media_player.b",)


def test_no_speaker_means_nothing_is_said_or_remembered() -> None:
    memory = HvMemory()
    assert decide_briefing([CRITICAL_ROOM], NO_HOUSE, memory, T0, lambda key: []) is None
    assert memory.fingerprints == {}
    assert decide_briefing([CRITICAL_ROOM], NO_HOUSE, memory, T0, lambda key: ["media_player.a"]) is not None


def test_good_house_speaks_nothing() -> None:
    assert decide_items([OK_ROOM], NO_HOUSE, HvMemory(), T0) is None


def test_decided_items_make_a_valid_packet() -> None:
    items = decide_items([CRITICAL_ROOM], NO_HOUSE, HvMemory(), T0)
    assert items is not None
    assert validate_packet(build_packet(items, "da")) == []


# ── Sending (with a fake Home Assistant, nothing real is called) ──────────────────

SEND_TEXTS = {"unused": "unused"}  # build_signals is replaced in these tests
SIGNAL_HOUSE = HouseSignal(
    "critical",
    "Husets indeklima er dårligt: stuen har for meget CO₂.",
    frozenset({("Stue", "for meget CO₂")}),
)


def _hass(*, has_service: bool = True, response: object = None) -> MagicMock:
    hass = MagicMock()
    hass.config.language = "da"
    hass.services.has_service.return_value = has_service
    hass.services.async_call = AsyncMock(return_value=response)
    # House Voice state with one online speaker, read by the speaker choice (contract v2.1, section 6.1)
    sensor = SimpleNamespace(
        state="ready",
        attributes={"speakers": [{"entity_id": "media_player.stue", "area": "Stue", "online": True}]},
        last_changed=T0,
    )
    hass.states.get = MagicMock(side_effect=lambda entity_id: sensor if entity_id == "sensor.house_voice_state" else None)
    return hass


def _coordinator() -> SimpleNamespace:
    return SimpleNamespace(
        hv_texts=SEND_TEXTS,
        rooms=[],
        data={},
        hv_hello=SimpleNamespace(registered=True),
        entry=SimpleNamespace(options={CONF_HV_FALLBACK_SPEAKER: "media_player.stue"}),
    )


def _use_signals(monkeypatch: pytest.MonkeyPatch, rooms: list[RoomSignal], house: HouseSignal) -> None:
    monkeypatch.setattr(house_voice, "build_signals", lambda coordinator, texts: (rooms, house))


@pytest.fixture
def live(monkeypatch: pytest.MonkeyPatch) -> None:
    _use_signals(monkeypatch, [CRITICAL_ROOM], SIGNAL_HOUSE)


@pytest.mark.asyncio
async def test_live_push_sends_a_valid_packet_and_records_the_result(live: None) -> None:
    hass = _hass(response={"result": "spoken"})
    status = HvStatus()
    await async_send_briefing(hass, _coordinator(), HvMemory(), status, T0)
    args = hass.services.async_call.call_args
    assert args.args[:2] == ("house_voice", "push_briefing")
    packet = args.args[2]["packet"]
    assert packet["source"] == "indeklima"
    assert packet["lang"] == "da"
    # The house overview goes first, alone, to the fallback speaker. The room follows in its own packet.
    assert [item["status"] for item in packet["items"]] == ["alarm"]
    assert args.args[2]["speakers"] == ["media_player.stue"]
    assert status.results == {"spoken": 1}
    assert status.last_result == "spoken"
    assert status.last_pushed_at == T0


@pytest.mark.asyncio
async def test_dropped_result_is_counted_not_retried(live: None) -> None:
    hass = _hass(response={"result": "dropped_quiet_hours"})
    status = HvStatus()
    await async_send_briefing(hass, _coordinator(), HvMemory(), status, T0)
    assert status.results == {"dropped_quiet_hours": 1}
    assert status.last_error is None
    assert hass.services.async_call.await_count == 1


@pytest.mark.asyncio
async def test_rejected_result_is_recorded_with_the_field(live: None) -> None:
    hass = _hass(response={"result": "rejected", "error": "items[0].status"})
    status = HvStatus()
    await async_send_briefing(hass, _coordinator(), HvMemory(), status, T0)
    assert status.last_result == "rejected"
    assert status.last_error == "items[0].status"


@pytest.mark.asyncio
async def test_unexpected_response_is_recorded_as_an_error(live: None) -> None:
    hass = _hass(response={"something": "else"})
    status = HvStatus()
    await async_send_briefing(hass, _coordinator(), HvMemory(), status, T0)
    assert status.last_result is None
    assert "unexpected response" in (status.last_error or "")


@pytest.mark.asyncio
async def test_missing_service_is_logged_once_and_nothing_is_sent(live: None) -> None:
    hass = _hass(has_service=False)
    status = HvStatus()
    await async_send_briefing(hass, _coordinator(), HvMemory(), status, T0)
    await async_send_briefing(hass, _coordinator(), HvMemory(), status, T0)
    hass.services.async_call.assert_not_called()
    assert status.service_missing_logged is True


@pytest.mark.asyncio
async def test_invalid_packet_is_not_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    _use_signals(monkeypatch, [RoomSignal("Stue", True, "")], NO_HOUSE)
    hass = _hass(response={"result": "spoken"})
    status = HvStatus()
    await async_send_briefing(hass, _coordinator(), HvMemory(), status, T0)
    hass.services.async_call.assert_not_called()
    assert "items[0].text is empty" in (status.last_error or "")


@pytest.mark.asyncio
async def test_no_texts_yet_means_nothing_happens(live: None) -> None:
    hass = _hass(response={"result": "spoken"})
    coordinator = SimpleNamespace(hv_texts={}, rooms=[], data={})
    await async_send_briefing(hass, coordinator, HvMemory(), HvStatus(), T0)
    hass.services.async_call.assert_not_called()
