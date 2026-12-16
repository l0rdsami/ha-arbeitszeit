import asyncio
import re
from pathlib import Path

import pytest

from ._helpers import HOLIDAY_URL


@pytest.fixture(autouse=True)
def holiday_api(aioclient_mock):
    aioclient_mock.get(re.compile(re.escape(HOLIDAY_URL) + ".*"), status=503)
    return aioclient_mock


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    return


@pytest.fixture
def hass_config_dir(hass_tmp_config_dir: str) -> str:
    return hass_tmp_config_dir


SEND_TASKS = "arbeitszeit send"


@pytest.fixture(autouse=True)
def wait_for_the_notify_sends(hass):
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


@pytest.fixture(autouse=True)
def media(hass, tmp_path) -> Path:
    folder = tmp_path / "local-media"
    folder.mkdir()
    hass.config.media_dirs = {"local": str(folder)}
    return folder
