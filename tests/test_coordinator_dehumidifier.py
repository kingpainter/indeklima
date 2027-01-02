# VERSION: 4.5.14
"""Tests for dehumidifier control and its listeners."""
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




class TestDehumidifierControl:
    def _room(self, **overrides):
        room = {
            "name": "Bad",
            CONF_DEHUMIDIFIER: "switch.affugter",
            CONF_DEHUMIDIFIER_LED: "light.bad_led",
            CONF_DEHUMIDIFIER_BUTTON: "sensor.bad_knap",
        }
        room.update(overrides)
        return room

    @pytest.mark.asyncio
    async def test_start_turns_on_switch_and_sets_manual_mode(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.services.async_call = AsyncMock()
        mock_hass.async_create_task = MagicMock(side_effect=_close_coro)
        room = self._room()

        await coord._async_start_dehumidifier(room, DEHUM_MODE_MANUAL)

        mock_hass.services.async_call.assert_any_call(
            "switch", "turn_on", {"entity_id": "switch.affugter"}, blocking=False
        )
        assert coord._dehumidifier_state["Bad"]["mode"] == DEHUM_MODE_MANUAL
        assert coord._dehumidifier_state["Bad"]["unsub_timer"] is not None

    @pytest.mark.asyncio
    async def test_start_sets_led_manual_color(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.services.async_call = AsyncMock()
        captured = []
        mock_hass.async_create_task = MagicMock(side_effect=lambda coro: captured.append(coro))
        room = self._room()

        await coord._async_start_dehumidifier(room, DEHUM_MODE_MANUAL)
        for coro in captured:
            await coro

        mock_hass.services.async_call.assert_any_call(
            "light", "turn_on",
            {"entity_id": "light.bad_led", "rgb_color": [0, 100, 255], "brightness_pct": 76},
            blocking=False,
        )

    @pytest.mark.asyncio
    async def test_start_sets_led_auto_color(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.services.async_call = AsyncMock()
        captured = []
        mock_hass.async_create_task = MagicMock(side_effect=lambda coro: captured.append(coro))
        room = self._room()

        await coord._async_start_dehumidifier(room, DEHUM_MODE_AUTO)
        for coro in captured:
            await coro

        mock_hass.services.async_call.assert_any_call(
            "light", "turn_on",
            {"entity_id": "light.bad_led", "rgb_color": [255, 255, 133], "brightness_pct": 76},
            blocking=False,
        )

    @pytest.mark.asyncio
    async def test_stop_turns_off_switch_when_on(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.services.async_call = AsyncMock()
        mock_hass.async_create_task = MagicMock(side_effect=_close_coro)
        mock_hass.states.get.side_effect = None
        mock_hass.states.get.return_value = make_state("on")
        room = self._room()
        coord._dehumidifier_state["Bad"] = {"mode": DEHUM_MODE_MANUAL, "unsub_timer": MagicMock()}

        await coord._async_stop_dehumidifier(room)

        mock_hass.services.async_call.assert_any_call(
            "switch", "turn_off", {"entity_id": "switch.affugter"}, blocking=False
        )
        assert coord._dehumidifier_state["Bad"]["mode"] == DEHUM_MODE_OFF

    @pytest.mark.asyncio
    async def test_stop_skips_turn_off_when_already_off(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.services.async_call = AsyncMock()
        mock_hass.async_create_task = MagicMock(side_effect=_close_coro)
        mock_hass.states.get.side_effect = None
        mock_hass.states.get.return_value = make_state("off")
        room = self._room()

        await coord._async_stop_dehumidifier(room)

        for call in mock_hass.services.async_call.call_args_list:
            assert call.args[:2] != ("switch", "turn_off")

    @pytest.mark.asyncio
    async def test_stop_cancels_pending_timer(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.services.async_call = AsyncMock()
        mock_hass.async_create_task = MagicMock(side_effect=_close_coro)
        mock_hass.states.get.side_effect = None
        mock_hass.states.get.return_value = make_state("off")
        timer_unsub = MagicMock()
        room = self._room()
        coord._dehumidifier_state["Bad"] = {"mode": DEHUM_MODE_AUTO, "unsub_timer": timer_unsub}

        await coord._async_stop_dehumidifier(room)

        timer_unsub.assert_called_once()

    @pytest.mark.asyncio
    async def test_button_press_turns_on_when_off(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.services.async_call = AsyncMock()
        mock_hass.async_create_task = MagicMock(side_effect=_close_coro)
        mock_hass.states.get.side_effect = None
        mock_hass.states.get.return_value = make_state("off")
        room = self._room()

        await coord._async_handle_button_press(room)

        mock_hass.services.async_call.assert_any_call(
            "switch", "turn_on", {"entity_id": "switch.affugter"}, blocking=False
        )
        assert coord._dehumidifier_state["Bad"]["mode"] == DEHUM_MODE_MANUAL

    @pytest.mark.asyncio
    async def test_button_press_turns_off_when_on(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.services.async_call = AsyncMock()
        mock_hass.async_create_task = MagicMock(side_effect=_close_coro)
        mock_hass.states.get.side_effect = None
        mock_hass.states.get.return_value = make_state("on")
        # The press toggles internal mode tracking, not the switch state, so
        # the dehumidifier must already be running in manual mode.
        coord._dehumidifier_state["Bad"] = {"mode": DEHUM_MODE_MANUAL, "unsub_timer": None}
        room = self._room()

        await coord._async_handle_button_press(room)

        mock_hass.services.async_call.assert_any_call(
            "switch", "turn_off", {"entity_id": "switch.affugter"}, blocking=False
        )
        assert coord._dehumidifier_state["Bad"]["mode"] == DEHUM_MODE_OFF

    @pytest.mark.asyncio
    async def test_button_press_noop_without_switch_configured(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        room = {"name": "Bad"}  # no CONF_DEHUMIDIFIER
        # Should not raise even though nothing is configured
        await coord._async_handle_button_press(room)
        assert "Bad" not in coord._dehumidifier_state

    def test_auto_control_starts_when_recommended(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        captured = []
        mock_hass.async_create_task = MagicMock(side_effect=lambda coro: captured.append(coro))
        room = self._room()
        room_data = {"dehumidifier_recommendation": DEHUMIDIFIER_YES}

        coord._maybe_auto_control_dehumidifier(room, room_data)

        assert len(captured) == 1
        captured[0].close()  # avoid "never awaited" warning; we only check scheduling

    def test_auto_control_does_not_override_manual(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.async_create_task = MagicMock(side_effect=_close_coro)
        room = self._room()
        coord._dehumidifier_state["Bad"] = {"mode": DEHUM_MODE_MANUAL, "unsub_timer": None}
        room_data = {"dehumidifier_recommendation": DEHUMIDIFIER_YES}

        coord._maybe_auto_control_dehumidifier(room, room_data)

        mock_hass.async_create_task.assert_not_called()

    def test_auto_control_skips_when_not_recommended(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        mock_hass.async_create_task = MagicMock(side_effect=_close_coro)
        room = self._room()
        room_data = {"dehumidifier_recommendation": DEHUMIDIFIER_NO}

        coord._maybe_auto_control_dehumidifier(room, room_data)

        mock_hass.async_create_task.assert_not_called()


# ── Button listener setup / teardown ──────────────────────────

class TestDehumidifierListeners:
    def test_setup_registers_listener_only_for_rooms_with_button(self, mock_hass, mock_entry):
        rooms = [
            {"name": "Bad", CONF_DEHUMIDIFIER_BUTTON: "sensor.bad_knap"},
            {"name": "Stue"},  # no button configured
        ]
        coord = _make_coord(mock_hass, mock_entry, rooms=rooms)
        with patch("custom_components.indeklima.control.async_track_state_change_event") as mock_track:
            mock_track.return_value = MagicMock()
            coord.async_setup_dehumidifier_listeners()
        assert mock_track.call_count == 1
        assert len(coord._button_unsubs) == 1

    def test_unload_cancels_listeners_and_timers(self, mock_hass, mock_entry):
        coord = _make_coord(mock_hass, mock_entry)
        listener_unsub = MagicMock()
        timer_unsub = MagicMock()
        coord._button_unsubs = [listener_unsub]
        coord._dehumidifier_state = {"Bad": {"mode": DEHUM_MODE_AUTO, "unsub_timer": timer_unsub}}

        coord.async_unload_dehumidifier_listeners()

        listener_unsub.assert_called_once()
        timer_unsub.assert_called_once()
        assert coord._button_unsubs == []


# ── LED critical-alert override (severity-status == critical → red) ─────────

