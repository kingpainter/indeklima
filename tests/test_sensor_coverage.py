# VERSION: 3.0.4
"""Coverage tests for sensor.py: platform setup, House Voice verdicts,
plain-language status sentences and the remaining entity value branches."""
from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory

from custom_components.indeklima.const import (
    AIR_QUALITY_GOOD,
    AIR_QUALITY_POOR,
    AIR_QUALITY_UNHEALTHY,
    CIRCULATION_POOR,
    CONF_CO2_SENSORS,
    CONF_HUMIDITY_SENSORS,
    CONF_PM1_0_SENSORS,
    CONF_PM2_5_SENSORS,
    CONF_PM10_0_SENSORS,
    CONF_PRESSURE_SENSORS,
    CONF_TEMPERATURE_SENSORS,
    CONF_VOC_SENSORS,
    DEHUMIDIFIER_NO,
    DOMAIN,
    MOLD_RISK_CRITICAL,
    MOLD_RISK_HIGH,
    MOLD_RISK_LOW,
    SENSOR_TYPES,
    STATUS_CRITICAL,
    STATUS_GOOD,
    STATUS_WARNING,
    TREND_STABLE,
    VENTILATION_NO,
)
from custom_components.indeklima.sensor import (
    HV_ALARM,
    HV_OK,
    HV_UNKNOWN,
    HV_WARN,
    IndeklimaGlobalSensor,
    IndeklimaRoomMetricSensor,
    IndeklimaRoomSensor,
    IndeklimaSpeechSensor,
    _air_status,
    _global_hv,
    _house_issues,
    _house_sentence,
    _hub_air_hv,
    _hv_verdict,
    _limit_status,
    _limited_text,
    _metric_hv,
    _metric_status,
    _mold_status,
    _read_house_voice,
    _room_verdict,
    async_setup_entry,
    load_hv_texts,
    speech_house_answer,
    speech_room_answer,
)


# ── Helpers ───────────────────────────────────────────────────────────────────


def _entry() -> MagicMock:
    entry = MagicMock()
    entry.entry_id = "entry"
    return entry


def _coord(
    rooms: list[dict[str, Any]] | None = None,
    data: dict[str, Any] | None = None,
) -> MagicMock:
    """Coordinator mock with the limits and translated texts the sensors read."""
    coord = MagicMock()
    coord.rooms = rooms if rooms is not None else []
    coord.data = data
    coord.co2_max = 1000.0
    coord.voc_max = 3.0
    coord.formaldehyde_max = 0.15
    coord._get_humidity_max = MagicMock(return_value=60.0)
    coord._calculate_air_quality = MagicMock(return_value=AIR_QUALITY_GOOD)
    coord.hv_texts = load_hv_texts("en")
    return coord


def _room(name: str, *keys: str) -> dict[str, Any]:
    """Room config with one sensor list per given configuration key."""
    return {"name": name, **{key: ["sensor.test"] for key in keys}}


def _global(coord: MagicMock, sensor_type: str, config: dict[str, Any] | None = None) -> IndeklimaGlobalSensor:
    return IndeklimaGlobalSensor(coord, _entry(), sensor_type, config or {})


def _room_status(coord: MagicMock, name: str = "Stue") -> IndeklimaRoomSensor:
    return IndeklimaRoomSensor(coord, _entry(), name, name.lower(), "status")


def _metric(coord: MagicMock, sensor_type: str, name: str = "Stue") -> IndeklimaRoomMetricSensor:
    return IndeklimaRoomMetricSensor(coord, _entry(), name, name.lower(), sensor_type)


def _texts() -> dict[str, str]:
    return load_hv_texts("en")


# ── Platform setup (async_setup_entry) ────────────────────────────────────────


def _hass() -> MagicMock:
    hass = MagicMock()
    hass.config.language = "en"
    # Run the executor job inline so load_hv_texts returns real strings.
    hass.async_add_executor_job = AsyncMock(side_effect=lambda func, *args: func(*args))
    return hass


async def _setup(rooms: list[dict[str, Any]]) -> tuple[MagicMock, list[Any]]:
    entry = _entry()
    coord = _coord(rooms=rooms, data={"rooms": {}})
    entry.runtime_data = coord
    added = MagicMock()
    await async_setup_entry(_hass(), entry, added)
    return coord, added.call_args[0][0]


async def test_setup_creates_full_room_entity_set():
    room = _room(
        "Stue",
        CONF_TEMPERATURE_SENSORS,
        CONF_HUMIDITY_SENSORS,
        CONF_CO2_SENSORS,
        CONF_PRESSURE_SENSORS,
        CONF_PM1_0_SENSORS,
        CONF_PM2_5_SENSORS,
        CONF_PM10_0_SENSORS,
    )
    _, entities = await _setup([room])

    metric_types = {e._sensor_type for e in entities if isinstance(e, IndeklimaRoomMetricSensor)}
    assert metric_types == {
        "temperature",
        "humidity",
        "co2",
        "pressure",
        "pm1_0",
        "pm2_5",
        "pm10_0",
        "air_quality",
        "mold_risk",
        "dehumidifier_recommendation",
    }
    assert sum(isinstance(e, IndeklimaRoomSensor) for e in entities) == 1
    # One house sentence plus one per room
    assert sum(isinstance(e, IndeklimaSpeechSensor) for e in entities) == 2
    assert sum(isinstance(e, IndeklimaGlobalSensor) for e in entities) == len(SENSOR_TYPES)


async def test_setup_minimal_room_gets_only_calculated_sensors():
    _, entities = await _setup([_room("Gang")])

    metric_types = {e._sensor_type for e in entities if isinstance(e, IndeklimaRoomMetricSensor)}
    assert metric_types == {"mold_risk", "dehumidifier_recommendation"}


async def test_setup_stores_house_voice_texts_on_coordinator():
    coord, _ = await _setup([])
    assert coord.hv_texts["answer_house_ok"] == _texts()["answer_house_ok"]


# ── Translation loading ───────────────────────────────────────────────────────


def test_read_house_voice_missing_file_returns_empty():
    assert _read_house_voice("zz-not-a-language") == {}


def test_load_hv_texts_without_language_uses_english():
    assert load_hv_texts(None) == load_hv_texts("en")
    assert load_hv_texts(None)


def test_load_hv_texts_strips_region_tag():
    assert load_hv_texts("da-DK") == load_hv_texts("da")


def test_load_hv_texts_non_alpha_language_falls_back_to_english():
    assert load_hv_texts("12") == load_hv_texts("en")


def test_load_hv_texts_unsupported_language_falls_back_to_english():
    assert load_hv_texts("xx") == load_hv_texts("en")


# ── Verdict building blocks ───────────────────────────────────────────────────


def test_hv_verdict_ok_and_unknown_never_carry_text():
    assert _hv_verdict(HV_OK, "x") == {"hv_status": "ok", "hv_text": ""}
    assert _hv_verdict(HV_UNKNOWN, "x") == {"hv_status": "unknown", "hv_text": ""}
    assert _hv_verdict(HV_WARN, "x") == {"hv_status": "warn", "hv_text": "x"}


def test_limit_status_thresholds():
    assert _limit_status(None, 1000) == HV_UNKNOWN
    assert _limit_status(900, 1000) == HV_OK
    assert _limit_status(1000, 1000) == HV_OK
    assert _limit_status(1200, 1000) == HV_WARN
    assert _limit_status(1500, 1000) == HV_WARN
    assert _limit_status(1600, 1000) == HV_ALARM


def test_mold_status_needs_humidity_reading():
    assert _mold_status({"mold_risk": MOLD_RISK_CRITICAL}) == HV_UNKNOWN
    assert _mold_status({"mold_humidity": 70, "mold_risk": MOLD_RISK_HIGH}) == HV_WARN


def test_mold_status_high_warns_and_critical_alarms():
    assert _mold_status({"humidity": 70, "mold_risk": MOLD_RISK_HIGH}) == HV_WARN
    assert _mold_status({"humidity": 70, "mold_risk": MOLD_RISK_CRITICAL}) == HV_ALARM
    assert _mold_status({"humidity": 70, "mold_risk": MOLD_RISK_LOW}) == HV_OK


def test_air_status_needs_pm_reading():
    assert _air_status({"air_quality": AIR_QUALITY_UNHEALTHY}) == HV_UNKNOWN
    assert _air_status({"pm2_5": 10, "air_quality": AIR_QUALITY_POOR}) == HV_WARN
    assert _air_status({"pm2_5": 60, "air_quality": AIR_QUALITY_UNHEALTHY}) == HV_ALARM


def test_configured_sensor_without_reading_makes_metric_unknown():
    coord = _coord()
    assert _metric_status(coord, "co2", {"co2": 500, "co2_sensors_missing": 1}) == HV_UNKNOWN
    assert _metric_status(coord, "co2", {"co2": 500}) == HV_OK


def test_metric_hv_humidity_warning_names_room():
    coord = _coord()
    result = _metric_hv("Stue", "humidity", {"humidity": 75}, coord, coord.hv_texts)
    assert result["hv_status"] == HV_WARN
    assert "Stue" in result["hv_text"]


def test_room_verdict_worst_metric_first_with_two_causes():
    coord = _coord()
    room = _room("Stue", CONF_CO2_SENSORS, CONF_VOC_SENSORS)
    status, causes = _room_verdict(coord, room, {"co2": 1600, "voc": 4.0}, coord.hv_texts)
    assert status == HV_ALARM
    assert causes == [coord.hv_texts["cause_co2"], coord.hv_texts["cause_voc"]]


def test_room_verdict_unknown_when_a_measurement_is_missing():
    coord = _coord()
    room = _room("Stue", CONF_CO2_SENSORS)
    assert _room_verdict(coord, room, {}, coord.hv_texts) == (HV_UNKNOWN, [])


def test_room_verdict_ok_when_every_measurement_is_ok():
    coord = _coord()
    room = _room("Stue", CONF_CO2_SENSORS)
    assert _room_verdict(coord, room, {"co2": 500}, coord.hv_texts) == (HV_OK, [])


def test_house_issues_worst_room_first_and_missing_rooms_flagged():
    rooms = [
        _room("Stue", CONF_CO2_SENSORS),
        _room("Bad", CONF_CO2_SENSORS),
        _room("Kontor", CONF_CO2_SENSORS),
    ]
    data = {
        "rooms": {
            "Stue": {"status": STATUS_WARNING, "severity": 1.0, "co2": 1200},
            "Bad": {"status": STATUS_CRITICAL, "severity": 5.0, "co2": 1600},
        }
    }
    issues, has_missing = _house_issues(_coord(rooms=rooms, data=data), _texts())
    assert has_missing is True
    assert [room for room, _ in issues] == ["Bad", "Stue"]


def test_house_sentence_names_the_worst_rooms():
    rooms = [_room("Stue", CONF_CO2_SENSORS), _room("Bad", CONF_CO2_SENSORS)]
    data = {
        "status": STATUS_CRITICAL,
        "rooms": {
            "Stue": {"status": STATUS_CRITICAL, "severity": 1.0, "co2": 1600},
            "Bad": {"status": STATUS_CRITICAL, "severity": 5.0, "co2": 1600},
        },
    }
    sentence = _house_sentence(_coord(rooms=rooms, data=data), _texts())
    assert "Bad" in sentence
    assert "Stue" in sentence


# ── Speech sentences ──────────────────────────────────────────────────────────


def test_speech_room_answer_branches():
    texts = _texts()
    assert speech_room_answer("Stue", STATUS_CRITICAL, HV_ALARM, [], texts) == (
        texts["answer_room_critical_plain"].format(room="Stue")
    )
    assert speech_room_answer("Stue", STATUS_CRITICAL, HV_ALARM, ["a"], texts) == (
        texts["answer_room_critical"].format(room="Stue", causes="a")
    )
    assert speech_room_answer("Stue", STATUS_WARNING, HV_WARN, [], texts) == (
        texts["answer_room_warning"].format(room="Stue", causes=texts["cause_generic"])
    )
    assert speech_room_answer("Stue", STATUS_GOOD, HV_UNKNOWN, [], texts) == (
        texts["answer_missing"].format(room="Stue")
    )
    assert speech_room_answer("Stue", STATUS_GOOD, HV_OK, [], texts) == (
        texts["answer_ok"].format(room="Stue")
    )


def test_speech_house_answer_branches():
    texts = _texts()
    assert speech_house_answer(STATUS_GOOD, [], True, texts) == texts["answer_house_missing"]
    assert speech_house_answer(STATUS_GOOD, [], False, texts) == texts["answer_house_ok"]
    assert speech_house_answer(STATUS_CRITICAL, [], False, texts) == (
        texts["answer_house_critical_plain"]
    )
    assert speech_house_answer(STATUS_WARNING, [], False, texts) == (
        texts["answer_house_warning_plain"]
    )


def test_limited_text_shows_two_items_and_counts_the_rest():
    texts = _texts()
    assert _limited_text(["a"], texts) == "a"
    assert _limited_text(["a", "b"], texts) == f"a {texts['and']} b"
    shown = _limited_text(["a", "b", "c"], texts)
    assert shown.startswith(f"a {texts['and']} b")
    assert texts["and_more"].format(count=1) in shown


# ── Speech sensor entity ──────────────────────────────────────────────────────


def test_speech_sensor_house_and_room_sentences_and_ids():
    coord = _coord(
        rooms=[_room("Stue", CONF_CO2_SENSORS)],
        data={"status": STATUS_GOOD, "rooms": {"Stue": {"status": STATUS_GOOD, "co2": 500}}},
    )
    house = IndeklimaSpeechSensor(coord, _entry())
    room = IndeklimaSpeechSensor(coord, _entry(), "Stue", "stue")

    assert house.native_value == coord.hv_texts["answer_house_ok"]
    assert room.native_value == coord.hv_texts["answer_ok"].format(room="Stue")
    assert house._attr_unique_id == "entry_status_text"
    assert room._attr_unique_id == "entry_room_stue_status_text"
    assert room._attr_device_info["identifiers"] == {(DOMAIN, "entry_room_stue")}


def test_speech_sensor_house_without_data_is_ok():
    coord = _coord(data=None)
    assert IndeklimaSpeechSensor(coord, _entry()).native_value == coord.hv_texts["answer_house_ok"]


def test_speech_sensor_room_missing_from_data_is_missing():
    coord = _coord(rooms=[_room("Stue", CONF_CO2_SENSORS)], data={"rooms": {}})
    room = IndeklimaSpeechSensor(coord, _entry(), "Stue", "stue")
    assert room.native_value == coord.hv_texts["answer_missing"].format(room="Stue")


# ── Global sensors ────────────────────────────────────────────────────────────


def test_global_value_and_attributes_are_none_or_empty_without_data():
    coord = _coord(data=None)
    assert _global(coord, "severity").native_value is None
    assert _global(coord, "open_windows").extra_state_attributes == {}


def test_global_simple_values_and_defaults():
    assert _global(_coord(data={"severity": 3}), "severity").native_value == 3
    assert _global(_coord(data={"status": "warning"}), "severity_status").native_value == "warning"
    assert _global(_coord(data={}), "air_circulation").native_value == CIRCULATION_POOR
    assert _global(_coord(data={}), "air_quality").native_value == AIR_QUALITY_GOOD
    assert _global(_coord(data={}), "dehumidifier_recommendation").native_value == DEHUMIDIFIER_NO
    assert _global(_coord(data={}), "ventilation_recommendation").native_value == VENTILATION_NO


def test_global_trend_and_average_values():
    coord = _coord(data={"trends": {"temperature": "rising"}, "averages": {"temperature": 21.5}})
    assert _global(coord, "trend_temperature").native_value == "rising"
    assert _global(coord, "temperature_avg").native_value == 21.5
    assert _global(_coord(data={}), "trend_humidity").native_value == TREND_STABLE


def test_global_trend_sensor_is_diagnostic():
    sensor = _global(_coord(data={}), "trend_temperature")
    assert sensor._attr_entity_category == EntityCategory.DIAGNOSTIC


def test_global_unknown_type_has_no_value_or_attributes():
    sensor = _global(_coord(data={}), "not_a_sensor")
    assert sensor.native_value is None
    assert sensor.extra_state_attributes == {}


def test_global_device_class_and_unit_come_from_config():
    sensor = _global(
        _coord(data={}),
        "temperature_avg",
        {"device_class": "temperature", "unit": "\u00b0C"},
    )
    assert sensor._attr_native_unit_of_measurement == "\u00b0C"
    assert sensor._attr_device_class == SensorDeviceClass.TEMPERATURE


def test_open_windows_attributes_list_rooms_and_internal_doors():
    coord = _coord(data={"open_windows": ["Stue", "Bad"], "open_internal_doors": []})
    sensor = _global(coord, "open_windows")
    assert sensor.native_value == 2
    attrs = sensor.extra_state_attributes
    assert attrs["rum"] == "Stue, Bad"
    assert attrs["count"] == 2
    assert attrs["interne_d\u00f8re_rum"] == "Ingen"
    assert attrs["interne_d\u00f8re_count"] == 0


def test_air_circulation_attributes_count_open_internal_doors():
    coord = _coord(data={"air_circulation": "good", "open_internal_doors": ["Gang", "K\u00f8kken"]})
    sensor = _global(coord, "air_circulation")
    assert sensor.native_value == "good"
    attrs = sensor.extra_state_attributes
    assert attrs["interne_d\u00f8re_\u00e5bne"] == 2
    assert attrs["rum_med_\u00e5bne_d\u00f8re"] == "Gang, K\u00f8kken"


def test_ventilation_attributes_include_outdoor_values_when_known():
    coord = _coord(
        data={
            "ventilation": {
                "status": "open",
                "reason": ["co2", "fugt"],
                "rooms": ["Stue"],
                "outdoor_temp": 5.123,
                "outdoor_humidity": 80.06,
            }
        }
    )
    sensor = _global(coord, "ventilation_recommendation")
    assert sensor.native_value == "open"
    attrs = sensor.extra_state_attributes
    assert attrs["begrundelse"] == "co2, fugt"
    assert attrs["rum"] == "Stue"
    assert attrs["ude_temperatur"] == 5.1
    assert attrs["ude_fugtighed"] == 80.1


def test_ventilation_attributes_without_rooms_or_outdoor_values():
    coord = _coord(data={"ventilation": {"reason": []}})
    attrs = _global(coord, "ventilation_recommendation").extra_state_attributes
    assert attrs["rum"] == "Ingen specifikke"
    assert "ude_temperatur" not in attrs


def test_severity_status_reports_worst_room_as_alarm():
    coord = _coord(
        rooms=[_room("Stue", CONF_CO2_SENSORS)],
        data={
            "status": STATUS_CRITICAL,
            "rooms": {"Stue": {"status": STATUS_CRITICAL, "co2": 1600}},
        },
    )
    sensor = _global(coord, "severity_status")
    assert sensor.native_value == STATUS_CRITICAL
    attrs = sensor.extra_state_attributes
    assert attrs["hv_status"] == HV_ALARM
    assert "Stue" in attrs["hv_text"]


def test_severity_status_ok_when_every_room_is_ok():
    coord = _coord(
        rooms=[_room("Stue", CONF_CO2_SENSORS)],
        data={"status": STATUS_GOOD, "rooms": {"Stue": {"status": STATUS_GOOD, "co2": 500}}},
    )
    assert _global(coord, "severity_status").extra_state_attributes == {
        "hv_status": HV_OK,
        "hv_text": "",
    }


def test_global_hv_unknown_without_rooms_or_room_data():
    assert _global_hv(_coord(rooms=[]), _texts()) == {"hv_status": HV_UNKNOWN, "hv_text": ""}
    coord = _coord(rooms=[_room("Stue", CONF_CO2_SENSORS)], data={"rooms": {}})
    assert _global_hv(coord, _texts()) == {"hv_status": HV_UNKNOWN, "hv_text": ""}


def test_pm_average_drives_house_verdict_when_worse_than_rooms():
    coord = _coord(
        rooms=[_room("Stue", CONF_CO2_SENSORS)],
        data={"rooms": {"Stue": {"co2": 500}}, "averages": {"pm2_5": 60}},
    )
    coord._calculate_air_quality = MagicMock(return_value=AIR_QUALITY_UNHEALTHY)
    result = _global_hv(coord, coord.hv_texts)
    assert result["hv_status"] == HV_ALARM
    assert result["hv_text"] == coord.hv_texts["avg_air"].format(
        level=coord.hv_texts["level_unhealthy"]
    )


def test_air_quality_sensor_reports_worst_pm_room():
    coord = _coord(
        rooms=[_room("Stue", CONF_PM2_5_SENSORS)],
        data={
            "rooms": {"Stue": {"pm2_5": 60, "air_quality": AIR_QUALITY_UNHEALTHY}},
            "averages": {},
        },
    )
    attrs = _global(coord, "air_quality").extra_state_attributes
    assert attrs["hv_status"] == HV_ALARM
    assert "Stue" in attrs["hv_text"]


def test_hub_air_unknown_without_pm_sensors():
    coord = _coord(rooms=[_room("Stue", CONF_CO2_SENSORS)], data={"rooms": {}, "averages": {}})
    assert _hub_air_hv(coord, coord.hv_texts) == {"hv_status": HV_UNKNOWN, "hv_text": ""}


# ── Room status sensor ────────────────────────────────────────────────────────


def test_room_status_value_none_without_data_and_unknown_for_missing_room():
    assert _room_status(_coord(data=None)).native_value is None
    assert _room_status(_coord(data={"rooms": {}})).native_value == "unknown"


def test_room_status_attributes_empty_without_data():
    assert _room_status(_coord(data=None)).extra_state_attributes == {}


def test_room_status_attributes_round_values_and_count_sensors():
    data = {
        "rooms": {
            "Stue": {
                "status": STATUS_GOOD,
                "humidity": 55.56,
                "humidity_sensors_count": 2,
                "temperature": 21.26,
                "temperature_sensors_count": 1,
                "co2": 800.4,
                "voc": 12.6,
                "formaldehyde": 0.1,
                "pressure": 1012.34,
                "outdoor_windows_open": 1,
                "internal_doors_open": 2,
            }
        }
    }
    coord = _coord(rooms=[_room("Stue", CONF_CO2_SENSORS)], data=data)
    attrs = _room_status(coord).extra_state_attributes
    assert attrs["fugtighed"] == 55.6
    assert attrs["fugtighed_sensorer"] == 2
    assert attrs["temperatur"] == 21.3
    assert attrs["temperatur_sensorer"] == 1
    assert attrs["co2"] == 800.0
    assert attrs["voc"] == 13.0
    assert attrs["formaldehyd"] == 0.0
    assert attrs["lufttryk"] == 1012.3
    assert attrs["luftcirkulation_bonus"] is True
    assert attrs["hv_status"] == HV_OK


def test_room_status_no_circulation_bonus_without_open_doors():
    data = {"rooms": {"Stue": {"status": STATUS_GOOD, "internal_doors_open": 0}}}
    attrs = _room_status(_coord(data=data)).extra_state_attributes
    assert "luftcirkulation_bonus" not in attrs
    assert attrs["d\u00f8re_interne_\u00e5bne"] == 0


def test_room_status_attributes_name_room_when_critical():
    data = {"rooms": {"Stue": {"status": STATUS_CRITICAL, "co2": 1600}}}
    coord = _coord(rooms=[_room("Stue", CONF_CO2_SENSORS)], data=data)
    attrs = _room_status(coord).extra_state_attributes
    assert attrs["hv_status"] == HV_ALARM
    assert "Stue" in attrs["hv_text"]


# ── Room metric sensors ───────────────────────────────────────────────────────


def test_metric_native_values_round_by_type():
    data = {
        "rooms": {
            "Stue": {
                "co2": 612.7,
                "pressure": 1012.37,
                "temperature": 21.26,
                "air_quality": AIR_QUALITY_POOR,
            }
        }
    }
    coord = _coord(data=data)
    assert _metric(coord, "co2").native_value == 613.0
    assert _metric(coord, "pressure").native_value == 1012.4
    assert _metric(coord, "temperature").native_value == 21.3
    assert _metric(coord, "air_quality").native_value == AIR_QUALITY_POOR
    assert _metric(coord, "humidity").native_value is None


def test_metric_value_and_attributes_empty_without_data():
    coord = _coord(data=None)
    assert _metric(coord, "co2").native_value is None
    assert _metric(coord, "co2").extra_state_attributes == {}


def test_metric_attributes_count_sensors_and_name_room_on_alarm():
    data = {"rooms": {"Stue": {"co2": 1600, "co2_sensors_count": 2}}}
    coord = _coord(rooms=[_room("Stue", CONF_CO2_SENSORS)], data=data)
    attrs = _metric(coord, "co2").extra_state_attributes
    assert attrs["sensorer_brugt"] == 2
    assert attrs["hv_status"] == HV_ALARM
    assert "Stue" in attrs["hv_text"]


def test_mold_risk_metric_verdict_warns_on_high_risk():
    data = {"rooms": {"Stue": {"humidity": 70, "mold_risk": MOLD_RISK_HIGH}}}
    coord = _coord(rooms=[_room("Stue", CONF_HUMIDITY_SENSORS)], data=data)
    attrs = _metric(coord, "mold_risk").extra_state_attributes
    assert attrs["hv_status"] == HV_WARN
    assert "Stue" in attrs["hv_text"]


def test_air_quality_metric_verdict_names_room_and_level():
    data = {"rooms": {"Stue": {"pm2_5": 30, "air_quality": AIR_QUALITY_POOR}}}
    coord = _coord(rooms=[_room("Stue", CONF_PM2_5_SENSORS)], data=data)
    attrs = _metric(coord, "air_quality").extra_state_attributes
    assert attrs["hv_status"] == HV_WARN
    assert "Stue" in attrs["hv_text"]
