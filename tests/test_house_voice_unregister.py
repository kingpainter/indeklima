# VERSION: 4.5.11
"""Contract 3.2: removing the entry tells House Voice, and a failure never blocks the removal."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from homeassistant.exceptions import HomeAssistantError

from custom_components.indeklima import async_remove_entry
from custom_components.indeklima.const import DOMAIN


async def test_removal_unregisters_from_house_voice():
    hass = MagicMock()
    hass.services.has_service = MagicMock(return_value=True)
    hass.services.async_call = AsyncMock(return_value={})
    await async_remove_entry(hass, MagicMock())
    hass.services.async_call.assert_awaited_once()
    args = hass.services.async_call.await_args.args
    assert args[0] == "house_voice"
    assert args[1] == "unregister_integration"
    assert args[2] == {"domain": DOMAIN}


async def test_removal_without_house_voice_does_nothing():
    hass = MagicMock()
    hass.services.has_service = MagicMock(return_value=False)
    hass.services.async_call = AsyncMock()
    await async_remove_entry(hass, MagicMock())
    hass.services.async_call.assert_not_awaited()


async def test_failed_unregister_does_not_block_removal():
    hass = MagicMock()
    hass.services.has_service = MagicMock(return_value=True)
    hass.services.async_call = AsyncMock(side_effect=HomeAssistantError("boom"))
    await async_remove_entry(hass, MagicMock())
