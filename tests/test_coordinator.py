# VERSION: 3.0.4
"""Tests for IndeklimaDataCoordinator._process_room, mold risk and dehumidifier recommendation.

The update cycle, dehumidifier control, LED and ventilation tests live in test_coordinator_*.py."""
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


def _close_coro(coro):
    """Stand-in for hass.async_create_task: close the coroutine so it is not left un-awaited."""
    close = getattr(coro, "close", None)
    if close is not None:
        close()


def _make_coord(hass, entry, rooms=None, weather_entity=None,
                mold_risk_humidity=70, mold_risk_temp_min=5, mold_risk_temp_max=35,
                data=None):
    from custom_components.indeklima import IndeklimaDataCoordinator
    with patch(
        "custom_components.indeklima.DataUpdateCoordinator.__init__",
        return_value=None,
    ):
        coord = IndeklimaDataCoordinator.__new__(IndeklimaDataCoordinator)
        coord.hass = hass
        coord.entry = entry
        coord.rooms = rooms if rooms is not None else []
        coord.humidity_summer_max = 60
        coord.humidity_winter_max = 55
        coord.co2_max = 1000
        coord.voc_max = 3.0
        coord.formaldehyde_max = 0.15
        coord.mold_risk_humidity = mold_risk_humidity
        coord.mold_risk_temp_min = mold_risk_temp_min
        coord.mold_risk_temp_max = mold_risk_temp_max
        coord.weather_entity = weather_entity
        coord.quiet_hours_start = 23
        coord.quiet_hours_end = 6
        coord._dehumidifier_state = {}
        coord._button_unsubs = []
        coord._led_blink_unsubs = {}
        coord._pm_samples = {}
        coord._pm_filter_state = {}
        coord._room_critical_since = {}
        coord.history = {"humidity": [], "co2": [], "severity": []}
        coord.data = data
        return coord


# ── _calculate_mold_risk ──────────────────────────────────────────────────────

class TestCalculateMoldRisk:
    def test_none_humidity_returns_low(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        assert coord._calculate_mold_risk(None, 20.0) == MOLD_RISK_LOW

    def test_low_humidity_returns_low(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        assert coord._calculate_mold_risk(65.0, 20.0) == MOLD_RISK_LOW

    def test_at_threshold_returns_moderate(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        assert coord._calculate_mold_risk(70.0, 20.0) == MOLD_RISK_MODERATE

    def test_above_threshold_5_returns_high(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        assert coord._calculate_mold_risk(75.0, 20.0) == MOLD_RISK_HIGH

    def test_above_threshold_15_returns_critical(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        assert coord._calculate_mold_risk(85.0, 20.0) == MOLD_RISK_CRITICAL

    def test_temp_too_cold_returns_low(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        assert coord._calculate_mold_risk(85.0, 2.0) == MOLD_RISK_LOW

    def test_temp_too_hot_returns_low(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        assert coord._calculate_mold_risk(85.0, 40.0) == MOLD_RISK_LOW

    def test_none_temperature_assumes_in_range(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        # No temp -> temp_in_range = True -> mold risk based only on humidity
        assert coord._calculate_mold_risk(70.0, None) == MOLD_RISK_MODERATE

    def test_custom_thresholds(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry, mold_risk_humidity=80)
        assert coord._calculate_mold_risk(79.0, 20.0) == MOLD_RISK_LOW
        assert coord._calculate_mold_risk(80.0, 20.0) == MOLD_RISK_MODERATE

    def test_critical_boundary(self, mock_hass, mock_entry):
        # 70 + 15 = 85 -> critical
        coord = _make_coord(mock_hass, mock_entry)
        assert coord._calculate_mold_risk(84.9, 20.0) == MOLD_RISK_HIGH
        assert coord._calculate_mold_risk(85.0, 20.0) == MOLD_RISK_CRITICAL


# ── _calculate_dehumidifier_recommendation ────────────────────────────────────

class TestCalculateDehumidifierRecommendation:
    def _base_room(self, humidity=50.0, mold_risk=MOLD_RISK_LOW,
                   outdoor_open=0, hour=12):
        return {
            "humidity": humidity,
            "mold_risk": mold_risk,
            "outdoor_windows_open": outdoor_open,
        }

    def test_outdoor_window_open_returns_no(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        room = self._base_room(outdoor_open=1, mold_risk=MOLD_RISK_HIGH)
        assert coord._calculate_dehumidifier_recommendation(room, {}) == DEHUMIDIFIER_NO

    def test_high_mold_risk_returns_yes(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        room = self._base_room(mold_risk=MOLD_RISK_HIGH)
        with patch("custom_components.indeklima.dt_util") as mock_dt:
            mock_dt.now.return_value = MagicMock(month=6, hour=12)
            result = coord._calculate_dehumidifier_recommendation(room, {})
        assert result == DEHUMIDIFIER_YES

    def test_critical_mold_risk_returns_yes(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        room = self._base_room(mold_risk=MOLD_RISK_CRITICAL)
        with patch("custom_components.indeklima.dt_util") as mock_dt:
            mock_dt.now.return_value = MagicMock(month=6, hour=14)
            result = coord._calculate_dehumidifier_recommendation(room, {})
        assert result == DEHUMIDIFIER_YES

    def test_night_low_mold_returns_no(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        room = self._base_room(humidity=65.0, mold_risk=MOLD_RISK_LOW)
        with patch("custom_components.indeklima.dt_util") as mock_dt:
            mock_dt.now.return_value = MagicMock(month=6, hour=2)
            result = coord._calculate_dehumidifier_recommendation(room, {})
        assert result == DEHUMIDIFIER_NO

    def test_night_moderate_mold_still_optional(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        # Night suppression only skips when mold_risk == LOW.
        # Moderate mold bypasses night suppression and reaches humidity check.
        # humidity=50 (below threshold 55/60) + moderate mold -> OPTIONAL
        room = self._base_room(humidity=50.0, mold_risk=MOLD_RISK_MODERATE)
        with patch("custom_components.indeklima.dt_util") as mock_dt:
            mock_dt.now.return_value = MagicMock(month=6, hour=2)
            result = coord._calculate_dehumidifier_recommendation(room, {})
        assert result == DEHUMIDIFIER_OPTIONAL

    def test_high_humidity_low_mold_returns_optional(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        room = self._base_room(humidity=65.0, mold_risk=MOLD_RISK_LOW)
        with patch("custom_components.indeklima.dt_util") as mock_dt:
            mock_dt.now.return_value = MagicMock(month=6, hour=14)
            result = coord._calculate_dehumidifier_recommendation(room, {})
        assert result == DEHUMIDIFIER_OPTIONAL

    def test_high_humidity_moderate_mold_returns_yes(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        room = self._base_room(humidity=65.0, mold_risk=MOLD_RISK_MODERATE)
        with patch("custom_components.indeklima.dt_util") as mock_dt:
            mock_dt.now.return_value = MagicMock(month=6, hour=14)
            result = coord._calculate_dehumidifier_recommendation(room, {})
        assert result == DEHUMIDIFIER_YES

    def test_good_conditions_returns_no(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        room = self._base_room(humidity=45.0, mold_risk=MOLD_RISK_LOW)
        with patch("custom_components.indeklima.dt_util") as mock_dt:
            mock_dt.now.return_value = MagicMock(month=6, hour=14)
            result = coord._calculate_dehumidifier_recommendation(room, {})
        assert result == DEHUMIDIFIER_NO

    def test_moderate_mold_no_humidity_breach_returns_optional(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        room = self._base_room(humidity=50.0, mold_risk=MOLD_RISK_MODERATE)
        with patch("custom_components.indeklima.dt_util") as mock_dt:
            mock_dt.now.return_value = MagicMock(month=6, hour=14)
            result = coord._calculate_dehumidifier_recommendation(room, {})
        assert result == DEHUMIDIFIER_OPTIONAL


# ── _process_room ─────────────────────────────────────────────────────────────

class TestProcessRoom:
    def _make_state_map(self, values: dict):
        """Return a side_effect function mapping entity_id -> state value."""
        def get_state(entity_id):
            if entity_id in values:
                return make_state(str(values[entity_id]))
            return None
        return get_state

    def test_collects_scalar_sensors(self, mock_hass, mock_entry):
        mock_hass.states.get.side_effect = self._make_state_map({
            "sensor.hum": "55.0",
            "sensor.temp": "21.5",
            "sensor.co2": "850",
        })
        room_cfg = {
            "name": "Stue",
            CONF_HUMIDITY_SENSORS: ["sensor.hum"],
            CONF_TEMPERATURE_SENSORS: ["sensor.temp"],
            CONF_CO2_SENSORS: ["sensor.co2"],
        }
        coord = _make_coord(mock_hass, mock_entry)
        data = {"open_windows": [], "open_internal_doors": []}
        with patch("custom_components.indeklima.clear_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.raise_sensor_unavailable_issue"):
            result = coord._process_room(room_cfg, data)
        assert result["humidity"] == 55.0
        assert result["temperature"] == 21.5
        assert result["co2"] == 850.0

    def test_averages_multiple_sensors(self, mock_hass, mock_entry):
        mock_hass.states.get.side_effect = self._make_state_map({
            "sensor.hum1": "40.0",
            "sensor.hum2": "60.0",
        })
        room_cfg = {
            "name": "Stue",
            CONF_HUMIDITY_SENSORS: ["sensor.hum1", "sensor.hum2"],
        }
        coord = _make_coord(mock_hass, mock_entry)
        data = {"open_windows": [], "open_internal_doors": []}
        with patch("custom_components.indeklima.clear_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.raise_sensor_unavailable_issue"):
            result = coord._process_room(room_cfg, data)
        assert result["humidity"] == 50.0
        assert result["humidity_sensors_count"] == 2

    def test_mold_risk_uses_dedicated_sensor(self, mock_hass, mock_entry):
        mock_hass.states.get.side_effect = self._make_state_map({
            "sensor.hum": "55.0",
            "sensor.mold": "80.0",  # dedicated mold sensor is higher
        })
        room_cfg = {
            "name": "Stue",
            CONF_HUMIDITY_SENSORS: ["sensor.hum"],
            CONF_MOLD_SENSORS: ["sensor.mold"],
        }
        coord = _make_coord(mock_hass, mock_entry)
        data = {"open_windows": [], "open_internal_doors": []}
        with patch("custom_components.indeklima.clear_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.raise_sensor_unavailable_issue"):
            result = coord._process_room(room_cfg, data)
        # Dedicated mold sensor (80%) should trigger high/critical risk
        assert result["mold_risk"] in (MOLD_RISK_HIGH, MOLD_RISK_CRITICAL)
        assert result["mold_humidity"] == 80.0

    def test_mold_sensors_count_set_when_dedicated_sensor_configured(self, mock_hass, mock_entry):
        mock_hass.states.get.side_effect = self._make_state_map({
            "sensor.hum": "55.0",
            "sensor.mold": "72.0",
        })
        room_cfg = {
            "name": "Bad",
            CONF_HUMIDITY_SENSORS: ["sensor.hum"],
            CONF_MOLD_SENSORS: ["sensor.mold"],
        }
        coord = _make_coord(mock_hass, mock_entry)
        data = {"open_windows": [], "open_internal_doors": []}
        with patch("custom_components.indeklima.clear_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.raise_sensor_unavailable_issue"):
            result = coord._process_room(room_cfg, data)
        assert result["mold_sensors_count"] == 1
        assert result["mold_humidity"] == 72.0

    def test_mold_sensors_count_absent_without_dedicated_sensor(self, mock_hass, mock_entry):
        """Mold risk is a calculated value (outdoor/room temp + room humidity sensor),
        not a physical mold sensor — no dedicated sensor configured means no count."""
        mock_hass.states.get.side_effect = self._make_state_map({
            "sensor.hum": "72.0",
        })
        room_cfg = {
            "name": "Bad",
            CONF_HUMIDITY_SENSORS: ["sensor.hum"],
        }
        coord = _make_coord(mock_hass, mock_entry)
        data = {"open_windows": [], "open_internal_doors": []}
        with patch("custom_components.indeklima.clear_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.raise_sensor_unavailable_issue"):
            result = coord._process_room(room_cfg, data)
        assert "mold_sensors_count" not in result
        assert result["mold_risk"] == MOLD_RISK_MODERATE  # fallback to room humidity (72% >= 70%)

    def test_mold_risk_falls_back_to_humidity(self, mock_hass, mock_entry):
        # 72% is above 70 (moderate) but below 75 (high threshold = 70+5)
        mock_hass.states.get.side_effect = self._make_state_map({
            "sensor.hum": "76.0",  # 76 >= 70+5 -> MOLD_RISK_HIGH
        })
        room_cfg = {
            "name": "Stue",
            CONF_HUMIDITY_SENSORS: ["sensor.hum"],
        }
        coord = _make_coord(mock_hass, mock_entry)
        data = {"open_windows": [], "open_internal_doors": []}
        with patch("custom_components.indeklima.clear_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.raise_sensor_unavailable_issue"):
            result = coord._process_room(room_cfg, data)
        assert result["mold_risk"] == MOLD_RISK_HIGH

    def test_outdoor_window_counted(self, mock_hass, mock_entry):
        def get_state(entity_id):
            if entity_id == "binary_sensor.window":
                s = MagicMock()
                s.state = "on"
                return s
            return None
        mock_hass.states.get.side_effect = get_state
        room_cfg = {
            "name": "Stue",
            CONF_WINDOW_SENSORS: [{
                CONF_WINDOW_ENTITY: "binary_sensor.window",
                CONF_WINDOW_IS_OUTDOOR: True,
            }],
        }
        coord = _make_coord(mock_hass, mock_entry)
        data = {"open_windows": [], "open_internal_doors": []}
        result = coord._process_room(room_cfg, data)
        assert result["outdoor_windows_open"] == 1
        assert "Stue" in data["open_windows"]

    def test_internal_door_counted(self, mock_hass, mock_entry):
        def get_state(entity_id):
            if entity_id == "binary_sensor.door":
                s = MagicMock()
                s.state = "on"
                return s
            return None
        mock_hass.states.get.side_effect = get_state
        room_cfg = {
            "name": "Stue",
            CONF_WINDOW_SENSORS: [{
                CONF_WINDOW_ENTITY: "binary_sensor.door",
                CONF_WINDOW_IS_OUTDOOR: False,
            }],
        }
        coord = _make_coord(mock_hass, mock_entry)
        data = {"open_windows": [], "open_internal_doors": []}
        result = coord._process_room(room_cfg, data)
        assert result["internal_doors_open"] == 1
        assert "Stue" in data["open_internal_doors"]

    def test_severity_and_status_set(self, mock_hass, mock_entry):
        mock_hass.states.get.side_effect = self._make_state_map({
            "sensor.hum": "45.0",
            "sensor.co2": "500.0",
        })
        room_cfg = {
            "name": "Stue",
            CONF_HUMIDITY_SENSORS: ["sensor.hum"],
            CONF_CO2_SENSORS: ["sensor.co2"],
        }
        coord = _make_coord(mock_hass, mock_entry)
        data = {"open_windows": [], "open_internal_doors": []}
        with patch("custom_components.indeklima.clear_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.raise_sensor_unavailable_issue"):
            result = coord._process_room(room_cfg, data)
        assert "severity" in result
        assert result["severity"] == 0.0
        assert result["status"] == STATUS_GOOD

    def test_dehumidifier_skipped_when_not_configured(self, mock_hass, mock_entry):
        room_cfg = {"name": "Stue"}
        coord = _make_coord(mock_hass, mock_entry)
        data = {"open_windows": [], "open_internal_doors": []}
        result = coord._process_room(room_cfg, data)
        assert result["has_dehumidifier"] is False
        assert result["dehumidifier_recommendation"] == DEHUMIDIFIER_NO

    def test_dehumidifier_calculated_when_configured(self, mock_hass, mock_entry):
        mock_hass.states.get.side_effect = self._make_state_map({
            "sensor.hum": "72.0",
        })
        room_cfg = {
            "name": "Stue",
            CONF_HUMIDITY_SENSORS: ["sensor.hum"],
            CONF_DEHUMIDIFIER: "switch.dehumidifier",
        }
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.async_create_task = MagicMock(side_effect=_close_coro)
        data = {"open_windows": [], "open_internal_doors": []}
        with patch("custom_components.indeklima.clear_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.raise_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.dt_util") as mock_dt:
            mock_dt.now.return_value = MagicMock(month=6, hour=14)
            result = coord._process_room(room_cfg, data)
        assert result["has_dehumidifier"] is True
        assert result["dehumidifier_recommendation"] != DEHUMIDIFIER_NO

    def test_legacy_string_window_sensor(self, mock_hass, mock_entry):
        """Backward compat: window_sensors as plain string list."""
        def get_state(entity_id):
            s = MagicMock()
            s.state = "on"
            return s
        mock_hass.states.get.side_effect = get_state
        room_cfg = {
            "name": "Stue",
            CONF_WINDOW_SENSORS: ["binary_sensor.window_old"],
        }
        coord = _make_coord(mock_hass, mock_entry)
        data = {"open_windows": [], "open_internal_doors": []}
        result = coord._process_room(room_cfg, data)
        assert result["outdoor_windows_open"] == 1

    def test_none_entity_id_in_window_sensor_skipped(self, mock_hass, mock_entry):
        room_cfg = {
            "name": "Stue",
            CONF_WINDOW_SENSORS: [{CONF_WINDOW_ENTITY: None, CONF_WINDOW_IS_OUTDOOR: True}],
        }
        coord = _make_coord(mock_hass, mock_entry)
        data = {"open_windows": [], "open_internal_doors": []}
        result = coord._process_room(room_cfg, data)
        assert result["outdoor_windows_open"] == 0

    def test_pressure_sensor_collected(self, mock_hass, mock_entry):
        mock_hass.states.get.side_effect = self._make_state_map({
            "sensor.pressure": "1013.25",
        })
        room_cfg = {
            "name": "Stue",
            CONF_PRESSURE_SENSORS: ["sensor.pressure"],
        }
        coord = _make_coord(mock_hass, mock_entry)
        data = {"open_windows": [], "open_internal_doors": []}
        with patch("custom_components.indeklima.clear_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.raise_sensor_unavailable_issue"):
            result = coord._process_room(room_cfg, data)
        assert result["pressure"] == pytest.approx(1013.25)


# ── _async_do_update integration ─────────────────────────────────────────────

