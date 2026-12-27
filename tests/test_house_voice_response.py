# VERSION: 2.22.2
"""House Voice response handling: how a push result is counted and logged."""
from __future__ import annotations

from datetime import datetime

from custom_components.indeklima.house_voice import HvStatus, _record_result

NOW = datetime(2026, 12, 1, 12, 0, 0)


def test_unexpected_response_sets_error_and_counts_nothing():
    status = HvStatus()
    _record_result(status, None, NOW)
    assert status.results == {}
    assert status.last_result is None
    assert "unexpected response" in status.last_error


def test_response_with_unknown_result_is_unexpected():
    status = HvStatus()
    _record_result(status, {"result": "maybe"}, NOW)
    assert status.results == {}
    assert "unexpected response" in status.last_error


def test_spoken_is_counted_and_clears_previous_error():
    status = HvStatus(last_error="old problem")
    _record_result(status, {"result": "spoken"}, NOW)
    assert status.results == {"spoken": 1}
    assert status.last_result == "spoken"
    assert status.last_error is None
    assert status.last_pushed_at == NOW


def test_dropped_result_is_counted_without_error():
    status = HvStatus()
    _record_result(status, {"result": "dropped_quiet_hours"}, NOW)
    _record_result(status, {"result": "dropped_quiet_hours"}, NOW)
    assert status.results == {"dropped_quiet_hours": 2}
    assert status.last_error is None


def test_rejected_result_records_house_voice_error():
    status = HvStatus()
    _record_result(status, {"result": "rejected", "error": "text too long"}, NOW)
    assert status.results == {"rejected": 1}
    assert status.last_result == "rejected"
    assert status.last_error == "text too long"
    assert status.last_pushed_at == NOW
