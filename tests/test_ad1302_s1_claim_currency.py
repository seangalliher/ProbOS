"""AD-1302 S1 (#1355): the currency of borrowed Ship's Records claims in an agent's context, observed in shadow.

A real ``RecordsStore`` and a real ``OracleService`` on its keyword path; T11 and T12 boot a real runtime and cross the
whole chain: intent entry, Oracle render, a model request, a correction by the author, the tool sink. The model gateway is
the real one; only its HTTP transport is in process.
"""

from __future__ import annotations

import ast
import asyncio
import errno
import io
import json
import logging
import re
import sys
from collections import Counter
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from probos.agent_stop import SEAM_TOOL
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.llm_client import MockLLMClient, OpenAICompatibleClient
from probos.cognitive.oracle_service import OracleResult, OracleService
from probos.cognitive.swe_harness.agentic_loop import truncate_tool_output
from probos.config import RecordsConfig, SystemConfig
from probos.knowledge import claim_currency
from probos.knowledge.claim_currency import (
    CHANGED_SAME_REVISION,
    CURRENT_CLAIM_LEDGER,
    EMPTY_LEDGER,
    FRESH,
    MAX_CHECKS_PER_SINK,
    MAX_LEDGER_REFS,
    MISSING,
    NO_LEDGER,
    NOT_SHOWN,
    REGRESSED,
    STALE,
    UNCHECKED,
    UNKNOWN,
    UNKNOWN_IDENTITY,
    VIA_ORACLE_QUERY_TOOL,
    VIA_QUERY_FORMATTED,
    WITHHELD,
    ClaimCurrencyMonitor,
    ClaimRef,
    ContextClaimLedger,
    claim_ledger_scope,
    classify,
    currency_at,
    mark_shown,
    offer_claims,
)
from probos.knowledge.records_store import (
    REVISION_MISSING,
    REVISION_OVER_BUDGET,
    REVISION_PRESENT,
    REVISION_UNREADABLE,
    REVISION_WITHHELD,
    RecordRevision,
    RecordsStore,
    RevisionBudget,
)
from probos.runtime import ProbOSRuntime
from probos.tools.oracle_query_tool import OracleQueryTool
from probos.tools.protocol import ToolResult, ToolType
from probos.types import IntentMessage, LLMRequest
from tests.fixtures.ad1343_seam_census import function
from tests.test_ad1346_admission_ticket_issue import _certified_crew, _config

AUTHOR = "Zephyr"
READER = "reader-1302"
VALUE = "SECRET-TEST-VALUE-1302"
TOOL_ID = "ad1302_s1_probe"
MARK = "AD-1302 S1 claim currency"
_SRC = Path(claim_currency.__file__).resolve().parents[1]

#: Every Oracle query call in ``src/probos``, by file. Enrolled: ``query_formatted`` in ``cognitive_agent.py`` and
#: ``sub_tasks/query.py``, and the ``oracle_query`` tool through ``provenance.py``. Every other one is declared unknown
#: in section 11 of the contract. A new one is either enrolled or added there.
_ORACLE_CONSUMERS = {
    "agents/introspect.py": 1,
    "agents/utility/organizer_agents.py": 1,
    "cognitive/cognitive_agent.py": 2,
    "cognitive/crew_executor.py": 1,
    "cognitive/dm_targeted_lookup.py": 1,
    "cognitive/provenance.py": 2,
    "cognitive/sub_tasks/query.py": 2,
    "experience/commands/commands_knowledge.py": 1,
    "routers/system.py": 1,
    "tools/oracle_query_tool.py": 1,
}
_ORACLE_CALL = re.compile(r"oracle\w*\.(query|query_formatted|query_refs)\(|query_with_provenance\(")


@pytest.fixture
async def store(tmp_path: Path) -> RecordsStore:
    records = RecordsStore(RecordsConfig(repo_path=str(tmp_path / "ship-records"), auto_commit=False))
    await records.initialize()
    return records


@pytest.fixture
def monitor(store: RecordsStore) -> ClaimCurrencyMonitor:
    return ClaimCurrencyMonitor(store)


class _Gateway(OpenAICompatibleClient):
    """The real model gateway; only its HTTP transport is in process, and answers with ``status``."""

    def __init__(self) -> None:
        self.status = 200
        self.posted: list[dict[str, Any]] = []
        super().__init__()

    def _build_client(self, tier: str) -> httpx.AsyncClient:
        def answer(request: httpx.Request) -> httpx.Response:
            self.posted.append(json.loads(request.content))
            message = {"role": "assistant", "content": "ok"}  # both transports' shapes
            return httpx.Response(self.status, json={"choices": [{"message": message}], "message": message})

        return httpx.AsyncClient(base_url="http://gateway.test/", transport=httpx.MockTransport(answer))


@pytest.fixture
async def gateway() -> AsyncIterator[_Gateway]:
    client = _Gateway()
    yield client
    await client.close()


async def _write(store: RecordsStore, path: str, content: str = "text", **kwargs: Any) -> str:
    return await store.write_entry(AUTHOR, path, content, "test", **kwargs)


async def _shown(store: RecordsStore, path: str) -> tuple[str, dict[str, Any]]:
    """The record as the Oracle's keyword path would hand it over now."""
    entry = await store.read_entry(path, "captain")
    assert entry is not None
    return "records", {"path": path, "frontmatter": entry["frontmatter"]}


def _item(path: object, frontmatter: object = None, tier: str = "records") -> tuple[str, dict[str, Any]]:
    return tier, {"path": path, "frontmatter": {"updated": "u"} if frontmatter is None else frontmatter}


def _said(text: str) -> list[dict[str, Any]]:
    return [{"role": "user", "content": text}]


def _note(*items: tuple[object, object], reader: str = READER) -> int:
    """Offer each item as a rendered entry, then show them all in one model request; how many claims were added."""
    ledger = CURRENT_CLAIM_LEDGER.get()
    before = len(ledger.entries()) if ledger is not None else 0
    entries = [(tier, metadata, (reader, ""), f"entry {n} of {metadata!r}") for n, (tier, metadata) in enumerate(items)]
    offer_claims(entries, via=VIA_QUERY_FORMATTED)
    mark_shown(_said("\n".join(entry[3] for entry in entries)))
    return len(ledger.entries()) - before if ledger is not None else 0


def _ref(path: str = "reports/a.md", revision: int | None = 1, updated: str = "u") -> ClaimRef:
    return ClaimRef(path, revision, updated, READER, "", VIA_QUERY_FORMATTED)


def _check(monitor: object) -> None:
    currency_at(monitor, effect=SEAM_TOOL, tool_id=TOOL_ID, agent_id=READER)


def _marked(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [record.getMessage() for record in caplog.records if MARK in record.getMessage()]


# -- the ledger ----------------------------------------------------------------------------------------------------------


async def test_a_scope_holds_a_fresh_ledger_and_puts_the_outer_one_back(monitor: ClaimCurrencyMonitor) -> None:
    """T1."""
    assert _note(_item("reports/a.md")) == 0
    with claim_ledger_scope(monitor) as outer:
        assert outer is not None and CURRENT_CLAIM_LEDGER.get() is outer
        assert _note(_item("reports/a.md")) == 1
        with pytest.raises(LookupError):
            with claim_ledger_scope(monitor) as inner:
                assert inner is not None and inner is not outer
                assert CURRENT_CLAIM_LEDGER.get() is inner and inner.entries() == ()
                raise LookupError
        assert CURRENT_CLAIM_LEDGER.get() is outer
        assert _note(_item("reports/b.md")) == 1
    assert CURRENT_CLAIM_LEDGER.get() is None
    for other in (None, SimpleNamespace(check=print)):
        with claim_ledger_scope(other) as none:
            assert none is None and CURRENT_CLAIM_LEDGER.get() is None


async def test_a_child_task_shares_the_ledger_and_a_late_one_adds_nothing(monitor: ClaimCurrencyMonitor) -> None:
    """T2."""
    release = asyncio.Event()

    async def child() -> int:
        return _note(_item("reports/child.md"))

    async def late() -> int:
        await release.wait()
        return _note(_item("reports/late.md"))

    with claim_ledger_scope(monitor) as ledger:
        assert ledger is not None
        assert await asyncio.create_task(child()) == 1
        assert [ref.path for ref in ledger.entries()] == ["reports/child.md"]
        assert ledger.offer("an entry in time", _ref("reports/in-time.md"))
        outliving = asyncio.create_task(late())
    release.set()
    assert await outliving == 0
    assert ledger.show(["an entry in time"]) == 0
    assert [ref.path for ref in ledger.entries()] == ["reports/child.md"]


async def test_what_is_held_and_with_which_revision(monitor: ClaimCurrencyMonitor) -> None:
    """T3."""
    for frontmatter, expected in (
        ({"updated": "u"}, 1), ({"updated": "u", "revision": 3}, 3), ({"updated": "u", "revision": 2**31 - 1}, 2**31 - 1),
        ({"updated": "u", "revision": True}, None), ({"updated": "u", "revision": 0}, None),
        ({"updated": "u", "revision": -1}, None), ({"updated": "u", "revision": "2"}, None),
        ({"updated": "u", "revision": 2**31}, None),
        ({}, None), ({"revision": 3}, None), ({"updated": "", "revision": 3}, None), ("not a mapping", None),
    ):
        with claim_ledger_scope(monitor) as ledger:
            assert ledger is not None and _note(_item("reports/a.md", frontmatter)) == 1
            assert [ref.revision for ref in ledger.entries()] == [expected], frontmatter

    with claim_ledger_scope(monitor) as ledger:
        assert ledger is not None
        assert _note(
            _item("reports/a.md", tier="archive"), _item("reports/a.md", tier="semantic"),
            _item(""), _item(7), ("records", "not a mapping"),
        ) == 0
        tier, metadata = _item("reports/a.md")
        assert offer_claims([(tier, metadata, None, "no reader"), (tier, metadata, (READER, ""), " ")], via="x") == 0
        assert _note(_item("reports/a.md"), _item("reports/a.md")) == 1
        assert _note(_item("reports/a.md"), reader="another-reader") == 1
        assert len(ledger.entries()) == 2 and ledger.dropped == 0

    with claim_ledger_scope(monitor) as ledger:  # one text offered twice: the last reading of the record stands
        assert ledger is not None
        assert ledger.offer("one entry", _ref(revision=1)) and ledger.offer("one entry", _ref(revision=2))
        assert ledger.show(["before one entry after"]) == 1
        assert [ref.revision for ref in ledger.entries()] == [2]

    with claim_ledger_scope(monitor) as ledger:  # the cap on offers, then the cap on claims
        assert ledger is not None
        texts = [f"entry {n}." for n in range(MAX_LEDGER_REFS + 6)]
        taken = [ledger.offer(text, _ref(f"reports/{text}")) for text in texts]
        assert taken == [True] * MAX_LEDGER_REFS + [False] * 6
        assert ledger.waiting == MAX_LEDGER_REFS and ledger.dropped == 6
        assert ledger.show(texts) == MAX_LEDGER_REFS and ledger.waiting == 0
        assert _note(_item("reports/one-more.md")) == 0
        assert len(ledger.entries()) == MAX_LEDGER_REFS and ledger.dropped == 7


# -- the store's answer ----------------------------------------------------------------------------------------------------


async def test_current_revision_reads_the_disk_for_one_reader_and_never_raises(
    store: RecordsStore, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T4."""
    def state(path: Any, reader: str = READER, department: str = "") -> str:
        return store.current_revision(path, reader_id=reader, reader_department=department).state

    path = await _write(store, "reports/a.md")
    first = store.current_revision(path, reader_id=READER)
    assert (first.state, first.revision) == (REVISION_PRESENT, 1) and first.updated
    await _write(store, path)
    assert store.current_revision(path, reader_id=READER).revision == 2

    archived = store.repo_path / "_archived" / "x.md"
    archived.write_text("---\nauthor: Zephyr\nupdated: u\n---\n\nold\n", encoding="utf-8")
    assert state("_archived/x.md") == state("reports/none.md") == state("reports") == REVISION_MISSING
    for name, data in (
        ("broken.md", b"---\nauthor: [never ended\n---\n\ntext\n"), ("plain.md", b"no frontmatter\n"),
        ("bytes.md", b"---\nauthor: \xff\xfe\n---\n\ntext\n"),
    ):
        (store.repo_path / "reports" / name).write_bytes(data)
        assert state(f"reports/{name}") == REVISION_UNREADABLE, name
    for refused in ("../x.md", "", 7, None):
        assert state(refused) == REVISION_UNREADABLE, refused
    for odd in ("reports/a\0b.md", f"reports/{'x' * 300}.md"):  # the platforms differ; neither raises
        assert state(odd) in {REVISION_MISSING, REVISION_UNREADABLE}, odd[:12]

    def raising(error: Exception) -> Callable[..., Any]:
        def refuse(*_: Any, **__: Any) -> Any:
            raise error

        return refuse

    # Stand-ins for what only POSIX raises here (T15 has the real ones), and for a read the OS refuses.
    for target, name, error in (
        (Path, "is_file", OSError(errno.ENAMETOOLONG, "File name too long")),
        (store, "_safe_path", RuntimeError("Symlink loop")),
        (Path, "open", PermissionError(errno.EACCES, "denied")),
    ):
        with monkeypatch.context() as patch:
            patch.setattr(target, name, raising(error))
            assert state(path) == REVISION_UNREADABLE, name

    await _write(store, path, classification="private")
    assert store.current_revision(path, reader_id=READER) == RecordRevision(REVISION_WITHHELD)
    assert state(path, AUTHOR) == state(path, "captain") == REVISION_PRESENT
    await _write(store, path, classification="department", department="medical")
    assert state(path) == REVISION_WITHHELD and state(path, department="medical") == REVISION_PRESENT


async def test_each_disposition(store: RecordsStore, monitor: ClaimCurrencyMonitor) -> None:
    """T5."""
    noted = _ref(revision=2)
    for ref, current, expected in (
        (noted, RecordRevision(REVISION_PRESENT, 2, "u"), FRESH),
        (noted, RecordRevision(REVISION_PRESENT, 3, "v"), STALE),
        (noted, RecordRevision(REVISION_PRESENT, 1, "v"), REGRESSED),
        (noted, RecordRevision(REVISION_PRESENT, 2, "v"), CHANGED_SAME_REVISION),
        (noted, RecordRevision(REVISION_MISSING), MISSING),
        (noted, RecordRevision(REVISION_WITHHELD), WITHHELD),
        (noted, RecordRevision(REVISION_UNREADABLE), UNKNOWN),
        (noted, RecordRevision(REVISION_PRESENT, None, "u"), UNKNOWN),
        (_ref(revision=None), RecordRevision(REVISION_PRESENT, 1, "u"), UNKNOWN_IDENTITY),
    ):
        assert classify(ref, current) == expected, expected

    path = await _write(store, "reports/draft.md")
    # An old time, by hand: a coarse clock could give a write and the publish below the same one.
    (store.repo_path / path).write_text(
        '---\nauthor: Zephyr\nstatus: draft\nupdated: "2026-01-01T00:00:00+00:00"\n---\n\ntext\n', encoding="utf-8",
    )
    # An unquoted timestamp: YAML loads a datetime, and the semantic index's sidecar holds its str().
    dated = store.repo_path / "reports" / "dated.md"
    dated.write_text("---\nauthor: Zephyr\nupdated: 2026-01-02T03:04:05+00:00\n---\n\ntext\n", encoding="utf-8")
    _, metadata = await _shown(store, "reports/dated.md")
    assert type(metadata["frontmatter"]["updated"]) is datetime  # premise
    sidecar = json.loads(json.dumps(metadata["frontmatter"], default=str))
    with claim_ledger_scope(monitor) as ledger:
        assert ledger is not None
        assert _note(await _shown(store, path), _item("reports/dated.md", sidecar)) == 2
        await store.publish(path, AUTHOR)
        assert [
            classify(ref, store.current_revision(ref.path, reader_id=ref.reader_id)) for ref in ledger.entries()
        ] == [CHANGED_SAME_REVISION, FRESH]


# -- the two renderers -----------------------------------------------------------------------------------------------------


def _reader_of(agent_id: str) -> tuple[str, str]:
    return agent_id, ""


async def test_query_formatted_offers_what_it_rendered_and_changes_no_byte(
    store: RecordsStore, monitor: ClaimCurrencyMonitor, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """T6."""
    for name in ("one", "two"):
        await _write(store, f"reports/{name}.md", "zirconquartz reading")
    oracle = OracleService(records_store=store, reader_identity_resolver=_reader_of)

    async def ask(max_chars: int, sources: list[tuple[str, str]] | None = None) -> str:
        return await oracle.query_formatted(
            "zirconquartz", agent_id=READER, tiers=["records"], max_chars=max_chars, sources_out=sources,
        )

    lines = (await ask(4000)).split("\n")
    assert len(lines) == 4  # premise: the header, two results, the footer
    room_for_one = len(lines[0]) + len(lines[1]) + 1
    outside = await ask(room_for_one)
    sources: list[tuple[str, str]] = []
    with claim_ledger_scope(monitor) as ledger:
        assert ledger is not None
        assert await ask(room_for_one, sources) == outside
        assert ledger.entries() == () and ledger.waiting == 1  # rendered, and no model has been shown it yet
        mark_shown(_said(f"before\n{outside}\nafter"))
        [ref] = ledger.entries()
        assert ref.path in outside and (ref.revision, ref.reader_id, ref.via) == (1, READER, VIA_QUERY_FORMATTED)
        assert sources == [("records", ref.path)]

    def refuse(*_: Any, **__: Any) -> int:
        raise RuntimeError(VALUE)

    caplog.set_level(logging.DEBUG)
    for step in ("offer", "show"):
        with monkeypatch.context() as patch, claim_ledger_scope(monitor) as ledger:
            assert ledger is not None
            patch.setattr(ContextClaimLedger, step, refuse)
            assert await ask(room_for_one) == outside
            mark_shown(_said(outside))
            assert ledger.entries() == ()
    assert "offering rendered records raised RuntimeError" in caplog.text
    assert "marking shown records raised RuntimeError" in caplog.text and VALUE not in caplog.text


class _TenHits(OracleService):
    """The real Oracle with a canned answer: a real one returns at most three records to the tool."""

    async def query(self, query_text: str = "", **_: Any) -> list[OracleResult]:
        return [
            OracleResult(
                "records", f"text {n}", 0.5, {"path": f"reports/{n}.md", "frontmatter": {"updated": "u"}}, "[r]",
                records_reader=(READER, ""),
            )
            for n in range(10)
        ]


async def test_oracle_query_offers_what_it_rendered_and_changes_no_byte(monitor: ClaimCurrencyMonitor) -> None:
    """T7."""
    async def ask() -> tuple[Any, Any]:
        result = await OracleQueryTool(oracle=_TenHits()).invoke({"query": "q", "kind": "records"}, {"agent_id": READER})
        return result.output, result.metadata

    outside = await ask()
    rendered = outside[1]["returned_count"]
    assert 0 < rendered < outside[1]["candidate_count"] == 10  # premise: the renderer left some out
    with claim_ledger_scope(monitor) as ledger:
        assert ledger is not None
        assert await ask() == outside
        assert ledger.entries() == () and ledger.waiting == rendered
        mark_shown(_said(outside[0]))
        assert [ref.path for ref in ledger.entries()] == [f"reports/{n}.md" for n in range(rendered)]
        assert {(ref.reader_id, ref.via) for ref in ledger.entries()} == {(READER, VIA_ORACLE_QUERY_TOOL)}
        assert ledger.waiting == 0


# -- the monitor -----------------------------------------------------------------------------------------------------------


async def test_the_monitor_counts_no_ledger_an_empty_one_and_its_cap(
    store: RecordsStore, monitor: ClaimCurrencyMonitor, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T8."""
    asked: list[str] = []

    def answer(path: str, **_: Any) -> RecordRevision:
        asked.append(path)
        return RecordRevision(REVISION_PRESENT, 1, "u")

    monkeypatch.setattr(store, "current_revision", answer)
    _check(monitor)
    with claim_ledger_scope(monitor):
        _check(monitor)
        assert asked == []
        assert _note(*[_item(f"reports/{n}.md") for n in range(20)]) == 20
        _check(monitor)
    assert asked == [f"reports/{n}.md" for n in range(MAX_CHECKS_PER_SINK)]
    assert monitor.tally() == {
        (SEAM_TOOL, NO_LEDGER): 1, (SEAM_TOOL, EMPTY_LEDGER): 1,
        (SEAM_TOOL, FRESH): MAX_CHECKS_PER_SINK, (SEAM_TOOL, UNCHECKED): 20 - MAX_CHECKS_PER_SINK,
    }
    assert monitor.failures == 0


async def test_no_exception_and_no_text_of_one_leaves_the_check(
    store: RecordsStore, monitor: ClaimCurrencyMonitor, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """T9."""
    def refuse(path: str, **_: Any) -> RecordRevision:
        raise ValueError(VALUE)

    called: list[str] = []
    caplog.set_level(logging.DEBUG)
    monkeypatch.setattr(store, "current_revision", refuse)
    with claim_ledger_scope(monitor):
        _note(_item("reports/a.md"))
        _check(monitor)
        _check(monitor)
        _check(None)
        _check(SimpleNamespace(check=lambda **_: called.append("check")))
    assert monitor.failures == 2 and monitor.tally() == {} and called == []
    raised = [record for record in caplog.records if "a claim currency check raised ValueError" in record.getMessage()]
    assert [record.levelno for record in raised] == [logging.WARNING, logging.DEBUG]
    assert VALUE not in caplog.text
    currency_at(monitor, effect=SEAM_TOOL, tool_id=TOOL_ID, agent_id=7)
    assert monitor.tally() == {(SEAM_TOOL, NO_LEDGER): 1}


async def test_one_finding_is_counted_each_time_and_logged_once_without_its_path(
    store: RecordsStore, monitor: ClaimCurrencyMonitor, caplog: pytest.LogCaptureFixture,
) -> None:
    """T10."""
    caplog.set_level(logging.INFO)
    path = await _write(store, f"reports/{VALUE}.md")
    with claim_ledger_scope(monitor):
        assert _note(await _shown(store, path)) == 1
        await _write(store, path)
        for _ in range(3):
            _check(monitor)
        assert monitor.tally() == {(SEAM_TOOL, STALE): 3}
        [line] = _marked(caplog)
        assert re.search(r"record=[0-9a-f]{12} shown_revision=1 current_revision=2 disposition=stale", line)
        assert VALUE not in line and "reports/" not in line
    with claim_ledger_scope(monitor):  # a POSIX file name that is not UTF-8, as Python hands it over
        assert _note(_item("reports/caf\udce9.md")) == 1
        _check(monitor)
    assert monitor.tally()[(SEAM_TOOL, MISSING)] == 1 and monitor.failures == 0
    assert len(_marked(caplog)) == 2


# -- the crossing ----------------------------------------------------------------------------------------------------------


class _ProbeTool:
    """A read tool that always answers the same."""

    tool_id = TOOL_ID
    name = "Probe"
    tool_type = ToolType.INFRA_SERVICE
    description = "AD-1302 S1 test tool"
    input_schema: dict[str, Any] = {"type": "object", "properties": {}}
    output_schema: dict[str, Any] = {"type": "string"}

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        return ToolResult(output="probed", metadata={"probe": 1})


async def _boot(tmp_path: Path, *, enabled: bool | None) -> tuple[ProbOSRuntime, CognitiveAgent]:
    config = _config()
    config.records.auto_commit = False
    if enabled is not None:
        config.records.claim_currency_shadow_enabled = enabled
    runtime = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient())
    await runtime.start()
    assert runtime.tool_registry is not None and runtime.records_store is not None and runtime.oracle is not None
    runtime.tool_registry.register(_ProbeTool())
    return runtime, _certified_crew(runtime)


async def _intent(
    runtime: ProbOSRuntime, crew: CognitiveAgent, gateway: _Gateway, monkeypatch: pytest.MonkeyPatch, word: str,
    change: Callable[[str], Awaitable[Any]] | None,
) -> tuple[tuple[Any, Any, Any], Any]:
    """One real intent of ``crew``: a model request shows it a record holding ``word``, ``change`` runs, and it calls the
    tool. Returns the tool's answer and the ledger held during the work."""
    path = await _write(runtime.records_store, f"reports/{word}.md", f"{word} reading")
    seen: dict[str, Any] = {}

    async def work(intent: IntentMessage) -> None:
        text = await runtime.oracle.query_formatted(word, agent_id=crew.id, tiers=["records"])
        assert (await gateway.complete(LLMRequest(prompt=text))).error is None
        assert path in json.dumps(gateway.posted[-1])  # premise: the model was shown the record
        if change is not None:
            await change(path)
        seen["result"] = await runtime.tool_registry.check_and_invoke(crew.id, TOOL_ID, {})
        seen["ledger"] = CURRENT_CLAIM_LEDGER.get()

    monkeypatch.setattr(crew, "_handle_admitted_intent", work)
    assert await crew.handle_intent(IntentMessage(intent="ad1302_s1_probe", target_agent_id=crew.id)) is None
    assert CURRENT_CLAIM_LEDGER.get() is None
    result = seen["result"]
    return (result.output, result.error, result.metadata), seen["ledger"]


async def test_a_correction_after_the_read_is_counted_at_the_tool_sink(
    tmp_path: Path, gateway: _Gateway, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """T11: intent entry, real Oracle render, real model gateway, real correction by the author, real tool sink."""
    caplog.set_level(logging.INFO, logger=claim_currency.__name__)
    runtime, crew = await _boot(tmp_path, enabled=True)
    try:
        records, monitor = runtime.records_store, runtime.claim_currency
        assert type(monitor) is ClaimCurrencyMonitor

        async def correct(path: str) -> None:
            await _write(records, path, "corrected")

        async def withdraw(path: str) -> None:
            await _write(records, path, "corrected", classification="private")

        async def counted(word: str, change: Callable[[str], Awaitable[Any]] | None) -> tuple[Any, dict[str, int]]:
            before = Counter(monitor.tally())
            answer, ledger = await _intent(runtime, crew, gateway, monkeypatch, word, change)
            assert ledger is not None
            delta = Counter(monitor.tally()) - before
            # Another agent's tool call, if one ran meanwhile, holds no ledger of ours.
            return answer, {disposition: n for (_, disposition), n in delta.items() if disposition != NO_LEDGER}

        control, fresh = await counted("zirconalpha", None)
        assert control == ("probed", None, {"probe": 1}) and fresh == {FRESH: 1} and _marked(caplog) == []
        answer, stale = await counted("zirconbravo", correct)
        assert stale == {STALE: 1} and answer == control
        [line] = _marked(caplog)
        assert f"agent={crew.id} tool={TOOL_ID} " in line and "disposition=stale" in line
        answer, withheld = await counted("zirconcharlie", withdraw)
        assert withheld == {WITHHELD: 1} and answer == control
        assert "current_revision=None disposition=withheld" in _marked(caplog)[-1]
        assert monitor.failures == 0
    finally:
        await runtime.stop()


async def test_off_by_default_builds_nothing_and_the_tool_answers_the_same(
    tmp_path: Path, gateway: _Gateway, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T12."""
    assert SystemConfig().records.claim_currency_shadow_enabled is False
    runtime, crew = await _boot(tmp_path, enabled=None)
    try:
        assert runtime.claim_currency is None

        async def correct(path: str) -> None:
            await _write(runtime.records_store, path, "corrected")

        answer, ledger = await _intent(runtime, crew, gateway, monkeypatch, "zircondelta", correct)
        assert answer == ("probed", None, {"probe": 1}) and ledger is None
    finally:
        await runtime.stop()


# -- what the reviews found ------------------------------------------------------------------------------------------------


async def test_a_failing_end_replaces_no_outcome_and_the_outer_ledger_comes_back(
    monitor: ClaimCurrencyMonitor, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """T16."""
    def refuse(self: ContextClaimLedger) -> None:
        raise RuntimeError(VALUE)

    caplog.set_level(logging.DEBUG)
    monkeypatch.setattr(ContextClaimLedger, "end", refuse)
    with claim_ledger_scope(monitor) as ledger:
        assert CURRENT_CLAIM_LEDGER.get() is ledger
    assert CURRENT_CLAIM_LEDGER.get() is None
    with pytest.raises(LookupError):
        with claim_ledger_scope(monitor):
            raise LookupError
    assert CURRENT_CLAIM_LEDGER.get() is None
    assert caplog.text.count("ending a claim ledger raised RuntimeError") == 2 and VALUE not in caplog.text


async def test_a_claim_keeps_the_reader_it_was_retrieved_for(
    store: RecordsStore, monitor: ClaimCurrencyMonitor, caplog: pytest.LogCaptureFixture,
) -> None:
    """T17: through both renderers; the identity is asked for once, so a later change or failure of it is not seen."""
    caplog.set_level(logging.DEBUG)
    path = await _write(store, "reports/own.md", "zirconfoxtrot reading", classification="private")
    asked: list[str] = []

    def identify(agent_id: str) -> tuple[str, str]:
        asked.append(agent_id)
        if len(asked) > 1:
            raise RuntimeError(VALUE)
        return AUTHOR, "medical"

    oracle = OracleService(records_store=store, reader_identity_resolver=identify)

    async def passive() -> str:
        return await oracle.query_formatted("zirconfoxtrot", agent_id=READER, tiers=["records"])

    async def by_tool() -> str:
        call = {"query": "zirconfoxtrot", "kind": "records"}
        return (await OracleQueryTool(oracle=oracle).invoke(call, {"agent_id": READER})).output

    for render in (passive, by_tool):
        asked.clear()
        with claim_ledger_scope(monitor) as ledger:
            assert ledger is not None
            text = await render()
            assert path in text  # premise: the author may read its private record
            mark_shown(_said(text))
            assert [(ref.path, ref.reader_id, ref.reader_department) for ref in ledger.entries()] == [
                (path, AUTHOR, "medical"),
            ]
            assert asked == [READER]
            _check(monitor)
    assert monitor.tally() == {(SEAM_TOOL, FRESH): 2} and VALUE not in caplog.text


async def test_only_an_entry_a_model_request_carried_whole_is_held(
    store: RecordsStore, monitor: ClaimCurrencyMonitor, gateway: _Gateway,
) -> None:
    """T18."""
    for n in range(3):
        await _write(store, f"reports/shown-{n}.md", "zirconecho " + "reference " * 100)
    oracle = OracleService(records_store=store, reader_identity_resolver=_reader_of)
    agent = CognitiveAgent(agent_id=READER, instructions="Answer from the reference material.")

    async def prompt(attention: dict[str, Any]) -> str:
        """The real assembler's direct message prompt, under an attention budget or none."""
        config = SystemConfig.model_validate({"memory": {"attention": attention}})
        agent._runtime = SimpleNamespace(config=config, claim_currency=monitor)
        recalled = await oracle.query_formatted("zirconecho", agent_id=READER, tiers=["records"])
        assert recalled.count("reports/shown-") == 3  # premise
        return await agent._build_user_message({
            "intent": "direct_message", "params": {"text": "Please explain the current report. " * 100},
            "_oracle_context": recalled,
        })

    async def consult() -> str:
        call = {"query": "zirconecho", "kind": "records"}
        return (await OracleQueryTool(oracle=oracle).invoke(call, {"agent_id": READER})).output

    with claim_ledger_scope(monitor) as ledger:  # the assembler drops the section, then keeps it
        assert ledger is not None
        dropped = await prompt({"enabled": True, "token_budget": 1000})
        assert "reports/shown-" not in dropped  # premise
        await gateway.complete(LLMRequest(prompt=dropped))
        assert ledger.entries() == () and ledger.waiting == 3
        _check(monitor)
        assert monitor.tally() == {(SEAM_TOOL, NOT_SHOWN): 3}
        await gateway.complete(LLMRequest(prompt=await prompt({"enabled": False})))
        assert len(ledger.entries()) == 3 and ledger.waiting == 0

    with claim_ledger_scope(monitor) as ledger:  # the agentic loop's bound cuts the result, then lets it through
        assert ledger is not None
        output = await consult()
        cut = truncate_tool_output(output, max_chars=64)
        await gateway.complete(LLMRequest(prompt="", messages=[{"role": "tool", "tool_call_id": "t", "content": cut}]))
        assert ledger.entries() == () and ledger.waiting == 3
        blocks = [{"role": "user", "content": [{"type": "text", "text": output}]}]
        await gateway.complete(LLMRequest(prompt="", messages=blocks))
        assert len(ledger.entries()) == 3

    with claim_ledger_scope(monitor) as ledger:  # the other transport
        assert ledger is not None
        output = await consult()
        async with gateway._build_client("standard") as client:
            await gateway._call_ollama_native(LLMRequest(prompt=output), "m", client)
        assert len(ledger.entries()) == 3

    with claim_ledger_scope(monitor) as ledger:  # sent, and not accepted
        assert ledger is not None
        output, sent = await consult(), len(gateway.posted)
        gateway.status = 503
        refused = await gateway.complete(LLMRequest(prompt="", messages=_said(output)))
        assert refused.error and len(gateway.posted) > sent  # premise
        assert ledger.entries() == () and ledger.waiting == 3


async def test_the_work_of_one_check_is_bounded_for_any_frontmatter(
    store: RecordsStore, monitor: ClaimCurrencyMonitor, monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """T19."""
    caplog.set_level(logging.INFO)

    def by_hand(name: str, block: str, body: str = "text") -> str:
        text = f"---\nauthor: Zephyr\nupdated: u\n{block}\n---\n\n{body}\n"
        (store.repo_path / "reports" / f"{name}.md").write_text(text, encoding="utf-8")
        return f"reports/{name}.md"

    def state(path: str, budget: RevisionBudget | None = None) -> str:
        return store.current_revision(path, reader_id=READER, budget=budget).state

    plain = by_hand("plain", "topic: a")
    for path, small in (
        (by_hand("events", "list: [" + ", ".join("a" * 40) + "]"), RevisionBudget(events=30)),
        (by_hand("chars", "note: " + "a" * 500), RevisionBudget(block_chars=300)),
        (by_hand("file", "topic: a", "b" * 500), RevisionBudget(file_chars=300)),
    ):
        assert state(path) == REVISION_PRESENT, path  # premise: one record's own budget is enough
        assert state(plain, small) == REVISION_PRESENT and not small.spent, path  # premise
        assert state(path, small) == REVISION_OVER_BUDGET, path
        assert small.spent and state(plain, small) == REVISION_OVER_BUDGET, path  # what was spent stays spent
    assert state(by_hand("merge", "base: &a {x: 1}\nuse: {<<: *a}")) == REVISION_OVER_BUDGET
    used = RevisionBudget()
    assert state(by_hand("broken", "list: [a, b, c"), used) == REVISION_UNREADABLE
    assert used.events < RevisionBudget().events  # a refused block is charged too

    # Review round 1's records: written through the store, a list of 300 in the frontmatter of each.
    extra = {"observations": [f"entry-{i:03d}" for i in range(300)]}
    items = []
    for n in range(MAX_CHECKS_PER_SINK):
        items.append(await _shown(store, await _write(store, f"reports/work-{n}.md", extra_frontmatter=extra)))
    parsed: list[str] = []
    parse = store._parse_document

    def counted(raw: str) -> tuple[dict, str]:
        parsed.append(raw)
        return parse(raw)

    monkeypatch.setattr(store, "_parse_document", counted)
    with claim_ledger_scope(monitor):
        assert _note(*items) == MAX_CHECKS_PER_SINK
        _check(monitor)
    assert 0 < len(parsed) < MAX_CHECKS_PER_SINK
    assert monitor.tally() == {
        (SEAM_TOOL, FRESH): len(parsed), (SEAM_TOOL, UNCHECKED): MAX_CHECKS_PER_SINK - len(parsed),
    }
    assert monitor.failures == 0 and _marked(caplog) == []


async def test_a_failed_read_spends_the_budget_and_a_refused_open_does_not(
    store: RecordsStore, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T20."""
    paths = [await _write(store, f"reports/{name}.md") for name in ("first", "torn", "last")]
    items = [await _shown(store, path) for path in paths]
    torn = store.repo_path / paths[1]
    real_open = Path.open

    def checked() -> dict[tuple[str, str], int]:
        """The tally of one sink check over the three claims, in the order written."""
        monitor = ClaimCurrencyMonitor(store)
        with claim_ledger_scope(monitor):
            assert _note(*items) == len(items)
            _check(monitor)
        assert monitor.failures == 0
        return monitor.tally()

    def failing(step: str) -> Callable[..., Any]:
        """``Path.open`` with the torn record's file failing at ``step``, as a disk or a network share can."""
        class Torn(io.StringIO):
            def read(self, size: int | None = -1, /) -> str:
                if step == "read":
                    raise OSError(errno.EIO, "stand-in")
                return super().read(size)

            def __exit__(self, *exc: Any) -> None:
                super().__exit__(*exc)
                if step == "exit":
                    raise OSError(errno.EIO, "stand-in")

        def opened(path: Path, *args: Any, **kwargs: Any) -> Any:
            if path.name != torn.name:
                return real_open(path, *args, **kwargs)
            if step == "open":
                raise PermissionError(errno.EACCES, "stand-in")
            return Torn("---\nauthor: Zephyr\nupdated: u\n---\n\ntext\n")

        return opened

    assert checked() == {(SEAM_TOOL, FRESH): 3}  # premise
    stopped = {(SEAM_TOOL, FRESH): 1, (SEAM_TOOL, UNKNOWN): 1, (SEAM_TOOL, UNCHECKED): 1}
    for step, expected in (
        ("open", {(SEAM_TOOL, FRESH): 2, (SEAM_TOOL, UNKNOWN): 1}),  # nothing was read, so nothing is spent
        ("read", stopped),
        ("exit", stopped),
    ):
        with monkeypatch.context() as patch:
            patch.setattr(Path, "open", failing(step))
            assert checked() == expected, step

    # Review round 2's case, with real bytes: a good frontmatter and a body that is not UTF-8.
    torn.write_bytes(torn.read_bytes() + b"\x93")
    budget = RevisionBudget()
    states = [store.current_revision(path, reader_id=READER, budget=budget).state for path in paths]
    assert states == [REVISION_PRESENT, REVISION_UNREADABLE, REVISION_OVER_BUDGET] and budget.spent
    assert checked() == stopped


# -- the source ------------------------------------------------------------------------------------------------------------


def test_the_statements_sit_where_the_contract_puts_them() -> None:
    """T13."""
    tree = ast.parse((_SRC / "knowledge" / "claim_currency.py").read_text(encoding="utf-8"))
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    names |= {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names |= {alias.name for alias in node.names}
            assert not (getattr(node, "module", None) or "").startswith("probos.cognitive")
    assert [name for name in sorted(names) if re.search("episodic|write_entry|write_notebook|emit", name)] == []

    sink = function("src/probos/tools/registry.py", "ToolRegistry.check_and_invoke").body
    [index] = [
        i for i, node in enumerate(sink)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and ast.unparse(node.value.func) == "currency_at"
    ]
    before = sink[index - 1]
    assert isinstance(before, ast.If) and ast.unparse(before.test) == "self._tools.get(tool_id) is None"
    assert "resolve_permission" in ast.unparse(sink[index + 1])

    last = function("src/probos/cognitive/cognitive_agent.py", "CognitiveAgent.handle_intent").body[-1]
    assert isinstance(last, ast.Try) and len(last.body) == 1 and isinstance(last.body[0], ast.With)
    assert ast.unparse(last.body[0].items[0]).startswith("claim_ledger_scope(")


def test_the_oracle_consumers_are_the_declared_ones() -> None:
    """T14."""
    found: dict[str, int] = {}
    for path in sorted(_SRC.rglob("*.py")):
        hits = len(_ORACLE_CALL.findall(path.read_text(encoding="utf-8")))
        if hits:
            found[path.relative_to(_SRC).as_posix()] = hits
    assert found == _ORACLE_CONSUMERS, "a new Oracle consumer is enrolled in the claim ledger or declared unknown"


@pytest.mark.skipif(sys.platform == "win32", reason="only POSIX raises for a name past 255 bytes; links need privilege on Windows")
async def test_a_name_posix_refuses_and_a_link_loop_are_answers(store: RecordsStore, monitor: ClaimCurrencyMonitor) -> None:
    """T15: the real cases behind T4's stand-ins."""
    long_name = "x" * 300 + ".md"
    with pytest.raises(OSError) as refused:
        (store.repo_path / "reports" / long_name).stat()
    assert refused.value.errno == errno.ENAMETOOLONG  # premise
    (store.repo_path / "reports" / "loop.md").symlink_to("loop.md")
    paths = [f"reports/{long_name}", "reports/loop.md"]
    for path in paths:
        assert store.current_revision(path, reader_id=READER).state in {REVISION_MISSING, REVISION_UNREADABLE}, path[:12]
    with claim_ledger_scope(monitor):
        assert _note(*[_item(path) for path in paths]) == 2
        _check(monitor)
    assert monitor.failures == 0 and sum(monitor.tally().values()) == 2
