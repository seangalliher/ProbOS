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
