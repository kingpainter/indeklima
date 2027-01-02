# VERSION: 4.5.11
"""Coverage tests for config_flow.py: the House Voice speaker check, the first
room step of the config flow, the room schema defaults, the options menu and
the room add/edit branches for speakers, areas, sensors and devices."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import voluptuous as vol

from custom_components.indeklima.const import (
    CONF_CO2_SENSORS,
    CONF_DEHUMIDIFIER,
    CONF_DEHUMIDIFIER_BUTTON,
    CONF_DEHUMIDIFIER_LED,
    CONF_DEHUMIDIFIER_ON_DURATION,
    CONF_HUMIDITY_SENSORS,
    CONF_HV_FALLBACK_SPEAKER,
    CONF_PM_FILTER_DEVICE,
    CONF_ROOM_AREA_ID,
    CONF_ROOM_PIR,
    CONF_ROOM_SPEAKER,
    CONF_WINDOW_ENTITY,
    CONF_WINDOW_IS_OUTDOOR,
    CONF_WINDOW_SENSORS,
)
from custom_components.indeklima.config_flow import (
    IndeklimaConfigFlow,
    IndeklimaOptionsFlow,
    _speaker_needed,
)

PATCH_NEEDED = "custom_components.indeklima.options_flow._speaker_needed"


# ── Helpers ───────────────────────────────────────────────────────────────────


def _speaker_hass(speakers: list | None = None, present: bool = True) -> MagicMock:
    hass = MagicMock()
    state = MagicMock()
    state.attributes = {"speakers": speakers or []}
    hass.states.get = MagicMock(return_value=state if present else None)
    return hass


def _speaker(area: str, online: bool = True) -> dict:
    return {"area": area, "online": online}


def _config_flow(hass: MagicMock) -> IndeklimaConfigFlow:
    flow = IndeklimaConfigFlow()
    flow.hass = hass
    return flow


def _options_flow(hass: MagicMock, entry: MagicMock) -> IndeklimaOptionsFlow:
    flow = IndeklimaOptionsFlow(entry)
    flow.hass = hass
    return flow


def _default_of(schema: vol.Schema, name: str):
    for key in schema.schema:
        if getattr(key, "schema", None) == name:
            return key.default()
    raise AssertionError(f"{name} not in schema")


# ── _speaker_needed ───────────────────────────────────────────────────────────


def test_chosen_speaker_means_no_choice_is_needed():
    assert _speaker_needed(_speaker_hass([_speaker("Stue")] * 2), "Stue", "media_player.x") is False


def test_no_house_voice_state_means_no_choice_is_needed():
    assert _speaker_needed(_speaker_hass(present=False), "Stue", None) is False


def test_empty_room_name_means_no_choice_is_needed():
    assert _speaker_needed(_speaker_hass([_speaker("")] * 2), "", None) is False


def test_two_online_speakers_in_the_room_area_need_a_choice():
    hass = _speaker_hass([_speaker("Stue"), _speaker(" stue ")])
    assert _speaker_needed(hass, "Stue", None) is True


def test_one_online_speaker_does_not_need_a_choice():
    hass = _speaker_hass([_speaker("Stue"), _speaker("Stue", online=False)])
    assert _speaker_needed(hass, "Stue", None) is False


def test_speakers_in_other_areas_and_bad_entries_are_ignored():
    hass = _speaker_hass(["junk", _speaker("K\u00f8kken"), _speaker("K\u00f8kken")])
    assert _speaker_needed(hass, "Stue", None) is False


# ── ConfigFlow: first room step ───────────────────────────────────────────────


async def test_config_room_step_stores_area_sensors_devices_and_duration():
    flow = _config_flow(MagicMock())
    flow.async_step_room_menu = AsyncMock(return_value={"step_id": "room_menu"})

    result = await flow.async_step_room_config({
        "name": "Bad",
        CONF_ROOM_AREA_ID: "area_bad",
        CONF_HUMIDITY_SENSORS: "sensor.bad_humidity",
        CONF_DEHUMIDIFIER: "switch.affugter",
        CONF_DEHUMIDIFIER_LED: "light.bad_led",
        CONF_DEHUMIDIFIER_BUTTON: "event.bad_button",
        CONF_DEHUMIDIFIER_ON_DURATION: 30,
        CONF_WINDOW_SENSORS: [],
    })

    assert result == {"step_id": "room_menu"}
    stored = flow.rooms[-1]
    assert stored[CONF_ROOM_AREA_ID] == "area_bad"
    assert stored[CONF_HUMIDITY_SENSORS] == ["sensor.bad_humidity"]
    assert stored[CONF_DEHUMIDIFIER] == "switch.affugter"
    assert stored[CONF_DEHUMIDIFIER_LED] == "light.bad_led"
    assert stored[CONF_DEHUMIDIFIER_BUTTON] == "event.bad_button"
    assert stored[CONF_DEHUMIDIFIER_ON_DURATION] == 30


# ── Schema defaults ───────────────────────────────────────────────────────────


def test_room_schema_uses_existing_devices_and_window_dicts_as_defaults():
    schema = IndeklimaConfigFlow._get_room_schema({
        CONF_WINDOW_SENSORS: [{CONF_WINDOW_ENTITY: "binary_sensor.a", CONF_WINDOW_IS_OUTDOOR: True}],
        CONF_DEHUMIDIFIER: "switch.d",
        CONF_DEHUMIDIFIER_LED: "light.l",
        CONF_DEHUMIDIFIER_BUTTON: "event.b",
        CONF_PM_FILTER_DEVICE: "switch.pm",
    })
    assert isinstance(schema, vol.Schema)
    assert _default_of(schema, CONF_DEHUMIDIFIER) == "switch.d"
    assert _default_of(schema, CONF_DEHUMIDIFIER_LED) == "light.l"
    assert _default_of(schema, CONF_DEHUMIDIFIER_BUTTON) == "event.b"
    assert _default_of(schema, CONF_PM_FILTER_DEVICE) == "switch.pm"


# ── Options flow: menu, voice form, factory ───────────────────────────────────


async def test_options_factory_returns_options_flow():
    entry = MagicMock()
    flow = IndeklimaConfigFlow.async_get_options_flow(entry)
    assert isinstance(flow, IndeklimaOptionsFlow)


async def test_options_init_shows_main_menu(mock_hass, mock_entry):
    flow = _options_flow(mock_hass, mock_entry)
    result = await flow.async_step_init()
    assert result["step_id"] == "main_menu"


async def test_main_menu_routes_weather_and_voice(mock_hass, mock_entry):
    flow = _options_flow(mock_hass, mock_entry)
    flow.async_step_weather_config = AsyncMock(return_value={"step_id": "weather"})
    flow.async_step_voice = AsyncMock(return_value={"step_id": "voice"})

    assert await flow.async_step_main_menu({"menu": "weather"}) == {"step_id": "weather"}
    assert await flow.async_step_main_menu({"menu": "voice"}) == {"step_id": "voice"}


async def test_voice_step_without_input_shows_form(mock_hass, mock_entry):
    flow = _options_flow(mock_hass, mock_entry)
    result = await flow.async_step_voice()
    assert result["step_id"] == "voice"


async def test_voice_step_with_cleared_speaker_removes_it(mock_hass, mock_entry):
    mock_entry.options = {**mock_entry.options, CONF_HV_FALLBACK_SPEAKER: "media_player.old"}
    flow = _options_flow(mock_hass, mock_entry)
    result = await flow.async_step_voice({})
    assert CONF_HV_FALLBACK_SPEAKER not in result["data"]


# ── Options flow: add room branches ───────────────────────────────────────────


async def test_add_room_asks_for_speaker_when_several_are_online(mock_hass, mock_entry):
    flow = _options_flow(mock_hass, mock_entry)
    with patch(PATCH_NEEDED, return_value=True):
        result = await flow.async_step_add_room({"name": "Stue"})
    assert result["step_id"] == "add_room"
    assert result["errors"] == {"base": "speaker_required"}


async def test_add_room_stores_area_speaker_presence_and_devices(mock_hass, mock_entry):
    flow = _options_flow(mock_hass, mock_entry)
    with patch(PATCH_NEEDED, return_value=False):
        result = await flow.async_step_add_room({
            "name": "Bad",
            CONF_ROOM_AREA_ID: "area_bad",
            CONF_ROOM_SPEAKER: "media_player.bad",
            CONF_ROOM_PIR: "binary_sensor.bad_pir",
            CONF_HUMIDITY_SENSORS: "sensor.bad_humidity",
            CONF_DEHUMIDIFIER: "switch.affugter",
        })
    assert result["step_id"] == "room_list"
    added = flow._rooms[-1]
    assert added[CONF_ROOM_AREA_ID] == "area_bad"
    assert added[CONF_ROOM_SPEAKER] == "media_player.bad"
    assert added[CONF_ROOM_PIR] == "binary_sensor.bad_pir"
    assert added[CONF_HUMIDITY_SENSORS] == ["sensor.bad_humidity"]
    assert added[CONF_DEHUMIDIFIER] == "switch.affugter"


# ── Options flow: edit room branches ──────────────────────────────────────────


async def test_edit_room_asks_for_speaker_when_several_are_online(mock_hass, mock_entry):
    flow = _options_flow(mock_hass, mock_entry)
    flow._selected_room_idx = 0
    name = flow._rooms[0]["name"]
    with patch(PATCH_NEEDED, return_value=True):
        result = await flow.async_step_edit_room({"name": name})
    assert result["step_id"] == "edit_room"
    assert result["errors"] == {"base": "speaker_required"}


async def test_edit_room_stores_speaker_presence_area_and_devices(mock_hass, mock_entry):
    flow = _options_flow(mock_hass, mock_entry)
    flow._selected_room_idx = 0
    name = flow._rooms[0]["name"]
    with patch(PATCH_NEEDED, return_value=False):
        result = await flow.async_step_edit_room({
            "name": name,
            CONF_ROOM_SPEAKER: "media_player.s",
            CONF_ROOM_PIR: "binary_sensor.p",
            CONF_ROOM_AREA_ID: "area_x",
            CONF_HUMIDITY_SENSORS: "sensor.h",
            CONF_CO2_SENSORS: ["sensor.co2"],
            CONF_DEHUMIDIFIER: "switch.d",
        })
    assert result["step_id"] == "room_list"
    edited = flow._rooms[0]
    assert edited[CONF_ROOM_SPEAKER] == "media_player.s"
    assert edited[CONF_ROOM_PIR] == "binary_sensor.p"
    assert edited[CONF_ROOM_AREA_ID] == "area_x"
    assert edited[CONF_HUMIDITY_SENSORS] == ["sensor.h"]
    assert edited[CONF_CO2_SENSORS] == ["sensor.co2"]
    assert edited[CONF_DEHUMIDIFIER] == "switch.d"


async def test_edit_room_with_windows_moves_to_window_step(mock_hass, mock_entry):
    flow = _options_flow(mock_hass, mock_entry)
    flow._selected_room_idx = 0
    name = flow._rooms[0]["name"]
    flow.async_step_edit_room_windows = AsyncMock(return_value={"step_id": "edit_room_windows"})
    with patch(PATCH_NEEDED, return_value=False):
        result = await flow.async_step_edit_room({
            "name": name,
            CONF_WINDOW_SENSORS: ["binary_sensor.stue_vindue"],
        })
    assert result == {"step_id": "edit_room_windows"}
