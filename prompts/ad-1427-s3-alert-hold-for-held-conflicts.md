# AD-1427 S3 (#2075): hold the divergence advisory while its conflict is held unchanged

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-19 (review round 1: R10-R13; review round 2: R14-R18; the dates of runs and revisions are UTC, R19)
**Status:** ready to build; **Oracle: executed 2026-12-19** in `G:\tmp\arch-oracle-2075s3` (clean `6c92e9e10`) by `claude-architect`: O1-O5 run, O6 and the preflight left to the orchestrator (section 18, Revision notes R1-R19).
**Base:** `6c92e9e10754dd6aeb684e45e9628855a23b8047` (tree `9ff0b24ac8504c1bd744ecde01ad024a5e7b398c`): origin/main `1aee7b8ee` plus the frozen batch S1 + S2a + S2b1 of #2075. **This slice builds after that batch merges** (its own gate and pull request, possibly together with S2b2).
**Dependencies:** S1 (`cognitive/open_conflicts.py`), S2a (`cognitive/divergence_conflicts.py`, `bridge_alerts.divergence_dedup_key`, the call site in `proactive.py`). S2b1 is in the tree; S3 uses none of its code (section 3, "Settled").
**AD number:** AD-1427 (allocated). No new number.
**Size:** 51 net added lines of source in three files (counted from the blocks: 1a +10, 1b +11, 1c +4, 1d +1, 1e +1, Section 2 +14, 3a +4, 3c +3, 3d +3; expected `git diff --numstat`: `bridge_alerts.py` +30 -3, `divergence_conflicts.py` +14 -0, `proactive.py` +15 -5, R14), 438 lines of tests in one new file (18 functions, 43 cases, counted in the oracle), two SEARCH/REPLACE blocks in S1's contract, two tracker entries. One Builder milestone. `git diff --stat` is denied to the bridge (R8).
**Config:** no new field. The flag `belief_revision.open_conflicts_enabled` (S2a) decides whether a holder exists; with no holder the alert check gets the scan alone.

## 0. What is decided already, cited and not re-decided

- **Decision B (S2a review round 1, recorded on #2075):** the alert hold matches an alert on the **report of the scan that raised it** (`HeldReport.divergence_key`, `HeldReport.unchanged`, returned by `DivergenceConflicts.hold_from_divergence`), not on keys stored on entries. Keys over 512 characters reach the report and are not stored (`divergence_conflicts.py:129-130`). Rejected there: refreshing the stored key in S1; a pair-based key.
- **Slicing (comment 7832751423):** "`check_divergence` holds a key whose conflict is open and unchanged, logged with the reason `held`." Acceptance line 3 of #2075: "The divergence advisory is not re-raised for an open, unchanged pair." (Quoted issue text; this contract's own text says "held".)
- States are `held` and `settled` (`open_conflicts.py:69-70`).
- Not in S3: S2b2's hold and list actions; S4's settlement by record or reader and the crash-safe freeze.

## 1. Interface (named first)

| Caller | Call | Returns | Errors |
|---|---|---|---|
| proactive notebook path (S3) | `report.alert_hold_key` on the `HeldReport` that `hold_from_divergence` returned | `str \| None`: `divergence_key` when it is a non-empty str, `unchanged` is True, and `refused` and `past_limit` both equal 0; None otherwise | none |
| `ProactiveCognitiveLoop._emit_divergence_bridge_alert(conv_result, *, held_key=None)` (S3) | `check_divergence(conv_result)` when `held_key` is None; `check_divergence(conv_result, held_key=held_key)` otherwise | as before | as before |
| any caller | `BridgeAlertService.check_divergence(divergence_data, *, held_key: str \| None = None)` | `list[BridgeAlert]` | none new |
| S4 (later) | the same two names | S4's settlement moves an entry to settled; S1's `hold` then renews it (`open_conflicts.py:338-341`), the report is not unchanged, and the hold lifts for that scan | |

**What S3 needs from S1, S2a or S2b1 that they do not give: nothing.** S3 adds one property to S2a's `HeldReport` in S3's own pull request (section 6, Section 2). It is not an amendment of the frozen batch: no S2a behaviour, field or test changes (a property is not a dataclass field, so `dataclasses.fields(HeldReport)` and `HeldReport` equality are unchanged). It could be computed at the call site instead; it sits on the report so its conditions are stated once and tested on real reports.

**S1's contract text on S3 is stale** (it describes S3 matching on stored keys and entry fields: S1 contract lines 36-38 and blind spot 4 at line 1557). Section 6, Section 4 replaces it by two SEARCH/REPLACE blocks, a docs change in this slice's pull request.

## 2. Problem

- #1909 (BF-1017): the cross-department divergence advisory was raised again on notebook rewrites after the 300-second cooldown; one unchanged disagreement became 11 All Hands threads in five hours.
- BF-1017 (merged) keeps one standing record per key (`bridge_alerts.py:196-199`). Past AD-580 and the cooldown (`_should_emit`, `:210-229`), a key with a record raises again only for a reason (`_DivergenceStanding.raise_reason`, `:91-103`): `new` (no detection for the standing period, default 86,400 s, `config_models/emergence.py:124`), `similarity` (moved more than the band, default 0.15), `departments`, or `standing` (a day since the last raise). Each raise posts an update in the record's thread (`:928-930`).
- With S2a armed, the agents of the pair hold the conflict in working memory before the alert is checked (`proactive.py:3618-3623`), but the report is discarded (`:3621`, return value unused), so BF-1017's update reasons still fire for a pair the crew already hold unchanged. That is what acceptance line 3 asks to stop.
- **Measured replay (stated honestly):** on #1909's own 11 rows, BF-1017 already raises 3 (`test_bf1017_divergence_standing.py:27-40, 101-111`), each the first advisory of its key. S3 holds none of those three (T12 pins this). S3's effect is on BF-1017's re-raise reasons, not on #1909's replay.

## 3. Solution (the decision; conditions are stated in the two docstrings only)

- **Where.** One branch inside `check_divergence`, where BF-1017 computes the raise reason (`bridge_alerts.py:921-927`). `check_divergence` gains a keyword `held_key`. The call site passes the report's `alert_hold_key`. The conditions are stated once, in `check_divergence`'s docstring (the alert side) and `HeldReport.alert_hold_key`'s docstring (the report side); trackers and the PR text point there.
- **The hold.** When the detection passes AD-580 and the cooldown, `held_key` is a str equal to this detection's key, the key has a standing record, and BF-1017's rule gives a reason, the advisory is not raised: the record's `last_detected` is set as BF-1017 sets it for a detection its rule holds (`:925-927`), and one INFO line goes to `probos.bridge_alerts`: `AD-1427: divergence advisory <key[:200]> not raised, reason held: its conflict is held unchanged in working memory (BF-1017 reason <reason>)`. The line carries the key (agents and topic) and the rule's reason, and neither claim's value nor any path.
- **"Unchanged"** is S2a's `HeldReport.unchanged` (at least one side held, every outcome `HoldOutcome.UNCHANGED`, `divergence_conflicts.py:69-72`), tightened: `refused` and `past_limit` must both equal 0, because a refused side or a pair past the limit is not held at all. S2a's claim values are `"notebook entry of <callsign>"` (`:55`, `:82-83`), so a rewrite of either entry at the same path is unchanged (S2a blind spot 4, its contract line 1635): this is the input S3 is built on.
- **First advisory.** The branch sits inside `if record is not None` (`:921`), so a key without a standing record raises as BF-1017 decides. This covers a key's first advisory, a key whose first advisory's post failed (`record_divergence_post(alert, None)` deletes the record only when the raise replaced none, `:983-984`), and a key whose record AD-580's done-marking dropped (`:281`; T16 raises it as a new advisory after the clean period though the report is unchanged). Rejected: holding without a record (a failed post would not be posted again while the conflict is held).
- **An update that was not posted (R10).** When an update's post fails, `record_divergence_post` puts the record it replaced back (`:985-986`), so a record stands while the reader still has only the older advisory; the next scan can be unchanged against the scan that raised the update, and the hold would keep the update from ever being posted. So that branch marks the put-back record itself (`replaced.update_unposted = True`, Block 1e; the field is Block 1c) and `check_divergence` does not hold a raise judged against a marked record (Block 1b): the retry goes to BF-1017's rule, in the put-back record's thread. **The mark's lifecycle is its record's (R14).** A key's record ends in one of five ways, and each ends the mark with no step: a raise stores a new record (`:934`, the field's default is False, whether the raise is later posted or not); `resolve_alert` pops it (`:281`); the state write's lapse step deletes it (`:399`); a failed first raise's record is deleted (`:984`); a restart rebuilds records from the state file (`_load_state`, `:434`, default False). The sixth way a key gets a record, the put-back (`:986`), is the one that marks it; a failed retry puts the same marked record back. The only other holder of a record is an in-flight entry, which `record_divergence_post` pops (`:968`); a marked record it holds returns to the key only through the put-back. A post that fails after a later scan (still in flight at that scan) marks the record when it fails. Calls without `held_key` read no mark, and the field is neither compared, shown nor written (`_write_state` names the five fields, `:408-414`), so their alerts, records, log lines and state file are unchanged (T19; the focused command runs BF-1017's suites). Rejected: R10's set of keys in the service (its entries outlived their records: review round 2 measured 256 marks for 0 records; a discard at each of the three removal sites would close that, but every later removal site would have to remember it); a compared field (the put-back record would no longer equal what it replaced); deriving the state from `_last_detected` (AD-580 stamps it on suppressed and cooled-down detections too); the state file (a schema change for a five-minute window, below).
- **One side.** When one callsign names no agent (counted unmatched, `:150-153`), the sides that were held decide (T11).
- **Settled.** S2b1's tool settles through `HeldConflicts.settle` (`tools/belief_conflicts_tool.py:216`). The next scan's `hold` of that id renews it (`HoldOutcome.RENEWED`, `open_conflicts.py:338-341`), so `alert_hold_key` is None and the alert goes to BF-1017's rule; the scan after that is unchanged again and holds (T6). S3 calls nothing on the holder itself: it reads the report `hold_from_divergence` returned. The tool cannot change that report between the hold and the check, because no await runs between them: the typed event is emitted by the synchronous `runtime.emit_event` (`runtime.py:2060`, `:1972`), and `_emit_divergence_bridge_alert` calls `check_divergence` (`proactive.py:4165`) before its first await (`:4169`); the tool's `settle` call runs on the event loop (`belief_conflicts_tool.py:216`). Probe P1 checks the await claim on the AST (oracle: no await between the hold at `proactive.py:3625` and the await at `:3643`; the checks at `:4173`/`:4175` precede the first await at `:4179`).
- **Changed claims.** A hold whose claim values differ is `UPDATED` (`open_conflicts.py:328-333`); the report is not unchanged and the alert goes to BF-1017's rule (T7).
- **Flag off or holder absent.** `_divergence_conflicts` is None (`proactive.py:809`, set only by `set_divergence_conflicts`, `:841-843`; `build_divergence_conflicts` returns None unless armed, `divergence_conflicts.py:184-186`), `_alert_hold_key` stays None, and `_emit_divergence_bridge_alert` makes the base's one-argument call, which `test_ad576_llm_unavailability.py:527` pins with `assert_called_once_with(conv_result)`. A failed hold returns `HeldReport()` (`divergence_conflicts.py:174-178`), whose `alert_hold_key` is None.
- **Restart.** The cooldown map `_recent` is in memory only (`bridge_alerts.py:184`; absent from `bridge_alert_state.py`, section 16). Standing records survive through BF-1017 S4's state file (`communication.py:635`, `bridge_alert_state.py:107-113`). Held entries survive in `AgentWorkingMemory.to_dict` / `from_dict` (`agent_working_memory.py:1021-1022`, `:1112-1117`). After a warm boot with both restored, the first scan is unchanged and the hold applies as before the restart (T10). Without a restored memory the first scan adds the entries, the report is not unchanged, and BF-1017 decides; the next scan holds (T15). The retry mark (R10, R14) is not written to the state file (`_write_state` names the five persisted fields; `_load_state` builds records with the default False; T19): a restart between an update's failed post and its retry (one scan past the cooldown, 300 s by default) drops it, and while the conflict stays held unchanged the update is held; the reader keeps the record's last posted advisory in its thread, and changed claims or a settlement lift the hold. Accepted and recorded (blind spot 7), not persisted: no field is added to the state file.
- **No attach point is added.** The service is built during startup (`startup/communication.py:627-636`); the holder is attached by `finalize.py:4795-4798` (S2a, pinned by `test_ad1427_s2a_divergence_conflicts.py:539`). Both are read at call time (`proactive.py:3620`, `:4160`). Before the holder exists the call is the base call; when the service is absent `_emit_divergence_bridge_alert` returns at `:4160-4161` before any check.
- **Rejected (one line each).** A separate `bridge_alerts.hold_open_conflicts` function (the slicing comment's working name): it would recompute the key and read the service's standing records from outside the class. A hold age ceiling, like an acknowledgement timeout (section 17): a new config field; S4's settlement is the way out. Matching on stored entry keys: decision B. A new config field: none needed, so the config reference, profiles and facade checks do not change.

## 4. Operation order and commits

One milestone, one commit (after the batch merges into main and main is merged into the branch):
1. Section 1 (`bridge_alerts.py`), Section 2 (`divergence_conflicts.py`), Section 3 (`proactive.py`).
2. Section 5, the test file. Run it; then the focused command (section 7).
3. Section 4 (S1's contract text), Section 6 (trackers; substitute the date), then `scripts/gen_ad_ledger.py` and `--check` (the orchestrator).
4. Preflight (the orchestrator), `git diff --check`, the Diff Reviewer, commit.

## 5. Application: may and may not

- **May:** apply section 6's blocks exactly; run the focused command, the preflight, `gen_ad_ledger.py` (then `--check`), `git diff --check`, and the mutation reruns of section 7 if a file differs from the campaign of record.
- **May not:** touch `config/system.yaml`, `ui/`, `%LOCALAPPDATA%\ProbOS\data`; arm any flag; change S1, S2a or S2b1 code beyond Section 2's property; edit any existing test.
- **Hard stops:** an existing test in the focused command goes red; a SEARCH block does not match exactly once; the public-text scan rejects added text.

## 6. Implementation

### Section 1: the alert check (`src/probos/bridge_alerts.py`, 5 blocks; R14 revised 1a, 1b and 1e and replaced 1c and 1d)

**Re-apply the whole section on the base file** (R14): R10's Blocks 1c (the `_divergence_retry` set in `__init__`) and 1d (its discard after a raise) are gone; the base lines they anchored on (`bridge_alerts.py:200-202`, `:934-935`) stay as in the base. Each SEARCH below matches the base exactly once.

**Block 1a.** SEARCH (`bridge_alerts.py:893-895`):

```python
    def check_divergence(self, divergence_data: dict) -> list[BridgeAlert]:
        """AD-554: Evaluate cross-agent divergence and emit bridge alerts."""
        alerts: list[BridgeAlert] = []
```

REPLACE:

```python
    def check_divergence(self, divergence_data: dict, *, held_key: str | None = None) -> list[BridgeAlert]:
        """AD-554: Evaluate cross-agent divergence and emit bridge alerts.

        AD-1427 S3 (#2075): ``held_key`` is the ``HeldReport.alert_hold_key`` of this scan's working-memory holds
        (``cognitive/divergence_conflicts.py``), or None. The advisory is not raised when all of these hold: the
        detection passes AD-580 and the cooldown, ``held_key`` is a str equal to this detection's key, the key has a
        standing record, BF-1017's rule gives a reason to raise, and the record is not marked ``update_unposted``
        (``record_divergence_post`` put it back after an update's failed post: the retry is raised as BF-1017
        decides; the mark is not persisted, so a restart drops it). Then the record's ``last_detected`` is set as
        for a detection the rule holds, and one INFO line with the reason ``held`` gives the key and the rule's
        reason. In every other case the result is what the call gives with ``held_key`` None.
        """
        alerts: list[BridgeAlert] = []
```

**Block 1b.** SEARCH (`bridge_alerts.py:922-927`):

```python
            reason = record.raise_reason(
                now, similarity, depts, self._divergence_band, self._divergence_standing_period
            )
            if reason is None:
                record.last_detected = now
                return alerts
```

REPLACE:

```python
            reason = record.raise_reason(
                now, similarity, depts, self._divergence_band, self._divergence_standing_period
            )
            if (
                reason is not None and isinstance(held_key, str) and held_key == key
                and not record.update_unposted
            ):
                # AD-1427 S3 (#2075): this scan's holds were all unchanged (the docstring's conditions)
                record.last_detected = now
                logger.info(
                    "AD-1427: divergence advisory %s not raised, reason held: its conflict is held unchanged in "
                    "working memory (BF-1017 reason %s)", key[:200], reason,
                )
                return alerts
            if reason is None:
                record.last_detected = now
                return alerts
```

**Block 1c (R14).** SEARCH (`bridge_alerts.py:82-89`, the end of `_DivergenceStanding`'s docstring and its fields; unique: `BridgeAlert`'s `thread_id` line at `:138` follows other lines):

```python
    ``record_divergence_post`` sets it to a string that ``post_bridge_alert`` returned (None for the empty string).
    """

    departments: tuple[str, ...]
    similarity: float
    raised_at: float
    last_detected: float
    thread_id: str | None = None
```

REPLACE:

```python
    ``record_divergence_post`` sets it to a string that ``post_bridge_alert`` returned (None for the empty string).
    ``update_unposted`` (AD-1427 S3, #2075) is True on a record ``record_divergence_post`` put back after the failed
    post of the update that replaced it; ``check_divergence`` does not hold a raise judged against such a record.
    The mark ends with its record; it is not compared or shown, and ``bridge_alert_state`` does not write it.
    """

    departments: tuple[str, ...]
    similarity: float
    raised_at: float
    last_detected: float
    thread_id: str | None = None
    update_unposted: bool = field(default=False, compare=False, repr=False)
```

(`field` is imported already: `BridgeAlert.timestamp` uses it at `:134`.)

**Block 1d (R14).** SEARCH (`bridge_alerts.py:958-960`, `record_divergence_post`'s docstring):

```python
        replaced record is this raise's record takes this raise's replaced record instead; then, if this raise's
        record is still the key's record, the record it replaced is put back unchanged, or the key's record is
        deleted when there was none. ``check_divergence`` judges a later detection against the key's record only
```

REPLACE:

```python
        replaced record is this raise's record takes this raise's replaced record instead; then, if this raise's
        record is still the key's record, the record it replaced is put back unchanged (AD-1427 S3: but marked
        ``update_unposted``), or the key's record is
        deleted when there was none. ``check_divergence`` judges a later detection against the key's record only
```

**Block 1e (R10, revised R14).** SEARCH (`bridge_alerts.py:983-986`):

```python
        if replaced is None:
            del self._divergence_standing[alert.dedup_key]
        else:
            self._divergence_standing[alert.dedup_key] = replaced
```

REPLACE:

```python
        if replaced is None:
            del self._divergence_standing[alert.dedup_key]
        else:
            self._divergence_standing[alert.dedup_key] = replaced
            replaced.update_unposted = True  # AD-1427 S3: check_divergence does not hold its retry
```

### Section 2: the report's key (`src/probos/cognitive/divergence_conflicts.py`, 1 block)

SEARCH (`divergence_conflicts.py:69-72`):

```python
    @property
    def unchanged(self) -> bool:
        """True when at least one side was held and every side's outcome is ``HoldOutcome.UNCHANGED``."""
        return bool(self.outcomes) and all(outcome is HoldOutcome.UNCHANGED for _, outcome in self.outcomes)
```

REPLACE:

```python
    @property
    def unchanged(self) -> bool:
        """True when at least one side was held and every side's outcome is ``HoldOutcome.UNCHANGED``."""
        return bool(self.outcomes) and all(outcome is HoldOutcome.UNCHANGED for _, outcome in self.outcomes)

    @property
    def alert_hold_key(self) -> str | None:
        """AD-1427 S3 (#2075): the key under which ``BridgeAlertService.check_divergence`` may hold this scan's alert.

        ``divergence_key`` when it is a non-empty str, ``unchanged`` is True, and ``refused`` and ``past_limit`` both
        equal 0; None otherwise. Skipped items and unmatched sides do not count against it: the sides that were held
        decide. ``check_divergence``'s docstring gives what the alert check does with it.
        """
        if not isinstance(self.divergence_key, str) or not self.divergence_key:
            return None
        if self.refused != 0 or self.past_limit != 0 or not self.unchanged:
            return None
        return self.divergence_key
```

### Section 3: the notebook path (`src/probos/proactive.py`, 4 blocks)

**Block 3a.** SEARCH (`proactive.py:3618-3623`):

```python
                            # AD-1427 S2a (#2075): hold the conflict in both agents' working memory before the alert
                            # below is checked. It catches Exception; None (the flag off) leaves this branch as before.
                            if self._divergence_conflicts is not None:
                                self._divergence_conflicts.hold_from_divergence(
                                    conv_result, anchor_path=_notebook_path, anchor_holder=callsign,
                                )
```

REPLACE:

```python
                            # AD-1427 S2a (#2075): hold the conflict in both agents' working memory before the alert
                            # below is checked. It catches Exception; None (the flag off) leaves this branch as before.
                            # AD-1427 S3: the report's alert_hold_key goes to the alert check below. No await runs
                            # between the two: the typed event is emitted synchronously, and the alert method checks
                            # before its first await.
                            _alert_hold_key: str | None = None
                            if self._divergence_conflicts is not None:
                                _alert_hold_key = self._divergence_conflicts.hold_from_divergence(
                                    conv_result, anchor_path=_notebook_path, anchor_holder=callsign,
                                ).alert_hold_key
```

**Block 3b.** SEARCH (`proactive.py:3638-3639`; the call is unique in `src`, section 15):

```python
                            # 2. Bridge Alert
                            await self._emit_divergence_bridge_alert(conv_result)
```

REPLACE:

```python
                            # 2. Bridge Alert
                            await self._emit_divergence_bridge_alert(conv_result, held_key=_alert_hold_key)
```

**Block 3c.** SEARCH (`proactive.py:4150-4151`):

```python
    async def _emit_divergence_bridge_alert(self, conv_result: dict) -> None:
        """AD-554: Create and deliver a divergence BridgeAlert.
```

REPLACE:

```python
    async def _emit_divergence_bridge_alert(self, conv_result: dict, *, held_key: str | None = None) -> None:
        """AD-554: Create and deliver a divergence BridgeAlert.

        AD-1427 S3 (#2075): a ``held_key`` that is not None goes to ``check_divergence``; with None the call passes
        ``conv_result`` alone, as the base does.
```

(The base's blank line and BF-1017 S3 paragraph follow unchanged.)

**Block 3d.** SEARCH (`proactive.py:4165-4167`):

```python
        alerts = rt.bridge_alerts.check_divergence(conv_result)
        for alert in alerts:
            thread_id: str | None = None
```

REPLACE:

```python
        if held_key is None:
            alerts = rt.bridge_alerts.check_divergence(conv_result)
        else:
            alerts = rt.bridge_alerts.check_divergence(conv_result, held_key=held_key)
        for alert in alerts:
            thread_id: str | None = None
```

### Section 4: S1's contract text on S3 (`prompts/ad-1427-s1-held-conflicts-working-memory.md`, 2 blocks)

**Block 4a.** SEARCH (S1 contract lines 36-38):

```markdown
| S2 settlement log, S3 hold | `wm.held_conflicts.get(conflict_id)`, `wm.held_conflicts.held()` | `OpenConflict \| None`; `list[OpenConflict]` (held, oldest first) | none |
| S3 hold (compute without storing) | `conflict_id(agent_id, topic, own_source_ids, other_source_ids)` | 12 hex digits | `ValueError` |
| S3 "unchanged" check | `entry.divergence_key`, `entry.own.value`, `entry.other.value`, `entry.state` | fields of `OpenConflict` | none |
```

REPLACE:

```markdown
| S2 settlement log | `wm.held_conflicts.get(conflict_id)`, `wm.held_conflicts.held()` | `OpenConflict \| None`; `list[OpenConflict]` (held, oldest first) | none |
| A caller that needs an id without storing | `conflict_id(agent_id, topic, own_source_ids, other_source_ids)` | 12 hex digits | `ValueError` |
| S3 alert hold (replaced by S3's contract, `prompts/ad-1427-s3-alert-hold-for-held-conflicts.md`) | none of S1's names: S3 reads S2a's per-scan report, `HeldReport.alert_hold_key` (from `divergence_key`, `unchanged`, `refused` and `past_limit`), which S2a builds from `hold`'s outcomes; S3 reads no entry field (S2a decision B) | | |
```

**Block 4b.** SEARCH (S1 contract line 1557):

```markdown
  4. Two agents' entries about one divergence have different ids, because the agent is in the hash. S3 matches them by `divergence_key`, not id.
```

REPLACE:

```markdown
  4. Two agents' entries about one divergence have different ids, because the agent is in the hash. S3 matches an alert by neither the id nor the stored `divergence_key`: it reads the report of the scan that raised the alert (S2a decision B; S3's contract).
```

### Section 5: the tests (`tests/test_ad1427_s3_alert_hold.py`, new file, full text)

```python
"""AD-1427 S3 (#2075): the divergence advisory is held while its conflict is held unchanged in working memory.

``check_divergence`` holds a raise that BF-1017's rule would make for a key with a standing record when the same
scan's working-memory report gives that key as ``alert_hold_key``. A key without a standing record is checked as
BF-1017 decides, and so is the retry of an update that was not posted. With the flag off the notebook path makes
the base's one-argument call. Real objects throughout: ``BridgeAlertService``,
``DivergenceConflicts`` over an ``AgentRegistry``, ``AgentWorkingMemory``, and the AD-554 scan of ``RecordsStore``.
"""

from __future__ import annotations

import dataclasses
import logging
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos.bridge_alerts import BridgeAlertService, divergence_dedup_key
from probos.cognitive.agent_working_memory import AgentWorkingMemory
from probos.cognitive.divergence_conflicts import DivergenceConflicts, HeldReport, build_divergence_conflicts
from probos.cognitive.open_conflicts import MAX_DIVERGENCE_KEY_CHARS, HoldOutcome
from probos.knowledge.records_store import RecordsStore
from probos.substrate.registry import AgentRegistry
from tests.test_ad1427_s2a_divergence_conflicts import (
    _ANCHOR,
    _KEY,
    _NOTE,
    _PEER,
    _author,
    _config,
    _crew,
    _registry,
    _seam_runtime,
    _seed_peer,
)
from tests.test_bf1017_alert_persistence import WALL_START, _restart
from tests.test_bf1017_alert_persistence import _service as _state_service
from tests.test_bf1017_divergence_standing import RAISED_1909, ROWS_1909, _Clock, _detection

_LOGGER = "probos.bridge_alerts"
_HELD = "reason held"
_FROM_REPORT = object()  # step(): take the held key from the scan's report
_AD580_MAPS = {"_last_detected", "_recent", "_resolved"}  # AD-580's detection and done-marking maps keep the key


def _scan(similarity: float = 0.13, *, callsign: str = "Reyes", agents: tuple[str, ...] = ("Bones", "Reyes")) -> dict[str, Any]:
    return {
        "divergence_detected": True, "divergence_topic": "warp-core", "divergence_agents": list(agents),
        "divergence_departments": ["engineering", "medical"], "divergence_similarity": similarity,
        "divergence_matches": [{"path": _PEER, "callsign": callsign, "similarity": similarity}],
    }


class _Ship:
    """A real alert service on a test clock, a real holder, and crew members with real working memories."""

    def __init__(self, crew: list[Any], holder: DivergenceConflicts, *, standing: float = 86_400.0) -> None:
        self.clock = _Clock()
        self.service = BridgeAlertService(cooldown_seconds=1.0, clock=self.clock, divergence_standing_period=standing)
        self.crew = crew
        self.holder = holder

    @classmethod
    async def build(cls, *callsigns: str, **kwargs: Any) -> _Ship:
        crew = [_crew(f"{name.lower()}-id", name) for name in callsigns]
        return cls(crew, DivergenceConflicts(registry=await _registry(*crew)), **kwargs)

    def hold(self, scan: dict[str, Any]) -> HeldReport:
        return self.holder.hold_from_divergence(scan, anchor_path=_ANCHOR, anchor_holder="Bones")

    def step(self, scan: dict[str, Any], *, held_key: Any = _FROM_REPORT, thread: str | None = "thread-1") -> tuple[HeldReport, list[Any]]:
        """10 s later: hold, check with the report's key (or ``held_key``), report each raise's post as ``thread``."""
        self.clock.advance(10.0)
        report = self.hold(scan)
        key = report.alert_hold_key if held_key is _FROM_REPORT else held_key
        alerts = self.service.check_divergence(scan, held_key=key)
        for alert in alerts:
            self.service.record_divergence_post(alert, thread)
        return report, alerts


def _held_lines(caplog: Any) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == _LOGGER and _HELD in r.getMessage()]


# --- the alert check with real reports --------------------------------------------------------------------------


async def test_a_re_raise_is_held_while_the_scan_holds_unchanged_and_the_line_names_only_the_key_and_the_reason(
    caplog: Any,
) -> None:
    ship, control = await _Ship.build("Bones", "Reyes"), await _Ship.build("Bones", "Reyes")
    first, [raised] = ship.step(_scan(0.13))
    control.step(_scan(0.13), held_key=None)
    assert first.alert_hold_key is None and raised.dedup_key == _KEY  # added: the first advisory is raised
    with caplog.at_level(logging.INFO, logger=_LOGGER):
        quiet, none = ship.step(_scan(0.14))  # BF-1017's rule holds this one itself: no S3 line
        assert quiet.alert_hold_key == _KEY and none == [] and _held_lines(caplog) == []
        second, alerts = ship.step(_scan(0.40))
    assert second.alert_hold_key == _KEY and alerts == []
    [line] = _held_lines(caplog)
    assert _KEY in line and "BF-1017 reason similarity" in line
    assert "notebook entry of" not in line and _ANCHOR not in line and _PEER not in line
    control.step(_scan(0.14), held_key=None)
    _, [update] = control.step(_scan(0.40), held_key=None)  # without the key BF-1017 raises the update
    assert "[update: similarity was 0.13" in update.detail and update.thread_id == "thread-1"


async def test_the_first_advisory_of_a_key_is_raised_and_a_failed_post_is_raised_again_though_the_report_is_unchanged() -> None:
    ship = await _Ship.build("Bones", "Reyes")
    assert ship.hold(_scan(0.13)).alert_hold_key is None  # added before any check of the key
    report, [first] = ship.step(_scan(0.13), thread=None)  # unchanged, but no standing record: raised; its post fails
    assert report.alert_hold_key == _KEY and "[update" not in first.detail
    again, [retry] = ship.step(_scan(0.13))
    assert again.alert_hold_key == _KEY and "[update" not in retry.detail and retry.thread_id is None


@pytest.mark.parametrize(
    "held_key",
    [None, "", 7, _KEY.upper(), _KEY + " ", "divergence:Bones:Ezri:Reyes:warp-core"],
    ids=["none", "empty", "not-a-str", "other-case", "trailing-space", "another-scan"],
)
async def test_a_held_key_that_is_not_this_detections_key_holds_nothing(held_key: Any) -> None:
    ship = await _Ship.build("Bones", "Reyes")
    ship.step(_scan(0.13))
    report, [update] = ship.step(_scan(0.40), held_key=held_key)
    assert report.alert_hold_key == _KEY  # the scan's own report would have held it
    assert "[update: similarity was 0.13" in update.detail


_U = ("bones-id", HoldOutcome.UNCHANGED)


@pytest.mark.parametrize(
    "report, expected",
    [
        (HeldReport(_KEY, (_U, ("reyes-id", HoldOutcome.UNCHANGED))), _KEY),
        (HeldReport(_KEY, (_U,), unmatched=1), _KEY),
        (HeldReport(_KEY, (_U,), skipped=3), _KEY),
        (HeldReport(_KEY, (_U,) * 256), _KEY),  # 4x the 64 sides MAX_PAIRS allows one scan
        (HeldReport(_KEY, (_U, ("reyes-id", HoldOutcome.ADDED))), None),
        (HeldReport(_KEY, (("bones-id", HoldOutcome.RENEWED),)), None),
        (HeldReport(_KEY, (("bones-id", HoldOutcome.UPDATED),)), None),
        (HeldReport(_KEY, (("bones-id", HoldOutcome.FULL),)), None),
        (HeldReport(_KEY, (_U,), refused=1), None),
        (HeldReport(_KEY, (_U,), refused=-1), None),
        (HeldReport(_KEY, (_U,), refused=10**18), None),
        (HeldReport(_KEY, (_U,), refused="0"), None),  # type: ignore[arg-type]
        (HeldReport(_KEY, (_U,), past_limit=1), None),
        (HeldReport(_KEY, ()), None),
        (HeldReport(), None),
        (HeldReport("", (_U,)), None),
        (HeldReport(None, (_U,)), None),  # type: ignore[arg-type]
        (HeldReport(_KEY, (("bones-id", "unchanged"),)), None),  # type: ignore[arg-type]
    ],
    ids=[
        "both-unchanged", "one-unmatched", "skipped", "256-sides", "one-added", "renewed", "updated", "full",
        "refused", "refused-negative", "refused-huge", "refused-str", "past-limit", "no-sides", "empty-report",
        "empty-key", "none-key", "outcome-str",
    ],
)
def test_alert_hold_key_is_the_key_only_when_every_held_side_is_unchanged_and_nothing_was_refused_or_cut(
    report: HeldReport, expected: str | None,
) -> None:
    assert report.alert_hold_key == expected


async def test_a_key_over_512_characters_is_held_from_the_report_though_no_entry_stores_it() -> None:
    agents = ("Bones", "Reyes", *(f"Crew{n:03d}" for n in range(120)))
    ship = await _Ship.build("Bones", "Reyes")
    first, [raised] = ship.step(_scan(0.13, agents=agents))
    assert len(raised.dedup_key) > MAX_DIVERGENCE_KEY_CHARS and first.divergence_key == raised.dedup_key
    second, held = ship.step(_scan(0.40, agents=agents))
    assert second.alert_hold_key == raised.dedup_key and held == []
    assert [e.divergence_key for m in ship.crew for e in m.working_memory.held_conflicts.held()] == [None, None]


async def test_a_settled_entry_lifts_the_hold_for_one_scan_and_the_next_unchanged_scan_holds_again() -> None:
    ship = await _Ship.build("Bones", "Reyes")
    ship.step(_scan(0.13))
    theirs = ship.crew[1].working_memory.held_conflicts
    [entry] = theirs.held()
    assert theirs.settle(entry.conflict_id, kept="own") is not None  # the call the crew tool makes
    renewed, [update] = ship.step(_scan(0.40))
    assert ("reyes-id", HoldOutcome.RENEWED) in renewed.outcomes and renewed.alert_hold_key is None
    assert "[update: similarity was 0.13" in update.detail
    again, held = ship.step(_scan(0.70))
    assert again.alert_hold_key == _KEY and held == []


async def test_changed_claims_lift_the_hold() -> None:
    ship = await _Ship.build("Bones", "Reyes")
    ship.step(_scan(0.13))
    changed, [update] = ship.step(_scan(0.40, callsign="REYES"))  # the same pair; the claim values name "REYES"
    assert [outcome for _, outcome in changed.outcomes] == [HoldOutcome.UPDATED, HoldOutcome.UPDATED]
    assert changed.alert_hold_key is None and "[update: similarity was 0.13" in update.detail


async def test_a_held_detection_counts_as_a_detection_for_the_standing_rule() -> None:
    ship = await _Ship.build("Bones", "Reyes")
    ship.step(_scan(0.13))
    ship.clock.advance(50_000.0)
    _, held = ship.step(_scan(0.40))
    assert held == []
    ship.clock.advance(40_000.0)  # 90,020 s after the raise, 40,010 s after the held detection
    _, [update] = ship.step(_scan(0.13), held_key=None)
    assert update.detail.endswith(" [update: still standing]") and update.thread_id == "thread-1"


async def test_after_a_restart_the_restored_entries_and_the_stored_record_hold_the_alert(tmp_path: Path) -> None:
    path = tmp_path / "bridge_alert_state.json"
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    bones, reyes = _crew("bones-id", "Bones"), _crew("reyes-id", "Reyes")
    holder = DivergenceConflicts(registry=await _registry(bones, reyes))
    first = _state_service(path, mono, wall)
    report = holder.hold_from_divergence(_scan(0.13), anchor_path=_ANCHOR, anchor_holder="Bones")
    [alert] = first.check_divergence(_scan(0.13), held_key=report.alert_hold_key)
    first.record_divergence_post(alert, "thread-1")  # BF-1017 S4 writes the state file
    restored = [
        _crew(m.id, m.callsign, memory=AgentWorkingMemory.from_dict(m.working_memory.to_dict())) for m in (bones, reyes)
    ]
    after = DivergenceConflicts(registry=await _registry(*restored))
    second, _ = _restart(path, wall, 600.0)
    again = after.hold_from_divergence(_scan(0.40), anchor_path=_ANCHOR, anchor_holder="Bones")
    assert again.outcomes == (("bones-id", HoldOutcome.UNCHANGED), ("reyes-id", HoldOutcome.UNCHANGED))
    assert second.check_divergence(_scan(0.40), held_key=again.alert_hold_key) == []
    twin, _ = _restart(path, wall, 0.0)
    [update] = twin.check_divergence(_scan(0.40))  # without the key the stored record raises the update
    assert "[update: similarity was 0.13" in update.detail and update.thread_id == "thread-1"


async def test_one_side_held_is_enough_when_the_other_callsign_names_no_agent() -> None:
    ship = await _Ship.build("Bones")
    first, [_] = ship.step(_scan(0.13))
    assert first.unmatched == 1 and first.alert_hold_key is None
    second, held = ship.step(_scan(0.40))
    assert second.outcomes == (("bones-id", HoldOutcome.UNCHANGED),) and second.unmatched == 1
    assert second.alert_hold_key == _KEY and held == []


async def test_after_a_restart_without_restored_entries_the_first_scan_goes_to_bf1017_and_the_next_holds(tmp_path: Path) -> None:
    path = tmp_path / "bridge_alert_state.json"
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    holder = DivergenceConflicts(registry=await _registry(_crew("bones-id", "Bones"), _crew("reyes-id", "Reyes")))
    first = _state_service(path, mono, wall)
    report = holder.hold_from_divergence(_scan(0.13), anchor_path=_ANCHOR, anchor_holder="Bones")
    [alert] = first.check_divergence(_scan(0.13), held_key=report.alert_hold_key)
    first.record_divergence_post(alert, "thread-1")
    fresh = DivergenceConflicts(registry=await _registry(_crew("bones-id", "Bones"), _crew("reyes-id", "Reyes")))
    second, mono_after = _restart(path, wall, 600.0)  # the stored record is back; the working memories are new
    added = fresh.hold_from_divergence(_scan(0.40), anchor_path=_ANCHOR, anchor_holder="Bones")
    assert [outcome for _, outcome in added.outcomes] == [HoldOutcome.ADDED, HoldOutcome.ADDED]
    assert added.alert_hold_key is None
    [update] = second.check_divergence(_scan(0.40), held_key=added.alert_hold_key)
    assert "[update: similarity was 0.13" in update.detail and update.thread_id == "thread-1"
    second.record_divergence_post(update, "thread-1")
    mono_after.advance(10.0)
    again = fresh.hold_from_divergence(_scan(0.70), anchor_path=_ANCHOR, anchor_holder="Bones")
    assert again.alert_hold_key == _KEY
    assert second.check_divergence(_scan(0.70), held_key=again.alert_hold_key) == []


async def test_a_key_marked_done_raises_a_new_advisory_after_its_clean_period_though_the_report_is_unchanged() -> None:
    ship = await _Ship.build("Bones", "Reyes")
    ship.step(_scan(0.13))
    ship.service.resolve_alert(_KEY)  # BF-1017: marking done drops the standing record
    ship.clock.advance(3_600.0)  # the default clean period, with no detection
    report, [fresh] = ship.step(_scan(0.40))
    assert report.alert_hold_key == _KEY and "[update" not in fresh.detail and fresh.thread_id is None


async def test_an_update_whose_post_failed_is_raised_again_until_one_is_posted_though_the_report_is_unchanged() -> None:
    ship = await _Ship.build("Bones", "Reyes")
    ship.step(_scan(0.13))
    changed, [update] = ship.step(_scan(0.40, callsign="REYES"), thread=None)  # changed claims; its post fails
    assert changed.alert_hold_key is None and update.thread_id == "thread-1"
    again, [retry] = ship.step(_scan(0.40, callsign="REYES"), thread=None)  # unchanged; the retry's post fails too
    assert again.alert_hold_key == _KEY and "[update: similarity was 0.13" in retry.detail
    assert retry.thread_id == "thread-1"  # the thread of the record that was put back
    third, [posted] = ship.step(_scan(0.40, callsign="REYES"))  # still not posted: raised again, and posted
    assert third.alert_hold_key == _KEY and "[update: similarity was 0.13" in posted.detail
    assert posted.thread_id == "thread-1"
    fourth, held = ship.step(_scan(0.70, callsign="REYES"))  # the update was posted: the hold applies again
    assert fourth.alert_hold_key == _KEY and held == []


async def test_an_update_whose_post_fails_after_the_next_scan_is_raised_again_at_the_scan_after() -> None:
    ship = await _Ship.build("Bones", "Reyes")
    ship.step(_scan(0.13))
    ship.clock.advance(10.0)
    changed = ship.hold(_scan(0.40, callsign="REYES"))
    [update] = ship.service.check_divergence(_scan(0.40, callsign="REYES"), held_key=changed.alert_hold_key)
    during, none = ship.step(_scan(0.40, callsign="REYES"))  # while its post is awaited: BF-1017 holds this one
    assert changed.alert_hold_key is None and during.alert_hold_key == _KEY and none == []
    ship.service.record_divergence_post(update, None)  # the awaited post fails: the first record is put back
    after, [retry] = ship.step(_scan(0.40, callsign="REYES"))
    assert after.alert_hold_key == _KEY and "[update: similarity was 0.13" in retry.detail
    assert retry.thread_id == "thread-1"


@pytest.mark.parametrize("end", ["marked-done", "lapsed", "first-post-failed", "replaced"])
async def test_the_retry_mark_ends_with_its_record_and_is_not_compared_shown_or_persisted(end: str, tmp_path: Path) -> None:
    path = tmp_path / "bridge_alert_state.json"
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    service = _state_service(path, mono, wall)
    [first] = service.check_divergence(_scan(0.13))
    service.record_divergence_post(first, "thread-1")
    before = dataclasses.replace(service._divergence_standing[_KEY])
    mono.advance(10.0)
    [update] = service.check_divergence(_scan(0.40))
    service.record_divergence_post(update, None)  # the update's post fails: the first record is put back, marked
    put_back = service._divergence_standing[_KEY]
    assert put_back == before and repr(put_back) == repr(before)  # the mark is not compared or shown
    service.save_state()
    assert "unposted" not in path.read_text(encoding="utf-8")  # nor written to the state file
    twin, _ = _restart(path, wall, 0.0)
    if end == "marked-done":
        service.resolve_alert(_KEY)
    elif end == "lapsed":
        mono.advance(86_400.0)
        service.save_state()  # the state write's lapse step drops the record
    elif end == "first-post-failed":
        service.resolve_alert(_KEY)
        mono.advance(3_610.0)  # past the clean period
        [fresh] = service.check_divergence(_scan(0.40))
        service.record_divergence_post(fresh, None)  # a first raise's failed post deletes its record
    else:
        mono.advance(10.0)
        [retry] = service.check_divergence(_scan(0.40))
        service.record_divergence_post(retry, "thread-1")  # a posted raise replaces the record
    assert service._divergence_in_flight == {}
    left = {name for name, value in vars(service).items() if isinstance(value, (dict, set, list)) and _KEY in value}
    assert left - _AD580_MAPS == ({"_divergence_standing"} if end == "replaced" else set())
    assert put_back.update_unposted and not twin._divergence_standing[_KEY].update_unposted  # a restart drops it
    if end == "replaced":
        assert not service._divergence_standing[_KEY].update_unposted


def test_with_every_scan_held_the_1909_rows_raise_what_bf1017_raises() -> None:
    clock = _Clock()
    svc = BridgeAlertService(cooldown_seconds=300.0, clock=clock)
    start = clock()
    raised: list[tuple[int, str]] = []
    for index, (offset, agents, similarity) in enumerate(ROWS_1909):
        clock.advance(start + offset - clock())
        detection = _detection(agents, similarity)
        for alert in svc.check_divergence(detection, held_key=divergence_dedup_key(detection)):
            raised.append((index, alert.dedup_key))
    assert raised == RAISED_1909  # each of the three is its key's first advisory


# --- the real notebook path ---------------------------------------------------------------------------------------


class _CountingRegistry(AgentRegistry):
    def __init__(self) -> None:
        super().__init__()
        self.reads = 0

    def all(self) -> list[Any]:
        self.reads += 1
        return super().all()


class _SpyService(BridgeAlertService):
    """The real service; it keeps the arguments of each ``check_divergence`` call."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.calls: list[tuple[dict[str, Any], dict[str, Any]]] = []

    def check_divergence(self, divergence_data: dict, **kwargs: Any) -> list[Any]:
        self.calls.append((divergence_data, dict(kwargs)))
        return super().check_divergence(divergence_data, **kwargs)


async def _notebook_runs(root: Path, *, armed: bool) -> tuple[_SpyService, Any, _CountingRegistry]:
    """Two notebook writes by Bones over Reyes' seeded entry, each by a new loop, 700 s apart (standing period 600 s)."""
    from probos.proactive import ProactiveCognitiveLoop

    cfg = MagicMock()
    cfg.repo_path = str(root / "records")
    cfg.auto_commit = False
    (root / "records" / "notebooks").mkdir(parents=True, exist_ok=True)
    records = RecordsStore(cfg)
    _seed_peer(root / "records")
    clock = _Clock()
    service = _SpyService(cooldown_seconds=1.0, clock=clock, divergence_standing_period=600.0)
    rt = _seam_runtime(records, service)  # type: ignore[arg-type]
    rt.ward_room_router.post_bridge_alert = AsyncMock(return_value="thread-1")
    registry = _CountingRegistry()
    for member in (_crew("bones-id", "Bones"), _crew("reyes-id", "Reyes")):
        await registry.register(member)
    holder = build_divergence_conflicts(_config(armed).belief_revision, registry=registry)
    for _ in range(2):
        clock.advance(700.0)  # past the standing period: BF-1017 alone raises the second scan as a new advisory
        loop = ProactiveCognitiveLoop(interval=60)
        loop.set_runtime(rt)
        loop.set_divergence_conflicts(holder)
        await loop._extract_and_execute_actions(_author(), _NOTE)
    return service, rt, registry


def _posted(rt: Any) -> list[Any]:
    return [call.args[0] for call in rt.ward_room_router.post_bridge_alert.await_args_list]


async def test_armed_the_real_notebook_path_posts_the_advisory_once_and_holds_the_repeat(
    tmp_path: Path, caplog: Any,
) -> None:
    with caplog.at_level(logging.INFO, logger=_LOGGER):
        service, rt, registry = await _notebook_runs(tmp_path / "armed", armed=True)
    _, off_rt, _ = await _notebook_runs(tmp_path / "off", armed=False)
    posted, off_posted = _posted(rt), _posted(off_rt)
    assert [alert.dedup_key for alert in posted] == [_KEY] and len(off_posted) == 2
    assert (posted[0].title, posted[0].detail) == (off_posted[0].title, off_posted[0].detail)
    assert [kwargs for _, kwargs in service.calls] == [{}, {"held_key": _KEY}]
    assert registry.reads == 2  # S2a's one registry read per scan; this slice adds none
    [line] = _held_lines(caplog)
    assert "BF-1017 reason new" in line


async def test_off_each_check_is_the_base_call_and_posts_what_a_direct_check_gives(tmp_path: Path) -> None:
    service, rt, registry = await _notebook_runs(tmp_path, armed=False)
    assert [kwargs for _, kwargs in service.calls] == [{}, {}]
    assert registry.reads == 0  # no holder is built while the flag is off
    clock = _Clock()
    twin = BridgeAlertService(cooldown_seconds=1.0, clock=clock, divergence_standing_period=600.0)
    expected = []
    for scan, _ in service.calls:
        clock.advance(700.0)
        for alert in twin.check_divergence(scan):
            twin.record_divergence_post(alert, "thread-1")
            expected.append((alert.title, alert.detail, alert.dedup_key, alert.thread_id))
    assert [(a.title, a.detail, a.dedup_key, a.thread_id) for a in _posted(rt)] == expected
    assert len(expected) == 2
```

Count: 18 functions; cases 1 + 1 + 6 + 18 + 1 + 1 + 1 + 1 + 1 + 1 + 1 + 1 + 1 + 1 + 4 + 1 + 1 + 1 = 43; 438 lines (oracle: 43 collected and passed, R14). Labels in file order: T1 re-raise held, T2 first advisory and failed first post, T3 held keys that do not match, T4 `alert_hold_key` table, T5 key over 512, T6 settled, T7 changed claims, T8 standing rule, T10 restart with restored memory, T11 one side, T15 restart without restored memory, T16 key marked done, T17 failed update retried until posted, T18 update whose post fails after a later scan, T19 the retry mark ends with its record (R15), T12 #1909 replay, T13 armed seam, T14 off seam. T9 is unused (the draft's numbering skipped it).

### Section 6: trackers (P-T1, P-T2)

Anchored exactly as S1, S2a and S2b1's entries are (each SEARCH is the heading and its blank line; each REPLACE keeps it), so S3's entry lands above S2b1's.

**P-T1** (`PROGRESS.md`, after line 1 and its blank line). SEARCH:

```markdown
# ProbOS Progress

```

REPLACE (substitute `YYYY-MM-DD`):

```markdown
# ProbOS Progress

**AD-1427 S3 (YYYY-MM-DD), #2075 -- the cross-department divergence advisory is held while the agents of the pair hold its conflict unchanged, behind the flag that is off.**
- **Change.** `BridgeAlertService.check_divergence` takes `held_key`; the proactive notebook path sets it from the working-memory report of the same scan (`HeldReport.alert_hold_key`, new). A raise that BF-1017's rule would make for a key with a standing advisory is held under the conditions in the docstrings of `check_divergence` and `HeldReport.alert_hold_key`, and the vessel log gets an `AD-1427` line with the reason `held`. An update whose post failed is not held: its retry goes to BF-1017's rule until a raise of the key is made. S1's contract text on slice 3 is replaced. Contract `prompts/ad-1427-s3-alert-hold-for-held-conflicts.md`.
- **The Captain sees.** Nothing while `belief_revision.open_conflicts_enabled` is false (the default): the alert check gets the scan alone. Armed, a divergence's first advisory goes through BF-1017's rule as with the flag off; a later raise of it under those conditions is not posted, and each such one writes "not raised, reason held" to the vessel log.
- Tests `tests/test_ad1427_s3_alert_hold.py` (18 functions, 43 cases, new).

```

**P-T2** (`DECISIONS.md`, at the head of Era V). SEARCH:

```markdown
## Era V — Civilization (Phases 31-36)

```

REPLACE (substitute `YYYY-MM-DD`; the heading keeps the base's em dash):

```markdown
## Era V — Civilization (Phases 31-36)

### AD-1427 S3 -- the divergence advisory is held while its conflict is held unchanged (YYYY-MM-DD, #2075)
- **The rule.** The alert check holds a raise of a key with a standing advisory when BF-1017's rule gives a reason and the same scan's working-memory report gives the key as held unchanged; a key without a standing advisory, and the retry of an update whose post failed, are raised as BF-1017 decides. Conditions: the docstrings of `check_divergence` and `HeldReport.alert_hold_key`.
- **Why.** Acceptance line 3 of #2075. BF-1017 (#1909) keeps one standing advisory per key and raises an update for a reason (similarity moved, departments changed, a day standing, a day without detection); those reasons fire for a pair the crew already hold. Matching on the scan's report follows slice 2a's decision B.
- **Rejected.** Matching on keys stored on entries (an entry's key need not be the current scan's); holding a key without a standing advisory (a failed post would not be posted again while the conflict is held); a hold age ceiling or a new config field (slice 4's settlement is the way out); a separate function outside the service (it would recompute the key and read the service's records from outside).

```

## 7. Checks and mutation table

**Focused command** (after applying, and on the frozen candidate; **oracle: 725 passed, 1 skipped, 79.9 s** on the R14 tree; R10 tree 721 passed, 1 skipped, 106.0 s; before R10 719 passed, 1 skipped, 85.5 s, R2). Every file the census of section 15 found for `check_divergence`, `_emit_divergence_bridge_alert`, `hold_from_divergence`, `set_divergence_conflicts` or a `divergence_detected: True` scan, plus the service's own tests and the seam censuses that read `proactive.py`:

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1427_s3_alert_hold.py tests/test_ad1427_s2a_divergence_conflicts.py tests/test_ad1427_s2b1_settle_and_retraction_rule.py tests/test_ad1427_s1_held_conflicts.py tests/test_bf1017_divergence_standing.py tests/test_bf1017_thread_ownership.py tests/test_bf1017_alert_persistence.py tests/test_issue2089_divergence_report.py tests/test_ad554_realtime_convergence.py tests/test_ad576_llm_unavailability.py tests/test_emergent_detector.py tests/test_ad1426_s1_belief_shadow.py tests/test_ad580_alert_feedback.py tests/test_bridge_alerts.py tests/test_ad555_notebook_quality.py tests/test_proactive.py tests/test_ad1343_seam_registry.py tests/test_ad1343_stop_seam_inventory.py tests/test_ad1346_admission_service.py -q -n 0 -p no:randomly
```

**Existing tests that pin behaviour this slice touches (rule l), with disposition** (from the greps in section 15):

| Test | What it pins | Disposition |
|---|---|---|
| `test_ad576_llm_unavailability.py:515-527` | `check_divergence.assert_called_once_with(conv_result)` | kept: Block 3d makes the one-argument call when `held_key` is None |
| `test_ad1427_s2a_divergence_conflicts.py:100-114` (`_AlertCheck.check_divergence(self, divergence_data)`, one parameter) | the armed seam's alert check | kept: each test runs `_run_seam` once on a new root (`:187`, `:208-209`, `:217-219`), so the scan adds its entries, `alert_hold_key` is None, and the call is the one-argument call |
| `test_ad1427_s2a_divergence_conflicts.py:226-262` | `unchanged`, keys of later scans, renewal after settle | kept: Section 2 adds a property and changes no field |
| `test_bf1017_divergence_standing.py:86-168`, `:250` (constructor signature) | BF-1017's rule, the #1909 replay | kept: default `held_key`; the constructor is unchanged |
| `test_bf1017_thread_ownership.py`, `test_bf1017_alert_persistence.py`, `test_issue2089_divergence_report.py` | `_emit_divergence_bridge_alert(scan)` with no key | kept: the default makes the base call |
| `test_emergent_detector.py:1593-1637`, `test_ad554_realtime_convergence.py:432-468` | BF-124 dedup, AD-554 alert | kept: default `held_key` |
| `test_ad1426_s1_belief_shadow.py` (one divergence seam) | the notebook path without a holder | kept: no holder, so `_alert_hold_key` is None |
| `test_ad1427_s2b1_settle_and_retraction_rule.py:180` | the holder called directly | kept |
| literals `held_key`, `alert_hold_key`, `reason held` | | no hit in `src` or `tests` today (section 16); after applying, only S3's own lines (oracle grep) |
| `test_ad1194_unified_capability_triage.py:1348` (`"not raised" in caplog.text`) | capability triage's own log line | kept: another logger and path; S3's line can only add text. Run in the oracle (R3) |
| 11 files that drive `_extract_and_execute_actions` without a holder (`test_ad1140_*`, `test_ad631_*`, `test_ad927_*`, `test_ad928_*`, `test_bf156_*`, `test_bf164_*`, `test_bf237_*`, `test_bf949_*`, `test_bf874_*`, `test_bf925_*`, `test_recreation_channels.py`) and `test_ad583_wrong_convergence.py` | the notebook and DM paths | kept: no holder, so the base call. Run in the oracle with ad1194: 542 passed (R3) |

**Census tests (rule i).** `test_ad1343_seam_registry.py` and `test_ad1343_stop_seam_inventory.py` key `proactive.py` on `_run_cycle` / `_think_for_agent` and the callees `active_stop`, `handle_intent` (`tests/fixtures/ad1343_seam_registry.py:25-206`); S3 adds no such call and no method. The other `proactive.py` source scans (`test_bf163_*`, `test_bf257_*`, `test_ad590_*`, `test_ad591_*`, `test_ad614_*`) read DM and budget strings S3 does not touch. No test counts `HeldReport` fields; a property is not a field. Both census files and `test_ad1346_admission_service.py` ran green in the focused command (R2). No test of the focused command reads a generated artifact (`ad-ledger`, `open-ads-report`, `PROGRESS.md`, `DECISIONS.md`, config reference, architecture baseline: grep, no hit), so `gen_ad_ledger.py` changes none of its results.

**Preflight:** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label ad-1427-s3`, after `gen_ad_ledger.py`. Expected (the orchestrator runs it; denied to the bridge, so not executed by the oracle, R8):

| Check | Expected |
|---|---|
| import origin | unchanged (no new import) |
| config reference | unchanged (no field) |
| config profiles | unchanged (no flag) |
| config facade | unchanged (no field) |
| AD ledger | green after `scripts/gen_ad_ledger.py` then `--check` (Section 6 adds two entries) |
| seam contracts | unchanged: no file outside `src`, `tests`, `prompts` names `check_divergence` or `HeldReport` except the trackers, two era archives and `check_config_profiles.py`'s unrelated `_check_divergences` (section 15) |
| architecture fitness | unchanged: `BridgeAlertService` and `ProactiveCognitiveLoop` carry srp-size rows with triggers and no counts (`architecture-baseline.yaml:347-355`, `:861-869`); S3 adds no method, no `create_task`, no `connect` |
| store registry | unchanged (no store) |
| compile | green |

**Mutation table — campaign of record** (executed 2026-12-19 in `G:\tmp\arch-oracle-2075s3`, base `6c92e9e10` tree `9ff0b24ac`, with sections 1-3 and 5 applied and every S3 file equal to its block in this revision; each mutant replaced its anchor in place and was restored before the next). K1: `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1427_s3_alert_hold.py -q -n 0 -p no:randomly --tb=no -rf`. K2 (M10 and M13): K1 plus `tests/test_ad576_llm_unavailability.py` (R4). **18 of 18 killed.** R14 reran M1-M7 and ran M14-M18 on the R14 tree (43 cases per K1 run, about 2 s each, `--timeout=60`); M8-M13 are from the 37-case campaign before R10 (their files did not change, and T17-T19 can only add killers). The sha256 of the four files was not taken (hashing is denied to the bridge, R8): a Builder whose `bridge_alerts.py`, `divergence_conflicts.py`, `proactive.py` and test file are byte-equal to the blocks does not repeat the campaign; if `bridge_alerts.py` differs rerun M1-M7 and M14-M18, if `divergence_conflicts.py` differs M8-M11, if `proactive.py` differs M12-M13, if the test file differs all 18.

| # | File | Anchor (unique) | Mutant | Property | Killed by (executed) |
|---|---|---|---|---|---|
| M1 | bridge_alerts.py | the condition's first line `reason is not None and isinstance(held_key, str) and held_key == key` | `False` | the hold exists | 9: T1, T5, T6, T8, T10, T11, T15, T17, T13 |
| M2 | bridge_alerts.py | `key = divergence_dedup_key(divergence_data)\n\n        if not self._should_emit(key):` | `...if not self._should_emit(key) or held_key == key:` | a key without a standing record is raised | 8: T1, T2, T8, T16, T17, T18, T12, T13 |
| M3 | bridge_alerts.py | same as M1 | `reason is not None and bool(held_key)` | the key must equal this detection's key | 4: T3 [not-a-str, other-case, trailing-space, another-scan] |
| M4 | bridge_alerts.py | same as M1 | drop `reason is not None and ` | no S3 line when BF-1017 holds anyway | 1: T1 |
| M5 | bridge_alerts.py | the `record.last_detected = now` line inside the S3 branch | delete it | a held detection is a detection | 1: T8 |
| M6 | bridge_alerts.py | the S3 branch's `return alerts` | `pass` | a held raise returns nothing | 9: as M1 |
| M7 | bridge_alerts.py | `"AD-1427: divergence advisory %s not raised, reason held: its conflict is held unchanged in "` | drop `, reason held` | the log reason | 2: T1, T13 |
| M14 | bridge_alerts.py | `and not record.update_unposted` (Block 1b) | delete the line | an update that was not posted is not held | 2: T17, T18 |
| M15 | bridge_alerts.py | `update_unposted: bool = field(default=False, compare=False, repr=False)` (Block 1c) | `default=True` | a raise's new record, and a restored one, is unmarked, so the hold applies | 13: as M1 plus T19 [marked-done, lapsed, first-post-failed, replaced] |
| M16 | bridge_alerts.py | `replaced.update_unposted = True` (Block 1e) | delete the line | a failed update's post marks the put-back record | 6: T17, T18, T19 [all four] |
| M17 | bridge_alerts.py | same as M15 | `compare=True` | the put-back record equals what it replaced | 4: T19 [all four] |
| M18 | bridge_alerts.py | same as M15 | `repr=True` | the mark is not shown | 4: T19 [all four] |
| M8 | divergence_conflicts.py | `if self.refused != 0 or self.past_limit != 0 or not self.unchanged:` | `if self.past_limit != 0 or not self.unchanged:` | a refused side lifts the hold | 4: T4 [refused, refused-negative, refused-huge, refused-str] |
| M9 | divergence_conflicts.py | same | `if self.refused != 0 or not self.unchanged:` | a cut pair lifts the hold | 1: T4 [past-limit] |
| M10 | divergence_conflicts.py | same | `if self.refused != 0 or self.past_limit != 0:` | changed outcomes lift the hold | 13 (K2): T1, T2, T4 [one-added, renewed, updated, full, no-sides, outcome-str], T6, T7, T11, T15, T13 |
| M11 | divergence_conflicts.py | `if not isinstance(self.divergence_key, str) or not self.divergence_key:` + return | delete both lines | an empty key gives None | 1: T4 [empty-key] (R5) |
| M12 | proactive.py | `).alert_hold_key` | `) and None` | the notebook path passes the report's key | 1: T13 |
| M13 | proactive.py | `if held_key is None:\n            alerts = rt.bridge_alerts.check_divergence(conv_result)\n        else:\n            alerts = rt.bridge_alerts.check_divergence(conv_result, held_key=held_key)` | `alerts = rt.bridge_alerts.check_divergence(conv_result, held_key=held_key)` | flag off: the base call | 3 (K2): T13, T14, `test_ad576...::test_divergence_bridge_alert_uses_correct_attributes` |

A mutant that survives is a defect of the tests or the table: report it with its output; do not drop the row.

## 8. Phases (the orchestrator; checkpoint after each)

1. After the batch (S1 + S2a + S2b1) merges: branch from main, confirm the anchors of section 6 match once each.
2. Builder: sections 1-3, then 5; the new test file, then the focused command.
3. Builder: sections 4 and 6; the orchestrator runs `gen_ad_ledger.py`, `--check`, the preflight.
4. Diff Reviewer (section 10), repairs, commit.
5. Broad gate once (with S2b2 if batched), push, PR (section 11).

## 9. Gate (main session only)

`d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1427-s3 --receipt logs/gates/ad-1427-s3.receipt.json`, after main is merged into the branch and the reviewed tree is committed. Only when the host allows (the gate's memory guard).

## 10. Review (`git diff --cached`)

Properties to verify (consumer: `ProactiveCognitiveLoop._emit_divergence_bridge_alert` and the Ward Room router's post):
1. With `held_key` None the alert method calls `check_divergence(conv_result)` with one argument (`test_ad576...:527`).
2. The S3 branch is inside `if record is not None` and after `_should_emit`; outside it the method is byte-equal to the base (R14).
8. The retry mark (R10, R14): `_DivergenceStanding.update_unposted`, set only by `record_divergence_post`'s put-back branch and read only by the S3 branch; not compared, not shown, not written to the state file; the service holds no other per-key state for it, so it ends with its record (T19's four ends); a call without `held_key` gives the same alerts, records and state file as the base (T17, T18, T19; the BF-1017 suites in the focused command).
3. No await between `hold_from_divergence` and `check_divergence` (probe P1).
4. The log line carries the key and the BF-1017 reason only; no claim value, no path.
5. `alert_hold_key`'s code matches its docstring; `HeldReport`'s fields are unchanged.
6. The S1 contract changes are exactly Blocks 4a and 4b.
7. Added text passes the public-text scan (no fix, clos or resolv substring in any case in prose: docstrings, comments, strings, tracker and PR text; no ledger status word in tracker or PR text). Known code hits, kept: T16 and T19 (R15) call AD-580's public method `resolve_alert`, and `_AD580_MAPS` (T19) names the attribute `_resolved` in a string (AD-580's done-marking map, `bridge_alerts.py:196`) (identifiers that already appear in `test_ad580_alert_feedback.py`, the BF-1017 tests and the service itself; none can act as an issue-closing keyword, which applies only to commit and PR text; R19). Its comment says "marking done" (R6).

## 11. PR body

Title: `AD-1427 S3: hold the divergence advisory while its conflict is held unchanged (#2075)`

> Slice 3 of #2075 (AD-1427), acceptance line 3. `check_divergence` takes `held_key`, which the proactive notebook path sets from the same scan's working-memory report (`HeldReport.alert_hold_key`). A raise BF-1017's rule would make for a key with a standing advisory is held under the conditions in the docstrings of `check_divergence` and `HeldReport.alert_hold_key`, with an `AD-1427 ... reason held` log line; an update whose post failed is not held, so its retry is posted as BF-1017 decides. With `belief_revision.open_conflicts_enabled` false (the default) the alert check gets the scan alone. Contract: `prompts/ad-1427-s3-alert-hold-for-held-conflicts.md`. Tests: `tests/test_ad1427_s3_alert_hold.py` (18 functions, 43 cases). Part of #2075.
>
> 🤖 Generated with [Claude Code](https://claude.com/claude-code)

## 12. What this does not change

- `_should_emit`, AD-580 (dismiss, mute, done-marking), the cooldown, `raise_reason`, the state file and its schema. `_DivergenceStanding` gains the field `update_unposted` (not compared, shown or persisted; Block 1c) and `record_divergence_post` one line that sets it on the put-back record (Block 1e); what they do to record values, in-flight entries and the state file is unchanged.
- S1's store, S2a's holds and keys, S2b1's tool and rule; the typed `DivergenceDetectedEvent`; the AD-555 quality event; the `AD-554: Divergence detected!` log line.
- Any config field, `config/system.yaml`, `ui/`.

## 13. Tracking

- `PROGRESS.md`, `DECISIONS.md` (Section 6); the ledger pair regenerated by `gen_ad_ledger.py`.
- #2075: after the merge, the orchestrator ticks S3 on the slicing comment's checklist; acceptance line 3 is met by T1, T13 and the conditions above. Line 4 waits for the Captain's decision on moving it to #1123 (unchanged by this slice).

## 14. Acceptance criteria

1. Armed, through the real notebook path, the second scan of an unchanged pair posts no advisory where BF-1017 alone posts one, and logs one "reason held" line (T13).
2. A key's first advisory, a raise after a failed first post, the retry of an update whose post failed (also when it fails after a later scan) in the put-back record's thread, and a raise after the key was marked done and its clean period ran, are posted (T2, T17, T18, T16); the retry mark ends with its record however the record ends and is not persisted (T19); after a restart without restored working memory the first scan goes to BF-1017's rule (T15).
3. Settled or changed entries lift the hold for that scan (T6, T7).
4. Flag off: each check is the one-argument call and posts what a direct check posts (T14, `test_ad576...:527`).
5. The focused command is green; every mutant of section 7 is killed.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Verified Against Codebase (2026-12-18, `6c92e9e10`, tree `9ff0b24ac`; read in this worktree, which is clean)

```
git rev-parse HEAD HEAD^{tree}
  6c92e9e10754dd6aeb684e45e9628855a23b8047 / 9ff0b24ac8504c1bd744ecde01ad024a5e7b398c

grep -n "def check_divergence|def divergence_dedup_key|cooldown|_recent|def _should_emit" src/probos/bridge_alerts.py
  61:  def divergence_dedup_key(divergence_data: Mapping[str, Any]) -> str:
  160: cooldown_seconds: float = 300,
  184: self._recent: dict[str, float] = {}     # dedup_key -> monotonic timestamp
  210: def _should_emit(self, dedup_key: str) -> bool:
  893: def check_divergence(self, divergence_data: dict) -> list[BridgeAlert]:
read bridge_alerts.py:893-950
  907: key = divergence_dedup_key(divergence_data)
  909: if not self._should_emit(key):
  919: record = self._divergence_standing.get(key)
  921: if record is not None:
  922-927: reason = record.raise_reason(...); if reason is None: record.last_detected = now; return alerts
  (no logger call in 893-950)
read bridge_alerts.py:91-103   raise_reason: "new", "similarity", "departments", "standing", None
read bridge_alerts.py:277-284  resolve-marking pops _divergence_standing (:281)
read bridge_alerts.py:968-986  record_divergence_post(None) deletes or restores the record (:983-986)
grep -n "_divergence_in_flight: dict|self._divergence_standing\[key\] = raised|self._divergence_standing\[alert.dedup_key\] = replaced|if replaced is None" src/probos/bridge_alerts.py   (R10, at 6c92e9e10)
  201: self._divergence_in_flight: dict[...] = {}   (R10's Block 1c anchored here; R14 drops it)
  934: self._divergence_standing[key] = raised      (R10's Block 1d anchored here; R14 drops it)
  983: if replaced is None:   986: self._divergence_standing[alert.dedup_key] = replaced   (Block 1e; the first raise's record is deleted, an update's predecessor is put back)
read bridge_alerts.py:75-89 (R14)   75: @dataclass   76: class _DivergenceStanding:   82: ``record_divergence_post`` sets it ...   85-89: the five fields, 89: thread_id: str | None = None   (Block 1c)
grep -n "field(" bridge_alerts.py   134: timestamp: float = field(default_factory=time.time)   (field is imported)
read bridge_alerts.py:952-967 (R14)   958-960: "... put back unchanged, or the key's record is / deleted when there was none. ..."   (Block 1d)
read bridge_alerts.py:386-440 (R14)   399: del self._divergence_standing[key] (lapse)   408-414: StandingFields(departments, similarity, raised_at, last_detected, thread_id)   434-440: _load_state builds _DivergenceStanding from the five fields

grep -n "hold_from_divergence|check_divergence|HeldReport" src/probos
  cognitive/divergence_conflicts.py:59 class HeldReport:  :117 def hold_from_divergence(  :128, :178 return HeldReport()
  proactive.py:3621 self._divergence_conflicts.hold_from_divergence(   (return value unused)
  proactive.py:4165 alerts = rt.bridge_alerts.check_divergence(conv_result)
read divergence_conflicts.py:58-72 (HeldReport fields, unchanged), :129-130 (key, stored_key), :174-178 (except -> HeldReport()), :184-186 (None unless armed)
read open_conflicts.py:69-70 (HELD, SETTLED), :78-83 (HoldOutcome), :325-341 (UNCHANGED, UPDATED, RENEWED), :365 (settle only HELD)
read proactive.py:3610-3651 (divergence branch), :809 (_divergence_conflicts = None), :841-843 (setter), :4150-4175 (alert method; first await :4169)
grep -n "def emit_event\(" src/probos       runtime.py:2060 def emit_event(...) -> None:
grep -n "def _emit_event\(" runtime.py      1972: def _emit_event(...) -> None:
read tools/belief_conflicts_tool.py:195-216 (memory.held_conflicts.settle(cid, ...) at :216, no thread)
read startup/communication.py:621-637 (BridgeAlertService(..., state_path=data_dir / STATE_FILENAME) :627-636)
grep -n "set_divergence_conflicts|build_divergence_conflicts" src/probos/startup/finalize.py   4795, 4797, 4798
grep -n "_recent|cooldown|last_detected" src/probos/bridge_alert_state.py   51, 63, 74, 107, 113, 134, 167 (last_detected only)
read agent_working_memory.py:1021-1022 (to_dict held_conflicts), :1026-1032 (from_dict), :1112-1117 (from_records)
grep -n "cooldown_seconds|divergence_standing_period" src/probos/config_models/emergence.py   111, 124
read docs/development/architecture-baseline.yaml:347-355, :861-869 (srp-size rows, triggers only)
grep -n "S3" prompts/ad-1427-s1-held-conflicts-working-memory.md   13, 29, 36, 37, 38, 1401, 1413, 1557
grep -c "divergence_detected[\"']?\s*[:=]\s*True" tests   s2b1 1, s2a 3, ad1426_s1 1, ad554 1, bf1017_standing 1, emergent_detector 3
grep -n "check_divergence|_emit_divergence_bridge_alert|hold_from_divergence|set_divergence_conflicts" tests   (hits listed in section 7's table; ad576:527 assert_called_once_with(conv_result))
grep -n "inspect\.|signature" tests/{bf1017*,ad580*,ad554*,issue2089*,emergent_detector,ad576*}   bf1017_divergence_standing.py:250 (constructor only)
grep -l "check_divergence|_emit_divergence_bridge_alert|HeldReport" (outside src, tests, prompts)
  PROGRESS.md, DECISIONS.md, scripts/check_config_profiles.py (its _check_divergences, unrelated), docs/development/roadmap-era-5-completed.md, decisions-era-4-evolution.md
read tests/test_ad1427_s2a_divergence_conflicts.py:48-224 (helpers imported by Section 5: _ANCHOR, _PEER, _NOTE, _KEY, _config, _crew, _registry, _seed_peer, _seam_runtime, _author)
read tests/test_bf1017_alert_persistence.py:37-52 (WALL_START, _service, _restart); tests/test_bf1017_divergence_standing.py:20-111 (ROWS_1909, RAISED_1909, _Clock, _detection)
grep -n "^# ProbOS Progress|^\*\*AD-1427" PROGRESS.md   1, 3 (S2b1), 8 (S2a), 13 (S1)
grep -n "^## Era V — Civilization|^### AD-1427" DECISIONS.md   11, 13, 19, 24
```

**Verified by the oracle (section 18):** every test outcome; the 39-case count (R10); that the second notebook write in `_notebook_runs` reaches the AD-554 scan (T13 and T14 green, each asserting two checks); that `_restart` loads the record so the 0.40 scan reads as a similarity update (T10, T15); probe P1. **Still not verified by the architect:** the preflight, `git diff --stat` and file hashes (denied to the bridge; the orchestrator runs them).

## 16. Absence Verified (2026-12-18 at `6c92e9e10`)

```
CLAIM: today nothing reads the report hold_from_divergence returns
RUN:   grep -n "hold_from_divergence" src/probos
FOUND: divergence_conflicts.py:4, :117 (docstring, def); proactive.py:3621 (call; statement, value unused)
HOLDS: yes

CLAIM: the cooldown map is not persisted across a restart
RUN:   grep -n "_recent|cooldown|\"standing\"|last_detected" src/probos/bridge_alert_state.py
FOUND: 51, 63, 74, 107, 113, 134, 167 — all last_detected; no _recent, no cooldown
HOLDS: yes

CLAIM: the divergence advisory's raise is not logged by bridge_alerts, and no code reads a "held" line
RUN:   read bridge_alerts.py:893-950; grep -n "Divergence detected!|not raised, reason|reason held" src tests scripts
FOUND: no logger call in check_divergence; only proactive.py:3647 ("AD-554: Divergence detected!", written, read by nothing in src/tests/scripts)
HOLDS: yes

CLAIM: the new names are not used as values anywhere today
RUN:   grep -n "reason held|alert_hold_key|held_key" src tests (*.py)
FOUND: only identity_keys / federation keeps_held_key_events and test_bf1009 test_the_alert_keys_... (different names)
HOLDS: yes

CLAIM: no await between the hold and the alert check
RUN:   read proactive.py:3618-3639 and :4159-4169
FOUND: 3621 hold; 3625-3636 sync emit_event (runtime.py:2060, :1972 are def, not async def); 3639 await of the alert method, whose check is :4165 and first await :4169
HOLDS: yes; probe P1 on the applied tree: {'hold': 3625, 'emit': 3643, 'awaits_between': [], 'checks': [4173, 4175], 'first_await': 4179}

CLAIM (R10): the in-flight map is not persisted, and no code names _divergence_retry today
RUN:   grep -n "in_flight|retry" src/probos/bridge_alert_state.py; grep -n "_divergence_retry|_divergence_in_flight" src tests (*.py)
FOUND: bridge_alert_state.py: none; bridge_alerts.py:201, 374, 376, 947, 968, 978, 980 (_divergence_in_flight only); no _divergence_retry
HOLDS: yes: the mark is new, and like the in-flight map it lives in memory only (R14: on the record, not in a map)

CLAIM (R14): every way a key's standing record is stored or removed is one of the six in section 3, and nothing outside bridge_alerts.py touches the map
RUN:   grep -n "_divergence_standing\b" src (count, then content); grep -n "\.clear\(\)|_divergence_standing\s*=|popitem" src/probos/bridge_alert*.py
FOUND: 12 hits, all bridge_alerts.py: 199 (init), 281 (resolve_alert pop), 367 (read), 378 (read), 395 (read), 399 (lapse del), 434 (_load_state store), 919 (read), 934 (raise store), 981 (read), 984 (failed-first del), 986 (put-back store); no clear, popitem or reassignment
HOLDS: yes: stores 434, 934, 986; removals 281, 399, 984; the mark is set only at 986 and every other store builds an unmarked record

CLAIM (R14): no code iterates _DivergenceStanding's fields, so the new field reaches no writer or comparison by itself
RUN:   grep -n "_DivergenceStanding" src tests; grep -n "fields\(|__dataclass_fields__|vars\(|__dict__|replace\(" tests/test_bf1017*.py
FOUND: src: bridge_alert_state.py:58 (docstring), bridge_alerts.py:76, 199, 201, 373, 377, 379, 434, 931 (type hints and constructors only); tests: no hit; bf1017 tests: dataclasses.replace on a BridgeAlert (thread_ownership.py:342), fields(BridgeAlert) (:404), fields(comm) (alert_persistence.py:567)
HOLDS: yes; and no BridgeAlertService.__new__ double (ad583f:260, ad583g:286, social_verification:496, :522) calls check_divergence, record_divergence_post, resolve_alert or _write_state (grep: none)

CLAIM: S3 adds no attach point and no test patches _emit_divergence_bridge_alert
RUN:   grep -n "_emit_divergence_bridge_alert|set_divergence_conflicts" tests
FOUND: direct awaits only (ad576:525, bf1017_*, issue2089); set_divergence_conflicts in S2a's tests only
HOLDS: yes
```

## 17. Prior Art and Blind Spots (date used: 2026-12-18)

- **Internal.** No `docs/research/` note covers alert fatigue (grep for "alert fatigue|alarm fatigue": none). BF-1017's contracts are the direct precedent (standing record, update reasons); S2a's decision B fixes what S3 matches on.
- **reference-projects.md.** No row covers alerting or notification dedup; none examined, none updated. Overdue rows not relevant to this slice: considered, deferred.
- **PagerDuty acknowledgement** ([incidents](https://support.pagerduty.com/docs/incidents)): an acknowledged incident sends no notifications until an acknowledgement timeout re-triggers it. Adapted: the crew's held entry plays the acknowledgement. Rejected: a timeout (a config field; S4's settlement and BF-1017's first-advisory path are the ways out). Named as blind spot 1.
- **Alertmanager inhibition** ([Grafana inhibition rules](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/inhibition-rules/); [prometheus-users thread](https://groups.google.com/g/prometheus-users/c/2v4v0qnUCRc)): an inhibited alert does not count as notified, so a fresh notification can follow when inhibition lifts. The same shape here: S3 does not move `raised_at`, so when the hold lifts BF-1017's `standing` reason can raise an update at once (T8 pins it). Adopted as stated behaviour.
- **Blind spots named:**
  1. No age limit: a pair held unchanged for weeks gets no update thread while that lasts. The Captain sees the first advisory and the log lines; settlement (S2b1 tool, S4) lifts it.
  2. "Unchanged" ignores content: a rewrite at the same path that moves the agents further apart is held (S2a blind spot 4). S4's settlement-by-record is where a changed position belongs.
  3. Similarity and departments changes are held too (they are BF-1017 reasons); the log line names the reason so the Captain can see what was held.
  4. A settled entry is renewed by the next scan (S1's `hold`), which lifts the hold for one scan and re-shows the conflict to the agent. Whether a settled pair should stay quiet is S4's question.
  5. The first scan after arming the flag, or after a restart without a restored memory, adds entries and is not held; BF-1017 decides that scan (T15).
  6. Many scans per key: each held detection past the cooldown writes one INFO line (at most one per `cooldown_seconds` per key, from `_should_emit`).
  7. (R10) The hold's premise is that the reader has the advisory BF-1017 last decided on. It fails only where a decided raise is not delivered while a record stands: an update's failed post (`bridge_alerts.py:985-986`), now marked so its retry is not held (T17, T18). A first raise's failed post leaves no record (T2). The mark is on the put-back record and ends with it (R14, T19); it is not persisted: a restart in the window between the failed post and the next scan past the cooldown drops it, and so does an update still in flight at shutdown (its outcome is unknown; BF-1017 S4 writes the record it replaced). The update is then held while the conflict stays held unchanged; the reader keeps the record's last posted advisory in its thread. Accepted, not persisted (a state-file field for a window of one scan).
  8. (R10) A pending retry is raised for any BF-1017 reason, including `standing` a day later, if no raise of the key came in between: the conservative side (BF-1017's own behaviour), not a missed advisory.

## 18. Oracle: executed (2026-12-19, `claude-architect`)

Oracle tree `G:\tmp\arch-oracle-2075s3` (clean checkout of `6c92e9e10`), probes in `G:\tmp\arch-probe-2075s3`. One pytest process at a time, `-n 0`, each bounded (`--timeout=60` per mutant run, 120 s per test otherwise), with `-o pythonpath=G:/tmp/arch-oracle-2075s3/src -o addopts= -q -p no:cacheprovider -p no:randomly --rootdir G:/tmp/arch-oracle-2075s3`. Every process exited after its summary.

**Application.** Section 5's file written first (O1), then the seven SEARCH blocks (R14: R10's 1c and 1d removed from the oracle tree, the new 1c and 1d and the revised 1a, 1b and 1e applied; on the R14 tree they sit at `bridge_alerts.py:83-93`, `:897-907`, `:940-941`, `:984-985` and `:1013`) of Sections 1-3 applied by exact-match edits: each matched exactly once (1a `bridge_alerts.py:893`, 1b `:922`, Section 2 `divergence_conflicts.py:69`, 3a `proactive.py:3618`, 3b `:3638`, 3c `:4150`, 3d `:4165`). The final tree's S3 lines were read back against the blocks (`bridge_alerts.py:929-944`, the grep of every added name); the test file equals Section 5 of this revision. Final state of the oracle tree: S1, S2a, S2b1 and S3 applied (the anchor for S4). Sections 4 and 6 (contract text, trackers) were not applied: they are docs, and S4 anchors on code.

| Step | Result |
|---|---|
| O1 red on base (R11, rerun on the R10 file) | Section 5's file against the base's three source files (this worktree's clean `src` at `6c92e9e10`, which differs from the oracle tree only in them): **39 cases, 38 failed, 1 passed** (T14, the off seam). 36 `AttributeError: 'HeldReport' object has no attribute 'alert_hold_key'` (`step()` or the table reads the property first); 1 `TypeError: ... unexpected keyword argument 'held_key'` (T12, which passes `held_key` without a report); 1 `AssertionError` (T13: the base posts twice where one is expected). The 37-case file gives the same less T17 and T18: 36 failed (34 / 1 / 1), 1 passed, as the orchestrator measured. 4.1 s |
| O2 after sections 1-3 | 35 collected, 35 passed (2.2 s); after T15 and T16 (R7): 37 passed (2.1 s); after R10: 39 passed (2.8 s); after R14: **43 passed (2.0 s)** |
| O2c T19 red before R14 (R15) | T19 added to the oracle's test file, run against the R10 source (`--timeout=60`): **4 failed** (1.9 s): [marked-done] and [lapsed] `AssertionError: assert {'_divergence_retry'} == set()` (the leak the reviewer measured); [first-post-failed] and [replaced] `AttributeError: '_DivergenceStanding' object has no attribute 'update_unposted'` (R10's raise discards the key before these ends, so only the field assertion catches them). After R14's source: 4 passed |
| O2b T17/T18 red before R10 | the two tests as a probe (`G:\tmp\arch-probe-2075s3\test_r10_failed_update.py`) against the built S3 tree before R10 (`D:\ProbOS-worktrees\ad1427b\src`, equal to the R9 blocks): **2 failed**, each `ValueError: not enough values to unpack (expected 1, got 0)` at its retry step (the hold returned nothing); against the R10 oracle tree: 2 passed. The reviewer's probe (`test_probe_s3_failed_update.py`) on the R10 tree: "with the hold ... raised 1; without the key: raised 1", 1 passed |
| O3 focused command | first tree: 717 passed, 1 skipped, 108.6 s; 37 cases: 719 passed, 1 skipped, 85.5 s; R10 tree (39 cases): 721 passed, 1 skipped, 106.0 s; R14 tree (43 cases): **725 passed, 1 skipped, 79.9 s** |
| Rule (l) extension | `test_ad1194_unified_capability_triage.py`, `test_ad583_wrong_convergence.py` and the 11 notebook/DM path files of section 7: **542 passed, 286.2 s** |
| O4 probe P1 | run as a test (R8): `{'file': 'G:\\tmp\\arch-oracle-2075s3\\src\\probos\\proactive.py', 'hold': 3625, 'emit': 3643, 'awaits_between': [], 'checks': [4173, 4175], 'first_await': 4179}`, 1 passed |
| O5 mutation campaign | 18 of 18 killed (section 7 table; M1-M7 rerun and M14-M18 run on the R14 tree, R16) |
| O6 size and public text | size counted from the blocks and the oracle file (header); `git diff --stat` denied. Grep of the added source and test lines for `(?i)fix|clos|resolv`: one hit, `resolve_alert` in T16 (R6); none in the three source blocks, P-T1, P-T2 or section 11 |

**Reachable-state check** (that BF-1017's standing record and the hold cannot both suppress an advisory the Captain should see), each run as a test:

| State | Test | Result |
|---|---|---|
| a key's first advisory (the one-time first scan) | T2 (and T1's first step, T12's three first advisories) | raised: no standing record, so the hold branch is not reached |
| a failed first post (no record left) | T2 | raised again though the report is unchanged |
| a failed update post (the predecessor put back; review round 1 finding 1) | **T17, T18 (added, R10)** | the retry is raised in the predecessor's thread though the report is unchanged, again after a failed retry, and also when the post fails after a later scan; once a raise is posted the hold applies again |
| the cooldown run out with nothing for BF-1017 to raise | T1 (0.14 step) | nothing raised, no S3 line: the hold does not change BF-1017's own silence |
| the cooldown run out with a BF-1017 reason, scan unchanged | T1, T8, T13 | held, logged with the reason; `last_detected` moves (T8) |
| settled, then renewed | T6 | renewed scan raises BF-1017's update; the next unchanged scan holds |
| the flag off | T14, T13's off half, `test_ad576...:527` | the base call, the same posts as a direct check |
| a restart with restored memory | T10 | held |
| a restart without restored memory | **T15 (added, R7)** | the first scan adds entries, goes to BF-1017 and raises the similarity update in the stored thread; the next scan holds |
| a key marked done (record dropped, `bridge_alerts.py:281`) | **T16 (added, R7)** | after the clean period a new advisory is raised though the report is unchanged |
| a marked record ending by done-marking, lapse, a later failed first raise, or a posted raise (review round 2) | **T19 (added, R15)** | no service container but AD-580's maps keeps the key, no in-flight entry is left, and the mark is gone with the record; a restart drops it; the put-back record equals and shows as what it replaced |

**Revision notes** (one per correction):
- **R1.** O1's prediction named `TypeError` for T3-T14; the run shows `AttributeError` for all 34, because the test helper reads `alert_hold_key` first. No block changed.
- **R2.** The focused command's result replaces "not executed" (section 7). No block changed.
- **R3.** Rule (l) found one literal hit outside S3 (`"not raised"` in `test_ad1194...:1348`, another logger) and 11 further files that drive `_extract_and_execute_actions` without a holder; rows added to section 7's table; all run green. No block changed.
- **R4.** The mutation header said "K2 (M10 only)", but K2 is the command M13 needs (it holds `test_ad576...:527`). Corrected to "M10 and M13"; both were run with K2.
- **R5.** M11's predicted killers were `[empty-key, none-key]`; only `empty-key` kills it, because with the lines deleted a `None` key is returned as None, the expected value. The row records the executed killer; the property (an empty key gives None) is held.
- **R6.** The public-text scan hits `resolve_alert` in T16, AD-580's public method name. Kept, and section 10 item 7 now limits the scan to prose with this one named exception: it is an identifier already in the repository's tests, and closing keywords act only in commit and PR text. Removing T16 would drop the only test of the done-marking state.
- **R7.** The reachable-state check found two states T1-T14 did not cover: a restart without restored memory (stated in section 3 and blind spot 5, untested) and a key marked done (stated in section 3, untested). Section 5 gains T15 and T16 (30 lines), placed after T11; counts become 15 functions, 37 cases (header, Section 5 count, P-T1, section 11). Both were run red on base and green after; M1, M2, M6 and M10 are now also killed by them. Section 3, section 14 item 2 and blind spot 5 cite them.
- **R8.** The bridge denies `python.exe -I`, `git -C ... diff`, `wc` and hashing outside this worktree. P1's block is rewritten as `test_p1_no_await.py` with a test function (run with the oracle's `pytest.exe`, which reads `probos.proactive` through `importlib.util.find_spec` and prints the file it measured) and a `__main__` entry for `python.exe -I <file> <tree>`; the measuring code is the draft's. The size line is counted from the blocks; the campaign of record carries no sha256 (the rerun rule in section 7 keys on byte-equality to the blocks instead).
- **R9 (after the build).** The Builder's read-back of the built tree: block 1b is +8, not +9, so the source's net is 40 lines (`git diff --numstat`: `bridge_alerts.py` +18 -2, `divergence_conflicts.py` +14 -0, `proactive.py` +15 -5); the header's size line is corrected. The armed seam test bound a name it never used (`off, off_rt, _ = ...`); the binding is now `_`, in the block above and in the file, which stay equal; no behaviour changes, and the mutation table's killers are unchanged because the object was never read.
- **R10 (review round 1, finding 1).** Section 3 assumed a failed post removes the standing record; that holds only for a first raise. A failed update puts its predecessor back (`bridge_alerts.py:985-986`), so the next unchanged scan held an update that was never delivered. Block 1b adds `and key not in self._divergence_retry` to the hold; Blocks 1c (the set), 1d (a raise unmarks), 1e (the put-back branch marks) are new; 1a's docstring states the condition and the in-memory restart behaviour. Section 3 gains the bullet "An update that was not posted" and the restart sentence; blind spots 7 and 8; T17 and T18 (30 lines; 17 functions, 39 cases, 398 lines); rows M14-M16, M1/M2/M6 killers grown, M1/M3/M4 anchors moved to the condition's first line; size, P-T1, P-T2, sections 10-12 and 14 follow.
- **R11 (review round 1, finding 2).** R1 and O1 said every red case failed with `AttributeError`. Rerun on the base: T12 fails with `TypeError` and T13 with an assertion; the O1 row now gives the executed figures. No block changed.
- **R12.** M8-M13 were not rerun: `divergence_conflicts.py` and `proactive.py` are unchanged by R10, and the two new tests can only add killers. Stated in the table header.
- **R13.** The rule (l) extension set (542 cases) was not rerun: R10 changes no output of an existing caller (the mark is read only with `held_key`), and BF-1017's three suites, `test_bridge_alerts.py` and `test_ad580_alert_feedback.py` ran green in the focused command.
- **R14 (review round 2, the one finding: the retry marks were never retired with their records).** R10's `_divergence_retry` set kept a key after `resolve_alert` (`:281`), the lapse step (`:399`) or a failed first raise's deletion (`:984`) removed the record; section 3's "`resolve_alert` and the lapse step need no step" held for suppression and missed this lifecycle. A second round finding a new edge in the same mechanism pointed at the choice, not the sites: a per-key side structure has to be told about every removal of a record, now and in later work. R14 puts the mark on the record (`_DivergenceStanding.update_unposted`, `field(default=False, compare=False, repr=False)`, Block 1c), sets it in the put-back branch (Block 1e), reads it in the hold (Block 1b), and drops R10's Blocks 1c and 1d; Blocks 1a and 1d (new: `record_divergence_post`'s docstring, "put back unchanged" now says "but marked") state it. R10's rejection of a field rested on equality and persistence: `compare=False` keeps equality, `repr=False` keeps the shown value, and `_write_state` / `_load_state` name the five persisted fields, so no persisted field is added. The behaviour is R10's while a record stands (the current record is marked exactly when R10's set held its key), so T17, T18, T1, T8, T10, T13 and the 1909 replay keep their meaning and pass unchanged. Section 3's bullet, section 10 item 8, section 12, section 14 item 2, blind spot 7, sections 15 and 16 follow; `bridge_alerts.py` becomes +30 -3 (net +27), the source net 51.
- **R15.** T19 is new (parametrized over four ends of a marked record; 38 lines, the import of `dataclasses` and the `_AD580_MAPS` constant: 18 functions, 43 cases, 438 lines). It asserts, through the real service with a real state file, that after each end no service container but AD-580's maps names the key and no in-flight entry is left (the reviewer's probe as an assertion, and a guard against any later per-key side structure), that the put-back record is marked yet equal to and shown as a copy of what it replaced, that the state file does not carry the mark, and that a restart drops it. Red on the R10 source, green on R14 (O2c). Counts updated in the header, P-T1 and section 11.
- **R16.** The mutation campaign was rerun for `bridge_alerts.py` on the R14 tree: M1-M7 with the same killers as before (M1 and M6 9, M2 8, M3 4, M4 1, M5 1, M7 2); M14 re-anchored on the new condition line; M15 now flips the field's default (R10's M15, the discard after a raise, no longer exists: the property it pinned, that a raise lifts the mark, is the default); M16 re-anchored on the new put-back line; M17 and M18 are new (compare and repr). 18 of 18 killed. M8-M13 not rerun: their files are unchanged.
- **R17.** The focused command was rerun on the R14 tree: 725 passed, 1 skipped, 79.9 s (the four new cases account for the difference from 721).
- **R18.** Not rerun: the rule (l) extension set (542 cases, R13's reason holds: no existing caller passes `held_key`, and BF-1017's suites, `test_bridge_alerts.py` and `test_ad580_alert_feedback.py` are in the focused command), probe P1 (`proactive.py` unchanged), and O1's red-on-base figures for T1-T18 (their text is unchanged; T19 on the base fails at its first `update_unposted` read, not executed).
- **R19. Dates and one more identifier (the orchestrator, before the repair build).** The Architect's session stamps its local date; the oracle and both revisions ran on 2026-12-19 (04:03Z to 05:51Z), so the dates of runs and revisions are 2026-12-19, UTC, like the trackers; the drafting and codebase-verification dates (2026-12-18) are the days those were done. The Builder's scan of the built test file found one hit that item 7 of section 10 did not name: the string `"_resolved"` in `_AD580_MAPS`, the name of an existing attribute of the service; item 7 now names it beside `resolve_alert`. No block changed.

**Probe P1 as run** (`G:\tmp\arch-probe-2075s3\test_p1_no_await.py`; `d:/ProbOS/.venv/Scripts/pytest.exe <file> -o pythonpath=<tree>/src -o addopts= -n 0 -q -s -p no:cacheprovider --rootdir G:/tmp/arch-probe-2075s3 --timeout=60`):

```python
"""Probe P1 (AD-1427 S3): no await between the hold and the alert check.

Run as a test (``pytest.exe <this file> -o pythonpath=<tree>/src -s``) or as a script
(``python.exe -I <this file> <tree>``). It reads the source; it imports nothing from probos.
"""
import ast
import importlib.util
import sys
from pathlib import Path


def measure(proactive: Path) -> dict:
    tree = ast.parse(proactive.read_text(encoding="utf-8"))

    def method(name):
        return next(n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef) and n.name == name)

    actions = method("_extract_and_execute_actions")
    hold = next(n.lineno for n in ast.walk(actions) if isinstance(n, ast.Attribute) and n.attr == "hold_from_divergence")
    emit = next(n for n in ast.walk(actions) if isinstance(n, ast.Await) and "_emit_divergence_bridge_alert" in ast.unparse(n))
    between = sorted(n.lineno for n in ast.walk(actions) if isinstance(n, ast.Await) and hold < n.lineno < emit.lineno)
    alert = method("_emit_divergence_bridge_alert")
    checks = [n.lineno for n in ast.walk(alert) if isinstance(n, ast.Attribute) and n.attr == "check_divergence"]
    first_await = min(n.lineno for n in ast.walk(alert) if isinstance(n, ast.Await))
    return {
        "file": str(proactive), "hold": hold, "emit": emit.lineno, "awaits_between": between,
        "checks": checks, "first_await": first_await,
    }


def test_p1_no_await_between_the_hold_and_the_alert_check() -> None:
    found = measure(Path(importlib.util.find_spec("probos.proactive").origin))
    print(found)
    assert found["awaits_between"] == [] and found["checks"] and max(found["checks"]) < found["first_await"]


if __name__ == "__main__":
    result = measure(Path(sys.argv[1], "src", "probos", "proactive.py"))
    print(result)
    assert result["awaits_between"] == [] and result["checks"] and max(result["checks"]) < result["first_await"]
```

**Batch with S2b2.** S3 changes `cognitive/divergence_conflicts.py` only by Section 2's property, inserted after `HeldReport.unchanged` (`:69-72`); it changes neither `tools/belief_conflicts_tool.py` nor `cognitive/open_conflicts.py`. If S2b2 also edits `divergence_conflicts.py`, the two blocks must not share lines 69-73; S3 carries its own property and S2b2 needs nothing from S3.

**The orchestrator, in the real build** (denied to the bridge): after the Builder, `git diff --stat` (expect three source files, one new test file of 368 lines, the S1 contract, `PROGRESS.md`, `DECISIONS.md`); `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` then `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check`; `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label ad-1427-s3` (expectations in section 7); `git diff --check`; P1 by either entry above; the sha256 of the four files if the campaign's byte-equality is to be recorded. No config reference, facade or profile regeneration (no field).
