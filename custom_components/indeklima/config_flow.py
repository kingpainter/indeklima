# VERSION: 4.5.7
"""Config flow for Indeklima."""
from __future__ import annotations

from typing import Any
import probatio as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.translation import async_get_translations
from homeassistant.helpers import entity_registry as er
from .const import DOMAIN, room_id_taken, CONF_ROOMS, CONF_ROOM_AREA_ID, CONF_ROOM_ID, CONF_ROOM_SPEAKER, CONF_ROOM_PIR, normalize_room_id, CONF_HUMIDITY_SENSORS, CONF_TEMPERATURE_SENSORS, CONF_CO2_SENSORS, CONF_VOC_SENSORS, CONF_FORMALDEHYDE_SENSORS, CONF_PRESSURE_SENSORS, CONF_PM1_0_SENSORS, CONF_PM2_5_SENSORS, CONF_PM10_0_SENSORS, CONF_PM2_5_MAX, CONF_PM10_0_MAX, CONF_MOLD_SENSORS, CONF_WINDOW_SENSORS, CONF_WINDOW_ENTITY, CONF_WINDOW_IS_OUTDOOR, CONF_DEHUMIDIFIER, CONF_DEHUMIDIFIER_LED, CONF_DEHUMIDIFIER_BUTTON, CONF_DEHUMIDIFIER_ON_DURATION, CONF_PM_FILTER_ON_DURATION, CONF_ROOM_LED_CRITICAL_SEVERITY, CONF_QUIET_HOURS_START, CONF_QUIET_HOURS_END, CONF_ROOM_QUIET_HOURS_START, CONF_ROOM_QUIET_HOURS_END, DEFAULT_QUIET_HOURS_START, DEFAULT_QUIET_HOURS_END, CONF_WEATHER_ENTITY, CONF_HUMIDITY_SUMMER_MAX, CONF_HUMIDITY_WINTER_MAX, CONF_CO2_MAX, CONF_VOC_MAX, CONF_FORMALDEHYDE_MAX, DEFAULT_HUMIDITY_SUMMER_MAX, DEFAULT_HUMIDITY_WINTER_MAX, DEFAULT_CO2_MAX, DEFAULT_VOC_MAX, DEFAULT_FORMALDEHYDE_MAX, DEFAULT_PM2_5_MAX, DEFAULT_PM10_0_MAX
from .options_flow import IndeklimaOptionsFlow, _speaker_needed  # noqa: F401 (re-export for tests)
from .schemas import get_room_schema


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

        if self.rooms:
            rooms_text = "\n".join(r["name"] for r in self.rooms)
        else:
            rooms_text = await self._async_no_rooms_text()

        return self.async_show_form(
            step_id="room_menu",
            data_schema=vol.Schema({
                vol.Required("action", default="add" if not self.rooms else "done"): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=["add", "done"],
                        translation_key="room_menu_action",
                        mode=selector.SelectSelectorMode.LIST,
                    )
                ),
            }),
            description_placeholders={"rooms": rooms_text},
            errors=errors,
        )

    async def _async_no_rooms_text(self) -> str:
        """Return the translated text shown when no rooms have been added."""
        translations = await async_get_translations(
            self.hass, self.hass.config.language, "config", {DOMAIN}
        )
        text: str = translations.get(
            f"component.{DOMAIN}.config.step.room_menu.no_rooms", "No rooms added"
        )
        return text

    async def async_step_room_config(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Configure a room - step 1: basic info."""
        if user_input is not None:
            room_id = normalize_room_id(user_input["name"])
            if room_id_taken(self.rooms, room_id):
                return self.async_show_form(
                    step_id="room_config",
                    data_schema=self._get_room_schema(user_input),
                    errors={"base": "room_exists"},
                )
            self._temp_room_config = {"name": user_input["name"]}
            self._temp_room_config[CONF_ROOM_ID] = room_id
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
            data_schema=vol.Schema(schema_dict)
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
        """Room form schema, shared with the options flow."""
        return get_room_schema(defaults)


    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> config_entries.OptionsFlow:
        """Get the options flow for this handler."""
        return IndeklimaOptionsFlow(config_entry)
