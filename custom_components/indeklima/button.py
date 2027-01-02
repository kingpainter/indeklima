# VERSION: 4.5.11
"""Button platform for Indeklima: a test briefing to House Voice (v4.5.11).

The button is unavailable until House Voice has accepted Indeklima's hello. When pressed, it sends
one fixed test briefing to one speaker, through the same push as a real briefing.
"""
from __future__ import annotations

import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import IndeklimaDataCoordinator
from .const import DOMAIN
from .house_voice import async_send_test_briefing

_LOGGER = logging.getLogger(__name__)

# Calls House Voice only when pressed. No polling, no parallel updates needed.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the House Voice test briefing button on the hub device."""
    coordinator: IndeklimaDataCoordinator = entry.runtime_data
    async_add_entities([IndeklimaHouseVoiceTestBriefing(coordinator, entry)])


class IndeklimaHouseVoiceTestBriefing(ButtonEntity):
    """Sends one test briefing to House Voice. Available only while House Voice is connected."""

    _attr_has_entity_name = True
    _attr_translation_key = "hv_test_briefing"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_should_poll = False

    def __init__(self, coordinator: IndeklimaDataCoordinator, entry: ConfigEntry) -> None:
        """Attach to the hub device. The availability comes from the hello object on the coordinator."""
        self._coordinator = coordinator
        self._attr_unique_id = f"{entry.entry_id}_hv_test_briefing"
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

    async def async_press(self) -> None:
        """Send the test briefing and log what House Voice answered."""
        outcome = await async_send_test_briefing(
            self.hass,
            self._coordinator,
            self._coordinator.hv_status,
            dt_util.now(),
        )
        _LOGGER.info("House Voice test briefing: %s", outcome)
