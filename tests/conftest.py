from importlib import import_module
from pathlib import Path

import pytest

import_module("custom_components")

HA_TIER = Path(__file__).parent / "ha"


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        if HA_TIER in Path(item.path).parents:
            item.add_marker(pytest.mark.ha)
