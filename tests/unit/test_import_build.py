"""Unit tests for the import_build tool: URL rewriting, decode pipeline, fetcher."""

from __future__ import annotations

import base64
import zlib
from typing import Any
from unittest.mock import patch

import pytest

from pob_mcp.tools import import_build
from pob_mcp.tools.import_build import (
    ImportTools,
    decode_build_code,
    fetch_share_url,
    normalize_share_url,
)


class TestNormalizeShareUrl:
    @pytest.mark.parametrize(
        "url,expected",
        [
            ("https://pobb.in/abc123", "https://pobb.in/abc123/raw"),
            ("https://pobb.in/abc123/", "https://pobb.in/abc123/raw"),
            ("https://pobb.in/abc123/raw", "https://pobb.in/abc123/raw"),
            ("http://pobb.in/xyz", "http://pobb.in/xyz/raw"),
            ("https://pastebin.com/AbCdEf12", "https://pastebin.com/raw/AbCdEf12"),
            ("https://pastebin.com/raw/AbCdEf12", "https://pastebin.com/raw/AbCdEf12"),
            ("https://example.com/some/path", "https://example.com/some/path"),
        ],
    )
    def test_normalize(self, url: str, expected: str) -> None:
        assert normalize_share_url(url) == expected


class TestDecodeBuildCode:
    def test_round_trip(self) -> None:
        xml = "<PathOfBuilding><Build level=\"42\"/></PathOfBuilding>"
        compressed = zlib.compress(xml.encode("utf-8"))
        code = base64.urlsafe_b64encode(compressed).decode("ascii").rstrip("=")
        assert decode_build_code(code) == xml

    def test_round_trip_with_padding(self) -> None:
        xml = "<x/>"
        compressed = zlib.compress(xml.encode("utf-8"))
        code = base64.urlsafe_b64encode(compressed).decode("ascii")  # keep '='
        assert decode_build_code(code) == xml

    def test_empty_raises(self) -> None:
        with pytest.raises(ValueError, match="empty"):
            decode_build_code("   ")

    def test_invalid_base64_raises(self) -> None:
        with pytest.raises(ValueError):
            decode_build_code("!!!not-base64!!!")

    def test_valid_base64_invalid_zlib_raises(self) -> None:
        bad = base64.urlsafe_b64encode(b"not zlib data").decode("ascii").rstrip("=")
        with pytest.raises(ValueError, match="zlib"):
            decode_build_code(bad)


class _FakeResponse:
    def __init__(self, text: str) -> None:
        self.text = text

    def raise_for_status(self) -> None:
        pass


class _FakeClient:
    last_get_url: str | None = None
    last_kwargs: dict[str, Any] = {}

    def __init__(self, **kwargs: Any) -> None:
        _FakeClient.last_kwargs = kwargs

    def __enter__(self) -> _FakeClient:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def get(self, url: str) -> _FakeResponse:
        _FakeClient.last_get_url = url
        return _FakeResponse("RAW_CODE_BODY")


class TestFetchShareUrl:
    def test_normalises_and_fetches(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(import_build.httpx, "Client", _FakeClient)
        body = fetch_share_url("https://pobb.in/abc123")
        assert body == "RAW_CODE_BODY"
        assert _FakeClient.last_get_url == "https://pobb.in/abc123/raw"
        assert _FakeClient.last_kwargs.get("follow_redirects") is True
        assert _FakeClient.last_kwargs.get("timeout") == import_build.HTTP_TIMEOUT_SECONDS
        assert "User-Agent" in _FakeClient.last_kwargs.get("headers", {})


class _FakeBridge:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any] | None]] = []

    def call(self, method: str, params: dict[str, Any] | None = None) -> Any:
        self.calls.append((method, params))
        return {"className": "Witch", "imported_from": "/tmp/x.xml"}


@pytest.mark.asyncio
async def test_build_import_code_dispatches_xml() -> None:
    xml = "<PathOfBuilding/>"
    code = (
        base64.urlsafe_b64encode(zlib.compress(xml.encode("utf-8")))
        .decode("ascii")
        .rstrip("=")
    )
    bridge = _FakeBridge()
    tools = ImportTools(bridge)  # type: ignore[arg-type]

    result = await tools.build_import_code(code)
    assert result["className"] == "Witch"
    assert bridge.calls == [("build.import_xml", {"xml": xml})]


@pytest.mark.asyncio
async def test_build_import_url_fetches_and_imports() -> None:
    xml = "<PathOfBuilding/>"
    code = (
        base64.urlsafe_b64encode(zlib.compress(xml.encode("utf-8")))
        .decode("ascii")
        .rstrip("=")
    )
    bridge = _FakeBridge()
    tools = ImportTools(bridge)  # type: ignore[arg-type]

    with patch.object(import_build, "fetch_share_url", return_value=code) as fetch_mock:
        result = await tools.build_import_url("https://pobb.in/abc123")

    fetch_mock.assert_called_once_with("https://pobb.in/abc123")
    assert result["className"] == "Witch"
    assert bridge.calls == [("build.import_xml", {"xml": xml})]
