# VERSION: 4.0.0
"""Coordinator layer: mold risk, air quality, severity, trend and recommendations.

Version: 4.0.0
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from homeassistant.util import dt as dt_util
from .const import AIR_QUALITY_GOOD, AIR_QUALITY_MODERATE, AIR_QUALITY_POOR, AIR_QUALITY_UNHEALTHY, MOLD_RISK_LOW, MOLD_RISK_MODERATE, MOLD_RISK_HIGH, MOLD_RISK_CRITICAL, DEHUMIDIFIER_YES, DEHUMIDIFIER_NO, DEHUMIDIFIER_OPTIONAL, TREND_WINDOW, TREND_RISING, TREND_FALLING, TREND_STABLE, VENTILATION_YES, VENTILATION_NO, VENTILATION_OPTIONAL
from .readings import CoordinatorReadings

class CoordinatorCalculations(CoordinatorReadings):
    """CoordinatorCalculations: mold risk, air quality, severity, trend and recommendations."""

    def _calculate_mold_risk(self, humidity: float | None, temperature: float | None) -> str:
        """Calculate mold risk level from humidity and temperature.

        Mold growth is favoured when:
          - Relative humidity is sustained above ~70 %
          - Temperature is between 5 °C and 35 °C

        Returns one of: MOLD_RISK_LOW / MODERATE / HIGH / CRITICAL.
        """
        if humidity is None:
            return MOLD_RISK_LOW

        temp_in_range = True
        if temperature is not None:
            temp_in_range = self.mold_risk_temp_min <= temperature <= self.mold_risk_temp_max

        if not temp_in_range:
            return MOLD_RISK_LOW

        if humidity >= self.mold_risk_humidity + 15:   # ≥85 %
            return MOLD_RISK_CRITICAL
        elif humidity >= self.mold_risk_humidity + 5:  # ≥75 %
            return MOLD_RISK_HIGH
        elif humidity >= self.mold_risk_humidity:       # ≥70 %
            return MOLD_RISK_MODERATE
        return MOLD_RISK_LOW

    def _calculate_air_quality(self, room_data: dict[str, Any]) -> str:
        """Determine air quality status using deterministic priority (humidity-intelligence pattern).

        Priority order (worst wins):
        1. PM10 breach × 1.5 → UNHEALTHY (coarse + fine = severe respiratory impact)
        2. PM2.5 breach × 1.2 → POOR (significant respiratory issue)
        3. PM10 breach → POOR (elevated but not critical)
        4. PM2.5 breach → MODERATE (elevated, monitor)
        5. PM1.0 heuristic → MODERATE
        6. All normal → GOOD

        Returns one of: AIR_QUALITY_GOOD / MODERATE / POOR / UNHEALTHY
        """
        pm10 = room_data.get("pm10_0")
        pm2_5 = room_data.get("pm2_5")
        pm1_0 = room_data.get("pm1_0")

        # Deterministic priority checks (worst wins)
        if pm10 is not None and pm10 > self._get_pm10_0_max() * 1.5:
            return AIR_QUALITY_UNHEALTHY

        if pm2_5 is not None and pm2_5 > self._get_pm2_5_max() * 1.2:
            return AIR_QUALITY_POOR

        if pm10 is not None and pm10 > self._get_pm10_0_max():
            return AIR_QUALITY_POOR

        if pm2_5 is not None and pm2_5 > self._get_pm2_5_max():
            return AIR_QUALITY_MODERATE

        if pm1_0 is not None and pm1_0 > self._get_pm2_5_max() * 0.7:  # Heuristic
            return AIR_QUALITY_MODERATE

        return AIR_QUALITY_GOOD

    def _calculate_severity(self, room_data: dict[str, Any]) -> float:
        """Calculate severity score for a room (0-100, lower is better)."""
        severity = 0.0
        humidity_max = self._get_humidity_max()

        # Humidity severity (0-30 points)
        if "humidity" in room_data:
            humidity = room_data["humidity"]
            if humidity > humidity_max:
                excess = humidity - humidity_max
                severity += min(30, excess * 3)

        # CO2 severity (0-30 points)
        if "co2" in room_data:
            co2 = room_data["co2"]
            if co2 > self.co2_max:
                excess = co2 - self.co2_max
                severity += min(30, (excess / 1000) * 30)

        # VOC severity (0-20 points)
        if "voc" in room_data:
            voc = room_data["voc"]
            if voc > self.voc_max:
                excess = voc - self.voc_max
                severity += min(20, excess * 5)

        # Formaldehyde severity (0-20 points)
        if "formaldehyde" in room_data:
            formaldehyde = room_data["formaldehyde"]
            if formaldehyde > self.formaldehyde_max:
                excess = formaldehyde - self.formaldehyde_max
                severity += min(20, excess * 50)


        # PM2.5 severity (0-15 points) — impacts respiratory health
        if "pm2_5" in room_data:
            pm2_5 = room_data["pm2_5"]
            if pm2_5 > self.pm2_5_max:
                excess = pm2_5 - self.pm2_5_max
                severity += min(15, excess * 0.5)

        # PM10 severity (0-10 points) — secondary to PM2.5
        if "pm10_0" in room_data:
            pm10 = room_data["pm10_0"]
            if pm10 > self.pm10_0_max:
                excess = pm10 - self.pm10_0_max
                severity += min(10, excess * 0.2)

        # Note: Pressure does NOT affect severity scoring.
        # It is informational only (barometric pressure is not an indoor
        # climate quality metric that users can control).

        return min(100, severity)

    def _calculate_trend(self, key: str, current_value: float) -> str:
        """Calculate trend for a metric."""
        now = dt_util.utcnow()

        # Add current value to history
        self.history[key].append((now, current_value))

        # Remove old entries (older than TREND_WINDOW)
        cutoff = now - timedelta(seconds=TREND_WINDOW)
        self.history[key] = [
            (ts, val) for ts, val in self.history[key] if ts > cutoff
        ]

        # Need at least 2 data points
        if len(self.history[key]) < 2:
            return TREND_STABLE

        # Calculate linear regression slope
        timestamps = [(ts - now).total_seconds() for ts, _ in self.history[key]]
        values = [val for _, val in self.history[key]]

        n = len(timestamps)
        sum_x = sum(timestamps)
        sum_y = sum(values)
        sum_xy = sum(x * y for x, y in zip(timestamps, values))
        sum_xx = sum(x * x for x in timestamps)

        denominator = n * sum_xx - sum_x * sum_x
        if denominator == 0:
            return TREND_STABLE

        slope = (n * sum_xy - sum_x * sum_y) / denominator

        # Determine trend based on slope
        threshold = 0.1
        if slope > threshold:
            return TREND_RISING
        elif slope < -threshold:
            return TREND_FALLING
        return TREND_STABLE

    def _calculate_dehumidifier_recommendation(self, room_data: dict[str, Any], room: dict[str, Any]) -> str:
        """Calculate dehumidifier recommendation for a single room.

        Returns DEHUMIDIFIER_YES / NO / OPTIONAL based on:
        - mold_risk (high/critical  → yes)
        - humidity trend + level    → yes if rising above threshold
        - outdoor windows open      → no (natural ventilation preferred)
        - quiet hours suppression   → no if mold_risk is low and it is quiet hours
        """
        humidity = room_data.get("humidity")
        mold_risk = room_data.get("mold_risk", MOLD_RISK_LOW)
        outdoor_open = room_data.get("outdoor_windows_open", 0)
        humidity_max = self._get_humidity_max()

        # If outdoor windows are open, natural ventilation is already happening
        if outdoor_open > 0:
            return DEHUMIDIFIER_NO

        # Mold risk is high or critical — always recommend dehumidifier
        if mold_risk in (MOLD_RISK_HIGH, MOLD_RISK_CRITICAL):
            return DEHUMIDIFIER_YES

        # Quiet hours suppression (configurable, default 23:00–06:00), only
        # suppress when mold_risk is low
        if self._is_quiet_hours(room) and mold_risk == MOLD_RISK_LOW:
            return DEHUMIDIFIER_NO

        # Humidity is above threshold
        if humidity is not None and humidity > humidity_max:
            # Moderate mold risk on top of high humidity → definite yes
            if mold_risk == MOLD_RISK_MODERATE:
                return DEHUMIDIFIER_YES
            # Humidity above threshold but mold risk low → optional
            return DEHUMIDIFIER_OPTIONAL

        # Moderate mold risk even without humidity breach → optional
        if mold_risk == MOLD_RISK_MODERATE:
            return DEHUMIDIFIER_OPTIONAL

        return DEHUMIDIFIER_NO

    def _calculate_ventilation_recommendation(self, data: dict[str, Any]) -> dict[str, Any]:
        """Calculate ventilation recommendation."""
        recommendation: dict[str, Any] = {
            "status": VENTILATION_NO,
            "reason": [],
            "rooms": [],
            "outdoor_temp": None,
            "outdoor_humidity": None,
        }

        # Always fetch weather data first so outdoor conditions are shown in
        # the panel regardless of which branch below we return from. Previously
        # this was only fetched further down, so the open-windows early-return
        # skipped it entirely and the panel showed "Vejrdata ikke tilgaengeligt
        # endnu" even when the weather entity had valid data (bug found 2026-07-10).
        weather = self._get_weather_data()
        if weather:
            recommendation["outdoor_temp"] = weather.get("temperature")
            recommendation["outdoor_humidity"] = weather.get("humidity")

        # Check if any outdoor windows are open
        if data.get("open_windows"):
            recommendation["status"] = VENTILATION_OPTIONAL
            recommendation["reason"].append("Vinduer allerede \u00e5bne")
            return recommendation

        # Analyze indoor climate issues
        issues: list[str] = []
        problem_rooms: list[str] = []

        humidity_max = self._get_humidity_max()

        for room_name, room_data in data.get("rooms", {}).items():
            room_issues = []

            if "humidity" in room_data and room_data["humidity"] > humidity_max:
                room_issues.append("H\u00f8j fugtighed")

            if "co2" in room_data and room_data["co2"] > self.co2_max:
                room_issues.append("H\u00f8j CO2")

            if "voc" in room_data and room_data["voc"] > self.voc_max:
                room_issues.append("H\u00f8j VOC")

            if room_issues:
                issues.extend(room_issues)
                problem_rooms.append(room_name)

        if not issues:
            recommendation["status"] = VENTILATION_NO
            recommendation["reason"].append("Indeklima er OK")
            return recommendation

        # There are indoor issues — now decide whether to recommend ventilation
        temp     = weather.get("temperature", 20) if weather else 20
        humidity = weather.get("humidity",    50) if weather else 50

        if weather:
            if temp < 5:
                recommendation["status"] = VENTILATION_OPTIONAL
                recommendation["reason"].extend(issues)
                recommendation["reason"].append("For koldt ude")
            elif humidity > humidity_max:
                recommendation["status"] = VENTILATION_NO
                recommendation["reason"].extend(issues)
                recommendation["reason"].append("For fugtigt ude")
            else:
                recommendation["status"] = VENTILATION_YES
                recommendation["reason"].extend(issues)
        else:
            # No weather data — recommend based on indoor issues only
            recommendation["status"] = VENTILATION_YES
            recommendation["reason"].extend(issues)

        recommendation["rooms"] = problem_rooms
        return recommendation
