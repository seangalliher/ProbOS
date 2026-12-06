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
    """Stands for WardRoomRouter.post_bridge_alert (BF-1017 S3); tests/test_bf1017_thread_ownership.py runs the real one."""

    def __init__(self) -> None:
        self.delivered: list[BridgeAlert] = []

    async def post_bridge_alert(self, alert: BridgeAlert) -> str:
        self.delivered.append(alert)
        return f"thread-{len(self.delivered)}"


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
