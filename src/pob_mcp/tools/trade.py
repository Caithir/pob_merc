"""Path of Exile official trade API integration.

Implements public (no-auth) item search + fetch against the official PoE trade
API. Both PoE 2 (default) and PoE 1 endpoints are supported.

Rate limiting
-------------
The trade API returns two headers we care about::

    X-Rate-Limit-Ip:        "<max>:<period>:<timeout>[,<max>:<period>:<timeout>...]"
    X-Rate-Limit-Ip-State:  "<current>:<period>:<timeout>[,...]"

Each comma-separated triple is an independent rule. We track the worst-case
(``current/max``) ratio across rules; when ``current >= max - 1`` we sleep for
``period`` seconds before issuing the next request. A 429 response with a
``Retry-After`` header takes precedence and is honoured exactly.
"""

from __future__ import annotations

import asyncio
import contextlib
from typing import Any

import httpx

from pob_mcp.tools._base import BridgeToolBase

USER_AGENT = "pob-mcp/0.1 (contact: github.com/ianderse/pob-mcp)"
MAX_FETCH_IDS_PER_CALL = 10

GAME_ENDPOINTS: dict[str, dict[str, str | None]] = {
    "poe2": {
        "search": "https://www.pathofexile.com/api/trade2/search/poe2/{league}",
        "fetch": "https://www.pathofexile.com/api/trade2/fetch/{ids}",
        "realm": "poe2",
    },
    "poe1": {
        "search": "https://www.pathofexile.com/api/trade/search/{league}",
        "fetch": "https://www.pathofexile.com/api/trade/fetch/{ids}",
        "realm": None,
    },
}


class RateLimiter:
    """Tracks the worst-case rate-limit rule from response headers.

    ``next_wait`` returns the number of seconds the *next* request should sleep
    before being issued. ``observe(headers)`` updates the internal state from a
    response.
    """

    def __init__(self) -> None:
        self._sleep_until_seconds: float = 0.0

    @staticmethod
    def _parse_rules(header: str) -> list[tuple[int, int, int]]:
        rules: list[tuple[int, int, int]] = []
        for chunk in header.split(","):
            parts = chunk.strip().split(":")
            if len(parts) < 3:
                continue
            try:
                rules.append((int(parts[0]), int(parts[1]), int(parts[2])))
            except ValueError:
                continue
        return rules

    def observe(self, headers: dict[str, str] | httpx.Headers) -> None:
        # case-insensitive lookup
        get = headers.get if not isinstance(headers, httpx.Headers) else headers.get
        limit_h = get("X-Rate-Limit-Ip") or get("x-rate-limit-ip")
        state_h = get("X-Rate-Limit-Ip-State") or get("x-rate-limit-ip-state")
        retry_after = get("Retry-After") or get("retry-after")

        wait = 0.0
        if retry_after:
            with contextlib.suppress(ValueError):
                wait = max(wait, float(retry_after))

        if limit_h and state_h:
            limits = self._parse_rules(limit_h)
            states = self._parse_rules(state_h)
            for (max_req, period, _), (current, _, _) in zip(limits, states, strict=False):
                if max_req <= 0:
                    continue
                # If we are at or one away from max, back off for the rule's period.
                if current >= max_req - 1:
                    wait = max(wait, float(period))

        self._sleep_until_seconds = wait

    def next_wait(self) -> float:
        wait, self._sleep_until_seconds = self._sleep_until_seconds, 0.0
        return wait


def _endpoints(game: str) -> dict[str, str | None]:
    if game not in GAME_ENDPOINTS:
        raise ValueError(f"Unsupported game {game!r}; expected one of {list(GAME_ENDPOINTS)}")
    return GAME_ENDPOINTS[game]


def _chunks(items: list[str], size: int) -> list[list[str]]:
    return [items[i : i + size] for i in range(0, len(items), size)]


class TradeTools(BridgeToolBase):
    """MCP tools that talk to the official Path of Exile trade API.

    Inherits :class:`BridgeToolBase` purely for registration uniformity; it does
    not actually use the Lua bridge. The ``bridge`` argument is accepted but
    unused, and may be ``None`` in tests.
    """

    MCP_TOOLS = (
        "trade_search",
        "trade_fetch",
        "trade_search_and_fetch",
    )

    def __init__(self, bridge: Any = None, *, client: httpx.AsyncClient | None = None) -> None:
        # Skip the parent __init__ since we don't use the bridge.
        self.bridge = bridge
        self._client = client
        self._rate_limiter = RateLimiter()
        self._lock = asyncio.Lock()

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                timeout=30.0,
            )
        return self._client

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def _request(
        self,
        method: str,
        url: str,
        *,
        json: Any | None = None,
        params: dict[str, Any] | None = None,
    ) -> httpx.Response:
        client = await self._get_client()
        async with self._lock:
            wait = self._rate_limiter.next_wait()
            if wait > 0:
                await asyncio.sleep(wait)
            response = await client.request(method, url, json=json, params=params)
            self._rate_limiter.observe(response.headers)
        response.raise_for_status()
        return response

    async def trade_search(
        self, league: str, query: dict[str, Any], game: str = "poe2"
    ) -> dict[str, Any]:
        """POST a search to the trade API.

        Returns the raw response body, e.g.
        ``{"id": "abc123", "result": ["hash1", "hash2", ...], "total": 42}``.
        """
        endpoints = _endpoints(game)
        url = endpoints["search"].format(league=league)  # type: ignore[union-attr]
        body = query if "query" in query else {"query": query}
        response = await self._request("POST", url, json=body)
        return response.json()

    async def trade_fetch(
        self, result_ids: list[str], query_id: str, game: str = "poe2"
    ) -> dict[str, Any]:
        """GET full listings for hashes returned by :meth:`trade_search`.

        The trade API caps each fetch at 10 IDs, so we transparently chunk and
        merge the ``result`` arrays.
        """
        endpoints = _endpoints(game)
        fetch_template = endpoints["fetch"]
        realm = endpoints["realm"]

        merged: list[Any] = []
        for chunk in _chunks(result_ids, MAX_FETCH_IDS_PER_CALL):
            url = fetch_template.format(ids=",".join(chunk))  # type: ignore[union-attr]
            params: dict[str, Any] = {"query": query_id}
            if realm:
                params["realm"] = realm
            response = await self._request("GET", url, params=params)
            payload = response.json()
            merged.extend(payload.get("result") or [])

        return {"result": merged}

    async def trade_search_and_fetch(
        self,
        league: str,
        query: dict[str, Any],
        limit: int = 10,
        game: str = "poe2",
    ) -> dict[str, Any]:
        """Convenience: search, then fetch the first ``limit`` results."""
        search = await self.trade_search(league, query, game=game)
        result_ids = (search.get("result") or [])[:limit]
        if not result_ids:
            return {"search": search, "result": []}
        fetched = await self.trade_fetch(result_ids, search["id"], game=game)
        return {
            "search": {"id": search.get("id"), "total": search.get("total")},
            "result": fetched.get("result", []),
        }
