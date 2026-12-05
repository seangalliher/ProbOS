# BF-1013 S2 (#1900): a reply that reports an earlier turn's lookup gets no empty-record sentence

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-04
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-05 (amendment b1013s2amend1: the helper takes the runtime and reads both stores inside its own `try`; T7 and M10 added; B1 is 9 ids)
**Amended by:** the orchestrator, after review rounds 1 and 2 (2026-12-05): the history read runs in a worker thread (P2), the lookup-set claim is qualified (P3; round 2 widened it from `mcp:` tools to any read tool the table does not list), T8 and M11 added; B1 is 10 ids.
**Status:** ready to build.
**Base:** `origin/main` at `152674fd` (S1 merged, PR #2058), branch `feat/bf-1013-s2-earlier-turn-lookup-20261205`.
**Dependencies:** S1 (merged). AD-1358 S2's contract (`prompts/ad-1358-s2-lookup-claim-trace.md`) owns the guard; this slice adds one check to the guard's step.
**Estimated tests:** 1 new file, 8 test functions, 21 cases.
**Shape:** two commits (C1 code and tests, C2 trackers and ledger pair), one Diff Reviewer round, one receipted broad gate `bf-1013-s2`, one PR with `Refs #1900`. The orchestrator closes #1900 after the merge (section 7). No new number: S2 is a slice of BF-1013.

## 1. Problem and decision (settled in consult b1013; not reopened)

- **Defect** (#1900, second comment, 2026-11-28 20:30 MST). On a turn that ran no tool, Ezri described the lookup her **previous** turn ran (two real `oracle_query` calls at 17:54): "The lookup returned the entry's title and its first line...". `_CLAIMS` matches "The lookup returned" (`lookup_claim.py:40-41`). `assess_lookup_claim` reads only this turn's record (`:191-200`), so `step_4m_write_claim_guard` logged the claim and appended `LOOKUP_DISCLOSURE` (`reply_pipeline.py:2487-2500`).
- **Decision.** Once the guard has found a claim, look at the `tool_trace_ref` of this agent's last three replies in this thread. If any of them called a lookup tool, leave the sentence off. The AD-1358 WARNING is still logged, byte for byte as today, and an INFO line names the tool.
- **Rejected in b1013:** the third-person exemption ("the lookup returned" counts as a report). It breaks AD-1358 S2's founding live case (`tests/test_ad1358_s2_lookup_claim.py:39`, `records-search`).
- **Recorded limit.** A reply that makes a new false lookup claim, sent within three replies of a real lookup, now gets no sentence. The WARNING still records it. This is the same rule as before: the wording only selects, so a miss costs a true sentence, never a false one (`lookup_claim.py:3-6`). It goes in a DECISIONS bullet.

### Settled here

| Question | Answer |
|---|---|
| (a) Rows | One `thread_store.list_messages(thread_id, limit=12, newest=True)` call, which returns the newest 12 rows in ascending order (`threads/__init__.py:1570-1608`; SQL filters `thread_id = ?`, `:1578`). Walk them newest first and keep rows with `role == "agent"` and `author_id == agent_id`. Take the first 3 of those. |
| (a) The current turn | Not among them. The route appends the agent row only after `pipeline.run()` (`routers/agents.py:3870`, `:3898-3904`). The Captain's row is appended before the run (`:3135-3141`), but the role filter drops it. |
| (a) Trace | `row.metadata["tool_trace_ref"]` (written by `_build_reply_metadata`, `routers/agents.py:2859-2868`). It must be a str matching `[0-9a-f]{64}`, the content-hash form (`workforce.py:10508`, `promoted_report_delivery.py:113`). Read it with `trace_analysis.load_trace` (`:572-597`, never raises), then take names from `analyse_trace(entries).tools_used` (`:460-556`, never raises). Each entry's `name` comes from `_entry_name`, `:400-409`. |
| (a) What counts as a lookup | A call, failed or not, to a tool in `ROUTINE_TOOL_IDS \| ELEVATED_TOOL_IDS` (`tools/effect_tiers.py:31-44`), the effect table's read tools: a tool added to the table counts with no second edit, and a read tool the table does not list keeps today's sentence: an `mcp:` tool (tiered by `filed_call_tier`, `effect_tiers.py:105-114`) or a native read such as `discover_work_items` (`work_item_pull_tool.py:207`, offered at `agentic_dispatch.py:3701`). `oracle_query` is in the table (`:32`). Failed calls count because the current-turn rule counts attempted calls (`lookup_claim.py:195`). |
| (a) Failure | No store, an empty id, a row without a valid ref, or a missing or undecodable blob all answer "no lookup", so the sentence is appended as today. `load_trace` logs DEBUG for a missing blob and WARNING for an undecodable one. Any other exception is caught in the helper, logged as WARNING `BF-1013: ...`, and answers "no lookup". That includes the two store reads: step 4m passes `self.ctx.runtime` and the helper reads `chat_thread_store` (a plain attribute, `runtime.py:802`) and `attachment_store` inside its `try`. The second is a property that builds `FilesystemAttachmentStore` on first use (`runtime.py:2354-2362`, `routers/chat.py:1069-1083`, `mkdir` at `attachments/filesystem_store.py:146`) and can raise more than the `AttributeError` that `getattr(..., None)` absorbs; `_persist_tool_trace` already guards the same read (`agentic_dispatch.py:4736-4751`). Nothing from the helper reaches step 4m's own `except` (`reply_pipeline.py:2505-2510`), which would ship the reply unmarked and lose the AD-1285 write sentence already in `suffix` (T7). |
| (b) Cost | Nothing when no claim is found: the helper is called only inside `if claim is not None`, after `assess_lookup_claim`. When a claim is found: one SQL query of at most 12 rows and at most 3 blob reads, stopping at the first hit. `list_messages` is synchronous, so the helper runs it in a worker thread (`asyncio.to_thread`), as the room and crew-session code read the same store (`room_inputs.py:100`, `crew_session.py:7104`); each call opens its own connection (`threads/__init__.py:271`). |
| (c) Scope | This thread only (the query's own filter), this agent only (`author_id`), agent rows only (`role`). Only the tool name leaves the helper, and only into the INFO log line. Nothing from a trace enters the reply or the episode. |
| (d) Where | A new module, `src/probos/cognitive/dm/earlier_lookup.py`, with `earlier_turn_lookup(runtime, *, thread_id, agent_id)`. `lookup_claim.py` and `assess_lookup_claim` do not change, so the S1 signature, every caller and every existing test stay the same. The store access stays out of the runtime-free module (`lookup_claim.py:13`). Passing the runtime rather than two stores is chosen so the guarded reads live in one place; the alternative (guard both reads in step 4m) puts a second `try` in the pipeline step for the same effect. |
| Paths not affected | The group path (`_escalation_steps`, `reply_pipeline.py:559-571`) carries no tool record (`:556-557`), so `assess_lookup_claim` abstains and the helper never runs. Every existing test runtime is a `SimpleNamespace` without `chat_thread_store` or `attachment_store` (`tests/test_ad1295_tool_success_ledger.py:137-144`), so the helper returns None and their expected outputs do not change. |

**Heavier designs rejected:**
- **Any call in a recent turn suppresses the sentence.** Rejected: a turn that only posted or wrote cannot be what "the lookup returned" refers to.
- **A separate list of lookup tool names.** Rejected: it would drift from the effect table, and a tool added to the table counts with no second edit (a read tool the table does not list, an `mcp:` tool or a native read such as `discover_work_items`, keeps today's sentence).
- **A time window, or matching the claim to a particular call.** Rejected: the record-decides rule does not need it.
- **Reading strict-profile traces.** Considered and deferred. Such traces store `tool_digest`, not `name` (`swe_harness/agentic_loop.py:512-566`), and they are opt-in (`config.py:3873-3880`, default `ordinary`). Strict traces therefore show no lookup and keep today's sentence.

## 2. Roles, preconditions and stops

**Interpreter.** The main venv's editable install points at the stale `D:\ProbOS\src`. Every Builder command that imports `probos` sets `PYTHONPATH` to this worktree's `src`:
- Git Bash: `export PYTHONPATH="$(pwd)/src"`
- PowerShell: `$env:PYTHONPATH = (Resolve-Path src).Path`

Below, `$P` stands for `d:/ProbOS/.venv/Scripts/pytest.exe`.

**Preconditions** (the Builder records each one):
- **B0.** `d:/ProbOS/.venv/Scripts/python.exe -c "import probos; print(probos.__file__)"` prints a path under this worktree.
- `git rev-parse HEAD` is `152674fd` or a descendant whose `git diff 152674fd HEAD -- src/probos/cognitive/dm/ tests/test_ad1358_s2_lookup_claim.py` is empty.
- The orchestrator confirms that no other lane's broad gate is running before the Builder's first pytest.

**The Builder may:**
- create `src/probos/cognitive/dm/earlier_lookup.py` (section 3.1) and `tests/test_bf1013_s2_earlier_turn_lookup.py` (section 4);
- edit `src/probos/cognitive/dm/reply_pipeline.py` (section 3.2 only);
- apply P-T1 and P-T2;
- run section 5's commands;
- stage named paths.

**The Builder may not:**
- edit `lookup_claim.py`, `trace_analysis.py`, `effect_tiers.py`, `threads/__init__.py`, `routers/agents.py` or any existing test;
- run the broad gate;
- commit or push (the orchestrator does that);
- `git add -A`.

**Hard stops** (keep the files and report):
- a precondition fails;
- B1's failure set is not exactly the 10 ids in section 4;
- any test in B2's command other than the new file's turns red;
- an import cycle appears;
- a mutant stays green;
- the ledger diff differs from L4.

## 3. C1 source

### 3.1 New file `src/probos/cognitive/dm/earlier_lookup.py`

```python
"""BF-1013 S2 (#1900): did one of this agent's recent replies in this thread run a lookup?

AD-1358 S2's guard (``lookup_claim.py``) appends ``LOOKUP_DISCLOSURE`` when the reply's wording claims a search or
lookup and this turn's tool record holds no call. A reply that reports the lookup an earlier turn ran ("The lookup
returned the entry's title...") trips it, because the guard reads only this turn's record: the sentence is still true
of this turn, but the claim is not about this turn. ``step_4m_write_claim_guard`` calls ``earlier_turn_lookup`` only
after the guard has found a claim, and leaves the sentence off when it returns a tool name. The guard's warning is
logged either way.

Scope: this thread only (``ChatThreadStore.list_messages`` filters on it); rows this agent wrote as an agent; the last
``EARLIER_TURNS`` of them among the thread's newest ``_MESSAGES_READ`` rows. The history read runs in a worker thread:
``ChatThreadStore`` is synchronous and asks async callers to offload it, as the room code does (``room_inputs.py``).
A row's trace is the AD-1203 ``tool_trace_ref`` the route stores on it, read with ``trace_analysis.load_trace``. A
lookup is a call, failed or not, to a tool the effect table lists as a read (``LOOKUP_TOOL_IDS``); a tool outside the
table, an ``mcp:`` tool for one, is not counted. Only that tool name leaves this module.

Every failure keeps today's behaviour: no store, a store accessor that raises, an empty id, a row without a valid ref,
a missing or undecodable trace, or any error answers None, so the sentence is appended. The caller passes the runtime,
not the stores, so no store is read outside this module's ``try``. A strict-profile trace records a digest, not a name, so
it shows no lookup.

Layer: COGNITIVE. Imports the stdlib, ``probos.cognitive.trace_analysis`` and ``probos.tools.effect_tiers``.
"""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any

from probos.cognitive.trace_analysis import analyse_trace, load_trace
from probos.tools.effect_tiers import ELEVATED_TOOL_IDS, ROUTINE_TOOL_IDS

__all__ = ["EARLIER_TURNS", "LOOKUP_TOOL_IDS", "earlier_turn_lookup"]

logger = logging.getLogger(__name__)

#: The tools whose call is a search or lookup: the effect table's routine and elevated sets, each of which reads
#: (``tools/effect_tiers.py``). A tool added to the table is counted here with no second edit. A tool callable outside
#: the table (an ``mcp:`` tool, tiered by ``filed_call_tier``) is not in it, so a lookup through one keeps today's sentence.
LOOKUP_TOOL_IDS: frozenset[str] = ROUTINE_TOOL_IDS | ELEVATED_TOOL_IDS
#: How many of the agent's own replies are looked at, newest first (#1900).
EARLIER_TURNS = 3
#: One bounded query: the thread's newest rows, room for three replies with the Captain's turns and another agent's
#: replies between them.
_MESSAGES_READ = 12
_TRACE_REF = re.compile(r"[0-9a-f]{64}")


def _lookup_in_trace(entries: object) -> str | None:
    """The first ``LOOKUP_TOOL_IDS`` tool a decoded trace called, failed calls included, or None."""
    for name in analyse_trace(entries).tools_used:
        if name in LOOKUP_TOOL_IDS:
            return name
    return None


async def earlier_turn_lookup(runtime: Any, *, thread_id: str, agent_id: str) -> str | None:
    """The lookup tool one of ``agent_id``'s last ``EARLIER_TURNS`` replies in ``thread_id`` called, or None.

    Reads ``runtime.chat_thread_store`` and ``runtime.attachment_store`` inside its own ``try``: the second is a
    property that builds the filesystem store on first use and can raise more than ``AttributeError``
    (``runtime.py:2354-2362``). At most one ``list_messages`` call, made in a worker thread, and ``EARLIER_TURNS``
    trace reads. Never raises an ``Exception``.
    """
    if not thread_id or not agent_id:
        return None
    try:
        thread_store = getattr(runtime, "chat_thread_store", None)
        attachment_store = getattr(runtime, "attachment_store", None)
        if thread_store is None or attachment_store is None:
            return None
        rows = await asyncio.to_thread(
            thread_store.list_messages, thread_id, limit=_MESSAGES_READ, newest=True,
        )
        replies = [row for row in reversed(rows) if row.role == "agent" and row.author_id == agent_id]
        for row in replies[:EARLIER_TURNS]:
            metadata = row.metadata if type(row.metadata) is dict else {}
            ref = metadata.get("tool_trace_ref")
            if type(ref) is not str or _TRACE_REF.fullmatch(ref) is None:
                continue
            name = _lookup_in_trace(await load_trace(attachment_store, ref))
            if name is not None:
                return name
    except Exception:
        logger.warning(
            "BF-1013: the earlier-turn lookup check failed for agent=%s thread=%s; the lookup sentence is "
            "appended as before",
            agent_id, thread_id, exc_info=True,
        )
    return None
```

### 3.2 `src/probos/cognitive/dm/reply_pipeline.py`

**Edit 1, import** (`:31-34`). SEARCH:
```python
from probos.cognitive.dm.lookup_claim import (  # AD-1358 S2 (#1750)
    LOOKUP_DISCLOSURE,
    assess_lookup_claim,
)
```
REPLACE:
```python
from probos.cognitive.dm.earlier_lookup import (  # BF-1013 S2 (#1900)
    EARLIER_TURNS,
    earlier_turn_lookup,
)
from probos.cognitive.dm.lookup_claim import (  # AD-1358 S2 (#1750)
    LOOKUP_DISCLOSURE,
    assess_lookup_claim,
)
```

**Edit 2, docstring** (`:2454-2455`). SEARCH:
```python
        The write verdict abstains whenever no channel ran; the lookup check
        abstains unless ``ctx.tool_invocations`` is a record with no call.
```
REPLACE:
```python
        The write verdict abstains whenever no channel ran; the lookup check
        abstains unless ``ctx.tool_invocations`` is a record with no call.
        BF-1013 S2 (#1900): a found claim gets no sentence when one of the
        agent's last three replies in this thread called a lookup tool
        (``earlier_lookup.py``); the warning is logged either way.
```

**Edit 3, the check** (`:2492-2500`). SEARCH:
```python
            if claim is not None:
                logger.warning(
                    "AD-1358: lookup-claim check agent=%s thread=%s claim=%r: the reply "
                    "claims a search or lookup and the turn's tool record holds no call",
                    self.ctx.agent_id,
                    self.ctx.chat_thread_id,
                    claim,
                )
                suffix += LOOKUP_DISCLOSURE
```
REPLACE:
```python
            if claim is not None:
                logger.warning(
                    "AD-1358: lookup-claim check agent=%s thread=%s claim=%r: the reply "
                    "claims a search or lookup and the turn's tool record holds no call",
                    self.ctx.agent_id,
                    self.ctx.chat_thread_id,
                    claim,
                )
                # BF-1013 S2 (#1900): the claim may report an earlier turn's lookup. Asked only
                # once a claim is found, so a turn without one reads nothing.
                # The helper reads the stores itself, inside its own try (the
                # attachment store is a property that can raise).
                earlier = await earlier_turn_lookup(
                    self.ctx.runtime,
                    thread_id=self.ctx.chat_thread_id,
                    agent_id=self.ctx.agent_id,
                )
                if earlier is None:
                    suffix += LOOKUP_DISCLOSURE
                else:
                    logger.info(
                        "BF-1013: no lookup sentence for agent=%s thread=%s: one of the agent's "
                        "last %d replies in this thread called %s",
                        self.ctx.agent_id,
                        self.ctx.chat_thread_id,
                        EARLIER_TURNS,
                        earlier,
                    )
```
The INFO text avoids the words "lookup-claim check", which S1's tests and `test_ad1358_s2_a2_repairs.py:268` look for.

## 4. C1 tests: new file `tests/test_bf1013_s2_earlier_turn_lookup.py`

The module imports nothing from `earlier_lookup`, so the file collects on the unfixed code. Only T6 imports the new module, inside its function. T1 to T8 are the test functions in file order (T8 is the last).

```python
"""BF-1013 S2 (#1900): a reply that reports a lookup an earlier turn ran gets no empty-record sentence.

Contract: prompts/bf-1013-s2-earlier-turn-lookup.md. Real objects: the route's reconstruction over the real producer
chain (``_ctx_for_turn``), a real ``ChatThreadStore`` on SQLite, traces built by the real producer
(``build_tool_trace_payload``) and the real pipeline. The attachment store is a stand-in with the real read contract
(the bytes, or ``FileNotFoundError``; ``attachments/store.py:59-61``). Nothing here imports ``earlier_lookup`` at module
level, so the file runs against the unfixed code.
"""

from __future__ import annotations

import asyncio
import hashlib
import itertools
import logging
import threading
from types import SimpleNamespace

import pytest

from probos.cognitive.dm.lookup_claim import LOOKUP_DISCLOSURE
from probos.cognitive.dm.reply_pipeline import DmReplyPipeline
from probos.cognitive.dm.write_ledger import (
    WRITE_CHANNEL_NOTEBOOK,
    ClaimVerdict,
    WriteLedger,
    disclosure_for,
)
from probos.cognitive.swe_harness.agentic_loop import build_tool_trace_payload
from probos.dm_reply import ToolInvocations
from probos.threads import ChatThreadStore
from probos.tools.effect_tiers import ELEVATED_TOOL_IDS, ROUTINE_TOOL_IDS
from tests.test_ad1295_tool_success_ledger import _CapturingEpisodicMemory, _agentic_result, _runtime
from tests.test_ad1358_s2_lookup_claim import _ctx_for_turn

_LOGGER = "probos.cognitive.dm.reply_pipeline"
#: Ezri's reply (#1900, second comment, 2026-11-28 20:30 MST), on a turn that ran no tool.
_EZRI = "The lookup returned the entry's title and its first line..."
_HERE, _ELSEWHERE = "here", "elsewhere"


class _Blobs:
    """The AttachmentStore read contract: the bytes, or FileNotFoundError when absent."""

    def __init__(self) -> None:
        self.blobs: dict[str, bytes] = {}
        self.reads: list[str] = []

    def put_trace(self, *calls: tuple[str, bool], ref: str | None = None) -> str:
        result = _agentic_result(list(calls))
        _entries, blob = build_tool_trace_payload(
            result.tool_calls, result.tool_results, output_max_chars=2000, blob_max_bytes=0,
        )
        return self.put_raw(blob, ref=ref)

    def put_raw(self, blob: bytes, *, ref: str | None = None) -> str:
        key = ref if ref is not None else hashlib.sha256(blob).hexdigest()
        self.blobs[key] = blob
        return key

    async def read(self, content_hash: str) -> bytes:
        self.reads.append(content_hash)
        if content_hash not in self.blobs:
            raise FileNotFoundError(content_hash)
        return self.blobs[content_hash]


class _Threads:
    """A real ChatThreadStore whose ``list_messages`` calls are recorded, with the thread each ran on."""

    def __init__(self, store: ChatThreadStore) -> None:
        self.store = store
        self.calls: list[tuple[str, dict]] = []
        self.threads: list[int] = []

    def list_messages(self, thread_id: str, **kwargs):
        self.calls.append((thread_id, kwargs))
        self.threads.append(threading.get_ident())
        return self.store.list_messages(thread_id, **kwargs)


class _BrokenThreads:
    def list_messages(self, thread_id: str, **kwargs):
        raise RuntimeError("thread store down")


_TRACES = {
    "lookup": lambda b: b.put_trace(("oracle_query", True), ("oracle_query", True)),
    "failed": lambda b: b.put_trace(("oracle_query", False)),
    "web": lambda b: b.put_trace(("web_search", True)),
    "write": lambda b: b.put_trace(("ward_room_post", True)),
    "missing": lambda b: "0" * 64,
    "garbage": lambda b: b.put_raw(b"not json"),
    "not-a-hash": lambda b: b.put_trace(("oracle_query", True), ref="trace-1"),
}


def _reply(trace: str | None = None, *, author: str = "a1", role: str = "agent", where: str = _HERE) -> tuple:
    return (where, author, role, trace)


_ASK = (_HERE, "captain", "captain", None)


def _turn(tmp_path, rows, *, reply: str = _EZRI, calls=()):
    """A thread holding ``rows`` (oldest first), then this turn's context: ``reply`` with ``calls`` in its record."""
    store = ChatThreadStore(tmp_path / "threads.db", clock=itertools.count(1000.0).__next__)
    threads, blobs = _Threads(store), _Blobs()
    ids = {
        _HERE: store.create_thread(title="Ezri", participants=["a1"]).id,
        _ELSEWHERE: store.create_thread(title="Ezri, earlier", participants=["a1"]).id,
    }
    for where, author, role, trace in rows:
        metadata = {"intent_id": "i-0"}
        if trace is not None:
            metadata["tool_trace_ref"] = _TRACES[trace](blobs)
        store.append_message(
            ids[where], author_id=author, role=role,
            body="Hello Ezri" if role == "captain" else "Noted.", metadata=metadata,
        )
    runtime = _runtime(episodic=_CapturingEpisodicMemory())
    runtime.chat_thread_store = threads
    runtime.attachment_store = blobs
    ctx = _ctx_for_turn(_agentic_result(list(calls)), reply, runtime=runtime)
    ctx.chat_thread_id = ids[_HERE]
    return ctx, threads, blobs


def _messages(caplog) -> list[str]:
    return [record.getMessage() for record in caplog.records]


def test_ezri_reporting_the_previous_turns_lookup_gets_no_sentence(tmp_path, caplog) -> None:
    caplog.set_level(logging.INFO, logger=_LOGGER)
    ctx, _threads, blobs = _turn(tmp_path, [_ASK, _reply("lookup"), _ASK])
    assert ctx.tool_invocations == ToolInvocations(), "premise: this turn's record is empty"

    asyncio.run(DmReplyPipeline(ctx).run())

    assert ctx.response_text == _EZRI
    assert DmReplyPipeline(ctx).build_response()["response"] == _EZRI
    assert ctx.runtime.episodic_memory.stored[0].outcomes[0]["response"] == _EZRI
    messages = _messages(caplog)
    assert any("AD-1358: lookup-claim check" in m and "The lookup returned" in m for m in messages)
    assert any(m.startswith("BF-1013:") and "oracle_query" in m for m in messages)
    assert len(blobs.reads) == 1


_ROWS = [
    pytest.param([_reply("lookup"), _ASK, _reply(), _ASK, _reply(), _ASK], False, id="three-back"),
    pytest.param([_reply("lookup"), _ASK, _reply(), _ASK, _reply(), _ASK, _reply(), _ASK], True, id="four-back"),
    pytest.param([_ASK, _reply(), _ASK, _reply(), _ASK], True, id="no-recent-lookup"),
    pytest.param([_ASK, _reply("write"), _ASK], True, id="write-only"),
    pytest.param([_ASK, _reply("failed"), _ASK], False, id="failed-lookup"),
    pytest.param([_ASK, _reply("web"), _ASK], False, id="elevated-read"),
    pytest.param([_ASK, _reply("lookup", author="a2"), _reply(), _ASK], True, id="other-agent"),
    pytest.param([_reply("lookup", where=_ELSEWHERE), _ASK, _reply(), _ASK], True, id="other-thread"),
    pytest.param([_ASK, _reply("lookup", role="system"), _ASK], True, id="system-row"),
    pytest.param([_ASK, _reply("missing"), _ASK], True, id="missing-blob"),
    pytest.param([_ASK, _reply("garbage"), _ASK], True, id="undecodable-blob"),
    pytest.param([_ASK, _reply("not-a-hash"), _ASK], True, id="ref-not-a-hash"),
    pytest.param([_ASK, _reply()] * 8 + [_ASK, _reply("lookup"), _ASK], False, id="long-thread"),
]


@pytest.mark.parametrize(("rows", "appended"), _ROWS)
def test_the_sentence_follows_the_agents_recent_replies(rows, appended, tmp_path, caplog) -> None:
    caplog.set_level(logging.WARNING, logger=_LOGGER)
    ctx, _threads, _blobs = _turn(tmp_path, rows)

    asyncio.run(DmReplyPipeline(ctx).step_4m_write_claim_guard())

    assert ctx.response_text == (_EZRI + LOOKUP_DISCLOSURE if appended else _EZRI)
    assert any("AD-1358: lookup-claim check" in m and "The lookup returned" in m for m in _messages(caplog))


@pytest.mark.parametrize(("reply", "calls"), [
    pytest.param("Good morning, Captain.", (), id="no-claim"),
    pytest.param(_EZRI, (("oracle_query", True),), id="this-turn-ran-a-lookup"),
])
def test_a_turn_with_no_claim_to_disclose_reads_nothing(reply, calls, tmp_path) -> None:
    ctx, threads, blobs = _turn(tmp_path, [_ASK, _reply("lookup"), _ASK], reply=reply, calls=calls)

    asyncio.run(DmReplyPipeline(ctx).step_4m_write_claim_guard())

    assert ctx.response_text == reply
    assert threads.calls == [] and blobs.reads == []


def test_reads_are_bounded(tmp_path) -> None:
    ctx, threads, blobs = _turn(tmp_path, [_ASK, _reply("write")] * 5 + [_ASK])

    asyncio.run(DmReplyPipeline(ctx).step_4m_write_claim_guard())

    assert ctx.response_text == _EZRI + LOOKUP_DISCLOSURE
    assert threads.calls == [(ctx.chat_thread_id, {"limit": 12, "newest": True})]
    assert 1 <= len(blobs.reads) <= 3


def test_a_failing_thread_store_keeps_todays_sentence(tmp_path, caplog) -> None:
    caplog.set_level(logging.WARNING)
    ctx, _threads, _blobs = _turn(tmp_path, [_ASK])
    ctx.runtime.chat_thread_store = _BrokenThreads()

    asyncio.run(DmReplyPipeline(ctx).step_4m_write_claim_guard())

    assert ctx.response_text == _EZRI + LOOKUP_DISCLOSURE
    assert ctx.write_disclosure_suffix == LOOKUP_DISCLOSURE
    messages = _messages(caplog)
    assert any(m.startswith("BF-1013:") for m in messages)
    assert not any("write-claim guard raised" in m for m in messages)


def test_the_lookup_tools_are_the_effect_tables_reads() -> None:
    from probos.cognitive.dm.earlier_lookup import LOOKUP_TOOL_IDS  # here, so the file collects on the unfixed code

    assert LOOKUP_TOOL_IDS == ROUTINE_TOOL_IDS | ELEVATED_TOOL_IDS
    assert {"oracle_query", "web_search"} <= LOOKUP_TOOL_IDS
    assert "ward_room_post" not in LOOKUP_TOOL_IDS


class _StoreCannotBeBuilt(SimpleNamespace):
    """A runtime whose ``attachment_store`` property raises, as the real one can (``runtime.py:2354-2362``)."""

    @property
    def attachment_store(self):
        raise OSError("the attachments directory cannot be created")


def test_an_attachment_store_that_cannot_be_built_keeps_both_sentences(tmp_path, caplog) -> None:
    caplog.set_level(logging.WARNING)
    # A real lookup in the previous reply: the lookup sentence survives only because the store read failed.
    ctx, _threads, _blobs = _turn(tmp_path, [_ASK, _reply("lookup"), _ASK])
    ctx.runtime = _StoreCannotBeBuilt(**{k: v for k, v in vars(ctx.runtime).items() if k != "attachment_store"})
    ctx.write_ledger = WriteLedger().consulted_with(WRITE_CHANNEL_NOTEBOOK, wrote=False)
    both = disclosure_for(ClaimVerdict.MARKER_WROTE_NOTHING) + LOOKUP_DISCLOSURE
    assert disclosure_for(ClaimVerdict.MARKER_WROTE_NOTHING), "premise: the AD-1285 write sentence applies"

    asyncio.run(DmReplyPipeline(ctx).step_4m_write_claim_guard())

    assert ctx.response_text == _EZRI + both
    assert ctx.write_disclosure_suffix == both
    messages = _messages(caplog)
    assert any(m.startswith("BF-1013:") for m in messages)
    assert not any("write-claim guard raised" in m for m in messages)


def test_the_history_read_runs_off_the_event_loop_thread(tmp_path) -> None:
    ctx, threads, _blobs = _turn(tmp_path, [_ASK, _reply("lookup"), _ASK])
    loop_thread = threading.get_ident()

    asyncio.run(DmReplyPipeline(ctx).step_4m_write_claim_guard())

    assert ctx.response_text == _EZRI, "premise: the read ran and found the earlier lookup"
    assert len(threads.threads) == 1 and threads.threads[0] != loop_thread
```

T7 replaces the runtime with one whose `attachment_store` is a raising property. The key is left out of the keyword arguments because `SimpleNamespace.__init__` cannot set a property that has no setter.

**Case map to the request** (#1900's table rows):

| Request | Case |
|---|---|
| Ezri, previous turn's trace holds `oracle_query`: no sentence, WARNING still logged | T1 (end-to-end through `run()`), plus T2 `three-back` |
| Same sentence, no recent lookup: sentence | `no-recent-lookup`, `write-only` |
| Lookup four replies back: sentence | `four-back` |
| Another agent's lookup in the thread: sentence | `other-agent` (also `other-thread`, `system-row`) |
| Unreadable trace: sentence | `missing-blob`, `undecodable-blob`, `ref-not-a-hash`, T5 (thread store raises) |
| A store accessor that raises (amendment b1013s2amend1): the write sentence and the lookup sentence both kept | T7 (`attachment_store` property raises `OSError`) |
| The history read must not block the event loop (review round 1, P2) | T8 (the read runs on a worker thread, not the loop's) |

**The 10 ids that must fail on the unfixed code (B1)**, each because the sentence is appended, or because the BF-1013 log or the module is absent:
1. `test_ezri_reporting_the_previous_turns_lookup_gets_no_sentence`
2. `test_the_sentence_follows_the_agents_recent_replies[three-back]`
3. `test_the_sentence_follows_the_agents_recent_replies[failed-lookup]`
4. `test_the_sentence_follows_the_agents_recent_replies[elevated-read]`
5. `test_the_sentence_follows_the_agents_recent_replies[long-thread]`
6. `test_reads_are_bounded` (no `list_messages` call)
7. `test_a_failing_thread_store_keeps_todays_sentence` (no `BF-1013:` line)
8. `test_the_lookup_tools_are_the_effect_tables_reads` (`ModuleNotFoundError`)
9. `test_an_attachment_store_that_cannot_be_built_keeps_both_sentences` (no `BF-1013:` line; on the unfixed code both sentences are appended because step 4m never reads the store, so only the log assertion fails)
10. `test_the_history_read_runs_off_the_event_loop_thread` (on the unfixed code the sentence is appended, so the premise assertion fails)

Every other case passes on the unfixed code. These are guards against an over-broad fix, and section 5's mutants turn them red.

## 5. Builder milestones (paste every summary line)

All from the worktree root, with `PYTHONPATH` set (section 2).

| # | Step | Command | Expect |
|---|---|---|---|
| B0 | Interpreter premise | section 2 | the worktree path |
| B1 | Section 4 only (source untouched) | `$P tests/test_bf1013_s2_earlier_turn_lookup.py -q -n 0 -rf` | exactly the 10 ids of section 4 fail |
| B2 | Section 3 | `$P tests/test_bf1013_s2_earlier_turn_lookup.py tests/test_ad1358_s2_lookup_claim.py tests/test_ad1358_s2_a2_repairs.py tests/test_ad1285_write_claim_guard.py tests/test_ad1295_tool_success_ledger.py tests/test_ad726_dm_reply_pipeline.py -q -n 0` | all green; record the summary line |
| B3 | Mutations: each applied alone, run with `$P tests/test_bf1013_s2_earlier_turn_lookup.py -q -n 0 -rf`, then reverted. Afterwards `git diff --stat` shows only C1's three files. | see the table below | each mutant red, or **stop** |
| B4 | After revert | B2's command again | green, same counts as B2 |
| L1-L4 | After P-T1 and P-T2 | section 6 | as stated |

| Mutant | Change | Must turn red |
|---|---|---|
| M1 | drop `and row.author_id == agent_id` | `other-agent` |
| M2 | drop `row.role == "agent" and` | `system-row` |
| M3 | `EARLIER_TURNS = 4` | `four-back` |
| M4 | `EARLIER_TURNS = 2` | `three-back` |
| M5 | `newest=True` to `newest=False` | `long-thread`, `test_reads_are_bounded` |
| M6 | drop the `_TRACE_REF.fullmatch(ref) is None` test (keep the `type` test) | `ref-not-a-hash` |
| M7 | `LOOKUP_TOOL_IDS = ROUTINE_TOOL_IDS` | `elevated-read`, T6 |
| M8 | replace the `except Exception:` body with `raise` | `test_a_failing_thread_store_keeps_todays_sentence`, T7 |
| M9 | in step 4m, move the `earlier = await earlier_turn_lookup(...)` statement above `claim = assess_lookup_claim(...)` | both `test_a_turn_with_no_claim_to_disclose_reads_nothing` cases |
| M10 | in `earlier_turn_lookup`, move the line `attachment_store = getattr(runtime, "attachment_store", None)` from inside the `try` to just above `try:` (the store is read outside the helper's guard, as the first draft's step 4m did) | T7 (the `OSError` reaches step 4m's `except`: the reply ships with neither sentence and "write-claim guard raised" is logged) |
| M11 | in `earlier_turn_lookup`, replace the `await asyncio.to_thread(...)` call by the inline `thread_store.list_messages(...)` | T8 |

B3 is the campaign of record. The base tree is `152674fd`. At B4 the Builder records the `sha256` of `earlier_lookup.py`, `reply_pipeline.py` and the test file. A reviewer whose files have the same hashes does not run the campaign again. If a file differs, rerun the mutants that touch it: M1 to M8, M10 and M11 for `earlier_lookup.py`, M9 for `reply_pipeline.py`, and the mutant of any changed row for the test file.

## 6. C2 trackers: `PROGRESS.md`, `DECISIONS.md` and the ledger pair

**What now reads shipped.**
- The PROGRESS head starts `**BF-1013 S2` and puts `shipped` inside its first 120 characters, with no `open` before it (`gen_ad_ledger.py:126-139`, `:176-184`). BF-1013 then resolves `shipped`: "a tracker head marks it closed/shipped" (`:483-484`).
- S1's head (`PROGRESS.md:3`, "open") stays as written. It is history, and the generator reports the pair as "the trackers disagree: allocated-open, shipped. Resolved as `shipped`", the same as `BF-1006` (`open-ads-report.md:308`).
- The DECISIONS heading keeps the S1 form, `### #1900 S2 -- ...`. Markup is stripped and the line then starts with `1900`, so it is not an entry head (`gen_ad_ledger.py:207-211`).
- Commit subjects and the PR title start `#1900 S2:`, so they add no git token (`:331-335`, `_leading_tokens` `:161-163`).

Fill `<date>` with the commit date. There are no other placeholders.

**P-T1** (`PROGRESS.md`). SEARCH is `:1-3` at the base. If main has moved, use the newest entry's first line and repeat it in REPLACE.
SEARCH:
```
# ProbOS Progress

**BF-1013 S1 (2026-12-04), #1900 -- open, slice 1 of 2: the lookup-claim guard passes over a claim inside a clause about another time.**
```
REPLACE:
```
# ProbOS Progress

**BF-1013 S2 (<date>), #1900 -- shipped, slice 2 of 2: a reply that reports an earlier turn's lookup gets no empty-record sentence.**
- **The change.** Once the AD-1358 guard finds a lookup claim on a turn with an empty tool record, `step_4m_write_claim_guard` asks `earlier_turn_lookup` (`cognitive/dm/earlier_lookup.py`). The helper reads the `tool_trace_ref` of the agent's last three replies in this thread and checks whether any of them called a tool in the effect table's read sets. If one did, the sentence is left off. The AD-1358 warning is still logged, and an INFO line names the tool. Ezri's "The lookup returned the entry's title..." after a turn of two `oracle_query` calls no longer gets the sentence.
- **Bounds.** Nothing is read without a claim. With a claim: one query of at most 12 rows and at most three trace reads, from this thread and this agent only. Any failure keeps the sentence. The query runs in a worker thread.
- **Recorded limit.** A new false lookup claim within three replies of a real lookup goes without the sentence, though the warning records it. Strict-profile traces carry no tool name and keep the sentence. A lookup made through a tool the effect table does not list, an `mcp:` tool or a native read such as `discover_work_items`, keeps the sentence too.
- **Closes #1900** with S1 (#2058). Contract `prompts/bf-1013-s2-earlier-turn-lookup.md`.

**BF-1013 S1 (2026-12-04), #1900 -- open, slice 1 of 2: the lookup-claim guard passes over a claim inside a clause about another time.**
```

**P-T2** (`DECISIONS.md`). SEARCH is `:11-13` at the base, with the same rule if main has moved.
SEARCH:
```
## Era V — Civilization (Phases 31-36)

### #1900 S1 -- BF-1013: time words before a lookup claim select no disclosure (2026-12-04, #1900)
```
REPLACE:
```
## Era V — Civilization (Phases 31-36)

### #1900 S2 -- BF-1013: a lookup claim after a recent real lookup selects no disclosure (<date>, #1900)

- *Scope.* `step_4m_write_claim_guard` asks `earlier_turn_lookup` (`cognitive/dm/earlier_lookup.py`) after `assess_lookup_claim` has found a claim. `lookup_claim.py` is unchanged and stays runtime-free. The history read runs in a worker thread, as `ChatThreadStore` asks of async callers. Contract `prompts/bf-1013-s2-earlier-turn-lookup.md`.
- *Rule.* A claim gets no sentence when one of this agent's last three replies in this thread has a trace (`tool_trace_ref`) with a call, failed or not, to a tool in `ROUTINE_TOOL_IDS | ELEVATED_TOOL_IDS`. The AD-1358 warning is logged either way.
- *Lookup set.* The effect table's routine and elevated ids, not a list of its own, so a tool added to the table counts with no second edit. A read tool the table does not list keeps the sentence: an `mcp:` tool (tiered by `filed_call_tier`, `tools/effect_tiers.py`) or a native read such as `discover_work_items` (`tools/work_item_pull_tool.py`). A turn that only wrote or posted does not count.
- *Third-person exemption rejected.* It would pass over AD-1358 S2's founding live case ("The Ship's Records search turned up nothing either.").
- *Recorded limits.* A new false lookup claim within three replies of a real lookup goes without the sentence. It is the record-decides trade-off: a miss costs a true sentence, never a false one. Strict-profile traces record a digest, not a name, so they show no lookup and keep the sentence.
- *Failure.* No store, an invalid ref, a missing or undecodable trace, or an error keeps today's sentence. The helper never raises into the guard.

### #1900 S1 -- BF-1013: time words before a lookup claim select no disclosure (2026-12-04, #1900)
```

**Ledger pair** (in C2):
- **L1:** `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py` (not `--online`). Stage `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json` as written.
- **L2:** `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py --check` exits 0.
- **L3:** `$P tests/test_ad1184_ad_ledger.py -q -n 0` is green.
- **L4:** `git diff -- docs/development/open-ads-report.md` shows only these changes, plus line shifts:
  - The `BF-1013` row leaves "Allocated and open" (`:111`).
  - "61 numbers" becomes 60 (`:57`).
  - BF `allocated-open` goes from 13 to 12 (`:49`).
  - BF `shipped` goes from 649 to 650 (`:53`).
  - The BF Shipped list's `1012, 1030-1031` becomes `1012-1013, 1030-1031` (`:152`).
  - A new line `` - `BF-1013` — the trackers disagree: allocated-open, shipped. Resolved as `shipped`. `` appears after `BF-1006`'s (`:308`).
  - The `git log` provenance line changes (`:38`).
  - Any number whose new evidence is a commit subject on main after `6b514982` may change; the Builder lists each one.

  Anything else is a **stop**.

**Commits** (orchestrator). Run `git diff --cached --stat` before each and stop on an unexpected file with more than 200 deletions.
- C1: `earlier_lookup.py`, `reply_pipeline.py` and the new test file. Subject: `#1900 S2: a lookup claim after the agent's recent real lookup gets no empty-record sentence (Refs #1900)`.
- C2: `PROGRESS.md`, `DECISIONS.md` and the ledger pair. Subject: `#1900 S2: the trackers and the ledger pair (Refs #1900)`.

## 7. Review, gate, PR and closure (orchestrator)

**Diff Reviewer, one round on C1 and C2.** The consumers are the route's reply (`routers/agents.py:3870-3904`), the stored episode and the AD ledger test. Properties to verify:
1. The step 4m diff is confined to Edits 1 to 3. The AD-1358 WARNING call is byte-identical to the base, and `suffix += LOOKUP_DISCLOSURE` is reached on every path where `earlier` is None.
2. `earlier_turn_lookup` is awaited only inside `if claim is not None`. A turn with no claim, or with a non-empty or incomplete record, makes no store call (T3, M9).
3. Rows outside this thread, rows by another author and non-agent rows can never decide the outcome. At most one `list_messages` call and at most `EARLIER_TURNS` reads happen per turn. The history read runs in a worker thread.
4. No path from the helper raises into step 4m: an `Exception` anywhere in it, including the reads of `runtime.chat_thread_store` and the `runtime.attachment_store` property, returns None with a `BF-1013:` WARNING. Step 4m passes `self.ctx.runtime` and evaluates no store attribute itself, so nothing new in step 4m sits outside the helper's `try`. `CancelledError` is not swallowed.
5. Nothing read from a trace reaches `response_text`, the episode or a log line, except the one tool name in the INFO line.
6. `lookup_claim.py`, `assess_lookup_claim`'s signature and every existing test file are byte-identical to the base. The new module imports only the stdlib, `probos.cognitive.trace_analysis` and `probos.tools.effect_tiers`.
7. T1 runs through `DmReplyPipeline.run()` on an empty record, asserts that premise, and checks the reply, `build_response()`, the stored episode, the kept WARNING and the INFO line.
8. BF-1013 resolves `shipped` from the S2 PROGRESS head. No commit subject or DECISIONS heading has `BF-1013` as its head token. `gen_ad_ledger.py --check` exits 0.
9. T7 drives the real `step_4m_write_claim_guard` with a runtime whose `attachment_store` property raises, on a turn where the AD-1285 write sentence and a lookup claim both apply and the previous reply holds a real lookup. It asserts that `response_text` and `write_disclosure_suffix` carry both sentences, that a `BF-1013:` line is logged and that "write-claim guard raised" is not. M10 turns it red.
10. T8 shows the read runs on a worker thread, not the event loop's thread; M11 turns it red.

**Gate.** Merge the base into the branch first. Then run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1013-s2 --receipt logs/gates/bf-1013-s2.receipt.json`. The worker count follows **Gate workers**; add `--select` only if **Selected gate status** reads in effect.

**Window.**
- Do not start the gate between 07:15Z on 2026-12-05 and the end of the nightly run (first scheduled night, 08:00Z).
- Start it before 07:15Z only if the time left exceeds the last canonical receipt's duration plus 20 minutes.
- Run only one lane's frozen broad gate at a time: the other lane starts no pytest while it runs.

**PR.** Title `#1900 S2: a lookup claim after the agent's recent real lookup gets no empty-record sentence`. The body carries `Refs #1900` (no closing keyword), B1's 10 red ids, B2's summary, B3's mutant record and the receipt. Merge on green CI and `scripts/nightly_status.py --check-merge`.

**Closure of #1900 (after the merge).** Post one comment on #1900 linking PR #2058 (S1) and this PR, each with one line saying what it changed. Then close #1900 as completed. If the merge does not happen, #1900 stays open.

## 8. Acceptance criteria

- [ ] B0 and the other preconditions are recorded.
- [ ] B1's failure set is exactly the 10 ids.
- [ ] B2 and B4 are green.
- [ ] B3 shows every mutant red, with the file hashes recorded.
- [ ] L1 to L4 are as stated, and BF-1013 resolves `shipped`.
- [ ] The Diff Reviewer round leaves no unresolved Critical or High finding.
- [ ] There is one canonical receipt for the batch head, PR CI is green, and #1900 is closed after the merge with the comment of section 7.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**What this does not change:**
- `lookup_claim.py` (`_CLAIMS`, `_NOT_A_CLAIM_BEFORE`, masking, `LOOKUP_DISCLOSURE`, `assess_lookup_claim`);
- the write-claim verdict (AD-1285);
- the route and the row metadata (`routers/agents.py`);
- `ChatThreadStore`, `trace_analysis` and the effect table;
- the group path;
- strict-profile trace reading;
- S3's memory recall (`_MEMORY_AFTER`).

**Tracking:** `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2) and the ledger pair. `roadmap.md` gets no row: its Bug Tracker has no BF-9xx or BF-10xx rows (Absence Verified).

## 9. Prior Art and Blind Spots

This is a bug fix in ProbOS-specific plumbing (a tool record joined to a thread row), so no external search was run. `docs/research/reference-projects.md` was not examined because no design from outside is in question.

Blind spots:
- **Promoted reports** (`turn_promotion.py:1405`, `promoted_report_delivery.py:115`) may also write an agent-authored row with a `tool_trace_ref`. If so, such a row counts as one of the agent's three replies. That is correct: it is the agent's own message, backed by a record.
- **A main chat whose roster is empty by design** (`threads/__init__.py:128-129`) mixes agents. The `author_id` filter keeps each agent to its own rows, and the 12-row window can leave fewer than three of them. The cost is a true sentence.
- **Ties in `created_at`**: ordering among identical timestamps is not defined by the query (`:1597-1599`). One reply at the edge of the three may fall in or out, and either way the sentence stays true.
- **The history read runs in a worker thread** (review round 1, P2). `ChatThreadStore` is synchronous (`threads/__init__.py:249-250`) and opens a connection per call (`:271`), so `asyncio.to_thread` is safe, as at `room_inputs.py:100`, `crew_session.py:7104` and `tools/conversation_scope.py:23`. Under a held database lock the read waits as long as before, but the event loop stays free (T8).
- **The attachment store may be built here** (amendment b1013s2amend1). On a claim turn the helper reads the `runtime.attachment_store` property, which builds and caches the filesystem store if nothing has yet. An agentic turn has normally built it already (`_persist_tool_trace` reads it, `agentic_dispatch.py:4737`). If the build raises, the helper answers None and both sentences are kept (T7).

## 10. Verified Against Codebase (2026-12-04, worktree at `152674fd`)

```
git log --oneline -1                                       -> 152674fd Merge pull request #2058 ...
Read src/probos/cognitive/dm/lookup_claim.py (whole)       -> 3-6 record decides; 13 layer; 26-28 LOOKUP_DISCLOSURE; 40-41 "(the|my) ... lookup ... returned";
                                                              166-170 _NOT_A_CLAIM_BEFORE (S1 words); 191-200 assess_lookup_claim (195 attempted or succeeded)
Read reply_pipeline.py:1-60                                -> 31-34 lookup_claim import block
Read reply_pipeline.py:2430-2511                           -> 2454-2455 docstring lines; 2487-2491 assess call; 2492-2500 warning + suffix; 2505-2510 outer except
Grep 'thread_store|chat_thread_id|tool_trace_ref' reply_pipeline.py -> 162 chat_thread_id; 361-363, 1877-1883 getattr(runtime,"chat_thread_store") + sync get_thread
Grep 'lookup_record_incomplete' reply_pipeline.py          -> 192 default False
Read reply_pipeline.py:530-571                             -> _escalation_steps includes 4m; 556-557 group replies carry no tool invocations
Grep 'attachment_store|chat_thread_store' cognitive/dm     -> reply_pipeline 1678, 1817 (gated on artifact_store); no other thread-store use
Read routers/agents.py:2845-2874                           -> 2859-2868 _build_reply_metadata copies tool_trace_ref
Read routers/agents.py:3820-3914                           -> 3845 chat_thread_id; 3870 pipeline.run(); 3893-3904 agent row appended after, author_id=agent_id, role="agent"
Read routers/agents.py:3132-3141                           -> captain row appended before the run
Read threads/__init__.py:199-217, 1379-1427, 1428-1568, 1570-1608, 2077-2090, 253-275, 285-340
                                                           -> ChatThreadMessage fields; append_message validation (role set, id regex :120); list_messages(limit, before, newest);
                                                              _row_to_message metadata dict ({} on bad JSON); ChatThreadStore(db_path, clock=, id_factory=); create_thread
Grep 'self.chat_thread_store' runtime.py                   -> 802 ChatThreadStore(...)
Grep 'attachment_store' runtime.py                         -> 2355 property
Read attachments/store.py:59-61 (via Grep)                 -> async read -> bytes, FileNotFoundError if absent
Read cognitive/trace_analysis.py:390-608                   -> 400-409 _entry_name; 460-556 analyse_trace (tools_used, never raises); 572-597 load_trace (DEBUG on read error, WARNING on bad JSON)
Read cognitive/agentic_dispatch.py:4664-4703, 4760-4829    -> crew_trace blob = build_tool_trace_payload(...) sha256
Read cognitive/swe_harness/agentic_loop.py:408-576         -> ordinary entries keep ToolCallRequest keys (name); strict entries carry tool_digest only (512-566)
Grep 'class ProtectedExecutionConfig' config.py            -> 3873 enabled False; 3874 profile "ordinary"; 3880 effect_broker_enabled False
Read tools/effect_tiers.py (whole)                         -> 31-35 ROUTINE_TOOL_IDS (oracle_query); 42-44 ELEVATED_TOOL_IDS (web_search); stdlib-only imports
Read cognitive/action_accounting.py:1-90                   -> 47-48 oracle_query / ward_room_lookup are triage tags, not trace tool names
Grep '"ward_room_lookup"' src                              -> cognitive_agent 6006/6028/6607, sub_tasks/query.py 423-465 (a sub-task key, not an agentic tool)
Read tests/test_ad1295_tool_success_ledger.py:88-185       -> 92 _CapturingEpisodicMemory; 137-144 _runtime SimpleNamespace (no stores); 147-169 _make_ctx; 172-185 _agentic_result
Read tests/test_ad1358_s2_lookup_claim.py:1-90             -> 24-32 imports; 39 records-search; 43-55 _ctx_for_turn; 58-70 disclosed e2e
Read tests/test_ad1346_admission_service.py:636-667        -> census is of admission importers; the new module imports no admission
Grep 'ROUTINE_TOOL_IDS|ELEVATED_TOOL_IDS' src,tests        -> no consumer census
Read scripts/gen_ad_ledger.py:113-224, 320-342, 437-489    -> head parsing, 120 window, DECISIONS heading = shipped, classify (483-484 tracker head shipped)
Read docs/development/open-ads-report.md:25-60, 146-166, 296-311 -> 38, 49 (13), 53 (649), 57 (61), 111 BF-1013 row, 152 BF shipped list, 308 BF-1006 disagreement
Read PROGRESS.md:1-4, DECISIONS.md:9-20                    -> P-T1 and P-T2 SEARCH text
Glob tests/test_{ad726_dm_reply_pipeline,ad1285_write_claim_guard,ad1184_ad_ledger,ad1358_s2_a2_repairs}.py -> all exist
Grep 'step_4m_write_claim_guard\(\)' tests               -> direct step calls are precedent (test_ad1285:410, test_ad1295:515)
Read reply_pipeline.py:175-177                             -> write_ledger default_factory; pre_write_disclosure_body / write_disclosure_suffix default None
Grep 'inspect.getfile' tests/test_ad933_group_chat_escalation.py -> 312-318: DmReplyPipeline must resolve to <root>/src (why PYTHONPATH is set)
```

**Amendment b1013s2amend1 (2026-12-05), checked by the Architect in this worktree:**
```
Read runtime.py:2352-2363                                  -> 2354-2362 attachment_store is a @property calling routers/chat._get_attachment_store
Read routers/chat.py:1066-1083                             -> 1077 runtime.config.attachments; 1078 _resolve_attachments_dir; 1079 FilesystemAttachmentStore(root); cached per runtime
Grep 'mkdir|def __init__|index\.json' attachments/filesystem_store.py -> 138 __init__; 146 self._root.mkdir(parents=True, exist_ok=True); 150 .index.json
Read agentic_dispatch.py:4734-4753                         -> 4736-4751 the same read inside try; "AD-859a: attachment_store accessor raised ..."
Read reply_pipeline.py:2462-2511                           -> 2472 suffix = ""; 2484 write sentence into suffix; 2500 lookup sentence; 2503-2504 response_text/write_disclosure_suffix; 2505-2510 outer except
Read reply_pipeline.py:118-133 (via Grep)                  -> DmReplyContext is a plain @dataclass; 133 runtime: Any (T7 may reassign it)
Read write_ledger.py:58-177                                -> WriteLedger.consulted_with; assess_write_claim (149 wrote_nothing -> MARKER_WROTE_NOTHING); disclosure_for
Read tests/test_ad1358_s2_lookup_claim.py:204-215          -> precedent: write and lookup sentences compose, suffix == disclosure_for(MARKER_WROTE_NOTHING) + LOOKUP_DISCLOSURE
Read lookup_claim.py:191-200                               -> the claim needs an empty record; a notebook-channel ledger leaves tool_invocations empty, so both sentences apply in T7
Grep 'parent_message_id|branch_ordinal' (whole worktree, prompts excluded)
                                                           -> threads/__init__.py:2051-2073 (ALTER TABLE migration and index only); tests/test_ad791a_chat_threads_wiring.py:203-204
                                                              (asserts the columns exist); PROGRESS.md:1793 (history). Nothing writes either column: append_message
                                                              does not name them, so every row has NULLs there and no sibling-branch reply can be among the last three.
```

**Checked by the orchestrator, 2026-12-05, live vessel data** (read-only, `%LOCALAPPDATA%\ProbOS\data`, vessel stopped, last write 2026-11-30 23:32 local). The Architect could not read the live data and records these as the orchestrator's measurements:
- `chat_threads.db` holds 1,426 messages, 757 of them role `agent`. Every one of the 324 agent rows with a `tool_trace_ref` key carries a 64-character lowercase-hex ref whose blob `trace_analysis.load_trace` decodes (324 of 324). The tool names in those traces are effect-table ids: 14 distinct names, 13 in `ROUTINE_TOOL_IDS | ELEVATED_TOOL_IDS` and one, `run_python`, not.
- Replaying the contract's rule (newest 12 rows before the reply, this agent's `role == "agent"` rows, newest first, first three) on the one stored reply that carries the claim sentence (agent id starting `counselo`, thread `e879c64b`; 12 rows in the window, 6 of them this agent's replies): reply 0 holds an `oracle_query` call, so the rule leaves the sentence off. The founding case resolves on the real data.
- Strict traces are off here: `config/system.yaml:107-115` has `protected_execution.enabled: false`, `profile: ordinary`, `effect_broker_enabled: false`. `_persist_tool_trace` is strict only when `runtime.effect_broker` is set (`agentic_dispatch.py:4698`), and the broker is built only under `enabled`, `strict` and `effect_broker_enabled` (`startup/infrastructure.py:90-106`). The live data directory has no `execution_authority.db`.

**Review round 1 repair (2026-12-05):**
- P2 (regression, reached under an injected database lock): `earlier_turn_lookup` called the synchronous `thread_store.list_messages` inline on the event loop. Repair: `await asyncio.to_thread(...)` inside the existing `try`. `ChatThreadStore._connect()` opens a new connection per call (`threads/__init__.py:271`), so a worker thread is safe, and 13 existing call sites already do the same for `get_thread`. T8 and M11 added.
- P3 (false documentation claim): the comment above `LOOKUP_TOOL_IDS`, the "Lookup set" bullet of the S2 DECISIONS entry and this contract said a read tool "must be listed" in the effect table "to be callable", so the set "cannot drift". That is false for `mcp:` tools, which are offered and called outside the table and are tiered by `filed_call_tier` (`effect_tiers.py:105-114`). The wording is qualified in every place; the lookup set is unchanged.
- Checked by the orchestrator: the reviewer's lock probe (route duration 7.428 s base, 14.834 s candidate) and the MCP probe (`listed=False registered_MCP_filed_call_tier=elevated`).

**Review round 2 repair (2026-12-05):**
- P3 (the same wording, wider): this contract's "Heavier designs rejected" bullet called an `mcp:` tool "the one kind callable outside the table". A native read is outside the table too: `discover_work_items` (`tools/work_item_pull_tool.py:207`, registered by `startup/communication.py:215-223`, offered after a READ permission check at `agentic_dispatch.py:3701`, in the plan-mode read set `agent_mode.py:78-81`) is in neither `ROUTINE_TOOL_IDS` nor `ELEVATED_TOOL_IDS`. The wording now names the class (a read tool the table does not list) and gives both as examples, in section 1, the two tracker texts and this block. The lookup set is unchanged by design.
- Checked by the orchestrator: the three sites above and the two sets in `effect_tiers.py:31-44`, and the reviewer's probe (`discover_work_items listed=False READ_permission=True`).

**Not verified:**
- #1900's comments: the bridge cannot read issues, and Ezri's sentence is taken from the orchestrator's verbatim quote. The test uses the quote's ASCII `...`.
- That `build_tool_trace_payload(..., output_max_chars=2000, blob_max_bytes=0)` accepts `_agentic_result`'s objects as written. Its signature (`:408-419`) and docstring support it, and B1 shows it.
- That nothing in `run()` before step 4m touches `chat_thread_store` beyond `:361-363` and `:1877-1883`. Both are gated on `work_item_store`, which the test runtime lacks. B1 and B2 show it.
- The exact ledger diff, because the generator cannot be run under the bridge. L4 checks it.
- No test was run, so every red and green claim is a prediction for B1 to B4. That includes T7's runtime stand-in: a `SimpleNamespace` subclass whose class-level property raises `OSError` on read (a data descriptor wins over the instance dict, and `getattr(..., None)` absorbs only `AttributeError`). B1 shows T7 red only on its `BF-1013:` assertion; M10 shows the propagation.

## 11. Absence Verified (2026-12-04)

```
CLAIM: no earlier-turn check exists today
RUN:   Grep 'earlier_turn|last three|EARLIER_TURNS|list_messages\(' src/probos/cognitive; Glob src/probos/cognitive/dm/earlier_lookup.py
FOUND: builder_paths.py:172 and qualification_tests.py:779 (prose); transcript_grounding.py:163 (another feature); no file
HOLDS: yes

CLAIM: the step's only DM caller appends the agent row after the run
RUN:   Grep 'DmReplyPipeline\(DmReplyContext|DmReplyPipeline\(ctx' src/probos
FOUND: routers/agents.py:3828 (the route); reply_pipeline.py:2791 (plan-mode text pass: run_plan_mode_text, :635-639,
       runs only steps outside _PLAN_MODE_ALLOWED_STEPS, and step_4m is inside it, :419)
HOLDS: yes

CLAIM: no existing test runtime carries chat_thread_store or attachment_store into step 4m's lookup tests
RUN:   Grep 'chat_thread_store|attachment_store|SimpleNamespace' tests/test_ad1295_tool_success_ledger.py
FOUND: 38 import; 138 the _runtime SimpleNamespace (config, proactive_loop, episodic_memory only)
HOLDS: yes

CLAIM: no source-scan test pins step 4m's body
RUN:   Grep 'reply_pipeline\.py["\']|getsource\(.*step_4m' tests
FOUND: seam registries and scans keyed on step_4e, step_4_self_check_parse, step_5 and whole-file imports; none on step_4m
HOLDS: yes

CLAIM: roadmap.md's Bug Tracker has no BF-9xx/BF-10xx rows
RUN:   Grep '\| *BF-(9\d\d|10\d\d)' docs/development/roadmap.md
FOUND: 0
HOLDS: yes

CLAIM: no test file for this slice exists yet
RUN:   Glob tests/test_bf1013*
FOUND: nothing
HOLDS: yes
```
