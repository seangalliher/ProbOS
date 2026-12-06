"""BF-1015 S2 (#1904): a cut Ship's Records snippet says so, and ``[READ_NOTEBOOK]`` returns a normal entry whole.

Contract: prompts/bf-1015-s2-cut-notices.md, 8.1. Real objects: a ``RecordsStore`` and a ``SemanticKnowledgeLayer`` on
``tmp_path``, BF-679's reader identity function over the shared fake registry and ontology, the ``OracleService``,
``OracleQueryTool``, ``ReadRecordTool``, the ``ToolRegistry``, the ``ToolPermissionStore``, the
``WorkItemAgenticExecutor`` and the proactive loop's self-monitoring pull. Every name S2 adds is imported inside the
test that uses it, so the file collects on the unfixed code and every test but one fails there on its own. That
one, ``test_an_entry_of_200_characters_or_fewer_carries_no_notice`` (C4), pins compatibility and passes on both.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor
from probos.cognitive.decomposer import _CAPABILITY_GAP_RE
from probos.cognitive.oracle_service import OracleResult, _fuse_record_results
from probos.cognitive.provenance import ProvenanceEnvelope
from probos.cognitive.swe_harness.tool_call import ToolCallRequest
from probos.knowledge.records_store import RecordsStore, record_is_readable
from probos.knowledge.semantic import SemanticKnowledgeLayer
from probos.startup.communication import _register_oracle_query_tool, _register_read_record_tool
from probos.tools.oracle_query_tool import OracleQueryTool
from probos.tools.permissions import ToolPermissionStore
from probos.tools.registry import ToolRegistry
from tests.test_ad1139_oracle_query_tool import _RecordingOracle, _ScriptedLLM, _agentic_runtime, _result
from tests.test_ad1189_deferred_tool_schemas import _HeavyTool, _ScriptedLLM as _StepLLM
from tests.test_bf1015_s1_read_record import (
    _EZRI_PATH,
    _agents,
    _ontology,
    _read_record_module,
    _resolver,
    _text,
    _tool,
    _whole,
)
from tests.test_bf679_oracle_records_reader_identity import _oracle
from tests.test_bf949_notebook_reader_identity import _store
from tests.test_bf950_oracle_result_age import _proactive_render, _self_monitoring, _sensorium_render
from tests.test_self_monitoring import _make_agent, _make_loop, _make_runtime

EZRI = _text("Ezri's note on the introspection gap.", 1251, "EZRI-TAIL")
B200 = _text("Short note on the introspection gap.", 200, "B200")
B150 = _text("Short note on the introspection gap.", 150, "B150")
COIL = _text("Zephyr's engineering notes on the warp coil.", 1251, "COIL-TAIL")

_B200_PATH = "notebooks/Ezri/b200.md"
_B150_PATH = "notebooks/Ezri/b150.md"

# The paths of the length limit (S1's _MAX_PATH_LINE_CHARS, 256 characters). Each is built from two parts, as S1's
# _LONGEST is, so that no part passes 255 bytes: on Linux a part over 255 bytes makes Path.exists() raise ENAMETOOLONG
# (the first Linux CI run of S1's pull request failed on a 256-character part; S1's contract, Section 12). This file
# only renders envelopes with these paths, but a later test could hand one to a store.
LONGEST = "reports/" + "a" * 245 + ".md"  # 8 + 245 + 3 = 256 characters, in parts of 7 and 248: accepted
TOO_LONG = "reports/" + "a" * 246 + ".md"  # 8 + 246 + 3 = 257 characters, in parts of 7 and 249: refused


def _read_notice(path: str) -> str:
    return f"[snippet: 200 of 1,251 characters; read the whole record with read_record path={path}]"


EXPECTED_READ = _read_notice(_EZRI_PATH)
EXPECTED_PLAIN = "[snippet: 200 of 1,251 characters]"

_MARKER = re.compile(r"\[source:records relevance:\d\.\d{2}(?: age:\d+[smhd]( STALE)?)?\]")


def _marker_index(lines: list[str]) -> int:
    """The index of the one records provenance-marker line in a rendered result."""
    found = [number for number, line in enumerate(lines) if _MARKER.fullmatch(line)]
    assert len(found) == 1, lines
    return found[0]


def _envelope(tier: str, content: str, metadata: dict[str, Any], score: float = 0.8) -> ProvenanceEnvelope:
    return ProvenanceEnvelope.from_oracle_result(_result(tier, content, score=score, metadata=metadata))


class _ReadCounter:
    """The real store behind a counter of the paths ``read_entry`` was asked for; given an ``error``, it raises it."""

    def __init__(self, store: RecordsStore, *, error: Exception | None = None) -> None:
        self._store = store
        self._error = error
        self.paths: list[str] = []

    async def read_entry(self, path: str, reader_id: str, reader_department: str = "") -> Any:
        self.paths.append(path)
        if self._error is not None:
            raise self._error
        return await self._store.read_entry(path, reader_id, reader_department)

    async def search(self, *args: Any, **kwargs: Any) -> Any:
        """The real store's keyword search, not counted (the Oracle's keyword axis calls it)."""
        return await self._store.search(*args, **kwargs)


@pytest.fixture
async def store(tmp_path: Path) -> RecordsStore:
    return await _store(tmp_path)


@pytest.fixture
async def layer(tmp_path: Path) -> Any:
    semantic_layer = SemanticKnowledgeLayer(db_path=tmp_path / "semantic", episodic_memory=None)
    await semantic_layer.start()
    try:
        yield semantic_layer
    finally:
        await semantic_layer.stop()


@pytest.fixture
async def permissions() -> Any:
    permission_store = ToolPermissionStore()
    await permission_store.start()
    try:
        yield permission_store
    finally:
        await permission_store.stop()


async def test_the_keyword_search_counts_each_records_body(store: RecordsStore) -> None:
    await store.write_notebook("Ezri", "self-introspection-gap", EZRI, department="medical")
    await store.write_notebook("Ezri", "b200", B200, department="medical")
    await store.write_notebook("Ezri", "b150", B150, department="medical")

    rows = await store.search("introspection gap", scope="ship", reader_id="Ezri", reader_department="medical")

    by_path = {row["path"]: row for row in rows}
    assert set(by_path) == {_EZRI_PATH, _B200_PATH, _B150_PATH}
    assert {path: row["content_chars"] for path, row in by_path.items()} == {
        _EZRI_PATH: 1251, _B200_PATH: 200, _B150_PATH: 150,
    }
    for path, body in ((_EZRI_PATH, EZRI), (_B200_PATH, B200), (_B150_PATH, B150)):
        assert by_path[path]["snippet"] == body[:200], path


def test_snippet_cut_text_states_a_cut_and_only_a_cut() -> None:
    from probos.knowledge.records_store import snippet_cut_text

    assert snippet_cut_text("x" * 200, 1251) == "200 of 1,251 characters"
    assert snippet_cut_text("x" * 4000, 9500) == "4,000 of 9,500 characters"
    for total in (None, True, -1):
        assert snippet_cut_text("x" * 200, total) == "the first 200 characters; the record may be longer", total
    not_a_cut = [
        ("x" * 200, 200),
        ("x" * 150, 150),
        ("x" * 200, 150),
        ("x" * 199, None),
        ("x" * 201, None),
        (None, 500),
    ]
    wrong = [
        (None if shown is None else len(shown), total, got)
        for shown, total in not_a_cut
        if (got := snippet_cut_text(shown, total)) != ""
    ]
    assert wrong == []


async def test_ezri_finds_her_entry_and_the_notice_names_read_record_only_when_offered(store: RecordsStore) -> None:
    from probos.tools.oracle_query_tool import RECORD_READER_OFFERED_KEY

    await store.write_notebook("Ezri", "self-introspection-gap", EZRI, department="medical")
    oracle_query = OracleQueryTool(oracle=_oracle(records_store=store, resolver=_resolver()))
    params = {"query": "introspection gap", "kind": "records"}

    offered = {"agent_id": "agent-ezri", RECORD_READER_OFFERED_KEY: True}
    searched = await oracle_query.invoke(params, offered)
    assert searched.error is None
    lines = searched.output.splitlines()
    marker = _marker_index(lines)
    assert lines[marker + 1] == f"(record path: {_EZRI_PATH})"
    assert lines[marker + 2] == EXPECTED_READ
    assert lines[marker + 3] == EZRI[:200]
    assert "EZRI-TAIL" not in searched.output

    named = re.search(r"read_record path=(\S+)\]", searched.output)
    assert named is not None, searched.output
    read = await _tool(store).invoke({"path": named.group(1)}, offered)
    assert read.error is None
    assert read.output == _whole(_read_record_module(), named.group(1), EZRI)

    for context in (
        {"agent_id": "agent-ezri"},
        {"agent_id": "agent-ezri", RECORD_READER_OFFERED_KEY: "yes"},
    ):
        plain = await oracle_query.invoke(params, context)
        assert plain.error is None, context
        plain_lines = plain.output.splitlines()
        assert plain_lines[_marker_index(plain_lines) + 2] == EXPECTED_PLAIN, context
        assert "read_record" not in plain.output, context


async def test_an_entry_of_200_characters_or_fewer_carries_no_notice(store: RecordsStore) -> None:
    await store.write_notebook("Ezri", "b200", B200, department="medical")
    await store.write_notebook("Ezri", "b150", B150, department="medical")
    oracle = _oracle(records_store=store, resolver=_resolver())

    searched = await OracleQueryTool(oracle=oracle).invoke(
        {"query": "introspection gap", "kind": "records"}, {"agent_id": "agent-ezri"},
    )
    passive = await oracle.query_formatted("introspection gap", agent_id="agent-ezri", tiers=["records"])

    assert searched.error is None
    for output in (searched.output, passive):
        assert "[snippet:" not in output
        assert B200 in output
        assert B150 in output


async def test_the_semantic_path_counts_the_body_with_no_new_index_field(store: RecordsStore, layer: Any) -> None:
    store.set_semantic_indexer(layer)
    await store.write_notebook("Ezri", "self-introspection-gap", EZRI, department="medical")
    await store.write_notebook("Ezri", "b150", B150, department="medical")
    reads = _ReadCounter(store)
    oracle = _oracle(records_store=reads, semantic_layer=layer, enabled=True)

    rows = await layer.search(
        "introspection gap", types=["records"], limit=5, include_episodes=False,
        records_scope="ship", reader_id="Ezri", reader_department="medical",
    )
    assert {row["metadata"]["path"] for row in rows} == {_EZRI_PATH, _B150_PATH}  # premise: both were indexed
    assert all("content_chars" not in row and "content_chars" not in row["metadata"] for row in rows)

    results = await oracle._query_records_semantic(
        "introspection gap", k=5, reader_id="Ezri", reader_department="medical",
    )

    assert {r.metadata["path"]: r.metadata["content_chars"] for r in results} == {_EZRI_PATH: 1251, _B150_PATH: 150}
    assert sorted(reads.paths) == sorted([_EZRI_PATH, _B150_PATH])  # round 1: every hit is read once, short or long


async def test_a_raised_read_keeps_the_hit_without_a_total_and_a_gone_record_is_dropped(
    store: RecordsStore, layer: Any, caplog: pytest.LogCaptureFixture,
) -> None:
    """A read that raises keeps the hit with an unknown total and logs a WARNING; a record that is gone is dropped;
    a records result with no count renders "the record may be longer"."""
    store.set_semantic_indexer(layer)
    await store.write_notebook("Ezri", "self-introspection-gap", EZRI, department="medical")

    failing = _ReadCounter(store, error=OSError("the record cannot be read"))
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.oracle_service"):
        failed = await _oracle(records_store=failing, semantic_layer=layer, enabled=True)._query_records_semantic(
            "introspection gap", k=5, reader_id="Ezri", reader_department="medical",
        )
    assert [r.metadata["content_chars"] for r in failed] == [None]
    assert failing.paths == [_EZRI_PATH]  # the read was tried, and raised
    assert [
        record for record in caplog.records
        if record.levelno == logging.WARNING and "BF-1015 S2" in record.getMessage()
    ]

    (store.repo_path / _EZRI_PATH).unlink()
    rows = await layer.search(
        "introspection gap", types=["records"], limit=5, include_episodes=False,
        records_scope="ship", reader_id="Ezri", reader_department="medical",
    )
    assert [row["metadata"]["path"] for row in rows] == [_EZRI_PATH]  # premise: the index row outlives the file
    unlinked = await _oracle(records_store=store, semantic_layer=layer, enabled=True)._query_records_semantic(
        "introspection gap", k=5, reader_id="Ezri", reader_department="medical",
    )
    assert unlinked == []  # round 1: read_entry gives None for a record that is gone, so the hit is not shown

    from probos.tools.oracle_query_tool import RECORD_READER_OFFERED_KEY

    uncounted = OracleQueryTool(oracle=_RecordingOracle([_result("records", "x" * 200, metadata={"path": _EZRI_PATH})]))
    rendered = await uncounted.invoke(
        {"query": "introspection gap"}, {"agent_id": "agent-ezri", RECORD_READER_OFFERED_KEY: True},
    )
    assert rendered.error is None
    assert (
        "[snippet: the first 200 characters; the record may be longer; read the whole record with read_record path="
        + _EZRI_PATH + "]"
    ) in rendered.output.splitlines()


async def test_the_passive_oracle_section_states_the_cut_and_names_no_tool(store: RecordsStore) -> None:
    await store.write_notebook("Ezri", "self-introspection-gap", EZRI, department="medical")
    await store.write_notebook("Ezri", "b150", B150, department="medical")
    oracle = _oracle(records_store=store, resolver=_resolver())

    out = await oracle.query_formatted("introspection gap", agent_id="agent-ezri", tiers=["records"])

    cut = [line for line in out.splitlines() if _EZRI_PATH in line]
    short = [line for line in out.splitlines() if _B150_PATH in line]
    assert len(cut) == 1 and len(short) == 1, out
    assert cut[0].endswith(f") {EZRI[:200]} {EXPECTED_PLAIN}")
    assert "[snippet:" not in short[0]
    assert "read_record" not in out


@pytest.mark.parametrize("with_reader", [True, False])
async def test_the_loop_tells_oracle_query_whether_read_record_is_offered(
    store: RecordsStore, permissions: ToolPermissionStore, with_reader: bool,
) -> None:
    from probos.knowledge.records_store import SEARCH_SNIPPET_CHARS

    assert len(EZRI) > SEARCH_SNIPPET_CHARS  # premise: the entry is longer than its snippet, so the loop shows a cut
    await store.write_notebook("Ezri", "self-introspection-gap", EZRI, department="medical")
    tool_registry = ToolRegistry()
    tool_registry.set_permission_store(permissions)
    _register_oracle_query_tool(
        tool_registry=tool_registry, enabled=True, oracle=_oracle(records_store=store, resolver=_resolver()),
    )
    if with_reader:
        _register_read_record_tool(
            tool_registry=tool_registry, enabled=True, records_store=store, registry=_agents(), ontology=_ontology(),
        )
    needle = EXPECTED_READ if with_reader else EXPECTED_PLAIN
    llm = _ScriptedLLM({"query": "introspection gap", "kind": "records"}, needle=needle)

    outcome = await WorkItemAgenticExecutor(llm_client=llm).run(
        agent_id="agent-ezri",
        instructions="Look up your note before answering.",
        task_text="What did you write about the introspection gap?",
        runtime=_agentic_runtime(tool_registry=tool_registry, permission_store=permissions),
        department="medical",
        rank="ensign",
        max_iterations=3,
        tier="standard",
    )

    offered = {tool["function"]["name"] for tool in llm.requests[0].tools}
    assert "oracle_query" in offered
    assert ("read_record" in offered) is with_reader
    assert len(llm.requests) == 2
    assert needle in llm.requests[1].prompt
    if not with_reader:
        assert "read_record path=" not in llm.requests[1].prompt
    assert outcome.final_text == "commons consulted"


def test_entry_text_puts_the_notice_after_the_path_line_for_records_only() -> None:
    from probos.knowledge.records_store import CONTENT_CHARS_KEY
    from probos.tools.oracle_query_tool import _entry_text

    path = "notebooks/Ezri/x.md"
    path_line = f"(record path: {path})"
    cut = {"path": path, CONTENT_CHARS_KEY: 1251}

    named = _envelope("records", "x" * 200, cut)
    assert _entry_text(named, record_reader=True).split("\n") == [
        named.tag.format_inline(), path_line, _read_notice(path), "x" * 200,
    ]
    assert _entry_text(named, record_reader=False).split("\n") == [
        named.tag.format_inline(), path_line, EXPECTED_PLAIN, "x" * 200,
    ]

    archived = _envelope("archive", "x" * 200, cut)
    assert _entry_text(archived, record_reader=True) == archived.render()

    assert len(TOO_LONG) == 257 and max(len(part) for part in TOO_LONG.split("/")) <= 255  # premise: refused, 2 parts
    unnamed = _envelope("records", "x" * 200, {"path": TOO_LONG, CONTENT_CHARS_KEY: 1251})
    assert _entry_text(unnamed, record_reader=True).split("\n") == [
        unnamed.tag.format_inline(), EXPECTED_PLAIN, "x" * 200,
    ]

    whole = _envelope("records", "x" * 200, {"path": path, CONTENT_CHARS_KEY: 200})
    assert _entry_text(whole, record_reader=True).replace(path_line + "\n", "", 1) == whole.render()

    short = _envelope("records", "x" * 10, {"path": path})
    assert _entry_text(short, record_reader=True).split("\n") == [short.tag.format_inline(), path_line, "x" * 10]


async def test_read_notebook_returns_a_normal_entry_whole(store: RecordsStore) -> None:
    await store.write_notebook("Ezri", "self-introspection-gap", EZRI, department="medical")

    result = await _self_monitoring(store, "Ezri", pending="self-introspection-gap")

    notebook = result["notebook_content"]
    assert notebook["snippet"] == EZRI
    assert notebook["cut_notice"] == ""
    for rendered in (_sensorium_render(result), await _proactive_render(result)):
        lines = rendered.split("\n")
        assert lines[lines.index("</notebook>") - 1].endswith("EZRI-TAIL")
        assert "[read back:" not in rendered


@pytest.mark.parametrize(
    ("length", "notice"),
    [
        pytest.param(4000, "", id="4000"),
        pytest.param(
            4001, "[read back: 4,000 of 4,001 characters of this entry; the rest is not shown here.]", id="4001",
        ),
        pytest.param(
            9500, "[read back: 4,000 of 9,500 characters of this entry; the rest is not shown here.]", id="9500",
        ),
    ],
)
async def test_a_read_back_past_the_bound_says_so(store: RecordsStore, length: int, notice: str) -> None:
    from probos.proactive import NOTEBOOK_READ_BACK_CHARS

    assert NOTEBOOK_READ_BACK_CHARS == 4000  # premise: the cases are the bound, one past it and far past it
    body = _text("Ezri's long note on the introspection gap.", length, "LONG-TAIL")
    await store.write_notebook("Ezri", "long", body, department="medical")

    result = await _self_monitoring(store, "Ezri", pending="long")

    notebook = result["notebook_content"]
    assert notebook["snippet"] == body[:4000]
    assert notebook["cut_notice"] == notice
    for rendered in (_sensorium_render(result), await _proactive_render(result)):
        lines = rendered.split("\n")
        end = lines.index("</notebook>")
        assert lines[end - 1] == (notice or body[:4000])
        assert ("[read back:" in rendered) is bool(notice)


@pytest.mark.parametrize(
    ("slug", "notice"),
    [
        pytest.param(
            "warp-coil",
            "[read back: 200 of 1,251 characters of this entry. [READ_NOTEBOOK warp-coil] reads up to 4,000 "
            "characters of it next cycle.]",
            id="warp-coil",
        ),
        pytest.param(
            "coil.v2", "[read back: 200 of 1,251 characters of this entry; the rest is not shown here.]", id="coil.v2",
        ),
        # Round 1: ".md" inside the name is kept, so the topic is the file's own name, has a dot, and offers no tag.
        pytest.param(
            "coil.md-v2", "[read back: 200 of 1,251 characters of this entry; the rest is not shown here.]",
            id="coil.md-v2",
        ),
    ],
)
async def test_the_self_monitoring_pull_names_the_read_that_shows_more(
    store: RecordsStore, slug: str, notice: str,
) -> None:
    from probos.proactive import _READ_NOTEBOOK_TAG_RE

    await store.write_notebook("Zephyr", slug, COIL, department="engineering")

    result = await _self_monitoring(store, "Zephyr")

    notebook = result["notebook_content"]
    assert notebook["topic"] == slug  # round 1: the file name less one ".md"
    assert notebook["snippet"] == COIL[:200]
    assert notebook["cut_notice"] == notice
    if slug != "warp-coil":
        return

    # The chain: the tag the notice offers is the tag the proactive loop parses, and the read it queues shows the whole.
    offered = _READ_NOTEBOOK_TAG_RE.search(notebook["cut_notice"])
    assert offered is not None, notebook["cut_notice"]
    loop = _make_loop()
    loop._runtime = _make_runtime()
    loop._runtime.ward_room = MagicMock()
    loop._runtime.ward_room.list_channels = AsyncMock(return_value=[])
    loop._runtime.trust_network = MagicMock()
    loop._runtime.trust_network.get_score = MagicMock(return_value=0.65)
    loop._runtime.registry = MagicMock()
    loop._runtime.ward_room_router = None
    agent = _make_agent(agent_id="id-Zephyr", callsign="Zephyr", department="engineering")
    await loop._extract_and_execute_actions(agent, f"Reviewing. {offered.group(0)}")
    queued = loop._pending_notebook_reads[agent.id]
    assert queued == "warp-coil"

    read_back = (await _self_monitoring(store, "Zephyr", pending=queued))["notebook_content"]
    assert read_back["snippet"] == COIL
    assert read_back["cut_notice"] == ""


def test_authored_strings_do_not_read_as_a_capability_gap() -> None:
    from probos.knowledge.records_store import snippet_cut_text
    from probos.proactive import _READ_BACK_MORE, _READ_BACK_REST
    from probos.tools.oracle_query_tool import _CUT_NOTICE, _CUT_NOTICE_READ

    counted = snippet_cut_text("x" * 200, 1251)
    uncounted = snippet_cut_text("x" * 200, None)
    authored = {
        "notice": _CUT_NOTICE.format(counts=counted),
        "notice naming the tool": _CUT_NOTICE_READ.format(counts=counted, path=_EZRI_PATH),
        "notice of an unknown total": _CUT_NOTICE.format(counts=uncounted),
        "notice of an unknown total naming the tool": _CUT_NOTICE_READ.format(counts=uncounted, path=_EZRI_PATH),
        "counted text": counted,
        "unknown total text": uncounted,
        "passive suffix": f" [snippet: {counted}]",
        "passive suffix of an unknown total": f" [snippet: {uncounted}]",
        "read back offering the tag": _READ_BACK_MORE.format(
            shown=200, total=1251, tag="[READ_NOTEBOOK warp-coil]", bound=4000,
        ),
        "read back without the tag": _READ_BACK_REST.format(shown=4000, total=9500),
    }

    assert _CAPABILITY_GAP_RE.search("I cannot read that notebook") is not None  # premise: the pattern is live
    assert [label for label, text in authored.items() if _CAPABILITY_GAP_RE.search(text)] == []


def test_one_snippet_width_and_a_bounded_entry() -> None:
    from probos.knowledge import records_store, semantic
    from probos.knowledge.records_store import CONTENT_CHARS_KEY, SEARCH_SNIPPET_CHARS
    from probos.proactive import NOTEBOOK_READ_BACK_CHARS
    from probos.tools.oracle_query_tool import _MAX_ENTRY_CHARS, _cap_entry, _entry_text

    assert semantic._RECORD_SNIPPET_CHARS == records_store.SEARCH_SNIPPET_CHARS == SEARCH_SNIPPET_CHARS == 200
    assert NOTEBOOK_READ_BACK_CHARS == 4000

    assert len(LONGEST) == 256 and max(len(part) for part in LONGEST.split("/")) <= 255  # premise: accepted, 2 parts
    envelope = _envelope(
        "records",
        "x" * 200,
        {"path": LONGEST, CONTENT_CHARS_KEY: 999_999_999, "frontmatter": {"updated": 1}},
        score=0.99,
    )
    text = _entry_text(envelope, record_reader=True)

    assert " age:" in text.split("\n")[0]  # premise: the marker carries an age
    assert text.count(LONGEST) == 2  # premise: the path line and the notice both name the longest path
    assert len(text) <= _MAX_ENTRY_CHARS
    assert _cap_entry(text) == text


async def test_a_semantic_hit_the_reader_may_no_longer_read_is_dropped(store: RecordsStore, layer: Any) -> None:
    """Round 1 (F1): indexed as ship-readable, then made private while the best-effort index update was lost."""
    store.set_semantic_indexer(layer)
    await store.write_notebook(
        "Ezri", "self-introspection-gap", EZRI, department="medical", classification="ship",
    )
    store.set_semantic_indexer(None)  # the index update of the next write is lost (the documented failure mode)
    await store.write_notebook(
        "Ezri", "self-introspection-gap", EZRI, department="medical", classification="private",
    )
    rows = await layer.search(
        "introspection gap", types=["records"], limit=5, include_episodes=False,
        records_scope="ship", reader_id="Wesley", reader_department="science",
    )
    assert [row["metadata"]["path"] for row in rows] == [_EZRI_PATH]  # premise: the stale row still admits Wesley
    assert await store.read_entry(_EZRI_PATH, "Wesley", "science") is None  # premise: the record refuses him now

    oracle = _oracle(records_store=store, semantic_layer=layer, enabled=True)
    assert await oracle._query_records_semantic(
        "introspection gap", k=5, reader_id="Wesley", reader_department="science",
    ) == []
    # Tier 2's one entry (OracleService.query, which oracle_query and the passive section both use): absent there too.
    assert await oracle._query_records(
        "introspection gap", k=3, reader_id="Wesley", reader_department="science",
    ) == []

    own = await oracle._query_records_semantic(
        "introspection gap", k=5, reader_id="Ezri", reader_department="medical",
    )
    assert [(r.metadata["path"], r.metadata["content_chars"]) for r in own] == [(_EZRI_PATH, 1251)]  # author reads

    unwired = await _oracle(semantic_layer=layer, enabled=True)._query_records_semantic(
        "introspection gap", k=5, reader_id="Ezri", reader_department="medical",
    )
    assert [(r.metadata["path"], r.metadata["content_chars"]) for r in unwired] == [(_EZRI_PATH, None)]  # no store

    # Round 2: a reader in a department note's department who is not its author still finds it (both rules admit).
    store.set_semantic_indexer(layer)
    ward = _text("Ward note on the introspection gap.", 1251, "WARD-TAIL")
    await store.write_notebook("Ezri", "ward-note", ward, department="medical", classification="department")
    same_department = await oracle._query_records_semantic(
        "introspection gap", k=5, reader_id="Bones", reader_department="medical",
    )
    assert [(r.metadata["path"], r.metadata["content_chars"]) for r in same_department] == [
        ("notebooks/Ezri/ward-note.md", 1251),
    ]


async def test_a_stale_short_semantic_row_gets_the_current_total(store: RecordsStore, layer: Any) -> None:
    """Round 1 (F5): a row indexed at 150 characters, then the record rewritten to 1,251 while the update was lost."""
    from probos.tools.oracle_query_tool import RECORD_READER_OFFERED_KEY

    store.set_semantic_indexer(layer)
    await store.write_notebook("Ezri", "b150", B150, department="medical")
    store.set_semantic_indexer(None)
    await store.write_notebook("Ezri", "b150", EZRI, department="medical")
    assert len(B150) == 150 < 200 < 1251 == len(EZRI)  # premise: the row's snippet is short, the record is not

    reads = _ReadCounter(store)
    semantic = await _oracle(records_store=reads, semantic_layer=layer, enabled=True)._query_records_semantic(
        "introspection gap", k=5, reader_id="Ezri", reader_department="medical",
    )
    assert [(r.metadata["path"], r.content, r.metadata["content_chars"]) for r in semantic] == [
        (_B150_PATH, B150, 1251),  # the row's text as indexed (not refreshed), and the record's current length
    ]
    assert reads.paths == [_B150_PATH]

    oracle_query = OracleQueryTool(
        oracle=_oracle(records_store=store, semantic_layer=layer, enabled=True, resolver=_resolver()),
    )
    searched = await oracle_query.invoke(
        {"query": "introspection gap", "kind": "records"},
        {"agent_id": "agent-ezri", RECORD_READER_OFFERED_KEY: True},
    )
    assert searched.error is None
    lines = searched.output.splitlines()
    marker = _marker_index(lines)
    assert lines[marker + 1] == f"(record path: {_B150_PATH})"
    # 150 shown of 1,251: 150 < 1,251, so it is a cut; fusion keeps the semantic payload (150 characters).
    expected = "[snippet: 150 of 1,251 characters; read the whole record with read_record path=" + _B150_PATH + "]"
    assert lines[marker + 2] == expected


async def test_fusion_keeps_a_body_length_either_axis_counted(store: RecordsStore, layer: Any) -> None:
    """Round 1 (F6): the payload comes from the semantic axis; its length may come from either axis."""
    from probos.knowledge.records_store import CONTENT_CHARS_KEY

    def hit(metadata: dict[str, Any]) -> OracleResult:
        return OracleResult(
            source_tier="records", content="x" * 200, score=0.5, metadata=metadata, provenance="[ship's records]",
        )

    for semantic_total, keyword_total, expected in ((None, 1251, 1251), (1251, 1300, 1300), (1251, None, 1251),
                                                    (None, None, None)):
        semantic_metadata = {"path": _EZRI_PATH, CONTENT_CHARS_KEY: semantic_total}
        fused = _fuse_record_results(
            [hit(semantic_metadata)], [hit({"path": _EZRI_PATH, CONTENT_CHARS_KEY: keyword_total})], k=3,
        )
        assert [r.metadata[CONTENT_CHARS_KEY] for r in fused] == [expected], (semantic_total, keyword_total)
        assert semantic_metadata == {"path": _EZRI_PATH, CONTENT_CHARS_KEY: semantic_total}  # input not changed
    unkeyed = {"path": _EZRI_PATH}
    assert _fuse_record_results([hit(unkeyed)], [hit({"path": _EZRI_PATH})], k=3)[0].metadata is unkeyed

    store.set_semantic_indexer(layer)
    await store.write_notebook("Ezri", "self-introspection-gap", EZRI, department="medical")
    failing = _ReadCounter(store, error=OSError("the record cannot be read"))
    results = await _oracle(records_store=failing, semantic_layer=layer, enabled=True)._query_records(
        "introspection gap", k=3, reader_id="Ezri", reader_department="medical",
    )
    assert [(r.metadata["path"], r.metadata["content_chars"]) for r in results] == [(_EZRI_PATH, 1251)]
    assert failing.paths == [_EZRI_PATH]  # the semantic read raised; the keyword axis counted 1,251


async def test_a_read_record_withheld_from_the_first_offer_is_not_named(
    store: RecordsStore, permissions: ToolPermissionStore,
) -> None:
    """Round 1 (F2): with AD-1189 on, read_record is registered and permitted but withheld behind load_tools."""
    await store.write_notebook("Ezri", "self-introspection-gap", EZRI, department="medical")
    tool_registry = ToolRegistry()
    tool_registry.set_permission_store(permissions)
    _register_oracle_query_tool(
        tool_registry=tool_registry, enabled=True, oracle=_oracle(records_store=store, resolver=_resolver()),
    )
    _register_read_record_tool(
        tool_registry=tool_registry, enabled=True, records_store=store, registry=_agents(), ontology=_ontology(),
    )
    # AD-1189's large probe: withholding it shrinks the offer whatever the two real definitions weigh, so it arms.
    tool_registry.register(_HeavyTool())
    runtime = _agentic_runtime(tool_registry=tool_registry, permission_store=permissions)
    runtime.config.agentic_tools.deferred_tool_schema_threshold_bytes = 1  # every deferrable definition is withheld
    llm = _StepLLM([
        [ToolCallRequest(name="load_tools", arguments={"names": ["oracle_query"]}, id="load-oracle")],
        [ToolCallRequest(
            name="oracle_query", arguments={"query": "introspection gap", "kind": "records"}, id="oracle-call",
        )],
        "commons consulted",
    ])

    outcome = await WorkItemAgenticExecutor(llm_client=llm).run(
        agent_id="agent-ezri",
        instructions="Look up your note before answering.",
        task_text="What did you write about the introspection gap?",
        runtime=runtime,
        department="medical",
        rank="ensign",
        max_iterations=4,
        tier="standard",
    )

    first = {tool["function"]["name"] for tool in llm.requests[0].tools}
    assert "load_tools" in first and not first & {"oracle_query", "read_record"}, first  # premise: both withheld
    second = {tool["function"]["name"] for tool in llm.requests[1].tools}
    assert "oracle_query" in second and "read_record" not in second, second  # premise: only oracle_query loaded
    assert len(llm.requests) == 3
    assert EXPECTED_PLAIN in llm.requests[2].prompt
    assert "read_record path=" not in llm.requests[2].prompt
    assert outcome.final_text == "commons consulted"


def test_the_notice_names_read_record_only_for_a_path_read_record_accepts() -> None:
    """Round 1 (F3): S1's path line prints any printable path of up to 256 characters; read_record refuses more."""
    from probos.knowledge.records_store import CONTENT_CHARS_KEY
    from probos.tools.oracle_query_tool import _entry_text

    refused = [
        "notebooks/Ezri/.handover.md",  # a part that starts with a dot (a real notebook on the vessel)
        "_archived/notebooks/Ezri/x.md",
        "notebooks/Ezri/x.txt",
        "notebooks//x.md",
        "notebooks/Ezri/a:b.md",
        "notebooks\\Ezri\\x.md",
        " notebooks/Ezri/x.md",  # read_record strips it, so the notice would print a string it does not read
    ]
    for path in refused:
        envelope = _envelope("records", "x" * 200, {"path": path, CONTENT_CHARS_KEY: 1251})
        assert _entry_text(envelope, record_reader=True).split("\n") == [
            envelope.tag.format_inline(), f"(record path: {path})", EXPECTED_PLAIN, "x" * 200,
        ], path

    from probos.tools.read_record_tool import record_path_accepted

    accepted = ["notebooks/Ezri/x.md", _EZRI_PATH, LONGEST]
    assert [path for path in accepted if not record_path_accepted(path)] == []
    assert [path for path in refused if record_path_accepted(path)] == []
    assert not record_path_accepted(None) and not record_path_accepted("") and not record_path_accepted(TOO_LONG)
    module = _read_record_module()
    for path in [*accepted, *refused, TOO_LONG]:
        assert record_path_accepted(path) is (module._record_path(path) == path), path  # read_record's own rule


_SCOPE_PATH = "notebooks/Ezri/scope.md"


@pytest.mark.parametrize(
    ("rewrite", "agent_id", "reader_id", "reader_department", "author_sees"),
    [
        # (a) A department note with no department field: read_entry admits a reader with no department (empty equals
        # empty); the keyword rule admits only the author (records_store.py, record_is_readable's docstring).
        pytest.param("department", "agent-drift", "Drift", "", [(_SCOPE_PATH, 1251)], id="department-no-field"),
        # (b) A fleet note: read_entry admits every reader; the keyword rule refuses it at the Oracle's scope (ship),
        # its author included, because the scope level is checked first.
        pytest.param("fleet", "agent-zephyr", "Zephyr", "science", [], id="fleet"),
        # (c) A frontmatter that is a YAML list: read_entry returns it to the Captain; the keyword axis withholds it.
        pytest.param("list", "captain", "captain", "", None, id="non-mapping-frontmatter"),
    ],
)
async def test_a_semantic_hit_is_shown_only_if_the_keyword_rule_admits_the_record_now(
    store: RecordsStore, layer: Any, rewrite: str, agent_id: str, reader_id: str, reader_department: str,
    author_sees: list[tuple[str, int]] | None,
) -> None:
    """Round 2 (R2-F1): indexed as ship-readable, then rewritten while the best-effort index update was lost."""
    from probos.tools.oracle_query_tool import RECORD_READER_OFFERED_KEY

    store.set_semantic_indexer(layer)
    await store.write_notebook("Ezri", "scope", EZRI, department="", classification="ship")
    store.set_semantic_indexer(None)  # the index update of the next write is lost (the documented failure mode)
    if rewrite == "list":
        (store.repo_path / _SCOPE_PATH).write_text("---\n- a\n- b\n---\n" + EZRI + "\n", encoding="utf-8")
    else:
        await store.write_notebook("Ezri", "scope", EZRI, department="", classification=rewrite)

    rows = await layer.search(
        "introspection gap", types=["records"], limit=5, include_episodes=False,
        records_scope="ship", reader_id=reader_id, reader_department=reader_department,
    )
    assert [row["metadata"]["path"] for row in rows] == [_SCOPE_PATH]  # premise: the stale row admits the reader
    entry = await store.read_entry(_SCOPE_PATH, reader_id, reader_department)
    assert type(entry) is dict  # premise: read_entry admits the reader now
    frontmatter = entry["frontmatter"]
    assert type(frontmatter) is not dict or not record_is_readable(
        frontmatter, scope="ship", reader_id=reader_id, reader_department=reader_department,
    )  # premise: the keyword search's rule refuses it now
    assert await store.search(
        "introspection gap", scope="ship", reader_id=reader_id, reader_department=reader_department,
    ) == []  # premise: so the keyword axis does not list it

    oracle = _oracle(records_store=store, semantic_layer=layer, enabled=True, resolver=_resolver())
    assert await oracle._query_records_semantic(
        "introspection gap", k=5, reader_id=reader_id, reader_department=reader_department,
    ) == []
    assert await oracle._query_records(
        "introspection gap", k=3, reader_id=reader_id, reader_department=reader_department,
    ) == []

    # The chain the probe walked: oracle_query, with read_record offered, neither lists the record nor points at it.
    searched = await OracleQueryTool(oracle=oracle).invoke(
        {"query": "introspection gap", "kind": "records"}, {"agent_id": agent_id, RECORD_READER_OFFERED_KEY: True},
    )
    assert searched.error is None
    assert searched.metadata["candidate_count"] == 0
    assert _SCOPE_PATH not in searched.output

    if author_sees is not None:
        own = await oracle._query_records_semantic(
            "introspection gap", k=5, reader_id="Ezri", reader_department="",
        )
        assert [(r.metadata["path"], r.metadata["content_chars"]) for r in own] == author_sees
