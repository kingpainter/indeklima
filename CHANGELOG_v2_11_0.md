# Indeklima 2.11.0 - 2026-11-29

**Type:** Feature release (House Voice readiness)

## Changes

### Room areas
- Config flow and options flow ask for an area per room (`AreaSelector`), stored as `area_id` on the room.
- The area is set on the room device when the integration loads. If no area is configured, an area set manually in Home Assistant is kept.

### Stable room IDs
- Each room gets a `room_id` when it is created. It is used for entity and device identifiers.
- Renaming a room keeps its `room_id`, so entity IDs and device IDs stay the same.
- Rooms saved before this release get `room_id` from their current name on first start (`normalize_room_id`). Their IDs are unchanged.

### PM smoothing
- PM2.5, PM10 and PM1.0 per room are the median of the last `PM_SMOOTHING_SAMPLES` (10) coordinator updates, about 5 minutes.
- Short spikes no longer change the air quality status. Hub averages are based on the smoothed room values.

### Translations
- Area label added to the room forms (English in `strings.json`, Danish in `translations/da.json`).

## Upgrade notes
- No action needed. The `room_id` migration runs once on first start.
- Changing a room's area in options flow updates the device area on reload.
- Clearing an area in options flow does not remove the area from the device.
