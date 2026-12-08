"""Unit tests for manipdf.core.version."""

from __future__ import annotations

import re

from manipdf.core.version import VERSION


def test_version() -> None:
    assert VERSION == "0.2.1"
    assert re.match(r"^\d+\.\d+\.\d+$", VERSION) is not None
