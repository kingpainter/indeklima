# Indeklima v2.18.0 — House Voice status and sensor unit fixes

**Type:** Feature Release — House Voice status and sensor unit fixes
**Date:** 2026-12-01

## House Voice

- `hv_status` (`ok` / `warn` / `alarm` / `unknown`) and `hv_text` are set on the room Status, Mold Risk, Air Quality, Humidity and CO2 entities, and on the hub Status and Air Quality entities.
- `warn` is above the limit. `alarm` is above 1.5× the limit, the same rule as PM.
- A configured sensor that is missing or unavailable gives `unknown`, never `ok`.
- `hv_text` is English by default. It is Danish when the Home Assistant language is `da`. Strings live under `house_voice` in `strings.json`, `translations/en.json` and `translations/da.json`.

## Sensor units

- **Formaldehyde:** sensors reporting µg/m³ are divided by 1000 and compared in mg/m³.
- **VOC:** sensors reporting ppb are converted to mg/m³ with toluene as the reference (M = 92.14 g/mol, 20 °C): `mg/m³ = ppb × 92.14 / 24050`.
- **VOC default limit:** `voc_max` is lowered from 3.0 to 0.3 mg/m³. Existing installations keep the value they have in their options.

## WebSocket API

- The room payload now includes the `*_sensors_missing` counters, `voc`, `formaldehyde`, and their sensor counts.

## Devices

- Room areas are set after device creation, because `async_get_or_create()` no longer accepts `area_id`.
- The room-to-hub link uses `via_device_id`, which removes the Home Assistant deprecation warning.

## Other

- PM2.5 sensors use `device_class: pm25`.
- Tests: the version pin in `test_const.py` is updated. The new `test_units.py` covers the conversions.
- Type checking: `hv_texts` is declared on the coordinator, and the entities are typed with `CoordinatorEntity[IndeklimaDataCoordinator]`.

## Not yet verified

- A live check in Home Assistant after deploying the changed files: formaldehyde false alarms gone, VOC values in mg/m³, and the alarm text on the hub status.
