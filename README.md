# 🏠 Indeklima

**Multi-room indoor climate monitoring for Home Assistant** — temperature, humidity, CO₂, VOC, formaldehyde and barometric pressure, with mold risk assessment, dehumidifier control, LED alarm feedback, and a polished custom frontend.

![Version](https://img.shields.io/badge/version-4.5.13-blue)
![Quality Scale](https://img.shields.io/badge/quality_scale-in%20progress-yellow)
![HACS](https://img.shields.io/badge/HACS-custom-orange)

---

If your bathroom wall starts sweating and your bedroom feels like a rainforest, Home Assistant will happily tell you the humidity is 78%. What it won't tell you is whether that's *dangerous* or just uncomfortable — or what to actually do about it.

Indeklima does. It reads your existing sensors and turns raw numbers into something you can act on: mold risk warnings, room-by-room severity scores, ventilation recommendations, automatic PM filter control when air quality degrades, and — since v2.6.0 — direct dehumidifier control with LED alarm feedback.

## About the project

Indeklima is a custom Home Assistant integration built to monitor indoor climate across multiple rooms at once, using sensors you already have — no special hardware required. It collects data from your existing sensors (temperature, humidity, CO₂, VOC, formaldehyde, pressure and optional PM2.5/PM10 particulate matter), calculates an overall severity score per room and globally, monitors PM air quality with seasonal thresholds, and gives concrete recommendations for ventilation and dehumidification.

Since version 2.6.0, Indeklima can also **control a physical dehumidifier directly** — turning it on/off via a button or automatically based on humidity and mold risk, with LED feedback and configurable quiet hours. Since version 2.7.0, the dehumidifier LED switches to **red alarm**, regardless of manual/auto mode, whenever the room's overall indoor climate status is critical. Since version 2.8.0, the alarm **blinks** instead of staying solid, holds for a couple of cycles after recovery (to avoid flicker), the threshold can be overridden per room, and a "critical since" timestamp is stored on each room's status sensor. Since version 2.9.0, dehumidifier mode, the "critical since" timestamp, and LED alarm status are all mirrored in the panel and Lovelace cards. Version 2.9.1 fixed a bug where outdoor weather data was silently skipped whenever any window in the house was open. Version 2.9.9 adds VOC and formaldehyde to the `indeklima-tablet-card`'s house-wide averages (both the frontend cell and the websocket payload, which previously silently dropped both fields), and reworks the tablet card's layout to fill the available screen height/width instead of using fixed pixel sizes designed for one specific tablet resolution. A follow-up cleanup within the same v2.9.9 release fixed a set of corrupted icons in the sidebar panel — several icons and a few Danish characters had been overwritten with a placeholder during an earlier edit — and brought the room-detail card's icon markup in line with the other three Lovelace cards. A subsequent backend cleanup removed two dead configuration fields (a fan/ventilator selector and a notification-target selector that were collected per room but never actually used by the coordinator), removed the related unused `set_last_notified()` mechanism, and fixed a room-status icon bug that had silently prevented the critical-alert icon from ever appearing.

## Features

- **Multi-room monitoring** — configure as many rooms as you like, each with its own sensors
- **Severity score (0–100)** per room and globally, based on humidity, CO₂, VOC and formaldehyde
- **Mold risk calculation** (`low` / `moderate` / `high` / `critical`) — uses a dedicated mold sensor if available, otherwise falls back to the room's humidity sensor
- **Dehumidifier recommendation** per room and globally, based on mold risk, humidity trend and ventilation status
- **Built-in dehumidifier control** (v2.6.0+): physical button toggle, automatic on/off, LED feedback (manual/automatic/off/**blinking red alarm when indoor climate is critical**, v2.7.0–2.8.0), auto-off timer, configurable quiet hours (global + per room), **per-room alarm threshold and "critical since" timestamp** (v2.8.0+), with dehumidifier mode, critical-since timestamp, and LED alarm state all mirrored in the UI (v2.9.0+)
- **Ventilation recommendation** based on indoor climate and outdoor weather data
- **Air circulation status** based on open internal doors
- **PM air quality monitoring** (PM2.5 and PM10): seasonal thresholds (summer/winter), severity tracking, and trend analysis
- **Room areas and stable room IDs** (v2.11.0+): each room can be assigned an area in the config and options flow. The area is set on the room device, and renaming a room keeps its entity IDs.
- **Automatic PM filter control** (v2.10.0+): physical switch/relay activation when PM levels exceed thresholds, automatic timer-based deactivation, per-room configuration
- **Trends** (rising/falling/stable) for humidity, CO₂, severity and PM levels over a 30-minute rolling window
- **Window/door detection** distinguishing between outdoor and internal openings
- **Translated UI** — English by default, Danish when Home Assistant is set to Danish (`translations/`)
- **Custom Lovelace panel** with sidebar, room overview, sparklines and interactive cards
- **Briefings to House Voice** (v2.20.0+): when a room becomes critical, or the causes for the house change, Indeklima sends a spoken briefing to House Voice. See [Briefings to House Voice](#briefings-to-house-voice)
- **Working towards the Home Assistant Quality Scale Gold** — diagnostics, repair flow, system health and unit tests. Open items are tracked in `custom_components/indeklima/quality_scale.yaml`

## Use cases

- **Mold prevention:** a bathroom or bedroom with high humidity gets a mold risk level and a dehumidifier recommendation before the walls get damp.
- **Ventilation at the right time:** the ventilation recommendation says when to open windows, and when outdoor air is too cold or too humid to help.
- **Automatic dehumidifier:** a dehumidifier switch or button is started and stopped by the integration, with quiet hours at night.
- **Particle filter:** an air purifier switch turns on when PM2.5 or PM10 is above the seasonal limit.

## Installation

### Via HACS (recommended)

1. Add this repository as a custom repository in HACS (category: Integration)
2. Install "Indeklima" from HACS
3. Restart Home Assistant
4. Go to **Settings → Devices & services → Add integration** and search for "Indeklima"

### Manual installation

1. Copy `custom_components/indeklima` to your `config/custom_components/` folder
2. Restart Home Assistant
3. Add the integration as described above

## Configuration

All configuration is done via the UI — no YAML required.

### Setting up a room

For each room you can select:

- Humidity, temperature, CO₂, VOC, formaldehyde and pressure sensors (multiple sensors of the same type are supported — their average is used)
- A dedicated mold sensor (optional — otherwise falls back to the room's humidity sensor)
- Window/door sensors, marked as outdoor or internal
- A dehumidifier (`switch` or `humidifier` entity)
- A dehumidifier LED (`light` entity) for visual manual/auto/off feedback
- A dehumidifier button (any entity — supports both real button entities and click-count sensors)
- The dehumidifier's auto-off duration (default 45 minutes)
- A quiet-hours override for that specific room
- A speaker for briefings in the room, and a presence sensor (both optional, v2.20.0+)

### Global settings (Settings → Indeklima → Configure)

- **Thresholds**: max humidity summer/winter, max CO₂, VOC (default 0.3 mg/m³) and formaldehyde
- **Weather integration**: optional `weather` entity for ventilation recommendations
- **Quiet hours**: global time window in which dehumidifiers won't turn on automatically (unless mold risk is high/critical)
- **Briefing fallback speaker** (v2.20.0+): the speaker used for briefings when the room that needs attention has no speaker or nobody is in it. See [Briefings to House Voice](#briefings-to-house-voice)

## Entities

Indeklima has no services or actions. Everything is read through sensors, attributes and the panel.

**Hub level** (device `Indeklima Hub`):

- Averages: humidity, temperature, CO₂, VOC, formaldehyde, pressure, PM1.0, PM2.5, PM10.0
- Severity score and status, status text (a sentence for voice assistants)
- Open windows, air circulation, air quality, mold risk, dehumidifier recommendation
- Ventilation recommendation
- Trends for humidity, CO₂ and severity (diagnostic entities)
- House Voice connected (v2.20.1+): on when House Voice has accepted Indeklima's hello, so briefings can be sent
- **Send House Voice test briefing** (v2.22.0+): a button, available only while House Voice is connected. It sends one fixed test briefing to one speaker: the fallback speaker, or the first online speaker

**Per room** (device `Indeklima <room>`):

- Status and status text
- Temperature, humidity, CO₂, pressure, PM1.0, PM2.5, PM10.0 and air quality, when the room has the matching sensors
- Mold risk and dehumidifier recommendation (with a `mode` attribute showing manual/auto/off)

The status sensors have `hv_status` and `hv_text` attributes.

## Dashboard

Indeklima adds a sidebar panel with two tabs — a full-house overview and a per-room detail view, including sparklines and interactive cards. If you prefer to build your own dashboard, standalone Lovelace cards are also available.

## Language

English is the default: `strings.json` is the primary source and `translations/en.json` mirrors it. Danish is provided in `translations/da.json`. Home Assistant's language setting decides which file is used; any language without a translation file falls back to English.

## If something goes wrong

If a sensor drops out or the coordinator fails to update, Indeklima surfaces it as a repair issue in HA's Repairs panel instead of failing silently. Check **Settings → System → Repairs**. For deeper troubleshooting steps, see the guide linked below.

## Supported devices and data

- **Measurements:** any Home Assistant sensor with a numeric state can be used for temperature, humidity, CO₂, VOC, formaldehyde, pressure and PM2.5/PM10. Units are described under [Status levels and units](#status-levels-and-units).
- **Dehumidifier:** a `switch` or `humidifier` entity.
- **Dehumidifier LED:** a `light` entity, used for manual/auto/off and alarm feedback.
- **Dehumidifier button:** any entity that changes state when pressed, such as a `button`, an `event` or a click-count sensor.
- **Windows and doors:** `binary_sensor` entities. Mark each as outdoor or internal. Internal doors between rooms must not be marked as outdoor.

## Update interval

Indeklima reads its sensors every 30 seconds. PM readings are the median of the last 10 readings (about 5 minutes), so a short spike does not change the air quality status. Trends use a 30-minute rolling window.

## Upgrading to 4.0.0

Version 4.0.0 renames entity attributes to English. It is a breaking change: automations, templates and dashboards that read the old names must be updated. No Danish aliases are kept.

| Entity | Old name | New name |
|---|---|---|
| Room status | `fugtighed` | `humidity` |
| Room status | `fugtighed_sensorer` | `humidity_sensors` |
| Room status | `døre_interne_åbne` | `internal_doors_open` |
| Room status | `luftcirkulation_bonus` | `air_circulation_bonus` |
| Room status | `kritisk_siden` | `critical_since` |
| Room metric | `sensorer_brugt` | `sensors_used` |
| Dehumidifier | `tilstand` | `mode` |
| Ventilation recommendation | `begrundelse` | `reason` |
| Room status | `temperatur` | `temperature` |
| Room status | `temperatur_sensorer` | `temperature_sensors` |
| Room status | `co2_sensorer` | `co2_sensors` |
| Room status | `voc_sensorer` | `voc_sensors` |
| Room status | `formaldehyd` | `formaldehyde` |
| Room status | `formaldehyd_sensorer` | `formaldehyde_sensors` |
| Room status | `lufttryk` | `pressure` |
| Room status | `lufttryk_sensorer` | `pressure_sensors` |
| Room status | `vinduer_udendørs_åbne` | `outdoor_windows_open` |
| Ventilation recommendation | `rum` | `rooms` |
| Ventilation recommendation | `ude_temperatur` | `outdoor_temperature` |
| Ventilation recommendation | `ude_fugtighed` | `outdoor_humidity` |
| Open windows | `rum` | `rooms` |
| Open windows | `interne_døre_rum` | `internal_door_rooms` |
| Open windows | `interne_døre_count` | `internal_door_count` |
| Air circulation | `interne_døre_åbne` | `internal_doors_open` |
| Air circulation | `rum_med_åbne_døre` | `rooms_with_open_doors` |

The value `"Ingen"` (and `"Ingen specifikke"`) is now `"none"`.

## Known limitations

- **Mold risk and dehumidifier recommendation are calculated**, from humidity and temperature. There is no physical mold sensor.
- **VOC values in ppb are approximations.** They are converted to mg/m³ with toluene as the reference.
- **Language:** English and Danish are translated. Any other Home Assistant language falls back to English.
- **Dry run is set in House Voice.** Indeklima has no dry run switch of its own. When House Voice's dry run mode is on, briefings are checked but not spoken.
- **Fallback speaker can be cleared** in the House Voice options (from 3.0.0). Clearing the field removes the speaker.

## Usage example

A room with a humidity sensor, a CO₂ sensor and a dehumidifier switch is configured in **Settings → Devices & services → Indeklima → Configure → Manage rooms**. For each room, the status sensor shows `good`, `warning` or `critical`. The status text sensor reads a sentence such as *"Everything is ok in Stue."* or *"Stue has too much humidity. See the panel for details."*

## Troubleshooting

- **Repairs:** check **Settings → System → Repairs** for `sensor_unavailable` and `coordinator_update_failed`.
- **Logs:** check **Settings → System → Logs** for lines from `indeklima`.
- **Diagnostics:** download them from **Settings → Devices & services → Indeklima → ⋮ → Download diagnostics**. They include the sensor availability and the last briefing sent to House Voice.
- More steps are in [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md).

## Removing the integration

1. Go to **Settings → Devices & services → Indeklima**, open the ⋮ menu and select **Delete**. The sidebar panel and the Lovelace card resource are removed with the integration.
2. Optional: remove the repository in HACS, or delete `custom_components/indeklima` if you installed it manually.
3. Restart Home Assistant.

## Documentation

- [`CHANGELOG.md`](CHANGELOG.md) — summary changelog across all versions
- [`CHANGELOG_v{version}.md`](.) — detailed per-version changelog
- [`HA_COMPLIANCE.md`](HA_COMPLIANCE.md) — detailed review of Quality Scale requirements
- [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md) — troubleshooting guide
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — contributing to the project

## Contributing

Bug reports and pull requests are welcome — see [`CONTRIBUTING.md`](CONTRIBUTING.md) for the dev setup, code standards, and fork/clone workflow.

## License

MIT. See [`LICENSE`](LICENSE).


## Briefings to House Voice

Indeklima sends a spoken briefing to House Voice when a room becomes critical, or when the causes for the house change. Each briefing goes to one speaker:

- the speaker in the room with the worst problem, if that room has one and someone is in it
- otherwise the fallback speaker, if one is set

A briefing is sent only when House Voice has accepted Indeklima's hello. The **House Voice connected** sensor on the hub shows this.

House Voice's state (`sensor.house_voice_state`) decides what happens:

- `ready`: briefings are sent.
- `quiet_hours`: nothing is spoken. The next briefing waits until the quiet hours in House Voice's `rules` end. Indeklima sends no mobile push.
- `away`: nothing is spoken. Indeklima records that a mobile push would be recommended. No mobile push is sent yet.

A briefing counts as spoken only when House Voice speaks it. A dry run, a briefing dropped because nobody is home, and a rejected briefing are tried again after a cooldown. The cooldown is 2 hours by default. You can set it between 15 minutes and 12 hours in the House Voice options of the Indeklima integration. A spoken briefing is not repeated until the situation or its speaker changes.

Indeklima sends only alarm and warn items to House Voice. Items with the ok level are never sent.

## Status levels and units

Temperature has no verdict. Humidity, CO₂, mold risk and air quality do (see the table below).

Verdicts are set as attributes (`hv_status`, `hv_text`). `hv_text` is translated by Indeklima: English by default, and Danish when Home Assistant's language is Danish (`translations/da.json`).

**Levels per measurement:** `warn` above the limit, `alarm` above 1.5× the limit (same rule as PM). Limits are the severity thresholds (`co2_max`, `voc_max`, `formaldehyde_max`, and the seasonal humidity max). Mold risk: `high` warns, `critical` alarms. Air quality (PM only): `poor` warns, `unhealthy` alarms.

**Units:** all chemical sensors are compared in mg/m³. Formaldehyde sensors reporting µg/m³ are divided by 1000. VOC sensors reporting ppb are converted with toluene as the reference (M = 92.14 g/mol, 20 °C): mg/m³ = ppb × 92.14 / 24050, about 0.0038 mg/m³ per ppb. The default VOC limit is 0.3 mg/m³, so VOC warns above 0.3 and alarms above 0.45 mg/m³.

Details per version: [`docs/UPGRADE_HISTORY/CHANGELOG_v2_18_0.md`](docs/UPGRADE_HISTORY/CHANGELOG_v2_18_0.md).

| Entity | Verdict covers |
|---|---|
| Room `Status` | The whole room: worst of mold, humidity, CO₂, VOC, formaldehyde and air quality. The text names up to two causes and points to the panel. |
| Room `Mold Risk` | Mold only |
| Room `Air Quality` | PM only |
| Room `Humidity` and `CO2` | That measurement only |
| Hub `Status` (`severity_status`) | Worst room, or the house-wide PM average if that is worse. Names the worst room's causes. |
| Hub `Air Quality` | Worst room's air quality, or the house-wide PM average if that is worse |

`hv_status` is `ok` and `hv_text` is empty when nothing needs attention. `ok` only means that every sensor the room or house has configured is known and ok. Sensors that are not configured are not counted. `unknown` means a configured sensor is missing or unavailable, or there is no usable data, and it is never reported as `ok`.
