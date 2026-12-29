# VERSION: 4.0.6
"""Coordinator layer: periodic update and per-room processing.

Version: 4.0.6
"""

from __future__ import annotations

import logging
from typing import Any
from homeassistant.util import dt as dt_util
from homeassistant.helpers.update_coordinator import UpdateFailed
from .const import CONF_HUMIDITY_SENSORS, CONF_TEMPERATURE_SENSORS, CONF_CO2_SENSORS, CONF_VOC_SENSORS, CONF_FORMALDEHYDE_SENSORS, CONF_PRESSURE_SENSORS, CONF_PM1_0_SENSORS, CONF_PM2_5_SENSORS, CONF_PM10_0_SENSORS, CONF_MOLD_SENSORS, CONF_DEHUMIDIFIER, CONF_DEHUMIDIFIER_LED, CONF_PM_FILTER_DEVICE, CONF_ROOM_LED_CRITICAL_SEVERITY, DEFAULT_LED_CRITICAL_SEVERITY, DEHUM_LED_RECOVERY_CYCLES, DEHUM_MODE_OFF, AIR_QUALITY_GOOD, CONF_WINDOW_SENSORS, CONF_WINDOW_ENTITY, CONF_WINDOW_IS_OUTDOOR, MOLD_RISK_LOW, DEHUMIDIFIER_NO, STATUS_GOOD, STATUS_CRITICAL, CIRCULATION_POOR, CIRCULATION_BONUS
from .house_voice import async_send_briefing
from .repairs import raise_coordinator_failed_issue, clear_coordinator_failed_issue
from .control import CoordinatorControl

_LOGGER = logging.getLogger("custom_components.indeklima")

class CoordinatorUpdate(CoordinatorControl):
    """CoordinatorUpdate: periodic update and per-room processing."""

    # ── Module-level lookup tables (defined once, not per call) ─────────────
    _MOLD_SCORE: dict[str, int] = {
        "low": 0,
        "moderate": 1,
        "high": 2,
        "critical": 3,
    }

    _MOLD_FROM_SCORE: list[str] = ["low", "moderate", "high", "critical"]

    _DEHUM_SCORE: dict[str, int] = {"no": 0, "optional": 1, "yes": 2}

    _DEHUM_FROM_SCORE: list[str] = ["no", "optional", "yes"]

    _AIR_QUALITY_SCORE: dict[str, int] = {
        "good": 0,
        "moderate": 1,
        "poor": 2,
        "unhealthy": 3,
    }

    _AIR_QUALITY_FROM_SCORE: list[str] = ["good", "moderate", "poor", "unhealthy"]

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data from sensors."""
        try:
            result = await self._async_do_update()
            # Speech runs in the background so a slow House Voice never delays the sensor update
            self.hass.async_create_task(
                async_send_briefing(self.hass, self, self.hv_memory, self.hv_status, dt_util.utcnow())
            )
            # Clear coordinator-failed issue on successful update
            clear_coordinator_failed_issue(self.hass, self.entry.entry_id)
            return result
        except UpdateFailed:
            raise
        except Exception as err:
            raise_coordinator_failed_issue(self.hass, self.entry.entry_id, str(err))
            raise UpdateFailed(f"Unexpected error: {err}") from err

    async def _async_do_update(self) -> dict[str, Any]:
        """Internal update implementation."""
        data: dict[str, Any] = {
            "rooms": {},
            "averages": {},
            "severity": 0,
            "status": STATUS_GOOD,
            "open_windows": [],
            "open_internal_doors": [],
            "air_circulation": CIRCULATION_POOR,
            "trends": {},
            "ventilation": {},
        }

        all_humidity: list[float] = []
        all_temperature: list[float] = []
        all_co2: list[float] = []
        all_voc: list[float] = []
        all_formaldehyde: list[float] = []
        all_pressure: list[float] = []
        all_pm1_0: list[float] = []
        all_pm2_5: list[float] = []
        all_pm10_0: list[float] = []
        all_severity: list[float] = []
        all_mold_risk_scores: list[int] = []

        total_outdoor_windows_open = 0
        total_internal_doors_open = 0

        # Process each room
        for room in self.rooms:
            room_name: str = room.get("name", "")
            try:
                room_data = self._process_room(room, data)
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning(
                    "Indeklima: error processing room '%s' — skipping: %s",
                    room_name,
                    err,
                )
                continue

            all_severity.append(room_data.get("severity", 0.0))
            if "humidity" in room_data:
                all_humidity.append(room_data["humidity"])
            if "temperature" in room_data:
                all_temperature.append(room_data["temperature"])
            if "co2" in room_data:
                all_co2.append(room_data["co2"])
            if "voc" in room_data:
                all_voc.append(room_data["voc"])
            if "formaldehyde" in room_data:
                all_formaldehyde.append(room_data["formaldehyde"])
            if "pressure" in room_data:
                all_pressure.append(room_data["pressure"])
            if "pm1_0" in room_data:
                all_pm1_0.append(room_data["pm1_0"])
            if "pm2_5" in room_data:
                all_pm2_5.append(room_data["pm2_5"])
            if "pm10_0" in room_data:
                all_pm10_0.append(room_data["pm10_0"])
            all_mold_risk_scores.append(
                self._MOLD_SCORE.get(room_data.get("mold_risk", MOLD_RISK_LOW), 0)
            )
            total_outdoor_windows_open += room_data.get("outdoor_windows_open", 0)
            total_internal_doors_open += room_data.get("internal_doors_open", 0)
            data["rooms"][room_name] = room_data


        # Calculate global averages
        def _avg(lst: list[float]) -> float:
            return sum(lst) / len(lst)

        if all_humidity:
            data["averages"]["humidity"] = _avg(all_humidity)
        if all_temperature:
            data["averages"]["temperature"] = _avg(all_temperature)
        if all_co2:
            data["averages"]["co2"] = _avg(all_co2)
        if all_voc:
            data["averages"]["voc"] = _avg(all_voc)
        if all_formaldehyde:
            data["averages"]["formaldehyde"] = _avg(all_formaldehyde)
        if all_pressure:
            data["averages"]["pressure"] = _avg(all_pressure)
        if all_pm1_0:
            data["averages"]["pm1_0"] = _avg(all_pm1_0)
        if all_pm2_5:
            data["averages"]["pm2_5"] = _avg(all_pm2_5)
        if all_pm10_0:
            data["averages"]["pm10_0"] = _avg(all_pm10_0)

        # Calculate global severity
        if all_severity:
            global_severity = sum(all_severity) / len(all_severity)

            # Apply air circulation bonus
            if total_internal_doors_open > 0:
                global_severity *= CIRCULATION_BONUS  # 5% reduction

            data["severity"] = round(global_severity, 1)
            data["status"] = self._get_status_from_severity(global_severity)

        # Calculate air circulation
        data["air_circulation"] = self._calculate_air_circulation(total_internal_doors_open)

        # Calculate global mold risk (worst-room level)
        if all_mold_risk_scores:
            data["mold_risk"] = self._MOLD_FROM_SCORE[max(all_mold_risk_scores)]
        else:
            data["mold_risk"] = MOLD_RISK_LOW

        # Calculate global air quality (worst-room: unhealthy > poor > moderate > good)
        air_quality_scores = [
            self._AIR_QUALITY_SCORE.get(r.get("air_quality", AIR_QUALITY_GOOD), 0)
            for r in data["rooms"].values()
        ]
        data["air_quality"] = (
            self._AIR_QUALITY_FROM_SCORE[max(air_quality_scores)] if air_quality_scores else AIR_QUALITY_GOOD
        )

        # Calculate global dehumidifier recommendation (worst-room: yes > optional > no)
        dehum_scores = [
            self._DEHUM_SCORE.get(r.get("dehumidifier_recommendation", DEHUMIDIFIER_NO), 0)
            for r in data["rooms"].values()
        ]
        data["dehumidifier_recommendation"] = (
            self._DEHUM_FROM_SCORE[max(dehum_scores)] if dehum_scores else DEHUMIDIFIER_NO
        )

        # Calculate trends
        if all_humidity:
            data["trends"]["humidity"] = self._calculate_trend(
                "humidity", sum(all_humidity) / len(all_humidity)
            )
        if all_co2:
            data["trends"]["co2"] = self._calculate_trend(
                "co2", sum(all_co2) / len(all_co2)
            )
        if all_severity:
            data["trends"]["severity"] = self._calculate_trend(
                "severity", data["severity"]
            )

        # Calculate ventilation recommendation
        data["ventilation"] = self._calculate_ventilation_recommendation(data)

        return data

    def _process_room(self, room: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
        """Process a single room and return its room_data dict.

        Isolated so a bad sensor in one room cannot abort the full update cycle.
        """
        room_name: str = room.get("name", "")
        room_data: dict[str, Any] = {}

        # ── Scalar sensor groups ─────────────────────────────────────────────
        for conf_key, data_key in (
            (CONF_HUMIDITY_SENSORS, "humidity"),
            (CONF_TEMPERATURE_SENSORS, "temperature"),
            (CONF_CO2_SENSORS, "co2"),
            (CONF_VOC_SENSORS, "voc"),
            (CONF_FORMALDEHYDE_SENSORS, "formaldehyde"),
            (CONF_PRESSURE_SENSORS, "pressure"),
            (CONF_PM1_0_SENSORS, "pm1_0"),
            (CONF_PM2_5_SENSORS, "pm2_5"),
            (CONF_PM10_0_SENSORS, "pm10_0"),
        ):
            if sensors := room.get(conf_key):
                values = self._get_sensor_values(sensors, room_name, metric=data_key)
                # Configured sensors that gave no reading. Used so a room is never called ok
                # while one of its sensors is unavailable.
                room_data[f"{data_key}_sensors_missing"] = len([s for s in sensors if s]) - len(values)
                if values:
                    average = sum(values) / len(values)
                    if data_key in ("pm1_0", "pm2_5", "pm10_0"):
                        average = self._smooth_pm(room_name, data_key, average)
                    room_data[data_key] = average
                    room_data[f"{data_key}_sensors_count"] = len(values)

        # ── Dedicated mold sensors (optional) ─────────────────────────────────
        if mold_sensors := room.get(CONF_MOLD_SENSORS):
            values = self._get_sensor_values(mold_sensors, room_name)
            room_data["mold_sensors_missing"] = len([s for s in mold_sensors if s]) - len(values)
            if values:
                room_data["mold_humidity"] = sum(values) / len(values)
                room_data["mold_sensors_count"] = len(values)

        mold_humidity = room_data.get("mold_humidity", room_data.get("humidity"))
        room_data["mold_risk"] = self._calculate_mold_risk(
            mold_humidity, room_data.get("temperature")
        )

        # ── Air quality assessment ────────────────────────────────────────────
        room_data["air_quality"] = self._calculate_air_quality(room_data)

        # ── Window / door sensors ─────────────────────────────────────────────
        room_outdoor_open = 0
        room_internal_open = 0
        for window in room.get(CONF_WINDOW_SENSORS, []):
            if isinstance(window, str):
                entity_id = window
                is_outdoor = True
            elif isinstance(window, dict):
                entity_id = window.get(CONF_WINDOW_ENTITY, "")
                is_outdoor = window.get(CONF_WINDOW_IS_OUTDOOR, True)
            else:
                continue
            if not entity_id:
                continue
            state = self.hass.states.get(entity_id)
            if state and state.state == "on":
                if is_outdoor:
                    room_outdoor_open += 1
                    if room_name not in data["open_windows"]:
                        data["open_windows"].append(room_name)
                else:
                    room_internal_open += 1
                    if room_name not in data["open_internal_doors"]:
                        data["open_internal_doors"].append(room_name)
        room_data["outdoor_windows_open"] = room_outdoor_open
        room_data["internal_doors_open"] = room_internal_open

        # ── Severity & status ─────────────────────────────────────────────────
        severity = self._calculate_severity(room_data)
        room_data["severity"] = severity
        room_data["status"] = self._get_status_from_severity(severity)

        # ── Critical-status timestamp tracking (ALL rooms, independent of LED) ──
        # Reflects the room's true, real-time severity status -- no hysteresis.
        if room_data["status"] == STATUS_CRITICAL:
            since = self._room_critical_since.get(room_name)
            if since is None:
                since = dt_util.utcnow()
                self._room_critical_since[room_name] = since
            room_data["critical_since"] = since.isoformat()
        else:
            self._room_critical_since[room_name] = None

        # ── Dehumidifier recommendation ───────────────────────────────────────
        has_dehumidifier = bool(room.get(CONF_DEHUMIDIFIER))
        room_data["has_dehumidifier"] = has_dehumidifier
        room_data["dehumidifier_recommendation"] = (
            self._calculate_dehumidifier_recommendation(room_data, room)
            if has_dehumidifier
            else DEHUMIDIFIER_NO
        )

        # ── Dehumidifier auto-control (actual switch on/off) ────────────────────
        if has_dehumidifier:
            self._maybe_auto_control_dehumidifier(room, room_data)
        room_data["dehumidifier_mode"] = self._dehumidifier_state.get(
            room_name, {}
        ).get("mode", DEHUM_MODE_OFF)

        # ── PM filter auto-control (actual switch on/off) ───────────────────────
        has_pm_filter = bool(room.get(CONF_PM_FILTER_DEVICE))
        if has_pm_filter:
            self._maybe_auto_control_pm_filter(room, room_data)

        # ── LED critical-alert refresh (every cycle, independent of mode changes) ──
        # A blinking RED alarm always overrides the manual/auto colour. Hysteresis
        # (DEHUM_LED_RECOVERY_CYCLES consecutive non-critical cycles) prevents
        # flicker right around the threshold. The threshold is per-room
        # configurable via CONF_ROOM_LED_CRITICAL_SEVERITY -- LED-only, does NOT
        # affect the room's official status/severity classification.
        led_entity = room.get(CONF_DEHUMIDIFIER_LED)
        if led_entity:
            state_entry = self._dehumidifier_state.setdefault(
                room_name, {"mode": DEHUM_MODE_OFF, "unsub_timer": None}
            )
            led_threshold = room.get(
                CONF_ROOM_LED_CRITICAL_SEVERITY, DEFAULT_LED_CRITICAL_SEVERITY
            )
            is_led_critical = room_data["severity"] >= led_threshold

            if is_led_critical:
                state_entry["recovery_count"] = 0
                if not state_entry.get("led_alarm_active"):
                    state_entry["led_alarm_active"] = True
                    state_entry["led_color"] = "red"
                    self._async_start_led_alarm_blink(room)
            elif state_entry.get("led_alarm_active"):
                state_entry["recovery_count"] = state_entry.get("recovery_count", 0) + 1
                if state_entry["recovery_count"] >= DEHUM_LED_RECOVERY_CYCLES:
                    state_entry["led_alarm_active"] = False
                    state_entry["recovery_count"] = 0
                    self._async_stop_led_alarm_blink(room_name)
                    current_mode = state_entry.get("mode", DEHUM_MODE_OFF)
                    desired_color = self._mode_to_led_color(current_mode)
                    self._async_apply_led_color(room, desired_color)
                    state_entry["led_color"] = desired_color
                # else: still within the hysteresis window -- keep blinking
            else:
                # Not in alarm and not critical -- normal mode-colour refresh
                current_mode = state_entry.get("mode", DEHUM_MODE_OFF)
                desired_color = self._mode_to_led_color(current_mode)
                if state_entry.get("led_color") != desired_color:
                    self._async_apply_led_color(room, desired_color)
                    state_entry["led_color"] = desired_color

            # Expose alarm state on room_data so the frontend can mirror it
            # (the physical LED itself is not visible remotely)
            room_data["led_alarm_active"] = state_entry.get("led_alarm_active", False)

        return room_data
