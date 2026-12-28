# BF-1152: ten tier-audit tests wait for a real event log's writes, not for 0.25 s

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28
**Status:** I executed no test and no probe: every line number comes from reading. The orchestrator's serial runs on the built candidate (P1, P2, P4, P5, P7, P9, section 5, G1, G2) gave the results tabled below; the parallel runs P3, P6 and P8 are still expectations. **Owning issue:** #2294.
**Dependencies:** none. **Base:** main `f976379c0`, read at `G:\tmp\bld-main-m`. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** BF-1152, given by the orchestrator; #2294 is the only issue that leads with it, and nothing in the base tree names it.
**Kind:** test-only repair. `src/` does not change. **Size:** 3 edit blocks in two test files, 1 one-line pin, the flake record, the trackers. No new test.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

`TierAuditSink.drain()` waits at most `AUDIT_DRAIN_TIMEOUT_S = 0.25` s and returns with the writes still running (`src/probos/cognitive/tier_audit.py:22`, `:122-139`). Ten test nodes then need rows from a real `EventLog`, a file database, so they depend on the writes ending inside that bound (T1 drains twice). In the night `nightly-20261228-010004` the writes of T1 had not finished when its bounded drains returned; it found no terminal row, the night was red, and the merges of both lanes were frozen.

### Census (base tree; the nodes that need a row after a drain: 9 functions, 10 nodes, 3 files)

| Id | Node | Line |
|---|---|---|
| T1 | `tests/test_ad1324_audit_terminal.py::test_floor_unmet_terminal_carries_work_item_and_effective_tier_in_a_real_event_log` | `:123`, own log at `:126` |
| T2 | `tests/test_ad1324_terminal_context.py::test_floor_stop_terminal_records_carry_work_item_tiers_and_request_id` | `:70` |
| T3 | `tests/test_ad1324_terminal_context.py::test_terminal_cause_matches_what_the_live_router_returned` | `:93` |
| T4 | `tests/test_ad1324_terminal_context.py::test_plan_refusal_without_a_decision_records_empty_tiers_but_known_work_item` | `:107` |
| T5 | `tests/test_ad1324_terminal_context.py::test_call_exception_emits_one_faulted_terminal[redo]` | `:156` |
| T6 | `tests/test_ad1324_terminal_context.py::test_call_exception_emits_one_faulted_terminal[first]` | `:156` |
| T7 | `tests/test_ad1324_terminal_context.py::test_emit_terminal_sanitises_new_fields` | `:196` |
| T8 | `tests/test_ad1324_amendment5.py::test_floor_bound_ceiling_refusal_reaches_terminal_and_card_as_ceiling` | `:81` |
| T9 | `tests/test_ad1324_amendment5.py::test_non_floor_ceiling_refusal_is_tier_ineligible_with_ceiling_cause` | `:99` |
| T10 | `tests/test_ad1324_amendment5.py::test_tiny_window_refusal_stays_ineligible_and_files_a_distinct_ask` | `:112` |

T2 to T10 use the `event_log` fixture of `test_ad1324_terminal_context.py:30-37`; `test_ad1324_amendment5.py:33` imports it.

**Same fixture, needing no row (six nodes; the fixture gives them the 30 s bound too):** `terminal_context:175` (one node) reads after a drain and asserts that no terminal row exists; at 0.25 s a late row could make it pass wrongly, at 30 s the drain waits for that row (by reading; no probe shows it). `:186` (one node) builds no sink and drains nothing; it queries the log and asserts that it is empty. `:218` (two nodes) and `amendment5:196` (two nodes) never query the log. With T1's own patch, 16 nodes get the bound; ten of them need a row.

**Keep the real 0.25 s:** `audit_terminal:73` must (it tests the bound: `< 0.75` at `:80`), which is why the patch is not autouse. `:102` cancels a running drain and keeps it too.

### Where this contract departs from the request and the issue

| Premise | What the tree shows | Effect |
|---|---|---|
| The record gains an entry and no test moves | `tests/test_bf1030_flake_record.py:343` pins 57 entries and 68 pairs | one more one-line block (Q-3) |
| A bound of 0.5 s is too short for two 0.7 s writes | The two writes are separate tasks and their delays run side by side; T1 drains twice (`:39`, `:131`), so it waits 1.0 s in all, longer than 0.7 s. The mutant would survive on T1 | mutants run with a delay of 2.0 s (section 5) |
| `delay_plugin.py` as it stands | It imports `probos` at module level, and a `-p` module loads before the conftest that keeps the data directory away from the live vessel (`tests/conftest.py:7-20`) | the probe of section 4 imports inside `pytest_configure` |
| "Two chained writes" | They start together and queue at the log's write lock (`event_log.py:689`) | only the record's wording |

## 2. Decision

`tier_audit.AUDIT_DRAIN_TIMEOUT_S` is 30.0 s, set with `monkeypatch`, in two places: the body of T1, and the `event_log` fixture. The fixture has 15 nodes: T2 to T10, which need rows, and the six of section 1, which do not and get the same upper bound. `drain` reads the module's name at the call (`tier_audit.py:133`), so the patch reaches every caller, also through `agentic_dispatch.py:4664` and `tier_policy.py:456`, `:530`.

**Why 30 s.** Above the log's own 5.0 s wait budget for one write (`event_log.py:71`). Below the 180 s test timeout (`pyproject.toml:203`), with room: none of the 16 nodes has more than two drains that can wait, so 60 s at worst. `drain` returns when the writes end, so a normal run does not wait longer.

**Order.** An async fixture may take `monkeypatch` here: `tests/test_ad1323_continue_extension_e2e.py:164-165` and `tests/test_ad1206_repair_issue.py:191-192` do. pytest finalises in reverse order of setup, so `monkeypatch`, an argument of `event_log`, is undone after the fixture's `log.stop()`. In T1, `log.stop()` stands in the test body and runs before any teardown.

**Rejected.** A larger product constant (it would lengthen real turns; the records are evidence, not control, `tier_audit.py:7-9`). An autouse patch (`:73`). A second fixture, so that only nodes that need a row get the bound (a copy of the log's set-up, to keep a shorter bound on six nodes that do not test it, and `:175` could still pass on a late row). A poll for the row in each test (code in ten nodes, and a test that gives up still stops the log under running writes). An in-memory log (these tests exist to cross the real seam). A `process_timing` mark (it does not remove the race).

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**One commit.** The test edits, the record's class A entry (which must name its repair, `gate_flake_record.py:158-159`) and the pin are true only together. Order: Q-1, Q-2, the readings of section 4, then the record (3.1), Q-3, the trackers (3.2), the ledger.

Subject: `tests: ten tier-audit tests wait for the event log's writes, not for 0.25 s (#2294)`. Body ends `Refs #2294.`

Paths, 9: this contract; `tests/test_ad1324_audit_terminal.py`; `tests/test_ad1324_terminal_context.py`; `tests/test_bf1030_flake_record.py`; `docs/development/gate-flake-record.json`; `PROGRESS.md`; `DECISIONS.md`; `docs/development/open-ads-report.md`; `docs/development/ad-ledger-snapshot.json`.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a red list in section 4 other than the one named; an existing test outside the three named files that needs a change.

### Q-1: `tests/test_ad1324_audit_terminal.py` (one block, base `:123-124`)

SEARCH:
```python
async def test_floor_unmet_terminal_carries_work_item_and_effective_tier_in_a_real_event_log(tmp_path: Any) -> None:
    from probos.substrate.event_log import EventLog
```
REPLACE:
```python
async def test_floor_unmet_terminal_carries_work_item_and_effective_tier_in_a_real_event_log(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(tier_audit, "AUDIT_DRAIN_TIMEOUT_S", 30.0)  # BF-1152: the row is the property here, not the bound
    from probos.substrate.event_log import EventLog
```

### Q-2: `tests/test_ad1324_terminal_context.py` (two blocks, base `:10-11` and `:31-32`)

SEARCH:
```python
from probos.capability_request import CapabilityRequestStore
from probos.cognitive.swe_harness.agentic_loop import AgenticLoop, AgenticResult
```
REPLACE:
```python
from probos.capability_request import CapabilityRequestStore
from probos.cognitive import tier_audit
from probos.cognitive.swe_harness.agentic_loop import AgenticLoop, AgenticResult
```

SEARCH:
```python
async def event_log(tmp_path: Any):
    log = EventLog(tmp_path / "e.db")
```
REPLACE:
```python
async def event_log(tmp_path: Any, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(tier_audit, "AUDIT_DRAIN_TIMEOUT_S", 30.0)  # BF-1152: the tests read rows, so a drain waits for them
    log = EventLog(tmp_path / "e.db")
```

### 3.1 The flake record

From the build worktree (never the nightly's):

1. `PY scripts/gate_flake_record.py --check --gates-dir G:\tmp\flake-pair`. Expected: exit 1, `2 run(s) with a tested tree, 0 skipped, 0 unreadable; 1 new pair(s)`, and one `NEW` line, for T1.
2. `PY scripts/gate_flake_record.py --write --gates-dir G:\tmp\flake-pair`. Expected: exit 0, `wrote 1 pair(s)`. The entry lands between the `test_ad1270f_impact_selector.py` and `test_ad1324_provenance_concurrency.py` entries.
3. Q-R, on the file as step 2 left it (LF line ends, no other change).
4. `--check` with the same arguments. Expected: exit 0, `0 new pair(s)`.

**The pair is what `--write` will find.** Both manifests carry `tested_tree` `5afb12b29eed37acf8b689d98990a9699e1aff52`, `preflight_only` false and no `selection`; the red one lists T1 alone; the green one has `wrapper_exit_code` 0 and its passed file holds T1 (line 21536). The receipt in that folder is not read (`_NOT_MANIFESTS`, `:48`).

The generated `evidence`, as a reading:

| Side | manifest | label | started_at | head | workers |
|---|---|---|---|---|---|
| failed | `20261228T084804.961511Z-nightly-20261228-010004-627fc77d70ce-p61796-3b00731b.json` | `nightly-20261228-010004` | `2026-12-28T08:48:04.986181+00:00` | `627fc77d70ce6d514e9213179d167823f9388170` | 3 |
| passed | `20261228T004528.180392Z-ad1358s4-3ade30a5aacc-p54896-5b1439ae.json` | `ad1358s4` | `2026-12-28T00:45:28.211518+00:00` | `3ade30a5aaccc853ec18e22504b2b976e1728246` | 4 |

`failed.message`: `AssertionError: premise: one terminal record reached the real log\nassert 0 == 1\n +  where 0 = len([])`.

#### Q-R: `docs/development/gate-flake-record.json` (two blocks; the second stands only after step 2)

SEARCH:
```json
  "last_reviewed": "2026-12-26",
```
REPLACE:
```json
  "last_reviewed": "2026-12-28",
```

SEARCH:
```json
      "nodeid": "tests/test_ad1324_audit_terminal.py::test_floor_unmet_terminal_carries_work_item_and_effective_tier_in_a_real_event_log",
      "status": "open",
      "class": "R",
      "marked": false,
      "repaired_by": [],
      "issue": null,
      "mechanism": "unclassified: added by scripts/gate_flake_record.py --write; the Architect classifies it",
```
REPLACE:
```json
      "nodeid": "tests/test_ad1324_audit_terminal.py::test_floor_unmet_terminal_carries_work_item_and_effective_tier_in_a_real_event_log",
      "status": "fixed",
      "class": "A",
      "marked": false,
      "repaired_by": [
        "BF-1152"
      ],
      "issue": 2294,
      "mechanism": "The test reads a real EventLog after two drains (tests/test_ad1324_audit_terminal.py:39 and :131 at 627fc77d), and each drain waits at most AUDIT_DRAIN_TIMEOUT_S = 0.25 s and then returns with the writes still running (src/probos/cognitive/tier_audit.py:22, 128-139), so its premise at :135 held only if both SQLite writes ended within about 0.5 s. In nightly-20261228-010004 (3 workers) both drains timed out with 2 writes unfinished, the query found no terminal row, and log.stop() at :139 then shut the connection under the running writes, which gave the rollback error in the captured log. The sink behaved as designed (tier_audit.py:7-9); why the writes were slow that night is not proven. BF-1152 gives the tests that read a real log a 30 s drain bound; the product constant stays at 0.25 s. Residual: a write that waits longer than the log's own 5.0 s budget (src/probos/substrate/event_log.py:71) can still drop a row.",
```

`schema_notes` and `watch` need no change: `repaired_by` already holds BF numbers (`BF-1087`, on the entry after this one).

### Q-3: `tests/test_bf1030_flake_record.py` (one line, base `:343`; one entry and one pair more)

SEARCH:
```python
    assert len(entries) == 57 and sum(len(entry["evidence"]) for entry in entries) == 68
```
REPLACE:
```python
    assert len(entries) == 58 and sum(len(entry["evidence"]) for entry in entries) == 69
```

If main has moved this line by the time of the merge, the numbers are the base's plus one each.

### 3.2 Trackers

#### Q-GK1: `PROGRESS.md` (base `:1-2`; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1152 (YYYY-MM-DD), #2294 -- ten tier-audit tests wait for the event log's writes, not for 0.25 s.**
- **Cause.** The audit sink's drain gives up after 0.25 s by design. Ten test nodes need rows from a real event log right after it. In the night of 2026-12-28 the writes of one of them had not finished when its bounded drains returned; that turned the night red and froze both lanes' merges.
- **Change.** The bound is 30 s for those ten nodes, and for six more that share their log set-up and need no row. The product keeps 0.25 s, and the test of the bound itself keeps the real value. The flake record holds the pair as class A.
- **Residual.** A write that waits longer than the log's own 5 s budget can still drop a row.
- **Contract.** `prompts/bf-1152-ten-tier-audit-tests-wait-on-a-real-event-log.md`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1152 -- a test that reads audit rows waits for them; the product's drain bound stays short (YYYY-MM-DD, #2294)
- **The rule.** The tier-audit drain is a courtesy wait: the records are evidence, not control. A test that needs the rows patches the bound above the event log's own write budget. A test about the bound keeps the real value.
- **Rejected.** A longer bound in the product (it would lengthen real turns), an autouse patch, and a poll in each test.

```

No roadmap line: the Bug Tracker in `docs/development/roadmap.md` holds no BF-112x to BF-115x row, and BF-1145 added none.

**Ledger, after both:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`. It rewrites the report and the snapshot. The BF heading in `DECISIONS.md` puts BF-1152 under Shipped.

## 4. The probe and the readings

Outside the repository, never committed. Write it as `bf1152_delay_plugin.py` in a scratch folder (below `PROBE`):

```python
"""BF-1152 probe (outside the repository): delay every EventLog.log call. BF1152_DELAY_S sets the seconds."""
import asyncio
import os

DELAY_S = float(os.environ.get("BF1152_DELAY_S", "0.7"))


def pytest_configure(config):
    # Imported here, not at module level: a -p module loads before tests/conftest.py isolates the data directory.
    from probos.substrate import event_log

    original = event_log.EventLog.log

    async def slow_log(self, *args, **kwargs):
        await asyncio.sleep(DELAY_S)
        return await original(self, *args, **kwargs)

    event_log.EventLog.log = slow_log


def pytest_report_header(config):
    from probos.substrate import event_log

    return f"BF-1152 probe: delay {DELAY_S} s on {event_log.__file__}"
```

The header line must name the candidate's own `src`, not `D:\ProbOS\src`.

`FILES` is `tests/test_ad1324_audit_terminal.py tests/test_ad1324_terminal_context.py tests/test_ad1324_amendment5.py`. Set `$env:PYTHONPATH = "<tree>\src;<PROBE>"` and `$env:BF1152_DELAY_S`, then:

- serial: `PY -m pytest FILES -p bf1152_delay_plugin -n 0 -q -rf`
- parallel: `PY -m pytest FILES -p bf1152_delay_plugin -n 2 --dist=loadfile -q -rf`
- without the probe: the same without `-p bf1152_delay_plugin`

Node counts by reading: `audit_terminal` 8, `terminal_context` 10, `amendment5` 1,593 (18, and 1,575 of one parametrized check at `:283`), together 1,611.

| Run | Tree | Delay | Mode | Expected red |
|---|---|---|---|---|
| P1 | base | none | serial | none (1,611 passed) |
| P2 | base | 0.7 | serial | exactly T1 to T10 (10 failed, 1,601 passed) |
| P3 | base | 0.7 | parallel | exactly T1 to T10 |
| P4 | base | 0 | serial | none (control) |
| P5 | after Q-1, Q-2 | none | serial | none |
| P6 | after | none | parallel | none |
| P7 | after | 0.7 | serial | none |
| P8 | after | 0.7 | parallel | none |
| P9 | after | 0 | serial | none (control) |

Compare the node lists, not the counts. In P2 the one drain before the read (two for T1) waits 0.25 s (0.5 s) against 0.7 s, so a stall of the host between the emit and the read could turn a node of P2 green; rerun P2 with a delay of 2.0 before calling it a hard stop.

**Existing tests around the change:**

- **G1, the record and the ledger:** `PY -m pytest tests/test_bf1030_flake_record.py tests/test_ad1184_ad_ledger.py -q -n 0`. After Q-R without Q-3, `test_the_committed_record_is_valid_canonical_and_holds_the_seed` is red; after Q-3 all pass.
- **G2, the tests that parse every file under `tests/`:** `PY -m pytest tests/test_ad1248_slice_c_one_shape.py tests/test_ad1270e2g_crew_models.py tests/test_ad1270f_shutdown_grace.py -q -n 0`. Same result before and after: the edits add no `fast_teardown`, no `crew_execution` key set and no read of `config.py`.

**Host time, a reading:** P1 to P9 and the five runs of section 5 are 14 runs of about a minute; the waits add about 15 s at 0.7 s and about 45 s at 2.0 s (21 drains). About 20 minutes on a quiet host.

## 5. Mutation table (the edited tree; delay 2.0; serial; each mutant alone, then reverted)

| Id | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `tests/test_ad1324_audit_terminal.py` | `monkeypatch.setattr(tier_audit, "AUDIT_DRAIN_TIMEOUT_S", 30.0)` | `pass` | T1 |
| M2 | `tests/test_ad1324_terminal_context.py` | `monkeypatch.setattr(tier_audit, "AUDIT_DRAIN_TIMEOUT_S", 30.0)` | `pass` | T2 to T10 |
| M3 | `tests/test_ad1324_audit_terminal.py` | `"AUDIT_DRAIN_TIMEOUT_S", 30.0` | `"AUDIT_DRAIN_TIMEOUT_S", 0.5` | T1 |
| M4 | `tests/test_ad1324_terminal_context.py` | `"AUDIT_DRAIN_TIMEOUT_S", 30.0` | `"AUDIT_DRAIN_TIMEOUT_S", 0.5` | T2 to T10 |
| N1 | none | n/a | n/a | none (control: 30.0 at a delay of 2.0) |

Each Old stands once in its file after Q-1 and Q-2. The delay is 2.0 s because T1 waits 2 x 0.5 = 1.0 s under M3.

**Campaign of record:** one run, with the tree id and the sha256 of both test files. A later change to one file reruns that file's two mutants.

## 6. Repository checks

| Check | Moves? |
|---|---|
| `gen_ad_ledger.py --check` | yes: red after the trackers until the ledger is regenerated (3.2) |
| `check_architecture_principles.py --check` | no: it reads `tests/` only in files that hold `getsource` or `read_text` (`:249`, `:1035`); the two AD-1324 files hold neither, and Q-3 changes two numbers |
| `check_seam_contracts.py`, `check_store_registry.py`, `gen_config_reference.py`, `check_config_facade.py`, `check_config_profiles.py` | no: they read `src/`, the configuration files, the seam and store registries and `tests/conftest.py`; none changes |
| `python -m compileall` | must pass; three test files change |

## 7. Reviewer's checklist (properties to verify)

(a) `src/` is unchanged, and the product constant is 0.25. (b) T1 to T10, the nodes that need rows from a real `EventLog` after a tier-audit drain, run with the 30 s bound. So do the six further nodes of the `event_log` fixture (section 1), which need no row: 16 nodes in all, and none beyond them. (c) `audit_terminal:73` and `:102` run with the real constant. (d) The patch is in force before the first write and is undone after the log stops. (e) No assertion was weakened or removed. (f) The record's entry is valid, names BF-1152 and #2294, and its text claims nothing the pair or the code does not show. (g) The pin moved by one entry and one pair.

Declared, not findings: the residual that the record states; the longer bound on the six nodes that need no row; the probe is not committed; no new test, because the property is a wait that only a delayed log shows.

## 8. Pull request paragraph

> **BF-1152 (#2294): ten tier-audit tests wait for the event log's writes, not for 0.25 s.** The tier-audit drain gives up after 0.25 s by design, because its records are evidence and not control. Ten test nodes in three files need rows from a real event log right after it, so they depended on the writes finishing inside that bound. In the night of 2026-12-28 the writes of one of them had not finished when its bounded drains returned; that turned the night red and froze the merges of both lanes. The ten nodes now run with a 30 s bound, which is above the log's own 5 s wait budget for a write; a drain returns as soon as the writes end. Six more nodes share the same log set-up and get the same bound; none of them needs a row. The product constant is unchanged, and the test of the bound itself keeps the real value. The flake record gains the pair as class A. Residual: a write that waits longer than the 5 s budget can still drop a row. Refs #2294.

## 9. Comment for #2294 (after the merge; fill the brackets from the runs)

> BF-1152 is merged in [commit]. **Changed:** in the ten nodes this issue lists, the tier-audit drain waits up to 30 s for the event log's writes. Six more nodes share their log set-up and get the same bound; none of them needs a row. The product keeps 0.25 s. The flake record holds the pair as class A with this issue. **Proven:** with every event-log write delayed by 0.7 s, exactly those ten nodes failed before the change and all [1,611] nodes of the three files passed after it, serially [and on two workers]. With no delay all passed: before the change serially, after it serially [and on two workers]. Under a 2 s delay, removing either of the two edits, or lowering its bound to 0.5 s, turned red exactly those of the ten that rely on it. **Not proven here:** why the writes had not finished in time that night, and that the next night is green. The next scheduled night is 08:00Z on 2026-12-29; the class A entry stands on the probe until a night has passed on it. **Residual:** a write that waits longer than the log's own 5 s budget can still drop a row.

## 10. Acceptance criteria

- [ ] P1 to P9 and section 5 gave the named node lists; G1 and G2 pass.
- [ ] `git diff --cached --stat` shows the 9 paths and nothing under `src/`.
- [ ] `gate_flake_record.py --check --gates-dir G:\tmp\flake-pair` exits 0; the seven repository checks and `compileall` pass.
- [ ] No text from sections 8 and 9, no tracker block of 3.2, and not the record's `mechanism`, holds a stem the request names.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 8 SEARCH/REPLACE blocks (Q-1 one, Q-2 two, Q-R two, Q-3 one, Q-GK1 one, Q-GK2 one); no new file but this contract. Date placeholders: 2. Mutants 4, control 1.

## 11. What this does not change

`tier_audit.py`, `event_log.py`, the drain bound in the product, `tests/test_ad1324_amendment5.py`, the in-memory log tests, the flake record's other entries, its `watch` and its notes, the nightly scripts.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-28, `G:\tmp\bld-main-m`)

| Claim | Evidence |
|---|---|
| The bound, read at the call; a timeout is a warning and a return | `tier_audit.py:22`, `:128-139` |
| Each write is its own task | `tier_audit.py:113-120` |
| The write budget; the writer lock | `event_log.py:71`, `:688-689` |
| `stop()` shuts the connection | `event_log.py:613-617` |
| The one drain in the executor, after both terminal records | `agentic_dispatch.py:4630-4664` |
| `drain_audit` passes to the sink | `tier_policy.py:452-458`, `:526-532` |
| T1 to T10, their reads and the fixture | `test_ad1324_audit_terminal.py:34-40`, `:122-139`; `test_ad1324_terminal_context.py:25-37`, `:69-213`; `test_ad1324_amendment5.py:33`, `:80-130` |
| `tier_audit` and `pytest` already imported in the first file; `pytest` in the second | `test_ad1324_audit_terminal.py:10`, `:12`; `test_ad1324_terminal_context.py:8` |
| Automatic asyncio mode, 180 s timeout, `-n 16 --dist=loadfile` | `pyproject.toml:194`, `:203`, `:209` |
| The record's rules for class A, status and `repaired_by` | `gate_flake_record.py:87-91`, `:146-159` |
| What `--write` adds, and where it sorts it | `gate_flake_record.py:375-394` |
| A known pair is matched by node and failed manifest | `gate_flake_record.py:365-372` |
| The committed record is held to the writer's format and to the counts | `test_bf1030_flake_record.py:336-346`; 57 `nodeid` lines counted |
| Ledger: a BF heading in `DECISIONS.md` counts as shipped | `gen_ad_ledger.py:229-231` |
| The files named here are the same at the red commit | `git diff --stat 627fc77d7 f976379c0` over the seven files: empty |
| The three test files that walk `tests/` | `test_ad1248_slice_c_one_shape.py:251`, `test_ad1270e2g_crew_models.py:718`, `test_ad1270f_shutdown_grace.py:902`, `:1069` |

## 14. Absence Verified (2026-12-28, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| No test patches the bound; outside the three files, this search finds no test that drains this sink into a real log | Grep `AUDIT_DRAIN\|\.drain\(\)\|drain_audit\|TierAuditSink\(\|ad1324_tier_decision` in `tests/**/*.py` | this sink: `audit_terminal`, `terminal_context`, and one in-memory test that calls `drain_audit` once (`:45`); every other hit is a bus, a writer or a store | yes |
| No other AD-1324 test builds a real log | Grep `\bEventLog\(\|event_log\s*=\|_drive\(` in `tests/test_ad1324*.py` | `audit_terminal:126`, `terminal_context:32`; `_drive` with a log only in `terminal_context` and `amendment5` | yes |
| Nothing else names the three test files | Grep of their names over the tree without `prompts/` | the import at `amendment5:33` | yes |
| Nothing else pins the record's counts | Grep `flake_record\|flake-record` in `tests/`, `scripts/` | `test_bf1030_flake_record.py:343`; the others build their own record | yes |
| No executor step after the drain writes to the log | Grep `event_log\b` in `agentic_dispatch.py` | `:2614` (the sink), `:3128` (the tool executor) | yes |
| No node beyond the 16 of section 1 gets the bound | Grep `test_ad1324_terminal_context` in `tests/`; the argument `event_log` read in both files | one import, `amendment5:33`; 10 nodes in `terminal_context` and 5 in `amendment5` take the fixture, and T1 has its own patch | yes (review round 1's AST census: 1 + 15) |

## 15. Prior Art and Blind Spots

No outside search: one test constant in one repository. Inside: BF-1094 and BF-1105 met a related shape (a time bound that covered more than the property under test) and gave the test's premise a deadline of its own; the product stayed as it was (`DECISIONS.md:531-534`, `:597-600`).

- **A write that never ends** now takes 30 s for each drain to show in the 16 nodes, instead of 0.25 s. `audit_terminal:73` still holds the real bound.
- **The same shape elsewhere:** a real store read right after a bounded wait. Considered, deferred: no census beyond this sink.
