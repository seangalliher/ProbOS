# AD-1461: a report shows each score under other rules and after a recalibration

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-02, repair round 2, after the whole review of round 1
**What round 2 changed:** finding 1: the range counts refused failures, both ways; 2: names are escaped without loss, with the slot where a callsign does not tell members apart; 3: the opaque share is rounded down to a tenth of a percent; 9: a stored value that is no number to count with ends in exit 2; 5 to 8: statements of this contract are corrected; 4: recorded for #2333. The sweep after them added: `another` allows for rounding at a threshold, and a data folder with other letters than ASCII can be printed into a pipe.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-02, repair round 3, after the delta review of round 2
**What round 3 changed:** finding 10: the starting pair is carried as stored, not worked out again; 11: a slash or a comma inside a name is escaped, so each bare one is the report's own; 12: `another` is described as it is worked out, by the rank now; 13: the sentence on 100.0% is replaced, and a created record without an outcome is described and tested; 14: the cold start is in T-1's docstring. The sweep after them added: names of sources are escaped too; `unmatched` is a word of its own, because `unexplained` is also a kind of history row; and 2.2 states what rounding can do.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-02, repair round 4, after the delta review of round 3
**What round 4 changed:** two statements of this contract, and no script or test: finding 16, how the first line prints FOLDER (2.1); 17, the denominator in a hand calculation (section 5). Findings 15 and 18 are recorded for #2333.
**Status:** drafted by reading. I ran no test and imported nothing: expected results, line numbers and the red cases of the mutants come from reading and hand arithmetic. Section 4 is the orchestrator's to run. **Owning issue:** #2345. This is slice 1 ("compare in shadow"); the issue stays open for slice 2 (recalibrate, restore, the standing limit).
**Dependencies:** none of the stack. What the script reads is the same on main and in the trees of AD-1458 and BF-1210 (section 13). Only the two trackers and the ledger pair are shared. **The builder records the tree id of the base it finds first.** That base is allowed if each SEARCH matches once there. `:N` is a reading aid, a line of BF-1210's tree.
**Number:** AD-1461, from `scripts/ad_ceiling.py` (ceiling AD-1460, run again while drafting; section 14).
**Kind:** one slice. One new script and one new test file. No change in `src/`, no setting, route, table, dependency or model call, and no generated document in C1. **Size:** 0 edit blocks, 2 tracker blocks, 2 new files (the test file has 21 test functions, 41 cases).

Design: holds: `trust_history` has the weight and the dampening of each outcome, the crew are in `identity.db`, and the arithmetic of trust can be called without a ship (`TrustNetwork()`), so a script that only reads answers the issue's step 1 and shows what its step 2 would do.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

Trust is a pair, alpha and beta. Old credits have made some records so heavy that failures hardly move them, and some of those credits come from sources that the Captain has decided should not count (#2342). Before he changes the rules or recalibrates, he needs to see for each crew member what either would do. Nothing shows that today. `scripts/trust_sources_report.py` (AD-1441) counts what each source gave in a period, for every agent, without scores or ranks.

## 2. Decisions

### 2.1 A script, and what it prints

| Option | For | Against | Ruling |
|---|---|---|---|
| **A. A script that reads the data folder** | works with the ship stopped, running, on an older version, or on a copy; follows AD-1441's script, which the Captain already has to run for #2342 | its newest minute can be missing for a running ship | **chosen** |
| B. A read-only route | live scores | needs the ship up and on this version, a guard and a response model; S2 needs its own guarded route anyway | rejected now. S2 may call the same arithmetic |
| C. Both | | two outputs to keep equal, no second reader | rejected |

**Output:** text on stdout, three tables. Rejected: JSON (nothing reads it), and a file under `docs/` (it would hold the crew's scores in a public repository and need a generator check).

**What it reads.** In `trust.db`: `trust_scores` and `trust_history`. In `identity.db`: which slots hold a birth certificate, issued here or transferred in, and the callsign. That is the rule of `probos doctor` for who is crew (BF-906). The Knowledge Store's copy is not read: each save of `trust.db` by the flush and by a clean stop writes it too, and which of the two wins at a start is S2's problem (2.5). A score of a crew member that is no number to count with (an alpha or beta that is not above 0 and at most 1,000,000), or an outcome row after its split begins without a valid success, weight or dampening, ends the report with exit 2 and names the slot. A starting pair of that sort does not: the record is `unmatched` (2.2).

**Names.** A member is printed by its callsign, in ASCII and on one line: every other character, the backslash, the slash and the comma as a Python escape. A callsign that is blank, or that two members share (spaces around it do not count), is followed by `/` and the slot id, which is the key of `trust_scores`, escaped the same way. So each bare slash in a name was put there by the report, as was each bare comma in a list, and no two members are printed alike. Names of sources are escaped the same way. Ranked for the slash:

1. **Escape it inside the callsign (chosen):** one rule for every name, and it can be read back.
2. Add the slot also where a printed name happens to equal another: a second pass, and a name would depend on who else is aboard.
3. The slot id for everybody: long and rarely needed.

Rejected as before: `?` for every other letter, which makes two names one. Accepted: spaces inside a name stay, since the cells of a table are told apart by their column; and the first line prints FOLDER in the form that Python gives a path (on Windows with backslashes, and without one at the end of a folder's name), with only the letters outside ASCII escaped.

**What it leaves alone.** No table, row or setting of a store changes, and no file appears in the data folder while the ship is stopped or runs normally. Two things are outside that promise: SQLite may refresh the index of a running ship's WAL (`trust.db-shm`), and Python may keep its bytecode beside the sources.

### 2.2 The score under other rules (the full statement; other texts name only the act)

**The rule.** The credits of the named sources count 0. The default names are `dream_consolidation` and `proactive_think`, the two that decision A of #2342 would turn off. `--without` names others. `--penalties-too` leaves out the failures of the same sources as well, which is decision B of #2342.

**What can be split.** For each member the split begins after its newest history row that is not an outcome (baseline, created, restored, merged, unexplained). What the record held at that row is opaque, and the report prints its share. Three special cases:

| State | Share | Word in the report |
|---|---|---|
| the newest such row is `created` | 0%: the prior was there and no more, with or without an outcome since | created |
| the member has no row, or the store has no history table | 100% | none |
| the rows do not add up to the score, or the starting pair is no number to count with | 100% | unmatched |

Nothing is left out of an opaque part. **The share is printed rounded down to a tenth of a percent, so one credit of 0.1 is enough to leave 100.0%. At 100.0% the score "without" is the score now;** `least` can still be lower, by failures that the floor refused. Below 100.0% what the table says of the rows since the split begins holds, however small their part is: one credit of 0.1 can carry a rank. The third table is replaced by a line when no member has an outcome to split. The repeats of #2341 are all in opaque parts: the history began after that repair.

**The estimate.** Every other outcome counts as it was recorded: its weight times its dampening, or nothing if the hard floor refused it.

**Its error.** Dampening depends on how many outcomes of the same direction came in the same five minutes, refused ones among them, so without one outcome the others could have had another factor. The run, the clock of the process and the state of the cascade breaker are not stored. And the hard floor of 0.05 refuses a failure by the score of that moment, which would have been another one.

- **Direction.** With only credits left out, a real replay is as a rule at or above the estimate: runs of credits get shorter and count more, and two failures that a credit had parted become one run and count less. It is not always so: among other things, a run that crosses the five minutes, a record light enough for a cold start, or another state of the breaker can turn it round. With `--penalties-too` it can go either way.
- **Bound.** Under the shipped settings the factor of an accepted outcome is between 0.125 (the lowest step, 0.25, times 0.5 of a tripped breaker) and 1. So the report prints two more scores. `least`: the other credits at 0.125 and the other failures at 1, those that were refused among them. `most`: the other credits at 1, and the other failures that counted at 0.125, or at 0 if a replay could get down to the hard floor. A replay of the other outcomes from the same start is between the two, up to rounding.
- **Size, worked** (a record of 33 and 6, then three outcomes of full weight): estimates 0.8481, 0.8049 and 0.8537 against replays 0.8500, 0.8098 and 0.8528. So about 0.005 or less there. It goes by the weight of the outcomes that stay: a credit of 0.1 between the two failures of the second example leaves the same error.

**Rounding.** The starting pair is the stored one, to the last bit: with every outcome left out, the estimate and both bounds are exactly its score. What stays is added as one sum for each side, where the ship adds one outcome after the other, so a score or a bound can be off in its last digits. `another` allows 1e-9 for that, enough for millions of rows (one addition loses at most one part in 2 to the 53). `rank then` has no such allowance: it is the rank of the estimate as worked out. Every number is printed rounded, while a rank or a mark goes by the unrounded one. Where the opaque share is a whole tenth of a percent, rounding can print the tenth below.

The output calls it an estimate. **The column `another` compares the rank now with the ranks over the range, widened by 1e-9 at each end:**

| `another` | When |
|---|---|
| `certain` | the rank now is not among them |
| `possible` | the rank now is among them, and another one too |
| `-` | the rank now is the only one, or both bounds are the score now |

So a threshold near a bound matters only if it is an edge of the rank now. A Senior whose whole range is at 0.7 has lost the rank for `certain`, whichever side of 0.7 it is.

**Rejected:** no range and no `certain` whenever a refused failure stays. It needs the same count of them and tells the Captain less.

### 2.3 After a recalibration to N

N counts alpha plus beta, the prior included, as the issue's table does. A record above N is scaled to it with the ratio kept; a lighter one is not touched. Default 20, the issue's starting point. An N of 4 or less is refused: it is no more than the prior.

The report gives the weight of the record and its standard deviation ("certainty") before and after, and **how many failures of full weight cost the member its rank**: once for failures more than five minutes apart, and once for failures in one run, where dampening helps. Both are counted by the real `TrustNetwork`, so no formula is copied.

**The issue's figure needs one correction.** At N = 20 the record of 176 and 2 loses Senior after **four** separate failures, not about three (3.27 units are needed), and after eight in one run.

**Rank edges.** `Rank.from_trust` uses `>=`, so a score that is exactly 0.5, 0.7 or 0.85 can lose its rank to one step of rounding. The report marks a score within 1e-9 of an edge, and says `MOVES` if the rounding of its own scaling would move a rank. S2 has to exclude that; S1 only shows it.

### 2.4 Who reads certainty

This is the list that the issue asks for. **The report does not simulate these readers:** N = 20 is above two of their thresholds (4 and 8) and on the third (the cold start), and the rest are displays or a comparison with all other agents. S2 inherits the list.

| Reader (`src/probos/`) | What it does with it | At N |
|---|---|---|
| `consensus/trust.py:566` | below 20 in total a repeated outcome counts at least half | N under 20 puts each scaled record into this cold start. At 20 rounding decides the side, until the next outcome. A first failure of full weight counts the same on both sides |
| `consensus/trust.py:654` | a move above 0.15 counts toward the cascade breaker | one full failure moves a high score that far only when N is under about 5.6 |
| `consensus/trust.py:1505-1509` | an identity merge refuses a source below the prior | a scaled beta is below 2.0 as a rule (176 and 2 become 19.78 and 0.22), so such a record is refused as a source |
| `consensus/trust.py:1621-1724` | transitive trust asks for `observations > 0` | N above 4 keeps it; no caller in `src/` |
| `agents/medical/vitals_monitor.py:102` | `observations <= 0` is a newcomer and no outlier, unless its score is at the hard floor | N above 4 keeps it |
| `cognitive/emergent_detector.py:764-766` | fewer than 8 in total: the agent is left out of the check of its distance from all others; the "hyperactive" check and the change-point check go on | N under 8 takes each scaled record out of that one check |
| `cognitive/emergent_detector.py:853-863` | "hyperactive": more evidence than the mean of all agents plus two deviations | changes for everybody when some records are scaled |
| `cognitive/introspective_telemetry.py:134-135`, `:347-350` | tells an agent its own observations and uncertainty | the crew will see it: S2 must tell them |
| `cognitive/sub_tasks/query.py:171` | hands `summary()`, with both, to a chain step that asks for it | display |
| `routers/counselor.py:603` | the raw record in the counselor's read | display |
| `cognitive/cross_agent_recall.py:169` | carries a peer's raw pair; no code in `src/` reads the two fields | none |
| `experience/panels.py:438-439` | a table; `render_trust_panel` has no caller in `src/` | none |

Not new readers: the outcome path itself (a lighter record moves faster, which is the aim), `_validate_outcome_snapshot` (a pair above zero), and those that use only the mean (`turn_cost.py`, `tiered_knowledge.py`, `working_memory.py`, and in the HXI `ClinicalPanel.tsx:153-163`, which today does not get a pair that it accepts: 9a, R2).

### 2.5 What S1 meets, and what S2 inherits

| Acceptance line of #2345 | Here |
|---|---|
| The shadow report changes no score | **met**, with a test |
| A recalibration keeps every score and rank | S2. The arithmetic of the score is tested here |
| Restoring the snapshot | S2 |
| A run of failures lowers a long record in a stated number of steps | S2. The numbers are shown and tested here, on a record that is scaled in memory |
| Nothing runs without the Captain's approval | S2. S1 has nothing to approve |

**For S2 to decide, and not decided here:** what counts as approval, and whether it is tied to a digest of the scores (the report prints none); whose records are scaled, the crew's or all; the standing limit; the words for the crew.

**For S2 to know:**

1. **One formula.** `recalibrated` is a pure function in the script. S2 moves it into `src/probos/consensus/` and lets the script import it, so that what the Captain saw is what runs.
2. **A start can undo a recalibration:** warm boot puts the Knowledge Store's copy over `trust.db` (`warm_boot.py:91-98`), and `save_and_copy` logs a failed save and returns (`consensus/trust.py:1462-1470`), so its caller does not learn of it.
3. **A history row of a new kind** makes all that the record held at that row opaque for this report, by the rule of 2.2; the split begins again after it. If the split should survive, S2 has to say how the parts are scaled.
4. **The pattern to follow** is `merge_identity_records`: the lock, the in-flight mark, a snapshot and the scores in one transaction.
5. **The dampening tests** are in `tests/test_trust_dampening.py`.

### 2.6 What the Captain does

1. In PowerShell, from the repository, with the ship stopped or running, but not while it starts or stops:

   ```powershell
   d:\ProbOS\.venv\Scripts\python.exe scripts\trust_shadow_report.py --data "$env:LOCALAPPDATA\ProbOS\data"
   ```

2. **Table 1** says what turning the two credits off would have done so far. Look at `another` and at `opaque` first: at 100.0% no outcome that the report can split has moved that member's score yet. Below it, `another` is about what came since the date in `since`.
3. **Table 2** says what N does. Run it again with `--limit 30` and `--limit 50` and compare. Two questions choose N: how many separate checked failures should cost a good officer the rank (`apart`), and how many in one bad session should not (`in a run`).
4. S2 will ask him for N, for his go on each run, and whether a standing limit should hold afterwards.

For the heaviest record of the issue (176 and 2) and a light Senior (22.4 and 2), as `apart` / `in a run`:

| Record | now | N = 20 | N = 30 | N = 50 | N = 100 |
|---|---|---|---|---|---|
| 176 and 2 (0.99) | 30 / 111 | 4 / 8 | 5 / 14 | 9 / 27 | 17 / 60 |
| 22.4 and 2 (0.92) | 2 / 3 | 2 / 2 | untouched | untouched | untouched |

So N matters most for the heavy records, and a member just above an edge is at risk with any N.

### 2.7 Rejected, each heavier than the issue needs

- **A replay from the recorded times.** It would need the dampening state and the breaker of every agent, and the opaque start stays opaque.
- **Raising the rules version or adding a setting for the new rules.** That belongs to #2342 S2.
- **The split by source before a restored or merged row.** Both are rare, and after them the older rows are not a part of the score for sure.

## 3. Implementation

In the commands, `PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 and T-1, subject `AD-1461: a report shows each score under other rules and after a recalibration (#2345)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2345.`

**Generated documents of C1:** none.

**Text that the stack and this contract both touch:** the top of `PROGRESS.md`, the top of Era V in `DECISIONS.md`, and the ledger pair, which is generated again on the final base. Nothing else. `tests/test_ad1270e1_config_facade.py` is not touched.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test that needs a change to pass; a generated document that changes in C1.

### S-1: new file `scripts/trust_shadow_report.py`

```python
r"""AD-1461 (#2345): what other rules, or a recalibration, would make of each crew member's trust. No score is changed.

    python scripts/trust_shadow_report.py --data FOLDER [--without SOURCE ...] [--penalties-too] [--limit N]

FOLDER is the vessel's data folder: %LOCALAPPDATA%\ProbOS\data on Windows. The data folder of the repository is a decoy.
The ship may be running or stopped, but do not run this while it starts or stops. The last minute of a running ship may
be missing.

Two stores are read: trust.db (the scores, and the history of AD-1439) and identity.db (who is crew, and the callsigns).
No table, no row and no setting of a store is changed, and no new file is made in FOLDER while the ship is stopped or
running normally. For a running ship SQLite may refresh its index in trust.db-shm, as it does for every reader.

Table 1, other rules: the credits of the named sources count 0. That is an estimate: every other outcome counts as it
was recorded, its weight times its dampening, and a failure that the hard floor refused counts 0. In a real replay that
could have been otherwise. ``least`` and ``most`` are the bounds of a replay under the shipped settings, up to rounding.
What a member held at its newest history row that is no outcome cannot be split by source. It is the opaque share, and
nothing is left out of it.

Table 2, a recalibration: a record of more than N observations, the prior among them, is scaled to N with the ratio
kept. Table 3: what each source gave since the split begins.

Exit status: 0 with a report; 2 when a store is missing or cannot be read, when a score of a crew member or an outcome
since its split begins is no number to count with, or when an argument is refused.
"""

from __future__ import annotations

import argparse
import contextlib
import importlib.util
import math
import sqlite3
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

_ROOT = Path(__file__).absolute().parents[1]
if str(_ROOT / "src") not in sys.path:  # the rules of this checkout, whatever the environment has installed
    sys.path.insert(0, str(_ROOT / "src"))

from probos.config import TRUST_COMMANDER, TRUST_LIEUTENANT, TRUST_SENIOR, TrustDampeningConfig  # noqa: E402
from probos.consensus.trust import TrustNetwork, TrustRecord  # noqa: E402
from probos.crew_profile import Rank  # noqa: E402

STORE = "trust.db"
IDENTITY = "identity.db"
#: The two credits that decision A of #2342 would turn off.
RULE = ("dream_consolidation", "proactive_think")
DEFAULT_LIMIT = 20.0
MIN_LIMIT = 4.0  # the prior alone
MAX_LIMIT = 1_000_000.0  # and the most of an alpha or a beta that is read: failures are counted one by one

_IN_A_RUN = TrustDampeningConfig()
_APART = TrustDampeningConfig(dampening_geometric_factors=(1.0,))
_LEAST = min(_IN_A_RUN.dampening_geometric_factors) * _IN_A_RUN.cascade_global_dampening
_EDGES = (TRUST_LIEUTENANT, TRUST_COMMANDER, TRUST_SENIOR)
_ON_AN_EDGE = 1e-9
_SAME = 1e-6
_RANKS = list(Rank)

_CREW = """
SELECT s.slot_id, c.callsign
FROM slot_mappings AS s
JOIN (
    SELECT agent_uuid, callsign FROM birth_certificates
    UNION SELECT agent_uuid, callsign FROM foreign_birth_certificates
) AS c ON c.agent_uuid = s.agent_uuid
ORDER BY c.callsign, s.slot_id
"""
_SCORES = "SELECT agent_id, alpha, beta FROM trust_scores"
_KNOWN = "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'trust_history'"
_BEGINS = """
SELECT agent_id, kind, strftime('%Y-%m-%d', at, 'unixepoch'), alpha_after, beta_after
FROM trust_history
WHERE seq IN (SELECT MAX(seq) FROM trust_history WHERE kind <> 'outcome' GROUP BY agent_id)
"""
#: The second column counts the rows that hold no numbers to count with. SQLite sorts a text above every number.
_OUTCOMES = """
WITH begins AS (SELECT agent_id, MAX(seq) AS seq FROM trust_history WHERE kind <> 'outcome' GROUP BY agent_id)
SELECT h.agent_id,
       SUM((h.success IN (0, 1) AND h.weight BETWEEN 0 AND 1e6 AND h.dampening BETWEEN 0 AND 1) IS NOT 1),
       h.source,
       SUM(h.success = 1),
       SUM(CASE WHEN h.success = 1 THEN h.weight * h.dampening ELSE 0.0 END),
       SUM(CASE WHEN h.success = 1 THEN h.weight ELSE 0.0 END),
       SUM(h.success = 0 AND h.floor_hit = 0),
       SUM(CASE WHEN h.success = 0 AND h.floor_hit = 0 THEN h.weight * h.dampening ELSE 0.0 END),
       SUM(CASE WHEN h.success = 0 AND h.floor_hit = 0 THEN h.weight ELSE 0.0 END),
       SUM(h.success = 0 AND h.floor_hit <> 0),
       SUM(CASE WHEN h.success = 0 AND h.floor_hit <> 0 THEN h.weight ELSE 0.0 END)
FROM trust_history AS h
JOIN begins AS b ON b.agent_id = h.agent_id AND h.seq > b.seq
WHERE h.kind = 'outcome'
GROUP BY h.agent_id, h.source
ORDER BY h.agent_id, h.source
"""


@dataclass(frozen=True, slots=True)
class SourceSum:
    """What one source gave one member since the split begins. A weight is the sum before the dampening."""

    source: str
    credits: int
    alpha: float
    alpha_weight: float
    penalties: int
    beta: float
    beta_weight: float
    refused: int  # failures at the hard floor, which moved nothing
    refused_weight: float


@dataclass(frozen=True, slots=True)
class Member:
    """One crew member: the record now, and where its split by source begins."""

    name: str
    record: TrustRecord
    begin: str  # the kind of that history row; none: no row; unmatched: the rows do not lead to the score
    since: str | None  # a UTC date
    start: tuple[float, float]  # the alpha and beta stored in that row; without a split, those of the record
    opaque: float  # the share of the record that cannot be split
    outcomes: tuple[SourceSum, ...]


@dataclass(frozen=True, slots=True)
class Estimate:
    score: float
    low: float
    high: float


def _sources_report() -> ModuleType:
    """``trust_sources_report.py`` by its path, for its ``store_uri``: with ``-P`` a plain import does not find it."""
    name = "_trust_sources_of_the_shadow_report"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, _ROOT / "scripts" / "trust_sources_report.py")
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module  # before it runs: its dataclasses look their module up here
        spec.loader.exec_module(module)
    return sys.modules[name]


def _usable(*values: object) -> bool:
    """Whether these can be an alpha and a beta. A store can hold a zero, an infinity, a text or nothing there."""
    return all(isinstance(value, (int, float)) and 0 < value <= MAX_LIMIT for value in values)


def _shown(text: str) -> str:
    """A name in ASCII and on one line. What is escaped can be read back, so two names never become one.

    A slash and a comma are escaped too: a bare one in a printed name or list is put there by this report.
    """
    return text.encode("unicode_escape").decode().replace("/", r"\x2f").replace(",", r"\x2c")


def _member(
    name: str, record: TrustRecord, begin: tuple[str, str | None, Any, Any] | None, outcomes: tuple[SourceSum, ...],
) -> Member:
    now = (record.alpha, record.beta)
    if begin is None:
        return Member(name, record, "none", None, now, 1.0, ())
    kind, at, alpha, beta = begin
    if not _usable(alpha, beta) or not (
        math.isclose(alpha + math.fsum(s.alpha for s in outcomes), record.alpha, abs_tol=_SAME)
        and math.isclose(beta + math.fsum(s.beta for s in outcomes), record.beta, abs_tol=_SAME)
    ):
        return Member(name, record, "unmatched", None, now, 1.0, ())
    opaque = 0.0 if kind == "created" else (alpha + beta) / (record.alpha + record.beta)
    return Member(name, record, kind, at, (alpha, beta), opaque, outcomes)


def read_members(data: Path) -> tuple[list[Member], list[str]]:
    """The crew members with a trust record, by callsign, and the callsigns of those without one.

    trust.db keeps a WAL, so it is opened as AD-1441's report opens it. identity.db keeps none: a read-only reader makes
    no file there, and waits while the ship writes. Raises ``sqlite3.DataError`` for a score of a crew member, or an
    outcome since its split begins, that is no number to count with.
    """
    address = f"{(data / IDENTITY).absolute().as_uri()}?mode=ro"
    with contextlib.closing(sqlite3.connect(address, uri=True)) as identity:
        crew = dict(identity.execute(_CREW).fetchall())
    outcomes: dict[str, list[SourceSum]] = {}
    with contextlib.closing(sqlite3.connect(_sources_report().store_uri(data / STORE), uri=True)) as trust:
        trust.execute("BEGIN")  # a running ship saves: the scores and the rows that explain them are of one moment
        scores = {agent_id: (alpha, beta) for agent_id, alpha, beta in trust.execute(_SCORES)}
        recorded = trust.execute(_KNOWN).fetchone() is not None
        begins = {agent_id: tuple(rest) for agent_id, *rest in trust.execute(_BEGINS)} if recorded else {}
        for agent_id, malformed, *sums in trust.execute(_OUTCOMES) if recorded else ():
            if malformed and agent_id in crew:
                raise sqlite3.DataError(f"an outcome of {agent_id} in trust_history holds no usable numbers")
            outcomes.setdefault(agent_id, []).append(SourceSum(*sums))
    names = Counter(callsign.strip() for callsign in crew.values())
    members: list[Member] = []
    without_record: list[str] = []
    for agent_id, callsign in crew.items():
        key = callsign.strip()
        name = _shown(key) if key and names[key] == 1 else f"{_shown(key)}/{_shown(agent_id)}"  # or with the slot
        if agent_id in scores:
            if not _usable(*scores[agent_id]):
                raise sqlite3.DataError(f"the alpha and beta of {agent_id} in trust_scores are no usable numbers")
            record = TrustRecord(agent_id, *scores[agent_id])
            members.append(_member(name, record, begins.get(agent_id), tuple(outcomes.get(agent_id, ()))))
        else:
            without_record.append(name)
    return members, without_record


def without(member: Member, sources: Sequence[str], penalties_too: bool) -> Estimate:
    """The score if the credits of ``sources``, and with ``penalties_too`` their failures, had counted nothing.

    A refused failure moved nothing and still broke a run, so leaving one out can change what the others count. One that
    stays can count in a replay, and a failure that counted can be refused once a replay gets down to the floor.
    """
    named = [s for s in member.outcomes if s.source in sources]
    if not any(s.credits or (penalties_too and (s.penalties or s.refused)) for s in named):
        return Estimate(member.record.score, member.record.score, member.record.score)
    good = [s for s in member.outcomes if s.source not in sources]
    bad = good if penalties_too else member.outcomes
    alpha, beta = member.start  # as stored: the record less its outcomes is not it to the last bit

    def score(more_alpha: float, more_beta: float) -> float:
        return TrustRecord(member.record.agent_id, alpha + more_alpha, beta + more_beta).score

    credits, penalties = math.fsum(s.alpha_weight for s in good), math.fsum(s.beta_weight for s in bad)
    refused = math.fsum(s.refused_weight for s in bad)
    lowest = score(0.0, penalties + refused)  # that a replay can get to on its way
    sunk = lowest <= _IN_A_RUN.hard_trust_floor + _ON_AN_EDGE
    return Estimate(
        score(math.fsum(s.alpha for s in good), math.fsum(s.beta for s in bad)),
        low=score(credits * _LEAST, penalties + refused),
        high=score(credits, penalties * (0.0 if sunk else _LEAST)),
    )


def recalibrated(alpha: float, beta: float, limit: float) -> tuple[float, float]:
    """The pair scaled to ``limit`` observations, the prior among them; a pair that is no heavier is returned as it is.

    The ratio is kept up to rounding, and rounding can move a score that is a threshold of a rank.
    """
    total = alpha + beta
    if total <= limit:
        return alpha, beta
    return alpha * limit / total, beta * limit / total


def failures_to_lose_rank(record: TrustRecord, settings: TrustDampeningConfig) -> int | None:
    """How many failures of full weight, one directly after the other, cost the rank. ``None`` for the lowest rank."""
    rank = Rank.from_trust(record.score)
    if rank is Rank.ENSIGN:
        return None
    network = TrustNetwork(dampening_config=settings)  # without a store, and nobody else in it: no breaker trips
    network.create_with_prior(record.agent_id, record.alpha, record.beta)
    count = 0
    while Rank.from_trust(network.get_score(record.agent_id)) is rank:
        network.record_outcome(record.agent_id, False)
        count += 1
    return count


def _failures(record: TrustRecord, settings: TrustDampeningConfig) -> str:
    count = failures_to_lose_rank(record, settings)
    return "-" if count is None else str(count)


def _another_rank(now: float, estimate: Estimate) -> str:
    """The rank now against the ranks over the range: not among them, one of them, or the only one."""
    if estimate.low == now == estimate.high:
        return "-"
    bounds = (estimate.low - _ON_AN_EDGE, estimate.high + _ON_AN_EDGE)  # rounding may have moved each of them
    rank, low, high = (_RANKS.index(Rank.from_trust(score)) for score in (now, *bounds))
    if low == rank == high:
        return "-"
    return "possible" if low <= rank <= high else "certain"


def _note(record: TrustRecord, then: TrustRecord) -> str:
    notes = ["untouched"] if (then.alpha, then.beta) == (record.alpha, record.beta) else []
    if any(abs(record.score - edge) <= _ON_AN_EDGE for edge in _EDGES):
        notes.append("edge")
    if Rank.from_trust(then.score) is not Rank.from_trust(record.score):
        notes.append("MOVES")
    return ",".join(notes) or "-"


def _table(rows: list[tuple[str, ...]]) -> list[str]:
    widths = [max(map(len, cells)) for cells in zip(*rows, strict=True)]
    return ["  ".join(cell.ljust(width) for cell, width in zip(row, widths, strict=True)).rstrip() for row in rows]


def render(
    data: Path, members: list[Member], without_record: list[str], sources: Sequence[str], penalties_too: bool,
    limit: float,
) -> str:
    """The report as text."""
    rules = [(
        "member", "score", "rank", "without", "least", "most", "rank then", "another", "opaque", "split from", "since",
    )]
    lighter = [("member", "total", "then", "+-", "then", "apart", "then", "in a run", "then", "note")]
    given = [("member", "source", "credits", "to alpha", "penalties", "to beta", "refused", "left out")]
    named = [_shown(source) for source in sources]
    for member in members:
        record = member.record
        estimate = without(member, sources, penalties_too)
        opaque = f"{math.floor(member.opaque * 1000) / 10:.1f}%"  # down: a small split part does not read 100.0%
        rules.append((
            member.name, f"{record.score:.4f}", Rank.from_trust(record.score).value, f"{estimate.score:.4f}",
            f"{estimate.low:.4f}", f"{estimate.high:.4f}", Rank.from_trust(estimate.score).value,
            _another_rank(record.score, estimate), opaque, member.begin, member.since or "-",
        ))
        then = TrustRecord(record.agent_id, *recalibrated(record.alpha, record.beta, limit))
        lighter.append((
            member.name, f"{record.alpha + record.beta:.1f}", f"{then.alpha + then.beta:.1f}",
            f"{record.uncertainty:.4f}", f"{then.uncertainty:.4f}",
            *(_failures(pair, settings) for settings in (_APART, _IN_A_RUN) for pair in (record, then)),
            _note(record, then),
        ))
        for s in member.outcomes:
            left_out = "-" if s.source not in sources else "both" if penalties_too else "credits"
            given.append((
                member.name, _shown(s.source), str(s.credits), f"{s.alpha:.3f}", str(s.penalties), f"{s.beta:.3f}",
                str(s.refused), left_out,
            ))
    what = "credits and penalties" if penalties_too else "credits"
    lines = [
        f"trust report of {data}; times are UTC",
        "",
        f"1. The score now, and without the {what} of {', '.join(named)} (an estimate)",
        *_table(rules),
        "Every number is printed rounded. A rank or a mark goes by the number before that.",
        "without: every other outcome counts as it was recorded, its weight times its dampening. In a replay the",
        "dampening could have been another one, and the history does not hold what a replay needs.",
        f"least, most: the bounds of a replay under the shipped settings. An outcome counts {_LEAST:g} to 1 times its",
        "weight, a failure that the hard floor refused can count, and one that counted can be refused.",
        f"another: the rank now against the ranks of least to most, {_ON_AN_EDGE:g} wider at each end for rounding.",
        "certain: it is not among them. possible: it is, and another one too. -: no other is, or the score stays.",
        "opaque: the share of the record that cannot be split by source, rounded down. Nothing is left out of it. At",
        "100.0% the score without is the score now. A record split from created has 0.0%: its prior is not counted.",
        r"member: the callsign. Another letter than ASCII, a backslash, a slash or a comma is an escape such as \xeb,",
        "in a source too. A callsign that is blank or that two members have is followed by / and the slot.",
        "",
        f"2. After a recalibration to at most {limit:g} observations, the prior among them",
        *_table(lighter),
        "then: after it. apart: how many failures of full weight, more than five minutes apart, cost the rank.",
        "in a run: how many within five minutes. untouched: no heavier than that already. edge: the score is within",
        f"{_ON_AN_EDGE:g} of a threshold of a rank. MOVES: rounding alone would move the rank.",
        "",
        "3. What each source gave since the split begins (refused: failures at the hard floor, which moved nothing)",
        *(_table(given) if len(given) > 1 else ["No outcome to split yet: each score of table 1 is the score now."]),
    ]
    absent = [source for source in named if all(row[1] != source for row in given[1:])]
    if absent:
        lines.append(f"Nothing to leave out by: {', '.join(absent)}.")
    if without_record:
        lines.append(f"No trust record: {', '.join(without_record)}.")
    return "\n".join(lines)


def _limit(text: str) -> float:
    limit = float(text)
    if not MIN_LIMIT < limit <= MAX_LIMIT:
        raise argparse.ArgumentTypeError(f"must be above {MIN_LIMIT:g} and at most {MAX_LIMIT:g}")
    return limit


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="AD-1461: crew trust under other rules and after a recalibration; no score is changed",
    )
    parser.add_argument(
        "--data", required=True, type=Path, metavar="FOLDER",
        help=r"the data folder of the vessel: %%LOCALAPPDATA%%\ProbOS\data on Windows; the repository's own data "
             "folder is a decoy. Do not run this while the ship starts or stops",
    )
    parser.add_argument(
        "--without", action="append", metavar="SOURCE",
        help=f"a source whose credits count 0; may be given more than once (default: {', '.join(RULE)})",
    )
    parser.add_argument("--penalties-too", action="store_true", help="the failures of those sources count 0 too")
    parser.add_argument(
        "--limit", type=_limit, default=DEFAULT_LIMIT, metavar="N",
        help="how many observations the past counts as after a recalibration, at most (default: %(default)g)",
    )
    args = parser.parse_args(argv)
    for name in (STORE, IDENTITY):
        if not (args.data / name).is_file():
            print(f"trust_shadow_report: there is no {name} in {args.data}", file=sys.stderr)
            return 2
    try:
        members, without_record = read_members(args.data)
    except (OSError, sqlite3.Error) as exc:
        print(f"trust_shadow_report: a store in {args.data} could not be read: {exc}", file=sys.stderr)
        return 2
    text = render(args.data, members, without_record, args.without or RULE, args.penalties_too, args.limit)
    print(text.encode("ascii", "backslashreplace").decode())  # a pipe may not carry every letter of FOLDER
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

### T-1: new file `tests/test_ad1461_trust_shadow_report.py`

```python
"""AD-1461 (#2345 slice 1): the report on trust under other rules and after a recalibration.

Real: the identity registry and the trust network, over temporary stores, and the script, which is loaded inside the
cases, so a tree without it fails those cases only. In one session the outcomes of a member follow each other at once:
AD-558 counts the second of a run at 0.75, the third at 0.5 and each later one at 0.25, but at 0.5 or more while the
record is below 20 in total (the cold start). A record of 33 and 6 is a Commander (0.8462).
"""

from __future__ import annotations

import contextlib
import functools
import importlib.util
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

from probos.consensus.trust import TrustNetwork
from probos.identity import AgentIdentityRegistry
from tests.test_ad1441_s1_dream_credit_off_and_counted import _files

_SCRIPT = Path(__file__).absolute().parents[1] / "scripts" / "trust_shadow_report.py"
THINK, DREAM, CHECKED = "proactive_think", "dream_consolidation", "capability_request"


@functools.cache
def _report() -> ModuleType:
    spec = importlib.util.spec_from_file_location("_ad1461_trust_shadow_report", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


async def _old_ship(folder: Path, scores: dict[str, tuple[float, float] | None]) -> None:
    """The stores of a ship that has not started since AD-1439. ``None``: a crew member without a trust record."""
    registry = AgentIdentityRegistry(data_dir=folder)
    try:
        await registry.start(instance_id="ship-a", vessel_name="Ship-A", version="1")
        for name in scores:
            await registry.issue_birth_certificate(
                agent_type="crew", callsign=name, instance_id="ship-a", vessel_name="Ship-A", department="science",
                post_id=f"post-{name}", baseline_version="v1", slot_id=f"slot-{name}",
            )
    finally:
        await registry.stop()
    with contextlib.closing(sqlite3.connect(folder / "trust.db")) as store:
        store.execute(
            "CREATE TABLE trust_scores (agent_id TEXT PRIMARY KEY, alpha REAL NOT NULL, beta REAL NOT NULL, "
            "updated TEXT NOT NULL)",
        )
        store.executemany(
            "INSERT INTO trust_scores VALUES (?, ?, ?, '')",
            [(f"slot-{name}", *pair) for name, pair in scores.items() if pair is not None],
        )
        store.commit()


async def _session(folder: Path, *outcomes: tuple[str, str, bool]) -> TrustNetwork:
    """The trust network started on the store, after these (callsign, source, success) outcomes. The caller stops it."""
    network = TrustNetwork(db_path=str(folder / "trust.db"))
    await network.start()
    for name, source, success in outcomes:
        network.record_outcome(f"slot-{name}", success, source=source)
    return network


def _rows(out: str, name: str) -> list[list[str]]:
    """The cells of each row of ``name``: table 1, table 2, and one row for each source in table 3."""
    return [line.split() for line in out.splitlines() if line.startswith(f"{name} ")]


async def test_each_member_now_and_without_the_named_credits(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    await _old_ship(tmp_path, {"Bones": (33.0, 6.0), "Nog": None, "Troi": (33.0, 6.0), "Worf": (8.0, 2.0)})
    with contextlib.closing(sqlite3.connect(tmp_path / "identity.db")) as identity:  # Worf came from another ship
        identity.execute(
            "INSERT INTO foreign_birth_certificates SELECT *, 'did:probos:peer', 1.0 FROM birth_certificates "
            "WHERE callsign = 'Worf'",
        )
        identity.execute("DELETE FROM birth_certificates WHERE callsign = 'Worf'")
        identity.commit()
    network = await _session(
        tmp_path, ("Bones", THINK, True), ("Bones", THINK, True), ("Bones", CHECKED, True),
        *[("Troi", THINK, True)] * 4, ("device", THINK, True),
    )
    await network.stop()

    assert _report().main(["--data", str(tmp_path)]) == 0

    out = capsys.readouterr().out
    bones, troi, worf = (_rows(out, name) for name in ("Bones", "Troi", "Worf"))
    assert [row[0][1:-1] for row in (bones, troi, worf)] == [
        ["0.8545", "senior_officer", "0.8481", "0.8466", "0.8500", "commander", "possible", "94.5%", "baseline"],
        ["0.8554", "senior_officer", "0.8462", "0.8462", "0.8462", "commander", "certain", "93.9%", "baseline"],
        ["0.8000", "commander", "0.8000", "0.8000", "0.8000", "commander", "-", "100.0%", "baseline"],
    ]
    assert [row[1:] for row in bones[2:]] == [
        [CHECKED, "1", "0.500", "0", "0.000", "0", "-"], [THINK, "2", "1.750", "0", "0.000", "0", "credits"],
    ]
    assert [row[1:] for row in troi[2:]] == [[THINK, "4", "2.500", "0", "0.000", "0", "credits"]]
    assert worf[2:] == []
    assert f"Nothing to leave out by: {DREAM}." in out and "No trust record: Nog." in out
    assert "(an estimate)" in out and "device" not in out


@pytest.mark.parametrize(
    ("start", "outcomes", "penalties_too", "estimate", "replay", "span"),
    [
        pytest.param(
            (33.0, 6.0), "T+ T+ C+", False, 33.5 / 39.5, 34 / 40, (33.125 / 39.125, 34 / 40), id="a_run_gets_shorter",
        ),
        pytest.param(
            (33.0, 6.0), "C- T+ C-", False, 33 / 41, 33 / 40.75, (33 / 41, 33 / 39.25), id="two_failures_become_a_run",
        ),
        pytest.param(
            (33.0, 6.0), "C+ T- C+", True, 35 / 41, 34.75 / 40.75, (33.25 / 39.25, 35 / 41),
            id="two_credits_become_a_run",
        ),
        pytest.param((2.0, 37.0), "T- C-", True, 2 / 39, 2 / 40, (2 / 40, 2 / 39), id="a_refused_failure_counts"),
        pytest.param(
            (1.0, 190.0), "C+ T- C+", True, 3 / 193, 2.75 / 192.75, (1.25 / 191.25, 3 / 193),
            id="a_refused_failure_had_parted_a_run",
        ),
        pytest.param((2.0, 38.0), "T+ C-", False, 2 / 41, 2 / 40, (2 / 41, 2 / 40), id="a_failure_is_refused"),
    ],
)
async def test_the_range_holds_a_replay_that_the_estimate_misses(
    tmp_path: Path, start: tuple[float, float], outcomes: str, penalties_too: bool, estimate: float, replay: float,
    span: tuple[float, float],
) -> None:
    """The replay is the real network over the same outcomes without those of the think. 2 of 40 is the hard floor."""
    steps = [({"T": THINK, "C": CHECKED}[step[0]], step[1] == "+") for step in outcomes.split()]
    await _old_ship(tmp_path, {"Bones": start})
    await (await _session(tmp_path, *(("Bones", *step) for step in steps))).stop()
    replayed = TrustNetwork()
    replayed.create_with_prior("slot-Bones", *start)
    for source, success in steps:
        if source != THINK:
            replayed.record_outcome("slot-Bones", success, source=source)

    (bones,), _ = _report().read_members(tmp_path)
    found = _report().without(bones, (THINK,), penalties_too)

    assert (found.score, replayed.get_score("slot-Bones")) == pytest.approx((estimate, replay))
    assert (found.low, found.high) == pytest.approx(span)
    assert found.low <= replayed.get_score("slot-Bones") <= found.high


@pytest.mark.parametrize(
    ("named", "least", "another"),
    [
        pytest.param((CHECKED,), "0.4615", "possible", id="it_stays"),
        pytest.param((CHECKED, DREAM), "0.5455", "certain", id="it_is_left_out"),
    ],
)
async def test_another_rank_is_not_certain_while_a_refused_failure_could_count(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], named: tuple[str, ...], least: str, another: str,
) -> None:
    """Many denials bring Bones to the hard floor, so the failure of the dream is refused. Without them it counts."""
    await _old_ship(tmp_path, {"Bones": (3.0, 2.5)})
    await (await _session(tmp_path, *[("Bones", CHECKED, False)] * 200, ("Bones", DREAM, False))).stop()

    arguments = [word for source in named for word in ("--without", source)]
    assert _report().main(["--data", str(tmp_path), "--penalties-too", *arguments]) == 0

    rows = _rows(capsys.readouterr().out, "Bones")
    assert [row[1:] for row in rows[2:]] == [
        [CHECKED, "0", "0.000", "187", "54.500", "13", "both"],
        [DREAM, "0", "0.000", "0", "0.000", "1", "both" if DREAM in named else "-"],
    ]
    assert rows[0][1:8] == ["0.0500", "ensign", "0.5455", least, "0.5455", "lieutenant", another]


async def test_a_share_is_rounded_down_and_a_small_credit_can_carry_a_rank(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    await _old_ship(tmp_path, {"Bones": (50.994, 9.006), "Kes": (250.0, 50.0), "Nog": (8.0, 2.0)})
    network = await _session(tmp_path)
    for name in ("Bones", "Kes"):
        network.record_outcome(f"slot-{name}", True, weight=0.1, source=THINK)
    await network.stop()

    assert _report().main(["--data", str(tmp_path)]) == 0

    out = capsys.readouterr().out
    assert [_rows(out, name)[0][1:9] for name in ("Bones", "Kes", "Nog")] == [
        ["0.8501", "senior_officer", "0.8499", "0.8499", "0.8499", "commander", "certain", "99.8%"],
        ["0.8334", "commander", "0.8333", "0.8333", "0.8333", "commander", "-", "99.9%"],
        ["0.8000", "commander", "0.8000", "0.8000", "0.8000", "commander", "-", "100.0%"],
    ]
    assert "No outcome to split yet" not in out


async def test_rounding_at_a_threshold_matters_for_the_rank_now_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    """Without what is left out Kes and Nog are at 0.85, an edge of the rank each has now, so rounding could decide.
    Worf is at 0.7, and no side of that is his rank now. Nothing is left out for Troi, who is at 0.85.
    """
    await _old_ship(tmp_path, {"Kes": (34.0, 6.0), "Nog": (34.0, 6.0), "Troi": (34.0, 6.0), "Worf": (7.0, 3.0)})
    network = await _session(tmp_path, ("Kes", THINK, False), ("Nog", THINK, True))
    network.record_outcome("slot-Worf", True, weight=30.0, source=THINK)
    await network.stop()

    assert _report().main(["--data", str(tmp_path), "--penalties-too"]) == 0

    out = capsys.readouterr().out
    assert [_rows(out, name)[0][1:8] for name in ("Kes", "Nog", "Troi", "Worf")] == [
        ["0.8293", "commander", "0.8500", "0.8500", "0.8500", "senior_officer", "possible"],
        ["0.8537", "senior_officer", "0.8500", "0.8500", "0.8500", "senior_officer", "possible"],
        ["0.8500", "senior_officer", "0.8500", "0.8500", "0.8500", "senior_officer", "-"],
        ["0.9250", "senior_officer", "0.7000", "0.7000", "0.7000", "commander", "certain"],
    ]


@pytest.mark.parametrize(
    ("start", "stays", "most"),
    [
        pytest.param((8.0, 8.0), (), "0.5000", id="all_is_left_out"),
        pytest.param((8.0, 7.0), (("Bones", CHECKED, False),), "0.5289", id="a_failure_stays"),
    ],
)
async def test_the_split_begins_at_the_stored_pair_to_the_last_bit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], start: tuple[float, float],
    stays: tuple[tuple[str, str, bool], ...], most: str,
) -> None:
    """Two dream credits of 0.1, each of a session of its own. Without them Bones is exactly 0.5, a Lieutenant."""
    await _old_ship(tmp_path, {"Bones": start})
    for _ in range(2):
        network = await _session(tmp_path)
        network.record_outcome("slot-Bones", True, weight=0.1, source=DREAM)
        await network.stop()
    await (await _session(tmp_path, *stays)).stop()
    replayed = TrustNetwork()
    replayed.create_with_prior("slot-Bones", *start)
    for _, source, success in stays:
        replayed.record_outcome("slot-Bones", success, source=source)

    (bones,), _ = _report().read_members(tmp_path)
    found = _report().without(bones, (DREAM,), False)
    assert _report().main(["--data", str(tmp_path)]) == 0

    assert bones.record.alpha - (0.1 + 0.1) < 8.0  # premise: taking the credits off again loses the last bit
    assert bones.start == start
    assert found.score == replayed.get_score("slot-Bones") == 0.5
    assert found.low <= 0.5 <= found.high
    assert _rows(capsys.readouterr().out, "Bones")[0][1:8] == [
        "0.5062", "lieutenant", "0.5000", "0.5000", most, "lieutenant", "possible",
    ]


async def test_every_printed_name_is_one_member(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Callsigns that differ by an accent only, that look like an escape or like a name with its slot, that two members
    share, that are blank, or that hold what the report puts between names. Sources are printed the same way.
    """
    callsigns = {
        "a": "Zo\u00e9", "b": "Zo\u00eb", "c": "Zo\\xeb", "d": "Bones", "e": "Bones", "f": " ", "g": "Two\nlines",
        "h": "Bones/slot-d", "i": "Jo\u00e9/\n, Kes", "j": "Nog", "k": "Nog, Kes",
    }
    await _old_ship(tmp_path, {slot: None if slot in "jk" else (33.0, 6.0) for slot in callsigns})
    with contextlib.closing(sqlite3.connect(tmp_path / "identity.db")) as identity:
        identity.executemany(
            "UPDATE birth_certificates SET callsign = ? WHERE callsign = ?",
            [(callsign, slot) for slot, callsign in callsigns.items()],
        )
        identity.commit()
    await (await _session(tmp_path, ("a", "x, y", True))).stop()

    assert _report().main(["--data", str(tmp_path), "--without", "x, y", "--without", "z, x"]) == 0

    out = capsys.readouterr().out
    shown = [
        r"Zo\xe9", r"Zo\xeb", r"Zo\\xeb", "Bones/slot-d", "Bones/slot-e", "/slot-f", r"Two\nlines",
        r"Bones\x2fslot-d", r"Jo\xe9\x2f\n\x2c Kes",
    ]
    rows = {name: len(_rows(out, name)) for name in shown}
    assert rows == dict.fromkeys(shown, 2) | {shown[0]: 3}  # in table 1 and in table 2, and the one outcome in table 3
    assert r"No trust record: Nog, Nog\x2c Kes." in out
    assert r"without the credits of x\x2c y, z\x2c x (an estimate)" in out
    assert r"Nothing to leave out by: z\x2c x." in out


async def test_a_lighter_record_keeps_its_score_and_reacts_sooner(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    """On a store without a history: table 2 needs none. 176 and 2 is the heaviest record that #2345 names."""
    await _old_ship(tmp_path, {"Bones": (176.0, 2.0), "Kes": (1.0, 3.0), "Nog": (34.0, 6.0), "Troi": (10.0, 4.0)})

    assert _report().main(["--data", str(tmp_path)]) == 0
    at_20 = capsys.readouterr().out
    assert _report().main(["--data", str(tmp_path), "--limit", "50"]) == 0
    at_50 = capsys.readouterr().out

    assert _rows(at_20, "Bones")[0][1:] == [
        "0.9888", "senior_officer", "0.9888", "0.9888", "0.9888", "senior_officer", "-", "100.0%", "none", "-",
    ]
    assert "No outcome to split yet" in at_20
    assert [_rows(at_20, name)[1][1:] for name in ("Bones", "Kes", "Nog", "Troi")] == [
        ["178.0", "20.0", "0.0079", "0.0230", "30", "4", "111", "8", "-"],
        ["4.0", "4.0", "0.1936", "0.1936", "-", "-", "-", "-", "untouched"],
        ["40.0", "20.0", "0.0558", "0.0779", "1", "1", "1", "1", "edge"],
        ["14.0", "14.0", "0.1166", "0.1166", "1", "1", "1", "1", "untouched"],
    ]
    bones = _rows(at_50, "Bones")[1]
    assert (bones[2], bones[6], bones[8]) == ("50.0", "9", "27")


@pytest.mark.parametrize("limit", [4.5, 20.0, 50.0])
def test_a_recalibration_keeps_the_score_and_leaves_a_light_record(limit: float) -> None:
    for alpha, beta in ((176.0, 2.0), (68.7, 2.0), (22.4, 2.0), (2.5, 61.0), (3.0, 1.5), (0.4, 0.6)):
        then = _report().recalibrated(alpha, beta, limit)
        assert sum(then) == pytest.approx(min(alpha + beta, limit))
        assert then[0] / sum(then) == pytest.approx(alpha / (alpha + beta), rel=1e-12)
        if alpha + beta <= limit:
            assert then == (alpha, beta)


@pytest.mark.parametrize("state", ["open", "stopped"])
async def test_the_report_changes_no_score_and_no_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], state: str,
) -> None:
    """Acceptance line 1 of #2345. In the data folder both stores keep their bytes, and no path appears or goes. The
    bytes of a -shm file are not compared: SQLite may refresh it for any reader.
    """
    await _old_ship(tmp_path, {"Bones": (33.0, 6.0)})
    registry = AgentIdentityRegistry(data_dir=tmp_path)
    await registry.start()
    network = await _session(tmp_path, ("Bones", THINK, True))
    try:
        await network.save()
        if state == "stopped":
            await network.stop()
            await registry.stop()
        before, scores = _files(tmp_path), network.raw_scores()
        assert ("trust.db-wal" in before) is (state == "open")  # premise

        assert _report().main(["--data", str(tmp_path)]) == 0

        assert (_files(tmp_path), network.raw_scores()) == (before, scores)
        assert _rows(capsys.readouterr().out, "Bones")[0][9] == "baseline"  # the newest rows were read
    finally:
        await network.stop()
        await registry.stop()


@pytest.mark.parametrize(
    ("state", "said"),
    [
        pytest.param("no_trust", "there is no trust.db in", id="no_trust"),
        pytest.param("no_identity", "there is no identity.db in", id="no_identity"),
        pytest.param("not_a_store", "could not be read", id="not_a_store"),
        pytest.param("no_table", "no such table: trust_scores", id="no_table"),
        pytest.param("half_copied", "trust.db-shm is not beside trust.db-wal", id="half_copied"),
    ],
)
async def test_a_store_that_cannot_be_read_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], state: str, said: str,
) -> None:
    await _old_ship(tmp_path, {"Bones": (33.0, 6.0)})
    if state == "no_trust":
        (tmp_path / "trust.db").unlink()
    elif state == "no_identity":
        (tmp_path / "identity.db").unlink()
    elif state == "not_a_store":
        (tmp_path / "identity.db").write_bytes(b"x" * 4096)
    elif state == "no_table":
        (tmp_path / "trust.db").write_bytes(b"")
    else:
        (tmp_path / "trust.db-wal").write_bytes(b"")
    before = _files(tmp_path)

    assert _report().main(["--data", str(tmp_path)]) == 2

    assert said in capsys.readouterr().err
    assert _files(tmp_path) == before


@pytest.mark.parametrize(
    "damage",
    [
        pytest.param("UPDATE trust_scores SET alpha = 0, beta = 0", id="zero"),
        pytest.param("UPDATE trust_scores SET alpha = 9e999", id="infinite"),
        pytest.param("UPDATE trust_scores SET alpha = 'x'", id="text"),
        pytest.param("UPDATE trust_history SET weight = NULL WHERE kind = 'outcome'", id="an_outcome_without_a_weight"),
    ],
)
async def test_a_stored_value_that_is_no_number_to_count_with_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], damage: str,
) -> None:
    await _old_ship(tmp_path, {"Bones": (33.0, 6.0)})
    await (await _session(tmp_path, ("Bones", THINK, True))).stop()
    with contextlib.closing(sqlite3.connect(tmp_path / "trust.db")) as store:
        store.execute(damage)
        store.commit()

    assert _report().main(["--data", str(tmp_path)]) == 2

    shown = capsys.readouterr()
    assert "could not be read" in shown.err and "slot-Bones" in shown.err and shown.out == ""


@pytest.mark.parametrize(
    ("damage", "score"),
    [
        pytest.param("UPDATE trust_scores SET alpha = alpha + 1", "0.8537", id="another_score"),
        pytest.param("UPDATE trust_history SET alpha_after = 'x' WHERE kind = 'baseline'", "0.8500", id="no_start"),
    ],
)
async def test_rows_that_do_not_lead_to_the_score_split_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], damage: str, score: str,
) -> None:
    """The first is as after a session of an older version, which writes scores and no history."""
    await _old_ship(tmp_path, {"Bones": (33.0, 6.0)})
    await (await _session(tmp_path, ("Bones", THINK, True))).stop()
    with contextlib.closing(sqlite3.connect(tmp_path / "trust.db")) as store:
        store.execute(damage)
        store.commit()

    assert _report().main(["--data", str(tmp_path)]) == 0

    rows = _rows(capsys.readouterr().out, "Bones")
    assert len(rows) == 2
    assert rows[0][1:] == [
        score, "senior_officer", score, score, score, "senior_officer", "-", "100.0%", "unmatched", "-",
    ]


async def test_only_what_follows_the_last_other_change_is_split(tmp_path: Path) -> None:
    """A start put the Knowledge Store's copy over the score, so the credit before it is no part of the record."""
    await _old_ship(tmp_path, {"Bones": (33.0, 6.0)})
    await (await _session(tmp_path, ("Bones", THINK, True))).stop()
    network = await _session(tmp_path)
    network.restore_record("slot-Bones", 40.0, 6.0)
    network.record_outcome("slot-Bones", True, source=CHECKED)
    await network.stop()

    (bones,), _ = _report().read_members(tmp_path)

    assert (bones.begin, [s.source for s in bones.outcomes]) == ("restored", [CHECKED])
    assert bones.opaque == pytest.approx(46 / 47)
    assert _report().without(bones, (THINK,), False).score == bones.record.score == pytest.approx(41 / 47)


async def test_a_new_record_has_no_opaque_part_and_a_refused_failure_counts_nothing(tmp_path: Path) -> None:
    await _old_ship(tmp_path, {"Bones": None, "Kes": (1.0, 30.0)})
    network = await _session(tmp_path, ("Bones", CHECKED, True), ("Kes", CHECKED, False))
    assert network.get_score("slot-Kes") == 1 / 31  # premise: under the hard floor, so the failure was refused
    await network.stop()

    (bones, kes), _ = _report().read_members(tmp_path)

    assert (bones.begin, bones.opaque, bones.record.score) == ("created", 0.0, 0.6)
    assert (kes.begin, kes.opaque) == ("baseline", 1.0)
    assert [(s.penalties, s.beta, s.refused, s.refused_weight) for s in kes.outcomes] == [(0, 0.0, 1, 1.0)]


async def test_a_created_record_without_an_outcome_is_its_prior_and_has_no_opaque_part(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    await _old_ship(tmp_path, {"Bones": None})
    network = await _session(tmp_path)
    network.create_with_prior("slot-Bones", 3.0, 1.5)
    await network.stop()

    assert _report().main(["--data", str(tmp_path)]) == 0

    out = capsys.readouterr().out
    first, _second = _rows(out, "Bones")  # no row in table 3
    assert first[1:10] == [
        "0.6667", "lieutenant", "0.6667", "0.6667", "0.6667", "lieutenant", "-", "0.0%", "created",
    ]
    assert "A record split from created has 0.0%" in out and "No outcome to split yet" in out


@pytest.mark.parametrize("limit", [pytest.param("4", id="the_prior"), pytest.param("nan"), pytest.param("inf")])
def test_a_limit_that_makes_no_sense_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], limit: str,
) -> None:
    with pytest.raises(SystemExit) as refused:
        _report().main(["--data", str(tmp_path), "--limit", limit])

    assert refused.value.code == 2
    assert "argument --limit" in capsys.readouterr().err


async def test_the_captain_names_the_sources_and_can_leave_out_their_penalties(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    await _old_ship(tmp_path, {"Bones": (33.0, 6.0)})
    await (await _session(tmp_path, ("Bones", THINK, True), ("Bones", DREAM, False), ("Bones", CHECKED, True))).stop()

    shown = []
    for more in (["--penalties-too"], []):
        assert _report().main(["--data", str(tmp_path), "--without", DREAM, *more]) == 0
        shown.append(_rows(capsys.readouterr().out, "Bones"))

    assert [rows[0][1:9] for rows in shown] == [
        ["0.8333", "commander", "0.8537", "0.8471", "0.8537", "senior_officer", "possible", "92.8%"],
        ["0.8333", "commander", "0.8333", "0.8333", "0.8333", "commander", "-", "92.8%"],  # it gave no credit
    ]
    assert [[(row[1], row[-1]) for row in rows[2:]] for rows in shown] == [
        [(CHECKED, "-"), (DREAM, "both"), (THINK, "-")], [(CHECKED, "-"), (DREAM, "credits"), (THINK, "-")],
    ]


async def test_a_rank_that_rounding_would_move_is_marked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Nog is exactly 0.85. The scaling is replaced by one that loses a little, whatever this host's rounding does."""
    await _old_ship(tmp_path, {"Nog": (34.0, 6.0)})
    monkeypatch.setattr(_report(), "recalibrated", lambda _alpha, _beta, _limit: (16.999, 3.001))

    assert _report().main(["--data", str(tmp_path)]) == 0

    assert _rows(capsys.readouterr().out, "Nog")[1][-1] == "edge,MOVES"


async def test_the_command_runs_as_the_captain_runs_it(tmp_path: Path) -> None:
    """Another process, no PYTHONPATH, its output into a pipe, and letters that the pipe may not be able to carry."""
    data = tmp_path / "\u0113"
    data.mkdir()
    await _old_ship(data, {"Zo\u0113": (33.0, 6.0)})

    done = subprocess.run(
        [sys.executable, "-P", str(_SCRIPT), "--data", str(data)], cwd=tmp_path, capture_output=True, text=True,
        env={key: value for key, value in os.environ.items() if key != "PYTHONPATH"}, check=False,
    )

    assert done.returncode == 0, done.stderr
    assert done.stdout.isascii() and r"\u0113; times are UTC" in done.stdout
    assert len(_rows(done.stdout, r"Zo\u0113")) == 2


def test_the_help_names_the_vessels_folder_and_the_decoy(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as shown:
        _report().main(["--help"])

    assert shown.value.code == 0
    text = " ".join(capsys.readouterr().out.split())
    assert r"%LOCALAPPDATA%\ProbOS\data" in text and "decoy" in text
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**AD-1461 (YYYY-MM-DD), #2345 -- a report shows each crew member's score under other rules and after a recalibration.** Slice 1 of two; the issue stays open for the recalibration itself.
- **Why.** Before the Captain changes the trust rules (#2342) or lowers the certainty of old scores, he needs to see what either would do to each member.
- **Now.** `scripts/trust_shadow_report.py` reads the data folder and changes no score. It shows the score and rank now, without the credits of named sources, and how many failures would cost the rank now and after a recalibration.
- **An estimate.** The history does not hold what a replay needs, so the report prints a range. What a record held before its history began cannot be split by source, and the report shows that share.
- **For the Captain.** Run it, then choose N. Slice 2 asks for that.
- **Shown by.** `tests/test_ad1461_trust_shadow_report.py`.

```

#### Q-GK2: `DECISIONS.md` (the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1461 -- other trust rules are shown as an estimate with a range, from a script that only reads (YYYY-MM-DD, #2345)

**Decision.** A script on the data folder, not a route: it works with the ship stopped, on an older version or on a copy. The credits of the named sources count 0, and every other outcome counts as it was recorded. A replay would need the dampening state, which is not stored, so the report prints the bounds of what one could give.

**What is opaque.** The split by source begins after a member's newest history row that is no outcome. The share before it is printed and nothing is left out of it.

**A recalibration is shown on a scaled pair,** with the prior in the count, and the real trust network counts how many failures then cost the rank. How it is approved, run and undone is slice 2's.

**Rejected.** A route, JSON, and a generated file in the repository, which would publish the crew's scores.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

Every run has `PROBOS_NATS_ENABLED` unset or `false`.

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | the base plus T-1's file | `PY -m pytest tests/test_ad1461_trust_shadow_report.py -n 0 -q -rf` | 41 failed (section 5) |
| R2 | C1 | the same | 41 passed |
| R3 | C1 | `PY scripts/trust_shadow_report.py --help` | exit 0 |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |

**What each red case of R1 fails on first** (a reading). The script is absent, so 40 cases end in `FileNotFoundError` from `_report()`. The last, `test_the_command_runs_as_the_captain_runs_it`, ends in an `AssertionError`: the process returns 2. A first failure of another kind, or an error while the file is imported, says nothing about the change: stop, and bring the output to the Architect.

**No run reads the vessel's data.** The Captain runs the report on it after the merge.

## 5. Tests

| T-1 function | Cases | On the base | What it holds |
|---|---|---|---|
| `test_each_member_now_and_without_the_named_credits` | 1 | **red** | 2.2: both scores, both ranks, the range, the sources; crew only, a transferred member too |
| `test_the_range_holds_a_replay_that_the_estimate_misses` (`a_run_gets_shorter`, `two_failures_become_a_run`, `two_credits_become_a_run`, `a_refused_failure_counts`, `a_refused_failure_had_parted_a_run`, `a_failure_is_refused`) | 6 | **red** | 2.2: the error and its bounds, against the real network |
| `test_another_rank_is_not_certain_while_a_refused_failure_could_count` (`it_stays`, `it_is_left_out`) | 2 | **red** | 2.2: `another` at the hard floor |
| `test_a_share_is_rounded_down_and_a_small_credit_can_carry_a_rank` | 1 | **red** | 2.2: the opaque share |
| `test_rounding_at_a_threshold_matters_for_the_rank_now_only` | 1 | **red** | 2.2: `another` at a threshold, in all its words |
| `test_the_split_begins_at_the_stored_pair_to_the_last_bit` (`all_is_left_out`, `a_failure_stays`) | 2 | **red** | 2.2: the starting pair, against the real network |
| `test_every_printed_name_is_one_member` | 1 | **red** | 2.1: names of members and of sources |
| `test_a_lighter_record_keeps_its_score_and_reacts_sooner` | 1 | **red** | 2.3; a store without a history |
| `test_a_recalibration_keeps_the_score_and_leaves_a_light_record` (`4.5`, `20.0`, `50.0`) | 3 | **red** | 2.3 |
| `test_the_report_changes_no_score_and_no_file` (`open`, `stopped`) | 2 | **red** | acceptance line 1, in the data folder |
| `test_a_store_that_cannot_be_read_is_named` (`no_trust`, `no_identity`, `not_a_store`, `no_table`, `half_copied`) | 5 | **red** | exit 2, and nothing is made in the data folder |
| `test_a_stored_value_that_is_no_number_to_count_with_is_named` (`zero`, `infinite`, `text`, `an_outcome_without_a_weight`) | 4 | **red** | 2.1: exit 2 |
| `test_rows_that_do_not_lead_to_the_score_split_nothing` (`another_score`, `no_start`) | 2 | **red** | 2.2 |
| `test_only_what_follows_the_last_other_change_is_split` | 1 | **red** | 2.2 |
| `test_a_new_record_has_no_opaque_part_and_a_refused_failure_counts_nothing` | 1 | **red** | 2.2 |
| `test_a_created_record_without_an_outcome_is_its_prior_and_has_no_opaque_part` | 1 | **red** | 2.2: 0.0%, and what the report says of it |
| `test_a_limit_that_makes_no_sense_is_refused` (`the_prior`, `nan`, `inf`) | 3 | **red** | 2.3 |
| `test_the_captain_names_the_sources_and_can_leave_out_their_penalties` | 1 | **red** | 2.2, decision B of #2342 |
| `test_a_rank_that_rounding_would_move_is_marked` | 1 | **red** | 2.3 |
| `test_the_command_runs_as_the_captain_runs_it` | 1 | **red** | 2.6 |
| `test_the_help_names_the_vessels_folder_and_the_decoy` | 1 | **red** | 2.6 |

Twenty-one functions, 41 cases: 41 red and 0 green on the base.

**Hand numbers of round 3.** `u` is 2 to the minus 49, the step between floats from 8 to 16; below 8 it is half of that.

- **The stored pair.** 0.1 is 56294995342131.2 `u`. Each credit is the first of its session, so it counts whole. 8 + 0.1 rounds down by 0.2 `u` to 8.1, and the second sum rounds down by another 0.2 `u` to the float 8.2. The two credits together are 0.2, which is 112589990684262.4 `u`. Taken off 8.2 they leave 8 - 0.4 `u`, which rounds to 8 - 0.5 `u`, printed 7.999999999999999. With a beta of 8 the sum is halfway between two floats and rounds to 16, so the score is 0.49999999999999994: an Ensign. From the stored pair it is 8 / 16 = 0.5: a Lieutenant.
- **The two cases.** In `all_is_left_out`: now 8.2 / 16.2 = 0.5062; without 8 / 16. In `a_failure_stays`: now 8.2 / (8.2 + 7 + 1) = 0.5062; without 8 / (8 + 7 + 1) = 8 / 16 = 0.5, `least` the same, `most` 8 / (8 + 7 + 0.125) = 0.5289. Both are `possible`: 0.5 less 1e-9 is an Ensign.
- **The threshold.** Kes 34 / 41 = 0.8293, a Commander; Nog 35 / 41 = 0.8537, a Senior; without, both 34 / 40 = 0.85, where 1e-9 less is a Commander. Worf: one credit of 30 in the cold start counts whole, 37 / 40 = 0.925, a Senior; without, 7 / 10 = 0.7, a Lieutenant or a Commander. The quotients 34 / 40 and 7 / 10 are rounded to the same floats as the literals 0.85 and 0.7.
- **The created record:** 3 / 4.5 = 0.6667, a Lieutenant.

**Existing tests that change:** none.

**Checked and left:** `tests/test_ad1441_s1_dream_credit_off_and_counted.py` (T-1 takes its helper `_files`; its script does not change), `tests/test_ad1439_trust_history.py`, `tests/test_ad1428_s2_credit_census.py` (it parses `src/probos` only, so the script's call of `record_outcome` is not in it), `tests/test_bf906_doctor_check.py`.

**What is not tested:** a save of the ship between the reads of one report (the `BEGIN` holds one moment, by reading); a cascade breaker that was tripped; the bytes of a `-shm` file; files outside the data folder; an opaque share that is a whole tenth; the vessel's own data.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file, and is one line or a part of one. In the Red column a test without a case list means all its cases. A mutant that was not applied is reported as inert and is not counted.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `scripts/trust_shadow_report.py` | `AND h.seq > b.seq` | `AND h.seq > 0` | `test_only_what_follows_the_last_other_change_is_split` |
| M2 | `scripts/trust_shadow_report.py` | `WHEN h.success = 0 AND h.floor_hit = 0 THEN h.weight * h.dampening` | `WHEN h.success = 0 THEN h.weight * h.dampening` | `test_a_new_record_has_no_opaque_part_and_a_refused_failure_counts_nothing`, `test_the_range_holds_a_replay_that_the_estimate_misses` (`a_refused_failure_counts`, `a_refused_failure_had_parted_a_run`), `test_another_rank_is_not_certain_while_a_refused_failure_could_count` |
| M3 | `scripts/trust_shadow_report.py` | `0.0 if kind == "created" else` | `0.0 if kind == "baseline" else` | `test_each_member_now_and_without_the_named_credits`, `test_a_share_is_rounded_down_and_a_small_credit_can_carry_a_rank`, `test_a_new_record_has_no_opaque_part_and_a_refused_failure_counts_nothing`, `test_a_created_record_without_an_outcome_is_its_prior_and_has_no_opaque_part`, `test_the_captain_names_the_sources_and_can_leave_out_their_penalties` |
| M4 | `scripts/trust_shadow_report.py` | `bad = good if penalties_too else` | `bad = good if not penalties_too else` | `test_the_range_holds_a_replay_that_the_estimate_misses` (`two_credits_become_a_run`, `a_refused_failure_counts`, `a_refused_failure_had_parted_a_run`), `test_another_rank_is_not_certain_while_a_refused_failure_could_count`, `test_rounding_at_a_threshold_matters_for_the_rank_now_only`, `test_the_captain_names_the_sources_and_can_leave_out_their_penalties` |
| M5 | `scripts/trust_shadow_report.py` | `(penalties_too and (s.penalties or s.refused))` | `(s.penalties or s.refused)` | `test_the_captain_names_the_sources_and_can_leave_out_their_penalties` |
| M6 | `scripts/trust_shadow_report.py` | `_LEAST = min(` | `_LEAST = max(` | `test_each_member_now_and_without_the_named_credits`, `test_the_range_holds_a_replay_that_the_estimate_misses` (`a_run_gets_shorter`, `two_failures_become_a_run`, `two_credits_become_a_run`, `a_refused_failure_had_parted_a_run`), `test_the_split_begins_at_the_stored_pair_to_the_last_bit` (`a_failure_stays`), `test_the_captain_names_the_sources_and_can_leave_out_their_penalties` |
| M7 | `scripts/trust_shadow_report.py` | `return alpha * limit / total, beta * limit / total` | `return alpha * limit / total, beta` | `test_a_lighter_record_keeps_its_score_and_reacts_sooner`, `test_a_recalibration_keeps_the_score_and_leaves_a_light_record` |
| M8 | `scripts/trust_shadow_report.py` | `if total <= limit:` | `if total <= 0:` | `test_a_lighter_record_keeps_its_score_and_reacts_sooner`, `test_a_recalibration_keeps_the_score_and_leaves_a_light_record` |
| M9 | `scripts/trust_shadow_report.py` | `dampening_geometric_factors=(1.0,)` | `dampening_geometric_factors=(0.25,)` | `test_a_lighter_record_keeps_its_score_and_reacts_sooner` |
| M10 | `scripts/trust_shadow_report.py` | `_sources_report().store_uri(data / STORE)` | `address.replace(IDENTITY, STORE) + "&immutable=1"` | `test_the_report_changes_no_score_and_no_file` (`open`), `test_a_store_that_cannot_be_read_is_named` (`half_copied`) |
| M11 | `scripts/trust_shadow_report.py` | `if low <= rank <= high else` | `if low <= rank else` | `test_each_member_now_and_without_the_named_credits`, `test_a_share_is_rounded_down_and_a_small_credit_can_carry_a_rank`, `test_rounding_at_a_threshold_matters_for_the_rank_now_only` |
| M12 | `scripts/trust_shadow_report.py` | `if low == rank == high:` | `if low == rank:` | `test_another_rank_is_not_certain_while_a_refused_failure_could_count` (`it_stays`), `test_rounding_at_a_threshold_matters_for_the_rank_now_only`, `test_the_captain_names_the_sources_and_can_leave_out_their_penalties` |
| M13 | `scripts/trust_shadow_report.py` | `text.encode("unicode_escape").decode()` | `text` | `test_every_printed_name_is_one_member` |
| M14 | `scripts/trust_shadow_report.py` | `<= _ON_AN_EDGE for edge` | `< 0 for edge` | `test_a_lighter_record_keeps_its_score_and_reacts_sooner`, `test_a_rank_that_rounding_would_move_is_marked` |
| M15 | `scripts/trust_shadow_report.py` | `notes.append("MOVES")` | `pass` | `test_a_rank_that_rounding_would_move_is_marked` |
| M16 | `scripts/trust_shadow_report.py` | `UNION SELECT agent_uuid, callsign FROM foreign_birth_certificates` | `UNION SELECT agent_uuid, callsign FROM birth_certificates` | `test_each_member_now_and_without_the_named_credits` |
| M17 | `scripts/trust_shadow_report.py` | `if not MIN_LIMIT < limit <= MAX_LIMIT:` | `if not MIN_LIMIT <= limit:` | `test_a_limit_that_makes_no_sense_is_refused` (`the_prior`, `inf`) |
| M18 | `scripts/trust_shadow_report.py` | `_SAME = 1e-6` | `_SAME = 1e6` | `test_rows_that_do_not_lead_to_the_score_split_nothing` (`another_score`) |
| M19 | `scripts/trust_shadow_report.py` | `low=score(credits * _LEAST, penalties + refused)` | `low=score(credits * _LEAST, penalties)` | `test_the_range_holds_a_replay_that_the_estimate_misses` (`a_refused_failure_counts`), `test_another_rank_is_not_certain_while_a_refused_failure_could_count` (`it_stays`) |
| M20 | `scripts/trust_shadow_report.py` | `s.penalties or s.refused` | `s.penalties` | `test_the_range_holds_a_replay_that_the_estimate_misses` (`a_refused_failure_had_parted_a_run`) |
| M21 | `scripts/trust_shadow_report.py` | `(0.0 if sunk else _LEAST)` | `_LEAST` | `test_the_range_holds_a_replay_that_the_estimate_misses` (`a_failure_is_refused`) |
| M22 | `scripts/trust_shadow_report.py` | `names[key] == 1` | `names[key]` | `test_every_printed_name_is_one_member` |
| M23 | `scripts/trust_shadow_report.py` | `if key and` | `if` | `test_every_printed_name_is_one_member` |
| M24 | `scripts/trust_shadow_report.py` | `{math.floor(member.opaque * 1000) / 10:.1f}%` | `{member.opaque:.1%}` | `test_each_member_now_and_without_the_named_credits`, `test_a_share_is_rounded_down_and_a_small_credit_can_carry_a_rank`, `test_the_captain_names_the_sources_and_can_leave_out_their_penalties` |
| M25 | `scripts/trust_shadow_report.py` | `(estimate.low - _ON_AN_EDGE, estimate.high + _ON_AN_EDGE)` | `(estimate.low, estimate.high)` | `test_rounding_at_a_threshold_matters_for_the_rank_now_only`, `test_the_split_begins_at_the_stored_pair_to_the_last_bit` |
| M26 | `scripts/trust_shadow_report.py` | `if estimate.low == now == estimate.high:` | `if False:` | `test_rounding_at_a_threshold_matters_for_the_rank_now_only`, `test_rows_that_do_not_lead_to_the_score_split_nothing` (`no_start`) |
| M27 | `scripts/trust_shadow_report.py` | `if not _usable(*scores[agent_id]):` | `if False:` | `test_a_stored_value_that_is_no_number_to_count_with_is_named` (`zero`, `infinite`, `text`) |
| M28 | `scripts/trust_shadow_report.py` | `if malformed and agent_id in crew:` | `if False:` | `test_a_stored_value_that_is_no_number_to_count_with_is_named` (`an_outcome_without_a_weight`) |
| M29 | `scripts/trust_shadow_report.py` | `text.encode("ascii", "backslashreplace").decode()` | `text` | `test_the_command_runs_as_the_captain_runs_it` |
| M30 | `scripts/trust_shadow_report.py` | `if not _usable(alpha, beta) or not (` | `if alpha is None or beta is None or not (` | `test_rows_that_do_not_lead_to_the_score_split_nothing` (`no_start`) |
| M31 | `scripts/trust_shadow_report.py` | `alpha, beta = member.start` | `alpha, beta = member.record.alpha - math.fsum(s.alpha for s in member.outcomes), member.record.beta - math.fsum(s.beta for s in member.outcomes)` | `test_the_split_begins_at_the_stored_pair_to_the_last_bit` |
| M32 | `scripts/trust_shadow_report.py` | `.replace("/", r"\x2f")` | `.replace("/", "/")` | `test_every_printed_name_is_one_member` |
| M33 | `scripts/trust_shadow_report.py` | `.replace(",", r"\x2c")` | `.replace(",", ",")` | `test_every_printed_name_is_one_member` |
| M34 | `scripts/trust_shadow_report.py` | `else "certain"` | `else "certain" if low == high else "possible"` | `test_rounding_at_a_threshold_matters_for_the_rank_now_only` |
| M35 | `scripts/trust_shadow_report.py` | `[_shown(source) for source in sources]` | `list(sources)` | `test_every_printed_name_is_one_member` |
| M36 | `scripts/trust_shadow_report.py` | `_shown(s.source)` | `s.source` | `test_every_printed_name_is_one_member` |
| control | `scripts/trust_shadow_report.py` | `# the prior alone` | `# the prior, alone` | `none` |

Thirty-six mutants and the control; no two share an Old text. M20's Old text is a part of M5's, and each stands once. M34 is the wording that round 3 corrected: a threshold in the range is not enough for `possible`. In M17 the run goes on to the missing stores and returns 2 without a `SystemExit`. The Red column is a reading: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of S-1's and T-1's files.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 the report and the one before it | `test_ad1461_trust_shadow_report`, `test_ad1441_s1_dream_credit_off_and_counted` |
| G2 the trust network and its history | `test_ad1439_trust_history`, `test_trust`, `test_trust_dampening` |
| G3 who is crew | `test_bf906_doctor_check`, `test_identity` |
| G4 the credits and the rank | `test_ad1428_s2_credit_census`, `test_crew_profile` |
| G5 scans of the repository | `test_ad1270_dormant_classes`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the choice covers.** No file of `src/` changes, so G2 to G5 can only show that the base is as the script expects it: the stores, the arithmetic and the crew rule that it reads. The broad gate runs the rest.

**Repository checks:** `compileall` on the two new files; `gen_ad_ledger.py --check` (C2). No other generated document can move: the generators read `src/` and the configuration.

**Reviewer's checklist (properties to verify).** (a) Nothing in the script writes a store, and the two addresses it opens are read-only. (b) The sums of 2.2 take exactly the outcome rows after the newest other row of the same agent, the refused ones apart. (c) The bounds hold for each factor that `_plan_outcome` can give under the shipped settings, and for each failure that it can refuse or stop refusing, from the stored starting pair and up to rounding. (d) `recalibrated` leaves a record that is no heavier than N as it is. (e) Each text of the output and the docstring agrees with 2.2 and 2.3. (f) The list of 2.4 is complete for the searches of section 14.

## 8. Pull request paragraph

> **A report shows what other trust rules, or a recalibration, would do to each crew member.** Old credits have made some trust records so heavy that failures hardly move them (#2345). Before the Captain changes the rules or recalibrates, `scripts/trust_shadow_report.py` shows him, for each member: the score and rank now; the same without the credits of named sources (by default the dream and the proactive think, which #2342 would turn off); and how many failures would cost the rank, now and after a recalibration to N.
>
> It reads `trust.db` and `identity.db` in the data folder, with the ship stopped or running, and changes no score. The score without the credits is an estimate, because the history does not hold the dampening state that a replay needs. The report prints the range in which a replay under the shipped settings would be, and the share of each record that cannot be split by source.
>
> No change in `src/`, no setting and no route. The recalibration itself is slice 2.
>
> AD-1461, slice 1 of #2345. Refs #2345.

## 9. The comment for the owning issue (after the merge; fill the brackets)

> **Slice 1 is merged** (AD-1461, pull request [number], merge commit [commit]). The issue stays open for slice 2: the recalibration, its snapshot and restore, and the standing limit.
>
> **Met:** "The shadow report changes no score, with a test." The other four lines are slice 2's.
>
> **For the Captain.** In PowerShell, from the repository, with the ship stopped or running, but not while it starts or stops:
>
> ```powershell
> d:\ProbOS\.venv\Scripts\python.exe scripts\trust_shadow_report.py --data "$env:LOCALAPPDATA\ProbOS\data"
> ```
>
> - **Table 1** is the score and rank now, and without the credits of the dream and the proactive think. It is an estimate with a range. `opaque` is the share of a record that cannot be split by source. At 100.0% no outcome that the report can split has moved that member's score yet, and the ship has to run longer. Below it, `another` is about what came since the date in `since`: `certain` says that the rank now is nowhere in the range, `possible` that another rank is in it too.
> - **Table 2** is a recalibration to N = 20, the issue's starting point. Run it again with `--limit 30` and `--limit 50`. `apart` is how many separate failures would cost the rank, `in a run` how many in one bad session.
> - **What slice 2 needs from you:** an N. Table 2 works on the scores as they are now, so it does not have to wait for the history.
>
> **One correction to the issue.** At N = 20 the record of 176 and 2 loses Senior after four separate failures, not about three, and after eight within five minutes.
>
> **Every reader of certainty** is listed in section 2.4 of the contract, as the issue asked. N = 20 is exactly the threshold of the cold start, so slice 2 has to say on which side a scaled record falls. Two more things change: what a member is told about its own record, and the "hyperactive" flag, which compares each agent with all others.

## 9a. For #2333

Two findings, older than this change and not changed here.

```markdown
## From AD-1461 (#2345 slice 1, the shadow report on trust)

- [ ] **R1, P3, ordinary reach, by reading only: "hyperactive" measures a lifetime, not activity.** `EmergentDetector` in `src/probos/cognitive/emergent_detector.py` (search `is hyperactive`) flags an agent whose trust `observations` are more than two standard deviations above the mean of all agents. That number is the whole evidence of its record and does not fall, so an agent with a long record is flagged again and again, however quiet it is now, and a newly busy one is not. Severity `info`. Smallest repair: count the outcomes of a period, which the trust history can give. It matters for #2345 slice 2, which makes some records lighter and so moves the mean.
- [ ] **R2, P2, ordinary reach, no regression, by reading only: the Clinical view never shows the stored trust of a crew member.** `src/probos/routers/counselor.py` (search `trust_stream["raw"]`) sends the entry of `raw_scores()`, an object with `alpha`, `beta` and `observations`. `ui/src/components/clinical/ClinicalPanel.tsx` takes `trust.raw` only as an array of two (`mergeStreams`, `trustReadout`) and puts `null` in its place, so it shows the score of the newest event. Without an event, as after a start, it shows no data although the score is known. The test of the panel passes an array, so it does not see this. Smallest repair: accept the object that the server sends, show a valid score with or without events, and give the test the server's shape.
```

## 10. Acceptance criteria

- [ ] The report changes no score and no store, and no file appears in the data folder, with the ship's stores open and after a stop (T-1, `test_the_report_changes_no_score_and_no_file`; 2.1 names what is outside the promise).
- [ ] It shows for each crew member both scores, both ranks and the sources (T-1, first test), and says that it is an estimate.
- [ ] The range holds the replay in the six cases that the estimate misses (T-1), and `certain` is not printed while a refused failure or a rounding could keep the rank (T-1). With all outcomes left out the score is the one of the stored starting pair, to the last bit (T-1).
- [ ] Members whose callsigns differ by an accent only, are shared, are blank or look like a name with its slot are told apart (T-1).
- [ ] One small credit leaves a record below 100.0% opaque, and a created record without an outcome has 0.0% (T-1).
- [ ] It works on a store without a history, and from a plain process (T-1).
- [ ] The runs R1 to R5 of section 4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows three paths, all new.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] After the merge #2345 has the comment of section 9 and stays open, and #2333 has the block of section 9a.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 2 SEARCH/REPLACE blocks: 0 edit blocks and 2 trackers (Q-GK1, Q-GK2). Two new files beside this contract (S-1, T-1), which are not counted as edit blocks. The labels in order: S-1, T-1.

- **Paths:** three in C1, four in C2, seven in all. C1 is this contract, `scripts/trust_shadow_report.py` and `tests/test_ad1461_trust_shadow_report.py`.
- **Generated:** 0 in C1. In C2 `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`, by `PY scripts/gen_ad_ledger.py`. Date placeholders: 2, one in each tracker block.
- **Fences:** sections 2.6 and 9 have a `powershell` fence each, and 9a a `markdown` fence. None is a block.
- **Tests:** T-1 21 functions, 41 cases (41 red, 0 green on the base); no existing test file changes; slow 0.
- **Mutants:** 36 (M1 to M36), control 1.
- **Focused groups:** 6 (G1 to G6), with 2, 3, 2, 2, 3 and 1 files.
- **Items for #2333:** 2 new (R1, R2).

**Batching:** it can stand on main or on any head of the stack, and can share the gate of AD-1460 and BF-1210. It should not hold that gate.

## 11. What this does not change

Any score, rank, weight, rule or rules version; the dampening, the hard floor and the cascade breaker; the trust history and what writes it; the Knowledge Store's copy; `trust_sources_report.py`; the readers of 2.4; each route and setting; `config/system.yaml`.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2027-01-01)

Trees: **AD-1458**, commit `df7ccfd81f7402420d4923a38c870f3a8ee4fa77`, tree `c4f7c3ffbf126c21118b939b6b38f63dd85cbf84`; **BF-1210, its first review**, commit `82ced5a7d242bdea5dd619f4e40691e253c64711`, tree `0f7f3fc3282147bbc79d0867381320e94ccc37bb` (work tree `G:\tmp\bld-bf1210a`). Lines are those of the last. Round 2 read **the candidate of round 1**, commit `9cbf702733fa3910eb560dbca6785d5c7497f0de`, tree `e57d0bc1f01b7ab2d7eef2ada7a1fb46b115928e`, which has no other `src/`. Round 3 read **the candidate of round 2**, commit `f2e611b3635ae64e7bee6b37bf5ee31c126762bc`, tree `1f00f0abcea7db4234e80410e3e3dcefe7db8989`. The two anchors stand once in round 1's tree and in AD-1459's tree `d71327900876541e321acba0daf6a0ff09139644`.

| Claim | Evidence (file: search string) |
|---|---|
| The two anchors of the trackers stand once in both trees | `git show` of each ref, counted with `grep -c`: `# ProbOS Progress` 1 and 1; `Civilization (Phases 31-36)` 1 and 1 |
| What the script reads is the same on main and in the stack | `git diff --stat f746cdd998f432007fe3784765f8916c422671ca refs/tmp/bf1210-review-r1` over `scripts`, `src/probos/consensus`, `identity.py`, `crew_profile.py`, the readers of 2.4, `storage` and the test of AD-1441: empty |
| The history's table, kinds and columns | `consensus/trust.py:89-107`; `consensus/trust_history.py:47-74` |
| A row has the weight before the dampening, and the factor | `consensus/trust.py:623`, `:635`, `:639`; `trust_history.py:192-193` |
| A refused failure is a row that moves nothing, is refused by the score of that moment, and still counts in the run | `consensus/trust.py:584-618`, `floor_hit=True`; `:1290`; the run is counted at `:551-561` and kept by `dampening=state` at `:612` |
| A callsign may be any text that is not empty, a slash or a comma in it too | `identity.py:978-979` |
| A dream gives 0.1 at a time, and a run of outcomes does not outlive the process | `config/system.yaml:225`, `cognitive/dreaming.py:2797-2805`; `consensus/trust.py:544-561` counts in memory, and the schema at `:41-126` has no column for it |
| A record at its prior is saved as `created` without an outcome | `consensus/trust.py:429-441` writes no row; `:1420` and `trust_history.py:152-162` write it at the save |
| The cold start ends at 20 in total | `consensus/trust.py:566-570` |
| The slot id is the key of a mapping and of a score | `identity.py:476`; `consensus/trust.py:42` |
| What the Clinical view gets and takes | `routers/counselor.py:603`, `:235`; `consensus/trust.py:1221-1229`; `ClinicalPanel.tsx:133`, `:153-163`, `:586-597`; `ClinicalPanel.test.tsx:120` |
| A member's first row is never an outcome | `trust_history.py:126-131`: a row goes in front when the chain is elsewhere |
| On the first run with a history each score found is a baseline | `consensus/trust.py:1358` |
| Scores and rows are saved in one transaction | `consensus/trust.py:1423-1437` |
| The factor: steps, cold start, breaker | `consensus/trust.py:562-576`; `config_models/emergence.py:295-312`; `config/system.yaml:1197-1213`; pinned in `test_ad1428_s2_credit_census.py:176-189` |
| No weight is below zero by rule | `consensus/shapley.py:199`: `max(0.0, v) / total`; the other weights are constants, or settings that ship at 0 or more |
| `trust.db` keeps a WAL and `identity.db` does not | `consensus/trust.py:391`; `identity.py:599-602` has no such PRAGMA (section 14) |
| `store_uri` | `scripts/trust_sources_report.py:69-88` |
| Who is crew | `doctor/checks/crew_enrollment_check.py:22-28` |
| The rank and its thresholds | `crew_profile.py:43-52`; `config.py:220-222` |
| The two sources that #2342 names | `cognitive/dreaming.py` and `proactive.py`, in `CREDIT_SOURCES` of `test_ad1428_s2_credit_census.py:145-152` |
| The repeats of #2341 ended before the history began | #2341 ended 2026-12-31T03:14Z; the history merged with #2355 on 2026-12-31 (#2344's last comment); `TRUST_RULES[1]` says that an episode counts once |
| A script is loaded by its path because the gate uses `-P` | `scripts/check_store_traces.py:157-166` |
| The copy is written by the flush and by a clean stop, and goes over the scores at a start | `dream_adapter.py:327`; `startup/shutdown.py:2346`; `warm_boot.py:91-98` |
| The figures of 2.2, 2.3 and 2.6 | hand arithmetic on `_plan_outcome`; T-1 holds those of 2.2, and of 2.3 and 2.6 the row of 176 and 2 for now, N = 20 and N = 50 |

**Names that are kept although a rule of the format would avoid their letters:** `contextlib.closing` in S-1 and T-1, `math.isclose` in S-1, and `pytest.CaptureFixture` in T-1. No other.

## 14. Absence Verified (2027-01-01, in BF-1210's tree unless said)

| Claim | Search | Found | Holds |
|---|---|---|---|
| The readers of 2.4 are all there are in `src/` | in `src/probos`: `\.(alpha\|beta\|observations\|uncertainty)\b`; `raw_scores\(`, `\.get_record\(`, `trust\w*\.summary\(`; the four names in quotes | the twelve rows of 2.4; the writers in `consensus/trust.py`; `turn_cost.py`, `tiered_knowledge.py`, `working_memory.py` (mean only); `warm_boot.py` (the copy); `startup/trust_identity.py` (keys, and whether `observations` is there); three models of other things (`execution_profile.py`, `profile_qualification_store.py`, `crew_development/discovery/confidence.py`); `federation/ard/trust_verifier.py` (creates) | yes, for direct reads by these names |
| No code of the HXI depends on certainty | `\b(alpha\|beta)\b\|observations\|uncertainty\|raw_scores\|trust_summary\|trust\.raw` in `ui/src`, without the `__tests__` folders | one reader of a trust pair, `ClinicalPanel.tsx:153-163`, for the mean only (9a, R2); the rest are drawing, camera, tool and service observations | yes: one reader of the mean, none of certainty |
| Transitive trust has no caller in `src/` | `transitive_score\(\|chain_path\(` in `src/probos` | the definitions and the protocol | yes |
| `render_trust_panel` has no caller in `src/`; nothing there reads `peer_alpha` or `peer_beta` | `peer_alpha\|peer_beta\|render_trust_panel` in `src/probos` | the definition of the panel; the two fields, a docstring and the call that fills them | yes |
| No code turns on a WAL for `identity.db` | `journal_mode` in `src/probos` | 32 lines in other modules; none in `identity.py` or the connection factory | yes, for these modules; a file that somebody else has converted is not seen |
| No test takes the new script from a listing of the folder | `"scripts"` within four lines of `glob(`, `iterdir(`, `walk(`, `listdir(` or `scandir(` in `tests`, over several lines | `tests/test_ci_shard_pytest_plugin.py:173-180` globs the `scripts` folder for six patterns of leftover evidence, none of which takes this name; three walks of a syntax tree | yes, for these forms; the broad gate is the proof |
| Nothing does this already | `trust_shadow\|shadow report\|2345\|recalibrat` in `src/`, `scripts/`, `tests/`, `docs/research/`, `DECISIONS.md` | shadow reports on admission and on stores, a recalibration of control charts (`priority4_cleanup.py`), and digits | yes |
| No other issue has this | `gh issue list --state all --search "trust shadow report recalibration"` | #2345, and #2076, its parent question | yes, as far as the search of GitHub goes |
| #2333 does not have R1 | its body and comments for `hyperactive`, `lifetime evidence`, `observations vs population` | none | yes |
| No issue has R2 | `gh search issues` over title, body and comments, all states: `ClinicalPanel`, `raw_scores`, `trustReadout`; `gh issue list --state all --search "clinical panel trust raw"`; the bodies and comments of #2333, #2034, #1523 and #1366 for `ClinicalPanel` and `trustReadout` | #2034 (the roster, the note and the textarea of the panel), #866 (AD-903, which made the read), #1366 and #1523 (other subjects) | yes, as far as the search of GitHub goes |
| The number is free | `scripts/ad_ceiling.py`; `git log --all --grep=AD-1461`; Grep `AD-1461` in `prompts/` of the draft tree | ceiling AD-1460; none; none | yes |

**Not verified:** I ran nothing. The vessel's data was not read, so the opaque share, the number of outcomes and whether the ship has a history at all are not known. The commercial overlay was not read.

## 15. Prior Art and Blind Spots

**Inside.** AD-1441's script is the pattern: the data folder, the address that makes no file, the exit codes. AD-1439 made the rows with this use in mind. BF-906 decided who is crew for a reader of the stores.

**Outside** (two searches, read as summaries and not in full).

- [The beta reputation system](https://mn.uio.no/ifi/english/people/aca/josang/publications/ji2002-bled.pdf) of Josang and Ismail has the same pair; later texts say that it ages old evidence with a forgetting factor. That is the fading which the issue sets beside a standing limit. Considered, and left to S2.
- [Counterfactual estimates from logs](https://arxiv.org/pdf/1808.07251v1.pdf) replay recorded events under a changed rule. Adapted: where the log does not hold the state that a rule depends on, the report prints bounds and does not claim a replay.

**Blind spots, and what was decided:**

- **The estimate assumes that the crew would have done the same.** A member with another rank might have got other work. No replay shows that either.
- **The names of the sources can change with the rules.** The report names a source for which it found nothing, so a misspelt or renamed one is seen.
- **The report goes by the settings that ship,** not by an edited `config/system.yaml`. With other dampening steps the bounds and the counts of failures would be others.
- **The newest save may be undone.** If the ship stopped hard after a save and before the copy, the next start puts the older score back. The report then shows a score that lasts until that start.
