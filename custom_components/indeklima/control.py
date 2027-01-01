# VERSION: 4.5.2
"""Coordinator layer: dehumidifier, PM filter, buttons and LED.

Version: 4.5.2
"""

from __future__ import annotations

from datetime import datetime
from collections.abc import Callable
from typing import Any
from homeassistant.helpers.event import async_track_state_change_event, async_call_later
from homeassistant.core import Event, EventStateChangedData, callback as ha_callback
from .const import CONF_DEHUMIDIFIER, CONF_DEHUMIDIFIER_LED, CONF_DEHUMIDIFIER_BUTTON, CONF_DEHUMIDIFIER_ON_DURATION, DEFAULT_DEHUMIDIFIER_ON_DURATION, CONF_PM_FILTER_DEVICE, CONF_PM_FILTER_ON_DURATION, DEFAULT_PM_FILTER_ON_DURATION, DEHUM_LED_BLINK_INTERVAL, DEHUM_MODE_MANUAL, DEHUM_MODE_AUTO, DEHUM_MODE_OFF, DEHUMIDIFIER_YES, DEHUMIDIFIER_NO
from .calculations import CoordinatorCalculations

class CoordinatorControl(CoordinatorCalculations):
    """CoordinatorControl: dehumidifier, PM filter, buttons and LED."""

    # ── LED colour mapping ───────────────────────────────────────────────────
    _LED_COLORS: dict[str, dict[str, Any]] = {
        "blue": {"rgb_color": [0, 100, 255], "brightness_pct": 76},
        "yellow": {"rgb_color": [255, 255, 133], "brightness_pct": 76},
        "red": {"rgb_color": [255, 0, 0], "brightness_pct": 100},
    }

    # ── Dehumidifier control: auto cycle, manual button, LED feedback ───────
    def _maybe_auto_control_dehumidifier(self, room: dict[str, Any], room_data: dict[str, Any]) -> None:
        """Automatically start the dehumidifier if recommended.

        Never overrides an active manual session, and never auto-starts
        during quiet hours (already handled by the recommendation itself
        returning NO, but this keeps the control path explicit).
        """
        room_name: str = room.get("name", "")
        current = self._dehumidifier_state.get(room_name, {"mode": DEHUM_MODE_OFF})

        if current.get("mode") == DEHUM_MODE_MANUAL:
            return

        recommendation = room_data.get("dehumidifier_recommendation", DEHUMIDIFIER_NO)
        if recommendation == DEHUMIDIFIER_YES and current.get("mode") != DEHUM_MODE_AUTO:
            self.hass.async_create_task(
                self._async_start_dehumidifier(room, DEHUM_MODE_AUTO)
            )

    def async_setup_dehumidifier_listeners(self) -> None:
        """Register state-change listeners for configured button entities."""
        for room in self.rooms:
            button_entity = room.get(CONF_DEHUMIDIFIER_BUTTON)
            if not button_entity:
                continue
            unsub = async_track_state_change_event(
                self.hass, [button_entity], self._make_button_handler(room)
            )
            self._button_unsubs.append(unsub)

    def async_unload_dehumidifier_listeners(self) -> None:
        """Cancel all button listeners, pending auto-off timers, and LED blink timers."""
        for unsub in self._button_unsubs:
            unsub()
        self._button_unsubs = []

        for state in self._dehumidifier_state.values():
            if state.get("unsub_timer"):
                state["unsub_timer"]()

        for unsub in self._led_blink_unsubs.values():
            unsub()
        self._led_blink_unsubs = {}

    def _make_button_handler(self, room: dict[str, Any]) -> Callable[[Event[EventStateChangedData]], None]:
        """Build a state-change callback bound to a specific room."""

        @ha_callback
        def _handler(event: Event[EventStateChangedData]) -> None:
            self.hass.async_create_task(self._async_handle_button_press(room))

        return _handler

    async def _async_handle_button_press(self, room: dict[str, Any]) -> None:
        """Handle a physical button press/click: toggle the dehumidifier.

        Any state change on the configured button entity counts as a click —
        this supports both real button/event entities and click-count
        sensors that reset to null/unknown after each press.
        
        Uses internal mode tracking instead of switch state to avoid race
        conditions where the switch state might already have changed due to
        the button press before this handler runs.
        """
        switch_entity = room.get(CONF_DEHUMIDIFIER)
        if not switch_entity:
            return

        room_name: str = room.get("name", "")
        current_mode = self._dehumidifier_state.get(room_name, {}).get("mode", DEHUM_MODE_OFF)
        is_running = current_mode != DEHUM_MODE_OFF

        if is_running:
            await self._async_stop_dehumidifier(room)
        else:
            await self._async_start_dehumidifier(room, DEHUM_MODE_MANUAL)

    async def _async_start_dehumidifier(self, room: dict[str, Any], mode: str) -> None:
        """Turn the dehumidifier switch on, (re)start the auto-off timer, and update the LED."""
        switch_entity = room.get(CONF_DEHUMIDIFIER)
        if not switch_entity:
            return
        room_name: str = room.get("name", "")

        domain = switch_entity.split(".")[0]
        await self.hass.services.async_call(
            domain, "turn_on", {"entity_id": switch_entity}, blocking=False
        )

        # Cancel any existing timer before starting a new one
        existing = self._dehumidifier_state.get(room_name, {})
        if existing.get("unsub_timer"):
            existing["unsub_timer"]()

        duration_minutes = room.get(
            CONF_DEHUMIDIFIER_ON_DURATION, DEFAULT_DEHUMIDIFIER_ON_DURATION
        )

        @ha_callback
        def _on_timer_finished(_now: datetime) -> None:
            self.hass.async_create_task(self._async_stop_dehumidifier(room))

        unsub_timer = async_call_later(
            self.hass, duration_minutes * 60, _on_timer_finished
        )

        self._dehumidifier_state[room_name] = {"mode": mode, "unsub_timer": unsub_timer}
        self._async_set_led(room, mode)

    async def _async_stop_dehumidifier(self, room: dict[str, Any]) -> None:
        """Turn the dehumidifier switch off, cancel any timer, and update the LED."""
        switch_entity = room.get(CONF_DEHUMIDIFIER)
        room_name: str = room.get("name", "")

        existing = self._dehumidifier_state.get(room_name, {})
        if existing.get("unsub_timer"):
            existing["unsub_timer"]()

        if switch_entity:
            state = self.hass.states.get(switch_entity)
            if state and state.state == "on":
                domain = switch_entity.split(".")[0]
                await self.hass.services.async_call(
                    domain, "turn_off", {"entity_id": switch_entity}, blocking=False
                )

        self._dehumidifier_state[room_name] = {"mode": DEHUM_MODE_OFF, "unsub_timer": None}
        self._async_set_led(room, DEHUM_MODE_OFF)

    def _maybe_auto_control_pm_filter(self, room: dict[str, Any], room_data: dict[str, Any]) -> None:
        """Auto-control PM filter based on PM thresholds (deterministic priority engine).
        
        Starts filter if PM2.5 or PM10.0 exceeds current seasonal threshold.
        Stops filter after configured duration.
        """
        room_name: str = room.get("name", "")
        pm_filter_device = room.get(CONF_PM_FILTER_DEVICE)
        if not pm_filter_device:
            return

        pm2_5 = room_data.get("pm2_5")
        pm10_0 = room_data.get("pm10_0")
        
        # Determine if PM is critical using deterministic priority
        # (same logic as air quality calculation)
        pm_critical = False
        if pm10_0 is not None and pm10_0 > self._get_pm10_0_max():
            pm_critical = True
        elif pm2_5 is not None and pm2_5 > self._get_pm2_5_max():
            pm_critical = True

        current = self._pm_filter_state.get(room_name, {"active": False})
        
        if pm_critical and not current.get("active"):
            self.hass.async_create_task(self._async_start_pm_filter(room))
        elif not pm_critical and current.get("active"):
            # Filter is running but PM is no longer critical
            # Keep running until timer expires
            pass

    async def _async_start_pm_filter(self, room: dict[str, Any]) -> None:
        """Start the PM filter and schedule auto-off."""
        room_name: str = room.get("name", "")
        pm_filter_device = room.get(CONF_PM_FILTER_DEVICE)
        if not pm_filter_device:
            return

        existing = self._pm_filter_state.get(room_name, {})
        if existing.get("active"):
            return  # Already running

        # Cancel any existing timer first
        unsub = existing.get("unsub_timer")
        if unsub:
            unsub()

        # Turn on PM filter via light service (same as LED control)
        self.hass.async_create_task(
            self.hass.services.async_call(
                "switch", "turn_on", {"entity_id": pm_filter_device}, blocking=False
            )
        )

        # Schedule auto-off
        on_duration_minutes = room.get(
            CONF_PM_FILTER_ON_DURATION, DEFAULT_PM_FILTER_ON_DURATION
        )
        on_duration_seconds = on_duration_minutes * 60

        async def _auto_stop(_now: datetime) -> None:
            await self._async_stop_pm_filter(room)

        unsub_timer = async_call_later(self.hass, on_duration_seconds, _auto_stop)

        self._pm_filter_state[room_name] = {"active": True, "unsub_timer": unsub_timer}

    async def _async_stop_pm_filter(self, room: dict[str, Any]) -> None:
        """Stop the PM filter."""
        room_name: str = room.get("name", "")
        pm_filter_device = room.get(CONF_PM_FILTER_DEVICE)
        if not pm_filter_device:
            return

        existing = self._pm_filter_state.get(room_name, {})

        # Cancel any existing timer first
        unsub = existing.get("unsub_timer")
        if unsub:
            unsub()

        # Turn off PM filter
        self.hass.async_create_task(
            self.hass.services.async_call(
                "switch", "turn_off", {"entity_id": pm_filter_device}, blocking=False
            )
        )

        self._pm_filter_state[room_name] = {"active": False, "unsub_timer": None}

    def _async_set_led(self, room: dict[str, Any], mode: str) -> None:
        """Update the configured LED entity to reflect manual/auto/off state.

        If a critical-alert blink is currently active for this room, the alarm
        always takes priority: this call only updates the stored control mode
        and leaves the LED itself alone (the blink timer owns it until the
        hysteresis window clears the alarm).
        """
        led_entity = room.get(CONF_DEHUMIDIFIER_LED)
        if not led_entity:
            return

        room_name: str = room.get("name", "")
        state_entry = self._dehumidifier_state.setdefault(
            room_name, {"mode": mode, "unsub_timer": None}
        )

        if state_entry.get("led_alarm_active"):
            return

        color = self._mode_to_led_color(mode)
        self._async_apply_led_color(room, color)
        state_entry["led_color"] = color

    def _async_apply_led_color(self, room: dict[str, Any], color: str) -> None:
        """Issue the actual light service call for a resolved LED colour."""
        led_entity = room.get(CONF_DEHUMIDIFIER_LED)
        if not led_entity:
            return

        if color == "off":
            self.hass.async_create_task(
                self.hass.services.async_call(
                    "light", "turn_off", {"entity_id": led_entity}, blocking=False
                )
            )
            return

        service_data = {"entity_id": led_entity, **self._LED_COLORS[color]}
        self.hass.async_create_task(
            self.hass.services.async_call("light", "turn_on", service_data, blocking=False)
        )

    def _async_start_led_alarm_blink(self, room: dict[str, Any]) -> None:
        """Start a self-rescheduling red/off blink for a room's LED while in alarm.

        Uses a recursive async_call_later chain rather than a fixed-interval
        helper so it naturally stops rescheduling once cancelled via
        _async_stop_led_alarm_blink (no separate 'still active' check needed
        inside the callback -- cancelling the unsub prevents the next call).
        """
        room_name: str = room.get("name", "")
        led_entity = room.get(CONF_DEHUMIDIFIER_LED)
        if not led_entity:
            return

        # Cancel any pre-existing blink timer for this room first (safety)
        self._async_stop_led_alarm_blink(room_name)

        blink_on = {"value": True}  # start lit
        self._async_apply_led_color(room, "red")

        @ha_callback
        def _toggle(_now: datetime) -> None:
            blink_on["value"] = not blink_on["value"]
            self._async_apply_led_color(room, "red" if blink_on["value"] else "off")
            self._led_blink_unsubs[room_name] = async_call_later(
                self.hass, DEHUM_LED_BLINK_INTERVAL, _toggle
            )

        self._led_blink_unsubs[room_name] = async_call_later(
            self.hass, DEHUM_LED_BLINK_INTERVAL, _toggle
        )

    def _async_stop_led_alarm_blink(self, room_name: str) -> None:
        """Cancel a room's blink timer, if any."""
        unsub = self._led_blink_unsubs.pop(room_name, None)
        if unsub:
            unsub()
