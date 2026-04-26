"""Unit tests for CompareTools."""

from __future__ import annotations

from unittest.mock import MagicMock, Mock

import pytest

from pob_mcp.tools.compare import CompareTools


@pytest.fixture
def mock_bridge():
    """Create a mock bridge with a call sequence."""
    bridge = MagicMock()
    return bridge


@pytest.fixture
def compare_tools(mock_bridge):
    """Create a CompareTools instance with a mock bridge."""
    return CompareTools(mock_bridge)


class TestComputeDiff:
    """Test the _compute_diff static method."""

    def test_no_diff_when_stats_identical(self):
        """When stats are identical, diff should be empty."""
        stats = {"damage": 100, "life": 500}
        diff = CompareTools._compute_diff(stats, stats)
        assert diff == {}

    def test_numeric_delta_and_pct_change(self):
        """When numeric values differ, compute delta and pct_change."""
        stats_a = {"damage": 100, "life": 500}
        stats_b = {"damage": 150, "life": 400}

        diff = CompareTools._compute_diff(stats_a, stats_b)

        assert "damage" in diff
        assert diff["damage"]["a"] == 100
        assert diff["damage"]["b"] == 150
        assert diff["damage"]["delta"] == 50
        assert diff["damage"]["pct_change"] == 0.5

        assert "life" in diff
        assert diff["life"]["a"] == 500
        assert diff["life"]["b"] == 400
        assert diff["life"]["delta"] == -100
        assert diff["life"]["pct_change"] == -0.2

    def test_pct_change_null_when_a_is_zero(self):
        """When a=0, pct_change should be null (avoid division by zero)."""
        stats_a = {"value": 0}
        stats_b = {"value": 10}

        diff = CompareTools._compute_diff(stats_a, stats_b)

        assert diff["value"]["delta"] == 10
        assert diff["value"]["pct_change"] is None

    def test_string_stats_no_delta(self):
        """String stats should have null delta and pct_change."""
        stats_a = {"type": "sword", "rarity": "rare"}
        stats_b = {"type": "mace", "rarity": "rare"}

        diff = CompareTools._compute_diff(stats_a, stats_b)

        assert "type" in diff
        assert diff["type"]["a"] == "sword"
        assert diff["type"]["b"] == "mace"
        assert diff["type"]["delta"] is None
        assert diff["type"]["pct_change"] is None

        assert "rarity" not in diff  # Unchanged

    def test_stat_only_in_a(self):
        """Stat present in A but not B should be included in diff."""
        stats_a = {"damage": 100, "unique_to_a": 42}
        stats_b = {"damage": 100}

        diff = CompareTools._compute_diff(stats_a, stats_b)

        assert "unique_to_a" in diff
        assert diff["unique_to_a"]["a"] == 42
        assert diff["unique_to_a"]["b"] is None
        assert diff["unique_to_a"]["delta"] is None
        assert diff["unique_to_a"]["pct_change"] is None

    def test_stat_only_in_b(self):
        """Stat present in B but not A should be included in diff."""
        stats_a = {"damage": 100}
        stats_b = {"damage": 100, "unique_to_b": 99}

        diff = CompareTools._compute_diff(stats_a, stats_b)

        assert "unique_to_b" in diff
        assert diff["unique_to_b"]["a"] is None
        assert diff["unique_to_b"]["b"] == 99
        assert diff["unique_to_b"]["delta"] is None
        assert diff["unique_to_b"]["pct_change"] is None

    def test_mixed_numeric_and_string(self):
        """Test a mix of numeric and string stats."""
        stats_a = {
            "damage": 100,
            "name": "Fire Sword",
            "critical_chance": 5.5,
        }
        stats_b = {
            "damage": 120,
            "name": "Fire Sword",
            "critical_chance": 6.5,
        }

        diff = CompareTools._compute_diff(stats_a, stats_b)

        # damage changed (numeric)
        assert diff["damage"]["delta"] == 20
        assert diff["damage"]["pct_change"] == 0.2

        # name unchanged (should not be in diff)
        assert "name" not in diff

        # critical_chance changed (numeric)
        assert diff["critical_chance"]["delta"] == 1.0
        assert abs(diff["critical_chance"]["pct_change"] - (1.0 / 5.5)) < 0.0001


class TestBuildCompare:
    """Test the build_compare async method."""

    @pytest.mark.asyncio
    async def test_build_compare_success(self, compare_tools, mock_bridge):
        """Test successful comparison of two builds."""
        # Mock the bridge.call method to return a sequence of responses
        # Note: bridge.call is synchronous (not async), so we use side_effect with a list
        mock_bridge.call = Mock(
            side_effect=[
                # build.load A
                {"status": "loaded", "path": "/path/to/build_a.xml"},
                # build.info A
                {"class": "Ranger", "ascendancy": "Deadeye", "level": 80},
                # get_stats A
                {"damage": 100, "life": 500, "armour": 200},
                # build.load B
                {"status": "loaded", "path": "/path/to/build_b.xml"},
                # build.info B
                {"class": "Ranger", "ascendancy": "Deadeye", "level": 85},
                # get_stats B
                {"damage": 150, "life": 450, "armour": 200},
            ]
        )

        result = await compare_tools.build_compare(
            "/path/to/build_a.xml", "/path/to/build_b.xml"
        )

        # Verify structure
        assert "build_a" in result
        assert "build_b" in result
        assert "diff" in result

        # Verify build_a
        assert result["build_a"]["path"] == "/path/to/build_a.xml"
        assert result["build_a"]["info"]["class"] == "Ranger"
        assert result["build_a"]["stats"]["damage"] == 100

        # Verify build_b
        assert result["build_b"]["path"] == "/path/to/build_b.xml"
        assert result["build_b"]["info"]["level"] == 85
        assert result["build_b"]["stats"]["damage"] == 150

        # Verify diff
        assert "damage" in result["diff"]
        assert result["diff"]["damage"]["delta"] == 50
        assert result["diff"]["damage"]["pct_change"] == 0.5

        assert "life" in result["diff"]
        assert result["diff"]["life"]["delta"] == -50

        # armour should not be in diff (same value)
        assert "armour" not in result["diff"]


class TestBuildCompareWithCurrent:
    """Test the build_compare_with_current async method."""

    @pytest.mark.asyncio
    async def test_build_compare_with_current_success(self, compare_tools, mock_bridge):
        """Test successful comparison using currently loaded build."""
        # Mock the bridge.call method to return a sequence of responses
        mock_bridge.call = Mock(
            side_effect=[
                # build.info (current)
                {"class": "Witch", "ascendancy": "Occultist", "level": 90},
                # get_stats (current)
                {"damage": 200, "life": 600, "energy_shield": 300},
                # build.load B
                {"status": "loaded", "path": "/path/to/build_b.xml"},
                # build.info B
                {"class": "Witch", "ascendancy": "Occultist", "level": 85},
                # get_stats B
                {"damage": 200, "life": 550, "energy_shield": 250},
            ]
        )

        result = await compare_tools.build_compare_with_current("/path/to/build_b.xml")

        # Verify structure
        assert "build_a" in result
        assert "build_b" in result
        assert "diff" in result

        # Verify build_a (current, no path)
        assert result["build_a"]["path"] is None
        assert result["build_a"]["info"]["level"] == 90
        assert result["build_a"]["stats"]["energy_shield"] == 300

        # Verify build_b
        assert result["build_b"]["path"] == "/path/to/build_b.xml"
        assert result["build_b"]["info"]["level"] == 85
        assert result["build_b"]["stats"]["energy_shield"] == 250

        # Verify diff
        assert "life" in result["diff"]
        assert result["diff"]["life"]["delta"] == -50

        assert "damage" not in result["diff"]  # Same value
        assert "energy_shield" in result["diff"]
        assert result["diff"]["energy_shield"]["delta"] == -50


class TestBuildCompareEdgeCases:
    """Test edge cases and special scenarios."""

    def test_compute_diff_with_zero_a_value(self):
        """Test that pct_change is null when a=0 (not division by zero)."""
        stats_a = {"damage": 0}
        stats_b = {"damage": 50}

        diff = CompareTools._compute_diff(stats_a, stats_b)

        assert diff["damage"]["delta"] == 50
        assert diff["damage"]["pct_change"] is None

    def test_compute_diff_float_precision(self):
        """Test that float comparisons work correctly."""
        stats_a = {"value": 1.5}
        stats_b = {"value": 1.5}

        diff = CompareTools._compute_diff(stats_a, stats_b)

        # Should be equal, no diff
        assert "value" not in diff

    def test_compute_diff_negative_values(self):
        """Test diff computation with negative values."""
        stats_a = {"modifier": -10}
        stats_b = {"modifier": -5}

        diff = CompareTools._compute_diff(stats_a, stats_b)

        assert diff["modifier"]["delta"] == 5
        assert diff["modifier"]["pct_change"] == -0.5

    def test_compute_diff_large_pct_change(self):
        """Test pct_change with large differences."""
        stats_a = {"value": 10}
        stats_b = {"value": 100}

        diff = CompareTools._compute_diff(stats_a, stats_b)

        assert diff["value"]["delta"] == 90
        assert diff["value"]["pct_change"] == 9.0

    def test_compute_diff_none_values(self):
        """Test diff with None values."""
        stats_a = {"optional": None}
        stats_b = {"optional": 42}

        diff = CompareTools._compute_diff(stats_a, stats_b)

        assert diff["optional"]["a"] is None
        assert diff["optional"]["b"] == 42
        assert diff["optional"]["delta"] is None
        assert diff["optional"]["pct_change"] is None
