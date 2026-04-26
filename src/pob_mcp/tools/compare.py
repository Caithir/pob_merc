"""Build comparison tools."""

from __future__ import annotations

from typing import Any

from pob_mcp.tools._base import BridgeToolBase


class CompareTools(BridgeToolBase):
    MCP_TOOLS = (
        "build_compare",
        "build_compare_with_current",
    )

    async def build_compare(self, path_a: str, path_b: str) -> dict[str, Any]:
        """Load two builds and return a comparison with stats diff.

        Loads build A, snapshots stats, then loads build B, snapshots stats,
        and computes the diff. Since only one PoB instance can be loaded at a time,
        this is done sequentially.

        Returns:
            {
                "build_a": {"path": str, "info": dict, "stats": dict},
                "build_b": {"path": str, "info": dict, "stats": dict},
                "diff": {
                    "<stat_key>": {
                        "a": <value>,
                        "b": <value>,
                        "delta": <num or null>,
                        "pct_change": <num or null>
                    },
                    ...
                }
            }
        """
        # Load build A and snapshot
        await self._call("build.load", {"path": path_a})
        info_a = await self._call("build.info")
        stats_a = await self._call("get_stats")

        # Load build B and snapshot
        await self._call("build.load", {"path": path_b})
        info_b = await self._call("build.info")
        stats_b = await self._call("get_stats")

        # Compute diff
        diff = self._compute_diff(stats_a, stats_b)

        return {
            "build_a": {"path": path_a, "info": info_a, "stats": stats_a},
            "build_b": {"path": path_b, "info": info_b, "stats": stats_b},
            "diff": diff,
        }

    async def build_compare_with_current(self, path_b: str) -> dict[str, Any]:
        """Compare the currently loaded build (A) with a path on disk (B).

        Does not reload build A; uses the already-loaded build.

        Returns:
            Same shape as build_compare.
        """
        # Snapshot current build without reloading
        info_a = await self._call("build.info")
        stats_a = await self._call("get_stats")

        # Load build B and snapshot
        await self._call("build.load", {"path": path_b})
        info_b = await self._call("build.info")
        stats_b = await self._call("get_stats")

        # Compute diff
        diff = self._compute_diff(stats_a, stats_b)

        # For "build_a", we don't have a path (it's the current in-memory build)
        return {
            "build_a": {"path": None, "info": info_a, "stats": stats_a},
            "build_b": {"path": path_b, "info": info_b, "stats": stats_b},
            "diff": diff,
        }

    @staticmethod
    def _compute_diff(
        stats_a: dict[str, Any], stats_b: dict[str, Any]
    ) -> dict[str, dict[str, Any]]:
        """Compute the diff between two stat dicts.

        Only includes stats where values differ.
        For numeric stats: includes delta (b-a) and pct_change ((b-a)/a).
        For string/non-numeric stats: includes both values but delta=null, pct_change=null.
        """
        diff: dict[str, dict[str, Any]] = {}

        # Collect all stat keys
        all_keys = set(stats_a.keys()) | set(stats_b.keys())

        for key in all_keys:
            val_a = stats_a.get(key)
            val_b = stats_b.get(key)

            # Skip if values are identical
            if val_a == val_b:
                continue

            entry: dict[str, Any] = {
                "a": val_a,
                "b": val_b,
                "delta": None,
                "pct_change": None,
            }

            # Compute numeric delta and pct_change if both are numeric
            if isinstance(val_a, (int, float)) and isinstance(val_b, (int, float)):
                entry["delta"] = val_b - val_a
                if val_a != 0:
                    entry["pct_change"] = (val_b - val_a) / val_a
                # pct_change remains null if val_a == 0

            diff[key] = entry

        return diff
