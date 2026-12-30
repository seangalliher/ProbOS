"""AD-1270f P1.4: the duration-ordered ``--dist=loadfile`` scheduler.

Most of these tests drive the *installed* xdist ``LoadFileScheduling`` (the stock class
beside the subclass) with a fake config and fake worker nodes, so what they prove is
what xdist would do: which unit it hands out first, that nothing is dropped or repeated,
and that every step except the order stays xdist's. The last test runs a real
``pytest -n 2 --dist=loadfile`` in a subprocess, because only that crosses the whole
chain: pluggy, ``DSession``, real workers and real reports.
"""

from __future__ import annotations

import faulthandler
import importlib.util
import inspect
import json
import logging
import os
import random
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import OrderedDict, deque
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, NamedTuple

import pytest
import xdist
from xdist.remote import Producer
from xdist.scheduler import LoadFileScheduling, LoadScopeScheduling

from tests.fixtures import duration_scheduler as ds
from tests.fixtures.duration_scheduler import (
    DURATIONS_NAME,
    DURATIONS_PATH,
    REPORT_PREFIX,
    DurationDataError,
    DurationOrderedLoadFileScheduling,
    FileDurations,
    load_file_durations,
    make_duration_scheduler,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
_CONFTEST = Path(__file__).with_name("conftest.py").resolve()
_MISSING = object()
_QUIET = Producer("ad1270f", enabled=False)


class _Terminal:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def write_line(self, line: str) -> None:
        self.lines.append(line)


class _Config:
    """The slice of ``pytest.Config`` that xdist's loadfile scheduler and our hook read."""

    def __init__(
        self,
        *,
        workers: int = 2,
        dist: str = "loadfile",
        reorder: bool = True,
        with_terminal: bool = True,
    ) -> None:
        self.option = SimpleNamespace(dist=dist, loadscopereorder=reorder)
        self.terminal = _Terminal() if with_terminal else None
        self.collect_reports: list[Any] = []
        self._workers = workers
        self.hook = SimpleNamespace(pytest_collectreport=self._collect_report)
        self.pluginmanager = SimpleNamespace(getplugin=self._plugin)

    def _collect_report(self, *, report: Any) -> None:
        self.collect_reports.append(report)

    def _plugin(self, name: str) -> _Terminal | None:
        return self.terminal if name == "terminalreporter" else None

    def getvalue(self, name: str) -> Any:
        if name == "tx":
            return [f"{self._workers}*popen"]
        return getattr(self.option, name)

    def getoption(self, name: str, default: Any = _MISSING) -> Any:
        if hasattr(self.option, name):
            return getattr(self.option, name)
        if default is _MISSING:
            raise ValueError(f"no option named {name!r}")
        return default

    @property
    def lines(self) -> list[str]:
        """Every ``AD-1270f duration scheduler:`` line the session printed."""
        written = self.terminal.lines if self.terminal is not None else []
        return [line for line in written if line.startswith(REPORT_PREFIX)]


class _Node:
    """A worker as the scheduler sees it: it records what it is sent."""

    def __init__(self, name: str, events: list[tuple[str, list[int]]] | None = None) -> None:
        self.gateway = SimpleNamespace(id=name)
        self.sent: list[list[int]] = []
        self.shutting_down = False
        self.shutdowns = 0
        self._events = events

    def send_runtest_some(self, indices: list[int]) -> None:
        self.sent.append(list(indices))
        if self._events is not None:
            self._events.append((self.gateway.id, list(indices)))

    def shutdown(self) -> None:
        self.shutdowns += 1
        self.shutting_down = True


def _collection(spec: dict[str, int]) -> list[str]:
    return [f"{path}::test_{number}" for path, count in spec.items() for number in range(count)]


def _scope(nodeid: str) -> str:
    return nodeid.split("::", 1)[0]


def _durations(files: dict[str, float], mean: float = 0.5) -> FileDurations:
    return FileDurations(files=files, mean_test_seconds=mean)


def _ordered(config: _Config, durations: FileDurations) -> DurationOrderedLoadFileScheduling:
    return DurationOrderedLoadFileScheduling(config, _QUIET, durations=durations)


def _stock(config: _Config) -> LoadFileScheduling:
    return LoadFileScheduling(config, _QUIET)


class _Run:
    """One scheduler, its workers and everything it has sent, after the first ``schedule()``."""

    def __init__(
        self,
        make: Callable[[_Config], LoadFileScheduling],
        spec: dict[str, int],
        *,
        workers: int = 2,
        with_terminal: bool = True,
        start: bool = True,
        diverge: bool = False,
    ) -> None:
        self.config = _Config(workers=workers, with_terminal=with_terminal)
        self.scheduler = make(self.config)
        self.collection = _collection(spec)
        self.events: list[tuple[str, list[int]]] = []
        self.nodes = [_Node(f"gw{number}", self.events) for number in range(workers)]
        for node in self.nodes:
            self.scheduler.add_node(node)
        for node in self.nodes:
            collected = self.collection[:-1] if diverge and node is self.nodes[-1] else self.collection
            self.scheduler.add_node_collection(node, collected)
        if start:
            self.scheduler.schedule()

    def scopes_sent(self) -> list[str]:
        """The file of each work unit, in the order xdist handed the units out."""
        return [_scope(self.collection[indices[0]]) for _, indices in self.events]

    def run_to_completion(self) -> dict[str, list[str]]:
        """Complete every sent test, one test at a time per worker, until xdist has no more work."""
        outstanding = {node: deque[int]() for node in self.nodes}
        consumed = {node: 0 for node in self.nodes}
        executed: dict[str, list[str]] = {node.gateway.id: [] for node in self.nodes}

        def absorb(node: _Node) -> None:
            while consumed[node] < len(node.sent):
                outstanding[node].extend(node.sent[consumed[node]])
                consumed[node] += 1

        progressed = True
        while progressed:
            progressed = False
            for node in self.nodes:
                absorb(node)
                if outstanding[node]:
                    index = outstanding[node].popleft()
                    executed[node.gateway.id].append(self.collection[index])
                    self.scheduler.mark_test_complete(node, index)
                    progressed = True
        return executed


def _two_workers(spec: dict[str, int], durations: FileDurations, **kwargs: Any) -> _Run:
    return _Run(lambda config: _ordered(config, durations), spec, **kwargs)


def _stock_workers(spec: dict[str, int], **kwargs: Any) -> _Run:
    return _Run(_stock, spec, **kwargs)


def _valid_payload() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "source": {
            "junit": "run.xml",
            "collection": "run.collection.json",
            "junit_sha256": "a" * 64,
            "collection_sha256": "b" * 64,
            "testcases": 10,
            "total_seconds": 12.5,
        },
        "mean_test_seconds": 0.5,
        "files": {"tests/test_a.py": 1.5, "tests/test_b.py": 0.0},
    }


# --- Scheduling: what xdist hands out, and in what order ------------------------------

_SPEC = {
    "tests/test_many.py": 6,
    "tests/test_mid.py": 4,
    "tests/test_unit.py": 3,
    "tests/test_heavy.py": 2,
}
_RECORDED = {
    "tests/test_many.py": 2.0,
    "tests/test_mid.py": 8.0,
    "tests/test_unit.py": 1.0,
    "tests/test_heavy.py": 90.0,
}


def test_stock_xdist_sends_the_file_with_most_tests_first_and_the_subclass_the_heaviest() -> None:
    stock = _stock_workers(_SPEC)
    ordered = _two_workers(_SPEC, _durations(_RECORDED))

    assert stock.scopes_sent()[0] == "tests/test_many.py"
    assert ordered.scopes_sent()[0] == "tests/test_heavy.py"


def _first_units(run: _Run) -> list[str]:
    """The file each worker that got work started on, in worker order."""
    return [_scope(run.collection[node.sent[0][0]]) for node in run.nodes if node.sent]


# Files of 6, 4, 3 and 2 tests recorded at 1, 8, 5 and 90 s, on two workers: stock xdist, the
# heaviest-K-then-stock rule and full longest-first (LPT) each send a different sequence.
_POLICY_SPEC = {
    "tests/test_six.py": 6,
    "tests/test_four.py": 4,
    "tests/test_three.py": 3,
    "tests/test_two.py": 2,
}
_POLICY_RECORDED = {
    "tests/test_six.py": 1.0,
    "tests/test_four.py": 8.0,
    "tests/test_three.py": 5.0,
    "tests/test_two.py": 90.0,
}


def test_the_subclass_starts_each_worker_on_a_heavy_file_and_keeps_xdists_order_for_the_rest() -> None:
    durations = _durations(_POLICY_RECORDED)
    stock = _stock_workers(_POLICY_SPEC)
    ordered = _two_workers(_POLICY_SPEC, durations)
    stock.run_to_completion()
    ordered.run_to_completion()

    full_lpt = sorted(_POLICY_SPEC, key=lambda scope: -durations.estimate(scope, _POLICY_SPEC[scope]))
    assert stock.scopes_sent() == [
        "tests/test_six.py", "tests/test_four.py", "tests/test_three.py", "tests/test_two.py",
    ]
    assert ordered.scopes_sent() == [
        "tests/test_two.py", "tests/test_four.py", "tests/test_six.py", "tests/test_three.py",
    ], "the 90 s and 8 s files first, then xdist's order: the 6-test file, then the 3-test file"
    assert full_lpt == [
        "tests/test_two.py", "tests/test_four.py", "tests/test_three.py", "tests/test_six.py",
    ]
    assert len({tuple(stock.scopes_sent()), tuple(ordered.scopes_sent()), tuple(full_lpt)}) == 3
    assert _first_units(ordered) == ["tests/test_two.py", "tests/test_four.py"], "gw0 on 90 s, gw1 on 8 s"


@pytest.mark.parametrize(
    ("mean", "expected"),
    [
        pytest.param(0.5, ["tests/test_new.py", "tests/test_long.py", "tests/test_small.py"], id="mean-0.5-promotes"),
        pytest.param(0.2, ["tests/test_long.py", "tests/test_new.py", "tests/test_small.py"], id="mean-0.2-keeps-the-slot"),
    ],
)
def test_an_unseen_file_competes_at_its_test_count_times_the_suite_mean(
    mean: float, expected: list[str]
) -> None:
    spec = {"tests/test_long.py": 6, "tests/test_new.py": 4, "tests/test_small.py": 2}
    durations = _durations({"tests/test_long.py": 1.5, "tests/test_small.py": 0.1}, mean=mean)
    stock = _stock_workers(spec, workers=1)
    ordered = _two_workers(spec, durations, workers=1)

    stock.run_to_completion()
    ordered.run_to_completion()

    assert stock.scopes_sent() == ["tests/test_long.py", "tests/test_new.py", "tests/test_small.py"]
    # The unseen 4-test file weighs 4 x mean: 2.0 s beats the 1.5 s file at 0.5, 0.8 s does not at 0.2.
    assert ordered.scopes_sent() == expected


def test_a_tie_at_the_k_boundary_promotes_the_file_xdist_would_have_started_first() -> None:
    spec = {"tests/test_z_first.py": 5, "tests/test_y_second.py": 4, "tests/test_c.py": 3, "tests/test_heavy.py": 2}
    recorded = {
        "tests/test_z_first.py": 5.0,
        "tests/test_y_second.py": 5.0,
        "tests/test_c.py": 0.1,
        "tests/test_heavy.py": 90.0,
    }
    run = _two_workers(spec, _durations(recorded))

    run.run_to_completion()

    # z and y both weigh 5.0 and only one fits beside the heavy file: z, which xdist queues first
    # (not y, which sorts first by name).
    assert _first_units(run) == ["tests/test_heavy.py", "tests/test_z_first.py"]
    assert run.scopes_sent() == [
        "tests/test_heavy.py", "tests/test_z_first.py", "tests/test_y_second.py", "tests/test_c.py",
    ]


_FOLLOW_SPEC = {f"tests/test_f{number}.py": 10 - number for number in range(1, 7)}
_FOLLOW_RECORDED = {
    "tests/test_f1.py": 1.0,
    "tests/test_f2.py": 2.0,
    "tests/test_f3.py": 3.0,
    "tests/test_f4.py": 40.0,
    "tests/test_f5.py": 30.0,
    "tests/test_f6.py": 20.0,
}


@pytest.mark.parametrize(
    ("workers", "expected"),
    [
        pytest.param(1, ["f4", "f1", "f2", "f3", "f5", "f6"], id="one-worker-promotes-one-file"),
        pytest.param(2, ["f4", "f5", "f1", "f2", "f3", "f6"], id="two-workers-promote-two-files"),
        pytest.param(3, ["f4", "f5", "f6", "f1", "f2", "f3"], id="three-workers-promote-three-files"),
    ],
)
def test_k_follows_the_worker_count(workers: int, expected: list[str]) -> None:
    expected_scopes = [f"tests/test_{name}.py" for name in expected]
    run = _two_workers(_FOLLOW_SPEC, _durations(_FOLLOW_RECORDED), workers=workers)

    assert _first_units(run) == expected_scopes[:workers], "one promoted file per worker, heaviest on gw0"
    run.run_to_completion()
    assert run.scopes_sent() == expected_scopes
    assert run.config.lines == [
        f"{REPORT_PREFIX} heaviest {workers} of 6 files first (one per worker), the rest in xdist's "
        f"count order (6 recorded, 0 estimated) from {DURATIONS_NAME}"
    ]


def test_with_fewer_files_than_workers_the_order_is_fully_by_weight() -> None:
    spec = {"tests/test_a.py": 5, "tests/test_b.py": 4, "tests/test_c.py": 3}
    recorded = {"tests/test_a.py": 1.0, "tests/test_b.py": 2.0, "tests/test_c.py": 3.0}
    stock = _stock_workers(spec, workers=4)
    ordered = _two_workers(spec, _durations(recorded), workers=4)

    assert _first_units(stock) == ["tests/test_a.py", "tests/test_b.py", "tests/test_c.py"]
    assert _first_units(ordered) == ["tests/test_c.py", "tests/test_b.py", "tests/test_a.py"]
    assert [len(node.sent) for node in ordered.nodes] == [1, 1, 1, 0], "xdist shut the surplus worker down first"
    assert ordered.config.lines == [
        f"{REPORT_PREFIX} heaviest 3 of 3 files first (one per worker), the rest in xdist's "
        f"count order (3 recorded, 0 estimated) from {DURATIONS_NAME}"
    ]


def test_a_promoted_file_of_two_tests_is_topped_up_with_the_head_of_the_stock_rest() -> None:
    spec = {"tests/test_big.py": 6, "tests/test_mid.py": 5, "tests/test_small.py": 3, "tests/test_few.py": 2}
    recorded = {"tests/test_big.py": 0.2, "tests/test_mid.py": 8.0, "tests/test_small.py": 5.0, "tests/test_few.py": 90.0}
    run = _two_workers(spec, _durations(recorded))

    batches = [[_scope(run.collection[batch[0]]) for batch in node.sent] for node in run.nodes]

    # few (2 tests) is promoted to gw0 and is already down to two pending tests, so the #277 top-up
    # hands gw0 the head of xdist's own order for the rest (big, 6 tests), not the next by weight (small).
    assert batches == [["tests/test_few.py", "tests/test_big.py"], ["tests/test_mid.py"]]


def test_a_recorded_zero_second_file_is_not_mistaken_for_an_unseen_one() -> None:
    spec = {"tests/test_zero.py": 100, "tests/test_one.py": 1}
    durations = _durations({"tests/test_zero.py": 0.0}, mean=0.5)
    run = _two_workers(spec, durations, workers=1)

    run.run_to_completion()

    assert run.scopes_sent() == ["tests/test_one.py", "tests/test_zero.py"]
    assert durations.estimate("tests/test_zero.py", 100) == 0.0
    assert durations.estimate("tests/test_unseen.py", 100) == 50.0


@pytest.mark.parametrize(
    ("spec", "recorded"),
    [
        pytest.param(
            {"tests/test_c.py": 3, "tests/test_b.py": 2, "tests/test_a.py": 1},
            {"tests/test_c.py": 5.0, "tests/test_b.py": 5.0, "tests/test_a.py": 5.0},
            id="equal-recorded-seconds-keep-the-count-order",
        ),
        pytest.param(
            {"tests/test_z.py": 2, "tests/test_x.py": 2, "tests/test_y.py": 2},
            {},
            id="equal-estimates-keep-the-collection-order",
        ),
    ],
)
def test_ties_keep_xdists_own_order(spec: dict[str, int], recorded: dict[str, float]) -> None:
    stock = _stock_workers(spec, workers=1)
    ordered = _two_workers(spec, _durations(recorded), workers=1)

    stock.run_to_completion()
    ordered.run_to_completion()

    assert ordered.scopes_sent() == stock.scopes_sent()
    assert len(ordered.scopes_sent()) == len(spec)


def test_a_run_to_completion_sends_every_node_exactly_once_and_shuts_every_node_down() -> None:
    rng = random.Random(1270)
    spec = {f"tests/test_{number:02d}.py": rng.randint(1, 9) for number in range(40)}
    recorded = {path: round(rng.uniform(0.0, 50.0), 1) for path in list(spec)[:30]}
    run = _two_workers(spec, _durations(recorded, mean=0.7), workers=4)

    executed = run.run_to_completion()

    flat = [nodeid for nodeids in executed.values() for nodeid in nodeids]
    assert sorted(flat) == sorted(run.collection)
    assert len(flat) == len(set(flat))
    assert run.scheduler.tests_finished
    assert all(node.shutdowns >= 1 for node in run.nodes)
    owners: dict[str, set[str]] = {}
    for worker, nodeids in executed.items():
        for nodeid in nodeids:
            owners.setdefault(_scope(nodeid), set()).add(worker)
    assert set(owners) == set(spec)
    assert all(len(workers) == 1 for workers in owners.values()), "loadfile keeps a file on one worker"


def test_mismatched_collections_still_abort_through_xdist_and_nothing_is_sent_or_printed() -> None:
    run = _two_workers(_SPEC, _durations(_RECORDED), diverge=True)

    assert run.scheduler.collection is None
    assert [report.outcome for report in run.config.collect_reports] == ["failed"]
    assert all(node.sent == [] for node in run.nodes)
    assert run.config.lines == []


def test_workers_beyond_the_number_of_files_are_shut_down_and_get_no_work() -> None:
    spec = {"tests/test_a.py": 4, "tests/test_b.py": 4}
    run = _two_workers(spec, _durations({"tests/test_a.py": 1.0, "tests/test_b.py": 9.0}), workers=4)

    assert [len(node.sent) for node in run.nodes] == [1, 1, 0, 0]
    assert run.scheduler.nodes == run.nodes[:2]
    assert all(node.shutting_down for node in run.nodes)
    assert run.scopes_sent() == ["tests/test_b.py", "tests/test_a.py"]


def test_the_order_is_applied_once_a_crash_requeue_lands_at_the_tail_and_later_schedules_do_not_resort() -> None:
    spec = {f"tests/test_{name}.py": 5 for name in "abcd"}
    recorded = {
        "tests/test_a.py": 10.0,
        "tests/test_b.py": 40.0,
        "tests/test_c.py": 30.0,
        "tests/test_d.py": 20.0,
    }
    run = _two_workers(spec, _durations(recorded))
    crashed, survivor = run.nodes
    # b and c are the two heaviest, one per worker; a and d keep xdist's order behind them.
    assert run.scopes_sent() == ["tests/test_b.py", "tests/test_c.py"]
    assert list(run.scheduler.workqueue) == ["tests/test_a.py", "tests/test_d.py"]

    assert run.scheduler.remove_node(crashed) is not None
    tail = ["tests/test_a.py", "tests/test_d.py", "tests/test_b.py"]
    assert list(run.scheduler.workqueue) == tail, "the heaviest unit is requeued at the tail"
    run.scheduler.schedule()
    assert list(run.scheduler.workqueue) == tail, "a later schedule() must not re-sort"

    for index in survivor.sent[0][:3]:
        run.scheduler.mark_test_complete(survivor, index)
    assert _scope(run.collection[survivor.sent[-1][0]]) == "tests/test_a.py", "the survivor pulls the head"
    assert len(run.config.lines) == 1


# --- BF-1006 (#1870): a replacement that has not collected yet gets no work until it registers ---

_SIX_FILES = {f"tests/test_{name}.py": 4 for name in "abcdef"}


def _after_one_death(make: Callable[[_Config], LoadFileScheduling]) -> tuple[_Run, _Node]:
    """Two workers each running one 4-test file; the first dies and its replacement is listed, still collecting."""
    run = _Run(make, _SIX_FILES)
    dead, _survivor = run.nodes
    assert run.scheduler.remove_node(dead) is not None, "premise: the dead worker had a test in flight"
    replacement = _Node("gw2", run.events)
    run.scheduler.add_node(replacement)
    return run, replacement


def _guarded_scheduler(config: _Config) -> LoadFileScheduling:
    return _ordered(config, _durations({scope: 1.0 for scope in _SIX_FILES}))


def test_a_second_death_while_the_replacement_collects_reports_the_crash_and_requeues_the_work() -> None:
    """Stock xdist raises KeyError here and DSession.worker_errordown swallows it: the second crashed test is never
    reported and the unit popped for the replacement is never sent. The subclass reports it and keeps every unit."""
    stock, _ = _after_one_death(_stock)
    with pytest.raises(KeyError):  # premise: stock xdist 3.8 hands the unregistered replacement a unit
        stock.scheduler.remove_node(stock.nodes[1])

    run, replacement = _after_one_death(_guarded_scheduler)
    survivor = run.nodes[1]
    in_flight = run.collection[survivor.sent[0][0]]
    assert run.scheduler.remove_node(survivor) == in_flight, "the lost worker's test is reported, so the run fails"
    assert replacement.sent == [] and run.scheduler.assigned_work[replacement] == {}
    assert len(run.scheduler.workqueue) == len(_SIX_FILES), "both dead workers' units are queued again"

    run.scheduler.add_node_collection(replacement, run.collection)
    run.scheduler.schedule()  # DSession.worker_collectionfinish does this once the replacement has collected
    assert replacement.sent, "the replacement gets work once it registers"
    run.nodes = [replacement]
    executed = run.run_to_completion()
    assert sorted(executed["gw2"]) == sorted(run.collection), "every test runs exactly once, on the replacement"


def test_a_schedule_while_a_replacement_collects_does_not_abort_the_run() -> None:
    """DSession.worker_collectionfinish calls schedule() whenever a worker has collected. Stock xdist then raises
    KeyError for a replacement still collecting, uncaught, and the run aborts with exit 3 (F-757)."""
    stock, _ = _after_one_death(_stock)
    with pytest.raises(KeyError):  # premise
        stock.scheduler.schedule()

    run, replacement = _after_one_death(_guarded_scheduler)
    run.scheduler.schedule()
    assert replacement.sent == [] and run.scheduler.assigned_work[replacement] == {}

    run.scheduler.add_node_collection(replacement, run.collection)
    run.scheduler.schedule()
    assert replacement.sent, "the replacement gets work once it registers"
    run.nodes = [run.nodes[1], replacement]
    executed = run.run_to_completion()
    assert sorted(sum(executed.values(), [])) == sorted(run.collection), "every test runs exactly once"


def test_a_replacement_whose_collection_xdist_refuses_takes_the_stock_path_and_aborts_the_run() -> None:
    """#1876 R2-5: xdist refuses a replacement's collection that differs from the official one by logging the
    difference and returning without registering it. Such a worker is not still collecting: the guard used to wait
    for it forever (a hang when no registered worker was left to take the queued unit). It now takes xdist's stock
    path, so the run aborts as stock xdist's does."""
    stock, stock_replacement = _after_one_death(_stock)
    stock.scheduler.add_node_collection(stock_replacement, stock.collection[:-1])
    assert stock_replacement not in stock.scheduler.registered_collections, "premise: xdist refuses the collection"
    with pytest.raises(KeyError):  # premise: DSession.worker_collectionfinish's schedule() then aborts stock xdist
        stock.scheduler.schedule()

    run, replacement = _after_one_death(_guarded_scheduler)
    run.scheduler.add_node_collection(replacement, run.collection[:-1])
    assert replacement not in run.scheduler.registered_collections
    assert run.scheduler.workqueue, "premise: a unit is queued for the replacement"
    with pytest.raises(KeyError):
        run.scheduler.schedule()
    assert replacement.sent == [], "nothing was sent to the refused worker"


def test_the_rebuild_is_in_place_with_the_same_scope_keys_and_work_unit_objects() -> None:
    class Recording(DurationOrderedLoadFileScheduling):
        before: list[tuple[str, dict[str, bool]]] | None = None

        def _assign_work_unit(self, node: Any) -> None:
            if self.before is None:
                self.before = list(self.workqueue.items())
            super()._assign_work_unit(node)

    durations = _durations(_RECORDED)
    run = _Run(lambda config: Recording(config, _QUIET, durations=durations), _SPEC, start=False)
    scheduler = run.scheduler
    queue = scheduler.workqueue

    scheduler.schedule()

    assert scheduler.workqueue is queue and isinstance(queue, OrderedDict)
    assert [scope for scope, _ in scheduler.before] == [  # xdist's own order, before the rebuild
        "tests/test_many.py",
        "tests/test_mid.py",
        "tests/test_unit.py",
        "tests/test_heavy.py",
    ]
    after = dict(queue)
    for assigned in scheduler.assigned_work.values():
        after.update(assigned)
    assert set(after) == {scope for scope, _ in scheduler.before}
    assert all(after[scope] is unit for scope, unit in scheduler.before)
    assert scheduler.collection == run.collection
    assert all(scheduler.registered_collections[node] == run.collection for node in run.nodes)


def test_scheduling_writes_nothing_to_disk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    committed = DURATIONS_PATH.read_bytes()
    spec, _ = _suite(1272)
    run = _Run(lambda config: make_duration_scheduler(config, _QUIET), spec, workers=3)

    run.run_to_completion()

    assert list(tmp_path.iterdir()) == []
    assert DURATIONS_PATH.read_bytes() == committed


def test_an_error_before_the_first_assignment_still_clears_the_one_shot_flag() -> None:
    run = _two_workers({"tests/test_a.py": 3}, _durations({"tests/test_a.py": 1.0}), workers=3, start=False)

    def refuse(*_: Any) -> None:
        raise RuntimeError("worker gone")

    run.nodes[2].shutdown = refuse  # type: ignore[method-assign]
    with pytest.raises(RuntimeError, match="worker gone"):
        run.scheduler.schedule()
    assert run.config.lines == []

    run.scheduler.schedule()

    assert run.config.lines == [], "the failed first distribution must not leave the order armed"


# --- Reporting: one line per non-empty session whose workers agree; silence otherwise ---


def _dead_nodes_run(*, with_terminal: bool = True) -> _Run:
    """Both workers die after collecting and before the first distribution."""
    run = _two_workers(_SPEC, _durations(_RECORDED), start=False, with_terminal=with_terminal)
    for node in run.nodes:
        assert run.scheduler.remove_node(node) is None
    run.scheduler.schedule()
    return run


def test_the_applied_line_counts_recorded_and_estimated_files() -> None:
    run = _two_workers(_SPEC, _durations(_RECORDED))

    assert run.config.lines == [
        f"{REPORT_PREFIX} heaviest 2 of 4 files first (one per worker), the rest in xdist's "
        f"count order (4 recorded, 0 estimated) from {DURATIONS_NAME}"
    ]


@pytest.mark.parametrize(
    ("unseen", "ellipsis"),
    [pytest.param(5, "", id="five-estimated-are-all-named"), pytest.param(8, ", ...", id="more-than-five-are-cut")],
)
def test_the_applied_line_names_at_most_five_estimated_files(unseen: int, ellipsis: str) -> None:
    spec = {f"tests/test_new_{number}.py": number for number in range(unseen, 0, -1)}
    spec["tests/test_known.py"] = 2
    run = _two_workers(spec, _durations({"tests/test_known.py": 3.0}, mean=0.5))

    named = ", ".join(f"tests/test_new_{number}.py" for number in range(unseen, unseen - 5, -1))
    assert run.config.lines == [
        f"{REPORT_PREFIX} heaviest 2 of {unseen + 1} files first (one per worker), the rest in "
        f"xdist's count order (1 recorded, {unseen} estimated at 0.5000 s/test; {named}{ellipsis}) "
        f"from {DURATIONS_NAME}"
    ]


def test_a_first_distribution_that_never_assigns_prints_order_not_applied() -> None:
    run = _dead_nodes_run()

    assert run.scheduler.collection == run.collection
    assert run.events == []
    [line] = run.config.lines
    assert line.startswith(f"{REPORT_PREFIX} order NOT applied")
    assert "heaviest" not in line


def test_an_empty_collection_prints_nothing() -> None:
    run = _two_workers({}, _durations(_RECORDED))

    assert run.scheduler.collection == []
    assert run.config.lines == []


def test_without_a_terminal_reporter_the_not_applied_line_is_a_logging_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING, logger=ds.__name__):
        run = _dead_nodes_run(with_terminal=False)

    records = [record for record in caplog.records if record.name == ds.__name__]
    assert [record.levelno for record in records] == [logging.WARNING]
    assert records[0].getMessage().startswith(f"{REPORT_PREFIX} order NOT applied")
    assert run.config.lines == []


def test_without_a_terminal_reporter_the_applied_line_is_a_logging_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING, logger=ds.__name__):
        _two_workers(_SPEC, _durations(_RECORDED), with_terminal=False)

    messages = [record.getMessage() for record in caplog.records if record.name == ds.__name__]
    assert messages == [
        f"{REPORT_PREFIX} heaviest 2 of 4 files first (one per worker), the rest in xdist's "
        f"count order (4 recorded, 0 estimated) from {DURATIONS_NAME}"
    ]


# --- Activation: when the hook returns the subclass, and when it must return None ------


@pytest.mark.parametrize("dist", ["each", "load", "loadscope", "loadgroup", "worksteal", "no"])
def test_other_dist_modes_return_none_without_printing(dist: str) -> None:
    config = _Config(dist=dist)

    assert make_duration_scheduler(config, _QUIET) is None
    assert config.lines == []


def test_no_loadscope_reorder_returns_none_and_prints_one_disabled_line() -> None:
    config = _Config(reorder=False)

    assert make_duration_scheduler(config, _QUIET) is None
    assert config.lines == [
        f"{REPORT_PREFIX} disabled (--no-loadscope-reorder); "
        "using xdist's stock LoadFileScheduling order"
    ]


def test_loadfile_with_the_committed_data_returns_the_subclass() -> None:
    config = _Config()

    scheduler = make_duration_scheduler(config, _QUIET)

    assert isinstance(scheduler, DurationOrderedLoadFileScheduling)
    assert isinstance(scheduler, LoadFileScheduling)
    assert isinstance(scheduler.workqueue, OrderedDict)
    assert scheduler.collection is None
    assert config.lines == [], "the line is printed when the order is applied, not when it is built"


def test_absent_data_returns_none_and_prints_one_disabled_line(tmp_path: Path) -> None:
    config = _Config()

    assert make_duration_scheduler(config, _QUIET, durations_path=tmp_path / "missing.json") is None
    assert config.lines == [
        f"{REPORT_PREFIX} disabled (missing.json is unreadable (FileNotFoundError)); "
        "using xdist's stock LoadFileScheduling order"
    ]


def test_a_directory_and_a_non_utf8_file_are_unreadable(tmp_path: Path) -> None:
    binary = tmp_path / "binary.json"
    binary.write_bytes(b"\xff\xfe\x00{")

    with pytest.raises(DurationDataError, match="unreadable"):
        load_file_durations(tmp_path)
    with pytest.raises(DurationDataError, match="UnicodeDecodeError"):
        load_file_durations(binary)


def _mutated(mutate: Callable[[dict[str, Any]], None]) -> Callable[[], str]:
    def build() -> str:
        payload = _valid_payload()
        mutate(payload)
        return json.dumps(payload)

    return build


def _with_source(**changes: Any) -> Callable[[], str]:
    return _mutated(lambda payload: payload["source"].update(changes))


def _with_top(**changes: Any) -> Callable[[], str]:
    return _mutated(lambda payload: payload.update(changes))


def _with_file_key(key: str) -> Callable[[], str]:
    return _mutated(lambda payload: payload.update(files={key: 1.0}))


def _swap_first_file_seconds(token: str) -> Callable[[], str]:
    return lambda: json.dumps(_valid_payload()).replace('"tests/test_a.py": 1.5', f'"tests/test_a.py": {token}')


def _without(*path: str) -> Callable[[], str]:
    def delete(payload: dict[str, Any]) -> None:
        holder = payload
        for key in path[:-1]:
            holder = holder[key]
        del holder[path[-1]]

    return _mutated(delete)


_INVALID_DATA: list[tuple[str, Callable[[], str], str]] = [
    ("malformed-json", lambda: "{", "not valid JSON"),
    ("deeply-nested-json", lambda: "[" * 100_000, "nested too deeply"),
    ("top-level-array", lambda: "[]", "must hold exactly"),
    ("duplicate-key", lambda: '{"schema_version": 1, "schema_version": 1}', "repeats a key"),
    ("nan-seconds", _swap_first_file_seconds("NaN"), "non-finite JSON constant NaN"),
    ("infinite-seconds", _swap_first_file_seconds("Infinity"), "non-finite JSON constant Infinity"),
    ("negative-infinite-seconds", _swap_first_file_seconds("-Infinity"), "non-finite JSON constant -Infinity"),
    ("overflowing-seconds", _swap_first_file_seconds("1e999"), "is not finite"),
    ("huge-integer-seconds", _swap_first_file_seconds("1" + "0" * 400), "is out of range"),
    ("schema-version-two", _with_top(schema_version=2), "schema_version must be 1"),
    ("schema-version-bool", _with_top(schema_version=True), "schema_version must be 1"),
    ("schema-version-string", _with_top(schema_version="1"), "schema_version must be 1"),
    ("missing-top-level-key", _without("mean_test_seconds"), "must hold exactly"),
    ("extra-top-level-key", _with_top(extra=1), "must hold exactly"),
    ("source-not-an-object", _with_top(source=[]), "source must hold exactly"),
    ("source-missing-key", _without("source", "testcases"), "source must hold exactly"),
    ("source-extra-key", _with_source(extra=1), "source must hold exactly"),
    ("source-junit-with-a-path", _with_source(junit="logs/run.xml"), "source.junit must be a file basename"),
    ("source-junit-with-a-backslash", _with_source(junit="logs\\run.xml"), "source.junit must be a file basename"),
    ("source-collection-empty", _with_source(collection=""), "source.collection must be a file basename"),
    ("source-sha-uppercase", _with_source(junit_sha256="A" * 64), "64 lowercase hex"),
    ("source-sha-short", _with_source(collection_sha256="a" * 63), "64 lowercase hex"),
    ("source-sha-trailing-newline", _with_source(junit_sha256="a" * 64 + "\n"), "64 lowercase hex"),
    ("source-testcases-bool", _with_source(testcases=True), "source.testcases must be an int > 0"),
    ("source-testcases-zero", _with_source(testcases=0), "source.testcases must be an int > 0"),
    ("source-testcases-float", _with_source(testcases=10.0), "source.testcases must be an int > 0"),
    ("source-total-negative", _with_source(total_seconds=-1.0), "source.total_seconds must be >= 0"),
    ("source-total-bool", _with_source(total_seconds=True), "source.total_seconds is not a number"),
    ("mean-bool", _with_top(mean_test_seconds=True), "mean_test_seconds is not a number"),
    ("mean-string", _with_top(mean_test_seconds="0.5"), "mean_test_seconds is not a number"),
    ("mean-zero", _with_top(mean_test_seconds=0), "mean_test_seconds must be > 0"),
    ("mean-negative", _with_top(mean_test_seconds=-0.1), "mean_test_seconds must be > 0"),
    ("seconds-bool", _with_top(files={"tests/test_a.py": True}), "is not a number"),
    ("seconds-string", _with_top(files={"tests/test_a.py": "1.5"}), "is not a number"),
    ("seconds-negative", _with_top(files={"tests/test_a.py": -1}), "must be >= 0"),
    ("files-empty", _with_top(files={}), "files must be a non-empty object"),
    ("files-not-an-object", _with_top(files=[]), "files must be a non-empty object"),
    ("key-absolute-posix", _with_file_key("/abs/test_a.py"), "relative test path"),
    ("key-absolute-windows", _with_file_key("C:/abs/test_a.py"), "relative test path"),
    ("key-backslash", _with_file_key("tests\\test_a.py"), "relative test path"),
    ("key-dotdot-segment", _with_file_key("tests/../test_a.py"), "relative test path"),
    ("key-nodeid", _with_file_key("tests/test_a.py::test_one"), "relative test path"),
    ("key-empty", _with_file_key(""), "relative test path"),
]


def test_the_baseline_payload_the_invalid_cases_start_from_is_valid(tmp_path: Path) -> None:
    path = tmp_path / "file_durations.json"
    path.write_text(json.dumps(_valid_payload()), encoding="utf-8")

    loaded = load_file_durations(path)

    assert dict(loaded.files) == {"tests/test_a.py": 1.5, "tests/test_b.py": 0.0}
    assert loaded.mean_test_seconds == 0.5
    with pytest.raises(TypeError):
        loaded.files["tests/test_c.py"] = 1.0  # type: ignore[index]


def test_whole_number_seconds_load_as_floats(tmp_path: Path) -> None:
    path = tmp_path / "file_durations.json"
    path.write_text(_with_top(files={"tests/test_a.py": 3})(), encoding="utf-8")

    assert dict(load_file_durations(path).files) == {"tests/test_a.py": 3.0}


@pytest.mark.parametrize(
    ("build", "message"),
    [pytest.param(build, message, id=name) for name, build, message in _INVALID_DATA],
)
def test_invalid_data_is_refused_and_the_stock_order_is_used(
    tmp_path: Path, build: Callable[[], str], message: str
) -> None:
    path = tmp_path / "file_durations.json"
    path.write_text(build(), encoding="utf-8")

    with pytest.raises(DurationDataError) as refused:
        load_file_durations(path)
    assert message in str(refused.value)

    config = _Config()
    assert make_duration_scheduler(config, _QUIET, durations_path=path) is None
    [line] = config.lines
    assert line.startswith(f"{REPORT_PREFIX} disabled (")
    assert line.endswith("); using xdist's stock LoadFileScheduling order")


@pytest.fixture
def digit_limit() -> Iterator[int]:
    """Python's default cap on int<->str conversion, restored afterwards, whatever the environment sets."""
    previous = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(4300)
    try:
        yield 4300
    finally:
        sys.set_int_max_str_digits(previous)


def _huge_integer_in(place: str, digits: int) -> str:
    huge = "1" + "0" * digits
    swaps = {
        "a-file-seconds-value": ('"tests/test_a.py": 1.5', f'"tests/test_a.py": {huge}'),
        "the-source-testcases-count": ('"testcases": 10', f'"testcases": {huge}'),
        "the-mean": ('"mean_test_seconds": 0.5', f'"mean_test_seconds": {huge}'),
        "the-schema-version": ('"schema_version": 1', f'"schema_version": {huge}'),
    }
    old, new = swaps[place]
    text = json.dumps(_valid_payload())
    assert old in text
    return text.replace(old, new)


@pytest.mark.parametrize(
    "place",
    ["a-file-seconds-value", "the-source-testcases-count", "the-mean", "the-schema-version"],
)
def test_an_integer_beyond_the_digit_limit_falls_back_to_the_stock_order(
    tmp_path: Path, digit_limit: int, place: str
) -> None:
    """The parser raises a plain ValueError for it; that must not escape as an INTERNALERROR."""
    path = tmp_path / "file_durations.json"
    path.write_text(_huge_integer_in(place, digit_limit), encoding="utf-8")

    with pytest.raises(DurationDataError, match="cannot be parsed"):
        load_file_durations(path)
    config = _Config()
    assert make_duration_scheduler(config, _QUIET, durations_path=path) is None
    assert config.lines == [
        f"{REPORT_PREFIX} disabled (file_durations.json cannot be parsed "
        "(Exceeds the limit (4300 digits) for integer string conversion)); "
        "using xdist's stock LoadFileScheduling order"
    ]


@pytest.mark.parametrize(
    ("raised", "reason"),
    [
        pytest.param(ValueError("first clause: detail\nsecond line"), "first clause", id="first-clause-only"),
        pytest.param(ValueError(), "ValueError", id="no-message-names-the-type"),
        pytest.param(ValueError("\nonly a second line"), "ValueError", id="blank-first-line-names-the-type"),
    ],
)
def test_any_other_parser_value_error_is_bad_data_with_one_line_of_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, raised: ValueError, reason: str
) -> None:
    path = tmp_path / "file_durations.json"
    path.write_text(json.dumps(_valid_payload()), encoding="utf-8")

    def refuse(*_: Any, **__: Any) -> Any:
        raise raised

    monkeypatch.setattr(ds.json, "loads", refuse)
    config = _Config()

    assert make_duration_scheduler(config, _QUIET, durations_path=path) is None
    assert config.lines == [
        f"{REPORT_PREFIX} disabled (file_durations.json cannot be parsed ({reason})); "
        "using xdist's stock LoadFileScheduling order"
    ]


@pytest.mark.parametrize(
    ("build", "reason"),
    [
        pytest.param(
            _swap_first_file_seconds("NaN"), "non-finite JSON constant NaN", id="non-finite-constant"
        ),
        pytest.param(
            lambda: '{"schema_version": 1, "schema_version": 1}',
            "a JSON object repeats a key",
            id="repeated-key",
        ),
    ],
)
def test_a_refusal_raised_by_a_parser_hook_keeps_its_own_reason(
    tmp_path: Path, build: Callable[[], str], reason: str
) -> None:
    """Our hooks raise DurationDataError, itself a ValueError: the generic translation must not re-wrap it."""
    path = tmp_path / "file_durations.json"
    path.write_text(build(), encoding="utf-8")

    with pytest.raises(DurationDataError) as refused:
        load_file_durations(path)

    assert str(refused.value) == reason


def test_the_loader_applies_the_generators_key_rule_and_has_none_of_its_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rule = tmp_path / "gen_file_durations.py"
    rule.write_text(
        "def file_key_problem(key):\n"
        "    return f'stub refuses {key}' if key == 'tests/test_b.py' else None\n",
        encoding="utf-8",
    )
    path = tmp_path / "file_durations.json"
    path.write_text(json.dumps(_valid_payload()), encoding="utf-8")
    assert load_file_durations(path), "the real rule accepts this payload"
    monkeypatch.setattr(ds, "_GENERATOR_PATH", rule)

    with pytest.raises(DurationDataError, match="stub refuses tests/test_b.py"):
        load_file_durations(path)
    path.write_text(_with_file_key("/abs/test_a.py")(), encoding="utf-8")
    assert dict(load_file_durations(path).files) == {"/abs/test_a.py": 1.0}, "no private copy of the rule"


def test_the_key_rule_comes_from_the_real_generator_script() -> None:
    assert ds._GENERATOR_PATH == REPO_ROOT / "scripts" / "gen_file_durations.py"
    assert ds._GENERATOR_PATH.is_file()


@pytest.mark.parametrize(
    ("body", "failure"),
    [
        pytest.param(None, "FileNotFoundError", id="script-missing"),
        pytest.param("def broken(:\n", "SyntaxError", id="script-does-not-compile"),
        pytest.param("VALUE = 1\n", "AttributeError", id="script-has-no-rule"),
        pytest.param("file_key_problem = 42\n", "file_key_problem is not callable", id="rule-is-not-callable"),
        pytest.param("raise RuntimeError('boom')\n", "RuntimeError", id="script-fails-on-import"),
        pytest.param("raise SystemExit(3)\n", "SystemExit", id="script-exits-on-import"),
        pytest.param(
            "class Stop(BaseException):\n    pass\n\n\nraise Stop\n",
            "Stop",
            id="script-raises-a-non-exception-base-exception",
        ),
    ],
)
def test_an_unloadable_key_rule_falls_back_to_the_stock_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: str | None, failure: str
) -> None:
    script = tmp_path / "gen_file_durations.py"
    if body is not None:
        script.write_text(body, encoding="utf-8")
    monkeypatch.setattr(ds, "_GENERATOR_PATH", script)
    config = _Config()

    assert make_duration_scheduler(config, _QUIET) is None
    assert config.lines == [
        f"{REPORT_PREFIX} disabled (cannot load the key rule from gen_file_durations.py ({failure})); "
        "using xdist's stock LoadFileScheduling order"
    ]


@pytest.mark.parametrize(
    ("body", "failure"),
    [
        pytest.param("def file_key_problem(key):\n    raise RuntimeError('boom')\n", "RuntimeError", id="rule-raises"),
        pytest.param("def file_key_problem(key):\n    raise SystemExit(2)\n", "SystemExit", id="rule-exits"),
        pytest.param("def file_key_problem(key):\n    return 1 / 0\n", "ZeroDivisionError", id="rule-divides-by-zero"),
        pytest.param(
            "class Stop(BaseException):\n    pass\n\n\n"
            "def file_key_problem(key):\n    raise Stop\n",
            "Stop",
            id="rule-raises-a-non-exception-base-exception",
        ),
    ],
)
def test_a_key_rule_that_fails_when_called_falls_back_to_the_stock_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: str, failure: str
) -> None:
    script = tmp_path / "gen_file_durations.py"
    script.write_text(body, encoding="utf-8")
    path = tmp_path / "file_durations.json"
    path.write_text(json.dumps(_valid_payload()), encoding="utf-8")
    monkeypatch.setattr(ds, "_GENERATOR_PATH", script)
    config = _Config()

    with pytest.raises(DurationDataError, match="the key rule failed on 'tests/test_a.py'"):
        load_file_durations(path)
    assert make_duration_scheduler(config, _QUIET, durations_path=path) is None
    assert config.lines == [
        f"{REPORT_PREFIX} disabled (the key rule failed on 'tests/test_a.py' ({failure})); "
        "using xdist's stock LoadFileScheduling order"
    ]


@pytest.mark.parametrize(
    "body",
    ["raise KeyboardInterrupt\n", "def file_key_problem(key):\n    raise KeyboardInterrupt\n"],
    ids=["at-import", "when-called"],
)
def test_a_keyboard_interrupt_from_the_key_rule_still_propagates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: str
) -> None:
    """The operator's Ctrl-C is not bad data: nothing may turn it into a fallback."""
    script = tmp_path / "gen_file_durations.py"
    script.write_text(body, encoding="utf-8")
    path = tmp_path / "file_durations.json"
    path.write_text(json.dumps(_valid_payload()), encoding="utf-8")
    monkeypatch.setattr(ds, "_GENERATOR_PATH", script)
    config = _Config()

    with pytest.raises(KeyboardInterrupt):
        load_file_durations(path)
    with pytest.raises(KeyboardInterrupt):
        make_duration_scheduler(config, _QUIET, durations_path=path)
    assert config.lines == []


def test_loading_the_key_rule_writes_no_bytecode_and_registers_no_module(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Path-loading must leave the scripts directory exactly as it found it."""
    monkeypatch.setattr(sys, "dont_write_bytecode", False)
    monkeypatch.setattr(sys, "pycache_prefix", None)
    real = ds._GENERATOR_PATH
    control, isolated = tmp_path / "control", tmp_path / "isolated"
    for directory in (control, isolated):
        directory.mkdir()
        shutil.copy(real, directory / real.name)
    # The premise: the ordinary import machinery does leave a bytecode cache beside a script,
    # so an empty directory below proves something.
    spec = importlib.util.spec_from_file_location("_ad1270f_control", control / real.name)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(importlib.util.module_from_spec(spec))
    assert (control / "__pycache__").is_dir()
    monkeypatch.setattr(ds, "_GENERATOR_PATH", isolated / real.name)

    durations = load_file_durations()
    assert make_duration_scheduler(_Config(), _QUIET) is not None

    assert len(durations.files) > 1000, "every committed key went through the loaded rule"
    assert [path.name for path in isolated.rglob("*")] == [real.name]
    assert not [name for name in sys.modules if name.startswith("_ad1270f_file_key")]


@pytest.mark.parametrize("name", ["schedule", "_assign_work_unit"])
def test_missing_xdist_internals_return_none_and_print_one_disabled_line(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.setattr(LoadScopeScheduling, name, None)
    config = _Config()

    assert make_duration_scheduler(config, _QUIET) is None
    [line] = config.lines
    assert line == (
        f"{REPORT_PREFIX} disabled (xdist LoadFileScheduling has no {name}); "
        "using xdist's stock LoadFileScheduling order"
    )


@pytest.mark.parametrize(("attribute", "value"), [("workqueue", {}), ("collection", [])])
def test_an_unexpected_initial_state_is_not_used(
    monkeypatch: pytest.MonkeyPatch, attribute: str, value: Any
) -> None:
    original = LoadFileScheduling.__init__

    def init(self: LoadFileScheduling, config: Any, log: Any = None) -> None:
        original(self, config, log)
        setattr(self, attribute, value)

    monkeypatch.setattr(LoadFileScheduling, "__init__", init)
    config = _Config()

    assert make_duration_scheduler(config, _QUIET) is None
    [line] = config.lines
    assert line.startswith(f"{REPORT_PREFIX} disabled (") and "OrderedDict" in line


# --- The conftest hook: registration and delegation ------------------------------------


def _registered_hook_impls(config: pytest.Config) -> list[Any]:
    caller = config.pluginmanager.hook.pytest_xdist_make_scheduler
    return [
        impl
        for impl in caller.get_hookimpls()
        if Path(impl.function.__code__.co_filename).resolve() == _CONFTEST
    ]


def test_the_conftest_hookimpl_is_registered_optional_and_neither_first_nor_last(
    pytestconfig: pytest.Config,
) -> None:
    [impl] = _registered_hook_impls(pytestconfig)

    assert impl.function.__name__ == "pytest_xdist_make_scheduler"
    assert impl.optionalhook is True
    assert not impl.tryfirst and not impl.trylast
    assert not impl.hookwrapper and not impl.wrapper
    assert tuple(impl.argnames) == ("config", "log")


def test_the_hook_delegates_to_make_duration_scheduler_with_its_own_arguments(
    pytestconfig: pytest.Config, monkeypatch: pytest.MonkeyPatch
) -> None:
    [impl] = _registered_hook_impls(pytestconfig)
    seen: list[tuple[Any, Any]] = []
    sentinel = object()
    monkeypatch.setattr(
        ds, "make_duration_scheduler", lambda config, log: seen.append((config, log)) or sentinel
    )
    config = _Config()

    assert impl.function(config, _QUIET) is sentinel
    assert seen == [(config, _QUIET)]


def test_pluggy_dispatch_reaches_the_conftest_hook_and_returns_the_subclass(
    pytestconfig: pytest.Config,
) -> None:
    result = pytestconfig.pluginmanager.hook.pytest_xdist_make_scheduler(
        config=_Config(), log=_QUIET
    )

    assert isinstance(result, DurationOrderedLoadFileScheduling)


def test_pluggy_dispatch_for_another_dist_mode_does_not_return_the_subclass(
    pytestconfig: pytest.Config,
) -> None:
    result = pytestconfig.pluginmanager.hook.pytest_xdist_make_scheduler(
        config=_Config(dist="load"), log=_QUIET
    )

    assert not isinstance(result, DurationOrderedLoadFileScheduling)


# --- The committed data, the xdist pin, and the canonical wrapper's checks --------------


def test_the_committed_durations_file_loads_as_valid() -> None:
    durations = load_file_durations(DURATIONS_PATH)

    assert len(durations.files) > 1000
    assert 0 < durations.mean_test_seconds < 5
    assert all(path.startswith("tests/") and path.endswith(".py") for path in durations.files)


def test_xdist_is_the_version_the_private_internals_were_verified_against() -> None:
    """The override leans on ``LoadScopeScheduling._assign_work_unit`` (private) and on
    ``schedule()`` calling it only after the whole work queue is built. ``uv.lock`` pins
    3.8.0. When xdist is upgraded, re-verify the first-pop contract the scheduling tests
    above encode, then move this pin."""
    assert xdist.__version__.startswith("3.8."), (
        f"xdist {xdist.__version__}: re-verify DurationOrderedLoadFileScheduling against "
        "its LoadScopeScheduling.schedule, then update this pin"
    )
    assert LoadFileScheduling._assign_work_unit is LoadScopeScheduling._assign_work_unit
    assert LoadFileScheduling.schedule is LoadScopeScheduling.schedule
    # #1876 R2-5: the override reads a refused collection as "returned without registering the worker".
    assert LoadFileScheduling.add_node_collection is LoadScopeScheduling.add_node_collection
    assert list(inspect.signature(LoadScopeScheduling._assign_work_unit).parameters) == ["self", "node"]


@pytest.fixture(scope="module")
def gate() -> Iterator[ModuleType]:
    """The unmodified wrapper, under a private module name so nothing else sees it."""
    name = "_ad1270f_p14_run_test_gate"
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / "scripts" / "run_test_gate.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.modules.pop(name, None)


def _validate_with_the_wrapper(
    gate: ModuleType, tmp_path: Path, run: _Run, executed: dict[str, list[str]]
) -> Any:
    """Write the per-worker manifests ``scripts/_gate_pytest_plugin.py`` would write, then validate."""
    directory = tmp_path / "workers"
    directory.mkdir()
    collected = sorted(run.collection)
    digest = gate._node_digest(collected)
    for worker, nodeids in executed.items():
        payload: dict[str, Any] = {
            "schema_version": 1,
            "worker_id": worker,
            "exitstatus": 0,
            "collection_count": len(collected),
            "collection_sha256": digest,
            "final_count": len(collected),
            "final_sha256": digest,
            "removed_nodeids": [],
            "added_nodeids": [],
            "executed_nodeids": sorted(nodeids),
        }
        if worker == "gw0":
            payload["collected_nodeids"] = collected
            payload["collected_files"] = sorted({_scope(nodeid) for nodeid in collected})
        (directory / f"{worker}.json").write_text(json.dumps(payload), encoding="utf-8")
    # BF-1006 (#1870): the worker-exit log the wrapper's plugin writes in the controller, every worker finishing clean.
    exit_log = tmp_path / "run.workers.jsonl"
    exit_log.write_text(
        "".join(
            json.dumps({"event": "down", "worker": worker, "error": None, "exitstatus": 0}) + "\n"
            for worker in executed
        ),
        encoding="utf-8",
    )
    return gate._validate_collection_manifests(
        directory,
        tmp_path / "run.collection.json",
        expected_workers=len(run.nodes),
        required_test_files=set(),
        junit_totals=gate.JUnitTotals(
            tests=len(collected), failures=0, errors=0, skipped=0, time_seconds=1.0
        ),
        worker_exit_log=exit_log,
    )


def _suite(seed: int) -> tuple[dict[str, int], FileDurations]:
    rng = random.Random(seed)
    spec = {f"tests/test_{number:02d}.py": rng.randint(1, 9) for number in range(25)}
    recorded = {path: round(rng.uniform(0.0, 40.0), 1) for path in list(spec)[:20]}
    return spec, _durations(recorded, mean=0.6)


def test_manifests_from_a_scheduled_run_pass_the_unmodified_wrapper_check(
    gate: ModuleType, tmp_path: Path
) -> None:
    spec, durations = _suite(1271)
    run = _two_workers(spec, durations, workers=4)
    executed = run.run_to_completion()

    totals = _validate_with_the_wrapper(gate, tmp_path, run, executed)

    artifact = json.loads((tmp_path / "run.collection.json").read_bytes())
    assert totals.nodes == len(run.collection) == artifact["collection_count"]
    assert totals.workers == 4
    assert totals.workers_lost == 0
    assert sum(artifact["worker_execution_counts"].values()) == len(run.collection)
    assert sorted(artifact["executed_nodeids"]) == sorted(run.collection)


class _LosesTheLightestUnit(DurationOrderedLoadFileScheduling):
    """A broken scheduler: it quietly drops one unassigned work unit."""

    _dropped = False

    def _assign_work_unit(self, node: Any) -> None:
        super()._assign_work_unit(node)
        if not self._dropped and self.workqueue:
            self._dropped = True
            self.workqueue.popitem(last=True)


def test_a_subclass_that_drops_one_work_unit_is_rejected_by_the_wrapper_check(
    gate: ModuleType, tmp_path: Path
) -> None:
    durations = _durations(_RECORDED)
    run = _Run(
        lambda config: _LosesTheLightestUnit(config, _QUIET, durations=durations), _SPEC
    )
    executed = run.run_to_completion()

    missing = [nodeid for nodeid in run.collection if nodeid not in sum(executed.values(), [])]
    assert missing == [f"tests/test_unit.py::test_{number}" for number in range(3)]
    with pytest.raises(RuntimeError, match="execution does not match protected collection") as refused:
        _validate_with_the_wrapper(gate, tmp_path, run, executed)
    assert "tests/test_unit.py::test_0" in str(refused.value)


# --- A real xdist run: the half the fake harness cannot show -----------------------------

#: A throwaway project's conftest: the real hook and the real scheduler (only the durations
#: path is redirected, and for the fault tests the key-rule script), a spy that notes each
#: work unit as the controller hands it out, and an autouse fixture so every test records
#: its own execution, independently of xdist.
_REAL_RUN_CONFTEST = '''\
import json
import os
import uuid
from pathlib import Path

import pytest

from tests.fixtures import duration_scheduler

DISPATCHED = []


@pytest.hookimpl(optionalhook=True)
def pytest_xdist_make_scheduler(config, log):
    if os.environ.get("AD1270F_GENERATOR"):
        duration_scheduler._GENERATOR_PATH = Path(os.environ["AD1270F_GENERATOR"])
    scheduler = duration_scheduler.make_duration_scheduler(
        config, log, durations_path=Path(os.environ["AD1270F_DURATIONS"])
    )
    if scheduler is not None:
        assign = scheduler._assign_work_unit

        def recording(node):
            assign(node)
            DISPATCHED.append(list(scheduler.assigned_work[node])[-1])

        scheduler._assign_work_unit = recording
    return scheduler


def pytest_sessionfinish(session):
    if DISPATCHED:
        Path(os.environ["AD1270F_DISPATCHED"]).write_text(json.dumps(DISPATCHED), encoding="utf-8")


@pytest.fixture(autouse=True)
def _record_execution(request):
    (Path(os.environ["AD1270F_RAN"]) / (uuid.uuid4().hex + ".txt")).write_text(
        request.node.nodeid, encoding="utf-8"
    )
'''
_PARAMETER_IDS = ["a/b", "x::y", "plain", "with space", "q", "r", "s"]


def _write_real_run_project(project: Path) -> list[str]:
    """Four test files (7, 4, 3 and 2 tests, ``::`` and ``/`` in some ids); returns their node IDs."""
    project.mkdir()
    (project / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (project / "conftest.py").write_text(_REAL_RUN_CONFTEST, encoding="utf-8")
    nodes: list[str] = []
    for name, count in (("test_heavy.py", 2), ("test_mid.py", 4), ("test_unseen.py", 3)):
        body = "".join(f"def test_{number}():\n    pass\n\n\n" for number in range(count))
        (project / name).write_text(body, encoding="utf-8")
        nodes += [f"{name}::test_{number}" for number in range(count)]
    (project / "test_many.py").write_text(
        "import pytest\n\n\n"
        f"@pytest.mark.parametrize('value', {_PARAMETER_IDS!r})\n"
        "def test_value(value):\n    pass\n",
        encoding="utf-8",
    )
    nodes += [f"test_many.py::test_value[{value}]" for value in _PARAMETER_IDS]
    return nodes


class _RealRun(NamedTuple):
    process: subprocess.CompletedProcess[str]
    nodes: list[str]
    ran: Path
    dispatched: Path
    junit: Path

    @property
    def output(self) -> str:
        return self.process.stdout + self.process.stderr

    def report_lines(self) -> list[str]:
        return [line for line in self.process.stdout.splitlines() if line.startswith(REPORT_PREFIX)]

    def executed(self) -> list[str]:
        """Each test's own record of having run, sorted: independent of xdist's reports."""
        return sorted(path.read_text(encoding="utf-8") for path in self.ran.iterdir())


def _run_real_xdist(tmp_path: Path, *, generator: Path | None = None) -> _RealRun:
    """A real ``pytest -n 2 --dist=loadfile`` over the throwaway project, with the hook active."""
    project = tmp_path / "project"
    nodes = _write_real_run_project(project)
    durations = tmp_path / "file_durations.json"
    payload = _valid_payload()
    payload["source"].update(testcases=len(nodes), total_seconds=96.0)
    payload["files"] = {"test_heavy.py": 90.0, "test_mid.py": 5.0, "test_many.py": 1.0}
    durations.write_text(json.dumps(payload), encoding="utf-8")
    ran, dispatched, junit = tmp_path / "ran", tmp_path / "dispatched.json", tmp_path / "junit.xml"
    ran.mkdir()
    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("PYTEST_", "PROBOS_GATE_"))
    }
    environment.update(
        PYTHONPATH=os.pathsep.join(filter(None, [str(REPO_ROOT), environment.get("PYTHONPATH", "")])),
        PYTHONDONTWRITEBYTECODE="1",
        AD1270F_DURATIONS=str(durations),
        AD1270F_RAN=str(ran),
        AD1270F_DISPATCHED=str(dispatched),
    )
    if generator is not None:
        environment["AD1270F_GENERATOR"] = str(generator)
    process = subprocess.run(
        [
            sys.executable, "-m", "pytest", str(project), "-c", str(project / "pytest.ini"),
            "--rootdir", str(project), "-q", "-n", "2", "--dist=loadfile",
            "-p", "no:cacheprovider", "-p", "no:randomly", f"--junitxml={junit}",
        ],
        cwd=project, env=environment, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=120,
    )
    return _RealRun(process, nodes, ran, dispatched, junit)


def test_a_completed_real_xdist_run_executes_every_node_exactly_once_heaviest_files_first_rest_in_count_order(
    tmp_path: Path,
) -> None:
    """Real ``pytest -n 2 --dist=loadfile`` with the hook active (only the durations path is
    redirected). The fake harness above cannot show that a real DSession, real workers and
    real reports run each collected node once; this does, and it records the dispatch order
    on the controller so the order effect is shown without depending on timing."""
    real = _run_real_xdist(tmp_path)

    assert real.process.returncode == 0, real.output
    assert re.search(rf"\b{len(real.nodes)} passed\b", real.process.stdout), real.output
    assert real.report_lines() == [
        "AD-1270f duration scheduler: heaviest 2 of 4 files first (one per worker), the rest in "
        "xdist's count order (3 recorded, 1 estimated at 0.5000 s/test; test_unseen.py) "
        "from tests/fixtures/file_durations.json"
    ]
    assert json.loads(real.dispatched.read_text(encoding="utf-8")) == [
        "test_heavy.py", "test_mid.py", "test_many.py", "test_unseen.py",
    ], (
        "the two heaviest files (90 s, 5 s) start the two workers; the rest follow in xdist's "
        "count order, many (7 tests) before unseen (3 tests), though unseen weighs more (1.5 s) "
        "than many (1.0 s) and full longest-first would send it first"
    )
    assert real.executed() == sorted(real.nodes), "every collected node ran exactly once"
    reported = [
        (element.get("classname"), element.get("name"))
        for element in ET.parse(real.junit).getroot().iter("testcase")
    ]
    assert len(reported) == len(real.nodes) == len(set(reported))


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        pytest.param(
            "def file_key_problem(key):\n    raise RuntimeError('boom')\n",
            "the key rule failed on 'test_heavy.py' (RuntimeError)",
            id="rule-raises",
        ),
        pytest.param(
            "raise SystemExit(5)\n",
            "cannot load the key rule from gen_file_durations.py (SystemExit)",
            id="script-exits-on-import",
        ),
    ],
)
def test_a_faulty_key_rule_never_ends_a_real_run_it_falls_back_to_xdists_own_scheduler(
    tmp_path: Path, body: str, reason: str
) -> None:
    """An exception or SystemExit from the borrowed key rule used to escape the hook: a real
    run then ended in INTERNALERROR (exit 3) instead of running the stock scheduler."""
    script = tmp_path / "gen_file_durations.py"
    script.write_text(body, encoding="utf-8")

    real = _run_real_xdist(tmp_path, generator=script)

    assert real.process.returncode == 0, real.output
    assert "INTERNALERROR" not in real.output
    assert re.search(rf"\b{len(real.nodes)} passed\b", real.process.stdout), real.output
    assert real.report_lines() == [
        f"{REPORT_PREFIX} disabled ({reason}); using xdist's stock LoadFileScheduling order"
    ]
    assert not real.dispatched.exists(), "no scheduler of ours ran: xdist's own did"
    assert real.executed() == sorted(real.nodes), "every collected node ran exactly once"


# --- #1876 R2-5: a real replacement worker, its collection matching or refused ---------------

#: The real hook, and CI's stall watchdog (BF-985) in every process of the run (#1968). The dispatch spy of
#: ``_REAL_RUN_CONFTEST`` reads the unit just assigned to the worker, which a guarded return never assigns.
#: 41 s without a test event: a healthy run takes about 5 s and is never dumped, two dumps fit inside the 120 s
#: timeout, and an odd bound puts the first one between the controller's 2 s wakes (BF-1030 S3b).
_REPLACEMENT_CONFTEST = '''\
import os
from pathlib import Path

import pytest

from scripts._ci_shard_pytest_plugin import StallWatchdog
from tests.fixtures import duration_scheduler


def pytest_configure(config):
    name = getattr(config, "workerinput", {"workerid": "controller"})["workerid"]
    stream = Path(__file__).with_name(f"stacks-{name}.txt").open("w", encoding="utf-8")
    watchdog = StallWatchdog(stream=stream, stall_seconds=41)
    watchdog.arm()
    config.pluginmanager.register(watchdog, "ad1270f-stall-watchdog")


@pytest.hookimpl(optionalhook=True)
def pytest_xdist_make_scheduler(config, log):
    return duration_scheduler.make_duration_scheduler(
        config, log, durations_path=Path(os.environ["AD1270F_DURATIONS"])
    )
'''
#: Dies the first time it runs (a marker beside it), so xdist starts a replacement. With ``DIFFERS`` the replacement
#: collects one test more than the two original workers did, so xdist refuses its collection.
_DIES_ONCE = '''\
import os
from pathlib import Path

DIFFERS = None
DIED = Path(__file__).with_name("died-once")


def test_dies():
    if not DIED.exists():
        DIED.write_text("1", encoding="utf-8")
        os._exit(1)
    Path(__file__).with_name("ran-again").write_text("1", encoding="utf-8")


if DIFFERS and DIED.exists():

    def test_collected_only_after_the_crash():
        pass
'''


def _stack_files(project: Path) -> list[Path]:
    """#1968: the stack file of each process of a nested run that reached ``pytest_configure``."""
    return sorted(project.glob("stacks-*.txt"))


def _stall_report(project: Path, stalled: subprocess.TimeoutExpired) -> str:
    """#1968: what a nested run left behind when it outlived its timeout.

    An empty stack file belongs to a process that ended, or that was never silent for the watchdog's bound.
    """
    parts = [f"the nested run was still open after {stalled.timeout} s"]
    for name in ("died-once", "ran-again"):
        parts.append(f"{name}: {'present' if (project / name).exists() else 'absent'}")
    sections: list[tuple[str, str | bytes | None]] = [
        ("nested stdout", stalled.stdout),
        ("nested stderr", stalled.stderr),
    ]
    sections += [(path.name, path.read_bytes()) for path in _stack_files(project)]
    for title, text in sections:
        shown = text.decode("utf-8", "replace") if isinstance(text, bytes) else (text or "")
        parts.append(f"--- {title} ---\n{shown.strip() or '(empty)'}")
    return "\n".join(parts)


def _run_replacement_project(project: Path, durations: Path) -> subprocess.CompletedProcess[str]:
    """A real ``pytest -n 2 --dist=loadfile`` over ``project``; one that stalls fails with :func:`_stall_report`."""
    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("PYTEST_", "PROBOS_GATE_"))
    }
    environment.update(
        PYTHONPATH=os.pathsep.join(filter(None, [str(REPO_ROOT), environment.get("PYTHONPATH", "")])),
        PYTHONDONTWRITEBYTECODE="1",
        AD1270F_DURATIONS=str(durations),
    )
    try:
        return subprocess.run(
            [
                sys.executable, "-m", "pytest", str(project), "-c", str(project / "pytest.ini"),
                "--rootdir", str(project), "-q", "-n", "2", "--dist=loadfile",
                "-p", "no:cacheprovider", "-p", "no:randomly",
            ],
            cwd=project, env=environment, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=120,
        )
    except subprocess.TimeoutExpired as stalled:
        pytest.fail(_stall_report(project, stalled), pytrace=False)


def test_a_nested_run_that_stalls_reports_where_each_of_its_processes_stood(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """#1968: the nightly's map capture met this timeout on three nights, and its log said nothing of the nested run.

    The nested run's own conftest makes and arms the files here. Only the dump timer and the run itself are stand-ins:
    ``test_ci_shard_pytest_plugin.py`` shows a real timer dumping a silent controller and worker, and the real run
    below shows that each of its processes makes its file.
    """
    project = tmp_path / "project"
    project.mkdir()
    conftest = project / "conftest.py"
    conftest.write_text(_REPLACEMENT_CONFTEST, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("ad1270f_replacement_conftest", conftest)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    armed: list[tuple[int, bool, Any]] = []
    monkeypatch.setattr(
        faulthandler,
        "dump_traceback_later",
        lambda seconds, *, repeat, file: armed.append((seconds, repeat, file)),
    )

    # gw0 is the lost worker: it ends before any dump. gw2 is its replacement.
    stood = {"controller": "in loop_once", "gw0": "", "gw2": "in test_dies"}
    for name, stack in stood.items():
        config = SimpleNamespace(pluginmanager=pytest.PytestPluginManager())
        if name != "controller":
            config.workerinput = {"workerid": name}
        module.pytest_configure(config)
        config.pluginmanager.hook.pytest_unconfigure(config=config)
        with armed[-1][2] as stream:
            stream.write(stack)

    assert [(repeat, Path(stream.name).name) for _, repeat, stream in armed] == [
        (True, f"stacks-{name}.txt") for name in stood for _ in ("at configure", "at the hook")
    ], "each process arms its own file at once, and again through the registered watchdog"

    (project / "died-once").write_text("1", encoding="utf-8")
    limits: list[float] = []

    def stalls(command: list[str], **kwargs: Any) -> None:
        limits.append(kwargs["timeout"])
        raise subprocess.TimeoutExpired(command, kwargs["timeout"], output=b"bringing up nodes...\n", stderr="")

    monkeypatch.setattr(subprocess, "run", stalls)
    with pytest.raises(pytest.fail.Exception) as failed:
        _run_replacement_project(project, tmp_path / "absent.json")

    assert str(failed.value).splitlines() == [
        "the nested run was still open after 120 s",
        "died-once: present",
        "ran-again: absent",
        "--- nested stdout ---",
        "bringing up nodes...",
        "--- nested stderr ---",
        "(empty)",
        "--- stacks-controller.txt ---",
        "in loop_once",
        "--- stacks-gw0.txt ---",
        "(empty)",
        "--- stacks-gw2.txt ---",
        "in test_dies",
    ]
    assert all(30 <= seconds < limits[0] / 2 for seconds, _, _ in armed), (
        "a healthy run is never dumped, and two dumps fit inside the timeout"
    )


@pytest.mark.process_timing(
    reason="#1876 R2-5: a real nested pytest -n 2 run, its lost worker replaced, must finish inside the 120 s timeout"
)
@pytest.mark.parametrize("differs", [False, True], ids=["collection-matches", "collection-differs"])
def test_a_real_replacement_gets_the_dead_workers_unit_when_it_registers_and_aborts_the_run_when_refused(
    tmp_path: Path, differs: bool
) -> None:
    """#1876 R2-5, through a real DSession. Two files, two workers: the first distribution empties the queue, so both
    workers are told to shut down. The worker running ``test_dies`` is lost; its unit goes back to the queue and only
    the replacement can take it. A replacement whose collection matches is given it; one whose collection xdist refuses
    must end the run as stock xdist does (exit 3), not leave it waiting for ever."""
    project = tmp_path / "project"
    project.mkdir()
    (project / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (project / "conftest.py").write_text(_REPLACEMENT_CONFTEST, encoding="utf-8")
    body = _DIES_ONCE.replace("DIFFERS = None", f"DIFFERS = {differs}")
    assert f"DIFFERS = {differs}" in body
    (project / "test_dies.py").write_text(body, encoding="utf-8")
    (project / "test_other.py").write_text("def test_other():\n    pass\n", encoding="utf-8")
    durations = tmp_path / "file_durations.json"
    payload = _valid_payload()
    payload["source"].update(testcases=2, total_seconds=3.0)
    payload["files"] = {"test_dies.py": 2.0, "test_other.py": 1.0}
    durations.write_text(json.dumps(payload), encoding="utf-8")
    process = _run_replacement_project(project, durations)
    output = process.stdout + process.stderr

    assert (project / "died-once").exists(), "premise: a worker was lost running test_dies"
    assert [path.name for path in _stack_files(project)] == [
        "stacks-controller.txt", "stacks-gw0.txt", "stacks-gw1.txt", "stacks-gw2.txt",
    ], f"#1968: every process of the run, the replacement included, has its stack file\n{output}"
    assert any(
        line.startswith(f"{REPORT_PREFIX} heaviest 2 of 2 files first") for line in process.stdout.splitlines()
    ), output
    if differs:
        assert process.returncode == 3, output
        assert "INTERNALERROR" in output and "KeyError" in output, output
        assert not (project / "ran-again").exists(), "the refused replacement ran nothing"
    else:
        assert process.returncode == 1, output  # the lost worker's test is reported as failed
        assert "INTERNALERROR" not in output, output
        assert (project / "ran-again").exists(), "the replacement ran the dead worker's unit once it registered"
