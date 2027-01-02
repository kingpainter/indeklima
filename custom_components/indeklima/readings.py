# VERSION: 4.5.15
"""Coordinator layer: sensor readings: smoothed PM, sensor values and weather.

Version: 4.5.15
"""

from __future__ import annotations

import statistics
from collections import deque
from typing import Any
from .const import PM_SMOOTHING_SAMPLES
from .repairs import raise_sensor_unavailable_issue, clear_sensor_unavailable_issue
from .base import CoordinatorBase

_UG_M3_UNITS = ("µg/m³", "μg/m³")

VOC_PPB_TO_MG_M3 = 92.14 / 24050

class CoordinatorReadings(CoordinatorBase):
    """CoordinatorReadings: sensor readings: smoothed PM, sensor values and weather."""

    def _smooth_pm(self, room_name: str | None, key: str, value: float) -> float:
        """Return the median of the last PM_SMOOTHING_SAMPLES readings for a room."""
        samples = self._pm_samples.setdefault(
            (room_name, key), deque(maxlen=PM_SMOOTHING_SAMPLES)
        )
        samples.append(value)
        return statistics.median(samples)

    def _get_sensor_values(
        self, entity_ids: list[str], room_name: str = "", metric: str = ""
    ) -> list[float]:
        """Get numeric values from multiple sensors."""
        values = []
        for entity_id in entity_ids:
            if not entity_id:
                continue
            state = self.hass.states.get(entity_id)
            if state and state.state not in ("unknown", "unavailable"):
                try:
                    value = float(state.state)
                    unit = state.attributes.get("unit_of_measurement")
                    if metric == "formaldehyde" and unit in _UG_M3_UNITS:
                        value /= 1000
                    elif metric == "voc" and unit == "ppb":
                        value *= VOC_PPB_TO_MG_M3
                    values.append(value)
                    # Clear any existing repair issue for this sensor
                    if room_name:
                        clear_sensor_unavailable_issue(
                            self.hass, self.entry.entry_id, entity_id
                        )
                except (ValueError, TypeError):
                    pass
            else:
                # Sensor is unavailable — raise a repair issue
                if room_name:
                    raise_sensor_unavailable_issue(
                        self.hass, self.entry.entry_id, room_name, entity_id
                    )
        return values

    def _get_weather_data(self) -> dict[str, float]:
        """Get weather data for ventilation recommendation.

        Tries multiple attribute keys to support different HA weather integrations.
        Standard weather entities use 'temperature' and 'humidity'.
        Some integrations also expose 'current_temperature'.
        """
        weather_data: dict[str, Any] = {}

        if not self.weather_entity:
            return weather_data

        state = self.hass.states.get(self.weather_entity)
        if not state or state.state in ("unknown", "unavailable"):
            return weather_data

        attrs = state.attributes

        # Temperature — try multiple keys
        for temp_key in ("temperature", "current_temperature"):
            val = attrs.get(temp_key)
            if val is not None:
                try:
                    weather_data["temperature"] = float(val)
                    break
                except (ValueError, TypeError):
                    pass

        # Humidity — try multiple keys
        for hum_key in ("humidity", "current_humidity"):
            val = attrs.get(hum_key)
            if val is not None:
                try:
                    weather_data["humidity"] = float(val)
                    break
                except (ValueError, TypeError):
                    pass

        return weather_data
