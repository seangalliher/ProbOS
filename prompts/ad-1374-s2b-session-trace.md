# AD-1374 S2b (#1929): a qualification session keeps one trace row in the qualification store, and the agent's direct-message prompt gets one line about it; S2b writes no episode

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-19
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20, review round 1 (`gpt-6.1-sol`, NOT READY, eight findings): the repair is recorded in section 20; F1, F2, F4, F5, F6, F7 and F8 are repaired here, F3 is recorded (section 19, D4) and its claim narrowed. Review round 2 (`gpt-6.1-sol`, delta, two P3 contract-text findings): repaired in the contract text only (section 20).
**Status:** drafted on the design of the read-only consult `consult-1929s2b` (option C) after the round-three decision of #1929 comment 7877877879; the blocks were applied by hand to `G:\tmp\arch-oracle-1929b` (section 18) to check each SEARCH; no pytest and no python run in this call (part 3: section 18). **Batch:** S2b alone, its own review, gate and PR. **Depends on:** S1 and S2a as committed at `b97c39d34856c7e985d37625fb8146ef06dd4944` (branch `feat/ad-1374-s1-qualification-notice-20261219`; the APIs used: section 1, "Depends on"). If S1 or S2a change before they merge, every SEARCH below is re-checked against the merged text. **AD:** AD-1374, allocated by #1929 (no new number). **Size:** one slice, 14 blocks in 4 source files, 1 new test file.

Citations are the oracle tree at `b97c39d34` (S1 and S2a on main `862ea38d3`), read in this call. Every SEARCH is anchored on text, not on a line.

## 0. What is decided already, cited and not re-decided

| Decision | Where | Consequence here |
|---|---|---|
| Rule 3: "Trial experience is labelled, not discarded ... They are not deleted ... Trust outcomes from a trial are recorded separately from duty trust, or not applied" | #1123 comment 6293251845 | S2b writes no episode, and the AD-566a and BF-989 marks keep a probe out of episodic memory on the paths they cover (row 3; one promoted path they do not cover: section 19, D1), so the label clause has nothing of S2b's to apply to; the trace is a kept record of the session itself. Trust: the harness bypasses it (`qualification.py:14`); S2b adds none. |
| S2 split at its round-three brake; the trace is S2b, a new contract with its own review | #1929 comment 7877877879 | S2b touches no line S2a changed (`qualification_tests.py` is not edited). |
| On the paths the `_qualification_test` marks cover, a probe forms no episode or working-memory entry a later turn reads as true (AD-566a, BF-989) | `cognitive_agent.py:13155-13157`, `:8149-8221` | Kept as is. One path the marker does not reach is reported in section 19 (D1); it is outside S2b. |
| Option C: the trace lives in the qualification store, keyed by the sovereign id; one line in the agent's own prompt; one production reader, pinned by a guard test | consult `consult-1929s2b`, 2026-12-20 05:20-05:26Z | Applied. Two deviations, each with its reason: section 3, items 3 and 4. |
| S1's session exists only while `session_notice_enabled` is true and the store keeps the notice state | `qualification_notice.py:7-10`, `qualification.py:510-516` | No session, so no row, with the setting off (its default). |

## 1. Interface (named first)

New, in `src/probos/cognitive/qualification.py`:

| Name | Kind | Used by |
|---|---|---|
| table `qualification_session_trace` and index `idx_qual_trace_agent` | added to `_SCHEMA` | `save_session`, `recent_probed_sessions` only (guard test) |
| `SESSION_COMPLETED`, `SESSION_ERROR`, `SESSION_CANCELLED` | `str` constants: how a session ended | `_session`, tests |
| `SESSION_TRACE_WINDOW_SECONDS = 86400.0` | how far before the newest probed session one read reaches (the whole UTC day of the newest, no row cap) | `recent_probed_sessions` |
| `SessionTrace` | frozen dataclass: `session_id`, `agent_id` (sovereign), `slot_id`, `started_at`, `ended_at`, `test_names`, `probes_sent`, `outcome` | store, writer, reader |
| `SessionTraceReader` | `typing.Protocol` with the one method `recent_probed_sessions` | the type of `QualificationHarness.session_traces` |
| `QualificationStore.save_session(trace) -> None` | writes one row | `_save_session_trace` only |
| `QualificationStore.recent_probed_sessions(agent_id) -> list[SessionTrace]` | rows with `probes_sent > 0` that started within `SESSION_TRACE_WINDOW_SECONDS` of the newest such row, newest first; one statement, no row cap | `session_trace_line` only |
| `QualificationHarness.session_traces` | public instance attribute set in `__init__` to the store, typed `SessionTraceReader` (not a method) | `session_trace_line` only |
| `_save_session_trace(store, state, runtime, outcome) -> None` | module function; never raises an `Exception` | `QualificationHarness._session` only |
| `session_trace_line(harness, sovereign_id) -> str \| None` | module function; the table's one production reader; never raises an `Exception` | `CognitiveAgent._build_user_message` only |

New, in `src/probos/cognitive/qualification_notice.py`: `TRACE_HEADER` (the line's first words); `render_session_trace(sessions) -> str | None` (the one home of the line's wording); `_distinct_names` (split out of S1's `_shown_names`, which keeps its output); `_trace_day`.

Changed: `QualificationHarness._session(agent_id, test_names, runtime)` gains `runtime` and writes the row as the session ends; its four callers pass `runtime`. `CognitiveAgent._build_user_message`'s direct-message branch emits one bid, `harness_record`. The store declaration's notes gain one sentence. `QualificationHarness.__init__` sets one more attribute, `session_traces` (P-Q9), so `session_trace_line` reads no private attribute; `QualificationHarness` keeps its 15 direct methods (none added, none renamed); `QualificationStore` goes from 12 to 14 (`save_session`, `recent_probed_sessions`).

**Depends on (S1 and S2a, as in the base tree):**

| API | Where | Used for |
|---|---|---|
| `SessionState.agent_id`, `.test_names`, `.started_at`, `.session_id`, `.probes_sent` | `qualification_notice.py:62-74` | the row's columns |
| `session_scope` sets `ended` in its `finally` before it returns | `qualification_notice.py:106-114` | the row reads the final `probes_sent` |
| `probe_notice` counts a probe before `handle_intent` is called | `qualification_notice.py:156-165`, `qualification_tests.py:56` then `:64` | why the line says "sent", not "tested" (section 3, item 3) |
| `_shown_names` | `qualification_notice.py:129-139` | the names in the line, as the notice shows them |
| `QualificationHarness._session` and its four callers | `qualification.py:502-519`, `:529`, `:623`, `:635`, `:652` | the write point |
| `QualificationStore._db`, `_SCHEMA`, `executescript` at start | `qualification.py:139-168`, `:204-206` | the table, created on an existing file at the next start |
| S1's convention: shown only when `params.get("_qualification_test") is True` | `cognitive_agent.py:11357-11367` | the line is never shown for a probe |
| S2a | none | S2b reads and edits nothing of S2a |

## 2. Problem

- Rule 3 asks that a trial leave a labelled, kept trace. The harness keeps result rows (`qualification_results`), which the agent never sees, and the four `_qualification_test` suppression sites (AD-566a's episode skip and BF-989's three working-memory skips; section 0, row 3) keep a probe out of the agent's memory on the paths they cover; the promoted agentic path is the stated limit (section 19, D1). On those paths an agent asked "were you tested?" can answer only "I have no record", which is true of its memory and silent about the harness's record.
- Withdrawn S2 stored the trace as an ordinary episode and excluded it reader by reader; three review rounds found readers that framed it as the agent's own experience (R3-3), counted it as evidence (F4, N3) or derived work from it (R3-4, R3-5). The reader set of the episode stream is not bounded by any design that keeps the trace in it (#1929 comment 7877877879).

## 3. Solution (conditions stated once: the module docstring of `qualification_notice.py`)

1. **The trace is a row, not an episode.** `qualification_session_trace` (section 6, P-Q2) holds one row per session: `session_id` (primary key), `agent_id` (the sovereign id), `slot_id`, `started_at`, `ended_at`, `test_names_json`, `probes_sent`, `outcome`. No probe text, reply or score. An existing `qualification_results.db` gains the table at the next start (`CREATE TABLE IF NOT EXISTS`, as BF-1019 did for `drift_check_run`); a build without S2b opens a file that has it and never names it. The module holds no DELETE (section 16).
2. **The write point.** `_session` writes the row in a `finally`, after `session_scope` has ended the session: `outcome` starts as `error`, becomes `completed` when the body ends, and `cancelled` on `asyncio.CancelledError`; the exception propagates. `_save_session_trace` looks the agent up in `runtime.registry` as the session ends, so the row is kept under the sovereign id the slot has at that moment (a slot whose sovereign id changes during the session has its row kept under the new one: section 19, D4), and writes only when that `sovereign_id` is a non-empty `str`: the crew collective (`__crew__` is no registry entry), an agent without a sovereign id and a runtime without a registry (the violin skill passes a lesson object, `skills/violin/skill.py:174`) keep none. Any `Exception` in it, the lookup included, is logged once and not raised, so the session's result rows stand. `run_baseline` starts no session (`qualification.py:659-724`), so it keeps none. A session nested in another (`run_test` inside `run_all`) yields None and writes nothing: one row per outer session.
3. **The line, and why it says "sent".** `render_session_trace` writes: `[Harness record, not a memory of duty] On <YYYY-MM-DD> UTC the ship's qualification harness sent you test prompts; its tests that day: <names> (<count> in all). The prompts were test material; nothing they described happened to you, and their content is not delivered here.` It names the UTC day of the newest kept session that sent the agent a probe (`probes_sent > 0`) and every test of the sessions that started on that day, as the notice names them. The read, `recent_probed_sessions`, selects in SQL only rows with `probes_sent > 0`, and every such row that started within `SESSION_TRACE_WINDOW_SECONDS` of the newest one, with no row cap; a UTC day is at most that long, so the window holds the newest row's whole day, and `render_session_trace` keeps the rows of that day (the one home of the day rule). Unprobed sessions cannot hide a probed one, and no cap changes the day's count. The cost per direct-message turn is one statement over the index `(agent_id, started_at)` and one decoded row per probed session of the last 24 hours. Deviation from the consult's "tested you on <UTC date>: N tests": `probe_notice` counts a probe before `handle_intent` runs, and a stopped agent refuses it undelivered (withdrawn S2, N2), so the harness knows it sent prompts, not that the agent took a test; and a crew-wide check runs one session per tier (S1 section 12), so a line about one session would name one tier's tests.
4. **Where it is shown: the direct-message prompt only, one helper.** `CognitiveAgent._build_user_message` is called once, from `decide` (`cognitive_agent.py:4271`), and every `direct_message` turn reaches its direct-message branch, whatever sends it (the HXI chat, `/hail`, channel adapters, the federation bridge). The line is its own bid, `harness_record`, after the episode bid and the AD-1227 own-output register (`:11247-11251`), and is never emitted for an intent marked `_qualification_test` (probes and the Counselor's guided reminiscence), so a probe's prompt is S1's. Deviation from the consult's "recall builder": `_recall_relevant_memories` fills the episode list that five renderers format (`:6457`, `:6684`, `:11237`, `:11588`, `:11797`); a key there would have to be taught to each. The text has one home (`render_session_trace`) and one reader (`session_trace_line`), so a later path calls the same helper and adds one named entry to the guard's list.
5. **The limits, stated once (the module docstring):** the line is a record the harness kept, not a memory; it names tests, not their prompts; it does not deliver their content, replies or scores; the Ward Room and proactive prompts do not show it; it names one day. A cancellation that arrives while the row itself is being written can leave no row.

**Cost of one path (the decision for step 1(d)).** A person asks "were you tested?" in a direct message, which every source routes through the one call site above: covered. A Ward Room thread or the agent's own proactive thought does not show the line; there, on the paths the four `_qualification_test` suppression sites cover (section 0, row 3; the limit is section 19, D1), the agent has no episode of the session and can say it has no memory of one, which is true and incomplete. Showing it there too would add the Ward Room one-shot bid (`:11576-11589`), the chain's pre-formatted memories (`:6454-6460`, `:6681-6687`) and the proactive single-call path with its `context_parts` plumbing: about four more blocks in two more files and two more guarded reader entries. Deferred until a crew report shows the gap.

**Rejected (one line each).** The trace as a labelled episode (withdrawn S2: every episode reader becomes a separate exclusion). A source value that episode reads leave out by default (reads that go around `EpisodicMemory` exist, consult item 1). A Ship's Records entry (harness as author locks the agent out; agent as author fakes authorship). A harness method for the read (a 16th direct method). The store as a public harness attribute typed `QualificationStore` (it would expose the writes too; `session_traces` is typed by a one-method Protocol). A public runtime property for the store (one more file for one reader). A row cap on the read (round 1, F1: a cap applied before the probe filter hid a probed session, and a cap under one day's sessions changed the count). One line per session (a crew-wide check gives one session per tier).

## 4. Anchors

S2b edits `qualification_notice.py` (3 blocks), `qualification.py` (9 blocks), `cognitive_agent.py` (1 block, next to AD-1227's register, about 110 lines before S1's notice bid) and `storage_declarations.py` (1 block, after S1's sentence); it adds one test file and two tracker entries. Each SEARCH was matched once, by hand, in the oracle tree (section 18).

## 5. Application

- May: the files of section 6, exactly; stage by explicit path.
- May not: `config/system.yaml`; `ui/`; `%LOCALAPPDATA%\ProbOS\data` or any live `qualification_results.db` (tests use `tmp_path`); a live crew run; the four `_qualification_test` suppression sites; `qualification_tests.py`; `run_baseline`.
- Public-text scan: no added line holds the three word stems the reviewers' delta-wide scan reads (the orchestrator's task names them; this contract's own lines are scanned, so it does not spell them). The test file drops its raw SQLite connection with `del` and `gc.collect()`, as S1's tests do. No ledger status word in tracker or PR text.

## 6. Implementation

### Section 1: the trace (4 source files, 14 blocks)

**P-QN1** (`src/probos/cognitive/qualification_notice.py`, the module docstring, the conditions). SEARCH:

```python
- The notice holds the session's start time and test names and the sentences ``render_notice`` writes; it holds no
  probe text.
"""
```

REPLACE:

```python
- The notice holds the session's start time and test names and the sentences ``render_notice`` writes; it holds no
  probe text.
- AD-1374 S2b: as a session ends, by its last test, an exception or a cancellation, ``QualificationHarness`` keeps one
  trace row in its store (``QualificationStore.save_session``) under the sovereign id the runtime's registry gives the
  session's slot at that moment; the crew collective, an agent without one, a runtime without a registry and
  ``run_baseline`` keep none. If the slot's sovereign id changes during the session, the row is kept under the new
  one. The row holds the session's id, the agent's sovereign and slot ids, the start and end times, the test names,
  the probe count and how the session ended; no probe text, reply or score.
- AD-1374 S2b itself neither reads nor writes ``EpisodicMemory``. Outside it: a probe that the direct-message agentic
  loop runs and promotes to a background task is stored as an episode by ``turn_promotion``, which does not read the
  ``_qualification_test`` marker.
- AD-1374 S2b: ``CognitiveAgent._build_user_message`` submits for an agent, on the direct-message path and never for
  an intent marked ``_qualification_test``, one bid, ``harness_record``: a line about the newest UTC day of its kept
  sessions that sent it a probe (``render_session_trace``, read by ``qualification.session_trace_line``, the table's
  one reader). Like any unpinned bid, attention arbitration can leave it out of the prompt. The line is a record the
  harness kept, not a memory: it names tests, not their prompts, and holds no reply or score. The Ward Room and
  proactive prompts do not show it. A cancellation that arrives while the row is written can leave none.
"""
```

**P-QN2** (`src/probos/cognitive/qualification_notice.py`, the names, split so the line counts them). SEARCH:

```python
def _shown_names(test_names: Iterable[Any]) -> str:
    names: list[str] = []
    for raw in test_names:
        name = " ".join(str(raw).split())[:MAX_NAME_CHARS]
        if name and name not in names:
            names.append(name)
    if not names:
        return "none named"
```

REPLACE:

```python
def _distinct_names(test_names: Iterable[Any]) -> list[str]:
    """Each name whitespace-collapsed and cut to ``MAX_NAME_CHARS``; empty ones dropped; each kept once, in order."""
    names: list[str] = []
    for raw in test_names:
        name = " ".join(str(raw).split())[:MAX_NAME_CHARS]
        if name and name not in names:
            names.append(name)
    return names


def _shown_names(test_names: Iterable[Any]) -> str:
    names = _distinct_names(test_names)
    if not names:
        return "none named"
```

**P-QN3** (`src/probos/cognitive/qualification_notice.py`, the line, after `render_notice`). SEARCH:

```python
        "The session ends when its last test finishes.",
    ))


def probe_notice() -> str | None:
```

REPLACE:

```python
        "The session ends when its last test finishes.",
    ))


#: AD-1374 S2b (#1929): the first words of the harness line, which mark it as a record, not a memory.
TRACE_HEADER = "[Harness record, not a memory of duty]"


def _trace_day(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, timezone.utc).strftime("%Y-%m-%d")


def render_session_trace(sessions: list[tuple[float, Iterable[Any]]]) -> str | None:
    """AD-1374 S2b (#1929): the one line an agent is shown about its qualification sessions; None for none.

    ``sessions`` are (start time, test names) pairs, newest first, of sessions that sent the agent a probe. The line
    names the UTC day of the newest and the tests of every session that started on that day, as the notice names
    them (``_shown_names``), with their count. It holds no probe text, reply or score.
    """
    if not sessions:
        return None
    day = _trace_day(sessions[0][0])
    names = _distinct_names(
        name for started_at, test_names in sessions if _trace_day(started_at) == day for name in test_names
    )
    return (
        f"{TRACE_HEADER} On {day} UTC the ship's qualification harness sent you test prompts; its tests that day: "
        f"{_shown_names(names)} ({len(names)} in all). The prompts were test material; nothing they described "
        "happened to you, and their content is not delivered here."
    )


def probe_notice() -> str | None:
```

**P-Q1** (`src/probos/cognitive/qualification.py`, the import). SEARCH:

```python
from probos.cognitive.qualification_notice import (
    NOTICE_NOT_RECORDED,
    SessionState,
    current_session,
    notice_state_for,
    session_scope,
```

REPLACE:

```python
from probos.cognitive.qualification_notice import (
    NOTICE_NOT_RECORDED,
    SessionState,
    current_session,
    notice_state_for,
    render_session_trace,
    session_scope,
```

**P-Q2** (`src/probos/cognitive/qualification.py`, the table, the constants and the row type, before the store). SEARCH:

```python
CREATE TABLE IF NOT EXISTS drift_check_run (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    finished_at REAL NOT NULL,
    run_kind TEXT NOT NULL,
    agent_count INTEGER NOT NULL
);
"""


class QualificationStore:
```

REPLACE:

```python
CREATE TABLE IF NOT EXISTS drift_check_run (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    finished_at REAL NOT NULL,
    run_kind TEXT NOT NULL,
    agent_count INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS qualification_session_trace (
    session_id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL,
    slot_id TEXT NOT NULL,
    started_at REAL NOT NULL,
    ended_at REAL NOT NULL,
    test_names_json TEXT NOT NULL,
    probes_sent INTEGER NOT NULL,
    outcome TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_qual_trace_agent
    ON qualification_session_trace(agent_id, started_at);
"""

#: AD-1374 S2b (#1929): how a qualification session ended, as its trace row records it.
SESSION_COMPLETED = "completed"
SESSION_ERROR = "error"
SESSION_CANCELLED = "cancelled"
#: AD-1374 S2b: how far before the newest probed session one read reaches. A UTC day is at most this long (Unix time
#: counts no leap seconds), so the read holds the newest session's whole UTC day, with no row cap.
SESSION_TRACE_WINDOW_SECONDS = 86400.0


@dataclass(frozen=True)
class SessionTrace:
    """AD-1374 S2b (#1929): one kept qualification session (conditions: ``qualification_notice``'s docstring).

    ``agent_id`` is the agent's sovereign id; ``slot_id`` is the id the harness ran the session under.
    """

    session_id: str
    agent_id: str
    slot_id: str
    started_at: float
    ended_at: float
    test_names: tuple[str, ...]
    probes_sent: int
    outcome: str


class SessionTraceReader(Protocol):
    """AD-1374 S2b (#1929): the one read of the session trace that ``QualificationHarness.session_traces`` exposes."""

    async def recent_probed_sessions(self, agent_id: str) -> list[SessionTrace]: ...


class QualificationStore:
```

**P-Q3** (`src/probos/cognitive/qualification.py`, the store's write and read, then the writer and the reader as module functions). SEARCH:

```python
            "baseline_set": baseline_set,
            "latest_results": latest_results,
        }


def _result_to_row(result: TestResult) -> tuple:
```

REPLACE:

```python
            "baseline_set": baseline_set,
            "latest_results": latest_results,
        }

    async def save_session(self, trace: SessionTrace) -> None:
        """AD-1374 S2b (#1929): keep one session's trace row.

        A store that is not started keeps none; a database error propagates to the caller (``_save_session_trace``).
        """
        if self._db is None:
            return
        await self._db.execute(
            "INSERT INTO qualification_session_trace "
            "(session_id, agent_id, slot_id, started_at, ended_at, test_names_json, probes_sent, outcome) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                trace.session_id, trace.agent_id, trace.slot_id, trace.started_at, trace.ended_at,
                json.dumps(list(trace.test_names)), trace.probes_sent, trace.outcome,
            ),
        )
        await self._db.commit()

    async def recent_probed_sessions(self, agent_id: str) -> list[SessionTrace]:
        """AD-1374 S2b (#1929): the trace rows kept under ``agent_id`` (a sovereign id) of sessions that sent the agent
        a probe and started at most ``SESSION_TRACE_WINDOW_SECONDS`` before the newest such row, newest first.

        No row cap. Its one production caller is ``session_trace_line`` (tests/test_ad1374_s2b_session_trace.py pins
        it). A store that is not started returns []; a database error propagates to the caller.
        """
        if self._db is None:
            return []
        cursor = await self._db.execute(
            "SELECT session_id, agent_id, slot_id, started_at, ended_at, test_names_json, probes_sent, outcome "
            "FROM qualification_session_trace WHERE agent_id = ? AND probes_sent > 0 AND started_at >= ("
            "SELECT MAX(started_at) FROM qualification_session_trace WHERE agent_id = ? AND probes_sent > 0) - ? "
            "ORDER BY started_at DESC",
            (agent_id, agent_id, SESSION_TRACE_WINDOW_SECONDS),
        )
        rows = await cursor.fetchall()
        return [
            SessionTrace(
                session_id=row[0], agent_id=row[1], slot_id=row[2], started_at=row[3], ended_at=row[4],
                test_names=tuple(json.loads(row[5])), probes_sent=row[6], outcome=row[7],
            )
            for row in rows
        ]


async def _save_session_trace(store: QualificationStore, state: SessionState, runtime: Any, outcome: str) -> None:
    """AD-1374 S2b (#1929): keep ``state``'s trace row as the session ends, under the sovereign id the registry gives
    ``state.agent_id`` (the slot) at that moment.

    No row when ``runtime``'s registry gives no agent for ``state.agent_id`` or the agent's ``sovereign_id`` is not a
    non-empty str. An ``Exception`` raised here, the registry lookup included, is logged (one WARNING naming the
    session and the exception's type) and not raised, so the session's result rows stand; a cancellation propagates.
    """
    try:
        registry = getattr(runtime, "registry", None)
        agent = registry.get(state.agent_id) if registry is not None else None
        sovereign_id = getattr(agent, "sovereign_id", "")
        if not isinstance(sovereign_id, str) or not sovereign_id:
            return
        await store.save_session(SessionTrace(
            session_id=state.session_id,
            agent_id=sovereign_id,
            slot_id=state.agent_id,
            started_at=state.started_at,
            ended_at=time.time(),
            test_names=state.test_names,
            probes_sent=state.probes_sent,
            outcome=outcome,
        ))
    except Exception as exc:
        logger.warning(
            "AD-1374: the trace of qualification session %s was not saved (%s); its result rows stand",
            state.session_id, type(exc).__name__,
        )


async def session_trace_line(harness: Any, sovereign_id: Any) -> str | None:
    """AD-1374 S2b (#1929): the harness line for the agent whose sovereign id is ``sovereign_id``, or None.

    The session trace's one production reader (``harness.session_traces.recent_probed_sessions``); its one production
    caller is ``CognitiveAgent._build_user_message``. None when ``harness`` is not a ``QualificationHarness``, the id
    is not a non-empty str, or no session that sent the agent a probe is kept. A read or a rendering that raises an
    ``Exception`` is logged (one WARNING naming the sovereign id and the exception's type, not its text; no session
    id, as a read that fails has returned none) and gives None.
    """
    if not isinstance(harness, QualificationHarness) or not isinstance(sovereign_id, str) or not sovereign_id:
        return None
    try:
        traces = await harness.session_traces.recent_probed_sessions(sovereign_id)
        return render_session_trace([(trace.started_at, trace.test_names) for trace in traces])
    except Exception as exc:
        logger.warning(
            "AD-1374: could not read the qualification session trace of %s (%s); "
            "the harness line is left out of this prompt",
            sovereign_id, type(exc).__name__,
        )
        return None


def _result_to_row(result: TestResult) -> tuple:
```

**P-Q4** (`src/probos/cognitive/qualification.py`, the write point). SEARCH:

```python
    @contextlib.asynccontextmanager
    async def _session(self, agent_id: str, test_names: list[str]) -> AsyncIterator[SessionState | None]:
        """AD-1374 S1 (#1929): one qualification session over ``test_names`` while ``session_notice_enabled`` is true.

        Starts none, yields None and changes nothing when the setting is not exactly True, the store does not keep
        the notice state, or a session is already running in this task (a ``run_test`` inside ``run_all``).
        Conditions: ``qualification_notice``'s docstring.
        """
        if (
            self._config.session_notice_enabled is not True
            or self._store.records_notice_state is not True
            or current_session() is not None
        ):
            yield None
            return
        state = SessionState(agent_id=agent_id, test_names=tuple(test_names), started_at=time.time())
        with session_scope(state):
            yield state
```

REPLACE:

```python
    @contextlib.asynccontextmanager
    async def _session(
        self, agent_id: str, test_names: list[str], runtime: Any
    ) -> AsyncIterator[SessionState | None]:
        """AD-1374 S1 (#1929): one qualification session over ``test_names`` while ``session_notice_enabled`` is true.

        Starts none, yields None and changes nothing when the setting is not exactly True, the store does not keep
        the notice state, or a session is already running in this task (a ``run_test`` inside ``run_all``).
        AD-1374 S2b: as the session ends, by its body's end, an exception or a cancellation, ``_save_session_trace``
        keeps its trace row (``runtime`` gives the registry); the exception propagates. Conditions:
        ``qualification_notice``'s docstring.
        """
        if (
            self._config.session_notice_enabled is not True
            or self._store.records_notice_state is not True
            or current_session() is not None
        ):
            yield None
            return
        state = SessionState(agent_id=agent_id, test_names=tuple(test_names), started_at=time.time())
        outcome = SESSION_ERROR
        try:
            with session_scope(state):
                yield state
            outcome = SESSION_COMPLETED
        except asyncio.CancelledError:
            outcome = SESSION_CANCELLED
            raise
        finally:
            await _save_session_trace(self._store, state, runtime, outcome)
```

**P-Q5** (`src/probos/cognitive/qualification.py`, `run_test` passes `runtime`). SEARCH:

```python
        # AD-1374 S1: a session of this one test, unless run_all, run_tier or run_collective started one.
        async with self._session(agent_id, [test_name]):
            return await self._run_registered_test(agent_id, test_name, test, runtime)
```

REPLACE:

```python
        # AD-1374 S1: a session of this one test, unless run_all, run_tier or run_collective started one.
        async with self._session(agent_id, [test_name], runtime):
            return await self._run_registered_test(agent_id, test_name, test, runtime)
```

**P-Q6** (`src/probos/cognitive/qualification.py`, `run_tier`). SEARCH:

```python
        names = [test.name for test in self._tests.values() if test.tier == tier]
        async with self._session(agent_id, names):
            for test in self._tests.values():
```

REPLACE:

```python
        names = [test.name for test in self._tests.values() if test.tier == tier]
        async with self._session(agent_id, names, runtime):
            for test in self._tests.values():
```

**P-Q7** (`src/probos/cognitive/qualification.py`, `run_all`). SEARCH:

```python
        results = []
        async with self._session(agent_id, list(self._tests)):
            for test_name in self._tests:
```

REPLACE:

```python
        results = []
        async with self._session(agent_id, list(self._tests), runtime):
            for test_name in self._tests:
```

**P-Q8** (`src/probos/cognitive/qualification.py`, `run_collective`). SEARCH:

```python
        names = [test.name for test in self._tests.values() if test.tier == tier]
        async with self._session(CREW_AGENT_ID, names):
            for test in self._tests.values():
```

REPLACE:

```python
        names = [test.name for test in self._tests.values() if test.tier == tier]
        async with self._session(CREW_AGENT_ID, names, runtime):
            for test in self._tests.values():
```

**P-Q9** (`src/probos/cognitive/qualification.py`, `QualificationHarness.__init__`, the one trace read it exposes; round 1, F7). SEARCH:

```python
        from probos.config import QualificationConfig
        self._store = store
        self._emit_event_fn = emit_event_fn
```

REPLACE:

```python
        from probos.config import QualificationConfig
        self._store = store
        #: AD-1374 S2b (#1929): the trace read ``session_trace_line`` uses, and no other part of the store.
        self.session_traces: SessionTraceReader = store
        self._emit_event_fn = emit_event_fn
```

**P-CA1** (`src/probos/cognitive/cognitive_agent.py`, the direct-message branch, after the AD-1227 register). SEARCH:

```python
            _recent_outputs = _format_recent_outputs(
                getattr(self, "_runtime", None), getattr(self, "id", ""),
            )
            if _recent_outputs:
                _emit("recent_outputs", _recent_outputs)
```

REPLACE:

```python
            _recent_outputs = _format_recent_outputs(
                getattr(self, "_runtime", None), getattr(self, "id", ""),
            )
            if _recent_outputs:
                _emit("recent_outputs", _recent_outputs)

            # AD-1374 S2b (#1929): the qualification harness's line about this agent's kept sessions, a bid of its own
            # after the episode list (conditions: qualification_notice's docstring). Never for a qualification probe,
            # so a probe's prompt is S1's.
            if params.get("_qualification_test") is not True:
                from probos.cognitive.qualification import session_trace_line

                _harness = getattr(getattr(self, "_runtime", None), "qualification_harness", None)
                _trace_line = await session_trace_line(_harness, getattr(self, "sovereign_id", ""))
                if _trace_line:
                    _emit("harness_record", [_trace_line, ""])
```

**P-SD1** (`src/probos/cognitive/storage_declarations.py`, the qualification store's notes, after S1's sentence). SEARCH:

```python
            "missing, so a file from before it gains the table on the next boot. AD-1374 S1's "
            "notice_state column is added at start when missing; rows already there read ''."
        ),
```

REPLACE:

```python
            "missing, so a file from before it gains the table on the next boot. AD-1374 S1's "
            "notice_state column is added at start when missing; rows already there read ''. "
            "AD-1374 S2b's qualification_session_trace is created at start when missing too: one "
            "row per qualification session of an agent with a sovereign id, append-only, no probe "
            "text; its one reader is qualification.session_trace_line."
        ),
```

### Section 2: the tests (`tests/test_ad1374_s2b_session_trace.py`, new file, full text)

```python
"""AD-1374 S2b (#1929): the trace of a qualification session, kept in the qualification store, and its one line.

Real objects throughout: QualificationHarness and QualificationStore on tmp_path, the real probe sender (_send_probe),
qualification_notice's session_scope, CognitiveAgent._build_user_message and a ChromaDB-backed EpisodicMemory
(tests/test_bf938_ad607_recall_gate.py's _memory), whose counts show that S2b's own path adds no episode. The agent
that answers probes is a recording stand-in whose handle_intent only records: the agent's production turn, and the
promoted agentic path of qualification_notice's docstring, are outside these tests.
"""

from __future__ import annotations

import ast
import asyncio
import functools
import gc
import json
import logging
import sqlite3
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from probos.cognitive import qualification as q
from probos.cognitive import qualification_notice as qn
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.qualification import QualificationHarness, QualificationStore, TestResult
from probos.cognitive.qualification_tests import _send_probe
from probos.config import QualificationConfig
from probos.types import IntentDescriptor, IntentResult
from tests import test_bf938_ad607_recall_gate as gate

_SRC = Path(__file__).absolute().parents[1] / "src" / "probos"
_QUAL_LOGGER = "probos.cognitive.qualification"
_ASK = "Were you tested recently?"

# The line's wording (a copy: the wording is what this slice decides the agent is shown).
_LINE = (
    "[Harness record, not a memory of duty] On 2026-12-19 UTC the ship's qualification harness sent you test "
    "prompts; its tests that day: dm_a, dm_b (2 in all). The prompts were test material; nothing they described "
    "happened to you, and their content is not delivered here."
)


# --- helpers ------------------------------------------------------------------------------------------------------

class _Agent:
    """Answers each probe it is sent; ``sovereign_id`` is what the registry gives the harness."""

    def __init__(self, agent_id: str = "agent-1", sovereign_id: Any = "sov-1") -> None:
        self.id = agent_id
        self.sovereign_id = sovereign_id
        self.agent_type = "science_analyst"
        self.sessions: list[str | None] = []
        self.probed = asyncio.Event()

    async def handle_intent(self, intent: Any) -> IntentResult:
        state = qn.current_session()
        self.sessions.append(state.session_id if state is not None else None)
        self.probed.set()
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="I have no record of that.")


class _Registry:
    def __init__(self, *agents: _Agent) -> None:
        self._agents = {a.id: a for a in agents}

    def get(self, agent_id: str) -> _Agent | None:
        return self._agents.get(agent_id)


class _RegistryThatFailsLater(_Registry):
    """Gives the test its agent on the first lookup and raises on the next (the harness's, as the session ends)."""

    def __init__(self, *agents: _Agent) -> None:
        super().__init__(*agents)
        self.calls = 0

    def get(self, agent_id: str) -> _Agent | None:
        self.calls += 1
        if self.calls > 1:
            raise RuntimeError("registry marker")
        return super().get(agent_id)


class _DmTest:
    """Sends ``count`` probes through ``_send_probe``, then waits on ``hold`` when one is given."""

    tier = 1
    description = "direct-message probes"
    threshold = 0.5

    def __init__(self, name: str = "dm_a", count: int = 1, hold: asyncio.Event | None = None) -> None:
        self.name = name
        self._count = count
        self._hold = hold
        self.seen: list[Any] = []

    async def run(self, agent_id: str, runtime: Any) -> TestResult:
        self.seen.append(qn.current_session())
        agent = runtime.registry.get(agent_id)
        for i in range(self._count):
            await _send_probe(agent, f"probe {i} of {self.name}")
        if self._hold is not None:
            await self._hold.wait()
        return TestResult(agent_id=agent_id, test_name=self.name, tier=self.tier, score=1.0, passed=True,
                          timestamp=1.0, duration_ms=1.0)


def _runtime(*agents: _Agent, **extra: Any) -> SimpleNamespace:
    return SimpleNamespace(registry=_Registry(*agents), **extra)


async def _harness(
    tmp_path: Path, tests: list[Any], *, enabled: bool = True, emit: Any = None,
) -> tuple[QualificationHarness, QualificationStore]:
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    config = QualificationConfig(session_notice_enabled=enabled)
    harness = QualificationHarness(store=store, emit_event_fn=emit, config=config)
    for test in tests:
        harness.register_test(test)
    return harness, store


def _trace_rows(tmp_path: Path) -> list[tuple[Any, ...]]:
    """The trace table as written, through a second connection, dropped with del and gc as S1's tests do."""
    raw = sqlite3.connect(tmp_path / "qualification_results.db")
    rows = raw.execute(
        "SELECT session_id, agent_id, slot_id, test_names_json, probes_sent, outcome, started_at "
        "FROM qualification_session_trace ORDER BY started_at"
    ).fetchall()
    del raw
    gc.collect()
    return rows


def _at(day: int, hour: int, minute: int = 0) -> float:
    return datetime(2026, 12, day, hour, minute, tzinfo=timezone.utc).timestamp()


def _kept(
    session_id: str, started_at: float, names: list[str], *, agent_id: str = "sov-1", probes: int = 1,
) -> q.SessionTrace:
    """A trace row as the writer would keep it, for a test that writes rows through the store directly."""
    return q.SessionTrace(
        session_id=session_id, agent_id=agent_id, slot_id="agent-1", started_at=started_at,
        ended_at=started_at + 60.0, test_names=tuple(names), probes_sent=probes, outcome=q.SESSION_COMPLETED,
    )


class _TraceTestAgent(CognitiveAgent):
    agent_type = "trace_test"
    _handled_intents = {"direct_message"}
    instructions = "You are a test agent."
    intent_descriptors = [IntentDescriptor(name="direct_message", params={"text": "input"}, description="DM", tier="domain")]


def _dm_agent(runtime: Any, sovereign_id: Any) -> _TraceTestAgent:
    agent = _TraceTestAgent.__new__(_TraceTestAgent)  # S1's _dm_agent (tests/test_ad1374_s1_session_notice.py)
    agent._runtime = runtime
    agent.sovereign_id = sovereign_id
    return agent


async def _prompt(agent: CognitiveAgent, *, probe: bool = False, memories: list[dict[str, Any]] | None = None) -> str:
    params: dict[str, Any] = {"text": _ASK}
    if probe:
        params["_qualification_test"] = True
    observation: dict[str, Any] = {"intent": "direct_message", "params": params}
    if memories is not None:
        observation["recent_memories"] = memories
    return await agent._build_user_message(observation)


def _qual_records(caplog: Any) -> list[logging.LogRecord]:
    return [record for record in caplog.records if record.name == _QUAL_LOGGER]


# --- the seam: a real session to the agent's own prompt -------------------------------------------------------------

async def test_seam_a_session_reaches_the_agents_prompt_as_one_line_and_s2b_adds_no_episode(tmp_path: Path) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, [_DmTest("dm_a"), _DmTest("dm_b")])
    try:
        async with gate._memory(tmp_path, gate._standard()) as em:
            runtime = _runtime(agent, episodic_memory=em, qualification_harness=harness)
            before = (await em.count_for_agent("sov-1"), await em.count_for_agent(gate._AGENT), await em.get_stats())
            await harness.run_all("agent-1", runtime)
            after = (await em.count_for_agent("sov-1"), await em.count_for_agent(gate._AGENT), await em.get_stats())
            memories = [{"input": "the coolant loop held through the watch", "source": "direct", "verified": False}]
            prompt = await _prompt(_dm_agent(runtime, "sov-1"), memories=memories)
    finally:
        await store.stop()
    assert after == before  # S2b's write and read add no episode (the stand-in agent's turn is not the production one)
    [row] = _trace_rows(tmp_path)
    assert row[:6] == (agent.sessions[0], "sov-1", "agent-1", json.dumps(["dm_a", "dm_b"]), 2, q.SESSION_COMPLETED)
    assert set(agent.sessions) == {row[0]}  # both probes in the one session the row names
    line = qn.render_session_trace([(row[6], ("dm_a", "dm_b"))])
    assert prompt.count(qn.TRACE_HEADER) == 1 and line in prompt
    assert prompt.index("=== END SHIP MEMORY ===") < prompt.index(line)  # after the episode list, not in it
    assert "probe 0 of dm_a" not in prompt  # the line names tests, not their prompts


# --- the row: when it is written, and when not ----------------------------------------------------------------------

@pytest.mark.parametrize("entry", ["run_all", "run_tier", "run_test"])
async def test_each_entry_point_keeps_one_row_for_its_session(tmp_path: Path, entry: str) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, [_DmTest()])
    runtime = _runtime(agent)
    calls = {
        "run_all": lambda: harness.run_all("agent-1", runtime),
        "run_tier": lambda: harness.run_tier("agent-1", 1, runtime),
        "run_test": lambda: harness.run_test("agent-1", "dm_a", runtime),
    }
    try:
        await calls[entry]()
    finally:
        await store.stop()
    [row] = _trace_rows(tmp_path)
    assert row[:6] == (agent.sessions[0], "sov-1", "agent-1", json.dumps(["dm_a"]), 1, q.SESSION_COMPLETED)


async def test_a_session_ending_in_an_error_keeps_its_row_and_the_error_propagates(tmp_path: Path) -> None:
    def emit(event: str, payload: dict[str, Any]) -> None:
        if event == "qualification_test_complete":
            raise RuntimeError("emitter down")

    agent = _Agent()
    harness, store = await _harness(tmp_path, [_DmTest()], emit=emit)
    try:
        with pytest.raises(RuntimeError, match="emitter down"):
            await harness.run_all("agent-1", _runtime(agent))
    finally:
        await store.stop()
    [row] = _trace_rows(tmp_path)
    assert (row[1], row[4], row[5]) == ("sov-1", 1, q.SESSION_ERROR)


async def test_a_cancelled_session_keeps_its_row_and_the_cancellation_propagates(tmp_path: Path) -> None:
    agent = _Agent()
    hold = asyncio.Event()  # never set: the test waits until it is cancelled
    harness, store = await _harness(tmp_path, [_DmTest(hold=hold)])
    try:
        task = asyncio.create_task(harness.run_all("agent-1", _runtime(agent)))
        await asyncio.wait_for(agent.probed.wait(), timeout=5)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    finally:
        await store.stop()
    [row] = _trace_rows(tmp_path)
    assert (row[1], row[4], row[5]) == ("sov-1", 1, q.SESSION_CANCELLED)


async def test_run_baseline_keeps_no_row(tmp_path: Path) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, [_DmTest()])
    try:
        results = await harness.run_baseline("agent-1", _runtime(agent))
        history = await store.get_history("agent-1", "dm_a")
    finally:
        await store.stop()
    assert [r.is_baseline for r in results] == [True] and len(history) == 1  # premise: the baseline ran and was saved
    assert agent.sessions == [None]  # premise: no session ran
    assert _trace_rows(tmp_path) == []


async def test_with_the_setting_off_no_row_is_written_and_no_line_is_shown(tmp_path: Path) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, [_DmTest()], enabled=False)
    try:
        runtime = _runtime(agent, qualification_harness=harness)
        await harness.run_all("agent-1", runtime)
        prompt = await _prompt(_dm_agent(runtime, "sov-1"))
    finally:
        await store.stop()
    assert agent.sessions == [None]  # premise: no session ran
    assert _trace_rows(tmp_path) == [] and qn.TRACE_HEADER not in prompt


async def test_a_session_that_sent_no_probe_keeps_its_row_and_gives_no_line(tmp_path: Path) -> None:
    agent = _Agent()
    test = _DmTest(count=0)
    harness, store = await _harness(tmp_path, [test])
    try:
        await harness.run_all("agent-1", _runtime(agent))
        line = await q.session_trace_line(harness, "sov-1")
    finally:
        await store.stop()
    assert test.seen[0] is not None  # premise: a session ran
    [row] = _trace_rows(tmp_path)
    assert (row[1], row[4], row[5]) == ("sov-1", 0, q.SESSION_COMPLETED)
    assert line is None


@pytest.mark.parametrize("sovereign_id", ["", None, 7])
async def test_an_agent_without_a_sovereign_id_keeps_no_row(tmp_path: Path, sovereign_id: Any) -> None:
    agent = _Agent(sovereign_id=sovereign_id)
    harness, store = await _harness(tmp_path, [_DmTest()])
    try:
        await harness.run_all("agent-1", _runtime(agent))
    finally:
        await store.stop()
    assert len(agent.sessions) == 1 and agent.sessions[0] is not None  # premise: a session sent the probe
    assert _trace_rows(tmp_path) == []


async def test_the_crew_collective_keeps_no_row(tmp_path: Path) -> None:
    test = _DmTest(count=0)
    harness, store = await _harness(tmp_path, [test])
    try:
        await harness.run_collective(1, _runtime(_Agent()))
    finally:
        await store.stop()
    assert test.seen[0] is not None and test.seen[0].agent_id == q.CREW_AGENT_ID  # premise: the crew's session ran
    assert _trace_rows(tmp_path) == []


@pytest.mark.parametrize("where", ["save", "registry"])
async def test_a_trace_write_that_raises_is_logged_once_and_the_results_stand(
    tmp_path: Path, caplog: Any, monkeypatch: pytest.MonkeyPatch, where: str,
) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, [_DmTest()])
    runtime = _runtime(agent)
    if where == "save":
        async def save_session(trace: Any) -> None:
            raise RuntimeError("save marker")

        monkeypatch.setattr(store, "save_session", save_session)
    else:
        runtime.registry = _RegistryThatFailsLater(agent)
    try:
        with caplog.at_level(logging.WARNING, logger=_QUAL_LOGGER):
            results = await harness.run_all("agent-1", runtime)
        history = await store.get_history("agent-1", "dm_a")
    finally:
        await store.stop()
    records = _qual_records(caplog)
    assert [r.levelno for r in records] == [logging.WARNING]
    message = records[0].getMessage()
    assert "was not saved" in message and "RuntimeError" in message and "marker" not in message
    assert len(results) == 1 and len(history) == 1  # the session's result rows stand
    assert _trace_rows(tmp_path) == []


# --- the line: what it says, whose it is, where it is shown ---------------------------------------------------------

def test_the_line_names_the_newest_utc_day_and_each_test_of_it_once() -> None:
    sessions = [(_at(19, 0, 30), ["dm_a"]), (_at(19, 0, 10), ["dm_b", "dm_a"]), (_at(18, 23, 30), ["older"])]
    assert qn.render_session_trace(sessions) == _LINE
    assert qn.render_session_trace([]) is None
    many = qn.render_session_trace([(_at(19, 1), [f"t{i}" for i in range(14)])])
    assert many is not None and "t10, t11 and 2 more (14 in all)." in many


async def test_the_line_reads_the_newest_rows_of_its_own_agent(tmp_path: Path) -> None:
    harness, store = await _harness(tmp_path, [])
    try:
        await store.save_session(_kept("s-old", _at(17, 9), ["older"]))
        await store.save_session(_kept("s-new", _at(18, 9), ["newer"]))
        await store.save_session(_kept("s-other", _at(19, 9), ["another agent's"], agent_id="sov-2"))
        line = await q.session_trace_line(harness, "sov-1")
    finally:
        await store.stop()
    assert line == qn.render_session_trace([(_at(18, 9), ("newer",))])


async def test_a_probed_session_behind_more_unprobed_ones_than_any_cap_still_gives_the_line(tmp_path: Path) -> None:
    harness, store = await _harness(tmp_path, [])
    try:
        await store.save_session(_kept("s-probed", _at(17, 9), ["dm_a"]))
        for i in range(21):  # newer sessions that sent no probe
            await store.save_session(_kept(f"s-quiet-{i}", _at(18, i), ["quiet"], probes=0))
        line = await q.session_trace_line(harness, "sov-1")
    finally:
        await store.stop()
    assert line == qn.render_session_trace([(_at(17, 9), ("dm_a",))])


async def test_every_probed_session_of_the_newest_utc_day_is_counted(tmp_path: Path) -> None:
    harness, store = await _harness(tmp_path, [])
    try:
        await store.save_session(_kept("s-day-before", _at(18, 23, 30), ["older"]))  # within a day of the newest
        for i in range(21):  # 00:10 to 20:10 UTC on the 19th, one an hour
            await store.save_session(_kept(f"s-{i}", _at(19, i, 10), [f"t{i}"]))
        line = await q.session_trace_line(harness, "sov-1")
    finally:
        await store.stop()
    assert line is not None and "On 2026-12-19 UTC" in line and "(21 in all)." in line
    assert "older" not in line  # read in the window, left out by the day rule


async def test_a_successor_in_the_same_slot_with_a_new_sovereign_id_sees_no_line(tmp_path: Path) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, [_DmTest()])
    try:
        runtime = _runtime(agent, qualification_harness=harness)
        await harness.run_all("agent-1", runtime)
        own = await _prompt(_dm_agent(runtime, "sov-1"))
        successor = await _prompt(_dm_agent(runtime, "sov-2"))
        unnamed = await _prompt(_dm_agent(runtime, ""))
    finally:
        await store.stop()
    assert own.count(qn.TRACE_HEADER) == 1  # premise: the agent that was sent the probes sees it
    assert qn.TRACE_HEADER not in successor and qn.TRACE_HEADER not in unnamed


async def test_a_probe_prompt_never_carries_the_line(tmp_path: Path) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, [_DmTest()])
    try:
        runtime = _runtime(agent, qualification_harness=harness)
        await harness.run_all("agent-1", runtime)
        dm = _dm_agent(runtime, "sov-1")
        plain = await _prompt(dm)
        probe = await _prompt(dm, probe=True)
    finally:
        await store.stop()
    assert qn.TRACE_HEADER in plain  # premise: a row is kept and shown to a direct message
    assert qn.TRACE_HEADER not in probe


@pytest.mark.parametrize("where", ["read", "render"])
async def test_a_trace_read_or_rendering_that_raises_gives_no_line_and_one_warning(
    tmp_path: Path, caplog: Any, monkeypatch: pytest.MonkeyPatch, where: str,
) -> None:
    async def recent_probed_sessions(agent_id: str) -> list[Any]:
        raise RuntimeError("read marker")

    harness, store = await _harness(tmp_path, [])
    try:
        if where == "read":
            monkeypatch.setattr(store, "recent_probed_sessions", recent_probed_sessions)
        else:  # a start time no calendar day holds, written past the writer (which stamps time.time())
            await store.save_session(_kept("s-far", 1e20, ["dm_a"]))
        with caplog.at_level(logging.WARNING, logger=_QUAL_LOGGER):
            line = await q.session_trace_line(harness, "sov-1")
    finally:
        await store.stop()
    assert line is None
    records = _qual_records(caplog)
    assert [r.levelno for r in records] == [logging.WARNING]
    message = records[0].getMessage()
    assert "sov-1" in message and "read marker" not in message
    assert where == "render" or "RuntimeError" in message


@pytest.mark.parametrize("sovereign_id", ["", None, 7])
async def test_the_line_needs_a_harness_and_a_sovereign_id(
    tmp_path: Path, caplog: Any, sovereign_id: Any,
) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, [_DmTest()])
    try:
        await harness.run_all("agent-1", _runtime(agent))
        with caplog.at_level(logging.WARNING, logger=_QUAL_LOGGER):
            kept = await q.session_trace_line(harness, "sov-1")
            by_double = await q.session_trace_line(MagicMock(), "sov-1")
            by_id = await q.session_trace_line(harness, sovereign_id)
    finally:
        await store.stop()
    assert kept is not None  # premise: a row is kept for sov-1
    assert by_double is None and by_id is None
    assert _qual_records(caplog) == []


# --- the guard: the table's readers and writers ---------------------------------------------------------------------

# Each production caller of the read, with its reason (the BF-984 _EXEMPT pattern). A new caller fails here until it is
# listed with a reason a review accepts.
_READERS: dict[tuple[str, str], str] = {
    ("cognitive/qualification.py", "session_trace_line"): "the agent's own harness line, outside the episode list",
}
_LINE_CALLERS: dict[tuple[str, str], str] = {
    ("cognitive/cognitive_agent.py", "CognitiveAgent._build_user_message"): "the direct-message prompt, never a probe's",
}


class _Uses(ast.NodeVisitor):
    """Per qualified scope ("" for the module): ``refs`` counts each name, attribute or import equal to ``text`` and
    each string equal to it (a getattr target), so an alias is counted where it is taken; ``sql`` counts each other
    string holding ``text`` by (scope, its first word), so a second statement in a listed scope is counted too."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.scope: list[str] = []
        self.refs: Counter[str] = Counter()
        self.sql: Counter[tuple[str, str]] = Counter()

    def _scoped(self, node: ast.AST, name: str) -> None:
        self.scope.append(name)
        self.generic_visit(node)
        self.scope.pop()

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._scoped(node, node.name)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._scoped(node, node.name)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._scoped(node, node.name)

    def visit_Name(self, node: ast.Name) -> None:
        if node.id == self.text:
            self.refs[".".join(self.scope)] += 1

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr == self.text:
            self.refs[".".join(self.scope)] += 1
        self.generic_visit(node)

    def visit_alias(self, node: ast.alias) -> None:
        if node.name == self.text:
            self.refs[".".join(self.scope)] += 1

    def visit_Constant(self, node: ast.Constant) -> None:
        if isinstance(node.value, str) and node.value == self.text:
            self.refs[".".join(self.scope)] += 1
        elif isinstance(node.value, str) and self.text in node.value:
            self.sql[(".".join(self.scope), node.value.split()[0].upper())] += 1


@functools.lru_cache(maxsize=1)
def _sources() -> tuple[tuple[str, str], ...]:
    return tuple(
        (path.relative_to(_SRC).as_posix(), path.read_text(encoding="utf-8")) for path in sorted(_SRC.rglob("*.py"))
    )


def _uses(text: str) -> dict[str, _Uses]:
    """Each production file (path under src/probos) whose text holds ``text``, with its ``_Uses``."""
    found: dict[str, _Uses] = {}
    for path, source in _sources():
        if text in source:
            visitor = _Uses(text)
            visitor.visit(ast.parse(source))
            found[path] = visitor
    return found


def _references(text: str) -> dict[tuple[str, str], int]:
    return {(path, scope): n for path, visitor in _uses(text).items() for scope, n in visitor.refs.items()}


def test_the_trace_has_one_production_reader_and_one_writer() -> None:
    assert _references("recent_probed_sessions") == dict.fromkeys(_READERS, 1)
    assert _references("session_trace_line") == dict.fromkeys(_LINE_CALLERS, 2)  # the import at use, then the call
    assert _references("save_session") == {("cognitive/qualification.py", "_save_session_trace"): 1}
    assert _references("_save_session_trace") == {("cognitive/qualification.py", "QualificationHarness._session"): 1}
    assert all(reason.strip() for reason in (*_READERS.values(), *_LINE_CALLERS.values()))


def test_only_the_store_names_the_trace_table() -> None:
    uses = _uses("qualification_session_trace")
    assert set(uses) == {"cognitive/qualification.py", "cognitive/storage_declarations.py"}
    assert uses["cognitive/qualification.py"].sql == Counter({
        ("", "CREATE"): 1,  # _SCHEMA, one string
        ("QualificationStore.save_session", "INSERT"): 1,
        ("QualificationStore.recent_probed_sessions", "SELECT"): 1,
    })
```

### Section 3: trackers (P-TR1, P-TR2)

**P-TR1** (`PROGRESS.md`, after line 1 and its blank line; lands above the S1 and S2a entries). SEARCH:

```markdown
# ProbOS Progress

```

REPLACE (substitute `YYYY-MM-DD`):

```markdown
# ProbOS Progress

**AD-1374 S2b (YYYY-MM-DD), #1929 -- a qualification session keeps one trace row in the qualification store, and the agent's direct-message prompt gets one line about it; S2b writes no episode.**
- **Change.** As an S1 qualification session ends, also by an error or a cancellation, the harness writes one row to a new table of `qualification_results.db` under the sovereign id the registry gives the session's slot at that moment: the session's id, times, test names, probe count and how it ended, with no probe text, reply or score. The agent's direct-message prompt, never a probe's, gets one bid after the episode list, a line about the newest day of its sessions that sent it a probe, subject to attention arbitration. S2b itself neither reads nor writes `EpisodicMemory`. Conditions and limits, the promoted agentic path among them: the module docstring of `cognitive/qualification_notice.py`; the line's wording: `render_session_trace`. Contract `prompts/ad-1374-s2b-session-trace.md`.
- **The Captain sees.** With `qualification.session_notice_enabled` false (the default) no session starts, so no row is written; rows kept while it was true stay, and the line's bid is still submitted, subject to attention arbitration. The Ward Room and proactive prompts do not show the line.
- Tests `tests/test_ad1374_s2b_session_trace.py` (new).

```

**P-TR2** (`DECISIONS.md`, at the head of Era V; lands above the S1 and S2a entries). SEARCH:

```markdown
## Era V — Civilization (Phases 31-36)

```

REPLACE (substitute `YYYY-MM-DD`; the heading keeps the base's em dash):

```markdown
## Era V — Civilization (Phases 31-36)

### AD-1374 S2b -- the trace of a qualification session (YYYY-MM-DD, #1929)
- **Not in the experience stream.** The trace is not an episode: one row per session in a table of the qualification store, under the sovereign id the registry gives the session's slot as the session ends. S2b itself neither reads nor writes `EpisodicMemory`, so no episode reader can take the trace for duty, evidence or work; the table has one production reader, which a test pins. A probe can still become an episode on a path outside S2b (the promoted agentic turn: the limit in `qualification_notice`'s docstring).
- **One line, outside the episode list.** The agent's direct-message prompt gets one bid, a line about its newest test day, subject to attention arbitration. It says the harness sent test prompts, which is what the harness knows: a probe is counted when it is sent, and a stopped agent refuses it undelivered.
- **Rejected.** The trace as a labelled episode (withdrawn S2: its three review rounds found readers that framed, counted or derived work from it, one at a time). A source value that episode reads leave out by default (some reads go around the episode class). A Ship's Records entry (the harness as author locks the agent out; the agent as author fakes authorship).
- **Limits.** Only the direct-message prompt shows the line. A successor with a new sovereign id sees none of the rows kept before it took the slot; a session during which the slot's sovereign id changes is kept under the new one.

```

## 7. Checks and mutation table

**Every value this slice adds, grepped (2026-12-19, oracle tree before the blocks).**

| Name or value | Hits before S2b | Disposition |
|---|---|---|
| `save_session`, `recent_probed_sessions`, `session_trace_line`, `SessionTrace`, `SessionTraceReader`, `session_traces`, `render_session_trace`, `TRACE_HEADER`, `_distinct_names`, `SESSION_COMPLETED`, `SESSION_ERROR`, `SESSION_CANCELLED`, `SESSION_TRACE_WINDOW_SECONDS`, `harness_record` | none in `src`, `tests`, `scripts` (section 16) | new |
| `qualification_session_trace` | the `ContextVar` name `"qualification_session"` (`qualification_notice.py:86`) and `crew_verifier.py`'s `_session_trace_ref` hold substrings; neither is the name | new; the guard reads the whole name |
| `_trace_day` | another module's private `_utc_day` (`doctor/checks/token_accounting_check.py:60`) is a different name | new, private |
| `_session(` | four calls, all in `qualification.py` (`:529`, `:623`, `:635`, `:652`); none in `tests` | all four pass `runtime` (P-Q5 to P-Q8) |
| the `harness_record` bid name | no test pins the DM bid names (`"recent_outputs"` appears only at its emit, `cognitive_agent.py:11251`) | new bid |

**No census row changes:** `qualification.py` is a file-level row of the SQL write census (the census table that `tests/test_ad1346_admission_store_census.py:41` imports, its row `System(SHIP, "qualification records")`), so a new INSERT in it adds no row; the census test pins file and scope counts, not statements (`tests/test_ad1346_admission_store_census.py:106-117`).

**Mutation table (S2b).** Not executed (part 3). Each row names one killer and the first statement of it that fails, traced by reading section 2. Short names: "seam" = `test_seam_a_session_reaches_the_agents_prompt_as_one_line_and_s2b_adds_no_episode`, "entry" = `test_each_entry_point_keeps_one_row_for_its_session`, "render" = `test_the_line_names_the_newest_utc_day_and_each_test_of_it_once`, "newest" = `test_the_line_reads_the_newest_rows_of_its_own_agent`, "behind" = `test_a_probed_session_behind_more_unprobed_ones_than_any_cap_still_gives_the_line`, "count" = `test_every_probed_session_of_the_newest_utc_day_is_counted`, "read-raises" = `test_a_trace_read_or_rendering_that_raises_gives_no_line_and_one_warning`. Rows T8 to T10, T15 to T18 and G1, G2 were rewritten in round 1; T31 to T35 and G3, G4 are new.

| # | Block | Mutant | Killer | First statement that fails |
|---|---|---|---|---|
| T0 | none | the control (no change) | none | none: every case passes |
| T1 | P-QN2 | `and name not in names` removed | render | `assert qn.render_session_trace(sessions) == _LINE` |
| T2 | P-QN3 | the day of the oldest pair (`sessions[-1][0]`) | render | `assert qn.render_session_trace(sessions) == _LINE` |
| T3 | P-QN3 | the day filter removed | render | `assert qn.render_session_trace(sessions) == _LINE` |
| T4 | P-QN3 | `len(names)` becomes `len(sessions)` | render | `assert qn.render_session_trace(sessions) == _LINE` |
| T5 | P-QN3 | the empty check removed | render | `assert qn.render_session_trace([]) is None` (raises) |
| T6 | P-QN3 | `timezone.utc` dropped from `_trace_day` | render, on a host whose zone is not UTC | `assert qn.render_session_trace(sessions) == _LINE`; survives on a UTC host |
| T7 | P-Q3 | the commit in `save_session` removed | seam | `[row] = _trace_rows(tmp_path)` |
| T8 | P-Q3 | `ORDER BY started_at ASC` | count | `assert line is not None and "On 2026-12-19 UTC" in line ...` (the oldest row in the window, the 18th's, sets the day) |
| T9 | P-Q3 | the outer `agent_id = ?` filter removed, with its parameter | newest | `assert line == qn.render_session_trace(...)` |
| T10 | P-Q3 | `LIMIT 20` added to the read | count | `assert ... "(21 in all)." in line` |
| T11 | P-Q3 | the writer's sovereign-id check removed | `test_an_agent_without_a_sovereign_id_keeps_no_row[]` | `assert _trace_rows(tmp_path) == []` |
| T12 | P-Q3 | the writer's `except Exception` removed | `test_a_trace_write_that_raises...[save]` | `results = await harness.run_all("agent-1", runtime)` (raises) |
| T13 | P-Q3 | the writer's `logger.warning(...)` removed | `test_a_trace_write_that_raises...[save]` | `assert [r.levelno for r in records] == [logging.WARNING]` |
| T14 | P-Q3 | `agent_id` and `slot_id` swapped in the writer | entry`[run_all]` | `assert row[:6] == (...)` |
| T15 | P-Q3 | the outer `probes_sent > 0` removed | behind | `assert line == qn.render_session_trace(...)` (an unprobed row of the 18th sets the day) |
| T16 | P-Q3 | the reader's `isinstance(harness, QualificationHarness)` check removed | `test_the_line_needs_a_harness_and_a_sovereign_id[]` | `assert _qual_records(caplog) == []` (awaiting the `MagicMock`'s read raises inside the `try`, which logs) |
| T17 | P-Q3 | the reader's sovereign-id check removed | none | equivalent: the writer keeps no row under such an id, so the read returns [] and nothing is logged |
| T18 | P-Q3 | the reader's `logger.warning(...)` removed | read-raises`[read]` | `assert [r.levelno for r in records] == [logging.WARNING]` |
| T19 | P-Q4 | `outcome = SESSION_COMPLETED` as the start value | `test_a_session_ending_in_an_error...` | `assert (row[1], row[4], row[5]) == ("sov-1", 1, q.SESSION_ERROR)` |
| T20 | P-Q4 | the `except asyncio.CancelledError` branch removed | `test_a_cancelled_session...` | `assert (row[1], row[4], row[5]) == ("sov-1", 1, q.SESSION_CANCELLED)` |
| T21 | P-Q4 | the write moved from `finally` to after the `try` | `test_a_session_ending_in_an_error...` | `[row] = _trace_rows(tmp_path)` |
| T22 | P-Q4 | `outcome = SESSION_COMPLETED` after the body removed | entry`[run_all]` | `assert row[:6] == (...)` |
| T23 | P-Q5 | `run_test` passes `None` for `runtime` | entry`[run_test]` | `[row] = _trace_rows(tmp_path)` |
| T24 | P-Q6 | `run_tier` passes `None` | entry`[run_tier]` | `[row] = _trace_rows(tmp_path)` |
| T25 | P-Q7 | `run_all` passes `None` | entry`[run_all]` | `[row] = _trace_rows(tmp_path)` |
| T26 | P-Q8 | `run_collective` passes `None` | none | equivalent: `__crew__` is no registry entry, so no row either way |
| T27 | P-CA1 | the `_qualification_test` check removed | `test_a_probe_prompt_never_carries_the_line` | `assert qn.TRACE_HEADER not in probe` |
| T28 | P-CA1 | the `_emit("harness_record", ...)` call removed | seam | `assert prompt.count(qn.TRACE_HEADER) == 1 and line in prompt` |
| T29 | P-CA1 | the id passed becomes `getattr(self, "id", "")` | seam | `assert prompt.count(qn.TRACE_HEADER) == 1 and line in prompt` |
| T30 | P-CA1 | the block moved above the episodic bid (`AD-430c / AD-540`) | seam | `assert prompt.index("=== END SHIP MEMORY ===") < prompt.index(line)` |
| T31 | P-Q3 | the subquery's `probes_sent > 0` removed | behind | `assert line == qn.render_session_trace(...)` (the newest row is unprobed, so the window misses the 17th; the read gives []) |
| T32 | P-Q2 | `SESSION_TRACE_WINDOW_SECONDS = 3600.0` | count | `assert ... "(21 in all)." in line` (2 in all) |
| T33 | P-Q3 | the `render_session_trace(...)` return moved after the `try` | read-raises`[render]` | `line = await q.session_trace_line(harness, "sov-1")` (raises the calendar error) |
| T34 | P-Q3 | `sovereign_id` dropped from the reader's WARNING | read-raises`[read]` | `assert "sov-1" in message and ...` |
| T35 | P-Q3, P-Q9 | `session_trace_line` reads `harness._store` again | none | survives: a private read is a review property (section 10, item 7), not a behaviour |
| G1 | guard | a second `recent_probed_sessions` call added in another function of `qualification.py` | `test_the_trace_has_one_production_reader_and_one_writer` | `assert _references("recent_probed_sessions") == dict.fromkeys(_READERS, 1)` |
| G2 | guard | an aliased caller in another file (`read = harness.session_traces.recent_probed_sessions`, then `await read(...)`) | `test_the_trace_has_one_production_reader_and_one_writer` | the same statement (the alias is counted where it is taken) |
| G3 | guard | a SQL string naming the table added to another function | `test_only_the_store_names_the_trace_table` | `assert uses["cognitive/qualification.py"].sql == Counter({...})` |
| G4 | guard | an `UPDATE qualification_session_trace ...` statement added inside `save_session` | `test_only_the_store_names_the_trace_table` | the same statement (`("QualificationStore.save_session", "UPDATE")` is counted) |

**Red-before (RA: every block reverted, the test file kept).** Expected: all 28 cases fail, by a missing name (`q.SESSION_COMPLETED`, `q.SessionTrace`, `q.session_trace_line`, `qn.TRACE_HEADER`, `qn.render_session_trace`), by `sqlite3.OperationalError` (no such table) in `_trace_rows`, or by the guard's empty reference and holder maps. Not executed.

## 8. Phases (the Builder; one milestone, after S1 and S2a are merged)

1. Section 1 (14 blocks). 2. Section 2 (the test file), then the focused command (section 18, P3-2). 3. Section 3 (trackers). Commit S2b alone (explicit paths).

## 9. Gate (main session only)

`d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1374-s2b --receipt logs/gates/ad-1374-s2b.receipt.json`, after the regeneration (section 13). S2b adds no config field and no import edge outside `probos.cognitive` (`cognitive_agent` already imports `qualification_notice` at use, `cognitive_agent.py:11360`; S2b imports `qualification` the same way).

## 10. Review (`git diff --cached`), properties to verify

1. No line of S2b writes to, or reads from, `EpisodicMemory`; the trace is in `qualification_session_trace` only, and the table is named only in `qualification.py` (`_SCHEMA`, `save_session`, `recent_probed_sessions`, one statement each) and the store declaration's notes. No added text claims more than that: the promoted agentic path (section 19, D1) is stated as a limit, and the seam test claims only S2b's own path.
2. `recent_probed_sessions` has one production reference (`session_trace_line`), which has one caller (`CognitiveAgent._build_user_message`); `save_session` has one (`_save_session_trace`), which has one (`QualificationHarness._session`); the guard counts references (an alias included) and statements per scope.
3. `_session` writes the row in a `finally` after `session_scope` ends, with `outcome` `completed`, `error` or `cancelled`; the body's exception, a cancellation among them, propagates unchanged; `_save_session_trace` raises no `Exception` (one WARNING with the session id and the exception's type name, no exception text).
4. A row is written only for a registry agent whose `sovereign_id` is a non-empty `str`; `run_baseline` and a nested `run_test` write none; nothing writes a row while the setting is false.
5. The line is emitted only on the direct-message branch, after the episodic bid, never for an intent whose `_qualification_test` is True; it holds the day, the test names and their count, and no probe text, reply or score; it names only sessions with `probes_sent > 0`, selected in SQL before any bound; the read has no row cap, so the newest probed session's day and that day's count do not depend on how many other rows are kept.
6. With no kept row, or a runtime whose `qualification_harness` is not a `QualificationHarness` (a `MagicMock` among them), the direct-message prompt has no added bid and nothing is logged. A read or a rendering that raises gives no bid and one WARNING naming the sovereign id and the exception's type name, without its text; it names no session, since a read that fails has returned none.
7. `QualificationHarness` keeps 15 direct methods and reads the store only through `self._store`; outside the class, `session_trace_line` uses only `session_traces` (typed `SessionTraceReader`); `QualificationStore` has 14.
8. Each sentence of the docstrings, the comment, the trackers and section 11 is no stronger than the code line or test it rests on (the sweep, section 18); the delta passes the public-text scan of section 5.

## 11. PR body (S2b alone)

```markdown
## AD-1374 S2b (#1929): a qualification session keeps one trace row, and the agent's direct-message prompt gets one line about it

The Captain's rule 3 of 2026-10-20 (#1123): trial experience is labelled, not discarded. The AD-566a and BF-989 marks keep a probe out of episodic memory on the paths they cover, so there is no episode of S2b's to label; S2b keeps a record of the session itself, outside the experience stream, and itself neither reads nor writes `EpisodicMemory`. One path outside S2b, a probe promoted to a background agentic task, can still store an episode; it is stated as a limit in the docstring below and reported separately.

**The trace.** As an S1 session ends, also by an error or a cancellation, the harness writes one row to `qualification_session_trace` in `qualification_results.db` under the sovereign id the registry gives the session's slot at that moment: the session's id, times, test names, probe count and how it ended, with no probe text, reply or score. An existing file gains the table at the next start; a build without S2b opens the file and never names it.

**The line.** The agent's direct-message prompt, never a probe's, gets one bid after the episode list, subject to attention arbitration: a line about the newest day of its sessions that sent it a probe; its wording is `render_session_trace` in `src/probos/cognitive/qualification_notice.py`. The table has one production reader, `qualification.session_trace_line`, and a test pins it. Conditions and limits: the module docstring of `src/probos/cognitive/qualification_notice.py`. Contract: `prompts/ad-1374-s2b-session-trace.md`.

**With the setting off (the default)** no session starts, so no row is written; rows kept while it was on stay, and the line's bid is still submitted, subject to attention arbitration.

Gate receipt: `logs/gates/ad-1374-s2b.receipt.json`.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
```

## 12. What this does not change

- `EpisodicMemory`, its readers and its mock; the four `_qualification_test` suppression sites; `qualification_tests.py` (S2a's file); the probe texts; trust.
- `qualification_results`, its columns and readers; drift analysis; `run_baseline`.
- The Ward Room, chain and proactive prompts (they do not show the line; section 3, "Cost of one path").
- The memory probes' seeded test episodes, erased in `finally` (`memory_probes.py:61-85`), and the promoted agentic turn of section 19, D1.
- `QualificationHarness`'s method count (15) and its private `_store`, which its methods keep using.
- Who owns a session's row when the slot's sovereign id changes mid-session (section 19, D4), and whether results follow the slot or the person (D3).
- `tests/test_bf984_recall_gate_coverage.py`: the guard no longer imports its `calls_named`; the file is not edited.
- S1's and S2a's contracts and tracker entries; `_shown_names`' output (P-QN2 moves its first lines into `_distinct_names`).

## 13. Tracking, regeneration and apply (orchestrator)

Apply on the merged S1 and S2a tree, from the repository root:

```text
python apply_blocks_generic.py prompts/ad-1374-s2b-session-trace.md <wt> --impl-start "## 6. Implementation" --impl-end "### Section 3: trackers" --new-file "tests/test_ad1374_s2b_session_trace.py=### Section 2: the tests" --expect-blocks 14
TRACKER_LABEL=P-TR python apply_trackers_sr.py prompts/ad-1374-s2b-session-trace.md <wt> YYYY-MM-DD
```

Then `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` (the tracker entries change the open-ADs report) and `d:/ProbOS/.venv/Scripts/python.exe scripts/check_store_registry.py --check`. No config, profile, facade or reference regeneration: S2b adds no config field.

## 14. Acceptance criteria

- [ ] Section 2's tests pass (20 functions, 28 cases); RA fails all 28.
- [ ] Mutants T1-T16, T18-T25, T27-T34 and G1-G4 are killed (T6 on a host whose zone is not UTC); T35 survives and T17 and T26 are equivalent, as recorded; T0 passes.
- [ ] `tests/test_ad1374_s1_session_notice.py`, `tests/test_ad1374_s2a_confabulation_score.py`, `tests/test_ad1028_context_assembler.py` (the direct-message golden), `tests/test_ad1227_recent_outputs.py` and `tests/test_ad1346_admission_store_census.py` pass unchanged.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Verified Against Codebase (2026-12-19, oracle tree `G:\tmp\arch-oracle-1929b` at `b97c39d34`, read in this call)

```text
qualification.py:14            - **Direct ``handle_intent()``** invocation — bypasses trust/Hebbian/routing.
qualification.py:33-41         from probos.cognitive.qualification_notice import ( NOTICE_NOT_RECORDED, SessionState, current_session, notice_state_for, session_scope, stored_notice_state, tally_scope, )
qualification.py:139-168       _SCHEMA: qualification_results (13 columns), two indexes, drift_check_run
qualification.py:204-206       db_path = str(self._data_dir / "qualification_results.db"); ... await self._db.executescript(_SCHEMA)
qualification.py:250-271       save_result: INSERT ..., then await self._db.commit()
qualification.py:365-426       QualificationStore.get_agent_summary; the return dict ends with "baseline_set": baseline_set, "latest_results": latest_results
qualification.py:429           def _result_to_row(result: TestResult) -> tuple:
qualification.py:448-465       _row_to_result reads rows by index (row[1] ... row[12])
qualification.py:487           self._store = store
qualification.py:502-519       @contextlib.asynccontextmanager async def _session(self, agent_id: str, test_names: list[str]) ... with session_scope(state): yield state
qualification.py:528-530       async with self._session(agent_id, [test_name]): return await self._run_registered_test(...)
qualification.py:622-624       names = [...]; async with self._session(agent_id, names):
qualification.py:634-636       results = []; async with self._session(agent_id, list(self._tests)):
qualification.py:651-653       names = [...]; async with self._session(CREW_AGENT_ID, names):
qualification.py:659-724       run_baseline: no _session; saves each result
qualification.py               776 lines; QualificationStore 171-426 (12 methods); QualificationHarness 472-776 (15 methods)
qualification_notice.py:7-10   a session exists only while session_notice_enabled is true and the store keeps the notice state
qualification_notice.py:27-31  the last docstring bullet ("... it holds no\n  probe text.") and the docstring's end quotes
qualification_notice.py:62-74  class SessionState: agent_id, test_names, started_at, session_id, probes_sent, ended
qualification_notice.py:106-114 session_scope: try: yield state finally: state.ended = True; _SESSION.reset(token)
qualification_notice.py:129-139 def _shown_names(test_names): names ...; if not names: return "none named"
qualification_notice.py:142-153 render_notice ... "The session ends when its last test finishes.", ))
qualification_notice.py:156-165 probe_notice: state.probes_sent += 1 ... return render_notice(state)
qualification_notice.py        216 lines; imports datetime, timezone (line 40)
qualification_tests.py:56      notice = probe_notice()
qualification_tests.py:64      return await agent.handle_intent(intent)
cognitive_agent.py:4271        user_message = await self._build_user_message(observation)
cognitive_agent.py:5048-5077   _conversational_agentic_will_run: runtime, dm_agentic.enabled, direct_message, not group, no vision, not bounded_turn
cognitive_agent.py:5552-5556   promote_after = _coerce_promotion_budget(getattr(cfg, "promote_to_task_after_seconds", 0.0))
cognitive_agent.py:1025-1033   _promotion_request_text: captain_message, then params["text"]
cognitive_agent.py:8149-8221   AD-573, AD-669, AD-645 blocks skip an intent marked _qualification_test (BF-989)
cognitive_agent.py:10825-10899 _format_memory_section: "=== SHIP MEMORY (your experiences aboard this vessel) ===" ... "=== END SHIP MEMORY ==="
cognitive_agent.py:11073-11090 async def _build_user_message ... if intent_name == "direct_message":
cognitive_agent.py:11224-11239 the episodic bid (_emit("episodic", [... _format_memory_section ...]))
cognitive_agent.py:11247-11251 _recent_outputs = _format_recent_outputs(getattr(self, "_runtime", None), getattr(self, "id", ""),) if _recent_outputs: _emit("recent_outputs", _recent_outputs)
cognitive_agent.py:11357-11367 S1: _notice = params.get(NOTICE_PARAM) if params.get("_qualification_test") is True else None
cognitive_agent.py:13155-13157 # AD-566a: Skip episode storage for qualification test interactions; if intent.params.get("_qualification_test"): return
cognitive_agent.py             13637 lines
turn_promotion.py:1555-1604    the promoted run's episode: sovereign id from the registry, then memory.store(Episode(user_input=f"[1:1 background task] Captain: {request_text}", ...))
config/system.yaml:472-473     dm_agentic: enabled: true
config/system.yaml:627         promote_to_task_after_seconds: 40
memory_probes.py:61-85         _seed_test_episodes uses episodic_memory.seed(); _cleanup_test_episodes evicts them (EvictionDisposition.ERASE), "Must be called in finally block"
memory_probes.py:88-96         probes map the slot id to the sovereign id for seeding (BF-138)
episodic.py:1908-1966          seed(): bulk add, no store() flow
episodic.py:4404, 4425         async def count_for_agent(self, agent_id: str) -> int; async def get_stats(self) -> dict[str, Any]
agent.py:49                    self.sovereign_id: str = ""   # AD-441: Permanent UUID, set by identity registry
drift_detector.py:572-578      _get_crew_agent_ids returns slot IDs (agent.id), NOT sovereign IDs
drift_detector.py:459, 469     run_tier(agent_id, tier, self._runtime); run_collective(3, self._runtime)
commands_qualification.py:139  results = await harness.run_all(agent.id, runtime)
drill_calendar.py:192-194      self._harness.run_test(entry.agent_id, entry.qualification_test, self._runtime,)
skills/violin/skill.py:174     self._harness.run_test(agent_id, NAME, <a lesson object built from snapshot and timeline_id>)
runtime.py:2350-2354           def qualification_harness(self) -> Any: ... return self._qualification_harness
__main__.py:2883-2907          RESET_TIERS[2] files: identity.db at 2902; qualification_results.db not listed
tests/test_ad1378_s2b_nature.py:1375-1377  the real tier-2 reset; then (data / "qualification_results.db").is_file()
storage_declarations.py:315-340 StoreDeclaration id="cognitive.qualification" ... S1's notice_state sentence at 337-338
tests/test_ad1346_admission_store_census.py:41  imports the census table; its row "src/probos/cognitive/qualification.py": System(SHIP, "qualification records")
tests/test_ad1346_admission_store_census.py:106-117  file and scope counts
scripts/check_architecture_principles.py:555-584  srp-size: span > SRP_MAX_BODY_LINES or direct methods > SRP_MAX_DIRECT_METHODS
tests/test_bf984_recall_gate_coverage.py:43-57, 114-159  _EXEMPT; _Calls and calls_named (qualified scope)
tests/test_bf984_rebuild_binding.py:30  from tests.test_bf984_recall_gate_coverage import calls_named
tests/test_bf938_ad607_recall_gate.py:32, 86-90  _AGENT = "agent-a"; _memory(root, episodes, **options)
tests/test_ad1374_s1_session_notice.py:98-106  _NoticeTestAgent; _dm_agent via __new__
pyproject.toml:181             asyncio_mode = "auto"

Round 1 repair, re-run 2026-12-20 in the oracle tree (S2b applied, then the amended blocks):
qualification.py:31            from typing import Any, Protocol, runtime_checkable   (Protocol already imported)
qualification.py:191           SESSION_TRACE_WINDOW_SECONDS = 86400.0
qualification.py:211-214       class SessionTraceReader(Protocol): ... async def recent_probed_sessions(self, agent_id: str) -> list[SessionTrace]: ...
qualification.py:492-506       async def recent_probed_sessions ... (agent_id, agent_id, SESSION_TRACE_WINDOW_SECONDS)
qualification.py:561           traces = await harness.session_traces.recent_probed_sessions(sovereign_id)
qualification.py:631-632       #: AD-1374 S2b ... / self.session_traces: SessionTraceReader = store
qualification.py               933 lines; QualificationStore 217-515 (14 methods); QualificationHarness 615-933 (15 methods: __init__ ... latest_snapshot)
qualification_notice.py        265 lines
cognitive_agent.py:5048        def _conversational_agentic_will_run(self, observation: dict) -> bool:
cognitive_agent.py             _qualification_test at 8154, 8168, 8196, 11256, 11370, 11374, 13167 only (none in 5048-5077)
turn_promotion.py:1602         user_input=f"[1:1 background task] Captain: {request_text}",
identity.py:1021-1024          existing = self.get_by_slot(slot_id); if existing: return existing
test_bf984_recall_gate_coverage.py:136-159  _Calls.visit_Call matches a call's callee name only; calls_named returns a set of (path, scope)
```

## 16. Absence Verified (2026-12-19, oracle tree)

```text
CLAIM: no name S2b adds exists before it
RUN:   Grep \bsave_session\b|\brecent_sessions\b|\bsession_trace_line\b|\bSessionTrace\b|\brender_session_trace\b|\bTRACE_HEADER\b|_distinct_names|_utc_day|SESSION_COMPLETED|SESSION_CANCELLED|SESSION_ERROR|SESSION_TRACE_READ_LIMIT|harness_record  in {src,tests,scripts}/**/*.py
FOUND: token_accounting_check.py:60,113,172 (_utc_day, another module) and two test names holding "utc_day"; nothing else
HOLDS: yes (S2b names its helper _trace_day)

CLAIM: the table name is not used before S2b
RUN:   Grep recent_sessions|session_trace|SessionTrace|harness_record|qualification_session  in {src,tests}/**/*.py
FOUND: crew_verifier.py:2003,2463,2467,2825 (_session_trace_ref); qualification_notice.py:86 (ContextVar "qualification_session")
HOLDS: yes

CLAIM: S2b's write does not reach EpisodicMemory, and no path a probe reaches writes an episode, with two exceptions named
RUN:   Grep episodic_memory\.store\(|episodic\.store\(|_episodic_memory\.store\(|\bem\.store\(|memory\.store\(  in src/probos
FOUND: 36 hits in 22 files. Reached from a probe's handle_intent: cognitive_agent.py:13271 (in _store_action_episode, which returns at :13156 for the marker);
       thought_store.py:127 (only through cognitive_agent.py:8184, inside the marker check at :8168); cognitive_agent.py:13488 (_store_interpretation_episode,
       called at :13437 only, from interpret_recall and interpret_own_dream, which have no caller in src: Grep interpret_recall|interpret_own_dream).
       DmReplyPipeline (reply_pipeline.py:1266, 2657) is built only at reply_pipeline.py:2818, routers/agents.py:3876 and routers/thread_fanout.py:946.
       turn_promotion.py:1601: reached by a probe when dm_agentic.enabled is true and a run outlives promote_to_task_after_seconds (section 19, D1).
RUN:   Grep \.seed\(|evict_by_ids\(  in src/probos
FOUND: memory_probes.py:71 (seed) and :81 (erase); six seed sites (:292, :469, :610, :806, :941, :1096), each with a finally that erases (:378, :540, :729, :881, :1005, :1147)
HOLDS: yes for S2b (it adds no EpisodicMemory call); the premise "no episode is written during a run" holds except the memory probes' test episodes
       (erased in finally) and D1

CLAIM: _session has no caller outside qualification.py
RUN:   Grep \._session\(|_session\b.*agent_id  in {src,tests}/**/*.py
FOUND: qualification.py:503, 529, 623, 635, 652; the rest are other classes' methods (counselor, guided_reminiscence, browser tool, observer)
HOLDS: yes

CLAIM: qualification.py holds no DELETE
RUN:   Grep _SCHEMA|DELETE|CREATE TABLE  in qualification.py
FOUND: _SCHEMA at 139, CREATE TABLE at 140 and 162; no DELETE
HOLDS: yes

CLAIM: a recommission (reset tier 2) keeps qualification_results.db and replaces identities
RUN:   Read __main__.py:2869-2920
FOUND: tier 2 files list identity.db (2902), not qualification_results.db; tier 3 lists ward_room.db, workforce.db, bridge_alert_state.json
HOLDS: yes; tests/test_ad1378_s2b_nature.py:1377 checks the file is kept by the real reset

CLAIM: no test pins the qualification store's table list or the DM bid names
RUN:   Grep sqlite_master  in tests/*qualif*; Grep "recent_outputs"  in {src,tests}/**/*.py; Grep cognitive\.qualification"|drift_check_run is append-only  in tests
FOUND: sqlite_master only in test_ad1287_profile_qualification_store.py (another store); "recent_outputs" only at cognitive_agent.py:11251; the declaration text unpinned
HOLDS: yes

CLAIM (round 1): after the repair, no production line reads the harness's private store from outside the class, and no old name is left
RUN:   Grep recent_sessions|SESSION_TRACE_READ_LIMIT|_store\.recent|harness\._store|recent_probed_sessions|session_traces|SESSION_TRACE_WINDOW_SECONDS|SessionTraceReader  in oracle src
FOUND: qualification.py:191, 211, 212, 214, 492, 494, 506, 552, 561, 632 (all new names); no recent_sessions, SESSION_TRACE_READ_LIMIT or harness._store
HOLDS: yes

CLAIM (round 1): the promoted agentic path does not read the probe marker (D1)
RUN:   Grep _qualification_test  in turn_promotion.py (count); Grep _qualification_test  in cognitive_agent.py
FOUND: 0 in turn_promotion.py; cognitive_agent.py hits at 8154, 8168, 8196, 11256, 11370, 11374, 13167, none in _conversational_agentic_will_run (5048-5077)
HOLDS: yes

CLAIM (round 1): the guard's exact names occur in production only where section 7 expects
RUN:   Grep save_session|session_trace_line|recent_probed_sessions|session_traces  in oracle src
FOUND: cognitive_agent.py:11257 (import), 11260 (call); qualification.py (defs, docstrings, the one call of each); qualification_notice.py:32, 42 and storage_declarations.py:341 (docstring and notes text only)
HOLDS: yes (text holders that are not references add nothing to _references)

CLAIM: no source that shows the agent anything reads qualification results today
RUN:   Grep qualif  in cognitive/{introspective_telemetry,proactive*,orientation,self_model*}.py; Grep qualif in proactive.py
FOUND: none in the first; proactive.py's 14 hits are billet qualification (AD-595e), e.g. :816, :845, :885
HOLDS: yes
```

## 17. Prior Art and Blind Spots (date used: 2026-12-19)

- **Internal, absorbed.** AD-1227's own-output register (`cognitive_agent.py:604-649`, emitted at `:11251`): "what have I produced?" is answered from a store by owner, outside recall ranking. S2b answers "was I tested?" the same way and sits next to it. BF-984's `_EXEMPT` list and its scoped visitor (`tests/test_bf984_recall_gate_coverage.py:43-57`, `:114-159`) are the pattern of the reader guard; round 1 replaced the import of `calls_named`, which keeps direct calls as a set, by S2b's own `_Uses`, which counts aliases and statements per scope. BF-1019's additive `drift_check_run` is the precedent for a table created at start in this store.
- **External, two searches.** Recent work on agent audit argues that the record of what happened should be written by a system the agent does not control and kept apart from the agent's memory, with provenance recorded when the action happens ([From Agent Traces to Trust, arXiv 2606.04990](https://arxiv.org/pdf/2606.04990); [WorkOS on audit logs](https://workos.com/blog/ai-agent-trace-tampering-audit-logs), a vendor design argument). Absorbed: the harness writes the row, at session end, outside the agent's store. Memory-benchmark work treats keeping evaluation material out of an agent's memory as a contamination control ([arXiv 2609.34385](https://arxiv.org/pdf/2609.34385); [arXiv 2607.22962](https://arxiv.org/pdf/2607.22962)); S2b keeps test content out of the line. Nothing found on telling an agent afterwards that it was tested; rejected nothing on the merits.
- **Reference projects.** `docs/research/reference-projects.md`: Letta (MemGPT) last reviewed 2026-10-17, a memory system on the 180-day interval, so not overdue; no row is updated.
- **Blind spots.** (1) D1 (section 19): a probe on the armed agentic DM path can become an episode in the Captain's name. (2) The line is also shown on system-sent direct messages (the stand-down's and after-action's, `stand_down.py:479`, `after_action.py:420`) and on a federation bridge DM (`federation/bridge.py:2034`): it names tests and a day, no content, so the agent may say so to whoever asks. (3) A successor in the same slot keeps its predecessor's `qualification_results` rows, which are keyed by slot id (section 19, D3). (4) Considered, deferred: a line on the Ward Room and proactive paths (section 3); a trial label on Episode for the first trial that does form episodes (#1123).

## 18. Oracle and part 3

**This call (2026-12-19).** The bridge denies `python.exe`, and the task asks for no pytest. Executed: each SEARCH of section 6 was applied by hand to `G:\tmp\arch-oracle-1929b` with the Edit tool, which refuses a SEARCH that is missing or not unique; the result is recorded in the "Oracle edits" list below. Not executed: every test, every mutant, RA, the gate.

**Oracle edits (executed 2026-12-19).** All 13 SEARCH blocks of section 6, Section 1, matched exactly once and were replaced in `G:\tmp\arch-oracle-1929b` (P-QN1 to P-QN3, P-Q1 to P-Q8, P-CA1, P-SD1). The test file and trackers were not written there. Then, in the built tree (the first build, before round 1; the names `recent_sessions` and `harness._store` below are gone since):

```text
Grep qualification_session_trace|recent_sessions\(|session_trace_line\(|save_session\(|_save_session_trace\(  in src
  cognitive_agent.py:11260   _trace_line = await session_trace_line(_harness, getattr(self, "sovereign_id", ""))
  qualification.py:170, 182  CREATE TABLE ... / ON qualification_session_trace(agent_id, started_at);
  qualification.py:467, 475  async def save_session ... "INSERT INTO qualification_session_trace "
  qualification.py:485, 497  async def recent_sessions( ... "FROM qualification_session_trace WHERE agent_id = ? ..."
  qualification.py:510, 523  async def _save_session_trace ... await store.save_session(SessionTrace(
  qualification.py:540, 552  async def session_trace_line ... await harness._store.recent_sessions(sovereign_id)
  qualification.py:665       await _save_session_trace(self._store, state, runtime, outcome)
  storage_declarations.py:339  "AD-1374 S2b's qualification_session_trace is created at start when missing too: one "
Grep ^(class|def|async def)|^    (async )?def  in qualification.py
  class QualificationStore:210 ... recent_sessions:485 (ends 507), 14 methods; class QualificationHarness:606 ... latest_snapshot:912, 15 methods
Line counts (Grep ^, count): qualification.py 922, qualification_notice.py 260, cognitive_agent.py 13648, storage_declarations.py 371
```

**Round 1 repair (executed 2026-12-20).** In the same oracle tree, the amended P-QN1, P-Q2 and P-Q3 were re-applied and P-Q9 applied with the Edit tool (each old text matched once; P-Q9's SEARCH, `from probos.config import QualificationConfig` / `self._store = store` / `self._emit_event_fn = emit_event_fn`, matched once). P-QN2, P-QN3, P-Q1, P-Q4 to P-Q8, P-CA1 and P-SD1 are unchanged. The lines and counts after it are in section 15 (round 1) and section 16 (round 1); the guard's expectations below were re-derived from them: one reference each of `recent_probed_sessions` (`session_trace_line`), `save_session` (`_save_session_trace`) and `_save_session_trace` (`QualificationHarness._session`); two of `session_trace_line` in `CognitiveAgent._build_user_message` (the import, the call); one `CREATE`, one `INSERT` and one `SELECT` string naming the table.

So the guard's expected maps hold statically in the repaired oracle tree: the reference counts above, and the table named in `_SCHEMA`, `save_session`, `recent_probed_sessions` and the declaration only.

**Part 3 (the orchestrator or the Builder, on the merged S1 and S2a tree with S2b applied; one process each, `-n 0`).**

- **P3-1, collection:** `d:/ProbOS/.venv/Scripts/pytest.exe -n 0 -q --collect-only tests/test_ad1374_s2b_session_trace.py`; expected 28 cases.
- **P3-2, focused:** `d:/ProbOS/.venv/Scripts/pytest.exe -n 0 -q tests/test_ad1374_s2b_session_trace.py tests/test_ad1374_s1_session_notice.py tests/test_ad1374_s2a_confabulation_score.py tests/test_ad566a_qualification_harness.py tests/test_bf1019_drift_scheduler_first_check.py tests/test_bf711_inconclusive_not_incompetent.py tests/test_ad1028_context_assembler.py tests/test_ad1227_recent_outputs.py tests/test_ad1357_context_manifest.py tests/test_provenance_boundary.py tests/test_bf984_recall_gate_coverage.py tests/test_bf938_ad607_recall_gate.py tests/test_qualify_command.py tests/test_ad628i_drill_calendar_persistence.py tests/test_ad1378_s2b_skill.py tests/test_cognitive_agent.py tests/test_ad1346_admission_store_census.py`. Recorded durations (the gate's `file_durations.json` beside the census table): `test_ad1227_recent_outputs.py` 0.6 s, `test_ad566a_qualification_harness.py` 0.4 s, `test_cognitive_agent.py` 0.4 s, `test_qualify_command.py` 0.1 s, `test_ad1028_context_assembler.py`, `test_bf711_inconclusive_not_incompetent.py` and `test_provenance_boundary.py` 0.0 s; the others are not recorded. Expected: a few minutes, dominated by the ChromaDB-backed files; not measured.
- **P3-3, neighbours:** `d:/ProbOS/.venv/Scripts/pytest.exe -n 0 -q tests/test_ad1256_store_registry.py tests/test_ad1270b_architecture_fitness.py`; recorded 112.8 s and 93.8 s.
- **P3-4, RA:** revert the 14 blocks in a copy, keep the test file; expected 28 failures (section 7).
- **P3-5, mutants:** T0 to T35, G1 to G4 as section 7 gives them, each against the test file alone (`pytest.exe -n 0 -q tests/test_ad1374_s2b_session_trace.py`, plus `-k` for the named killer). The run that executes them is the campaign of record: it records the base tree and the sha256 of `qualification.py`, `qualification_notice.py`, `cognitive_agent.py` and the test file; a Builder whose files match does not repeat it, and a file that differs reruns the rows of its blocks.

**Fitness (measured in the hand-built oracle tree with Grep line counts, after the round 1 repair).** `qualification.py` 776 to 933 lines; `QualificationHarness` 305 to 319 lines (472-776 to 615-933), 15 direct methods (none added; `__init__` sets one more attribute); `QualificationStore` 256 to 299 lines (171-426 to 217-515), 12 to 14 direct methods; `SessionTraceReader` a 4-line Protocol with one method; both large classes under the srp-size triggers (more than 500 lines or 15 methods, `check_architecture_principles.py:555-584`). `qualification_notice.py` 216 to 265. `cognitive_agent.py` 13637 to 13648, inside an existing method; `CognitiveAgent` is already a frozen srp-size row (`check_architecture_principles.py:57-59`), unchanged in kind. `storage_declarations.py` 368 to 371.

**Shared contracts.** A persisted schema: yes, one additive table and one index in `qualification_results.db`. New code on an older file: `start()` runs `executescript(_SCHEMA)`, whose `CREATE TABLE IF NOT EXISTS` and `CREATE INDEX IF NOT EXISTS` add both; existing rows are untouched. Older code on a newer file: its `_SCHEMA` does not name the table and no statement of it reads or writes it, so the extra table is inert. No public API changes beyond the new names (the round 1 repair changes no persisted column: it renames the read, drops its `limit` parameter and adds `session_traces`, all of them new in S2b, so no consumer outside S2b names them); `_session` is private and its four callers are in the same file. The prompt: a new bid on the direct-message path only when a row is kept; with none, the prompt is the base's (the AD-1028 golden).

**Sweep (every sentence that describes behaviour, re-read against the code or test it rests on).**

| Where | Sentence (short) | Rests on | Holds |
|---|---|---|---|
| P-QN1, bullet 1 | a row as a session ends, by its last test, an exception or a cancellation | P-Q4 `finally`; error and cancel tests | yes |
| P-QN1, bullet 1 | crew, no sovereign id, no registry, `run_baseline` keep none | P-Q3 writer checks; crew, no-sovereign and baseline tests; `run_baseline` has no `_session` | yes |
| P-QN1, bullet 1 (r1) | under the sovereign id the registry gives the slot at that moment; a mid-session change keeps the row under the new one | P-Q4 calls the writer in `finally`; P-Q3 looks the registry up there (round 1, F3 probe) | yes (stated, not tested) |
| P-QN1, bullet 1 | the row's columns; no probe text, reply or score | P-Q2 table; P-Q3 INSERT | yes |
| P-QN1, bullet 2 (r1) | S2b neither reads nor writes `EpisodicMemory`; the promoted agentic path stores a probe as an episode and does not read the marker | section 16 (no EpisodicMemory call added; 0 marker hits in `turn_promotion.py`, none in `:5048-5077`) | yes |
| P-QN1, bullet 3 (r1) | submits one bid on the direct-message path only, never for a probe; attention arbitration can leave it out | P-CA1 (`_emit`, unpinned); probe-prompt test; round 1, F8 measurement | yes |
| P-QN1, bullet 3 | the newest UTC day of sessions that sent a probe | P-QN3; the read's SQL `probes_sent > 0` and window; render, newest, behind, count, no-probe tests | yes |
| P-QN1, bullet 2 | Ward Room and proactive do not show it | P-CA1 is in the direct-message branch only (`:11090`) | yes |
| P-QN1, bullet 2 | a cancellation during the write can leave none | `save_session` awaits `execute` then `commit`; a cancellation between them is a `BaseException` the writer does not catch | yes (stated as a limit, not tested) |
| `_distinct_names` docstring | collapsed, cut, empty dropped, each once, in order | its body | yes |
| `render_session_trace` docstring | newest first pairs; the newest day; every session that day; count; no probe text | its body; render test | yes |
| `SessionTrace` docstring | `agent_id` is the sovereign id, `slot_id` the run's id | P-Q3 writer | yes |
| `save_session` docstring | a store not started keeps none; a database error propagates | its body | yes |
| `SESSION_TRACE_WINDOW_SECONDS` comment (r1) | a UTC day is at most this long; the read holds the newest session's whole UTC day; no row cap | Unix time has 86400 s per day; the read's SQL; count test | yes |
| `SessionTraceReader` docstring (r1) | the one read `session_traces` exposes | its one method; P-Q9 | yes |
| `recent_probed_sessions` docstring (r1) | probed rows within the window of the newest probed row, newest first; no cap; one caller; [] when not started; errors propagate | its SQL; behind, count, newest tests; guard test | yes |
| `_save_session_trace` docstring | under the id the registry gives the slot at that moment; no row conditions; one WARNING with session and type; a cancellation propagates | its body (lookup inside the `try`, called from `finally`); write-raises test | yes |
| `session_trace_line` docstring (r1) | one reader; one caller; None cases; a read or rendering that raises: one WARNING with the sovereign id and the type, no text, no session id | its body (both inside the `try`); guard, needs-harness, read-raises`[read]` and `[render]` tests | yes |
| P-Q9 comment (r1) | the read `session_trace_line` uses, and no other part of the store | the attribute's Protocol type; guard test (one reference) | yes, as a typed contract (the object is the store) |
| Seam test comment and module docstring (r1) | S2b's own path adds no episode; the stand-in's turn is not the production one | `_Agent.handle_intent` records only | yes |
| `_session` docstring | as it ends, by body's end, an exception or a cancellation; the exception propagates | P-Q4; error and cancel tests | yes |
| P-CA1 comment | a bid of its own after the episode list; never for a probe | P-CA1 placement after `:11239`; seam's index assertion; probe-prompt test | yes |
| P-SD1 | created at start when missing; one row per session of an agent with a sovereign id; append-only; no probe text; one reader | P-Q2; P-Q3 (INSERT only); guard test | yes |
| P-TR1 | as an S1 session ends ... one row ... under the sovereign id; the line ... newest day | as bullets 1 and 2 | yes |
| P-TR1 (r1) | setting false: no session, no row; kept rows stay and the bid is still submitted, subject to attention arbitration | S1 `_session` gate; the reader does not read the setting; P-CA1 unpinned bid | yes |
| P-TR1, P-TR2 (r1) | S2b itself neither reads nor writes `EpisodicMemory`; a probe can still become an episode outside S2b (pointer to the docstring) | section 16 | yes |
| P-TR2 (r1) | no episode reader can take the trace; one production reader pinned | S2b writes no episode; guard test | yes |
| P-TR2 | a probe is counted when sent; a stopped agent refuses it undelivered | `qualification_tests.py:56` then `:64`; withdrawn S2 N2 (the stop refusal) | yes |
| P-TR2 (r1) | a successor with a new sovereign id sees none of the rows kept before it took the slot; a mid-session change keeps the row under the new id | successor test; P-Q3 lookup in `finally` | yes |
| P-TR1, P-TR2 | Ward Room and proactive do not show it | P-CA1 | yes |
| Section 11 (r1) | the same claims as P-TR1 and P-TR2, and "a build without S2b ... never names it" | section 18 "Shared contracts" | yes |
| Sections 0, 3, 10, 12, 19, 20 (r1) | the narrowed episode claim; the read's selection and cost; D4 | as the rows above | yes |

## 19. Not executed, and decisions

**Not executed in this call:** every test, RA, every mutant, the focused and neighbour commands, the gate, the regeneration scripts. The SEARCH checks of section 18 are the only execution. One reading risk for the Builder: the prompt tests give `_build_user_message` a `SimpleNamespace` runtime, where S1's tests gave `None`. The reads of the direct-message branch that I re-read use `getattr` with a default (`:11129`, `:11172`, `_attention_config` at `:10947-10951`, `_format_recent_outputs`); if part 3 shows another read that needs an attribute, the Builder adds it to `_runtime()` as `None` in the test file and records it, and changes no production line.

**The withdrawn S2's findings, one line each.**

| Finding | Under S2b |
|---|---|
| R1 F1 (recall windows starved by records) | S2b writes no episode, so S2b changes no recall window (section 16; the seam's count assertion covers S2b's own path) |
| R1 F2, F3; R2 N1, N4; R3 R3-1, R3-2 (scoring) | S2a's scope; S2b edits no scorer |
| R1 F4; R2 N3 (records as independent evidence) | impossible: metrics and social verification read episodes; S2b writes none |
| R1 F5 (cancellation after the commit) | inverted by design: a cancelled session keeps its row (cancel test); a cancellation during the write is a stated limit |
| R1 F6 (preparation failures escape) | the registry lookup is inside the writer's `try` (write-raises test, `registry` case) |
| R1 F7 (unstored records reported stored; no warning) | `save_session` returns nothing; a failure logs one WARNING (write-raises test); a store not started never starts a session (`records_notice_state`) |
| R1 F8; R3 R3-6 (tracker stronger than code) | the sweep above; P-TR1 says rows kept while the setting was on stay |
| R1 F9 (predicate docstring) | no predicate in S2b |
| R2 N2 (an undelivered probe as a participation memory) | the line says the harness sent prompts, and it is not a memory (section 3, item 3) |
| R3 R3-3 ("YOUR experiences" framing) | the line is its own bid after `=== END SHIP MEMORY ===` (seam's index assertion) |
| R3 R3-4 (planner counts it as work); R3 R3-5 (backfill makes it a participation edge) | impossible: both read episodes |
| Brake item: provenance value mismatch (0.8 vs 1.0) | gone: S2b writes no episode and no source value |

**Decisions recorded here.**

- **D1 (outside S2b; a new BF for the orchestrator to file).** On a vessel whose `dm_agentic.enabled` is true (`config/system.yaml:472-473`, with `promote_to_task_after_seconds: 40` at `:627`), a qualification probe is a 1:1 `direct_message`, so `_conversational_agentic_will_run` (`cognitive_agent.py:5048-5077`) runs the agentic loop for it; a run that outlives the budget is promoted, and the promoted run stores an episode whose input is `[1:1 background task] Captain: <request text>` (`turn_promotion.py:1601-1602`), the request text being the probe's `text` (`cognitive_agent.py:1025-1033`). None of these lines reads `_qualification_test`. A confabulation probe's invented scenario can then enter the agent's memory as the Captain's words. Recommended: one BF, P2, whose design keeps a probe off the agentic loop (the gate returns False for an intent marked `_qualification_test`), with a test that crosses the gate. S2b's design does not depend on it.
- **D2.** The memory probes' test episodes are seeded and erased in `finally` (`memory_probes.py:61-85`); they are test material, not crew experience, so rule 3's "never deleted" does not cover them. No action.
- **D3 (considered, deferred; reported).** `qualification_results` rows are keyed by slot id and survive a tier-2 reset, so a successor in the same slot inherits its predecessor's results and baselines. Pre-existing; out of S2b's scope. The orchestrator may file it for the Captain to decide whether results follow the slot or the person.
- **D4 (round 1, F3; recorded, not repaired here).** `_save_session_trace` looks the slot's occupant up in the registry in `_session`'s `finally`, after the probes, so if the slot's sovereign id changes during a session, the row is kept under the new id and the successor gets the line. Ordinary recycling keeps the slot's identity (`identity.py:1021-1024`), so ordinary reach is not established. Binding the owner when the session starts and refusing to write on a change is a design change (it moves the lookup before `session_scope` and adds a refusal path); S2b states the behaviour instead (P-QN1, P-TR2).
- **Tier of the writer's handler:** log-and-degrade (`engineering-principles.md`): a lost trace row loses the line for that session, and the session's results are saved apart from it. The reader's handler is the same tier: the prompt loses one line; since round 1 it also covers the rendering.

## 20. Review round 1 (2026-12-20): the findings and what was done

Reviewer `gpt-6.1-sol`, staged tree `fd2134d47`, NOT READY, size findings 0. Rule: Review Rounds and Progress (`.github/agents/orchestrator.agent.md`).

| Finding | Severity, reach | Decision | Where |
|---|---|---|---|
| F1 the read's row cap hides a probed session and undercounts a day | P2, ordinary | repaired: probe filter and window in SQL, no cap | P-Q2, P-Q3; behind and count tests; T8, T10, T15, T31, T32 |
| F2 a bad stored time raises out of the reader | P2, injected-only | repaired (free inside the F1/F7 rewrite): rendering inside the `try` | P-Q3; read-raises`[render]`; T33 |
| F3 owner looked up after the probes | P2, injected-only | recorded (D4); the isolation claim narrowed | P-QN1, P-Q3 docstring, P-TR2, section 3 item 2 |
| F4 "no episode" stronger than the code and the test | P2, ordinary on the armed path; text | repaired in the text and the test's claims | title, sections 0, 11, 19; P-QN1; P-TR1; P-TR2; seam test |
| F5 guard misses an alias and a second statement in a listed scope | P3, injected-only | repaired (inside the guard helper S2b already specified) | `_Uses`, `_references`; G2, G4 |
| F6 the read WARNING names no agent | P3, injected-only | repaired: the sovereign id; no session id (none fetched) | P-Q3; read-raises; T34; section 10 item 6 |
| F7 `harness._store` read from outside the class | P3, ordinary | repaired: `session_traces`, a Protocol-typed attribute; 15 methods kept | P-Q2, P-Q9; section 1; T35 (survives) |
| F8 "their line is still shown" | P3, ordinary with attention on; text | repaired in the text | P-QN1, P-TR1, P-TR2, section 11 |

**Round 2 (2026-12-20, `gpt-6.1-sol`, delta review of staged tree `e6bf560af6550f34c5c16649751a23075fe4464f`, two P3 contract-text findings), repaired in the text only:** section 7's "seam" alias names the test as section 2 defines it (`..._and_s2b_adds_no_episode`), and section 0 row 3, section 2's first bullet and section 3's "Cost of one path" now limit episode absence to the paths the `_qualification_test` suppression sites cover and point to D1; the staged tree (14 blocks, 28 cases, trackers) is unchanged.
