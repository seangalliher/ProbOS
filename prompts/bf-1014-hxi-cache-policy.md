# BF-1014 -- the HXI cache policy of BF-281 reaches "/" on every OS and the hashed assets on Windows

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-06
**Status:** ready to build; base `f1ddf1d1` (merged main)
**Number:** BF-1014 (issue #1902; allocated at filing)
**Issue:** #1902
**Estimated tests:** 10 test functions, 36 cases in one new file; no existing test changes

## Problem

`create_app` (`src/probos/api.py:115`) defines `_CacheAwareStaticFiles` inside the function (`api.py:411-442`) and mounts it at `/` with `html=True` (`api.py:444`) when `ui/dist` exists (`api.py:374`, `api.py:407`). Its `get_response` matches the `path` argument against `("", "/", "index.html")` for `no-cache, no-store, must-revalidate`, and against `startswith("assets/")` plus `.js`/`.css`/`.woff`/`.woff2` for `public, max-age=31536000, immutable` (`api.py:432-441`).

Starlette 1.3.1 builds that argument in `StaticFiles.get_path` as `os.path.normpath(os.path.join(*route_path.split("/")))` (`starlette/staticfiles.py:107`):

- For `/` that is `.` on every OS. So the document a browser loads first gets no `Cache-Control`; only `/index.html` does.
- On Windows `/assets/index-<hash>.js` becomes `assets\index-<hash>.js`, so hashed assets never get the immutable policy.

The live vessel (port 18900) answers `HEAD /` and `HEAD /assets/index-IA_fo1eh.js` with no `Cache-Control`, and `HEAD /index.html` with the no-cache policy (issue #1902). The `/` response has `ETag` and `Last-Modified`, so a browser may reuse it heuristically after a `ui/` rebuild. That repeats the May 12-13 stale-bundle incident (BF-279, BF-281).

The class also sets a policy on any response the parent returns, whatever its status. With `html=True`, a dist that holds `404.html` answers a missing `assets/<x>.js` with a 404 `FileResponse` (`staticfiles.py:147-151`). On POSIX the subclass then marks that 404 immutable for a year. The Captain's dist holds no `404.html`, so this is latent.

No test builds the class: `ui/dist` is absent in CI, and the dist path is not injectable.

## Solution

Lift the matching and the class to module level in `api.py`, and inject the dist directory into `create_app`:

- `hxi_cache_policy(path) -> str | None` reads backslashes as separators on every OS, lowercases, and matches the root document as `.` or `index.html`. The `assets/` rule and the four extensions are unchanged.
- `CacheAwareStaticFiles.get_response` sets the policy only on a 200 or a 304. A range request is still a 200 at this point; Starlette sends 206 later, in `FileResponse.__call__` (`starlette/responses.py:404`, `:432`).
- `create_app(runtime, *, ui_dist: Path | None = None)` serves `ui_dist`, or `HXI_DIST_DIR` (the same path as today) when it is None.
- The one production caller (`__main__.py:880`, `create_app(runtime)`) is unchanged.
- The two policy strings are unchanged.

Rejected heavier designs:
- A new module `probos/hxi_static.py`: it adds a file to every scanner that walks all of `src`, for a 30-line class.
- Overriding `get_path` to return `/`-separated paths: it would change which file Starlette serves, not just the header.
- Keying the policy on the URL route path: the policy would follow the request text rather than the file served.
- An ASGI middleware: a second place where caching is decided.

## Decisions

- **D1. Normalize on every OS.** `path.replace("\\", "/")` runs on POSIX too.
  - On POSIX, a root file whose name literally contains a backslash (`assets\x.js`, URL `/assets%5Cx.js`) would get the immutable policy. Vite never writes such a name, and the dist is our own build.
  - On Windows the same URL serves `assets/x.js`, which takes the immutable policy correctly.
  - The `os.sep`-only alternative would need `os.sep` patched to test the Windows branch on a Linux host.
- **D2. The root document is `{".", "index.html"}`.**
  - `get_path` never returns `""`: `normpath("")` is `.`.
  - It never returns a path that starts with `/`: the route path is split on `/` before the join.
  - So `""` and `"/"` leave the set.
  - `index.html` stays a separate member because `/index.html` serves the file directly.
  - `assets` (the request `/assets/`) matches neither rule. `html=True` serves `assets/index.html` only if one exists; the dist holds none.
  - `icons\index.html` is not the root document.
- **D3. Policy only on status 200 or 304.**
  - A 304 (`NotModifiedResponse`, `staticfiles.py:22-36`) carries the policy, as the 200 would.
  - A `RedirectResponse` (directory URL without a trailing `/`) and the `html=True` 404 page carry none.
  - Starlette's own 404 is raised before any response exists (`staticfiles.py:152`).
- **D4. Extension list unchanged** (`.js`, `.css`, `.woff`, `.woff2`), per the issue's acceptance that every other path keeps Starlette's default. The built dist also holds hashed `.wasm` and `.ttf` under `assets/`. See Prior Art and Blind Spots.
- **D5. Injection, not patching.** Tests pass `ui_dist=` to the real `create_app`; nothing patches a module global. `HXI_DIST_DIR` documents the production path and is pinned by a test.
- **D6. Remove the local `from fastapi.staticfiles import StaticFiles` in the BF-305 block** (`api.py:390`). The module-level import serves both uses; BF-305 behaviour is unchanged.

## Section 1: `src/probos/api.py`

### 1.1 Imports

SEARCH:
```python
from fastapi import FastAPI, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from probos.mesh.intent import IntentAuthorizationDenied
```
REPLACE:
```python
from fastapi import FastAPI, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.types import Scope

from probos.mesh.intent import IntentAuthorizationDenied
```

### 1.2 Module-level policy, class, and the `create_app` signature

SEARCH:
```python
    return {"response": response_text, "dag": None, "results": None}


def create_app(runtime: Any) -> FastAPI:
    """Build the FastAPI application wired to *runtime*."""

    event_hub = WSEventStreamHub(runtime)
```
REPLACE:
```python
    return {"response": response_text, "dag": None, "results": None}


# ------------------------------------------------------------------
# HXI bundle cache policy (BF-281, BF-1014)
# ------------------------------------------------------------------

#: The built HXI bundle that ``create_app`` serves at ``/`` when it exists.
HXI_DIST_DIR = Path(__file__).resolve().parent.parent.parent / "ui" / "dist"

#: The root document: the browser revalidates it on every load and so learns the current bundle names.
HXI_NO_CACHE = "no-cache, no-store, must-revalidate"
#: A Vite file under ``assets/``: its name carries its content hash, so the browser keeps it for a year.
HXI_IMMUTABLE = "public, max-age=31536000, immutable"

#: The served paths of the root document as ``StaticFiles.get_path`` gives them: ``.`` is ``/``.
_HXI_ROOT_DOCUMENTS = frozenset({".", "index.html"})
#: The hashed file types under ``assets/`` that take ``HXI_IMMUTABLE``.
_HXI_HASHED_EXTENSIONS = (".js", ".css", ".woff", ".woff2")


def hxi_cache_policy(path: str) -> str | None:
    """The ``Cache-Control`` value for the served path *path*, or None for Starlette's default.

    *path* is what ``StaticFiles.get_path`` returns: ``os.path.normpath`` of the route path, so ``.`` for
    ``/`` on every OS and ``assets\\<name>`` on Windows. A backslash is read as a separator on every OS,
    and the match ignores case.
    """
    served = path.replace("\\", "/").lower()
    if served in _HXI_ROOT_DOCUMENTS:
        return HXI_NO_CACHE
    if served.startswith("assets/") and served.endswith(_HXI_HASHED_EXTENSIONS):
        return HXI_IMMUTABLE
    return None


class CacheAwareStaticFiles(StaticFiles):
    """The HXI bundle's ``StaticFiles``: ``hxi_cache_policy`` sets ``Cache-Control`` on a served file.

    The policy goes on a 200 (a whole file, or a range that Starlette sends as 206) and on a 304 (a
    conditional request whose ETag matches). A redirect and the ``html=True`` 404 page carry none; a
    missing file without a 404 page raises before any response exists. The May 12-13 stale-bundle
    incident (BF-279, BF-281, AD-738) is the case study: see ``DECISIONS.md``.
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        policy = hxi_cache_policy(path)
        if policy is not None and response.status_code in (200, 304):
            response.headers["Cache-Control"] = policy
        return response


def create_app(runtime: Any, *, ui_dist: Path | None = None) -> FastAPI:
    """Build the FastAPI application wired to *runtime*.

    *ui_dist* is the built HXI bundle to serve at ``/``; None means ``HXI_DIST_DIR``.
    """

    event_hub = WSEventStreamHub(runtime)
```

### 1.3 The served directory

SEARCH:
```python
    _ui_dist = Path(__file__).resolve().parent.parent.parent / "ui" / "dist"

    # BF-305: serve operator-pulled browser-side ML model artifacts under
```
REPLACE:
```python
    _ui_dist = HXI_DIST_DIR if ui_dist is None else ui_dist

    # BF-305: serve operator-pulled browser-side ML model artifacts under
```

### 1.4 The BF-305 block's local import

SEARCH:
```python
    if _data_dir is not None:
        from fastapi.staticfiles import StaticFiles

        _data_dir = Path(_data_dir)
```
REPLACE:
```python
    if _data_dir is not None:
        _data_dir = Path(_data_dir)
```

### 1.5 The mount

Four docstring lines in the file contain the single character U+2192 (RIGHTWARDS ARROW): the lines marked `[U+2192]` below. In this ASCII text each is written `->`. Match the file's character, and do not copy the marker.

SEARCH:
```python
    if _ui_dist.is_dir():
        from fastapi.staticfiles import StaticFiles
        from starlette.types import Scope

        class _CacheAwareStaticFiles(StaticFiles):
            """BF-281 (2026-05-13): emit ``Cache-Control`` headers so browsers
            don't serve a stale ``index.html`` from cache after the Vite bundle
            hash rotates.

            - ``index.html`` (and any ``/`` request that resolves to it) ->        [U+2192]
              ``no-cache`` so the browser revalidates each load and picks up
              the latest bundle filename.
            - Hashed asset files under ``assets/`` (``index-<hash>.js`` /
              ``index-<hash>.css``) -> ``immutable, max-age=31536000`` because   [U+2192]
              the hash changes whenever the content changes, so the cache is
              safe to keep forever.
            - Everything else -> default StaticFiles behavior.                      [U+2192]

            The May-12 -> May-13 stale-bundle incident (BF-279 + AD-738 silent      [U+2192]
            voice fallback) is the canonical case study — see
            ``DECISIONS.md`` AD-738 / BF-281 entries.
            """

            async def get_response(self, path: str, scope: Scope):  # type: ignore[override]
                response = await super().get_response(path, scope)
                _path_lower = path.lower()
                if _path_lower in ("", "/", "index.html"):
                    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
                elif _path_lower.startswith("assets/") and (
                    _path_lower.endswith(".js")
                    or _path_lower.endswith(".css")
                    or _path_lower.endswith(".woff")
                    or _path_lower.endswith(".woff2")
                ):
                    response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
                return response

        app.mount("/", _CacheAwareStaticFiles(directory=str(_ui_dist), html=True), name="hxi")
    else:
```
(The line `voice fallback) is the canonical case study` also contains U+2014 (EM DASH) where this text shows `—`. Match the file. Use the Read tool on `api.py:407-445` and copy the exact text into the edit.)

REPLACE:
```python
    if _ui_dist.is_dir():
        app.mount("/", CacheAwareStaticFiles(directory=str(_ui_dist), html=True), name="hxi")
    else:
```

## Section 2: `tests/test_bf1014_hxi_cache_policy.py` (new file)

```python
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
```

## Tests

| # | Test | Cases | Pins | B1 (base `f1ddf1d1` source), first failing line |
|---|---|---|---|---|
| T1 | `test_root_document_gets_no_cache` | 1 | `/` gets no-cache (the defect) | Fails at `api_module.create_app(runtime, ui_dist=dist)` in `_client`: `TypeError` (unexpected keyword) |
| T2 | `test_index_html_gets_no_cache` | 1 | Positive control | Same `TypeError` in `_client` |
| T3 | `test_hashed_assets_get_immutable` | 4 | Asset rows, all four extensions | Same `TypeError` in `_client` |
| T4 | `test_other_files_keep_starlette_default` | 5 | Negative controls: root `.js`, unhashed files, `.wasm`/`.ttf` | Same `TypeError` in `_client` |
| T5 | `test_head_requests_carry_the_policy` | 3 | The three live HEAD rechecks | Same `TypeError` in `_client` |
| T6 | `test_not_modified_response_keeps_the_policy` | 2 | 304 carries the policy (D3) | Same `TypeError` in `_client` |
| T7 | `test_html_mode_404_page_carries_no_policy` | 1 | 404 page carries none (D3) | Same `TypeError` in `_client` |
| T8 | `test_cache_policy_by_served_path` | 14 | Backslash, `.`, case, directory, nesting (D1, D2) | `AttributeError` at `api_module.hxi_cache_policy` |
| T9 | `test_class_applies_policy_to_the_parent_response` | 4 | Backslash form through the real class on any OS; status gate | `AttributeError` at `api_module.CacheAwareStaticFiles` |
| T10 | `test_hxi_dist_dir_is_the_repository_ui_dist` | 1 | Production default path | `AttributeError` at `api_module.HXI_DIST_DIR` |

These B1 rows show that the new seam is absent on the base. The mutation table is the behavioural evidence: M1 and M2 together restore the base's matching exactly, and each is killed on Linux and on Windows. The issue's probe and the live HEAD responses are the base-behaviour evidence.

Hosts: Linux CI shards and a fresh git worktree have no `ui/dist`; the Captain's main checkout has a built one. No test reads the repository's `ui/dist`, so each result above is the same on every host; only the way M9 is killed differs (see its row).

## Mutation table

| M | Edit that removes the change | Killed by |
|---|---|---|
| M1 | Drop `.replace("\\", "/")` | T8 (the 4 backslash rows that expect the immutable policy; the 2 that expect none stay green), T9 row 1, every OS; also T3, T5 row 3 and T6 row 2 on Windows |
| M2 | Remove `"."` from `_HXI_ROOT_DOCUMENTS` | T1, T5 row 1, T6 row 1, T8 row `.`, T9 row 2 |
| M3 | Remove `"index.html"` from `_HXI_ROOT_DOCUMENTS` | T2, T5 row 2, T8 rows `index.html` and `INDEX.HTML` |
| M4 | Drop `.lower()` | T8 rows `INDEX.HTML` and `Assets/Index-...CSS` |
| M5 | Drop `and response.status_code in (200, 304)` | T7, T9 rows 3 and 4 |
| M6 | Status gate `== 200` only | T6 (both rows) |
| M7a-d | Remove one of `.js` / `.css` / `.woff` / `.woff2` | T3 (that extension), T8 (that extension's row) |
| M8 | Drop `served.startswith("assets/")` | T4 row `/sw.js`, T8 row `sw.js` |
| M9 | `_ui_dist = HXI_DIST_DIR` (injection ignored) | Which cases fail depends on whether the default dist is built, not on the OS. None built (the Linux shards, a fresh worktree): the fallback page or a 404 answers and all 17 cases of T1-T7 fail. Built (the Captain's main checkout): the real dist answers and 14 of the 17 fail: T1, T2, T4's `sw.js`, manifest and icon rows and T7 on a body; T3, T4's `.wasm` and `.ttf` rows, T5 row 3 and T6 row 2 on a 404 for the temporary dist's hashed file. T5 rows 1-2 and T6 row 1 assert status and header only and pass |
| M10 | Mount with `html=False` | T1, T5 row 1, T6 row 1 (`/` is a directory: 404) |
| M11 | Mount plain `StaticFiles` instead of `CacheAwareStaticFiles` | T1, T2, T3, T5, T6 |
| M12 | Change `HXI_DIST_DIR` (e.g. one `.parent` fewer) | T10 |
| M13 | Change either policy string in `api.py` | T1-T3, T5, T6, T8, T9 (the tests write the strings out) |

## Focused check (Builder, after Section 2; `-n 0`)

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest -n 0 -q tests/test_bf1014_hxi_cache_policy.py tests/test_bf305_data_static_mount.py tests/test_api_system.py tests/test_ad1346_admission_service.py tests/test_ad1346_admission_effect_census.py tests/test_ad1346_admission_egress_census.py tests/test_layer_boundaries.py
d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check
```

How the set was enumerated:
- **The new file.**
- **The BF-305 block (Section 1.4):** `test_bf305_data_static_mount.py`.
- **A representative `create_app` importer:** `test_api_system.py`. 96 test files import `create_app`, enumerated with `Grep "from probos\.api import|import probos\.api\b|probos\.api\.create_app" tests`. The positional call, every route and every middleware are unchanged, so the remaining 94 are left to the broad gate.
- **Tests that read `api.py` text:** `test_ad1346_admission_service.py:624-684` reads `probos/api.py`. The new code names neither `admission` nor `admission_service`.
- **Import-set scanners that list `starlette`:** the effect census (`tests/fixtures/ad1346_effect_census.py:172-176`) and its users `test_ad1346_admission_effect_census.py` and `test_ad1346_admission_egress_census.py`. `starlette` is already a member of that set.
- **Layer rules:** `test_layer_boundaries.py`. `probos.api` is a top-level core module, always allowed (`:169`).
- **Architecture fitness:** `srp-size` gates only `ClassDef` bodies (`check_architecture_principles.py:187-188`). The new class has one method. `docs/development/architecture-baseline.yaml` has no row for `probos.api` (Grep `api\.py|"api"`: 0 matches).

## Diff Reviewer: properties to verify

1. **Same served bytes.** `create_app(runtime)` with no `ui_dist` serves exactly what the base served: same directory, `html=True`, mount path `/`, name `hxi`, the fallback page when the dist is absent.
2. **Only the policy header changes.** The new policy is set only on a response whose status is 200 or 304, before it is serialized. One removal is deliberate (D3): a redirect or the `html=True` 404 page for a policy-matching path no longer carries the base's policy (on POSIX the base marked that 404 immutable for a year). No other header, status or body changes.
3. **Policy coverage.**
   - `hxi_cache_policy` returns `HXI_NO_CACHE` for exactly `.` and `index.html` (any case, either separator).
   - It returns `HXI_IMMUTABLE` for exactly the paths under `assets/` ending in the four extensions.
   - It returns None for everything else.
4. **Policy strings.** The two strings are byte-identical to the base strings.
5. **Imports.** No new third-party dependency. The new imports are `fastapi.responses.Response`, `fastapi.staticfiles.StaticFiles` and `starlette.types.Scope`; `starlette` is already imported by `src`.
6. **Tests stay isolated.**
   - No test reads or writes the repository's `ui/dist`.
   - No test relies on order or on another test's state.
   - The `StaticFiles.get_response` patch in T9 is undone by pytest's `monkeypatch` after each case.
7. **BF-305 unchanged.** The data mounts register in the same order, before the `/` mount.
8. **ASCII only.** The new code and docstrings are ASCII.

## Production-code claims the Builder must re-check before editing

- `api.py:374`, `:389-392`, `:407-445`, `:115-118` and `:18-22` match the SEARCH blocks.
- Starlette `get_path` is still `staticfiles.py:107` (`os.path.normpath(os.path.join(*route_path.split("/")))`).
- `__main__.py:880` is still the only production `create_app` call.

## Tracker templates

PROGRESS.md (top of the dated entries):
```
**BF-1014 (2026-12-DD), #1902 -- the HXI cache policy of BF-281 reaches "/" on every OS and the hashed assets on Windows; #1902 stays open until the live recheck.**
- **Change.** `src/probos/api.py`: `hxi_cache_policy` reads the path `StaticFiles.get_path` gives (`.` for `/`, backslashes on Windows) with `/` as the separator and ignoring case; `CacheAwareStaticFiles` (now module level) sets `no-cache, no-store, must-revalidate` on `/` and `/index.html` and `public, max-age=31536000, immutable` on `assets/*.js|css|woff|woff2`, only on a 200 or 304; `create_app(runtime, *, ui_dist=None)` serves `ui_dist` or `HXI_DIST_DIR`. Before, `/` got no `Cache-Control` on any OS and hashed assets got none on Windows, so a browser could reuse a stale root document after a `ui/` rebuild. Tests mount a temporary dist through the real `create_app` and check the backslash form on every OS (`tests/test_bf1014_hxi_cache_policy.py`). Contract `prompts/bf-1014-hxi-cache-policy.md`.
- **Not done.** The Captain restarts the vessel; the orchestrator then sends `HEAD /` (expects `no-cache, no-store, must-revalidate`), `HEAD /index.html` (same) and `HEAD /assets/<current index-*.js>` (expects `public, max-age=31536000, immutable`) to port 18900 and records the headers on #1902.
```

DECISIONS.md (top of the BF entries):
```
### BF-1014 -- the HXI cache policy matches the path Starlette serves, on every OS (2026-12-DD, #1902)

- *Scope.* `src/probos/api.py` (`HXI_DIST_DIR`, `HXI_NO_CACHE`, `HXI_IMMUTABLE`, `hxi_cache_policy`, `CacheAwareStaticFiles`, `create_app`'s `ui_dist`) and `tests/test_bf1014_hxi_cache_policy.py`. Contract `prompts/bf-1014-hxi-cache-policy.md`.
- *Match the served path, not the URL.* `StaticFiles.get_path` returns `os.path.normpath` of the route path: `.` for `/` and backslashes on Windows. The policy reads backslashes as separators on every OS (a POSIX file name with a literal backslash is never in a Vite build) and treats `.` and `index.html` as the root document. Rejected: replacing only where `os.sep` is a backslash (untestable on a Linux host without patching `os.sep`); keying on the URL (it follows the request text, not the file served); overriding `get_path` (it changes which file is served); a middleware (a second place that decides caching).
- *Only on 200 or 304.* A 304 carries the policy as the 200 would; the `html=True` 404 page and a redirect carry none, so a missing hashed URL is never cached for a year.
- *Injected directory.* `create_app` takes `ui_dist` (default `HXI_DIST_DIR`), so a test serves a temporary dist through the real app.
- *Extensions unchanged.* `.js`, `.css`, `.woff`, `.woff2`; the hashed `.wasm` and `.ttf` under `assets/` keep Starlette's default (not part of this change; the wave's follow-up records it).
```

PR text must state: #1902 stays open until the Captain restarts the vessel and the orchestrator's three HEAD requests to port 18900 return:

| Request | Expected `Cache-Control` |
|---|---|
| `HEAD /` | `no-cache, no-store, must-revalidate` |
| `HEAD /index.html` | `no-cache, no-store, must-revalidate` |
| `HEAD /assets/<current index-*.js>` | `public, max-age=31536000, immutable` |

## What This Does NOT Change

- The two policy strings, and the extension list.
- The BF-305 `/data/silero-vad` and `/data/whisper` mounts (only their redundant local import goes).
- The fallback page when no dist exists.
- `ui/public/sw.js` (its own caching rules).
- `__main__.py`'s `create_app(runtime)` call.
- Any router, middleware or route order.
- Any other `Cache-Control` set in `src/probos/routers/`.

## Acceptance Criteria

- `GET /` and `GET /index.html` return `no-cache, no-store, must-revalidate`.
- `GET /assets/<hash>.js`, `.css`, `.woff` and `.woff2` return `public, max-age=31536000, immutable`.
- Every other path keeps Starlette's default (T1-T5, T8).
- The same tests pass on Linux and on Windows. T8 and T9 pin the Windows path form on any host.
- 304 responses carry the policy. The `html=True` 404 page carries none (T6, T7, T9).
- Every mutant in the mutation table is killed.
- The focused check and `scripts/check_architecture_principles.py --check` pass.
- After the merge the Captain restarts the vessel. #1902 stays open until the three HEAD requests above return the expected headers.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## Verified Against Codebase (2026-12-06, base `f1ddf1d1`)

```
Read src/probos/api.py:1-30, :38-55, :112-123, :200-211, :366-455
  13: from pathlib import Path
  18-20: fastapi imports (FastAPI, Request, WebSocket; CORSMiddleware; JSONResponse)
  115: def create_app(runtime: Any) -> FastAPI:
  203: app.add_middleware(CORSMiddleware, ...)   (only middleware)
  374: _ui_dist = Path(__file__).resolve().parent.parent.parent / "ui" / "dist"
  389-392: if _data_dir is not None: / from fastapi.staticfiles import StaticFiles / / _data_dir = Path(_data_dir)
  407-444: the nested class and the mount; 433 the root tuple; 435-441 the assets rule
  448: @app.get("/") (fallback, else branch only)
wc -l src/probos/api.py -> 461
Read d:/ProbOS/.venv/Lib/site-packages/starlette/staticfiles.py:20-189, :205-224 (__version__ 1.3.1)
  22-36: NotModifiedResponse (status 304; keeps cache-control from the FileResponse)
  107: return os.path.normpath(os.path.join(*route_path.split("/")))
  130-152: file, directory+index (RedirectResponse at 144), 404.html FileResponse at 151, HTTPException(404) at 152
  156-157: lookup_path rejects paths starting with "/" or "\\"
  210-213: if-none-match compared with the FileResponse etag
Grep starlette/responses.py "206" -> 404, 432 (sent in __call__; status_code stays 200 before)
Grep fastapi/staticfiles.py -> 1: from starlette.staticfiles import StaticFiles as StaticFiles
Grep src "create_app\(" -> api.py:115, __main__.py:880
Grep pyproject.toml -> 50: "fastapi>=0.115"; 181: asyncio_mode = "auto"; 196: addopts = "-n 16 --dist=loadfile"
Grep scripts/check_architecture_principles.py -> 160-165 gating categories; 187-188 SRP_MAX_BODY_LINES 500, SRP_MAX_DIRECT_METHODS 15; 1194-1215 --check
Read tests/test_bf305_data_static_mount.py (create_app with MagicMock runtime and _data_dir = tmp_path)
Read tests/test_ad1346_admission_service.py:605-685 (reads every src file; api.py in never_gated)
Read tests/fixtures/ad1346_effect_census.py:150-199 (172-176: "starlette" in IMPORTS_WITHOUT_PRIMITIVE)
Grep tests/test_layer_boundaries.py -> 169: top-level core module always allowed
Read ui/public/sw.js (network-first fetch for /, /index.html, /assets/*)
Glob D:/ProbOS/ui/dist/assets/*.{wasm,ttf} -> codicon-MIjLT6Vj.ttf, ort-wasm-simd-threaded-B92PF46Y.wasm, ort-wasm-simd-threaded.asyncify-CxOG5pUO.wasm
```

## Absence Verified (2026-12-06)

```
CLAIM: no test builds the HXI mount or names its policy strings
RUN:   Grep tests "_CacheAwareStaticFiles|_ui_dist|ui/dist|ui\" / \"dist|name=\"hxi\"|max-age=31536000|no-cache, no-store|hxi_fallback"
FOUND: no matches
HOLDS: yes

CLAIM: no second StaticFiles subclass or path-shape consumer in src
RUN:   Grep (repo, *.py) "class \w+\((\w+\.)?StaticFiles\)"; Grep src "\.mount\(|staticfiles"; Grep src "[\"']assets/|index\.html"
FOUND: api.py:411 only; mounts api.py:401 (BF-305, plain StaticFiles, no header logic) and :444; mcp_apps/game_app.py index.html reads are disk reads, not HTTP paths
HOLDS: yes

CLAIM: no other route answers GET "/"
RUN:   Grep src/probos "\.(get|api_route|head)\(\s*[\"']/[\"']"
FOUND: api.py:448 (fallback, else branch only)
HOLDS: yes

CLAIM: no baseline row for probos.api in the architecture baseline
RUN:   Grep docs/development/architecture-baseline.yaml "api\.py|\"api\""
FOUND: 0
HOLDS: yes

CLAIM: no test introspects create_app's signature
RUN:   Grep tests "signature\(.*create_app|create_app\.__|create_app = |patch\([\"']probos\.api\.create_app"
FOUND: test_ad1341_s1_reset_and_erase.py:153 replaces it with `lambda runtime: None` (positional call; unaffected)
HOLDS: yes

CLAIM: the test file and contract names are free
RUN:   Glob {tests/test_bf1014*,prompts/bf-1014*}
FOUND: none
HOLDS: yes
```

## Check again at build time

- The SEARCH blocks still match `api.py` (another lane may have edited it). Re-read `api.py:405-446` and copy its exact characters (U+2192, U+2014) into the edit.
- The installed Starlette version, and that `get_path` and `get_response` keep the shapes cited. If `get_path` stops using `normpath`, T8 and T9 still pin the policy, but say so in the PR.
- `create_app` has still only the one production caller.
- The live asset name for the post-merge recheck is the entry script that the served root document names (it changes per build); `D:\ProbOS\ui\dist` is the Captain's checkout and is not read.
- **Checked at build time (the orchestrator, 2026-12-07, main `c2174fbd`).** `src/probos/api.py` is the same blob (`1713f2f01c21`) at `f1ddf1d1`, `f27d46aa` and `c2174fbd`, and the five SEARCH blocks of Section 1 each match it once (the oracle emit of the real-character copy gives the blob `213f19fd3f70`). Starlette is 1.3.1: `get_path` is `staticfiles.py:101` and returns `os.path.normpath(os.path.join(*route_path.split("/")))` at :107; the `html=True` 404 lookup is at :149. `create_app` has one production caller, `src/probos/__main__.py:880`; `git diff --stat f1ddf1d1 c2174fbd` is empty for every other file the focused check names, and for `__main__.py` it is S4's reset-tier change (3 insertions, 1 deletion), not the `create_app` call.
- **Decision (the orchestrator, 2026-12-07).** The hashed `.wasm` and `.ttf` item is not filed as an issue of its own: Backlog Burn-Down Mode consolidates findings that are not a security, data-integrity or blocking defect into the wave's one follow-up issue, with the item kept as its own checklist entry. The DECISIONS template line says so instead of naming an issue number. The recheck takes the asset name from the served root document (a Vite `index.html` names its entry script), so it does not read `D:\ProbOS\ui\dist`, which is the Captain's checkout.

## Prior Art and Blind Spots

- **Prior art.** This is a bug fix, so the `docs/research/reference-projects.md` review is skipped. One search:
  - `starlette-static-cache-control` (https://pypi.org/project/starlette-static-cache-control/0.1.1) adds one `cache_control` value per mount. Rejected: this mount needs two policies by path.
  - A FastAPI gist (https://gist.github.com/peterroelants/792e62172e086dfab19edb3ab63f594a) sets the header in `file_response`. Rejected: that hook does not see the served relative path.
  - No Starlette report of the Windows separator effect on `get_response` overrides was found.
  - Adopted: keep overriding `get_response` and normalize its `path`.
- **Service worker.** `ui/public/sw.js` fetches `/`, `/index.html` and `/assets/*` network-first, but its `fetch(event.request)` uses the browser HTTP cache. So the service worker does not stop a heuristic reuse of `/`; this header does. `no-store` does not affect the service worker's own Cache API copy, used offline only. No change.
- **Hashed `.wasm` and `.ttf` under `assets/`.** These three files (verified above) take Starlette's default, so they are revalidated rather than cached for a year. The issue's acceptance keeps the list. Considered, deferred: extending `_HXI_HASHED_EXTENSIONS` is kept as a checklist item of the wave's one follow-up issue (see the Decision under "Check again at build time").
- **`sw.js` takes the default.** Browsers check a service-worker script for updates without the HTTP cache by default. No change.
- **Conditional and range requests.** A 304 carries the policy (T6). A range response is a 200 at the point where the header is set, and Starlette sends 206 later, so it keeps the policy.
- **Directory index elsewhere.** `/icons/` or `/models/` with an `index.html` would get no policy (T8 row `icons\index.html`); the dist has none.
- **Live recheck caveat.** A browser or proxy that already holds the old `/` may keep reusing it until its heuristic lifetime ends. Before the recheck, the Captain hard-refreshes once after the restart.
