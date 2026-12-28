# VERSION: 4.0.0
"""Coverage tests for the per-sensor count attributes on the room status sensor
(co2, voc, formaldehyde and pressure sensors reported next to their values)."""
from __future__ import annotations

from .test_sensor_coverage import _coord, _room, _room_status

from custom_components.indeklima.const import CONF_CO2_SENSORS


def test_room_status_reports_sensor_counts_for_co2_voc_formaldehyde_and_pressure():
    data = {
        "rooms": {
            "Stue": {
                "status": "good",
                "co2": 800.0,
                "co2_sensors_count": 2,
                "voc": 1.0,
                "voc_sensors_count": 1,
                "formaldehyde": 0.05,
                "formaldehyde_sensors_count": 3,
                "pressure": 1012.0,
                "pressure_sensors_count": 4,
            }
        }
    }
    coord = _coord(rooms=[_room("Stue", CONF_CO2_SENSORS)], data=data)

    attrs = _room_status(coord).extra_state_attributes

    assert attrs["co2_sensorer"] == 2
    assert attrs["voc_sensorer"] == 1
    assert attrs["formaldehyd_sensorer"] == 3
    assert attrs["lufttryk_sensorer"] == 4
