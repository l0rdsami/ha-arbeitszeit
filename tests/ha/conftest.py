"""No test talks to the real holiday API: it answers 503 unless a test serves data."""

import asyncio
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


@pytest.fixture
def hass_config_dir(hass_tmp_config_dir: str) -> str:
    """A private config folder per test: blueprint copies must not race."""
    return hass_tmp_config_dir


SEND_TASKS = "arbeitszeit send"


@pytest.fixture(autouse=True)
def wait_for_the_notify_sends(hass):
    """The notify sends are background tasks: `async_block_till_done` waits for them.

    (Not for all background tasks: those of Home Assistant itself may never end.)
    A test that must not wait, because its script is blocked on purpose, passes
    `sends=False`.
    """
    original = hass.async_block_till_done

    async def block(wait_background_tasks: bool = False, *, sends: bool = True):
        await original(wait_background_tasks=wait_background_tasks)
        while sends:
            pending = [
                t
                for t in asyncio.all_tasks()
                if not t.done() and t.get_name().startswith(SEND_TASKS)
            ]
            if not pending:
                return
            await asyncio.wait(pending)
            await original(wait_background_tasks=wait_background_tasks)

    hass.async_block_till_done = block
