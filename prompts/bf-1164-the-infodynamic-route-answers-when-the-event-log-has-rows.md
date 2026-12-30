# BF-1164: the infodynamic route answers when the event log has rows

**Drafted by:** `claude-architect` (Opus 5.6), 2026-12-30
**Status:** I ran no test and imported nothing: every line number and every expected result below comes from reading. Section 4 is the orchestrator's to run. **Owning issue:** #1419, item F-9 of its section "From #1132 / AD-1195" (a register: it stays open).
**Dependencies:** none. **Base:** main, tree `5389a67764a98f468aca4dadc0def761a1572db3`, read at `G:\tmp\gatewt-batch1`. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** BF-1164, given by the orchestrator, who claims it on #2173 when the build starts.
**Kind:** one source file, one new test file, two existing test files. **Size:** 2 edit blocks in `src/probos/cognitive/infodynamic.py`, 6 in the two test files, 2 tracker blocks, 1 new file of 3 test functions (3 cases).

Design: holds: the probe compares the stored text with a cutoff written in the same form, as `EventLog.count_since` (`event_log.py:1255-1257`) and `EventLog.prune` (`:1365-1370`) already do over the same column.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

`GET /api/infodynamic` computes three entropy signals. For the first, `InfodynamicProbe._event_log_entropy` reads the newest 10,000 rows of the event log and keeps those of the last hour. It calls `float()` on each row's timestamp (`infodynamic.py:122`). The event log writes that column as UTC ISO text (`event_log.py:657`, a `TEXT NOT NULL` column at `:80`) and returns it unchanged (`:1216`), so `float()` raises `ValueError` on the first row. The line stands outside the `try` above it, and neither `analyze()` nor the route catches it.

## 2. Decisions

### 2.1 Is it a defect, and how far does it reach

Yes, on reading; run R1 of section 4 is the probe.

| Question | Answer |
|---|---|
| What the rows hold | ISO text with an offset, for example `2026-12-30T01:02:03.456789+00:00`. One writer sets it (`event_log.py:657`) |
| Who calls `analyze()` | One caller in `src/`: the route (`routers/infodynamic.py:20`). No code schedules the probe |
| Is it on | Yes, in code (`config_models/emergence.py:25`) and in `config/system.yaml:1251-1254` |
| What a call does today | The request fails with a server error as soon as the log holds one row that is not a routed one. With an empty log it answers |
| Who asks | Nothing in `ui/src` names the route. It is a person's or a script's request |
| Severity | The register says Medium. I read it as **Low (P3)**: a shipped read-only route is out of order, and nothing in the repository depends on it. It goes first among the three contracts because it is the only one of the four items that fails on a default vessel today |

The existing tests did not show it because their rows hold numbers (`tests/test_ad491_infodynamic.py:124-127`). AD-1195's test met the defect and put an adapter in front of the real store (`tests/test_ad1195_durable_event_seam.py:1795-1809`).

### 2.2 The repair

| # | Option | What it does to today's behaviour |
|---|---|---|
| 1 | **Chosen.** Compare the text with a cutoff in the same form | The route answers. Two test files that hand the probe numbers change to what the store holds |
| 2 | Parse each row with `datetime.fromisoformat` and compare numbers | The same, with up to 10,000 parses a call, and one malformed row would again end the request |
| 3 | A helper that takes both numbers and text | No existing test changes, and the probe keeps a path for a shape that only tests produce |
| 4 | A `since` filter in `EventLog.query` | A change to a shared method for one caller |

**Why text order is right.** Every row is written by the same expression in UTC, so text order is time order. A row written on an exact second has no fraction: `...:03+00:00` sorts before `...:03.5+00:00`, since `+` precedes `.`.

**What wakes up.** Each request now also sends `INFODYNAMIC_REPORT` (`infodynamic.py:98`), which it never reached before when the log had rows. No listener in `src/` names it and no reader in `ui/src` does. The type has no declared persistence class (`event_persistence.py:282`), so no row is written for it. No new setting.

### 2.3 Out of scope, recorded

- The limit of 10,000 rows can cut the hour short on a busy vessel. As today.
- The register's other items: this change touches none of their files.

### 2.4 Consumers and tests

| Who | What happens |
|---|---|
| `routers/infodynamic.py` | no change; it answers |
| `startup/finalize.py:4983-4992` | builds the probe; no change |
| `tests/test_ad491_infodynamic.py:121-136` | **changes**: its rows hold numbers; T-2 gives them stored text |
| `tests/test_ad1195_durable_event_seam.py:1795-1809`, `:1903-1930` | **changes**: T-3 takes the adapter out, so the test reads the real store |
| the other cases of both files | never reach the comparison: they have no event log |

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, `src/probos/cognitive/infodynamic.py`, the new test, the two existing tests. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json` (shared with the batch). Bodies end `Refs #1419.`

C1's subject: `infodynamic probe: read the event log's timestamps as stored (#1419 F-9)`.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a T-1 case that differs from section 5; an existing test outside T-2 and T-3 that needs a change to pass; any second file under `src/`.

### Q-1: `src/probos/cognitive/infodynamic.py` (two blocks, base `:16-19`, `:121-122`)

SEARCH:
```python
from collections import Counter
from dataclasses import dataclass, field
from typing import Any
```
REPLACE:
```python
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any
```

SEARCH:
```python
        cutoff = time.time() - self._event_window
        windowed = [e for e in events if float(e.get("timestamp", 0) or 0) >= cutoff]
```
REPLACE:
```python
        # BF-1164 (#1419 F-9): EventLog stores UTC ISO text; compared as text, as its count_since and prune do.
        cutoff = (datetime.now(timezone.utc) - timedelta(seconds=self._event_window)).isoformat()
        windowed = [e for e in events if e["timestamp"] >= cutoff]
```

### T-1: new file `tests/test_bf1164_infodynamic_over_stored_events.py`

```python
"""BF-1164 (#1419 F-9): ``GET /api/infodynamic`` answers when the event log has rows.

The contract is ``prompts/bf-1164-the-infodynamic-route-answers-when-the-event-log-has-rows.md``. Real objects: the
event log on tmp_path, the probe, the router. The vessel is a namespace with the three attributes the probe reads.
"""

from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from probos.cognitive.infodynamic import InfodynamicProbe
from probos.routers.infodynamic import router
from probos.substrate.event_log import EventLog


@contextlib.asynccontextmanager
async def _event_log(tmp_path: Path) -> AsyncIterator[EventLog]:
    log = EventLog(tmp_path / "events.db")
    await log.start()
    try:
        yield log
    finally:
        await log.stop()


async def _event_signal(log: EventLog) -> dict[str, Any]:
    """Ask the route, with a window of one hour, and return its signal over the event log."""
    vessel = SimpleNamespace(event_log=log, trust_network=None, registry=None)
    vessel.infodynamic_probe = InfodynamicProbe(runtime=vessel, event_window_seconds=3600.0)
    app = FastAPI()
    app.include_router(router)
    app.state.runtime = vessel
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        answer = await client.get("/api/infodynamic")
    assert answer.status_code == 200
    [signal] = [s for s in answer.json()["signals"] if s["name"] == "event_log_category"]
    return signal


async def _age(log: EventLog, event: str, minutes: int) -> None:
    """Give the stored row of this event an earlier time, in the form the log writes on an exact second."""
    stamp = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).replace(microsecond=0).isoformat()
    await log._db.execute("UPDATE events SET timestamp = ? WHERE event = ?", (stamp, event))
    await log._db.commit()


async def test_the_route_answers_over_stored_rows(tmp_path: Path) -> None:
    """Four rows of two categories, written by the log itself: one bit of entropy."""
    async with _event_log(tmp_path) as log:
        for index in range(2):
            await log.log("system", f"system_{index}")
            await log.log("mesh", f"mesh_{index}")

        signal = await _event_signal(log)

    assert signal["entropy"] == pytest.approx(1.0)
    assert (signal["sample_size"], signal["bucket_count"]) == (4, 2)


async def test_only_the_rows_of_the_window_count(tmp_path: Path) -> None:
    """A row of now and one of 30 minutes ago count; one of 90 minutes ago does not."""
    async with _event_log(tmp_path) as log:
        await log.log("system", "outside")
        await log.log("system", "inside")
        await log.log("mesh", "now")
        await _age(log, "outside", 90)
        await _age(log, "inside", 30)

        signal = await _event_signal(log)

    assert signal["entropy"] == pytest.approx(1.0)
    assert (signal["sample_size"], signal["bucket_count"]) == (2, 2)


async def test_an_empty_log_still_reads_as_zero(tmp_path: Path) -> None:
    """What stays: no row, no entropy, and an answer."""
    async with _event_log(tmp_path) as log:
        signal = await _event_signal(log)

    assert (signal["entropy"], signal["sample_size"], signal["bucket_count"]) == (0.0, 0, 0)
```

### T-2: `tests/test_ad491_infodynamic.py` (two blocks: the rows hold what the log stores)

SEARCH:
```python
import time
from typing import Any
```
REPLACE:
```python
from datetime import datetime, timedelta, timezone
from typing import Any
```

SEARCH:
```python
    now = time.time()
    events = [
        {"category": "intent", "timestamp": now - 60},
        {"category": "intent", "timestamp": now - 60},
        {"category": "audit", "timestamp": now - 30},
        {"category": "audit", "timestamp": now - 30},
    ]
```
REPLACE:
```python
    stamp = (datetime.now(timezone.utc) - timedelta(seconds=60)).isoformat()  # BF-1164: as EventLog stores it
    events = [
        {"category": "intent", "timestamp": stamp},
        {"category": "intent", "timestamp": stamp},
        {"category": "audit", "timestamp": stamp},
        {"category": "audit", "timestamp": stamp},
    ]
```

### T-3: `tests/test_ad1195_durable_event_seam.py` (four blocks: the adapter goes, the test reads the real store)

SEARCH:
```python
from datetime import datetime
from pathlib import Path
```
REPLACE:
```python
from datetime import datetime, timedelta, timezone
from pathlib import Path
```

SEARCH:
```python
class _EpochTimestampEventLog:
    """A real EventLog whose ``query`` rows carry epoch-second timestamps, which AD-491 reads.

    AD-491's window filter calls ``float()`` on each row's timestamp, and EventLog writes
    ISO-8601 text, so over the unadapted store ``analyze()`` raises ValueError before it
    forms a bucket (measured on this tree; pre-existing, and outside AD-1195). Every
    ``query`` argument, ``exclude_category`` included, reaches the real EventLog as given.
    """

    def __init__(self, inner: EventLog) -> None:
        self.inner = inner

    async def query(self, **kwargs: Any) -> list[dict[str, Any]]:
        rows = await self.inner.query(**kwargs)
        return [dict(r, timestamp=datetime.fromisoformat(r["timestamp"]).timestamp()) for r in rows]


def _event_signal(report: InfodynamicReport) -> EntropySignal:
```
REPLACE:
```python
def _event_signal(report: InfodynamicReport) -> EntropySignal:
```

SEARCH:
```python
    adapted = _EpochTimestampEventLog(event_log)
    probe = InfodynamicProbe(
        runtime=SimpleNamespace(event_log=adapted, trust_network=None, registry=None),
```
REPLACE:
```python
    probe = InfodynamicProbe(
        runtime=SimpleNamespace(event_log=event_log, trust_network=None, registry=None),
```

SEARCH:
```python
    cutoff = time.time() - 3600.0
    routed = [r for r in await adapted.query(limit=10_000) if r["category"] == ROUTED_CATEGORY]
```
REPLACE:
```python
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    routed = [r for r in await event_log.query(limit=10_000) if r["category"] == ROUTED_CATEGORY]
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

**BF-1164 (YYYY-MM-DD), #1419 F-9 -- the infodynamic route answers when the event log has rows.**
- **Why.** `GET /api/infodynamic` read the log's ISO timestamps with `float()`, so it failed as soon as the log held a row.
- **Change.** The probe compares the stored text with a cutoff in the same form, as the event log's own readers do.
- **Shown by.** `tests/test_bf1164_infodynamic_over_stored_events.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1164 -- the infodynamic probe reads the event log's timestamps as stored (YYYY-MM-DD, #1419 F-9)

**Decision.** The probe's window is a text comparison over the UTC ISO column, the rule of `EventLog.count_since` and `prune`. Tests hand it rows of the store's own shape.

**Rejected.** A helper that also takes numbers: only tests produced them, and that is how the defect stayed unseen.

```

**Ledger, after the batch's tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. The probe and the readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_bf1164_infodynamic_over_stored_events.py -n 0 -q -rf` | 2 failed, 1 passed (section 5) |
| R2 | C1 | the same | 3 passed |
| R3 | C1 | section 6, each mutant alone | the Red column |
| R4 | C1 | G1 and G2 of section 7 | all pass |

T-1 uses nothing that this change adds, so F0 needs no block of Q-1. In R1 both red cases must fail with `ValueError: could not convert string to float` out of `infodynamic.py:122`; the test's transport hands the application's error to the caller. If they pass on F0, F-9 is not a defect: stop, and bring the output to the Architect.

## 5. Tests

| T-1 case | On F0 |
|---|---|
| `test_the_route_answers_over_stored_rows` | **red** |
| `test_only_the_rows_of_the_window_count` | **red** |
| `test_an_empty_log_still_reads_as_zero` | passes: it pins what stays |

Three functions, 3 cases: 2 red, 1 green.

**The clock.** Nothing waits. The two aged rows stand 30 minutes from the edge of the window on either side, so a loaded host does not move a reading.

**Traced by reading, each case against the code:** the router is mounted at `/api/infodynamic` and its one path is empty (`routers/infodynamic.py:11-14`); `get_runtime` returns `app.state.runtime` (`routers/deps.py:15-17`); with no trust network and no registry the other two signals are zero (`infodynamic.py:132-146`, `:174-181`); with no emitter `_emit` returns at once (`:197`); `EventLog.log` takes category and event by position (`event_log.py:624-627`); `_db.execute` is awaited with parameters and `_db.commit` exists (`:807`, `:817`); no trigger guards the table (section 14); `asyncio_mode` is `auto`, so the cases need no mark.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after Q-1. Each mutant runs T-1's file.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/cognitive/infodynamic.py` | `if e["timestamp"] >= cutoff]` | `if float(e["timestamp"]) >= cutoff]` | `test_the_route_answers_over_stored_rows`, `test_only_the_rows_of_the_window_count` |
| M2 | `src/probos/cognitive/infodynamic.py` | `if e["timestamp"] >= cutoff]` | `if e["timestamp"]]` | `test_only_the_rows_of_the_window_count` |
| M3 | `src/probos/cognitive/infodynamic.py` | `timedelta(seconds=self._event_window)` | `timedelta(minutes=self._event_window)` | `test_only_the_rows_of_the_window_count` |
| M4 | `src/probos/cognitive/infodynamic.py` | `timedelta(seconds=self._event_window)` | `timedelta(seconds=-self._event_window)` | `test_the_route_answers_over_stored_rows`, `test_only_the_rows_of_the_window_count` |
| control | `src/probos/cognitive/infodynamic.py` | `Pure observability. No mutations.` | `Pure observability; no mutations.` | none |

Four mutants and the control; none is slow.

**Campaign of record:** one run, with C1's tree id and the sha256 of `infodynamic.py` and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 probe and store | `test_bf1164_infodynamic_over_stored_events`, `test_ad491_infodynamic`, `test_ad1195_durable_event_seam` |
| G2 censuses | `test_ad1195_event_persistence_contract`, `test_ad1195_eventlog_pair_freeze`, `test_ad1270e2h_emergence_models`, `test_ad1270b_architecture_fitness`, `test_layer_boundaries` |
| G3 ledger (C2) | `test_ad1184_ad_ledger` |

**Census.** No test names the path `cognitive/infodynamic.py` or reads its source (section 14). `test_ad1270e2h_emergence_models` pins the settings, which do not change. Tests that read every file under `src/probos` were not opened one by one: recorded, not verified. The broad gate runs them.

**Repository checks:** `compileall`; `scripts/check_architecture_principles.py --check`; `scripts/check_store_registry.py --check`; `gen_ad_ledger.py --check` (C2). No configuration field changes.

**Reviewer's checklist (properties to verify).** (a) The comparison is text against text, in one form and one zone. (b) No path is left that takes a number. (c) The two edited test files read what the store writes, and no case lost an assertion. (d) `import time` is still used in the source file (`generated_at`).

## 8. Pull request paragraph

> **BF-1164 (#1419 F-9): the infodynamic route answers when the event log has rows.** `GET /api/infodynamic` measures the entropy of the last hour's events. It read each row's timestamp with `float()`, but the event log stores UTC ISO text, so the request failed as soon as the log held a row. The probe now compares the stored text with a cutoff in the same form, as the event log's own window readers do. Two existing tests had handed the probe numbers, which hid this; they now read rows of the store's shape. Refs #1419.

## 9. Comment for #1419 (after the merge; fill the brackets from the runs)

> F-9 (section "From #1132 / AD-1195") is done by BF-1164 (pull request [number], merge commit [commit]). **Changed:** the infodynamic probe compares the event log's stored ISO text with a cutoff in the same form. **Proven:** with a real event log and the real route, the request answers over stored rows and counts only those of the window. [2] of [3] cases failed before the change, and each of [4] mutants turned the named test red. **Severity as read:** Low, not Medium: the route is the only caller and nothing in the repository asks it. This register stays open for its other items.

**The edit of F-9's line in the issue body** (this line only):

- `- [ ] **F-9 (Medium, pre-existing): AD-491's` becomes `- [x] **F-9 (Medium, pre-existing): AD-491's`.
- After its last sentence (`The reviewer confirmed it.`) append: ` **Repaired YYYY-MM-DD by BF-1164, a slice of this issue (pull request #[number], merge commit [commit]).** The probe compares the stored text; the route answers.`

## 10. Acceptance criteria

- [ ] R1 to R4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows five paths, and one under `src/`.
- [ ] The repository checks of section 7 and G3 pass.
- [ ] No text from sections 8 and 9, and no tracker block of 3.1, holds a stem the request names.
- [ ] One full broad gate on the merged tree of the batch, then the pull request.
- [ ] F-9's line is ticked with the edit of section 9; #1419 is still open.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 10 SEARCH/REPLACE blocks (Q-1 two, T-2 two, T-3 four, Q-GK1 one, Q-GK2 one); one new file beside this contract; date placeholders 2 in the tracker blocks (and 1 in section 9's edit); T-1 3 functions, 3 cases (2 red, 1 green); mutants 4 (M1 to M4), control 1, slow 0.

## 11. What this does not change

The event log and its schema, the route's answer format, the other two signals, the settings, the limit of 10,000 rows, and every other item of #1419.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-30, `G:\tmp\gatewt-batch1`)

| Claim | Evidence |
|---|---|
| `float()` on the row's timestamp, outside the `try` | `cognitive/infodynamic.py:109-122` |
| The stored form, the column, the returned value | `substrate/event_log.py:657`, `:80`, `:1216` |
| The log's own readers compare text | `substrate/event_log.py:1255-1258`, `:1365-1370` |
| The probe is built when enabled, with the runtime's emitter | `startup/finalize.py:4983-4992`; `config_models/emergence.py:22-27`; `config/system.yaml:1251-1254` |
| The route awaits `analyze()` with no guard | `routers/infodynamic.py:14-20` |
| The two tests that hand the probe numbers | `tests/test_ad491_infodynamic.py:121-136`; `tests/test_ad1195_durable_event_seam.py:1795-1809`, `:1903-1930` |
| `time` has other uses in the seam test, and `datetime` has none but the adapter | the same file, `:248`, `:600`, `:1398` and `:1809` |

## 14. Absence Verified (2026-12-30, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| One caller of the probe in `src/` | Grep `InfodynamicProbe\|infodynamic_probe\|\.analyze\(\)` in `src`, `tests`, `scripts` | the route and the wiring; the other `analyze()` calls are other classes | yes |
| Nothing in `ui/src` reads the route or the event | Grep `infodynamic` (any case) in `ui/src/**/*.ts*` and `src/probos` | none in `ui/src`; in `src` the module, the route, the wiring, the setting, the type and its persistence entry | yes |
| No trigger on the events table | Grep `TRIGGER` in `substrate/event_log.py` | none | yes |
| No test reads this file's source | Grep `cognitive/infodynamic\.py` and `getsource\((...\|InfodynamicProbe)` in `tests/` | none | yes, for those two forms |

## 15. Prior Art and Blind Spots

No outside search: the question is one column's format inside this repository. BF-925 (#1655) set the text comparison in `count_since`; AD-1195 measured this defect and left it outside its scope.

- **A blind spot of the tests, named.** A stand-in that returns rows of another shape than the store hides this class of defect. T-2 keeps its stand-in and gives it the store's shape; T-1 and T-3 use the store.
