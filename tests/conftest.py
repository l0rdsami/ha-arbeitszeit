"""Shared fixtures: load the custom integration into the test Home Assistant."""

import pytest

# Import the repo's package first, so the test HA instance resolves
# `custom_components` to this repository and not to its own test config dir.
import custom_components  # noqa: F401


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Allow the test HA instance to load custom_components/arbeitszeit."""
    return
