# BF-1087: `SemanticKnowledgeLayer.stop()` releases its chromadb client (the C runtime's stdio table, 512 streams, is no longer drained four streams per start)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-16

**Status:** ready to build. **Issue:** #2173 (premise as corrected by the main lane's comment 7786579999, 21:37Z: the limit reached is the C runtime's stdio stream table, `_getmaxstdio()` 512 with 509 usable, not the 8,189 low-level descriptor table). **Base:** origin/main `d6785f9d74d1c1825a03dd44425d12a1d9e48edd` (2026-12-16, the merge of PR #2178, BF-1086).
**Decision:** option A of the Architect's read-only consult of 2026-12-16 21:35Z (inside the delegated envelope: it repairs a resource leak in the product and weakens no control). Option B (clear chromadb's shared-system cache from the tests) and option C (`_setmaxstdio(8192)`) are rejected; both would hide a product leak (Solution, rejected designs).
**Dependencies:** none for the code. Section 3 edits 14 entries of `docs/development/gate-flake-record.json` (and appends one sentence to a fifteenth) that the record-only commit A of this branch adds first (Revision 1); it runs only if those entries exist at build time (Section 3, first step).
**Estimated tests:** 6 new test functions in one new file; about 270 changed lines in 5 files (about 25 production, 170 test, 60 flake record, 15 trackers).
**Severity:** P2. It fails the last tests of a worker that runs the three records-store modules in one process (measured: those three modules in one process take the `fopen` capacity from 509 to 1), which is how a 3-worker night turns red and holds main's merge freeze. Product reach: one layer per runtime start (`startup/structural_services.py:63`), whose four streams stay held until the process ends; this contract does not enumerate in-process runtime restarts.
**License posture:** no new dependency; standard library only (`ctypes`, `sys`, `logging`).

## Section list (for the Builder brief)

| # | What | File | Size |
|---|---|---|---|
| 1 | `stop()` drops its references, then releases the client | `src/probos/knowledge/semantic.py` | about 25 lines: XS |
| 2 | Regression tests: spy, Windows stdio capacity, restart on one path | `tests/test_bf1087_semantic_layer_release.py` (new) | about 170 lines: S |
| 3 | The 14 entries of #2173 move to class C; one sentence is appended to the two-cause issue-1523 entry | `docs/development/gate-flake-record.json` | 14 entries x 4 fields and one sentence: S |
| 4 | Trackers | `PROGRESS.md`, `DECISIONS.md` | about 15 lines: XS |

**One Builder delegation, two phases.**
- **Phase A (the Builder, write only; nothing is run):** Sections 1 to 4 as written. Stop and report if Section 1 needs more than the one SEARCH/REPLACE below, or if Section 3's first check fails (then do Sections 1, 2 and 4 only).
- **Phase B (the orchestrator, under the host lock where marked):** the red-on-base check, the focused command, the verification run (lock), the mutation campaign, then the AD ledger pair (Tracking).

**Red-on-base check (phase B, first).** Run the new test file against the base's `semantic.py` (a scratch worktree at the base with only the new file copied in; never the shared stash). Expected on the base: S1, S2, S4 red; C1 red on Windows (the measured cycle leaves 4 streams); S3 and R1 green. Record the output in the build report. If S1 is green on the base, or R1 is red on the base, stop: a premise of this contract does not hold on this tree.

---

## Problem

- `SemanticKnowledgeLayer.start()` creates a `chromadb.PersistentClient` (`src/probos/knowledge/semantic.py:183`). `stop()` (`:239-242`) clears `_collections` and sets `_client = None`; it never calls the client's `close()`.
- chromadb 1.5.8 shares one `System` per persist directory across clients, refcounted (`chromadb/api/shared_system_client.py:15-26`, identifier = the persist directory, `:62-63`). `Client.close()` (`chromadb/api/client.py:590-624`) releases the client's references, and `_release_system` (`shared_system_client.py:114-124`) stops the system and removes it from the cache when the count reaches zero. A dropped reference never decrements the count, so the cached system, and what it holds, outlives the layer.
- Measured on this host (Python 3.12.13, chromadb 1.5.8; the main lane's probes, outside the repository): a fresh process has `_getmaxstdio()` 512 and `fopen("NUL")` succeeds 509 times before errno 24. One `PersistentClient` with one queried collection holds exactly 4 stdio streams (509 -> 505); dropping the references or `gc.collect()` releases none; `client.close()` releases all 4 (505 -> 509). Each test that builds a records store with the semantic index leaves 4 streams; `test_bf679_oracle_records_reader_identity.py`, `test_semantic_knowledge.py` and `test_ad1138_records_semantic_index.py` (219 tests) in one process take the capacity from 509 to 1. OpenSSL's CA-file load and libxml2's file writes use `fopen`, which is why the night's failures were of that kind while Python's `open()` kept working (Python's file objects use low-level descriptors).
- The three other long-lived chromadb holders release their clients in `stop()`: `cognitive/episodic.py:1826-1830`, `cognitive/procedure_store.py:402-413` (BF-662), `cognitive/self_improvement/evolution_store.py:205-210`. The semantic layer is the one that does not.

## Solution (the smallest design)

`stop()` takes the client reference, clears its own references (client, then collections), and only then calls `close()` on the reference it took. A `close()` that raises is a `logger.warning` with `exc_info` and `stop()` completes: BF-662's tier (log-and-degrade) for a teardown failure, not a silent `pass`.

### The decisions

1. **Order: drop the references first, then release.** After `stop()` begins, `self._client is None` and `self._collections == {}`, so no method of the layer can reach a collection of a closed client (every index and search method reads `self._collections.get(...)` and returns early on `None`, e.g. `semantic.py:258-260`, `:526-528`). A `close()` that raises cannot leave a stale client on the layer, because the attribute is already `None` (mutants M2, M3).
2. **Idempotence.** A second `stop()`, or a `stop()` before `start()`, finds `_client is None` and calls nothing; it logs nothing. chromadb's own `close()` is idempotent too (`client.py:613-616`), but the layer does not rely on it: a second call never reaches the client (M6, M7).
3. **A failed close.** `logger.warning("BF-1087: failed to close the semantic knowledge layer's Chroma client at %s; its references are cleared and shutdown continues", self._db_path, exc_info=True)`. No re-raise: shutdown's next steps (`startup/shutdown.py:2397-2427`, the AD-1278 drain in a `finally`) must run, and the streams are reclaimed at process exit at worst (M4, M8).
4. **Restart on the same path.** `close()` on the last client of a path removes its system from chromadb's cache (`shared_system_client.py:120-124`), so a later `start()` on the same path builds a new system. R1 pins this against a chromadb change that would leave a stopped system cached (M9).
5. **A second holder of the same path.** chromadb refcounts per path, so a holder's `close()` stops the system only when it was the last client (`shared_system_client.py:120-124`); another live holder of the same path keeps its system. Absence A3 lists the constructions; none holds one path twice at the same time.

**Rejected designs (one line each).**
- *B, clear chromadb's cache from the tests* (`SharedSystemClient.clear_system_cache()` plus `gc.collect()` in a conftest hook): hides a product leak, and resets the refcounts of clients other tests still hold (`shared_system_client.py:127-129`).
- *C, `_setmaxstdio(8192)` in the test process*: a mask; the next leak needs about 16 times the growth to show, and the product still runs at 512.
- *A context manager or a `__del__` finaliser on the layer*: the layer's lifecycle is `start()`/`stop()` owned by startup and shutdown; a finaliser runs at an unknown time, which is the defect.
- *A report-only tripwire (stdio capacity per worker at session end, in the gate's worker log)*: recorded, left for later (below); it detects the next leak and does not repair this one.

---

## Section 1 -- `src/probos/knowledge/semantic.py`

SEARCH (`:236-245`):
```python
            except Exception:
                logger.debug("AD-584: Collection migration check failed for '%s'", collection_name, exc_info=True)

    async def stop(self) -> None:
        """Clean up ChromaDB client."""
        self._collections.clear()
        self._client = None

    # ------------------------------------------------------------------
    # Indexing methods — one per knowledge type
```
REPLACE:
```python
            except Exception:
                logger.debug("AD-584: Collection migration check failed for '%s'", collection_name, exc_info=True)

    async def stop(self) -> None:
        """Release the ChromaDB client (BF-1087, #2173).

        The layer drops its client reference and its collections first, then calls the client's ``close()``, so no
        method of this layer can reach a collection of a closed client and a failed ``close()`` leaves no stale client
        behind. ``close()`` gives back chromadb's shared system for this path when this was its last client; dropping
        the reference alone does not (an open client holds four C-runtime stdio streams, and a garbage collection does
        not free them). Idempotent: a second call, or a call before ``start()``, has no client to close. A ``close()``
        that raises is logged as a warning and shutdown continues (BF-662's rule for the procedure store's client).
        """
        client = self._client
        self._client = None
        self._collections.clear()
        if client is not None:
            try:
                client.close()
            except Exception:
                logger.warning(
                    "BF-1087: failed to close the semantic knowledge layer's Chroma client at %s; "
                    "its references are cleared and shutdown continues",
                    self._db_path,
                    exc_info=True,
                )

    # ------------------------------------------------------------------
    # Indexing methods — one per knowledge type
```

Nothing else in `semantic.py` changes. `start()`'s failure path is not touched (Recorded, left for later, item 2).

## Section 2 -- `tests/test_bf1087_semantic_layer_release.py` (new)

```python
"""BF-1087 (#2173): SemanticKnowledgeLayer.stop() releases its chromadb client.

An open chromadb 1.5.8 PersistentClient holds four C-runtime stdio streams until it is closed; the table holds 512
(509 usable). S1 to S4 pin the call and its order with a spy client; C1 measures the stdio table around a real
start, query and stop (Windows only); R1 proves a start after a stop on one path reads what was indexed.
"""

from __future__ import annotations

import ctypes
import logging
import sys
from pathlib import Path
from typing import Any

import pytest

from probos.knowledge.semantic import SemanticKnowledgeLayer

_LOGGER = "probos.knowledge.semantic"
_EMFILE = 24


class _SpyClient:
    """Stands in for a chromadb client: records the layer's state at each ``close()`` call."""

    def __init__(self, layer: SemanticKnowledgeLayer, *, error: Exception | None = None) -> None:
        self._layer = layer
        self._error = error
        self.calls: list[tuple[Any, int]] = []

    def close(self) -> None:
        self.calls.append((self._layer._client, len(self._layer._collections)))
        if self._error is not None:
            raise self._error


def _held(tmp_path: Path, *, error: Exception | None = None) -> tuple[SemanticKnowledgeLayer, _SpyClient]:
    layer = SemanticKnowledgeLayer(db_path=tmp_path / "semantic")
    spy = _SpyClient(layer, error=error)
    layer._client = spy
    layer._collections = {"agents": object(), "records": object()}
    return layer, spy


def _stdio_capacity() -> tuple[int, int]:
    """How many more C-runtime stdio streams this process can open, and the errno that stopped the count.

    Opens the null device with the universal C runtime's ``fopen`` until it fails, then ``fclose``s every stream it
    opened, so the process is left as it found it. Python's file objects (pytest's capture files among them) use
    low-level descriptors, not stdio streams, so they are not in this count.
    """
    crt = ctypes.CDLL("ucrtbase")
    crt.fopen.restype = ctypes.c_void_p
    crt.fopen.argtypes = (ctypes.c_char_p, ctypes.c_char_p)
    crt.fclose.restype = ctypes.c_int
    crt.fclose.argtypes = (ctypes.c_void_p,)
    crt._errno.restype = ctypes.POINTER(ctypes.c_int)
    streams: list[int] = []
    error = 0
    try:
        while len(streams) < 9000:
            stream = crt.fopen(b"NUL", b"rb")
            if not stream:
                error = crt._errno().contents.value
                break
            streams.append(stream)
    finally:
        for stream in streams:
            crt.fclose(stream)
    return len(streams), error


async def _index_and_find(layer: SemanticKnowledgeLayer) -> list[str]:
    await layer.index_agent(
        agent_type="news_fetcher",
        intent_name="fetch_news",
        description="Fetches news from RSS feeds",
        strategy="new_agent",
    )
    return [r["id"] for r in await layer.search("news", types=["agents"], include_episodes=False)]


async def test_bf1087_stop_closes_the_client_it_held_once_after_dropping_its_references(tmp_path: Path) -> None:
    layer, spy = _held(tmp_path)
    await layer.stop()
    assert spy.calls == [(None, 0)], "close() runs once, after the layer dropped its client and its collections"
    assert layer._client is None and layer._collections == {}


async def test_bf1087_a_second_stop_closes_nothing(tmp_path: Path) -> None:
    layer, spy = _held(tmp_path)
    await layer.stop()
    await layer.stop()
    assert len(spy.calls) == 1


async def test_bf1087_stop_before_start_is_quiet(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    layer = SemanticKnowledgeLayer(db_path=tmp_path / "semantic")
    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        await layer.stop()
    assert layer._client is None and layer._collections == {}
    assert [r for r in caplog.records if r.name == _LOGGER and r.levelno >= logging.WARNING] == []


async def test_bf1087_a_raising_close_is_a_warning_and_stop_completes(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    layer, spy = _held(tmp_path, error=RuntimeError("bf1087-boom"))
    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        await layer.stop()  # must not raise
    assert len(spy.calls) == 1
    assert layer._client is None and layer._collections == {}, "a failed close leaves no stale client"
    warned = [r for r in caplog.records if r.name == _LOGGER and r.levelno == logging.WARNING]
    assert len(warned) == 1 and "BF-1087" in warned[0].getMessage() and warned[0].exc_info is not None


@pytest.mark.skipif(sys.platform != "win32", reason="BF-1087: the C runtime's stdio table is measured on Windows")
async def test_bf1087_a_started_queried_and_stopped_layer_gives_back_every_stdio_stream(tmp_path: Path) -> None:
    # One warm cycle on another path first: what the first start opens once (the embedding function, chromadb's
    # lazy imports) is not a leak and must not enter the measurement. With the leak, this cycle leaks too.
    warm = SemanticKnowledgeLayer(db_path=tmp_path / "warm")
    await warm.start()
    try:
        await _index_and_find(warm)
    finally:
        await warm.stop()

    before, error = _stdio_capacity()
    assert error == _EMFILE and before >= 8, f"premise: the probe stops at the table's limit with room to see 4 ({before}, errno {error})"
    layer = SemanticKnowledgeLayer(db_path=tmp_path / "semantic")
    await layer.start()
    try:
        assert await _index_and_find(layer) == ["agent_news_fetcher"], "premise: the query reached the collection"
    finally:
        await layer.stop()
    after, _ = _stdio_capacity()
    assert after == before, f"stdio capacity {before} before start, {after} after stop: the layer kept {before - after}"


async def test_bf1087_a_layer_restarted_on_its_path_reads_what_it_indexed(tmp_path: Path) -> None:
    layer = SemanticKnowledgeLayer(db_path=tmp_path / "semantic")
    await layer.start()
    try:
        assert await _index_and_find(layer) == ["agent_news_fetcher"], "premise: indexed and found before the restart"
    finally:
        await layer.stop()
    await layer.start()
    try:
        found = [r["id"] for r in await layer.search("news", types=["agents"], include_episodes=False)]
        assert found == ["agent_news_fetcher"], "the restarted layer reads its path through a live chromadb system"
    finally:
        await layer.stop()
```

Notes for the Builder:
- `asyncio_mode = "auto"` (`pyproject.toml:181`): no `@pytest.mark.asyncio` is needed.
- S1 to S4 set `_client` and `_collections` directly, as `tests/test_semantic_knowledge.py:130-131` and `tests/test_bf940_s4_unparsed_frontmatter.py:352-353` read or set them; no chromadb is started, so they run on every platform.
- In C1, `ctypes.CDLL("ucrtbase")` is inside the function: the module imports on every platform, and the `skipif` keeps the call off non-Windows hosts.
- `search` swallows a failing collection query into a debug log (`semantic.py:563-564`) but calls `col.count()` outside that `try` (`:527`), so R1's and C1's id assertions fail on a dead system or a swallowed error alike.

### Why C1 measures only the layer (slack 0)

- The probe counts stdio streams (`fopen`), one table per process in the universal C runtime. The 3 missing from 512 are the C runtime's own stdin, stdout and stderr, open for the whole process.
- pytest's capture files and every Python file object use low-level descriptors (`os.open` family), not stdio streams, so they never enter the count; and they are opened before the test body and closed after it, so they are constant between the two measurements in any case.
- The two measurements are taken in the test body on the event loop's thread, both with no chromadb system of this test alive (before `start()`; after `stop()`); the warm cycle runs before the first measurement.
- The probe leaves the process as it found it: every stream it opened is closed in a `finally`, including when a count stops early.
- A different figure is a finding, not noise to absorb: the message prints both counts and the difference. A difference of 4 is this leak (one client); any other difference names another stdio user in the window and is triaged, not retried.

## Section 3 -- `docs/development/gate-flake-record.json` (the 14 entries of #2173 and one sentence)

**First check (before editing).** Count the entries whose `"issue"` is `2173`: `rg -c "\"issue\": 2173" docs/development/gate-flake-record.json`. On the base the count is 0 (Absence A7); the record-only commit A adds 14 (`class: "R"`, `status: "open"`, `issue: 2173`), plus the node `test_ad1198_peer_http_gate.py::test_s3_pinned_peer_fetches_an_attachment_over_real_http_with_no_bearer_token` under issue 1523 (two causes).
- 14: edit them as below, and append to the issue-1523 entry for `test_s3_pinned_peer_fetches_an_attachment_over_real_http_with_no_bearer_token` only the mechanism sentence ` Cause (2) repaired by BF-1087 (#2173); cause (1) is not, so the entry stays open.` (no other field changes).
- 0: skip this section, say so in the build report; the orchestrator moves them in the record-only change's follow-up once it has merged. Sections 1, 2 and 4 do not depend on it.
- Any other count: skip this section and report the count and node ids.

**For each of the 14 entries with issue 2173, and only those:**

| Field | From | To | Why |
|---|---|---|---|
| `class` | `"R"` | `"C"` | the record's class for "already repaired" (`gate-flake-record.json:9`) |
| `status` | `"open"` | `"fixed"` | required by the schema for class C unmarked (`scripts/gate_flake_record.py:87-91`, checked at `:146-151`) |
| `repaired_by` | `[]` | `["BF-1087"]` | a class C entry must name its repair (`gate_flake_record.py:155-159`); the schema allows "the commit or slice" (`gate-flake-record.json:9`), and slice names are the record's precedent (`"BF-1030 S1"` at `:245`, `"#1905 F5"` at `:837`). The merge commit is not known at build time and a rebase would change any earlier sha, so the slice name is used and nothing is filled after the merge. |
| `mechanism` | the text as added | the same text plus one sentence: ` Repaired by BF-1087 (#2173): SemanticKnowledgeLayer.stop() now releases its chromadb client, which gives the four stdio streams back.` | records the repair in the entry |

`marked` (false), `issue` (2173), `nodeid` and `evidence` are unchanged; no entry is added, removed or reordered. Keep the writer's format: the file must equal `json.dumps(record, indent=2, ensure_ascii=False) + "\n"` (`tests/test_bf1030_flake_record.py:342`). The `watch` object is not edited.

**The `watch` rule after this change** (`gate-flake-record.json:16`). Its window `after_commit` `481c182d` completed at run 20 of 20 on 2026-12-04, so no window is counting; these entries' first pairs are their discovery, not a recurrence. A later failure-and-pass of one of the 14 on one tree is recurrence evidence for #2173 (the entries' issue), which the orchestrator brings to the Architect for classification (`gate-flake-record.json:10`); it does not reopen #1967 while no window is counting.

## Section 4 -- Trackers

Exact text in Tracking below.

---

## Tests

| # | Name | What it proves | Base | Mutants it kills |
|---|---|---|---|---|
| S1 | `test_bf1087_stop_closes_the_client_it_held_once_after_dropping_its_references` | `close()` runs once, on the held client, when the layer already holds no client and no collections | red | M1, M2, M3, M5, M6, M9, M10, M11 |
| S2 | `test_bf1087_a_second_stop_closes_nothing` | twice `stop()` -> one `close()` | red | M1, M6 |
| S3 | `test_bf1087_stop_before_start_is_quiet` | `stop()` on an unstarted layer: no call, no warning, state empty | green | M7 |
| S4 | `test_bf1087_a_raising_close_is_a_warning_and_stop_completes` | a raising `close()`: `stop()` does not raise, state cleared, one WARNING with `BF-1087` and `exc_info` | red | M1, M3, M4, M8 |
| C1 | `test_bf1087_a_started_queried_and_stopped_layer_gives_back_every_stdio_stream` (Windows) | stdio capacity after start, index, query and stop equals capacity before start | red (Windows) | M1 |
| R1 | `test_bf1087_a_layer_restarted_on_its_path_reads_what_it_indexed` | start, index, stop, start on one path, query: the indexed id is found | green | M9 |

### Existing tests that must stay green (and why)

- `tests/test_semantic_knowledge.py:127-131` (`test_stop_cleans_up`: `_client is None`, no collections after stop) and `:494-548` (the runtime builds the layer through `structural_services.py:56-71` and stops it through `shutdown.py:2397-2402`; `test_shutdown_cleans_up_layer` at `:541-548`).
- `tests/test_ad1140_publish_finding.py:1286-1360`: a write layer stopped (`:1321`) and a read layer started (`:1331`) on the same `sem_path` in one process, then queried: after this change the read layer gets a new system instead of the cached one.
- `tests/test_ad1278_audit_durability.py:244-283`: source scans of `shutdown.shutdown` for `await runtime._semantic_layer.stop()` and the `finally` after it; `shutdown.py` is not edited.
- `tests/test_bf1030_flake_record.py:336-346`: the committed record is valid and in the writer's format (Section 3).

## Focused command

```
d:/ProbOS/.venv/Scripts/pytest.exe -n 0 -q tests/test_bf1087_semantic_layer_release.py tests/test_semantic_knowledge.py tests/test_ad1138_records_semantic_index.py tests/test_bf679_oracle_records_reader_identity.py tests/test_ad1140_publish_finding.py tests/test_bf1015_s2_cut_notices.py tests/test_bf657_local_embedding_fallback.py tests/test_bf675_oracle_tier5_sovereignty.py tests/test_bf684_records_index_coverage.py tests/test_bf952_records_keyword_search.py tests/test_bf966_unrecognised_classification.py tests/test_bf940_s2_writer_policy.py tests/test_bf940_s4_unparsed_frontmatter.py tests/test_records_store.py tests/test_ad1278_audit_durability.py tests/test_bf1030_flake_record.py
```

Why these: every test file that constructs a `SemanticKnowledgeLayer` (Absence A1: 12 files), the records store (`test_records_store.py`; `RecordsStore` holds the layer as its indexer and never stops it, A4), the shutdown order scan (`test_ad1278`) and the flake record (`test_bf1030`). The runtime start and stop paths are reached through `test_semantic_knowledge.py:494-548`.

Durations from `tests/fixtures/file_durations.json`: about 253 s for the 9 measured files (`bf679` 75.3, `ad1140` 51.4, `semantic_knowledge` 47.3, `ad1138` 41.2, `records_store` 23.2, `ad1278` 5.9, `bf657` 4.0, `bf684` 3.5, `bf675` 0.9). Not measured: `bf1015_s2_cut_notices`, `bf952_records_keyword_search`, `bf966_unrecognised_classification`, `bf940_s2_writer_policy`, `bf940_s4_unparsed_frontmatter`, `bf1030_flake_record`, the new file. On the base, the first three census files in this one process exhaust the stdio table (509 -> 1); after the repair they must not.

## Verification run (phase B, orchestrator, under the host lock; not a repository test)

The nine census modules in **one** process, the stdio (`fopen`) capacity measured at session start and at session end by the method of C1's probe (open `NUL` with ucrtbase `fopen` until errno 24, close them all):

```
d:/ProbOS/.venv/Scripts/pytest.exe -n 0 -q -p <the orchestrator's stdio-capacity plugin> tests/test_bf679_oracle_records_reader_identity.py tests/test_semantic_knowledge.py tests/test_ad1138_records_semantic_index.py tests/test_bf1015_s2_cut_notices.py tests/test_bf684_records_index_coverage.py tests/test_bf966_unrecognised_classification.py tests/test_ad823_episodic_backup.py tests/test_ad601_tcm_temporal_context.py tests/test_ad567c_anchor_quality.py
```

About 180 s for the 7 measured files plus the two unmeasured (`bf1015_s2`, `bf966`).

**Expected after the repair: a drop of 0 to 36 streams** (from about 509 at the start).
- The six modules that build this layer (`bf679`, `semantic_knowledge`, `ad1138`, `bf1015_s2`, `bf684`, `bf966`; Absence A1) carried 256 + 140 + 116 + 32 + 20 + 16 = 580 in the whole-suite census at 4 per layer test; after the repair they contribute 0.
- The other three carried 12 each (36): none constructs a `SemanticKnowledgeLayer` (A1). `test_ad823_episodic_backup.py:21-35` builds a `PersistentClient` and drops it unclosed (test-side); the mechanism in `ad601` and `ad567c` was not examined. Whether their growth reproduces in one process is not known, hence the lower bound 0.

**What a different figure means.**
- A drop of 0 to 36: as expected. Any non-zero part is the three non-layer modules: its own finding (a new issue), not a blocker of this slice.
- A drop above 36: rerun the six layer modules alone with the per-test probe. If the extra comes from a test that builds a `SemanticKnowledgeLayer`, this slice is incomplete: stop and bring it to the Architect. If it comes from anything else, it is its own finding and does not block this slice.
- Any test failure in the run: triage before the gate.

## Mutation table (each mutant tied to its killer)

| ID | Mutant (applied to Section 1's `stop()`) | Killer |
|---|---|---|
| M1 | the `close()` call removed (the base) | S1, S2, S4, C1 (Windows) |
| M2 | `close()` called before the references are dropped (`self._client.close()` guarded first, then `clear()` and `None`) | S1 (state at the call is the client and 2 collections) |
| M3 | the reference dropped after the close, inside the `try` (`client.close(); self._client = None`) | S4 (`_client` is still the spy after a raising close), S1 |
| M4 | the `except` body is `pass` (silent) | S4 |
| M5 | `client.close()` called twice in one `stop()` | S1 |
| M6 | the reference taken but `self._client = None` removed (a second `stop()` closes again) | S2, S1 |
| M7 | the `if client is not None` guard removed (`None.close()` raises and is logged) | S3 |
| M8 | no `try`/`except` (a raising `close()` propagates) | S4 |
| M9 | `client._system.stop()` in place of `client.close()` (the system stopped and left in chromadb's cache) | R1 (expected; S1 also kills it) |
| M10 | `SharedSystemClient.clear_system_cache()` in place of `client.close()` (option B moved into the product) | S1 |
| M11 | `self._collections.clear()` removed | S1, `tests/test_semantic_knowledge.py:127-131` |

Run each against its named killer and record the result in the build report. If M9 survives R1 (chromadb may refuse a stopped system differently than expected), record it as survived by R1 and killed by S1; the tracker line then says so.

## What the Captain sees

- Nothing at the vessel's normal run: the layer is started once per runtime start and stopped at shutdown; its four streams are now given back at stop instead of at process exit.
- A worker of the gate or a night that runs many records-store tests in one process no longer loses 4 stdio streams per such test, so OpenSSL CA loads and libxml2 writes late in a long worker run stop failing for this cause.
- A failed client release at shutdown appears as one `BF-1087` warning in the log, and shutdown continues.

## What This Does NOT Change

- `SemanticKnowledgeLayer.start()`, including its failure path (Recorded, left for later, item 2).
- The other chromadb holders (`episodic.py`, `procedure_store.py`, `evolution_store.py`, `_episodic_probe.py`) and their `stop()` methods.
- `startup/structural_services.py`, `startup/shutdown.py`, `runtime.py`, `RecordsStore`.
- The gate's worker count rule, `_getmaxstdio`, any conftest or plugin.
- The three non-layer census modules (`ad823`, `ad601`, `ad567c`).

## Recorded, left for later

1. **A report-only tripwire:** a session-end hook that records `_getmaxstdio()` and the remaining `fopen` capacity per worker in the gate's worker log (`<stem>.workers.jsonl`), so the next leak shows before a night fails. Not in this slice (the Architect's 21:35Z decision).
2. **A start that fails after the client exists.** If `start()` raises after `semantic.py:183` (a non-conflict `ValueError` at `:206-207`, or a later error), `_client` stays set and `structural_services.py:69-71` drops the layer without `stop()`, keeping its streams. `evolution_store.py:193-203` releases its client on a degraded start; the same for this layer is a separate change.
3. **The non-layer census growth:** `test_ad823_episodic_backup.py:21-35` (an unclosed test-side client), `ad601` and `ad567c` (mechanism not examined): a new issue if the verification run shows it.
4. **`episodic.py:1826-1830` swallows a failed close with `pass`**, where BF-662 logs a warning; a consistency change outside this issue.
5. **The record's entry `tests/test_ad1198_cluster_gate.py::test_m6_pinned_cluster_does_cross_ship_work_with_signed_provenance` names issue 1876**, which was completed on 2026-12-16 (its G5 item moved to #1523); the record's `issue` field is not validated against an issue's state. Re-point it when #1523 is next touched; not this slice's scope.

## Tracking (exact text; ASCII; insert at the top of `PROGRESS.md`, above whatever entry is first at build time, and at the top of `DECISIONS.md` Era V, above its first `###` entry)

`PROGRESS.md`:
```
**BF-1087 (2026-12-16), #2173 -- the semantic knowledge layer releases its chromadb client when it stops.**
- `SemanticKnowledgeLayer.stop()` dropped its client reference without the client's release call. A chromadb 1.5.8 persistent client with a queried collection holds 4 C-runtime stdio streams until it is released; dropping the reference or a garbage collection gives none back. The stdio table holds 512 streams (509 usable), and three records-store test modules in one process took it from 509 to 1; OpenSSL's CA-file load and libxml2's file writes use stdio, which is the kind of call that failed late in the 3-worker night of 2026-12-16.
- `stop()` now drops the reference and the collections, then calls the client's release method; a failed release is one warning and shutdown continues (BF-662's rule). A start after a stop on the same path builds a new chromadb system.
- Not changed: a start that fails after the client exists still drops the layer without releasing it; the growth measured in three modules that do not build this layer is not addressed here.
- Tests: 6 new functions; mutation: 11 rows, each killed by its named case. Flake record: the 14 entries of #2173 move to class C, repaired by this slice; the two-cause node `test_s3_pinned_peer_fetches_an_attachment_over_real_http_with_no_bearer_token` stays open under #1523 (its 10 s forward timeout is not repaired). Contract `prompts/bf-1087-semantic-layer-releases-its-chromadb-client.md`.
```

`DECISIONS.md` (Era V):
```
### BF-1087 -- a holder of a chromadb client releases it in stop() (2026-12-16, #2173)
- **The rule.** Every long-lived holder of a chromadb client calls the client's release method in its stop(), after it has dropped its own references, and logs a failed release as a warning (BF-662). Dropping the reference is not a release: chromadb keeps the system of a path, and its stdio streams, until the last client of that path is released. The semantic knowledge layer was the one holder without it; the episodic memory, the procedure store and the evolution store already release theirs.
- **Why.** The C runtime's stdio table holds 512 streams (509 usable). A holder that keeps 4 per start exhausts it after about 127 starts in one process, and the calls that then fail are stdio users far from the cause (OpenSSL's CA load, libxml2).
- **Rejected.** Clearing chromadb's system cache from the tests (it hides a product leak and resets the counts of clients other tests still hold); raising the stdio limit with _setmaxstdio (a mask: the next leak needs about 16 times the growth to show, and the product still runs at 512).
```

Section 3's mechanism sentence is record text and is given verbatim there. The source docstring and log message in Section 1 carry the contract's text verbatim.

AD ledger: regenerated, not hand-edited. `scripts/gen_ad_ledger.py` reads BF numbers (`gen_ad_ledger.py:574`, `for series in ("AD", "BF")`; the gate runs its `--check`, `run_test_gate.py:1240`), and these entries introduce BF-1087, so after the tracker commit the orchestrator regenerates `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md` with `scripts/gen_ad_ledger.py` and commits the pair as the stack's fourth commit (as for BF-1086, `ef4e79fc3`); `gen_ad_ledger.py --check` exits 0. The Builder does not touch the pair. `scripts/ad_ceiling.py` on this tree: CEILING AD-1432, NEXT AD-1433 (from GitHub issue titles); this contract allocates no AD. BF-1087 is the number in #2173's title.

Commit subjects (the repository form, as the `#2171:` commits; no AD or BF token; tracker, commit and PR text scan clean for the substrings fix, clos, resolv and the ledger's status words, `gen_ad_ledger.py:126-131`):
0. `#2173: the flake record's 15 nodes from the nights of 2026-12-16 (Refs #2173)` (Revision 1: the record-only commit A of this branch, made by the orchestrator before the Builder starts: `scripts/gate_flake_record.py --write`, the 15 entries classified, the count pin of `tests/test_bf1030_flake_record.py` moved from 30 entries and 38 pairs to 45 and 54, `last_reviewed` moved to 2026-12-16, and that test passing at that commit)
1. `#2173: the build prompt of the semantic layer's client release (Refs #2173)`
2. `#2173: the semantic knowledge layer releases its chromadb client when it stops (Refs #2173)` (Sections 1 and 2)
3. `#2173: the tracker entries and flake record of the semantic layer's client release (Refs #2173)` (Sections 3 and 4)
4. `#2173: the regenerated AD ledger pair for the tracker entries of the semantic layer's client release (Refs #2173)`

## Acceptance Criteria

- [ ] The red-on-base check recorded: S1, S2, S4 red and S3, R1 green on the base; C1 red on Windows (output in the build report).
- [ ] S1 to S4, C1 (on Windows) and R1 pass after Section 1.
- [ ] `rg -n "\.close\(\)" src/probos/knowledge/semantic.py` lists the one call in `stop()`.
- [ ] Section 3: either the 14 issue-2173 entries moved exactly as specified and the issue-1523 two-cause entry gained only its one sentence, and `tests/test_bf1030_flake_record.py` passes; or the build report says why the section was skipped (count 0 or other).
- [ ] The focused command passes at `-n 0`.
- [ ] The verification run recorded with both figures, its drop classified per the rules above.
- [ ] Every mutant in the table run against its named killer, result recorded. A precondition of the commit: the tracker's "11 rows, each killed by its named case" is true only after this campaign; if a row survives, that line changes (to the count killed and the survivor named) before the commit.
- [ ] Tracker text as given, ASCII, inserted above the first entry at build time.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## Diff Reviewer: properties to verify

1. `stop()` reads `_client` into a local, sets `self._client = None` and clears `_collections` before any call on the local; `close()` is called at most once per `stop()` and only on a non-`None` local.
2. A `close()` that raises is caught as `Exception`, logged once at WARNING on `probos.knowledge.semantic` with `exc_info=True` and the `BF-1087` prefix, and `stop()` returns normally; nothing else in `stop()` can raise.
3. `stop()` stays `async`, keeps its signature, and nothing else in `semantic.py` changes.
4. The new tests: S1 to S4 start no chromadb; C1 is skipped off Windows, loads `ucrtbase` only inside its probe, closes every stream it opened in a `finally`, and compares the two counts with no slack; R1 restarts the same instance on the same path and asserts the indexed id.
5. The flake record: commit A adds exactly the 15 nodes that `gate_flake_record.py --check` lists on tree `7e03d04a` (16 pairs), in the writer's format and with the texts given in Revision 1, moves the count pin of `tests/test_bf1030_flake_record.py` to 45 entries and 54 pairs and `last_reviewed` to 2026-12-16, and changes nothing else; the Builder's commit changes only the 14 issue-2173 entries, only in `class`, `status`, `repaired_by` and `mechanism`, appends one sentence to the issue-1523 two-cause entry, leaves `watch` untouched and does not touch the count pin.
6. Tracker text matches Tracking verbatim; commit subjects follow the given form.
7. No file outside `semantic.py`, the new test file, the flake record, `PROGRESS.md` and `DECISIONS.md` changes in the Builder's commits.

## Verified Against Codebase (2026-12-16, tree `d6785f9d7`)

Searches by ripgrep (the Grep tool) over `src` and `tests` (`*.py`); `git grep` is denied under the bridge. chromadb lines are from the installed package `d:/ProbOS/.venv/Lib/site-packages/chromadb` (1.5.8 per the issue's measurement; the version string was not read here).

```
V1  semantic.py:29             logger = logging.getLogger(__name__)
    semantic.py:164-172        __init__: self._db_path, self._client: Any = None (:171), self._collections = {} (:172)
    semantic.py:183            self._client = chromadb.PersistentClient(path=str(self._db_path))
    semantic.py:194-207        except ValueError: "Embedding function conflict" branch; else: raise (:206-207)
    semantic.py:239-242        async def stop: """Clean up ChromaDB client."""; self._collections.clear(); self._client = None
    semantic.py:258-260        index_agent: col = self._collections.get("agents"); if col is None: return
    semantic.py:265            ids=[f"agent_{agent_type}"]
    semantic.py:465-475        async def search(query, types=None, limit=10, *, include_episodes=True, ...)
    semantic.py:526-528        col = self._collections.get(name); if col is None or col.count() == 0: continue   (outside the try)
    semantic.py:556-558        results.append({"type": ..., "id": doc_id, ...})
    semantic.py:563-564        except Exception as e: logger.debug("Search failed for collection %s: %s", name, e)
V2  procedure_store.py:402-413 chroma_client = self._chroma_client; self._chroma_client = None; if not None: try close()
                               except: logger.warning("BF-662: failed to close ProcedureStore Chroma client; ...", exc_info=True)
V3  episodic.py:1729-1732      db_dir = Path(self.db_path).parent; PersistentClient(path=str(db_dir))
    episodic.py:1826-1832      if self._client is not None: try: self._client.close() except Exception: pass; ... self._client = None
V4  evolution_store.py:193-203 owned client closed on a degraded start (BF-662 warning)
    evolution_store.py:205-210 def stop: ... self._client.close()
V5  structural_services.py:56-71   SemanticKnowledgeLayer(db_path=db_dir / "semantic", ...) (:63-66); await start() (:67);
                                   except Exception: logger.warning(...); semantic_layer = None (:69-71)
V6  shutdown.py:2397-2402      if runtime._semantic_layer: with steps(...): await runtime._semantic_layer.stop(); = None
    shutdown.py:2406           "A failed stop() is never called again"
    shutdown.py:2409-2427      settle_failed on rollback; finally: AD-1278 audit drain
V7  runtime.py:1468, :3369     self._semantic_layer: ... = None; self._semantic_layer = semantic_layer
V8  records_store.py:921-930   def set_semantic_indexer(self, indexer); self._semantic_indexer = indexer
V9  chromadb/api/shared_system_client.py:15-26    _identifier_to_system, _identifier_to_refcount; __init__ increments the refcount
    shared_system_client.py:52-63                 identifier = settings.persist_directory for a persistent client
    shared_system_client.py:114-124               _release_system: decrement; at <= 0 pop the system and system.stop()
    shared_system_client.py:127-129               clear_system_cache resets both dicts
    chromadb/api/client.py:44, :60                class Client(SharedSystemClient, ClientAPI); _closed: bool = False
    chromadb/api/client.py:590-624                def close(): idempotent (:613-616); releases admin and own references
V10 tests: test_semantic_knowledge.py:105-131 (lifecycle; test_stop_cleans_up :127-131), :494-548 (runtime tests)
           test_ad1138_records_semantic_index.py:53-60 (fixture: start, yield, finally stop)
           test_ad1140_publish_finding.py:1287 (sem_path), :1296-1299, :1321, :1330-1331, :1360
           test_bf1015_s2_cut_notices.py:110-117 (fixture: start, yield, finally stop)
           test_bf940_s4_unparsed_frontmatter.py:352-353 (layer._collections set directly)
           test_ad1278_audit_durability.py:244-283 (source scans of shutdown.shutdown)
           test_bf1030_flake_record.py:336-346 (record valid, writer's format, 30 entries)
           test_ad823_episodic_backup.py:21-35 (_build_real_chroma_store: PersistentClient, del client, no close)
V11 gate-flake-record.json:5 (one entry per test), :9 (status/class rules; repaired_by "names the commit or slice"),
    :10 (owner), :12-16 (watch: issue 1967, after_commit 481c182d, rule; window completed 2026-12-04),
    :245 "BF-1030 S1", :837 "#1905 F5" (repaired_by slice names); 30 entries ("nodeid" count); 7 class C
V12 gate_flake_record.py:38 STATUSES; :87-91 expected_status (R open; marked watch; else fixed);
    :146-151 status must equal the implied one; :155-159 a class A or C entry names its repair
V13 pyproject.toml:181 asyncio_mode = "auto"; :190 timeout = 180; :196 addopts = "-n 16 --dist=loadfile"
V14 file_durations.json: ad1138 41.2 (:114), ad1140 51.4 (:116), ad1278 5.9 (:281), ad567c 0.3 (:424), ad601 0.3 (:483),
    ad823 12.2 (:807), bf657 4.0 (:1089), bf675 0.9 (:1093), bf679 75.3 (:1094), bf684 3.5 (:1096),
    records_store 23.2 (:1448), semantic_knowledge 47.3 (:1477)
V15 gen_ad_ledger.py:126-131 status patterns; :574 for series in ("AD", "BF"); run_test_gate.py:1240 gen_ad_ledger --check
V16 scripts/ad_ceiling.py      CEILING: AD-1432 (GitHub issue titles); NEXT: AD-1433
V17 git log: ef4e79fc3 / 6209ab00a / 1c8707871 / 2229ee4b1 "#2171: ... (Refs #2171)" (the commit subject form)
```

## Absence Verified (2026-12-16, tree `d6785f9d7`)

```
A1 CLAIM: the constructions of the layer, and which start it
   RUN:   rg -n "SemanticKnowledgeLayer\(" over src and tests (*.py)
   FOUND: 32: src 1 (structural_services.py:63); tests 31 in 12 files: test_semantic_knowledge.py 15
          (:108 :154 :208 :240 :272 :297 :322 :354 :377 :395 :415 :434 :560 :580 :717), test_ad1138 3 (:55 :396 :721),
          test_ad1140 3 (:930 :1296 :1330), test_bf940_s4 2 (:352 :389), and 1 each in test_bf1015_s2 :112,
          test_bf657 :383, test_bf679 :63, test_bf675 :64, test_bf684 :52, test_bf940_s2 :225, test_bf952 :458,
          test_bf966 :81. rg "\.start\(\)|\.stop\(\)" in test_bf940_s2 and test_bf940_s4: no layer start or stop
          (those construct without starting); test_ad1138 :396/:721 and test_semantic_knowledge :717 are unstarted.
          test_ad823, test_ad601, test_ad567c: no hit.
   HOLDS: yes for constructions by name. A construction through a factory or an alias was not searched for.
A2 CLAIM: production stops the layer in one place
   RUN:   rg -n "semantic_layer.*\.(stop|close)\(|_semantic_layer\s*=\s*None|semantic_layer\.stop" over src
   FOUND: shutdown.py:2401 (the call), :2402 (= None); :301 and :2419 are comments
   HOLDS: for callers by name. A caller that stops components by pattern (a loop over components) is not ruled out by a
          name search; such a caller reaches the same idempotent stop(). shutdown's rollback never calls a failed stop()
          again (shutdown.py:2406).
A3 CLAIM: no construction holds one path twice at the same time in one process
   RUN:   read the path argument of every A1 hit
   FOUND: production: one construction, db_dir / "semantic" (structural_services.py:62-64), a different directory from
          the episodic client's db_dir (episodic.py:1729-1732), so a different chromadb identifier. Tests: every hit
          takes tmp_path / "<name>" in its own test, except test_ad1140 :1296 and :1330, which share sem_path (:1287)
          in sequence: the write layer stops at :1321 before the read layer starts at :1331.
   HOLDS: yes for the 32 hits; in-process runtime restarts in production were not enumerated.
A4 CLAIM: RecordsStore never stops or closes the layer it indexes with
   RUN:   rg -n "_semantic_indexer\b.*(stop|close)|def set_semantic_indexer|_semantic_indexer =" over src
   FOUND: records_store.py:921 (def), :930 (assignment); no stop or close
   HOLDS: yes
A5 CLAIM: no source-scan test pins the body of SemanticKnowledgeLayer.stop()
   RUN:   rg -n "_collections\.clear|_client = None|semantic\.py|inspect\.getsource\(SemanticKnowledgeLayer|
          SemanticKnowledgeLayer\.stop|_client\.close" over tests
   FOUND: fixtures/ad1346_store_family_census.py:125, :148-155 (lists write methods; its VECTOR_* write sets, :29-31,
          hold add/upsert/update/delete/create_collection/get_or_create_collection/delete_collection/modify, not close);
          test_ad686b_oracle_write_semantic.py:171 (a comment); other hits are other classes' _llm_client/_client
   HOLDS: yes
A6 CLAIM: no existing test measures the stdio table
   RUN:   rg -l "ucrtbase|_getmaxstdio" over tests
   FOUND: 0
   HOLDS: yes
A7 CLAIM: the flake record holds no #2173 entry on this base
   RUN:   rg -c "2173" docs/development/gate-flake-record.json
   FOUND: 0
   HOLDS: yes (Section 3's first check decides at build time)
A8 CLAIM: the other chromadb clients in src
   RUN:   rg -n "PersistentClient\(" over src
   FOUND: semantic.py:183, _episodic_probe.py:70 (its module docstring, :1: "subprocess-isolated"), episodic.py:1732,
          procedure_store.py:438, evolution_store.py:122; the last three release theirs (V2 to V4)
   HOLDS: yes
```

## Prior Art and Blind Spots

- **Internal.** BF-662 (`procedure_store.py:402-413`, `evolution_store.py:193-210`): the release-in-stop pattern with a warning, adopted unchanged. AD-1278 (`shutdown.py:2412-2427`): the drain after the layer's stop stays in a `finally`; this change only makes a raising stop less likely.
- **External.** chromadb's own `Client.close()` docstring (`client.py:591-612`) names the refcounted shared system and the need to close a `PersistentClient`; that is the reference used. Otherwise ProbOS-specific plumbing; no outside search, and `docs/research/reference-projects.md` was not consulted for this bug repair.
- **Blind spots.**
  1. A start that raises after the client exists keeps its streams (Recorded, left for later, item 2).
  2. C1 measures one table in one process; a stdio user on another thread of the test process during the window would move the count. None is known; the message prints both counts so a non-4 difference is visible and triaged.
  3. M9's killer depends on how chromadb treats a stopped cached system; S1 kills it regardless, and the campaign records which test did.
  4. The verification run's lower bound is 0 because the three non-layer modules' growth was measured only at 8 workers in the whole suite, not in one process.

## Revision 1, 2026-12-17 (after the consult of 2026-12-16 23:50Z on the flake-record entries; the decisions are the Architect's, applied by the orchestrator)

- **The record has 15 nodes, not 15 entries of one cause.** `gate_flake_record.py --check` lists 16 pairs on tree `7e03d04a`: 15 distinct nodes. Fourteen failed only in the 3-worker night `20261216-030111` (the stdio exhaustion of #2173). One, `tests/test_ad1198_peer_http_gate.py::test_s3_pinned_peer_fetches_an_attachment_over_real_http_with_no_bearer_token`, failed in two nights for different reasons, so it is one entry under issue 1523 (the gate-load timing family; its sibling m6 entry has the same shape) and stays open after this slice. Section 3, the section-list row, the dependencies, the commit list, the tracker line, the acceptance line and reviewer property 5 are amended in place to 14 entries plus one sentence.
- **Commit A (the record-only commit), by the orchestrator before the Builder starts:** `scripts/gate_flake_record.py --write --gates-dir <the nightly worktree's logs/gates>` run from this branch's worktree (so that it writes this branch's file), then each of the 15 new entries classified (class R and status open as written; `issue` and `mechanism` set), `tests/test_bf1030_flake_record.py` run at `-n 0` and recorded. Its subject: `#2173: the flake record's 15 nodes from the nights of 2026-12-16 (Refs #2173)`.
  - The mechanism of each of the 13 single-cause nodes whose failure message is `OSError: [Errno 24]` (`issue` 2173): `Failed at 3 workers in the on-demand night 20261216-030111 with OSError: [Errno 24] Too many open files: the worker ran out of the C runtime's stdio stream table (_getmaxstdio() 512, 509 usable). Cause per #2173: SemanticKnowledgeLayer.stop() leaves its chromadb client open, so each runtime a worker starts and stops keeps four stdio streams. Passed on the same tree in the green night 20261216-070017.`
  - The mechanism of the fourteenth, `tests/test_ad823_episodic_backup.py::test_retention_deletes_old_files_keeps_new` (`issue` 2173), is its own text, because its message in that night is an `AssertionError` (the episodic health probe reported the three hnsw files of a freshly built chroma store missing, exit 5), not `Errno 24`; the night's `failures.jsonl` and log show 14 of the 15 failures as `Errno 24` and every one of the 15 reports (3 setup errors, 12 call failures) on worker `gw2`: `Failed at 3 workers in the on-demand night 20261216-030111, on gw2, the worker of all 15 failures of that night. Its message is an AssertionError, not the OSError: [Errno 24] Too many open files of the other 14: the episodic health probe reported the three hnsw files of a freshly built chroma store missing (exit=5). Attributed to #2173 by worker and time, not by message: the worker ran out of the C runtime's stdio stream table (_getmaxstdio() 512, 509 usable), because SemanticKnowledgeLayer.stop() leaves its chromadb client open and each runtime a worker starts and stops keeps four stdio streams. Passed on the same tree in the green night 20261216-070017.` Section 3's appended sentence applies to it as to the other 13 (it is "the text as added plus one sentence").
  - The mechanism of the two-cause node (`issue` 1523), before this slice: `Two causes. (1) Night 20261216-010013, 8 workers: node-1's forward to node-2 went unanswered in its 10 s budget (unknown 1, 10.02 s; node-2 intents_received 0, 0 of 0 inbound frames read), the shape of the m6 cluster-gate entry; the night's bisect ended not-reproduced; cause unknown, gate-load timing family of #1523. (2) Night 20261216-030111, 3 workers: OSError: [Errno 24] Too many open files, the stdio table of #2173. Both passed in the green night 20261216-070017.`
- **One branch and one pull request** hold commit A and the slice; one review round covers both; one full gate. Merge it with a merge commit, not a squash, so that commit A stays in history. A same-branch earlier commit satisfies the order requirement (discovery before repair); a second gate would test a tree that never ships.
- **`--write` writes the file of the worktree where its script lives**: the orchestrator runs the branch's own `scripts/gate_flake_record.py` and checks `git status` shows the record file of this branch changed and the nightly worktree's untouched.
- **Found at commit A, the same day:** `tests/test_bf1030_flake_record.py` pins the committed record at an exact number of entries and evidence pairs (30 and 38 at the base), so the record-only commit moves that pin to 45 and 54 in the same commit and `last_reviewed` to 2026-12-16, as `da25c4a2a` did for its one entry; before the pin moved the test failed at 45 against 30. The Builder's commit changes neither number (it edits fields of existing entries). The contract's first draft and the consult did not name the pin; the commit list (item 0) and reviewer property 5 are amended in place.
- Section 3 of the build: 14 entries move to class C with `repaired_by ["BF-1087"]` and the appended sentence; the two-cause entry gains only ` Cause (2) repaired by BF-1087 (#2173); cause (1) is not, so the entry stays open.` The focused command is unchanged (`tests/test_bf1030_flake_record.py` is in it).
- Recorded, left for later: item 5 (the m6 entry names a completed issue).
