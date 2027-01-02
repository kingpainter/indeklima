# VERSION: 4.5.14
"""Tests for the ventilation recommendation."""
from __future__ import annotations

from datetime import datetime
from unittest.mock import MagicMock, AsyncMock, patch
import pytest

from custom_components.indeklima.const import (
    MOLD_RISK_LOW,
    MOLD_RISK_MODERATE,
    MOLD_RISK_HIGH,
    MOLD_RISK_CRITICAL,
    DEHUMIDIFIER_YES,
    DEHUMIDIFIER_NO,
    DEHUMIDIFIER_OPTIONAL,
    DEHUM_MODE_MANUAL,
    DEHUM_MODE_AUTO,
    DEHUM_MODE_OFF,
    CONF_ROOM_QUIET_HOURS_START,
    CONF_ROOM_QUIET_HOURS_END,
    CONF_DEHUMIDIFIER_LED,
    CONF_DEHUMIDIFIER_BUTTON,
    CONF_DEHUMIDIFIER_ON_DURATION,
    STATUS_GOOD,
    STATUS_WARNING,
    STATUS_CRITICAL,
    CONF_HUMIDITY_SENSORS,
    CONF_TEMPERATURE_SENSORS,
    CONF_CO2_SENSORS,
    CONF_PRESSURE_SENSORS,
    CONF_MOLD_SENSORS,
    CONF_WINDOW_SENSORS,
    CONF_WINDOW_ENTITY,
    CONF_WINDOW_IS_OUTDOOR,
    CONF_DEHUMIDIFIER,
)
from custom_components.indeklima.const import (
    CONF_ROOM_LED_CRITICAL_SEVERITY,
    DEHUM_LED_BLINK_INTERVAL,
    DEHUM_LED_RECOVERY_CYCLES,
)
from .conftest import make_state, mock_hass, mock_entry


from .test_coordinator import _close_coro, _make_coord




class TestCalculateVentilationRecommendation:
    """Regression coverage for the 2026-07-10 bug: outdoor_temp/outdoor_humidity
    were never populated when open_windows caused an early return, even though
    the weather entity had valid data (panel showed "Vejrdata ikke tilgængeligt
    endnu" incorrectly in that case)."""

    def _weather_state(self, temperature=27.5, humidity=32, state="sunny"):
        weather = MagicMock()
        weather.state = state
        weather.attributes = {"temperature": temperature, "humidity": humidity}
        return weather

    def test_outdoor_temp_populated_with_open_windows(self, mock_hass, mock_entry):
        """Bug: previously outdoor_temp/outdoor_humidity stayed None whenever
        open_windows was non-empty, because the weather fetch happened after
        the early return for that branch."""
        coord = _make_coord(mock_hass, mock_entry, weather_entity="weather.hjem")
        mock_hass.states.get.side_effect = lambda eid: (
            self._weather_state() if eid == "weather.hjem" else None
        )

        data = {"rooms": {}, "open_windows": ["Stue"], "open_internal_doors": []}
        result = coord._calculate_ventilation_recommendation(data)

        assert result["outdoor_temp"] == 27.5
        assert result["outdoor_humidity"] == 32
        assert result["status"] == "optional"

    def test_outdoor_temp_populated_with_no_issues(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry, weather_entity="weather.hjem")
        mock_hass.states.get.side_effect = lambda eid: (
            self._weather_state() if eid == "weather.hjem" else None
        )

        data = {"rooms": {}, "open_windows": [], "open_internal_doors": []}
        result = coord._calculate_ventilation_recommendation(data)

        assert result["outdoor_temp"] == 27.5
        assert result["outdoor_humidity"] == 32
        assert result["status"] == "no"

    def test_outdoor_temp_none_when_weather_unavailable(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry, weather_entity="weather.hjem")
        mock_hass.states.get.side_effect = lambda eid: (
            self._weather_state(state="unavailable") if eid == "weather.hjem" else None
        )

        data = {"rooms": {}, "open_windows": ["Stue"], "open_internal_doors": []}
        result = coord._calculate_ventilation_recommendation(data)

        assert result["outdoor_temp"] is None
        assert result["outdoor_humidity"] is None
