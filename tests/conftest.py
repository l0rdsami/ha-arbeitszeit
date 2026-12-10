"""Shared setup. The Home Assistant fixtures live in `tests/ha/conftest.py`.

`tests/core` is the pure tier (no Home Assistant, no event loop of its own): run it
without the Home Assistant pytest plugin:
`pytest tests/core tests/scripts -p no:homeassistant`.
"""

from pathlib import Path

import pytest

# Import the repo's package first, so the test HA instance resolves
# `custom_components` to this repository and not to its own test config dir.
import custom_components  # noqa: F401

HA_TIER = Path(__file__).parent / "ha"


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Everything under tests/ha is an integration test: `-m ha` / `-m "not ha"`."""
    for item in items:
        if HA_TIER in Path(item.path).parents:
            item.add_marker(pytest.mark.ha)
