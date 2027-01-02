# VERSION: 4.5.12
"""Tests for entity_category on Indeklima sensors (quality scale rule entity-category).

Trend sensors are diagnostic. Every other sensor is a primary entity and has no category.
"""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from homeassistant.const import EntityCategory

from custom_components.indeklima.const import SENSOR_TYPES
from custom_components.indeklima.sensor import IndeklimaGlobalSensor


def _global_sensor(sensor_type: str) -> IndeklimaGlobalSensor:
    entry = SimpleNamespace(entry_id="entry1")
    return IndeklimaGlobalSensor(MagicMock(), entry, sensor_type, SENSOR_TYPES[sensor_type])


@pytest.mark.parametrize("sensor_type", ["trend_humidity", "trend_co2", "trend_severity"])
def test_trend_sensors_are_diagnostic(sensor_type):
    assert _global_sensor(sensor_type)._attr_entity_category == EntityCategory.DIAGNOSTIC


@pytest.mark.parametrize("sensor_type", ["severity", "severity_status", "humidity_avg", "air_quality"])
def test_primary_sensors_have_no_category(sensor_type):
    assert getattr(_global_sensor(sensor_type), "_attr_entity_category", None) is None
