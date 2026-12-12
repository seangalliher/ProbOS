"""BF-1014 (#1902): the HXI cache policy of BF-281 reaches ``/`` and, on every OS, the hashed assets.

``StaticFiles.get_path`` hands ``get_response`` an OS path: ``.`` for ``/`` on every OS and
``assets\\<name>`` on Windows. The HTTP tests mount a temporary dist through the real ``create_app``;
``/index.html`` is the positive control. The policy and class tests pin the backslash form on every OS.
The policy strings are written out here, not imported, so a changed constant fails.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient
from starlette.responses import Response

from probos import api as api_module

_NO_CACHE = "no-cache, no-store, must-revalidate"
_IMMUTABLE = "public, max-age=31536000, immutable"
_HASH = "B1014xyz"
_ROOT_HTML = "<html>bf1014 root</html>"
_MISSING_HTML = "<html>bf1014 missing</html>"


def _make_dist(root: Path, *, with_404_page: bool = False) -> Path:
    """A dist shaped like the Vite build: a root document, hashed assets, unhashed root files."""
    dist = root / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "icons").mkdir()
    (dist / "index.html").write_text(_ROOT_HTML, encoding="utf-8")
    (dist / "sw.js").write_bytes(b"// bf1014 sw")
    (dist / "manifest.webmanifest").write_bytes(b"{}")
    (dist / "icons" / "icon-192.svg").write_bytes(b"<svg>bf1014</svg>")
    for ext in ("js", "css", "woff", "woff2"):
        (dist / "assets" / f"index-{_HASH}.{ext}").write_bytes(f"bf1014 {ext}".encode())
    (dist / "assets" / f"ort-wasm-{_HASH}.wasm").write_bytes(b"bf1014 wasm")
    (dist / "assets" / f"codicon-{_HASH}.ttf").write_bytes(b"bf1014 ttf")
    if with_404_page:
        (dist / "404.html").write_text(_MISSING_HTML, encoding="utf-8")
    return dist


def _client(tmp_path: Path, *, with_404_page: bool = False) -> TestClient:
    runtime = MagicMock()
    runtime._data_dir = tmp_path / "data"
    runtime.data_dir = tmp_path / "data"
    dist = _make_dist(tmp_path, with_404_page=with_404_page)
    return TestClient(api_module.create_app(runtime, ui_dist=dist))


def test_root_document_gets_no_cache(tmp_path: Path) -> None:
    resp = _client(tmp_path).get("/")
    assert resp.status_code == 200
    assert resp.headers.get("cache-control") == _NO_CACHE
    assert resp.text == _ROOT_HTML


def test_index_html_gets_no_cache(tmp_path: Path) -> None:
    """Positive control: the one path the BF-281 class matched before BF-1014."""
    resp = _client(tmp_path).get("/index.html")
    assert resp.status_code == 200
    assert resp.headers.get("cache-control") == _NO_CACHE
    assert resp.text == _ROOT_HTML


@pytest.mark.parametrize("ext", ["js", "css", "woff", "woff2"])
def test_hashed_assets_get_immutable(tmp_path: Path, ext: str) -> None:
    resp = _client(tmp_path).get(f"/assets/index-{_HASH}.{ext}")
    assert resp.status_code == 200
    assert resp.headers.get("cache-control") == _IMMUTABLE
    assert resp.content == f"bf1014 {ext}".encode()


@pytest.mark.parametrize(
    ("url", "body"),
    [
        ("/sw.js", b"// bf1014 sw"),
        ("/manifest.webmanifest", b"{}"),
        ("/icons/icon-192.svg", b"<svg>bf1014</svg>"),
        (f"/assets/ort-wasm-{_HASH}.wasm", b"bf1014 wasm"),
        (f"/assets/codicon-{_HASH}.ttf", b"bf1014 ttf"),
    ],
)
def test_other_files_keep_starlette_default(tmp_path: Path, url: str, body: bytes) -> None:
    resp = _client(tmp_path).get(url)
    assert resp.status_code == 200
    assert "cache-control" not in resp.headers
    assert resp.content == body


@pytest.mark.parametrize(
    ("url", "policy"),
    [("/", _NO_CACHE), ("/index.html", _NO_CACHE), (f"/assets/index-{_HASH}.js", _IMMUTABLE)],
)
def test_head_requests_carry_the_policy(tmp_path: Path, url: str, policy: str) -> None:
    """The three HEAD requests the post-merge live recheck sends."""
    resp = _client(tmp_path).head(url)
    assert resp.status_code == 200
    assert resp.headers.get("cache-control") == policy


@pytest.mark.parametrize(("url", "policy"), [("/", _NO_CACHE), (f"/assets/index-{_HASH}.js", _IMMUTABLE)])
def test_not_modified_response_keeps_the_policy(tmp_path: Path, url: str, policy: str) -> None:
    client = _client(tmp_path)
    etag = client.get(url).headers["etag"]
    resp = client.get(url, headers={"if-none-match": etag})
    assert resp.status_code == 304
    assert resp.headers.get("cache-control") == policy


def test_html_mode_404_page_carries_no_policy(tmp_path: Path) -> None:
    resp = _client(tmp_path, with_404_page=True).get("/assets/index-Missing0.js")
    assert resp.status_code == 404
    assert resp.text == _MISSING_HTML
    assert "cache-control" not in resp.headers


@pytest.mark.parametrize(
    ("path", "policy"),
    [
        (".", _NO_CACHE),
        ("index.html", _NO_CACHE),
        ("INDEX.HTML", _NO_CACHE),
        (f"assets/index-{_HASH}.js", _IMMUTABLE),
        (f"assets\\index-{_HASH}.js", _IMMUTABLE),
        (f"assets\\index-{_HASH}.css", _IMMUTABLE),
        (f"assets\\index-{_HASH}.woff", _IMMUTABLE),
        (f"assets\\fonts\\x-{_HASH}.woff2", _IMMUTABLE),
        (f"Assets/Index-{_HASH}.CSS", _IMMUTABLE),
        ("assets", None),
        (f"assets\\ort-wasm-{_HASH}.wasm", None),
        ("sw.js", None),
        ("icons\\index.html", None),
        ("manifest.webmanifest", None),
    ],
)
def test_cache_policy_by_served_path(path: str, policy: str | None) -> None:
    assert api_module.hxi_cache_policy(path) == policy


@pytest.mark.parametrize(
    ("path", "status", "policy"),
    [
        (f"assets\\index-{_HASH}.js", 200, _IMMUTABLE),
        (".", 200, _NO_CACHE),
        (f"assets\\index-{_HASH}.js", 404, None),
        (".", 307, None),
    ],
)
async def test_class_applies_policy_to_the_parent_response(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, path: str, status: int, policy: str | None
) -> None:
    """The Windows path form on any host: the parent is a stub that returns *status* for any path."""

    async def _parent(self: StaticFiles, path: str, scope: dict) -> Response:
        return Response(status_code=status)

    monkeypatch.setattr(StaticFiles, "get_response", _parent)
    files = api_module.CacheAwareStaticFiles(directory=str(tmp_path), html=True)
    scope = {"type": "http", "method": "GET", "path": "/", "headers": []}
    resp = await files.get_response(path, scope)
    assert resp.status_code == status
    assert resp.headers.get("cache-control") == policy


def test_hxi_dist_dir_is_the_repository_ui_dist() -> None:
    expected = Path(api_module.__file__).resolve().parent.parent.parent / "ui" / "dist"
    assert api_module.HXI_DIST_DIR == expected
