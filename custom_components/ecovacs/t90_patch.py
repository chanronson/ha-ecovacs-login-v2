"""Clean_V2 patch for the T90 ``twunby`` device family.

Adapted from DeebotUniverse/client.py PR #1860 (GPL-3.0-or-later).
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Any

import deebot_client.api_client as api_client_module
from deebot_client.capabilities import CapabilityCleanAction
from deebot_client.commands.json.clean import Clean, CleanAreaV2, CleanV2
from deebot_client.models import CleanAction, CleanMode

if TYPE_CHECKING:
    from deebot_client.authentication import Authenticator
    from deebot_client.event_bus import EventBus
    from deebot_client.message import HandlingResult
    from deebot_client.models import ApiDeviceInfo, StaticDeviceInfo


class CleanV2StopAndReturn(CleanV2):
    """Clean_V2 command that stops and returns to the dock."""

    def _get_args(self, action: CleanAction) -> dict[str, Any]:
        if action == CleanAction.STOP:
            return {"act": "stop_and_return"}
        return super()._get_args(action)


class CleanRoomsV2(CleanV2):
    """Clean_V2 command for a list of rooms."""

    def __init__(self, rooms: list[int | float], cleanings: int = 1) -> None:
        self._additional_content = {
            "type": CleanMode.FREE_CLEAN.value,
            "value": ";".join(f"{cleanings},{room}" for room in rooms),
        }
        super().__init__(CleanAction.START)

    async def _execute(
        self,
        authenticator: Authenticator,
        device_info: ApiDeviceInfo,
        event_bus: EventBus,
    ) -> tuple[HandlingResult, dict[str, Any]]:
        """Execute command, bypassing Clean resume-rewriting."""
        return await super(Clean, self)._execute(authenticator, device_info, event_bus)

    def _get_args(self, action: CleanAction) -> dict[str, Any]:
        args = super()._get_args(action)
        if action == CleanAction.START:
            args["content"].update(self._additional_content)
        return args


def _clean_area(
    mode: CleanMode, area: list[int | float], cleanings: int = 1
) -> CleanAreaV2 | CleanRoomsV2:
    """Create the area-clean command for the given mode."""
    if mode == CleanMode.SPOT_AREA:
        return CleanRoomsV2(area, cleanings)
    return CleanAreaV2(mode, area, cleanings)


T90_CLEAN_V2_CLASSES = frozenset(
    {"twunby", "k2iwaq", "7fpaed", "cgkjbx", "wtucka", "nv8fz5"}
)

_PATCHED = False


def apply_t90_clean_v2_patch() -> None:
    """Wrap ``get_static_device_info`` for the T90 family. Idempotent."""
    global _PATCHED
    if _PATCHED or getattr(
        api_client_module.get_static_device_info, "_is_t90_clean_v2_patch", False
    ):
        _PATCHED = True
        return

    original = api_client_module.get_static_device_info

    async def _wrapped(class_: str) -> StaticDeviceInfo | None:
        info = await original(class_)
        if info is None or class_ not in T90_CLEAN_V2_CLASSES:
            return info
        clean = info.capabilities.clean
        if clean.action.command is not Clean:
            return info
        new_action = CapabilityCleanAction(
            command=CleanV2StopAndReturn, area=_clean_area
        )
        new_clean = replace(clean, action=new_action)
        return replace(
            info, capabilities=replace(info.capabilities, clean=new_clean)
        )

    _wrapped._is_t90_clean_v2_patch = True  # type: ignore[attr-defined]
    api_client_module.get_static_device_info = _wrapped
    _PATCHED = True
