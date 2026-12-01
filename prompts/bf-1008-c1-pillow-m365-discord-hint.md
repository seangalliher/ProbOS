# #1905 C1 (BF-1008 residual findings F4, F7, F11): Pillow's pixel reader, the M365 verification URI, the Discord install hint

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-01

**File in the repository:** `prompts/bf-1008-c1-pillow-m365-discord-hint.md`. It is batch **C1** of #1905 (the closure plan of 2026-11-30), built after batch B2 of #1968 (B2a, then B2b) and before B3. It is gated alone.
**Status:** ready to build when C1's turn comes. **Owning issue:** #1905 (BF-1008 residual findings). **Number:** none allocated; C1 is a slice of #1905. Commit and PR text say `Refs #1905` and use no release word (`fix`, `close`, `resolve` never appear, even inside another word; say `update`, `repair`, `settle`).
**What it builds:** three small repairs, one per finding, each with its own patches and tests: F4 (`perception/supervisor.py`), F7 (`routers/auth_m365.py`), F11 (`channels/discord_adapter.py`).
**Base:** `afac1a75fecaa8ccdaac0dcbbafce3adbb86b57f` (tree `d06eaf1acec424eebd60c6f4c697c938b2037b75`, the merge of PR #1998). The base will move before the build (B2a and B2b edit `scripts/` and tests; the other lane edits speech code). None of the files below is in either B2 slice's file list; the orchestrator re-runs the SEARCH oracle at the real base, and a SEARCH that no longer matches exactly once is a hard stop. Blobs at this base:
- `src/probos/perception/supervisor.py` `e5a039203bc49fa0a4d6092834e181f67e621cde` (P-1)
- `src/probos/routers/auth_m365.py` `46dc45aae9bca700fb42389ae095858da181236d` (P-3 to P-5)
- `src/probos/channels/discord_adapter.py` `5987618796b36400feafadc6fda9b65ba46a5a95` (P-11)
- `tests/test_auth_m365.py` `ae7c5b88fcb6df2c45d2a2871b2dbf0315b89e88` (P-6 to P-9)
- `tests/test_m365_token_manager.py` `bd4dc017782c079a244a86f36680b004fa758ab1` (P-10a, P-10b)
- `tests/test_m365_security_baseline.py` `ee9f3b252e2b0d7286585e4926089a35c8fc3bf4` (P-10c, P-10d)
- `PROGRESS.md` `a7ad3c5ee5959c247e03a0b4852a9cb9d5ca6517` (P-13), `DECISIONS.md` `123e47150d1e71402aeffb8146128e771b715d57` (P-14)
- new: `tests/test_bf1008_c1_residual_repairs.py` (P-2, P-12)

**Estimated tests:** `tests/test_auth_m365.py` 5 at the base, **9 collected** after (one edited, three new functions, one with 2 cases); `tests/test_bf1008_c1_residual_repairs.py` **2** (new); `tests/test_m365_token_manager.py` and `tests/test_m365_security_baseline.py` unchanged in count (mock data only).
**Line endings:** every edited file is `i/lf w/crlf` (`git ls-files --eol`). The blocks below are LF: match after normalising. `auth_m365.py` has 23 whitespace-only lines (`^ +$`); no SEARCH below contains a blank line of that file. All text in the blocks is ASCII.

---

## 1. Problem

- **F4.** `_ahash_jpeg_bytes` reads pixels with `list(img.getdata())` (`src/probos/perception/supervisor.py:369`). Pillow 13.0.0 (the venv and `uv.lock:2771-2772`) marks `Image.getdata` deprecated with removal in Pillow 14 (`deprecate("Image.Image.getdata", 14, "get_flattened_data")`, `.venv/Lib/site-packages/PIL/Image.py:1536`). After removal the call raises `AttributeError`; `PerceptualHashStrategy.evaluate` catches it and logs "aHash failed; defaulting to throttle-only for this frame" (`supervisor.py:72-77`), so every frame would silently lose its novelty check.
- **F7.** `POST /auth/m365/authorize` returns `"verification_uri": flow["verification_url"]` (`src/probos/routers/auth_m365.py:72`). MSAL passes the device-code response through unchanged (`msal/oauth2cli/oauth2.py:387`, `flow = json.loads(resp.text)`; msal 1.39.0, `uv.lock:2073-2074`), and Microsoft's v2 device authorization response documents `verification_uri`, not `verification_url` (Microsoft identity platform, "OAuth 2.0 device authorization grant", response table). With only `verification_uri` present, the `KeyError` is caught by the route's `except Exception` (`:77-82`): 500 "M365 authentication failed.", after the flow was already stored (`:59-64`). The same blanket handler also swallows the route's own `HTTPException(500, "Failed to initiate device-code flow.")` (`:52-56`, `HTTPException` is an `Exception`), so that detail never reaches a caller. Five test mocks use the undocumented key (section 13).
- **F11.** The adapter's import-failure hint says `uv add 'discord.py>=2.0'` (`src/probos/channels/discord_adapter.py:78-79`), below the `discord` extra's floor `discord.py>=2.7.1` and without its `aiohttp>=3.14.4` security floor (`pyproject.toml:108-111`). The CLI's hint already says `uv sync --extra discord` (`src/probos/__main__.py:899`).

## 2. Solution

| Finding | Change | Reach |
|---|---|---|
| F4 | `pixels = img.get_flattened_data()`. Pillow 13.0.0's `get_flattened_data` returns `tuple(self.im)` where `getdata` returned `self.im` (`Image.py:1541`, `:1559`), and the old line wrapped that in `list(...)`: the same pixels in the same order, so the hash value is unchanged. | every vision frame (live) |
| F4 floor | none needed: `get_flattened_data` first shipped in Pillow 12.1.0 (release notes; PR #9292) and the core floor is `pillow>=13.0.0` (`pyproject.toml:77`), so no install that meets the floor lacks it. No guarded fallback. | - |
| F7 | `verification_uri = flow.get("verification_uri") or flow.get("verification_url")`, checked before the flow is stored; neither present (or empty) answers `HTTPException(502, "M365 device-code response had no verification URI.")` and logs a WARNING naming the response's keys only. A new `except HTTPException: raise` ahead of `except Exception` lets the 502 out. The missing-`user_code` branch gains a keys-only WARNING (the blanket handler's `logger.exception` no longer covers it) and now reaches the caller with its own detail, still 500. | live M365 sign-in |
| F7 mocks | the five `verification_url` mocks become `verification_uri`. | tests |
| F11 | the hint names `uv sync --extra discord`, the CLI's wording. | operator log line |

The 502 matches the codebase's upstream-fault shape: a plain-string `detail` (`routers/connectors.py:70`, `:72`, "Microsoft Graph unreachable"), and the MCP device-code route's refusal of a response without `verification_uri` (`integrations/mcp_bridge/mcp_oauth.py:158-163` raises `McpOAuthError("device_authorization_invalid")`, default status 502, `:45`; mapped to `HTTPException` at `routers/mcp_servers.py:820-821`, before its flow is stored at `:823`). Keys, never values, are logged: `device_code` is the poll secret (`mcp_oauth.py:129`).

**One commit** for the slice: three small repairs from one contract under one gate; the reviewer tells them apart by section, P-label and test name.

**Heavier designs rejected:** a suite-wide `filterwarnings = error::DeprecationWarning` (a third-party deprecation would redden gates the change did not cause; the warning check is scoped to the one call); a guarded `getattr(img, "get_flattened_data", None)` fallback (the floor already guarantees it); a typed response model for `/authorize` (no consumer reads it by name, section 14); a live device-code call to Microsoft (the fallback is right whichever key arrives, and it would need the Captain's M365 account).

## 3. Operation order and commit

| Step | Who | What |
|---|---|---|
| 1 | Builder | On the base, apply P-1 to P-12 in order. Each SEARCH occurs once (section 13). |
| 2 | Builder | Run the focused command (section 6). |
| 3 | Builder | Run the mutation campaign (section 7); record each changed file's sha256 first. |
| 4 | Builder | Apply P-13 and P-14, regenerate the AD ledger pair (section 9), commit with explicit paths: `#1905 C1: Pillow pixel reader, M365 verification URI, Discord install hint (Refs #1905)`. Run `git diff --cached --stat` first; stop on any unexpected file or one with more than 200 deletions. |
| 5 | Orchestrator | One consolidated focused check on the frozen candidate, then the Diff Reviewer (section 10), then the gate (section 8). |

## 4. Builder: may and may not

**May:** wrap long lines; adjust comment wording, keeping every fact; order the new tests within their files.

**May not:**
- change a status code, a `detail` text, a log level, the hint text or the pinned hash to make a test pass (a mismatch is a hard stop for the Architect, with the actual and expected values);
- add a `filterwarnings` entry to `pyproject.toml` or any `conftest.py`;
- edit any file outside the header's list (plus the ledger pair), or any existing test outside P-6 to P-10d;
- edit `src/probos/__main__.py`, `src/probos/integrations/m365_token_manager.py`, `pyproject.toml` or `uv.lock`;
- commit a mutant, a `.mutbak` file or a measurement file; stage with `git add -A`.

A SEARCH that does not match exactly once is a hard stop.

## 5. Implementation

### Section 1: F4, the frame hash reads pixels without the deprecated call (`src/probos/perception/supervisor.py`, new test file)

**P-1** (`src/probos/perception/supervisor.py`, `_ahash_jpeg_bytes`)

SEARCH:
```
    img = Image.open(BytesIO(jpeg_bytes)).convert("L").resize((8, 8), Image.NEAREST)
    pixels = list(img.getdata())
```
REPLACE:
```
    img = Image.open(BytesIO(jpeg_bytes)).convert("L").resize((8, 8), Image.NEAREST)
    # #1905 C1 (F4): getdata() is deprecated since Pillow 12.1 and goes in Pillow 14.
    # get_flattened_data() returns the same pixels in the same order (as a tuple), so
    # the hash is unchanged; the core floor pillow>=13.0.0 has it.
    pixels = img.get_flattened_data()
```

**P-2** CREATE: `tests/test_bf1008_c1_residual_repairs.py` (the F11 test is added by P-12)
```python
"""#1905 C1 (BF-1008 residual findings F4 and F11).

F4: the vision supervisor's frame hash reads pixels without Pillow's deprecated
``getdata()``. F11: the Discord adapter's install hint names the discord extra.
"""

from __future__ import annotations

import warnings
from io import BytesIO

from PIL import Image

from probos.perception.supervisor import _ahash_jpeg_bytes


def _half_black_half_white_jpeg() -> bytes:
    # 64x64 greyscale: columns 0-31 black, 32-63 white. The edge lies on an 8x8 JPEG
    # block boundary, so every block is flat and decodes without ringing.
    img = Image.new("L", (64, 64), 0)
    img.paste(255, (32, 0, 64, 64))
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


# Bit i = row * 8 + column is set where the pixel is at least the mean of the 8x8
# thumbnail: columns 4-7 of every row, so each byte of the hash is 0xF0.
_EXPECTED_HASH = 0xF0F0F0F0F0F0F0F0


def test_c1_f4_ahash_is_pinned_and_raises_no_pillow_deprecation() -> None:
    jpeg = _half_black_half_white_jpeg()  # built outside the filter: only the hash is checked
    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        value = _ahash_jpeg_bytes(jpeg)
    assert value == _EXPECTED_HASH
```

Why the pin holds (read, not run): the 8x8 NEAREST thumbnail samples columns 4, 12, ..., 60 of the 64-wide image, so thumbnail columns 0-3 are black (about 0) and 4-7 white (about 255); the mean is about 127.5; `p >= avg` sets bits `8r+4` to `8r+7` for every row `r`. The edge at x = 32 is a JPEG block boundary, so each block decodes flat under any libjpeg; the value depends on no Pillow behaviour beyond the locked 13.0.0.

### Section 2: F7, the documented key first, and a 502 with context when there is none (`src/probos/routers/auth_m365.py`, `tests/test_auth_m365.py`, two mock files)

**P-3** (`src/probos/routers/auth_m365.py`, `authorize_m365_personal`, the response checks)

SEARCH:
```
        if "user_code" not in flow:
            raise HTTPException(
                status_code=500,
                detail="Failed to initiate device-code flow.",
            )
```
REPLACE:
```
        if "user_code" not in flow:
            # #1905 C1: this 500 now reaches the caller (the `except HTTPException`
            # below), so it logs here. Keys only: the response's values may hold secrets.
            logger.warning(
                "M365 device-code initiation returned no user_code; response keys=%s",
                sorted(flow),
            )
            raise HTTPException(
                status_code=500,
                detail="Failed to initiate device-code flow.",
            )
        # #1905 C1 (F7): Microsoft's v2 device-code response documents
        # `verification_uri`; `verification_url` is the older spelling. Neither is an
        # upstream fault (502), refused before the flow is stored. Keys only in the log:
        # `device_code` is the poll secret.
        verification_uri = flow.get("verification_uri") or flow.get("verification_url")
        if not verification_uri:
            logger.warning(
                "M365 device-code response has no verification_uri or "
                "verification_url; response keys=%s",
                sorted(flow),
            )
            raise HTTPException(
                status_code=502,
                detail="M365 device-code response had no verification URI.",
            )
```

**P-4** (`src/probos/routers/auth_m365.py`, the returned body)

SEARCH:
```
            "user_code": flow["user_code"],
            "verification_uri": flow["verification_url"],
```
REPLACE:
```
            "user_code": flow["user_code"],
            "verification_uri": verification_uri,
```

**P-5** (`src/probos/routers/auth_m365.py`, the route's handler)

SEARCH:
```
    except Exception:
        logger.exception("M365 device-code initiation error")
```
REPLACE:
```
    except HTTPException:
        raise
    except Exception:
        logger.exception("M365 device-code initiation error")
```

**P-6** (`tests/test_auth_m365.py`, imports)

SEARCH:
```
import pytest
from unittest.mock import MagicMock, AsyncMock, patch
```
REPLACE:
```
import logging

import pytest
from unittest.mock import MagicMock, AsyncMock, patch
```

**P-7** (`tests/test_auth_m365.py`, mock site 1 of 5, in `test_authorize_m365_success`)

SEARCH:
```
        "verification_url": "https://example.com/auth",
        "expires_in": 900,
```
REPLACE:
```
        "verification_uri": "https://example.com/auth",
        "expires_in": 900,
```

**P-8** (`tests/test_auth_m365.py`, the success test's assertion: the documented key alone)

SEARCH:
```
    assert "verification_uri" in data
```
REPLACE:
```
    assert data["verification_uri"] == "https://example.com/auth"
```

**P-9** (`tests/test_auth_m365.py`, the new tests after the file's last line)

SEARCH:
```
    assert "Unknown device_code" in response.json()["detail"]
```
REPLACE:
```
    assert "Unknown device_code" in response.json()["detail"]


_ROUTE_LOGGER = "probos.routers.auth_m365"


def _authorize_with_flow(client, mock_config, flow):
    """#1905 C1: post /authorize with MSAL's device-code response mocked as ``flow``."""
    mock_runtime = MagicMock()
    mock_runtime.config = mock_config
    mock_runtime._m365_device_flows = {}
    client.app.state.runtime = mock_runtime
    mock_app = MagicMock()
    mock_app.initiate_device_flow.return_value = flow
    with patch("msal.PublicClientApplication", return_value=mock_app):
        response = client.post("/auth/m365/authorize")
    return response, mock_runtime


@pytest.mark.parametrize(
    ("keys", "expected"),
    [
        pytest.param(
            {"verification_url": "https://old.example/auth"},
            "https://old.example/auth",
            id="url-only",
        ),
        pytest.param(
            {
                "verification_uri": "https://new.example/auth",
                "verification_url": "https://old.example/auth",
            },
            "https://new.example/auth",
            id="both-documented-wins",
        ),
    ],
)
def test_authorize_m365_verification_key_fallback(client, mock_config, keys, expected):
    """#1905 C1 (F7): the older key still works; the documented key wins when both arrive."""
    flow = {"device_code": "dc", "user_code": "ABC123", **keys}
    response, runtime = _authorize_with_flow(client, mock_config, flow)
    assert response.status_code == 200
    assert response.json()["verification_uri"] == expected
    assert list(runtime._m365_device_flows) == ["dc"]


def test_authorize_m365_without_a_verification_uri_is_502(client, mock_config, caplog):
    """#1905 C1 (F7): neither key is an upstream fault, refused before the flow is stored."""
    flow = {"device_code": "dc-poll-secret", "user_code": "WDJB-MJHT", "expires_in": 900, "interval": 5}
    with caplog.at_level(logging.WARNING, logger=_ROUTE_LOGGER):
        response, runtime = _authorize_with_flow(client, mock_config, flow)
    assert response.status_code == 502
    assert response.json()["detail"] == "M365 device-code response had no verification URI."
    assert runtime._m365_device_flows == {}
    records = [r for r in caplog.records if r.name == _ROUTE_LOGGER]
    assert [r.levelno for r in records] == [logging.WARNING]
    message = records[0].getMessage()
    assert "verification_uri" in message and "device_code" in message
    assert "dc-poll-secret" not in caplog.text and "WDJB-MJHT" not in caplog.text


def test_authorize_m365_without_user_code_keeps_its_500(client, mock_config, caplog):
    """#1905 C1: the existing refusal reaches the caller with its own detail, logged by key."""
    flow = {"error": "invalid_client", "error_description": "AADSTS700016 secret-ish text"}
    with caplog.at_level(logging.WARNING, logger=_ROUTE_LOGGER):
        response, runtime = _authorize_with_flow(client, mock_config, flow)
    assert response.status_code == 500
    assert response.json()["detail"] == "Failed to initiate device-code flow."
    assert runtime._m365_device_flows == {}
    records = [r for r in caplog.records if r.name == _ROUTE_LOGGER]
    assert [r.levelno for r in records] == [logging.WARNING]
    assert "no user_code" in records[0].getMessage()
    assert "AADSTS700016" not in caplog.text
```

**P-10a** (`tests/test_m365_token_manager.py`, mock site 2 of 5, `test_acquire_token_device_code_flow_success`)

SEARCH:
```
        "verification_url": "https://example.com/auth",
        "expires_in": 900,
```
REPLACE:
```
        "verification_uri": "https://example.com/auth",
        "expires_in": 900,
```

**P-10b** (`tests/test_m365_token_manager.py`, mock site 3 of 5, `test_acquire_token_device_code_flow_no_access_token`)

SEARCH:
```
        "verification_url": "https://example.com/auth",
    }
```
REPLACE:
```
        "verification_uri": "https://example.com/auth",
    }
```

**P-10c** (`tests/test_m365_security_baseline.py`, mock site 4 of 5, `test_no_credentials_logged_on_auth_failure`): the same SEARCH and REPLACE as P-10b.

**P-10d** (`tests/test_m365_security_baseline.py`, mock site 5 of 5, `test_token_not_logged_on_success`): the same SEARCH and REPLACE as P-10a.

`M365TokenManager.acquire_token_device_code_flow` reads only `user_code` from the flow (`src/probos/integrations/m365_token_manager.py:65-66`), so P-10a to P-10d change mock fidelity, not an outcome: those four tests pass at the base and after.

### Section 3: F11, the hint names the discord extra (`src/probos/channels/discord_adapter.py`, the new test file)

**P-11** (`src/probos/channels/discord_adapter.py`, `DiscordAdapter.start`)

SEARCH:
```
                "discord.py failed to load: %s. Install/fix with: "
                "uv add 'discord.py>=2.0'", exc
```
REPLACE:
```
                "discord.py failed to load: %s. Install/fix with: "
                "uv sync --extra discord", exc
```

**P-12** (`tests/test_bf1008_c1_residual_repairs.py`, after P-2; two SEARCH/REPLACE pairs in the new file)

SEARCH:
```
import warnings
from io import BytesIO

from PIL import Image

from probos.perception.supervisor import _ahash_jpeg_bytes
```
REPLACE:
```
import logging
import sys
import warnings
from io import BytesIO
from unittest.mock import MagicMock

from PIL import Image

from probos.channels.discord_adapter import DiscordAdapter
from probos.config import DiscordConfig
from probos.perception.supervisor import _ahash_jpeg_bytes
from probos.runtime import ProbOSRuntime
```

SEARCH:
```
        value = _ahash_jpeg_bytes(jpeg)
    assert value == _EXPECTED_HASH
```
REPLACE:
```
        value = _ahash_jpeg_bytes(jpeg)
    assert value == _EXPECTED_HASH


_ADAPTER_LOGGER = "probos.channels.discord_adapter"


async def test_c1_f11_missing_discord_names_the_discord_extra(monkeypatch, caplog) -> None:
    monkeypatch.setitem(sys.modules, "discord", None)  # `import discord` raises ImportError
    adapter = DiscordAdapter(
        MagicMock(spec=ProbOSRuntime), DiscordConfig(enabled=True, token="fake-token")
    )
    with caplog.at_level(logging.ERROR, logger=_ADAPTER_LOGGER):
        await adapter.start()
    messages = [r.getMessage() for r in caplog.records if r.name == _ADAPTER_LOGGER]
    assert len(messages) == 1
    assert "uv sync --extra discord" in messages[0]
    assert "uv add" not in messages[0]
```

(`asyncio_mode = "auto"`, `pyproject.toml:181`, so the async test needs no marker; `MagicMock(spec=ProbOSRuntime)` follows `tests/test_discord_adapter.py:126-127`.)

## 6. Tests (named) and the focused command

| Test | Property | Fails at the base (by reading) | Kills |
|---|---|---|---|
| `test_c1_f4_ahash_is_pinned_and_raises_no_pillow_deprecation` | same hash, no `DeprecationWarning` from the call | yes: `getdata()` warns (`Image.py:1536`), which the filter turns into an error | C1-M1, C1-M2 |
| `test_authorize_m365_success` (edited) | the documented key alone gives 200 and its value | yes: `KeyError` -> 500 | C1-M3 |
| `test_authorize_m365_verification_key_fallback[url-only]` | the older key alone still works | no: preserved behaviour | C1-M4 |
| `test_authorize_m365_verification_key_fallback[both-documented-wins]` | the documented key wins | yes: the base returns the `url` value | C1-M5 |
| `test_authorize_m365_without_a_verification_uri_is_502` | 502 with its detail, no flow stored, one WARNING with keys and no values | yes: `KeyError` -> 500, flow stored, ERROR record | C1-M6 to C1-M9 |
| `test_authorize_m365_without_user_code_keeps_its_500` | 500 with its own detail, one WARNING, no values | yes: detail "M365 authentication failed." and an ERROR record | C1-M8, C1-M10 |
| `test_c1_f11_missing_discord_names_the_discord_extra` | the hint names `uv sync --extra discord`, not `uv add` | yes: the base hint | C1-M11 |

Counts: `tests/test_auth_m365.py` 5 -> 9; `tests/test_bf1008_c1_residual_repairs.py` 2; P-10a to P-10d change no count.

**Focused command** (Builder after section 5; orchestrator on the frozen candidate):
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1008_c1_residual_repairs.py tests/test_auth_m365.py tests/test_m365_token_manager.py tests/test_m365_security_baseline.py tests/test_discord_adapter.py tests/test_ad742d_pluggable_supervisor.py tests/test_ad733a_vision_consumer.py tests/test_bf666_force_describe_cache_expiry.py tests/test_ad1184_ad_ledger.py -q -n 0 -p no:randomly
```
Expected: all pass; the two counted files collect 9 and 2. The supervisor files are `_ahash_jpeg_bytes`' consumers through `PerceptualHashStrategy` (section 13); `tests/test_discord_adapter.py` builds the adapter; `tests/test_ad1184_ad_ledger.py` checks the regenerated ledger pair.

## 7. Mutation rows

The Architect did not run these (a drafting call, no pytest). Mutate one line in place, keeping a `.mutbak`, run the first two files of the focused command, and restore. A cell names the tests the row is expected to fail. **One campaign of record:** record the sha256 of the seven changed or created files first (three sources, four test files); if the committed files match, the orchestrator does not repeat it.

| Row | Mutant | Killed by (at least) |
|---|---|---|
| C1-M0 | none | all pass (2 and 9) |
| C1-M1 | P-1: `pixels = img.get_flattened_data()` becomes `pixels = list(img.getdata())` | the F4 test (the filtered `DeprecationWarning`) |
| C1-M2 | P-1: `pixels = img.get_flattened_data()` becomes `pixels = img.get_flattened_data()[::-1]` | the F4 test (the hash becomes `0x0F0F0F0F0F0F0F0F`) |
| C1-M3 | P-3: `flow.get("verification_uri") or flow.get("verification_url")` becomes `flow.get("verification_url")` | `test_authorize_m365_success`, `[both-documented-wins]` |
| C1-M4 | P-3: the same expression becomes `flow.get("verification_uri")` | `[url-only]` |
| C1-M5 | P-3: the same expression becomes `flow.get("verification_url") or flow.get("verification_uri")` | `[both-documented-wins]` |
| C1-M6 | P-3: `if not verification_uri:` becomes `if False:` | the 502 test (200 with `None`) |
| C1-M7 | P-3: `status_code=502` becomes `status_code=500` | the 502 test |
| C1-M8 | P-5: delete `except HTTPException:` and its `raise` | the 502 test and the 500 test (500 "M365 authentication failed.", ERROR record) |
| C1-M9 | P-3, the 502 branch's log: `sorted(flow),` becomes `flow,` | the 502 test (`dc-poll-secret` in the log) |
| C1-M10 | P-3: delete the user_code branch's `logger.warning(...)` call | the 500 test (no WARNING record) |
| C1-M11 | P-11: `"uv sync --extra discord", exc` becomes `"uv add 'discord.py>=2.0'", exc` | the F11 test |

Not a row: `get_flattened_data()` against `list(get_flattened_data())` (equivalent: a tuple serves `sum` and `enumerate` alike). The "before the flow is stored" order is pinned by `runtime._m365_device_flows == {}` in the 502 test; a reorder is a multi-line edit, not a one-line mutant.

## 8. Gate and completion (C1, alone)

The orchestrator runs every step, after the slice is reviewed and committed and `main` is merged in.

1. **One broad gate, without a flag**, as every per-change gate runs:
   `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1008-c1 --receipt logs/gates/bf-1008-c1.receipt.json`
   with the worker count the orchestrator's **Gate workers** rule (`.github/agents/orchestrator.agent.md`) gives on the host's commit charge, recorded in the gate report. Accept only exit 0, a valid receipt, `failed_nodeids == []` and `tested_tree` equal to `git rev-parse HEAD^{tree}`.
2. **Then** push one PR (`Refs #1905`, no release word). **#1905:** F4, F7 and F11 are ticked when C1 merges; the orchestrator also notes on #1905 the deferred `--inexact` point (section 15, item 3).
3. **No vessel restart is needed for the tests;** the repaired route, hash and hint take effect at the Captain's next restart after the merge.

## 9. Tracking

**P-13** (`PROGRESS.md`; the SEARCH is the `#1905 F5` heading line alone, so the C1 entry lands directly above its neighbour whatever B2a and B2b add above it)

SEARCH:
```
**#1905 F5 (2026-11-30), BF-1008 residual findings -- the two episodic recall tests no longer depend on the temp path's shape.**
```
REPLACE:
```
**#1905 C1 (2026-12-01), BF-1008 residual findings -- F4, F7 and F11: the vision hash reads pixels without Pillow's deprecated call, the M365 sign-in route reads Microsoft's documented key, and the Discord hint names the extra.**
- **F4.** `_ahash_jpeg_bytes` (`perception/supervisor.py`) reads pixels with `get_flattened_data()`; `getdata()` goes in Pillow 14, and without it every frame's novelty check would have fallen back to throttle-only. Same pixels, same hash; a test pins the hash of a fixed image and turns a `DeprecationWarning` from that call into an error, with no suite-wide filter.
- **F7.** `POST /auth/m365/authorize` returns `verification_uri` read from the response's `verification_uri`, else `verification_url`; with neither it answers 502 ("M365 device-code response had no verification URI.") without storing the flow and logs the response's keys, never its values. A response without `user_code` still answers 500, now with its own detail. Five test mocks use the documented key.
- **F11.** The Discord adapter's import-failure hint names `uv sync --extra discord` (floor `discord.py>=2.7.1`), not `uv add 'discord.py>=2.0'`. Contract `prompts/bf-1008-c1-pillow-m365-discord-hint.md`.

**#1905 F5 (2026-11-30), BF-1008 residual findings -- the two episodic recall tests no longer depend on the temp path's shape.**
```

**P-14** (`DECISIONS.md`, a new section directly above the `BF-1008 batch H` section, the newest BF-1008 section)

SEARCH:
```
### BF-1008 batch H -- desktop/: Node 22.12 or newer, electron-builder removed, then get-windows 10.0.0 and electron 45.5.0, one major version per slice, and vite 6.4.6 (2026-11-29, #1881)
```
REPLACE:
```
### #1905 C1 -- BF-1008 residual findings F4, F7 and F11: Pillow's pixel reader, the M365 verification URI and the Discord install hint (2026-12-01, #1905)

- *Scope.* `perception/supervisor.py` (`_ahash_jpeg_bytes`), `routers/auth_m365.py` (`authorize_m365_personal`), `channels/discord_adapter.py` (the import-failure hint) and their tests. Contract `prompts/bf-1008-c1-pillow-m365-discord-hint.md`.
- *F4, the warning check is scoped to the call.* `get_flattened_data()` replaces `getdata()` (deprecated in Pillow 12.1, removed in 14) and returns the same pixels in the same order, so the hash is unchanged. The core floor `pillow>=13.0.0` already has it, so there is no fallback. The test turns `DeprecationWarning` into an error inside the one call: a suite-wide filter would redden gates for third-party deprecations the change did not cause.
- *F7, the documented key first; none is the upstream's fault.* The route reads `verification_uri` (Microsoft's v2 device-code response), then `verification_url`, and answers 502 when neither is present, before storing the flow, as the MCP device-code route refuses a response without `verification_uri` with 502. The log names the response's keys, never its values (`device_code` is the poll secret). An `except HTTPException: raise` lets the 502 through; it also lets the existing 500 for a response without `user_code` reach the caller with its own detail, which the blanket `except Exception` had replaced. No live call to Microsoft: the fallback is right whichever key arrives.
- *F11.* The hint names `uv sync --extra discord`, as the CLI's does, so it installs the extra's floors (`discord.py>=2.7.1`, `aiohttp>=3.14.4`). Left as is: an exact `uv sync` removes extras the operator did not name; the CLI's hint shares this, noted on #1905.
- *Reversal.* Revert the commit; no persisted format, config or route field changes.

### BF-1008 batch H -- desktop/: Node 22.12 or newer, electron-builder removed, then get-windows 10.0.0 and electron 45.5.0, one major version per slice, and vite 6.4.6 (2026-11-29, #1881)
```

No AD number appears in either hunk, so the ledger gains no row.

**The AD ledger pair** is regenerated, never hand-edited: `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`; then `--check` (exit 0); then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`. Expected to move: the `PROGRESS.md:<line>` and `DECISIONS.md:<line>` references below the two insertion points shift, and the snapshot's `captured_at`, `head` and `subject_count`. Anything else is a hard stop. `docs/development/roadmap.md`: none.

## 10. Diff Reviewer: properties to verify

- **(a) F4.** The only source change is the pixel read; the pinned hash is derived in section 5 (read it, do not trust it); the warning filter is inside `catch_warnings` around the one call, and no `filterwarnings` is added anywhere.
- **(b) F7 order and status.** `verification_uri` is preferred, `verification_url` is the fallback, and an absent or empty value answers 502 with the plain-string detail before `_m365_device_flows` is written; the returned body keeps its key name `verification_uri`.
- **(c) F7 handler.** `except HTTPException: raise` precedes `except Exception`; no other `HTTPException` in the route changes status; the missing-`user_code` 500 is the one disclosed behaviour change (its detail), and it logs.
- **(d) No secret in a log.** Both new WARNINGs log `sorted(flow)` (keys), never the flow or a value; the tests plant a `device_code`, a `user_code` and an error description and assert none is logged.
- **(e) Consumers.** Nothing in `src/`, `ui/`, `docs/` reads the `/authorize` body by name (section 14); `M365TokenManager` reads only `user_code`, so P-10a to P-10d change no outcome.
- **(f) F11.** The hint text only; `__main__.py:899` is unchanged.
- **(g) Scope.** No file outside the header's list and the ledger pair; trackers only as section 9 says.

## 11. What this does NOT change

`/auth/m365/complete`; `M365TokenManager`; the msal or Pillow versions, `pyproject.toml`, `uv.lock`; the other install hints (section 14); the strategies' degrade path in `supervisor.py:72-77`; `__main__.py`; any config, event or standing order.

## 12. Acceptance criteria

1. P-1 to P-14 each match once at the real base (orchestrator's oracle); the ledger regenerates with `--check` exit 0 and `tests/test_ad1184_ad_ledger.py` passes.
2. The focused command passes; `tests/test_auth_m365.py` collects 9 and `tests/test_bf1008_c1_residual_repairs.py` 2.
3. C1-M1 to C1-M11 are killed as section 7 says (the campaign of record).
4. Only the header's files and the ledger pair change; no `.mutbak` remains.
5. Section 8's gate passes, run by the orchestrator.
6. Section 10's properties hold.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Verified Against Codebase (2026-12-01, at `afac1a75`)

| Claim | Command | Hit |
|---|---|---|
| base, tree, blobs | `git rev-parse HEAD HEAD^{tree} HEAD:<each file>` | as in the header |
| line endings | `git ls-files --eol <the eight files>` | `i/lf w/crlf` for all |
| whitespace-only lines | grep `^ +\r?$` count in `auth_m365.py`, `supervisor.py` | 23, 0 |
| F4 call | grep `getdata\|get_flattened_data` in `src/` | `supervisor.py:369: pixels = list(img.getdata())` only |
| Pillow version | `uv.lock:2771-2772`; Glob `.venv/.../pillow-*.dist-info` | `name = "pillow"`, `version = "13.0.0"`; `pillow-13.0.0.dist-info` |
| Pillow floor | grep `pillow` in `pyproject.toml` | `:77: "pillow>=13.0.0"` |
| deprecation and removal | read `.venv/Lib/site-packages/PIL/Image.py:1519-1559` | `:1536 deprecate("Image.Image.getdata", 14, "get_flattened_data")`; `getdata` returns `self.im` (`:1541`), `get_flattened_data` `tuple(self.im)` (`:1559`) |
| `Image.NEAREST` does not warn | read `Image.py:147`, `:190-192` | a `Resampling` member, copied to module globals by a plain loop |
| degrade path | grep `_ahash_jpeg_bytes(\|except Exception` in `supervisor.py` | `:74` call, `:75` `except Exception`, `:77` "defaulting to throttle-only" |
| supervisor consumers | grep `perception.supervisor` in `tests/` | `test_ad733a_vision_consumer.py`, `test_ad733c1_force_describe.py`, `test_ad733c2_mode_controller.py`, `test_ad733c3_engage_endpoint.py`, `test_ad742d_pluggable_supervisor.py`, `test_bf666_force_describe_cache_expiry.py` |
| F7 read | read `auth_m365.py:15-82` | `:52-56` user_code 500 inside `try`; `:59-64` flow stored; `:72` `flow["verification_url"]`; `:77-82` `except Exception` -> 500 |
| MSAL passes the response through | read `msal/application.py:2546-2565`, `msal/oauth2cli/oauth2.py:362-391`; `uv.lock:2073-2074` | `flow = json.loads(resp.text)`; msal 1.39.0 |
| the 502 shape | grep `status_code=502` in `src/probos/routers/` | `connectors.py:70`, `:72`, `:103`, `:105` (plain string); `agents.py:770` (dict) |
| MCP device-code refusal | read `mcp_oauth.py:36-48`, `:150-164`; `mcp_servers.py:818-836` | `status: int = 502`; `device_authorization_invalid` without `verification_uri`; mapped before the flow is stored |
| the route is mounted | grep `auth_m365` in `src/` | `api.py:273`, `:320` |
| token manager reads no URI key | read `m365_token_manager.py:45-76` | reads `user_code` only; logs a fixed sentence |
| F7 mock sites (five) | grep `verification_ur[il]` over the repository | `test_m365_token_manager.py:40`, `:77`; `test_m365_security_baseline.py:41`, `:88`; `test_auth_m365.py:70` (the `verification_uri` hits are in MCP code and tests) |
| test fixtures | read `tests/test_auth_m365.py:1-103` | `client`, `mock_config`; `patch("msal.PublicClientApplication")`; 5 tests |
| F11 hint and floor | read `discord_adapter.py:72-81`; grep `discord` in `pyproject.toml` | `:79 "uv add 'discord.py>=2.0'"`; `:108-111` `discord = ["discord.py>=2.7.1", "aiohttp>=3.14.4"]` |
| the CLI's wording | grep `--extra discord` | `__main__.py:899` |
| logger names | grep `getLogger` in `discord_adapter.py`; `auth_m365.py:10` | `logging.getLogger(__name__)` in both |
| adapter test pattern | read `tests/test_discord_adapter.py:125-127` | `DiscordAdapter(MagicMock(spec=ProbOSRuntime), dc)` |
| async tests | grep `asyncio_mode` in `pyproject.toml` | `:181: asyncio_mode = "auto"` |
| tracker anchors | grep `^\*\*#1905 F5 \(2026-11-30\)`; `^### BF-1008 batch H` | `PROGRESS.md:26` (other hit in `prompts/`); `DECISIONS.md:25` |

**Each SEARCH occurs exactly once at the base** (grep, this worktree):
- P-1 `pixels = list(img.getdata())` (`supervisor.py:369`).
- P-3 `detail="Failed to initiate device-code flow."` (`auth_m365.py:55`); P-4 `"verification_uri": flow["verification_url"]` (`:72`); P-5 `logger.exception("M365 device-code initiation error")` (`:78`).
- P-6 `from unittest.mock import MagicMock, AsyncMock, patch` (`test_auth_m365.py:4`); P-8 `assert "verification_uri" in data` (`:82`); P-9 `assert "Unknown device_code"` (`:103`).
- P-7, P-10a, P-10d: multiline grep `"verification_url": "https://example.com/auth",\r?\n\s+"expires_in": 900,` counts 1 in each of `test_auth_m365.py`, `test_m365_token_manager.py`, `test_m365_security_baseline.py`.
- P-10b, P-10c: multiline grep `"verification_url": "https://example.com/auth",\r?\n    \}` counts 1 in each of `test_m365_token_manager.py`, `test_m365_security_baseline.py` (none in `test_auth_m365.py`).
- P-11 `uv add 'discord.py>=2.0'` (`discord_adapter.py:79`).
- P-2 and P-12: a new file; P-12's two SEARCH texts each occur once in P-2's text.
- P-13 and P-14 as in the table.

## 14. Absence Verified (2026-12-01)

| Claim | Run | Found | Holds |
|---|---|---|---|
| no other `getdata` caller | grep `getdata\|get_flattened_data` in `src/` and `tests/` | `supervisor.py:369` only | yes |
| no other reader of `verification_url` | grep `verification_ur[il]` over the repository (`logs/` excluded) | `auth_m365.py:72` in `src/`; the five mocks; tracker and prompt text | yes |
| nothing reads the `/authorize` body by name | grep `auth/m365` over the repository; grep `m365` in `ui/src`; Glob `desktop` at the root; grep `auth/m365\|verification_ur` in `docs/` | only the router and `tests/test_auth_m365.py` (and an archived prompt); `ui/` hits are `/api/connectors/m365/*` only (`ConnectorsSection.tsx:193`, `:207`); no `desktop/` match; nothing in `docs/` | yes |
| no test pins the Discord hint | grep `failed to load\|Install/fix\|uv add` in `tests/` | only `test_bf892_spawn_env.py:151`, `:170` (the dependency resolver's three installers, unrelated) | yes |
| no other hint names a wrong floor | grep `uv add\|pip install` in `src/`, and in `src/probos/channels/` | `slack_adapter.py:5` (`pip install probos[slack]`, the extra itself, no floor); `doctor/checks/extras_check.py:68-69` (generic `probos[<extra>]`); `routers/auth_m365.py:38` and `m365_token_manager.py:55` (`pip install msal`, a core dependency, `pyproject.toml:63`); `federation/transport.py:5` (pyzmq), `voice/wake_word_trainer.py:8`, `:62` (operator-installed `openwakeword[training]`); `doctor/checks/chroma_check.py:22` (reinstall); the rest are pip/uv machinery, not hints. None names a version floor; out of scope | yes |
| `test_bf1008_dependabot_config.py:288-289` is not a hint | read the lines | synthetic requirement lists for the aiohttp-ignore rule | yes |
| none of C1's tests is in the flake record | grep `auth_m365\|m365_token\|m365_security\|discord\|supervisor\|ad733\|ad742d` and every `"nodeid"` in `docs/development/gate-flake-record.json` | no match; the 23 node ids name other files | yes |
| no `filterwarnings` in the pytest config | grep `filterwarnings` in `pyproject.toml` | none | yes |

**Not verified (no command was run):** that the tests pass and the rows die as section 7 says (no pytest in a drafting call; C1-M0 is the Builder's first check); the pinned hash `0xF0F0F0F0F0F0F0F0` by execution (derived by reading in section 5); whether Microsoft's live endpoint today sends `verification_uri` or `verification_url` (not needed: both are handled; it would need the Captain's account); the listing of `site-packages` by shell (denied; Glob and Grep on the venv were used instead).

## 15. Prior Art and Blind Spots

Bug-fix repairs: no design search beyond the two primary sources, so `docs/research/reference-projects.md` was not consulted (no design analogue). Sources: Pillow 12.1.0 release notes (`getdata()` deprecated, `get_flattened_data()` added; https://pillow.readthedocs.io/en/stable/releasenotes/12.1.0.html), and Microsoft identity platform, OAuth 2.0 device authorization grant (the response lists `verification_uri`; https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-device-code). Blind spots:
1. **The `user_code` branch.** The new `except HTTPException: raise` changes that branch's `detail`; disclosed, tested and logged rather than left behind a handler that hid it.
2. **An empty `verification_uri`.** `or` falls through to `verification_url`, then to 502: an empty link is no link.
3. **`uv sync` is exact (considered, deferred).** `uv sync --extra discord` without `--inexact` removes extras the operator did not name; the CLI's hint at `__main__.py:899` has the same property. Changing both hints is a separate wording decision; the orchestrator notes it on #1905.
4. **The pinned image and libjpeg.** The edge sits on a block boundary, so the decoded pixels do not depend on the JPEG decoder's ringing.

## 16. Review history (append-only)

- **Draft (2026-12-01).** Drafted by `claude-architect` (headless) at `afac1a75`, as batch C1 of #1905 per the closure plan of 2026-11-30. Not run: pytest, the mutation rows, any script.
