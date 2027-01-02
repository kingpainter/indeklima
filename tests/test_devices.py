# VERSION: 4.5.14
"""Tests for device cleanup in __init__.py: stale room devices and manual device removal."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from custom_components.indeklima import (
    _remove_stale_room_devices,
    async_remove_config_entry_device,
)
from custom_components.indeklima.const import CONF_ROOMS

ENTRY_ID = "entry123"
ROOMS = [
    {"name": "Stue", "room_id": "stue"},
    {"name": "Køkken", "room_id": "koekken"},
]


def _entry(rooms=ROOMS):
    return SimpleNamespace(entry_id=ENTRY_ID, data={CONF_ROOMS: rooms})


def _device(device_id, *identifiers):
    return SimpleNamespace(id=device_id, identifiers=set(identifiers))


HUB = _device("d_hub", ("indeklima", f"{ENTRY_ID}_hub"))
STUE = _device("d_stue", ("indeklima", f"{ENTRY_ID}_room_stue"))
OLD_ROOM = _device("d_old", ("indeklima", f"{ENTRY_ID}_room_badevaerelse"))


class TestRemoveStaleRoomDevices:
    def test_removes_device_of_deleted_room_only(self):
        registry = MagicMock()
        with patch(
            "custom_components.indeklima.dr.async_entries_for_config_entry",
            return_value=[HUB, STUE, OLD_ROOM],
        ):
            _remove_stale_room_devices(registry, _entry(), ROOMS)
        registry.async_remove_device.assert_called_once_with("d_old")

    def test_keeps_all_devices_when_every_room_is_configured(self):
        registry = MagicMock()
        with patch(
            "custom_components.indeklima.dr.async_entries_for_config_entry",
            return_value=[HUB, STUE],
        ):
            _remove_stale_room_devices(registry, _entry(), ROOMS)
        registry.async_remove_device.assert_not_called()

    def test_never_removes_the_hub(self):
        registry = MagicMock()
        with patch(
            "custom_components.indeklima.dr.async_entries_for_config_entry",
            return_value=[HUB],
        ):
            _remove_stale_room_devices(registry, _entry(rooms=[]), [])
        registry.async_remove_device.assert_not_called()

    def test_ignores_devices_without_indeklima_identifier(self):
        registry = MagicMock()
        foreign = _device("d_other", ("other_integration", "x"))
        with patch(
            "custom_components.indeklima.dr.async_entries_for_config_entry",
            return_value=[foreign],
        ):
            _remove_stale_room_devices(registry, _entry(), ROOMS)
        registry.async_remove_device.assert_not_called()


class TestAsyncRemoveConfigEntryDevice:
    @pytest.mark.asyncio
    async def test_hub_cannot_be_deleted(self):
        assert await async_remove_config_entry_device(MagicMock(), _entry(), HUB) is False

    @pytest.mark.asyncio
    async def test_configured_room_cannot_be_deleted(self):
        assert await async_remove_config_entry_device(MagicMock(), _entry(), STUE) is False

    @pytest.mark.asyncio
    async def test_removed_room_can_be_deleted(self):
        assert await async_remove_config_entry_device(MagicMock(), _entry(), OLD_ROOM) is True
