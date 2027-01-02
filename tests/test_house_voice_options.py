# VERSION: 4.5.11
"""House Voice options step (plan fase 4): the fallback speaker can be cleared, the cooldown is saved."""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from custom_components.indeklima.config_flow import IndeklimaOptionsFlow
from custom_components.indeklima.const import CONF_HV_COOLDOWN_MINUTES, CONF_HV_FALLBACK_SPEAKER


def _flow(hass, options):
    entry = MagicMock()
    entry.entry_id = "test_entry_id"
    entry.options = options
    flow = IndeklimaOptionsFlow(entry)
    flow.hass = hass
    return flow


@pytest.mark.asyncio
async def test_clearing_the_fallback_speaker_removes_it(mock_hass):
    flow = _flow(mock_hass, {CONF_HV_FALLBACK_SPEAKER: "media_player.stue", "other": 1})
    result = await flow.async_step_voice({})
    assert result["type"] == "create_entry"
    assert CONF_HV_FALLBACK_SPEAKER not in result["data"]
    assert result["data"]["other"] == 1


@pytest.mark.asyncio
async def test_setting_the_fallback_speaker_keeps_it(mock_hass):
    flow = _flow(mock_hass, {})
    result = await flow.async_step_voice({CONF_HV_FALLBACK_SPEAKER: "media_player.kitchen"})
    assert result["data"][CONF_HV_FALLBACK_SPEAKER] == "media_player.kitchen"


@pytest.mark.asyncio
async def test_the_cooldown_is_saved(mock_hass):
    flow = _flow(mock_hass, {})
    result = await flow.async_step_voice({CONF_HV_COOLDOWN_MINUTES: 60})
    assert result["data"][CONF_HV_COOLDOWN_MINUTES] == 60


@pytest.mark.asyncio
async def test_the_original_options_are_not_changed(mock_hass):
    options = {CONF_HV_FALLBACK_SPEAKER: "media_player.stue"}
    flow = _flow(mock_hass, options)
    await flow.async_step_voice({})
    assert options == {CONF_HV_FALLBACK_SPEAKER: "media_player.stue"}
