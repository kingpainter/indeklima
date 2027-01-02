# VERSION: 4.5.10
"""Coverage tests for IndeklimaDataCoordinator paths not hit by test_coordinator.py:
sensor unit conversion, trends, weather, air quality, PM filter control, LED blink
timers, dehumidifier timer callbacks, severity branches and the update wrapper."""
from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.indeklima import VOC_PPB_TO_MG_M3
from custom_components.indeklima.const import (
    AIR_QUALITY_GOOD,
    AIR_QUALITY_MODERATE,
    AIR_QUALITY_POOR,
    AIR_QUALITY_UNHEALTHY,
    CIRCULATION_GOOD,
    CIRCULATION_MODERATE,
    CIRCULATION_POOR,
    CONF_DEHUMIDIFIER,
    CONF_DEHUMIDIFIER_LED,
    CONF_HUMIDITY_SENSORS,
    CONF_PM2_5_SENSORS,
    CONF_PM_FILTER_DEVICE,
    CONF_PM_FILTER_ON_DURATION,
    DEFAULT_PM_FILTER_ON_DURATION,
    DEHUM_MODE_AUTO,
    DEHUM_MODE_MANUAL,
    DEHUM_MODE_OFF,
    DEHUMIDIFIER_NO,
    DEHUMIDIFIER_OPTIONAL,
    DEHUMIDIFIER_YES,
    STATUS_CRITICAL,
    STATUS_GOOD,
    STATUS_WARNING,
    TREND_FALLING,
    TREND_RISING,
    TREND_STABLE,
    VENTILATION_NO,
    VENTILATION_OPTIONAL,
    VENTILATION_YES,
)
from .conftest import make_state, mock_entry, mock_hass
from custom_components.indeklima import IndeklimaDataCoordinator
from custom_components.indeklima.const import (
    CONF_CO2_MAX,
    CONF_PM2_5_MAX_SUMMER,
    CONF_QUIET_HOURS_START,
    CONF_ROOMS,
    DEFAULT_PM2_5_MAX_WINTER,
)
from .test_coordinator import _close_coro, _make_coord
from .dt_patch import patch_dt



@pytest.fixture(autouse=True)
def _no_leftover_state_side_effect(mock_hass):
    """The shared mock_hass fixture sets states.get.side_effect, which would hide return_value."""
    mock_hass.states.get.side_effect = None


def _st(value, unit=None):
    s = MagicMock()
    s.state = str(value)
    s.attributes = {"unit_of_measurement": unit} if unit else {}
    return s


def _set_pm_limits(coord):
    coord.pm2_5_max_summer = 25
    coord.pm2_5_max_winter = 15
    coord.pm10_0_max_summer = 50
    coord.pm10_0_max_winter = 45
    coord.pm2_5_max = 25
    coord.pm10_0_max = 50


# ── Sensor value conversion ──────────────────────────────────────────────────

class TestGetSensorValues:
    def test_formaldehyde_ug_m3_converted_to_mg_m3(self, mock_hass, mock_entry):
        mock_hass.states.get.return_value = _st("150", "µg/m³")
        coord = _make_coord(mock_hass, mock_entry)
        with patch("custom_components.indeklima.readings.clear_sensor_unavailable_issue"):
            values = coord._get_sensor_values(["sensor.f"], "Stue", metric="formaldehyde")
        assert values == [pytest.approx(0.15)]

    def test_voc_ppb_converted_to_mg_m3(self, mock_hass, mock_entry):
        mock_hass.states.get.return_value = _st("100", "ppb")
        coord = _make_coord(mock_hass, mock_entry)
        with patch("custom_components.indeklima.readings.clear_sensor_unavailable_issue"):
            values = coord._get_sensor_values(["sensor.v"], "Stue", metric="voc")
        assert values == [pytest.approx(100 * VOC_PPB_TO_MG_M3)]

    def test_non_numeric_state_is_skipped(self, mock_hass, mock_entry):
        mock_hass.states.get.return_value = _st("abc")
        coord = _make_coord(mock_hass, mock_entry)
        with patch("custom_components.indeklima.readings.clear_sensor_unavailable_issue"):
            assert coord._get_sensor_values(["sensor.x"], "Stue") == []

    def test_unavailable_sensor_raises_repair_issue_when_room_given(self, mock_hass, mock_entry):
        mock_hass.states.get.return_value = _st("unavailable")
        coord = _make_coord(mock_hass, mock_entry)
        with patch("custom_components.indeklima.readings.raise_sensor_unavailable_issue") as raise_issue:
            assert coord._get_sensor_values(["sensor.x"], "Stue") == []
        raise_issue.assert_called_once()

    def test_unavailable_sensor_without_room_raises_no_issue(self, mock_hass, mock_entry):
        mock_hass.states.get.return_value = _st("unknown")
        coord = _make_coord(mock_hass, mock_entry)
        with patch("custom_components.indeklima.readings.raise_sensor_unavailable_issue") as raise_issue:
            assert coord._get_sensor_values(["sensor.x"]) == []
        raise_issue.assert_not_called()

    def test_empty_entity_id_is_ignored(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        assert coord._get_sensor_values(["", None]) == []


class TestSmoothPm:
    def test_first_sample_returned_unchanged(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        assert coord._smooth_pm("Stue", "pm2_5", 12.0) == 12.0

    def test_median_of_recent_samples(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        coord._smooth_pm("Stue", "pm2_5", 10.0)
        coord._smooth_pm("Stue", "pm2_5", 100.0)
        assert coord._smooth_pm("Stue", "pm2_5", 20.0) == 20.0


# ── Season and thresholds ────────────────────────────────────────────────────

class TestSeasonAndThresholds:
    def test_summer_months(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        with patch_dt() as mock_dt:
            mock_dt.now.return_value = MagicMock(month=7)
            assert coord._get_season() == "summer"

    def test_winter_months(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        with patch_dt() as mock_dt:
            mock_dt.now.return_value = MagicMock(month=1)
            assert coord._get_season() == "winter"

    def test_humidity_max_follows_season(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        with patch_dt() as mock_dt:
            mock_dt.now.return_value = MagicMock(month=1)
            assert coord._get_humidity_max() == 55.0
            mock_dt.now.return_value = MagicMock(month=8)
            assert coord._get_humidity_max() == 60.0

    def test_pm_thresholds_follow_season(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        _set_pm_limits(coord)
        with patch_dt() as mock_dt:
            mock_dt.now.return_value = MagicMock(month=1)
            assert coord._get_pm2_5_max() == 15.0
            assert coord._get_pm10_0_max() == 45.0
            mock_dt.now.return_value = MagicMock(month=7)
            assert coord._get_pm2_5_max() == 25.0
            assert coord._get_pm10_0_max() == 50.0


class TestAirQuality:
    @pytest.mark.parametrize(
        ("room_data", "expected"),
        [
            ({"pm10_0": 80.0}, AIR_QUALITY_UNHEALTHY),  # > 50 * 1.5
            ({"pm2_5": 40.0}, AIR_QUALITY_POOR),        # > 25 * 1.2
            ({"pm10_0": 60.0}, AIR_QUALITY_POOR),       # > 50
            ({"pm2_5": 26.0}, AIR_QUALITY_MODERATE),    # > 25
            ({"pm1_0": 18.0}, AIR_QUALITY_MODERATE),    # > 25 * 0.7
            ({"pm2_5": 10.0}, AIR_QUALITY_GOOD),
            ({}, AIR_QUALITY_GOOD),
        ],
    )
    def test_priority_levels_in_summer(self, mock_hass, mock_entry, room_data, expected):
        coord = _make_coord(mock_hass, mock_entry)
        _set_pm_limits(coord)
        with patch_dt() as mock_dt:
            mock_dt.now.return_value = MagicMock(month=7)
            assert coord._calculate_air_quality(room_data) == expected


# ── Trend ────────────────────────────────────────────────────────────────────

class TestCalculateTrend:
    def _run(self, coord, values, step_seconds):
        t0 = datetime(2026, 7, 4, 12, 0, 0)
        times = [t0.timestamp() + i * step_seconds for i in range(len(values))]
        from datetime import timezone
        moments = [datetime.fromtimestamp(t, tz=timezone.utc) for t in times]
        result = None
        with patch_dt() as mock_dt:
            mock_dt.utcnow.side_effect = moments
            for value in values:
                result = coord._calculate_trend("humidity", value)
        return result

    def test_single_point_is_stable(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        assert self._run(coord, [50.0], 10) == TREND_STABLE

    def test_rising_values(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        assert self._run(coord, [1.0, 2.0, 3.0], 5) == TREND_RISING

    def test_falling_values(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        assert self._run(coord, [3.0, 2.0, 1.0], 5) == TREND_FALLING

    def test_flat_values_are_stable(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        assert self._run(coord, [2.0, 2.0, 2.0], 10) == TREND_STABLE

    def test_identical_timestamps_are_stable(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        now = datetime(2026, 7, 4, 12, 0, 0)
        with patch_dt() as mock_dt:
            mock_dt.utcnow.return_value = now
            coord._calculate_trend("humidity", 1.0)
            assert coord._calculate_trend("humidity", 5.0) == TREND_STABLE


# ── Weather ──────────────────────────────────────────────────────────────────

class TestGetWeatherData:
    def test_no_weather_entity_returns_empty(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry, weather_entity=None)
        assert coord._get_weather_data() == {}

    def test_missing_state_returns_empty(self, mock_hass, mock_entry):
        mock_hass.states.get.return_value = None
        coord = _make_coord(mock_hass, mock_entry, weather_entity="weather.x")
        assert coord._get_weather_data() == {}

    def test_unavailable_state_returns_empty(self, mock_hass, mock_entry):
        weather = MagicMock(state="unavailable", attributes={})
        mock_hass.states.get.return_value = weather
        coord = _make_coord(mock_hass, mock_entry, weather_entity="weather.x")
        assert coord._get_weather_data() == {}

    def test_falls_back_to_alternative_keys_and_skips_bad_values(self, mock_hass, mock_entry):
        weather = MagicMock(state="sunny")
        weather.attributes = {"current_temperature": 12.5, "current_humidity": "abc"}
        mock_hass.states.get.return_value = weather
        coord = _make_coord(mock_hass, mock_entry, weather_entity="weather.x")
        assert coord._get_weather_data() == {"temperature": 12.5}


# ── Ventilation branches ─────────────────────────────────────────────────────

class TestVentilationBranches:
    def _weather(self, temp, hum):
        weather = MagicMock(state="sunny")
        weather.attributes = {"temperature": temp, "humidity": hum}
        return weather

    def _data(self):
        return {"rooms": {"Stue": {"humidity": 70.0}}, "open_windows": [], "open_internal_doors": []}

    def _run(self, coord, data):
        with patch_dt() as mock_dt:
            mock_dt.now.return_value = MagicMock(month=1)
            return coord._calculate_ventilation_recommendation(data)

    def test_cold_outside_is_optional(self, mock_hass, mock_entry):
        mock_hass.states.get.return_value = self._weather(2.0, 40.0)
        coord = _make_coord(mock_hass, mock_entry, weather_entity="weather.x")
        result = self._run(coord, self._data())
        assert result["status"] == VENTILATION_OPTIONAL
        assert "For koldt ude" in result["reason"]

    def test_humid_outside_is_no(self, mock_hass, mock_entry):
        mock_hass.states.get.return_value = self._weather(15.0, 80.0)
        coord = _make_coord(mock_hass, mock_entry, weather_entity="weather.x")
        result = self._run(coord, self._data())
        assert result["status"] == VENTILATION_NO
        assert "For fugtigt ude" in result["reason"]

    def test_fresh_outside_is_yes(self, mock_hass, mock_entry):
        mock_hass.states.get.return_value = self._weather(15.0, 40.0)
        coord = _make_coord(mock_hass, mock_entry, weather_entity="weather.x")
        result = self._run(coord, self._data())
        assert result["status"] == VENTILATION_YES
        assert result["rooms"] == ["Stue"]

    def test_no_weather_recommends_yes_on_indoor_issue(self, mock_hass, mock_entry):
        mock_hass.states.get.return_value = None
        coord = _make_coord(mock_hass, mock_entry, weather_entity=None)
        result = self._run(coord, self._data())
        assert result["status"] == VENTILATION_YES


class TestAirCirculation:
    @pytest.mark.parametrize(
        ("doors", "expected"),
        [(3, CIRCULATION_GOOD), (4, CIRCULATION_GOOD), (1, CIRCULATION_MODERATE), (0, CIRCULATION_POOR)],
    )
    def test_levels(self, mock_hass, mock_entry, doors, expected):
        coord = _make_coord(mock_hass, mock_entry)
        assert coord._calculate_air_circulation(doors) == expected


class TestStatusFromSeverity:
    @pytest.mark.parametrize(
        ("severity", "expected"),
        [(0, STATUS_GOOD), (29.9, STATUS_GOOD), (30, STATUS_WARNING), (59.9, STATUS_WARNING), (60, STATUS_CRITICAL)],
    )
    def test_thresholds(self, mock_hass, mock_entry, severity, expected):
        coord = _make_coord(mock_hass, mock_entry)
        assert coord._get_status_from_severity(severity) == expected


# ── Severity branches ────────────────────────────────────────────────────────

class TestSeverityBranches:
    def _coord(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        _set_pm_limits(coord)
        coord.voc_max = 3.0
        coord.formaldehyde_max = 0.15
        return coord

    def _sev(self, coord, room_data, month=1):
        with patch_dt() as mock_dt:
            mock_dt.now.return_value = MagicMock(month=month)
            return coord._calculate_severity(room_data)

    def test_humidity_contributes_up_to_30(self, mock_hass, mock_entry):
        coord = self._coord(mock_hass, mock_entry)
        assert self._sev(coord, {"humidity": 65.0}) == pytest.approx(30.0)

    def test_co2_contributes_up_to_30(self, mock_hass, mock_entry):
        coord = self._coord(mock_hass, mock_entry)
        assert self._sev(coord, {"co2": 3000.0}) == pytest.approx(30.0)

    def test_voc_contribution(self, mock_hass, mock_entry):
        coord = self._coord(mock_hass, mock_entry)
        assert self._sev(coord, {"voc": 5.0}) == pytest.approx(10.0)

    def test_formaldehyde_contribution(self, mock_hass, mock_entry):
        coord = self._coord(mock_hass, mock_entry)
        assert self._sev(coord, {"formaldehyde": 0.25}) == pytest.approx(5.0)

    def test_pm2_5_contribution(self, mock_hass, mock_entry):
        coord = self._coord(mock_hass, mock_entry)
        assert self._sev(coord, {"pm2_5": 35.0}) == pytest.approx(5.0)

    def test_pm10_contribution(self, mock_hass, mock_entry):
        coord = self._coord(mock_hass, mock_entry)
        assert self._sev(coord, {"pm10_0": 100.0}) == pytest.approx(10.0)

    def test_total_is_capped_at_100(self, mock_hass, mock_entry):
        coord = self._coord(mock_hass, mock_entry)
        room = {"humidity": 90.0, "co2": 5000.0, "voc": 100.0,
                "formaldehyde": 5.0, "pm2_5": 200.0, "pm10_0": 500.0}
        assert self._sev(coord, room) == 100


# ── Global aggregation ───────────────────────────────────────────────────────

class TestGlobalAggregation:
    @pytest.mark.asyncio
    async def test_worst_room_air_quality_and_pm_average(self, mock_hass, mock_entry):
        def get_state(entity_id):
            return _st("40.0") if entity_id == "sensor.pm_stue" else _st("10.0")
        mock_hass.states.get.side_effect = get_state
        rooms = [
            {"name": "Stue", CONF_PM2_5_SENSORS: ["sensor.pm_stue"]},
            {"name": "Soverum", CONF_PM2_5_SENSORS: ["sensor.pm_sov"]},
        ]
        coord = _make_coord(mock_hass, mock_entry, rooms=rooms)
        _set_pm_limits(coord)
        with patch("custom_components.indeklima.readings.raise_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.readings.clear_sensor_unavailable_issue"), \
             patch_dt() as mock_dt:
            mock_dt.now.return_value = MagicMock(month=7, hour=14)
            mock_dt.utcnow.return_value = datetime(2026, 7, 4, 12, 0, 0)
            result = await coord._async_do_update()
        assert result["air_quality"] == AIR_QUALITY_POOR
        assert result["averages"]["pm2_5"] == pytest.approx(25.0)

    @pytest.mark.asyncio
    async def test_dehumidifier_yes_when_any_room_needs_it(self, mock_hass, mock_entry):
        mock_hass.states.get.side_effect = lambda eid: _st("80.0") if eid == "sensor.h" else None
        rooms = [{"name": "Bad", CONF_HUMIDITY_SENSORS: ["sensor.h"], CONF_DEHUMIDIFIER: "switch.d"}]
        coord = _make_coord(mock_hass, mock_entry, rooms=rooms)
        with patch("custom_components.indeklima.readings.raise_sensor_unavailable_issue"), \
             patch("custom_components.indeklima.readings.clear_sensor_unavailable_issue"), \
             patch_dt() as mock_dt:
            mock_dt.now.return_value = MagicMock(month=6, hour=14)
            mock_dt.utcnow.return_value = datetime(2026, 6, 1, 12, 0, 0)
            result = await coord._async_do_update()
        assert result["dehumidifier_recommendation"] == DEHUMIDIFIER_YES


# ── Update wrapper ───────────────────────────────────────────────────────────

class TestUpdateWrapper:
    @pytest.mark.asyncio
    async def test_success_clears_coordinator_issue_and_schedules_speech(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        coord.hv_memory = MagicMock()
        coord.hv_status = MagicMock()
        coord._async_do_update = AsyncMock(return_value={"rooms": {}})
        mock_hass.async_create_task = MagicMock(side_effect=_close_coro)
        with patch("custom_components.indeklima.update.clear_coordinator_failed_issue") as clear, \
             patch("custom_components.indeklima.update.async_send_briefing", return_value=None):
            result = await coord._async_update_data()
        assert result == {"rooms": {}}
        clear.assert_called_once()
        mock_hass.async_create_task.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_failed_is_reraised_unchanged(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        coord._async_do_update = AsyncMock(side_effect=UpdateFailed("boom"))
        with patch("custom_components.indeklima.update.raise_coordinator_failed_issue") as raise_issue:
            with pytest.raises(UpdateFailed, match="boom"):
                await coord._async_update_data()
        raise_issue.assert_not_called()

    @pytest.mark.asyncio
    async def test_unexpected_error_raises_update_failed_and_repair(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        coord._async_do_update = AsyncMock(side_effect=RuntimeError("kaboom"))
        with patch("custom_components.indeklima.update.raise_coordinator_failed_issue") as raise_issue:
            with pytest.raises(UpdateFailed, match="kaboom"):
                await coord._async_update_data()
        raise_issue.assert_called_once()


# ── Dehumidifier timers and button handler ───────────────────────────────────

class TestDehumidifierTimers:
    def _room(self):
        return {
            "name": "Bad",
            CONF_DEHUMIDIFIER: "switch.affugter",
            CONF_DEHUMIDIFIER_LED: "light.bad_led",
        }

    @pytest.mark.asyncio
    async def test_auto_off_timer_stops_dehumidifier(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.services.async_call = AsyncMock()
        tasks = []
        mock_hass.async_create_task = MagicMock(side_effect=lambda c: tasks.append(c))
        mock_hass.states.get.side_effect = None
        mock_hass.states.get.return_value = make_state("on")
        timer_cb = {}

        def fake_later(hass, delay, cb):
            timer_cb["cb"] = cb
            return MagicMock()

        with patch("custom_components.indeklima.control.async_call_later", side_effect=fake_later):
            await coord._async_start_dehumidifier(self._room(), DEHUM_MODE_MANUAL)
        timer_cb["cb"](None)
        for coro in tasks:
            await coro

        mock_hass.services.async_call.assert_any_call(
            "switch", "turn_off", {"entity_id": "switch.affugter"}, blocking=False
        )
        assert coord._dehumidifier_state["Bad"]["mode"] == DEHUM_MODE_OFF

    @pytest.mark.asyncio
    async def test_restart_cancels_existing_timer(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.services.async_call = AsyncMock()
        mock_hass.async_create_task = MagicMock(side_effect=_close_coro)
        old_unsub = MagicMock()
        coord._dehumidifier_state["Bad"] = {"mode": DEHUM_MODE_AUTO, "unsub_timer": old_unsub}
        with patch("custom_components.indeklima.control.async_call_later", return_value=MagicMock()):
            await coord._async_start_dehumidifier(self._room(), DEHUM_MODE_MANUAL)
        old_unsub.assert_called_once()

    @pytest.mark.asyncio
    async def test_button_handler_schedules_button_press(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.services.async_call = AsyncMock()
        tasks = []
        mock_hass.async_create_task = MagicMock(side_effect=lambda c: tasks.append(c))
        mock_hass.states.get.side_effect = None
        mock_hass.states.get.return_value = make_state("off")

        handler = coord._make_button_handler(self._room())
        handler(MagicMock())
        assert len(tasks) == 1
        with patch("custom_components.indeklima.control.async_call_later", return_value=MagicMock()):
            await tasks[0]
        # Pressing the button also schedules the LED update. Await it, so it is not left un-awaited.
        for coro in tasks[1:]:
            await coro

        mock_hass.services.async_call.assert_any_call(
            "switch", "turn_on", {"entity_id": "switch.affugter"}, blocking=False
        )

    def test_set_led_is_skipped_while_alarm_active(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        coord._dehumidifier_state["Bad"] = {"mode": DEHUM_MODE_OFF, "led_alarm_active": True}
        mock_hass.async_create_task = MagicMock(side_effect=_close_coro)
        coord._async_set_led(self._room(), DEHUM_MODE_MANUAL)
        mock_hass.async_create_task.assert_not_called()

    def test_set_led_without_led_entity_does_nothing(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.async_create_task = MagicMock(side_effect=_close_coro)
        coord._async_set_led({"name": "Bad"}, DEHUM_MODE_MANUAL)
        mock_hass.async_create_task.assert_not_called()


# ── LED blink timer ──────────────────────────────────────────────────────────

class TestLedBlink:
    def _room(self):
        return {"name": "Bad", CONF_DEHUMIDIFIER_LED: "light.bad_led"}

    def test_blink_toggles_and_reschedules(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.async_create_task = MagicMock(side_effect=_close_coro)
        mock_hass.services.async_call = MagicMock()
        callbacks = []

        def fake_later(hass, delay, cb):
            callbacks.append(cb)
            return MagicMock()

        with patch("custom_components.indeklima.control.async_call_later", side_effect=fake_later):
            coord._async_start_led_alarm_blink(self._room())
            assert len(callbacks) == 1
            callbacks[0](None)  # first toggle: red -> off
            assert len(callbacks) == 2  # rescheduled

        mock_hass.services.async_call.assert_any_call(
            "light", "turn_off", {"entity_id": "light.bad_led"}, blocking=False
        )
        assert "Bad" in coord._led_blink_unsubs

    def test_stop_blink_cancels_timer(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        unsub = MagicMock()
        coord._led_blink_unsubs = {"Bad": unsub}
        coord._async_stop_led_alarm_blink("Bad")
        unsub.assert_called_once()
        assert coord._led_blink_unsubs == {}

    def test_stop_blink_without_timer_is_noop(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        coord._async_stop_led_alarm_blink("Bad")
        assert coord._led_blink_unsubs == {}

    def test_start_blink_without_led_does_nothing(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        with patch("custom_components.indeklima.control.async_call_later") as later:
            coord._async_start_led_alarm_blink({"name": "Bad"})
        later.assert_not_called()


# ── PM filter control ────────────────────────────────────────────────────────

class TestPmFilter:
    def _room(self, **extra):
        room = {"name": "Bad", CONF_PM_FILTER_DEVICE: "switch.pm_filter"}
        room.update(extra)
        return room

    def test_critical_pm_starts_filter(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        _set_pm_limits(coord)
        mock_hass.async_create_task = MagicMock()
        with patch_dt() as mock_dt:
            mock_dt.now.return_value = MagicMock(month=7)
            coord._maybe_auto_control_pm_filter(self._room(), {"pm2_5": 40.0})
        assert mock_hass.async_create_task.call_count == 1
        mock_hass.async_create_task.call_args.args[0].close()

    def test_clean_air_does_not_start_filter(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        _set_pm_limits(coord)
        mock_hass.async_create_task = MagicMock()
        with patch_dt() as mock_dt:
            mock_dt.now.return_value = MagicMock(month=7)
            coord._maybe_auto_control_pm_filter(self._room(), {"pm2_5": 5.0, "pm10_0": 5.0})
        mock_hass.async_create_task.assert_not_called()

    def test_no_filter_device_is_noop(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        _set_pm_limits(coord)
        mock_hass.async_create_task = MagicMock()
        coord._maybe_auto_control_pm_filter({"name": "Bad"}, {"pm2_5": 999.0})
        mock_hass.async_create_task.assert_not_called()

    @pytest.mark.asyncio
    async def test_start_switches_on_and_schedules_stop(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.services.async_call = MagicMock()
        mock_hass.async_create_task = MagicMock(side_effect=_close_coro)
        with patch("custom_components.indeklima.control.async_call_later", return_value=MagicMock()) as later:
            await coord._async_start_pm_filter(self._room())
        mock_hass.services.async_call.assert_called_with(
            "switch", "turn_on", {"entity_id": "switch.pm_filter"}, blocking=False
        )
        assert later.call_args.args[1] == DEFAULT_PM_FILTER_ON_DURATION * 60
        assert coord._pm_filter_state["Bad"]["active"] is True

    @pytest.mark.asyncio
    async def test_start_while_active_is_noop(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        coord._pm_filter_state["Bad"] = {"active": True, "unsub_timer": None}
        mock_hass.services.async_call = MagicMock()
        mock_hass.async_create_task = MagicMock(side_effect=_close_coro)
        await coord._async_start_pm_filter(self._room())
        mock_hass.services.async_call.assert_not_called()

    @pytest.mark.asyncio
    async def test_start_without_device_is_noop(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.services.async_call = MagicMock()
        await coord._async_start_pm_filter({"name": "Bad"})
        mock_hass.services.async_call.assert_not_called()

    @pytest.mark.asyncio
    async def test_stop_switches_off_and_cancels_timer(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        unsub = MagicMock()
        coord._pm_filter_state["Bad"] = {"active": True, "unsub_timer": unsub}
        mock_hass.services.async_call = MagicMock()
        mock_hass.async_create_task = MagicMock(side_effect=_close_coro)
        await coord._async_stop_pm_filter(self._room())
        unsub.assert_called_once()
        mock_hass.services.async_call.assert_called_with(
            "switch", "turn_off", {"entity_id": "switch.pm_filter"}, blocking=False
        )
        assert coord._pm_filter_state["Bad"]["active"] is False

    @pytest.mark.asyncio
    async def test_stop_without_device_is_noop(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.services.async_call = MagicMock()
        await coord._async_stop_pm_filter({"name": "Bad"})
        mock_hass.services.async_call.assert_not_called()

    @pytest.mark.asyncio
    async def test_auto_stop_timer_callback_stops_filter(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.services.async_call = MagicMock()
        mock_hass.async_create_task = MagicMock(side_effect=_close_coro)
        timer_cb = {}

        def fake_later(hass, delay, cb):
            timer_cb["cb"] = cb
            return MagicMock()

        with patch("custom_components.indeklima.control.async_call_later", side_effect=fake_later):
            await coord._async_start_pm_filter(self._room(**{CONF_PM_FILTER_ON_DURATION: 5}))
            assert timer_cb["cb"] is not None
            await timer_cb["cb"](datetime(2026, 7, 4, 12, 5, 0))
        assert coord._pm_filter_state["Bad"]["active"] is False


# ── Dehumidifier recommendation with PM-free room, hub PM fallthrough ────────

class TestRecommendationEdges:
    def test_moderate_mold_low_humidity_is_optional(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        with patch_dt() as mock_dt:
            mock_dt.now.return_value = MagicMock(month=6, hour=14)
            result = coord._calculate_dehumidifier_recommendation(
                {"humidity": 40.0, "mold_risk": "moderate", "outdoor_windows_open": 0}, {}
            )
        assert result == DEHUMIDIFIER_OPTIONAL

    def test_low_everything_is_no(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        with patch_dt() as mock_dt:
            mock_dt.now.return_value = MagicMock(month=6, hour=14)
            result = coord._calculate_dehumidifier_recommendation(
                {"humidity": 40.0, "mold_risk": "low", "outdoor_windows_open": 0}, {}
            )
        assert result == DEHUMIDIFIER_NO


# ── Real constructor (the _make_coord helper skips __init__) ─────────────────

class TestCoordinatorConstructor:
    def test_reads_thresholds_rooms_and_initial_state(self, mock_hass, mock_entry):
        mock_entry.options = {CONF_CO2_MAX: 800, CONF_PM2_5_MAX_SUMMER: 20, CONF_QUIET_HOURS_START: 22}
        mock_entry.data = {CONF_ROOMS: [{"name": "Stue"}]}
        with patch("custom_components.indeklima.base.DataUpdateCoordinator.__init__", return_value=None):
            coord = IndeklimaDataCoordinator(mock_hass, mock_entry)

        assert coord.co2_max == 800
        assert coord.pm2_5_max_summer == 20
        assert coord.pm2_5_max_winter == DEFAULT_PM2_5_MAX_WINTER
        assert coord.quiet_hours_start == 22
        assert coord.quiet_hours_end == 6
        assert coord.rooms == [{"name": "Stue"}]
        assert coord.weather_entity is None
        assert coord.hv_texts == {}
        assert coord.history["severity"] == []
        assert coord._dehumidifier_state == {}
        assert coord._pm_samples == {}
