# Indeklima v2.19.0 — House Voice briefings and status sentences

**Type:** Feature Release — House Voice briefings and status sentences
**Date:** 2026-12-01

## Status sentences (voice assistants)

- `sensor.indeklima_hub_status_text`: one sentence for the house, e.g. "The indoor climate in the house is good." When there are problems, the sentence names up to two causes, then "and N more".
- `sensor.indeklima_<room>_status_text`: one sentence per room, e.g. "Everything is ok in Living room." Covers good, warning and critical, and a room without data ("There is missing data for ...").
- The sentences use the same translated phrases as the House Voice texts, so a spoken status and an answered status match.
- The sentences follow the Home Assistant language. Danish is used when the language is `da`, English otherwise.
- The rules are the same as in the room status: `warning` is included when Indeklima has it.

## House Voice briefings (contract v2)

- Packets follow section 4 of the contract: `version` 1, `source` "indeklima", `lang`, and `items` with `status` and `text`.
- A packet is validated before it is sent. Length over 200 characters, markup, placeholders, raw entity IDs, emojis, more than one sentence per item, and an `ok`-only packet are rejected and logged. Nothing is sent.
- Each situation is spoken once. A critical room is spoken once per critical episode. A change in the house's causes is spoken once, after the cooldown.
- The cooldown is 2 hours (`HV_COOLDOWN_SECONDS`) between packets for the same room or the house. A rise in house status skips it.
- Rule B: when the house speaks, critical rooms not yet spoken are part of the house packet and are not spoken separately.
- No `ok` items in v1, and no repeat of an unchanged situation.
- Sensor faults are not spoken. A room without data is only reported when someone asks.
- Results are counted per type: `spoken`, `dropped_quiet_hours`, `dropped_nobody_home`, `rejected`. Dropped packets are logged and not retried.
- A `rejected` result is logged as a warning with the field from the error.
- If `house_voice.push_briefing` is not registered, the integration logs it once and keeps running.
- The push runs in the background, so a slow House Voice does not delay the sensor update.

## Entity names, icons and documentation

- Entity names come from translations (`translation_key`). English names are in `strings.json` and `translations/en.json`. Entity IDs do not change.
- The Danish entity names are removed from `translations/da.json`, so Danish Home Assistant shows English entity names.
- Icons are in `icons.json`. The room status icon follows the room's state. The icons in `sensor.py` are removed.
- README: supported devices and data, update interval, known limitations, usage example, troubleshooting and how to remove the integration.
- `quality_scale.yaml` tracks the Home Assistant quality scale rules. Gold: 17 of 21 rules done, 4 exempt.
- Version headers in `panel.py`, `websocket.py` and `config_flow.py` are set to 2.19.0.

## Dry run

- `HV_DRY_RUN = True` in `house_voice.py` is the default. Packets are logged at INFO level and nothing is sent.
- Set it to `False` only after a live test in Home Assistant.

## Diagnostics

- New `house_voice` section: `dry_run`, the count of each result, `last_result`, `last_error` and `last_pushed_at`.

## Devices and config flow

- **Device cleanup:** when a room is removed, its device is deleted on setup. Users can also delete a device of a removed room from the UI. The hub device and devices of configured rooms cannot be deleted.
- **Reconfigure:** the integration name can be changed from the UI. Rooms and thresholds stay in the options flow.
- **Logging:** a repair issue for an unavailable sensor or a failed update is logged once per outage, not every 30 seconds. The issue itself is still refreshed each cycle.
- **Manifest:** `quality_scale` is removed from `manifest.json` until Gold is complete.
- **Trend sensors** are diagnostic entities (`EntityCategory.DIAGNOSTIC`). Entity IDs are unchanged.
- Documentation: `TROUBLESHOOTING.md` updated to 2.19.0, with sections for House Voice, device removal and reconfigure. README has supported entities and use cases.
- Tests: `tests/test_devices.py`, `tests/test_config_flow.py` (reconfigure) and `tests/test_entity_category.py`.

## Code and tests

- New module: `house_voice.py`.
- Shared helper: `_house_issues` in `sensor.py`, used by the house sentence and the House Voice packet.
- Tests: `tests/test_speech.py` (sentences and translation keys), `tests/test_house_voice.py` (packets, validation, decisions and sending with a fake Home Assistant), `tests/test_diagnostics.py` (the new section).
- Version pin in `test_const.py` is updated.

## Not yet verified

- The response shape of `house_voice.push_briefing`. The code expects `{"result": ...}`. A different shape is logged as unexpected.
- A live test in Home Assistant with `HV_DRY_RUN = False`.
- Whether the new text sensors read well in Alexa or Google via Assist.
