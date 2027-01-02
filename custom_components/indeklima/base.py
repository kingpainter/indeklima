# VERSION: 4.5.14
"""Coordinator layer: shared state, configuration and small lookups.

Version: 4.5.14
"""

from __future__ import annotations

import logging
from collections import deque
from datetime import timedelta, datetime
from typing import Any
from homeassistant.util import dt as dt_util
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from .const import DOMAIN, CONF_ROOMS, CONF_PM2_5_MAX, CONF_PM10_0_MAX, CONF_PM2_5_MAX_SUMMER, CONF_PM2_5_MAX_WINTER, CONF_PM10_0_MAX_SUMMER, CONF_PM10_0_MAX_WINTER, DEFAULT_PM2_5_MAX, DEFAULT_PM10_0_MAX, DEFAULT_PM2_5_MAX_SUMMER, DEFAULT_PM2_5_MAX_WINTER, DEFAULT_PM10_0_MAX_SUMMER, DEFAULT_PM10_0_MAX_WINTER, CONF_QUIET_HOURS_START, CONF_QUIET_HOURS_END, CONF_ROOM_QUIET_HOURS_START, CONF_ROOM_QUIET_HOURS_END, DEFAULT_QUIET_HOURS_START, DEFAULT_QUIET_HOURS_END, DEHUM_MODE_MANUAL, DEHUM_MODE_AUTO, CONF_WEATHER_ENTITY, CONF_HUMIDITY_SUMMER_MAX, CONF_HUMIDITY_WINTER_MAX, CONF_CO2_MAX, CONF_VOC_MAX, CONF_FORMALDEHYDE_MAX, CONF_MOLD_RISK_HUMIDITY, CONF_MOLD_RISK_TEMP_MIN, CONF_MOLD_RISK_TEMP_MAX, DEFAULT_HUMIDITY_SUMMER_MAX, DEFAULT_HUMIDITY_WINTER_MAX, DEFAULT_CO2_MAX, DEFAULT_VOC_MAX, DEFAULT_FORMALDEHYDE_MAX, DEFAULT_MOLD_RISK_HUMIDITY, DEFAULT_MOLD_RISK_TEMP_MIN, DEFAULT_MOLD_RISK_TEMP_MAX, SCAN_INTERVAL, STATUS_GOOD, STATUS_WARNING, STATUS_CRITICAL, SEASON_SUMMER, CIRCULATION_GOOD, CIRCULATION_MODERATE, CIRCULATION_POOR
from .house_voice import HvMemory, HvStatus
from .house_voice_hello import HouseVoiceHello

_LOGGER = logging.getLogger("custom_components.indeklima")

class CoordinatorBase(DataUpdateCoordinator):
    """CoordinatorBase: shared state, configuration and small lookups."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize."""
        self.hass = hass
        self.entry = entry
        self.rooms = entry.data.get(CONF_ROOMS, [])
        # House Voice strings, loaded per HA language in sensor.async_setup_entry
        self.hv_texts: dict[str, str] = {}
        # House Voice: what was already spoken, and what the last push did
        self.hv_memory = HvMemory()
        self.hv_status = HvStatus()
        # House Voice hello: registered only after an answered hello (contract v2.1)
        self.hv_hello: HouseVoiceHello | None = None

        # Get thresholds from options
        self.humidity_summer_max = entry.options.get(
            CONF_HUMIDITY_SUMMER_MAX, DEFAULT_HUMIDITY_SUMMER_MAX
        )
        self.humidity_winter_max = entry.options.get(
            CONF_HUMIDITY_WINTER_MAX, DEFAULT_HUMIDITY_WINTER_MAX
        )
        self.co2_max = entry.options.get(CONF_CO2_MAX, DEFAULT_CO2_MAX)
        self.voc_max = entry.options.get(CONF_VOC_MAX, DEFAULT_VOC_MAX)
        self.formaldehyde_max = entry.options.get(
            CONF_FORMALDEHYDE_MAX, DEFAULT_FORMALDEHYDE_MAX
        )
        # PM thresholds (WHO guidelines) - both static and seasonal
        self.pm2_5_max = entry.options.get(CONF_PM2_5_MAX, DEFAULT_PM2_5_MAX)
        self.pm10_0_max = entry.options.get(CONF_PM10_0_MAX, DEFAULT_PM10_0_MAX)
        self.pm2_5_max_summer = entry.options.get(CONF_PM2_5_MAX_SUMMER, DEFAULT_PM2_5_MAX_SUMMER)
        self.pm2_5_max_winter = entry.options.get(CONF_PM2_5_MAX_WINTER, DEFAULT_PM2_5_MAX_WINTER)
        self.pm10_0_max_summer = entry.options.get(CONF_PM10_0_MAX_SUMMER, DEFAULT_PM10_0_MAX_SUMMER)
        self.pm10_0_max_winter = entry.options.get(CONF_PM10_0_MAX_WINTER, DEFAULT_PM10_0_MAX_WINTER)

        # Mold risk thresholds
        self.mold_risk_humidity = entry.options.get(
            CONF_MOLD_RISK_HUMIDITY, DEFAULT_MOLD_RISK_HUMIDITY
        )
        self.mold_risk_temp_min = entry.options.get(
            CONF_MOLD_RISK_TEMP_MIN, DEFAULT_MOLD_RISK_TEMP_MIN
        )
        self.mold_risk_temp_max = entry.options.get(
            CONF_MOLD_RISK_TEMP_MAX, DEFAULT_MOLD_RISK_TEMP_MAX
        )

        # Weather entity
        self.weather_entity = entry.options.get(CONF_WEATHER_ENTITY)

        # Quiet hours (hub-level default; rooms may override via
        # CONF_ROOM_QUIET_HOURS_START/END on the room dict)
        self.quiet_hours_start = entry.options.get(
            CONF_QUIET_HOURS_START, DEFAULT_QUIET_HOURS_START
        )
        self.quiet_hours_end = entry.options.get(
            CONF_QUIET_HOURS_END, DEFAULT_QUIET_HOURS_END
        )

        # Dehumidifier control state per room: {room_name: {"mode": ..., "unsub_timer": ...}}
        self._dehumidifier_state: dict[str, dict[str, Any]] = {}
        self._pm_filter_state: dict[str, dict[str, Any]] = {}
        self._button_unsubs: list[Any] = []

        # LED critical-alarm blink timers per room: {room_name: unsub_callable}
        self._led_blink_unsubs: dict[str, Any] = {}

        # Critical-status start timestamp per room (independent of LED/dehumidifier
        # config -- tracks the room's own severity status for any room)
        self._room_critical_since: dict[str, datetime | None] = {}

        # Recent PM readings per room, used for the median smoothing
        self._pm_samples: dict[tuple[str | None, str], deque[float]] = {}

        # History for trends
        self.history: dict[str, list[tuple[datetime, float]]] = {
            "humidity": [],
            "co2": [],
            "severity": [],
            "pm2_5": [],
            "pm10_0": [],
        }

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=SCAN_INTERVAL),
        )

    def _get_humidity_max(self) -> float:
        """Get max humidity based on season."""
        season = self._get_season()
        if season == SEASON_SUMMER:
            return float(self.humidity_summer_max)
        return float(self.humidity_winter_max)

    def _get_season(self) -> str:
        """Get current season (summer or winter) based on month.
        
        Summer: May-September (months 5-9)
        Winter: October-April (months 10-12, 1-4)
        """
        month = dt_util.now().month
        return "summer" if 5 <= month <= 9 else "winter"

    def _get_pm2_5_max(self) -> float:
        """Get current PM2.5 threshold based on season."""
        season = self._get_season()
        return float(self.pm2_5_max_summer if season == "summer" else self.pm2_5_max_winter)

    def _get_pm10_0_max(self) -> float:
        """Get current PM10.0 threshold based on season."""
        season = self._get_season()
        return float(self.pm10_0_max_summer if season == "summer" else self.pm10_0_max_winter)

    def _get_status_from_severity(self, severity: float) -> str:
        """Convert severity score to status."""
        if severity < 30:
            return STATUS_GOOD
        elif severity < 60:
            return STATUS_WARNING
        return STATUS_CRITICAL

    def _get_quiet_hours(self, room: dict[str, Any]) -> tuple[int, int]:
        """Get the (start, end) quiet hours for a room.

        Falls back to the hub-level default if the room has no override.
        """
        start = room.get(CONF_ROOM_QUIET_HOURS_START, self.quiet_hours_start)
        end = room.get(CONF_ROOM_QUIET_HOURS_END, self.quiet_hours_end)
        return start, end

    def _is_quiet_hours(self, room: dict[str, Any]) -> bool:
        """Check whether it is currently quiet hours for a room.

        Windows that cross midnight (22 to 7) and daytime windows (9 to 17) both work.
        Equal start and end means no quiet hours.
        """
        start, end = self._get_quiet_hours(room)
        if start == end:
            return False
        hour = dt_util.now().hour
        if start < end:
            return start <= hour < end
        return hour >= start or hour < end

    def _calculate_air_circulation(self, total_internal_doors: int) -> str:
        """Calculate air circulation status based on open internal doors."""
        if total_internal_doors >= 3:
            return CIRCULATION_GOOD
        elif total_internal_doors >= 1:
            return CIRCULATION_MODERATE
        return CIRCULATION_POOR

    def _mode_to_led_color(self, mode: str) -> str:
        """Map a dehumidifier control mode to its base LED colour (before alarm override)."""
        if mode == DEHUM_MODE_MANUAL:
            return "blue"
        if mode == DEHUM_MODE_AUTO:
            return "yellow"
        return "off"
