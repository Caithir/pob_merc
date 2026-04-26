"""Unit tests for the PoE trade API tools.

All HTTP traffic is mocked via httpx.MockTransport — no real network calls.
"""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from pob_mcp.tools.trade import (
    MAX_FETCH_IDS_PER_CALL,
    USER_AGENT,
    RateLimiter,
    TradeTools,
)


def _make_tools(handler) -> TradeTools:
    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(
        transport=transport,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    return TradeTools(bridge=None, client=client)


# --------------------------------------------------------------------------- #
# trade_search
# --------------------------------------------------------------------------- #


async def test_trade_search_posts_correct_url_and_body():
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["method"] = request.method
        seen["body"] = request.read()
        seen["ua"] = request.headers.get("user-agent")
        return httpx.Response(
            200, json={"id": "abc123", "result": ["h1", "h2"], "total": 2}
        )

    tools = _make_tools(handler)
    query = {"status": {"option": "online"}, "type": "Bow"}
    result = await tools.trade_search("Standard", query)
    await tools.aclose()

    assert seen["method"] == "POST"
    assert (
        seen["url"]
        == "https://www.pathofexile.com/api/trade2/search/poe2/Standard"
    )
    assert seen["ua"] == USER_AGENT
    # Bare query dicts should be wrapped in {"query": ...}
    import json as _json

    assert _json.loads(seen["body"]) == {
        "query": {"status": {"option": "online"}, "type": "Bow"}
    }
    assert result == {"id": "abc123", "result": ["h1", "h2"], "total": 2}


async def test_trade_search_poe1_endpoint():
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        return httpx.Response(200, json={"id": "x", "result": [], "total": 0})

    tools = _make_tools(handler)
    await tools.trade_search("Standard", {"query": {"type": "Bow"}}, game="poe1")
    await tools.aclose()

    assert seen["url"] == "https://www.pathofexile.com/api/trade/search/Standard"


# --------------------------------------------------------------------------- #
# trade_fetch chunking
# --------------------------------------------------------------------------- #


async def test_trade_fetch_chunks_23_ids_into_three_calls():
    calls: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        # path is .../fetch/<ids>
        ids_segment = request.url.path.split("/fetch/")[-1]
        ids = ids_segment.split(",")
        calls.append(
            {
                "ids": ids,
                "query": request.url.params.get("query"),
                "realm": request.url.params.get("realm"),
            }
        )
        return httpx.Response(
            200,
            json={"result": [{"id": i, "listing": {}, "item": {}} for i in ids]},
        )

    tools = _make_tools(handler)
    ids = [f"hash{i}" for i in range(23)]
    out = await tools.trade_fetch(ids, query_id="q1")
    await tools.aclose()

    assert len(calls) == 3
    assert [len(c["ids"]) for c in calls] == [
        MAX_FETCH_IDS_PER_CALL,
        MAX_FETCH_IDS_PER_CALL,
        3,
    ]
    # Concatenation preserves order.
    assert [r["id"] for r in out["result"]] == ids
    # query + realm propagated for poe2.
    for c in calls:
        assert c["query"] == "q1"
        assert c["realm"] == "poe2"


async def test_trade_fetch_poe1_omits_realm():
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["realm"] = request.url.params.get("realm")
        seen["url_path"] = request.url.path
        return httpx.Response(200, json={"result": []})

    tools = _make_tools(handler)
    await tools.trade_fetch(["a", "b"], query_id="qid", game="poe1")
    await tools.aclose()

    assert seen["realm"] is None
    assert seen["url_path"] == "/api/trade/fetch/a,b"


# --------------------------------------------------------------------------- #
# trade_search_and_fetch
# --------------------------------------------------------------------------- #


async def test_search_and_fetch_limits_results():
    state = {"phase": "search"}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            state["phase"] = "fetch"
            return httpx.Response(
                200,
                json={
                    "id": "qid42",
                    "result": [f"h{i}" for i in range(20)],
                    "total": 20,
                },
            )
        ids = request.url.path.split("/fetch/")[-1].split(",")
        return httpx.Response(200, json={"result": [{"id": i} for i in ids]})

    tools = _make_tools(handler)
    out = await tools.trade_search_and_fetch("Standard", {"type": "Bow"}, limit=5)
    await tools.aclose()

    assert out["search"] == {"id": "qid42", "total": 20}
    assert [r["id"] for r in out["result"]] == ["h0", "h1", "h2", "h3", "h4"]


# --------------------------------------------------------------------------- #
# Rate limiter
# --------------------------------------------------------------------------- #


def test_rate_limiter_parses_near_limit_and_sleeps_period():
    rl = RateLimiter()
    # Limit rule: 8 requests per 10 seconds (60s timeout).
    # Current state: 7/10 — that's at max-1, should trigger backoff for 10s.
    rl.observe(
        {
            "X-Rate-Limit-Ip": "8:10:60,15:60:60",
            "X-Rate-Limit-Ip-State": "7:10:60,5:60:60",
        }
    )
    assert rl.next_wait() == 10.0
    # Subsequent call (no new observe) returns 0.
    assert rl.next_wait() == 0.0


def test_rate_limiter_far_from_limit_no_sleep():
    rl = RateLimiter()
    rl.observe(
        {
            "X-Rate-Limit-Ip": "8:10:60",
            "X-Rate-Limit-Ip-State": "1:10:60",
        }
    )
    assert rl.next_wait() == 0.0


def test_rate_limiter_retry_after_takes_precedence():
    rl = RateLimiter()
    rl.observe({"Retry-After": "30"})
    assert rl.next_wait() == 30.0


async def test_rate_limiter_triggers_sleep_on_next_request(monkeypatch):
    """Near-limit response must cause the *next* request to sleep."""
    sleeps: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    monkeypatch.setattr("pob_mcp.tools.trade.asyncio.sleep", fake_sleep)

    call_count = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        call_count["n"] += 1
        if call_count["n"] == 1:
            # First response signals we're near the limit.
            return httpx.Response(
                200,
                headers={
                    "X-Rate-Limit-Ip": "8:10:60",
                    "X-Rate-Limit-Ip-State": "7:10:60",
                },
                json={"id": "q", "result": [], "total": 0},
            )
        return httpx.Response(200, json={"result": []})

    tools = _make_tools(handler)
    await tools.trade_search("Standard", {"type": "Bow"})
    # First request: limiter starts empty, no sleep.
    assert sleeps == []
    # Second request should sleep for the rule's period (10s).
    await tools.trade_fetch(["h1"], query_id="q")
    await tools.aclose()

    assert sleeps == [10.0]


async def test_no_sleep_when_headers_absent(monkeypatch):
    sleeps: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    monkeypatch.setattr("pob_mcp.tools.trade.asyncio.sleep", fake_sleep)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"id": "q", "result": [], "total": 0})

    tools = _make_tools(handler)
    await tools.trade_search("Standard", {"type": "Bow"})
    await tools.trade_search("Standard", {"type": "Bow"})
    await tools.aclose()

    assert sleeps == []


# --------------------------------------------------------------------------- #
# Misc
# --------------------------------------------------------------------------- #


def test_unknown_game_raises():
    tools = TradeTools(bridge=None)
    with pytest.raises(ValueError):
        # Sync call — _endpoints raises before any await.
        import asyncio as _asyncio

        _asyncio.run(tools.trade_search("Standard", {"type": "Bow"}, game="poe3"))
