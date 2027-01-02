# VERSION: 4.5.12
"""Sensor platform for Indeklima integration.

Version: 4.5.12
"""
from __future__ import annotations

from typing import Any, TypeVar, cast
import logging
import weakref
from collections.abc import Callable
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.const import EntityCategory
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from . import IndeklimaDataCoordinator
from .const import DOMAIN, SENSOR_TYPES, ROOM_SENSOR_TYPES, CONF_HUMIDITY_SENSORS, CONF_TEMPERATURE_SENSORS, CONF_CO2_SENSORS, CONF_PRESSURE_SENSORS, CONF_PM1_0_SENSORS, CONF_PM2_5_SENSORS, CONF_PM10_0_SENSORS, AIR_QUALITY_GOOD, CIRCULATION_POOR, TREND_STABLE, VENTILATION_NO, MOLD_RISK_LOW, DEHUMIDIFIER_NO, get_room_id
from .ai_status import IndeklimaAiSpeechStatus
from .house_voice_verdicts import (HV_ALARM, HV_OK, HV_UNKNOWN, HV_WARN, _AIR_STATUS, _ALARM_FACTOR, _HV_ENTITY_METRICS, _HV_LEVEL_KEYS, _HV_MOLD_TEXT_KEYS, _HV_RANK, _METRIC_MISSING_KEYS, _PM_CONF_KEYS, _PM_KEYS, _TRANSLATIONS_DIR, _air_status, _causes_text, _global_hv, _hub_air_hv, _hv_verdict, _level_name, _limit_status, _measured_status, _metric_cause, _metric_hv, _metric_status, _mold_status, _pm_average, _read_house_voice, _room_config, _room_metrics, _room_status_hv, _room_verdict, load_hv_texts)
from .speech import (_CAUSES_SHOWN, _limited_text, _room_causes, speech_house_answer, speech_room_answer)
# Explicit re-export: house_voice.py imports these from this module (tests patch them here).
from .speech import _house_issues as _house_issues, _house_sentence as _house_sentence, _room_sentence as _room_sentence


_LOGGER = logging.getLogger(__name__)

# All entities read from the coordinator, which limits the update rate. No parallel updates needed.
PARALLEL_UPDATES = 0

# House Voice verdicts and sentences, computed once per coordinator update and shared by all entities.
# Keyed by coordinator. coordinator.data and coordinator.hv_texts are replaced (not changed in place)
# on each update, so an entry is valid only while both are the same objects.
_HV_MEMO: weakref.WeakKeyDictionary[Any, tuple[Any, Any, dict[tuple[Any, ...], Any]]] = weakref.WeakKeyDictionary()


_T = TypeVar("_T")


def _hv_once(coordinator: Any, key: tuple[Any, ...], compute: Callable[[], _T]) -> _T:
    """Return the cached result for key, computing it on the first call in this update."""
    data, texts = coordinator.data, coordinator.hv_texts
    entry = _HV_MEMO.get(coordinator)
    if entry is None or entry[0] is not data or entry[1] is not texts:
        entry = (data, texts, {})
        _HV_MEMO[coordinator] = entry
    cache = entry[2]
    if key not in cache:
        cache[key] = compute()
    return cast(_T, cache[key])


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Indeklima sensor based on a config entry."""
    coordinator: IndeklimaDataCoordinator = entry.runtime_data
    # House Voice texts follow the Home Assistant language (English unless a translation exists).
    coordinator.hv_texts = await hass.async_add_executor_job(load_hv_texts, hass.config.language)
    
    entities: list[SensorEntity] = []
    
    # Add global sensors (attached to hub device)
    for sensor_type, config in SENSOR_TYPES.items():
        entities.append(
            IndeklimaGlobalSensor(
                coordinator,
                entry,
                sensor_type,
                config,
            )
        )
    
    # Add status sentence for the house (read by voice assistants)
    entities.append(IndeklimaSpeechSensor(coordinator, entry))
    # AI for speech: shows "off" or the chosen AI task entity (hub device)
    entities.append(IndeklimaAiSpeechStatus(entry))

    # Add room sensors (attached to room devices)
    for room in coordinator.rooms:
        room_name = room.get("name")
        
        # Stable room ID (see const.get_room_id)
        room_id = get_room_id(room)
        
        # Add status sensor (always)
        entities.append(
            IndeklimaRoomSensor(
                coordinator,
                entry,
                room_name,
                room_id,
                "status",
            )
        )
        
        # Add status sentence for the room (read by voice assistants)
        entities.append(
            IndeklimaSpeechSensor(coordinator, entry, room_name, room_id)
        )

        # Add temperature sensor (if room has temperature sensors)
        if room.get(CONF_TEMPERATURE_SENSORS):
            entities.append(
                IndeklimaRoomMetricSensor(
                    coordinator,
                    entry,
                    room_name,
                    room_id,
                    "temperature",
                )
            )
        
        # Add humidity sensor (if room has humidity sensors)
        if room.get(CONF_HUMIDITY_SENSORS):
            entities.append(
                IndeklimaRoomMetricSensor(
                    coordinator,
                    entry,
                    room_name,
                    room_id,
                    "humidity",
                )
            )
        
        # Add CO2 sensor (if room has CO2 sensors)
        if room.get(CONF_CO2_SENSORS):
            entities.append(
                IndeklimaRoomMetricSensor(
                    coordinator,
                    entry,
                    room_name,
                    room_id,
                    "co2",
                )
            )
        
        # Add pressure sensor (if room has pressure sensors)
        if room.get(CONF_PRESSURE_SENSORS):
            entities.append(
                IndeklimaRoomMetricSensor(
                    coordinator,
                    entry,
                    room_name,
                    room_id,
                    "pressure",
                )
            )
        # Add PM1.0 sensor (if room has PM1.0 sensors)
        if room.get(CONF_PM1_0_SENSORS):
            entities.append(
                IndeklimaRoomMetricSensor(
                    coordinator,
                    entry,
                    room_name,
                    room_id,
                    "pm1_0",
                )
            )

        # Add PM2.5 sensor (if room has PM2.5 sensors)
        if room.get(CONF_PM2_5_SENSORS):
            entities.append(
                IndeklimaRoomMetricSensor(
                    coordinator,
                    entry,
                    room_name,
                    room_id,
                    "pm2_5",
                )
            )

        # Add PM10 sensor (if room has PM10 sensors)
        if room.get(CONF_PM10_0_SENSORS):
            entities.append(
                IndeklimaRoomMetricSensor(
                    coordinator,
                    entry,
                    room_name,
                    room_id,
                    "pm10_0",
                )
            )

        # Add air quality sensor (always, if any PM sensor exists)
        if any(room.get(f) for f in [CONF_PM1_0_SENSORS, CONF_PM2_5_SENSORS, CONF_PM10_0_SENSORS]):
            entities.append(
                IndeklimaRoomMetricSensor(
                    coordinator,
                    entry,
                    room_name,
                    room_id,
                    "air_quality",
                )
            )

        # Add mold risk sensor (always — calculated from humidity + temp even
        # without a dedicated mold sensor)
        entities.append(
            IndeklimaRoomMetricSensor(
                coordinator,
                entry,
                room_name,
                room_id,
                "mold_risk",
            )
        )

        # Add dehumidifier recommendation sensor (always — calculated from
        # mold_risk + humidity even without a physical dehumidifier configured)
        entities.append(
            IndeklimaRoomMetricSensor(
                coordinator,
                entry,
                room_name,
                room_id,
                "dehumidifier_recommendation",
            )
        )
    
    async_add_entities(entities)


class IndeklimaSpeechSensor(CoordinatorEntity[IndeklimaDataCoordinator], SensorEntity):
    """Status sentence for the house (no room) or for one room."""

    _attr_has_entity_name = True
    _attr_translation_key = "status_text"

    def __init__(
        self,
        coordinator: IndeklimaDataCoordinator,
        entry: ConfigEntry,
        room_name: str | None = None,
        room_id: str | None = None,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._room_name = room_name
        if room_name is None:
            self._attr_unique_id = f"{entry.entry_id}_status_text"
            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, f"{entry.entry_id}_hub")},
            )
        else:
            self._attr_unique_id = f"{entry.entry_id}_room_{room_id}_status_text"
            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, f"{entry.entry_id}_room_{room_id}")},
            )

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """For a room: the cause phrases behind its status, worst first, for the AI assistant to read.

        The attribute only reports what the status already says. It does not change the sentence
        or the status. The house sensor has no attribute.
        """
        if self._room_name is None:
            return None
        coordinator = self.coordinator
        room_data = (coordinator.data or {}).get("rooms", {}).get(self._room_name)
        if room_data is None:
            return {"causes": []}
        room: dict[str, Any] = next((r for r in coordinator.rooms if r.get("name") == self._room_name), {})
        return {"causes": _room_causes(coordinator, room, room_data, coordinator.hv_texts)}

    @property
    def native_value(self) -> str:
        """Return the sentence for the house or the room."""
        texts = self.coordinator.hv_texts
        if self._room_name is None:
            return _hv_once(self.coordinator, ("speech", None), lambda: _house_sentence(self.coordinator, texts))
        room_name = self._room_name
        return _hv_once(self.coordinator, ("speech", room_name), lambda: _room_sentence(self.coordinator, room_name, texts))


class IndeklimaGlobalSensor(CoordinatorEntity[IndeklimaDataCoordinator], SensorEntity):
    """Representation of an Indeklima global sensor."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: IndeklimaDataCoordinator,
        entry: ConfigEntry,
        sensor_type: str,
        config: dict[str, Any],
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._sensor_type = sensor_type
        self._config = config
        self._entry = entry
        
        # Entity naming per HA guidelines
        self._attr_unique_id = f"{entry.entry_id}_{sensor_type}"
        self._attr_translation_key = sensor_type

        # Trends are for diagnosis, so they are listed under Diagnostic in HA
        if sensor_type.startswith("trend_"):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        self._attr_native_unit_of_measurement = config.get("unit")
        
        # Set device class if available
        if device_class := config.get("device_class"):
            self._attr_device_class = SensorDeviceClass(device_class)
        
        # Link to hub device
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_hub")},
        )

    @property
    def native_value(self) -> Any:
        """Return the state of the sensor."""
        if self.coordinator.data is None:
            return None
        
        if self._sensor_type == "severity":
            return self.coordinator.data.get("severity")
        elif self._sensor_type == "severity_status":
            return self.coordinator.data.get("status")
        elif self._sensor_type == "open_windows":
            return len(self.coordinator.data.get("open_windows", []))
        elif self._sensor_type == "air_circulation":
            return self.coordinator.data.get("air_circulation", CIRCULATION_POOR)
        elif self._sensor_type == "ventilation_recommendation":
            ventilation = self.coordinator.data.get("ventilation", {})
            return ventilation.get("status", VENTILATION_NO)
        elif self._sensor_type == "mold_risk_avg":
            return self.coordinator.data.get("mold_risk", MOLD_RISK_LOW)
        elif self._sensor_type == "air_quality":
            return self.coordinator.data.get("air_quality", AIR_QUALITY_GOOD)
        elif self._sensor_type == "dehumidifier_recommendation":
            return self.coordinator.data.get("dehumidifier_recommendation", DEHUMIDIFIER_NO)
        elif self._sensor_type.startswith("trend_"):
            # Get trend value
            trend_key = self._sensor_type.replace("trend_", "")
            return self.coordinator.data.get("trends", {}).get(trend_key, TREND_STABLE)
        elif self._sensor_type.endswith("_avg"):
            # Get average value
            key = self._sensor_type.replace("_avg", "")
            return self.coordinator.data.get("averages", {}).get(key)
        
        return None
    
    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional attributes."""
        if self.coordinator.data is None:
            return {}
        if self._sensor_type == "open_windows":
            rooms = self.coordinator.data.get("open_windows", [])
            internal_rooms = self.coordinator.data.get("open_internal_doors", [])
            return {
                "rooms": ", ".join(rooms) if rooms else "none",
                "count": len(rooms),
                "internal_door_rooms": ", ".join(internal_rooms) if internal_rooms else "none",
                "internal_door_count": len(internal_rooms),
            }
        elif self._sensor_type == "air_circulation":
            internal_rooms = self.coordinator.data.get("open_internal_doors", [])
            return {
                "internal_doors_open": len(internal_rooms),
                "rooms_with_open_doors": ", ".join(internal_rooms) if internal_rooms else "none",
            }
        elif self._sensor_type == "ventilation_recommendation":
            ventilation = self.coordinator.data.get("ventilation", {})
            attrs = {
                "reason": ", ".join(ventilation.get("reason", [])),
                "rooms": ", ".join(ventilation.get("rooms", [])) if ventilation.get("rooms") else "none",
            }
            if ventilation.get("outdoor_temp") is not None:
                attrs["outdoor_temperature"] = round(ventilation["outdoor_temp"], 1)
            if ventilation.get("outdoor_humidity") is not None:
                attrs["outdoor_humidity"] = round(ventilation["outdoor_humidity"], 1)
            return attrs
        if self._sensor_type == "severity_status":
            return _hv_once(self.coordinator, ("global",), lambda: _global_hv(self.coordinator, self.coordinator.hv_texts))
        if self._sensor_type == "air_quality":
            return _hv_once(self.coordinator, ("hub_air",), lambda: _hub_air_hv(self.coordinator, self.coordinator.hv_texts))
        return {}


class IndeklimaRoomSensor(CoordinatorEntity[IndeklimaDataCoordinator], SensorEntity):
    """Representation of an Indeklima room status sensor."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: IndeklimaDataCoordinator,
        entry: ConfigEntry,
        room_name: str,
        room_id: str,
        sensor_type: str,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._room_name = room_name
        self._room_id = room_id
        self._sensor_type = sensor_type
        self._entry = entry
        
        # Entity naming per HA guidelines
        self._attr_unique_id = f"{entry.entry_id}_room_{room_id}_status"
        self._attr_translation_key = "room_status"
        
        # Link to room device
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_room_{room_id}")},
        )

    @property
    def native_value(self) -> Any:
        """Return the state of the sensor."""
        if self.coordinator.data is None:
            return None
        
        room_data = self.coordinator.data.get("rooms", {}).get(self._room_name, {})
        return room_data.get("status", "unknown")
    
    
    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return room-specific attributes."""
        if self.coordinator.data is None:
            return {}
        
        room_data = self.coordinator.data.get("rooms", {}).get(self._room_name, {})
        
        attrs = {}
        
        # Add sensor values (backward compatible - keep these in attributes)
        if "humidity" in room_data:
            attrs["humidity"] = round(room_data["humidity"], 1)
            if "humidity_sensors_count" in room_data:
                attrs["humidity_sensors"] = room_data["humidity_sensors_count"]
        
        if "temperature" in room_data:
            attrs["temperature"] = round(room_data["temperature"], 1)
            if "temperature_sensors_count" in room_data:
                attrs["temperature_sensors"] = room_data["temperature_sensors_count"]
        
        if "co2" in room_data:
            attrs["co2"] = round(room_data["co2"], 0)
            if "co2_sensors_count" in room_data:
                attrs["co2_sensors"] = room_data["co2_sensors_count"]
        
        if "voc" in room_data:
            attrs["voc"] = round(room_data["voc"], 0)
            if "voc_sensors_count" in room_data:
                attrs["voc_sensors"] = room_data["voc_sensors_count"]
        
        if "formaldehyde" in room_data:
            attrs["formaldehyde"] = round(room_data["formaldehyde"], 0)
            if "formaldehyde_sensors_count" in room_data:
                attrs["formaldehyde_sensors"] = room_data["formaldehyde_sensors_count"]
        
        if "pressure" in room_data:
            attrs["pressure"] = round(room_data["pressure"], 1)
            if "pressure_sensors_count" in room_data:
                attrs["pressure_sensors"] = room_data["pressure_sensors_count"]
        
        # Add window/door status
        if "outdoor_windows_open" in room_data:
            attrs["outdoor_windows_open"] = room_data["outdoor_windows_open"]
        
        if "internal_doors_open" in room_data:
            attrs["internal_doors_open"] = room_data["internal_doors_open"]
            # Add indicator if room has good air circulation
            if room_data["internal_doors_open"] > 0:
                attrs["air_circulation_bonus"] = True
        
        # Add critical-status start timestamp (present only while status is critical)
        if "critical_since" in room_data:
            attrs["critical_since"] = room_data["critical_since"]

        room_name = self._room_name
        attrs.update(
            _hv_once(
                self.coordinator,
                ("room_status", room_name),
                lambda: _room_status_hv(
                    room_name,
                    _room_config(self.coordinator, room_name),
                    room_data,
                    self.coordinator,
                    self.coordinator.hv_texts,
                ),
            )
        )
        return attrs


class IndeklimaRoomMetricSensor(CoordinatorEntity[IndeklimaDataCoordinator], SensorEntity):
    """Representation of an Indeklima room metric sensor (temperature, humidity, CO2, pressure)."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: IndeklimaDataCoordinator,
        entry: ConfigEntry,
        room_name: str,
        room_id: str,
        sensor_type: str,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._room_name = room_name
        self._room_id = room_id
        self._sensor_type = sensor_type
        self._entry = entry
        
        # Get configuration from ROOM_SENSOR_TYPES
        config = ROOM_SENSOR_TYPES[sensor_type]
        
        # Entity naming per HA guidelines
        self._attr_unique_id = f"{entry.entry_id}_room_{room_id}_{sensor_type}"
        self._attr_translation_key = f"room_{sensor_type}"
        self._attr_native_unit_of_measurement = config.get("unit")
        
        # Set device class if available
        if device_class := config.get("device_class"):
            self._attr_device_class = SensorDeviceClass(device_class)
        
        # Link to room device
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_room_{room_id}")},
        )

    @property
    def native_value(self) -> Any:
        """Return the state of the sensor."""
        if self.coordinator.data is None:
            return None
        
        room_data = self.coordinator.data.get("rooms", {}).get(self._room_name, {})
        
        # Get the value based on sensor type
        value = room_data.get(self._sensor_type)
        
        if value is None:
            return None

        # Round based on sensor type
        if self._sensor_type == "co2":
            return round(value, 0)
        elif self._sensor_type == "pressure":
            return round(value, 1)
        elif self._sensor_type in ("mold_risk", "dehumidifier_recommendation", "air_quality"):
            # String states — return as-is
            return value
        else:
            return round(value, 1)
    
    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional attributes showing individual sensor values."""
        if self.coordinator.data is None:
            return {}
        
        room_data = self.coordinator.data.get("rooms", {}).get(self._room_name, {})
        
        attrs = {}
        
        # Add count of sensors used
        count_key = f"{self._sensor_type}_sensors_count"
        if self._sensor_type == "mold_risk":
            # Mold risk has no sensor_type-matching count key in coordinator
            # data -- the dedicated mold sensor count is stored as
            # 'mold_sensors_count' (see IndeklimaDataCoordinator._process_room).
            count_key = "mold_sensors_count"
        if count_key in room_data:
            attrs["sensors_used"] = room_data[count_key]

        # Dehumidifier control mode (manual/auto/off) - only relevant for the
        # dehumidifier_recommendation sensor, reflects actual switch control state
        if self._sensor_type == "dehumidifier_recommendation" and "dehumidifier_mode" in room_data:
            attrs["mode"] = room_data["dehumidifier_mode"]
        if self._sensor_type in _HV_ENTITY_METRICS:
            room_name = self._room_name
            metric = _HV_ENTITY_METRICS[self._sensor_type]
            attrs.update(
                _hv_once(
                    self.coordinator,
                    ("metric", room_name, self._sensor_type),
                    lambda: _metric_hv(
                        room_name,
                        metric,
                        room_data,
                        self.coordinator,
                        self.coordinator.hv_texts,
                    ),
                )
            )
        
        return attrs
