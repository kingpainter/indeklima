# VERSION: 4.5.15
"""Constants for Indeklima integration.

Version: 4.5.15
"""
from typing import Any, Final
import re
import unicodedata

__version__ = "4.5.15"

DOMAIN: Final = "indeklima"

# ── Configuration keys ────────────────────────────────────────────────────────
CONF_ROOMS: Final = "rooms"
CONF_HUMIDITY_SENSORS: Final = "humidity_sensors"
CONF_TEMPERATURE_SENSORS: Final = "temperature_sensors"
CONF_CO2_SENSORS: Final = "co2_sensors"
CONF_VOC_SENSORS: Final = "voc_sensors"
CONF_FORMALDEHYDE_SENSORS: Final = "formaldehyde_sensors"
CONF_PRESSURE_SENSORS: Final = "pressure_sensors"

# The room sensor groups that hold entity IDs, in the order diagnostics and system health list them.
ROOM_SENSOR_CONF_KEYS: Final = (
    CONF_HUMIDITY_SENSORS,
    CONF_TEMPERATURE_SENSORS,
    CONF_CO2_SENSORS,
    CONF_VOC_SENSORS,
    CONF_FORMALDEHYDE_SENSORS,
    CONF_PRESSURE_SENSORS,
)
CONF_PM1_0_SENSORS: Final = "pm1_0_sensors"
CONF_PM2_5_SENSORS: Final = "pm2_5_sensors"
CONF_PM10_0_SENSORS: Final = "pm10_0_sensors"
CONF_MOLD_SENSORS: Final = "mold_sensors"
CONF_WINDOW_SENSORS: Final = "window_sensors"
CONF_WINDOW_ENTITY: Final = "entity_id"
CONF_WINDOW_IS_OUTDOOR: Final = "is_outdoor"
CONF_DEHUMIDIFIER: Final = "dehumidifier"
CONF_DEHUMIDIFIER_LED: Final = "dehumidifier_led"
CONF_DEHUMIDIFIER_BUTTON: Final = "dehumidifier_button"
CONF_WEATHER_ENTITY: Final = "weather_entity"
CONF_HUMIDITY_SUMMER_MAX: Final = "humidity_summer_max"
CONF_HUMIDITY_WINTER_MAX: Final = "humidity_winter_max"
CONF_CO2_MAX: Final = "co2_max"
CONF_VOC_MAX: Final = "voc_max"
CONF_FORMALDEHYDE_MAX: Final = "formaldehyde_max"
CONF_MOLD_RISK_HUMIDITY: Final = "mold_risk_humidity"
CONF_MOLD_RISK_TEMP_MIN: Final = "mold_risk_temp_min"
CONF_MOLD_RISK_TEMP_MAX: Final = "mold_risk_temp_max"
CONF_PM2_5_MAX: Final = "pm2_5_max"
CONF_PM10_0_MAX: Final = "pm10_0_max"
CONF_PM2_5_MAX_SUMMER: Final = "pm2_5_max_summer"
CONF_PM2_5_MAX_WINTER: Final = "pm2_5_max_winter"
CONF_PM10_0_MAX_SUMMER: Final = "pm10_0_max_summer"
CONF_PM10_0_MAX_WINTER: Final = "pm10_0_max_winter"

# Quiet hours (hub-level default, entry.options)
CONF_QUIET_HOURS_START: Final = "quiet_hours_start"
CONF_QUIET_HOURS_END: Final = "quiet_hours_end"

# Quiet hours override (per room, stored on the room dict)
CONF_ROOM_QUIET_HOURS_START: Final = "quiet_hours_start"
CONF_ROOM_QUIET_HOURS_END: Final = "quiet_hours_end"

# Dehumidifier auto-off duration (per room, stored on the room dict)
CONF_DEHUMIDIFIER_ON_DURATION: Final = "dehumidifier_on_duration"

# Per-room LED critical-alarm severity threshold override (optional; falls back
# to DEFAULT_LED_CRITICAL_SEVERITY). LED-only -- does NOT affect the room's
# official severity/status classification used elsewhere (status sensor etc.)
CONF_ROOM_LED_CRITICAL_SEVERITY: Final = "led_critical_severity"
CONF_ROOM_AREA_ID: Final = "area_id"
CONF_ROOM_ID: Final = "room_id"


# PM filter auto-off duration (per room, stored on the room dict)
CONF_PM_FILTER_DEVICE: Final = "pm_filter_device"
CONF_PM_FILTER_ON_DURATION: Final = "pm_filter_on_duration"

# House Voice speaker routing (contract v2.1). Per room, stored on the room dict:
# the speaker to use for the room (optional override; otherwise matched by area name)
# and an optional presence/PIR sensor that tells whether anyone is in the room.
CONF_ROOM_SPEAKER: Final = "house_voice_speaker"
CONF_ROOM_PIR: Final = "presence_sensor"
# Hub-level fallback speaker, used when the room has no speaker or no activity (entry.options)
CONF_HV_FALLBACK_SPEAKER: Final = "hv_fallback_speaker"
CONF_HV_AI_ENTITY: Final = "hv_ai_entity"
CONF_SUMMARY_ENABLED: Final = "summary_enabled"  # daily 20:00 notification, on unless switched off
# Minutes before a changed briefing is spoken again for the same room or house (entry.options)
CONF_HV_COOLDOWN_MINUTES: Final = "hv_cooldown_minutes"
DEFAULT_HV_COOLDOWN_MINUTES: Final = 120
# A room counts as occupied for this many seconds after its presence sensor went off
HV_PRESENCE_WINDOW_SECONDS: Final = 600
# ── Defaults ──────────────────────────────────────────────────────────────────
DEFAULT_HUMIDITY_SUMMER_MAX: Final = 60   # %
DEFAULT_HUMIDITY_WINTER_MAX: Final = 55   # %
DEFAULT_CO2_MAX: Final = 1000             # ppm
DEFAULT_VOC_MAX: Final = 0.3             # mg/m³ (TVOC comfort level; warn above, alarm above 1.5x)
DEFAULT_FORMALDEHYDE_MAX: Final = 0.15   # mg/m³
DEFAULT_PM2_5_MAX: Final = 15    # µg/m³ (WHO 24-hour average)
DEFAULT_PM10_0_MAX: Final = 45   # µg/m³ (WHO 24-hour average)
DEFAULT_PM2_5_MAX_SUMMER: Final = 15   # µg/m³ (WHO summer)
DEFAULT_PM2_5_MAX_WINTER: Final = 20   # µg/m³ (winter threshold, less strict)
DEFAULT_PM10_0_MAX_SUMMER: Final = 45  # µg/m³ (WHO summer)
DEFAULT_PM10_0_MAX_WINTER: Final = 50  # µg/m³ (winter threshold, less strict)
DEFAULT_MOLD_RISK_HUMIDITY: Final = 70   # %
DEFAULT_MOLD_RISK_TEMP_MIN: Final = 5    # °C
DEFAULT_MOLD_RISK_TEMP_MAX: Final = 35   # °C
DEFAULT_QUIET_HOURS_START: Final = 23    # 23:00, matches previous hardcoded behaviour
DEFAULT_QUIET_HOURS_END: Final = 6       # 06:00, matches previous hardcoded behaviour
DEFAULT_DEHUMIDIFIER_ON_DURATION: Final = 45  # minutes
DEFAULT_PM_FILTER_ON_DURATION: Final = 30   # minutes

# LED critical-alarm behaviour
DEFAULT_LED_CRITICAL_SEVERITY: Final = 60  # matches the global STATUS_CRITICAL threshold by default
DEHUM_LED_BLINK_INTERVAL: Final = 3        # seconds between blink toggles while in alarm
DEHUM_LED_RECOVERY_CYCLES: Final = 2       # consecutive non-critical update cycles required before the alarm clears (avoids flicker around the threshold)

SCAN_INTERVAL: Final = 30        # seconds
# PM readings are the median of this many coordinator updates (10 x 30 s = 5 min),
# so a short spike (cooking, spray, sensor glitch) does not flip the air quality status.
PM_SMOOTHING_SAMPLES: Final = 10
TREND_WINDOW: Final = 1800       # seconds (30 min)
CIRCULATION_BONUS: Final = 0.95  # 5% severity reduction

# ── Status constants ──────────────────────────────────────────────────────────
STATUS_GOOD: Final = "good"
STATUS_WARNING: Final = "warning"
STATUS_CRITICAL: Final = "critical"

SEASON_SUMMER: Final = "summer"
SEASON_WINTER: Final = "winter"

TREND_RISING: Final = "rising"
TREND_FALLING: Final = "falling"
TREND_STABLE: Final = "stable"

VENTILATION_YES: Final = "yes"
VENTILATION_NO: Final = "no"
VENTILATION_OPTIONAL: Final = "optional"

CIRCULATION_GOOD: Final = "good"
CIRCULATION_MODERATE: Final = "moderate"
CIRCULATION_POOR: Final = "poor"

MOLD_RISK_LOW: Final = "low"
MOLD_RISK_MODERATE: Final = "moderate"
MOLD_RISK_HIGH: Final = "high"
MOLD_RISK_CRITICAL: Final = "critical"

DEHUMIDIFIER_YES: Final = "yes"
DEHUMIDIFIER_NO: Final = "no"
DEHUMIDIFIER_OPTIONAL: Final = "optional"

# Dehumidifier control mode (actual switch control, not just recommendation)
DEHUM_MODE_MANUAL: Final = "manual"
DEHUM_MODE_AUTO: Final = "auto"
DEHUM_MODE_OFF: Final = "off"

# Air quality status constants (deterministic priority engine)
AIR_QUALITY_GOOD: Final = "good"
AIR_QUALITY_MODERATE: Final = "moderate"
AIR_QUALITY_POOR: Final = "poor"
AIR_QUALITY_UNHEALTHY: Final = "unhealthy"

# ── Sensor type definitions ───────────────────────────────────────────────────
SENSOR_TYPES: Final[dict[str, Any]] = {
    "humidity_avg": {
        "name": "Average Humidity",
        "icon": "mdi:water-percent",
        "unit": "%",
        "device_class": "humidity",
    },
    "temperature_avg": {
        "name": "Average Temperature",
        "icon": "mdi:thermometer",
        "unit": "°C",
        "device_class": "temperature",
    },
    "co2_avg": {
        "name": "Average CO2",
        "icon": "mdi:molecule-co2",
        "unit": "ppm",
        "device_class": "carbon_dioxide",
    },
    "voc_avg": {
        "name": "Average VOC",
        "icon": "mdi:air-filter",
        "unit": "mg/m³",
    },
    "formaldehyde_avg": {
        "name": "Average Formaldehyde",
        "icon": "mdi:chemical-weapon",
        "unit": "mg/m³",
    },
    "pressure_avg": {
        "name": "Average Pressure",
        "icon": "mdi:gauge",
        "unit": "hPa",
        "device_class": "atmospheric_pressure",
    },
    "severity": {
        "name": "Severity Score",
        "icon": "mdi:gauge",
        "unit": None,
    },
    "severity_status": {
        "name": "Status",
        "icon": "mdi:check-circle",
        "unit": None,
    },
    "open_windows": {
        "name": "Open Windows",
        "icon": "mdi:window-open",
        "unit": None,
    },
    "air_circulation": {
        "name": "Air Circulation",
        "icon": "mdi:air-conditioner",
        "unit": None,
    },
    "ventilation_recommendation": {
        "name": "Ventilation Recommendation",
        "icon": "mdi:home-thermometer",
        "unit": None,
    },
    "mold_risk_avg": {
        "name": "Mold Risk",
        "icon": "mdi:mushroom",
        "unit": None,
    },
    "dehumidifier_recommendation": {
        "name": "Dehumidifier Recommendation",
        "icon": "mdi:air-humidifier",
        "unit": None,
    },
    "trend_humidity": {
        "name": "Humidity Trend",
        "icon": "mdi:trending-up",
        "unit": None,
    },
    "trend_co2": {
        "name": "CO2 Trend",
        "icon": "mdi:trending-up",
        "unit": None,
    },
    "trend_severity": {
        "name": "Severity Trend",
        "icon": "mdi:trending-up",
        "unit": None,
    },
    "pm1_0_avg": {
        "name": "Average PM1.0",
        "icon": "mdi:air-filter",
        "unit": "µg/m³",
    },
    "pm2_5_avg": {
        "name": "Average PM2.5",
        "icon": "mdi:air-filter",
        "unit": "µg/m³",
        "device_class": "pm25",
    },
    "pm10_0_avg": {
        "name": "Average PM10.0",
        "icon": "mdi:air-filter",
        "unit": "µg/m³",
    },
    "air_quality": {
        "name": "Air Quality",
        "icon": "mdi:air-filter",
        "unit": None,
    },
}

ROOM_SENSOR_TYPES: Final[dict[str, Any]] = {
    "temperature": {
        "name": "Temperature",
        "icon": "mdi:thermometer",
        "unit": "°C",
        "device_class": "temperature",
    },
    "humidity": {
        "name": "Humidity",
        "icon": "mdi:water-percent",
        "unit": "%",
        "device_class": "humidity",
    },
    "co2": {
        "name": "CO2",
        "icon": "mdi:molecule-co2",
        "unit": "ppm",
        "device_class": "carbon_dioxide",
    },
    "pressure": {
        "name": "Pressure",
        "icon": "mdi:gauge",
        "unit": "hPa",
        "device_class": "atmospheric_pressure",
    },
    "mold_risk": {
        "name": "Mold Risk",
        "icon": "mdi:mushroom",
        "unit": None,
    },
    "dehumidifier_recommendation": {
        "name": "Dehumidifier Recommendation",
        "icon": "mdi:air-humidifier",
        "unit": None,
    },
    "pm1_0": {
        "name": "PM1.0",
        "icon": "mdi:air-filter",
        "unit": "µg/m³",
    },
    "pm2_5": {
        "name": "PM2.5",
        "icon": "mdi:air-filter",
        "unit": "µg/m³",
        "device_class": "pm25",
    },
    "pm10_0": {
        "name": "PM10.0",
        "icon": "mdi:air-filter",
        "unit": "µg/m³",
    },
    "air_quality": {
        "name": "Air Quality",
        "icon": "mdi:air-filter",
        "unit": None,
    },
}

# ── Helper functions ──────────────────────────────────────────────────────────
_DANISH_MAP: Final = {
    "æ": "ae",
    "ø": "oe",
    "å": "aa",
    "Æ": "ae",
    "Ø": "oe",
    "Å": "aa",
}


def normalize_room_id(name: str | None) -> str:
    """Normalize a room name to a safe entity/device ID.

    Handles Danish characters (ae/oe/aa) and converts spaces to underscores.

    Examples:
        'Stue'           -> 'stue'
        'Lukas Værelse'  -> 'lukas_vaerelse'
        'Køkken'         -> 'koekken'
        'Badværelse'      -> 'badvaerelse'
    """
    if not name:
        return "unknown"
    result = name.lower()
    for danish, replacement in _DANISH_MAP.items():
        result = result.replace(danish.lower(), replacement)
    # Replace remaining non-ASCII with their closest ASCII equivalent
    result = unicodedata.normalize("NFKD", result)
    result = result.encode("ascii", "ignore").decode("ascii")
    # Replace whitespace and non-word chars with underscores
    result = re.sub(r"[\s\W]+", "_", result)
    result = result.strip("_")
    return result


def get_room_id(room: dict[str, Any]) -> str:
    """Return the stable ID of a room.

    The ID is stored on the room when it is created, so renaming the room does
    not change its entity and device IDs. Rooms saved before the ID existed fall
    back to the normalized name, which the migration in async_setup_entry stores.
    """
    return room.get(CONF_ROOM_ID) or normalize_room_id(room.get("name"))


def room_id_taken(rooms: list[dict[str, Any]], room_id: str) -> bool:
    """True when a configured room already has this ID. Two rooms with one ID share device and entity IDs."""
    return any(get_room_id(room) == room_id for room in rooms)
