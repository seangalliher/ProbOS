# AD-1441 S1: the dream's trust credit can be turned off, and the sources of trust can be counted

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31, after review round 1 (two P2 findings on the report, none on the dream): a `trust.db` that is a link is refused, and what the report changes and makes is stated exactly (2.2). S-1 and T-2 are as they were.
**Status:** drafted by reading. I ran no test and imported nothing: line numbers, expected results and the red cases of the mutants come from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2342 (part of #2076). **This change does not end it:** S2 follows after the Captain's count (section 9).
**Dependencies:** AD-1439 (#2344), BF-1179 (#2341). **Base:** commit `8b8e21507e921d1e7ff4f431e150541200cb55e3`, tree `9c3689adc0cdfc0af043d4d52ce7c8c3f17203df` (2026-12-31), the change of #2344, built and not merged when this was drafted. **Before building, verify the base:** `git rev-parse 8b8e21507^{tree}` gives that tree, and the main you build on contains this commit's change. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** AD-1441, given by the orchestrator (`scripts/ad_ceiling.py`: ceiling AD-1440). An enhancement, so an AD.
**Kind:** slice 1 of 2. One changed source file, one new script, one new test file, one changed test file, no setting and no changed default. **Size:** 3 edit blocks in `src/`, 1 in an existing test, 2 tracker blocks, 2 new files (one with 12 test functions, 28 cases).

Design: holds: `_consolidate_trust` is the one place where a dream credits or debits trust, and both of its calls take their weight from one setting each. A condition on that setting, at the call, covers every episode source without a list of sources.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

The Captain decided on 2026-12-30 that trust comes from checked results. A dream still credits an agent for any two episodes marked as successes, and most writers set that mark themselves. Setting `trust_boost` to 0 does not turn this off: the call is still made with weight 0. It then lengthens the run of like outcomes that dampens the next real credit, writes a row to the trust history, and marks the episodes as counted.

The issue also asks for a count of the trust sources an ordinary crew member can reach, before anything is turned off. Since AD-1439 the data is recorded, and nothing sums it up.

## 2. Decisions

### 2.1 Is the premise true, and how far does it reach

It holds, and it is wider than the issue says. The consult of 2026-12-31 (posted on #2342) lists the 21 credit calls and the episode sources. What S1 rests on:

| Claim | Evidence at the base (file, search string) |
|---|---|
| A dream never reads the source of an episode; it takes `success` as the writer set it | `cognitive/dreaming.py`: `def _consolidate_trust`, `all_success = all(` |
| Writers that set it to True without a check | `routers/thread_fanout.py`: `"source": "group_chat_fanout"`; `ward_room/threads.py` and `ward_room/messages.py`, each: `"intent": "ward_room_post"` and `"intent": "peer_repetition"` |
| An outcome of weight 0 is accepted like any other | `consensus/trust.py`: `state.consecutive_count += 1`, `effective_weight = outcome.weight * dampening_factor`; no test of the weight |
| "Counted" is a mark of the accepted outcome: `counted_episodes` go into the set in `_record_outcome_now`, and into `trust_counted_episodes` at the next save | `consensus/trust.py`: `self._counted_episodes.add(pair)`, `INSERT OR IGNORE INTO trust_counted_episodes` |
| The proactive credit already skips its call at 0 | `proactive.py`: `if trust_weight > 0:`, `if no_response_weight > 0:` |

**Where this differs from the consult.** (a) The condition is "above 0", not "different from 0": it is the form that `proactive.py` has, and a negative weight, which would lower a score for a success, is off too. (b) The report reads `trust.db` alone (2.2, question 2). (c) S2 touches more tests than the consult named (2.3).

### 2.2 The design

**Question 1: where the condition stands.** Ranked:

1. **Chosen: at the end of each of the two conditions in `_consolidate_trust`, on that side's own weight.** A side that is off makes no call, so there is no score change, no longer run, no row and no counted episode. The other side does not look at it.
2. In `record_outcome`, for every caller. It would change what a weight of 0 means for all 21 calls, and AD-1439 decided that an accepted outcome has a row.
3. An early return for the whole step. The two sides could not be apart.
4. A filter by episode source. The consult ruled it out: it leaves posts, echoes and 1:1 replies paid.

It stands last in the condition, so an engine whose stand-in settings are a mock is asked for a weight only when there is an outcome to record.

**What a skipped episode is afterwards: not counted.** If the weight goes above 0 again, such an episode can still count while it is among the recent ones that a dream reads (`replay_episode_count`, 50 by default). That is one late credit an agent for a dream, and it is the price of a reversal that needs no repair step. Marking skipped episodes instead would write to `trust.db` for a rule that is off.

**Question 2: what the report reads.** Ranked:

1. **Chosen: the outcome rows of `trust_history`, and no other store.** Since the first start on the version of #2344 an accepted outcome has a row there, with its source, weight and dampening, and the census pins that each of the 21 calls names its source. That is the count the issue asks for.
2. Also what was there before: `trust_outcome_receipts`, the decided rows of `capability_requests.db` and `skill_requests.db`, and `endorsements` in `ward_room.db`. **Left out.** The same kinds of event are rows of the history from its start, so they would be counted twice; they have no dampening, so their sums cannot stand beside the others; and three more stores mean three more schemas to keep in step. If the history alone is too short to decide on, that is a reason to wait, which the Captain's go is for.
3. The route `GET /api/agent/{agent_id}/trust-history`. One agent at a time, in pages, with the ship running.

**The guarantee, in one sentence:** the report changes no table, no row and no setting of the store, and makes no new file while the ship is stopped or running normally; for a running ship SQLite may refresh its index in the `-shm` file, as it does for every reader; and the report is not for the moments in which the ship starts or stops.

| Property | How |
|---|---|
| Changes no table, no row and no setting | SQLite's `mode=ro` address. T-1 compares the bytes of `trust.db` and of its `-wal` file. It does not compare those of the `-shm` file: that is SQLite's index of the WAL, it holds no row, and any reader may refresh it |
| Makes no new file while the ship is stopped or running normally | A reader of a WAL store may make the `-wal` and `-shm` files when they are absent (`storage/sqlite_factory.py`, BF-906). A ship that has started has a `-wal` file (the premise of T-1's `open` case). With none, the address adds `immutable=1`, which makes no file. With a `-wal` and no `-shm` (half a copy) the script refuses |
| The ship may be running or stopped | Both are cases of a test. **Not held:** a run at the moment the ship starts or stops, because the side files are looked for before SQLite opens the store. In a start the ship may begin to write to a store that is read as `immutable`, so the count may be wrong. In a stop SQLite may make the side files again, or leave them there; the rows are safe. The help says not to |
| A `trust.db` that is a link is refused, with exit status 2 | SQLite puts the side files beside the file that a link leads to on Linux, and beside the link on Windows (section 15). A script that looks in one of the two places can miss a `-wal` file, read the store as `immutable` and leave out rows without a word. ProbOS makes no such link. A link to the whole data folder is no problem: the side files are in that folder under both names |
| Counts only | Agent id, source, two counts, two sums, and how many failures the hard floor refused. No reference, no verifier, no text |
| Period | `--days`, 7 by default, up to 3,650, in wall time. A stop of the ship counts as time, and the report says so. BF-1018's conversion needs the vessel clock's ledger and changes no count |
| Last minute | Rows wait in memory for the next save, so a running ship's newest outcomes may be missing. The help says so |
| No table yet | Its own message and exit status 1. A store that cannot be read: 2 |

The script uses the standard library only. It prints, as `scripts/replay_approval_tiers.py` does: a script's output is its result, and the rule against `print` is for `src/`.

**Question 3: the census's text.** The reason in the dream's row says "it scores episode outcomes, not agreement". That is wrong for an echo of a peer's post. S1 corrects the reason (T-2). The row's class stays `own-measure`, and its count and the two `CREDIT_SOURCES` entries do not change; the class is S2's.

**Heavier designs left out:** a new setting (the three weights are the switch); a mark on each episode that says who checked it (every writer would change, and stored episodes would still have none); a dashboard or a route for the count (the Captain reads it once or twice); a copy of the store that the report then reads (three files copied one after the other from a running ship can be from three moments); `immutable=1` for a running ship too (SQLite would not read the `-wal` file, so the newest rows would be missing); following a link to its file (right on Linux, but on Windows it misses the `-wal` file of a ship that runs through the link).

### 2.3 Out of scope, and what S2 will touch

**S2 needs the Captain's count and go. Nothing of it is here.** It will touch:

- the three weights in `config/system.yaml`, `config/node-1.yaml`, `config/node-2.yaml` and the two models (`config.py`, `config_models/cognition.py`), with the config reference, the facade baseline and `tests/test_ad1270e2b_cognition_models.py`;
- `TRUST_RULES_VERSION` 2 with its line, `SHIPPED_RULES[2]`, and the class of two census rows;
- **tests that lean on the model's default of 0.1.** The helpers `_engine` in `tests/test_bf1179_each_episode_counts_toward_trust_once.py` and `_dream` in `tests/test_ad1439_trust_history.py` build `DreamingConfig()`; 27 other test files name it too, and I did not check which of them assert a trust score. S2 gives explicit weights to those that do. T-1 names its weights, so S2 leaves it alone.

S1 leaves all of these at the base, so S2 is a change of values, of the census and of tests, with no change of `dreaming.py` or `proactive.py`.

Also not here: the avatar's positive credit and the verifier roles' credit (recorded for #2333 in the plan on #2342); existing scores (#2345).

### 2.4 Consumers and tests

| Consumer | Effect |
|---|---|
| The report of a dream, `trust_adjustments`, and its readers (`emergent_detector.py`, `experience/panels.py`, `runtime.py`) | Counts recorded outcomes, as before. A side that is off adds nothing |
| The credit census | The two calls keep their place, source and weight text, so `CREDIT_SOURCES` and the count of 2 hold. One reason text changes (T-2) |
| The trust history | No row for a side that is off |
| #2345 | Under S2 a dream's success leaves no row, so what version 1 paid is told apart by the row's version |

**Read for this and unchanged:** the engines that tests build with a mock for settings (`test_ad568e_faithfulness_verification.py`, `test_ad1341_s5_continuous_promotion.py`, `test_ad1379_s2_idleness_is_reported_in_shadow.py`, `test_bf106_dreaming_di.py`): the first gives no episode with a success or a failure, the second and the third give a dream no episode, and the last only builds an engine. By reading, none is asked for a weight; G1 runs all four. `test_trust_concurrency.py` sets both weights to 0.5.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1, S-2, T-1 and T-2, subject `AD-1441 S1: the dream's trust credit can be turned off, and trust sources counted (#2342)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2342.`

**Hard stops (to the Architect):** a base whose tree is not the one in the header; a SEARCH that does not match exactly once; a case that differs from section 5; an existing test, other than T-2's file, that needs a change to pass.

### S-1: `src/probos/cognitive/dreaming.py` (3 blocks)

Base `:2772`, the end of the docstring of `_consolidate_trust`.

SEARCH:
```python
        This changes memory only: the trust network saves the scores and the counted episodes together.
```
REPLACE:
```python
        This changes memory only: the trust network saves the scores and the counted episodes together.

        AD-1441 (#2342): ``trust_boost`` or ``trust_penalty`` at 0 or below turns its own side off. No outcome is
        recorded then: the score stays, the run that dampens the next outcome does not grow, the history gets no row
        and the episodes stay uncounted.
```

Base `:2794`.

SEARCH:
```python
            if len(seen) > 1 and uncounted:
```
REPLACE:
```python
            if len(seen) > 1 and uncounted and self.config.trust_boost > 0:
```

Base `:2817`.

SEARCH:
```python
            if len(failed) > 1 and uncounted_failures:
```
REPLACE:
```python
            if len(failed) > 1 and uncounted_failures and self.config.trust_penalty > 0:
```

### S-2: new file `scripts/trust_sources_report.py`

```python
r"""AD-1441 (#2342): how many outcomes each source gave each agent, counted from the trust history.

    python scripts/trust_sources_report.py --data FOLDER [--days N]

FOLDER is the vessel's data folder: %LOCALAPPDATA%\ProbOS\data on Windows. The data folder of the repository is a decoy.

One store is read, trust.db, and in it the ``outcome`` rows of ``trust_history`` (AD-1439). For each agent and source:
how many successes and what they added to alpha, how many failures and what they added to beta (weight times dampening),
and how many failures the hard floor refused, which moved nothing. An agent id can be a device's or a peer ship's. No
reference, no verifier and no text is read.

The ship may be running or stopped, but do not run this while it starts or stops. A running ship writes its newest
outcomes with its next save, so the last minute may be missing. The period is wall time: a stop of the ship counts as
time.

No table, no row and no setting of the store is changed, and no new file is made while the ship is stopped or running
normally. For a running ship SQLite may refresh its index in trust.db-shm, as it does for every reader.

Exit status: 0 with a report; 1 when the store has no trust history yet; 2 when the store cannot be read, is a link, or
an argument is refused.
"""

from __future__ import annotations

import argparse
import contextlib
import sqlite3
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

STORE = "trust.db"
DEFAULT_DAYS = 7.0
MAX_DAYS = 3650.0
ALL_AGENTS = "(all)"
_SECONDS_IN_A_DAY = 86_400
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)

_KNOWN = "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'trust_history'"
_COUNTS = """
SELECT agent_id, source,
       SUM(success IS 1 AND floor_hit = 0),
       SUM(CASE WHEN success = 1 AND floor_hit = 0 THEN weight * dampening ELSE 0.0 END),
       SUM(success IS 0 AND floor_hit = 0),
       SUM(CASE WHEN success = 0 AND floor_hit = 0 THEN weight * dampening ELSE 0.0 END),
       SUM(floor_hit)
FROM trust_history
WHERE kind = 'outcome' AND at >= ?
GROUP BY agent_id, source
ORDER BY agent_id, source
"""


@dataclass(frozen=True, slots=True)
class SourceCount:
    """What one source gave one agent in the period."""

    agent_id: str
    source: str
    successes: int
    alpha_added: float
    failures: int
    beta_added: float
    refused: int


def store_uri(store: Path) -> str:
    """The SQLite address that reads ``store`` and changes no table, no row and no setting of it.

    A reader of a WAL store may make its ``-wal`` and ``-shm`` files when they are absent (BF-906). ``immutable=1``
    prevents that, and is safe only while nobody writes. A ship that has started has a ``-wal`` file, so it is used
    without one. With one, SQLite may refresh its index in the ``-shm`` file, as it does for every reader. The files are
    looked for before SQLite opens the store, so the address does not hold while the ship starts or stops.

    Raises ``FileNotFoundError`` for a ``-wal`` file without its ``-shm`` file (half a copy), and ``OSError`` for a
    link: SQLite puts these files beside the link's target on Linux and beside the link on Windows.
    """
    if store.is_symlink():
        raise OSError(f"{store.name} is a link, and its -wal file can be beside either name")
    address = store.absolute().as_uri()
    wal, shm = (store.with_name(store.name + ending) for ending in ("-wal", "-shm"))
    if not wal.exists():
        return f"{address}?mode=ro&immutable=1"
    if not shm.exists():
        raise FileNotFoundError(f"{shm.name} is not beside {wal.name}: copy the three files together")
    return f"{address}?mode=ro"


def read_counts(store: Path, since: float) -> tuple[float | None, list[SourceCount]] | None:
    """The time of the oldest row and the counts from ``since`` on; ``None`` when there is no trust history yet."""
    with contextlib.closing(sqlite3.connect(store_uri(store), uri=True)) as connection:
        known = connection.execute(_KNOWN).fetchone()
        if known is None:
            return None
        oldest = connection.execute("SELECT MIN(at) FROM trust_history").fetchone()[0]
        rows = connection.execute(_COUNTS, (since,)).fetchall()
    return oldest, [SourceCount(*row) for row in rows]


def totals(counts: list[SourceCount]) -> list[SourceCount]:
    """The same counts over all agents, one for each source."""
    by_source: dict[str, SourceCount] = {}
    for count in counts:
        held = by_source.get(count.source, SourceCount(ALL_AGENTS, count.source, 0, 0.0, 0, 0.0, 0))
        by_source[count.source] = SourceCount(
            agent_id=ALL_AGENTS,
            source=count.source,
            successes=held.successes + count.successes,
            alpha_added=held.alpha_added + count.alpha_added,
            failures=held.failures + count.failures,
            beta_added=held.beta_added + count.beta_added,
            refused=held.refused + count.refused,
        )
    return [by_source[source] for source in sorted(by_source)]


def _when(at: float) -> str:
    return (_EPOCH + timedelta(seconds=at)).strftime("%Y-%m-%d %H:%M UTC")


def render(store: Path, days: float, since: float, oldest: float | None, counts: list[SourceCount]) -> str:
    """The report as text."""
    lines = [
        f"trust sources in {store}",
        f"the last {days:g} days of wall time, from {_when(since)}",
        f"the trust history begins at {_when(oldest)}" if oldest is not None else "the trust history has no row yet",
        "",
    ]
    if not counts:
        lines.append("no outcome in this period")
        return "\n".join(lines)
    lines.append(
        f"{'agent':<44} {'source':<26} {'successes':>9} {'to alpha':>9} {'failures':>9} {'to beta':>9} {'refused':>8}"
    )
    for count in [*counts, *totals(counts)]:
        lines.append(
            f"{count.agent_id:<44} {count.source:<26} {count.successes:>9} {count.alpha_added:>9.3f} "
            f"{count.failures:>9} {count.beta_added:>9.3f} {count.refused:>8}"
        )
    return "\n".join(lines)


def _days(text: str) -> float:
    days = float(text)
    if not 0 < days <= MAX_DAYS:
        raise argparse.ArgumentTypeError(f"must be above 0 and at most {MAX_DAYS:g}")
    return days


def main(argv: list[str] | None = None, *, now: float | None = None) -> int:
    parser = argparse.ArgumentParser(description="AD-1441: count what gave each agent its trust; no row is changed")
    parser.add_argument(
        "--data", required=True, type=Path, metavar="FOLDER",
        help=r"the data folder of the vessel: %%LOCALAPPDATA%%\ProbOS\data on Windows; the repository's own data "
             "folder is a decoy",
    )
    parser.add_argument(
        "--days", type=_days, default=DEFAULT_DAYS, metavar="N",
        help="how far back to count, in days of wall time (default: %(default)g). Do not run this while the ship "
             "starts or stops; the last minute of a running ship may be missing",
    )
    args = parser.parse_args(argv)
    store = args.data / STORE
    if not store.is_file():
        print(f"trust_sources_report: there is no {STORE} in {args.data}; no file was made", file=sys.stderr)
        return 2
    since = (time.time() if now is None else now) - args.days * _SECONDS_IN_A_DAY
    try:
        found = read_counts(store, since)
    except (OSError, sqlite3.Error) as exc:
        print(f"trust_sources_report: {store} could not be read: {exc}", file=sys.stderr)
        return 2
    if found is None:
        print(f"{store} holds no trust history yet: it begins with the ship's first start on a version with AD-1439")
        return 1
    oldest, counts = found
    print(render(store, args.days, since, oldest, counts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

### T-1: new file `tests/test_ad1441_s1_dream_credit_off_and_counted.py`

```python
"""AD-1441 S1 (#2342): a dream's trust credit can be turned off by its weight, and the sources of trust can be counted.

Real: DreamingEngine, HebbianRouter, TrustNetwork (over a temporary trust.db where the file matters), and in one case
the proactive think and the Ward Room of tests/bf934_world.py. The report script is loaded inside the cases that use it,
so a tree without it fails those cases only. Every dream here is given its two weights by name. Nothing sleeps.
Outcomes of one test follow each other at once, so AD-558 dampens the second of a run to 0.75 and the third to 0.5.
"""

from __future__ import annotations

import functools
import importlib.util
import sys
import time
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import aiosqlite
import pytest

from probos.cognitive.dreaming import DreamingEngine
from probos.cognitive.episodic_mock import MockEpisodicMemory
from probos.config import DreamingConfig, ProactiveCognitiveConfig
from probos.consensus.trust import TrustNetwork
from probos.mesh.routing import HebbianRouter
from probos.types import Episode
from probos.ward_room.service import WardRoomService
from tests import bf934_world

AGENT = "agent-a"
OTHER = "agent-b"
LATER = 4_000_000_000.0  # an episode from after any start in these tests (BF-1179)
DAY = 86_400.0
_SCRIPT = Path(__file__).absolute().parents[1] / "scripts" / "trust_sources_report.py"

#: The outcome of a success as the writers of these episodes store it, cut to the keys that say which writer it was.
_SUCCESSES: dict[str, dict[str, Any]] = {
    "group_reply": {"intent": "direct_message", "session_type": "group", "source": "group_chat_fanout"},
    "ward_room_post": {"intent": "ward_room_post", "is_reply": False},
    "peer_echo": {"intent": "peer_repetition", "similarity": 0.8},
    "one_to_one": {"intent": "direct_message", "session_type": "1:1"},
    "agent_action": {"intent": "read_file"},
    "mcp_call": {"intent": "mcp_invoke", "kind": "mcp_invoke"},
}
_OBSERVATIONS = (
    "Coolant pressure in section four dropped by two percent overnight.",
    "Nobody has the late watch on Thursday, so someone should take it.",
)


def _episode(number: int, success: bool = True, **outcome: Any) -> Episode:
    return Episode(
        id=f"ep-{number}", timestamp=LATER, user_input=f"task {number}", agent_ids=[AGENT],
        outcomes=[{"intent": "read_file", **outcome, "success": success}],
    )


def _two_of_each() -> list[Episode]:
    return [_episode(1), _episode(2), _episode(3, success=False), _episode(4, success=False)]


async def _started(folder: Path) -> TrustNetwork:
    network = TrustNetwork(db_path=str(folder / "trust.db"))
    await network.start()
    return network


async def _dream(
    network: TrustNetwork, episodes: list[Episode], *, boost: float, penalty: float, path: str = "dream_cycle",
) -> int:
    """One dream over ``episodes`` with these two weights; the trust adjustments that it reports."""
    memory = MockEpisodicMemory(relevance_threshold=0.3)
    await memory.seed(episodes)
    config = DreamingConfig(trust_boost=boost, trust_penalty=penalty)
    engine = DreamingEngine(HebbianRouter(), network, memory, config)
    return (await getattr(engine, path)()).trust_adjustments


def _pair(network: TrustNetwork, agent: str = AGENT) -> tuple[float, float] | None:
    record = network.get_record(agent)
    return None if record is None else (record.alpha, record.beta)


def _state(network: TrustNetwork, episodes: list[Episode]) -> tuple[Any, ...]:
    """The score (None: no record), the length of the run that dampens the next outcome, and the uncounted episodes."""
    run = network.get_dampening_telemetry()["per_agent"].get(AGENT, {}).get("consecutive_count")
    return _pair(network), run, network.uncounted_episodes(AGENT, episodes)


async def _stored(folder: Path, sql: str) -> list[tuple[Any, ...]]:
    async with aiosqlite.connect(str(folder / "trust.db")) as reader:
        return [tuple(row) for row in await reader.execute_fetchall(sql)]


@pytest.mark.parametrize("writer", list(_SUCCESSES))
async def test_at_a_boost_of_zero_no_success_moves_anything(tmp_path: Path, writer: str) -> None:
    """Issue line 1, for a group reply and for the other writers of a success."""
    episodes = [_episode(number, **_SUCCESSES[writer]) for number in (1, 2)]
    network = await _started(tmp_path)
    try:
        adjustments = await _dream(network, episodes, boost=0.0, penalty=0.1)
        assert (adjustments, _state(network, episodes)) == (0, (None, None, ("ep-1", "ep-2")))
    finally:
        await network.stop()
    assert await _stored(tmp_path, "SELECT * FROM trust_history") == []
    assert await _stored(tmp_path, "SELECT * FROM trust_counted_episodes") == []


@pytest.mark.parametrize(
    ("boost", "penalty", "adjustments", "state"),
    [
        pytest.param(0.0, 0.1, 1, ((2.0, 2.1), 1, ("ep-1", "ep-2")), id="boost_off"),
        pytest.param(0.1, 0.0, 1, ((2.1, 2.0), 1, ("ep-3", "ep-4")), id="penalty_off"),
        pytest.param(0.0, 0.0, 0, (None, None, ("ep-1", "ep-2", "ep-3", "ep-4")), id="both_off"),
        pytest.param(-0.1, -0.1, 0, (None, None, ("ep-1", "ep-2", "ep-3", "ep-4")), id="both_negative"),
    ],
)
async def test_each_weight_turns_off_its_own_side_only(
    boost: float, penalty: float, adjustments: int, state: tuple[Any, ...],
) -> None:
    network = TrustNetwork()
    episodes = _two_of_each()

    assert await _dream(network, episodes, boost=boost, penalty=penalty) == adjustments
    assert _state(network, episodes) == state


@pytest.mark.parametrize("path", ["dream_cycle", "consolidate_for_shutdown"])
async def test_at_the_weights_in_force_a_dream_does_what_it_did(tmp_path: Path, path: str) -> None:
    """0.1 and 0.1, as config/system.yaml has them now; the credit census pins that it does."""
    episodes = _two_of_each()
    network = await _started(tmp_path)
    try:
        reported = [await _dream(network, episodes, boost=0.1, penalty=0.1, path=path) for _ in range(2)]
        assert (reported, _state(network, episodes)) == ([2, 0], ((2.1, 2.1), 1, ()))
    finally:
        await network.stop()
    assert await _stored(
        tmp_path, "SELECT source, success, weight, dampening FROM trust_history WHERE kind = 'outcome' ORDER BY seq",
    ) == [("dream_consolidation", 1, 0.1, 1.0), ("dream_consolidation", 0, 0.1, 1.0)]


async def test_a_checked_result_after_a_dream_counts_in_full() -> None:
    """Issue line 3: with the credit off, an approval gives what it gives an agent that never dreamed."""
    dreamed, undreamed = TrustNetwork(), TrustNetwork()
    await _dream(dreamed, [_episode(1), _episode(2)], boost=0.0, penalty=0.1)

    for network in (dreamed, undreamed):
        network.record_outcome(AGENT, True, source="capability_request")

    assert (_pair(dreamed), _pair(undreamed)) == ((3.0, 2.0), (3.0, 2.0))


async def test_a_posting_think_and_a_silent_one_leave_equal_trust_after_a_dream(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Issue line 2, from the think through the Ward Room and its episode to the dream, and to the next real credit."""
    memory = MockEpisodicMemory(relevance_threshold=0.3)
    monkeypatch.setattr(bf934_world, "WardRoomService", functools.partial(WardRoomService, episodic_memory=memory))
    async with bf934_world.world(tmp_path) as w:
        w.loop.set_config(ProactiveCognitiveConfig(
            trust_reward_weight=0.0, trust_no_response_weight=0.0, trust_duty_bonus=0.0,
        ))
        posting = bf934_world.thinker(w, _OBSERVATIONS[0]).id
        silent: SimpleNamespace = bf934_world.thinker(w, "[NO_RESPONSE]")
        silent.id, silent.agent_type, silent.callsign = w.ids["security_officer"], "security_officer", "Worf"
        for observation in _OBSERVATIONS:
            await bf934_world.think(w, bf934_world.thinker(w, observation))
            await bf934_world.think(w, silent)
        posts = await memory.recent(10)
        assert [(post.outcomes[0]["intent"], post.outcomes[0]["success"], post.agent_ids) for post in posts] == (
            [("ward_room_post", True, [posting])] * 2
        )  # premise: each post left an episode that a dream reads as a success, and silence left none

        network = w.rt.trust_network
        await _dream(network, posts, boost=0.0, penalty=0.0)
        for agent in (posting, silent.id):
            network.record_outcome(agent, True, source="capability_request")

        assert (_pair(network, posting), _pair(network, silent.id)) == ((3.0, 2.0), (3.0, 2.0))


# -- the report ----------------------------------------------------------------------------------------


@functools.cache
def _report() -> ModuleType:
    spec = importlib.util.spec_from_file_location("_ad1441_trust_sources_report", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _files(folder: Path) -> dict[str, bytes | None]:
    """Every path under ``folder`` with the bytes of its files, so a new file shows and so does a changed one.

    A ``-shm`` file is compared by its name only. It is SQLite's index of the WAL and holds no row; any reader may
    refresh it, and the report does not promise otherwise.
    """
    return {
        path.relative_to(folder).as_posix(): path.read_bytes() if path.is_file() and path.name[-4:] != "-shm" else None
        for path in folder.rglob("*")
    }


async def test_the_report_counts_each_agents_outcomes_by_source(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    network = await _started(tmp_path)
    try:
        network.record_outcome(
            AGENT, True, source="capability_request", episode_id="ep-private", verifier_id="peer-private",
        )
        for _ in range(2):
            network.record_outcome(AGENT, True, weight=0.1, source="proactive_think")
        network.record_outcome(AGENT, False, source="system_qa")
        network.create_with_prior(OTHER, 1.0, 30.0)
        network.record_outcome(OTHER, False, source="device")  # the hard floor refuses it
        network.record_outcome(OTHER, True, source="capability_request")
        await network.save()

        assert _report().main(["--data", str(tmp_path)]) == 0  # while the ship has the store open
    finally:
        await network.stop()

    out = capsys.readouterr().out
    assert [line.split() for line in out.splitlines() if line.startswith((AGENT, OTHER, "(all)"))] == [
        [AGENT, "capability_request", "1", "1.000", "0", "0.000", "0"],
        [AGENT, "proactive_think", "2", "0.125", "0", "0.000", "0"],
        [AGENT, "system_qa", "0", "0.000", "1", "1.000", "0"],
        [OTHER, "capability_request", "1", "1.000", "0", "0.000", "0"],
        [OTHER, "device", "0", "0.000", "0", "0.000", "1"],
        ["(all)", "capability_request", "2", "2.000", "0", "0.000", "0"],
        ["(all)", "device", "0", "0.000", "0", "0.000", "1"],
        ["(all)", "proactive_think", "2", "0.125", "0", "0.000", "0"],
        ["(all)", "system_qa", "0", "0.000", "1", "1.000", "0"],
    ]
    assert "private" not in out


@pytest.mark.parametrize("state", ["open", "stopped"])
async def test_the_report_changes_no_row_and_makes_no_new_file(tmp_path: Path, state: str) -> None:
    """The store and its WAL keep their bytes, and no path appears or goes, with the ship running or stopped."""
    network = await _started(tmp_path)
    try:
        network.record_outcome(AGENT, True, source="device")
        await network.save()
        if state == "stopped":
            await network.stop()
        before = _files(tmp_path)
        assert ("trust.db-wal" in before) is (state == "open")  # premise
        assert ("immutable=1" in _report().store_uri(tmp_path / "trust.db")) is (state == "stopped")

        assert _report().main(["--data", str(tmp_path)]) == 0

        assert _files(tmp_path) == before
    finally:
        await network.stop()


@pytest.mark.parametrize(
    ("state", "said"),
    [
        pytest.param("no_folder", "there is no trust.db in", id="no_folder"),
        pytest.param("no_store", "there is no trust.db in", id="no_store"),
        pytest.param("not_a_store", "could not be read", id="not_a_store"),
        pytest.param("half_copied", "trust.db-shm is not beside trust.db-wal", id="half_copied"),
        pytest.param("linked", "trust.db is a link", id="linked"),
    ],
)
async def test_a_store_that_cannot_be_read_is_named_and_nothing_is_made(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, state: str, said: str,
) -> None:
    data = tmp_path / "data"
    if state != "no_folder":
        data.mkdir()
    if state == "not_a_store":
        (data / "trust.db").write_bytes(b"x" * 4096)
    if state == "half_copied":
        live = tmp_path / "live"
        live.mkdir()
        network = await _started(live)
        try:
            for name in ("trust.db", "trust.db-wal"):
                (data / name).write_bytes((live / name).read_bytes())
        finally:
            await network.stop()
    if state == "linked":
        await (await _started(tmp_path)).stop()
        try:
            (data / "trust.db").symlink_to(tmp_path / "trust.db")
        except OSError:  # this host grants no link: a whole store in its place, and a link's answer to is_symlink
            (data / "trust.db").write_bytes((tmp_path / "trust.db").read_bytes())
            monkeypatch.setattr(Path, "is_symlink", lambda path: path.name == "trust.db")
    before = _files(tmp_path)

    assert _report().main(["--data", str(data)]) == 2

    assert said in capsys.readouterr().err
    assert _files(tmp_path) == before


async def test_a_store_without_a_history_says_so(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The store of a ship that has not started on a version with AD-1439."""
    async with aiosqlite.connect(str(tmp_path / "trust.db")) as old:
        await old.execute("CREATE TABLE trust_scores (agent_id TEXT PRIMARY KEY, alpha REAL, beta REAL, updated TEXT)")
        await old.commit()
    before = _files(tmp_path)

    assert _report().main(["--data", str(tmp_path)]) == 1

    assert "holds no trust history yet" in capsys.readouterr().out
    assert _files(tmp_path) == before


async def test_only_the_outcomes_of_the_period_are_counted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    network = await _started(tmp_path)
    network.record_outcome(AGENT, True, source="device")
    await network.stop()
    in_eight_days = time.time() + 8 * DAY

    empty: list[bool] = []
    for period in ([], ["--days", "9"]):  # without the argument: 7
        assert _report().main(["--data", str(tmp_path), *period], now=in_eight_days) == 0
        empty.append("no outcome in this period" in capsys.readouterr().out)

    assert empty == [True, False]


@pytest.mark.parametrize("days", [pytest.param("0", id="zero"), pytest.param("nan"), pytest.param("inf")])
def test_a_period_that_makes_no_sense_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], days: str,
) -> None:
    with pytest.raises(SystemExit) as refused:
        _report().main(["--data", str(tmp_path), "--days", days])

    assert refused.value.code == 2
    assert "argument --days" in capsys.readouterr().err


def test_the_help_names_the_vessels_folder_and_the_decoy(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as shown:
        _report().main(["--help"])

    assert shown.value.code == 0
    text = " ".join(capsys.readouterr().out.split())
    assert r"%LOCALAPPDATA%\ProbOS\data" in text and "decoy" in text
```

### T-2: `tests/test_ad1428_s2_credit_census.py` (1 block)

Base `:78-79`, the reason of the dream's row. Its count, its class, `CREDIT_SOURCES` and `SHIPPED_RULES` stay the base's.

SEARCH:
```python
        "_consolidate_trust: agents named in two or more all-success, or all-failed, episodes; it scores episode "
        "outcomes, not agreement"),
```
REPLACE:
```python
        "_consolidate_trust: agents named in two or more all-success, or all-failed, episodes, while the weight of "
        "that side is above 0. The outcome is what the episode's writer set, and an echo of a peer's post "
        "(peer_repetition) is written as a success, so the credit can follow agreement. AD-1441 S2 (#2342) is to turn "
        "the credit off and to give this row its class"),
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (base `:1-2`; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**AD-1441 S1 (YYYY-MM-DD), #2342 -- the dream's trust credit can be turned off, and the sources of trust can be counted.** Part of #2342, which stays open for S2. No weight changes.
- **Why.** Trust is meant to come from checked results. A dream credits any two episodes marked as successes, and most writers set that mark themselves. A weight of 0 did not turn it off: the call still dampened the next credit, wrote a history row and marked the episodes counted.
- **Change.** A dream records no success while `trust_boost` is 0 or below, and no failure while `trust_penalty` is. Each side has its own weight. Both stay at 0.1.
- **Report.** `scripts/trust_sources_report.py --data FOLDER [--days N]` counts, for each agent and source, the outcomes in the trust history and what they added. It reads `trust.db` only and prints no reference and no text. It changes no table, no row and no setting, and makes no new file while the ship is stopped or running normally; for a running ship SQLite may refresh its index in `trust.db-shm`, as it does for every reader. It is not to be run while the ship starts or stops.
- **Next.** The Captain runs the report on the ship. S2 sets the weights to 0 after the Captain's go, with version 2 of the scoring rules.
- **Shown by.** `tests/test_ad1441_s1_dream_credit_off_and_counted.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1441 -- a dream gives no trust for a success that nothing checked (YYYY-MM-DD, #2342)

**Decision.** The dream's success credit is turned off as a whole, not for a list of episode sources, and so is the credit for a proactive think. A result that something checks is credited where the check happens. This is done in two slices: S1 makes the weights of a dream real switches and changes no value; S2 sets the values, after the Captain has seen how often the other sources reach an ordinary crew member.

**What a weight of 0 means in a dream.** No outcome is recorded. The score, the dampening, the trust history and the set of counted episodes stay as they are. The boost and the penalty are separate. A weight below 0 is off too, as in the proactive loop.

**Reversal.** An episode that was skipped is not marked as counted. If a weight goes above 0 again, it can still count while it is among the recent episodes that a dream reads.

**The count.** `scripts/trust_sources_report.py` reads the outcome rows of the trust history and no other store. Older stores hold some of the same events without their dampening, and would count them twice. The report changes no table, no row and no setting, and makes no new file while the ship is stopped or running normally. For a running ship SQLite may refresh its index in `trust.db-shm`, as it does for every reader. The report is not to be run while the ship starts or stops, and it refuses a `trust.db` that is a link, because SQLite's side files can be beside either name.

**Rejected.** A filter on group replies (posts, echoes of a peer and 1:1 replies would stay paid); a list of checked sources (it would be empty today); a check mark on each episode (every writer would change, and stored episodes have none); a skip inside `record_outcome` (it would change what a weight of 0 means for every caller).

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1441_s1_dream_credit_off_and_counted.py -n 0 -q -rf` | 26 failed, 2 passed, none skipped (section 5) |
| R2 | C1 | the same | 28 passed, none skipped |
| R3 | C1 | `PY -m pytest tests/test_ad1428_s2_credit_census.py -n 0 -q` | all pass |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G4 of section 7 | all pass |

What the red cases of R1 fail on. **The dream (12 cases):** the base makes the call with weight 0 (or below), so it reports an adjustment too many, or the approval after the dream gives 0.75 in place of 1.0. **The report (14 cases):** the script is not there (`FileNotFoundError` when it is loaded). That says only that it is new. An import error in the file as a whole, or a failure on a line marked "premise", says nothing: stop, and bring the output to the Architect.

**No run on the vessel's data belongs to this build.** The report's first run on the ship is the Captain's.

## 5. Tests

| T-1 function | Cases | On the base | Issue line |
|---|---|---|---|
| `test_at_a_boost_of_zero_no_success_moves_anything` (`group_reply`, `ward_room_post`, `peer_echo`, `one_to_one`, `agent_action`, `mcp_call`) | 6 | **red** | 1 |
| `test_each_weight_turns_off_its_own_side_only` (`boost_off`, `penalty_off`, `both_off`, `both_negative`) | 4 | **red** | scope |
| `test_at_the_weights_in_force_a_dream_does_what_it_did` (`dream_cycle`, `consolidate_for_shutdown`) | 2 | green | none: no change in S1 |
| `test_a_checked_result_after_a_dream_counts_in_full` | 1 | **red** | 3 |
| `test_a_posting_think_and_a_silent_one_leave_equal_trust_after_a_dream` | 1 | **red** | 2 |
| `test_the_report_counts_each_agents_outcomes_by_source` | 1 | **red** | 4 |
| `test_the_report_changes_no_row_and_makes_no_new_file` (`open`, `stopped`) | 2 | **red** | 4 |
| `test_a_store_that_cannot_be_read_is_named_and_nothing_is_made` (`no_folder`, `no_store`, `not_a_store`, `half_copied`, `linked`) | 5 | **red** | 4 |
| `test_a_store_without_a_history_says_so` | 1 | **red** | 4 |
| `test_only_the_outcomes_of_the_period_are_counted` | 1 | **red** | 4 |
| `test_a_period_that_makes_no_sense_is_refused` (`zero`, `nan`, `inf`) | 3 | **red** | 4 |
| `test_the_help_names_the_vessels_folder_and_the_decoy` | 1 | **red** | 4 |

Twelve functions, 28 cases: 26 red and 2 green on the base, on every host. "No change at the weights in force" rests on the two green cases, on the census, which pins 0.1 and 0.1 in `config/system.yaml`, and on the existing tests of BF-1179.

**The chain crosses in one test.** The posting think goes through the real loop, the real Ward Room, the episode it stores and a real dream to the next approval. On the base its author is one outcome further into a run than the silent agent, so the approval gives 2.75 against 3.0.

**Traced by reading.** A first outcome has the factor 1.0, the second in the same direction 0.75, the third 0.5. Two thinks of 0.1 after an approval add 0.075 + 0.05 = 0.125. A failure after a success starts a new run, so its factor is 1.0. A score of 1/31 is under the hard floor of 0.05, so the failure is refused, and the success after it is the first of its run.

**The `linked` case on two kinds of host.** Where the host grants a link (Linux in CI), it is a real one to a whole store. Where it does not (this Windows host), a whole store stands at the second name and `Path.is_symlink` is made to answer as for a link. Both assert the same: exit status 2, the message, and no path or byte changed. So the case never skips. What it shows on this host is the refusal, not that a real link is recognized; CI shows that.

**The clock.** Nothing sleeps or polls. The period is moved by an argument of `main`.

**Not covered here:** a writer whose shape the six do not have (the code reads `success` only, so the writer makes no difference); the duty bonus at 0 (the same line of `proactive.py`, held by `test_zero_weight_skips_record` in `tests/test_proactive.py` for a think without a duty); a report while the ship starts or stops (the help says not to); what SQLite writes into the `-shm` file; what SQLite does with side files that an unclean stop left behind; a store with a second name that the script cannot see from the path it is given (a hard link, or a ship on Windows that runs through a link while the report is given the folder of the file). SQLite calls the use of two names undefined, and ProbOS makes none.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks. In the Red column a test without a case list means all its cases. All red names are in T-1's file; no existing test file is needed.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/cognitive/dreaming.py` | `and uncounted and self.config.trust_boost > 0:` | `and uncounted:` | `test_at_a_boost_of_zero_no_success_moves_anything`, `test_each_weight_turns_off_its_own_side_only` (`boost_off`, `both_off`, `both_negative`), `test_a_checked_result_after_a_dream_counts_in_full`, `test_a_posting_think_and_a_silent_one_leave_equal_trust_after_a_dream` |
| M2 | `src/probos/cognitive/dreaming.py` | `and uncounted_failures and self.config.trust_penalty > 0:` | `and uncounted_failures:` | `test_each_weight_turns_off_its_own_side_only` (`penalty_off`, `both_off`, `both_negative`) |
| M3 | `src/probos/cognitive/dreaming.py` | `self.config.trust_boost > 0` | `self.config.trust_boost != 0` | `test_each_weight_turns_off_its_own_side_only` (`both_negative`) |
| M4 | `src/probos/cognitive/dreaming.py` | `self.config.trust_penalty > 0` | `self.config.trust_penalty != 0` | `test_each_weight_turns_off_its_own_side_only` (`both_negative`) |
| M5 | `src/probos/cognitive/dreaming.py` | `self.config.trust_boost > 0` | `self.config.trust_penalty > 0` | `test_at_a_boost_of_zero_no_success_moves_anything`, `test_each_weight_turns_off_its_own_side_only` (`boost_off`, `penalty_off`), `test_a_checked_result_after_a_dream_counts_in_full` |
| M6 | `src/probos/cognitive/dreaming.py` | `self.config.trust_penalty > 0` | `self.config.trust_boost > 0` | `test_each_weight_turns_off_its_own_side_only` (`boost_off`, `penalty_off`) |
| M7 | `src/probos/cognitive/dreaming.py` | `self.config.trust_boost > 0` | `self.config.trust_boost > 0.1` | `test_at_the_weights_in_force_a_dream_does_what_it_did`, `test_each_weight_turns_off_its_own_side_only` (`penalty_off`) |
| M8 | `src/probos/cognitive/dreaming.py` | `self.config.trust_penalty > 0` | `self.config.trust_penalty > 0.1` | `test_at_the_weights_in_force_a_dream_does_what_it_did`, `test_each_weight_turns_off_its_own_side_only` (`boost_off`) |
| M9 | `src/probos/proactive.py` | `if trust_weight > 0:` | `if trust_weight >= 0:` | `test_a_posting_think_and_a_silent_one_leave_equal_trust_after_a_dream` |
| M10 | `scripts/trust_sources_report.py` | `success = 1 AND floor_hit = 0 THEN weight * dampening` | `success = 1 AND floor_hit = 0 THEN weight` | `test_the_report_counts_each_agents_outcomes_by_source` |
| M11 | `scripts/trust_sources_report.py` | `success = 0 AND floor_hit = 0 THEN weight * dampening` | `success = 0 THEN weight * dampening` | `test_the_report_counts_each_agents_outcomes_by_source` |
| M12 | `scripts/trust_sources_report.py` | `kind = 'outcome' AND at >= ?` | `at >= ?` | `test_the_report_counts_each_agents_outcomes_by_source` |
| M13 | `scripts/trust_sources_report.py` | `at >= ?` | `at < ?` | `test_the_report_counts_each_agents_outcomes_by_source`, `test_only_the_outcomes_of_the_period_are_counted` |
| M14 | `scripts/trust_sources_report.py` | `return f"{address}?mode=ro&immutable=1"` | `return f"{address}?mode=ro"` | `test_the_report_changes_no_row_and_makes_no_new_file` (`stopped`) |
| M15 | `scripts/trust_sources_report.py` | `return f"{address}?mode=ro"` | `return f"{address}?mode=ro&immutable=1"` | `test_the_report_counts_each_agents_outcomes_by_source`, `test_the_report_changes_no_row_and_makes_no_new_file` (`open`) |
| M16 | `scripts/trust_sources_report.py` | `if not shm.exists():` | `if False:` | `test_a_store_that_cannot_be_read_is_named_and_nothing_is_made` (`half_copied`) |
| M17 | `scripts/trust_sources_report.py` | `if not store.is_file():` | `if False:` | `test_a_store_that_cannot_be_read_is_named_and_nothing_is_made` (`no_folder`, `no_store`) |
| M18 | `scripts/trust_sources_report.py` | `if known is None:` | `if False:` | `test_a_store_without_a_history_says_so` |
| M19 | `scripts/trust_sources_report.py` | `if not 0 < days <= MAX_DAYS:` | `if not days <= MAX_DAYS:` | `test_a_period_that_makes_no_sense_is_refused` (`zero`) |
| M20 | `scripts/trust_sources_report.py` | `alpha_added=held.alpha_added + count.alpha_added,` | `alpha_added=count.alpha_added,` | `test_the_report_counts_each_agents_outcomes_by_source` |
| M21 | `scripts/trust_sources_report.py` | `%%LOCALAPPDATA%%` | `%LOCALAPPDATA%` | `test_the_help_names_the_vessels_folder_and_the_decoy` |
| M22 | `scripts/trust_sources_report.py` | `except (OSError, sqlite3.Error) as exc:` | `except OSError as exc:` | `test_a_store_that_cannot_be_read_is_named_and_nothing_is_made` (`not_a_store`) |
| M23 | `scripts/trust_sources_report.py` | `if store.is_symlink():` | `if False:` | `test_a_store_that_cannot_be_read_is_named_and_nothing_is_made` (`linked`) |
| control | `scripts/trust_sources_report.py` | `"""The report as text."""` | `"""The report."""` | `none` |

Twenty-three mutants and the control; none is slow, and each can turn red on a host that grants no link. The Red column is a reading: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder. **No mutant for T-2:** it changes a text that no test compares.

**Campaign of record:** one run, with C1's tree id and the sha256 of `dreaming.py`, `proactive.py`, S-2's file and T-1's file. **After review round 1:** the readings of M1 to M9 from the first campaign stand if `dreaming.py` and `proactive.py` have the same sha256 as then, because the revision changes no dream case of T-1 and no helper that one uses. M10 to M23 and the control are run on the new C1.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 dreams and trust | `test_ad1441_s1_dream_credit_off_and_counted`, `test_ad1428_s2_credit_census`, `test_ad1439_trust_history`, `test_bf1179_each_episode_counts_toward_trust_once`, `test_trust_concurrency`, `test_trust_dampening`, `test_dreaming`, `test_bf907_trust_identity`, `test_ad1156_plan_mode_learning`, `test_ad1156_plan_mode_scope`, `test_ad1326_dreaming_challenger`, `test_ad1326_challenger_e2e`, `test_reactive_proactive_triggers`, `test_emergent_detector`, `test_semantic_knowledge`, `test_issue2116_g1_dream_events`, `test_bf1170_agreement_earns_no_trust`, `test_ad959_shutdown_light_consolidation`, `test_bf924_compilation_trust`, `test_bf106_dreaming_di`, `test_ad568e_faithfulness_verification`, `test_ad1341_s5_continuous_promotion`, `test_ad1379_s2_idleness_is_reported_in_shadow`, `test_bf932_d1_dream_yields` |
| G2 the think cycle that T-1 runs | `test_proactive`, `test_bf934_s2_secondary_gates`, `test_ad1360_s2a_producers` |
| G3 tests that read `dreaming.py` or all of `src` as text | `test_ad593_pruning_acceleration`, `test_ad1340_s1_eviction`, `test_ad1326_config`, `test_ad1346_admission_file_write_census`, `test_ad1379_s1_a_skill_says_whether_it_was_exercised`, `test_bf1145_only_one_full_dream_runs_at_a_time`, `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_codebase_index`, `test_ad1391_s6_bf_corpus` |
| G4 tests that read the `scripts` or `tests` tree | `test_ad1344_constitution_write_refusal`, `test_bf911_protected_config_write_refusal`, `test_bf943_captain_document_write_refusal`, `test_ad1391_serial_pass`, `test_standing_orders_layout`, `test_ci_shard_pytest_plugin`, `test_run_test_gate`, `test_ad1356_replay_approval_tiers` |
| G5 ledger (C2) | `test_ad1184_ad_ledger` |

**How I searched.** By symbol: Grep in `tests` for `_consolidate_trust`, `trust_boost`, `trust_penalty`, `trust_adjustments`, and `DreamingEngine(`. By path: Grep in `tests` for `dreaming.py`, `cognitive/dreaming` and `trust_history.py`. By scan: Grep in `tests` for `rglob(` and `.glob(` (more than 100 files), and for `"scripts"` as an argument or in a list of folders. **Limit:** I read the hits by path one by one, and the files with a glob by name only. A scan of all of `src` that G3 lacks would show in the broad gate; add what `scripts/select_tests.py` names for the five paths of C1.

**What names the changed files.** `docs/development/architecture-baseline.yaml` lists `probos.cognitive.dreaming::DreamingEngine` for lines and methods already: unchanged. No configuration field changes.

**Repository checks:** `compileall`; `scripts/check_architecture_principles.py --check`; `scripts/check_seam_contracts.py --check`; `scripts/check_store_registry.py --check`; `scripts/check_config_facade.py`; `gen_ad_ledger.py --check` (C2). If a check says that a generated document is out of date, stop and report which.

**Reviewer's checklist (properties to verify).** (a) Each new condition reads the weight that its own call passes. (b) At 0.1 and 0.1 both conditions are the base's: nothing else in the function changed. (c) A side that is off reaches no method of the trust network that writes. (d) The report's SQL names no column that holds an id of an episode, a message or a verifier. (e) The address has `immutable=1` only without a `-wal` file, and a `trust.db` that is a link gets no address. (f) The script imports nothing from `probos` and runs no statement that writes; its text, the trackers and sections 8 and 9 promise what the guarantee of 2.2 says and no more. (g) T-2 changes a reason text and not a count, a class, a source or a rule. (h) Nothing of S2 is here (2.3).

## 8. Pull request paragraph

> **A dream's trust credit can now be turned off, and the Captain can count where trust comes from. No weight changes in this pull request.** A dream credits an agent for any two episodes marked as successes, and most writers set that mark themselves. Setting the weight to 0 did not turn this off: the call was still made, so it dampened the next real credit, wrote a history row and marked the episodes as counted. Now a dream records no success while `trust_boost` is 0 or below, and no failure while `trust_penalty` is, each on its own. Both stay at 0.1, where a dream does what it did.
>
> `scripts/trust_sources_report.py` counts, for each agent and source, the outcomes in the trust history over a period and what they added to the score. It reads `trust.db` only and prints no reference and no text. It changes no table, no row and no setting, and makes no new file while the ship is stopped or running normally. For a running ship SQLite may refresh its index in `trust.db-shm`, as it does for every reader. It is not to be run while the ship starts or stops, and it refuses a `trust.db` that is a link.
>
> The credit census says now that a dream's credit can follow agreement, because an echo of a peer's post is stored as a success. The second slice turns the credits off, after the Captain has seen the count.
>
> AD-1441 S1. Refs #2342.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> S1 is merged by pull request [number], merge commit [commit]. **Nothing has been turned off, and this issue stays open for S2.**
>
> - **A dream's credit has a working switch.** At `trust_boost` 0 a group reply, a post, an echo of a peer, a 1:1 reply, an agent's own report and a tool call change no score, no dampening, no history and no counted episode. `trust_penalty` is a switch of its own.
> - **With the weights at 0, a think that posts and one that stays silent leave trust equal,** also after a dream has read the post's episode, and a checked result then counts in full.
> - **The weights are what they were:** 0.1 and 0.1 for a dream, 0.1, 0.0 and 0.1 for a think.
>
> [read from R1] of the [read from R2] new cases failed before the change, and each of [read from R4] mutants turned the named tests red.
>
> **For the Captain: one count.** Start the ship on a version with this change and let it run. After at least 7 days of operation (a starting point, not a measured figure), run this in PowerShell from the repository. The ship may be running or stopped, but do not run this while it starts or stops. The report changes no table, no row and no setting, and makes no new file while the ship is stopped or running normally; for a running ship SQLite may refresh its index in `trust.db-shm`, as it does for every reader:
>
> ```powershell
> d:\ProbOS\.venv\Scripts\python.exe scripts\trust_sources_report.py --data "$env:LOCALAPPDATA\ProbOS\data" --days 7
> ```
>
> The days are wall time, so give more of them if the ship was stopped in between. The output has agent ids, source names and numbers. Post it here. The question it answers: do ordinary crew members get approvals (`capability_request`, `skill_request`), votes (`ward_room_endorsement`) or verified work (`crew_session_outcome`, `crew_synth`, `red_team_verification`), or almost only `dream_consolidation` and `proactive_think`?
>
> **Then two decisions for S2.** (A) Turn the credits off? The Architect recommends yes if ordinary crew show checked results, approvals or votes; if almost never, there should be more checked work first. (B) Should a dream still lower trust for failures that an agent reported itself? With the credit gone it could only lower trust. The Architect recommends 0 there too; it removes a negative signal, so it is the Captain's call.

## 10. Acceptance criteria

- [ ] **Issue line 1, at a boost of 0:** a group reply does not change its author's trust after a dream (T-1).
- [ ] **Issue line 2, at the three weights of a think at 0:** a posting think and a silent one leave trust equal (T-1).
- [ ] **Issue line 3:** a checked result still raises trust (T-1).
- [ ] **Issue line 4:** the count can be taken; it is posted by the Captain before S2.
- [ ] **Issue line 5:** no existing score is touched: at the weights in force a dream does what it did (T-1, the census).
- [ ] The report changes no table, no row and no setting, and makes no new file while the ship is stopped or running normally (T-1); it refuses a `trust.db` that is a link (T-1); its help says not to run it while the ship starts or stops.
- [ ] R1 to R5 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows five paths: this contract, one under `src/`, one under `scripts/`, two under `tests/`.
- [ ] The repository checks of section 7 and G5 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] #2342 stays open, with the comment of section 9.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 6 SEARCH/REPLACE blocks: 3 in `src/` (S-1 three), 1 in `tests/` (T-2 one) and 2 trackers (Q-GK1, Q-GK2). Two new files beside this contract (S-2, T-1). Paths: five in C1, four in C2, nine in all. Generated files in C1: none. Date placeholders 2 in the tracker blocks. T-1 12 functions, 28 cases (26 red, 2 green on the base; none skips); mutants 23 (M1 to M23), control 1, slow 0.

**Batching:** it needs #2344 merged first. It shares no file with #2338 except the trackers and the ledger pair.

## 11. What this does not change

Any weight or other default; any existing score; the scoring rules and their version; what a dream counts, and when, at the weights in force; every other step of a dream; the proactive loop; the 21 credit calls, their sources and weights; the class of any census row; the format of `trust.db`. The report changes no table, no row and no setting of the store that it reads; what it may refresh, and when it is not to be run, is in 2.2.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-31, commit `8b8e21507e921d1e7ff4f431e150541200cb55e3`, tree `9c3689adc0cdfc0af043d4d52ce7c8c3f17203df`)

Changed files were read with `git show` at that commit; `git diff --stat` between the worktree and the commit shows the other files named here as equal. 2.1 has five more claims with their evidence.

| Claim | Evidence (file, search string) |
|---|---|
| The three SEARCH texts of S-1 stand once | `cognitive/dreaming.py`, `grep -n -F` of each: `:2772`, `:2794`, `:2817` |
| T-2's two lines stand once | `tests/test_ad1428_s2_credit_census.py`, `grep -n -F`: `:78`, `:79` |
| The two weights are plain floats of 0.1 | `config_models/cognition.py`: `trust_boost: float = 0.1`, `trust_penalty: float = 0.1` |
| Two paths run the step | `cognitive/dreaming.py`: `trust_adjustments = self._consolidate_trust(episodes)`, `:436` and `:541` |
| The census pins the weight's text and the shipped values | the census: `("dream_consolidation", "self.config.trust_boost")`, `"dream": (0.1, 0.1)` |
| Columns and kinds of the history | `consensus/trust.py`: `CREATE TABLE IF NOT EXISTS trust_history`; `consensus/trust_history.py`: `TrustChangeKind = Literal[` |
| A crew-session outcome writes a row in the same table | `consensus/trust.py`: `[astuple(row) for row in plan.history]` |
| A refused failure has `floor_hit` and moved nothing | `consensus/trust.py`: `floor_hit=True,`, `history=self._history.draft(agent_id, "outcome", before, before` |
| The store is in WAL mode while the ship runs, and its start writes to it | `consensus/trust.py`: `PRAGMA journal_mode=WAL`, `executescript(_SCHEMA)` |
| A reader may make side files, measured in this repository | `storage/sqlite_factory.py`: `One side effect remains` |
| The store's name in the data folder; the ship hands SQLite this path as it is, so a link there would reach SQLite as a link | `runtime.py`: `db_path=str(self._data_dir / "trust.db")` |
| This host may refuse a link to a file, and the tests know it | `tests/test_bf944_pool_agents_read_policy.py`: `a symlink needs a privilege this host does not grant` |
| The dampening of a run and its public reading | `consensus/trust.py`: `def get_dampening_telemetry` |
| A think's post is an episode of its author, stored as a success | `ward_room/threads.py`: `"intent": "ward_room_post"`; `cognitive/episodic.py`: `if "[Ward Room]" in text` |
| The think cycle with a Ward Room that stores episodes is an existing pattern | `tests/test_ad1360_s2a_producers.py`: `functools.partial(WardRoomService, episodic_memory=memory)` |
| How the loop gets its weights | `proactive.py`: `def set_config(self, config: ProactiveCognitiveConfig` |
| A script opened and loaded in this way before | `scripts/replay_approval_tiers.py`: `?mode=ro`; `tests/test_ad1356_replay_approval_tiers.py`: `spec_from_file_location` |

**Existing names that hold one of the letter groups this contract avoids:** `contextlib.closing` in S-2 and `pytest.CaptureFixture` in T-1. Both are names of libraries.

## 14. Absence Verified (2026-12-31, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| The dream reaches the trust network in one method only | `grep -n` for `record_outcome` in `dreaming.py` at the base | two calls, `:2796` and `:2819`, both in `_consolidate_trust` | yes |
| Nobody else calls `_consolidate_trust` in the product | Grep `_consolidate_trust` in `src` | the definition and the two calls that section 13 names | yes |
| No test compares the census's reason text | Grep of `outcomes, not agreement` at the base's census | its own line only; `test_every_row_has_a_known_class_and_a_reason_and_only_social_links_are_social` asks for 40 characters | yes |
| AD-1441, the script and the test file are new names | Grep `trust_sources_report`, `AD-1441`, `ad1441` in `src`, `tests`, `scripts`, `docs`, `config`, `prompts` | no hit | yes |
| Nothing sums up the trust history today | Grep `trust_history` in the files changed by #2344 | the store, `read_history`, one route and the tests | yes |

**Not verified:** I ran nothing. I read no live data. That a stopped store read without `immutable=1` gets side files is BF-906's measurement, not mine; T-1 holds the address, and its `open` and `stopped` cases hold that no path appears. That a reader may refresh the `-shm` file, and where SQLite puts the side files of a link, come from SQLite's documentation and source, not from a run. That the think cycle runs for the silent security officer as it does for the science officer is a reading. The character of each red case and mutant is a reading.

## 15. Prior Art and Blind Spots

Two outside searches. **Adopted:** SQLite's own rule for a reader of a WAL store ([its WAL documentation](https://www.sqlite.org/wal.html)): the side files must be there, or be made, or the store be declared immutable; the script picks between the first and the third and avoids the second. **Read for the revision:** SQLite's [note on a file with two names](https://www.sqlite.org/howtocorrupt.html) (section 2.6: such use is undefined; the unix interface follows a symbolic link since 3.10.0) and its [Windows interface](https://github.com/sqlite/sqlite/blob/master/src/os_win.c) (`winFullPathnameNoMutex` asks `GetFullPathNameW` only, which does not follow a link). So neither the name given nor the file behind it is the right place on both systems, and the script refuses. **Background:** a [protocol for a knowledge base kept by several agents](https://arxiv.org/pdf/2606.00007) moves a beta reputation by accepted contributions and by votes that match the outcome, not by activity. The first half is what #2342 does. **Rejected** from it: a credit for voting with the final decision, which would reward agreement (#2076). From inside: BF-1179 (what counted means), AD-1439 (the history), AD-1428 (the census), BF-906 (readers of a WAL store), AD-1356 (a script for one reading by the Captain). `docs/research/reference-projects.md`: judged at 2026-12-31, no listed project was examined, because a search of it for trust and reputation names none; considered, deferred.

- **A dream that is only half on.** With the boost at 0 and the penalty at 0.1 a dream can only lower trust. S1 makes that state possible and does not ship it; it is decision B for the Captain.
- **A verified credit after a post counts more than today.** Once the credits are off, a post no longer uses up the full-strength place in the 300 s window. It is the point of the change, and it moves numbers.
- **The report shows what happened, not what could.** A source that no agent used in the period has no line. An agent without any outcome has none either, so the reader compares with the roster.
- **Agents that are no crew.** Devices and peer ships have trust records too. Their sources (`device`, `federation_outcome`) tell them apart.
- **The wrong folder.** The repository has a `data` folder of its own. The first line of the report repeats the path that was read, and the history's first time shows whether it is a living store.
