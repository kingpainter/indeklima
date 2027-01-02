# VERSION: 4.5.10
"""Repair issues are refreshed every update cycle but logged only once per outage."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from custom_components.indeklima import repairs


@pytest.fixture(autouse=True)
def _reset_logged_issues():
    repairs._logged_issues.clear()
    yield
    repairs._logged_issues.clear()


def _severity():
    return MagicMock(WARNING="warning", ERROR="error")


def _warnings(caplog, text: str) -> int:
    return sum(text in record.getMessage() for record in caplog.records)


def test_sensor_issue_is_created_every_cycle_but_logged_once(caplog):
    create = MagicMock()
    with patch.object(repairs, "_get_create_issue", return_value=create), \
         patch.object(repairs, "_get_issue_severity", return_value=_severity()), \
         caplog.at_level("WARNING"):
        for _ in range(3):
            repairs.raise_sensor_unavailable_issue(MagicMock(), "e1", "Stue", "sensor.x")
    assert create.call_count == 3
    assert _warnings(caplog, "sensor unavailable") == 1


def test_sensor_issue_is_logged_again_after_recovery(caplog):
    create, delete = MagicMock(), MagicMock()
    with patch.object(repairs, "_get_create_issue", return_value=create), \
         patch.object(repairs, "_get_delete_issue", return_value=delete), \
         patch.object(repairs, "_get_issue_severity", return_value=_severity()), \
         caplog.at_level("WARNING"):
        repairs.raise_sensor_unavailable_issue(MagicMock(), "e1", "Stue", "sensor.x")
        repairs.clear_sensor_unavailable_issue(MagicMock(), "e1", "sensor.x")
        repairs.raise_sensor_unavailable_issue(MagicMock(), "e1", "Stue", "sensor.x")
    assert _warnings(caplog, "sensor unavailable") == 2


def test_coordinator_failure_is_logged_once_per_outage(caplog):
    create = MagicMock()
    with patch.object(repairs, "_get_create_issue", return_value=create), \
         patch.object(repairs, "_get_issue_severity", return_value=_severity()), \
         caplog.at_level("ERROR"):
        for _ in range(3):
            repairs.raise_coordinator_failed_issue(MagicMock(), "e1", "boom")
    assert create.call_count == 3
    assert _warnings(caplog, "coordinator update failed") == 1


def test_coordinator_failure_is_logged_again_after_success(caplog):
    delete = MagicMock()
    with patch.object(repairs, "_get_create_issue", return_value=MagicMock()), \
         patch.object(repairs, "_get_delete_issue", return_value=delete), \
         patch.object(repairs, "_get_issue_severity", return_value=_severity()), \
         caplog.at_level("ERROR"):
        repairs.raise_coordinator_failed_issue(MagicMock(), "e1", "boom")
        repairs.clear_coordinator_failed_issue(MagicMock(), "e1")
        repairs.raise_coordinator_failed_issue(MagicMock(), "e1", "boom")
    assert _warnings(caplog, "coordinator update failed") == 2
