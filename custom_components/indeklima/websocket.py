# VERSION: 4.5.0
# File Name: websocket.py
# Version: 4.5.0
# Description: WebSocket API for the Indeklima panel.
#              Exposes coordinator data to the frontend panel via HA WebSocket API.
# Last Updated: 2026-12-01

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.core import HomeAssistant, callback
from homeassistant.components import websocket_api
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.decorators import websocket_command

from .const import DOMAIN, __version__
from .runtime import async_get_active_coordinator

if TYPE_CHECKING:
    from . import IndeklimaDataCoordinator

_LOGGER = logging.getLogger(__name__)


def async_register_websocket_commands(hass: HomeAssistant) -> None:
    """Register all WebSocket commands for the Indeklima panel."""
    websocket_api.async_register_command(hass, ws_get_climate_data)
    websocket_api.async_register_command(hass, ws_get_room_data)
    websocket_api.async_register_command(hass, ws_get_rooms_data)
    _LOGGER.info("Indeklima WebSocket API registered (2 commands)")


def _get_coordinator(hass: HomeAssistant) -> IndeklimaDataCoordinator | None:
    """Return the active Indeklima coordinator, if any."""
    return async_get_active_coordinator(hass)


def _room_payload(room_name: str, room: dict[str, Any]) -> dict[str, Any]:
    """Build the payload for one room; shared by both websocket commands."""
    return {
        "name": room_name,
        "status": room.get("status", "good"),
        "severity": round(room.get("severity", 0), 1),
        "temperature": room.get("temperature"),
        "humidity": room.get("humidity"),
        "co2": room.get("co2"),
        "pressure": room.get("pressure"),
        "pm1_0": room.get("pm1_0"),
        "pm2_5": room.get("pm2_5"),
        "pm10_0": room.get("pm10_0"),
        "air_quality": room.get("air_quality", "good"),
        "mold_risk": room.get("mold_risk", "low"),
        "mold_humidity": room.get("mold_humidity"),
        "dehumidifier_recommendation": room.get("dehumidifier_recommendation", "no"),
        "dehumidifier_mode": room.get("dehumidifier_mode", "off"),
        "critical_since": room.get("critical_since"),
        "led_alarm_active": room.get("led_alarm_active", False),
        "has_dehumidifier": room.get("has_dehumidifier", False),
        "air_circulation_bonus": room.get("air_circulation_bonus", False),
        "last_notified": room.get("last_notified"),
        "outdoor_windows_open": room.get("outdoor_windows_open", 0),
        "internal_doors_open": room.get("internal_doors_open", 0),
        "temperature_sensors_count": room.get("temperature_sensors_count", 0),
        "humidity_sensors_count": room.get("humidity_sensors_count", 0),
        "co2_sensors_count": room.get("co2_sensors_count", 0),
        "pressure_sensors_count": room.get("pressure_sensors_count", 0),
        "pm1_0_sensors_count": room.get("pm1_0_sensors_count", 0),
        "pm2_5_sensors_count": room.get("pm2_5_sensors_count", 0),
        "pm10_0_sensors_count": room.get("pm10_0_sensors_count", 0),
        "mold_sensors_count": room.get("mold_sensors_count", 0),
        "voc": room.get("voc"),
        "formaldehyde": room.get("formaldehyde"),
        "voc_sensors_count": room.get("voc_sensors_count", 0),
        "formaldehyde_sensors_count": room.get("formaldehyde_sensors_count", 0),
        # Configured sensors that gave no reading (drives the unknown verdict).
        "temperature_sensors_missing": room.get("temperature_sensors_missing", 0),
        "humidity_sensors_missing": room.get("humidity_sensors_missing", 0),
        "co2_sensors_missing": room.get("co2_sensors_missing", 0),
        "voc_sensors_missing": room.get("voc_sensors_missing", 0),
        "formaldehyde_sensors_missing": room.get("formaldehyde_sensors_missing", 0),
        "pressure_sensors_missing": room.get("pressure_sensors_missing", 0),
        "pm1_0_sensors_missing": room.get("pm1_0_sensors_missing", 0),
        "pm2_5_sensors_missing": room.get("pm2_5_sensors_missing", 0),
        "pm10_0_sensors_missing": room.get("pm10_0_sensors_missing", 0),
        "mold_sensors_missing": room.get("mold_sensors_missing", 0),
    }


# ── Global climate data ────────────────────────────────────────────────────────

@websocket_command({"type": f"{DOMAIN}/get_climate_data"})
@callback
def ws_get_climate_data(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Return full climate data: hub averages, severity, trends, ventilation, all rooms."""
    coordinator = _get_coordinator(hass)
    if not coordinator:
        connection.send_error(msg["id"], "not_ready", "Integration not ready")
        return
    try:
        data = coordinator.data or {}
        rooms_raw = data.get("rooms", {})

        rooms_out = [_room_payload(name, room) for name, room in rooms_raw.items()]

        # Sort rooms: critical first, then warning, then good
        status_order = {"critical": 0, "warning": 1, "good": 2}
        rooms_out.sort(key=lambda r: (status_order.get(r["status"], 3), -r["severity"]))

        averages = data.get("averages", {})
        trends   = data.get("trends", {})
        ventilation = data.get("ventilation", {})

        connection.send_result(msg["id"], {
            "version":          __version__,
            "severity":         round(data.get("severity", 0), 1),
            "status":           data.get("status", "good"),
            "open_windows":     data.get("open_windows", []),
            "open_windows_count": len(data.get("open_windows", [])),
            "open_internal_doors": data.get("open_internal_doors", []),
            "air_circulation":  data.get("air_circulation", "poor"),
            "averages": {
                "humidity":    averages.get("humidity"),
                "temperature": averages.get("temperature"),
                "co2":         averages.get("co2"),
                "voc":         averages.get("voc"),
                "formaldehyde": averages.get("formaldehyde"),
                "pressure":    averages.get("pressure"),
                "pm1_0":       averages.get("pm1_0"),
                "pm2_5":       averages.get("pm2_5"),
                "pm10_0":      averages.get("pm10_0"),
                "air_quality": averages.get("air_quality", "good"),
            },
            "mold_risk": data.get("mold_risk", "low"),
            "dehumidifier_recommendation": data.get("dehumidifier_recommendation", "no"),
            "trends": {
                "humidity": trends.get("humidity", "stable"),
                "co2":      trends.get("co2", "stable"),
                "severity": trends.get("severity", "stable"),
            },
            "ventilation": {
                "status":           ventilation.get("status", "no"),
                "reason":           ventilation.get("reason", []),
                "rooms":            ventilation.get("rooms", []),
                "outdoor_temp":     ventilation.get("outdoor_temp"),
                "outdoor_humidity": ventilation.get("outdoor_humidity"),
                "weather_configured": bool(coordinator.weather_entity),
            },
            "rooms":   rooms_out,
            "room_count": len(rooms_out),
        })
    except Exception as err:  # noqa: BLE001 -- answer the client with an error instead of no reply
        _LOGGER.error("Error in ws_get_climate_data: %s", err, exc_info=True)
        connection.send_error(msg["id"], "unknown_error", str(err))


# ── Per-room detail data ───────────────────────────────────────────────────────

_ROOM_DATA_SCHEMA: dict[Any, Any] = {
    "type": f"{DOMAIN}/get_room_data",
    vol.Required("room_name"): str,
}

@websocket_command(_ROOM_DATA_SCHEMA)
@callback
def ws_get_room_data(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Return detailed data for a specific room."""
    coordinator = _get_coordinator(hass)
    if not coordinator:
        connection.send_error(msg["id"], "not_ready", "Integration not ready")
        return
    try:
        data = coordinator.data or {}
        room_name = msg["room_name"]
        rooms = data.get("rooms", {})

        if room_name not in rooms:
            connection.send_error(msg["id"], "room_not_found", f"Room '{room_name}' not found")
            return

        room = rooms[room_name]

        connection.send_result(msg["id"], _room_payload(room_name, room))
    except Exception as err:  # noqa: BLE001 -- answer the client with an error instead of no reply
        _LOGGER.error("Error in ws_get_room_data: %s", err, exc_info=True)
        connection.send_error(msg["id"], "unknown_error", str(err))


# ── Several rooms in one call ──────────────────────────────────────────────────

_ROOMS_DATA_SCHEMA: dict[Any, Any] = {
    "type": f"{DOMAIN}/get_rooms_data",
    vol.Required("room_names"): [str],
}

@websocket_command(_ROOMS_DATA_SCHEMA)
@callback
def ws_get_rooms_data(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Return detailed data for several rooms in one reply.

    Each room is answered on its own, as {"ok": True, "data": ...} or
    {"ok": False, "code": ..., "message": ...}, so one unknown room does not hide the others.
    """
    coordinator = _get_coordinator(hass)
    if not coordinator:
        connection.send_error(msg["id"], "not_ready", "Integration not ready")
        return
    try:
        rooms = (coordinator.data or {}).get("rooms", {})
        result: dict[str, dict[str, Any]] = {}
        for room_name in msg["room_names"]:
            if room_name not in rooms:
                result[room_name] = {
                    "ok": False,
                    "code": "room_not_found",
                    "message": f"Room '{room_name}' not found",
                }
                continue
            result[room_name] = {"ok": True, "data": _room_payload(room_name, rooms[room_name])}
        connection.send_result(msg["id"], {"rooms": result})
    except Exception as err:  # noqa: BLE001 -- answer the client with an error instead of no reply
        _LOGGER.error("Error in ws_get_rooms_data: %s", err, exc_info=True)
        connection.send_error(msg["id"], "unknown_error", str(err))
