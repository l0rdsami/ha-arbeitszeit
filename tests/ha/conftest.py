"""No test talks to the real holiday API: it answers 503 unless a test serves data."""

import re

import pytest

from ._helpers import HOLIDAY_URL


@pytest.fixture(autouse=True)
def holiday_api(aioclient_mock):
    """The HTTP boundary of the holiday fetch; see `serve_holidays`."""
    aioclient_mock.get(re.compile(re.escape(HOLIDAY_URL) + ".*"), status=503)
    return aioclient_mock


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Allow the test HA instance to load custom_components/arbeitszeit."""
    return
