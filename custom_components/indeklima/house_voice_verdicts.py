# VERSION: 4.5.15
"""House Voice verdicts for Indeklima: the status per room and for the house, from the measurements."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar, cast
import weakref
import json
from pathlib import Path
from .const import CONF_HUMIDITY_SENSORS, CONF_CO2_SENSORS, CONF_VOC_SENSORS, CONF_FORMALDEHYDE_SENSORS, CONF_PM1_0_SENSORS, CONF_PM2_5_SENSORS, CONF_PM10_0_SENSORS, CONF_MOLD_SENSORS, MOLD_RISK_HIGH, MOLD_RISK_CRITICAL, AIR_QUALITY_POOR, AIR_QUALITY_UNHEALTHY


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


# House Voice verdicts and sentences, computed once per coordinator update and shared by all entities.
# Keyed by coordinator. coordinator.data and coordinator.hv_texts are replaced (not changed in place)
# on each update, so an entry is valid only while both are the same objects.
_HV_MEMO: weakref.WeakKeyDictionary[Any, tuple[Any, Any, dict[tuple[Any, ...], Any]]] = weakref.WeakKeyDictionary()


_T = TypeVar("_T")


def hv_once(coordinator: Any, key: tuple[Any, ...], compute: Callable[[], _T]) -> _T:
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


def _room_verdict(
    coordinator: Any,
    room: dict[str, Any],
    room_data: dict[str, Any],
    texts: dict[str, str],
) -> tuple[str, list[str]]:
    """Status for one room, plus up to two causes (worst first). Computed once per update, see hv_once."""
    return hv_once(
        coordinator,
        ("verdict", room.get("name")),
        lambda: _compute_room_verdict(coordinator, room, room_data, texts),
    )


def _compute_room_verdict(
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
