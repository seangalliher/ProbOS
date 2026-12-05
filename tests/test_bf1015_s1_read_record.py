"""BF-1015 S1 (#1904): ``read_record`` reads one Ship's Records entry whole, in sections of 4,000 characters.

Contract: prompts/bf-1015-s1-read-record-tool.md, 6.1. Real objects: a ``RecordsStore`` on ``tmp_path``, BF-679's reader
identity function over the shared fake registry and ontology, the ``ToolRegistry`` and ``ToolPermissionStore``, the
``WorkItemAgenticExecutor``, and ``OracleQueryTool`` over a real ``OracleService``. Nothing here imports
``probos.tools.read_record_tool`` at module level (``_read_record_module`` does, when a test runs), so the file collects
on the unfixed code and each test fails on its own.
"""

from __future__ import annotations

import contextlib
import errno
import logging
import os
import re
import shutil
import sys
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
from probos.tools.protocol import ToolPermission, declared_params, is_caller_input_error, refuse_undeclared_params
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
# 256 characters in all, with no part over 255, so the path reaches the store on every platform.
_LONGEST = "reports/" + "a" * 245 + ".md"
_TOO_LONG = "a" * 254 + ".md"
_LONG_PART = "a" * 253 + ".md"

_BAD_SHAPES: tuple[tuple[str, dict[str, Any]], ...] = (
    ("empty", {"path": ""}),
    ("blank", {"path": "  "}),
    ("absolute", {"path": "/etc/passwd"}),
    ("leading slash", {"path": "/notebooks/a.md"}),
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

    @property
    def repo_path(self) -> Path:
        return self._store.repo_path

    async def read_entry(self, path: str, reader_id: str, reader_department: str = "") -> Any:
        self.calls.append((path, reader_id, reader_department))
        return await self._store.read_entry(path, reader_id, reader_department)


class _RaisingStore:
    def __init__(self, error: Exception, repo_path: Path) -> None:
        self._error = error
        self.repo_path = repo_path

    async def read_entry(self, *_args: Any, **_kwargs: Any) -> Any:
        raise self._error


class _EntryStore:
    """Answers every path with one unclassified entry, so a path no file system could hold can be read."""

    def __init__(self, text: str, repo_path: Path) -> None:
        self._text = text
        self.repo_path = repo_path

    async def read_entry(self, path: str, reader_id: str, reader_department: str = "") -> dict[str, Any]:
        return {"frontmatter": {}, "content": self._text, "path": path}


class _PathStore:
    """What ``read_entry`` was asked, with a real ``repo_path`` and one unclassified entry for every path."""

    def __init__(self, repo_path: Path, text: str = "PATH-STORE-BODY") -> None:
        self.repo_path = repo_path
        self._text = text
        self.paths: list[str] = []

    async def read_entry(self, path: str, reader_id: str, reader_department: str = "") -> dict[str, Any]:
        self.paths.append(path)
        return {"frontmatter": {}, "content": self._text, "path": path}


class _NoRootStore:
    """A store with no ``repo_path``: the tool cannot tell where a path leads."""

    def __init__(self) -> None:
        self.calls = 0

    async def read_entry(self, *_args: Any, **_kwargs: Any) -> Any:
        self.calls += 1
        return {"frontmatter": {}, "content": "NO-ROOT-BODY"}


class _RaisingRootStore:
    """A store whose ``repo_path`` getter raises: the tool cannot tell where a path leads."""

    def __init__(self) -> None:
        self.calls = 0

    @property
    def repo_path(self) -> Path:
        raise OSError("the records root is unreachable")

    async def read_entry(self, *_args: Any, **_kwargs: Any) -> Any:
        self.calls += 1
        return {"frontmatter": {}, "content": "RAISING-ROOT-BODY"}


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

    # The valid 256-character path reaches the store as the canonical path, which for a plain name is the path itself.
    assert counting.calls == [(_LONGEST, "Zephyr", "science")]
    assert longest.error == module.NO_RECORD.format(path=_LONGEST)


@pytest.mark.parametrize(
    "error",
    [
        pytest.param(OSError("the disk went away"), id="os-error"),
        pytest.param(OSError(errno.EACCES, "Permission denied"), id="os-error-with-another-errno"),
        pytest.param(ValueError("not a path"), id="value-error"),
        pytest.param(UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"), id="unicode-decode-error"),
        pytest.param(None, id="a-directory-where-the-file-should-be"),
    ],
)
async def test_a_read_that_raises_answers_with_a_fault_and_a_warning(
    store: RecordsStore, caplog: pytest.LogCaptureFixture, error: Exception | None,
) -> None:
    path = "notebooks/Ezri/dir.md"
    if error is None:
        (store.repo_path / "notebooks" / "Ezri" / "dir.md").mkdir(parents=True)
        with pytest.raises(OSError):
            await store.read_entry(path, "Ezri", "medical")
        records: Any = store
    else:
        records = _RaisingStore(error, store.repo_path)

    module = _read_record_module()
    tool = _tool(records)
    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        result = await _read(tool, path)

    assert result.error == module.READ_FAULT.format(path=path)
    assert result.error != module.NO_RECORD.format(path=path)
    assert result.output is None
    assert result.metadata == {}
    assert not is_caller_input_error("read_record", result.error)
    assert any(r.levelno == logging.WARNING and "BF-1015" in r.getMessage() for r in caplog.records)


async def test_a_name_no_file_can_carry_answers_no_record_and_not_a_fault(
    store: RecordsStore, caplog: pytest.LogCaptureFixture,
) -> None:
    """Linux CI, 2026-12-05: one 256-character part passes the shape rule, and Linux raises ENAMETOOLONG for it (Errno 36)."""
    assert len(_LONG_PART) == 256
    module = _read_record_module()
    error = OSError(errno.ENAMETOOLONG, os.strerror(errno.ENAMETOOLONG))
    tool = _tool(_RaisingStore(error, store.repo_path))
    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        result = await _read(tool, _LONG_PART)

    assert result.error == module.NO_RECORD.format(path=_LONG_PART)
    assert result.output is None
    assert result.metadata == {}
    assert not any(r.levelno == logging.WARNING and "BF-1015" in r.getMessage() for r in caplog.records)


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
    module = _read_record_module()
    body = "EZRI-NOTE: the introspection gap."
    await store.write_notebook("Ezri", "self-introspection-gap", body, department="medical")
    await _owner_reads(store, _EZRI_PATH, "Ezri", "medical", body)

    counting = _CountingStore(store)
    tool = _tool(counting)
    params = {"path": _EZRI_PATH, "limit": 10}
    shared = refuse_undeclared_params(tool, params)
    assert shared is not None and shared.error and "limit" in shared.error

    refused = await tool.invoke(params, {"agent_id": "agent-ezri"})

    assert refused.error == module.UNKNOWN_PARAMETER
    assert refused.error != shared.error
    assert refused.output is None
    assert counting.calls == []
    for name in declared_params(tool):
        assert name in module.UNKNOWN_PARAMETER
    assert set(declared_params(tool)) == {"path", "offset"}

    long_key = "k" * 6001
    bounded = await tool.invoke({"path": _EZRI_PATH, long_key: 1}, {"agent_id": "agent-ezri"})

    assert bounded.error is not None and len(bounded.error) <= module.MAX_OUTPUT_CHARS
    assert long_key not in bounded.error
    assert bounded.error == module.UNKNOWN_PARAMETER
    assert counting.calls == []
    plain = await _read(tool, _EZRI_PATH)
    assert plain.error is None and len(counting.calls) == 1


async def test_every_answer_fits_the_loops_bound_untouched(tmp_path: Path) -> None:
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
    tool = _tool(_EntryStore(_position_text(9500), tmp_path))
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
        "read fault": module.READ_FAULT.format(path=path),
        "unknown parameter": module.UNKNOWN_PARAMETER,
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


# --- Review round 1 repair: marks (F2), the canonical target (F1) and the bound (F3) ---------------------------------


class _RepeatingLLM:
    """The same ``read_record`` call ``calls`` times, then a final answer; ``requests`` holds every request sent."""

    def __init__(self, arguments: dict[str, Any], calls: int) -> None:
        self._arguments = arguments
        self._calls = calls
        self.requests: list[Any] = []

    async def complete(self, request: Any, **_kwargs: object) -> LLMResponse:
        self.requests.append(request)
        if len(self.requests) <= self._calls:
            call = ToolCallRequest(name="read_record", arguments=self._arguments, id=f"read-record-{len(self.requests)}")
            return LLMResponse(content="", tokens_used=1, content_blocks=[ToolUseBlock(tool_call=call)])
        return LLMResponse(content="done", tokens_used=1, content_blocks=[TextBlock(text="done")])


async def _run_repeated(
    tool_registry: ToolRegistry, permissions: ToolPermissionStore, arguments: dict[str, Any], expected_text: str,
) -> Any:
    """Two identical calls through the real executor. The second request carries the first answer and the third carries both."""
    llm = _RepeatingLLM(arguments, 2)
    outcome = await WorkItemAgenticExecutor(llm_client=llm).run(
        agent_id="agent-ezri",
        instructions="Read the entry.",
        task_text="Read the entry named in the task.",
        runtime=_agentic_runtime(tool_registry=tool_registry, permission_store=permissions),
        department="medical",
        rank="ensign",
        max_iterations=3,
        tier="standard",
    )
    assert len(llm.requests) == 3
    assert expected_text in llm.requests[1].prompt
    assert expected_text in llm.requests[2].prompt
    assert outcome.stopped_reason == "complete"
    return outcome


async def test_refusals_and_caller_errors_are_not_counted_as_tool_defects(
    store: RecordsStore, permissions: ToolPermissionStore,
) -> None:
    module = _read_record_module()
    path = _EZRI_PATH
    for label, text in (
        ("no record", module.NO_RECORD.format(path=path)),
        ("invalid path", module.INVALID_PATH),
        ("invalid offset", module.INVALID_OFFSET),
        ("past end", module.PAST_END.format(offset=5000, path=path, total=1251)),
        ("unknown parameter", module.UNKNOWN_PARAMETER),
    ):
        assert is_caller_input_error("read_record", text), label
    assert not is_caller_input_error("read_record", module.READ_FAULT.format(path=path))

    body = _text("Ezri's note on the introspection gap.", 1251, "EZRI-TAIL")
    await store.write_notebook("Ezri", "self-introspection-gap", body, department="medical")
    await _owner_reads(store, _EZRI_PATH, "Ezri", "medical", body)
    tool_registry = _registered(store, permissions)

    for label, arguments, mark in (
        ("a missing path", {"path": "notebooks/Ezri/absent.md"}, "read_record refused: "),
        ("a bad offset", {"path": _EZRI_PATH, "offset": -1}, "read_record_invalid: "),
        ("an offset past the end", {"path": _EZRI_PATH, "offset": 5000}, "read_record_invalid: "),
    ):
        outcome = await _run_repeated(tool_registry, permissions, arguments, mark)
        assert outcome.tool_defect is None, label

    # The positive control: a store that raises is the tool's own failure, and the detector still sees it.
    broken = _registered(_RaisingStore(OSError("the disk went away"), store.repo_path), permissions)
    outcome = await _run_repeated(
        broken, permissions, {"path": "notebooks/Ezri/absent.md"}, module.READ_FAULT.format(path="notebooks/Ezri/absent.md"),
    )
    assert outcome.tool_defect is not None
    assert outcome.tool_defect.tool_id == "read_record"
    assert outcome.tool_defect.count == 2


def _held_archived_entry(store: RecordsStore) -> str:
    """A private entry of Ezri's under ``_archived``, which the owner reads through the store (the premise)."""
    path = "_archived/notebooks/Ezri/held.md"
    directory = store.repo_path / "_archived" / "notebooks" / "Ezri"
    directory.mkdir(parents=True)
    (directory / "held.md").write_text("---\nauthor: Ezri\nclassification: private\n---\nHELD-BODY", encoding="utf-8")
    return path


@pytest.mark.skipif(sys.platform != "win32", reason="Windows maps a trailing dot or space on a part to the same file")
async def test_a_trailing_dot_or_space_does_not_lead_past_the_archive_rule(store: RecordsStore) -> None:
    held = _held_archived_entry(store)
    owner = await store.read_entry(held, "Ezri", "medical")
    assert owner is not None and owner["content"] == "HELD-BODY"
    module = _read_record_module()
    counting = _CountingStore(store)
    tool = _tool(counting)
    plain = await _read(tool, held)
    assert plain.error == module.INVALID_PATH

    spellings = (
        "_archived./notebooks/Ezri/held.md",
        "_ARCHIVED./notebooks/Ezri/held.md",
        "_archived /notebooks/Ezri/held.md",
        "_archived../notebooks/Ezri/held.md",
        "_archived.../notebooks/Ezri/held.md",
        "_archived./notebooks/Ezri/missing.md",
    )
    leaked = await store.read_entry(spellings[0], "Ezri", "medical")
    assert leaked is not None and leaked["content"] == "HELD-BODY", "premise: the store follows the spelling to the file"
    for spelling in spellings:
        result = await _read(tool, spelling)
        assert result.error == module.NO_RECORD.format(path=spelling), spelling
        assert result.output is None and result.metadata == {}, spelling
    assert counting.calls == []


@contextlib.contextmanager
def _linked(target: Path, link: Path) -> Any:
    """A directory link ``link`` to ``target`` (a junction on Windows, a symlink elsewhere); skips where none can be made."""
    try:
        if sys.platform == "win32":
            import _winapi

            _winapi.CreateJunction(str(target), str(link))
        else:
            os.symlink(target, link, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"cannot make a directory link here: {exc}")
    try:
        yield
    finally:
        if sys.platform == "win32":
            os.rmdir(link)
        else:
            os.unlink(link)


async def test_a_link_to_a_refused_target_is_refused(store: RecordsStore) -> None:
    module = _read_record_module()
    owner_dir = store.repo_path / "notebooks" / "Ezri"
    owner_dir.mkdir(parents=True)
    drafts = store.repo_path / ".drafts"
    drafts.mkdir()
    (drafts / "x.md").write_text("DOT-BODY-NO-FRONTMATTER", encoding="utf-8")
    _held_archived_entry(store)
    allowed_body = "ALLOWED-BODY: a ship report under a linked directory."
    await store.write_entry(
        author="Carol", path="reports/real/r.md", content=allowed_body, message="allowed", classification="ship",
    )
    counting = _CountingStore(store)
    tool = _tool(counting)

    with _linked(drafts, owner_dir / "jlink"):
        through = "notebooks/Ezri/jlink/x.md"
        dotted = await store.read_entry(through, "Zephyr", "science")
        assert dotted is not None and dotted["content"] == "DOT-BODY-NO-FRONTMATTER", "premise: the store follows the link"
        result = await _read(tool, through)
        assert result.error == module.NO_RECORD.format(path=through)
        assert result.output is None
    with _linked(store.repo_path / "_archived" / "notebooks" / "Ezri", owner_dir / "alink"):
        through = "notebooks/Ezri/alink/held.md"
        archived = await store.read_entry(through, "Ezri", "medical")
        assert archived is not None and archived["content"] == "HELD-BODY", "premise: the store follows the link"
        result = await _read(tool, through)
        assert result.error == module.NO_RECORD.format(path=through)
        assert result.output is None
    assert counting.calls == []

    with _linked(store.repo_path / "reports" / "real", owner_dir / "rlink"):
        result = await _read(tool, "notebooks/Ezri/rlink/r.md")
        assert result.error is None
        assert result.output == _whole(module, "reports/real/r.md", allowed_body)
        assert counting.calls == [("reports/real/r.md", "Ezri", "medical")]


async def test_the_read_uses_the_canonical_path(tmp_path: Path) -> None:
    module = _read_record_module()
    root = tmp_path / "canonical-root"
    (root / "notebooks" / "Ezri" / "sub").mkdir(parents=True)
    (root / "notebooks" / "Ezri" / "x.md").write_text("x", encoding="utf-8")
    (root / "notebooks" / "Ezri" / "sub" / "y.md").write_text("y", encoding="utf-8")
    (root / "_archived" / "notebooks" / "Ezri").mkdir(parents=True)
    (root / "_archived" / "notebooks" / "Ezri" / "held.md").write_text("held", encoding="utf-8")
    stub = _PathStore(root, text="STUB-BODY")
    tool = _tool(stub)

    with _linked(root / "notebooks" / "Ezri" / "sub", root / "notebooks" / "Ezri" / "lnk"):
        result = await _read(tool, "notebooks/Ezri/lnk/y.md")
    assert stub.paths == ["notebooks/Ezri/sub/y.md"]
    assert result.error is None
    assert result.output == _whole(module, "notebooks/Ezri/sub/y.md", "STUB-BODY")

    with _linked(root / "_archived" / "notebooks" / "Ezri", root / "notebooks" / "Ezri" / "alink"):
        refused = await _read(tool, "notebooks/Ezri/alink/held.md")
    assert refused.error == module.NO_RECORD.format(path="notebooks/Ezri/alink/held.md")
    assert stub.paths == ["notebooks/Ezri/sub/y.md"]

    outside = tmp_path / "outside-root"
    outside.mkdir()
    (outside / "z.md").write_text("z", encoding="utf-8")
    with _linked(outside, root / "notebooks" / "Ezri" / "olink"):
        escaped = await _read(tool, "notebooks/Ezri/olink/z.md")
    assert escaped.error == module.NO_RECORD.format(path="notebooks/Ezri/olink/z.md")
    assert escaped.output is None
    assert stub.paths == ["notebooks/Ezri/sub/y.md"]

    if sys.platform == "win32":
        cased = await _read(tool, "NOTEBOOKS/ezri/x.md")
        assert cased.error is None
        assert stub.paths[-1] == "notebooks/Ezri/x.md"
        assert cased.output == _whole(module, "notebooks/Ezri/x.md", "STUB-BODY")
        before = list(stub.paths)
        dotted = await _read(tool, "_archived./notebooks/Ezri/held.md")
        assert dotted.error == module.NO_RECORD.format(path="_archived./notebooks/Ezri/held.md")
        assert stub.paths == before


def _long_path(path: Path) -> str:
    """``path`` spelled so a leading-space part survives on Windows (the extended-length prefix); plain elsewhere."""
    return "\\\\?\\" + str(path) if sys.platform == "win32" else str(path)


async def test_a_canonical_path_the_rules_would_change_is_not_read_as_another_record(tmp_path: Path) -> None:
    module = _read_record_module()
    root = tmp_path / "spaced-root"
    spaced = root / " reports"
    (root / "reports").mkdir(parents=True)
    (root / "reports" / "x.md").write_text("plain", encoding="utf-8")
    (root / "notebooks" / "Ezri").mkdir(parents=True)
    os.makedirs(_long_path(spaced))
    try:
        with open(_long_path(spaced / "x.md"), "w", encoding="utf-8") as handle:
            handle.write("spaced")
        stub = _PathStore(root)
        tool = _tool(stub)
        request = "notebooks/Ezri/jl/x.md"

        with _linked(root / "reports", root / "notebooks" / "Ezri" / "ok"):
            control = await _read(tool, "notebooks/Ezri/ok/x.md")
        assert control.error is None
        assert control.output == _whole(module, "reports/x.md", "PATH-STORE-BODY")
        assert stub.paths == ["reports/x.md"]

        with _linked(spaced, root / "notebooks" / "Ezri" / "jl"):
            base = root.resolve()
            canonical = (base / request).resolve().relative_to(base).as_posix()
            assert canonical == " reports/x.md", "premise: the link leads to the spaced directory"
            assert os.path.exists(_long_path(base / "reports" / "x.md"))
            assert os.path.exists(_long_path(base / " reports" / "x.md"))
            result = await _read(tool, request)
        assert result.error == module.NO_RECORD.format(path=request)
        assert result.output is None
        assert stub.paths == ["reports/x.md"]
    finally:
        shutil.rmtree(_long_path(spaced), ignore_errors=True)


class _FarPath:
    """Stands in for ``Path`` in the tool: every request resolves to a canonical path over the length bound."""

    def __init__(self, *_parts: object) -> None:
        pass

    def resolve(self) -> _FarPath:
        return self

    def __truediv__(self, _other: object) -> _FarTarget:
        return _FarTarget()


class _FarTarget:
    def resolve(self) -> _FarTarget:
        return self

    def relative_to(self, _base: object) -> Any:
        from pathlib import PurePosixPath

        return PurePosixPath("notebooks/Ezri/" + "a" * 250 + ".md")


async def test_a_canonical_path_over_the_bound_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    module = _read_record_module()
    assert len("notebooks/Ezri/" + "a" * 250 + ".md") > module.MAX_PATH_CHARS
    stub = _PathStore(tmp_path)
    tool = _tool(stub)
    request = "notebooks/Ezri/x.md"

    control = await _read(tool, request)
    assert control.error is None and stub.paths == [request]

    monkeypatch.setattr(module, "Path", _FarPath)
    result = await _read(tool, request)

    assert result.error == module.NO_RECORD.format(path=request)
    assert result.output is None
    assert stub.paths == [request]


class _FailingPath:
    """Stands in for ``Path`` in the tool: the OS cannot resolve anything."""

    def __init__(self, *_parts: object) -> None:
        pass

    def resolve(self) -> Any:
        raise self.error

    error: Exception = OSError("the volume went away")


async def test_a_store_with_no_repo_path_answers_with_a_fault_and_is_not_asked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    module = _read_record_module()
    request = "notebooks/Ezri/x.md"
    expected = module.READ_FAULT.format(path=request)

    rootless = _NoRootStore()
    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        result = await _read(_tool(rootless), request)
    assert result.error == expected
    assert result.output is None and result.metadata == {}
    assert rootless.calls == 0
    assert not is_caller_input_error("read_record", result.error)
    assert any(r.levelno == logging.WARNING and "BF-1015" in r.getMessage() for r in caplog.records)

    caplog.clear()
    raising = _RaisingRootStore()
    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        result = await _read(_tool(raising), request)
    assert result.error == expected
    assert result.output is None and result.metadata == {}
    assert raising.calls == 0
    assert not is_caller_input_error("read_record", result.error)
    assert any(r.levelno == logging.WARNING and "BF-1015" in r.getMessage() for r in caplog.records)

    for error in (OSError("the volume went away"), RuntimeError("a loop in the links")):
        caplog.clear()
        stub = _PathStore(tmp_path)
        failing = type("_Failing", (_FailingPath,), {"error": error})
        monkeypatch.setattr(module, "Path", failing)
        with caplog.at_level(logging.WARNING, logger=_LOGGER):
            failed = await _read(_tool(stub), request)
        assert failed.error == expected, error
        assert failed.output is None and stub.paths == [], error
        assert not is_caller_input_error("read_record", failed.error)
        assert any(r.levelno == logging.WARNING and "BF-1015" in r.getMessage() for r in caplog.records), error


def _short_name(path: Path) -> str:
    """The last part of ``path`` as the volume's 8.3 name spells it (its long name when the volume makes none).
    Raises OSError when the call fails, so a failed call is never read as "this volume makes no 8.3 names"."""
    import ctypes

    buffer = ctypes.create_unicode_buffer(1024)
    length = ctypes.windll.kernel32.GetShortPathNameW(str(path), buffer, 1024)  # type: ignore[attr-defined]
    if length == 0 or length > 1024:
        raise OSError(f"GetShortPathNameW failed for {path} (returned {length})")
    return Path(buffer.value).name


@pytest.mark.skipif(sys.platform != "win32", reason="8.3 short names are a Windows volume feature")
async def test_an_8_3_short_name_leads_to_the_same_answer(store: RecordsStore) -> None:
    module = _read_record_module()
    held = _held_archived_entry(store)
    archived_dir = store.repo_path / "_archived"
    if _short_name(archived_dir).lower() == "_archived":
        pytest.skip("this volume makes no 8.3 short names")
    long_name = "a-name-longer-than-eight-three"
    body = "SHORT-NAME-BODY: an allowed entry read by its 8.3 spelling."
    await store.write_notebook("Ezri", long_name, body, department="medical")
    allowed = f"notebooks/Ezri/{long_name}.md"
    await _owner_reads(store, allowed, "Ezri", "medical", body)

    def short_spelling(relative: str) -> str:
        current, parts = store.repo_path, []
        for part in relative.split("/"):
            current = current / part
            parts.append(_short_name(current))
        return "/".join(parts)

    counting = _CountingStore(store)
    tool = _tool(counting)
    short_held = short_spelling(held)
    assert short_held.lower() != held.lower(), "premise: the spelling differs from the plain one"
    owner = await store.read_entry(short_held, "Ezri", "medical")
    assert owner is not None and owner["content"] == "HELD-BODY", "premise: the store follows the short name"
    refused = await _read(tool, short_held)
    assert refused.error == module.NO_RECORD.format(path=short_held)
    assert counting.calls == []

    short_allowed = short_spelling(allowed)
    assert short_allowed.lower() != allowed.lower()
    result = await _read(tool, short_allowed)
    assert result.error is None
    assert result.output == _whole(module, allowed, body)
    assert counting.calls == [(allowed, "Ezri", "medical")]
