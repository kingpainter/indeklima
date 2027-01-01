# VERSION: 4.5.7
"""Options flow for Indeklima: the menu, the House Voice and weather settings, and the room list."""
from __future__ import annotations

from typing import Any
import copy
import probatio as vol
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import selector
from homeassistant.helpers import entity_registry as er
from .const import CONF_SUMMARY_ENABLED, room_id_taken, CONF_ROOMS, CONF_ROOM_AREA_ID, CONF_ROOM_ID, CONF_ROOM_SPEAKER, CONF_ROOM_PIR, CONF_HV_COOLDOWN_MINUTES, CONF_HV_FALLBACK_SPEAKER, CONF_HV_AI_ENTITY, DEFAULT_HV_COOLDOWN_MINUTES, get_room_id, normalize_room_id, CONF_HUMIDITY_SENSORS, CONF_TEMPERATURE_SENSORS, CONF_CO2_SENSORS, CONF_VOC_SENSORS, CONF_FORMALDEHYDE_SENSORS, CONF_PRESSURE_SENSORS, CONF_PM1_0_SENSORS, CONF_PM2_5_SENSORS, CONF_PM10_0_SENSORS, CONF_MOLD_SENSORS, CONF_WINDOW_SENSORS, CONF_WINDOW_ENTITY, CONF_WINDOW_IS_OUTDOOR, CONF_DEHUMIDIFIER, CONF_DEHUMIDIFIER_LED, CONF_DEHUMIDIFIER_BUTTON, CONF_DEHUMIDIFIER_ON_DURATION, CONF_PM_FILTER_ON_DURATION, CONF_ROOM_LED_CRITICAL_SEVERITY, CONF_QUIET_HOURS_START, CONF_QUIET_HOURS_END, CONF_ROOM_QUIET_HOURS_START, CONF_ROOM_QUIET_HOURS_END, DEFAULT_QUIET_HOURS_START, DEFAULT_QUIET_HOURS_END, CONF_WEATHER_ENTITY, CONF_HUMIDITY_SUMMER_MAX, CONF_HUMIDITY_WINTER_MAX, CONF_CO2_MAX, CONF_VOC_MAX, CONF_FORMALDEHYDE_MAX, DEFAULT_HUMIDITY_SUMMER_MAX, DEFAULT_HUMIDITY_WINTER_MAX, DEFAULT_CO2_MAX, DEFAULT_VOC_MAX, DEFAULT_FORMALDEHYDE_MAX, CONF_PM2_5_MAX_SUMMER, CONF_PM2_5_MAX_WINTER, CONF_PM10_0_MAX_SUMMER, CONF_PM10_0_MAX_WINTER, DEFAULT_PM2_5_MAX_SUMMER, DEFAULT_PM2_5_MAX_WINTER, DEFAULT_PM10_0_MAX_SUMMER, DEFAULT_PM10_0_MAX_WINTER
from .schemas import get_room_schema
from .house_voice_hello import HV_STATE_ENTITY


def _speaker_needed(hass: HomeAssistant, room_name: str, chosen: Any) -> bool:
    """True when the room's area has more than one online House Voice speaker and no speaker is chosen.

    Speakers are matched to a room by area name, as in house_voice.py. Then the user must choose
    one in the options flow (contract v2.5, decision 19).
    """
    if chosen and isinstance(chosen, str) and "." in chosen:
        return False
    key = str(room_name or "").strip().casefold()
    state = hass.states.get(HV_STATE_ENTITY)
    if not key or state is None:
        return False
    online = [
        s
        for s in (state.attributes.get("speakers") or [])
        if isinstance(s, dict)
        and s.get("online") is True
        and str(s.get("area") or "").strip().casefold() == key
    ]
    return len(online) > 1


class IndeklimaOptionsFlow(config_entries.OptionsFlow):
    """Handle options flow for Indeklima."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        self._config_entry = config_entry
        self._rooms = copy.deepcopy(list(config_entry.data.get(CONF_ROOMS, [])))
        self._room_action: str = ""
        self._selected_room_idx: int | None = None
        self._temp_window_sensors: list[str] = []
        self._temp_room_config: dict[str, Any] = {}

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> config_entries.ConfigFlowResult:
        """Manage the options."""
        return await self.async_step_main_menu()

    async def async_step_main_menu(self, user_input: dict[str, Any] | None = None) -> config_entries.ConfigFlowResult:
        """Main options menu."""
        if user_input is not None:
            menu_choice = user_input.get("menu")
            
            if menu_choice == "thresholds":
                return await self.async_step_thresholds()
            elif menu_choice == "rooms":
                return await self.async_step_room_list()
            elif menu_choice == "weather":
                return await self.async_step_weather_config()
            elif menu_choice == "quiet_hours":
                return await self.async_step_quiet_hours()
            elif menu_choice == "voice":
                return await self.async_step_voice()
            elif menu_choice == "ai":
                return await self.async_step_ai()
            elif menu_choice == "summary":
                return await self.async_step_summary()

        return self.async_show_form(
            step_id="main_menu",
            data_schema=vol.Schema({
                vol.Required("menu"): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=["thresholds", "rooms", "weather", "quiet_hours", "voice", "ai", "summary"],
                        translation_key="options_main_menu",
                        mode=selector.SelectSelectorMode.LIST,
                    )
                ),
            }),
        )

    async def async_step_quiet_hours(self, user_input: dict[str, Any] | None = None) -> config_entries.ConfigFlowResult:
        """Configure global quiet hours for automatic dehumidifier control.

        Individual rooms may override these via their own room configuration.
        """
        if user_input is not None:
            return self.async_create_entry(title="", data={**self._config_entry.options, **user_input})

        return self.async_show_form(
            step_id="quiet_hours",
            data_schema=vol.Schema({
                vol.Optional(
                    CONF_QUIET_HOURS_START,
                    default=self._config_entry.options.get(CONF_QUIET_HOURS_START, DEFAULT_QUIET_HOURS_START),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=0, max=23, step=1, mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(
                    CONF_QUIET_HOURS_END,
                    default=self._config_entry.options.get(CONF_QUIET_HOURS_END, DEFAULT_QUIET_HOURS_END),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=0, max=23, step=1, mode=selector.NumberSelectorMode.BOX)
                ),
            }),
        )

    async def async_step_voice(self, user_input: dict[str, Any] | None = None) -> config_entries.ConfigFlowResult:
        """Hub fallback speaker for House Voice briefings.

        Used when a room has no online speaker, or nobody is in the room. Rooms set their own speaker in the room settings.
        """
        if user_input is not None:
            options = {**self._config_entry.options, **user_input}
            if not user_input.get(CONF_HV_FALLBACK_SPEAKER):
                # A cleared selector is missing from user_input, so the old speaker would stay. Remove it.
                options.pop(CONF_HV_FALLBACK_SPEAKER, None)
            return self.async_create_entry(title="", data=options)

        return self.async_show_form(
            step_id="voice",
            data_schema=vol.Schema({
                vol.Optional(
                    CONF_HV_FALLBACK_SPEAKER,
                    description={"suggested_value": self._config_entry.options.get(CONF_HV_FALLBACK_SPEAKER)},
                ): selector.EntitySelector(selector.EntitySelectorConfig(domain=["media_player"])),
                vol.Optional(
                    CONF_HV_COOLDOWN_MINUTES,
                    default=self._config_entry.options.get(CONF_HV_COOLDOWN_MINUTES, DEFAULT_HV_COOLDOWN_MINUTES),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=15, max=720, step=15, unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX)
                ),
            }),
        )

    async def async_step_ai(self, user_input: dict[str, Any] | None = None) -> config_entries.ConfigFlowResult:
        """Optional AI for House Voice speech. Empty means off, and Indeklima works the same without it."""
        if user_input is not None:
            options = {**self._config_entry.options, **user_input}
            if not user_input.get(CONF_HV_AI_ENTITY):
                # A cleared selector is missing from user_input, so the old choice would stay. Remove it.
                options.pop(CONF_HV_AI_ENTITY, None)
            return self.async_create_entry(title="", data=options)

        return self.async_show_form(
            step_id="ai",
            data_schema=vol.Schema({
                vol.Optional(
                    CONF_HV_AI_ENTITY,
                    description={"suggested_value": self._config_entry.options.get(CONF_HV_AI_ENTITY)},
                ): selector.EntitySelector(selector.EntitySelectorConfig(domain=["ai_task"])),
            }),
        )

    async def async_step_summary(self, user_input: dict[str, Any] | None = None) -> config_entries.ConfigFlowResult:
        """Turn the daily 20:00 notification on or off. The house status switch is not affected."""
        if user_input is not None:
            return self.async_create_entry(title="", data={**self._config_entry.options, **user_input})

        return self.async_show_form(
            step_id="summary",
            data_schema=vol.Schema({
                vol.Optional(
                    CONF_SUMMARY_ENABLED,
                    default=self._config_entry.options.get(CONF_SUMMARY_ENABLED, True),
                ): selector.BooleanSelector(),
            }),
        )

    async def async_step_thresholds(self, user_input: dict[str, Any] | None = None) -> config_entries.ConfigFlowResult:
        """Configure thresholds."""
        if user_input is not None:
            return self.async_create_entry(title="", data={**self._config_entry.options, **user_input})

        return self.async_show_form(
            step_id="thresholds",
            data_schema=vol.Schema({
                vol.Optional(CONF_HUMIDITY_SUMMER_MAX, default=self._config_entry.options.get(CONF_HUMIDITY_SUMMER_MAX, DEFAULT_HUMIDITY_SUMMER_MAX)): vol.All(vol.Coerce(int), vol.Range(min=40, max=80)),
                vol.Optional(CONF_HUMIDITY_WINTER_MAX, default=self._config_entry.options.get(CONF_HUMIDITY_WINTER_MAX, DEFAULT_HUMIDITY_WINTER_MAX)): vol.All(vol.Coerce(int), vol.Range(min=30, max=70)),
                vol.Optional(CONF_CO2_MAX, default=self._config_entry.options.get(CONF_CO2_MAX, DEFAULT_CO2_MAX)): vol.All(vol.Coerce(int), vol.Range(min=800, max=2000)),
                vol.Optional(CONF_VOC_MAX, default=self._config_entry.options.get(CONF_VOC_MAX, DEFAULT_VOC_MAX)): vol.All(vol.Coerce(float), vol.Range(min=0.1, max=10.0)),
                vol.Optional(CONF_FORMALDEHYDE_MAX, default=self._config_entry.options.get(CONF_FORMALDEHYDE_MAX, DEFAULT_FORMALDEHYDE_MAX)): vol.All(vol.Coerce(float), vol.Range(min=0.05, max=0.5)),
                vol.Optional(CONF_PM2_5_MAX_SUMMER, default=self._config_entry.options.get(CONF_PM2_5_MAX_SUMMER, DEFAULT_PM2_5_MAX_SUMMER)): vol.All(vol.Coerce(int), vol.Range(min=5, max=50)),
                vol.Optional(CONF_PM2_5_MAX_WINTER, default=self._config_entry.options.get(CONF_PM2_5_MAX_WINTER, DEFAULT_PM2_5_MAX_WINTER)): vol.All(vol.Coerce(int), vol.Range(min=5, max=50)),
                vol.Optional(CONF_PM10_0_MAX_SUMMER, default=self._config_entry.options.get(CONF_PM10_0_MAX_SUMMER, DEFAULT_PM10_0_MAX_SUMMER)): vol.All(vol.Coerce(int), vol.Range(min=20, max=100)),
                vol.Optional(CONF_PM10_0_MAX_WINTER, default=self._config_entry.options.get(CONF_PM10_0_MAX_WINTER, DEFAULT_PM10_0_MAX_WINTER)): vol.All(vol.Coerce(int), vol.Range(min=20, max=100)),
            }),
        )

    def _selected_index(self) -> int:
        """Return the selected room index; set by the room list before edit steps run."""
        if self._selected_room_idx is None:
            raise HomeAssistantError("No room is selected")
        return self._selected_room_idx

    async def async_step_room_list(self, user_input: dict[str, Any] | None = None) -> config_entries.ConfigFlowResult:
        """Show list of rooms with actions."""
        if user_input is not None:
            action = str(user_input.get("action") or "")
            if action == "add":
                return await self.async_step_add_room()
            if action in ("edit", "delete"):
                self._room_action = action
                return await self.async_step_pick_room()
            if action == "done":
                return await self.async_step_main_menu()

        return self.async_show_form(
            step_id="room_list",
            data_schema=vol.Schema({
                vol.Required("action"): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=["add", "edit", "delete", "done"],
                        translation_key="room_list_action",
                        mode=selector.SelectSelectorMode.LIST,
                    )
                ),
            }),
        )

    async def async_step_pick_room(self, user_input: dict[str, Any] | None = None) -> config_entries.ConfigFlowResult:
        """Choose which room to edit or delete."""
        if user_input is not None:
            idx = int(user_input["room"])
            if self._room_action == "edit":
                self._selected_room_idx = idx
                return await self.async_step_edit_room()
            self._rooms.pop(idx)
            self.hass.config_entries.async_update_entry(
                self._config_entry,
                data={**self._config_entry.data, CONF_ROOMS: self._rooms},
            )
            # Reload is triggered automatically by the update listener
            return await self.async_step_room_list()

        if not self._rooms:
            return await self.async_step_room_list()

        return self.async_show_form(
            step_id="pick_room",
            data_schema=vol.Schema({
                vol.Required("room"): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[
                            selector.SelectOptionDict(label=room["name"], value=str(idx))
                            for idx, room in enumerate(self._rooms)
                        ],
                        mode=selector.SelectSelectorMode.LIST,
                    )
                ),
            }),
        )

    async def async_step_add_room(self, user_input: dict[str, Any] | None = None) -> config_entries.ConfigFlowResult:
        """Add a new room - step 1."""
        if user_input is not None:
            if _speaker_needed(self.hass, user_input["name"], user_input.get(CONF_ROOM_SPEAKER)):
                return self.async_show_form(
                    step_id="add_room",
                    data_schema=self._get_room_schema(user_input),
                    errors={"base": "speaker_required"},
                )
            room_id = normalize_room_id(user_input["name"])
            if room_id_taken(self._rooms, room_id):
                return self.async_show_form(
                    step_id="add_room",
                    data_schema=self._get_room_schema(user_input),
                    errors={"base": "room_exists"},
                )
            self._temp_room_config = {"name": user_input["name"]}
            self._temp_room_config[CONF_ROOM_ID] = room_id
            if area := user_input.get(CONF_ROOM_AREA_ID):
                self._temp_room_config[CONF_ROOM_AREA_ID] = area
            # House Voice speaker override and presence sensor (both optional)
            for key in [CONF_ROOM_SPEAKER, CONF_ROOM_PIR]:
                val = user_input.get(key)
                if val and isinstance(val, str) and "." in val:
                    self._temp_room_config[key] = val
            
            for key in [CONF_HUMIDITY_SENSORS, CONF_TEMPERATURE_SENSORS, CONF_CO2_SENSORS, CONF_VOC_SENSORS, CONF_FORMALDEHYDE_SENSORS, CONF_PRESSURE_SENSORS, CONF_PM1_0_SENSORS, CONF_PM2_5_SENSORS, CONF_PM10_0_SENSORS, CONF_MOLD_SENSORS]:
                val = user_input.get(key)
                if val:
                    self._temp_room_config[key] = val if isinstance(val, list) else [val]
            
            for key in [CONF_DEHUMIDIFIER, CONF_DEHUMIDIFIER_LED, CONF_DEHUMIDIFIER_BUTTON]:
                val = user_input.get(key)
                if val and isinstance(val, str) and "." in val:
                    self._temp_room_config[key] = val

            for key in [CONF_DEHUMIDIFIER_ON_DURATION, CONF_PM_FILTER_ON_DURATION, CONF_ROOM_QUIET_HOURS_START, CONF_ROOM_QUIET_HOURS_END, CONF_ROOM_LED_CRITICAL_SEVERITY]:
                val = user_input.get(key)
                if val is not None:
                    self._temp_room_config[key] = val
            
            self._temp_window_sensors = user_input.get(CONF_WINDOW_SENSORS, [])
            
            if self._temp_window_sensors:
                return await self.async_step_add_room_windows()
            else:
                self._rooms.append(self._temp_room_config)
                await self._save_and_reload()
                return await self.async_step_room_list()

        return self.async_show_form(step_id="add_room", data_schema=self._get_room_schema())

    async def async_step_add_room_windows(self, user_input: dict[str, Any] | None = None) -> config_entries.ConfigFlowResult:
        """Configure windows for new room."""
        if user_input is not None:
            window_config = []
            for entity_id in self._temp_window_sensors:
                is_outdoor = user_input.get(f"outdoor_{entity_id}", True)
                window_config.append({CONF_WINDOW_ENTITY: entity_id, CONF_WINDOW_IS_OUTDOOR: is_outdoor})
            
            self._temp_room_config[CONF_WINDOW_SENSORS] = window_config
            self._rooms.append(self._temp_room_config)
            await self._save_and_reload()
            return await self.async_step_room_list()
        
        return self.async_show_form(
            step_id="add_room_windows",
            data_schema=self._get_window_schema(self._temp_window_sensors)
        )

    async def async_step_edit_room(self, user_input: dict[str, Any] | None = None) -> config_entries.ConfigFlowResult:
        """Edit an existing room - step 1."""
        if user_input is not None:
            if _speaker_needed(self.hass, user_input["name"], user_input.get(CONF_ROOM_SPEAKER)):
                return self.async_show_form(
                    step_id="edit_room",
                    data_schema=self._get_room_schema(user_input),
                    errors={"base": "speaker_required"},
                )
            self._temp_room_config = {"name": user_input["name"]}
            # House Voice speaker override and presence sensor (both optional)
            for key in [CONF_ROOM_SPEAKER, CONF_ROOM_PIR]:
                val = user_input.get(key)
                if val and isinstance(val, str) and "." in val:
                    self._temp_room_config[key] = val
            # Renaming keeps the stored room ID, so entities and devices keep their IDs
            self._temp_room_config[CONF_ROOM_ID] = get_room_id(self._rooms[self._selected_index()])
            if area := user_input.get(CONF_ROOM_AREA_ID):
                self._temp_room_config[CONF_ROOM_AREA_ID] = area
            
            for key in [CONF_HUMIDITY_SENSORS, CONF_TEMPERATURE_SENSORS, CONF_CO2_SENSORS, CONF_VOC_SENSORS, CONF_FORMALDEHYDE_SENSORS, CONF_PRESSURE_SENSORS, CONF_PM1_0_SENSORS, CONF_PM2_5_SENSORS, CONF_PM10_0_SENSORS, CONF_MOLD_SENSORS]:
                val = user_input.get(key)
                if val:
                    self._temp_room_config[key] = val if isinstance(val, list) else [val]
            
            for key in [CONF_DEHUMIDIFIER, CONF_DEHUMIDIFIER_LED, CONF_DEHUMIDIFIER_BUTTON]:
                val = user_input.get(key)
                if val and isinstance(val, str) and "." in val:
                    self._temp_room_config[key] = val

            for key in [CONF_DEHUMIDIFIER_ON_DURATION, CONF_PM_FILTER_ON_DURATION, CONF_ROOM_QUIET_HOURS_START, CONF_ROOM_QUIET_HOURS_END, CONF_ROOM_LED_CRITICAL_SEVERITY]:
                val = user_input.get(key)
                if val is not None:
                    self._temp_room_config[key] = val
            
            self._temp_window_sensors = user_input.get(CONF_WINDOW_SENSORS, [])
            
            if self._temp_window_sensors:
                return await self.async_step_edit_room_windows()
            else:
                self._rooms[self._selected_index()] = self._temp_room_config
                await self._save_and_reload()
                return await self.async_step_room_list()

        current_room = self._rooms[self._selected_index()]
        return self.async_show_form(step_id="edit_room", data_schema=self._get_room_schema(current_room))

    async def async_step_edit_room_windows(self, user_input: dict[str, Any] | None = None) -> config_entries.ConfigFlowResult:
        """Configure windows for existing room."""
        if user_input is not None:
            window_config = []
            for entity_id in self._temp_window_sensors:
                is_outdoor = user_input.get(f"outdoor_{entity_id}", True)
                window_config.append({CONF_WINDOW_ENTITY: entity_id, CONF_WINDOW_IS_OUTDOOR: is_outdoor})
            
            self._temp_room_config[CONF_WINDOW_SENSORS] = window_config
            self._rooms[self._selected_index()] = self._temp_room_config
            await self._save_and_reload()
            return await self.async_step_room_list()
        
        old_room = self._rooms[self._selected_index()]
        old_windows = old_room.get(CONF_WINDOW_SENSORS, [])
        existing_config = {}
        if old_windows and isinstance(old_windows[0], dict):
            existing_config = {w[CONF_WINDOW_ENTITY]: w[CONF_WINDOW_IS_OUTDOOR] for w in old_windows}
        
        return self.async_show_form(
            step_id="edit_room_windows",
            data_schema=self._get_window_schema(self._temp_window_sensors, existing_config)
        )

    async def async_step_weather_config(self, user_input: dict[str, Any] | None = None) -> config_entries.ConfigFlowResult:
        """Configure weather integration."""
        if user_input is not None:
            return self.async_create_entry(title="", data={**self._config_entry.options, **user_input})

        return self.async_show_form(
            step_id="weather_config",
            data_schema=vol.Schema({
                vol.Optional(CONF_WEATHER_ENTITY, default=self._config_entry.options.get(CONF_WEATHER_ENTITY)): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain=["weather"])
                ),
            }),
        )

    def _get_room_schema(self, defaults: dict[str, Any] | None = None) -> vol.Schema:
        """Get the room schema (delegates to the config flow so both flows stay in sync)."""
        return get_room_schema(defaults)

    def _get_window_schema(self, window_entities: list[str], existing_config: dict[str, bool] | None = None) -> vol.Schema:
        """Get schema for window configuration."""
        existing_config = existing_config or {}
        schema_dict = {}
        entity_reg = er.async_get(self.hass)
        
        for entity_id in window_entities:
            entity = entity_reg.async_get(entity_id)
            default_value = existing_config.get(entity_id, True)
            schema_dict[vol.Optional(f"outdoor_{entity_id}", default=default_value)] = selector.BooleanSelector()
        
        return vol.Schema(schema_dict)

    async def _save_and_reload(self) -> None:
        """Save configuration and schedule reload."""
        self.hass.config_entries.async_update_entry(
            self._config_entry,
            data={**self._config_entry.data, CONF_ROOMS: self._rooms},
        )
        # Reload is triggered automatically by the update listener
        # registered in async_setup_entry via entry.add_update_listener
