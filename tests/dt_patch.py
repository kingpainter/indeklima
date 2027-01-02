# VERSION: 4.5.12
"""Patch the time source of every coordinator layer that reads it.

The layers that need the current time import dt_util themselves, so a test
that freezes time has to patch each of them with the same mock.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from unittest.mock import MagicMock, patch

DT_TARGETS = (
    "custom_components.indeklima.base.dt_util",
    "custom_components.indeklima.calculations.dt_util",
    "custom_components.indeklima.update.dt_util",
)


@contextmanager
def patch_dt() -> Iterator[MagicMock]:
    """Replace dt_util in every layer with one mock and yield it."""
    mock = MagicMock()
    with ExitStack() as stack:
        for target in DT_TARGETS:
            stack.enter_context(patch(target, mock))
        yield mock
