"""AD-1361 (#1743 item 2): every refusal in ``cognitive/swe_harness/tools.py`` names the nearest action the agent has.

The contract's census (section 3) classifies the file's 49 error returns on 9f43697f. The nine refusals that named no
next action now end with one sentence; refusals that already named one, input errors, failures and AD-1240 delivery
codes are unchanged. A ToolResult error added to or removed from a tool class fails the census until it is classified
under this convention.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor
from probos.cognitive.decomposer import _CAPABILITY_GAP_RE
from probos.cognitive.swe_harness import tools as swe_tools
from probos.cognitive.swe_harness.tools import EditFileTool, ReadFileTool, WriteFileTool
from probos.tools.protocol import ToolPermission, ToolResult, is_caller_input_error
from tests.test_ad1240_tool_result_delivery import (
    _AGENT_ID, _FakeLLM, _RawTool, _arm_dispatch_runtime, _done, _environment, _last_result, _started, _turn,
)
from tests.test_bf948_list_files_read_policy import SECRET_NAME, _list, _runtime, _scene

_READ_NEXT = (
    "Do not repeat this call with the same path: read another file, or say in your reply which file you needed."
)
_LIST_NEXT = "Do not repeat this call with the same path: list another directory."
_WRITE_NEXT = (
    "Do not repeat this call: leave this file as it is, go on with the rest of your task, "
    "and say in your reply what change you wanted."
)
_STANDING_ORDERS_NEXT = "Do not repeat this call for it: say in your reply which file you needed."
_RULE = "RULE-TEXT-1361"
_RULES = ("constitution_write_refusal", "captain_document_write_refusal", "protected_write_refusal")
# A tool id as the model sees it: lower-case words joined by underscores.
_TOOL_NAME = re.compile(r"\b[a-z]+(?:_[a-z]+)+\b")

# Each sentence and the tools whose refusal ends with it.
_REFUSED_BY = {
    _READ_NEXT: ("read_file", "codebase_read_source"),  # BF-1127 (#2251): the second reader's refusal ends with it too
    _LIST_NEXT: ("list_files",),
    _WRITE_NEXT: ("write_file", "edit_file", "apply_patch"),  # AD-1332 S1 (#1535): its refusals end with it too
    _STANDING_ORDERS_NEXT: ("standing_orders_lookup",),
}

# The census (contract section 3): ToolResult and RecoveryFailureToolResult calls with an ``error`` keyword, per tool
# class, on 9f43697f. AD-1361 changes texts, never the number of returns.
_ERROR_RETURNS = {
    "ReadFileTool": 5, "ListFilesTool": 5, "CodebaseQueryTool": 3, "CodebaseFindCallersTool": 3,
    "CodebaseFindTestsTool": 3, "CodebaseGetImportsTool": 3,
    "CodebaseReadSourceTool": 5,  # BF-1127 (#2251): 4 before; the read policy's refusal has its own return, with the read sentence
    "StandingOrdersLookupTool": 5, "SystemSelfModelTool": 1, "WriteFileTool": 6, "EditFileTool": 7,
    "RunCommandTool": 4,
    # AD-1332 S1 (#1535): an undeclared parameter, a non-text patch and the five engine outcomes are input errors
    # (apply_patch_invalid:), refusals that end with the write sentence (apply_patch refused:) or failures; one refusal
    # is the strict route's.
    "ApplyPatchTool": 8,
}


@pytest.mark.asyncio
@pytest.mark.parametrize("tool_id", ["read_file", "list_files"])
async def test_read_and_list_refusals_name_the_next_action(tmp_path: Path, tool_id: str) -> None:
    """The policy's refusal keeps BF-948's mark and its reason, then names the next action."""
    scene = _scene(tmp_path)
    if tool_id == "read_file":
        result = await ReadFileTool(_runtime(scene, read_roots=[scene.allowed])).invoke(
            {"path": str(scene.outside / SECRET_NAME)},
        )
        base, sentence = "read_file refused: path is outside every readable root", _READ_NEXT
    else:
        result = await _list(scene, [scene.allowed], "*", str(scene.outside))
        base, sentence = "list_files refused: path is outside every readable root", _LIST_NEXT
    assert result.output is None and (result.error or "").startswith(base)  # premise: the policy refused
    assert result.error == f"{base}. {sentence}"
    assert is_caller_input_error(tool_id, result.error)  # the mark is kept, so both fault detectors still skip it


@pytest.mark.asyncio
@pytest.mark.parametrize("rule", _RULES)
@pytest.mark.parametrize("tool_id", ["write_file", "edit_file"])
async def test_write_refusals_name_the_next_action(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tool_id: str, rule: str,
) -> None:
    """Each write rule as the tool returns it: the tool's policy mark (BF-975 for the Captain-document rule, BF-1127 for
    the other two), the rule's text, then the next action. The target is a temporary file, so nothing outside
    ``tmp_path`` could be written even if a refusal were lost."""
    for name in _RULES:
        monkeypatch.setattr(swe_tools, name, (lambda *_a, **_k: _RULE) if name == rule else (lambda *_a, **_k: None))
    target = tmp_path / "target.txt"
    target.write_text("old", encoding="utf-8")
    tool = WriteFileTool(SimpleNamespace()) if tool_id == "write_file" else EditFileTool(SimpleNamespace())
    params = (
        {"path": str(target), "content": "new"} if tool_id == "write_file"
        else {"path": str(target), "old_text": "old", "new_text": "new"}
    )
    result = await tool.invoke(params)
    base = f"{tool_id} refused: {_RULE}"  # BF-1127 (#2251): every rule's; this line expected two of the three unmarked
    assert (result.error or "").startswith(base)  # premise: that rule refused
    assert result.error == f"{base}. {_WRITE_NEXT}"
    assert target.read_text(encoding="utf-8") == "old"


def test_the_standing_orders_denial_and_the_sentences_are_pinned() -> None:
    """BF-910's tests prove the tool returns ``_STANDING_ORDERS_DENIED`` for a refused read; this pins its text and the
    three sentences the other refusals append."""
    assert swe_tools._STANDING_ORDERS_DENIED == (
        "standing_orders_lookup: that standing-orders file is not readable on this vessel. " + _STANDING_ORDERS_NEXT
    )
    assert (swe_tools._READ_REFUSAL_NEXT, swe_tools._LIST_REFUSAL_NEXT, swe_tools._WRITE_REFUSAL_NEXT) == (
        _READ_NEXT, _LIST_NEXT, _WRITE_NEXT,
    )


def test_each_next_action_reads_as_no_gap_and_names_only_tools_the_refused_agent_has() -> None:
    """No sentence reads as a capability gap, and none names a tool but the one refused. That tool ran, so the agent
    was offered it; any other may be outside the offer (AD-1240 offers read_file alone as the recovery reader,
    which U6 measures through the executor)."""
    assert _TOOL_NAME.findall("or use list_files to see") == ["list_files"]  # positive control: the scan finds a name
    for sentence, refused_by in _REFUSED_BY.items():
        assert _CAPABILITY_GAP_RE.search(sentence) is None, sentence
        named = set(_TOOL_NAME.findall(sentence))
        for tool_id in refused_by:
            assert named <= {tool_id}, (sentence, tool_id)


@pytest.mark.asyncio
async def test_the_read_refusal_names_no_tool_outside_the_recovery_offer(tmp_path: Path) -> None:
    """The read refusal as the model receives it, against the offer of the request it arrives in. An agent granted
    only another tool, whose result was offloaded, is offered read_file alone as the recovery reader (AD-1240); a
    tool the refusal named outside that offer would be refused unrun (BF-965)."""
    owned = tmp_path / "owned"
    owned.mkdir()
    runtime, _, _ = _environment(owned)
    _arm_dispatch_runtime(runtime, owned, structured=True)
    runtime.tool_registry.register(_RawTool(ToolResult(output="synthetic row\n" * 1300)))
    await runtime.tool_permission_store.issue_grant(_AGENT_ID, "fixture_result", ToolPermission.READ)
    grants = runtime.tool_permission_store.get_active_grants_sync(_AGENT_ID)
    assert [grant.tool_id for grant in grants] == ["fixture_result"]  # premise: one grant and no restriction
    assert not any(grant.is_restriction for grant in grants)
    outside = tmp_path / "fixture.txt"  # beside, not under, the one readable root
    outside.write_bytes(b"synthetic only")
    model = _FakeLLM([
        _turn("fixture_result"),
        _turn("read_file", _call_id="policy-read", path=str(outside), offset=0, limit=1),
        _done(),
    ])
    async with _started(runtime):
        result = await WorkItemAgenticExecutor(llm_client=model).run(
            agent_id=_AGENT_ID, instructions="Synthetic fixture.", task_text="Read the synthetic result.",
            runtime=runtime, department="engineering", rank="lieutenant", max_iterations=4,
        )
    assert result.stopped_reason == "complete" and len(model.requests) == 3
    offers = [{definition["function"]["name"] for definition in request.tools} for request in model.requests]
    # premise: read_file arrives as the recovery reader, without list_files
    assert "read_file" not in offers[0] and "read_file" in offers[1] and "list_files" not in offers[2]
    refusal = _last_result(model.requests[2])
    assert refusal.startswith("read_file refused: path is outside every readable root. ")  # premise: policy refused
    named = set(_TOOL_NAME.findall(refusal))
    assert "read_file" in named  # positive control: the scan finds the refused tool's own name
    assert named <= offers[2], sorted(named - offers[2])
    assert refusal == f"read_file refused: path is outside every readable root. {_READ_NEXT}"


def test_every_error_return_in_the_native_tools_is_counted() -> None:
    """The census: an error return added to or removed from a native tool class is classified under AD-1361's
    convention (a refusal names the nearest action this agent has) before this table changes."""
    tree = ast.parse(Path(swe_tools.__file__).read_text(encoding="utf-8"))
    counts: dict[str, int] = {}
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        found = sum(
            1 for call in ast.walk(node)
            if isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
            and call.func.id in ("ToolResult", "RecoveryFailureToolResult")
            and any(keyword.arg == "error" for keyword in call.keywords)
        )
        if found:
            counts[node.name] = found
    assert sum(counts.values()) > 0, "premise: the census found the native tools' error returns"
    assert counts == _ERROR_RETURNS, "classify the added or removed error return under AD-1361, then update the table"
