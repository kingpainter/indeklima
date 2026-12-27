# VERSION: 2.22.4
"""House Voice: what the integration does after each push result (contract section 5.2)."""
from __future__ import annotations

from datetime import datetime, timedelta

from custom_components.indeklima.house_voice import HV_COOLDOWN_SECONDS, interpret_response

COOLDOWN = timedelta(seconds=HV_COOLDOWN_SECONDS)
NOON = datetime(2026, 12, 1, 12, 0, 0)
EARLY = datetime(2026, 12, 1, 6, 0, 0)


def test_spoken_counts_as_spoken_and_waits_for_nothing():
    outcome = interpret_response({"result": "spoken"}, NOON)
    assert outcome is not None
    assert outcome.counts_as_spoken is True
    assert outcome.wait_until is None


def test_dry_run_waits_one_cooldown():
    outcome = interpret_response({"result": "dry_run", "text": "x"}, NOON)
    assert outcome is not None
    assert outcome.counts_as_spoken is False
    assert outcome.wait_until == NOON + COOLDOWN


def test_dropped_quiet_hours_waits_until_quiet_hours_end_when_that_is_later():
    response = {"result": "dropped_quiet_hours", "rules": {"quiet_hours": {"start": "22:00", "end": "07:00"}}}
    outcome = interpret_response(response, NOON)
    assert outcome is not None
    assert outcome.counts_as_spoken is False
    assert outcome.wait_until == datetime(2026, 12, 2, 7, 0, 0)


def test_dropped_quiet_hours_waits_one_cooldown_when_it_ends_sooner():
    response = {"result": "dropped_quiet_hours", "rules": {"quiet_hours": {"start": "22:00", "end": "07:00"}}}
    outcome = interpret_response(response, EARLY)
    assert outcome is not None
    assert outcome.wait_until == EARLY + COOLDOWN


def test_dropped_quiet_hours_without_readable_rules_waits_one_cooldown():
    outcome = interpret_response({"result": "dropped_quiet_hours", "rules": {"quiet_hours": {"end": "25:00"}}}, NOON)
    assert outcome is not None
    assert outcome.counts_as_spoken is False
    assert outcome.wait_until == NOON + COOLDOWN


def test_dropped_nobody_home_waits_one_cooldown():
    outcome = interpret_response({"result": "dropped_nobody_home"}, NOON)
    assert outcome is not None
    assert outcome.counts_as_spoken is False
    assert outcome.wait_until == NOON + COOLDOWN


def test_rejected_not_registered_is_retried_in_the_next_cycle():
    outcome = interpret_response({"result": "rejected", "error": "not_registered"}, NOON)
    assert outcome is not None
    assert outcome.counts_as_spoken is False
    assert outcome.wait_until is None


def test_rejected_unknown_speaker_waits_one_cooldown():
    outcome = interpret_response({"result": "rejected", "error": "unknown_speaker", "speakers": ["x"]}, NOON)
    assert outcome is not None
    assert outcome.counts_as_spoken is False
    assert outcome.wait_until == NOON + COOLDOWN


def test_rejected_no_speakers_waits_one_cooldown():
    outcome = interpret_response({"result": "rejected", "error": "no_speakers"}, NOON)
    assert outcome is not None
    assert outcome.counts_as_spoken is False
    assert outcome.wait_until == NOON + COOLDOWN


def test_rejected_field_error_waits_one_cooldown():
    outcome = interpret_response({"result": "rejected", "error": "items[0].text"}, NOON)
    assert outcome is not None
    assert outcome.counts_as_spoken is False
    assert outcome.wait_until == NOON + COOLDOWN


def test_unknown_result_and_non_dict_are_not_interpreted():
    assert interpret_response({"result": "maybe"}, NOON) is None
    assert interpret_response(None, NOON) is None
