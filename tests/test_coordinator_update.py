# VERSION: 3.0.3
"""Tests for the coordinator update cycle and quiet hours."""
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




class TestAsyncDoUpdate:
    async def _run_update(self, coord):
        with patch("custom_components.indeklima.raise_coordinator_failed_issue"), \
             patch("custom_components.indeklima.clear_coordinator_failed_issue"), \
             patch("custom_components.indeklima.raise_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.clear_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.dt_util") as mock_dt:
            mock_dt.now.return_value = MagicMock(month=6, hour=14)
            mock_dt.utcnow.return_value = datetime(2026, 6, 1, 12, 0, 0)
            return await coord._async_do_update()

    @pytest.mark.asyncio
    async def test_empty_rooms_returns_defaults(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry, rooms=[])
        result = await self._run_update(coord)
        assert result["status"] == STATUS_GOOD
        assert result["severity"] == 0
        assert result["rooms"] == {}

    @pytest.mark.asyncio
    async def test_single_room_processed(self, mock_hass, mock_entry):
        mock_hass.states.get.side_effect = None
        mock_hass.states.get.return_value = make_state("50.0")
        rooms = [{
            "name": "Stue",
            CONF_HUMIDITY_SENSORS: ["sensor.hum"],
            CONF_TEMPERATURE_SENSORS: ["sensor.temp"],
        }]
        coord = _make_coord(mock_hass, mock_entry, rooms=rooms)
        result = await self._run_update(coord)
        assert "Stue" in result["rooms"]
        assert result["rooms"]["Stue"]["humidity"] == 50.0

    @pytest.mark.asyncio
    async def test_room_exception_does_not_abort_update(self, mock_hass, mock_entry):
        """A broken room should be skipped; other rooms still processed."""
        good_room = {
            "name": "GodtRum",
            CONF_HUMIDITY_SENSORS: ["sensor.hum"],
        }
        # Bad room: _process_room will raise because of intentionally bad config
        bad_room = {"name": "DaarligtRum", CONF_HUMIDITY_SENSORS: None}

        mock_hass.states.get.side_effect = None
        mock_hass.states.get.return_value = make_state("50.0")

        coord = _make_coord(mock_hass, mock_entry, rooms=[bad_room, good_room])

        # Patch _process_room to raise on bad_room, succeed on good_room
        original_process = coord._process_room
        def selective_process(room, data):
            if room["name"] == "DaarligtRum":
                raise ValueError("simulated bad room")
            return original_process(room, data)

        coord._process_room = selective_process

        with patch("custom_components.indeklima.raise_coordinator_failed_issue"), \
             patch("custom_components.indeklima.clear_coordinator_failed_issue"), \
             patch("custom_components.indeklima.raise_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.clear_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.dt_util") as mock_dt:
            mock_dt.now.return_value = MagicMock(month=6, hour=14)
            mock_dt.utcnow.return_value = datetime(2026, 6, 1, 12, 0, 0)
            result = await coord._async_do_update()

        # Bad room skipped, good room present
        assert "GodtRum" in result["rooms"]
        assert "DaarligtRum" not in result["rooms"]

    @pytest.mark.asyncio
    async def test_global_mold_risk_is_worst_room(self, mock_hass, mock_entry):
        # Use explicit entity IDs that don't overlap on substring match
        def get_state(entity_id):
            if entity_id == "sensor.stue_hum":
                return make_state("50.0")   # low mold
            if entity_id == "sensor.soverum_hum":
                return make_state("85.0")   # critical mold (>= 70+15)
            return None
        mock_hass.states.get.side_effect = get_state

        rooms = [
            {"name": "Stue", CONF_HUMIDITY_SENSORS: ["sensor.stue_hum"]},
            {"name": "Soverum", CONF_HUMIDITY_SENSORS: ["sensor.soverum_hum"]},
        ]
        coord = _make_coord(mock_hass, mock_entry, rooms=rooms)

        with patch("custom_components.indeklima.raise_coordinator_failed_issue"), \
             patch("custom_components.indeklima.clear_coordinator_failed_issue"), \
             patch("custom_components.indeklima.raise_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.clear_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.dt_util") as mock_dt:
            mock_dt.now.return_value = MagicMock(month=6, hour=14)
            mock_dt.utcnow.return_value = datetime(2026, 6, 1, 12, 0, 0)
            result = await coord._async_do_update()

        assert result["mold_risk"] == MOLD_RISK_CRITICAL

    @pytest.mark.asyncio
    async def test_circulation_bonus_applied(self, mock_hass, mock_entry):
        def get_state(entity_id):
            if "door" in entity_id:
                s = MagicMock(); s.state = "on"; return s
            if "hum" in entity_id:
                return make_state("70.0")
            return None
        mock_hass.states.get.side_effect = get_state

        rooms = [{
            "name": "Stue",
            CONF_HUMIDITY_SENSORS: ["sensor.hum"],
            CONF_WINDOW_SENSORS: [{
                CONF_WINDOW_ENTITY: "binary_sensor.door",
                CONF_WINDOW_IS_OUTDOOR: False,
            }],
        }]
        coord = _make_coord(mock_hass, mock_entry, rooms=rooms)

        with patch("custom_components.indeklima.raise_coordinator_failed_issue"), \
             patch("custom_components.indeklima.clear_coordinator_failed_issue"), \
             patch("custom_components.indeklima.raise_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.clear_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.dt_util") as mock_dt:
            mock_dt.now.return_value = MagicMock(month=6, hour=14)
            mock_dt.utcnow.return_value = datetime(2026, 6, 1, 12, 0, 0)
            result = await coord._async_do_update()

        # Room severity without bonus would be 30; with 5% bonus -> 28.5
        room_sev = result["rooms"]["Stue"]["severity"]
        global_sev = result["severity"]
        assert global_sev < room_sev  # bonus reduces global below room score

    @pytest.mark.asyncio
    async def test_global_dehumidifier_worst_room_wins(self, mock_hass, mock_entry):
        # Stue: low humidity -> NO; Soverum: 85% humidity -> critical mold -> YES
        def get_state(entity_id):
            if entity_id == "sensor.soverum_hum":
                return make_state("85.0")  # critical mold -> DEHUMIDIFIER_YES
            return make_state("45.0")      # Stue: low -> DEHUMIDIFIER_NO
        mock_hass.states.get.side_effect = get_state

        rooms = [
            {"name": "Stue",
             CONF_HUMIDITY_SENSORS: ["sensor.stue_hum"],
             CONF_DEHUMIDIFIER: "switch.stue_dehum"},
            {"name": "Soverum",
             CONF_HUMIDITY_SENSORS: ["sensor.soverum_hum"],
             CONF_DEHUMIDIFIER: "switch.sov_dehum"},
        ]
        coord = _make_coord(mock_hass, mock_entry, rooms=rooms)

        with patch("custom_components.indeklima.raise_coordinator_failed_issue"), \
             patch("custom_components.indeklima.clear_coordinator_failed_issue"), \
             patch("custom_components.indeklima.raise_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.clear_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.dt_util") as mock_dt:
            mock_dt.now.return_value = MagicMock(month=6, hour=14)
            mock_dt.utcnow.return_value = datetime(2026, 6, 1, 12, 0, 0)
            result = await coord._async_do_update()

        # Soverum at 85% -> critical mold -> DEHUMIDIFIER_YES wins globally
        assert result["dehumidifier_recommendation"] == DEHUMIDIFIER_YES


# ── Quiet hours ──────────────────────────────────────────────

class TestQuietHours:
    def test_room_uses_hub_default_when_no_override(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        coord.quiet_hours_start = 23
        coord.quiet_hours_end = 6
        room = {"name": "Stue"}
        assert coord._get_quiet_hours(room) == (23, 6)

    def test_room_override_takes_precedence(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        coord.quiet_hours_start = 23
        coord.quiet_hours_end = 6
        room = {
            "name": "Bad",
            CONF_ROOM_QUIET_HOURS_START: 21,
            CONF_ROOM_QUIET_HOURS_END: 8,
        }
        assert coord._get_quiet_hours(room) == (21, 8)

    def test_is_quiet_hours_within_window(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        room = {"name": "Stue"}
        with patch("custom_components.indeklima.dt_util") as mock_dt:
            mock_dt.now.return_value = MagicMock(hour=2)
            assert coord._is_quiet_hours(room) is True

    def test_is_quiet_hours_outside_window(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        room = {"name": "Stue"}
        with patch("custom_components.indeklima.dt_util") as mock_dt:
            mock_dt.now.return_value = MagicMock(hour=14)
            assert coord._is_quiet_hours(room) is False

    def test_room_override_changes_quiet_window(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        room = {
            "name": "Bad",
            CONF_ROOM_QUIET_HOURS_START: 12,
            CONF_ROOM_QUIET_HOURS_END: 15,
        }
        with patch("custom_components.indeklima.dt_util") as mock_dt:
            mock_dt.now.return_value = MagicMock(hour=13)
            assert coord._is_quiet_hours(room) is True

    def test_recommendation_respects_room_override(self, mock_hass, mock_entry):
        """Hub default is 23-06, but this room overrides to 12-15 (currently quiet).
        Low mold risk during the room's own quiet window -> NO despite hub saying it's daytime."""
        coord = _make_coord(mock_hass, mock_entry)
        room_data = {
            "humidity": 65.0,
            "mold_risk": MOLD_RISK_LOW,
            "outdoor_windows_open": 0,
        }
        room = {
            "name": "Bad",
            CONF_ROOM_QUIET_HOURS_START: 12,
            CONF_ROOM_QUIET_HOURS_END: 15,
        }
        with patch("custom_components.indeklima.dt_util") as mock_dt:
            mock_dt.now.return_value = MagicMock(hour=13, month=7)
            result = coord._calculate_dehumidifier_recommendation(room_data, room)
        assert result == DEHUMIDIFIER_NO


# ── Dehumidifier control: start / stop / button / LED / auto ──────────────

