# BF-1021 (#1954): the Ward Room content firewall counts only hex ids that hold a letter, and the Captain's posts pass unscanned

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-07 -- read-only consult (bf1021), saved by the orchestrator
**Revised by:** the orchestrator, 2026-12-08, in three places: the test counts of the new file are the counts of the file as the oracle lays it (11 test functions, 14 cases: two functions are parametrized, with two and three cases) in "Estimated tests" and in the PR body; decision D3 states what a flag costs as section 1 lists it (review round 1, finding R1); and the result cell of T7 in section 7 reads "passes" (review round 1, finding R2). No code, test or tracker block changed.
**Status:** Ready to build from main `8ee7bf45`. Every touched code and test file is byte-identical at `554c67e9`; the tracker anchors are the title line and the era heading, which hold on any later base.
**Number:** BF-1021 (#1954), already allocated. This item allocates none.
**Dependencies:** none.
**Estimated tests:** 1 new file, `tests/test_bf1021_content_firewall_ids.py`: 14 test cases (11 functions, two of them parametrized). 1 existing test (`test_hex_id_pattern`) is re-pointed at the shared rule and gains one assertion.

---

## 1. Problem

On 2026-11-29 the Captain replied in an agent's DM thread and cited two EventLog rows by their six-digit decimal ids. The Ward Room stored the post with the label `[UNVERIFIED -- ungrounded_hex_ids]` (the stored dash is U+2014). So the one post that cited its source was shown to the crew as unverified.

- **The id pattern.** `_HEX_ID_RE = re.compile(r'\b[0-9a-f]{6,}\b', re.IGNORECASE)` (`src/probos/ward_room/content_firewall.py:22`) matches any run of six or more hex characters, so `417153` is an id. The comment above it (:21) says it reuses BF-204's pattern. BF-922 (#1639) has since changed that pattern to need a letter a-f (`src/probos/cognitive/output_grounding.py:22-24`; pinned on live data at `tests/test_bf922_output_grounding.py:161-162`). The firewall kept the old copy.
- **Grounding.** `_check_hex_ids` (:241-252) counts an id as grounded only when it occurs in `thread_context`. For a reply that context is the five most recent post bodies (`messages.py:197-203`); for a new thread it is the title (`threads.py:466`). An id that cites any store is ungrounded unless the thread repeats it.
- **The Captain is scanned.** `scan_post` lets an author pass unscanned only at or above `scan_trust_threshold` (0.65; :135). `TrustNetwork.get_score` returns the prior for an id with no record (`consensus/trust.py:1020-1021`; Beta(2, 2) by default, 0.5, :252-253). The id `captain` has no record, so the Captain's posts are scanned like a mid-trust agent's.
- **What a flag does** (both producers, `messages.py:209-211` and `threads.py:470-472`):
  - The body is stored as `[UNVERIFIED <dash> <reasons>] <body>`.
  - `record_flag` emits `CONTENT_CONTAGION_FLAGGED` (:183-193).
  - A Bridge ADVISORY is raised on high severity (:196-206).
  - At 3 flags in 3600 s, `CONTENT_QUARANTINE_RECOMMENDED` is emitted with a Bridge ALERT (:209-235).
  - The Counselor logs each flag, sends a DM on high severity to a registered agent, and runs an assessment on a quarantine recommendation (`cognitive/counselor.py:1607-1682`).
  - No flag changes trust (Absence Verified, A2). For the author `captain`, this chain counts flags toward a quarantine recommendation for the Captain.

## 2. Solution

1. **The id rule.** `_check_hex_ids` calls BF-922's `ungrounded_ids(body, shown_hex_runs(thread_context))`. An id is then a whole word of six or more hex characters with at least one letter a-f, counted once however often the body repeats it. `_HEX_ID_RE` is deleted.
   - The grounding meaning does not change: an all-hex id of six or more characters occurs in the context exactly when it lies inside a hex run of six or more characters there.
   - The threshold (`hex_id_threshold`, 2) now counts distinct ids.
2. **The Captain.** `scan_post` passes the author id `captain` unscanned, in the guard that passes authors at or above `scan_trust_threshold`. Only the exact id passes.

Heavier designs rejected:
- **Store lookups:** the firewall is synchronous, deterministic and holds no store.
- **Adding the thread's opening post to a reply's context:** changes `create_post`'s thread query; deferred.
- **Moving the flag from body text to metadata:** needs a posts column, HXI and read-path changes; deferred.
- **A trust record for `captain`:** every trust consumer would see it.

## 3. Decisions

- **D1. One id rule.** The firewall and the sub-task output gate count the same ids. `output_grounding.py` imports nothing from `probos`, so the new import adds no cycle. `ward_room` is an unranked package (`scripts/check_architecture_principles.py:80-85`), and `ward_room/threads.py:13` already imports `probos.cognitive.similarity` at module scope.
- **D2. Cost of D1.** An invented id with no letter is no longer counted (about 6% of random six-character and 2% of eight-character hex strings). A real id with no letter (a UUID group such as `80593080`, a channel id in BF-922's live cases) is no longer counted either.
- **D3. Grounding stays the thread context.** A real hex id from another store still counts as unproven. Proving it is what the firewall asks of a mid-trust author. A flag costs what section 1 lists: the label, the flag event, a Bridge advisory and a Counselor direct message on high severity, and at three flags in 3600 s a quarantine recommendation with a Bridge alert and a Counselor assessment. It changes no trust score and restricts no posting (A2).
- **D4. The Captain's author id is `captain`.** That is the value every Captain writer passes (`routers/wardroom.py:26`, `ward_room_router.py:426`, `:1351`, `routers/recreation.py:123`) and the one `get_score` has no record for. A local constant `_CAPTAIN_AUTHOR_ID` holds it; the Ward Room has no shared one (A5).
- **D5. The exemption gives no actor new reach.** `POST /api/wardroom/threads/{thread_id}/posts` takes the author id from the request (`routers/wardroom.py:356-358`). A caller who can name `captain` can name any high-trust agent id, and that id already skips the scan.
- **D6. The flag stays a label at the start of the body** (BF-934 A5, `strip_unverified_label`). With D5 no Captain post carries one.

## 4. What reads the change

| Consumer | Where | Effect of this change |
|---|---|---|
| Label producers | `ward_room/messages.py:209-211`, `ward_room/threads.py:470-472` | Fewer bodies labelled: none under `captain`, none for decimal-only ids. Code unchanged. |
| Label reader | `proactive.py:53`, `:270-272` (`_as_read` via `strip_unverified_label`) | Unchanged. Every other reader sees the stored body as text; `ui/src` holds no reader of the label (A3). |
| `record_flag` | `content_firewall.py:166-235` | Called less often; nothing changes in it. |
| Counselor | `cognitive/counselor.py:1105-1107`, `:1607-1682` | Fewer flag events; no quarantine assessment of `captain`. |
| Event persistence | `event_persistence.py:205-206` | Fewer persisted flag events. |
| Sub-task output gate (BF-922) | `cognitive/output_grounding.py` | Unchanged; it gains a second caller. |

## 5. Builder

None. Section 6 is emit-complete: the oracle applies every block in order. Each SEARCH occurs exactly once at the base.

## 6. Implementation

### Section 1: `src/probos/ward_room/content_firewall.py`

**P-CF-1** (`src/probos/ward_room/content_firewall.py`): the shared rule is imported, the old pattern goes, and the Captain's author id is named.

SEARCH:
```
from probos.events import EventType

logger = logging.getLogger(__name__)

# Reuse BF-204 hex-ID regex (evaluate.py:321)
_HEX_ID_RE = re.compile(r'\b[0-9a-f]{6,}\b', re.IGNORECASE)
# Phantom thread references
```
REPLACE:
```
from probos.cognitive.output_grounding import shown_hex_runs, ungrounded_ids
from probos.events import EventType

logger = logging.getLogger(__name__)

#: BF-1021 (#1954): the author id the Captain posts under (``routers/wardroom.py`` ``_CAPTAIN_AUTHOR_ID``). Posts under it pass unscanned.
_CAPTAIN_AUTHOR_ID = "captain"
# Phantom thread references
```

**P-CF-2** (`src/probos/ward_room/content_firewall.py`): the `scan_post` docstring.

SEARCH:
```
        """Synchronous deterministic content scan.  Zero LLM calls.

        High-trust agents pass through unscanned.
        """
```
REPLACE:
```
        """Synchronous deterministic content scan.  Zero LLM calls.

        Posts under the Captain's author id (``captain``) and posts by authors at or above
        ``scan_trust_threshold`` pass unscanned (BF-1021).
        """
```

**P-CF-3** (`src/probos/ward_room/content_firewall.py`): the guard.

SEARCH:
```
        # High-trust agents pass unscanned
        if trust >= self._config.scan_trust_threshold:
            return ScanResult(
                flagged=False, reasons=[], severity="none", trust_score=trust,
            )
```
REPLACE:
```
        # The Captain's posts, and posts by authors at or above scan_trust_threshold, pass unscanned (BF-1021).
        # The author id "captain" has no trust record, so get_score gives it the prior for an unknown id.
        if author_id == _CAPTAIN_AUTHOR_ID or trust >= self._config.scan_trust_threshold:
            return ScanResult(
                flagged=False, reasons=[], severity="none", trust_score=trust,
            )
```

**P-CF-4** (`src/probos/ward_room/content_firewall.py`): check 1 counts the ids BF-922 counts.

SEARCH:
```
    def _check_hex_ids(self, body: str, thread_context: str) -> list[str]:
        """Check 1: Ungrounded hex IDs (reuse BF-204 pattern)."""
        hex_ids = _HEX_ID_RE.findall(body.lower())
        if len(hex_ids) < self._config.hex_id_threshold:
            return []

        context_lower = thread_context.lower()
        ungrounded = [h for h in hex_ids if h not in context_lower]

        if len(ungrounded) >= self._config.hex_id_threshold:
            return ["ungrounded_hex_ids"]
        return []
```
REPLACE:
```
    def _check_hex_ids(self, body: str, thread_context: str) -> list[str]:
        """Check 1: ids the body cites that the thread context does not hold (BF-1021).

        An id is what BF-922's output gate counts (``output_grounding.cited_ids``): a whole word of six or
        more hex characters with at least one letter a-f, counted once however often the body repeats it.
        A decimal number (an EventLog row id, a count, a timestamp) is not an id. An id is grounded when it
        occurs in a run of six or more hex characters in ``thread_context`` (``shown_hex_runs``). Flagged
        when ``hex_id_threshold`` or more distinct ids are not grounded.
        """
        ungrounded = ungrounded_ids(body, shown_hex_runs(thread_context))
        if len(ungrounded) >= self._config.hex_id_threshold:
            return ["ungrounded_hex_ids"]
        return []
```

### Section 2: tests

**P-T529-1** (`tests/test_ad529_contagion_firewall.py`): the import of the deleted pattern becomes the shared rule.

SEARCH:
```
from probos.config import FirewallConfig
from probos.events import EventType
from probos.ward_room.content_firewall import (
    ContentFirewall,
    ScanResult,
    _FABRICATED_METRIC_RE,
    _HEX_ID_RE,
    _PHANTOM_THREAD_RE,
)
```
REPLACE:
```
from probos.cognitive.output_grounding import cited_ids
from probos.config import FirewallConfig
from probos.events import EventType
from probos.ward_room.content_firewall import (
    ContentFirewall,
    ScanResult,
    _FABRICATED_METRIC_RE,
    _PHANTOM_THREAD_RE,
)
```

**P-T529-2** (`tests/test_ad529_contagion_firewall.py`): the pattern test reads the shared rule.

SEARCH:
```
    def test_hex_id_pattern(self):
        assert _HEX_ID_RE.findall("deadbeef and cafebabe") == ["deadbeef", "cafebabe"]
        assert _HEX_ID_RE.findall("abc") == []  # too short (< 6)
        assert _HEX_ID_RE.findall("abcdef") == ["abcdef"]
```
REPLACE:
```
    def test_hex_id_pattern(self):
        # BF-1021: the firewall counts the ids BF-922's output gate counts (output_grounding.cited_ids).
        assert cited_ids("deadbeef and cafebabe") == ("deadbeef", "cafebabe")
        assert cited_ids("abc") == ()  # too short (< 6)
        assert cited_ids("abcdef") == ("abcdef",)
        assert cited_ids("rows 417153 and 417158") == ()  # BF-1021: a decimal number is not an id
```

**P-T1021** CREATE: `tests/test_bf1021_content_firewall_ids.py`
```python
"""BF-1021 (#1954): the Ward Room content firewall counts only hex ids that hold a letter, and the Captain's posts pass unscanned.

On 2026-11-29 a Captain's reply in a DM thread cited two six-digit EventLog row ids and was stored with the
``[UNVERIFIED -- ungrounded_hex_ids]`` label (the stored dash is U+2014). The firewall's id pattern matched decimal
numbers, and the author id ``captain`` holds no trust record, so it was scanned at the prior.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import aiosqlite
import pytest

from probos.config import FirewallConfig
from probos.events import EventType
from probos.ward_room.content_firewall import ContentFirewall
from probos.ward_room.messages import MessageStore

#: Two EventLog row ids, cited as the Captain's post of 2026-11-29 cited them: six-digit decimal integers.
EVENTLOG_CITATION = "EventLog rows 417153 and 417158 record both restarts."
#: Two invented hex fragments: the shape BF-204 and AD-529 exist to catch.
INVENTED = "Episodes 3fa9c2d1 and b77e04aa show the same drift."
#: A reply citing two EventLog rows, a thread and a post, none of them in the thread context.
CAPTAIN_REPLY = "EventLog rows 417153 and 417158 are the source; see thread ac5c306b and post 964fa671."
#: The label ``MessageStore.create_post`` puts before a flagged body (messages.py writes the dash itself).
LABEL = "[UNVERIFIED \u2014 "

_SCHEMA = """
    CREATE TABLE threads (
        id TEXT PRIMARY KEY, locked INTEGER DEFAULT 0,
        channel_id TEXT, reply_count INTEGER DEFAULT 0,
        last_activity REAL DEFAULT 0
    );
    CREATE TABLE posts (
        id TEXT PRIMARY KEY, thread_id TEXT, parent_id TEXT,
        author_id TEXT, body TEXT, created_at REAL,
        author_callsign TEXT DEFAULT ''
    );
    CREATE TABLE credibility (
        agent_id TEXT PRIMARY KEY, total_posts INTEGER DEFAULT 0,
        restrictions TEXT NOT NULL DEFAULT '[]'
    );
"""


def _firewall(trust: float = 0.5, emit: MagicMock | None = None) -> ContentFirewall:
    """The firewall with the default ``FirewallConfig``, over a trust network that gives every author *trust*.

    0.5 is what ``TrustNetwork.get_score`` gives an id with no record at the default Beta(2, 2) prior: the Captain's case."""
    network = MagicMock()
    network.get_score = MagicMock(return_value=trust)
    return ContentFirewall(
        trust_network=network,
        emit_event_fn=emit if emit is not None else MagicMock(),
        config=FirewallConfig(),
    )


async def _post(author_id: str, body: str) -> tuple[str, str, list[tuple[str, dict]]]:
    """Post *body* as *author_id* through ``MessageStore.create_post`` with a real firewall, wired as ``startup/finalize.py`` wires it.

    Returns the body ``create_post`` returned, the body the posts table holds, and each event the firewall emitted as (type, payload)."""
    emit = MagicMock()
    db = await aiosqlite.connect(":memory:")
    try:
        await db.executescript(_SCHEMA)
        await db.execute("INSERT INTO threads (id, locked, channel_id) VALUES ('t1', 0, 'ch1')")
        await db.commit()
        store = MessageStore(db=db, emit_fn=MagicMock())
        store.set_content_firewall(_firewall(emit=emit))
        with patch("probos.ward_room.threads.check_peer_similarity", new_callable=AsyncMock, return_value=[]):
            post = await store.create_post("t1", author_id, body)
        async with db.execute("SELECT body FROM posts WHERE id = ?", (post.id,)) as cursor:
            (stored,) = await cursor.fetchone()
    finally:
        await db.close()
    return post.body, stored, [(c.args[0], c.args[1]) for c in emit.call_args_list]


class TestTheIdRule:
    """An id is a whole word of six or more hex characters with at least one letter a-f (``output_grounding.cited_ids``)."""

    def test_two_decimal_eventlog_row_ids_are_not_ids(self):
        result = _firewall().scan_post("agent-1", EVENTLOG_CITATION)
        assert (result.flagged, result.reasons) == (False, [])

    def test_two_invented_hex_fragments_are_flagged(self):
        result = _firewall().scan_post("agent-1", INVENTED)
        assert (result.flagged, result.reasons, result.severity) == (True, ["ungrounded_hex_ids"], "low")

    def test_a_digit_only_uuid_group_does_not_count_toward_the_threshold(self):
        # 80593080 is the first group of a live channel id in BF-922's live grounding cases; with no letter it is not
        # counted, so one id remains and the threshold of two is not reached.
        result = _firewall().scan_post("agent-1", "Channel 80593080 and post 8a66bf93 are open.")
        assert result.flagged is False

    def test_one_invented_id_repeated_is_counted_once(self):
        result = _firewall().scan_post("agent-1", "Episode 3fa9c2d1 matches episode 3fa9c2d1.")
        assert result.flagged is False

    def test_ids_inside_the_uuids_the_thread_context_holds_are_grounded(self):
        context = "Episodes 3fa9c2d1-7a0b-4c1d-9e2a-05b2bd92121b and b77e04aa-0c1d-4e2f-8a3b-1c2d3e4f5a6b were stored."
        result = _firewall().scan_post("agent-1", INVENTED, thread_context=context)
        assert result.flagged is False


class TestTheCaptainsPosts:
    """The author id ``captain`` passes unscanned; every other author id is scanned by trust as before."""

    @pytest.mark.parametrize("trust", [0.1, 0.5])
    def test_the_captains_post_passes_unscanned(self, trust):
        result = _firewall(trust=trust).scan_post("captain", CAPTAIN_REPLY)
        assert (result.flagged, result.reasons, result.severity) == (False, [], "none")

    def test_the_same_post_by_an_agent_is_flagged(self):
        result = _firewall().scan_post("agent-1", CAPTAIN_REPLY)
        assert (result.flagged, result.reasons, result.severity) == (
            True, ["ungrounded_hex_ids", "phantom_thread_ref"], "medium",
        )

    @pytest.mark.parametrize("author_id", ["Captain", " captain", "captain-ab12cd34"])
    def test_only_the_exact_captain_author_id_passes_unscanned(self, author_id):
        result = _firewall().scan_post(author_id, CAPTAIN_REPLY)
        assert result.flagged is True


class TestThroughTheStore:
    """``MessageStore.create_post`` with a real firewall: the stored body and the flag record follow the scan."""

    @pytest.mark.asyncio
    async def test_the_captains_post_is_stored_as_written_and_no_flag_is_recorded(self):
        returned, stored, emitted = await _post("captain", CAPTAIN_REPLY)
        assert (returned, stored, emitted) == (CAPTAIN_REPLY, CAPTAIN_REPLY, [])

    @pytest.mark.asyncio
    async def test_an_agents_post_citing_eventlog_rows_is_stored_as_written(self):
        returned, stored, emitted = await _post("agent-1", EVENTLOG_CITATION)
        assert (returned, stored, emitted) == (EVENTLOG_CITATION, EVENTLOG_CITATION, [])

    @pytest.mark.asyncio
    async def test_an_agents_post_with_invented_ids_is_labelled_and_its_flag_recorded(self):
        returned, stored, emitted = await _post("agent-1", INVENTED)
        assert stored == returned == LABEL + "ungrounded_hex_ids] " + INVENTED
        assert [event_type for event_type, _ in emitted] == [EventType.CONTENT_CONTAGION_FLAGGED.value]
        assert (emitted[0][1]["agent_id"], emitted[0][1]["reasons"]) == ("agent-1", ["ungrounded_hex_ids"])
```

### Section 3: trackers

**P-TR-1** (`PROGRESS.md`): directly under the title line (`PROGRESS.md:1`, once).

SEARCH:
```
# ProbOS Progress
```
REPLACE:
```
# ProbOS Progress

**BF-1021 (2026-12-07), #1954 -- the Ward Room content firewall counts only hex ids that hold a letter, and the Captain's posts pass unscanned.**
- **Id rule.** `ContentFirewall._check_hex_ids` counts the ids BF-922's output gate counts (`cognitive/output_grounding.py`: `ungrounded_ids` over `shown_hex_runs` of the thread context): a whole word of six or more hex characters with at least one letter a-f, each distinct id once. A decimal number (an EventLog row id, a count, a timestamp) is not an id. The firewall's own copy of the old BF-204 pattern (`_HEX_ID_RE`) is gone. Grounding is unchanged: an id the thread context holds is grounded; `hex_id_threshold` (2) now counts distinct ids.
- **Captain.** `scan_post` passes the author id `captain` unscanned, as it passes authors at or above `scan_trust_threshold`. That id has no trust record, so it was scanned at the prior (0.5); a flag labelled the Captain's stored post and counted toward a quarantine recommendation for `captain`.
- **Not in this change.** The label stays text at the start of the stored body (BF-934 A5). Moving it to metadata, grounding a reply on the thread's opening post, and the `system` author (scanned at the prior too) wait for follow-up issues. The post stored on 2026-11-29 (`964fa671`, thread `ac5c306b`) keeps its label. BF-922's output gate is unchanged. Guard: `tests/test_bf1021_content_firewall_ids.py`. Contract `prompts/bf-1021-content-firewall-hex-ids.md`.
```

**P-TR-2** (`DECISIONS.md`): directly under the Era V heading. The SEARCH is the ASCII part of the heading (`DECISIONS.md:11`, once).

SEARCH:
```
Civilization (Phases 31-36)
```
REPLACE:
```
Civilization (Phases 31-36)

### BF-1021 -- the content firewall shares BF-922's id rule and does not scan the Captain (2026-12-07, #1954)

- **Id rule.** One definition: the firewall calls `output_grounding.ungrounded_ids` and `shown_hex_runs`, as AD-529 meant it to reuse BF-204's pattern; BF-922 (#1639) had already changed that pattern to need a letter a-f after live measurement. Rejected: a second copy of the lookahead in the firewall (two copies drifting is how this defect arose); a list of id shapes (8-character UUID groups, 7-40 character hashes), which misses six-character inventions; an exemption for ids next to a store word ("EventLog", "row"), because invented ids are written beside store words.
- **Cost.** An invented id with no letter is no longer counted: about 6% of random six-character and 2% of eight-character hex strings have none. A real id with no letter (a UUID group such as `80593080`) is no longer counted either.
- **Grounding.** Still the thread context only. Rejected: store lookups (the firewall is synchronous, deterministic and holds no store). Deferred: adding the thread's opening post to a reply's context, which changes `MessageStore.create_post`'s thread query.
- **Captain.** The author id `captain` is not scanned. A flag on it labelled the one text the crew is told to trust and fed a quarantine count for an author who is not crew. Any caller that can post as `captain` (the Ward Room API takes the author id from the request) can already post under any agent id, so the exemption gives no actor new reach. Rejected: a trust record for `captain` (it reads as a trust claim, and other trust consumers would see it); scanning without labelling (it needs a metadata column the posts table lacks).
- **Label.** Stays text at the start of the body; metadata for agents' posts is a follow-up.
- **Reversal.** Revert the commit.
```

## 7. Tests

| # | Test | Result on the base source |
|---|---|---|
| T1 | `TestTheIdRule::test_two_decimal_eventlog_row_ids_are_not_ids` | FAILS: flagged `ungrounded_hex_ids` (two decimal matches) |
| T2 | `TestTheIdRule::test_two_invented_hex_fragments_are_flagged` | passes; pins the check still catching invented ids |
| T3 | `TestTheIdRule::test_a_digit_only_uuid_group_does_not_count_toward_the_threshold` | FAILS: two matches |
| T4 | `TestTheIdRule::test_one_invented_id_repeated_is_counted_once` | FAILS: two matches of one id |
| T5 | `TestTheIdRule::test_ids_inside_the_uuids_the_thread_context_holds_are_grounded` | passes; pins grounding |
| T6 | `TestTheCaptainsPosts::test_the_captains_post_passes_unscanned[0.1, 0.5]` | FAILS: flagged |
| T7 | `TestTheCaptainsPosts::test_the_same_post_by_an_agent_is_flagged` | passes on the base too: the same flag (reasons hold `ungrounded_hex_ids` from four matches; severity and list match). Pins the control. |
| T8 | `TestTheCaptainsPosts::test_only_the_exact_captain_author_id_passes_unscanned[3]` | passes; pins the exact match |
| T9 | `TestThroughTheStore::test_the_captains_post_is_stored_as_written_and_no_flag_is_recorded` | FAILS: stored with the label; one flag event |
| T10 | `TestThroughTheStore::test_an_agents_post_citing_eventlog_rows_is_stored_as_written` | FAILS: stored with the label |
| T11 | `TestThroughTheStore::test_an_agents_post_with_invented_ids_is_labelled_and_its_flag_recorded` | passes; pins the label and the event across the seam |
| E1 | `tests/test_ad529_contagion_firewall.py` (all, `test_hex_id_pattern` re-pointed) | must pass |
| E2 | `tests/test_bf934_s2_secondary_gates.py` (bodies at :399-400 hold lettered ids only; author Kira) | must pass unchanged |
| E3 | `tests/test_bf922_output_grounding.py` (owner of the shared rule) | must pass unchanged |

T7 on the base: the base counts `417153`, `417158`, `ac5c306b` and `964fa671`, so the result is the same flag. T7 passes on both sources. It is the control that tells T6 apart from an exemption of every author.

## 8. Mutation table

Each mutant is applied to the post-build source alone, and the focused check is run.

| # | Mutant | Killed by |
|---|---|---|
| M1 | `_check_hex_ids` counts `re.findall(r'\b[0-9a-f]{6,}\b', body.lower())` not in `thread_context.lower()` (the base rule) | T1, T3, T4, T10 |
| M2 | `ungrounded_ids(...)` replaced by a list that keeps repeats (`[i for i in re.findall(r"\b(?=[0-9]*[a-f])[0-9a-f]{6,}\b", body.lower()) if ...]`) | T4 |
| M3 | `shown_hex_runs(thread_context)` replaced by `()` | T5; E1 `test_hex_ids_in_context_not_flagged`, `test_hex_in_code_block_with_context` |
| M4 | `>=` in `_check_hex_ids` replaced by `>` | T2, T11; E1 `test_two_hex_ids_flagged` |
| M5 | delete `author_id == _CAPTAIN_AUTHOR_ID or` | T6, T9 |
| M6 | `author_id == _CAPTAIN_AUTHOR_ID` replaced by `author_id.strip().lower().startswith(_CAPTAIN_AUTHOR_ID)` | T8 |
| M7 | `or` in the guard replaced by `and` | T6; E1 `test_high_trust_bypasses_scanning` |
| M8 | `_check_hex_ids` returns `[]` | T2, T7, T11 |
| M9 | the guard reads `if True:` | T2, T7, T8, T11 |

## 9. Focused check and process facts

**Focused check:**
`d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1021_content_firewall_ids.py tests/test_ad529_contagion_firewall.py tests/test_bf934_s2_secondary_gates.py tests/test_bf922_output_grounding.py -q -n 0`

**How the set was built:** Grep over `tests/` for `content_firewall|ContentFirewall|_HEX_ID_RE|scan_post|_check_hex_ids|cited_ids|ungrounded_ids|shown_hex_runs` gives `test_ad529_contagion_firewall.py`, `test_bf934_s2_secondary_gates.py` and `test_bf922_output_grounding.py`; the new file is added. **Limit:** a test that reaches the firewall through a fully wired runtime without naming it is not in the set; the broad gate covers it.

**Expected counts after the change:**
- **Registry:** unchanged at `declarations=28, store modules=75, undeclared=47, baselined=47` (no store module added).
- **Architecture:** unchanged at `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`.
  - `ContentFirewall` keeps its 7 methods.
  - `ward_room` is unranked, so the new import is not a layer finding.
  - No `src/` connection or task is added.

**The ledger pair:** `scripts/gen_ad_ledger.py` regenerates it after the tracker blocks; it is not a block.

## 10. Review properties

- `scan_post` returns an unflagged result without scanning when, and only when, `author_id` equals `"captain"` exactly or the trust score is at or above `scan_trust_threshold`. Every other author id is scanned as on the base.
- `_check_hex_ids` counts the distinct ids `output_grounding.cited_ids` gives for the body that occur in no hex run of six or more characters in `thread_context`. It flags when that count is at or above `hex_id_threshold`.
- For any id with a letter, grounding gives the same answer as the base's `id in thread_context.lower()`.
- `output_grounding.py`, `messages.py`, `threads.py`, `FirewallConfig` and `config/system.yaml` are unchanged.
- The label text, `strip_unverified_label` and `record_flag` are unchanged.
- The new test file needs no live store: an in-memory SQLite database and a stub trust network.
- Only `content_firewall.py`, the two test files, `PROGRESS.md`, `DECISIONS.md` and this contract change.

## 11. PR body

```
BF-1021 (#1954): the Ward Room content firewall counts only hex ids that hold a letter, and the Captain's posts pass unscanned

What is true after this change:
- An id, for the firewall's ungrounded-id check, is what BF-922's output gate counts (output_grounding.cited_ids): a whole word of six or more hex characters with at least one letter a-f, each distinct id once. A post citing EventLog rows by their decimal ids is not flagged. A post with two invented hex fragments the thread does not hold still is.
- Posts under the author id `captain` pass the firewall unscanned, so they are stored as written and no flag is recorded for the Captain.
- Grounding is still the thread context; the flag is still a label at the start of the stored body; BF-922's gate is unchanged. The post stored on 2026-11-29 keeps its label.

Tests: tests/test_bf1021_content_firewall_ids.py (14 cases, three through MessageStore.create_post with a real firewall); test_hex_id_pattern in tests/test_ad529_contagion_firewall.py reads the shared rule.

Live check after the Captain's restart: section 12 of prompts/bf-1021-content-firewall-hex-ids.md.

Refs #1954 (the orchestrator ends the issue by hand after the live check).
```

## 12. Live check (after the merge and the Captain's restart)

1. **The Captain's post.** In an agent's DM thread, the Captain replies with a body that cites two EventLog row ids by number and one thread id by its first eight characters, for example: "EventLog rows <id1> and <id2>; see thread <8 chars>."
   - Read the stored body in the HXI thread view or in the Ward Room posts table. It starts with the Captain's text, with no `[UNVERIFIED` label.
2. **No flag for the Captain.** In the EventLog, no `content_contagion_flagged` row with `agent_id` `captain` follows that post.
3. **Measurement.** Count `content_contagion_flagged` rows with reason `ungrounded_hex_ids` per day for the seven days before the merge and after it. Record both numbers on #1954. A flag that remains on an agent's post is expected when that post cites lettered ids the thread does not hold.

## 13. What This Does NOT Change

- **BF-922's output gate:** `cognitive/output_grounding.py` and its callers.
- **BF-1020 (#1931):** Ward Room truncation.
- **The label mechanism:** `messages.py:209-211`, `threads.py:470-472`, `strip_unverified_label`, `proactive._as_read`.
- **The other checks:** check 2 (`_PHANTOM_THREAD_RE`), check 3 (fabricated metrics), `record_flag`, the Bridge alerts, the Counselor handlers.
- **Config:** `FirewallConfig` and `config/system.yaml:944-949`. `hex_id_min_length` (`config_models/crew.py:404`) is declared and read nowhere (A6); it stays as it is.
- **The `system` author** (`SHIP_COMPUTER_ID = "system"`, `cognitive/drill_due_checker.py:59`; `ward_room_router.py:275`) is still scanned at the prior. Follow-up.
- **The thread context** a reply is grounded on: the five most recent posts (`messages.py:197-203`). Follow-up.
- **The stored post** `964fa671` in thread `ac5c306b`.

## 14. Tracking

- `PROGRESS.md` (P-TR-1) and `DECISIONS.md` (P-TR-2).
- The AD/BF ledger pair is regenerated by `scripts/gen_ad_ledger.py` after them.
- No roadmap row: recent BF contracts (BF-1018, BF-1044) carry these two entries only.

## 15. Acceptance Criteria

1. Section 6 is applied as written; the oracle's files match it byte for byte.
2. The focused check (section 9) passes; T1, T3, T4, T6, T9 and T10 fail on the base source.
3. M1-M9 are each killed by the tests named in section 8.
4. Registry and architecture counts equal those in section 9.
5. One broad gate with a receipt (the orchestrator's).
6. The live check (section 12) is recorded on #1954.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 16. Verified Against Codebase (2026-12-07, main `8ee7bf45`; touched code identical at `554c67e9`)

- `src/probos/ward_room/content_firewall.py` (read whole):
  - :17 `from probos.events import EventType`
  - :21-22 `_HEX_ID_RE`
  - :42 `_UNVERIFIED_LABEL`
  - :46-51 `strip_unverified_label`
  - :109-118 `scan_post`, docstring "High-trust agents pass through unscanned."
  - :124-132 trust default 0.5
  - :134-138 the guard
  - :143 check 1
  - :166-235 `record_flag`
  - :241-252 `_check_hex_ids`
  - 7 methods in `ContentFirewall`
- `src/probos/ward_room/messages.py`: :41 `_content_firewall`; :54-56 `set_content_firewall`; :162-165 `create_post`; :192-211 scan and label; :214 `from probos.ward_room.threads import check_peer_similarity`; :225-244 insert and credibility
- `src/probos/ward_room/threads.py`: :13 `from probos.cognitive.similarity import ...`; :463-472 scan and label
- `src/probos/startup/finalize.py:5876-5888`: the firewall is built with `config.firewall` and set on `_messages` and `_threads`
- `src/probos/consensus/trust.py`: :252-253 `prior_alpha: float = 2.0`, `prior_beta: float = 2.0`; :1017-1022 `get_score` returns the prior for an unknown id
- `src/probos/config_models/crew.py:398-408` `FirewallConfig`: `scan_trust_threshold` 0.65, `hex_id_min_length` 6, `hex_id_threshold` 2, `quarantine_threshold` 3
- `config/system.yaml:944-949`
- `src/probos/cognitive/output_grounding.py`: :12-18 stdlib imports only; :22-24 `_CITED_ID`; :28 `_GIVEN_RUN`; :63-69 `shown_hex_runs`; :72-74 `cited_ids`; :77-80 `ungrounded_ids`
- `src/probos/cognitive/__init__.py`: 1 line
- `src/probos/cognitive/referent_gate.py:48-50`: a third id shape (letter lookahead, 7-40)
- `tests/test_bf922_output_grounding.py`: :161-162 decimal numbers are not cited ids; :184 live-shaped UUIDs. The live cases file lists `80593080` as a channel id group.
- `src/probos/cognitive/counselor.py`: :1105-1107 dispatch; :1607-1633 flag handler; :1635-1682 quarantine handler; :1668-1671 BF-921, no restriction
- `src/probos/event_persistence.py:205-206`
- `src/probos/routers/wardroom.py`: :26 `_CAPTAIN_AUTHOR_ID = "captain"`; :331-361 `wardroom_create_post` passes `req.author_id`
- `src/probos/ward_room_router.py`: :426 `is_captain = (author_id == "captain")`; :1349-1351 `author_id="captain"`
- `src/probos/proactive.py`: :53 import; :270-272 `_as_read`
- `tests/test_ad529_contagion_firewall.py`: :14-20 imports; :27-45 helpers; :577-631 in-memory store test and its schema; :670-673 `test_hex_id_pattern`
- `tests/test_bf934_s2_secondary_gates.py`: :396-411 label and firewall wiring; :399-400 test bodies; :494 author Kira
- `prompts/archive/ad-529-contagion-firewall.md`: :24 "Reuse BF-204's hex ID pattern"; :68 the regex
- `scripts/check_architecture_principles.py:80-85`: five ranked packages; `ward_room` unranked
- `PROGRESS.md:1` `# ProbOS Progress` (once); `DECISIONS.md:11` the Era V heading (`Civilization (Phases 31-36)` once)
- `git diff --stat 8ee7bf45 554c67e9` over the touched files: `PROGRESS.md` and `DECISIONS.md` only

## 17. Absence Verified (2026-12-07)

- **A1. CLAIM:** nothing outside the firewall and its test reads `_HEX_ID_RE`.
  - RUN: Grep `_HEX_ID_RE` over the repository (non-markdown).
  - FOUND: `content_firewall.py:22`, `:243`; `tests/test_ad529_contagion_firewall.py:18`, `:671-673`.
  - HOLDS: yes.
- **A2. CLAIM:** a firewall flag changes no trust score.
  - RUN: read `content_firewall.py` whole (its only trust call is `get_score`, :128); Grep `CONTENT_CONTAGION_FLAGGED|CONTENT_QUARANTINE_RECOMMENDED` over `src/`; read the two Counselor handlers.
  - FOUND: `events.py:218-219`; `event_persistence.py:205-206`; `counselor.py:733-734`, `:1105-1107`, `:1607-1682` (log, DM, assessment, no restriction).
  - HOLDS: yes.
- **A3. CLAIM:** the label has two producers and one reader that removes it.
  - RUN: Grep `UNVERIFIED` (case-insensitive) over `src/`, and `UNVERIFIED` over `ui/src`.
  - FOUND: producers `messages.py:210`, `threads.py:471`; reader `proactive.py:53`, `:270-272`. `social_verification.py:732` is a different text. `ui/src`: none.
  - HOLDS: yes.
- **A4. CLAIM:** no test expects a decimal run to be flagged or `captain` to be scanned.
  - RUN: Grep `scan_post\(` over `tests/`.
  - FOUND: every call in `test_ad529_contagion_firewall.py` uses `agent-1`; `test_bf934_s2_secondary_gates.py` posts as Kira (:494). No body in either holds a six-digit decimal run that the test expects to be flagged.
  - HOLDS: yes.
- **A5. CLAIM:** the Ward Room has no shared constant for the Captain's author id.
  - RUN: Grep `^_?CAPTAIN\w* = ` over `src/probos`.
  - FOUND: in `ward_room/` only `channels.py:18` `CAPTAIN_DM_KEY` (a DM channel-name key). Elsewhere private copies: `routers/wardroom.py:26`, `routers/mcp_servers.py:64`, `delegated_approvals.py:332` and others; a public `tools/message_receipts_tool.py:68` in a higher layer.
  - HOLDS: yes.
- **A6. CLAIM:** `hex_id_min_length` is read nowhere.
  - RUN: Grep `hex_id_min_length` over the repository (non-markdown).
  - FOUND: `config_models/crew.py:404`, `config/system.yaml:948`, `docs/development/config-facade-baseline.yaml:2014`, `tests/test_ad1270e2g_crew_models.py:155`.
  - HOLDS: yes.

## 18. Prior Art and Blind Spots

- **Internal: BF-922 (#1639)** changed BF-204's pattern on the output gate to need a letter, after live measurement (`tests/test_bf922_output_grounding.py:161-162`). Absorbed: the firewall now calls the same functions.
- **Internal: AD-529's spec** (`prompts/archive/ad-529-contagion-firewall.md:24`) says the firewall reuses BF-204's pattern. This change keeps that intent now that the pattern has moved.
- **Internal: the referent gate's letter lookahead** (`cognitive/referent_gate.py:48-50`, 7-40 characters) is a third shape with its own purpose (git and node referents). Considered, deferred: one id module for all three.
- **External:** skipped. This is ProbOS-specific plumbing with no outside analogue that BF-922 has not already measured. `docs/research/reference-projects.md` (date used 2026-12-07) lists no project on posting-boundary id grounding. The overdue rows (AG-UI: never; MCP Apps; Hermes Agent) are not relevant: considered, deferred.
- **Blind spots:**
  - The `system` author is scanned at the prior. The Ship's Computer's notices (AD-628i S2) post under it, and two drill or thread ids in one would label the notice. Follow-up.
  - A reply's context omits the thread's opening post, so an agent's reply that cites ids from the opening post is ungrounded. Follow-up.
  - The flag is body text. Every reader except `_as_read` sees it as the author's words. Moving it to metadata is a follow-up for agents' posts.
  - Check 2 (`_PHANTOM_THREAD_RE`) matches `thread #<digits>`. A citation such as "thread #12" by a mid-trust agent is still a phantom unless the thread holds it. Out of scope.
