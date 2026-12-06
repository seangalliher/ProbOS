# BF-1024 (#1958): a Bridge alert key marked done goes out again after its clean period

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-06 -- read-only consult (bf1017b), saved by the orchestrator
**Status:** Ready to build after the batch ahead of it is merged; re-verify the anchors in "Check again at build time".
**Number:** BF-1024 (#1958), already allocated. Slice S1 of the BF-1017/BF-1024 wave (S1 BF-1024; S2 key and standing rule, BF-1017; S3 thread ownership; gate 1 = S1+S2+S3; S4 persistence, its own gate).
**Dependencies:** AD-580 (suppression), BF-691/BF-712 (injected clock), BF-1009 (`is_suppressed`, `RecordsHistoryWatch`). None is changed in design.
**Estimated tests:** 1 changed test function (2 cases), 4 new test functions (6 cases), all in `tests/test_ad580_alert_feedback.py`.

---

## 1. Problem

`BridgeAlertService._should_emit` (`src/probos/bridge_alerts.py:125-140`) stamps `self._last_detected[dedup_key] = now` (:129) and then calls `self._is_suppressed(dedup_key)` (:131). For a key in `_resolved`, `_is_suppressed` measures `gap = now - last_det` (`now` is its own clock read, :152) with `last_det = self._last_detected.get(dedup_key, resolved_at)` (:169-172). After the stamp at :129 that gap is the interval between the two clock reads (:127 and :152): microseconds in a real run, zero for a test clock that stands still within a call. It is below the default period of 3600 s, so `gap < self._resolve_clean_period` (:173) holds and the call returns False. A key marked done with `resolve_alert` (:187-190) therefore stays held for the run through `_should_emit`. That contradicts `resolve_alert`'s docstring, "Re-fires only after a clean detection period" (:188). The 26 `self._should_emit(` call sites in `bridge_alerts.py` route the 16 `check_*` producers through this path.

The test that should catch it, `test_resolve_refires_after_clean_period` (`tests/test_ad580_alert_feedback.py:113-131`), asserts `_is_suppressed` and not `_should_emit`. Its docstring (:117-120) says that is because `_should_emit` stamps first.

## 2. Solution

Reorder `_should_emit`: ask `_is_suppressed`, stamp the detection whatever the answer, then return False if suppressed. The stamp still restarts the clean period on each detection, so detection inside the period keeps the key held (AD-580's continuous-detection rule, `test_resolve_continuous_detection_stays_suppressed`, :156-167). Reword one clause of the `is_suppressed` docstring (:205-207). Change one test and add four.

Rejected:
- Stamping only when not suppressed: a held key's detections would stop restarting the period.
- Anchoring the period at `max(resolved_at, last detection)`: `tests/test_bf1009_records_history_alert.py:397-416` pins a raise one clean period after the previous raise.
- Passing `now` into `_is_suppressed`: S2 changes `_is_suppressed`, and the two clock reads (:127, :152) do not affect a test clock.

## 3. Decisions

- **D1, check, then stamp.** Use the three lines from the issue. `_is_suppressed` is unchanged.
- **D2, one probe per service.** A `_should_emit` call stamps even when it returns False, so a second probe on one service measures its gap from the first probe. Tests probe each offset (29.0, 30.0 against a period of 30.0) on a fresh service through `_AROUND_THE_PERIOD`. `_Clock` starts at 1000.0, so `1030.0 - 1000.0 == 30.0` and the key is released at the period (`<` at :173).
- **D3, the gap counts from the last detection.** `last_det` can predate `resolved_at`. A key marked done after a quiet spell longer than `resolve_clean_period` is released by its next detection, which then meets the cooldown (D4). Before this BF, `_should_emit` held it, while `is_suppressed` (BF-1009) already released it. This is the meaning `resolve_alert`'s docstring states and the one `test_bf1009_records_history_alert.py:397-416` pins (detection at t0, marked done at t0+600, raised again at t0+3600). N2 pins it for `_should_emit`.
- **D4, the cooldown applies after a release.** The release deletes `_resolved[k]` (:177), and the call goes on to the cooldown on `_recent` (:133-135) as it does for a key never marked done: it returns False when `_recent` has the key and `_should_emit`'s own clock read (:127) is less than `cooldown_seconds` after that stamp. `_should_emit` and `_is_suppressed` each read the clock (:127, :152), `_is_suppressed` a moment after `_should_emit`. A key's `_recent` stamp is written in a call that writes its `_last_detected` stamp with the same read, so a key with a `_recent` stamp also has a `_last_detected` stamp that is not older, and a release measures the period from that stamp. The cooldown can therefore hold the call only if `cooldown_seconds` is greater than the period less the interval between the call's two reads. With the defaults (300 and 3600, `config_models/emergence.py:111,114`) that interval would have to exceed 3300 s. With a cooldown above the period the call can be held, and the key is then no longer marked done: N3 pins a cooldown of 60 s against a period of 30 s.
- **D5, BF-1009.** `is_suppressed`, `RecordsHistoryWatch` and BF-1009's D3 (the "D3, resolution and recurrence" bullet of its `DECISIONS.md` entry; line 406 at `dbd517d2`, line 441 at `3c9766dd`) are unchanged. The `is_suppressed` docstring's causal clause ("records a detection before it checks") is reworded. Its effect still holds for a producer that asks `_should_emit` on each recheck, while each gap that `_is_suppressed` measures stays below the clean period. The watch's recheck interval is 600 s (`records_history_watch.py:50`) against a 3600 s default period, so the watch keeps asking `is_suppressed` first.
- **D6, BF-1017.** This slice changes no dedup key, no thread and no line of `_is_suppressed`. S2 attaches its state to the release in `_is_suppressed`.

## Section 1: `src/probos/bridge_alerts.py`

### 1a. `_should_emit` (approximately :127-133)

SEARCH:
```python
        now = self._clock()
        # AD-580: Always track detection timestamp (independent of emission)
        self._last_detected[dedup_key] = now
        # AD-580: Check suppression before time-based dedup
        if self._is_suppressed(dedup_key):
            return False
        last = self._recent.get(dedup_key)
```
REPLACE:
```python
        now = self._clock()
        # AD-580: Check suppression before time-based dedup.
        # BF-1024: and before recording this detection, so a key marked done measures its clean
        # period from the previous detection. The stamp below is written whatever the answer.
        suppressed = self._is_suppressed(dedup_key)
        # AD-580: Always track detection timestamp (independent of emission)
        self._last_detected[dedup_key] = now
        if suppressed:
            return False
        last = self._recent.get(dedup_key)
```

### 1b. The `is_suppressed` docstring (approximately :205-208)

SEARCH:
```python
        Muted, dismissed, or resolved within the clean period. ``_should_emit`` records a detection before it
        checks, so a producer that asks it on every recheck of a lasting condition keeps a resolved key suppressed
        for as long as the condition lasts. A producer that keeps its own state (``RecordsHistoryWatch``) asks this
        first and calls its ``check_*`` only when the key would fire.
```
REPLACE:
```python
        Muted, dismissed, or resolved within the clean period. ``_should_emit`` records a detection on each call,
        suppressed or not, after it checks (BF-1024), so a producer that asks it on each recheck of a lasting
        condition keeps a resolved key suppressed for as long as each gap that ``_is_suppressed`` measures, from
        the previous detection, stays below ``resolve_clean_period``. A producer that keeps its own state
        (``RecordsHistoryWatch``) asks this first and calls its ``check_*`` only when the key would fire.
```

## Section 2: `tests/test_ad580_alert_feedback.py`

### 2a. The probe marker, after `_timed_service` (approximately :55-57)

SEARCH:
```python
def _timed_service(clock: _Clock, **kwargs) -> BridgeAlertService:
    """A service whose notion of time is the supplied clock."""
    return _make_service(clock=clock, **kwargs)
```
REPLACE:
```python
def _timed_service(clock: _Clock, **kwargs) -> BridgeAlertService:
    """A service whose notion of time is the supplied clock."""
    return _make_service(clock=clock, **kwargs)


# BF-1024: one probe per service. A ``_should_emit`` call records a detection even when it
# returns False, so a second probe on one service measures its gap from the first probe.
_AROUND_THE_PERIOD = pytest.mark.parametrize(
    ("offset", "fires"),
    [pytest.param(29.0, False, id="one_short"), pytest.param(30.0, True, id="at_period")],
)
```

### 2b. The changed test (approximately :113-131)

SEARCH:
```python
    def test_resolve_refires_after_clean_period(self):
        """Pattern gone for clean period, then recurs → fires.

        After resolve, if no detection occurs for resolve_clean_period, the
        resolved state is cleared.  _should_emit always counts as a detection
        (updates _last_detected before checking suppression), so we verify
        via _is_suppressed that the clean gap elapses when there are no
        detections.
        """
        bas = _timed_service(clock := _Clock(), resolve_clean_period=30.0)
        bas.resolve_alert("test:key")
        # Immediately after resolve, suppressed
        assert bas._is_suppressed("test:key") is True
        # Still suppressed one tick short of the clean period.
        clock.advance(29.0)
        assert bas._is_suppressed("test:key") is True
        # Clean period elapsed with NO detection -> no longer suppressed
        clock.advance(2.0)
        assert bas._is_suppressed("test:key") is False
```
REPLACE:
```python
    @_AROUND_THE_PERIOD
    def test_resolve_refires_after_clean_period(self, offset, fires):
        """BF-1024: the first detection a clean period after the key was marked done goes out.

        The key had no detection before it was marked done, so the gap is measured from the
        marking. ``_should_emit`` itself is asserted, and the release clears the mark.
        """
        clock = _Clock()
        bas = _timed_service(clock, resolve_clean_period=30.0)
        bas.resolve_alert("test:key")
        clock.advance(offset)
        assert bas._should_emit("test:key") is fires
        assert ("test:key" in bas._resolved) is not fires
```

### 2c. The new class, at the end of the file (after approximately :368)

SEARCH:
```python
        matches = bas.find_matching_keys("foo")
        # Exact match returns single element
        assert matches == ["foo"]
```
REPLACE:
```python
        matches = bas.find_matching_keys("foo")
        # Exact match returns single element
        assert matches == ["foo"]


# ---------------------------------------------------------------------------
# TestMarkedDoneKeyGoesOutAgain (4 tests) -- BF-1024
# ---------------------------------------------------------------------------

class TestMarkedDoneKeyGoesOutAgain:
    """BF-1024: ``_should_emit`` checks suppression before it records the detection."""

    @_AROUND_THE_PERIOD
    def test_gap_counts_from_the_last_suppressed_detection(self, offset, fires):
        """A held detection restarts the clean period; the next one a period later goes out."""
        clock = _Clock()
        bas = _timed_service(clock, resolve_clean_period=30.0)
        bas.resolve_alert("test:key")
        clock.advance(10.0)
        assert bas._should_emit("test:key") is False
        clock.advance(offset)
        assert bas._should_emit("test:key") is fires

    def test_marked_done_after_a_quiet_spell_goes_out_on_next_detection(self):
        """Decision D3: the gap counts from the last detection, which may predate the marking."""
        clock = _Clock()
        bas = _timed_service(clock, resolve_clean_period=30.0)
        assert bas._should_emit("test:key") is True
        clock.advance(100.0)
        bas.resolve_alert("test:key")
        clock.advance(1.0)
        assert bas._should_emit("test:key") is True
        assert "test:key" not in bas._resolved

    def test_released_key_still_meets_the_cooldown(self):
        """Decision D4: the detection that releases a key still meets the cooldown (60 s here, the period 30 s)."""
        clock = _Clock()
        bas = _timed_service(clock, cooldown_seconds=60.0, resolve_clean_period=30.0)
        assert bas._should_emit("test:key") is True
        bas.resolve_alert("test:key")
        clock.advance(30.0)
        assert bas._should_emit("test:key") is False
        assert "test:key" not in bas._resolved
        clock.advance(30.0)
        assert bas._should_emit("test:key") is True

    @_AROUND_THE_PERIOD
    def test_producer_alert_goes_out_again_after_clean_period(self, offset, fires):
        """A real producer (Night Orders escalation) raises the key again a clean period after it was marked done."""
        clock = _Clock()
        bas = _timed_service(clock, resolve_clean_period=30.0)
        details = {"build_id": "b1"}
        first = bas.check_night_orders_escalation("build_failure", details)
        assert first is not None
        bas.resolve_alert(first.dedup_key)
        clock.advance(offset)
        again = bas.check_night_orders_escalation("build_failure", details)
        assert (None if again is None else again.dedup_key) == (first.dedup_key if fires else None)
```

## Section 3: Tests

### 3.1 Test ids and their result on the base source (B1)

Prefix `tests/test_ad580_alert_feedback.py::`. B1 = Section 2 applied, Section 1 not applied.

| Id | Kind | On the base source |
|---|---|---|
| C1 `TestAlertResolve::test_resolve_refires_after_clean_period[one_short]` | changed, control | pass |
| C2 `TestAlertResolve::test_resolve_refires_after_clean_period[at_period]` | changed | AssertionError at `assert bas._should_emit("test:key") is fires` (False is True) |
| N1a `TestMarkedDoneKeyGoesOutAgain::test_gap_counts_from_the_last_suppressed_detection[one_short]` | new, control | pass |
| N1b `...::test_gap_counts_from_the_last_suppressed_detection[at_period]` | new | AssertionError at the second `_should_emit` (False is True) |
| N2 `...::test_marked_done_after_a_quiet_spell_goes_out_on_next_detection` | new | AssertionError at the second `_should_emit` (False is True) |
| N3 `...::test_released_key_still_meets_the_cooldown` | new | AssertionError at the first `"test:key" not in bas._resolved` |
| P1 `...::test_producer_alert_goes_out_again_after_clean_period[one_short]` | new, control | pass |
| P2 `...::test_producer_alert_goes_out_again_after_clean_period[at_period]` | new | AssertionError at the last assert (None == 'night_orders:build_failure:b1') |

Expected B1 result: 5 failed, 3 passed.

### 3.2 Pinned unchanged and green after the edit

In `tests/test_ad580_alert_feedback.py`: `test_resolve_suppresses_alert` (:107), `test_resolve_no_refire_during_clean_period` (:133), `test_resolve_tracks_last_detected` (:142), `test_resolve_continuous_detection_stays_suppressed` (:156), `TestAlertDismiss`, `TestAlertMute`, `TestAlertListSuppressed`, `TestAlertDetectionTracking`, `TestAlertAPI` and `TestAlertPatternMatching`. In `tests/test_bf1009_records_history_alert.py`: `test_a_recurrence_waits_out_the_clean_period_then_is_raised_again` (:397-416) and `test_is_suppressed_answers_without_recording_a_detection` (:673-682).

### 3.3 Builder commands (PowerShell, from the worktree root)

B1 (after Section 2, before Section 1):
```
d:/ProbOS/.venv/Scripts/python.exe -m pytest "tests/test_ad580_alert_feedback.py::TestAlertResolve::test_resolve_refires_after_clean_period" "tests/test_ad580_alert_feedback.py::TestMarkedDoneKeyGoesOutAgain" -q -p no:randomly
```
Focused (after Section 1):
```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad580_alert_feedback.py tests/test_bf1009_records_history_alert.py tests/test_bridge_alerts.py tests/test_ad1270_night_orders_delivery.py tests/test_ad583f_observable_state.py tests/test_ad583g_source_tracing.py tests/test_social_verification.py -q -p no:randomly
```

### 3.4 Tests changed knowingly (for the PR)

`tests/test_ad580_alert_feedback.py::TestAlertResolve::test_resolve_refires_after_clean_period` asserted `_is_suppressed`, because `_should_emit` stamped the detection before its check. It now asserts that `_should_emit` returns True at the clean period and False one second before it, on one service per probe, and that the release clears `_resolved`.

## Section 4: Trackers

- **PROGRESS.md**: a new head above the current line 3. Its first 120 characters must not contain shipped, closed, landed or staged.
  ```
  **BF-1024 (<date>), #1958 -- open: a Bridge alert key marked done goes out again on its first detection a clean period after the last one, unless its cooldown holds it.**
  - **The change.** `BridgeAlertService._should_emit` asks whether the key is suppressed, then records the detection, then returns. It recorded first, so the clean-period gap was only the interval between the call's two clock reads, and a key marked done stayed held for the run through `_should_emit`.
  - **Unchanged.** Detection inside the clean period keeps the key held. Dismiss, mute and the cooldown behave as before. `is_suppressed` and BF-1009's watch are unchanged; one clause of the `is_suppressed` docstring is reworded.
  - **Tests.** `tests/test_ad580_alert_feedback.py`: `test_resolve_refires_after_clean_period` asserts the emission at the period and not one second before (changed knowingly); `TestMarkedDoneKeyGoesOutAgain` adds four tests, one through `check_night_orders_escalation`.
  - **Next.** S2 (BF-1017). Contract `prompts/bf-1024-resolved-key-refires.md`.
  ```
- **DECISIONS.md**: above the first `### ` heading (`:13` at this head):
  ```
  ### #1958 -- BF-1024: a Bridge alert key marked done goes out again after its clean period (<date>, #1958)

  - *Scope.* `bridge_alerts.py`: `_should_emit` asks `_is_suppressed` before it records the detection, and one clause of the `is_suppressed` docstring. Tests in `tests/test_ad580_alert_feedback.py`. Contract `prompts/bf-1024-resolved-key-refires.md`.
  - *D1, check, then stamp.* The stamp is written whatever the answer, so detection inside the clean period restarts it. Rejected: stamping only when not suppressed; anchoring the period at the later of the marking and the last detection, against which `test_bf1009_records_history_alert.py:397-416` pins.
  - *D3, the gap counts from the last detection.* A key marked done after a quiet spell longer than `resolve_clean_period` is released by its next detection, as `is_suppressed` (BF-1009) answers. The cooldown then applies (D4).
  - *D4, the cooldown applies after a release.* The release clears the marked-done state and the call goes on to the cooldown on `_recent` as for a key never marked done, measured from the call's first clock read. A key's `_recent` stamp is not newer than its last detection's, so the cooldown can hold the call only if `cooldown_seconds` exceeds the clean period less the interval between the call's two clock reads: with the defaults (300 and 3600) only if those reads are more than 3300 s apart, and with a cooldown above the period it can (a test pins 60 s against 30 s).
  - *BF-1009.* `is_suppressed`, `RecordsHistoryWatch` and BF-1009's D3 are unchanged; the watch still asks `is_suppressed` first (its 600 s recheck is shorter than the period). BF-1009's "Found, not changed" item is this BF.
  - *Supersedes.* AD-580's design note on where `_should_emit` records the detection (`decisions-era-4-evolution.md:3118`); that record is not edited.
  - *Reversal.* Revert the commit.
  ```
- **roadmap.md**: no row. The issue is the tracker.
- **Ledger pair.** Run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` (not `--online`) after the tracker edits. Expected: `ad-ledger-snapshot.json` changes its `git` header; `open-ads-report.md` may gain BF-1024 as allocated-open. If BF-1024 shows as shipped, change the tracker text, not the generator.
- **Commit subject** (the orchestrator commits): `#1958: a Bridge alert key marked done goes out again after its clean period`. It has no AD- or BF- token. ASCII.
- **PR text** (the wave PR, gate 1): the 3.4 paragraph, then: "BF-1009: `is_suppressed` and `RecordsHistoryWatch` are unchanged; one clause of the `is_suppressed` docstring is reworded. BF-1017: this slice changes no dedup key, no thread and no line of `_is_suppressed`." The PR body cites #1958 with `Refs`. Marking #1958 done is the orchestrator's step after gate 1, against the issue's acceptance list.

## What This Does NOT Change

- `_is_suppressed`, `is_suppressed`'s code, `list_suppressed`, `find_matching_keys`, `dismiss_alert`, `resolve_alert`, `mute_alert`, `unmute_alert`, the cooldown and the prune in `_should_emit`.
- The 16 `check_*` producers, their dedup keys, `RecordsHistoryWatch`, `commands_alert.py`, `routers/system.py`.
- Persistence of suppression state (S4), keys and threads (S2, S3).
- Config fields, events, standing orders. The records `DECISIONS.md:411`, `PROGRESS.md:245`, `decisions-era-4-evolution.md:3118`, `prompts/bf-1009-records-history-alert.md` and `prompts/archive/ad-580-alert-resolution-feedback.md:71` (line numbers at `dbd517d2`; the two tracker files have grown since) are left as written.

## Acceptance Criteria

1. A key marked done goes out through `_should_emit` on the first detection after a gap of `resolve_clean_period` once its cooldown has passed, and is held one second before it (C1, C2, N1a, N1b).
2. `test_resolve_continuous_detection_stays_suppressed` is unchanged and green.
3. The dismiss, mute and cooldown tests are unchanged and green.
4. `test_resolve_refires_after_clean_period` asserts the emission, and the PR names the change (3.4).
5. The PR states the BF-1009 and BF-1017 positions (Section 4).
6. A real producer raises the key again after the period and not before (P1, P2). B1 holds (5 failed, 3 passed). Mutants M1 to M7 are killed. The 3.3 focused command passes.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## Verified Against Codebase (2026-12-06, HEAD `dbd517d2`, tree `41fce93f` = origin/main `686be13b` tree)

```
Read src/probos/bridge_alerts.py:60-259, :392-424, :587-615
  92    _clock: Callable[[], float] = staticmethod(time.monotonic)
  96-99 cooldown_seconds: float = 300 ... resolve_clean_period: float = 3600.0
  125   def _should_emit(self, dedup_key: str) -> bool:
  127   now = self._clock()
  128   # AD-580: Always track detection timestamp (independent of emission)
  129   self._last_detected[dedup_key] = now
  130   # AD-580: Check suppression before time-based dedup
  131-132 if self._is_suppressed(dedup_key): return False
  133-135 last = self._recent.get(dedup_key) ... < self._cooldown: return False
  150   def _is_suppressed(self, dedup_key: str) -> bool:
  152   now = self._clock()
  164   del self._dismissed[dedup_key]
  169   last_det = self._last_detected.get(dedup_key, resolved_at)
  173   if gap < self._resolve_clean_period:
  177   del self._resolved[dedup_key]
  188   """Mark an alert as resolved. Re-fires only after a clean detection period."""
  205-208 is_suppressed docstring (the 1b SEARCH text)
  403   key = f"night_orders:{trigger}:{subject}" if subject else f"night_orders:{trigger}"
  404   if not self._should_emit(key):
Grep "self\._should_emit\(" src/probos/bridge_alerts.py -> 26
Grep "def check_" src/probos/bridge_alerts.py -> 16 (:260 ... :913)
Grep "resolve_alert\(" src -> commands_alert.py:90,96; records_history_watch.py:227; routers/system.py:813
Read src/probos/records_history_watch.py:50 RECHECK_INTERVAL_S = 600.0; :201 is_suppressed before :203 check_records_history
Grep resolve_clean_period|cooldown_seconds src/probos/config_models/emergence.py -> :111 300, :114 3600.0
Read tests/test_ad580_alert_feedback.py:1-368 (helpers :20-57; tests :107-167; header :101 "(5 tests)"; last line :368)
Read tests/test_bf1009_records_history_alert.py:397-416, :673-682
Grep "__new__\(BridgeAlertService\)" tests -> test_ad583f:260, test_ad583g:286, test_social_verification:496,522
Grep BridgeAlertService\( tests -> 14 files (test_bridge_alerts.py 25, test_ad1270_night_orders_delivery.py 3, ...)
Grep check_night_orders_escalation tests -> test_ad1270_night_orders_delivery.py only
Anchors, each found once:
  "# AD-580: Always track detection timestamp (independent of emission)" -> bridge_alerts.py:128
  "records a detection before it" (src, tests) -> bridge_alerts.py:205
  "def _timed_service" -> test_ad580_alert_feedback.py:55
  "def test_resolve_refires_after_clean_period" -> test_ad580_alert_feedback.py:113
  'assert matches == ["foo"]' -> test_ad580_alert_feedback.py:368
Read DECISIONS.md:13 (first ### heading), :406 (BF-1009 D3), :411 (found, not changed)
Read PROGRESS.md:3 (current head)
gh issue view 1958 -> OPEN, title "BF-1024: a Bridge alert key marked done is never raised again ..."
```

## Absence Verified (2026-12-06)

```
CLAIM: _is_suppressed reads _last_detected at one line
RUN:   Grep "_last_detected" src/probos/bridge_alerts.py
FOUND: :123, :129, :169, :226, :250
HOLDS: yes -- inside :150-179 only :169

CLAIM: no test writes _resolved[...] or _last_detected[...] directly
RUN:   Grep "_resolved\[|_last_detected\[" tests
FOUND: none
HOLDS: yes

CLAIM: two test files call resolve_alert
RUN:   Grep "resolve_alert\(" tests
FOUND: test_ad580_alert_feedback.py:110,123,136,146,160,213; test_bf1009_records_history_alert.py:676
HOLDS: yes

CLAIM: the alert command and the API carry no text about a re-raise
RUN:   Grep "clean|re-?fire|recur" commands_alert.py, routers/system.py
FOUND: none
HOLDS: yes

CLAIM: roadmap.md has no BF-1024 row
RUN:   Grep "BF-10(09|15|17|23)\b" docs/development/roadmap.md; Grep "BF-1024|#1958" *.md,*.json,*.py
FOUND: none in roadmap; one hit at prompts/bf-1009-records-history-alert.md:2654
HOLDS: yes
```

## Check again at build time

Re-run the five anchor greps above, `Grep "_last_detected" src/probos/bridge_alerts.py`, `Grep "self\._should_emit\(" src/probos/bridge_alerts.py`, the DECISIONS.md first `### ` heading and PROGRESS.md line 3. If `_is_suppressed` (:150-179) or `_should_emit` (:125-140) differs from the text quoted here, stop and return to the Architect.

**Rechecked by the orchestrator at build time (2026-12-06, HEAD `3c9766dd`, main after pull request #2086).** `src/probos/bridge_alerts.py` and `tests/test_ad580_alert_feedback.py` have the same git blobs as at `686be13b` (`7a324772...` for the source), so the quoted text is unchanged. `self._should_emit(` still occurs 26 times and `_last_detected` on lines 123, 129, 169, 226 and 250. The five SEARCH blocks of Sections 1 and 2 each match exactly once (checked by script against `3c9766dd`; both files parse after the replacement). DECISIONS.md's first `### ` heading is still on line 13 (now the BF-1016 slice 2 entry, with slice 1's below it), and PROGRESS.md line 3 is the BF-1016 slice 2 head, so the Section 4 inserts go above those lines as written. The three callers of `resolve_alert` in `src` are `commands_alert.py`, `routers/system.py` and `records_history_watch.py:227`, not two as the issue says (recorded on #1958).

## Prior Art and Blind Spots

- Prior art: the issue's acceptance list and the Alertmanager notes of consult bf1017a. No new research was done; this is ProbOS plumbing.
- Blind spots, recorded:
  - A producer that detects less often than once per clean period while its condition lasts gets D3's release on each detection.
  - Suppression state is in memory until S4.
  - Two clock reads (:127, :152): the stamp uses the first and the gap the second, so a gap within microseconds of the period can fall on either side of it.

## Review amendments (2026-12-06)

**Round 1.** One P3 finding, text only, ordinary reach, no size finding. The `is_suppressed` docstring said that rechecks "at an interval shorter than `resolve_clean_period`" keep a marked-done key suppressed, and D4 said that with `cooldown_seconds <= resolve_clean_period` the cooldown has expired by the release. Both assumed one clock read. `_should_emit` reads the clock first and `_is_suppressed` a moment later, and the release gap uses the later read: with detection stamps 29.9999995 s apart and a period of 30 s, the key is released; with a cooldown of 30 s the first detection after that release is held by the cooldown (checked by an injected clock that advances 1 microsecond per read). The docstring now says "as long as each gap that `_is_suppressed` measures, from the previous detection, stays below `resolve_clean_period`", and Section 1b's REPLACE text equals it. D4, the D5 effect sentence and the DECISIONS line were reworded, and the producer count was corrected from 17 to 16 in the Problem paragraph and in What This Does NOT Change (`bridge_alerts.py` has 16 `check_*` methods holding the 26 call sites, counted by AST). `_should_emit` and D1 are unchanged.

**Round 2.** Three P3 findings, text only, ordinary reach, no size finding. (1) The Section 4 DECISIONS template still held round 1's D4 text, and the Problem paragraph, the PROGRESS template and `PROGRESS.md` said the clean-period gap "is 0" or "read 0". That holds for a test clock that stands still within a call; a clock that advances 1 microsecond per read gives 1 microsecond. They now say the gap is the interval between the call's two clock reads. (2) D4 and the DECISIONS line said that a cooldown above the period holds the first detection after a release, or that the defaults let the cooldown expire, without the bound that the two reads set: with a cooldown of 60 s, a period of 30 s and the first detection 61 s after the last, the key is released and emitted. D4 now states the rule and the bound (with the defaults, the two reads would have to be more than 3300 s apart), the tracker texts follow it, acceptance criterion 1 and the PROGRESS head name the cooldown, and N3's docstring names its own case (a docstring-only change to the test file; the REPLACE text in Section 2c equals it). (3) The Verified transcript gave 17 for `grep "def check_"`; it gives 16 at `3c9766dd` and at `dbd517d2`. No executable line changed in either round.
