# Home Assistant Compliance — Indeklima

**Version:** 2.19.1  
**Quality Scale:** Gold (declared in manifest.json); every rule in quality_scale.yaml is done or exempt  
**Last Updated:** 2026-12-01

---

## Integration Quality Scale — Bronze, Silver and Gold

`quality_scale.yaml` is the source of truth. Gold: 17 of 21 rules done, 4 exempt, 0 todo. Bronze: all done. Silver: all done (test-coverage 97 % with pytest --cov). Platinum rules in the file: strict-typing done (mypy --strict is clean), 2 exempt.

Based on: https://developers.home-assistant.io/docs/integration_quality_scale_index/

### Bronze ✅
- ✅ Config flow — komplet UI-baseret opsætning, ingen YAML
- ✅ Async — alle funktioner er async, ingen blokerende kald
- ✅ Entity naming — `has_entity_name = True` gennemgående
- ✅ Device info — alle entiteter har `DeviceInfo`
- ✅ Unique IDs — alle entiteter har `unique_id`
- ✅ Documentation — README.md, CHANGELOG.md, TROUBLESHOOTING.md
- ✅ Code style — type hints, docstrings, engelske konstanter

### Silver (all done)
- ✅ Device registry — Hub + rum-enheder, `via_device` linking
- ✅ Entity categorization — `SensorDeviceClass` per sensor, `EntityCategory.DIAGNOSTIC` for trend sensors
- ✅ Options flow — grænseværdier, rum, weather entity
- ✅ Translations — `strings.json` (EN) + `translations/da.json` (DA)
- ✅ Error handling — `UpdateFailed`, try/catch, logging
- ✅ Coordinator pattern — `DataUpdateCoordinator`, 30s interval
- ✅ Quality scale declared in `manifest.json` (gold)

### Gold (all rules done or exempt)
- ✅ Diagnostics — `diagnostics.py`
- ✅ System health — `system_health.py`
- ✅ Repair flow — `repairs.py` for sensor/coordinator-fejl
- ⚠️ Setup failure handling — a failed first refresh is logged and setup continues; `ConfigEntryNotReady` is not raised
- ✅ `entry.runtime_data` — moderne HA-mønster
- ✅ Unit tests — testsuite i `tests/`

---

## 📋 Entity Guidelines

```python
_attr_has_entity_name = True
_attr_name = "Status"
# → sensor.indeklima_hub_status, sensor.indeklima_stue_humidity
```

---

## 🗃️ Device Registry

```
Indeklima Hub
├── Severity Score, Status, Status text
├── Average: Humidity / Temperature / CO2 / Pressure
├── Open Windows, Air Circulation
├── Trends: Humidity / CO2 / Severity
├── Ventilation Recommendation
└── Mold Risk Average

Indeklima <Rum>  (via Hub)
├── Status, Status text, Temperature, Humidity, CO2, Pressure
└── Mold Risk
```

---

## 🔄 Data Flow

```
Physical Sensors → HA States
    → IndeklimaDataCoordinator._async_do_update()
        ├── _get_sensor_values()       [raises repair issues if unavailable]
        ├── _calculate_severity()
        ├── _calculate_mold_risk()
        ├── _calculate_trend()
        ├── _calculate_air_circulation()
        ├── _calculate_ventilation_recommendation()
        └── _calculate_dehumidifier_recommendation()
    → coordinator.data
    → CoordinatorEntity sensors update
    → House Voice briefing (background task, see house_voice.py)
    → WebSocket API (get_climate_data / get_room_data)
    → Sidebar Panel (2 tabs) + Lovelace Cards
```

---

## 🏗️ Moderne HA-mønstre

### `entry.runtime_data`
```python
entry.runtime_data = coordinator      # __init__.py
coordinator = entry.runtime_data      # sensor.py
```

### `ConfigEntryNotReady` (not used)

Setup does not raise this. A failed first refresh is logged and setup continues, and the sensors are picked up on the next poll.
```python
try:
    await coordinator.async_config_entry_first_refresh()
except Exception as err:
    raise ConfigEntryNotReady(...) from err
```

### `UpdateFailed`
```python
async def _async_update_data(self):
    try:
        result = await self._async_do_update()
        clear_coordinator_failed_issue(...)
        return result
    except Exception as err:
        raise_coordinator_failed_issue(...)
        raise UpdateFailed(...) from err
```

### Repair flow
```python
async def async_create_fix_flow(hass, issue_id, data) -> RepairsFlow:
    if issue_id.startswith(ISSUE_SENSOR_UNAVAILABLE):
        return SensorUnavailableRepairFlow()
    if issue_id.startswith(ISSUE_COORDINATOR_FAILED):
        return CoordinatorFailedRepairFlow()
```

---

## 🌍 Oversættelser

- `strings.json` — Engelsk (primær)
- `translations/da.json` — Dansk
- Al kode bruger engelske konstanter; oversættelser kun i JSON

---

## 🧪 Tests

```
tests/
├── conftest.py          # Fixtures og helpers
├── test_const.py        # version, konstanter, normalize_room_id
├── test_init.py         # coordinator: season, severity, status, trends, circulation
├── test_repairs.py      # issue raising/clearing, fix flow factory
├── test_websocket.py    # WS handlers, room sorting, mold_risk, dehumidifier
├── test_diagnostics.py  # config entry + device diagnostics
├── test_system_health.py
├── test_config_flow.py  # config and options flow, reconfigure
├── test_devices.py      # device cleanup
├── test_entity_category.py
├── test_house_voice.py  # packets, validation, decisions
├── test_speech.py       # status sentences (partial list)
├── test_coordinator.py  # _process_room, dehumidifier control, LED alarm
├── test_coordinator_coverage.py  # sensor conversion, trends, PM filter, timers, constructor
├── test_diagnostics_windows.py   # window/door sensors in diagnostics
├── test_house_voice_response.py  # push result counting
├── test_house_voice_send.py      # send path: contract check, dry run, service, errors
└── test_house_voice_signals.py   # build_signals: critical rooms and house
```

```bash
pytest --cov=custom_components/indeklima --cov-report=term-missing
```

---

## 📦 Manifest

```json
{
  "domain": "indeklima",
  "name": "Indeklima",
  "version": "2.19.1",
  "config_flow": true,
  "integration_type": "hub",
  "iot_class": "local_polling",
  "quality_scale": "gold",
  "codeowners": ["@kingpainter"]
}
```

---

## 📈 Alvorligheds-scoring

| Metrik | Max point |
|---|---|
| Fugtighed | 30 |
| CO₂ | 30 |
| VOC | 20 |
| Formaldehyd | 20 |
| Lufttryk | 0 — informativt |
| Skimmelrisiko | 0 — informativt |
| Luftcirkulations-bonus | −5% |

| Score | Status |
|---|---|
| 0–29 | ✅ God |
| 30–59 | ⚠️ Advarsel |
| 60–100 | 🔴 Kritisk |

---

## 📚 Referencer

- [Integration Quality Scale](https://developers.home-assistant.io/docs/integration_quality_scale_index/)
- [Entity Guidelines](https://developers.home-assistant.io/docs/core/entity/)
- [Repairs](https://developers.home-assistant.io/docs/repairs/)
- [Diagnostics](https://developers.home-assistant.io/docs/diagnostics/)
- [Data Coordinator](https://developers.home-assistant.io/docs/integration_fetching_data/)
