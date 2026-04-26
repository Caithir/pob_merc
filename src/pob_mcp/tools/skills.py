"""Skill / gem tools."""

from __future__ import annotations

from typing import Any

from pob_mcp.tools._base import BridgeToolBase


class SkillTools(BridgeToolBase):
    MCP_TOOLS = (
        "skills_list",
        "skills_set_main",
        "skills_create_group",
        "skills_add_gem",
        "skills_set_gem_level",
        "skills_set_gem_quality",
        "skills_remove_gem",
        "skills_remove_group",
    )

    async def skills_list(self) -> dict[str, Any]:
        """List all socket groups with gems, levels, and quality."""
        return await self._call("get_skills")

    async def skills_set_main(
        self, main_socket_group: int, main_active_skill: int | None = None
    ) -> dict[str, Any]:
        """Choose which socket group / active gem is used for DPS calculations."""
        params: dict[str, Any] = {"mainSocketGroup": main_socket_group}
        if main_active_skill is not None:
            params["mainActiveSkill"] = main_active_skill
        return await self._call("set_main_selection", params)

    async def skills_create_group(
        self,
        label: str | None = None,
        slot: str | None = None,
        enabled: bool = True,
        include_in_full_dps: bool = False,
    ) -> dict[str, Any]:
        """Create a new empty socket group."""
        params: dict[str, Any] = {
            "enabled": enabled,
            "includeInFullDPS": include_in_full_dps,
        }
        if label:
            params["label"] = label
        if slot:
            params["slot"] = slot
        return await self._call("create_socket_group", params)

    async def skills_add_gem(
        self,
        group_index: int,
        gem_name: str,
        level: int = 20,
        quality: int = 0,
        quality_id: str | None = None,
        enabled: bool = True,
    ) -> dict[str, Any]:
        """Add a gem to an existing socket group.

        ``quality_id`` may be Default, Anomalous, Divergent, or Phantasmal.
        """
        params: dict[str, Any] = {
            "groupIndex": group_index,
            "gemName": gem_name,
            "level": level,
            "quality": quality,
            "enabled": enabled,
        }
        if quality_id:
            params["qualityId"] = quality_id
        return await self._call("add_gem", params)

    async def skills_set_gem_level(
        self, group_index: int, gem_index: int, level: int
    ) -> dict[str, Any]:
        return await self._call(
            "set_gem_level",
            {"groupIndex": group_index, "gemIndex": gem_index, "level": level},
        )

    async def skills_set_gem_quality(
        self,
        group_index: int,
        gem_index: int,
        quality: int,
        quality_id: str | None = None,
    ) -> dict[str, Any]:
        """Set gem quality. ``quality_id`` may be Default, Anomalous, Divergent, or Phantasmal."""
        params: dict[str, Any] = {
            "groupIndex": group_index,
            "gemIndex": gem_index,
            "quality": quality,
        }
        if quality_id:
            params["qualityId"] = quality_id
        return await self._call("set_gem_quality", params)

    async def skills_remove_gem(
        self, group_index: int, gem_index: int
    ) -> dict[str, Any]:
        return await self._call(
            "remove_gem", {"groupIndex": group_index, "gemIndex": gem_index}
        )

    async def skills_remove_group(self, group_index: int) -> dict[str, Any]:
        return await self._call("remove_skill", {"groupIndex": group_index})
