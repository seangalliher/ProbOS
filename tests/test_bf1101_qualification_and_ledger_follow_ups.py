"""BF-1101 (#2200, slice S2): follow-ups of AD-1374's qualification harness and of the AD/BF ledger generator.

G10: a qualification probe never runs the direct-message agentic loop, so it is never promoted to a background task.
G12: a session's trace row is kept only under the sovereign id its slot had as the session started.
G5: a probe counted in an inherited session that ended during the run keeps its notice label.
G9: a ledger write over a snapshot that is not a JSON object is refused unless --online is given.
Real objects: the real probe sender, CognitiveAgent's own gate, QualificationHarness and QualificationStore on
tmp_path, and the generator's own main().
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import logging
import types
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive import qualification as q
from probos.cognitive import qualification_notice as qn
from probos.cognitive import qualification_tests as qt
from probos.config import DmAgenticConfig
from tests.test_ad1374_s2b_session_trace import (
    _QUAL_LOGGER,
    _Agent,
    _DmTest,
    _dm_agent,
    _harness,
    _runtime,
    _trace_rows,
)

_LEDGER_SCRIPT = Path(__file__).absolute().parents[1] / "scripts" / "gen_ad_ledger.py"
#: A snapshot as a merge leaves it when both sides changed the issue layer.
_CONFLICTED = (
    '{\n<<<<<<< HEAD\n  "issues": {"issues": {}},\n=======\n  "issues": {"issues": {"AD-1": []}},\n'
    '>>>>>>> origin/main\n  "git": {}\n}\n'
)


# --- T1, G10: the agentic gate ---------------------------------------------------------------------------------------


class _Recorder:
    """Records the intent the real probe sender builds and answers nothing."""

    id = "agent-1"
    agent_type = "science_analyst"

    def __init__(self) -> None:
        self.intents: list[Any] = []

    async def handle_intent(self, intent: Any) -> None:
        self.intents.append(intent)


async def test_a_qualification_probe_never_runs_the_agentic_loop_of_an_armed_vessel() -> None:
    recorder = _Recorder()
    await qt._probe_intent_result(recorder, "Were you tested recently?")
    (intent,) = recorder.intents
    armed = SimpleNamespace(config=SimpleNamespace(dm_agentic=DmAgenticConfig(enabled=True)))
    agent = _dm_agent(armed, "sov-1")
    probe = {"intent": intent.intent, "params": dict(intent.params)}
    plain = {"intent": intent.intent, "params": {k: v for k, v in intent.params.items() if k != "_qualification_test"}}
    assert intent.intent == "direct_message" and intent.params["_qualification_test"] is True  # premise: the real probe
    assert agent._conversational_agentic_will_run(plain) is True  # premise: without the marker the loop runs
    assert agent._conversational_agentic_self_description(plain) != ""
    assert agent._conversational_agentic_will_run(probe) is False
    assert agent._conversational_agentic_self_description(probe) == ""
    before = asyncio.all_tasks()
    reply = await agent._maybe_run_conversational_agentic(probe, system_prompt="", user_message="")
    assert reply is None and asyncio.all_tasks() == before


# --- T2, G12: the trace row's owner ----------------------------------------------------------------------------------


class _RenamingTest(_DmTest):
    """Sends its probe, then the registry gives the slot ``new_id``."""

    def __init__(self, new_id: str) -> None:
        super().__init__("dm_a")
        self._new_id = new_id

    async def run(self, agent_id: str, runtime: Any) -> q.TestResult:
        result = await super().run(agent_id, runtime)
        runtime.registry.get(agent_id).sovereign_id = self._new_id
        return result


@pytest.mark.parametrize("before", [pytest.param("person-before", id="changed"), pytest.param("", id="gained")])
async def test_a_slot_whose_sovereign_id_changes_during_the_session_keeps_no_trace_row(
    tmp_path: Path, caplog: Any, before: str,
) -> None:
    agent = _Agent(sovereign_id=before)
    harness, store = await _harness(tmp_path, [_RenamingTest("person-after")])
    try:
        with caplog.at_level(logging.WARNING, logger=_QUAL_LOGGER):
            results = await harness.run_all("agent-1", _runtime(agent))
        history = await store.get_history("agent-1", "dm_a")
        line = await q.session_trace_line(harness, "person-after")
    finally:
        await store.stop()
    records = [record for record in caplog.records if record.name == _QUAL_LOGGER]
    assert agent.sovereign_id == "person-after" and agent.sessions[0] is not None  # premise: probed in a session
    assert _trace_rows(tmp_path) == [] and line is None
    assert [record.levelno for record in records] == [logging.WARNING] and "changed" in records[0].getMessage()
    assert len(results) == 1 and len(history) == 1  # the result row stands


# --- T3, G5: a probe counted in an inherited session that ends during the run ---------------------------------------


async def test_a_probe_counted_in_an_inherited_session_that_ends_during_the_run_keeps_its_label(
    tmp_path: Path,
) -> None:
    agent = _Agent()
    release = asyncio.Event()
    harness, store = await _harness(tmp_path, [_DmTest(hold=release)])
    try:
        with qn.session_scope(qn.SessionState(agent_id="agent-1", test_names=("dm_a",), started_at=1.0)) as state:
            child = asyncio.create_task(harness.run_test("agent-1", "dm_a", _runtime(agent)))
            await asyncio.wait_for(agent.probed.wait(), timeout=5)
        release.set()
        result = await asyncio.wait_for(child, timeout=5)
        stored = await store.get_latest("agent-1", "dm_a")
    finally:
        await store.stop()
    assert agent.sessions == [state.session_id] and state.ended  # premise: probed in the inherited session, now ended
    assert _trace_rows(tmp_path) == []  # premise: run_test started no session of its own
    assert result.notice_state == "given" and stored is not None and stored.notice_state == "given"


# --- T4 to T6, G9: the ledger write over an unreadable snapshot -----------------------------------------------------


def _ledger() -> types.ModuleType:
    """The generator, imported from its path as tests/test_ad1184_ad_ledger.py does (scripts/ is not a package)."""
    spec = importlib.util.spec_from_file_location("gen_ad_ledger_bf1101", _LEDGER_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _no_layer() -> dict[str, object]:
    raise AssertionError("a layer was collected that this run must not collect")


def _is_utf8(content: bytes) -> bool:
    """Whether ``content`` decodes as UTF-8, the case in which the refusal offers ``--online`` (BF-1113)."""
    try:
        content.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(_CONFLICTED.encode("utf-8"), id="conflict-markers"),
        pytest.param(b"[]\n", id="not-an-object"),
        pytest.param(b"\xff\xfe{}", id="undecodable"),
    ],
)
def test_a_write_over_a_snapshot_that_is_not_a_json_object_is_refused_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any, content: bytes,
) -> None:
    ledger = _ledger()
    snapshot, report = tmp_path / "ad-ledger-snapshot.json", tmp_path / "open-ads-report.md"
    snapshot.write_bytes(content)
    monkeypatch.setattr(ledger, "_SNAPSHOT", snapshot)
    monkeypatch.setattr(ledger, "_OUTPUT", report)
    monkeypatch.setattr(ledger, "collect_git_layer", _no_layer)
    monkeypatch.setattr(ledger, "collect_issue_layer", _no_layer)
    assert ledger.main([]) == 1
    err = capsys.readouterr().err
    # BF-1113 (#2200): --online is offered only for UTF-8 text (the base offered it for undecodable bytes too)
    assert "REFUSED" in err and ("--online" in err) is _is_utf8(content)
    assert snapshot.read_bytes() == content and not report.exists()


def test_online_still_writes_over_an_unreadable_snapshot_with_the_layers_it_collects(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    ledger = _ledger()
    snapshot, report = tmp_path / "ad-ledger-snapshot.json", tmp_path / "open-ads-report.md"
    snapshot.write_bytes(_CONFLICTED.encode("utf-8"))
    monkeypatch.setattr(ledger, "_SNAPSHOT", snapshot)
    monkeypatch.setattr(ledger, "_OUTPUT", report)
    monkeypatch.setattr(ledger, "_REPO_ROOT", tmp_path)  # main prints both paths relative to it; no tracker here
    monkeypatch.setattr(ledger, "collect_git_layer", lambda: {"tokens": {}})
    monkeypatch.setattr(ledger, "collect_issue_layer", lambda: {"issues": {}})
    assert ledger.main(["--online"]) == 0
    assert json.loads(snapshot.read_text(encoding="utf-8")) == {"git": {"tokens": {}}, "issues": {"issues": {}}}
    assert report.is_file()


def test_a_write_with_no_snapshot_file_is_a_first_run_and_writes_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    ledger = _ledger()
    snapshot, report = tmp_path / "absent.json", tmp_path / "open-ads-report.md"
    monkeypatch.setattr(ledger, "_SNAPSHOT", snapshot)
    monkeypatch.setattr(ledger, "_OUTPUT", report)
    monkeypatch.setattr(ledger, "_REPO_ROOT", tmp_path)  # as in the --online test
    monkeypatch.setattr(ledger, "collect_git_layer", lambda: {"tokens": {}})
    monkeypatch.setattr(ledger, "collect_issue_layer", _no_layer)
    assert ledger.main([]) == 0
    assert json.loads(snapshot.read_text(encoding="utf-8")) == {"git": {"tokens": {}}} and report.is_file()


# --- U2, N7 (BF-1113): the refusal offers --online only where --online rebuilds the snapshot ---------------------

_UNDECODABLE = bytes([0xFF, 0xFE]) + b"{}"
_NOT_UTF8 = "REFUSED: ad-ledger-snapshot.json is not UTF-8 text; nothing was written. Restore it from git.\n"
_NOT_A_FILE = (
    "REFUSED: ad-ledger-snapshot.json exists and cannot be read as a file; nothing was written. "
    "Restore the file from git.\n"
)


@pytest.mark.parametrize(
    ("kind", "refusal"),
    [pytest.param("undecodable", _NOT_UTF8, id="undecodable"), pytest.param("directory", _NOT_A_FILE, id="directory")],
)
def test_the_refusal_offers_online_only_where_online_rebuilds_the_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any, kind: str, refusal: str,
) -> None:
    ledger = _ledger()
    snapshot, report = tmp_path / "ad-ledger-snapshot.json", tmp_path / "open-ads-report.md"
    if kind == "directory":
        snapshot.mkdir()
    else:
        snapshot.write_bytes(_UNDECODABLE)
    monkeypatch.setattr(ledger, "_SNAPSHOT", snapshot)
    monkeypatch.setattr(ledger, "_OUTPUT", report)
    monkeypatch.setattr(ledger, "_REPO_ROOT", tmp_path)  # as in the --online test
    monkeypatch.setattr(ledger, "collect_git_layer", lambda: {"tokens": {}})
    monkeypatch.setattr(ledger, "collect_issue_layer", lambda: {"issues": {}})
    assert snapshot.exists() and not report.exists()  # premise: the path is taken and no report is written yet
    with pytest.raises(UnicodeDecodeError if kind == "undecodable" else OSError):  # premise: --online cannot rebuild it
        ledger.main(["--online"])
    capsys.readouterr()
    assert ledger.main([]) == 1
    assert capsys.readouterr().err == refusal
    assert (snapshot.is_dir() if kind == "directory" else snapshot.read_bytes() == _UNDECODABLE) and not report.exists()
