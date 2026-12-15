"""Exercise the T90 clean_V2 patch against deebot-client 18.9.0."""

import importlib.util
import sys
from pathlib import Path

import pytest
from deebot_client.commands.json.clean import CleanAreaV2
from deebot_client.models import CleanAction, CleanMode

ROOT = Path(__file__).resolve().parents[1]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


patch = load_module(
    "ecovacs_t90_patch", ROOT / "custom_components/ecovacs/t90_patch.py"
)
CleanRoomsV2 = patch.CleanRoomsV2
CleanV2StopAndReturn = patch.CleanV2StopAndReturn
apply_t90_clean_v2_patch = patch.apply_t90_clean_v2_patch


@pytest.mark.asyncio
async def test_nv8fz5_uses_clean_v2():
    apply_t90_clean_v2_patch()
    from deebot_client.api_client import get_static_device_info

    info = await get_static_device_info("nv8fz5")
    assert info is not None
    action = info.capabilities.clean.action
    assert action.command is CleanV2StopAndReturn
    assert action.command(CleanAction.START)._args == {
        "act": "start",
        "content": {"type": "auto"},
    }
    assert action.command(CleanAction.STOP)._args == {"act": "stop_and_return"}
    rooms = action.area(CleanMode.SPOT_AREA, [7, 6], 1)
    assert isinstance(rooms, CleanRoomsV2)
    assert rooms._args == {
        "act": "start",
        "content": {"type": "freeClean", "value": "1,7;1,6"},
    }
    custom = action.area(CleanMode.CUSTOM_AREA, [1.0, 2.0, 3.0, 4.0], 1)
    assert isinstance(custom, CleanAreaV2)


@pytest.mark.asyncio
async def test_non_t90_class_unchanged():
    apply_t90_clean_v2_patch()
    from deebot_client.api_client import get_static_device_info

    info = await get_static_device_info("mh5ssi")
    assert info is not None
    assert info.capabilities.clean.action.command is not CleanV2StopAndReturn
