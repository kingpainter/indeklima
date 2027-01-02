# VERSION: 4.5.13
"""Switch platform for Indeklima: a switch on the hub that sends the house status to House Voice (v4.5.13).

Turning it on sends the current room lines once. The switch goes back to off straight away, so it
can be exposed to Alexa as a plain switch and used as the target of an Alexa routine. It is
unavailable until House Voice has accepted Indeklima's hello.
"""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import IndeklimaDataCoordinator
from .const import DOMAIN
from .summary import async_send_house_status

_LOGGER = logging.getLogger(__name__)

# Sends only when turned on. No polling, no parallel updates needed.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the house status switch on the hub device."""
    coordinator: IndeklimaDataCoordinator = entry.runtime_data
    async_add_entities([IndeklimaHouseStatusSwitch(coordinator, entry)])


class IndeklimaHouseStatusSwitch(SwitchEntity):
    """Momentary switch: turning it on sends the house status once, then it is off again."""

    _attr_has_entity_name = True
    _attr_translation_key = "hv_house_status"
    _attr_icon = "mdi:home-thermometer-outline"
    _attr_should_poll = False
    _attr_is_on = False

    def __init__(self, coordinator: IndeklimaDataCoordinator, entry: ConfigEntry) -> None:
        """Attach to the hub device. The availability comes from the hello object on the coordinator."""
        self._coordinator = coordinator
        self._attr_unique_id = f"{entry.entry_id}_hv_house_status"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_hub")},
        )

    @property
    def available(self) -> bool:
        """True only while House Voice has accepted Indeklima's hello."""
        hello = self._coordinator.hv_hello
        return bool(hello is not None and hello.registered)

    async def async_added_to_hass(self) -> None:
        """Write the availability whenever the hello state changes."""
        hello = self._coordinator.hv_hello
        if hello is not None:
            self.async_on_remove(hello.add_listener(self._on_hello_changed))

    @callback
    def _on_hello_changed(self) -> None:
        """House Voice accepted, refused or lost the hello: show the new availability."""
        self.async_write_ha_state()

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Send the house status once and log what House Voice answered. The switch stays off."""
        outcome = await async_send_house_status(
            self.hass,
            self._coordinator,
            self._coordinator.hv_status,
            dt_util.now(),
        )
        _LOGGER.info("House Voice house status: %s", outcome)
        self._attr_is_on = False
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Nothing to undo: the switch is always off after a send."""
        self._attr_is_on = False
        self.async_write_ha_state()
