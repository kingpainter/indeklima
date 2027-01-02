# VERSION: 4.5.15
"""Indeklima integration for Home Assistant.

Version: 4.5.15
"""
from __future__ import annotations

import logging
from typing import Any
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from .summary import async_schedule_daily_summary
from .const import normalize_room_id, get_room_id, DOMAIN, CONF_ROOMS, CONF_ROOM_AREA_ID, CONF_ROOM_ID, SCAN_INTERVAL, __version__
from .panel import async_register_panel, async_unregister_panel, async_unregister_cards_resource
from .websocket import async_register_websocket_commands
from .house_voice_hello import HV_DOMAIN, HouseVoiceHello
from .update import CoordinatorUpdate

from .readings import VOC_PPB_TO_MG_M3, _UG_M3_UNITS  # noqa: F401 (re-export for tests)

_LOGGER = logging.getLogger("custom_components.indeklima")

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Indeklima from a config entry."""
    # Give rooms saved before the stable room ID existed one now. Without it, a later
    # rename would change their entity and device IDs.
    rooms = entry.data.get(CONF_ROOMS, [])
    if any(CONF_ROOM_ID not in room for room in rooms):
        migrated = [
            room if CONF_ROOM_ID in room else {**room, CONF_ROOM_ID: normalize_room_id(room.get("name"))}
            for room in rooms
        ]
        hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_ROOMS: migrated})

    coordinator = IndeklimaDataCoordinator(hass, entry)

    # Attempt first refresh but do not block setup if sensors are temporarily
    # unavailable (e.g. right after an HA restart). Sensors will be picked up
    # on the next 30-second poll cycle instead.
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning(
            "Indeklima first refresh incomplete — sensors may be unavailable at boot "
            "(will retry in %s seconds): %s",
            SCAN_INTERVAL,
            err,
        )

    # Modern HA pattern: use entry.runtime_data instead of hass.data
    entry.runtime_data = coordinator

    # Register devices
    device_registry = dr.async_get(hass)

    # Remove devices of rooms that were deleted in the options flow
    _remove_stale_room_devices(device_registry, entry, coordinator.rooms)

    # Register hub device
    hub_device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, f"{entry.entry_id}_hub")},
        name="Indeklima Hub",
        manufacturer="Indeklima",
        model="Climate Monitor v2",
        sw_version=__version__,
    )

    # Register room devices
    for room in coordinator.rooms:
        room_name: str = room.get("name", "")
        room_id = get_room_id(room)

        device = device_registry.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(DOMAIN, f"{entry.entry_id}_room_{room_id}")},
            name=f"Indeklima {room_name}",
            manufacturer="Indeklima",
            model="Room Monitor",
            sw_version=__version__,
            via_device_id=hub_device.id,
        )

        # Area is set after creation, only when configured, so a manual area set in HA is kept otherwise.
        # async_get_or_create() no longer accepts area_id in current HA cores.
        if (area := room.get(CONF_ROOM_AREA_ID)) and device.area_id != area:
            device_registry.async_update_device(device.id, area_id=area)

    # House Voice hello is created before the platforms, so the binary sensor can listen to it
    coordinator.hv_hello = HouseVoiceHello(hass, entry.title)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Daily summary notification at 20:00 (removed again when the entry unloads)
    entry.async_on_unload(async_schedule_daily_summary(hass, entry, coordinator))

    # ── Register panel and WebSocket API (v2.4.0) ──────────────────────────
    async_register_websocket_commands(hass)
    await async_register_panel(hass)

    # Register dehumidifier button listeners
    coordinator.async_setup_dehumidifier_listeners()

    # House Voice: say hello now and keep saying hello at the interval (contract v2.1, section 8.3)
    await coordinator.hv_hello.async_start()

    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    _LOGGER.info("Indeklima integration v%s setup completed", __version__)

    return True


def _room_device_identifier(entry: ConfigEntry, room: dict[str, Any]) -> str:
    """Device identifier of one room, the same one used when the room device is created."""
    return f"{entry.entry_id}_room_{get_room_id(room)}"


def _remove_stale_room_devices(
    device_registry: dr.DeviceRegistry,
    entry: ConfigEntry,
    rooms: list[dict[str, Any]],
) -> None:
    """Remove room devices whose room is no longer configured."""
    wanted = {_room_device_identifier(entry, room) for room in rooms}
    prefix = f"{entry.entry_id}_room_"
    for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id):
        for domain, identifier in device.identifiers:
            if domain == DOMAIN and identifier.startswith(prefix) and identifier not in wanted:
                _LOGGER.info("Removing device of a room that is no longer configured: %s", identifier)
                device_registry.async_remove_device(device.id)
                break


async def async_remove_config_entry_device(
    hass: HomeAssistant,
    entry: ConfigEntry,
    device_entry: dr.DeviceEntry,
) -> bool:
    """Let the user delete a device only when it is not the hub and its room is no longer configured."""
    wanted = {_room_device_identifier(entry, room) for room in entry.data.get(CONF_ROOMS, [])}
    for domain, identifier in device_entry.identifiers:
        if domain != DOMAIN:
            continue
        if identifier == f"{entry.entry_id}_hub" or identifier in wanted:
            return False
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    # ── Unregister panel and cards resource (v2.4.0) ───────────────────────
    async_unregister_panel(hass)
    await async_unregister_cards_resource(hass)

    # Cancel dehumidifier button listeners and pending timers
    coordinator = entry.runtime_data
    if coordinator is not None:
        coordinator.async_unload_dehumidifier_listeners()

    # Stop the House Voice hello timer and its sensor listener
    if coordinator is not None and coordinator.hv_hello is not None:
        coordinator.hv_hello.async_stop()

    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the config entry through HA.

    HA runs the on_unload callbacks (daily summary, update listener) only when it unloads the
    entry itself. Calling unload and setup directly registered them again on every save.
    """
    await hass.config_entries.async_reload(entry.entry_id)


PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON, Platform.SWITCH]


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Tell House Voice that this integration is removed on purpose (contract 3.2).

    A failure here must never block the removal.
    """
    if not hass.services.has_service(HV_DOMAIN, "unregister_integration"):
        return
    try:
        await hass.services.async_call(
            HV_DOMAIN, "unregister_integration", {"domain": DOMAIN}, blocking=True, return_response=True
        )
    except (HomeAssistantError, vol.Invalid) as err:
        _LOGGER.warning("Could not unregister from House Voice: %s", err)

class IndeklimaDataCoordinator(CoordinatorUpdate):
    """Class to manage fetching Indeklima data."""

