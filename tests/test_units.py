# VERSION: 4.5.12
"""Unit conversion of formaldehyde (µg/m³) and VOC (ppb) sensor readings.

The coordinator stores every chemical measurement in mg/m³, the unit of the
limits. The conversion happens in _get_sensor_values().
"""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from custom_components.indeklima import VOC_PPB_TO_MG_M3, IndeklimaDataCoordinator
from custom_components.indeklima.const import DEFAULT_VOC_MAX


def _coordinator(states: dict[str, tuple[str, str | None]]) -> IndeklimaDataCoordinator:
    """Coordinator whose hass.states returns the given (state, unit) per entity."""
    hass = MagicMock()

    def _get(entity_id: str):
        if entity_id not in states:
            return None
        value, unit = states[entity_id]
        state = MagicMock()
        state.state = value
        state.attributes = {"unit_of_measurement": unit} if unit else {}
        return state

    hass.states.get.side_effect = _get
    coord = IndeklimaDataCoordinator.__new__(IndeklimaDataCoordinator)
    coord.hass = hass
    coord.entry = MagicMock()
    return coord


class TestFormaldehydeUnits:
    def test_microgram_per_cubic_metre_is_divided_by_1000(self):
        coord = _coordinator({"sensor.f": ("150", "µg/m³")})
        assert coord._get_sensor_values(["sensor.f"], metric="formaldehyde") == [pytest.approx(0.15)]

    def test_greek_mu_variant_is_converted_too(self):
        coord = _coordinator({"sensor.f": ("150", "μg/m³")})
        assert coord._get_sensor_values(["sensor.f"], metric="formaldehyde") == [pytest.approx(0.15)]

    def test_milligram_per_cubic_metre_is_left_unchanged(self):
        coord = _coordinator({"sensor.f": ("0.1", "mg/m³")})
        assert coord._get_sensor_values(["sensor.f"], metric="formaldehyde") == [pytest.approx(0.1)]


class TestVocUnits:
    def test_constant_is_toluene_at_20_celsius(self):
        # M = 92.14 g/mol, molar volume 24.05 L/mol at 20 °C
        assert VOC_PPB_TO_MG_M3 == pytest.approx(92.14 / 24050)

    def test_ppb_is_converted_to_mg_per_cubic_metre(self):
        coord = _coordinator({"sensor.v": ("100", "ppb")})
        assert coord._get_sensor_values(["sensor.v"], metric="voc") == [pytest.approx(100 * VOC_PPB_TO_MG_M3)]

    def test_milligram_per_cubic_metre_is_left_unchanged(self):
        coord = _coordinator({"sensor.v": ("0.2", "mg/m³")})
        assert coord._get_sensor_values(["sensor.v"], metric="voc") == [pytest.approx(0.2)]

    def test_default_limit_is_0_3_mg_per_cubic_metre(self):
        assert DEFAULT_VOC_MAX == 0.3


class TestConversionIsolatedToMetric:
    def test_ppb_on_co2_sensor_is_not_converted(self):
        coord = _coordinator({"sensor.c": ("600", "ppb")})
        assert coord._get_sensor_values(["sensor.c"], metric="co2") == [600.0]

    def test_ug_m3_on_voc_sensor_is_not_converted(self):
        coord = _coordinator({"sensor.v": ("150", "µg/m³")})
        assert coord._get_sensor_values(["sensor.v"], metric="voc") == [150.0]

    def test_unavailable_sensor_yields_no_value(self):
        coord = _coordinator({"sensor.v": ("unavailable", "ppb")})
        assert coord._get_sensor_values(["sensor.v"], metric="voc") == []
