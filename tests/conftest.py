"""Shared fixtures: load the custom integration into the test Home Assistant."""

import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Allow the test HA instance to load custom_components/arbeitszeit."""
    return
