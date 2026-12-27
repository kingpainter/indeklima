# VERSION: 3.0.0
"""Config flow for Indeklima integration.

Version: 2.19.1
"""
from __future__ import annotations

import logging
from typing import Any
import copy

import probatio as vol

from homeassistant import config_entries
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector
from homeassistant.helpers import entity_registry as er

from .const import (
    DOMAIN,
    CONF_ROOMS,
    CONF_ROOM_AREA_ID,
    CONF_ROOM_ID,
    CONF_ROOM_SPEAKER,
    CONF_ROOM_PIR,
    CONF_HV_COOLDOWN_MINUTES,
    CONF_HV_FALLBACK_SPEAKER,
    DEFAULT_HV_COOLDOWN_MINUTES,
    get_room_id,
    normalize_room_id,
    CONF_HUMIDITY_SENSORS,
    CONF_TEMPERATURE_SENSORS,
    CONF_CO2_SENSORS,
    CONF_VOC_SENSORS,
    CONF_FORMALDEHYDE_SENSORS,
    CONF_PRESSURE_SENSORS,
    CONF_PM1_0_SENSORS,
    CONF_PM2_5_SENSORS,
    CONF_PM10_0_SENSORS,
    CONF_PM2_5_MAX,
    CONF_PM10_0_MAX,
    CONF_MOLD_SENSORS,
    CONF_WINDOW_SENSORS,
    CONF_WINDOW_ENTITY,
    CONF_WINDOW_IS_OUTDOOR,
    CONF_DEHUMIDIFIER,
    CONF_DEHUMIDIFIER_LED,
    CONF_DEHUMIDIFIER_BUTTON,
    CONF_DEHUMIDIFIER_ON_DURATION,
    DEFAULT_DEHUMIDIFIER_ON_DURATION,
    CONF_PM_FILTER_DEVICE,
    CONF_PM_FILTER_ON_DURATION,
    DEFAULT_PM_FILTER_ON_DURATION,
    CONF_ROOM_LED_CRITICAL_SEVERITY,
    DEFAULT_LED_CRITICAL_SEVERITY,
    CONF_QUIET_HOURS_START,
    CONF_QUIET_HOURS_END,
    CONF_ROOM_QUIET_HOURS_START,
    CONF_ROOM_QUIET_HOURS_END,
    DEFAULT_QUIET_HOURS_START,
    DEFAULT_QUIET_HOURS_END,
    CONF_WEATHER_ENTITY,
    CONF_HUMIDITY_SUMMER_MAX,
    CONF_HUMIDITY_WINTER_MAX,
    CONF_CO2_MAX,
    CONF_VOC_MAX,
    CONF_FORMALDEHYDE_MAX,
    DEFAULT_HUMIDITY_SUMMER_MAX,
    DEFAULT_HUMIDITY_WINTER_MAX,
    DEFAULT_CO2_MAX,
    DEFAULT_VOC_MAX,
    DEFAULT_FORMALDEHYDE_MAX,
    DEFAULT_PM2_5_MAX,
    DEFAULT_PM10_0_MAX,
    CONF_PM2_5_MAX_SUMMER,
    CONF_PM2_5_MAX_WINTER,
    CONF_PM10_0_MAX_SUMMER,
    CONF_PM10_0_MAX_WINTER,
    DEFAULT_PM2_5_MAX_SUMMER,
    DEFAULT_PM2_5_MAX_WINTER,
    DEFAULT_PM10_0_MAX_SUMMER,
    DEFAULT_PM10_0_MAX_WINTER,
)

_LOGGER = logging.getLogger(__name__)


def _speaker_needed(hass: HomeAssistant, room_name: str, chosen: Any) -> bool:
    """True when the room's area has more than one online House Voice speaker and no speaker is chosen.

    Speakers are matched to a room by area name, as in house_voice.py. Then the user must choose
    one in the options flow (contract v2.5, decision 19).
    """
    if chosen and isinstance(chosen, str) and "." in chosen:
        return False
    key = str(room_name or "").strip().casefold()
    state = hass.states.get("sensor.house_voice_state")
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


class IndeklimaConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Indeklima."""

    VERSION = 2

    def __init__(self) -> None:
        """Initialize the config flow."""
        self.rooms: list[dict[str, Any]] = []
        self._name: str = "Indeklima"
        self._temp_window_sensors: list[str] = []
        self._temp_room_config: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the initial step."""
        if user_input is not None:
            await self.async_set_unique_id("indeklima")
            self._abort_if_unique_id_configured()
            
            self._name = user_input.get("name", "Indeklima")
            return await self.async_step_room_menu()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Optional("name", default="Indeklima"): str,
            }),
        )

    async def async_step_room_menu(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Room management menu."""
        errors: dict[str, str] = {}

        if user_input is not None:
            action = str(user_input.get("action") or "")
            
            if action == "add":
                return await self.async_step_room_config()
            elif action == "done":
                if not self.rooms:
                    errors["base"] = "no_rooms"
                else:
                    return self.async_create_entry(
                        title=self._name,
                        data={CONF_ROOMS: self.rooms},
                        options={
                            CONF_HUMIDITY_SUMMER_MAX: DEFAULT_HUMIDITY_SUMMER_MAX,
                            CONF_HUMIDITY_WINTER_MAX: DEFAULT_HUMIDITY_WINTER_MAX,
                            CONF_CO2_MAX: DEFAULT_CO2_MAX,
                            CONF_VOC_MAX: DEFAULT_VOC_MAX,
                            CONF_FORMALDEHYDE_MAX: DEFAULT_FORMALDEHYDE_MAX,
                            CONF_PM2_5_MAX: DEFAULT_PM2_5_MAX,
                            CONF_PM10_0_MAX: DEFAULT_PM10_0_MAX,
                            CONF_WEATHER_ENTITY: None,
                            CONF_QUIET_HOURS_START: DEFAULT_QUIET_HOURS_START,
                            CONF_QUIET_HOURS_END: DEFAULT_QUIET_HOURS_END,
                        },
                    )

        rooms_text = "\n".join([f"{r['name']}" for r in self.rooms]) if self.rooms else "Ingen rum tilf\u00f8jet"

        return self.async_show_form(
            step_id="room_menu",
            data_schema=vol.Schema({
                vol.Required("action", default="add" if not self.rooms else "done"): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[
                            selector.SelectOptionDict(label="Tilf\u00f8j nyt rum", value="add"),
                            selector.SelectOptionDict(label="F\u00e6rdig - Gem konfiguration", value="done"),
                        ],
                        mode=selector.SelectSelectorMode.LIST,
                    )
                ),
            }),
            description_placeholders={"rooms": rooms_text},
            errors=errors,
        )

    async def async_step_room_config(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Configure a room - step 1: basic info."""
        if user_input is not None:
            self._temp_room_config = {"name": user_input["name"]}
            self._temp_room_config[CONF_ROOM_ID] = normalize_room_id(user_input["name"])
            if area := user_input.get(CONF_ROOM_AREA_ID):
                self._temp_room_config[CONF_ROOM_AREA_ID] = area
            
            # Store basic sensors
            for key in [CONF_HUMIDITY_SENSORS, CONF_TEMPERATURE_SENSORS,
                       CONF_CO2_SENSORS, CONF_VOC_SENSORS, 
                       CONF_FORMALDEHYDE_SENSORS, CONF_PRESSURE_SENSORS,
                       CONF_PM1_0_SENSORS, CONF_PM2_5_SENSORS, CONF_PM10_0_SENSORS,
                       CONF_MOLD_SENSORS]:
                val = user_input.get(key)
                if val:
                    self._temp_room_config[key] = val if isinstance(val, list) else [val]
            
            # Store devices - ONLY if valid (House Voice speaker and presence sensor are devices too)
            for key in [CONF_DEHUMIDIFIER, CONF_DEHUMIDIFIER_LED, CONF_DEHUMIDIFIER_BUTTON, CONF_ROOM_SPEAKER, CONF_ROOM_PIR]:
                val = user_input.get(key)
                if val and isinstance(val, str) and "." in val:
                    self._temp_room_config[key] = val

            # Store dehumidifier duration / quiet hours override (numeric, optional)
            for key in [CONF_DEHUMIDIFIER_ON_DURATION, CONF_PM_FILTER_ON_DURATION, CONF_ROOM_QUIET_HOURS_START, CONF_ROOM_QUIET_HOURS_END, CONF_ROOM_LED_CRITICAL_SEVERITY]:
                val = user_input.get(key)
                if val is not None:
                    self._temp_room_config[key] = val
            
            # Store window sensors for next step
            self._temp_window_sensors = user_input.get(CONF_WINDOW_SENSORS, [])
            
            if self._temp_window_sensors:
                return await self.async_step_window_config()
            else:
                self.rooms.append(self._temp_room_config)
                return await self.async_step_room_menu()

        return self.async_show_form(
            step_id="room_config",
            data_schema=self._get_room_schema(),
        )

    async def async_step_window_config(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Configure window sensors - step 2: outdoor/indoor classification."""
        if user_input is not None:
            window_config = []
            for entity_id in self._temp_window_sensors:
                is_outdoor = user_input.get(f"outdoor_{entity_id}", True)
                window_config.append({
                    CONF_WINDOW_ENTITY: entity_id,
                    CONF_WINDOW_IS_OUTDOOR: is_outdoor,
                })
            
            self._temp_room_config[CONF_WINDOW_SENSORS] = window_config
            self.rooms.append(self._temp_room_config)
            
            self._temp_window_sensors = []
            self._temp_room_config = {}
            
            return await self.async_step_room_menu()
        
        schema_dict = {}
        entity_reg = er.async_get(self.hass)
        
        for entity_id in self._temp_window_sensors:
            entity = entity_reg.async_get(entity_id)
            friendly_name = entity.name if entity else entity_id.split(".")[-1]
            
            schema_dict[vol.Optional(f"outdoor_{entity_id}", default=True)] = selector.BooleanSelector()

        return self.async_show_form(
            step_id="window_config",
            data_schema=vol.Schema(schema_dict),
            description_placeholders={
                "info": "Marker hvilke vinduer/d\u00f8re der f\u00f8rer til udend\u00f8rs. Interne d\u00f8re mellem rum skal IKKE markeres."
            }
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Change the integration name. Rooms and thresholds stay in the options flow."""
        entry = self._get_reconfigure_entry()

        if user_input is not None:
            new_title = str(user_input.get("name") or "").strip() or entry.title
            return self.async_update_reload_and_abort(entry, title=new_title)

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema({
                vol.Required("name", default=entry.title): str,
            }),
        )

    @staticmethod
    def _get_room_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
        """Get the room schema shared by the config flow and the options flow."""
        defaults = defaults or {}
        
        window_sensors_default = defaults.get(CONF_WINDOW_SENSORS, [])
        if window_sensors_default and isinstance(window_sensors_default[0], dict):
            window_sensors_default = [
                w.get(CONF_WINDOW_ENTITY) for w in window_sensors_default if isinstance(w, dict)
            ]
            window_sensors_default = [w for w in window_sensors_default if w]
        
        schema_dict = {
            vol.Required("name", default=defaults.get("name", "")): str,
            vol.Optional(
                CONF_ROOM_AREA_ID,
                description={"suggested_value": defaults.get(CONF_ROOM_AREA_ID)},
            ): selector.AreaSelector(),
            vol.Optional(CONF_HUMIDITY_SENSORS, default=defaults.get(CONF_HUMIDITY_SENSORS, [])): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"], device_class="humidity", multiple=True)
            ),
            vol.Optional(CONF_TEMPERATURE_SENSORS, default=defaults.get(CONF_TEMPERATURE_SENSORS, [])): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"], device_class="temperature", multiple=True)
            ),
            vol.Optional(CONF_CO2_SENSORS, default=defaults.get(CONF_CO2_SENSORS, [])): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"], multiple=True)
            ),
            vol.Optional(CONF_VOC_SENSORS, default=defaults.get(CONF_VOC_SENSORS, [])): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"], multiple=True)
            ),
            vol.Optional(CONF_FORMALDEHYDE_SENSORS, default=defaults.get(CONF_FORMALDEHYDE_SENSORS, [])): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"], multiple=True)
            ),
            vol.Optional(CONF_PRESSURE_SENSORS, default=defaults.get(CONF_PRESSURE_SENSORS, [])): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"], device_class="atmospheric_pressure", multiple=True)
            ),
            vol.Optional(CONF_PM1_0_SENSORS, default=defaults.get(CONF_PM1_0_SENSORS, [])): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"], multiple=True)
            ),
            vol.Optional(CONF_PM2_5_SENSORS, default=defaults.get(CONF_PM2_5_SENSORS, [])): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"], multiple=True)
            ),
            vol.Optional(CONF_PM10_0_SENSORS, default=defaults.get(CONF_PM10_0_SENSORS, [])): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"], multiple=True)
            ),
            vol.Optional(CONF_MOLD_SENSORS, default=defaults.get(CONF_MOLD_SENSORS, [])): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"], device_class="humidity", multiple=True)
            ),
            vol.Optional(CONF_WINDOW_SENSORS, default=window_sensors_default): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["binary_sensor"], multiple=True)
            ),
        }
        
        # House Voice: speaker for this room (optional, otherwise matched by its area name)
        # and an optional presence sensor (PIR) that tells whether anyone is in the room
        schema_dict[vol.Optional(
            CONF_ROOM_SPEAKER,
            description={"suggested_value": defaults.get(CONF_ROOM_SPEAKER)},
        )] = selector.EntitySelector(selector.EntitySelectorConfig(domain=["media_player"]))
        schema_dict[vol.Optional(
            CONF_ROOM_PIR,
            description={"suggested_value": defaults.get(CONF_ROOM_PIR)},
        )] = selector.EntitySelector(selector.EntitySelectorConfig(domain=["binary_sensor"]))

        # Add device selectors - NO default if value doesn't exist
        if CONF_DEHUMIDIFIER in defaults and defaults[CONF_DEHUMIDIFIER]:
            schema_dict[vol.Optional(CONF_DEHUMIDIFIER, default=defaults[CONF_DEHUMIDIFIER])] = selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["humidifier", "switch"])
            )
        else:
            schema_dict[vol.Optional(CONF_DEHUMIDIFIER)] = selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["humidifier", "switch"])
            )

        # Dehumidifier LED entity (optional, any light) - shows manual/auto/off feedback
        if CONF_DEHUMIDIFIER_LED in defaults and defaults[CONF_DEHUMIDIFIER_LED]:
            schema_dict[vol.Optional(CONF_DEHUMIDIFIER_LED, default=defaults[CONF_DEHUMIDIFIER_LED])] = selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["light"])
            )
        else:
            schema_dict[vol.Optional(CONF_DEHUMIDIFIER_LED)] = selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["light"])
            )

        # Dehumidifier button entity (optional, ANY domain - supports button/event/sensor
        # click-count entities, since physical button hardware varies)
        if CONF_DEHUMIDIFIER_BUTTON in defaults and defaults[CONF_DEHUMIDIFIER_BUTTON]:
            schema_dict[vol.Optional(CONF_DEHUMIDIFIER_BUTTON, default=defaults[CONF_DEHUMIDIFIER_BUTTON])] = selector.EntitySelector(
                selector.EntitySelectorConfig()
            )
        else:
            schema_dict[vol.Optional(CONF_DEHUMIDIFIER_BUTTON)] = selector.EntitySelector(
                selector.EntitySelectorConfig()
            )

        # Dehumidifier auto-off duration (minutes)
        schema_dict[vol.Optional(
            CONF_DEHUMIDIFIER_ON_DURATION,
            default=defaults.get(CONF_DEHUMIDIFIER_ON_DURATION, DEFAULT_DEHUMIDIFIER_ON_DURATION),
        )] = vol.All(vol.Coerce(int), vol.Range(min=5, max=240))

        # PM filter entity (optional)
        if CONF_PM_FILTER_DEVICE in defaults and defaults[CONF_PM_FILTER_DEVICE]:
            schema_dict[vol.Optional(CONF_PM_FILTER_DEVICE, default=defaults[CONF_PM_FILTER_DEVICE])] = selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["switch"])
            )
        else:
            schema_dict[vol.Optional(CONF_PM_FILTER_DEVICE)] = selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["switch"])
            )

        # PM filter auto-off duration (minutes)
        schema_dict[vol.Optional(
            CONF_PM_FILTER_ON_DURATION,
            default=defaults.get(CONF_PM_FILTER_ON_DURATION, DEFAULT_PM_FILTER_ON_DURATION),
        )] = vol.All(vol.Coerce(int), vol.Range(min=5, max=240))

        # Per-room quiet hours override (optional - falls back to hub default if unset)
        schema_dict[vol.Optional(
            CONF_ROOM_QUIET_HOURS_START,
            description={"suggested_value": defaults.get(CONF_ROOM_QUIET_HOURS_START)},
        )] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=23, step=1, mode=selector.NumberSelectorMode.BOX)
        )
        schema_dict[vol.Optional(
            CONF_ROOM_QUIET_HOURS_END,
            description={"suggested_value": defaults.get(CONF_ROOM_QUIET_HOURS_END)},
        )] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=23, step=1, mode=selector.NumberSelectorMode.BOX)
        )

        # Per-room LED critical-alarm severity threshold override (LED-only;
        # does not affect the room's official status classification)
        schema_dict[vol.Optional(
            CONF_ROOM_LED_CRITICAL_SEVERITY,
            description={"suggested_value": defaults.get(CONF_ROOM_LED_CRITICAL_SEVERITY)},
        )] = vol.All(vol.Coerce(int), vol.Range(min=1, max=100))

        return vol.Schema(schema_dict)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> config_entries.OptionsFlow:
        """Get the options flow for this handler."""
        return IndeklimaOptionsFlow(config_entry)


class IndeklimaOptionsFlow(config_entries.OptionsFlow):
    """Handle options flow for Indeklima."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        self._config_entry = config_entry
        self._rooms = copy.deepcopy(list(config_entry.data.get(CONF_ROOMS, [])))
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

        return self.async_show_form(
            step_id="main_menu",
            data_schema=vol.Schema({
                vol.Required("menu"): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[
                            selector.SelectOptionDict(label="\u2699\ufe0f Gr\u00e6nsev\u00e6rdier", value="thresholds"),
                            selector.SelectOptionDict(label="\U0001f3e0 Administrer rum", value="rooms"),
                            selector.SelectOptionDict(label="\u2601\ufe0f Vejr integration", value="weather"),
                            selector.SelectOptionDict(label="Stilletid (affugter)", value="quiet_hours"),
                            selector.SelectOptionDict(label="Højttalere (House Voice)", value="voice"),
                        ],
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
            description_placeholders={
                "info": "Affugtere tændes ikke automatisk i dette tidsrum, medmindre mold-risiko er høj eller kritisk. Enkelte rum kan overstyre dette individuelt."
            },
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
            description_placeholders={
                "info": "Briefinger fra House Voice spilles her, når rummet med problemet ikke har en højttaler eller ingen er i rummet."
            },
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
        assert self._selected_room_idx is not None
        return self._selected_room_idx

    async def async_step_room_list(self, user_input: dict[str, Any] | None = None) -> config_entries.ConfigFlowResult:
        """Show list of rooms with actions."""
        if user_input is not None:
            action = str(user_input.get("action") or "")
            
            if action == "add":
                return await self.async_step_add_room()
            elif action.startswith("edit_"):
                self._selected_room_idx = int(action.split("_")[1])
                return await self.async_step_edit_room()
            elif action.startswith("delete_"):
                idx = int(action.split("_")[1])
                self._rooms.pop(idx)
                self.hass.config_entries.async_update_entry(
                    self._config_entry,
                    data={**self._config_entry.data, CONF_ROOMS: self._rooms},
                )
                # Reload is triggered automatically by the update listener
                return await self.async_step_room_list()
            elif action == "done":
                return await self.async_step_main_menu()

        options = [selector.SelectOptionDict(label="Tilf\u00f8j nyt rum", value="add")]
        
        for idx, room in enumerate(self._rooms):
            options.append(selector.SelectOptionDict(label=f"{room['name']}", value=f"edit_{idx}"))
            options.append(selector.SelectOptionDict(label=f"Slet {room['name']}", value=f"delete_{idx}"))
        
        options.append(selector.SelectOptionDict(label="Tilbage til hovedmenu", value="done"))

        return self.async_show_form(
            step_id="room_list",
            data_schema=vol.Schema({
                vol.Required("action"): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=options, mode=selector.SelectSelectorMode.LIST)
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
            self._temp_room_config = {"name": user_input["name"]}
            self._temp_room_config[CONF_ROOM_ID] = normalize_room_id(user_input["name"])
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
            data_schema=self._get_window_schema(self._temp_window_sensors),
            description_placeholders={"info": "Marker hvilke vinduer/d\u00f8re der f\u00f8rer til udend\u00f8rs. Interne d\u00f8re mellem rum skal IKKE markeres."}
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
            data_schema=self._get_window_schema(self._temp_window_sensors, existing_config),
            description_placeholders={"info": "Marker hvilke vinduer/d\u00f8re der f\u00f8rer til udend\u00f8rs."}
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
            description_placeholders={"info": "Hvis ingen vejr-entity er valgt, bruges Home Assistants standard vejrdata."},
        )

    def _get_room_schema(self, defaults: dict[str, Any] | None = None) -> vol.Schema:
        """Get the room schema (delegates to the config flow so both flows stay in sync)."""
        return IndeklimaConfigFlow._get_room_schema(defaults)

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
