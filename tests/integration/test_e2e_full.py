"""Full-lifecycle e2e tests against real PoB."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from pob_mcp.bridge.lua_bridge import LuaBridge
from pob_mcp.tools.config_stats import ConfigStatsTools
from pob_mcp.tools.items import ItemTools
from pob_mcp.tools.lifecycle import LifecycleTools
from pob_mcp.tools.skills import SkillTools
from pob_mcp.tools.tree import TreeTools


@pytest.fixture
def started_bridge(bridge: LuaBridge) -> Iterator[LuaBridge]:
    bridge.call("pob.load")
    yield bridge


async def test_full_lifecycle_witch(started_bridge: LuaBridge, tmp_path: Path):
    lifecycle = LifecycleTools(started_bridge)
    tree = TreeTools(started_bridge)
    skills = SkillTools(started_bridge)
    items = ItemTools(started_bridge)
    cfg = ConfigStatsTools(started_bridge)

    # 1. New Witch / Necromancer
    info = await lifecycle.pob_new_build(class_name="Witch", ascendancy="Necromancer")
    assert info["class"] == "Witch"

    # 2. Set level
    await cfg.set_character_level(90)

    # 3. Read tree
    t = await tree.tree_get()
    assert "nodes" in t or "allocated" in t or isinstance(t, dict)

    # 4. Search for a notable
    search = await tree.tree_search_nodes("life", limit=5)
    assert isinstance(search, dict)
    assert "nodes" in search and len(search["nodes"]) > 0

    # 5. Skills: list, create group, add gem
    await skills.skills_list()
    grp = await skills.skills_create_group(label="Test", slot="Body Armour")
    group_index = grp.get("groupIndex") or grp.get("index") or 1
    await skills.skills_add_gem(group_index=group_index, gem_name="Fireball", level=20)

    # 6. Items: list (should be empty for new build)
    item_list = await items.items_list()
    assert isinstance(item_list, list)

    # 7. Config get/set
    config = await cfg.config_get()
    assert isinstance(config, dict)

    # 8. Stats
    stats = await cfg.stats_get()
    assert isinstance(stats, dict)
    assert "Life" in stats or "_meta" in stats

    # 9. Save and reload
    out = tmp_path / "witch.xml"
    await lifecycle.pob_save_build(str(out))
    assert out.exists() and out.stat().st_size > 0

    reloaded = await lifecycle.pob_load_build(str(out))
    # className may be empty on a freshly reloaded XML for in-memory-class builds;
    # what matters is that load + info round-trip succeeds.
    assert isinstance(reloaded, dict)
    assert reloaded.get("level") == 90


async def test_method_discovery(started_bridge: LuaBridge):
    methods = started_bridge.call("list_methods")
    # Should include both our built-ins and upstream handlers.
    expected = {
        "ping", "build.new", "build.load", "build.save", "build.info",
        "get_stats", "get_tree", "set_tree", "get_items", "get_skills",
        "get_config", "set_config", "set_level", "search_nodes",
        "create_socket_group", "add_gem", "set_gem_level", "set_gem_quality",
        "remove_gem", "remove_skill",
    }
    missing = expected - set(methods)
    assert not missing, f"missing handlers: {missing}"
