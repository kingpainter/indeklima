# VERSION: 4.5.13
"""Coverage tests for the HA repairs API compatibility shims in repairs.py.

Setting a module to None in sys.modules makes `from X import Y` raise ImportError,
which simulates an older Home Assistant that lacks the issue registry helper.
"""
from __future__ import annotations

import sys
from unittest.mock import patch

from custom_components.indeklima.repairs import (
    _get_create_issue,
    _get_delete_issue,
    _get_issue_severity,
)

_REGISTRY = "homeassistant.helpers.issue_registry"


def test_create_issue_shim_returns_none_when_registry_is_missing():
    with patch.dict(sys.modules, {_REGISTRY: None}):
        assert _get_create_issue() is None


def test_delete_issue_shim_returns_none_when_registry_is_missing():
    with patch.dict(sys.modules, {_REGISTRY: None}):
        assert _get_delete_issue() is None


def test_severity_shim_returns_none_when_registry_is_missing():
    with patch.dict(sys.modules, {_REGISTRY: None}):
        assert _get_issue_severity() is None
