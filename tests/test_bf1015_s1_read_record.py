"""BF-1015 S1 (#1904): ``read_record`` reads one Ship's Records entry whole, in sections of 4,000 characters.

Contract: prompts/bf-1015-s1-read-record-tool.md, 6.1. Real objects: a ``RecordsStore`` on ``tmp_path``, BF-679's reader
identity function over the shared fake registry and ontology, the ``ToolRegistry`` and ``ToolPermissionStore``, the
``WorkItemAgenticExecutor``, and ``OracleQueryTool`` over a real ``OracleService``. Nothing here imports
``probos.tools.read_record_tool`` at module level (``_read_record_module`` does, when a test runs), so the file collects
on the unfixed code and each test fails on its own.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from probos.cognitive.agent_mode import PLAN_MODE_TOOL_IDS
from probos.cognitive.agentic_dispatch import _GATED_TOOL_IDS, WorkItemAgenticExecutor
from probos.cognitive.decomposer import _CAPABILITY_GAP_RE
from probos.cognitive.oracle_service import make_reader_identity_resolver
from probos.cognitive.provenance import ProvenanceEnvelope
from probos.cognitive.swe_harness.agentic_loop import truncate_tool_output
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock
from probos.config import AgenticToolsConfig
from probos.knowledge import records_store as records_module
from probos.knowledge.records_store import RecordsStore
from probos.tools.effect_tiers import TIER_ROUTINE, tool_tier
from probos.tools.oracle_query_tool import OracleQueryTool
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolPermission, refuse_undeclared_params
from probos.tools.registry import ToolRegistry
from probos.types import LLMResponse
from tests.test_ad1139_oracle_query_tool import _NoToolLLM, _RecordingOracle, _agentic_runtime, _result
from tests.test_bf679_oracle_records_reader_identity import _FakeAgent, _FakeOntology, _FakeRegistry, _oracle
from tests.test_bf949_notebook_reader_identity import _BRAVO, _SECRET, _store, _write_bravo_secret

_REPO_ROOT = Path(__file__).resolve().parents[1]
_LOGGER = "probos.tools.read_record_tool"
_EZRI_PATH = "notebooks/Ezri/self-introspection-gap.md"
_ALL_DEPARTMENTS = ("engineering", "science", "medical", "security", "operations", "bridge")
_RANKS = ("ensign", "lieutenant", "commander", "senior_officer")
_LONGEST = "a" * 253 + ".md"
_TOO_LONG = "a" * 254 + ".md"

_BAD_SHAPES: tuple[tuple[str, dict[str, Any]], ...] = (
    ("empty", {"path": ""}),
    ("blank", {"path": "  "}),
    ("absolute", {"path": "/etc/passwd"}),
    ("drive", {"path": "C:/Windows/win.ini"}),
    ("unc", {"path": "\\\\srv\\share\\x.md"}),
    ("backslashes", {"path": "notebooks\\Ezri\\x.md"}),
    ("parent", {"path": "../out.md"}),
    ("parent in the middle", {"path": "notebooks/../../x.md"}),
    ("current directory", {"path": "./notebooks/x.md"}),
    ("git directory", {"path": ".git/logs/HEAD"}),
    ("dot directory", {"path": "notebooks/.drafts/x.md"}),
    ("archived", {"path": "_archived/notebooks/Ezri/x.md"}),
    ("archived in capitals", {"path": "_ARCHIVED/x.md"}),
    ("not markdown", {"path": "notebooks/Ezri/x.yaml"}),
    ("stream", {"path": "notebooks/Ezri/x.md:s"}),
    ("stream named like a record", {"path": "notebooks/Ezri/x.md:s.md"}),
    ("empty part", {"path": "notebooks//x.md"}),
    ("directory", {"path": "notebooks/Ezri/"}),
    ("257 characters", {"path": _TOO_LONG}),
    ("control character", {"path": "notebooks/Ezri/x\n.md"}),
    ("integer", {"path": 42}),
    ("none", {"path": None}),
    ("list", {"path": ["notebooks/x.md"]}),
    ("missing", {}),
)

_BAD_OFFSETS: tuple[tuple[str, Any], ...] = (
    ("negative", -1),
    ("bool", True),
    ("fraction", 1.5),
    ("word", "abc"),
    ("negative string", "-5"),
    ("exponent string", "1e3"),
    ("list", [4000]),
    ("past the limit", 10**10),
    ("infinity", float("inf")),
)


def _read_record_module() -> Any:
    import probos.tools.read_record_tool as module

    return module


def _agents() -> _FakeRegistry:
    return _FakeRegistry([
        _FakeAgent("agent-ezri", callsign="Ezri", agent_type="counselor"),
        _FakeAgent("agent-bravo", callsign="Bravo", agent_type="engineer"),
        _FakeAgent("agent-zephyr", callsign="Zephyr", agent_type="scientist"),
        _FakeAgent("agent-anvil", callsign="Anvil", agent_type="engineer"),
        _FakeAgent("agent-drift", callsign="Drift", agent_type="drifter"),
        _FakeAgent("agent-cap", callsign="captain", agent_type="sentinel"),
    ])


def _ontology() -> _FakeOntology:
    return _FakeOntology({
        "counselor": "medical",
        "engineer": "engineering",
        "scientist": "science",
        "drifter": None,
        "sentinel": "science",
    })


def _resolver() -> Any:
    return make_reader_identity_resolver(registry=_agents(), ontology=_ontology())


def _tool(records: Any, resolver: Any = None) -> Any:
    module = _read_record_module()
    return module.ReadRecordTool(
        records_store=records, reader_resolver=_resolver() if resolver is None else resolver,
    )


def _registrar() -> Any:
    _read_record_module()
    from probos.startup.communication import _register_read_record_tool

    return _register_read_record_tool


def _registered(store: RecordsStore, permissions: ToolPermissionStore) -> ToolRegistry:
    tool_registry = ToolRegistry()
    tool_registry.set_permission_store(permissions)
    _registrar()(
        tool_registry=tool_registry, enabled=True, records_store=store, registry=_agents(), ontology=_ontology(),
    )
    return tool_registry


async def _read(tool: Any, path: str, agent: str = "agent-ezri", **params: Any) -> Any:
    return await tool.invoke({"path": path, **params}, {"agent_id": agent})


def _whole(module: Any, path: str, body: str) -> str:
    return module._HEADER_WHOLE.format(total=len(body), path=path) + "\n\n" + body


def _numbers(header: str) -> tuple[int, int, int]:
    match = re.search(r"characters (\d+) to (\d+) of (\d+)", header)
    assert match is not None, header
    return int(match[1]), int(match[2]), int(match[3])


def _text(opening: str, length: int, tail: str) -> str:
    """``length`` characters of ``opening``, counted filler and ``tail``, with no leading or trailing whitespace."""
    filler = " ".join(f"{n:04d}" for n in range(length))
    text = f"{opening} {filler}"[: length - len(tail) - 1] + f" {tail}"
    assert len(text) == length and text == text.strip()
    return text


def _position_text(length: int) -> str:
    """Text whose every ten characters begin with their own offset, so a section cut one character off shows."""
    text = "".join(f"{offset:09d}|" for offset in range(0, length, 10))
    assert len(text) == length
    return text


async def _owner_reads(store: RecordsStore, path: str, reader: str, department: str, body: str) -> dict[str, Any]:
    entry = await store.read_entry(path, reader, department)
    assert entry is not None and entry["content"] == body
    return entry


async def _ship_report(store: RecordsStore) -> tuple[str, str]:
    path, body = "reports/ship-brief.md", "SHIP-BRIEF: the corridor lighting schedule."
    await store.write_entry(author="Carol", path=path, content=body, message="ship brief", classification="ship")
    await _owner_reads(store, path, "Carol", "", body)
    return path, body


class _CountingStore:
    """The real store behind a counter: what ``read_entry`` was asked, and as whom."""

    def __init__(self, store: RecordsStore) -> None:
        self._store = store
        self.calls: list[tuple[str, str, str]] = []

    async def read_entry(self, path: str, reader_id: str, reader_department: str = "") -> Any:
        self.calls.append((path, reader_id, reader_department))
        return await self._store.read_entry(path, reader_id, reader_department)


class _RaisingStore:
    def __init__(self, error: Exception) -> None:
        self._error = error

    async def read_entry(self, *_args: Any, **_kwargs: Any) -> Any:
        raise self._error


class _EntryStore:
    """Answers every path with one unclassified entry, so a path no file system could hold can be read."""

    def __init__(self, text: str) -> None:
        self._text = text

    async def read_entry(self, path: str, reader_id: str, reader_department: str = "") -> dict[str, Any]:
        return {"frontmatter": {}, "content": self._text, "path": path}


class _ReadingLLM:
    """One ``read_record`` call, then a final answer; ``requests`` holds every request the loop sent."""

    def __init__(self, arguments: dict[str, Any]) -> None:
        self._arguments = arguments
        self.requests: list[Any] = []

    async def complete(self, request: Any, **_kwargs: object) -> LLMResponse:
        self.requests.append(request)
        if len(self.requests) == 1:
            return LLMResponse(
                content="",
                tokens_used=1,
                content_blocks=[
                    ToolUseBlock(
                        tool_call=ToolCallRequest(name="read_record", arguments=self._arguments, id="read-record-call")
                    )
                ],
            )
        return LLMResponse(content="read", tokens_used=1, content_blocks=[TextBlock(text="read")])


def _raises(_agent_id: str) -> tuple[str, str]:
    raise RuntimeError("registry offline")


def _answers(answer: Any) -> Any:
    return lambda _agent_id: answer


@pytest.fixture
async def store(tmp_path: Path) -> RecordsStore:
    return await _store(tmp_path)


@pytest.fixture
async def permissions() -> Any:
    permission_store = ToolPermissionStore()
    await permission_store.start()
    try:
        yield permission_store
    finally:
        await permission_store.stop()


async def test_ezri_reads_her_1251_character_entry_whole_in_one_call(store: RecordsStore) -> None:
    body = _text("Ezri's note on the introspection gap.", 1251, "EZRI-TAIL")
    await store.write_notebook("Ezri", "self-introspection-gap", body, department="medical")
    entry = await _owner_reads(store, _EZRI_PATH, "Ezri", "medical", body)
    assert entry["frontmatter"]["classification"] == "private"

    module = _read_record_module()
    result = await _read(_tool(store), _EZRI_PATH)

    assert result.error is None
    assert result.output == module._HEADER_WHOLE.format(total=1251, path=_EZRI_PATH) + "\n\n" + body
    assert result.output.endswith("EZRI-TAIL")
    assert result.metadata == {"start": 0, "end": 1251, "total": 1251}


async def test_a_long_entry_walks_to_the_end_by_the_offsets_its_headers_give(store: RecordsStore) -> None:
    body = _position_text(9500)
    path = "notebooks/Ezri/long-walk.md"
    await store.write_notebook("Ezri", "long-walk", body, department="medical")
    await _owner_reads(store, path, "Ezri", "medical", body)

    module = _read_record_module()
    tool = _tool(store)
    results: list[Any] = []
    headers: list[str] = []
    sections: list[str] = []
    params: dict[str, Any] = {"path": path}
    for _ in range(4):
        result = await tool.invoke(params, {"agent_id": "agent-ezri"})
        assert result.error is None
        header, _, section = result.output.partition("\n\n")
        results.append(result)
        headers.append(header)
        sections.append(section)
        following = re.search(r"offset=(\d+)", header)
        if following is None:
            break
        params = {"path": path, "offset": int(following.group(1))}

    assert [_numbers(header) for header in headers] == [(0, 4000, 9500), (4000, 8000, 9500), (8000, 9500, 9500)]
    assert [(r.metadata["start"], r.metadata["end"], r.metadata["total"]) for r in results] == [
        (0, 4000, 9500), (4000, 8000, 9500), (8000, 9500, 9500),
    ]
    assert headers == [
        module._HEADER_MORE.format(path=path, start=0, end=4000, total=9500),
        module._HEADER_MORE.format(path=path, start=4000, end=8000, total=9500),
        module._HEADER_END.format(path=path, start=8000, end=9500, total=9500),
    ]
    assert "".join(sections) == body


async def test_a_digit_string_offset_reads_the_same_section(store: RecordsStore) -> None:
    body = _position_text(9500)
    path = "notebooks/Ezri/long-walk.md"
    await store.write_notebook("Ezri", "long-walk", body, department="medical")
    await _owner_reads(store, path, "Ezri", "medical", body)

    tool = _tool(store)
    by_int = await _read(tool, path, offset=4000)

    assert by_int.error is None
    assert by_int.output.endswith("\n\n" + body[4000:8000])
    assert by_int.metadata == {"start": 4000, "end": 8000, "total": 9500}
    for spelled in ("4000", 4000.0):
        again = await _read(tool, path, offset=spelled)
        assert (again.error, again.output, again.metadata) == (None, by_int.output, by_int.metadata)


async def test_another_agents_private_notebook_answers_as_a_missing_path(
    store: RecordsStore, caplog: pytest.LogCaptureFixture,
) -> None:
    await _write_bravo_secret(store)
    entry = await store.read_entry(_BRAVO, "Bravo", "engineering")
    assert entry is not None and _SECRET in entry["content"]

    module = _read_record_module()
    tool = _tool(store)
    absent = "notebooks/Bravo/absent.md"
    with caplog.at_level(logging.DEBUG, logger="probos"):
        answers = [(path, await _read(tool, path, "agent-zephyr")) for path in (_BRAVO, absent)]

    for path, result in answers:
        assert result.error == module.NO_RECORD.format(path=path)
        assert result.output is None
        assert result.metadata == {}
        assert _SECRET not in f"{result.output}{result.error}"
    assert _SECRET not in caplog.text


async def test_a_department_document_is_refused_to_another_department(store: RecordsStore) -> None:
    path, body = "reports/eng-brief.md", "ENG-BRIEF: the warp coil torque schedule."
    await store.write_entry(
        author="Carol", path=path, content=body, message="eng brief", classification="department",
        department="engineering",
    )
    await _owner_reads(store, path, "Bravo", "engineering", body)
    assert await store.read_entry(path, "Zephyr", "science") is None

    module = _read_record_module()
    tool = _tool(store)
    as_bravo = await _read(tool, path, "agent-bravo")
    as_zephyr = await _read(tool, path, "agent-zephyr")

    assert as_bravo.error is None and as_bravo.output == _whole(module, path, body)
    assert as_zephyr.error == module.NO_RECORD.format(path=path)
    for context in (
        {"agent_id": "agent-zephyr", "department": "engineering"},
        {"agent_id": "agent-zephyr", "agent_department": "engineering"},
    ):
        claimed = await tool.invoke({"path": path}, context)
        assert claimed.error == module.NO_RECORD.format(path=path), context


async def test_a_reader_with_no_department_gets_no_department_document_without_a_department_field(
    store: RecordsStore,
) -> None:
    path, body = "reports/loose.md", "LOOSE-REPORT: a department document that names no department."
    await store.write_entry(
        author="Carol", path=path, content=body, message="loose", classification="department",
    )
    loose = await _owner_reads(store, path, "Drift", "", body)
    assert "department" not in loose["frontmatter"]
    assert _resolver()("agent-drift") == ("Drift", "")

    module = _read_record_module()
    result = await _read(_tool(store), path, "agent-drift")

    assert result.error == module.NO_RECORD.format(path=path)
    assert result.output is None


async def test_an_unparsed_frontmatter_is_private_to_its_owner(store: RecordsStore) -> None:
    path, body = "notebooks/Bravo/broken.md", "BROKEN-NOTE: the body under a frontmatter YAML refuses."
    raw = f"---\nkey: [unclosed\n---\n\n{body}"
    broken = store.repo_path / "notebooks" / "Bravo" / "broken.md"
    broken.parent.mkdir(parents=True, exist_ok=True)
    broken.write_text(raw, encoding="utf-8")
    assert records_module._load_document(raw)[2] is True
    await _owner_reads(store, path, "Bravo", "engineering", body)

    module = _read_record_module()
    tool = _tool(store)
    as_zephyr = await _read(tool, path, "agent-zephyr")
    as_bravo = await _read(tool, path, "agent-bravo")

    assert as_zephyr.error == module.NO_RECORD.format(path=path)
    assert as_bravo.error is None and as_bravo.output == _whole(module, path, body)


async def test_an_agent_resolved_to_the_unrestricted_reader_reads_as_anonymous(
    store: RecordsStore, caplog: pytest.LogCaptureFixture,
) -> None:
    await _write_bravo_secret(store)
    ship_path, ship_body = await _ship_report(store)
    assert _resolver()("agent-cap") == ("captain", "science")
    unrestricted = await store.read_entry(_BRAVO, "captain", "science")
    assert unrestricted is not None and _SECRET in unrestricted["content"]

    module = _read_record_module()
    counting = _CountingStore(store)
    tool = _tool(counting)
    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        private = await _read(tool, _BRAVO, "agent-cap")
        shipped = await _read(tool, ship_path, "agent-cap")

    assert private.error == module.NO_RECORD.format(path=_BRAVO)
    assert shipped.error is None and shipped.output == _whole(module, ship_path, ship_body)
    assert [call[1:] for call in counting.calls] == [("", ""), ("", "")]
    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING and "BF-1015" in r.getMessage()]
    assert warnings and all("agent-cap" in message and "unrestricted" in message for message in warnings)


@pytest.mark.parametrize(
    ("context", "resolver"),
    [
        pytest.param(None, None, id="no-context"),
        pytest.param({}, None, id="empty-context"),
        pytest.param({"agent_id": ""}, None, id="empty-agent-id"),
        pytest.param({"agent_id": "agent-nobody"}, None, id="unknown-agent"),
        pytest.param({"agent_id": "agent-ezri"}, _raises, id="resolver-raises"),
        pytest.param({"agent_id": "agent-ezri"}, _answers("x"), id="resolver-answers-a-string"),
        pytest.param({"agent_id": "agent-ezri"}, _answers(("a", None)), id="resolver-answers-a-pair-with-none"),
    ],
)
async def test_an_unresolvable_caller_reads_as_anonymous(
    store: RecordsStore, context: dict[str, Any] | None, resolver: Any,
) -> None:
    private_path, private_body = "notebooks/Ezri/inner-notes.md", "INNER-NOTES: what Ezri keeps to herself."
    await store.write_notebook("Ezri", "inner-notes", private_body, department="medical")
    await _owner_reads(store, private_path, "Ezri", "medical", private_body)
    ship_path, ship_body = await _ship_report(store)

    module = _read_record_module()
    counting = _CountingStore(store)
    tool = _tool(counting, resolver)
    private = await tool.invoke({"path": private_path}, context)
    shipped = await tool.invoke({"path": ship_path}, context)

    assert private.error == module.NO_RECORD.format(path=private_path)
    assert shipped.error is None and shipped.output == _whole(module, ship_path, ship_body)
    assert [call[1:] for call in counting.calls] == [("", ""), ("", "")]


async def test_a_path_of_the_wrong_shape_is_refused_before_the_store_is_asked(store: RecordsStore) -> None:
    assert (len(_LONGEST), len(_TOO_LONG)) == (256, 257)
    drafts = store.repo_path / "notebooks" / ".drafts"
    drafts.mkdir(parents=True)
    (drafts / "x.md").write_text("A draft nobody gave a frontmatter.", encoding="utf-8")
    await store.write_entry(
        author="Carol", path="_archived/notebooks/Ezri/x.md", content="Retired.", message="retired",
        classification="ship",
    )
    for held in ("notebooks/.drafts/x.md", "_archived/notebooks/Ezri/x.md"):
        assert await store.read_entry(held, "Zephyr", "science") is not None

    module = _read_record_module()
    counting = _CountingStore(store)
    tool = _tool(counting)
    offenders = []
    for label, params in _BAD_SHAPES:
        asked = len(counting.calls)
        result = await tool.invoke(params, {"agent_id": "agent-zephyr"})
        if result.error != module.INVALID_PATH or result.output is not None or len(counting.calls) != asked:
            offenders.append((label, result.error))
    assert offenders == []
    assert counting.calls == []

    longest = await _read(tool, _LONGEST, "agent-zephyr")

    assert counting.calls == [(_LONGEST, "Zephyr", "science")]
    assert longest.error == module.NO_RECORD.format(path=_LONGEST)


@pytest.mark.parametrize(
    "error",
    [
        pytest.param(OSError("the disk went away"), id="os-error"),
        pytest.param(ValueError("not a path"), id="value-error"),
        pytest.param(UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"), id="unicode-decode-error"),
        pytest.param(None, id="a-directory-where-the-file-should-be"),
    ],
)
async def test_a_read_that_raises_answers_as_no_record(
    store: RecordsStore, caplog: pytest.LogCaptureFixture, error: Exception | None,
) -> None:
    path = "notebooks/Ezri/dir.md"
    if error is None:
        (store.repo_path / "notebooks" / "Ezri" / "dir.md").mkdir(parents=True)
        with pytest.raises(OSError):
            await store.read_entry(path, "Ezri", "medical")
        records: Any = store
    else:
        records = _RaisingStore(error)

    module = _read_record_module()
    tool = _tool(records)
    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        result = await _read(tool, path)

    assert result.error == module.NO_RECORD.format(path=path)
    assert result.output is None
    assert any(r.levelno == logging.WARNING and "BF-1015" in r.getMessage() for r in caplog.records)


async def test_bad_offsets_are_refused_and_past_the_end_is_stated(store: RecordsStore) -> None:
    body = _text("Ezri's note on the introspection gap.", 1251, "EZRI-TAIL")
    await store.write_notebook("Ezri", "self-introspection-gap", body, department="medical")
    await _owner_reads(store, _EZRI_PATH, "Ezri", "medical", body)
    empty_path = "reports/empty.md"
    await store.write_entry(author="Carol", path=empty_path, content="", message="empty", classification="ship")
    await _owner_reads(store, empty_path, "Ezri", "medical", "")

    module = _read_record_module()
    tool = _tool(store)
    accepted = []
    for label, offset in _BAD_OFFSETS:
        result = await _read(tool, _EZRI_PATH, offset=offset)
        if result.error != module.INVALID_OFFSET or result.output is not None:
            accepted.append((label, result.error))
    assert accepted == []

    for offset in (1251, 5000):
        past = await _read(tool, _EZRI_PATH, offset=offset)
        assert past.error == module.PAST_END.format(offset=offset, path=_EZRI_PATH, total=1251)
        assert past.output is None
    start = await _read(tool, empty_path)
    assert start.error is None
    assert start.output == module._HEADER_EMPTY.format(path=empty_path)
    past_empty = await _read(tool, empty_path, offset=1)
    assert past_empty.error == module.PAST_END.format(offset=1, path=empty_path, total=0)


async def test_an_undeclared_parameter_is_refused(store: RecordsStore) -> None:
    body = "EZRI-NOTE: the introspection gap."
    await store.write_notebook("Ezri", "self-introspection-gap", body, department="medical")
    await _owner_reads(store, _EZRI_PATH, "Ezri", "medical", body)

    counting = _CountingStore(store)
    tool = _tool(counting)
    params = {"path": _EZRI_PATH, "limit": 10}
    expected = refuse_undeclared_params(tool, params)
    assert expected is not None and expected.error

    refused = await tool.invoke(params, {"agent_id": "agent-ezri"})

    assert refused.error == expected.error
    assert refused.output is None
    assert counting.calls == []
    plain = await _read(tool, _EZRI_PATH)
    assert plain.error is None and len(counting.calls) == 1


async def test_every_answer_fits_the_loops_bound_untouched() -> None:
    module = _read_record_module()
    loop_config = yaml.safe_load((_REPO_ROOT / "config" / "system.yaml").read_text("utf-8"))["agentic_loop"]
    max_chars = loop_config["tool_result_max_chars"]
    assert max_chars >= module.MAX_OUTPUT_CHARS
    longest_header = module._HEADER_MORE.format(
        path="p" * module.MAX_PATH_CHARS, start=999_999_999, end=999_999_999, total=999_999_999,
    )
    assert len(longest_header) + 2 + module.SECTION_CHARS <= module.MAX_OUTPUT_CHARS

    path = "notebooks/Ezri/" + "a" * (256 - len("notebooks/Ezri/") - len(".md")) + ".md"
    assert len(path) == 256
    tool = _tool(_EntryStore(_position_text(9500)))
    result = await _read(tool, path)

    assert result.error is None
    assert result.output.startswith(module._HEADER_MORE.format(path=path, start=0, end=4000, total=9500))
    assert len(result.output) <= module.MAX_OUTPUT_CHARS
    assert truncate_tool_output(result.output, max_chars=max_chars) is result.output


def test_authored_strings_do_not_read_as_a_capability_gap() -> None:
    module = _read_record_module()
    tool = module.ReadRecordTool(records_store=None, reader_resolver=_resolver())
    path = _EZRI_PATH
    authored = {
        "whole header": module._HEADER_WHOLE.format(total=1251, path=path),
        "more header": module._HEADER_MORE.format(start=0, end=4000, total=9500, path=path),
        "end header": module._HEADER_END.format(start=8000, end=9500, total=9500, path=path),
        "empty header": module._HEADER_EMPTY.format(path=path),
        "no record": module.NO_RECORD.format(path=path),
        "invalid path": module.INVALID_PATH,
        "invalid offset": module.INVALID_OFFSET,
        "past end": module.PAST_END.format(offset=5000, path=path, total=1251),
        "description": tool.description,
        "path description": tool.input_schema["properties"]["path"]["description"],
        "offset description": tool.input_schema["properties"]["offset"]["description"],
        "output description": tool.output_schema["description"],
    }

    assert _CAPABILITY_GAP_RE.search("I cannot read that notebook") is not None
    assert [label for label, text in authored.items() if _CAPABILITY_GAP_RE.search(text)] == []


async def test_registration_needs_the_flag_a_store_a_registry_and_an_ontology(
    store: RecordsStore, permissions: ToolPermissionStore,
) -> None:
    register = _registrar()
    wiring: dict[str, Any] = {
        "enabled": True, "records_store": store, "registry": _agents(), "ontology": _ontology(),
    }

    for left_out in ({"enabled": False}, {"records_store": None}, {"registry": None}, {"ontology": None}):
        unwired = ToolRegistry()
        register(tool_registry=unwired, **{**wiring, **left_out})
        assert unwired.get("read_record") is None, left_out

    tool_registry = ToolRegistry()
    tool_registry.set_permission_store(permissions)
    register(tool_registry=tool_registry, **wiring)
    registered = tool_registry.get("read_record")
    assert registered is not None
    register(tool_registry=tool_registry, **wiring)
    assert tool_registry.count() == 1
    assert tool_registry.get("read_record") is registered
    for department in _ALL_DEPARTMENTS:
        for rank in _RANKS:
            assert tool_registry.check_permission(
                f"{department}-1", "read_record", ToolPermission.READ, agent_department=department, agent_rank=rank,
            ), (department, rank)
    assert not tool_registry.check_permission(
        "civilian-1", "read_record", ToolPermission.READ, agent_department="hospitality", agent_rank="ensign",
    )
    assert AgenticToolsConfig().oracle_query_enabled is False


async def test_the_loop_offers_read_record_and_the_entry_reaches_the_next_turn(
    store: RecordsStore, permissions: ToolPermissionStore,
) -> None:
    body = _text("Ezri's note on the introspection gap.", 1251, "EZRI-TAIL")
    await store.write_notebook("Ezri", "self-introspection-gap", body, department="medical")
    await _owner_reads(store, _EZRI_PATH, "Ezri", "medical", body)

    tool_registry = _registered(store, permissions)
    module = _read_record_module()
    llm = _ReadingLLM({"path": _EZRI_PATH})
    outcome = await WorkItemAgenticExecutor(llm_client=llm).run(
        agent_id="agent-ezri",
        instructions="Read your entry before answering.",
        task_text="What did you write about the introspection gap?",
        runtime=_agentic_runtime(tool_registry=tool_registry, permission_store=permissions),
        department="medical",
        rank="ensign",
        max_iterations=3,
        tier="standard",
    )

    offered = {tool["function"]["name"] for tool in llm.requests[0].tools}
    assert "read_record" in offered
    assert len(llm.requests) == 2
    assert "EZRI-TAIL" in llm.requests[1].prompt
    assert module._HEADER_WHOLE.format(total=1251, path=_EZRI_PATH) in llm.requests[1].prompt
    assert outcome.denied_tools == []
    assert outcome.stopped_reason == "complete"


async def test_a_captain_grant_does_not_route_around_the_department_gate(
    store: RecordsStore, permissions: ToolPermissionStore,
) -> None:
    tool_registry = _registered(store, permissions)
    await permissions.issue_grant(
        "civilian-1", "read_record", ToolPermission.READ, reason="BF-1015 S1 department-gate probe",
    )
    assert [grant.tool_id for grant in permissions.get_active_grants_sync("civilian-1")] == ["read_record"]

    llm = _NoToolLLM()
    outcome = await WorkItemAgenticExecutor(llm_client=llm).run(
        agent_id="civilian-1",
        instructions="Work the task.",
        task_text="Read an entry of the ship's records.",
        runtime=_agentic_runtime(tool_registry=tool_registry, permission_store=permissions),
        department="hospitality",
        rank="ensign",
        max_iterations=2,
        tier="standard",
    )

    assert outcome.stopped_reason == "complete"
    assert llm.requests[0].tools == []


async def test_oracle_query_names_a_records_entrys_path_on_its_own_line() -> None:
    path = "notebooks/Ezri/x.md"
    line = f"(record path: {path})"
    marker = "[source:records relevance:0.80]"

    async def rendered(*results: Any) -> str:
        outcome = await OracleQueryTool(oracle=_RecordingOracle(list(results))).invoke(
            {"query": "ezri notes"}, {"agent_id": "agent-ezri"},
        )
        assert outcome.error is None
        return outcome.output

    named = (await rendered(_result("records", "ENTRY-TEXT", metadata={"path": path}))).splitlines()
    assert marker in named
    assert named[named.index(marker) + 1 : named.index(marker) + 3] == [line, "ENTRY-TEXT"]

    archived = await rendered(_result("archive", "ARCHIVE-TEXT", metadata={"path": path}))
    assert "[source:archive relevance:0.80]\nARCHIVE-TEXT" in archived
    assert "(record path:" not in archived

    for bad in (42, None, "", "a" * 257, "notebooks/Ezri/x\n.md"):
        left_out = await rendered(_result("records", "ENTRY-TEXT", metadata={"path": bad}))
        assert f"{marker}\nENTRY-TEXT" in left_out, bad
        assert "(record path:" not in left_out, bad
    longest = "a" * 256
    assert f"{marker}\n(record path: {longest})\nENTRY-TEXT" in await rendered(
        _result("records", "ENTRY-TEXT", metadata={"path": longest}),
    )

    from probos.tools.oracle_query_tool import _entry_text

    envelope = ProvenanceEnvelope.from_oracle_result(_result("records", "ENTRY-TEXT", metadata={"path": path}))
    assert _entry_text(envelope).replace(line + "\n", "", 1) == envelope.render()
    unnamed = ProvenanceEnvelope.from_oracle_result(_result("archive", "ARCHIVE-TEXT", metadata={"path": path}))
    assert _entry_text(unnamed) == unnamed.render()


async def test_anvil_finds_his_entry_by_search_and_reads_it_whole_in_the_same_turn(store: RecordsStore) -> None:
    body = _text("Plasma conduit resonance notes from Anvil's calibration run.", 2000, "ANVIL-TAIL")
    path = "notebooks/Anvil/conduit-resonance.md"
    await store.write_notebook("Anvil", "conduit-resonance", body, department="engineering")
    await _owner_reads(store, path, "Anvil", "engineering", body)

    module = _read_record_module()
    read_record = _tool(store)
    oracle_query = OracleQueryTool(oracle=_oracle(records_store=store, resolver=_resolver()))
    context = {"agent_id": "agent-anvil"}
    searched = await oracle_query.invoke({"query": "plasma conduit resonance", "kind": "records"}, context)

    assert searched.error is None
    assert "Plasma conduit resonance" in searched.output
    assert "ANVIL-TAIL" not in searched.output
    named = re.search(r"\(record path: (\S+)\)", searched.output)
    assert named is not None, searched.output
    assert named.group(1) == path

    read = await read_record.invoke({"path": named.group(1)}, context)

    assert read.error is None
    assert read.output == _whole(module, path, body)
    assert "ANVIL-TAIL" in read.output


def test_read_record_is_a_routine_lookup_and_a_plan_mode_read() -> None:
    tool_id = _read_record_module().TOOL_ID
    from probos.cognitive.dm.earlier_lookup import LOOKUP_TOOL_IDS

    assert tool_id == "read_record"
    assert tool_tier(tool_id, reads_confined=False) == TIER_ROUTINE
    assert tool_id in PLAN_MODE_TOOL_IDS
    assert tool_id in _GATED_TOOL_IDS
    assert tool_id in LOOKUP_TOOL_IDS


def test_the_unrestricted_reader_id_matches_the_store() -> None:
    module = _read_record_module()

    assert module._UNRESTRICTED_READER == records_module._UNRESTRICTED_READER
