"""Import a PoB build from a share code or share URL (pobb.in / pastebin)."""

from __future__ import annotations

import base64
import re
import zlib
from typing import Any
from urllib.parse import urlparse

import httpx

from pob_mcp.tools._base import BridgeToolBase

HTTP_TIMEOUT_SECONDS = 5.0
USER_AGENT = "pob-mcp/0.1 (+https://github.com/)"

_POBBIN_RE = re.compile(r"^/(?P<code>[A-Za-z0-9]+)/?$")
_PASTEBIN_RE = re.compile(r"^/(?P<id>[A-Za-z0-9]+)/?$")


def normalize_share_url(url: str) -> str:
    """Rewrite known share URLs to point at their raw-text endpoint.

    - ``pobb.in/<code>``         -> ``pobb.in/<code>/raw``
    - ``pobb.in/<code>/raw``     -> unchanged
    - ``pastebin.com/<id>``      -> ``pastebin.com/raw/<id>``
    - ``pastebin.com/raw/<id>``  -> unchanged
    - any other URL              -> unchanged
    """
    parsed = urlparse(url.strip())
    host = (parsed.netloc or "").lower()
    path = parsed.path or "/"

    if host.endswith("pobb.in"):
        if path.endswith("/raw") or path.endswith("/raw/"):
            return url
        m = _POBBIN_RE.match(path)
        if m:
            new_path = f"/{m['code']}/raw"
            return parsed._replace(path=new_path).geturl()
        return url

    if host.endswith("pastebin.com"):
        if path.startswith("/raw/"):
            return url
        m = _PASTEBIN_RE.match(path)
        if m:
            new_path = f"/raw/{m['id']}"
            return parsed._replace(path=new_path).geturl()
        return url

    return url


def decode_build_code(code: str) -> str:
    """Decode a PoB share code (base64-urlsafe + zlib) into its XML body."""
    cleaned = "".join(code.split())
    if not cleaned:
        raise ValueError("empty build code")
    # PoB uses URL-safe base64 (- and _) without padding guarantees.
    padding = "=" * (-len(cleaned) % 4)
    try:
        compressed = base64.urlsafe_b64decode(cleaned + padding)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"invalid base64 in build code: {exc}") from exc
    try:
        xml_bytes = zlib.decompress(compressed)
    except zlib.error as exc:
        raise ValueError(f"invalid zlib payload in build code: {exc}") from exc
    return xml_bytes.decode("utf-8", errors="replace")


def fetch_share_url(url: str) -> str:
    """GET a PoB share URL (after normalisation) and return the response text."""
    target = normalize_share_url(url)
    headers = {"User-Agent": USER_AGENT, "Accept": "text/plain, */*"}
    with httpx.Client(
        follow_redirects=True,
        timeout=HTTP_TIMEOUT_SECONDS,
        headers=headers,
    ) as client:
        resp = client.get(target)
        resp.raise_for_status()
        return resp.text


class ImportTools(BridgeToolBase):
    """Import builds from share codes or share URLs."""

    MCP_TOOLS = (
        "build_import_code",
        "build_import_url",
    )

    async def build_import_code(self, code: str) -> dict[str, Any]:
        """Import a PoB build from a raw share code (base64+zlib XML)."""
        xml = decode_build_code(code)
        return await self._call("build.import_xml", {"xml": xml})

    async def build_import_url(self, url: str) -> dict[str, Any]:
        """Fetch a pobb.in / pastebin share URL and import the build it points at.

        The URL is normalised to its ``/raw`` variant when possible.
        """
        import asyncio

        body = await asyncio.to_thread(fetch_share_url, url)
        return await self.build_import_code(body)
