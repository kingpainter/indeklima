# VERSION: 2.22.4
"""Binary sensor platform for Indeklima: the House Voice connection (v2.20.1).

On at the hub when the last hello to House Voice was accepted (contract v2.1, section 8.3).
"""
from __future__ import annotations

import logging

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import IndeklimaDataCoordinator
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

# Reads the coordinator and the hello state only. No polling, no parallel updates needed.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the House Voice connection sensor on the hub device."""
    coordinator: IndeklimaDataCoordinator = entry.runtime_data
    async_add_entities([IndeklimaHouseVoiceConnected(coordinator, entry)])


class IndeklimaHouseVoiceConnected(BinarySensorEntity):
    """On when House Voice has accepted our hello."""

    _attr_has_entity_name = True
    _attr_translation_key = "hv_connected"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_should_poll = False

    def __init__(self, coordinator: IndeklimaDataCoordinator, entry: ConfigEntry) -> None:
        """Attach to the hub device. The state comes from the hello object on the coordinator."""
        self._coordinator = coordinator
        self._attr_unique_id = f"{entry.entry_id}_hv_connected"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_hub")},
        )

    @property
    def is_on(self) -> bool:
        """True when the last hello was accepted. False while the hello object does not exist yet."""
        hello = self._coordinator.hv_hello
        return bool(hello is not None and hello.registered)

    async def async_added_to_hass(self) -> None:
        """Write the state whenever the hello state changes."""
        hello = self._coordinator.hv_hello
        if hello is not None:
            self.async_on_remove(hello.add_listener(self._on_hello_changed))

    @callback
    def _on_hello_changed(self) -> None:
        """House Voice accepted, refused or lost the hello: show the new state."""
        self.async_write_ha_state()
