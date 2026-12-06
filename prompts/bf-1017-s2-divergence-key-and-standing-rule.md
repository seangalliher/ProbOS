# BF-1017 S2 (#1909): one standing divergence advisory per agent set and topic, in memory

**Drafted by:** claude-architect (Claude Code, Opus 5.5), 2026-12-06 -- read-only consult (bf1017c), saved by the orchestrator
**Status:** Ready to build on S1 (`36d19cfb`). Re-verify the anchors in "Check again at build time" against S1's final head.
**Number:** BF-1017 (#1909), already allocated. No new number. Slice S2 of the BF-1017/BF-1024 wave (S1 BF-1024; S2 this; S3 thread ownership; gate 1 = S1+S2+S3; S4 persistence, its own gate). S2 reaches main with S3, not before (D7).
**Dependencies:** S1 (`_should_emit` checks, then stamps), AD-580, BF-124, BF-691/BF-712 (injected clock).
**Estimated tests:** 1 new file, 14 functions (17 cases). Pins changed knowingly in 3 files.

---

## 1. Problem

`check_divergence` (`src/probos/bridge_alerts.py:713-745`) keys on the first two sorted agents and the topic (`:725-726`). It raises whenever `_should_emit` passes the 300 s cooldown (`:728`; `_should_emit` `:125-143`). On 2026-11-28 one disagreement on `episodic-count-reconciliation` became 11 All Hands advisories in five hours (#1909, body table). Similarity ran 0.12 to 0.20 and the agents did not change. The three-agent row (18:18, Anvil, Keiko, Meridian) shared the Anvil:Keiko key.

## 2. Solution

- Key on the full sorted agent set (D2).
- After `_should_emit` passes a detection, consult a standing record per key. That detection raises again when the record lapsed (its previous such detection is at least the standing period old), the similarity moved more than a band from the last raise, the department set changed, or the standing period passed since the last raise. Otherwise it is held (D3).
- `resolve_alert` drops the key's record.
- Add two config fields, constructor parameters and their wiring.
- Until S3 an update goes out as a new alert whose detail ends with an `[update: ...]` note.

Rejected:
- A split of `_should_emit` into a gate and a commit: it would touch S1's region and the 25 other callers.
- Grouping keys by overlap, or keying on the topic alone (bf1017a D2).
- A hash of each note, or fixed similarity buckets (bf1017a D3).
- Carrying `thread_id` in S2, which nothing would read until S3.
- Pruning lapsed records, deferred to S4 (D8).

## 3. Decisions

- **D1, composition.** `check_divergence` calls `self._should_emit(key)`. On False it returns `[]`. On True it reads `now = self._clock()` and consults the record. `_should_emit` and `_is_suppressed` are unchanged. `_recent` is stamped on the calls where the base stamps it, so S1's D4 stands.
- **D2, key.** `":".join(sorted(set(agents))) if len(agents) >= 2 else "unknown"`. For two distinct agents the key equals BF-124's (`:725`).
- **D3, the rule** (`_DivergenceStanding.raise_reason`, in this order):
  1. Lapse: `now - last_detected >= standing_period` returns "new".
  2. Band: `abs(similarity - similarity_at_last_raise) > band` returns "similarity".
  3. Departments: the sorted department tuple differs, returns "departments".
  4. Standing: `now - raised_at >= standing_period` returns "standing".
  5. Otherwise None.

  `last_detected` is the time of the last detection that reached the rule (D4). A detection that `_should_emit` stops, by AD-580's checks or the cooldown, does not reach the rule and does not restart the lapse; the cooldown spaces the detections that reach it. At the first detection that reaches the rule at least the standing period after the last raise, the rule raises, with reason 4 unless 1, 2 or 3 holds first.
- **D4, a raise.** It writes a new record with this detection's similarity, department tuple and `now` as `raised_at` and `last_detected`. A held detection sets `last_detected = now` and calls neither `_record` nor `BridgeAlert`.
- **D5, trigger (c) stays.** A match's department is its entry's frontmatter (`records_store.py:1379`, `:1395`) and the anchor's is a parameter (`:1495`), so one agent set can carry two department sets.
- **D6, the end of a record.** `resolve_alert` pops the key's record. Between marking done and the release, `_is_suppressed` holds every detection, so the next raise after a release is "new". Dismissal and its expiry, mute and unmute leave the record alone.
- **D7, the record precedes delivery.** `_emit_divergence_bridge_alert` (`proactive.py:4140-4145`) ignores the bool that `deliver_bridge_alert` returns. A failed post therefore holds the key until a trigger. S3 reports the post's outcome back to the record (consult bf1017d). S2 is pushed with S3.
- **D8, growth.** `_divergence_standing` grows by distinct keys, as AD-580's `_last_detected` does. S4 prunes lapsed records when it saves.
- **D9, test doubles.** The `__new__` doubles and `_bare` do not reach `check_divergence` or `resolve_alert` (Absence Verified). No class-level default is added.

## Section 1: `src/probos/bridge_alerts.py`

### 1a. The record, after `_score_text` (approximately :51-54)

SEARCH:
```python
def _score_text(value: Any) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{value:.2f}"
    return "?"
```
REPLACE:
```python
def _score_text(value: Any) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{value:.2f}"
    return "?"


@dataclass
class _DivergenceStanding:
    """BF-1017 (#1909): the standing advisory of one divergence key, in memory (S4 persists it).

    Times are the service clock's. ``departments``, ``similarity`` and ``raised_at`` are those of the last raise;
    ``last_detected`` is the last detection that reached the rule.
    """

    departments: tuple[str, ...]
    similarity: float
    raised_at: float
    last_detected: float

    def raise_reason(
        self, now: float, similarity: float, departments: tuple[str, ...], band: float, standing_period: float
    ) -> str | None:
        """Why a detection past the cooldown raises again, or None to hold it (BF-1017 D3)."""
        if now - self.last_detected >= standing_period:
            return "new"
        if abs(similarity - self.similarity) > band:
            return "similarity"
        if departments != self.departments:
            return "departments"
        if now - self.raised_at >= standing_period:
            return "standing"
        return None

    def update_note(self, reason: str) -> str:
        """The clause an update's detail ends with; empty for a new advisory."""
        if reason == "similarity":
            return f" [update: similarity was {self.similarity:.2f} at the last raise]"
        if reason == "departments":
            return f" [update: departments were {', '.join(self.departments)}]"
        if reason == "standing":
            return " [update: still standing]"
        return ""
```

### 1b. Constructor parameters (approximately :100-103)

SEARCH:
```python
        default_dismiss_duration: float = 14400.0,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
```
REPLACE:
```python
        default_dismiss_duration: float = 14400.0,
        *,
        clock: Callable[[], float] = time.monotonic,
        divergence_similarity_band: float = 0.15,
        divergence_standing_period: float = 86400.0,
    ) -> None:
```

### 1c. Constructor state (approximately :122-123)

SEARCH:
```python
        self._muted: set[str] = set()            # permanently muted keys
        self._last_detected: dict[str, float] = {}  # dedup_key -> last detection monotonic timestamp
```
REPLACE:
```python
        self._muted: set[str] = set()            # permanently muted keys
        self._last_detected: dict[str, float] = {}  # dedup_key -> last detection monotonic timestamp

        # BF-1017 (#1909): one standing divergence advisory per key (check_divergence; resolve_alert ends it).
        self._divergence_band = divergence_similarity_band
        self._divergence_standing_period = divergence_standing_period
        self._divergence_standing: dict[str, _DivergenceStanding] = {}
```

### 1d. `resolve_alert` (approximately :192-193)

SEARCH:
```python
        self._resolved[dedup_key] = self._clock()
        logger.info("Alert resolved: %s", dedup_key)
```
REPLACE:
```python
        self._resolved[dedup_key] = self._clock()
        # BF-1017: a key marked done loses its standing divergence advisory; its next raise opens a new one.
        self._divergence_standing.pop(dedup_key, None)
        logger.info("Alert resolved: %s", dedup_key)
```

### 1e. `check_divergence` (approximately :725-744; the BF-124 comment above it and `return alerts` below it stay)

SEARCH:
```python
        _pair = ":".join(sorted(agents[:2])) if len(agents) >= 2 else "unknown"
        key = f"divergence:{_pair}:{topic}"

        if self._should_emit(key):
            a = BridgeAlert(
                id=str(uuid.uuid4()),
                severity=AlertSeverity.ADVISORY,
                source="notebook_monitor",
                alert_type="divergence_detected",
                title="Cross-Department Divergence",
                detail=(
                    f"{', '.join(agents)} from {', '.join(departments)} "
                    f"reached different conclusions on {topic} "
                    f"(similarity={similarity:.2f})"
                ),
                department=None,
                dedup_key=key,
            )
            self._record(a)
            alerts.append(a)
```
REPLACE:
```python
        # BF-1017 (#1909, D2): the key names every agent of the detection. For two agents it is BF-124's key.
        _agents = ":".join(sorted(set(agents))) if len(agents) >= 2 else "unknown"
        key = f"divergence:{_agents}:{topic}"

        if not self._should_emit(key):
            return alerts
        # BF-1017 (D3): past AD-580 and the cooldown, a key with a standing record raises again for a reason.
        now = self._clock()
        depts = tuple(sorted(set(departments)))
        detail = (
            f"{', '.join(agents)} from {', '.join(departments)} "
            f"reached different conclusions on {topic} "
            f"(similarity={similarity:.2f})"
        )
        record = self._divergence_standing.get(key)
        if record is not None:
            reason = record.raise_reason(
                now, similarity, depts, self._divergence_band, self._divergence_standing_period
            )
            if reason is None:
                record.last_detected = now
                return alerts
            detail += record.update_note(reason)
        self._divergence_standing[key] = _DivergenceStanding(
            departments=depts, similarity=similarity, raised_at=now, last_detected=now
        )
        a = BridgeAlert(
            id=str(uuid.uuid4()),
            severity=AlertSeverity.ADVISORY,
            source="notebook_monitor",
            alert_type="divergence_detected",
            title="Cross-Department Divergence",
            detail=detail,
            department=None,
            dedup_key=key,
        )
        self._record(a)
        alerts.append(a)
```

## Section 2: `src/probos/config_models/emergence.py` (approximately :114-115)

SEARCH:
```python
    resolve_clean_period: float = 3600.0       # AD-580: seconds before resolved alert can re-fire
    default_dismiss_duration: float = 14400.0  # AD-580: default dismiss duration (4 hours)
```
REPLACE:
```python
    resolve_clean_period: float = 3600.0       # AD-580: seconds before resolved alert can re-fire
    default_dismiss_duration: float = 14400.0  # AD-580: default dismiss duration (4 hours)
    # BF-1017 (#1909): one standing divergence advisory per key (bridge_alerts.check_divergence).
    divergence_similarity_band: float = Field(
        default=0.15,
        gt=0.0,
        le=1.0,
        description="BF-1017: a standing divergence key raises again when its similarity moves more than this "
        "from the similarity at its last raise",
    )
    divergence_standing_period: float = Field(
        default=86400.0,
        gt=0.0,
        description="BF-1017: seconds. The standing rule sees a detection only after AD-580's checks and the cooldown "
        "have passed it. A key raises again at the first such detection at least this long after its last raise; if "
        "its previous such detection is also at least this old, the raise opens a new advisory",
    )
```

## Section 3: `src/probos/startup/communication.py` (approximately :632-634)

SEARCH:
```python
            default_dismiss_duration=config.bridge_alerts.default_dismiss_duration,
        )
        logger.info("bridge-alerts started")
```
REPLACE:
```python
            default_dismiss_duration=config.bridge_alerts.default_dismiss_duration,
            divergence_similarity_band=config.bridge_alerts.divergence_similarity_band,
            divergence_standing_period=config.bridge_alerts.divergence_standing_period,
        )
        logger.info("bridge-alerts started")
```

## Section 4: `config/system.yaml` (approximately :940-942)

SEARCH:
```yaml
  resolve_clean_period: 3600.0
  default_dismiss_duration: 14400.0
firewall:
```
REPLACE:
```yaml
  resolve_clean_period: 3600.0
  default_dismiss_duration: 14400.0
  divergence_similarity_band: 0.15
  divergence_standing_period: 86400.0
firewall:
```

## Section 5: generated files (run, do not edit by hand)

From the worktree root, after Sections 1-4:
```
d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_config_reference.py
d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_config_facade.py --update-baseline
```
- **`docs/development/config-reference.md`.** Two rows are added under `## bridge_alerts`.
- **`docs/development/config-facade-baseline.yaml`.** Expect the two field rows under `BridgeAlertConfig` and the lines that the two fields move. Report any hunk that names another model.

## Section 6: `tests/test_bf1017_divergence_standing.py` (new file)

```python
"""BF-1017 S2 (#1909): one standing divergence advisory per agent set and topic.

The key names every agent of a detection. Past AD-580 and the cooldown, a key with a standing record raises
again when its similarity moved more than the band from the last raise, its department set changed, or the
standing period passed since the last raise. A record whose previous detection past AD-580 and the cooldown is at
least the standing period old lapses, and ``resolve_alert`` drops it.
"""

from __future__ import annotations

import inspect
from types import SimpleNamespace
from typing import Any

import pytest

from probos.bridge_alerts import BridgeAlert, BridgeAlertService
from probos.config import BridgeAlertConfig

TOPIC = "episodic-count-reconciliation"
DEPARTMENT = {"Anvil": "engineering", "Keiko": "operations", "Meridian": "science"}  # test values
KEY_AK = f"divergence:Anvil:Keiko:{TOPIC}"
KEY_AM = f"divergence:Anvil:Meridian:{TOPIC}"
KEY_AKM = f"divergence:Anvil:Keiko:Meridian:{TOPIC}"

# The 11 rows of #1909: (seconds after 15:53 MST, agents, similarity).
ROWS_1909: list[tuple[float, tuple[str, ...], float]] = [
    (0.0, ("Anvil", "Keiko"), 0.13),
    (480.0, ("Anvil", "Keiko"), 0.12),
    (2520.0, ("Anvil", "Meridian"), 0.15),
    (5580.0, ("Anvil", "Keiko"), 0.16),
    (7800.0, ("Anvil", "Keiko"), 0.14),
    (8700.0, ("Anvil", "Keiko", "Meridian"), 0.14),
    (9900.0, ("Anvil", "Keiko"), 0.13),
    (12540.0, ("Anvil", "Keiko"), 0.20),
    (14040.0, ("Anvil", "Keiko"), 0.17),
    (17340.0, ("Anvil", "Keiko"), 0.15),
    (17700.0, ("Anvil", "Keiko"), 0.16),
]
RAISED_1909 = [(0, KEY_AK), (2, KEY_AM), (5, KEY_AKM)]  # (row index, key)


class _Clock:
    """A clock the test advances (the BF-691/BF-712 pattern of tests/test_ad580_alert_feedback.py)."""

    def __init__(self, start: float = 1_000.0) -> None:
        self._now = float(start)

    def __call__(self) -> float:
        return self._now

    def advance(self, seconds: float) -> None:
        self._now += float(seconds)


class _CountingRouter:
    """Stands for WardRoomRouter.deliver_bridge_alert; the real router's seam is S3's."""

    def __init__(self) -> None:
        self.delivered: list[BridgeAlert] = []

    async def deliver_bridge_alert(self, alert: BridgeAlert) -> bool:
        self.delivered.append(alert)
        return True


def _detection(
    agents: tuple[str, ...], similarity: float, departments: list[str] | None = None
) -> dict[str, Any]:
    depts = departments if departments is not None else sorted({DEPARTMENT[a] for a in agents})
    return {
        "divergence_detected": True,
        "divergence_topic": TOPIC,
        "divergence_agents": list(agents),
        "divergence_departments": depts,
        "divergence_similarity": similarity,
    }


def _service(clock: _Clock, **kwargs: Any) -> BridgeAlertService:
    kwargs.setdefault("cooldown_seconds", 1.0)
    return BridgeAlertService(clock=clock, **kwargs)


def _check(svc: BridgeAlertService, similarity: float = 0.13) -> list[BridgeAlert]:
    return svc.check_divergence(_detection(("Anvil", "Keiko"), similarity))


def test_two_agent_key_is_the_bf124_pair_key() -> None:
    svc = _service(_Clock())
    alerts = svc.check_divergence(_detection(("Keiko", "Anvil"), 0.13))
    assert [a.dedup_key for a in alerts] == [KEY_AK]


def test_three_agent_key_names_every_agent() -> None:
    svc = _service(_Clock())
    alerts = svc.check_divergence(_detection(("Meridian", "Anvil", "Keiko"), 0.14))
    assert [a.dedup_key for a in alerts] == [KEY_AKM]


def test_the_1909_rows_raise_one_advisory_per_key() -> None:
    clock = _Clock()
    svc = BridgeAlertService(cooldown_seconds=300.0, clock=clock)
    start = clock()
    raised: list[tuple[int, str]] = []
    for index, (offset, agents, similarity) in enumerate(ROWS_1909):
        clock.advance(start + offset - clock())
        for alert in svc.check_divergence(_detection(agents, similarity)):
            assert "[update" not in alert.detail
            raised.append((index, alert.dedup_key))
    assert raised == RAISED_1909


async def test_the_1909_rows_through_the_proactive_loop_deliver_three_alerts() -> None:
    from probos.proactive import ProactiveCognitiveLoop

    clock = _Clock()
    svc = BridgeAlertService(cooldown_seconds=300.0, clock=clock)
    router = _CountingRouter()
    loop = ProactiveCognitiveLoop(interval=60, cooldown=60)
    loop.set_runtime(SimpleNamespace(bridge_alerts=svc, ward_room_router=router))
    start = clock()
    for offset, agents, similarity in ROWS_1909:
        clock.advance(start + offset - clock())
        await loop._emit_divergence_bridge_alert(_detection(agents, similarity))
    assert [a.dedup_key for a in router.delivered] == [key for _, key in RAISED_1909]


@pytest.mark.parametrize(
    ("second", "raises"),
    [
        pytest.param(0.75, False, id="up_by_the_band"),
        pytest.param(0.25, False, id="down_by_the_band"),
        pytest.param(0.765625, True, id="up_past_the_band"),
        pytest.param(0.234375, True, id="down_past_the_band"),
    ],
)
def test_the_band_is_strict(second: float, raises: bool) -> None:
    """Dyadic values, so each difference is exact in binary floating point."""
    clock = _Clock()
    svc = _service(clock, divergence_similarity_band=0.25)
    assert len(_check(svc, 0.5)) == 1
    clock.advance(10.0)
    assert len(_check(svc, second)) == int(raises)


def test_drift_counts_from_the_last_raise() -> None:
    clock = _Clock()
    svc = _service(clock, divergence_similarity_band=0.25)
    counts: list[int] = []
    details: list[str] = []
    for similarity in (0.5, 0.625, 0.75, 0.875, 0.625, 0.5):
        clock.advance(10.0)
        alerts = _check(svc, similarity)
        counts.append(len(alerts))
        details.extend(a.detail for a in alerts)
    assert counts == [1, 0, 0, 1, 0, 1]
    assert details[1].endswith(" [update: similarity was 0.50 at the last raise]")


def test_a_changed_department_set_raises_an_update() -> None:
    clock = _Clock()
    svc = _service(clock)
    first = svc.check_divergence(_detection(("Anvil", "Keiko"), 0.13, ["engineering", "operations"]))
    clock.advance(10.0)
    second = svc.check_divergence(_detection(("Anvil", "Keiko"), 0.13, ["engineering", "science"]))
    clock.advance(10.0)
    third = svc.check_divergence(_detection(("Anvil", "Keiko"), 0.13, ["engineering", "science"]))
    assert (len(first), len(second), third) == (1, 1, [])
    assert second[0].detail.endswith(" [update: departments were engineering, operations]")


def test_a_standing_key_raises_a_reminder_after_the_standing_period() -> None:
    clock = _Clock()
    svc = _service(clock, divergence_standing_period=1000.0)
    counts: list[int] = []
    details: list[str] = []
    for step in (0.0, 400.0, 400.0, 199.0, 1.0, 400.0):  # +0, +400, +800, +999, +1000, +1400
        clock.advance(step)
        alerts = _check(svc)
        counts.append(len(alerts))
        details.extend(a.detail for a in alerts)
    assert counts == [1, 0, 0, 0, 1, 0]
    assert details[1].endswith(" [update: still standing]")


def test_a_key_with_no_detection_for_the_standing_period_opens_a_new_advisory() -> None:
    clock = _Clock()
    svc = _service(clock, divergence_standing_period=1000.0)
    assert len(_check(svc)) == 1
    clock.advance(1000.0)
    again = _check(svc)
    assert len(again) == 1
    assert "[update" not in again[0].detail


def test_a_held_detection_restarts_the_lapse() -> None:
    clock = _Clock()
    svc = _service(clock, divergence_standing_period=1000.0)
    assert len(_check(svc)) == 1
    clock.advance(999.0)
    assert _check(svc) == []
    clock.advance(501.0)
    later = _check(svc)
    assert len(later) == 1
    assert later[0].detail.endswith(" [update: still standing]")


def test_marking_a_key_done_ends_its_record() -> None:
    clock = _Clock()
    svc = _service(clock, resolve_clean_period=100.0)
    assert len(_check(svc)) == 1
    svc.resolve_alert(KEY_AK)
    clock.advance(50.0)
    assert _check(svc) == []  # marked done, inside the clean period
    clock.advance(101.0)
    recurrence = _check(svc)
    assert len(recurrence) == 1
    assert "[update" not in recurrence[0].detail
    clock.advance(10.0)
    assert _check(svc) == []  # the recurrence stands


def test_a_key_muted_before_its_first_raise_opens_its_advisory_on_unmute() -> None:
    clock = _Clock()
    svc = _service(clock)
    svc.mute_alert(KEY_AK)
    assert _check(svc) == []
    svc.unmute_alert(KEY_AK)
    clock.advance(10.0)
    first = _check(svc)
    assert len(first) == 1
    assert "[update" not in first[0].detail
    clock.advance(10.0)
    assert _check(svc) == []


def test_dismissal_leaves_the_record_standing() -> None:
    clock = _Clock()
    svc = _service(clock)
    assert len(_check(svc)) == 1
    svc.dismiss_alert(KEY_AK, 100.0)
    clock.advance(50.0)
    assert _check(svc) == []  # dismissed
    clock.advance(100.0)
    assert _check(svc) == []  # the dismissal expired; the record stands


def test_the_config_defaults_are_the_constructor_defaults() -> None:
    params = inspect.signature(BridgeAlertService).parameters
    config = BridgeAlertConfig()
    assert params["divergence_similarity_band"].default == config.divergence_similarity_band == 0.15
    assert params["divergence_standing_period"].default == config.divergence_standing_period == 86400.0
```

## Section 7: pins changed knowingly

### 7a. `tests/test_ad1270e2h_emergence_models.py`

SEARCH:
```python
#: what keeps the case below non-vacuous: twenty-one of the twenty-seven carry
```
REPLACE:
```python
#: what keeps the case below non-vacuous: twenty of the twenty-seven carry
```

SEARCH:
```python
    "BridgeAlertConfig": 0,
```
REPLACE:
```python
    "BridgeAlertConfig": 3,  # BF-1017 S2 (#1909): the band's gt and le, the standing period's gt
```

SEARCH:
```python
                             'resolve_clean_period': 3600.0,
                             'default_dismiss_duration': 14400.0},
```
REPLACE:
```python
                             'resolve_clean_period': 3600.0,
                             'default_dismiss_duration': 14400.0,
                             # BF-1017 S2 (#1909): added after the move.
                             'divergence_similarity_band': 0.15,
                             'divergence_standing_period': 86400.0},
```

SEARCH:
```python
    assert sum(EXPECTED_BOUND_COUNTS.values()) == 20
    assert sorted(n for n, c in EXPECTED_BOUND_COUNTS.items() if c) == [
        "EmergenceCollectorConfig",
```
REPLACE:
```python
    assert sum(EXPECTED_BOUND_COUNTS.values()) == 23  # BF-1017 S2 (#1909): 20 -> 23
    assert sorted(n for n, c in EXPECTED_BOUND_COUNTS.items() if c) == [
        "BridgeAlertConfig",
        "EmergenceCollectorConfig",
```

### 7b. `tests/test_ad1270e1_config_facade.py` (approximately :1592-1593)

SEARCH:
```python
    # AD-1378 S2 L4a (#1935) adds LessonsConfig's six fields and SystemConfig.lessons (1900 -> 1907).
    assert counts["field_definitions"] == 1907  # AD-1378 S2 L4a (#1935): 1900 -> 1907; AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1378 S2 L4a (#1935) adds LessonsConfig's six fields and SystemConfig.lessons (1900 -> 1907).
    # BF-1017 S2 (#1909) adds BridgeAlertConfig's divergence_similarity_band and divergence_standing_period (1907 -> 1909).
    assert counts["field_definitions"] == 1909  # BF-1017 S2 (#1909): 1907 -> 1909; AD-1206 intentionally adds github_repository.
```

### 7c. `tests/test_ad1152_agentic_correlation.py` (approximately :378-380; the golden JSON is not edited, per `_DEFAULT_CONFIG_RULE` :54-62, "An added field: pop it")

SEARCH:
```python
    # BF-932's loop-stall threshold (1.0 s; 0 starts no sampler) was added after this capture too. The sampler is
    # started in ProbOSRuntime.start, which this observation never calls.
    assert config["system"].pop("loop_stall_warn_seconds") == 1.0
```
REPLACE:
```python
    # BF-932's loop-stall threshold (1.0 s; 0 starts no sampler) was added after this capture too. The sampler is
    # started in ProbOSRuntime.start, which this observation never calls.
    assert config["system"].pop("loop_stall_warn_seconds") == 1.0
    # BF-1017 S2 (#1909) adds the divergence advisory's band and standing period after this capture.
    assert config["bridge_alerts"].pop("divergence_similarity_band") == 0.15
    assert config["bridge_alerts"].pop("divergence_standing_period") == 86400.0
```

## Section 8: Tests

### 8.1 Test ids and their result on the base source (B1)

B1 = Sections 6 and 7 applied; Sections 1-5 not applied. Prefix `tests/test_bf1017_divergence_standing.py::`.

| Id | Test | On the base source |
|---|---|---|
| N1 | `test_two_agent_key_is_the_bf124_pair_key` | pass (control) |
| N2 | `test_three_agent_key_names_every_agent` | AssertionError: key `divergence:Anvil:Meridian:...` (the first two agents as listed, sorted) |
| N3 | `test_the_1909_rows_raise_one_advisory_per_key` | AssertionError at `raised == RAISED_1909` (11 entries) |
| N4 | `test_the_1909_rows_through_the_proactive_loop_deliver_three_alerts` | AssertionError: 11 delivered |
| N5a-d | `test_the_band_is_strict[...]` (4) | TypeError: unexpected keyword `divergence_similarity_band` |
| N6 | `test_drift_counts_from_the_last_raise` | TypeError |
| N7 | `test_a_changed_department_set_raises_an_update` | AssertionError: third is not `[]` |
| N8 | `test_a_standing_key_raises_a_reminder_after_the_standing_period` | TypeError |
| N9 | `test_a_key_with_no_detection_for_the_standing_period_opens_a_new_advisory` | TypeError |
| N10 | `test_a_held_detection_restarts_the_lapse` | TypeError |
| N11 | `test_marking_a_key_done_ends_its_record` | AssertionError at the last line |
| N12 | `test_a_key_muted_before_its_first_raise_opens_its_advisory_on_unmute` | AssertionError at the last line |
| N13 | `test_dismissal_leaves_the_record_standing` | AssertionError at the last line |
| N14 | `test_the_config_defaults_are_the_constructor_defaults` | KeyError `divergence_similarity_band` |

Expected B1: 16 failed, 1 passed.

Changed pins on the base source (B1b):
- These fail: `test_ad1270e2h_emergence_models.py` cases `[BridgeAlertConfig]` of `test_system_config_dump_is_unchanged_for_the_moved_model`, `test_constructing_with_no_arguments_matches_the_pre_move_dump` and `test_every_declared_bound_is_still_enforced`; `test_ad1152_agentic_correlation.py::test_default_off_matches_pinned_base` (KeyError at the pop); `test_ad1270e1_config_facade.py::test_committed_baseline_records_the_measured_surface` (1907).
- This passes: `test_the_bound_table_is_exhaustive_and_not_all_zero`, because its table and its sum change together.

### 8.2 Pinned unchanged and green after the edit

- `tests/test_emergent_detector.py::TestBF124DivergenceDedup` (:1577-1638).
- `tests/test_ad554_realtime_convergence.py` `test_check_divergence_advisory` (:432-447) and `test_no_alert_when_not_detected` (:463-469).
- `tests/test_ad576_llm_unavailability.py::TestBF117ConvergenceAlertFix` (:497-524).
- `tests/test_ad580_alert_feedback.py`, the file as S1 left it.

### 8.3 Tests changed knowingly (for the PR)

- **`tests/test_ad1270e2h_emergence_models.py`.** `BridgeAlertConfig`'s pinned dump gains `divergence_similarity_band` (0.15) and `divergence_standing_period` (86400.0). Its bound count goes from 0 to 3, the table sum from 20 to 23, and the bounded-model list gains `BridgeAlertConfig`. One comment's count goes from twenty-one to twenty.
- **`tests/test_ad1270e1_config_facade.py`.** `field_definitions` goes from 1907 to 1909.
- **`tests/test_ad1152_agentic_correlation.py`.** `_off_observation` pops the two fields with their defaults asserted. The golden file is unchanged.

## Section 9: Trackers

- **PROGRESS.md.** A new head goes above the current line 3. Its first 120 characters must not contain shipped, closed, landed or staged.
  ```
  **BF-1017 S2 (<date>), #1909 -- open, slice 2 of 4: one standing divergence advisory per agent set and topic, in memory.**
  - **The change.** `check_divergence` keys on the sorted agent set and the topic (for two agents, BF-124's key). A detection that AD-580's checks and the cooldown pass reaches a standing record per key. On such a detection a key with a record raises again when its similarity moved more than `divergence_similarity_band` (0.15) from the last raise, its department set changed, or `divergence_standing_period` (86400 s) has passed since the last raise; if the previous such detection is at least that old as well, the raise opens a new advisory instead. `resolve_alert` drops the key's record. Until S3 an update goes out as a new alert whose detail ends with an "[update: ...]" note.
  - **Unchanged.** `_should_emit`, `_is_suppressed`, dismiss, mute, the cooldown and the other producers.
  - **Tests.** `tests/test_bf1017_divergence_standing.py`: 14 functions, 17 cases, one through the proactive loop. Pins changed knowingly: the emergence-model dump and bound table, the facade field count (1907 -> 1909), the AD-1152 default-off pops.
  - **Limits.** The record is written before delivery, so a post that fails holds the key until a trigger fires (S3 reports the post's outcome back to the record). Records live in memory, grow by distinct keys and are lost on restart (S4 persists and prunes). After a dismissal expires, a detection inside the band is held until a trigger fires. The startup wiring of the two config fields has no test; review reads it.
  - **Next.** S3 (thread ownership); S2 reaches main only with S3. Contract `prompts/bf-1017-s2-divergence-key-and-standing-rule.md`.
  ```
- **DECISIONS.md.** Above the first `### ` heading (`:13` at this head):
  ```
  ### #1909 S2 -- BF-1017: one standing divergence advisory per agent set and topic (<date>, #1909)

  - *Scope.* `bridge_alerts.py`: `_DivergenceStanding`, `check_divergence`, one line in `resolve_alert`, two constructor parameters. `BridgeAlertConfig` gains `divergence_similarity_band` (0.15, in (0, 1]) and `divergence_standing_period` (86400 s, > 0), wired at `startup/communication.py`. Contract `prompts/bf-1017-s2-divergence-key-and-standing-rule.md`.
  - *D2, key.* The sorted agent set and the topic; for two agents, BF-124's key.
  - *D3, rule.* The rule sees a detection after `_should_emit` passes it; a detection that AD-580's checks or the cooldown stop does not reach it and does not restart the lapse. On a detection that reaches it: if the previous such detection is at least the standing period old, it opens a new advisory (lapse); otherwise a similarity move past the band from the last raise, a changed department set, or the standing period since the last raise raises an update; otherwise the detection is held. A department set is read from each entry's frontmatter, so it can change while the agent set does not.
  - *End of a record.* `resolve_alert` drops it; between marking done and the release `_is_suppressed` holds each detection. Dismissal and mute leave it.
  - *Consequence for dismissal.* After a dismissal expires, a detection inside the band is held until a trigger of D3 fires; before this change the next detection past the cooldown raised the advisory again.
  - *Delivery.* The record is written before delivery. S3 reports the post's outcome back to it; S2 is pushed with S3.
  - *Limits.* A post that fails holds the key until a trigger fires (S3). Records grow by distinct keys and are lost on restart (S4 persists and prunes). The wiring of the two config fields at `startup/communication.py` has no test: a dropped keyword survives the S2 mutation campaign (mutant M16), and review reads it.
  - *Reversal.* Revert the commit.
  ```
- **roadmap.md.** No row; #1909 is the tracker.
- **Ledger pair.** After the tracker edits, run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` (not `--online`). BF-1017 should read open. If it reads shipped, change the tracker text, not the generator.
- **Commit subject** (the orchestrator commits): `#1909: one standing divergence advisory per agent set and topic, in memory (Refs #1909)`. It has no AD- or BF- token and is ASCII.
- **PR text** (the wave PR, gate 1): the 8.3 list, then:
  - "S2 keeps `_should_emit` and `_is_suppressed` unchanged; the standing rule runs after them in `check_divergence`."
  - The calibration that #1909's design comment asks for: consecutive similarity deltas per key, read from the `similarity=0.xx` text of the "[ADVISORY] Cross-Department Divergence" threads on the live vessel. The orchestrator runs it read-only.
  - The body cites #1909 with `Refs`.

## What This Does NOT Change

- `_should_emit`, `_is_suppressed`, `is_suppressed`, `list_suppressed`, `find_matching_keys`, `dismiss_alert`, `mute_alert`, `unmute_alert`.
- The 15 other `check_*` producers and their keys, `RecordsHistoryWatch`, `commands_alert.py`, `routers/system.py`.
- `WardRoomRouter.deliver_bridge_alert` and `proactive.py`. Threads and the report of a post's outcome to the record are S3's; persistence and pruning are S4's.
- The detail of a first raise, which keeps the base format.

## Acceptance Criteria

1. The 11 rows of #1909 raise three advisories, one per key, through `check_divergence` (N3) and through the proactive loop (N4).
2. The band is strict and measured from the last raise (N5, N6). A department change (N7), the standing period (N8) and the lapse (N9, N10) behave per D3.
3. `resolve_alert` ends a record (N11). Mute before the first raise (N12) and dismissal (N13) behave per D6.
4. 8.2 is unchanged and green. 8.3 is named in the PR.
5. B1 holds: 16 failed, 1 passed. The mutation table is killed except the wiring row (M16), which review checks.
6. The config preflight passes: `gen_config_reference.py --check`, `check_config_facade.py --check` (fields=1909) and `check_config_profiles.py --check`.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## Verified Against Codebase (2026-12-06, HEAD `36d19cfb`)

```
Read src/probos/bridge_alerts.py:1-264, :705-749
  17   from dataclasses import dataclass, field
  51   def _score_text(value: Any) -> str:
  92   _clock: Callable[[], float] = staticmethod(time.monotonic)
  100  default_dismiss_duration: float = 14400.0,
  101  *,
  102  clock: Callable[[], float] = time.monotonic,
  122  self._muted: set[str] = set()            # permanently muted keys
  123  self._last_detected: dict[str, float] = {}  # dedup_key -> last detection monotonic timestamp
  131  suppressed = self._is_suppressed(dedup_key)
  137  if last is not None and now - last < self._cooldown:
  139  self._recent[dedup_key] = now
  170-180  resolved branch; del self._resolved[dedup_key] at :180
  192  self._resolved[dedup_key] = self._clock()
  725  _pair = ":".join(sorted(agents[:2])) if len(agents) >= 2 else "unknown"
  728  if self._should_emit(key):
Read src/probos/knowledge/records_store.py:1379, :1395, :1408-1414, :1493-1507
  1379 dept = fm.get("department", "")
  1412 and dept != anchor_department
  1495 div_depts = {anchor_department}
Read src/probos/proactive.py:3605-3621, :4132-4145, :765-766, :917-919
  4140 alerts = rt.bridge_alerts.check_divergence(conv_result)
  4143 await rt.ward_room_router.deliver_bridge_alert(alert)
  917  def set_runtime(self, runtime: ProbOSRuntime) -> None:
Read src/probos/ward_room_router.py:1203-1243  (deliver_bridge_alert returns False on no Ward Room, no channel, failed post)
Read src/probos/config_models/emergence.py:12, :108-115
Read src/probos/startup/communication.py:627-634
Read config/system.yaml:935-942
Read tests/test_ad1270e2h_emergence_models.py:118-125, :183-188, :501-573
Read tests/test_ad1270e1_config_facade.py:1592-1593
Read tests/test_ad1152_agentic_correlation.py:54-62, :378-380
Read tests/test_emergent_detector.py:1577-1638; tests/test_ad554_realtime_convergence.py:432-469
Read tests/test_ad576_llm_unavailability.py:27-58, :514-524
Read scripts/gen_config_reference.py:127-138, :162-174 (Bounds and Description columns)
Read scripts/check_config_facade.py:1710-1790 (--update-baseline; fields= count)
Read scripts/run_test_gate.py:1201-1217 (preflight: config-reference, config-profiles, config-facade, ad-ledger)
gh issue view 1909: body table lines 22-34; topic line 36
pyproject.toml:181 asyncio_mode = "auto"
```

## Absence Verified (2026-12-06)

```
CLAIM: check_divergence has one production caller
RUN:   Grep "check_divergence|_emit_divergence_bridge_alert" *.py
FOUND: bridge_alerts.py:713; proactive.py:3621, :4132, :4140; tests: ad554 :442 :468, ad576 :518-523, emergent_detector :1593-1637
HOLDS: yes

CLAIM: the __new__ doubles and _bare do not reach check_divergence or resolve_alert
RUN:   Grep "resolve_alert|dismiss_alert|mute_alert|check_divergence|is_suppressed" in test_ad583f/583g/social_verification/test_ad1270a
FOUND: none
RUN:   Grep "bas\.check_|svc\.check_" in the three double files
FOUND: check_observable_mismatch (583f), check_ward_room_echo (583g), check_cascade_risk (social :506, :532)
HOLDS: yes

CLAIM: no test reads bridge_alerts.py as text
RUN:   Grep "bridge_alerts\.py|agents\[:2\]" tests/
FOUND: tests/fixtures/file_durations.json:1218 (a duration entry)
HOLDS: yes

CLAIM: no roadmap row for BF-1017
RUN:   Grep "BF-1024|BF-1017|BF-1009 " docs/development
FOUND: open-ads-report.md:111 (BF-1024)
HOLDS: yes
```

## Check again at build time

- **S1's region.** These blocks do not touch `_should_emit`, the `is_suppressed` docstring or `tests/test_ad580_alert_feedback.py`. 1d (`resolve_alert`, about :190-193) lies just below the `is_suppressed` region. If S1's review changes that file, re-match 1a-1e byte for byte.
- **The facade baseline at the base.** `check_config_facade.py --check` prints `fields=1907` before Section 2.
- **The pin anchors.** 7a-7c match once each.

**Rechecked by the orchestrator at build time (2026-12-06, HEAD `36d19cfb`, S1's committed head).** The 14 SEARCH blocks of Sections 1 to 4 and 7 each match exactly once at that head, and the five Python files and the yaml file take the replacements (checked by script; the Python files parse). The new test file of Section 6 parses, is ASCII and holds 14 test functions. The preflight at S1's head prints `fields=1907` for the facade check. One consequence of D6 for the PR text: after a dismissal expires, a detection inside the band is held until a trigger of D3 fires (a move past the band, a changed department set, the lapse, or the standing period since the last raise), where before this change the next detection past the cooldown raised the advisory again.

## Prior Art and Blind Spots

- **Prometheus Alertmanager** (https://prometheus.io/docs/alerting/latest/configuration/). `repeat_interval` (default 4h) is "how long to wait before repeating the last notification", and `group_interval` governs "subsequent notifications for an existing group". Adopted in outline: a standing reminder period (D3 d), and a change of membership is new information (the D2 key). Not adopted: time-only grouping.
- **Internal prior work.** BF-124 (`prompts/archive/bf-124-cooperation-cluster-calibration.md`, the pair key) and AD-580 (suppression).
- **Blind spots.**
  - Delivery failure after the record is written (D7, S3).
  - Unbounded record growth (D8, S4).
  - Records lost on restart (S4).
  - After a dismissal expires, a detection inside the band is held until a trigger of D3 fires (D6).
  - The startup wiring of the two config fields has no test: dropping a keyword at `communication.py` survives the S2 mutation campaign (mutant M16), and review reads the block.
  - The lapse and the standing reminder count detections that reach the rule (D3), so a detection that AD-580's checks or the cooldown stop does not restart the lapse.
  - Divergence similarity lies below 0.3 (`divergence_threshold`), so a band of 0.15 is half the range. The PR calibration tests it.
  - A callsign or topic-slug change makes a new key.
  - Sets that flap give one advisory per distinct set (bf1017a D2).

## Review amendments (2026-12-06)

**Round 1.** Three P3 findings, ordinary reach, no size finding. The only code change is the text of one field description, with the files generated from it.
1. The texts for `divergence_standing_period` (the config description and `config-reference.md`, the PROGRESS and DECISIONS entries, the Solution, D3, Section 2 and the test module docstring of Section 6) said that a record with no detection for the period lapses and that a key raises a reminder that long after its last raise. The rule counts only the detections that `_should_emit` passes. With a period of 60 s, a cooldown of 300 s and a detection every 30 s, the key raised a new advisory at 0, 300, 600 and 900 s; with a period of 1000 s, the reminder came at 1200 s, the first detection that reached the rule after 1000 s (probe run on this head). The texts now say so, and the generated reference and the two schema digests of the facade baseline (BridgeAlertConfig, SystemConfig) were regenerated.
2. The PROGRESS and DECISIONS entries omitted the delivery-failure, growth, wiring-test and dismissal limits. They now carry a Limits bullet, and the blind spots above carry the wiring and dismissal limits. D7 and the entries say that S3 reports the post's outcome back to the record, in place of "writes it after a delivered post" (consult bf1017d).
3. N2's cell in table 8.1 named the base key as `divergence:Anvil:Keiko:...`. It is `divergence:Anvil:Meridian:...`, the first two agents as listed, sorted. The test is unchanged apart from the last sentence of its module docstring.

**Round 2.** One P3 finding, ordinary reach, a regression of round 1's wording; no size finding and no code change. The Limits bullet of `DECISIONS.md` (and its template in Section 9) and a blind spot said that a dropped startup keyword "passes every test (mutant M16)". The campaign runs the tests named for each row, not the full suite, so the three copies now say that the mutant survives the S2 mutation campaign.
