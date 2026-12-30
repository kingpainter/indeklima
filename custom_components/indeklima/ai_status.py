# VERSION: 4.3.2
"""Hub status sensor: whether AI polish of House Voice speech is on, and which AI task entity is used.

Shows "off" when no entity is chosen. Options changes reload the entry, so the state follows the choice.
"""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceInfo

from .const import CONF_HV_AI_ENTITY, DOMAIN

AI_OFF = "off"
AI_UNAVAILABLE = "unavailable"


def configured_ai_entity(options: Any) -> str | None:
    """The AI task entity chosen in the options flow, or None when AI is off."""
    value = options.get(CONF_HV_AI_ENTITY) if hasattr(options, "get") else None
    return value if isinstance(value, str) and value else None


class IndeklimaAiSpeechStatus(SensorEntity):
    """Hub sensor with the chosen AI task entity as its state, or "off"."""

    _attr_has_entity_name = True
    _attr_translation_key = "ai_speech"
    _attr_should_poll = False
    _attr_icon = "mdi:robot-outline"

    def __init__(self, entry: ConfigEntry) -> None:
        """Attach to the hub device. Reads the options only, so it needs no coordinator."""
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_ai_speech"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_hub")},
        )

    @property
    def native_value(self) -> str:
        """The configured AI task entity, "off", or "unavailable" when that entity is missing from HA."""
        entity = configured_ai_entity(self._entry.options)
        if entity is None:
            return AI_OFF
        if self.hass is not None and self.hass.states.get(entity) is None:
            return AI_UNAVAILABLE
        return entity
