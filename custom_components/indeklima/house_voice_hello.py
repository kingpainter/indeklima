# VERSION: 4.5.11
"""Hello to House Voice (contract v2.1, sections 3.2, 8.3 and 10).

Indeklima says hello to House Voice on startup and then every `interval` seconds,
using the value on sensor.house_voice_state. A hello only counts when House Voice
answers it with accepted: true. Pushes are only allowed after such an answer.

The timer stops on any error or when the sensor is not valid, and then waits for
the sensor to change. It never loops. A refused contract is not retried until
Home Assistant restarts.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime
from typing import Any

import voluptuous as vol
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later, async_track_state_change_event

from .const import DOMAIN, __version__

_LOGGER = logging.getLogger(__name__)

HV_STATE_ENTITY = "sensor.house_voice_state"
HV_DOMAIN = "house_voice"
HV_REGISTER_SERVICE = "register_integration"
# Contract version this integration speaks (must be 1 in v2.1)
HV_CONTRACT = 1
HV_DEFAULT_INTERVAL = 600
HV_MIN_INTERVAL = 30
HV_MAX_INTERVAL = 600
# States that mean House Voice is there (section 6.1)
HV_VALID_STATES = ("ready", "quiet_hours", "away")


class HouseVoiceHello:
    """Keeps this integration registered with House Voice.

    `registered` is True only after an answered hello with accepted: true.
    The briefing code reads it and does not push while it is False.
    """

    def __init__(self, hass: HomeAssistant, name: str) -> None:
        """Store the display name shown in the House Voice panel."""
        self.hass = hass
        self._name = name
        self._registered = False
        self._listeners: list[Callable[[], None]] = []
        self._unsub_timer: Any = None
        self._unsub_state: Any = None
        self._stopped = False
        self._contract_refused = False
        self._waiting_logged = False
        # Contract 8.3 step 4: the timestamp and rules from the last accepted answer
        self.answer_timestamp: str | None = None
        self.answer_rules: dict[str, Any] | None = None

    @property
    def registered(self) -> bool:
        """True after an answered hello, until the integration is stopped or House Voice refuses."""
        return self._registered

    @registered.setter
    def registered(self, value: bool) -> None:
        """Set the state and tell the listeners (the binary sensor) when it changes."""
        if value == self._registered:
            return
        self._registered = value
        for listener in list(self._listeners):
            listener()

    def add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Call listener when `registered` changes. Returns a function that removes it again."""
        self._listeners.append(listener)

        def _remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return _remove

    async def async_start(self) -> None:
        """Watch the House Voice sensor and say hello now if it is ready."""
        self._stopped = False
        self._unsub_state = async_track_state_change_event(
            self.hass, [HV_STATE_ENTITY], self._on_state_changed
        )
        await self.async_hello()

    @callback
    def async_stop(self) -> None:
        """Cancel the timer and the sensor listener. Used when the entry is unloaded."""
        self._stopped = True
        self._cancel_timer()
        if self._unsub_state is not None:
            self._unsub_state()
            self._unsub_state = None
        self.registered = False

    def mark_unregistered(self) -> None:
        """House Voice answered not_registered: forget the hello, so the next one is sent at once."""
        self.registered = False

    def interval(self) -> int:
        """Seconds between hellos, read from the sensor and kept in the allowed range. Default 600."""
        state = self.hass.states.get(HV_STATE_ENTITY)
        raw = state.attributes.get("interval") if state is not None else None
        if raw is None:
            return HV_DEFAULT_INTERVAL
        try:
            seconds = int(raw)
        except (TypeError, ValueError):
            return HV_DEFAULT_INTERVAL
        return max(HV_MIN_INTERVAL, min(HV_MAX_INTERVAL, seconds))

    def _sensor_valid(self) -> bool:
        """True when sensor.house_voice_state exists and has a state from section 6.1."""
        state = self.hass.states.get(HV_STATE_ENTITY)
        return state is not None and state.state in HV_VALID_STATES

    def _cancel_timer(self) -> None:
        """Stop the scheduled hello, if one is waiting."""
        if self._unsub_timer is not None:
            self._unsub_timer()
            self._unsub_timer = None

    def _schedule(self, seconds: int) -> None:
        """Schedule the next hello. A new schedule replaces any waiting one."""
        self._cancel_timer()
        self._unsub_timer = async_call_later(self.hass, seconds, self._on_timer)

    @callback
    def _on_timer(self, _now: datetime) -> None:
        """Timer fired: say hello again."""
        self._unsub_timer = None
        self.hass.async_create_task(self.async_hello())

    @callback
    def _on_state_changed(self, event: Event[EventStateChangedData]) -> None:
        """Sensor changed. Not valid: stop and wait. Valid and not registered: say hello now.

        A change to the interval or the rules takes effect at the next hello (section 6.2),
        so a registered integration does nothing here.
        """
        new_state = event.data.get("new_state")
        if new_state is None or new_state.state not in HV_VALID_STATES:
            self._cancel_timer()
            self.registered = False
            return
        if not self.registered:
            self.hass.async_create_task(self.async_hello())

    async def async_hello(self) -> None:
        """Say hello once. Schedules the next one only when House Voice has answered."""
        self._cancel_timer()
        if self._stopped:
            return

        state = self.hass.states.get(HV_STATE_ENTITY)
        if state is None or state.state not in HV_VALID_STATES:
            self.registered = False
            if not self._waiting_logged:
                self._waiting_logged = True
                _LOGGER.info("Waiting for House Voice (%s is not ready)", HV_STATE_ENTITY)
            return
        self._waiting_logged = False

        supported = state.attributes.get("supported_contracts") or []
        if HV_CONTRACT not in supported:
            self.registered = False
            if not self._contract_refused:
                self._contract_refused = True
                _LOGGER.error(
                    "House Voice supports contracts %s, not %s. Briefings are off until Home Assistant restarts",
                    supported,
                    HV_CONTRACT,
                )
            return

        if not self.hass.services.has_service(HV_DOMAIN, HV_REGISTER_SERVICE):
            self.registered = False
            return

        try:
            response = await self.hass.services.async_call(
                HV_DOMAIN,
                HV_REGISTER_SERVICE,
                {
                    "domain": DOMAIN,
                    "name": self._name,
                    "version": __version__,
                    "contract": HV_CONTRACT,
                },
                blocking=True,
                return_response=True,
            )
        except (HomeAssistantError, vol.Invalid) as err:  # a failed hello must not break the sensor update
            # Section 8.3 step 6: stop the timer and wait for the sensor to change
            self.registered = False
            _LOGGER.error("House Voice hello failed: %s", err)
            return

        if isinstance(response, dict) and response.get("accepted") is True:
            self.registered = True
            timestamp = response.get("timestamp")
            self.answer_timestamp = timestamp if isinstance(timestamp, str) else None
            rules = response.get("rules")
            self.answer_rules = rules if isinstance(rules, dict) else None
            self._schedule(self.interval())
            return

        # Not accepted, or no answer: the hello did not happen, so try again at the next interval
        self.registered = False
        _LOGGER.error("House Voice did not accept the hello: %s", response)
        self._schedule(self.interval())
