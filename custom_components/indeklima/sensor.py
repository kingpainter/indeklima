"""Sensor platform for Indeklima integration.

Version: 2.19.0
"""
from __future__ import annotations

from typing import Any

import json
import logging
from pathlib import Path

from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.device_registry import DeviceInfo

from . import IndeklimaDataCoordinator
from .const import (
    DOMAIN,
    SENSOR_TYPES,
    ROOM_SENSOR_TYPES,
    CONF_HUMIDITY_SENSORS,
    CONF_TEMPERATURE_SENSORS,
    CONF_CO2_SENSORS,
    CONF_PRESSURE_SENSORS,
    CONF_VOC_SENSORS,
    CONF_FORMALDEHYDE_SENSORS,
    CONF_PM1_0_SENSORS,
    CONF_PM2_5_SENSORS,
    CONF_PM10_0_SENSORS,
    AIR_QUALITY_GOOD,
    CONF_MOLD_SENSORS,
    STATUS_CRITICAL,
    STATUS_GOOD,
    STATUS_WARNING,
    CIRCULATION_POOR,
    TREND_STABLE,
    VENTILATION_NO,
    MOLD_RISK_LOW,
    MOLD_RISK_HIGH,
    MOLD_RISK_CRITICAL,
    AIR_QUALITY_POOR,
    AIR_QUALITY_UNHEALTHY,
    DEHUMIDIFIER_NO,
    get_room_id,
    __version__,
)

_LOGGER = logging.getLogger(__name__)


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


# ── House Voice verdicts (hv_status / hv_text) ────────────────────────────────
# Every measurement gets a level: ok, warn, alarm or unknown. Unknown means the
# sensor is missing or unavailable, and it is never reported as ok.
#   CO2, VOC, formaldehyde and humidity: warn above the limit, alarm above 1.5 x
#   the limit (same rule as PM). The limits are the severity thresholds.
#   Mold risk: high warns, critical alarms. Air quality: poor warns, unhealthy alarms.
# A room is ok only when every configured measurement is known and ok.
# hv_text is translated here: English by default, Danish when Home Assistant runs
# in Danish. Strings live under "house_voice" in translations/<lang>.json.
HV_OK = "ok"
HV_WARN = "warn"
HV_ALARM = "alarm"
HV_UNKNOWN = "unknown"
_HV_RANK = {HV_UNKNOWN: -1, HV_OK: 0, HV_WARN: 1, HV_ALARM: 2}
_ALARM_FACTOR = 1.5
_AIR_STATUS = {AIR_QUALITY_POOR: HV_WARN, AIR_QUALITY_UNHEALTHY: HV_ALARM}
_HV_LEVEL_KEYS = {AIR_QUALITY_POOR: "level_poor", AIR_QUALITY_UNHEALTHY: "level_unhealthy"}
_HV_MOLD_TEXT_KEYS = {HV_WARN: "mold_warn", HV_ALARM: "mold_alarm"}
_PM_KEYS = ("pm1_0", "pm2_5", "pm10_0")
_PM_CONF_KEYS = (CONF_PM1_0_SENSORS, CONF_PM2_5_SENSORS, CONF_PM10_0_SENSORS)
# Entity sensor_type -> verdict metric
_HV_ENTITY_METRICS = {"mold_risk": "mold", "air_quality": "air", "humidity": "humidity", "co2": "co2"}
_TRANSLATIONS_DIR = Path(__file__).parent / "translations"


def _read_house_voice(lang: str) -> dict[str, str]:
    """Return the house_voice strings from one translation file, or {} if it does not exist."""
    path = _TRANSLATIONS_DIR / f"{lang}.json"
    if not path.is_file():
        return {}
    with path.open(encoding="utf-8") as fh:
        strings: dict[str, str] = json.load(fh).get("house_voice", {})
        return strings


def load_hv_texts(language: str | None) -> dict[str, str]:
    """Load House Voice texts: English, overridden by the Home Assistant language if it is supported.

    Blocking file I/O: call through hass.async_add_executor_job.
    """
    lang = (language or "en").lower().split("-")[0]
    if not lang.isalpha():
        lang = "en"
    texts = _read_house_voice("en")
    if lang != "en":
        texts.update(_read_house_voice(lang))
    return texts


def _hv_verdict(status: str, text: str = "") -> dict[str, str]:
    """Build the verdict dict. Ok and unknown always carry an empty text."""
    if status in (HV_OK, HV_UNKNOWN):
        return {"hv_status": status, "hv_text": ""}
    return {"hv_status": status, "hv_text": text}


def _level_name(level: str | None, texts: dict[str, str]) -> str:
    """Translated air-quality level name (poor, unhealthy); other levels are passed through."""
    key = _HV_LEVEL_KEYS.get(level) if level else None
    return texts[key] if key else str(level)


def _limit_status(value: float | None, limit: float) -> str:
    """Level for one measurement against its limit. Unknown without a reading."""
    if value is None:
        return HV_UNKNOWN
    if value > limit * _ALARM_FACTOR:
        return HV_ALARM
    if value > limit:
        return HV_WARN
    return HV_OK


def _mold_status(room_data: dict[str, Any]) -> str:
    """Mold risk: high warns, critical alarms. Unknown without any humidity reading."""
    if room_data.get("mold_humidity", room_data.get("humidity")) is None:
        return HV_UNKNOWN
    mapping = {MOLD_RISK_HIGH: HV_WARN, MOLD_RISK_CRITICAL: HV_ALARM}
    return mapping.get(room_data.get("mold_risk") or "", HV_OK)


def _air_status(room_data: dict[str, Any]) -> str:
    """Air quality: poor warns, unhealthy alarms. Unknown without any PM reading."""
    if not any(key in room_data for key in _PM_KEYS):
        return HV_UNKNOWN
    return _AIR_STATUS.get(room_data.get("air_quality") or "", HV_OK)


# Keys the coordinator sets to the number of configured sensors that gave no reading.
_METRIC_MISSING_KEYS = {
    "mold": ("humidity_sensors_missing", "mold_sensors_missing"),
    "humidity": ("humidity_sensors_missing",),
    "co2": ("co2_sensors_missing",),
    "voc": ("voc_sensors_missing",),
    "formaldehyde": ("formaldehyde_sensors_missing",),
    "air": ("pm1_0_sensors_missing", "pm2_5_sensors_missing", "pm10_0_sensors_missing"),
}


def _metric_status(coordinator: Any, metric: str, room_data: dict[str, Any]) -> str:
    """Level for one verdict metric. A configured sensor without a reading means never ok."""
    status = _measured_status(coordinator, metric, room_data)
    if status == HV_OK and any(room_data.get(key, 0) for key in _METRIC_MISSING_KEYS[metric]):
        return HV_UNKNOWN
    return status


def _measured_status(coordinator: Any, metric: str, room_data: dict[str, Any]) -> str:
    """Level from the readings alone: mold, air, humidity, co2, voc or formaldehyde."""
    if metric == "mold":
        return _mold_status(room_data)
    if metric == "air":
        return _air_status(room_data)
    if metric == "humidity":
        return _limit_status(room_data.get("humidity"), coordinator._get_humidity_max())
    limits = {
        "co2": coordinator.co2_max,
        "voc": coordinator.voc_max,
        "formaldehyde": coordinator.formaldehyde_max,
    }
    return _limit_status(room_data.get(metric), limits[metric])


def _metric_cause(metric: str, room_data: dict[str, Any], texts: dict[str, str]) -> str:
    """Short cause phrase for a warn or alarm, used inside the room and house texts."""
    if metric == "air":
        return texts["cause_air"].format(level=_level_name(room_data.get("air_quality"), texts))
    return texts[f"cause_{metric}"]


def _metric_hv(
    room_name: str,
    metric: str,
    room_data: dict[str, Any],
    coordinator: Any,
    texts: dict[str, str],
) -> dict[str, str]:
    """Verdict on one measurement entity (mold risk, air quality, humidity, CO2)."""
    status = _metric_status(coordinator, metric, room_data)
    if status not in (HV_WARN, HV_ALARM):
        return _hv_verdict(status)
    if metric == "mold":
        text = texts[_HV_MOLD_TEXT_KEYS[status]].format(room=room_name)
    elif metric == "air":
        text = texts["air"].format(room=room_name, level=_level_name(room_data.get("air_quality"), texts))
    else:
        text = texts["metric"].format(room=room_name, cause=_metric_cause(metric, room_data, texts))
    return _hv_verdict(status, text)


def _room_metrics(coordinator: Any, room: dict[str, Any], room_data: dict[str, Any]) -> list[tuple[str, str]]:
    """(metric, status) for every measurement this room has configured."""
    metrics: list[str] = []
    if room.get(CONF_HUMIDITY_SENSORS) or room.get(CONF_MOLD_SENSORS):
        metrics.append("mold")
    for conf_key, metric in (
        (CONF_HUMIDITY_SENSORS, "humidity"),
        (CONF_CO2_SENSORS, "co2"),
        (CONF_VOC_SENSORS, "voc"),
        (CONF_FORMALDEHYDE_SENSORS, "formaldehyde"),
    ):
        if room.get(conf_key):
            metrics.append(metric)
    if any(room.get(key) for key in _PM_CONF_KEYS):
        metrics.append("air")
    return [(metric, _metric_status(coordinator, metric, room_data)) for metric in metrics]


def _room_verdict(
    coordinator: Any,
    room: dict[str, Any],
    room_data: dict[str, Any],
    texts: dict[str, str],
) -> tuple[str, list[str]]:
    """Status for one room, plus up to two causes (worst first)."""
    metrics = _room_metrics(coordinator, room, room_data)
    issues = sorted(
        ((status, metric) for metric, status in metrics if status in (HV_WARN, HV_ALARM)),
        key=lambda item: _HV_RANK[item[0]],
        reverse=True,
    )
    if issues:
        return issues[0][0], [_metric_cause(metric, room_data, texts) for _, metric in issues[:2]]
    if any(status == HV_UNKNOWN for _, status in metrics):
        return HV_UNKNOWN, []
    return HV_OK, []


def _causes_text(causes: list[str], texts: dict[str, str]) -> str:
    """Join causes with the translated word for 'and'."""
    return f" {texts['and']} ".join(causes)


def _room_config(coordinator: Any, room_name: str) -> dict[str, Any]:
    """Configuration dict of a room, looked up by name."""
    return next((room for room in coordinator.rooms if room.get("name") == room_name), {})


def _room_status_hv(
    room_name: str,
    room: dict[str, Any],
    room_data: dict[str, Any],
    coordinator: Any,
    texts: dict[str, str],
) -> dict[str, str]:
    """Room verdict on the room status sensor, with the worst causes named."""
    status, causes = _room_verdict(coordinator, room, room_data, texts)
    if status in (HV_WARN, HV_ALARM):
        return _hv_verdict(status, texts["room_issue"].format(room=room_name, causes=_causes_text(causes, texts)))
    return _hv_verdict(status)


def _pm_average(coordinator: Any) -> tuple[str, str | None]:
    """House-wide PM average as (status, air-quality level). Unknown when there are no PM averages."""
    averages = coordinator.data.get("averages", {})
    if not any(key in averages for key in _PM_KEYS):
        return HV_UNKNOWN, None
    level = coordinator._calculate_air_quality(averages)
    return _AIR_STATUS.get(level, HV_OK), level


def _global_hv(coordinator: Any, texts: dict[str, str]) -> dict[str, str]:
    """House verdict: the worst room or the house-wide PM average, whichever is worse.

    Ok only when every room is known and ok. The text names the worst room's causes
    and points to the panel. The PM average is named when it drives the verdict.
    """
    data = coordinator.data
    if not coordinator.rooms:
        return _hv_verdict(HV_UNKNOWN)
    has_unknown = False
    best_status, best_text = HV_OK, ""
    for room in coordinator.rooms:
        room_name = room.get("name")
        room_data = data.get("rooms", {}).get(room_name)
        if room_data is None:
            has_unknown = True
            continue
        status, causes = _room_verdict(coordinator, room, room_data, texts)
        if status == HV_UNKNOWN:
            has_unknown = True
        elif _HV_RANK[status] > _HV_RANK[best_status]:
            best_status = status
            key = "house_issue_alarm" if status == HV_ALARM else "house_issue"
            best_text = texts[key].format(room=room_name, causes=_causes_text(causes, texts))
    pm_status, avg_level = _pm_average(coordinator)
    if _HV_RANK[pm_status] > _HV_RANK[best_status]:
        best_status = pm_status
        best_text = texts["avg_air"].format(level=_level_name(avg_level, texts))
    if best_status != HV_OK:
        return _hv_verdict(best_status, best_text)
    return _hv_verdict(HV_UNKNOWN if has_unknown else HV_OK)


def _hub_air_hv(coordinator: Any, texts: dict[str, str]) -> dict[str, str]:
    """House air quality: the worst room's air quality or the house-wide PM average."""
    data = coordinator.data
    if not any(any(room.get(key) for key in _PM_CONF_KEYS) for room in coordinator.rooms):
        return _hv_verdict(HV_UNKNOWN)
    has_unknown = False
    best_status, best_text = HV_OK, ""
    for room in coordinator.rooms:
        if not any(room.get(key) for key in _PM_CONF_KEYS):
            continue
        room_name = room.get("name")
        room_data = data.get("rooms", {}).get(room_name)
        status = HV_UNKNOWN if room_data is None else _metric_status(coordinator, "air", room_data)
        if status == HV_UNKNOWN:
            has_unknown = True
        elif _HV_RANK[status] > _HV_RANK[best_status]:
            best_status = status
            best_text = texts["air"].format(room=room_name, level=_level_name(room_data.get("air_quality"), texts))
    pm_status, avg_level = _pm_average(coordinator)
    if _HV_RANK[pm_status] > _HV_RANK[best_status]:
        best_status = pm_status
        best_text = texts["avg_air"].format(level=_level_name(avg_level, texts))
    if best_status != HV_OK:
        return _hv_verdict(best_status, best_text)
    return _hv_verdict(HV_UNKNOWN if has_unknown else HV_OK)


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


class IndeklimaSpeechSensor(CoordinatorEntity[IndeklimaDataCoordinator], SensorEntity):
    """Status sentence for the house (no room) or for one room."""

    _attr_has_entity_name = True
    _attr_translation_key = "status_text"
    _attr_icon = "mdi:text-box-check-outline"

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
    def native_value(self) -> str:
        """Return the sentence for the house or the room."""
        texts = self.coordinator.hv_texts
        if self._room_name is None:
            return _house_sentence(self.coordinator, texts)
        return _room_sentence(self.coordinator, self._room_name, texts)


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
        self._attr_icon = config["icon"]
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
                "rum": ", ".join(rooms) if rooms else "Ingen",
                "count": len(rooms),
                "interne_d\u00f8re_rum": ", ".join(internal_rooms) if internal_rooms else "Ingen",
                "interne_d\u00f8re_count": len(internal_rooms),
            }
        elif self._sensor_type == "air_circulation":
            internal_rooms = self.coordinator.data.get("open_internal_doors", [])
            return {
                "interne_d\u00f8re_\u00e5bne": len(internal_rooms),
                "rum_med_\u00e5bne_d\u00f8re": ", ".join(internal_rooms) if internal_rooms else "Ingen",
            }
        elif self._sensor_type == "ventilation_recommendation":
            ventilation = self.coordinator.data.get("ventilation", {})
            attrs = {
                "begrundelse": ", ".join(ventilation.get("reason", [])),
                "rum": ", ".join(ventilation.get("rooms", [])) if ventilation.get("rooms") else "Ingen specifikke",
            }
            if ventilation.get("outdoor_temp") is not None:
                attrs["ude_temperatur"] = round(ventilation["outdoor_temp"], 1)
            if ventilation.get("outdoor_humidity") is not None:
                attrs["ude_fugtighed"] = round(ventilation["outdoor_humidity"], 1)
            return attrs
        if self._sensor_type == "severity_status":
            return _global_hv(self.coordinator, self.coordinator.hv_texts)
        if self._sensor_type == "air_quality":
            return _hub_air_hv(self.coordinator, self.coordinator.hv_texts)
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
    def icon(self) -> str:
        """Return the icon based on status."""
        status = self.native_value
        if status == STATUS_CRITICAL:
            return "mdi:alert-circle"
        elif status == STATUS_WARNING:
            return "mdi:alert"
        return "mdi:check-circle"
    
    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return room-specific attributes."""
        if self.coordinator.data is None:
            return {}
        
        room_data = self.coordinator.data.get("rooms", {}).get(self._room_name, {})
        
        attrs = {}
        
        # Add sensor values (backward compatible - keep these in attributes)
        if "humidity" in room_data:
            attrs["fugtighed"] = round(room_data["humidity"], 1)
            if "humidity_sensors_count" in room_data:
                attrs["fugtighed_sensorer"] = room_data["humidity_sensors_count"]
        
        if "temperature" in room_data:
            attrs["temperatur"] = round(room_data["temperature"], 1)
            if "temperature_sensors_count" in room_data:
                attrs["temperatur_sensorer"] = room_data["temperature_sensors_count"]
        
        if "co2" in room_data:
            attrs["co2"] = round(room_data["co2"], 0)
            if "co2_sensors_count" in room_data:
                attrs["co2_sensorer"] = room_data["co2_sensors_count"]
        
        if "voc" in room_data:
            attrs["voc"] = round(room_data["voc"], 0)
            if "voc_sensors_count" in room_data:
                attrs["voc_sensorer"] = room_data["voc_sensors_count"]
        
        if "formaldehyde" in room_data:
            attrs["formaldehyd"] = round(room_data["formaldehyde"], 0)
            if "formaldehyde_sensors_count" in room_data:
                attrs["formaldehyd_sensorer"] = room_data["formaldehyde_sensors_count"]
        
        if "pressure" in room_data:
            attrs["lufttryk"] = round(room_data["pressure"], 1)
            if "pressure_sensors_count" in room_data:
                attrs["lufttryk_sensorer"] = room_data["pressure_sensors_count"]
        
        # Add window/door status
        if "outdoor_windows_open" in room_data:
            attrs["vinduer_udend\u00f8rs_\u00e5bne"] = room_data["outdoor_windows_open"]
        
        if "internal_doors_open" in room_data:
            attrs["d\u00f8re_interne_\u00e5bne"] = room_data["internal_doors_open"]
            # Add indicator if room has good air circulation
            if room_data["internal_doors_open"] > 0:
                attrs["luftcirkulation_bonus"] = True
        
        # Add critical-status start timestamp (present only while status is critical)
        if "kritisk_siden" in room_data:
            attrs["kritisk_siden"] = room_data["kritisk_siden"]

        attrs.update(
            _room_status_hv(
                self._room_name,
                _room_config(self.coordinator, self._room_name),
                room_data,
                self.coordinator,
                self.coordinator.hv_texts,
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
        self._attr_icon = config["icon"]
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
            attrs["sensorer_brugt"] = room_data[count_key]

        # Dehumidifier control mode (manual/auto/off) - only relevant for the
        # dehumidifier_recommendation sensor, reflects actual switch control state
        if self._sensor_type == "dehumidifier_recommendation" and "dehumidifier_mode" in room_data:
            attrs["tilstand"] = room_data["dehumidifier_mode"]
        if self._sensor_type in _HV_ENTITY_METRICS:
            attrs.update(
                _metric_hv(
                    self._room_name,
                    _HV_ENTITY_METRICS[self._sensor_type],
                    room_data,
                    self.coordinator,
                    self.coordinator.hv_texts,
                )
            )
        
        return attrs
