# AD-1426 S3 (#2074): armed, an AD-583f observable-state mismatch in a Ward Room echo thread is written to the belief shadow ledger, a row per post and provider

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18 (Revision 2: review round 1's findings 1 and 2)
**Amended by:** the orchestrator (main session), 2026-12-18 (review round 2: two cost sentences of section 3 and one of the Revision 2 note, prose only; Revision 3 note at the end)
**Status:** Revision 2, ready to apply: the repair of review round 1 (`gpt-6.1-sol`, NOT READY: finding 1, overlapping traces wrote one key twice; finding 2, the cost sentences overstated the verifier's cap), applied, tested and mutated in the oracle tree in the same call (section 19). The changes and the Builder's delta from the Revision 1 candidate are in the Revision 2 note at the end. **Owning issue:** #2074 (AD-1426), a slice of epic #2073 (AD-1425). The PR refers to it with `Refs #2074`; S4 remains, so the issue stays as it is after this PR (section 12).
**Base:** origin/main `19bab3ec4f8c98107b1c115591b27baf7524e675` (2026-12-17, S2 merged as PR #2187). Every line anchor below is from that tree. The orchestrator re-verifies every SEARCH at the real base before applying (the HXI lane may move `src/probos/event_registry/` and `ui/`; this slice touches neither).
**Number:** AD-1426, the Captain's allocation in the title of #2074. No new number; `scripts/ad_ceiling.py` was not run (nothing is allocated).
**Kind and severity:** new capability, shadow-first. With `belief_revision.enabled` off (the default) `check_and_trace_echo` makes no new call and no file is created. Armed, it writes ledger rows only; it changes no confidence, recall weight or trust value and writes nothing to an episode (section 3 states the conditions once).
**License posture:** no new dependency; all code is ProbOS's own.
**Dependencies:** S1 (PR #2179) and S2 (PR #2187), both merged.
**Measured size** (oracle, Revision 2): 120 lines net added in 8 source files by the 18 REPLACE blocks (the probe's per-block arithmetic, section 19; two blocks applied in two files), about 55 lines rewritten in place (Revision 2 re-indents the recorder's 34-line check-append-remember interval under the lock); 389 lines in the one new test file; 11 tracker lines, plus the ledger pair. 509 lines of code and tests, 520 with the trackers: under the 600-line guide (S1's row estimated about 340; the excess is the real-object seam tests C1 to C3 and C9, the two S2 items, and Revision 2's C12, C13 and identical-text C2 cases).
**Tests:** 13 functions, 29 collected cases, in one new file (measured); none removed; no other file's count changes.
**Line endings:** every edited tracked file is `i/lf w/crlf` (`git ls-files --eol`, section 16). Match after normalising. All new text is ASCII.
**Scope:** S3 only: the AD-583f trigger, and the two items S2's review recorded for S3 (comment 7821579942). One Builder milestone, review rounds per the orchestrator's rules, one gate.

## 0. What S1 and S2 decided, cited and not re-decided

| Decision | Where it lives now |
|---|---|
| S3 uses `TRIGGER_AD583F_MISMATCH`; the schema already admits it, so no migration | `belief_shadow_store.py:39`, `:48-50` |
| One `BeliefShadowRow` per recorded change, `append` writes a list in one transaction, `read` is the only reader | `belief_shadow_store.py:76-104`, `:197-222`, `:224-237` |
| The recorder raises no `Exception`; a failure is a warning | `belief_shadow.py:107-112`, `:164-169` |
| `runtime.belief_shadow` is built in `ProbOSRuntime.start`, None while the flag is off or the store refused to start | `runtime.py:3149-3150`; `belief_shadow.py:192-209` |
| S1's open design point for S3: the hook is `episode.mark_contradicted` with the post's episode as target if that id is derivable at the call site; otherwise hook `none`, target the post id, evidence the provider name; no schema change either way | S1 contract, section "S2 to S4, named so S1 carries their inputs" |
| S2 left two P3 items in `belief_shadow.py` for S3 | #2074 comment 7821579942 |

**The design point, decided here: hook `none`, target the post.** The post's episode id is not derivable where the mismatch is seen:

1. Both services run the echo trace *before* they store the post's own episode: `messages.py:326` (`_check_echo_trace`) precedes `:352-387` (`Episode(...)`, `store`); `threads.py:644` precedes `:662-697`. The post being traced has no episode yet.
2. An episode's id is a random UUID (`types.py:695`, `id: str = field(default_factory=lambda: uuid.uuid4().hex)`); nothing derives it from the post id.
3. The only post-to-episode link is the anchor `source_origin_id` (`wr-post:<post id>` for a reply, `messages.py:379`; `wr-thread:<thread id>` for a thread, `threads.py:689`). Reaching an earlier post's episode through it is a new vector-store read per post, and `EpisodicMemory.should_store` may have refused the episode (`messages.py:386`, `threads.py:696`).

So the row records hook `none`, target kind `ward_room_post`, target the post id, evidence the provider's name, as S1 planned for this case. No schema change.

## 1. Interface (named first)

| Item | Value |
|---|---|
| Recorder | `BeliefShadowRecorder.record_observable_mismatch(results: Sequence[VerificationResult], *, thread_id: str, claim_posts: Sequence[tuple[str, str, str]]) -> int` (new); `__init__` gains `self._seen_mismatches: dict[tuple[str, str, str], None]` and `self._mismatch_lock = asyncio.Lock()` (attributes; the class keeps 6 methods) |
| Constants | `HOOK_NONE = "none"`, `TARGET_WARD_ROOM_POST = "ward_room_post"`, `_SEEN_MISMATCH_CAP = 4096` (`cognitive/belief_shadow.py`) |
| `_finite` (S2 item 2) | now a finite `int` or `float` only; `bool`, `str`, `bytes`, None and other types give None |
| Helper | `check_and_trace_echo(..., peer_matches, belief_shadow: Any = None)` (`ward_room/_helpers.py`); a new keyword with a default, after the existing ones, so both positional callers and the BF-920 test keep working |
| Services | `ThreadManager.set_echo_services(..., belief_shadow: Any = None)`, `MessageStore.set_echo_services(..., belief_shadow: Any = None)`, `WardRoomService.set_echo_services(..., belief_shadow: Any = None)` (forwards to both); each `_check_echo_trace` passes `belief_shadow=getattr(self, '_belief_shadow', None)`, as it reads the four other late-bound echo services |
| Startup | `finalize_startup` passes `belief_shadow=getattr(runtime, "belief_shadow", None)` in its existing `set_echo_services` call (`finalize.py:6515-6520`) |
| Settings, store | none new. The store's `BeliefShadowRow` docstring and the `cognitive.belief-shadow` declaration's retention note name the AD-583f row |

**The AD-583f row** (keyed by post, provider and claim digest; when a key gives a row: section 3, Recorder):

| Column | Value |
|---|---|
| `recorded_wall` | the recorder's wall time |
| `trigger_kind` | `ad583f_observable_mismatch` |
| `hook` | `none` |
| `target_kind`, `target_id` | `ward_room_post`, the post id (a thread's first post has the thread's id, `threads.py:869-871`) |
| `holder` | the post's `author_id` (an agent id), or "" when it is not a `str` |
| `confidence_before`, `confidence_would_be`, `would_auto_supersede` | NULL (no hook) |
| `evidence_ids` | JSON list: the provider's name (`VerificationResult.provider_name`: `trust` or `recreation` today) |
| `detail` | JSON object: `thread_id`, `claim_digest` (the first 16 hex digits of the SHA-256 of the claim as verified, `body[:500]`), `provider_confidence` (a finite number, or null). No claim text, no ground-truth summary |

## 2. Problem

| Item | Evidence (main `19bab3ec`) | Gap |
|---|---|---|
| A mismatch reaches an event and a Bridge alert only | `_helpers.py:160-180`: `OBSERVABLE_STATE_MISMATCH` (consumed by `counselor.py:1102`) and `check_observable_mismatch` | The trial has no record of which post's claim was found false, by which provider, how often |
| The call site | `check_and_trace_echo`, `_helpers.py:86`; called from `threads.py:222` and `messages.py:139` through each `_check_echo_trace`; the services are bound late by `set_echo_services` (`service.py:195`, `threads.py:183`, `messages.py:56`), called once at `finalize.py:6515` when a thread-echo analyzer or a verifier exists | One call site to instrument; the recorder reaches it the way the echo services do |
| Repeats | `_check_echo_trace` runs for every new thread or reply with peer matches (`threads.py:644`, `messages.py:326`; the helper returns at `_helpers.py:103` without them); the echo set is each author's first post (`thread_echo.py:94-98`), so once a chain forms, each later run verifies the same claims again | An append-only ledger (S1) would count one false claim once per later post |
| S2 item 1 | the docstring of `record_episode_contradictions` (`belief_shadow.py:141-142`) says a failure is a warning; `get_by_ids` (`episodic.py:2468-2470`) and `update_episode_metadata` (`:2518-2524`) turn a storage exception into `[]` / `False` with a DEBUG line | The docstring claims more than the code does |
| S2 item 2 | `_finite` (`belief_shadow.py:59-66`) converts through `float()`, so `"0.875"` is stored as 0.875 | The S2 contract said a non-number is stored as null |

## 3. Solution (the decision; the conditions are stated here and in the method's docstring only)

- **Recorder.** `record_observable_mismatch(results, *, thread_id, claim_posts)` maps each claim text to the claim posts that hold it: an entry is kept when its post id is a non-empty `str` and its claim a `str`; an author id that is not a `str` becomes "". A result is used when its `verified` is False, its `provider_name` a non-empty `str` and its `claim_text` a `str`; it gives one row for each kept entry whose claim equals that text, so a call writes at most one row per kept entry and provider name, however few results the verifier returned. The row's key is (post id, provider name, claim digest). A key already used in this call, or written earlier by this recorder and still among its last `_SEEN_MISMATCH_CAP` (4096) keys, gives no row. All rows go in one `append`; the call's keys are kept only when the `append` wrote every row. A call holds `self._mismatch_lock` (an `asyncio.Lock`) from that key check until its keys are kept, so a call that overlaps it (two posts traced at once, review round 1's finding 1) waits for that `append` and then checks its keys against what it wrote. A call whose write fails, or that is cancelled at its `append` (the `CancelledError`, not an `Exception`, propagates; the lock is released), keeps no key, so the next sighting gives the row again (a second row if the cancelled write had committed). The lock is bound to the first event loop on which a call waits for it; a call that waits for it on another loop raises inside and gives the warning and 0 (measured, section 19; the runtime runs one loop, and each test builds its own recorder). It raises no `Exception`: an exception that reaches it is a warning and gives 0. These conditions are stated here and in the method's docstring only; the store declaration, the trackers and the PR point to them.
- **What a repeat does.** The key memory is in the running recorder, not the ledger: within one boot a repeat of a written (post, provider, claim) gives no row while the key stays among the last 4096 keys; after a restart, once evicted, or after a cancelled write that had committed, the next sighting gives one more row. The digest is in `detail`, so the trial can count distinct mismatches with `SELECT DISTINCT target_id, evidence_ids, json_extract(detail, '$.claim_digest')`.
- **Helper.** `check_and_trace_echo` builds `claim_posts` beside `claims` (same posts, same `body[:500]`), and, inside `if failed:`, after the event and the Bridge alert, awaits `belief_shadow.record_observable_mismatch(failed, thread_id=thread_id, claim_posts=claim_posts)` when `belief_shadow is not None`. The event, its payload, the alert and their order are those of the base. A step before the call that raises (the emitter, `check_observable_mismatch`, `verify_claims`) ends the trace in the helper's existing `except` before the recorder is reached, as it ended it before.
- **Wiring and order.** `ProbOSRuntime.start` builds the recorder (`runtime.py:3150`), then the Ward Room (`:3404-3430`), then calls `finalize_startup` (`:3788`), which binds it with the echo services (`finalize.py:6515`). Before that bind a service holds no analyzer, so `_check_echo_trace` returns at `_helpers.py:103` (no event, no alert, no row): the window records what the base records there, nothing. `finalize.py:6514` binds only when an analyzer or a verifier exists; with neither, no mismatch is found, so nothing is lost. Case C9 boots a real runtime with the Ward Room and checks both services hold the runtime's recorder (armed) or None (off).
- **Off (A1).** `belief_revision.enabled` false: `build_belief_shadow` returns None and creates no file (S1, `belief_shadow.py:200-201`); finalize binds None; the helper skips the new call after one comparison. Building `claim_posts` reads the same post dicts as `claims` and does no I/O. Case C3 runs the same trace with None and with a recorder and compares every event (type and payload) and every delivered alert.
- **Trust (A4).** No new code calls a trust method. The one trust object on the path is `TrustStateProvider`, which reads `all_scores()` (`observable_state.py:207`) and nothing else (case C11 checks its calls on `_trust`). Case C1 runs a real echo trace through a real `ThreadManager` and `MessageStore`, `ThreadEchoAnalyzer`, `ObservableStateVerifier` and `TrustStateProvider` over a real `TrustNetwork`, finds a mismatch, writes the rows, and asserts the raw scores and the trust event count did not move; mutant H3 adds a trust write beside the recorder call and C1 must kill it.
- **Cost (rules f, g, j).** The verifier checks the first `max_claims_per_thread` claims (`observable_state.py:76`; 10 on the vessel, `config/system.yaml:2053`) with each provider (2 on the vessel, `finalize.py:6494-6497`), so a call gets at most 10 times the providers results. That cap bounds the results, not the rows: a used result gives a row for every kept claim post whose claim equals its text, so a post past the tenth claim gets a row when its text equals one of the first ten. The rows of one call are at most the kept claim posts times the providers. The claim posts of one trace are the posts of the echo set, the thread's first post and the first post of each later author similar to it (`thread_echo.py:93-121`; `_helpers.py` `echo_ids`, built from `source_post_id` and the chain's `post_id`s), so at most one per distinct author id in the thread; nothing else limits them. The recorder's loop makes at most results times kept claim posts key checks. A call with new rows makes one `append` (one connection); a call whose keys are all written still awaits `append` with an empty list, which opens no connection and runs no SQL (`belief_shadow_store.py:203-204`). C2 measures connections, results and rows at 3 and 12 authors (4x) with distinct texts (results 3 and 10, rows 3 and 10) and at 12 and 48 authors (4x) with one text (results 10 and 10, rows 12 and 48): 1 connection for the first sighting, 0 for four repeats. No loop over history and no new SQL read. The recorder adds no explicit cooperative yield (`asyncio.sleep(0)`); its `append` awaits SQLite through aiosqlite, so the trace suspends there like at the other store writes of the post path, and under the lock an overlapping trace waits for the calls ahead of it, each for its `append` (two calls: one `append`; the third of three queued calls: two; section 19 gives the measured times).
- **Inputs (rule e).** `provider_confidence`: a NaN, an infinity, an integer too large for a float, a `bool`, a `str` or `bytes` (numeric or not) and None are stored as null (`_finite`). An empty `results` or `claim_posts` writes nothing and opens no connection (`append` returns 0 for no rows, `belief_shadow_store.py:203-204`). A 1,000,000-character claim is hashed, not stored; a 100,000-character post id is stored whole as `target_id`; a `thread_id` that is not a `str` is stored as "". A `claim_posts` entry that is not a 3-item sequence, or a result without the attributes, raises inside the call and gives the warning and 0.
- **S2 item 1 (repaired here, docstring only).** The docstring of `record_episode_contradictions` now says what the code does: an exception that reaches it is a warning and gives 0; a link that returns False gives no row, and `EpisodicMemory` returns False, logging only at DEBUG, also when its collection read or write raises. Behaviour unchanged; no test (S2's reviewer measured the behaviour, comment 7821579942).
- **S2 item 2 (repaired here).** `_finite` takes a finite `int` or `float` only (`bool` excluded). The S2 detector supplies a Python `float` (`contradiction_detector.py:91`, `_jaccard_similarity`), and every S2 C8 case keeps its result (section 19). Case C6 pins `"0.875"`, `b"0.875"` and `True` as null for an episode pair; C5 pins the same for a mismatch.

Heavier designs rejected:
- **Hook `episode.mark_contradicted` through an anchor search** (`source_origin_id`): section 0, items 1 and 3.
- **Dedupe by reading the ledger**: `read()` returns every row (`belief_shadow_store.py:224-237`) and the table has no index on `target_id` (`:61`); a filtered read is a new SQL path and a schema index, for a repeat that the running recorder already sees.
- **Record every sighting**: one false claim in a busy thread would be counted once per later post (section 2, Repeats); the trial wants mismatches, not traces.
- **Reserve the call's keys before the `append` and roll them back on a failure** (Revision 2, instead of the lock): no wait, but it needs a `try`/`finally` for the rollback on an exception and on a cancellation, and an overlapping call skips a key in flight even when that write then fails, so the second sighting is lost and only a third records it. The lock gives the same one row per key with less code, and a failed first write is retried by the waiting call.
- **Document that overlapping traces may write a key twice** (Revision 2, the review's lesser correction): the trial's `SELECT DISTINCT` would still count distinct mismatches, but the ledger's row count would depend on posting concurrency, which is ordinary when two agents reply into one echo thread.
- **A separate setter** (`set_belief_shadow`) on each service: one more method on three classes already over the SRP trigger (`architecture-baseline.yaml:1001-1027`); the recorder is bound exactly when, and only when, the echo services are, which is when a mismatch can be found.
- **Recording at the Counselor's event handler** (`counselor.py:1102`): the event carries no post id and joins the summaries (`_helpers.py:164-170`), and it would change the consumer A1 keeps unchanged.

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every commit body ends with `Refs #2074.`. Subjects follow `#2074: <text> (Refs #2074)` and carry no `AD-` or `BF-` token.

1. **Contract.** Text: `Build prompt for the AD-583f mismatch in the belief shadow ledger`. Path: `prompts/ad-1426-s3-observable-mismatch-shadow.md`.
2. **Apply** sections 6 and 7, then run section 8.
3. **Review** (section 11).
4. **Commits.**
   - **Code.** Text: `Armed, a Ward Room post whose claim a state provider finds false is written to the belief shadow ledger`. Paths (9):
     - `src/probos/cognitive/belief_shadow.py`
     - `src/probos/cognitive/belief_shadow_store.py`
     - `src/probos/cognitive/storage_declarations.py`
     - `src/probos/ward_room/_helpers.py`
     - `src/probos/ward_room/threads.py`
     - `src/probos/ward_room/messages.py`
     - `src/probos/ward_room/service.py`
     - `src/probos/startup/finalize.py`
     - `tests/test_ad1426_s3_observable_mismatch.py` (new)
   - **Trackers.** Text: `Trackers: the AD-583f mismatch in the belief shadow ledger`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` (the last two regenerated by `scripts/gen_ad_ledger.py` after P-T1 and P-T2, then `--check`).
5. **Gate** (section 10), then the PR (section 12).

Commit, tracker and PR text must not contain the substrings fix, clos or resolv in any case, nor any status word `scripts/gen_ad_ledger.py:126-132` matches (retired, abandoned, withdrawn, superseded, deferred, postponed, closed, shipped, staged, landed, open), in any case. New source and test text avoids the three substrings too (no `prefix`, no `fixture`, no `.close()`; the test file uses `aiosqlite.connect` as a context manager).

## 5. Application: may and may not

- **May:** apply the blocks of sections 6 and 7; run the focused command, the preflight, the mutation campaign, `gen_ad_ledger.py` (then `--check`), `git diff --check`.
- **May not:** edit `config/system.yaml`, `config_models/`, `observable_state.py`, `thread_echo.py`, `counselor.py`, `bridge_alerts.py`, `episodic.py`, `types.py`, `dreaming.py`, `proactive.py`, `runtime.py`, `social_verification.py`, `tools/`, `ui/`, `src/probos/event_registry/`, any `docs/development/config-*` file, or any file not in section 4; arm the flag in any tracked config; read or write `%LOCALAPPDATA%\ProbOS\data`; run the broad gate except as section 10 says.
- **Hard stops (to the Architect):**
  - a SEARCH that does not match exactly once after normalising;
  - a focused test red outside the new file;
  - a red preflight check;
  - `BeliefShadowRecorder` with more than 6 methods;
  - C9 red for a reason outside the new keyword and the finalize line (for example a runtime boot with the Ward Room failing on `SystemConfig()` or on the mocked `EpisodicMemory`): report the line, do not loosen the assertion;
  - S2's C8 (`tests/test_ad1426_s2_episode_contradictions.py`) red after the `_finite` change;
  - a mutant marked killed below that survives.

## 6. Implementation

### Section 1: the recorder (`src/probos/cognitive/belief_shadow.py`)

**1a.** Module docstring. SEARCH:

```python
contradictions a dream finds: it writes the AD-871 ``contradicted_by`` link on the older episode
(``EpisodicMemory.link_contradiction``, a metadata key no recall score reads) and one row for each link it wrote.
S3 adds the AD-583f observable-state mismatch as its own ``record_*`` method.
```

REPLACE:

```python
contradictions a dream finds: it writes the AD-871 ``contradicted_by`` link on the older episode
(``EpisodicMemory.link_contradiction``, a metadata key no recall score reads) and one row for each link it wrote.
``record_observable_mismatch`` (S3) takes the AD-583f mismatches of one Ward Room echo trace: a row for each post
and state provider that found the post's claim false. No revision hook takes a Ward Room post, so its hook is ``none``.
```

**1b.** Imports. SEARCH:

```python
import asyncio
import logging
import math
```

REPLACE:

```python
import asyncio
import hashlib
import logging
import math
```

**1c.** SEARCH:

```python
    TRIGGER_AD403_CONTRADICTION,
    TRIGGER_AD554_DIVERGENCE,
    BeliefShadowRow,
```

REPLACE:

```python
    TRIGGER_AD403_CONTRADICTION,
    TRIGGER_AD554_DIVERGENCE,
    TRIGGER_AD583F_MISMATCH,
    BeliefShadowRow,
```

**1d.** SEARCH:

```python
    from probos.cognitive.episodic import EpisodicMemory
    from probos.config import BeliefRevisionConfig
```

REPLACE:

```python
    from probos.cognitive.episodic import EpisodicMemory
    from probos.cognitive.observable_state import VerificationResult
    from probos.config import BeliefRevisionConfig
```

**1e.** Constants. SEARCH:

```python
TARGET_EPISODE = "episode"
"""``target_kind`` of an episode id."""
```

REPLACE:

```python
TARGET_EPISODE = "episode"
"""``target_kind`` of an episode id."""

HOOK_NONE = "none"
"""The hook of an AD-583f row: no revision hook takes a Ward Room post (AD-444's take Records paths, AD-871's an
episode id, and a post's episode is stored after the echo trace, under a random id)."""

TARGET_WARD_ROOM_POST = "ward_room_post"
"""``target_kind`` of a Ward Room post id (a thread's first post has the thread's id)."""

# AD-1426 S3: the AD-583f keys this recorder has written, oldest first; past this many the oldest is forgotten.
_SEEN_MISMATCH_CAP = 4096
```

**1f.** `_finite` (S2 item 2). SEARCH:

```python
def _finite(value: Any) -> float | None:
    """``value`` as a float when it is a finite number; None for a NaN, an infinity, an integer too large for a
    float, or a value ``float()`` refuses."""
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None
```

REPLACE:

```python
def _finite(value: Any) -> float | None:
    """``value`` as a float when it is a finite ``int`` or ``float``; None for anything else: a ``bool``, a string
    or bytes (numeric or not), None, a NaN, an infinity or an integer too large for a float (AD-1426 S3)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None
```

**1g.** `__init__`. SEARCH:

```python
        self._store = store
        self._records = records_store
        self._wall_fn = wall_fn
```

REPLACE:

```python
        self._store = store
        self._records = records_store
        self._wall_fn = wall_fn
        self._seen_mismatches: dict[tuple[str, str, str], None] = {}  # AD-1426 S3: written keys, oldest first
        self._mismatch_lock = asyncio.Lock()  # AD-1426 S3: held from the key check until the keys are kept
```

**1h.** The S2 docstring (S2 item 1). SEARCH:

```python
        written for each call that returned True, all in one ``append``. Returns the rows written. Raises no
        ``Exception``: a failure is logged as a warning and gives 0. After every ``_LINKS_PER_YIELD``-th link the
        loop awaits ``asyncio.sleep(0)``: between two links, never inside one. A link written before a failure,
```

REPLACE:

```python
        written for each call that returned True, all in one ``append``. Returns the rows written. Raises no
        ``Exception``: an exception that reaches it is logged as a warning and gives 0. A link that returns False
        gives no row for that pair; ``EpisodicMemory`` returns False, logging only at DEBUG, also when its
        collection read or write raises (``get_by_ids``, ``update_episode_metadata``). After every
        ``_LINKS_PER_YIELD``-th link the loop awaits ``asyncio.sleep(0)``: between two links, never inside one. A
        link written before a failure,
```

**1i.** The new method, after `_episode_row`. SEARCH:

```python
            detail={"keys": [list(key) for key in keys], "similarity": _finite(first.similarity)},
        )


async def build_belief_shadow(
```

REPLACE:

```python
            detail={"keys": [list(key) for key in keys], "similarity": _finite(first.similarity)},
        )

    async def record_observable_mismatch(
        self,
        results: Sequence[VerificationResult],
        *,
        thread_id: str,
        claim_posts: Sequence[tuple[str, str, str]],
    ) -> int:
        """Record the AD-583f mismatches of one Ward Room echo trace (``ObservableStateVerifier.verify_claims``).

        ``claim_posts`` holds ``(post id, author agent id, claim)`` for each claim the trace verified; an entry is
        kept when its post id is a non-empty ``str`` and its claim a ``str`` (an author id that is not a ``str`` is
        stored as ""). A result is used when its ``verified`` is False, its ``provider_name`` a non-empty ``str``
        and its ``claim_text`` a ``str``; it gives one row for each kept entry whose claim equals that text, so a
        call writes at most one row per kept entry and provider name, however few results the verifier returned.
        A row's key is (post id, provider name, the first 16 hex digits of the claim's SHA-256); a key already used
        in this call, or written earlier by this recorder and still among its last ``_SEEN_MISMATCH_CAP`` keys,
        gives no row. All rows go in one ``append``; the call's keys are kept only when it wrote every row. A call
        holds ``_mismatch_lock`` from that check until its keys are kept, so a call that overlaps it waits for that
        ``append`` and then checks its keys. A call whose write fails, or that is cancelled at its ``append`` (the
        ``CancelledError`` propagates), keeps no key, so the next sighting gives the row again (a second row if the
        cancelled write had committed). The lock is an ``asyncio.Lock``, bound to the first event loop on which a
        call waits for it; a call that waits for it on another loop raises inside and gives the warning and 0.
        Returns the rows written. Raises no ``Exception``: an exception that reaches it is logged as a warning and
        gives 0. No claim text and no ground-truth summary is stored.
        """
        try:
            now = self._wall_fn()
            thread = thread_id if isinstance(thread_id, str) else ""
            holders: dict[str, list[tuple[str, str]]] = {}
            for post_id, author_id, claim in claim_posts:
                if isinstance(post_id, str) and post_id and isinstance(claim, str):
                    holders.setdefault(claim, []).append((post_id, author_id if isinstance(author_id, str) else ""))
            async with self._mismatch_lock:
                rows: list[BeliefShadowRow] = []
                keys: dict[tuple[str, str, str], None] = {}
                for result in results:
                    provider, claim = result.provider_name, result.claim_text
                    if result.verified is not False or not isinstance(provider, str) or not provider or not isinstance(claim, str):
                        continue
                    digest = hashlib.sha256(claim.encode("utf-8", "surrogatepass")).hexdigest()[:16]
                    for post_id, author_id in holders.get(claim, ()):
                        key = (post_id, provider, digest)
                        if key in keys or key in self._seen_mismatches:
                            continue
                        keys[key] = None
                        rows.append(BeliefShadowRow(
                            recorded_wall=now,
                            trigger_kind=TRIGGER_AD583F_MISMATCH,
                            hook=HOOK_NONE,
                            target_kind=TARGET_WARD_ROOM_POST,
                            target_id=post_id,
                            holder=author_id,
                            confidence_before=None,
                            confidence_would_be=None,
                            would_auto_supersede=None,
                            evidence_ids=(provider,),
                            detail={
                                "thread_id": thread, "claim_digest": digest,
                                "provider_confidence": _finite(result.confidence),
                            },
                        ))
                written = await self._store.append(rows)
                if rows and written == len(rows):
                    self._seen_mismatches.update(keys)
                    while len(self._seen_mismatches) > _SEEN_MISMATCH_CAP:
                        del self._seen_mismatches[next(iter(self._seen_mismatches))]
                return written
        except Exception:
            logger.warning(
                "AD-1426: the AD-583f mismatches of one echo trace were not recorded in the belief shadow ledger",
                exc_info=True,
            )
            return 0


async def build_belief_shadow(
```

### Section 2: the row's docstring (`src/probos/cognitive/belief_shadow_store.py`)

SEARCH:

```python
    ``holder`` is the agent whose belief the hook would change: the author's callsign for a Ship's Records path, the
    agent id for an episode. ``evidence_ids`` are record paths, episode ids or Ward Room post ids. ``detail`` holds
    names and numbers (a topic, a similarity), never content.
```

REPLACE:

```python
    ``holder`` is the agent whose belief the hook would change: the author's callsign for a Ship's Records path, the
    agent id for an episode, the author's agent id for a Ward Room post (AD-1426 S3). ``evidence_ids`` are record
    paths, episode ids or, for an AD-583f row, the name of the state provider that found the claim false.
    ``detail`` holds names, ids, digests and numbers (a topic, a similarity), never content.
```

### Section 3: the store declaration (`src/probos/cognitive/storage_declarations.py`)

SEARCH:

```python
            "A divergent notebook pair gives two rows each time AD-554 reports it; an AD-403 episode pair gives "
            "one row when a dream first links it."
```

REPLACE:

```python
            "A divergent notebook pair gives two rows each time AD-554 reports it; an AD-403 episode pair gives "
            "one row when a dream first links it; an AD-583f mismatch gives a row per post, provider and claim "
            "digest, and the docstring of BeliefShadowRecorder.record_observable_mismatch states when a repeat "
            "gives another (its memory of keys is bounded and starts empty at each boot)."
```

### Section 4: the helper (`src/probos/ward_room/_helpers.py`)

**4a.** Signature and docstring. SEARCH:

```python
    thread_id: str,
    channel_id: str,
    peer_matches: list[dict],
) -> None:
    """AD-583f/583g: Trace echo chain and verify claims on echo detection.

    Called after check_and_alert_cascade_risk() when peer_matches are found.
    Runs thread echo analysis and, if echo detected, runs observable state
    verification on the thread content.
    """
```

REPLACE:

```python
    thread_id: str,
    channel_id: str,
    peer_matches: list[dict],
    belief_shadow: Any = None,  # AD-1426 S3 (#2074): the runtime's BeliefShadowRecorder, or None
) -> None:
    """AD-583f/583g: Trace echo chain and verify claims on echo detection.

    Called after check_and_alert_cascade_risk() when peer_matches are found.
    Runs thread echo analysis and, if echo detected, runs observable state
    verification on the thread content.

    AD-1426 S3 (#2074): when ``belief_shadow`` is not None and a claim fails,
    its ``record_observable_mismatch`` is awaited after the mismatch event and
    Bridge alert; None (``belief_revision.enabled`` off) adds no call.
    """
```

**4b.** The claim posts. SEARCH:

```python
            claims = []
            agents_involved = set()
            for post in posts:
                if post.get("id") in echo_ids:
                    body = post.get("body", "")
                    if body:
                        claims.append(body[:500])
```

REPLACE:

```python
            claims = []
            claim_posts = []  # AD-1426 S3: (post id, author id, claim) of each claim, for the shadow ledger
            agents_involved = set()
            for post in posts:
                if post.get("id") in echo_ids:
                    body = post.get("body", "")
                    if body:
                        claims.append(body[:500])
                        claim_posts.append((post.get("id"), post.get("author_id", ""), body[:500]))
```

**4c.** The call. SEARCH:

```python
                        await _deliver_bridge_alerts(
                            mismatch_alerts, ward_room_router, "AD-583f",
                        )

    except Exception:
        logger.debug("AD-583f/g: Echo trace failed", exc_info=True)
```

REPLACE:

```python
                        await _deliver_bridge_alerts(
                            mismatch_alerts, ward_room_router, "AD-583f",
                        )
                    if belief_shadow is not None:
                        # AD-1426 S3 (#2074): after the event and the alert, which run as before;
                        # the recorder writes ledger rows only and raises no Exception.
                        await belief_shadow.record_observable_mismatch(
                            failed, thread_id=thread_id, claim_posts=claim_posts,
                        )

    except Exception:
        logger.debug("AD-583f/g: Echo trace failed", exc_info=True)
```

### Section 5: the two services and the Ward Room (`ward_room/threads.py`, `ward_room/messages.py`, `ward_room/service.py`)

**5a.** In `threads.py` and, separately, in `messages.py` (the block is identical in both; apply it once per file). SEARCH:

```python
        ward_room_router: Any = None,
    ) -> None:
        """AD-583f/583g: Late-bind echo detection and state verification services."""
        self._thread_echo_analyzer = thread_echo_analyzer
        self._observable_state_verifier = observable_state_verifier
        self._bridge_alerts = bridge_alerts
        self._ward_room_router = ward_room_router
```

REPLACE:

```python
        ward_room_router: Any = None,
        belief_shadow: Any = None,  # AD-1426 S3 (#2074): the runtime's BeliefShadowRecorder, or None
    ) -> None:
        """AD-583f/583g: Late-bind echo detection and state verification services."""
        self._thread_echo_analyzer = thread_echo_analyzer
        self._observable_state_verifier = observable_state_verifier
        self._bridge_alerts = bridge_alerts
        self._ward_room_router = ward_room_router
        self._belief_shadow = belief_shadow
```

**5b.** In `threads.py` and, separately, in `messages.py` (identical in both). SEARCH:

```python
            getattr(self, '_ward_room_router', None),
            thread_id=thread_id,
            channel_id=channel_id,
            peer_matches=peer_matches,
        )
```

REPLACE:

```python
            getattr(self, '_ward_room_router', None),
            thread_id=thread_id,
            channel_id=channel_id,
            peer_matches=peer_matches,
            belief_shadow=getattr(self, '_belief_shadow', None),  # AD-1426 S3: set with the echo services
        )
```

**5c.** `service.py`. SEARCH:

```python
        ward_room_router: Any = None,
    ) -> None:
        """AD-583f/583g: Delegate echo detection wiring to sub-services."""
        if self._threads:
            self._threads.set_echo_services(
                thread_echo_analyzer=thread_echo_analyzer,
                observable_state_verifier=observable_state_verifier,
                bridge_alerts=bridge_alerts,
                ward_room_router=ward_room_router,
            )
        if self._messages:
            self._messages.set_echo_services(
                thread_echo_analyzer=thread_echo_analyzer,
                observable_state_verifier=observable_state_verifier,
                bridge_alerts=bridge_alerts,
                ward_room_router=ward_room_router,
            )
```

REPLACE:

```python
        ward_room_router: Any = None,
        belief_shadow: Any = None,  # AD-1426 S3 (#2074): the runtime's BeliefShadowRecorder, or None
    ) -> None:
        """AD-583f/583g: Delegate echo detection wiring to sub-services."""
        if self._threads:
            self._threads.set_echo_services(
                thread_echo_analyzer=thread_echo_analyzer,
                observable_state_verifier=observable_state_verifier,
                bridge_alerts=bridge_alerts,
                ward_room_router=ward_room_router,
                belief_shadow=belief_shadow,
            )
        if self._messages:
            self._messages.set_echo_services(
                thread_echo_analyzer=thread_echo_analyzer,
                observable_state_verifier=observable_state_verifier,
                bridge_alerts=bridge_alerts,
                ward_room_router=ward_room_router,
                belief_shadow=belief_shadow,
            )
```

### Section 6: startup (`src/probos/startup/finalize.py`)

SEARCH:

```python
                bridge_alerts=getattr(runtime, 'bridge_alerts', None),
                ward_room_router=ward_room_router,
            )

        # Store verifier on runtime for behavioral metrics access
```

REPLACE:

```python
                bridge_alerts=getattr(runtime, 'bridge_alerts', None),
                ward_room_router=ward_room_router,
                # AD-1426 S3 (#2074): the recorder ProbOSRuntime.start built, or None while belief_revision is off;
                # read with a default, as for the proactive loop's set_belief_shadow above.
                belief_shadow=getattr(runtime, "belief_shadow", None),
            )

        # Store verifier on runtime for behavioral metrics access
```

### Section 7: trackers (P-T1, P-T2)

**P-T1** (`PROGRESS.md`, after line 1 and its blank line). SEARCH:

```markdown
# ProbOS Progress

```

REPLACE (substitute `YYYY-MM-DD`):

```markdown
# ProbOS Progress

**AD-1426 S3 (YYYY-MM-DD), #2074 -- armed, a Ward Room post whose claim an AD-583f state provider finds false is written to the belief shadow ledger; S4 remains.**
- **Change.** New `BeliefShadowRecorder.record_observable_mismatch` writes a row for each post of a Ward Room echo trace and each state provider that found the post's claim false: trigger `ad583f_observable_mismatch`, hook `none` (no revision hook takes a Ward Room post), target the post, holder its author's agent id, evidence the provider's name, and in `detail` the thread id, a digest of the claim and the provider's confidence; no claim text. `check_and_trace_echo` awaits it after the mismatch event and the Bridge alert; `finalize_startup` hands the runtime's recorder to both Ward Room services with the echo services. The recorder's `_finite` now keeps only a finite `int` or `float`, and the docstring of `record_episode_contradictions` names the storage failures `EpisodicMemory` logs only at DEBUG. Conditions, including what a repeated mismatch gives: the contract's section 3 and the method's docstring. Contract `prompts/ad-1426-s3-observable-mismatch-shadow.md`.
- **The Captain sees.** While `belief_revision.enabled` is off (the default), no new call and no file (contract section 3, Off). Armed, after a Ward Room echo thread whose claims a provider finds false (the Bridge alert "Agent Claims Contradict Observable State"), the ledger holds an `ad583f_observable_mismatch` row per post, provider and claim (contract section 3 for repeats and overlapping traces).
- **Remaining on #2074.** S4 (the corroboration tool). Applying any weight is a separate, flagged step after a trial.
- Tests `tests/test_ad1426_s3_observable_mismatch.py` (13 functions, 29 cases, new).

```

**P-T2** (`DECISIONS.md`, at the head of Era V). SEARCH:

```markdown
## Era V — Civilization (Phases 31-36)

```

REPLACE (substitute `YYYY-MM-DD`):

```markdown
## Era V — Civilization (Phases 31-36)

### AD-1426 S3 -- an AD-583f mismatch is recorded against the Ward Room post, with hook none (YYYY-MM-DD, #2074)
- **The rule.** Armed, each post of a Ward Room echo trace whose claim a state provider finds false gets a ledger row per such provider: hook `none`, target the post, evidence the provider. Conditions, including repeats and overlapping traces: the contract's section 3 and the docstring of `BeliefShadowRecorder.record_observable_mismatch`.
- **Why.** S1 left one design point to this slice: the hook is `episode.mark_contradicted` if the post's episode id can be derived where the mismatch is seen. It cannot: both Ward Room services run the echo trace before they store the post's episode, and an episode's id is a random UUID (contract section 0). The trace runs again for each later post with peer matches, over the same first posts, so the row is keyed by post, provider and claim digest, and the trial counts mismatches rather than traces.
- **Rejected.** Finding an earlier post's episode by its `source_origin_id` anchor (a new vector-store read per post, and the traced post has no episode yet); a ledger read to skip repeats (a full scan; the table has no index on the target); one row per sighting; reserving keys before the write instead of a lock (an overlapping sighting is lost when the first write fails); a separate setter on each service (the recorder is bound with the echo services, which is when a mismatch can be found).

```

## 7. Tests (new file, full text)

`tests/test_ad1426_s3_observable_mismatch.py`:

```python
"""AD-1426 S3 (#2074): an AD-583f observable-state mismatch is written to the belief shadow ledger, a row per post.

Where a step crosses a store or a service, the real one is used: the Ward Room schema in an in-memory aiosqlite
database read by a real ``ThreadManager``, a real ``ThreadEchoAnalyzer``, ``ObservableStateVerifier`` and
``TrustStateProvider`` over a real ``TrustNetwork``, and a real ``BeliefShadowStore`` under tmp_path.
"""

from __future__ import annotations

import ast
import asyncio
import hashlib
import logging
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import aiosqlite
import pytest

import probos.cognitive.belief_shadow as belief_shadow_module
from probos.bridge_alerts import BridgeAlertService
from probos.cognitive.belief_shadow import BeliefShadowRecorder, build_belief_shadow
from probos.cognitive.belief_shadow_store import BELIEF_SHADOW_DB, BeliefShadowStore
from probos.cognitive.contradiction_detector import Contradiction
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.observable_state import ObservableStateVerifier, TrustStateProvider, VerificationResult
from probos.config import BeliefRevisionConfig, SystemConfig, WardRoomConfig
from probos.consensus.trust import TrustNetwork
from probos.runtime import ProbOSRuntime
from probos.storage.sqlite_factory import default_factory
from probos.ward_room._helpers import check_and_trace_echo
from probos.ward_room.messages import MessageStore
from probos.ward_room.models import _SCHEMA
from probos.ward_room.thread_echo import ThreadEchoAnalyzer
from probos.ward_room.threads import ThreadManager

_COGNITIVE = Path(__file__).absolute().parents[1] / "src" / "probos" / "cognitive"
_A, _B, _C = "agent-a", "agent-b", "agent-c"
_SOURCE = "crew trust is declining across the whole ship"
_NOW = 1_000.0
_PEERS = [{"author_id": _B}]
_WRITERS = frozenset({"record_outcome", "record_outcome_once", "confirm_entry", "contradict_entry", "confirm", "contradict", "update_episode_metadata"})


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()[:16]


def _reply(i: int) -> str:
    return f"agreed {_SOURCE} {i}"


class _Events:
    """The Ward Room's emitter: keeps each (event type, payload)."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    def __call__(self, event_type: Any, data: dict) -> None:
        self.calls.append((getattr(event_type, "value", event_type), data))


class _Counting:
    """A ConnectionFactory over the real one that counts its connections and can refuse them."""

    def __init__(self) -> None:
        self.connects = 0
        self.refuse = False

    async def connect(self, db_path: str) -> Any:
        self.connects += 1
        if self.refuse:
            raise OSError("AD-1426 S3 test: the disk is gone")
        return await default_factory.connect(db_path)


class _Held(_Counting):
    """A counting factory whose next connection, once ``hold`` is set, waits until ``release`` is set."""

    def __init__(self) -> None:
        super().__init__()
        self.hold = False
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def connect(self, db_path: str) -> Any:
        if self.hold:
            self.hold = False
            self.entered.set()
            await self.release.wait()
        return await super().connect(db_path)


class _Linked:
    """Stands in for ``EpisodicMemory.link_contradiction``: every link is new."""

    async def link_contradiction(self, older_id: str, newer_id: str) -> bool:
        return True


async def _recorder(root: Path, factory: Any = None) -> tuple[BeliefShadowRecorder, BeliefShadowStore]:
    store = BeliefShadowStore(db_path=str(root / BELIEF_SHADOW_DB), retention_days=90, connection_factory=factory, wall_fn=lambda: _NOW)
    assert await store.start() is True
    return BeliefShadowRecorder(store=store, records_store=None, wall_fn=lambda: _NOW), store


def _trust() -> TrustNetwork:
    trust = TrustNetwork(prior_alpha=2.0, prior_beta=2.0, decay_rate=0.999)
    for agent in (_A, _B, _C):
        trust.create_with_prior(agent, 3.0, 2.0)  # 0.6 each: no score below 0.3, so "declining" is false
    return trust


def _result(claim: Any, verified: Any, *, provider: Any = "trust", confidence: Any = 0.7) -> VerificationResult:
    return VerificationResult(provider_name=provider, claim_text=claim, verified=verified, ground_truth_summary="SECRET-SUMMARY", confidence=confidence)


async def _thread(db: aiosqlite.Connection, authors: int = 3, same: bool = False) -> None:
    """Thread t-1 by agent-a, then one reply p-i by agent-i for each further author, each repeating its claim
    (with ``same``, each reply's text equals the thread's)."""
    await db.executescript(_SCHEMA)
    await db.execute(
        "INSERT INTO channels (id, name, channel_type, created_by, created_at) VALUES (?, ?, ?, ?, ?)",
        ("ch-1", "operations", "department", "system", 1.0),
    )
    await db.execute(
        "INSERT INTO threads (id, channel_id, author_id, title, body, created_at, last_activity, author_callsign) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        ("t-1", "ch-1", _A, "Trust", _SOURCE, 10.0, 10.0, "Alpha"),
    )
    for i in range(1, authors):
        await db.execute(
            "INSERT INTO posts (id, thread_id, author_id, body, created_at, author_callsign) VALUES (?, ?, ?, ?, ?, ?)",
            (f"p-{i}", "t-1", f"agent-{i}", _SOURCE if same else _reply(i), 10.0 + i, f"Crew{i}"),
        )
    await db.commit()


def _bind(service: Any, db: aiosqlite.Connection, trust: TrustNetwork, recorder: Any) -> None:
    service.set_echo_services(
        thread_echo_analyzer=ThreadEchoAnalyzer(ThreadManager(db=db, emit_fn=_Events())),
        observable_state_verifier=ObservableStateVerifier([TrustStateProvider(trust)]),
        belief_shadow=recorder,
    )


# --- the seam: service -> helper -> analyzer -> verifier -> provider -> recorder -> ledger ---------------------------


@pytest.mark.parametrize("service_cls", [ThreadManager, MessageStore])
async def test_an_echo_mismatch_writes_one_row_per_post_and_moves_no_trust(tmp_path: Path, service_cls: type) -> None:  # C1
    recorder, store = await _recorder(tmp_path)
    trust = _trust()
    raw_before, events_before = trust.raw_scores(), len(trust.get_recent_events())
    events = _Events()
    async with aiosqlite.connect(":memory:") as db:
        await _thread(db)
        service = service_cls(db=db, emit_fn=events)
        _bind(service, db, trust, recorder)
        await service._check_echo_trace(_PEERS, "t-1", "ch-1")
    rows = await store.read()
    assert [(r.trigger_kind, r.hook, r.target_kind, r.target_id, r.holder, r.evidence_ids) for r in rows] == [
        ("ad583f_observable_mismatch", "none", "ward_room_post", "t-1", _A, ("trust",)),
        ("ad583f_observable_mismatch", "none", "ward_room_post", "p-1", "agent-1", ("trust",)),
        ("ad583f_observable_mismatch", "none", "ward_room_post", "p-2", "agent-2", ("trust",)),
    ]
    assert [r.detail for r in rows] == [
        {"thread_id": "t-1", "claim_digest": _digest(claim), "provider_confidence": 0.7} for claim in (_SOURCE, _reply(1), _reply(2))
    ]
    assert all((r.confidence_before, r.confidence_would_be, r.would_auto_supersede, r.recorded_wall) == (None, None, None, _NOW) for r in rows)
    assert [name for name, _ in events.calls] == ["ward_room_echo_detected", "observable_state_mismatch"]
    assert trust.raw_scores() == raw_before  # Watchman rule 5: nobody gains or loses trust for the mismatch
    assert len(trust.get_recent_events()) == events_before


@pytest.mark.parametrize(
    ("authors", "same", "failed", "expected"),
    [(3, False, 3, 3), (12, False, 10, 10), (12, True, 10, 12), (48, True, 10, 48)],
)
async def test_the_same_mismatch_seen_again_adds_no_row_and_no_ledger_connection(tmp_path: Path, authors: int, same: bool, failed: int, expected: int) -> None:  # C2
    counting = _Counting()
    recorder, store = await _recorder(tmp_path, counting)
    counting.connects = 0
    events = _Events()
    async with aiosqlite.connect(":memory:") as db:
        await _thread(db, authors, same)
        threads = ThreadManager(db=db, emit_fn=events)
        _bind(threads, db, _trust(), recorder)
        await threads._check_echo_trace(_PEERS, "t-1", "ch-1")
        assert counting.connects == 1  # the first sighting: one append
        for _ in range(4):
            await threads._check_echo_trace(_PEERS, "t-1", "ch-1")
        assert counting.connects == 1  # four repeats: every key is written, so no row and no connection
    mismatches = [data for name, data in events.calls if name == "observable_state_mismatch"]
    assert len(mismatches) == 5  # the event path runs each time
    assert {data["claims_failed"] for data in mismatches} == {failed}  # the verifier checks at most 10 claims (max_claims)
    assert len(await store.read()) == expected  # one row per kept claim post: the cap bounds the results, not the rows


async def test_off_the_same_trace_emits_the_same_events_and_alerts_and_creates_no_file(tmp_path: Path) -> None:  # C3
    off = await build_belief_shadow(BeliefRevisionConfig(), data_dir=tmp_path / "off", records_store=None)
    assert off is None
    armed, store = await _recorder(tmp_path)
    seen = []
    for recorder in (off, armed):
        events, router = _Events(), SimpleNamespace(deliver_bridge_alert=AsyncMock())
        async with aiosqlite.connect(":memory:") as db:
            await _thread(db)
            await check_and_trace_echo(
                ThreadEchoAnalyzer(ThreadManager(db=db, emit_fn=_Events())),
                ObservableStateVerifier([TrustStateProvider(_trust())]),
                events,
                BridgeAlertService(clock=lambda: 1000.0),
                router,
                thread_id="t-1",
                channel_id="ch-1",
                peer_matches=_PEERS,
                belief_shadow=recorder,
            )
        seen.append((events.calls, [call.args[0].alert_type for call in router.deliver_bridge_alert.await_args_list]))
    assert seen[0] == seen[1]  # the same events, payloads and alerts, in the same order
    assert seen[0][1] == ["ward_room_echo_detected", "observable_state_mismatch"]
    assert not (tmp_path / "off").exists()
    assert len(await store.read()) == 3


# --- the recorder -------------------------------------------------------------------------------------------------


async def test_only_a_false_verdict_on_a_kept_post_gives_a_row(tmp_path: Path) -> None:  # C4
    recorder, store = await _recorder(tmp_path)
    posts = [("p-1", _A, "claim one"), ("p-2", _B, "claim one"), ("", _A, "claim one"), (7, _A, "claim one"), ("p-3", _C, "claim three"), ("p-4", 42, "claim four")]
    results = [
        _result("claim one", False),  # two kept posts hold it: two rows
        _result("claim one", False),  # the same result again in one trace: no further row
        _result("claim three", None),  # undecided
        _result("claim three", True),  # confirmed
        _result("claim three", False, provider=""),  # no provider name
        _result("claim three", False, provider=None),
        _result(["claim three"], False),  # a claim that is not a str
        _result("claim four", False),  # an author id that is not a str: holder ""
        _result("claim nowhere", False),  # no post holds it
    ]
    assert await recorder.record_observable_mismatch(results, thread_id="t-1", claim_posts=posts) == 3
    assert [(r.target_id, r.holder) for r in await store.read()] == [("p-1", _A), ("p-2", _B), ("p-4", "")]
    assert await recorder.record_observable_mismatch([], thread_id="t-1", claim_posts=posts) == 0
    assert await recorder.record_observable_mismatch([_result("claim three", False)], thread_id="t-1", claim_posts=[]) == 0


@pytest.mark.parametrize(
    ("confidence", "stored"),
    [(float("nan"), None), (float("inf"), None), (-float("inf"), None), (10**400, None), ("0.875", None), (b"0.875", None), (True, None), (None, None), (0.875, 0.875), (1, 1.0)],
)
async def test_a_confidence_that_is_not_a_finite_int_or_float_is_stored_as_null(tmp_path: Path, confidence: Any, stored: float | None) -> None:  # C5
    recorder, store = await _recorder(tmp_path)
    long_claim = "trust declining " * 62_500  # 1,000,000 characters
    long_post = "p-" + "x" * 100_000
    found = [_result(long_claim, False, confidence=confidence)]
    assert await recorder.record_observable_mismatch(found, thread_id=None, claim_posts=[(long_post, _A, long_claim)]) == 1  # type: ignore[arg-type]
    [row] = await store.read()
    assert row.detail == {"thread_id": "", "claim_digest": _digest(long_claim), "provider_confidence": stored}
    assert row.target_id == long_post  # a long post id is stored whole
    stored_bytes = b"".join(path.read_bytes() for path in tmp_path.iterdir() if path.is_file())
    assert b"trust declining" not in stored_bytes  # the claim is hashed, never stored
    assert b"SECRET-SUMMARY" not in stored_bytes


@pytest.mark.parametrize("similarity", ["0.875", b"0.875", True])
async def test_a_numeric_string_or_bool_similarity_of_an_episode_pair_is_stored_as_null(tmp_path: Path, similarity: Any) -> None:  # C6
    recorder, store = await _recorder(tmp_path)
    found = [Contradiction("ep-1", "ep-2", "read_file", _A, "success", "failure", similarity, description="d")]
    assert await recorder.record_episode_contradictions(found, episodic_memory=_Linked()) == 1  # type: ignore[arg-type]
    [row] = await store.read()
    assert row.detail["similarity"] is None


async def test_a_failed_write_keeps_no_key_and_an_exception_gives_zero(tmp_path: Path, caplog: Any) -> None:  # C7
    counting = _Counting()
    recorder, store = await _recorder(tmp_path, counting)
    posts = [("p-1", _A, "claim one")]
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.belief_shadow"):
        counting.refuse = True
        assert await recorder.record_observable_mismatch([_result("claim one", False)], thread_id="t-1", claim_posts=posts) == 0
        counting.refuse = False
        assert await recorder.record_observable_mismatch([_result("claim one", False)], thread_id="t-1", claim_posts=posts) == 1
        assert await recorder.record_observable_mismatch([object()], thread_id="t-1", claim_posts=posts) == 0  # type: ignore[list-item]
        assert await recorder.record_observable_mismatch([_result("claim two", False)], thread_id="t-1", claim_posts=[("p-2", _A)]) == 0  # type: ignore[list-item]
    assert [r.target_id for r in await store.read()] == ["p-1"]  # the refused sighting was written at the next one
    assert caplog.text.count("the AD-583f mismatches of one echo trace were not recorded") == 2


async def test_the_recorder_keeps_at_most_the_cap_of_keys_and_forgets_the_oldest(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # C8
    monkeypatch.setattr(belief_shadow_module, "_SEEN_MISMATCH_CAP", 2)
    recorder, store = await _recorder(tmp_path)
    for post in ("p-1", "p-2", "p-3", "p-1"):
        assert await recorder.record_observable_mismatch([_result("c", False)], thread_id="t-1", claim_posts=[(post, _A, "c")]) == 1
    assert await recorder.record_observable_mismatch([_result("c", False)], thread_id="t-1", claim_posts=[("p-3", _A, "c")]) == 0
    assert [r.target_id for r in await store.read()] == ["p-1", "p-2", "p-3", "p-1"]


async def test_an_overlapping_trace_waits_for_the_write_in_flight_and_adds_no_row(tmp_path: Path) -> None:  # C12
    held = _Held()
    recorder, store = await _recorder(tmp_path, held)
    held.connects = 0
    found = [_result(claim, False) for claim in (_SOURCE, _reply(1), _reply(2))]
    posts = [("t-1", _A, _SOURCE), ("p-1", "agent-1", _reply(1)), ("p-2", "agent-2", _reply(2))]
    async with aiosqlite.connect(":memory:") as db:
        await _thread(db)
        messages = MessageStore(db=db, emit_fn=_Events())
        _bind(messages, db, _trust(), recorder)
        held.hold = True
        first = asyncio.create_task(messages._check_echo_trace(_PEERS, "t-1", "ch-1"))
        await asyncio.wait_for(held.entered.wait(), 5)  # a guard against a hang only: the first trace's append is held
        second = asyncio.create_task(recorder.record_observable_mismatch(found, thread_id="t-1", claim_posts=posts))
        await asyncio.sleep(0)  # the second call runs to its first suspension while the first write is held
        held.release.set()
        await first
        assert await second == 0  # it waited for the write in flight, then found every key written
        assert held.connects == 1  # one append in all: the second call opened no ledger connection
    assert [r.target_id for r in await store.read()] == ["t-1", "p-1", "p-2"]


async def test_a_call_cancelled_at_its_write_keeps_no_key_and_the_next_call_writes(tmp_path: Path) -> None:  # C13
    held = _Held()
    recorder, store = await _recorder(tmp_path, held)
    found, posts = [_result("claim one", False)], [("p-1", _A, "claim one")]
    held.hold = True
    first = asyncio.create_task(recorder.record_observable_mismatch(found, thread_id="t-1", claim_posts=posts))
    await asyncio.wait_for(held.entered.wait(), 5)  # a guard against a hang only
    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await first  # a cancellation propagates
    assert await asyncio.wait_for(recorder.record_observable_mismatch(found, thread_id="t-1", claim_posts=posts), 5) == 1
    assert [r.target_id for r in await store.read()] == ["p-1"]


# --- wiring: the real boot binds the runtime's recorder with the echo services --------------------------------------


@pytest.mark.parametrize("armed", [True, False])
async def test_a_boot_with_the_ward_room_binds_the_runtime_recorder_into_both_services(tmp_path: Path, armed: bool) -> None:  # C9
    memory = MagicMock(spec=EpisodicMemory)
    memory.start = AsyncMock()
    memory.stop = AsyncMock()
    memory.recall = AsyncMock(return_value=[])
    memory.store = AsyncMock()
    memory.get_stats = AsyncMock(return_value={})
    config = SystemConfig(belief_revision=BeliefRevisionConfig(enabled=armed), ward_room=WardRoomConfig(enabled=True))
    rt = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient(), episodic_memory=memory)
    await rt.start()
    try:
        assert isinstance(rt.belief_shadow, BeliefShadowRecorder) is armed
        assert rt.ward_room._threads._thread_echo_analyzer is not None  # premise: finalize_startup bound the echo services
        assert rt.ward_room._threads._belief_shadow is rt.belief_shadow
        assert rt.ward_room._messages._belief_shadow is rt.belief_shadow
        assert (tmp_path / "data" / BELIEF_SHADOW_DB).exists() is armed
    finally:
        await rt.stop()


async def test_a_post_before_the_bind_runs_no_trace_and_records_nothing(tmp_path: Path) -> None:  # C10
    recorder, store = await _recorder(tmp_path)  # built, as ProbOSRuntime.start builds it, and not yet bound
    events = _Events()
    async with aiosqlite.connect(":memory:") as db:
        await _thread(db)
        await ThreadManager(db=db, emit_fn=events)._check_echo_trace(_PEERS, "t-1", "ch-1")
    assert events.calls == []
    assert await store.read() == []


# --- static: the recorder writes no trust or confidence, and the trust provider only reads ------------------------


def test_the_recorder_and_the_trust_provider_call_no_trust_or_confidence_writer() -> None:  # C11
    tree = ast.parse((_COGNITIVE / "belief_shadow.py").read_text(encoding="utf-8"))
    [method] = [n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef) and n.name == "record_observable_mismatch"]
    called = {n.func.attr for n in ast.walk(method) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
    assert "append" in called
    assert not called & _WRITERS, called & _WRITERS
    tree = ast.parse((_COGNITIVE / "observable_state.py").read_text(encoding="utf-8"))
    [provider] = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == "TrustStateProvider"]
    on_trust = {
        n.func.attr for n in ast.walk(provider)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Attribute) and n.func.value.attr == "_trust"
    }
    assert on_trust == {"all_scores"}  # the provider reads trust and writes none
```

C11 reads two named files by path; it counts no modules, so a new module cannot change it (rule i).

## 8. Checks and mutation table

**Focused command** (after applying, and on the frozen candidate as the consolidated focused check):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1426_s3_observable_mismatch.py tests/test_ad1426_s2_episode_contradictions.py tests/test_ad1426_s1_belief_shadow.py tests/test_bf920_cross_agent_verification.py tests/test_ad583f_observable_state.py tests/test_ad583g_source_tracing.py tests/test_bf925_silent_guards.py tests/test_ward_room_identity_keys.py tests/test_bf921_counselor_event_delivery.py tests/test_bf922_output_grounding.py tests/test_bf934_s2_secondary_gates.py tests/test_bf164_stale_unread_dm.py tests/test_ad615_wardroom_db_hardening.py tests/test_ad1287_slot_qualification.py tests/test_ad1346_admission_store_writes.py tests/test_ad1346_admission_store_census.py tests/test_ad1346_admission_service.py tests/test_ad1256_store_registry.py tests/test_layer_boundaries.py tests/test_ad1184_ad_ledger.py -q -n 0 -p no:randomly
```

**How the set is built** (section 17): the new file, S1's and S2's (the recorder module changed, `_finite` changed); the only test that calls `check_and_trace_echo` and `set_echo_services` (`test_bf920_cross_agent_verification.py`, A3); the AD-583f and AD-583g unit tests; every test that names one of the edited `ward_room` or `cognitive` files as text (A4); the store census and registry (the declaration's note changed); the layer and ledger gates. `finalize.py` is named by 78 test files; none names `set_echo_services`, `583f` or `belief_shadow` (A3), so none is in the set; the broad gate is the complete check for them.

**Preflight:** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label ad-1426-s3`. Of the nine checks, this slice can change: **compile** (eight source files); **architecture fitness** (no new class, no new method on `ThreadManager`, `MessageStore` or `WardRoomService`, whose rows carry no magnitudes, `architecture-baseline.yaml:5-6`, `:1001-1027`; `BeliefShadowRecorder` goes to 6 methods, under `SRP_MAX_DIRECT_METHODS` = 15, `scripts/check_architecture_principles.py:188`; no `create_task`, no `aiosqlite.connect` in `src`); **store registry** (the declaration's retention note; no new store); **AD ledger** (after P-T1 and P-T2, regenerated). It cannot change: import origin, config reference, config profiles, config facade (no file under `config_models/`, no `config.py`, no profile), seam contracts (no seam file named in section 4).

**Collected cases:** new file 29 (13 functions; C1 2, C2 4, C5 10, C6 3, C9 2, the other eight 1 each); every other file unchanged.

**B1, red on base** (the new test file applied to the base source): 25 of the 27 non-boot cases red (AttributeError on `record_observable_mismatch`, TypeError on the `belief_shadow` keyword, or the `_finite` values); C10 green (it pins what the base already does before the bind) and C11 green only because it parses the source next to the test file; C9 red on a base tree (no `_belief_shadow` attribute). Against the Revision 1 recorder (mutant L1 restores its shape: no lock) C12 is red. Section 19.

**Mutation table.** This is the campaign of record (section 19). Each mutant replaces a single line in place (after normalising CRLF), restored afterwards. K1: `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1426_s3_observable_mismatch.py -q -n 0 -p no:randomly`; W rows run C9 alone (`-k boot`). Run the unmutated baseline first. An anchor not found is INERT.

| # | File | Anchor | Mutant | Property | Killed by |
|---|---|---|---|---|---|
| R1 | belief_shadow.py | `                    if result.verified is not False or not isinstance(provider, str) or not provider or not isinstance(claim, str):` | `                    if not isinstance(claim, str):` | only a False verdict with a provider name | C4 |
| R2 | belief_shadow.py | `                if isinstance(post_id, str) and post_id and isinstance(claim, str):` | `                if isinstance(claim, str):` | a post id that is not a non-empty str is skipped | C4 |
| R3 | belief_shadow.py | `                        if key in keys or key in self._seen_mismatches:` | `                        if key in keys:` | **a repeat gives no row** | C2, C8, C12 |
| R4 | belief_shadow.py | `                        if key in keys or key in self._seen_mismatches:` | `                        if key in self._seen_mismatches:` | one row per key in one call | C2 (one text), C4 |
| R5 | belief_shadow.py | `                if rows and written == len(rows):` | `                if rows:` | a failed write keeps no key | C7 |
| R6 | belief_shadow.py | `                    while len(self._seen_mismatches) > _SEEN_MISMATCH_CAP:` | `                    while False:` | the key memory is bounded | C8 |
| R7 | belief_shadow.py | `                            target_id=post_id,` | `                            target_id=thread,` | the post is the target | C1, C4 |
| R8 | belief_shadow.py | `                            holder=author_id,` | `                            holder=provider,` | the author is the holder | C1, C4 |
| R9 | belief_shadow.py | `                            evidence_ids=(provider,),` | `                            evidence_ids=(post_id,),` | the provider is the evidence | C1 |
| R10 | belief_shadow.py | `                            hook=HOOK_NONE,` | `                            hook=HOOK_MARK_CONTRADICTED,` | the hook named | C1 |
| R11 | belief_shadow.py | `                            trigger_kind=TRIGGER_AD583F_MISMATCH,` | `                            trigger_kind=TRIGGER_AD554_DIVERGENCE,` | the trigger named | C1 |
| R12 | belief_shadow.py | `                                "thread_id": thread, "claim_digest": digest,` | `                                "thread_id": thread, "claim_digest": claim,` | **no claim text is stored** | C1, C5 |
| R13 | belief_shadow.py | `            thread = thread_id if isinstance(thread_id, str) else ""` | `            thread = str(thread_id)` | a thread id that is not a str is stored as "" | C5 |
| R14 | belief_shadow.py | `            return 0` (4th occurrence: the new method's `except`) | `            raise` | the recorder raises no `Exception` | C7 |
| F1 | belief_shadow.py | `    if isinstance(value, bool) or not isinstance(value, (int, float)):` | `    if not isinstance(value, (int, float)):` | a bool is null | C5, C6 |
| F2 | belief_shadow.py | `    if isinstance(value, bool) or not isinstance(value, (int, float)):` | `    if isinstance(value, bool):` | a numeric string is null (S2 item 2) | C5, C6 |
| F3 | belief_shadow.py | `    return number if math.isfinite(number) else None` | `    return number` | NaN and infinity are null | C5 |
| L1 | belief_shadow.py | `            async with self._mismatch_lock:` | `            if True:` | **an overlapping trace writes no key twice** (Revision 1's shape) | C12 |
| H1 | _helpers.py | `                    if belief_shadow is not None:` | `                    if False:` | the trace records | C1, C2, C3 |
| H2 | _helpers.py | `                        claim_posts.append((post.get("id"), post.get("author_id", ""), body[:500]))` | `                        claim_posts.append((post.get("id"), post.get("author_callsign", ""), body[:500]))` | the holder is the agent id | C1 |
| H3 | _helpers.py | `                    if belief_shadow is not None:` | `                    if belief_shadow is not None and observable_state_verifier._providers[0]._trust.record_outcome("agent-a", False) >= 0:` | **A4: no trust moves** | C1 |
| T1 | threads.py | `        self._belief_shadow = belief_shadow` | `        self._belief_shadow = None` | the thread service keeps it | C1[ThreadManager], C2 |
| T2 | threads.py | `            belief_shadow=getattr(self, '_belief_shadow', None),  # AD-1426 S3: set with the echo services` | `            belief_shadow=None,` | the thread service passes it | C1[ThreadManager], C2 |
| M1 | messages.py | `        self._belief_shadow = belief_shadow` | `        self._belief_shadow = None` | the message store keeps it | C1[MessageStore] |
| M2 | messages.py | `            belief_shadow=getattr(self, '_belief_shadow', None),  # AD-1426 S3: set with the echo services` | `            belief_shadow=None,` | the message store passes it | C1[MessageStore] |
| W1 | service.py | `                belief_shadow=belief_shadow,` (1st occurrence) | `                belief_shadow=None,` | the Ward Room forwards to the thread service | C9[True] |
| W2 | service.py | `                belief_shadow=belief_shadow,` (2nd occurrence) | `                belief_shadow=None,` | the Ward Room forwards to the message store | C9[True] |
| W3 | finalize.py | `                belief_shadow=getattr(runtime, "belief_shadow", None),` | `                belief_shadow=None,` | startup binds the runtime's recorder | C9[True] |

Record each mutant as KILLED, SURVIVED, INERT or INVALID, with the killing case. A run that prints its failures and then stays alive (S2's D3, W2 and R13: aiosqlite threads after a runtime boot) is KILLED, not a timeout; bound each run to 60 s and classify it from the summary line.

**Operation counts and growth (rules f, g, j, k).** Asserted, not estimated: C2 counts ledger connections, failed results (the event's `claims_failed`) and rows at 3 and 12 authors (4x) with distinct texts (results 3 and 10, rows 3 and 10) and at 12 and 48 authors (4x) with one text (results 10 and 10, rows 12 and 48): 1 connection for the first sighting, 0 for each of four repeats. The rows grow with the kept claim posts, not with the results (section 3, Cost). The repeat count for one thread is one trace per later post or thread with peer matches (section 2, Repeats); C2 runs five. C12 counts one ledger connection for two overlapping traces. No history loop, no new SQL read; the measured times are in section 19.

## 9. Phases (the orchestrator; checkpoint after each)

1. **Preconditions.** `git rev-parse HEAD`; `git diff --stat HEAD` shows only this contract. Each SEARCH of sections 6 and 7 matches exactly once (5a and 5b once in each of `threads.py` and `messages.py`). A Glob for `tests/test_ad1426_s3*` returns nothing; a Grep for `record_observable_mismatch` in `src` returns nothing.
2. **Apply.** Checkpoints: `BeliefShadowRecorder` has 6 methods; `pytest --collect-only -q tests/test_ad1426_s3_observable_mismatch.py` lists 29.
3. **Focused command and preflight** (section 8).
4. **Mutation campaign** R1 to R14, F1 to F3, L1, H1 to H3, T1, T2, M1, M2, W1 to W3 (28 rows), or take section 19 as the campaign of record when every file of section 4 hashes as listed there. Restore every file and confirm with `git diff --stat` that the tree matches the end of step 2.
5. **Trackers.** Substitute `YYYY-MM-DD` in P-T1 and P-T2; run `gen_ad_ledger.py`, then `--check`, then `git diff --check`.
6. **Stage** the section 4 paths by name. Checkpoint: `git diff --cached --stat` lists exactly 13 files (9 code and test; 4 trackers), none with more than 200 deletions.

## 10. Gate (main session only)

1. Merge main into the branch first, then regenerate the ledger pair (`gen_ad_ledger.py`, then `--check`).
2. Run the focused command on the frozen candidate.
3. Run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label ad-1426-s3` and repair each cheap failure; then make both commits locally.
4. Read **Selected gate status** in `.github/agents/orchestrator.agent.md`. While it does not read `in effect from ...`, run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1426-s3 --receipt logs/gates/ad-1426-s3.receipt.json` without `--workers`.
5. Before the merge into main, `d:/ProbOS/.venv/Scripts/python.exe scripts/nightly_status.py --check-merge`. Exit 3 means the PR waits.

Any change after the gate invalidates it.

## 11. Review (`git diff --cached`)

Brief the Diff Reviewer with properties to verify:
- With `belief_shadow` None (the default of every new keyword, and what `finalize_startup` passes when `belief_revision.enabled` is off or the ledger did not start), `check_and_trace_echo` emits the same events with the same payloads and delivers the same alerts in the same order as at the base, and makes no new call; building `claim_posts` does no I/O.
- Armed, the recorder call comes after the event and the Bridge alert, inside `if failed:`; a step before it that raises ends the trace as before.
- `record_observable_mismatch` raises no `Exception`; it writes a row only for a result whose `verified` is False with a non-empty `str` provider name and a `str` claim, one per kept claim post holding that claim; it skips a key already used in the call or still in its key memory; it keeps keys only after an `append` that wrote every row; the key memory never exceeds `_SEEN_MISMATCH_CAP`.
- `record_observable_mismatch` holds `_mismatch_lock` over the whole interval from the key check to keeping the keys (not only the `append`), so two overlapping calls on one event loop write each key once (C12, L1); a cancellation at the `append` propagates, releases the lock and keeps no key (C13); the method count of `BeliefShadowRecorder` stays 6. The rows of a call are bounded by the kept claim posts times the providers, not by the verifier's cap (C2 with one text), and every sentence that states a bound or a repeat says so or points to section 3.
- The row's columns are those of section 1; no claim text and no ground-truth summary reach the ledger; a confidence that is not a finite `int` or `float` is null.
- `_finite`'s new rule leaves S2's AD-403 rows as they were for every value S2's C8 tests and for every value the detector produces (`contradiction_detector.py:91`).
- The S2 docstring change (1h) states only what `episodic.py:2468-2470` and `:2518-2524` do.
- Wiring: the recorder is built in `ProbOSRuntime.start` before the Ward Room and before `finalize_startup`, and bound with the echo services in the one `set_echo_services` call; both services receive it (`service.py` forwards to both).
- No new code calls a trust method or a confidence writer; `TrustStateProvider` only reads `all_scores()`.
- Every condition stated in a docstring, comment, the store declaration and the trackers is the check the code makes; the trackers and the PR point to section 3 rather than restating it.
- The consumers that must accept the change: `check_and_trace_echo`'s two callers and the BF-920 test (positional arguments, no new keyword); `WardRoomService.set_echo_services`'s one caller (`finalize.py:6515`); `BeliefShadowStore.read` and the trial's query; the store registry and the AD-1346 store censuses (no SQL in a new file); S4 through the unchanged recorder API.

## 12. PR body

> AD-1426 S3 (`Refs #2074`; S4 of #2074 follows). Armed (`belief_revision.enabled`, default false), each post of a Ward Room echo trace whose claim an AD-583f state provider finds false is written to the belief shadow ledger as an `ad583f_observable_mismatch` row per such provider: hook `none` (no revision hook takes a Ward Room post; the post's episode is stored after the trace under a random id), target the post, holder its author's agent id, evidence the provider's name, and in `detail` the thread id, a digest of the claim and the provider's confidence; no claim text. The recorder is handed to both Ward Room services with the echo services at startup, and the trace calls it after the mismatch event and the Bridge alert. What a repeated mismatch or two overlapping traces give, what bounds the rows of one trace, and every other condition, are in the contract's section 3 (`prompts/ad-1426-s3-observable-mismatch-shadow.md`) and the method's docstring. With the flag off the trace makes no new call. No confidence or trust value moves; a test runs a real echo trace with a real trust network and checks it. Two items from S2's review are taken up: the recorder's number rule keeps only a finite `int` or `float`, and the S2 method's docstring names the storage failures that are logged only at DEBUG. Tests: `tests/test_ad1426_s3_observable_mismatch.py` (13 functions, 29 cases). Review: <rounds and outcome>. Gate: `ad-1426-s3`, <full | selected, <n> targets | full fall-back: <reasons>>; receipt `logs/gates/ad-1426-s3.receipt.json`. **The flag stays off after the merge; arming it on the vessel starts the shadow trial, and that remains the Captain's decision.** Live check once armed and restarted: after a Bridge alert "Agent Claims Contradict Observable State", `SELECT hook, target_id, holder, evidence_ids, detail FROM belief_shadow_event WHERE trigger_kind = 'ad583f_observable_mismatch'` (read-only) shows a row per post, provider and claim (section 3 for repeats). Remaining on #2074: S4 (the corroboration tool).

## 13. What this does not change

- `observable_state.py` (the verifier and its providers), `thread_echo.py`, `bridge_alerts.py`, `counselor.py` and the `OBSERVABLE_STATE_MISMATCH` event and its payload.
- Trust, confidence, recall, episodes; S1's AD-554 path; S2's AD-403 path except `_finite`'s rule (section 3) and one docstring.
- The ledger's schema, file, retention and reset tier.
- The setting's description in `config_models/knowledge.py` (it names S1 and S2; its first sentence covers this slice's rows, and its "off" sentence holds for S3); a later slice may name S3 there with the config reference and facade regenerated.
- `config/system.yaml` and every profile: nothing arms the flag.
- No apply step (design point 4 of #2074).

## 14. Tracking

- `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2), the ledger pair (regenerated).
- `docs/development/roadmap.md`: no row (no BF).
- Epic #2073: its checklist line for #2074 is ticked only when S4 merges.

## 15. Acceptance criteria

- The 29 new cases pass and every focused file stays green.
- **A1 (S3's surface):** with the recorder None, the same trace emits the same events with the same payloads and delivers the same alerts (C3); off, no file (C3, C9[False]); before the bind no trace runs (C10).
- **A2 (AD-583f):** armed, each post whose claim is found false is recorded with trigger, hook, target, holder, evidence and time, through a real service, analyzer, verifier and provider (C1); a repeat adds no row and opens no ledger connection (C2); two overlapping traces write each key once and a cancelled write keeps no key (C12, C13; L1 killed); the rows follow the kept claim posts, not the verifier's cap (C2 with one text); the boot binds the recorder into both services (C9[True]).
- **A4 (AD-583f):** a real echo trace with a mismatch over a real `TrustNetwork` moves no raw score and adds no trust event (C1, H3 killed); the recorder calls no trust or confidence writer and `TrustStateProvider` only reads (C11).
- **S2 items:** a numeric string, numeric bytes or a bool is null for an episode pair and for a mismatch (C5, C6; F1, F2 killed); S2's C8 stays green; the S2 docstring states the DEBUG-only failures.
- The preflight is green.
- R1 to R14, F1 to F3, L1, H1 to H3, T1, T2, M1, M2, W1 to W3 KILLED.
- No file outside section 4 changed.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 16. Verified Against Codebase (2026-12-17, origin/main `19bab3ec`)

| Claim | Location |
|---|---|
| The helper and its mismatch branch | `_helpers.py:86-96` signature; `:103` early return; `:137-155` claims from echo posts, `body[:500]`; `:157-160` `verify_claims`, `failed = [r for r in results if r.verified is False]`; `:163-170` the event; `:171-180` the alert; `:182-183` `except Exception: logger.debug` |
| The two callers | `threads.py:217-231` and `messages.py:134-148` (`_check_echo_trace`, positional services from `getattr(self, '_...', None)`) |
| The late bind | `threads.py:183-194`, `messages.py:56-67`, `service.py:195-216` (`set_echo_services`); `finalize.py:6513-6520` (`if runtime.ward_room and (thread_echo or observable_verifier)`) |
| Startup order | `runtime.py:3150` `self.belief_shadow = await build_belief_shadow(`; `:3404-3430` `init_communication`, `self.ward_room = comm.ward_room`; `:3788` `fin = await finalize_startup(` |
| `getattr(runtime, "belief_shadow", None)` precedent | `finalize.py:4770-4772` |
| Post episode stored after the trace | `messages.py:326` then `:352`, `:387`; `threads.py:644` then `:662`, `:697`; `source_origin_id` at `messages.py:379`, `threads.py:689` |
| Episode id is random | `types.py:695` |
| Posts carry `id`, `author_id`, `author_callsign`, `body`; the thread's first entry has the thread's id | `threads.py:847-892` |
| Echo set = first post per author | `thread_echo.py:93-98`, `:113-121`; `source_post_id`, `propagation_chain` `:155-164` |
| `VerificationResult` fields; providers echo `claim_text`; `TrustStateProvider` reads `all_scores()`; `verified` False for "declining" with no score below 0.3, confidence 0.7 | `observable_state.py:20-28`; `:132-181`, `:209-256`; `:207`; `:241-249` |
| Claim cap (bounds the results: each claim times each provider) | `observable_state.py:76-81`; `finalize.py:6500`; `config/system.yaml:2051-2053` (`max_claims_per_thread: 10`) |
| What bounds the claim posts of one trace (Revision 2) | `threads.py:883-887` (`get_thread_posts_temporal` reads every post, no `LIMIT`); `thread_echo.py:93-121` (first post per author id, chain from `unique_authors[1:]`); oracle `_helpers.py:148-158` (`echo_ids` from `source_post_id` and the chain's `post_id`; `claim_posts` only for an id in it with a body) |
| `asyncio.Lock` held by a cognitive service; Python 3.12 (a lock binds a loop only when a call waits) | `concurrency_manager.py:69`, `drill_due_checker.py:157`, `elastic_team_store.py:440`; `pyproject.toml:9` (`requires-python = ">=3.12"`); measured, section 19 |
| The store's `append` awaits aiosqlite (connect, executemany, execute, commit) | `belief_shadow_store.py:198-223` |
| Vessel config: Ward Room on, echo and verification on, `belief_revision` absent (off) | `config/system.yaml:903-904`, `:2047-2053`; `config.py:3962` default |
| `WardRoomConfig.enabled` default False (C9 sets it) | `config_models/crew.py:313`; exported by `config.py:157` |
| Ledger: trigger admitted, row, `append` returns 0 for no rows without a connection, `read` | `belief_shadow_store.py:39`, `:48-50`, `:76-104`, `:203-204`, `:224-237` |
| Recorder today: 5 methods, `_finite`, S2 docstring | `belief_shadow.py:69-189`; `:59-66`; `:141-142` |
| S2 item 1 behaviour | `episodic.py:2463-2470` (`get_by_ids`), `:2504-2524` (`update_episode_metadata`) |
| S2 detector similarity is a float | `contradiction_detector.py:29`, `:91`, `:130-133` |
| S2's C8 cases | `tests/test_ad1426_s2_episode_contradictions.py:320-334` |
| Counselor consumer | `counselor.py:732`, `:1102-1103` |
| Bridge alert dedupe per thread (unchanged) | `bridge_alerts.py:853-876` |
| Trust test API | `consensus/trust.py:358` `create_with_prior`, `:372` `record_outcome`, `:1107` `raw_scores`; `get_recent_events` as used by S2's C10 (`tests/test_ad1426_s2_episode_contradictions.py:388`) |
| SRP thresholds; baseline rows have no magnitudes | `scripts/check_architecture_principles.py:187-188`; `architecture-baseline.yaml:5-6`, `:1001-1027` |
| Ledger status words | `scripts/gen_ad_ledger.py:126-132` |
| asyncio auto mode | `pyproject.toml:181` |
| Line endings `i/lf w/crlf` | `git ls-files --eol` on the eight source files, `PROGRESS.md`, `DECISIONS.md` |

## 17. Absence Verified (2026-12-17 at `19bab3ec`)

| Claim | Run | Found | Holds |
|---|---|---|---|
| A1: `record_observable_mismatch`, `HOOK_NONE`, `TARGET_WARD_ROOM_POST` do not exist yet | Grep `record_observable_mismatch\|HOOK_NONE\|TARGET_WARD_ROOM_POST` in `src`, `tests` | nothing | yes |
| A2: the ledger's only reader is `BeliefShadowStore.read`, used by tests | Grep `belief_shadow_event\|BeliefShadowStore\|TRIGGER_AD583F_MISMATCH` in the repo outside `prompts/` | `belief_shadow.py`, `belief_shadow_store.py`, `storage_declarations.py:344,352`, S1 and S2 tests, `PROGRESS.md:51` | yes: no production reader |
| A3: one test calls `check_and_trace_echo` or `set_echo_services`; no test names `583f`, `583g` or `belief_shadow` in `finalize.py` terms | Grep `check_and_trace_echo\|set_echo_services\|_check_echo_trace` in `tests` (count); Grep `583f\|583g\|echo_services\|_observable_state_verifier\|getattr\(runtime, "belief_shadow"` in `tests` | `test_bf920_cross_agent_verification.py` (4 lines: `:31`, `:240`, `:258`, `:278`); `test_ad583f_observable_state.py:1`, `test_ad583g_source_tracing.py:1`, `file_durations.json:448-449` | yes |
| A4: tests naming an edited `ward_room` or `cognitive` file as text | Grep `ward_room[/\\"', ]+(_helpers\|threads\|messages\|service)\.py\|"_helpers\.py"\|"threads\.py"\|"messages\.py"\|belief_shadow\.py\|belief_shadow_store\.py\|storage_declarations\.py` in `tests` | 16 files, all in the focused set (the two census data files are read by the census tests) | yes |
| A5: no other class defines `set_echo_services` | Grep `set_echo_services\|check_and_trace_echo\|_check_echo_trace` in `src/probos/ward_room` | `messages.py:56,121,134,138,139,326`; `service.py:195,204,211`; `threads.py:183,204,217,221,222,644`; `_helpers.py:86` | yes |
| A6: no other producer of `OBSERVABLE_STATE_MISMATCH` | Grep `OBSERVABLE_STATE_MISMATCH` in `src` | `event_persistence.py:317`, `event_registry/tool_use.py:19`, `_helpers.py:164`, `counselor.py:732,1102` | yes: one producer |
| A7: no script or tracked config names the echo call or the recorder | Grep `check_and_trace_echo\|set_echo_services\|belief_shadow` in `scripts/**`, `docs/development/*.yaml`, `*.json`, `config/**` | `config-profiles.yaml:722-725` (S1's evidence lines, untouched) | yes |
| A9 (Revision 2): nothing limits the claim posts of one trace other than the distinct author ids | Grep `LIMIT` in the oracle `ward_room/threads.py`; read `thread_echo.py:62-164` | `threads.py:46,66,103,262,377,435,463,486,823,1165,1187`, none in `get_thread_posts_temporal` (`:850-895`); the analyzer has no count limit (only `min_chain_length` and `similarity_threshold`, `:66-67`) | yes |
| A10 (Revision 2): `verify_claims` callers | Grep `verify_claims\(` in `src` | `_helpers.py:157`, `behavioral_metrics.py:558`, the definition `observable_state.py:63` | yes: one other caller, a metric |
| A8: `_finite` has one caller in `belief_shadow.py` before S3 | Grep `_finite` in `src` | `belief_shadow.py:59`, `:188` (others are different functions in other modules) | yes |

## 18. Prior Art and Blind Spots (date used: 2026-12-17)

- **Internal.** S1 and S2 (section 0). AD-583f/583g built the verifier and the echo trace; BF-920 made the mismatch alert reach the Bridge (`_helpers.py:171-180`). The Bridge alert's own per-thread dedupe key (`state_mismatch:{thread_id}`, `bridge_alerts.py:860`) is the in-repo precedent for not repeating one finding: adapted, at a finer grain (post, provider, claim), because the trial counts claims, not threads. `docs/research/crew-belief-consistency.md` (the issue's source, not on main; not read here).
- **External.** Alert deduplication in Prometheus Alertmanager identifies an alert by a hash over its labels, not its time, and a re-fire keeps the same fingerprint ([fingerprint thread](https://groups.google.com/g/prometheus-developers/c/24qpU9QfOL0), [group-key SHA-256, PR 2170](https://github.com/prometheus/alertmanager/pull/2170)): adopted in shape (a key from stable identifiers plus a content hash, time excluded). Truth maintenance (Doyle 1979, [IJCAI](https://ijcai.org/proceedings/1979/51); [overview](https://en.wikipedia.org/wiki/Reason_maintenance)) keeps a justification per belief and marks rather than deletes: consistent with the append-only ledger and with recording the evidence (the provider) per target; nothing to add for a shadow-only slice.
- **Reference projects** (`docs/research/reference-projects.md`, judged on 2026-12-17): no listed project addresses claim-versus-state verification or belief-revision shadowing; none examined; no row changes.
- **Blind spots, decided.**
  - *Restart repeats:* the key memory is per boot; after a restart the next sighting gives one more row. Accepted and stated (section 3); the digest lets the trial count distinct.
  - *An edited post:* a changed body gives a new digest, so a new row: intended (a new claim).
  - *Identical bodies in two posts:* a row for each post (per provider), since each author holds the claim (C4; C2 with one text at 12 and 48 authors).
  - *A provider that rewrites `claim_text`:* its result matches no claim post and gives no row; the two built-in providers return the claim as given (`observable_state.py:132-181`, `:209-256`). Considered, not handled.
  - *The verifier's cap* (10 claims): it bounds the results, not the rows. A post past the tenth claim is recorded when its text equals one of the first ten (C2 with one text: 12 and 48 rows from 10 results); a post past the tenth with a text of its own is not verified, so not recorded (C2 with distinct texts: 10 rows at 12 authors). Section 3, Cost. (Revision 2; Revision 1 said posts past the tenth are not recorded.)
  - *Overlapping traces* (Revision 2, review round 1's finding 1): two posts traced at once both checked a key before either wrote it, and wrote it twice. The recorder's lock (section 3) serialises check, write and remember; C12 holds the first write open and starts the second.
  - *Group chat and DMs:* `check_and_trace_echo` runs only from the two Ward Room services. The other caller of `verify_claims`, `behavioral_metrics.py:558`, counts verdicts for a metric and records no mismatch (Revision 2: Revision 1 said no other path verifies claims). Out of scope.
  - *Recording at the Counselor:* rejected (section 3).

## 19. Oracle (executed results, 2026-12-17)

**Tree.** `G:\tmp\arch-oracle-2074s3`, detached at origin/main `19bab3ec` and clean before the run (the orchestrator's statement; the bridge denied `git -C <oracle> status` and `rev-parse`, so this call did not re-check it). Interpreter `d:/ProbOS/.venv/Scripts/pytest.exe` with `-o pythonpath=G:/tmp/arch-oracle-2074s3/src -o addopts= -n 0 -q -p no:cacheprovider --rootdir G:/tmp/arch-oracle-2074s3`; a probe (`G:\tmp\arch-probe-2074s3\test_probe_origin.py`) printed `probos` imported from `G:\tmp\arch-oracle-2074s3\src\probos\__init__.py`.

**Application.** Each SEARCH of sections 6 was applied with an exact-match edit that refuses a SEARCH found zero or several times: all 20 applications (18 blocks; 5a and 5b once in each of `threads.py` and `messages.py`) matched exactly once. A probe (`test_probe_contract.py`) read this contract back: the new test file equals its fenced block (329 lines each in Revision 1, 389 in Revision 2, byte-equal after LF normalising), and each of the 18 REPLACE blocks is present in an oracle source file. Revision 2 was applied to the Revision 1 candidate in the oracle by the delta of the Revision 2 note (not from the base); the probe then confirmed the same block-to-file equality. Sections 7's tracker blocks were not applied (the oracle's trackers are the base's).

**Campaign of record.** Base tree `19bab3ec`. LF-normalised sha256 of the files the campaign ran against (the Builder's files must match these to skip a rerun; a differing file reruns the rows naming it). Revision 2 changed three of them (`belief_shadow.py`, `storage_declarations.py`, the test file); the Revision 1 values were `87f1dc01…5428`, `f12f90b5…ef21` and `3f20e713…05d7`:

| File | sha256 |
|---|---|
| `src/probos/cognitive/belief_shadow.py` | `733eda2408d25bd4b0b91e36e7a68acc295ac3791e822593afff3aeabf19ed4a` |
| `src/probos/cognitive/belief_shadow_store.py` | `4807d468b7a7011fcad3ab38da01c62f71b054e931652467d8320d6c08e2ca38` |
| `src/probos/cognitive/storage_declarations.py` | `01fe90dc9a6f44868e571db2e86f5da50fcc08be5469e771abd0f9e539e93382` |
| `src/probos/ward_room/_helpers.py` | `3aeb5aa0db7b7de1830d41cebbaa296ed4b0b6aa641925295978d3565c9797a0` |
| `src/probos/ward_room/threads.py` | `18c280ba6ed9063e9f3390e196ede6565159071efe2abbd9b21b98910dde142a` |
| `src/probos/ward_room/messages.py` | `5f96ae50fd3b20e1db4c756704545c402800ec09f35eefd383305b4f169870e1` |
| `src/probos/ward_room/service.py` | `56206d8eaea953f789b8379d91bad012fd168218feba35f224b8f0fb3a14d56b` |
| `src/probos/startup/finalize.py` | `02d5a0665790d3cf6ef368bb2b4807d749deef2f82008f0f405d60d2f5d94d09` |
| `tests/test_ad1426_s3_observable_mismatch.py` | `28dc48d8c4d84cfbc807d723e43dbbebfdc8ed570cbae49a1e89b882b23f433f` |

**Results** (Revision 2 rows, 2026-12-18, run unlocked at BelowNormal priority beside another lane's gate; Revision 1's rows are kept below them where Revision 2 did not re-run them).

| Run | Result |
|---|---|
| Application probe (`test_probe_contract.py`) | the test block equals the oracle's file (389 lines each, after LF normalising); all 18 REPLACE blocks present in the oracle sources; per-block net added 120 |
| New file, without C9 | 27 passed in 1.81 s; the slowest call 0.02 s (C2 at 48 authors, five traces) |
| New file with C9, S2's file, S1's file, BF-920's file (final tree, unmutated) | **84 passed in 67.33 s** (29 + 26 + 16 + 13); C9[True] 32.37 s |
| B1: new file against the base `src` (the draft worktree at `19bab3ec`), without C9 | 25 failed, 2 passed (C10, C11), as section 8 says |
| Focused command (section 8, 20 files) | **586 passed in 416.08 s**, 1 warning (the importlib `DeprecationWarning` of the armed boot). It ran over the 300 s bound under the other lane's 4-worker gate and finished in the background; run before the docstring-only edits of 1a and of the test module docstring, so the final tree's run of record for those two files is the 84-case row above |
| Review probe, overlapping traces through `MessageStore._check_echo_trace` (first `append` held; the reviewer's sequence with the second trace started as a task, since the lock makes the second wait) | `OVERLAPPING_TRACES rows=3 unique_keys=3 second_waited=True` (Revision 1: rows 6, unique keys 3) |
| Review probe, two concurrent `MessageStore.create_post` | `PUBLIC_CREATE_POST rows=3 unique_keys=3 mismatch_events=2` (Revision 1: rows 6) |
| Review probe, one text at 12 and 48 authors (4x) | 12: claim posts 12, verified results 10, rows 12, 1 append connection, trace 0.0041 s; 48: claim posts 48, results 10, rows 48, 1 connection, trace 0.0050 s |
| Review probe, the event loop during an `append` | a callback scheduled before the call ran before it returned (`callback_before_return=True`): the awaited write suspends the trace |
| Probe, one recorder on two event loops | first loop (lock contended there, so bound to it): 1 row; second loop, uncontended call: 1 row; second loop, a call that waits for the lock: 0, with the warning and a `RuntimeError` in the log |
| Public-text probe (`test_probe_words.py`): every REPLACE block, the test file, the commit texts, P-T1, P-T2 and the PR body against fix, clos, resolv; P-T1, P-T2, the PR and the commit texts against the ledger's status words | no hit (Revision 2 text) |

**Mutation campaign.** Revision 2 re-ran every row naming `belief_shadow.py` (R1 to R14, F1 to F3) and the new L1 on the final files, each one line, bounded to 60 s and restored byte-equal (the runner asserts the sha256 after each restore): 18 KILLED, each run under 4 s. The H, T, M and W rows name files Revision 2 did not change (`_helpers.py`, `threads.py`, `messages.py`, `service.py`, `finalize.py`, hashes as above), so their Revision 1 results stand; their killing cases (C1, C2's first two cases, C3, C9) are unchanged in Revision 2.

| # | Result | Killing cases |
|---|---|---|
| R1 | KILLED | C4 |
| R2 | KILLED | C4 |
| R3 | KILLED | C2 (all 4), C8, C12 |
| R4 | KILLED | C2[12-True-10-12], C2[48-True-10-48], C4 |
| R5 | KILLED | C7 |
| R6 | KILLED | C8 |
| R7 | KILLED | C1 (both), C4, C5 (all 10), C7, C8, C12, C13 |
| R8 | KILLED | C1 (both), C4 |
| R9 | KILLED | C1 (both) |
| R10 | KILLED | C1 (both) |
| R11 | KILLED | C1 (both) |
| R12 | KILLED | C1 (both), C5 (all 10) |
| R13 | KILLED | C5 (all 10) |
| R14 | KILLED | C7 |
| F1 | KILLED | C5[True], C6[True] |
| F2 | KILLED | C5["0.875"], C5[b"0.875"], C5[None], C6["0.875"], C6[b"0.875"] |
| F3 | KILLED | C5[nan], C5[inf], C5[-inf] |
| L1 | KILLED | C12 |
| H1 (Revision 1) | KILLED | C1 (both), C2 (both), C3 |
| H2 | KILLED | C1 (both) |
| H3 | KILLED | C1 (both), at the raw-score assertion (A4) |
| T1 | KILLED | C1[ThreadManager], C2 (both) |
| T2 | KILLED | C1[ThreadManager], C2 (both) |
| M1 | KILLED | C1[MessageStore] |
| M2 | KILLED | C1[MessageStore] |
| W1 | KILLED | C9[True] |
| W2 | KILLED | C9[True], at the `_messages._belief_shadow` assertion |
| W3 | KILLED | C9[True] |

**Decisions measured, not assumed.**
- *Repeats (rule k).* Five traces of one thread write the rows once and make one ledger connection; the four repeats make none (C2, by a counting `ConnectionFactory`), while the mismatch event goes out all five times. On the vessel the trace runs once per new thread or reply with peer matches (section 2).
- *Claim count and cost (rules g, j; corrected in Revision 2).* The verifier's cap of 10 claims bounds the results, not the rows: with distinct texts, 3 and 12 authors (4x) give rows 3 and 10; with one text, 12 and 48 authors (4x) give 10 results and rows 12 and 48. The rows of one call follow the kept claim posts, at most one per distinct author id of the thread (section 3, Cost). One `append` per first sighting at every size. The slowest measured trace with the recorder was 0.005 s (48 authors, one text). The recorder adds no `asyncio.sleep(0)`; its awaited `append` lets the loop run other callbacks, as the reviewer measured and the probe above repeats.
- *Overlapping traces (Revision 2).* Two traces of one thread at once, through `MessageStore`, write 3 rows and 3 keys with the lock (6 rows without it, review round 1); C12 pins it with the first `append` held by an `asyncio.Event`, and L1 (the lock removed) fails C12.
- *What a provider returns for a mismatch.* `TrustStateProvider` on "declining" with every score at 0.6: `verified=False`, confidence 0.7 (C1, executed). `RecreationStateProvider` was read, not run: False with 0.8 ("stuck", "waiting" or "stale" and no game), 0.7 ("stuck"/"stale" with a game whose status is active), 0.8 ("concluded"/"over" with a game not ended) (`observable_state.py:128-174`).
- *Whether the post's episode id is derivable.* Not at the call site (section 0); read from the code, and C10 and C1 drive the same order the services use (trace first).
- *Which tests drive `check_and_trace_echo`.* One: `test_bf920_cross_agent_verification.py:278` (positional, no new keyword); it passes unchanged in the focused run.
- *Startup order (rule d).* C9 boots a real `ProbOSRuntime` with the Ward Room: armed, both services hold `rt.belief_shadow` and the ledger file exists; off, both hold None and no file exists.

**Not run here** (the bridge allows only `pytest.exe` and `scripts/ad_ceiling.py` among interpreters): the preflight (`run_test_gate.py --preflight-only`), `gen_ad_ledger.py` and its `--check`, `git diff --check`, `git diff --stat` on the oracle (the line counts above come from the probe's block arithmetic). The orchestrator runs them in phases 3 and 5.

## Revision 1, 2026-12-17 (after the oracle run of section 19; the decisions are the Architect's)

1. **The case count was 27 in the draft; it is 25.** The draft summed the parametrisations wrongly; collection gives 25 (C1 2, C2 2, C5 10, C6 3, C9 2, six single cases). Corrected in the header, section 8, phase 2, P-T1, the PR body and section 15. The mutation table's 27 rows are a separate count and stand.
2. **B1 is stated, not left to the oracle.** C10 is green on the base by design: it pins that before the bind no trace runs, which the base already does, so it is a window premise, not a change test. C11 is green on any tree whose test file sits beside the new source. Section 8 now says so.
3. **The size is measured.** 115 net source lines and a 329-line test file (section 19), not the draft's estimate. No block changed.

No code block changed in this revision; the oracle's files are the campaign of record.

## Revision 2, 2026-12-18 (review round 1, `gpt-6.1-sol`, NOT READY; the decisions are the Architect's)

**Design: holds.** The repair changes no design decision of S3 (hook `none`, target the post, keyed rows, the key memory in the running recorder, binding with the echo services). It makes the recorder's existing "a written key gives no row" hold for overlapping calls, and corrects sentences about cost that were stronger than the code.

1. **Finding 1 (P2, overlapping traces wrote a key twice): an `asyncio.Lock` over check, append and remember.** Options ranked: (a) the lock, chosen; (b) reserve the keys before the `append` and roll back on a failure; (c) document duplicates. (a) gives one row per key for calls on one event loop with one attribute and one `async with`; a cancellation at the `append` propagates through `async with`, which releases the lock, and keeps no key; an exception inside releases it and keeps no key (both as in Revision 1, so the next sighting retries); the cap pruning runs inside the lock, in the same synchronous block as the update; the waiting call re-checks its keys, so a failed first write is retried at once by the waiter. Cost: an overlapping trace waits for the calls ahead of it, each for its `append` (corrected in Revision 3). Two loops: the lock binds to the first loop on which a call waits; a waiting call on another loop raises inside and gives the warning and 0 (measured, section 19); the runtime runs one loop and each test builds its own recorder. (b) needs a `try`/`finally` rollback on exception and cancellation and loses the overlapping sighting when the first write fails; (c) leaves the row count dependent on posting concurrency, which is ordinary. Section 3 (Recorder, What a repeat does) and the 1i docstring state the conditions; the store declaration, P-T1, P-T2 and the PR point to them. New C12 (deterministic: the first `append` held by an `asyncio.Event`, the second call started and run to its first suspension with one `asyncio.sleep(0)`, then the hold released; `asyncio.wait_for(..., 5)` only guards against a hang) and C13 (a call cancelled at its `append` keeps no key, and the next call writes). New mutation row L1 (the lock removed: Revision 1's shape), killed by C12. `BeliefShadowRecorder` keeps 6 methods.
   *Read-back:* `OVERLAPPING_TRACES rows=3 unique_keys=3 second_waited=True`, `PUBLIC_CREATE_POST rows=3 unique_keys=3 mismatch_events=2` (Revision 1: 6 and 6); L1 KILLED by C12; C12 and C13 pass.
2. **Finding 2 (P3, cost sentences).** (a) The verifier's cap bounds the results, not the rows; the rows of one call are at most the kept claim posts times the providers, and the claim posts of one trace at most one per distinct author id in the thread (the echo set; nothing else limits them, A9). Corrected in section 3 (Cost), section 8 (operation counts), section 18 (the cap bullet) and section 19 (claim count); C2 gains two one-text cases at 12 and 48 authors (4x) and asserts the results through the event's `claims_failed`. (b) "No event-loop turn is added" is replaced by what is true: no explicit `asyncio.sleep(0)` is added; the awaited `append` suspends the trace like the other store writes of the post path.
   *Read-back:* `CAP_MEASUREMENT` 12 authors: claim posts 12, results 10, rows 12, 1 connection; 48 authors: 48, 10, 48, 1. The event loop ran a scheduled callback during the `append` (`callback_before_return=True`).
3. **The sweep, as one complete list.** Patterns, case-insensitive, over this contract (all sections, including the module and method docstrings in section 6, the test file in section 7, P-T1, P-T2 and the PR body in section 12): `first time`, `once`, `at most`, `bound`, `cap`, `no event-loop`, `never`, `only`, `every`, `cannot`, `still`, `nothing`, plus `one row`, `one ledger row` and `per post` (added: the same claim family, "one row per post" where a post has a row per provider). Places changed:
   - `first time`: section 1 (the AD-583f row's heading); section 6 block 3 (the store declaration).
   - `one row` / `once` / `per post`: the title; block 1a (module docstring); the test module docstring; P-T1 (Change, The Captain sees); P-T2 (The rule); section 12 (the row sentence, the live-check sentence); section 18 (identical bodies).
   - `at most` / `cap` / `bound`: block 1i (docstring: the row bound); section 3 (Recorder, Cost); section 8 (operation counts); section 16 (claim cap row); section 18 (the verifier's cap); section 19 (claim count); C2's comments.
   - `no event-loop`: section 3 (Cost); section 19 (claim count).
   - `still` / `once`: section 3 (What a repeat does: the evicted, restarted and cancelled-write cases).
   - `only` / `nothing`: section 18 (group chat: `behavioral_metrics.py:558` is a second `verify_claims` caller, A10).
   - Kept, judged no stronger than the code: "still among its last ... keys" and "only when it wrote every row" (1i, section 3; the code at `if rows and written == len(rows)`); "never exceeds `_SEEN_MISMATCH_CAP`" (section 11; pruned in the same block as the update, under the lock); "It cannot" (P-T2: the episode id, section 0); the `only`, `every`, `nothing`, `once` and `never` hits of sections 0, 2, 4, 5, 9, 10, 13, 14, 16 and 17 and blocks 1h, 2, 4c (process text, S1/S2 text out of scope, or true at a cited line).
4. **Counts.** Functions 11 to 13; cases 25 to 29 (C2 2 to 4; C12, C13 new); mutation rows 27 to 28 (L1). Size: 120 net source lines (probe arithmetic), 389 test lines, 509 code and tests, 520 with trackers. Blocks 18 and applications 20 unchanged (block ids `1a` to `1i`, `3`, `4a` to `4c`, `5a` to `5c`, `6`, `P-T1`, `P-T2`); the 9 paths of section 4 unchanged.

**Delta for the Builder** (from the Revision 1 candidate; the result equals sections 6 and 7 applied to the base, hashes in section 19):

*`src/probos/cognitive/belief_shadow.py`* (CRLF in the working tree; match after normalising)
- SEARCH:
  ```
  ``record_observable_mismatch`` (S3) takes the AD-583f mismatches of one Ward Room echo trace: one row for each post
  whose claim a state provider found false. No revision hook takes a Ward Room post, so that row's hook is ``none``.
  ```
  REPLACE: the last two lines of block 1a's REPLACE (section 6).
- SEARCH: `        self._seen_mismatches: dict[tuple[str, str, str], None] = {}  # AD-1426 S3: written keys, oldest first`
  REPLACE: that line, then `        self._mismatch_lock = asyncio.Lock()  # AD-1426 S3: held from the key check until the keys are kept` (block 1g).
- SEARCH (the six docstring lines of Revision 1's 1i):
  ```
          and its ``claim_text`` a ``str``; it gives one row for each kept entry whose claim equals that text. A
          row's key is (post id, provider name, the first 16 hex digits of the claim's SHA-256); a key already used
          in this call, or written earlier by this recorder and still among its last ``_SEEN_MISMATCH_CAP`` keys,
          gives no row. All rows go in one ``append``; the call's keys are kept only when it wrote every row.
          Returns the rows written. Raises no ``Exception``: an exception that reaches it is logged as a warning and
          gives 0. No claim text and no ground-truth summary is stored.
  ```
  REPLACE: the twelve lines of block 1i from `        and its ``claim_text`` a ``str``; it gives one row for each kept entry whose claim equals that text, so a` to `        gives 0. No claim text and no ground-truth summary is stored.`
- In the method body: insert the line `            async with self._mismatch_lock:` directly before `            rows: list[BeliefShadowRow] = []`, and indent by four spaces every line from `            rows: list[BeliefShadowRow] = []` through `            return written` inclusive (34 lines). Nothing else in the body changes; the `holders` loop and the `except` stay where they are.

*`src/probos/cognitive/storage_declarations.py`*
- SEARCH:
  ```
              "one row when a dream first links it; an AD-583f mismatch gives one row per post, provider and claim "
              "digest the first time the running recorder writes it (its memory of keys is bounded and starts empty "
              "at each boot)."
  ```
  REPLACE: the last three lines of block 3's REPLACE (section 6).

*`tests/test_ad1426_s3_observable_mismatch.py`*: replaced whole by section 7.

*`PROGRESS.md`* (the P-T1 entry as applied, date 2026-12-17 kept): SEARCH `writes one row for each post of a Ward Room echo trace whose claim a state provider found false:` REPLACE `writes a row for each post of a Ward Room echo trace and each state provider that found the post's claim false:`; SEARCH `the ledger holds one \`ad583f_observable_mismatch\` row per post, provider and claim (contract section 3 for repeats).` REPLACE `the ledger holds an \`ad583f_observable_mismatch\` row per post, provider and claim (contract section 3 for repeats and overlapping traces).`; SEARCH `(11 functions, 25 cases, new)` REPLACE `(13 functions, 29 cases, new)`.

*`DECISIONS.md`* (the P-T2 entry as applied): SEARCH `whose claim a state provider finds false gets one ledger row:` REPLACE `whose claim a state provider finds false gets a ledger row per such provider:`; SEARCH `Conditions, including repeats: the contract's section 3` REPLACE `Conditions, including repeats and overlapping traces: the contract's section 3`; SEARCH `one row per sighting; a separate setter` REPLACE `one row per sighting; reserving keys before the write instead of a lock (an overlapping sighting is lost when the first write fails); a separate setter`.

Then regenerate the ledger pair (`gen_ad_ledger.py`, then `--check`) and run section 8's focused command. Checkpoints: 6 methods on `BeliefShadowRecorder`; `--collect-only` lists 29; the nine LF hashes equal section 19's table.

## Revision 3, 2026-12-18 (an amendment by the orchestrator after review round 2, `gpt-6.1-sol`; prose only, no code, test or hash changes)

Review round 2 confirmed finding 1 and the verifier-cap and event-loop parts of finding 2 resolved (by execution: overlapping traces and concurrent public posting give `rows=3 unique_keys=3`; the lock is released on a cancellation and on an exception; L1 is killed by C12) and returned two P3 findings of ordinary reach about sentences of this contract, both measured by the reviewer:
1. **Waiting cost.** Section 3 (Cost) and item 1 of the Revision 2 note said an overlapping trace "waits for one `append`". The lock is the recorder's, so it queues every trace behind the calls ahead of it: with three concurrent traces on three threads the third was preceded by two non-empty appends (`LOCK_QUEUE third_preceding_nonempty_appends=2`, rows 9). Both sentences now say that a trace waits for the calls ahead of it, each for its `append`.
2. **Repeats still call `append`.** Section 3 (Cost) said a call makes no `append` when every key is already written. It still awaits `append([])` (`belief_shadow.py`, `written = await self._store.append(rows)`), which returns at once (`belief_shadow_store.py:203-204`): five real traces of 12 and of 48 identical-text posts gave `append_lengths=[12, 0, 0, 0, 0]` and `[48, 0, 0, 0, 0]` with one connection. The sentence now says that a call with new rows makes one `append` (one connection) and a call whose keys are all written awaits `append` with an empty list, which opens no connection and runs no SQL. The measured connection counts of C2 and C12 are unchanged and were already stated as connections.

The method docstring says a call that overlaps another "waits for that `append` and then checks its keys", which holds for two overlapping calls and is not repeated for a queue; it is unchanged. No code block, no test and no hash of section 19 changes.
