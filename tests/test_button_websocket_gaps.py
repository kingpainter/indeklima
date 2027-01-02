# VERSION: 4.5.12
"""Coverage tests for button.py (setup, listener wiring) and the websocket.py
error paths and command registration."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from custom_components.indeklima.button import (
    IndeklimaHouseVoiceTestBriefing,
    async_setup_entry,
)
from custom_components.indeklima.house_voice_hello import HouseVoiceHello
from custom_components.indeklima.websocket import (
    async_register_websocket_commands,
    ws_get_climate_data,
    ws_get_room_data,
)


# ── button.py ─────────────────────────────────────────────────────────────────


def _coordinator_with_hello(registered: bool = True) -> SimpleNamespace:
    hello = HouseVoiceHello(MagicMock(), "Indeklima")
    hello.registered = registered
    return SimpleNamespace(hv_hello=hello, hv_status=MagicMock())


def _button(coordinator) -> IndeklimaHouseVoiceTestBriefing:
    button = IndeklimaHouseVoiceTestBriefing(coordinator, SimpleNamespace(entry_id="entry1"))
    button.hass = MagicMock()
    button.async_write_ha_state = MagicMock()
    button.async_on_remove = MagicMock()
    return button


async def test_setup_entry_adds_one_test_briefing_button():
    coordinator = _coordinator_with_hello()
    entry = MagicMock()
    entry.runtime_data = coordinator
    add_entities = MagicMock()

    await async_setup_entry(MagicMock(), entry, add_entities)

    add_entities.assert_called_once()
    (entities,) = add_entities.call_args[0]
    assert len(entities) == 1
    assert isinstance(entities[0], IndeklimaHouseVoiceTestBriefing)


async def test_added_to_hass_listens_for_hello_changes_and_removes_on_unload():
    coordinator = _coordinator_with_hello()
    button = _button(coordinator)

    await button.async_added_to_hass()

    assert len(coordinator.hv_hello._listeners) == 1
    button.async_on_remove.assert_called_once()


async def test_added_to_hass_without_hello_does_not_listen():
    coordinator = SimpleNamespace(hv_hello=None, hv_status=MagicMock())
    button = _button(coordinator)

    await button.async_added_to_hass()

    button.async_on_remove.assert_not_called()


def test_hello_change_writes_the_new_availability():
    button = _button(_coordinator_with_hello())
    button._on_hello_changed()
    button.async_write_ha_state.assert_called_once()


async def test_press_sends_test_briefing_and_logs_the_outcome():
    coordinator = _coordinator_with_hello()
    button = _button(coordinator)
    with patch(
        "custom_components.indeklima.button.async_send_test_briefing",
        new=AsyncMock(return_value="spoken"),
    ) as send, patch("custom_components.indeklima.button._LOGGER") as log:
        await button.async_press()

    send.assert_awaited_once()
    log.info.assert_called_once()
    assert log.info.call_args[0][-1] == "spoken"


# ── websocket.py ──────────────────────────────────────────────────────────────


def _hass_with_coordinator(data: dict) -> MagicMock:
    coordinator = MagicMock()
    coordinator.weather_entity = None
    coordinator.data = data
    entry = MagicMock()
    entry.runtime_data = coordinator
    hass = MagicMock()
    hass.config_entries.async_loaded_entries.return_value = [entry]
    return hass


def test_register_adds_all_websocket_commands():
    hass = MagicMock()
    with patch(
        "custom_components.indeklima.websocket.websocket_api.async_register_command"
    ) as register:
        async_register_websocket_commands(hass)
    assert register.call_count == 3


def test_climate_data_error_is_reported_as_unknown_error():
    # A non-numeric severity makes round() raise inside the handler's try block.
    hass = _hass_with_coordinator({"rooms": {"Stue": {"severity": "x", "status": "good"}}})
    connection = MagicMock()

    ws_get_climate_data(hass, connection, {"id": 7})

    connection.send_result.assert_not_called()
    connection.send_error.assert_called_once()
    assert connection.send_error.call_args[0][1] == "unknown_error"


def test_room_data_error_is_reported_as_unknown_error():
    # A room entry that is not a dict makes _room_payload raise.
    hass = _hass_with_coordinator({"rooms": {"Stue": None}})
    connection = MagicMock()

    ws_get_room_data(hass, connection, {"id": 8, "room_name": "Stue"})

    connection.send_result.assert_not_called()
    connection.send_error.assert_called_once()
    assert connection.send_error.call_args[0][1] == "unknown_error"
