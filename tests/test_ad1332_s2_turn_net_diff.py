"""AD-1332 S2 (#1535): the per-turn net diff of the native build (contract ``prompts/ad-1332-s2-turn-net-diff.md``).

Every test builds its own directory under ``tmp_path``. The harness tests set ``tools._PROJECT_ROOT`` (the module
constant ``apply_patch`` and ``ApplyPatchTool.effect_targets`` make paths absolute against, as ``<checkout>/src``) with
``monkeypatch``; ``write_file`` and ``edit_file`` are given absolute paths.
"""

from __future__ import annotations

import ast
import asyncio
import copy
import gc
import hashlib
import inspect
import json
import logging
import os
import sys
import textwrap
import threading
import time
from pathlib import Path
from types import BuiltinFunctionType, FunctionType, MethodType, ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from probos import ws_event_stream as ws_event_stream_module
from probos.api_models import BuildRequest
from probos.cognitive.builder import BuilderAgent, BuildSpec
from probos.cognitive.code_reviewer import REVIEW_TURN_DIFF_MAX_CHARS, CodeReviewAgent
from probos.cognitive.swe_harness import tools as tools_module
from probos.cognitive.swe_harness import turn_diff as turn_diff_module
from probos.cognitive.swe_harness.agentic_loop import AgenticLoop
from probos.cognitive.swe_harness.native_builder import NativeBuilderHarness
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock
from probos.cognitive.swe_harness.tools import ApplyPatchTool, register_native_swe_tools
from probos.cognitive.swe_harness.turn_diff import (
    BUILD_PROBLEM,
    MASKED_PATH_NOTE,
    MASK_FAILED_TEXT,
    MASK_PROBLEM,
    MAX_SHOWN_PATH_CHARS,
    NOT_COVERED,
    OUTCOME_PROBLEM,
    POLICY_PROBLEM,
    RECORD_PROBLEM,
    RENAMED_NOTE,
    UNCOMMITTED_NOTE,
    UNRECORDED_NOTE,
    WITHHELD_NOTE,
    FileDiff,
    TurnDiffSlot,
    TurnDiffTracker,
    write_targets,
)
from probos.credential_store import CredentialStore
from probos.events import EventType
from probos.routers import build as build_router
from probos.runtime import ProbOSRuntime
from probos.security.file_access import ReadFloor
from probos.security.secret_masking import (
    MASKING_FAILED_TEXT,
    EnvSecretSource,
    MaskOutcome,
    SecretMasker,
    SecretRegistry,
)
from probos.tools.executor import ToolExecutor
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolResult
from probos.tools.registry import ToolRegistry
from probos.types import IntentMessage, LLMRequest, LLMResponse
from probos.ws_event_stream import (  # _finalize_frame: the stream's own final measure, as test_ad1359 uses it
    MAX_FRAME_BYTES,
    WireValueError,
    WSEventStreamHub,
    _finalize_frame,
    detach_json_value,
)
from tests.offered_tools import offer

TOKEN = "tok-S2v9Lq4Xw7Rb2Mn6"
_AGENT = "ad1332-s2-agent"
_REVIEW_JSON = '{"approved": true, "issues": [], "suggestions": [], "summary": "ok"}'
_PATCH = (
    "*** Begin Patch\n"
    "*** Update File: a.txt\n"
    "@@\n"
    " one\n"
    " TWO\n"
    "-three\n"
    "+THREE\n"
    "*** Update File: b.txt\n"
    "@@\n"
    " alpha\n"
    "-beta\n"
    "+BETA\n"
    " gamma\n"
    "*** Add File: c.txt\n"
    "+new\n"
    "*** Delete File: d.txt\n"
    "*** Update File: same.txt\n"
    "@@\n"
    "-keep\n"
    "+temp\n"
    "*** End Patch"
)
_PATCH_BACK = "*** Begin Patch\n*** Update File: same.txt\n@@\n-temp\n+keep\n*** End Patch"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _call(name: str, call_id: str, **arguments: Any) -> ToolCallRequest:
    return ToolCallRequest(name=name, arguments=arguments, id=call_id)


class _Model:
    """Answers request N with step N (a list of calls, or text) and keeps a copy of every request."""

    def __init__(self, *steps: list[ToolCallRequest] | str) -> None:
        self.steps = list(steps)
        self.requests: list[LLMRequest] = []

    async def complete(self, request: LLMRequest, **kwargs: Any) -> LLMResponse:
        self.requests.append(copy.deepcopy(request))
        assert self.steps, "the run asked for more steps than the script holds"
        step = self.steps.pop(0)
        if isinstance(step, str):
            return LLMResponse(content=step, tier="fast", tokens_used=1, content_blocks=[TextBlock(text=step)])
        blocks = [ToolUseBlock(tool_call=call) for call in step]
        return LLMResponse(content="", tier="fast", tokens_used=1, content_blocks=blocks)


class _ReviewModel:
    """Stands in for the reviewer's LLM: keeps each request and approves."""

    def __init__(self) -> None:
        self.requests: list[LLMRequest] = []

    async def complete(self, request: LLMRequest, **kwargs: Any) -> LLMResponse:
        self.requests.append(request)
        return LLMResponse(content=_REVIEW_JSON, tier="standard", tokens_used=1)


class _Attachments:
    """Stands in for the attachment store."""

    def __init__(self) -> None:
        self.blobs: list[bytes] = []

    async def write(self, content_hash: str, blob: bytes, mime: str, *, origin: str = "") -> Path:
        self.blobs.append(blob)
        return Path("attachments") / content_hash


def _checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    checkout = tmp_path / "checkout"
    (checkout / "src").mkdir(parents=True)
    monkeypatch.setattr(tools_module, "_PROJECT_ROOT", checkout / "src")
    return checkout


def _runtime(tmp_path: Path, checkout: Path) -> SimpleNamespace:
    permissions = ToolPermissionStore()
    registry = ToolRegistry()
    registry.set_permission_store(permissions)
    runtime = SimpleNamespace(
        data_dir=checkout / "data",
        config=SimpleNamespace(
            security_infra=SimpleNamespace(read_roots=[str(tmp_path)]),
            execution=SimpleNamespace(workspace_root=str(tmp_path / "workspaces")),
            agentic_dispatch=SimpleNamespace(enabled=True),
            agentic_loop=SimpleNamespace(structured_tool_messages=False, tool_trace_output_max_chars=2000),
        ),
        tool_registry=registry,
        tool_permission_store=permissions,
        attachment_store=_Attachments(),
        emit_event=None,
    )
    assert register_native_swe_tools(registry, runtime) == 13
    return runtime


async def _build(runtime: SimpleNamespace, model: _Model, checkout: Path, *, masker: Any = None) -> dict[str, Any]:
    executor = ToolExecutor(
        registry=runtime.tool_registry, **({"secret_masker": masker} if masker is not None else {}),
    )
    harness = NativeBuilderHarness(
        runtime=runtime, llm_client=model, tool_executor=executor, tool_registry=runtime.tool_registry,
    )
    return await harness.run_build(BuildSpec(title="t", description="d"), str(checkout), agent_id=_AGENT)


def _entry(
    path: str, status: str, before: bytes | None, after: bytes | None, diff: str, notes: tuple[str, ...] = (),
) -> dict[str, Any]:
    return {
        "path": path,
        "status": status,
        "before_sha256": None if before is None else _sha(before),
        "after_sha256": None if after is None else _sha(after),
        "diff": diff,
        "notes": list(notes),
        "truncated": False,
    }


def _wire_bytes(value: object) -> int:
    """The UTF-8 size of ``value`` as JSON, as the HXI's event stream measures a frame (``ws_event_stream.py:217-229``)."""
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def _real_masker(tmp_path: Path) -> SecretMasker:
    """A real SecretMasker whose credential store holds TOKEN under ``github`` (as T4 builds one)."""
    store_dir = tmp_path / "store"
    store_dir.mkdir()
    (store_dir / "secrets.json").write_text(json.dumps({"github": TOKEN}), encoding="utf-8")
    return SecretMasker(
        credential_store=CredentialStore(store_path=store_dir / "secrets.json"),
        registry=SecretRegistry(),
        env_source=EnvSecretSource({}),
    )


def _failing_masker(tmp_path: Path) -> SecretMasker:
    """A real SecretMasker whose credential-store file is not JSON (review round 4's probe), so every pass it makes
    fails: ``mask_text`` returns a failed ``MaskOutcome`` (``MASKING_FAILED_TEXT``) and does not raise."""
    store_dir = tmp_path / "broken-store"
    store_dir.mkdir()
    (store_dir / "secrets.json").write_text("{", encoding="utf-8")
    return SecretMasker(
        credential_store=CredentialStore(store_path=store_dir / "secrets.json"),
        registry=SecretRegistry(),
        env_source=EnvSecretSource({}),
    )


class _FakeMasker:
    """Round 4 (R4-1): a masker of the turn diff's seam, shaped as ``SecretMasker.mask_text`` is (it returns a
    ``MaskOutcome``): each ``old`` becomes ``new``. With ``raises`` it raises that exception, and with ``fail`` it
    reports a failed pass as the real masker does (``MASKING_FAILED_TEXT``, ``failed`` true), for every string, or with
    ``only`` for a string that starts with ``only``. It replaces the str-to-str callables v3 passed as ``mask=``."""

    def __init__(
        self, old: str = "", new: str = "", *, fail: bool = False, raises: BaseException | None = None, only: str = "",
    ) -> None:
        self._old, self._new, self._fail, self._raises, self._only = old, new, fail, raises, only

    def mask_text(self, text: str) -> MaskOutcome:
        if text.startswith(self._only):
            if self._raises is not None:
                raise self._raises
            if self._fail:
                return MaskOutcome(MASKING_FAILED_TEXT, frozenset(), True)
        if self._old and self._old in text:
            return MaskOutcome(text.replace(self._old, self._new), frozenset({"k"}), False)
        return MaskOutcome(text, frozenset(), False)


def _held_bytes(root: object) -> list[bytes]:
    """Every bytes object reachable from ``root`` through instances and containers; classes, modules and functions
    are not followed, so the walk stays inside the object."""
    found: list[bytes] = []
    seen: set[int] = set()
    stack: list[object] = [root]
    while stack:
        item = stack.pop()
        if id(item) in seen or isinstance(item, (type, ModuleType, FunctionType, MethodType, BuiltinFunctionType)):
            continue
        seen.add(id(item))
        if isinstance(item, bytes):
            found.append(item)
            continue
        stack.extend(gc.get_referents(item))
    return found


def _tracker(root: Path | None, *, permits: Any = None, masker: Any = None) -> TurnDiffTracker:
    return TurnDiffTracker(
        targets_of=lambda tool_id, params: (Path(params["path"]),),
        read_policy=lambda: permits or (lambda path: True),
        display_root=root,
        masker=masker,
    )


def _write_turn(tracker: TurnDiffTracker, path: Path, after: bytes, *, ok: bool = True) -> None:
    keys = tracker.note_call("write_file", {"path": str(path)})
    path.write_bytes(after)
    tracker.note_outcome(keys, ToolResult(output="ok") if ok else ToolResult(error="write_file failed: disk full"))


def _registered_masker(tmp_path: Path, *values: tuple[str, str]) -> tuple[SecretMasker, SecretRegistry]:
    """v5: a real SecretMasker whose credential store is empty and whose real SecretRegistry holds each ``(name,
    value)``, as review round 5's probes build one; the registry comes back so a test can register a value it builds
    later. A handle that is dropped releases nothing, so each value stays registered for the test."""
    store_dir = tmp_path / "registry-store"
    store_dir.mkdir()
    (store_dir / "secrets.json").write_text("{}", encoding="utf-8")
    registry = SecretRegistry()
    for name, value in values:
        registry.register(name, value)
    masker = SecretMasker(
        credential_store=CredentialStore(store_path=store_dir / "secrets.json"),
        registry=registry,
        env_source=EnvSecretSource({}),
    )
    return masker, registry


def _streamed(net: dict[str, Any], masker: Any) -> str:
    """v5: the hand-back ``net`` through the real router's fit (``_with_turn_diff`` with ``masker`` as the runtime's
    masker), the stream's ingress and its final frame at the largest timestamp and sequence: the frame's payload."""
    payload: dict[str, Any] = {"build_id": "b1", "title": "t", "file_changes": [], "message": "Generated"}
    routed = build_router._with_turn_diff({"turn_diff": net}, _local_runtime(masker), payload)
    assert "turn_diff" in routed  # premise: the event carries the key
    WSEventStreamHub(SimpleNamespace())._prepare_ingress(
        {"type": "build_generated", "timestamp": sys.float_info.max, "data": routed},
    )
    frame = _finalize_frame(
        event_type="build_generated", data=routed, timestamp=sys.float_info.max, generation="0" * 32,
        sequence=2**63 - 1,
    )
    return frame.payload


def _string_leaves(value: Any) -> list[str]:
    """v6: every string value inside a JSON value (the value itself, dict values, list items), in no set order."""
    found: list[str] = []
    stack: list[Any] = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            found.append(item)
        elif isinstance(item, dict):
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)
    return found


class _SelectiveMasker(SecretMasker):
    """v6 (R6-2): a real SecretMasker, its credential store and registry empty, that reports a failed pass as the real
    one does (``MASKING_FAILED_TEXT``, ``failed`` true) for one string only, a string equal to ``target`` (equality,
    never containment), and masks every other string as the real masker does. Its failure text passes a second pass
    cleanly, and a joined text that holds ``target`` masks cleanly, so the turn diff learns of the failure only from
    the flag its seam hands on. ``hits`` counts the passes over ``target``."""

    def __init__(self, tmp_path: Path, target: str) -> None:
        store_dir = tmp_path / "selective-store"
        store_dir.mkdir()
        (store_dir / "secrets.json").write_text("{}", encoding="utf-8")
        super().__init__(
            credential_store=CredentialStore(store_path=store_dir / "secrets.json"),
            registry=SecretRegistry(),
            env_source=EnvSecretSource({}),
        )
        self.target = target
        self.hits = 0

    def mask_text(self, text: str) -> MaskOutcome:
        if text == self.target:
            self.hits += 1
            return MaskOutcome(MASKING_FAILED_TEXT, frozenset(), True)
        return super().mask_text(text)


# --- T1 to T4: the native build, end to end -----------------------------------------------------------------------


async def test_the_net_diff_equals_the_workspace_change_and_reaches_the_review(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T1, acceptance 5: edit_file, two apply_patch calls and write_file through the real loop, executor and tools."""
    checkout = _checkout(tmp_path, monkeypatch)
    ls = os.linesep  # edit_file and write_file write the platform's line ending (S1 premise P5)
    a_before = f"one{ls}two{ls}three{ls}".encode()
    b_before = b"alpha\r\nbeta\r\ngamma\r\n"
    d_before = b"old\n"
    (checkout / "a.txt").write_bytes(a_before)
    (checkout / "b.txt").write_bytes(b_before)
    (checkout / "d.txt").write_bytes(d_before)
    (checkout / "same.txt").write_bytes(b"keep\n")
    runtime = _runtime(tmp_path, checkout)
    model = _Model(
        [_call("edit_file", "c1", path=str(checkout / "a.txt"), old_text="two", new_text="TWO")],
        [_call("apply_patch", "c2", patch=_PATCH)],
        [_call("apply_patch", "c3", patch=_PATCH_BACK)],
        [_call("write_file", "c4", path=str(checkout / "e.txt"), content="e1\n")],
        "done",
    )
    result = await _build(runtime, model, checkout)

    assert result["metadata"]["tools_used"] == ["edit_file", "apply_patch", "apply_patch", "write_file"]
    a_after = (checkout / "a.txt").read_bytes()
    assert a_after == f"one{ls}TWO{ls}THREE{ls}".encode()
    b_after = (checkout / "b.txt").read_bytes()
    assert b_after == b"alpha\r\nBETA\r\ngamma\r\n"
    assert (checkout / "c.txt").read_bytes() == b"new\n"
    assert not (checkout / "d.txt").exists()
    assert (checkout / "same.txt").read_bytes() == b"keep\n"
    e_after = (checkout / "e.txt").read_bytes()
    assert e_after == f"e1{ls}".encode()

    net = result["turn_diff"]
    assert net["files"] == [
        _entry("a.txt", "modified", a_before, a_after,
               "--- a/a.txt\n+++ b/a.txt\n@@ -1,3 +1,3 @@\n one\n-two\n-three\n+TWO\n+THREE"),
        _entry("b.txt", "modified", b_before, b_after,
               "--- a/b.txt\n+++ b/b.txt\n@@ -1,3 +1,3 @@\n alpha\n-beta\n+BETA\n gamma"),
        _entry("c.txt", "added", None, b"new\n", "--- /dev/null\n+++ b/c.txt\n@@ -0,0 +1 @@\n+new"),
        _entry("d.txt", "deleted", d_before, None, "--- a/d.txt\n+++ /dev/null\n@@ -1 +0,0 @@\n-old"),
        _entry("e.txt", "added", None, e_after, "--- /dev/null\n+++ b/e.txt\n@@ -0,0 +1 @@\n+e1",
               ("the added file has crlf line endings",) if ls == "\r\n" else ()),
    ]
    assert net["complete"] is True and net["truncated"] is False and net["not_covered"] == NOT_COVERED
    # Round 3 (R3-6, rule 4): the coverage sentence is the last line of every rendering; v2 pinned it in the first.
    assert net["text"].startswith("Net change on disk this turn: 5 file(s).\n== a.txt (modified)")
    assert net["text"].endswith(f"\n{NOT_COVERED}")
    assert all(entry["diff"] in net["text"] for entry in net["files"])

    review_model = _ReviewModel()
    review = await CodeReviewAgent(agent_id="code_reviewer", name="CodeReviewAgent").review(
        result["file_changes"], "t", review_model, turn_diff_text=net["text"],
    )
    assert review.approved is True
    assert f"## Net change on disk this turn\n{net['text']}\n\n" in review_model.requests[0].prompt


async def test_a_turn_without_a_write_call_returns_the_keys_it_always_did(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T2."""
    checkout = _checkout(tmp_path, monkeypatch)
    (checkout / "a.txt").write_bytes(b"x\n")
    runtime = _runtime(tmp_path, checkout)
    result = await _build(runtime, _Model([_call("read_file", "r1", path=str(checkout / "a.txt"))], "done"), checkout)
    assert result["metadata"]["tools_used"] == ["read_file"]
    assert set(result) == {"file_changes", "llm_output", "builder_source", "metadata"}


async def test_a_file_under_the_data_directory_is_withheld_though_edit_file_changed_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T3, data exposure: edit_file applies no read policy, so the diff must show nothing of what it changed under the
    runtime data directory, not even a hash."""
    checkout = _checkout(tmp_path, monkeypatch)
    ls = os.linesep
    private = checkout / "data" / "notes.txt"
    private.parent.mkdir()
    private.write_bytes(f"SECRET-NOTE{ls}".encode())
    runtime = _runtime(tmp_path, checkout)
    assert ReadFloor(runtime).permits(str(private)) is False  # premise: read_file refuses it
    model = _Model([_call("edit_file", "c1", path=str(private), old_text="SECRET", new_text="PUBLIC")], "done")
    result = await _build(runtime, model, checkout)
    assert private.read_bytes() == f"PUBLIC-NOTE{ls}".encode()  # premise: edit_file changed it
    net = result["turn_diff"]
    assert net["files"] == [{
        "path": "data/notes.txt", "status": "withheld", "before_sha256": None, "after_sha256": None,
        "diff": "", "notes": [WITHHELD_NOTE], "truncated": False,
    }]
    dumped = json.dumps(net)
    assert "SECRET" not in dumped and "PUBLIC" not in dumped


async def test_the_net_diff_is_masked_with_the_runs_secret_masker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T4."""
    checkout = _checkout(tmp_path, monkeypatch)
    ls = os.linesep
    (checkout / "conf.txt").write_bytes(f"token={TOKEN}{ls}mode=a{ls}".encode())
    store_dir = tmp_path / "store"
    store_dir.mkdir()
    (store_dir / "secrets.json").write_text(json.dumps({"github": TOKEN}), encoding="utf-8")
    masker = SecretMasker(
        credential_store=CredentialStore(store_path=store_dir / "secrets.json"),
        registry=SecretRegistry(),
        env_source=EnvSecretSource({}),
    )
    runtime = _runtime(tmp_path, checkout)
    model = _Model([_call("edit_file", "c1", path=str(checkout / "conf.txt"), old_text="mode=a", new_text="mode=b")], "done")
    result = await _build(runtime, model, checkout, masker=masker)
    net = result["turn_diff"]
    assert net["files"][0]["diff"] == (
        "--- a/conf.txt\n+++ b/conf.txt\n@@ -1,2 +1,2 @@\n token=<secret:github>\n-mode=a\n+mode=b"
    )
    assert TOKEN not in json.dumps(net)


# --- T5, T6: the loop -------------------------------------------------------------------------------------------------


async def test_the_loop_records_a_write_call_before_it_runs_and_its_result_after() -> None:
    """T5: the hook runs after the BF-965 offer check, so an unoffered call reaches neither the tracker nor the tool;
    a call of a tool the tracker does not track never reaches ``note_call`` (round 2, R2-5: no worker job for it)."""
    order: list[str] = []

    class _Recording(TurnDiffTracker):
        def note_call(self, tool_id: str, params: Any) -> tuple[str, ...] | None:
            order.append(f"note_call {tool_id}")
            return ("key",) if tool_id == "write_file" else None

        def note_outcome(self, keys: tuple[str, ...], result: Any) -> None:
            order.append(f"note_outcome {keys} {result.output}")

    class _Executor:
        async def invoke(self, *, tool_id: str, **kwargs: Any) -> ToolResult:
            order.append(f"invoke {tool_id}")
            return ToolResult(output=f"ran {tool_id}")

    model = _Model(
        [_call("write_file", "w1", path="a.txt", content="x")],
        [_call("read_file", "r1", path="a.txt")],
        [_call("edit_file", "e1", path="a.txt", old_text="x", new_text="y")],
        "done",
    )
    loop = AgenticLoop(llm_client=model, tool_executor=_Executor())
    loop.turn_diff = _Recording(targets_of=lambda tool_id, params: (), read_policy=lambda: (lambda path: True))
    await loop.run(system_prompt="", user_message="", tools=offer("write_file", "read_file"), context={"agent_id": "a"})
    assert order == [
        "note_call write_file", "invoke write_file", "note_outcome ('key',) ran write_file",
        "invoke read_file",
    ]


def test_the_slot_defaults_to_none_and_refuses_anything_but_a_tracker() -> None:
    """T6."""
    assert isinstance(AgenticLoop.turn_diff, TurnDiffSlot)
    loop = AgenticLoop(llm_client=MagicMock(), tool_executor=MagicMock())
    assert loop.turn_diff is None
    with pytest.raises(TypeError):
        loop.turn_diff = object()


# --- T7, T8: the hand-back --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("with_diff", [True, False], ids=["with-a-net-diff", "without"])
async def test_the_builder_hands_back_the_native_builds_net_diff(with_diff: bool) -> None:
    """T7: perceive, decide and act carry the harness's turn_diff as it is."""
    net = {"files": [], "text": "T"}
    harness_result = {"file_changes": [], "llm_output": "done", "metadata": {}, **({"turn_diff": net} if with_diff else {})}

    class _Harness:
        async def run_build(self, spec: Any, work_dir: str, **kwargs: Any) -> dict[str, Any]:
            return harness_result

    runtime = MagicMock(spec=ProbOSRuntime)
    runtime.config = SimpleNamespace(native_swe_harness=SimpleNamespace(enabled=True, eligibility_modify_only=False))
    runtime.native_builder_harness = _Harness()
    agent = BuilderAgent(agent_id="builder-0", llm_client=MagicMock(), runtime=runtime)
    obs = await agent.perceive(
        IntentMessage(intent="build_code", params={"title": "t", "description": "d", "force_native": True}),
    )
    decision = await agent.decide(obs)
    outcome = await agent.act(decision)
    assert decision["action"] == "transporter_complete"  # premise: the native branch answered
    if with_diff:
        assert decision["turn_diff"] is net and outcome["result"]["turn_diff"] is net
    else:
        assert "turn_diff" not in decision and "turn_diff" not in outcome["result"]


@pytest.mark.parametrize("with_diff", [True, False], ids=["with-a-net-diff", "without"])
async def test_the_build_generated_event_carries_the_net_diff(with_diff: bool) -> None:
    """T8."""
    net = {"files": [], "text": "T"}
    events: list[tuple[Any, dict[str, Any]]] = []

    async def broadcast(intent: Any) -> list[Any]:
        result = {
            "file_changes": [], "change_count": 0, "llm_output": "done", "builder_source": "native_harness",
            **({"turn_diff": net} if with_diff else {}),
        }
        return [SimpleNamespace(success=True, result=result, error=None)]

    rt = SimpleNamespace(
        emit_event=lambda event, payload: events.append((event, payload)),
        intent_bus=SimpleNamespace(broadcast=broadcast, forwards_to_peers=False),
    )
    await build_router._run_build(BuildRequest(title="t", description="d"), "build-1", rt)
    [payload] = [payload for event, payload in events if event == EventType.BUILD_GENERATED]
    if with_diff:
        assert payload["turn_diff"] is net
    else:
        assert "turn_diff" not in payload


# --- T9, T10: the review prompt ---------------------------------------------------------------------------------------


async def test_the_review_prompt_carries_the_net_diff_and_is_unchanged_without_one() -> None:
    """T9."""
    changes = [{"path": "a.py", "mode": "create", "content": "x = 1\n"}]
    plain, empty, carried = _ReviewModel(), _ReviewModel(), _ReviewModel()
    reviewer = CodeReviewAgent(agent_id="code_reviewer", name="CodeReviewAgent")
    await reviewer.review(changes, "t", plain)
    await reviewer.review(changes, "t", empty, turn_diff_text="")
    await reviewer.review(changes, "t", carried, turn_diff_text="NET-DIFF-TEXT")
    section = "## Net change on disk this turn\nNET-DIFF-TEXT\n\n"
    assert empty.requests[0].prompt == plain.requests[0].prompt
    assert "## Net change on disk this turn" not in plain.requests[0].prompt
    assert section in carried.requests[0].prompt
    assert carried.requests[0].prompt.replace(section, "") == plain.requests[0].prompt


async def test_the_review_prompt_bounds_the_net_diff() -> None:
    """T10."""
    model = _ReviewModel()
    text = "a" * (REVIEW_TURN_DIFF_MAX_CHARS + 5)
    await CodeReviewAgent(agent_id="code_reviewer", name="CodeReviewAgent").review([], "t", model, turn_diff_text=text)
    prompt = model.requests[0].prompt
    assert "a" * REVIEW_TURN_DIFF_MAX_CHARS + f"\n[cut at {REVIEW_TURN_DIFF_MAX_CHARS:,} characters]" in prompt
    assert "a" * (REVIEW_TURN_DIFF_MAX_CHARS + 1) not in prompt


# --- T11: apply_patch names its files ---------------------------------------------------------------------------------


def test_apply_patch_names_every_file_its_patch_names(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T11."""
    checkout = _checkout(tmp_path, monkeypatch)
    tool = ApplyPatchTool(SimpleNamespace())
    patch = "*** Begin Patch\n*** Update File: a.txt\n*** Move to: sub/b.txt\n@@\n-x\n+y\n*** Delete File: d.txt\n*** End Patch"
    expected = tuple(Path(os.path.abspath(checkout / name)) for name in ("a.txt", "sub/b.txt", "d.txt"))
    assert tool.effect_targets({"patch": patch}) == expected
    assert tool.effect_targets({"patch": 5}) == ()
    assert tool.effect_targets({"patch": "*** Add File: a\x00b\n"}) == ()


# --- T12 to T24: the tracker on its own ---------------------------------------------------------------------------------


def test_a_file_changed_and_changed_back_has_no_entry(tmp_path: Path) -> None:
    """T12."""
    target = tmp_path / "f.txt"
    target.write_bytes(b"same\n")
    tracker = _tracker(tmp_path)
    _write_turn(tracker, target, b"other\n")
    _write_turn(tracker, target, b"same\n")
    assert tracker.touched is True
    assert tracker.finish().files == ()


def test_a_change_no_successful_call_names_shows_hashes_only(tmp_path: Path) -> None:
    """T13."""
    target = tmp_path / "f.txt"
    target.write_bytes(b"before\n")
    tracker = _tracker(tmp_path)
    _write_turn(tracker, target, b"PARTIAL-WRITE\n", ok=False)
    diff = tracker.finish()
    assert diff.files == (
        FileDiff("f.txt", "modified", _sha(b"before\n"), _sha(b"PARTIAL-WRITE\n"), "", (UNCOMMITTED_NOTE,), False),
    )
    assert "PARTIAL-WRITE" not in json.dumps(diff.to_dict())


def test_a_call_of_another_tool_is_not_recorded(tmp_path: Path) -> None:
    """T14."""
    tracker = _tracker(tmp_path)
    assert tracker.note_call("read_file", {"path": str(tmp_path / "f.txt")}) is None
    assert tracker.touched is False and tracker.finish().files == ()


def test_a_call_whose_files_cannot_be_named_makes_the_diff_incomplete(tmp_path: Path) -> None:
    """T15."""
    def broken(tool_id: str, params: Any) -> tuple[Path, ...]:
        raise RuntimeError("no registry")

    tracker = TurnDiffTracker(targets_of=broken, read_policy=lambda: (lambda path: True), display_root=tmp_path)
    assert tracker.note_call("apply_patch", {"patch": "x"}) is None
    assert tracker.touched is True
    diff = tracker.finish()
    assert diff.complete is False
    assert diff.problems == ("the files of one apply_patch call could not be recorded; its changes may be missing",)


@pytest.mark.parametrize("case", ["refused-at-first-touch", "roots-change-before-the-end", "policy-cannot-be-composed"])
def test_a_path_the_read_policy_refuses_is_withheld(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str) -> None:
    """T16: withheld at every point. The policy is composed again at the end, so a real ReadFloor whose read_roots
    change during the turn refuses the last read; where it refuses at the first touch, or cannot be composed, nothing
    is read. A refusal is not a problem; a policy that cannot be composed is."""
    checkout = _checkout(tmp_path, monkeypatch)
    runtime = _runtime(tmp_path, checkout)
    target = checkout / "f.txt"
    target.write_bytes(b"SECRET-BEFORE\n")
    reads: list[str] = []
    real = turn_diff_module._read_side

    def spy(path: str) -> Any:
        reads.append(path)
        return real(path)

    monkeypatch.setattr(turn_diff_module, "_read_side", spy)
    if case == "policy-cannot-be-composed":
        def policy() -> Any:
            raise RuntimeError("no runtime")
    elif case == "refused-at-first-touch":
        def policy() -> Any:
            return lambda path: False
    else:
        def policy() -> Any:
            return ReadFloor(runtime).permits

        assert ReadFloor(runtime).permits(str(target)) is True  # premise: the policy admits it at the first touch

    tracker = TurnDiffTracker(
        targets_of=lambda tool_id, params: (Path(params["path"]),), read_policy=policy, display_root=checkout,
    )
    _write_turn(tracker, target, b"SECRET-AFTER\n")
    if case == "roots-change-before-the-end":
        runtime.config.security_infra.read_roots = [str(tmp_path / "elsewhere")]
        assert ReadFloor(runtime).permits(str(target)) is False  # premise: a policy composed now refuses it
    diff = tracker.finish()
    assert diff.files == (FileDiff("f.txt", "withheld", None, None, "", (WITHHELD_NOTE,), False),)
    assert "SECRET" not in json.dumps(diff.to_dict())
    assert reads == ([os.path.realpath(target)] if case == "roots-change-before-the-end" else [])
    assert diff.problems == ((POLICY_PROBLEM,) if case == "policy-cannot-be-composed" else ())


@pytest.mark.parametrize(("before", "after", "notes"), [
    pytest.param(b"a\r\nb\r\n", b"a\nb\n", ("line endings: crlf -> lf",), id="crlf-to-lf"),
    pytest.param(b"a\n", b"\xef\xbb\xbfa\n", ("a BOM was added",), id="bom-added"),
    pytest.param(b"a\nb\n", b"a\nb", ("the last line break was removed",), id="last-line-break-removed"),
    pytest.param(b"a\r\nb\nc\r\n", b"a\nb\r\nc\r\n", ("the bytes differ only in line endings",), id="mixed-lines"),
])
def test_endings_bom_and_last_line_break_are_notes_not_a_whole_file_change(
    tmp_path: Path, before: bytes, after: bytes, notes: tuple[str, ...],
) -> None:
    """T17."""
    target = tmp_path / "f.txt"
    target.write_bytes(before)
    tracker = _tracker(tmp_path)
    _write_turn(tracker, target, after)
    assert tracker.finish().files == (FileDiff("f.txt", "modified", _sha(before), _sha(after), "", notes, False),)


def test_a_file_that_is_not_utf8_shows_its_hashes_only(tmp_path: Path) -> None:
    """T18."""
    target = tmp_path / "f.txt"
    target.write_bytes(b"ok\n")
    tracker = _tracker(tmp_path)
    _write_turn(tracker, target, b"\xff\xfe\n")
    assert tracker.finish().files == (FileDiff(
        "f.txt", "modified", _sha(b"ok\n"), _sha(b"\xff\xfe\n"), "", ("not UTF-8 text, so only its hashes are shown",),
        False,
    ),)


def test_a_large_file_shows_its_hashes_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T19."""
    monkeypatch.setattr(turn_diff_module, "MAX_TEXT_BYTES", 4)
    target = tmp_path / "f.txt"
    target.write_bytes(b"0123456789\n")
    tracker = _tracker(tmp_path)
    _write_turn(tracker, target, b"0123456789X\n")
    assert tracker.finish().files == (FileDiff(
        "f.txt", "modified", _sha(b"0123456789\n"), _sha(b"0123456789X\n"), "",
        ("larger than 4 bytes, so only its hashes are shown",), False,
    ),)


def test_a_long_diff_is_cut_at_a_line_boundary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T20."""
    monkeypatch.setattr(turn_diff_module, "MAX_FILE_DIFF_CHARS", 40)
    target = tmp_path / "x.txt"
    target.write_bytes(b"1\n")
    tracker = _tracker(tmp_path)
    _write_turn(tracker, target, b"2\n")
    diff = tracker.finish()
    assert diff.files == (FileDiff(
        "x.txt", "modified", _sha(b"1\n"), _sha(b"2\n"), "--- a/x.txt\n+++ b/x.txt\n@@ -1 +1 @@\n-1",
        ("diff cut at 40 characters",), True,
    ),)
    assert diff.truncated is True


def test_past_the_turn_bound_a_file_shows_its_hashes_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T21: each diff is 41 characters; the second passes the bound of 60."""
    monkeypatch.setattr(turn_diff_module, "MAX_TOTAL_DIFF_CHARS", 60)
    tracker = _tracker(tmp_path)
    for name in ("a.txt", "b.txt"):
        (tmp_path / name).write_bytes(b"1\n")
        _write_turn(tracker, tmp_path / name, b"2\n")
    assert tracker.finish().files == (
        FileDiff("a.txt", "modified", _sha(b"1\n"), _sha(b"2\n"), "--- a/a.txt\n+++ b/a.txt\n@@ -1 +1 @@\n-1\n+2"),
        FileDiff(
            "b.txt", "modified", _sha(b"1\n"), _sha(b"2\n"), "",
            ("diff left out: the turn's 60-character bound was reached",), True,
        ),
    )


def test_past_the_path_bound_a_file_is_not_tracked_and_the_diff_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T22."""
    monkeypatch.setattr(turn_diff_module, "MAX_TRACKED_PATHS", 1)
    tracker = _tracker(tmp_path)
    for name in ("a.txt", "b.txt"):
        (tmp_path / name).write_bytes(b"1\n")
        _write_turn(tracker, tmp_path / name, b"2\n")
    diff = tracker.finish()
    assert [entry.path for entry in diff.files] == ["a.txt"]
    assert diff.problems == ("more than 1 files were written this turn; the later ones are not tracked",)
    assert diff.complete is False


def test_entries_are_sorted_by_path_and_a_path_outside_the_work_directory_is_shown_whole(tmp_path: Path) -> None:
    """T23."""
    root = tmp_path / "work"
    root.mkdir()
    outside = tmp_path / "outside.txt"
    paths = [root / "z.txt", root / "a.txt", outside]
    for path in paths:
        path.write_bytes(b"1\n")
    tracker = _tracker(root)
    for path in paths:
        _write_turn(tracker, path, b"2\n")
    shown = [entry.path for entry in tracker.finish().files]
    assert shown == sorted(shown)
    assert set(shown) == {"a.txt", "z.txt", Path(os.path.realpath(outside)).as_posix()}


def test_the_mask_applies_to_the_diff_text(tmp_path: Path) -> None:
    """T24. Round 4 (R4-1): the masker is a double of the seam's protocol; v3 passed a str-to-str callable."""
    target = tmp_path / "f.txt"
    target.write_bytes(b"key=SECRET\nmode=a\n")
    tracker = _tracker(tmp_path, masker=_FakeMasker("SECRET", "<secret:k>"))
    _write_turn(tracker, target, b"key=SECRET\nmode=b\n")
    [entry] = tracker.finish().files
    assert entry.diff == "--- a/f.txt\n+++ b/f.txt\n@@ -1,2 +1,2 @@\n key=<secret:k>\n-mode=a\n+mode=b"


# --- T25 to T36: review round 1 -------------------------------------------------------------------------------------


def test_the_hand_back_fits_the_event_stream_with_long_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T25 (finding 1): 64 added files with 608-character relative paths, review round 1's probe shape. The reads are
    faked, so no file is created; the paths only pass through os.path.realpath."""
    folder = tmp_path
    for index in range(6):
        folder = folder / (str(index) + "x" * 98)
    targets = [folder / f"f{index:03d}.txt" for index in range(64)]
    end = {"reached": False}
    new = turn_diff_module._Side("present", _sha(b"new\n"), b"new\n")
    monkeypatch.setattr(
        turn_diff_module, "_read_side", lambda path: new if end["reached"] else turn_diff_module._ABSENT,
    )
    tracker = _tracker(tmp_path)
    for target in targets:
        keys = tracker.note_call("write_file", {"path": str(target)})
        tracker.note_outcome(keys, ToolResult(output="ok"))
    relative = Path(os.path.realpath(targets[0])).relative_to(os.path.realpath(tmp_path)).as_posix()
    assert len(relative) == 608  # premise: the probe's path length
    end["reached"] = True
    diff = tracker.finish()
    net = diff.to_dict()
    assert diff.problems == () and len(net["files"]) == 64  # premise: every file was tracked
    detach_json_value(net)  # raises WireValueError on any string over the event stream's bounds
    assert _wire_bytes(net) <= turn_diff_module.MAX_HANDBACK_BYTES < MAX_FRAME_BYTES
    assert all(len(entry["path"]) == MAX_SHOWN_PATH_CHARS for entry in net["files"])
    assert all(entry["notes"] == ["path shortened from 608 characters"] for entry in net["files"])
    # Round 3 (R3-5, R3-6): a shortened path flags its entry, and the cut text ends with the coverage sentence, its room
    # reserved within the bound. v2 pinned unflagged entries and the marker as the last line: the two defects.
    assert all(entry["truncated"] is True for entry in net["files"])
    assert net["truncated"] is True and len(net["text"]) <= turn_diff_module.MAX_RENDER_CHARS
    assert net["text"].endswith(f"\n[text cut at {turn_diff_module.MAX_RENDER_CHARS:,} characters]\n{NOT_COVERED}")


def _three_changed_files(root: Path, *, masker: Any = None) -> TurnDiffTracker:
    root.mkdir()
    tracker = _tracker(root, masker=masker)
    for name in ("a.txt", "b.txt", "c.txt"):
        path = root / name
        path.write_bytes(b"".join(b"old-%d\n" % n for n in range(10)))
        _write_turn(tracker, path, b"".join(b"new-%d\n" % n for n in range(10)))
    return tracker


@pytest.mark.parametrize("case", ["text-first", "one-diff-over", "nothing-fits"])
def test_the_hand_back_fits_its_byte_bound(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str) -> None:
    """T26 (finding 1; round 2, R2-1): the rendered text goes first, then the last file's diff; with no diff left,
    files are left out as a problem."""
    full = _three_changed_files(tmp_path / "full").finish().to_dict()

    def text_left_out(bound: int) -> dict[str, Any]:
        # Round 3 (R3-6, rule 4): the left-out text ends with the coverage sentence; v2 pinned the marker alone, which
        # was the defect.
        return {
            **full, "truncated": True,
            "text": f"[text left out: the hand-back's {bound:,}-byte bound was reached]\n{NOT_COVERED}",
        }

    if case == "text-first":
        bound = _wire_bytes(full) - 1
    elif case == "one-diff-over":
        bound = _wire_bytes(text_left_out(9_999)) - 1
        assert 1_000 <= bound <= 9_999  # premise: the bound writes as many characters as 9,999 does
    else:
        bound = 1
    monkeypatch.setattr(turn_diff_module, "MAX_HANDBACK_BYTES", bound)
    diff = _three_changed_files(tmp_path / "bounded").finish()
    net = diff.to_dict()
    if case == "text-first":
        assert net == text_left_out(bound)
    elif case == "one-diff-over":
        assert [entry["diff"] != "" for entry in net["files"]] == [True, True, False]
        assert net["files"][2]["notes"] == [f"diff left out: the hand-back's {bound:,}-byte bound was reached"]
        assert net["files"][2]["truncated"] is True and net["complete"] is True
        assert _wire_bytes(net) <= bound
    else:
        assert net["files"] == [] and net["complete"] is False
        assert net["problems"] == [f"3 changed file(s) left out: the hand-back's {bound:,}-byte bound was reached"]
        assert net["text"] == f"[text left out: the hand-back's {bound:,}-byte bound was reached]\n{NOT_COVERED}"


def test_every_string_handed_out_is_masked(tmp_path: Path) -> None:
    """T27 (finding 2): the real SecretMasker masks the path as well as the diff, in the dict and in the text."""
    masker = _real_masker(tmp_path)
    folder = tmp_path / f"cfg-{TOKEN}"
    folder.mkdir()
    target = folder / "a.txt"
    target.write_bytes(b"mode=a\n")
    tracker = _tracker(tmp_path, masker=masker)  # round 4 (R4-1): the real masker as it is, no adapter
    _write_turn(tracker, target, b"mode=b\n")
    diff = tracker.finish()
    [entry] = diff.files
    assert entry.path == "cfg-<secret:github>/a.txt"
    assert entry.diff == (
        "--- a/cfg-<secret:github>/a.txt\n+++ b/cfg-<secret:github>/a.txt\n@@ -1 +1 @@\n-mode=a\n+mode=b"
    )
    assert TOKEN not in json.dumps(diff.to_dict()) and TOKEN not in diff.render()
    # v5 (R5-3, rule 2): the mask changed the shown path, so the entry is flagged and says why
    assert entry.truncated is True and entry.notes == (MASKED_PATH_NOTE,)


def test_a_path_of_another_type_is_named_as_the_tools_name_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T28 (finding 3): write_file and edit_file take str(path) (tools.py:1168, :1265), so the tracker does too."""
    registry = _runtime(tmp_path, _checkout(tmp_path, monkeypatch)).tool_registry
    for tool_id in ("write_file", "edit_file"):
        tool = registry.get_tool(tool_id)
        assert write_targets(registry, tool_id, {"path": 1332}) == (tool.resolve_effect_target("1332"),)
        assert write_targets(registry, tool_id, {"path": 0}) == ()


@pytest.mark.parametrize("order", ["success-then-failure", "failure-then-success"])
def test_a_file_a_failed_call_named_shows_hashes_only(tmp_path: Path, order: str) -> None:
    """T29 (finding 4): the bytes a failed call left stay, whatever succeeded around it."""
    target = tmp_path / "f.txt"
    target.write_bytes(b"before\n")
    tracker = _tracker(tmp_path)
    if order == "success-then-failure":
        _write_turn(tracker, target, b"good\n")
        _write_turn(tracker, target, b"good\nPARTIAL-WRITE\n", ok=False)
    else:
        _write_turn(tracker, target, b"PARTIAL-WRITE\n", ok=False)
        _write_turn(tracker, target, b"PARTIAL-WRITE\ngood\n")
    after = target.read_bytes()
    diff = tracker.finish()
    assert diff.files == (FileDiff("f.txt", "modified", _sha(b"before\n"), _sha(after), "", (UNCOMMITTED_NOTE,), False),)
    assert "PARTIAL-WRITE" not in json.dumps(diff.to_dict())


async def test_the_tracker_reads_and_compares_off_the_event_loop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T30 (finding 5): through the real harness, note_call and finish run on a thread other than the loop's."""
    checkout = _checkout(tmp_path, monkeypatch)
    (checkout / "a.txt").write_bytes(b"x\n")
    runtime = _runtime(tmp_path, checkout)
    loop_thread = threading.get_ident()
    seen: dict[str, int] = {}
    for name in ("note_call", "finish"):
        original = getattr(TurnDiffTracker, name)

        def wrapper(self: TurnDiffTracker, *args: Any, _name: str = name, _original: Any = original) -> Any:
            seen.setdefault(_name, threading.get_ident())
            return _original(self, *args)

        monkeypatch.setattr(TurnDiffTracker, name, wrapper)
    model = _Model([_call("edit_file", "c1", path=str(checkout / "a.txt"), old_text="x", new_text="y")], "done")
    result = await _build(runtime, model, checkout)
    assert result["turn_diff"]["files"][0]["status"] == "modified"  # premise: the tracker ran
    assert set(seen) == {"note_call", "finish"}
    assert loop_thread not in seen.values()


@pytest.mark.parametrize("case", ["lines-on-a-side", "lines-in-the-turn"])
def test_a_comparison_past_its_line_limit_shows_hashes_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """T31 (finding 5): the work limit, per file and per turn, falls back to hashes."""
    tracker = _tracker(tmp_path)
    if case == "lines-on-a-side":
        monkeypatch.setattr(turn_diff_module, "MAX_DIFF_LINES", 2)
        (tmp_path / "a.txt").write_bytes(b"1\n2\n")
        _write_turn(tracker, tmp_path / "a.txt", b"1\n2\n3\n")
        assert tracker.finish().files == (FileDiff(
            "a.txt", "modified", _sha(b"1\n2\n"), _sha(b"1\n2\n3\n"), "",
            ("more than 2 lines on a side, so only its hashes are shown",), False,
        ),)
    else:
        monkeypatch.setattr(turn_diff_module, "MAX_TURN_DIFF_LINES", 5)
        (tmp_path / "a.txt").write_bytes(b"1\n2\n")
        _write_turn(tracker, tmp_path / "a.txt", b"1\n3\n")
        (tmp_path / "b.txt").write_bytes(b"1\n")
        _write_turn(tracker, tmp_path / "b.txt", b"2\n")
        first, second = tracker.finish().files
        assert first.path == "a.txt" and first.diff
        assert second == FileDiff(
            "b.txt", "modified", _sha(b"1\n"), _sha(b"2\n"), "",
            ("the turn's 5-line comparison bound was reached, so only its hashes are shown",), False,
        )


def test_finish_drops_every_byte_it_read(tmp_path: Path) -> None:
    """T32 (finding 6)."""
    target = tmp_path / "f.txt"
    target.write_bytes(b"BASELINE-ONLY-BYTES\n")
    tracker = _tracker(tmp_path)
    _write_turn(tracker, target, b"after\n")
    assert any(b"BASELINE-ONLY-BYTES" in held for held in _held_bytes(tracker))  # premise: the walk sees them
    assert tracker.finish().files[0].status == "modified"
    assert not any(b"BASELINE-ONLY-BYTES" in held for held in _held_bytes(tracker))


@pytest.mark.parametrize(("before", "after", "note"), [
    pytest.param(None, b"x", "the added file has no last line break", id="added-without-a-last-line-break"),
    pytest.param(None, b"x\r\ny\r\n", "the added file has crlf line endings", id="added-crlf"),
    pytest.param(None, b"\xef\xbb\xbfx\n", "the added file starts with a BOM", id="added-bom"),
    pytest.param(b"a\r\n", None, "the deleted file has crlf line endings", id="deleted-crlf"),
])
def test_an_added_or_deleted_file_notes_what_its_lines_leave_out(
    tmp_path: Path, before: bytes | None, after: bytes | None, note: str,
) -> None:
    """T33 (finding 7)."""
    target = tmp_path / "f.txt"
    if before is not None:
        target.write_bytes(before)
    tracker = _tracker(tmp_path)
    keys = tracker.note_call("write_file", {"path": str(target)})
    if after is None:
        target.unlink()
    else:
        target.write_bytes(after)
    tracker.note_outcome(keys, ToolResult(output="ok"))
    [entry] = tracker.finish().files
    assert entry.status == ("added" if before is None else "deleted")
    assert entry.notes == (note,) and entry.diff


def test_a_result_that_cannot_be_read_makes_the_diff_incomplete(tmp_path: Path) -> None:
    """T34 (finding 9; round 2, R2-4): after a call that succeeded for the file, a result that cannot be read marks the
    file failed, so it shows hashes only, and the diff is incomplete."""
    target = tmp_path / "f.txt"
    target.write_bytes(b"before\n")
    tracker = _tracker(tmp_path)
    _write_turn(tracker, target, b"good\n")  # the earlier success that would otherwise authorize text
    keys = tracker.note_call("write_file", {"path": str(target)})
    target.write_bytes(b"after\n")
    tracker.note_outcome(keys, object())
    diff = tracker.finish()
    assert diff.files == (
        FileDiff("f.txt", "modified", _sha(b"before\n"), _sha(b"after\n"), "", (UNCOMMITTED_NOTE,), False),
    )
    assert diff.problems == (OUTCOME_PROBLEM,) and diff.complete is False


def test_the_coverage_sentence_names_only_untracked_writers() -> None:
    """T35 (finding 11): a tracked file another writer also changed is in the diff, so only untracked writers are out."""
    assert NOT_COVERED == (
        "Files changed only by run_command or by another writer, and named by no write_file, edit_file or "
        "apply_patch call this turn, are not in this diff."
    )


def test_the_rendered_text_is_cut_at_its_bound(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T36 (finding 1)."""
    monkeypatch.setattr(turn_diff_module, "MAX_RENDER_CHARS", 300)
    tracker = _tracker(tmp_path)
    for name in ("a.txt", "b.txt"):
        (tmp_path / name).write_bytes(b"1\n")
        _write_turn(tracker, tmp_path / name, b"2\n")
    diff = tracker.finish()
    net = diff.to_dict()
    marker = "\n[text cut at 300 characters]"
    # Round 3 (R3-6, rule 4): the coverage sentence ends the cut text and its room is reserved, so the whole text is
    # within the bound; v2 pinned the marker as the last line and allowed it past the bound, which was the defect.
    assert net["text"].endswith(f"{marker}\n{NOT_COVERED}") and len(net["text"]) <= 300
    assert net["truncated"] is True and diff.truncated is False  # the entries are whole; only the text was cut


# --- T37 to T44: review round 2 -------------------------------------------------------------------------------------


@pytest.mark.parametrize("lines", [1_080, 1_110], ids=["room-for-the-entries", "no-room"])
async def test_the_build_generated_event_with_the_net_diff_passes_the_real_stream(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lines: int,
) -> None:
    """T37 (round 2, R2-1): a native build whose own fields (one file block of 3-byte characters, twice: file_changes
    and llm_output) leave little of the frame. The event with the fitted turn diff passes the real stream's ingress and
    its final frame at the largest timestamp and stream position; with no room no key is added, and the router announces
    the build as a failure (BF-1124, #2244)."""
    checkout = _checkout(tmp_path, monkeypatch)
    runtime = _runtime(tmp_path, checkout)
    content = (chr(0x754C) * 39 + "\n") * lines
    final = f"===FILE: locale.txt===\n{content}===END FILE==="
    model = _Model([_call("write_file", "w1", path=str(checkout / "locale.txt"), content=content)], final)
    result = await _build(runtime, model, checkout)
    assert result["metadata"]["tools_used"] == ["write_file"] and len(result["file_changes"]) == 1  # premise
    events: list[tuple[Any, dict[str, Any]]] = []

    async def broadcast(intent: Any) -> list[Any]:
        return [SimpleNamespace(success=True, result=result, error=None)]

    rt = SimpleNamespace(
        emit_event=lambda event, payload: events.append((event, payload)),
        intent_bus=SimpleNamespace(broadcast=broadcast, forwards_to_peers=False),
    )
    await build_router._run_build(BuildRequest(title="t", description="d"), "build-1", rt)
    hub = WSEventStreamHub(SimpleNamespace())

    def ingress(data: dict[str, Any]) -> None:
        hub._prepare_ingress({"type": "build_generated", "timestamp": time.time(), "data": data})

    if lines == 1_110:
        # BF-1124 (#2244): this case pinned a build_generated event that the stream then dropped, so the Captain never
        # saw a result. The router now measures on every ship and sends a failure with constant text instead.
        reason = build_router.RESULT_DOES_NOT_FIT
        assert EventType.BUILD_GENERATED not in [event for event, _ in events]
        assert events[-1] == (
            EventType.BUILD_FAILURE, {"build_id": "build-1", "message": f"Build failed: {reason}", "error": reason},
        )
        own = {key: result[key] for key in ("file_changes", "llm_output")}
        with pytest.raises(WireValueError, match="wire_json_too_large"):
            ingress(own)  # premise: the stream refuses the build's own fields without the key as well
        assert build_router._with_turn_diff(result, rt, own) is own  # no room: no key is added
        return
    [payload] = [payload for event, payload in events if event == EventType.BUILD_GENERATED]
    control = {key: value for key, value in payload.items() if key != "turn_diff"}
    ingress(control)  # premise: the event without the key passes
    with pytest.raises(WireValueError, match="wire_json_too_large"):
        ingress({**control, "turn_diff": result["turn_diff"]})  # premise: unfitted, the key would drop the event
    ingress(payload)
    worst = _finalize_frame(
        event_type="build_generated", data=payload, timestamp=sys.float_info.max, generation="0" * 32,
        sequence=2**63 - 1,
    )
    assert build_router._stream_frame_bytes(payload) == worst.size_bytes <= MAX_FRAME_BYTES
    reason = f"the build_generated event's {MAX_FRAME_BYTES:,}-byte frame bound was reached"
    net = payload["turn_diff"]
    [entry] = net["files"]
    assert entry["path"] == "locale.txt"
    assert entry["after_sha256"] == result["turn_diff"]["files"][0]["after_sha256"]
    assert entry["diff"] == "" and entry["notes"][-1] == f"diff left out: {reason}"
    # Round 3 (R3-6, rule 4): the left-out text ends with the coverage sentence; v2 pinned the marker alone (the defect).
    assert net["text"] == f"[text left out: {reason}]\n{NOT_COVERED}"
    assert net["truncated"] is True and net["complete"] is True


@pytest.mark.parametrize("case", ["as-is", "shrunk-and-masked", "nothing-fits", "not-a-hand-back"])
def test_fit_handback_keeps_the_largest_form_that_fits(tmp_path: Path, case: str) -> None:
    """T38 (round 2, R2-1): the carrier's fit on its own: the hand-back itself when it fits; else the text, then the
    diffs from the last file, then files, every added sentence masked; None when nothing fits or for no hand-back."""
    handback = _three_changed_files(tmp_path / "w").finish().to_dict()
    reason = "the test's bound was reached"
    mask = _FakeMasker("bound", "<secret:k>")  # round 4 (R4-1): a double of the seam's protocol

    if case == "as-is":
        assert turn_diff_module.fit_handback(handback, _wire_bytes(handback), reason=reason, masker=mask) is handback
    elif case == "shrunk-and-masked":
        expected = {
            **handback,
            "truncated": True,
            # Round 3 (R3-6, rule 4): the coverage sentence ends the left-out text; v2 pinned the marker alone.
            "text": f"[text left out: the test's <secret:k> was reached]\n{NOT_COVERED}",
            "files": [
                {
                    **entry, "diff": "", "truncated": True,
                    "notes": entry["notes"] + ["diff left out: the test's <secret:k> was reached"],
                }
                for entry in handback["files"]
            ],
        }
        assert turn_diff_module.fit_handback(handback, _wire_bytes(expected), reason=reason, masker=mask) == expected
    elif case == "nothing-fits":
        assert turn_diff_module.fit_handback(handback, 1, reason=reason, masker=mask) is None
    else:
        assert turn_diff_module.fit_handback({"files": "x" * 100}, 10, reason=reason, masker=mask) is None


@pytest.mark.parametrize("case", ["hand-back-refused", "event-refused"])
async def test_a_turn_diff_the_stream_would_refuse_is_left_out(case: str) -> None:
    """T39 (round 2, R2-1): the key never makes the stream drop the event. A hand-back the stream's own measure refuses
    (a tuple is no JSON built-in) is left out; an event the stream refuses without the key gets no key, and the router
    announces a failure in its place (BF-1124, #2244)."""
    events: list[tuple[Any, dict[str, Any]]] = []
    net = {"files": ("not", "a", "list")} if case == "hand-back-refused" else {"files": [], "text": "T"}

    async def broadcast(intent: Any) -> list[Any]:
        result = {
            "file_changes": [("a", "tuple")] if case == "event-refused" else [], "change_count": 0,
            "llm_output": "done", "builder_source": "native_harness", "turn_diff": net,
        }
        return [SimpleNamespace(success=True, result=result, error=None)]

    rt = SimpleNamespace(
        emit_event=lambda event, payload: events.append((event, payload)),
        intent_bus=SimpleNamespace(broadcast=broadcast, forwards_to_peers=False),
    )
    await build_router._run_build(BuildRequest(title="t", description="d"), "build-1", rt)
    if case == "event-refused":
        # BF-1124 (#2244): this case pinned the refused event being sent to a stream that then dropped it. The router
        # now measures on every ship and sends a failure with constant text instead.
        reason = build_router.RESULT_DOES_NOT_FIT
        assert EventType.BUILD_GENERATED not in [event for event, _ in events]
        assert events[-1] == (
            EventType.BUILD_FAILURE, {"build_id": "build-1", "message": f"Build failed: {reason}", "error": reason},
        )
        own = {"file_changes": [("a", "tuple")]}
        assert build_router._stream_frame_bytes(own) is None  # premise: the stream refuses it without the key
        assert build_router._with_turn_diff({"turn_diff": net}, rt, own) is own  # no key is added
        return
    [payload] = [payload for event, payload in events if event == EventType.BUILD_GENERATED]
    assert "turn_diff" not in payload
    assert build_router._stream_frame_bytes(payload) is not None  # premise: the event itself passes


def test_two_shortened_paths_with_equal_contents_stay_apart(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T40 (round 2, R2-2): two distinct 569-character paths that differ only in the middle a shortened path drops,
    with equal contents, keep distinct entries: each shortened path carries the start of its whole path's SHA-256.
    The reads are faked, as in T25, so no file is created."""
    targets = []
    for middle in ("middle-one", "middle-two"):
        folder = tmp_path
        for index in range(6):
            folder = folder / ((middle if index == 3 else str(index)) + "x" * 90)
        targets.append(folder / "same.txt")
    end = {"reached": False}
    same = turn_diff_module._Side("present", _sha(b"same\n"), b"same\n")
    monkeypatch.setattr(
        turn_diff_module, "_read_side", lambda path: same if end["reached"] else turn_diff_module._ABSENT,
    )
    tracker = _tracker(tmp_path)
    for target in targets:
        keys = tracker.note_call("write_file", {"path": str(target)})
        tracker.note_outcome(keys, ToolResult(output="ok"))
    end["reached"] = True
    relatives = [
        Path(os.path.realpath(target)).relative_to(os.path.realpath(tmp_path)).as_posix() for target in targets
    ]
    assert [len(relative) for relative in relatives] == [569, 569]  # premise: the probe's path length
    assert relatives[0][:116] == relatives[1][:116] and relatives[0][-116:] == relatives[1][-116:]  # premise
    expected = sorted(
        f"{relative[:116]}...[{hashlib.sha256(relative.encode('utf-8')).hexdigest()[:16]}]...{relative[-116:]}"
        for relative in relatives
    )
    first, second = tracker.finish().files
    assert [first.path, second.path] == expected and first.path != second.path
    assert len(first.path) == MAX_SHOWN_PATH_CHARS and first.after_sha256 == second.after_sha256  # equal contents
    assert first.notes == second.notes == ("path shortened from 569 characters",)


async def test_a_raised_call_after_a_success_shows_hashes_only(tmp_path: Path) -> None:
    """T41 (round 2, R2-3): through the real loop, a call whose invocation raises after leaving bytes marks the file
    failed, after an earlier call succeeded for it; the baseline stays the first touch and the loop goes on."""
    target = tmp_path / "f.txt"
    target.write_bytes(b"before\n")

    class _Executor:
        def __init__(self) -> None:
            self.calls = 0

        async def invoke(self, *, tool_id: str, **kwargs: Any) -> ToolResult:
            self.calls += 1
            if self.calls == 1:
                target.write_bytes(b"good\n")
                return ToolResult(output="ok")
            target.write_bytes(b"good\nPARTIAL-WRITE\n")
            raise RuntimeError("refused after a partial write")

    model = _Model(
        [_call("write_file", "w1", path=str(target), content="good\n")],
        [_call("write_file", "w2", path=str(target), content="x")],
        "done",
    )
    loop = AgenticLoop(llm_client=model, tool_executor=_Executor())
    tracker = _tracker(tmp_path)
    loop.turn_diff = tracker
    await loop.run(system_prompt="", user_message="", tools=offer("write_file"), context={"agent_id": "a"})
    assert not model.steps  # premise: the loop went on after the raise
    diff = tracker.finish()
    assert diff.files == (
        FileDiff("f.txt", "modified", _sha(b"before\n"), _sha(b"good\nPARTIAL-WRITE\n"), "", (UNCOMMITTED_NOTE,), False),
    )
    assert diff.complete is True and "PARTIAL-WRITE" not in json.dumps(diff.to_dict())


async def test_a_worker_pool_that_refuses_the_job_fails_only_that_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T42 (round 2, R2-3 and R2-5): when the worker pool refuses the tracker's job, that call fails as an error the
    model sees and its tool never runs; a read_file call needs no worker and runs; the loop goes on."""
    invoked: list[str] = []

    class _Executor:
        async def invoke(self, *, tool_id: str, **kwargs: Any) -> ToolResult:
            invoked.append(tool_id)
            return ToolResult(output="ran")

    async def refused(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("cannot schedule new futures after shutdown")

    monkeypatch.setattr(asyncio, "to_thread", refused)
    model = _Model(
        [_call("write_file", "w1", path=str(tmp_path / "f.txt"), content="x")],
        [_call("read_file", "r1", path=str(tmp_path / "f.txt"))],
        "done",
    )
    loop = AgenticLoop(llm_client=model, tool_executor=_Executor())
    loop.turn_diff = _tracker(tmp_path)
    await loop.run(system_prompt="", user_message="", tools=offer("write_file", "read_file"), context={"agent_id": "a"})
    assert not model.steps and invoked == ["read_file"]


@pytest.mark.parametrize(("case", "word"), [
    pytest.param("unreadable-outcome", "hashes", id="hashes-only-note-and-problem"),
    pytest.param("unreadable-outcome", "Incomplete", id="text-frame"),
    pytest.param("unreadable-outcome", "run_command", id="coverage-sentence"),
    pytest.param("byte-bound", "bound", id="byte-bound-sentences"),
    pytest.param("short-path-and-cuts", "characters", id="path-and-cut-notes"),
])
def test_every_generated_sentence_is_masked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, word: str,
) -> None:
    """T43 (round 2, R2-6): a registered value that occurs in a sentence the tracker makes (a note, a problem, the
    coverage sentence, the text's frame, a bound's note, problem or marker) is masked wherever it is handed out."""
    tracker = _tracker(tmp_path, masker=_FakeMasker(word, "<secret:k>"))  # round 4: the seam's protocol
    if case == "unreadable-outcome":
        assert word in UNCOMMITTED_NOTE + OUTCOME_PROBLEM + NOT_COVERED + "Incomplete: "  # premise
        target = tmp_path / "f.txt"
        target.write_bytes(b"1\n")
        keys = tracker.note_call("write_file", {"path": str(target)})
        target.write_bytes(b"2\n")
        tracker.note_outcome(keys, object())  # UNCOMMITTED_NOTE, OUTCOME_PROBLEM and the "Incomplete:" line
    elif case == "byte-bound":
        monkeypatch.setattr(turn_diff_module, "MAX_HANDBACK_BYTES", 1)  # every form of the fit adds a sentence
        for name in ("a.txt", "b.txt"):
            (tmp_path / name).write_bytes(b"1\n")
            _write_turn(tracker, tmp_path / name, b"2\n")
    else:
        monkeypatch.setattr(turn_diff_module, "MAX_SHOWN_PATH_CHARS", 30)
        monkeypatch.setattr(turn_diff_module, "MAX_FILE_DIFF_CHARS", 40)
        monkeypatch.setattr(turn_diff_module, "MAX_RENDER_CHARS", 60)
        folder = tmp_path / ("a" * 20)
        folder.mkdir()
        (folder / ("b" * 20 + ".txt")).write_bytes(b"1\n")
        _write_turn(tracker, folder / ("b" * 20 + ".txt"), b"2\n")
    diff = tracker.finish()
    net = diff.to_dict()
    assert "<secret:k>" in json.dumps(net)  # premise: the word occurred and was masked
    assert word not in json.dumps(net) and word not in diff.render()


@pytest.mark.parametrize(
    "case", ["every-string", "text-only", "fit-handback", "failed-outcome", "native-seam", "router-seam"],
)
async def test_a_failed_mask_withholds_each_string_and_makes_the_result_incomplete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """T44 (round 2, R2-6; round 3, R3-7 and rule 1; round 4, R4-1 and section 2b of the contract): a masker that
    raises, and a masker that reports a failed pass (``MaskOutcome.failed``, the way the real SecretMasker fails), each
    give MASK_FAILED_TEXT for every string they could not judge, and the result is incomplete: on every string, on the
    text alone (inside _assembled), inside fit_handback's fit, and across the two real seams, the native build's
    construction of its tracker and the build_generated event's fit, with a real SecretMasker. Round 4 adds the last
    three cases: v3's raising double did not model the real masker's failure, and both adapters dropped its flag. The
    text's last line is the coverage sentence (rule 4). v6 (R6-2): the two seam cases take a real SecretMasker that
    fails on one string only (``_SelectiveMasker``), so the field that string becomes is decided by the seam's flag
    alone; v5's masker failed on every string, and its rendered text then failed on its own, which hid an adapter
    that drops the flag."""
    masker: Any = None
    if case == "native-seam":
        checkout = _checkout(tmp_path, monkeypatch)
        ls = os.linesep
        (checkout / "f.txt").write_bytes(f"ALPHA-OLD{ls}".encode())
        runtime = _runtime(tmp_path, checkout)
        target = _sha(f"ALPHA-OLD{ls}".encode())  # the before hash: a string only the tracker masks
        masker = _SelectiveMasker(tmp_path, target)
        assert masker.mask_text(target) == MaskOutcome(MASKING_FAILED_TEXT, frozenset(), True)  # premise
        assert masker.mask_text(MASKING_FAILED_TEXT).failed is False  # premise: its failure text passes cleanly
        assert MASKING_FAILED_TEXT != MASK_FAILED_TEXT  # premise: the two constants tell the seams apart
        masker.hits = 0
        model = _Model([_call("edit_file", "c1", path=str(checkout / "f.txt"), old_text="OLD", new_text="NEW")], "done")
        result = await _build(runtime, model, checkout, masker=masker)
        assert not model.steps and (checkout / "f.txt").read_bytes() == f"ALPHA-NEW{ls}".encode()  # premise
        assert masker.hits >= 1  # premise: the native seam handed the tracker this masker, and it met the target
        net = result["turn_diff"]
        [entry] = net["files"]
        assert entry["after_sha256"] == _sha(f"ALPHA-NEW{ls}".encode())  # premise: only the target failed
        assert entry["before_sha256"] == MASK_FAILED_TEXT  # only the seam's flag decides this (M90, M91)
        assert net["complete"] is False and MASK_PROBLEM in net["problems"]
        return
    if case == "router-seam":
        handback = _three_changed_files(tmp_path / "w").finish().to_dict()
        payload: dict[str, Any] = {"build_id": "b1", "title": "t", "file_changes": [], "message": "Generated"}
        base = build_router._stream_frame_bytes(payload)
        assert base is not None  # premise

        def left_out(reason: str, files: list[dict[str, Any]]) -> dict[str, Any]:
            return {
                "files": files, "complete": False, "problems": [MASK_PROBLEM], "truncated": True,
                "not_covered": NOT_COVERED, "text": f"[text left out: {reason}]\n{NOT_COVERED}",
            }

        emptied = [dict(item) for item in handback["files"]]
        emptied[2] = {**emptied[2], "diff": "", "notes": [MASK_FAILED_TEXT], "truncated": True}
        sized = "the build_generated event's 9,999-byte frame bound was reached"  # as wide as the real reason
        frame = base + build_router._TURN_DIFF_KEY_BYTES + _wire_bytes(left_out(sized, emptied))
        assert 1_000 <= frame <= 9_999  # premise: the bound writes as many characters as 9,999 does
        reason = f"the build_generated event's {frame:,}-byte frame bound was reached"
        room = frame - base - build_router._TURN_DIFF_KEY_BYTES
        assert _wire_bytes(left_out(reason, emptied)) == room  # premise: the emptied form fits exactly
        assert _wire_bytes(left_out(reason, handback["files"])) > room  # premise: the text alone left out does not
        assert all(item["notes"] == [] for item in handback["files"])  # premise: no note before the fit
        masker = _SelectiveMasker(tmp_path, f"diff left out: {reason}")
        monkeypatch.setattr(ws_event_stream_module, "MAX_FRAME_BYTES", frame)
        routed = build_router._with_turn_diff({"turn_diff": handback}, _local_runtime(masker), payload)
        fitted = routed["turn_diff"]
        assert masker.hits >= 1  # premise: the fit asked the runtime's masker for the left-out note
        # non-vacuity: the fit reached the form that empties the last diff and adds its left-out note
        assert [item["diff"] != "" for item in fitted["files"]] == [True, True, False]
        assert len(fitted["files"][2]["notes"]) == 1
        assert fitted["files"][2]["notes"] == [MASK_FAILED_TEXT]  # only the seam's flag decides this (M90, M92)
        assert fitted["complete"] is False and fitted["problems"] == [MASK_PROBLEM]
        assert fitted == left_out(reason, emptied)
        return
    raising = _FakeMasker(raises=RuntimeError("masker down"))
    if case == "fit-handback":
        handback = _three_changed_files(tmp_path / "w").finish().to_dict()
        fitted = turn_diff_module.fit_handback(handback, _wire_bytes(handback) - 1, reason="r", masker=raising)
        assert fitted is not None  # premise: the left-out form fits
        # v5 (rule 1, R5-2): the left-out text is masked last with its sentence, and that mask raises too, so the
        # constants of a failed masking come back (v4 expected the hand-back's sentence after a masked part)
        assert fitted["text"] == f"{MASK_FAILED_TEXT}\n{MASK_FAILED_TEXT}" and fitted["not_covered"] == MASK_FAILED_TEXT
        assert fitted["complete"] is False and fitted["problems"] == [MASK_PROBLEM]
        return
    masker = {
        "every-string": raising,
        "text-only": _FakeMasker(raises=RuntimeError("masker down"), only="Net change on disk this turn"),
        "failed-outcome": _FakeMasker(fail=True),  # round 4: a failed pass, reported and not raised
    }[case]
    target = tmp_path / "f.txt"
    target.write_bytes(b"SECRET-OLD\n")
    tracker = _tracker(tmp_path, masker=masker)
    _write_turn(tracker, target, b"SECRET-NEW\n")
    diff = tracker.finish()
    [entry] = diff.files
    if case == "text-only":
        assert entry.path == "f.txt" and "SECRET-NEW" in entry.diff  # premise: only the text's mask raised
        assert diff.render() == f"{MASK_FAILED_TEXT}\n{NOT_COVERED}"
    else:
        assert entry.path == MASK_FAILED_TEXT and entry.diff == MASK_FAILED_TEXT
        assert entry.before_sha256 == entry.after_sha256 == MASK_FAILED_TEXT  # v5 (rule 1): the hashes are masked too
        assert diff.render() == f"{MASK_FAILED_TEXT}\n{MASK_FAILED_TEXT}" and "SECRET" not in json.dumps(diff.to_dict())
    assert diff.complete is False and diff.problems == (MASK_PROBLEM,)


# --- T45 to T50: review round 3 (contract section 2a's five rules) ---------------------------------------------------

#: The step labels of turn_diff.py's ten ``_logged`` sites (contract section 2a, rule 1's census); T46 holds them so.
_LOG_LABELS = ("mask", "root", "targets", "record", "outcome", "policy", "policy check", "compare", "finish", "fit")


@pytest.mark.parametrize("label", _LOG_LABELS)
def test_a_failure_log_carries_no_registered_value(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, label: str,
) -> None:
    """T45 (round 3, R3-1; rule 1): every failure path of turn_diff.py raises an exception whose text names a file
    holding the registered value, as an OSError names its file. The step is logged with its label and the exception's
    type, and no record, its arguments, its exception info or the formatted log text holds the value."""
    secret_path = tmp_path / f"{TOKEN}.txt"
    secret_path.write_bytes(b"1\n")
    boom = PermissionError(13, "Permission denied", str(secret_path))
    assert TOKEN in str(boom)  # premise: the exception's text carries the value

    def raise_boom(*args: Any, **kwargs: Any) -> Any:
        raise boom

    class _Unreadable:
        @property
        def error(self) -> Any:
            raise boom

    masker: Any = _FakeMasker(TOKEN, "<secret:k>")  # round 4 (R4-1): a double of the seam's protocol
    targets_of: Any = lambda tool_id, params: (Path(params["path"]),)  # noqa: E731
    policy: Any = lambda: (lambda path: True)  # noqa: E731
    if label == "mask":
        masker = _FakeMasker(raises=boom)
    elif label == "targets":
        targets_of = raise_boom
    elif label == "record":
        monkeypatch.setattr(turn_diff_module, "_read_side", raise_boom)
    elif label == "policy":
        policy = raise_boom
    elif label == "policy check":
        policy = lambda: raise_boom  # noqa: E731
    elif label == "finish":
        monkeypatch.setattr(turn_diff_module, "_assembled", raise_boom)
    caplog.set_level(logging.WARNING, logger=turn_diff_module.__name__)
    if label == "fit":
        monkeypatch.setattr(turn_diff_module, "_from_dict", raise_boom)
        assert turn_diff_module.fit_handback({"files": []}, 1, reason="r") is None
    else:
        with monkeypatch.context() as scope:
            if label == "root":
                scope.setattr(os.path, "realpath", raise_boom)  # the constructor's step only
            tracker = TurnDiffTracker(targets_of=targets_of, read_policy=policy, display_root=tmp_path, masker=masker)
        keys = tracker.note_call("write_file", {"path": str(secret_path)})
        if label == "compare":
            monkeypatch.setattr(turn_diff_module, "_read_side", raise_boom)
        secret_path.write_bytes(b"2\n")
        if keys is not None:
            tracker.note_outcome(keys, _Unreadable() if label == "outcome" else ToolResult(output="ok"))
        tracker.finish()
    records = [record for record in caplog.records if record.name == turn_diff_module.__name__]
    expected = f"the turn diff's {label} step failed (PermissionError)"
    assert any(expected in record.getMessage() for record in records)  # premise: this step logged
    for record in records:
        assert record.exc_info is None and record.exc_text is None
        assert TOKEN not in record.getMessage() and TOKEN not in repr(record.args)
    assert TOKEN not in caplog.text


def _logger_calls(tree: ast.AST) -> list[ast.Call]:
    return [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name) and node.func.value.id == "logger"
    ]


def test_the_log_lines_the_slice_adds_carry_constants_only() -> None:
    """T46 (round 3, rule 1): the census of section 2a as a scan that also fails on the next site. turn_diff.py holds
    no exception info, one logger call (in _logged: a constant format, the label and the exception's type name), and
    every _logged call passes a string literal and the exception, with exactly T45's labels; the router's two new
    functions log constants only."""
    source = Path(turn_diff_module.__file__).read_text(encoding="utf-8")
    assert "exc_info" not in source
    tree = ast.parse(source)
    [logged] = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "_logged"]
    [only] = _logger_calls(tree)
    assert any(node is only for node in ast.walk(logged))
    assert isinstance(only.args[0], ast.Constant) and not only.keywords
    assert [ast.unparse(arg) for arg in only.args[1:]] == ["operation", "type(exc).__name__"]
    sites = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_logged"
    ]
    assert all(
        isinstance(site.args[0], ast.Constant) and isinstance(site.args[0].value, str) and ast.unparse(site.args[1]) == "exc"
        for site in sites
    )
    assert sorted(site.args[0].value for site in sites) == sorted(_LOG_LABELS)
    for function in (build_router._stream_frame_bytes, build_router._with_turn_diff):
        tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
        assert "exc_info" not in ast.unparse(tree)
        assert all(
            all(isinstance(arg, ast.Constant) for arg in call.args) and not call.keywords for call in _logger_calls(tree)
        )


def _long_relative_target(root: Path) -> tuple[Path, str]:
    """A file under six 91-character folders: its 560-character path relative to ``root``, as the tracker shows it."""
    folder = root
    for index in range(6):
        folder = folder / (str(index) + "x" * 90)
    target = folder / "same.txt"
    return target, Path(os.path.realpath(target)).relative_to(os.path.realpath(root)).as_posix()


def _fake_reads(monkeypatch: pytest.MonkeyPatch) -> dict[str, bool]:
    """Reads faked as in T25: absent at the first touch, ``same\\n`` once ``end["reached"]``; no file is created."""
    end = {"reached": False}
    same = turn_diff_module._Side("present", _sha(b"same\n"), b"same\n")
    monkeypatch.setattr(
        turn_diff_module, "_read_side", lambda path: same if end["reached"] else turn_diff_module._ABSENT,
    )
    return end


@pytest.mark.parametrize("case", ["shortened-beside-literal", "ordinal-taken"])
def test_every_shown_path_of_a_turn_is_unique(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str) -> None:
    """T47 (round 3, R3-4; rule 2): a 560-character path beside a literal 256-character path whose name is the first
    one's shortened form gives two shown paths, both entries flagged; an ordinal never takes a path an entry shows."""
    if case == "ordinal-taken":
        entry = FileDiff("p.txt", "added", None, "0" * 64, "d")
        literal = FileDiff("p.txt [#2]", "added", None, "1" * 64, "d")
        found = turn_diff_module._unique((entry, entry, literal), turn_diff_module._Masking(None))
        assert [item.path for item in found] == ["p.txt", "p.txt [#3]", "p.txt [#2]"]
        assert [item.truncated for item in found] == [False, True, False]
        assert found[1].notes == (RENAMED_NOTE,)
        return
    long_target, relative = _long_relative_target(tmp_path)
    assert len(relative) == 560  # premise
    ident = hashlib.sha256(relative.encode("utf-8")).hexdigest()[:16]
    shortened = f"{relative[:116]}...[{ident}]...{relative[-116:]}"
    literal_target = tmp_path / shortened
    shown = Path(os.path.realpath(literal_target)).relative_to(os.path.realpath(tmp_path)).as_posix()
    assert shown == shortened and len(shortened) == MAX_SHOWN_PATH_CHARS  # premise: a literal path names the short form
    end = _fake_reads(monkeypatch)
    tracker = _tracker(tmp_path)
    for target in (long_target, literal_target):
        keys = tracker.note_call("write_file", {"path": str(target)})
        tracker.note_outcome(keys, ToolResult(output="ok"))
    end["reached"] = True
    diff = tracker.finish()
    first, second = diff.files
    assert (first.path, second.path) == (shortened, f"{shortened} [#2]")
    assert first.notes == ("path shortened from 560 characters",) and second.notes == (RENAMED_NOTE,)
    assert first.truncated is True and second.truncated is True and diff.to_dict()["truncated"] is True
    assert diff.complete is True


def test_a_shortened_path_alone_flags_its_entry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T48 (round 3, R3-5; rule 2): one long path and no other cut: the entry and the hand-back say truncated."""
    target, relative = _long_relative_target(tmp_path)
    assert len(relative) == 560  # premise
    end = _fake_reads(monkeypatch)
    tracker = _tracker(tmp_path)
    keys = tracker.note_call("write_file", {"path": str(target)})
    tracker.note_outcome(keys, ToolResult(output="ok"))
    end["reached"] = True
    diff = tracker.finish()
    net = diff.to_dict()
    [entry] = net["files"]
    assert entry["notes"] == ["path shortened from 560 characters"] and entry["diff"]  # premise: only the path was cut
    assert "[text cut" not in net["text"] and "[text left out" not in net["text"]  # premise
    assert entry["truncated"] is True and net["truncated"] is True and diff.truncated is True


def test_a_target_that_cannot_be_recorded_keeps_the_other_targets_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T49 (round 3, R3-3; rule 3; v5, R5-1): an edit succeeds for a.txt; a failed patch names a target whose key
    cannot be computed, b.txt, whose first read fails, and a.txt: the patch still hands back b.txt's and a.txt's keys,
    so a.txt shows hashes only and b.txt is withheld as a tombstone. v5 rewrote the keys and the files: round 5's
    candidate handed back a.txt's key alone and kept no entry for b.txt (R5-1)."""
    a = tmp_path / "a.txt"
    a.write_bytes(b"before\n")
    b = tmp_path / "b.txt"
    b.write_bytes(b"b\n")
    keyless = object()  # os.path.realpath raises TypeError for it: its key cannot be computed
    real = turn_diff_module._read_side

    def contended(path: str) -> Any:
        if os.path.basename(path) == "b.txt":
            raise PermissionError(13, "The process cannot access the file", path)
        return real(path)

    monkeypatch.setattr(turn_diff_module, "_read_side", contended)
    tracker = TurnDiffTracker(
        targets_of=lambda tool_id, params: tuple(Path(item) if isinstance(item, str) else item for item in params["paths"]),
        read_policy=lambda: (lambda path: True),
        display_root=tmp_path,
    )
    a_key, b_key = (os.path.normcase(os.path.realpath(path)) for path in (a, b))
    keys = tracker.note_call("edit_file", {"paths": [str(a)]})
    a.write_bytes(b"good\n")
    tracker.note_outcome(keys, ToolResult(output="ok"))
    patch_keys = tracker.note_call("apply_patch", {"paths": [keyless, str(b), str(a)]})
    assert patch_keys == (b_key, a_key)  # premise: every key that could be computed came back
    a.write_bytes(b"good\nPARTIAL-WRITE\n")
    tracker.note_outcome(patch_keys, ToolResult(error="apply_patch failed: the patch could not be applied"))
    assert tracker.note_call("apply_patch", {"paths": [keyless]}) is None  # no key could be computed
    assert tracker.note_call("apply_patch", {"paths": [str(b)]}) == (b_key,)  # the tombstone's key
    diff = tracker.finish()
    assert diff.files == (
        FileDiff("a.txt", "modified", _sha(b"before\n"), _sha(b"good\nPARTIAL-WRITE\n"), "", (UNCOMMITTED_NOTE,), False),
        FileDiff("b.txt", "withheld", None, None, "", (UNRECORDED_NOTE,), False),
    )
    assert diff.problems == (RECORD_PROBLEM,) and diff.complete is False
    assert "PARTIAL-WRITE" not in json.dumps(diff.to_dict())


@pytest.mark.parametrize("case", ["whole", "cut", "text-left-out", "files-left-out", "fallback", "carrier-fit"])
def test_every_rendering_ends_with_the_masked_coverage_sentence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """T50 (round 3, R3-6; rule 4): every form of the text ends with the coverage sentence as the run's mask made it,
    and a form measured against a bound holds it within that bound."""
    mask = _FakeMasker("writer", "<secret:w>")  # round 4 (R4-1): a double of the seam's protocol
    covered = NOT_COVERED.replace("writer", "<secret:w>")
    assert covered != NOT_COVERED  # premise: the mask changes the sentence
    bound: int | None = None
    if case == "cut":
        monkeypatch.setattr(turn_diff_module, "MAX_RENDER_CHARS", 300)
    elif case == "text-left-out":
        bound = _wire_bytes(_three_changed_files(tmp_path / "full", masker=mask).finish().to_dict()) - 1
        monkeypatch.setattr(turn_diff_module, "MAX_HANDBACK_BYTES", bound)
    elif case == "files-left-out":
        monkeypatch.setattr(turn_diff_module, "MAX_HANDBACK_BYTES", 1)
    elif case == "fallback":
        def broken(*args: Any, **kwargs: Any) -> Any:
            raise RuntimeError("assembly failed")

        monkeypatch.setattr(turn_diff_module, "_assembled", broken)
    net = _three_changed_files(tmp_path / "w", masker=mask).finish().to_dict()
    if case == "carrier-fit":
        bound = _wire_bytes(net) - 1
        net = turn_diff_module.fit_handback(net, bound, reason="the test's bound was reached", masker=mask)
        assert net is not None and net["truncated"] is True  # premise: a fitted form
    text = net["text"]
    assert text.endswith(f"\n{covered}") and net["not_covered"] == covered
    if bound is not None:
        assert _wire_bytes(net) <= bound
    if case == "whole":
        assert net["truncated"] is False
    elif case == "cut":
        assert "\n[text cut at 300 characters]\n" in text and len(text) <= 300
    elif case == "text-left-out":
        assert text.startswith("[text left out:") and all(entry["diff"] for entry in net["files"])
    elif case == "files-left-out":
        assert net["files"] == [] and net["complete"] is False
    elif case == "fallback":
        assert text == f"{BUILD_PROBLEM}\n{covered}" and net["problems"] == [BUILD_PROBLEM]


# --- T51: review round 4 (R4-2, the bounded read) -------------------------------------------------------------------


def test_a_file_that_grows_after_its_stat_is_hashed_whole_and_not_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T51 (round 4, R4-2): the size os.stat reports only chooses a fast path; the bytes actually read decide. A file
    another writer grew after the stat is read at most MAX_TEXT_BYTES + 1 bytes at a time, its bytes are not kept, its
    hash covers every byte, and finish shows hashes only."""
    monkeypatch.setattr(turn_diff_module, "MAX_TEXT_BYTES", 8)
    monkeypatch.setattr(turn_diff_module, "_CHUNK", 3)
    target = tmp_path / "grown.txt"
    target.write_bytes(b"1\n")
    tracker = _tracker(tmp_path)
    grown = b"x" * 39 + b"\n"
    _write_turn(tracker, target, grown)
    real_stat = os.stat

    def stale_stat(path: Any, *args: Any, **kwargs: Any) -> Any:
        info = real_stat(path, *args, **kwargs)
        if os.path.basename(os.fspath(path)) != "grown.txt":
            return info
        return SimpleNamespace(st_mode=info.st_mode, st_size=2)  # the size before the other writer grew it

    sizes: list[int] = []
    real_open = open

    class _Counted:
        """The module's ``open``: the real handle, every ``read`` size recorded."""

        def __init__(self, path: str, mode: str) -> None:
            self._handle = real_open(path, mode)

        def __enter__(self) -> _Counted:
            return self

        def __exit__(self, *exc: Any) -> None:
            self._handle.__exit__(*exc)

        def read(self, size: int = -1) -> bytes:
            sizes.append(size)
            return self._handle.read(size)

    monkeypatch.setattr(turn_diff_module.os, "stat", stale_stat)
    monkeypatch.setattr(turn_diff_module, "open", _Counted, raising=False)
    assert os.stat(str(target)).st_size == 2 < len(grown) == real_stat(target).st_size  # premise: the stat is stale
    side = turn_diff_module._read_side(str(target))
    assert side.data is None and side.sha256 == _sha(grown)
    assert sizes and all(0 < size <= 9 for size in sizes)  # premise: reads were counted; none is unbounded
    diff = tracker.finish()
    assert diff.files == (
        FileDiff(
            "grown.txt", "modified", _sha(b"1\n"), _sha(grown), "",
            ("larger than 8 bytes, so only its hashes are shown",), False,
        ),
    )
    assert diff.complete is True


# --- T52 to T62: review round 5 (contract section 2c: mask last, the tombstone, the census) --------------------------


def _refused_once(monkeypatch: pytest.MonkeyPatch, name: str) -> dict[str, int]:
    """v5: the first read of the file called ``name`` raises a sharing violation, as review round 5's real handle made
    it; every other read is real. The count of refusals left comes back."""
    real = turn_diff_module._read_side
    left = {"refusals": 1}

    def refused(path: str) -> Any:
        if os.path.basename(path) == name and left["refusals"]:
            left["refusals"] -= 1
            raise PermissionError(13, "The process cannot access the file", path)
        return real(path)

    monkeypatch.setattr(turn_diff_module, "_read_side", refused)
    return left


def test_a_file_whose_first_read_raised_stays_withheld(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T52 (v5, R5-1; rule 3): a file whose first read raised is a tombstone: its key comes back, its failed call is
    kept, a later call that reads it and succeeds does not replace it, and nothing of it is shown."""
    target = tmp_path / "f.txt"
    target.write_bytes(b"EARLY-TEXT\n")
    left = _refused_once(monkeypatch, "f.txt")
    tracker = _tracker(tmp_path)
    key = os.path.normcase(os.path.realpath(target))
    first = tracker.note_call("write_file", {"path": str(target)})
    assert first == (key,) and left["refusals"] == 0  # premise: the first read raised, and the key came back
    assert tracker._entries[key].baseline.kind == "unrecorded"
    tracker.note_outcome(first, ToolResult(error="write_file failed: the file is in use"))
    target.write_bytes(b"LATER-TEXT\n")
    later = tracker.note_call("write_file", {"path": str(target)})
    tracker.note_outcome(later, ToolResult(output="ok"))
    entry = tracker._entries[key]
    assert later == (key,) and entry.baseline.kind == "unrecorded" and entry.failed is True  # not replaced
    diff = tracker.finish()
    assert diff.files == (FileDiff("f.txt", "withheld", None, None, "", (UNRECORDED_NOTE,), False),)
    assert diff.problems == (RECORD_PROBLEM,) and diff.complete is False
    assert "LATER-TEXT" not in json.dumps(diff.to_dict()) and "EARLY-TEXT" not in diff.render()


@pytest.mark.skipif(sys.platform != "win32", reason="a real Windows sharing violation")
def test_a_real_sharing_violation_on_the_first_read_leaves_a_tombstone(tmp_path: Path) -> None:
    """T53 (v5, R5-1): review round 5's probe on the tracker: a real handle opened without read sharing makes the real
    first read raise; once the handle is gone a later call reads the file and succeeds; the result is T52's."""
    assert sys.platform == "win32"  # the skip's premise, so a type checker reads the rest as Windows code
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
        wintypes.HANDLE,
    ]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    target = tmp_path / "f.txt"
    target.write_bytes(b"EARLY-TEXT\n")
    # GENERIC_WRITE, sharing write and delete but not read, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL (round 5's probe)
    handle = kernel.CreateFileW(str(target), 0x40000000, 0x2 | 0x4, None, 3, 0x80, None)
    assert handle != ctypes.c_void_p(-1).value  # premise: it opened
    held = True
    try:
        with pytest.raises(PermissionError):
            target.read_bytes()  # premise: the handle refuses reads
        tracker = _tracker(tmp_path)
        key = os.path.normcase(os.path.realpath(target))
        first = tracker.note_call("write_file", {"path": str(target)})
        tracker.note_outcome(first, ToolResult(error="write_file failed: the file is in use"))
        assert kernel.CloseHandle(handle)
        held = False
        target.write_bytes(b"LATER-TEXT\n")
        later = tracker.note_call("write_file", {"path": str(target)})
        tracker.note_outcome(later, ToolResult(output="ok"))
        assert first == later == (key,)
        diff = tracker.finish()
    finally:
        if held:
            kernel.CloseHandle(handle)
    assert diff.files == (FileDiff("f.txt", "withheld", None, None, "", (UNRECORDED_NOTE,), False),)
    assert diff.problems == (RECORD_PROBLEM,) and diff.complete is False
    assert "LATER-TEXT" not in json.dumps(diff.to_dict())


def test_a_tombstone_counts_toward_the_path_bound(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T54 (v5, R5-1): with room for one file, a file whose first read raised takes it; a later file is not tracked."""
    monkeypatch.setattr(turn_diff_module, "MAX_TRACKED_PATHS", 1)
    a = tmp_path / "a.txt"
    a.write_bytes(b"a\n")
    b = tmp_path / "b.txt"
    b.write_bytes(b"b\n")
    _refused_once(monkeypatch, "a.txt")
    tracker = _tracker(tmp_path)
    assert tracker.note_call("write_file", {"path": str(a)}) == (os.path.normcase(os.path.realpath(a)),)  # premise
    _write_turn(tracker, b, b"B-LATER\n")
    diff = tracker.finish()
    assert diff.files == (FileDiff("a.txt", "withheld", None, None, "", (UNRECORDED_NOTE,), False),)
    assert diff.problems == (
        RECORD_PROBLEM, "more than 1 files were written this turn; the later ones are not tracked",
    )
    assert diff.complete is False and "B-LATER" not in json.dumps(diff.to_dict())


def test_a_numbered_path_is_masked_as_its_last_step(tmp_path: Path) -> None:
    """T55 (v5, R5-2; rule 2): two folders whose values share one name show one masked path; the second entry's
    numbered path is itself a registered value, so its last mask replaces it, through the real router and stream."""
    tokens = ("session-value-one-123", "session-value-two-456")
    masker, registry = _registered_masker(tmp_path, *(("shared", token) for token in tokens))
    composed = "cfg-<secret:shared>/f.txt [#2]"
    registry.register("composed", composed)
    assert masker.mask_text(composed).text == "<secret:composed>"  # premise: the built path is a value it knows
    tracker = _tracker(tmp_path, masker=masker)
    for token in tokens:
        target = tmp_path / f"cfg-{token}" / "f.txt"
        target.parent.mkdir()
        target.write_bytes(b"old\n")
        _write_turn(tracker, target, b"new\n")
    net = tracker.finish().to_dict()
    assert [entry["path"] for entry in net["files"]] == ["cfg-<secret:shared>/f.txt", "<secret:composed>"]
    payload = _streamed(net, masker)
    assert "<secret:composed>" in payload  # premise: the entry reached the frame
    assert composed not in payload and composed not in net["text"]
    assert not any(token in payload for token in tokens) and net["complete"] is True


def test_a_shortened_path_is_masked_again_after_the_cut(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T56 (v5, R5-2): the shortened form of a 560-character path is a registered value the whole path does not hold;
    the mask after the cut replaces it, and it reaches neither the frame nor the text."""
    target, relative = _long_relative_target(tmp_path)
    shortened, _ = turn_diff_module._shortened(relative)
    masker, _ = _registered_masker(tmp_path, ("shortened", shortened))
    assert masker.mask_text(relative).text == relative  # premise: the whole path holds no value
    assert masker.mask_text(shortened).text == "<secret:shortened>"  # premise
    end = _fake_reads(monkeypatch)
    tracker = _tracker(tmp_path, masker=masker)
    keys = tracker.note_call("write_file", {"path": str(target)})
    tracker.note_outcome(keys, ToolResult(output="ok"))
    end["reached"] = True
    net = tracker.finish().to_dict()
    [entry] = net["files"]
    assert entry["path"] == "<secret:shortened>" and entry["truncated"] is True
    assert entry["notes"] == ["path shortened from 560 characters", MASKED_PATH_NOTE]
    payload = _streamed(net, masker)
    assert shortened not in payload and shortened not in net["text"]


@pytest.mark.parametrize("case", ["path", "text"])
def test_a_value_across_a_cut_point_is_masked_before_the_cut(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """T57 (v5, R5-2; rule 1): a string that is cut is masked before the cut as well as after it, so no head of a
    value the whole string held is handed out: the shown path, and the rendered text's body."""
    if case == "path":
        value = "s2-cut-value-0123456789abcdefghijklmnopq"
        assert len(value) == 40  # premise
        target = tmp_path / ("p" * 99) / (value + "y" * 50) / ("z" * 200) / "f.txt"
        relative = Path(os.path.realpath(target)).relative_to(os.path.realpath(tmp_path)).as_posix()
        assert len(relative) == 397 and relative.index(value) == 100  # premise: the value spans the head's end
        masker, _ = _registered_masker(tmp_path, ("v", value))
        assert masker.mask_text(relative[:116]).text == relative[:116]  # premise: the head alone holds no value
        end = _fake_reads(monkeypatch)
        tracker = _tracker(tmp_path, masker=masker)
        keys = tracker.note_call("write_file", {"path": str(target)})
        tracker.note_outcome(keys, ToolResult(output="ok"))
        end["reached"] = True
        diff = tracker.finish()
        assert value[:16] not in json.dumps(diff.to_dict()) and value[:16] not in diff.render()
        return
    masker, _ = _registered_masker(tmp_path, ("k", "change on disk"))
    bound = 15 + len("[text cut at 000 characters]") + 2 + len(NOT_COVERED)
    assert 100 <= bound <= 999  # premise: the marker's number has three digits
    monkeypatch.setattr(turn_diff_module, "MAX_RENDER_CHARS", bound)
    target = tmp_path / "f.txt"
    target.write_bytes(b"old\n")
    tracker = _tracker(tmp_path, masker=masker)
    _write_turn(tracker, target, b"new\n")
    text = tracker.finish().render()
    assert f"\n[text cut at {bound} characters]\n" in text  # premise: the body was cut at 15 characters
    assert text.startswith("Net <secret:k> \n") and "change on d" not in text


def test_a_shortened_path_past_its_bound_after_the_last_mask_is_withheld(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T58 (v5, R5-2; rule 1): the shortening makes an 8-character value under a 64-character name; its last mask
    makes the path longer than MAX_SHOWN_PATH_CHARS, so the path is withheld and the result is incomplete."""
    target, relative = _long_relative_target(tmp_path)
    shortened, _ = turn_diff_module._shortened(relative)
    ident = hashlib.sha256(relative.encode("utf-8")).hexdigest()[:16]
    value = f"...[{ident[:4]}"
    assert shortened.count(value) == 1 and value not in relative  # premise: only the shortening makes the value
    masker, _ = _registered_masker(tmp_path, ("L" * 64, value))
    assert masker.mask_text(relative).text == relative  # premise
    assert len(masker.mask_text(shortened).text) > MAX_SHOWN_PATH_CHARS  # premise: the last mask lengthens it
    end = _fake_reads(monkeypatch)
    tracker = _tracker(tmp_path, masker=masker)
    keys = tracker.note_call("write_file", {"path": str(target)})
    tracker.note_outcome(keys, ToolResult(output="ok"))
    end["reached"] = True
    diff = tracker.finish()
    [entry] = diff.files
    assert entry.path == MASK_FAILED_TEXT and entry.truncated is True
    assert MASK_PROBLEM in diff.problems and diff.complete is False
    assert shortened not in json.dumps(diff.to_dict()) and shortened not in diff.render()


class _CollapsingMasker:
    """v5 (T59): a masker of the protocol that turns every numbered path of ``p.txt`` into ``p.txt`` and counts them.
    Its plain-text replacement is synthetic; a real masker can collapse them too (v6, R6-3: review round 6 measured
    65 numbered paths masked to one string, and a 64-file turn reaching the end of the ordinal search with a working
    real masker), and that ends the same way, in ``_FAILED_PATHS`` and ``MASK_PROBLEM``."""

    def __init__(self) -> None:
        self.numbered = 0

    def mask_text(self, text: str) -> MaskOutcome:
        if text.startswith("p.txt [#"):
            self.numbered += 1
            return MaskOutcome("p.txt", frozenset({"k"}), False)
        return MaskOutcome(text, frozenset(), False)


@pytest.mark.parametrize("case", ["equal-after-the-last-mask", "masked-ordinal-taken", "no-masked-ordinal-free"])
def test_shown_paths_are_unique_as_they_are_handed_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """T59 (v5, R5-2; rule 2): uniqueness is tested on the masked paths, the ones handed out, and the search for a
    free ordinal is bounded."""
    entry = FileDiff("p.txt", "added", None, "0" * 64, "d")
    if case == "masked-ordinal-taken":
        masker, _ = _registered_masker(tmp_path, ("k", "p.txt [#2]"))
        assert masker.mask_text("p.txt [#2]").text == "<secret:k>"  # premise
        literal = FileDiff("<secret:k>", "added", None, "1" * 64, "d")
        masking = turn_diff_module._Masking(masker)
        found = turn_diff_module._unique((entry, entry, literal), masking)
        assert [item.path for item in found] == ["p.txt", "p.txt [#3]", "<secret:k>"] and masking.failed is False
        return
    if case == "no-masked-ordinal-free":
        collapsing = _CollapsingMasker()
        masking = turn_diff_module._Masking(collapsing)
        found = turn_diff_module._unique((entry, entry), masking)
        assert [item.path for item in found] == ["p.txt", turn_diff_module._FAILED_PATHS[0]]
        assert masking.failed is True and collapsing.numbered == turn_diff_module.MAX_TRACKED_PATHS + 1
        assert found[1].truncated is True and found[1].notes == (RENAMED_NOTE,)
        return
    targets = []
    for middle in ("middle-one", "middle-two"):
        folder = tmp_path
        for index in range(6):
            folder = folder / ((middle if index == 3 else str(index)) + "x" * 90)
        targets.append(folder / "same.txt")
    relatives = [
        Path(os.path.realpath(target)).relative_to(os.path.realpath(tmp_path)).as_posix() for target in targets
    ]
    marks = [f"...[{hashlib.sha256(relative.encode('utf-8')).hexdigest()[:16]}]..." for relative in relatives]
    masker, _ = _registered_masker(tmp_path, *(("mark", mark) for mark in marks))
    assert all(masker.mask_text(relative).text == relative for relative in relatives)  # premise
    shown = f"{relatives[0][:116]}<secret:mark>{relatives[0][-116:]}"
    end = _fake_reads(monkeypatch)
    tracker = _tracker(tmp_path, masker=masker)
    for target in targets:
        keys = tracker.note_call("write_file", {"path": str(target)})
        tracker.note_outcome(keys, ToolResult(output="ok"))
    end["reached"] = True
    first, second = tracker.finish().files
    assert (first.path, second.path) == (shown, f"{shown} [#2]")
    assert first.notes == ("path shortened from 569 characters", MASKED_PATH_NOTE)
    assert second.notes == ("path shortened from 569 characters", MASKED_PATH_NOTE, RENAMED_NOTE)
    assert first.truncated is True and second.truncated is True


def test_the_fallback_reports_its_own_failed_masking(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T60 (v5, R5-4; rule 1): when the build of the diff raises and the fallback's own masking fails, the fallback's
    problems say so (MASK_PROBLEM), and its text and sentence are the constants of a failed masking."""
    masker = _failing_masker(tmp_path)
    assert masker.mask_text("a string that holds no registered value").failed is True  # premise
    ran: list[bool] = []

    def broken(*args: Any, **kwargs: Any) -> Any:
        ran.append(True)
        raise RuntimeError("assembly failed")

    monkeypatch.setattr(turn_diff_module, "_assembled", broken)
    net = _tracker(tmp_path, masker=masker).finish().to_dict()
    assert ran == [True]  # premise: the fallback ran
    assert net["problems"] == [MASK_FAILED_TEXT, MASK_PROBLEM] and net["complete"] is False
    assert net["text"] == f"{MASK_FAILED_TEXT}\n{MASK_FAILED_TEXT}" and net["not_covered"] == MASK_FAILED_TEXT


def test_a_path_the_mask_changed_flags_its_entry(tmp_path: Path) -> None:
    """T61 (v5, R5-3; rule 2): an entry whose shown path only the mask changed is flagged and says why, and the flag
    survives the carrier's fit."""
    masker, _ = _registered_masker(tmp_path, ("shared", "session-value-one-123"))
    target = tmp_path / "cfg-session-value-one-123" / "f.txt"
    target.parent.mkdir()
    target.write_bytes(b"old\n")
    tracker = _tracker(tmp_path, masker=masker)
    _write_turn(tracker, target, b"new\n")
    net = tracker.finish().to_dict()
    [entry] = net["files"]
    assert entry["path"] == "cfg-<secret:shared>/f.txt" and entry["diff"]  # premise
    assert entry["notes"] == [MASKED_PATH_NOTE] and entry["truncated"] is True and net["truncated"] is True
    fitted = turn_diff_module.fit_handback(net, _wire_bytes(net) - 1, reason="r", masker=masker)
    assert fitted is not None and fitted["files"][0]["truncated"] is True


#: v5 (section 2c of the contract): the census's ``mask`` rows: id, the function around the call, its expression.
_MASK_SITES = (
    ("C24", "__call__", "self._masker.mask_text(text)"),
    ("C25", "__call__", "self._masker.mask_text(outcome.text)"),
    ("C28", "_unique", 'masking(f"{entry.path} [#{ordinal}]"'),
    ("C32", "_unique", "masking(RENAMED_NOTE)"),
    ("C35", "_rendered", "masking(joined"),
    ("C37", "_assembled", "masking(NOT_COVERED)  # the coverage sentence"),
    ("C43", "_assembled", 'masking("\\n".join(lines))'),
    ("C52", "_fit", 'masking(f"diff left out: {reason}")'),
    ("C55", "_fit", 'masking(f"{left_out} changed file(s) left out: {reason}")'),
    ("C64", "_bounded", 'masking(f"diff cut at {MAX_FILE_DIFF_CHARS:,} characters")'),
    ("C67", "_bounded", "masking(f\"diff left out: the turn's"),
    ("C72", "finish", "masking(BUILD_PROBLEM)"),
    ("C73", "finish", "masking(NOT_COVERED), masking)"),
    ("C76", "_finished", "masking(problem)"),
    ("C78", "compared", "self._masking(raw)"),
    ("C79", "compared", "self._masking(cut, MAX_SHOWN_PATH_CHARS)"),
    ("C81", "compared", "self._masking(before_sha256)"),
    ("C82", "compared", "self._masking(after_sha256)"),
    ("C83", "compared", "self._masking(note) for note in notes"),
    ("C85", "compared", "self._masking(diff)"),
)


def _masking_calls(source: str) -> dict[int, str]:
    """v5: the start offset of every masking call in ``source`` (a call of ``masking``, or of an attribute named
    ``_masking`` or ``mask_text``), with the name of the innermost function around it."""
    starts = [0]
    for line in source.split("\n"):
        starts.append(starts[-1] + len(line) + 1)
    found: dict[int, str] = {}

    def visit(node: ast.AST, function: str) -> None:
        for child in ast.iter_child_nodes(node):
            inner = child.name if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else function
            if isinstance(child, ast.Call):
                func = child.func
                if (isinstance(func, ast.Name) and func.id == "masking") or (
                    isinstance(func, ast.Attribute) and func.attr in ("_masking", "mask_text")
                ):
                    found[starts[child.lineno - 1] + child.col_offset] = function
            visit(child, inner)

    visit(ast.parse(source), "<module>")
    return found


@pytest.mark.parametrize(
    "site", [*_MASK_SITES, ("all", "", ""), ("only-entry", "", "")],
    ids=[*(row[0] for row in _MASK_SITES), "all", "only-entry"],
)
def test_every_mask_row_of_the_census_is_a_masking_call(site: tuple[str, str, str]) -> None:
    """T62 (v5, rule 1, section 2c of the contract): each ``mask`` row's expression occurs once in turn_diff.py and
    starts a masking call inside the row's function; ``all``: the module's masking calls are exactly the listed ones,
    so a new one needs a row. v6 (R6-1, census rule 6): ``only-entry``: the masker itself is called only inside
    ``_Masking.__call__``, the one place that checks every mask settled."""
    source = Path(inspect.getfile(turn_diff_module)).read_text(encoding="utf-8")
    calls = _masking_calls(source)
    row, function, expression = site
    if row == "all":
        assert set(calls) == {source.index(item[2]) for item in _MASK_SITES}
        return
    if row == "only-entry":
        tree = ast.parse(source)
        [holder] = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "_Masking"]
        [entry] = [node for node in holder.body if isinstance(node, ast.FunctionDef) and node.name == "__call__"]
        inside = {id(node) for node in ast.walk(entry)}
        masker_calls = [
            node for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "mask_text"
        ]
        assert len(masker_calls) == 2 and all(id(node) in inside for node in masker_calls)
        return
    assert source.count(expression) == 1
    assert calls.get(source.index(expression)) == function


# --- T63, T64: review round 6 (contract section 2d: every mask is checked settled) ---------------------------------


@pytest.mark.parametrize("field", ["before-hash", "after-hash", "diff", "note"])
def test_a_mask_one_more_pass_would_change_is_withheld(tmp_path: Path, field: str) -> None:
    """T63 (v6, R6-1; rule 1): every mask is checked settled. A successful pass of the real masker replaces a
    registered value with its placeholder, and the placeholder and the text after it make another registered value
    (review round 6's probe), which one more pass would replace. The field is withheld (MASK_FAILED_TEXT), the result
    is incomplete, and no registered value is in any string of the frame, through the real router, ingress and final
    frame. v5 checked only a built string's last mask, so these fields carried the built value."""
    before, after, ok = b"old\n", b"new\n", True
    if field in ("before-hash", "after-hash"):
        whole = _sha(before if field == "before-hash" else after)
        fragment, composed = whole[:8], "<secret:fragment>" + whole[8:]
    elif field == "diff":
        after = b"FRAGMENT-VALUE-1 tail\n"
        whole, fragment, composed = "+FRAGMENT-VALUE-1 tail", "FRAGMENT-VALUE-1", "<secret:fragment> tail"
    else:
        ok = False  # a failed call: the entry's one note is UNCOMMITTED_NOTE, and it has no diff
        whole, fragment, composed = UNCOMMITTED_NOTE, "naming this file", "call <secret:fragment> failed"
    masker, _ = _registered_masker(tmp_path, ("fragment", fragment), ("composed", composed))
    first = masker.mask_text(whole)
    assert not first.failed and composed in first.text  # premise: a successful pass builds the value
    again = masker.mask_text(first.text)
    assert not again.failed and again.text != first.text  # premise: one more pass would change it
    target = tmp_path / "f.txt"
    target.write_bytes(before)
    tracker = _tracker(tmp_path, masker=masker)
    _write_turn(tracker, target, after, ok=ok)
    net = tracker.finish().to_dict()
    frame = json.loads(_streamed(net, masker))
    received = frame["data"]["turn_diff"]
    [entry] = received["files"]
    if field == "note":
        assert entry["notes"] == [MASK_FAILED_TEXT] and entry["diff"] == ""
    else:
        name = {"before-hash": "before_sha256", "after-hash": "after_sha256", "diff": "diff"}[field]
        assert entry[name] == MASK_FAILED_TEXT
    assert received["complete"] is False and MASK_PROBLEM in received["problems"]
    leaves = _string_leaves(frame)
    assert received["text"] in leaves  # premise: the walk reaches the rendered text
    assert [leaf for leaf in leaves if fragment in leaf or composed in leaf] == []


class _SecondPassFails:
    """v6 (T64): a masker of the protocol whose pass over a string holding ``SECRET`` gives ``MASKED`` in its place,
    and whose pass over a string holding ``MASKED`` reports a failure and gives its input back unchanged: only the
    second pass's own flag says that the mask did not settle."""

    def mask_text(self, text: str) -> MaskOutcome:
        if "MASKED" in text:
            return MaskOutcome(text, frozenset(), True)
        if "SECRET" in text:
            return MaskOutcome(text.replace("SECRET", "MASKED"), frozenset({"k"}), False)
        return MaskOutcome(text, frozenset(), False)


def test_a_second_pass_the_masker_reports_failed_withholds_the_string(tmp_path: Path) -> None:
    """T64 (v6, R6-1; rule 1): the settled check also refuses a second pass the masker reports failed, though that
    pass gives its input back unchanged: the diff is withheld and the result is incomplete."""
    masker = _SecondPassFails()
    assert masker.mask_text(masker.mask_text("SECRET").text) == MaskOutcome("MASKED", frozenset(), True)  # premise
    target = tmp_path / "f.txt"
    target.write_bytes(b"SECRET-OLD\n")
    tracker = _tracker(tmp_path, masker=masker)
    _write_turn(tracker, target, b"SECRET-NEW\n")
    diff = tracker.finish()
    [entry] = diff.files
    assert entry.path == "f.txt" and entry.diff == MASK_FAILED_TEXT
    assert diff.complete is False and diff.problems == (MASK_PROBLEM,)
    net = json.dumps(diff.to_dict())
    assert "SECRET" not in net and "MASKED" not in net


# --- T65 to T67: review rounds 7 and 8 (contract section 2e: each non-empty string is in class A or K) ----------------

#: v7 (contract section 2e): class K, the exhaustive list of the non-empty texts that depend on no data and that the
#: module hands out unmasked: the same for every registry, file byte, path and exception (decision s2brake7, #1535).
_K_TEXTS = frozenset({
    MASK_FAILED_TEXT,
    MASK_PROBLEM,
    turn_diff_module._FAILED_RENDER,
    *turn_diff_module._FAILED_PATHS,
    "added",
    "deleted",
    "modified",
    "withheld",
})
#: v7 (T65): each collision profile: a value of at least the masker's 8-character floor that is part of a K text, and
#: that K text.
_COLLISIONS = {
    "could-not": ("could not", MASK_FAILED_TEXT),
    "withheld": ("withheld", "withheld"),
    "modified": ("modified", "modified"),
    "masked-it-is": ("masked; it is", MASK_PROBLEM),
}
#: v7 (T65): the statuses of ``_k_turn``'s seven entries, in the order of their shown paths.
_K_STATUSES = ["modified", "modified", "modified", "modified", "deleted", "added", "withheld"]


class _CountingMasker(SecretMasker):
    """v7 (T65): a real SecretMasker, its credential store empty and its real SecretRegistry (``registry``) holding
    each ``(name, value)`` of ``values``, that keeps every text it is asked to mask (``asked``), so a test can show
    that a path of the module ran, as T44's ``hits`` does."""

    def __init__(self, store_dir: Path, values: list[tuple[str, str]]) -> None:
        store_dir.mkdir(parents=True)
        (store_dir / "secrets.json").write_text("{}", encoding="utf-8")
        self.registry = SecretRegistry()
        for name, value in values:
            self.registry.register(name, value)
        super().__init__(
            credential_store=CredentialStore(store_path=store_dir / "secrets.json"),
            registry=self.registry,
            env_source=EnvSecretSource({}),
        )
        self.asked: list[str] = []

    def mask_text(self, text: str) -> MaskOutcome:
        self.asked.append(text)
        return super().mask_text(text)


def _leaves_at(value: Any, at: str = "$") -> list[tuple[str, str]]:
    """v7 (T65): every string value inside a JSON value with its place (``$.files[0].path``), in document order."""
    if isinstance(value, str):
        return [(at, value)]
    if isinstance(value, dict):
        return [leaf for key, child in value.items() for leaf in _leaves_at(child, f"{at}.{key}")]
    if isinstance(value, list):
        return [leaf for index, child in enumerate(value) for leaf in _leaves_at(child, f"{at}[{index}]")]
    return []


def _k_places(value: Any) -> dict[str, str]:
    """v7 (T65): the place and the text of every K text inside a hand-back."""
    return {at: leaf for at, leaf in _leaves_at(value) if leaf in _K_TEXTS}


def _k_masker(root: Path, fragment: str) -> _CountingMasker:
    """v7 (T65): the real masker of ``_k_turn``, built as review round 7's probes build theirs. ``fragment``, and
    ``composed``: the placeholder ``<secret:fragment>`` with the text after it on a.txt's added line, so the diff's own
    successful pass builds a registered value and its mask does not settle; ``cover`` and ``cover2``, the same for the
    coverage sentence; and under ``shared`` two path parts, one whole path and the 65 numbered forms of the path the
    two parts mask to, so each numbered form masks to a path already shown and the ordinal search runs to its end."""
    numbered = [f"cfg-<secret:shared>/f.txt [#{n}]" for n in range(2, turn_diff_module.MAX_TRACKED_PATHS + 3)]
    shared = ["session-value-000-ordinary", "session-value-001-ordinary", "direct-session-value.txt", *numbered]
    return _CountingMasker(root / "store", [
        ("fragment", fragment),
        ("composed", "<secret:fragment> tail"),
        ("cover", "Files changed only"),
        ("cover2", "<secret:cover> by run_command"),
        *(("shared", value) for value in shared),
    ])


def _k_turn(root: Path, masker: _CountingMasker, fragment: str) -> dict[str, Any]:
    """v7 (T65): the hand-back (``finish``) of one turn that reaches each place a K text is made. Seven files, in the
    order of their shown paths: ``direct-session-value.txt`` (masked whole), ``a.txt`` (its added line holds
    ``fragment``), two ``cfg-.../f.txt`` (masked to one shown path, so the second ends the ordinal search),
    ``d.txt`` deleted, ``n.txt`` added and ``w.txt``, which the read policy refuses."""
    cfg = [root / f"cfg-session-value-00{index}-ordinary" / "f.txt" for index in (0, 1)]
    changes: list[tuple[Path, bytes | None, bytes | None]] = [
        (root / "direct-session-value.txt", b"old\n", b"new\n"),
        (root / "a.txt", b"old\n", f"{fragment} tail\n".encode()),
        (cfg[0], b"old\n", b"new\n"),
        (cfg[1], b"old\n", b"new\n"),
        (root / "d.txt", b"old\n", None),
        (root / "n.txt", None, b"new\n"),
        (root / "w.txt", b"old\n", b"new\n"),
    ]
    tracker = _tracker(root, permits=lambda path: not path.endswith("w.txt"), masker=masker)
    for path, before, after in changes:
        path.parent.mkdir(parents=True, exist_ok=True)
        if before is not None:
            path.write_bytes(before)
        keys = tracker.note_call("write_file", {"path": str(path)})
        assert keys, path  # premise: the call's file is tracked
        if after is None:
            path.unlink()
        else:
            path.write_bytes(after)
        tracker.note_outcome(keys, ToolResult(output="ok"))
    return tracker.finish().to_dict()


@pytest.mark.parametrize("profile", list(_COLLISIONS))
def test_k_constants_are_registry_independent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, profile: str,
) -> None:
    """T65 (v7, R7-1; section 2e): every non-empty string the module hands out is in class A, built from private
    input, masked last and settled, holding no registered form; or in class K, the exhaustive list of texts that
    depend on no data. A registered value that is part of a K text leaves each K text as it is, at the place a
    registry that collides with none gives it: with a forced failed mask, the end of the ordinal search and, where the
    value is part of MASK_FAILED_TEXT, the fallback render; through finish, fit_handback, the router's fast path with
    the real ingress and final frame, and the router's own fit."""
    # The K texts stay unmasked by decision s2brake7 (#1535): they depend on no data, so they carry nothing of any
    # registered value, and masking one would reveal the value by its place in public text. Not a pinned defect.
    from probos.security.secret_masking import DEFAULT_FLOOR, secret_forms

    neutral = _k_masker(tmp_path / "neutral", "NEUTRAL-VALUE-1")
    assert [text for text in _K_TEXTS if neutral.mask_text(text).text != text] == []  # premise: no K text collides
    neutral_k = _k_places(_k_turn(tmp_path / "neutral", neutral, "NEUTRAL-VALUE-1"))
    # premise: the neutral turn reached each forced path (held on the first run, s2r8)
    assert neutral_k == {
        **{f"$.files[{index}].status": status for index, status in enumerate(_K_STATUSES)},
        "$.files[1].diff": MASK_FAILED_TEXT,
        "$.files[3].path": turn_diff_module._FAILED_PATHS[0],
        "$.problems[0]": MASK_PROBLEM,
        "$.not_covered": MASK_FAILED_TEXT,
    }
    fragment, collides = _COLLISIONS[profile]
    masker = _k_masker(tmp_path / "collision", fragment)
    assert len(fragment) >= DEFAULT_FLOOR and fragment in collides  # premise
    assert masker.mask_text(collides).text != collides  # premise: the registry really holds a part of this K text
    # v8 (R8-3): before the run, show that one more real pass changes each of the two strings whose masks must not
    # settle (a.txt's diff after its first pass, and the coverage sentence after its first pass); then empty the
    # masker's record, so that the checks after the run see only what the module asked.
    diff_seen = "--- a/a.txt\n+++ b/a.txt\n@@ -1 +1 @@\n-old\n+<secret:fragment> tail"
    cover_seen = masker.mask_text(NOT_COVERED).text
    assert cover_seen.startswith("<secret:cover> by run_command"), cover_seen  # premise: cover is registered
    for seen in (diff_seen, cover_seen):
        again = masker.mask_text(seen)
        assert not again.failed and again.text != seen, seen  # premise: one more pass changes it (composed, cover2)
    masker.asked.clear()
    net = _k_turn(tmp_path / "collision", masker, fragment)
    numbered = {text for text in masker.asked if text.startswith("cfg-<secret:shared>/f.txt [#")}
    assert len(numbered) == turn_diff_module.MAX_TRACKED_PATHS + 1  # premise: the ordinal search ran to its end
    assert masker.asked.count(diff_seen) == 1  # premise: the module asked one more pass of a.txt's masked diff
    assert masker.asked.count(cover_seen) == 1  # premise: and of the masked coverage sentence
    places = _k_places(net)
    assert neutral_k.items() <= places.items()  # each K text as it is, where the neutral turn has it (M124, M125)
    added = {at: text for at, text in places.items() if at not in neutral_k}
    # premise: the fallback render ran exactly where the value is part of MASK_FAILED_TEXT (could-not, withheld)
    assert added == ({"$.text": turn_diff_module._FAILED_RENDER} if fragment in MASK_FAILED_TEXT else {})
    payload: dict[str, Any] = {"build_id": "b1", "title": "t", "file_changes": [], "message": "Generated"}
    frames: dict[str, Any] = {
        "finish": net,
        "fit_handback": turn_diff_module.fit_handback(
            net, _wire_bytes(net) - 1, reason="carrier room", masker=masker,
        ),
        "router-fast": json.loads(_streamed(net, masker))["data"]["turn_diff"],
    }
    base = build_router._stream_frame_bytes(payload)
    assert base is not None and frames["router-fast"] == net  # premise: the fast path handed the hand-back on
    monkeypatch.setattr(
        ws_event_stream_module, "MAX_FRAME_BYTES", base + build_router._TURN_DIFF_KEY_BYTES + _wire_bytes(net) - 1,
    )
    routed = build_router._with_turn_diff({"turn_diff": net}, _local_runtime(masker), payload)
    assert "turn_diff" in routed  # premise: the router's own fit kept the key
    frames["router-fit"] = routed["turn_diff"]
    forms = {form for _, value in masker.registry.values() for form in secret_forms(value)}
    short = fragment in MASK_FAILED_TEXT  # the text is _FAILED_RENDER here (the premise on ``added`` above)
    for lane, frame in frames.items():
        assert frame is not None and frame["complete"] is False, lane  # premise
        if lane in ("fit_handback", "router-fit"):
            assert _wire_bytes(frame) < _wire_bytes(net), lane  # premise: a smaller form, so the fit ran
        if short:
            assert frame["text"] == turn_diff_module._FAILED_RENDER, lane  # premise: each lane kept the fallback
        elif lane == "fit_handback":
            assert frame["text"].startswith("[text left out: carrier room]"), lane  # premise: the text left out
        elif lane == "router-fit":
            assert frame["text"].startswith("[text left out: the build_generated event's "), lane  # premise: same
        kept = _K_STATUSES
        if short and lane == "router-fit":
            # Measured by the s2r9 diagnostic: with the 79-character fallback text the router's own fit keeps the
            # text and leaves the last file (w.txt, withheld) out, saying so in a second problem; with a long text
            # it leaves the text out only. Either way each file that remains keeps its status word.
            kept = _K_STATUSES[:-1]
            assert len(frame["problems"]) == 2 and frame["problems"][1].startswith(
                "1 changed file(s) left out: the build_generated event's "
            ), lane  # premise: the fit left one file out and said so
        else:
            assert frame["problems"] == [MASK_PROBLEM], lane
        assert [item["status"] for item in frame["files"]] == kept, lane
        assert frame["problems"][0] == MASK_PROBLEM, lane
        for at, leaf in _leaves_at(frame):  # look here first if the run fails (router-fit, could-not or withheld)
            if leaf == "":
                continue  # outside the property: an empty string holds no character (v8, R8-1)
            if leaf in _K_TEXTS:
                continue  # class K
            again = masker.mask_text(leaf)  # class A: one more real pass leaves it as it is
            assert not again.failed and again.text == leaf, (lane, at)
            assert [form for form in forms if form in leaf] == [], (lane, at)  # and it holds no registered form


def test_status_word_survives_registered_value(tmp_path: Path) -> None:
    """T66 (v7, R7-1; contract section 2e): a status word is a K text. With ``modified`` registered, the entry's
    status is still ``modified`` and the result is complete, as with a registry that holds nothing; the path, the
    hashes, the diff and the rendered text are settled under one more real pass and hold no registered form, through
    the real router, ingress and final frame."""
    # The status words stay unmasked by decision s2brake7 (#1535): masking one would reveal the registered value by
    # its place in public text. Not a pinned defect. How the rendered text shows the word inside a sentence of the
    # module is the masker's own follow-up (AD-1337), so this test does not assert it.
    received: dict[str, dict[str, Any]] = {}
    masker: Any = None
    for lane, values in (("empty", ()), ("registered", (("word", "modified"),))):
        root = tmp_path / lane
        root.mkdir()
        masker, _ = _registered_masker(root, *values)
        target = root / "f.txt"
        target.write_bytes(b"old\n")
        tracker = _tracker(root, masker=masker)
        _write_turn(tracker, target, b"new\n")
        received[lane] = json.loads(_streamed(tracker.finish().to_dict(), masker))["data"]["turn_diff"]
    assert masker.mask_text("modified").text == "<secret:word>"  # premise: the registry really holds the status word
    registered, empty = received["registered"], received["empty"]
    [entry] = registered["files"]
    assert entry["status"] == "modified"  # a K text, handed out as it is (M124)
    assert entry["path"] == "f.txt" and entry["diff"] == "--- a/f.txt\n+++ b/f.txt\n@@ -1 +1 @@\n-old\n+new"
    assert (entry["before_sha256"], entry["after_sha256"]) == (_sha(b"old\n"), _sha(b"new\n"))
    assert registered["complete"] is empty["complete"] is True and registered["problems"] == empty["problems"] == []
    for leaf in (entry["path"], entry["before_sha256"], entry["after_sha256"], entry["diff"], registered["text"]):
        again = masker.mask_text(leaf)
        assert not again.failed and again.text == leaf and "modified" not in leaf


def test_empty_diff_is_outside_the_property(tmp_path: Path) -> None:
    """T67 (v8, R8-1; contract section 2e): the empty string is outside the property. An ordinary turn of four
    modified files, each diff 6,047 characters, under the unchanged bounds: the turn's 24,000-character bound
    leaves the last diff out, so d.txt's diff is the empty string, flagged and noted, and the result is complete. The
    empty string holds no character, so no registered value and no file byte can flow through it; every other string
    leaf is a K text, or is settled under one more real pass and holds no registered form."""
    # The empty diff a bound leaves is handed out as it is, by decision s2brake8 (#1535): it holds no character, and
    # _Masking returns an empty string at once, so a mask of it would change nothing. Not a pinned defect.
    from probos.security.secret_masking import secret_forms

    masker, registry = _registered_masker(tmp_path, ("word", "modified"))
    check = masker.mask_text("modified")
    assert not check.failed and check.text == "<secret:word>"  # premise (v9, R9-2): the registry holds the status word
    targets = [tmp_path / f"{letter}.txt" for letter in "abcd"]
    for letter, target in zip("abcd", targets):
        target.write_bytes(f"old-{letter * 3000}\n".encode())
    tracker = _tracker(tmp_path, masker=masker)
    for letter, target in zip("abcd", targets):
        _write_turn(tracker, target, f"new-{letter * 3000}\n".encode())
    net = tracker.finish().to_dict()
    # premises, each measured on the v7b candidate (s2r10): the turn's bound left d.txt's diff out, and only there
    assert [len(item["diff"]) for item in net["files"]] == [6047, 6047, 6047, 0]
    assert [item["status"] for item in net["files"]] == ["modified"] * 4
    leaves = _leaves_at(net)
    assert [at for at, leaf in leaves if leaf == ""] == ["$.files[3].diff"]  # the one empty leaf
    assert _k_places(net) == {f"$.files[{index}].status": "modified" for index in range(4)}  # the only K leaves
    others = [(at, leaf) for at, leaf in leaves if leaf and leaf not in _K_TEXTS]
    assert len(leaves) == 23 and len(others) == 18
    # the property
    assert net["files"][3]["truncated"] is True
    assert net["files"][3]["notes"] == ["diff left out: the turn's 24,000-character bound was reached"]
    assert net["complete"] is True and net["problems"] == []
    forms = {form for _, value in registry.values() for form in secret_forms(value)}
    assert "modified" in forms  # premise (v9, R9-2): the walk below checks the forms of the registered word
    for at, leaf in others:
        again = masker.mask_text(leaf)  # class A: one more real pass leaves it as it is
        assert not again.failed and again.text == leaf, at
        assert [form for form in forms if form in leaf] == [], at  # and it holds no registered form (by reading)


# --- T68, T69: review round 9 (contract section 2f: a bus that forwards to peers gets no turn diff) ---------------

_ORIGIN_ONLY = "ORIGIN-ONLY-TEST-VALUE-1"


def _local_runtime(masker: Any) -> SimpleNamespace:
    """v9 (R9-1): the runtime of a direct call of the router's ``_with_turn_diff``: its masker, and an intent bus that
    does not forward to peers, as a single-node runtime's bus answers (``IntentBus.forwards_to_peers``). The three
    direct calls above (``_streamed``, T44 router-seam, T65) take it."""
    return SimpleNamespace(secret_masker=masker, intent_bus=SimpleNamespace(forwards_to_peers=False))


@pytest.mark.parametrize("local", ["fails", "succeeds"])
async def test_a_bus_that_forwards_to_peers_gets_no_turn_diff(tmp_path: Path, local: str) -> None:
    """T68 (v9, R9-1; contract section 2f, property (e)): a real IntentBus with a federation handler wired, whose
    handler hands back a peer's native-build result; its turn diff was made under the peer's masker and holds a value
    only the origin has registered. With the local builder failing the router selects the peer's result, with it
    succeeding the local one; either way the build_generated event carries no turn diff and is otherwise the event
    the router builds for that result (the trade-off: a federation-wired runtime gets no turn diff until a result
    names its node; BF-1117, #2238, masks a peer's result on receipt and leaves this gate as it is)."""
    # The key is left out by decision s2brake9 (#1535), for a local build as well: a result carries no provenance
    # the router can read (IntentResult has no origin field; #2238). Not a pinned defect.
    from probos.mesh.intent import IntentBus
    from probos.mesh.signal import SignalManager
    from probos.types import IntentResult

    origin, peer = tmp_path / "origin", tmp_path / "peer"
    origin.mkdir()
    peer.mkdir()
    origin_masker, _ = _registered_masker(origin, ("origin", _ORIGIN_ONLY))
    peer_masker, _ = _registered_masker(peer)
    assert origin_masker.mask_text(_ORIGIN_ONLY).text == "<secret:origin>"  # premise: the origin masks the value
    assert peer_masker.mask_text(_ORIGIN_ONLY).text == _ORIGIN_ONLY  # premise: the peer's masker leaves it
    hand_backs: dict[str, dict[str, Any]] = {}
    sides = (("peer", peer, peer_masker, _ORIGIN_ONLY), ("local", origin, origin_masker, "new"))
    for side, root, masker, line in sides:
        target = root / "f.txt"
        target.write_bytes(b"old\n")
        tracker = _tracker(root, masker=masker)
        _write_turn(tracker, target, f"{line}\n".encode())
        hand_backs[side] = tracker.finish().to_dict()
    assert _ORIGIN_ONLY in hand_backs["peer"]["files"][0]["diff"]  # premise: the peer's hand-back holds the value
    results = {
        side: {
            "file_changes": [], "change_count": 0, "llm_output": side, "builder_source": "native_harness",
            "turn_diff": hand_back,
        }
        for side, hand_back in hand_backs.items()
    }
    asked: list[str] = []

    async def local_builder(intent: IntentMessage) -> IntentResult:
        asked.append("local")
        if local == "fails":
            return IntentResult(intent_id=intent.id, agent_id="origin-builder", success=False, error="no file blocks")
        return IntentResult(intent_id=intent.id, agent_id="origin-builder", success=True, result=results["local"])

    async def forward(intent: IntentMessage) -> list[IntentResult]:
        asked.append("peer")
        return [IntentResult(intent_id=intent.id, agent_id="peer-builder", success=True, result=results["peer"])]

    bus = IntentBus(SignalManager())
    bus.subscribe("origin-builder", local_builder, ["build_code"])
    bus.set_federation_handler(forward)
    assert bus.forwards_to_peers is True  # premise: the bus really forwards to peers
    events: list[tuple[Any, dict[str, Any]]] = []
    rt = SimpleNamespace(secret_masker=origin_masker, intent_bus=bus)
    rt.emit_event = lambda event, payload: events.append((event, payload))
    await build_router._run_build(BuildRequest(title="t", description="d"), "build-1", rt)
    assert asked == ["local", "peer"]  # premise: the broadcast ran the local builder, then the federation handler
    [payload] = [payload for event, payload in events if event == EventType.BUILD_GENERATED]
    chosen = results["peer" if local == "fails" else "local"]
    assert payload["llm_output"] == chosen["llm_output"]  # premise: the router selected this result
    rest = {key: value for key, value in payload.items() if key != "turn_diff"}
    control = build_router._with_turn_diff(chosen, _local_runtime(origin_masker), rest)
    assert control["turn_diff"] == chosen["turn_diff"]  # premise: on a bus that does not forward, the key is kept
    assert "turn_diff" not in payload  # the gate (M126)
    assert payload == {
        "build_id": "build-1", "title": "t", "description": "d", "ad_number": 0, "file_changes": [],
        "change_count": 0, "llm_output": chosen["llm_output"], "builder_source": "native_harness",
        "message": f"Generated 0 file(s) for 't' {chr(0x2014)} review and approve to apply.",
    }


@pytest.mark.parametrize(
    "answer", [None, 0, "", 1, False], ids=["none", "zero", "empty-text", "one", "false-control"],
)
def test_the_gate_keeps_the_key_only_for_a_bus_that_answers_false(answer: Any) -> None:
    """T69 (v9, R9-1; contract section 2f): the router keeps the turn diff only when the bus's ``forwards_to_peers``
    is the value False; any other answer, falsy or not, leaves the key out."""
    net = {"files": [], "text": "T"}
    payload: dict[str, Any] = {"build_id": "b1", "title": "t", "file_changes": [], "message": "Generated"}
    rt = SimpleNamespace(secret_masker=None, intent_bus=SimpleNamespace(forwards_to_peers=answer))
    routed = build_router._with_turn_diff({"turn_diff": net}, rt, payload)
    if answer is False:
        assert routed["turn_diff"] is net  # the control: a bus that answers False keeps the key
    else:
        assert routed is payload and "turn_diff" not in routed  # M126; M127 for none, zero and empty-text


@pytest.mark.parametrize("case", [
    "stand-in",
    pytest.param("real", marks=pytest.mark.skipif(os.name != "posix", reason="only POSIX rejects a NUL character")),
])
def test_a_work_directory_that_posix_rejects_is_dropped_and_the_tracker_works(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, case: str,
) -> None:
    """T70 (v10, CI-1, the checks of #2225, 2026-12-23): ``os.path.realpath`` raises ``ValueError`` for a NUL character
    on POSIX and not on Windows (``ntpath`` catches it since CPython 3.12). The ``stand-in`` case makes it raise as
    POSIX does, on every platform (the red-before proof on Windows); the ``real`` case runs on POSIX only, where the
    real function raises. A work directory it rejects is logged by step label and exception type only and
    dropped: nothing leaves the constructor (``run_build`` builds the tracker for any ``work_dir``; test_ad1200's
    ``bad\\x00path`` case), the turn is tracked as usual, and its path is shown whole."""
    real = os.path.realpath
    if case == "stand-in":
        def posix_like(path: Any, *args: Any, **kwargs: Any) -> str:
            if "\x00" in os.fspath(path):
                raise ValueError("lstat: embedded null character in path")
            return real(path, *args, **kwargs)

        monkeypatch.setattr(os.path, "realpath", posix_like)
    root = Path("bad\x00path")
    with pytest.raises(ValueError):  # premise: the function raises here, as POSIX does
        os.path.realpath(root)
    target = tmp_path / "f.txt"
    target.write_bytes(b"before\n")
    with caplog.at_level(logging.WARNING, logger=turn_diff_module.logger.name):
        tracker = _tracker(root)
    assert caplog.messages == ["AD-1332 S2: the turn diff's root step failed (ValueError)"]
    _write_turn(tracker, target, b"after\n")
    diff = tracker.finish()
    assert diff.complete is True and diff.problems == ()
    assert [(item.path, item.status) for item in diff.files] == [(Path(real(target)).as_posix(), "modified")]


@pytest.mark.parametrize("case", [
    "stand-in",
    pytest.param("real", marks=pytest.mark.skipif(os.name != "posix", reason="Windows reports such a path as absent")),
])
def test_a_path_under_a_regular_file_is_absent_on_every_platform(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """T71 (v10, CI-2): ``os.stat`` of a path whose parent is a regular file raises ``NotADirectoryError`` on POSIX and
    ``FileNotFoundError`` on Windows. The ``stand-in`` case makes ``os.stat`` raise the POSIX error for the target on
    every platform (the red-before proof on Windows); the ``real`` case runs on POSIX only. A failed write to such a
    path leaves no entry and no problem: absent on both reads, as on Windows."""
    parent = tmp_path / "f"
    parent.write_bytes(b"x")
    child = parent / "child"
    shown = os.path.realpath(child)  # the path the tracker reads: its key's path
    if case == "stand-in":
        real_stat = os.stat

        def posix_like(path: Any, *args: Any, **kwargs: Any) -> os.stat_result:
            if os.path.normcase(os.fspath(path)) == os.path.normcase(shown):
                raise NotADirectoryError(20, "Not a directory", shown)
            return real_stat(path, *args, **kwargs)

        monkeypatch.setattr(os, "stat", posix_like)
    with pytest.raises(NotADirectoryError):  # premise: the stat raises here, as POSIX does
        os.stat(shown)
    tracker = _tracker(tmp_path)
    keys = tracker.note_call("write_file", {"path": str(child)})
    assert keys is not None  # premise: the target was recorded (a tombstone would still give its key)
    tracker.note_outcome(keys, ToolResult(error="write_file failed: Not a directory"))
    diff = tracker.finish()
    assert diff.files == () and diff.problems == () and diff.complete is True
