# VERSION: 4.5.11
"""Room form schema for Indeklima: used by the config flow and the options flow."""
from __future__ import annotations

from typing import Any
import probatio as vol
from homeassistant.helpers import selector
from .const import CONF_ROOM_AREA_ID, CONF_ROOM_SPEAKER, CONF_ROOM_PIR, CONF_HUMIDITY_SENSORS, CONF_TEMPERATURE_SENSORS, CONF_CO2_SENSORS, CONF_VOC_SENSORS, CONF_FORMALDEHYDE_SENSORS, CONF_PRESSURE_SENSORS, CONF_PM1_0_SENSORS, CONF_PM2_5_SENSORS, CONF_PM10_0_SENSORS, CONF_MOLD_SENSORS, CONF_WINDOW_SENSORS, CONF_WINDOW_ENTITY, CONF_DEHUMIDIFIER, CONF_DEHUMIDIFIER_LED, CONF_DEHUMIDIFIER_BUTTON, CONF_DEHUMIDIFIER_ON_DURATION, DEFAULT_DEHUMIDIFIER_ON_DURATION, CONF_PM_FILTER_DEVICE, CONF_PM_FILTER_ON_DURATION, DEFAULT_PM_FILTER_ON_DURATION, CONF_ROOM_LED_CRITICAL_SEVERITY, CONF_ROOM_QUIET_HOURS_START, CONF_ROOM_QUIET_HOURS_END


def get_room_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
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
