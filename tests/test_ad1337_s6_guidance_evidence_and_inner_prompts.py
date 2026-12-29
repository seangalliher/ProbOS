"""AD-1337 S6 (#1820, #1754): a known value is masked in four texts that are not tool output.

They are repository guidance, a delegation's evidence, a page section for ``read_page``'s own model, and a Ward Room
record for the chain's COMPOSE prompt. Real masker, renderer, agentic loop, registry, executor, page reader and query
handler. The models, the Copilot SDK and the page fetch are stand-ins, and so is the Ward Room service, except where
the asked reference is tested.

Does not prove: a live run, or a value that a read limit split before the text got here.
"""

from __future__ import annotations

import html
import json
import logging
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.agents.utility.web_agents import FetchOutcome, PageReaderAgent
from probos.cognitive.builder import BuildSpec
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskType
from probos.cognitive.sub_tasks.compose import _build_user_prompt
from probos.cognitive.sub_tasks.query import QueryHandler, _query_ward_room_lookup
from probos.cognitive.swe_harness.agentic_loop import AgenticLoop, format_tool_result_content
from probos.cognitive.swe_harness.render_masking import RenderMask
from probos.cognitive.swe_harness.tool_call import DelegatedToolCallResult, with_result_delivery
from probos.execution.workspace_results import ResultDelivery
from probos.knowledge.claims import FindingClaim
from probos.repository_instructions import (
    INSTRUCTIONS_WITHHELD,
    InstructionObservation,
    append_repository_instructions,
    discover_repository_instructions,
    render_repository_instructions,
)
from probos.security import secret_masking
from probos.security.secret_masking import (
    MASKING_FAILED_TEXT,
    KeptRouteText,
    SecretMasker,
    SecretRegistry,
    secret_forms,
)
from probos.tools.delegation_evidence import (
    MESSAGE_OMISSION_MARKER,
    DelegatedToolResult,
    DelegationEvidence,
    DelegationEvidenceCollector,
    evidence_frame,
)
from probos.tools.executor import ToolExecutor
from probos.tools.protocol import ToolResult
from probos.utils.html_text import html_to_text
from probos.ward_room.lookup import (
    KIND_POST,
    KIND_THREAD,
    LOOKUP_AMBIGUOUS,
    LOOKUP_FOUND,
    LOOKUP_INVALID_REF,
    SOURCE_LIVE,
    LookupCandidate,
    LookupMatch,
    LookupPost,
    LookupResult,
    render_lookup,
)
from probos.ward_room.service import WardRoomService
from tests.test_ad1191_delegated_evidence import _publication
from tests.test_ad1200_repository_instruction_wire import _guidance, _instruction_frames, _repo, _runtime
from tests.test_ad1240_tool_result_delivery import _done, _FakeLLM, _last_result, _RawTool, _turn
from tests.test_ad1337_render_seam import _raise_values, _real_masker, _registered
from tests.test_ad1337_secret_masking import _masker, _no_builtin_env, _store  # noqa: F401 -- _no_builtin_env is autouse
from tests.test_ad1347_s4_chain_lookup import _SPEC, FORGE, UNAVAILABLE, _agent, _observation
from tests.test_bf889_read_page_sections import _agent as _reader
from tests.test_bf889_read_page_sections import _read

#: It holds characters that the guidance renderer (&, <), JSON (") and HTML (all three) write in another way.
VALUE = 'tok&R5<x8"Wm2Qz6Lp4'
#: The same, for a path.
DIR_VALUE = "dir-S6r8Wm2Qz6Lp4Nx9"
RUN_VALUE = "run-S6v8Wm2Qz6Lp4Nx9"
#: One that is also a well-formed Ward Room id prefix.
HEX_VALUE = "5ec2e7c0ffee4a1b9d3f6a8b7c2d1e0f"
PLACEHOLDER = "<secret:github>"
BASE = "fixture governance"
REF = "ab000001"
_ROUTE = "repository_instructions"


def _clean(text: str) -> None:
    """No form of VALUE, and neither part of a VALUE that was cut after five characters, stands in ``text``."""
    assert [form for form in (*secret_forms(VALUE), VALUE[:5], VALUE[5:]) if form in text] == []


def _logged(caplog: pytest.LogCaptureFixture, route: str) -> list[str]:
    """The route's WARNINGs; ``probos.security.secret_masking`` writes them."""
    return [r.getMessage() for r in caplog.records if f"route={route} " in r.getMessage()]


def _masking_errors(caplog: pytest.LogCaptureFixture) -> int:
    return len([r for r in caplog.records if r.name == secret_masking.__name__ and r.levelno == logging.ERROR])


def _append(masker: SecretMasker | None, observation: InstructionObservation) -> str:
    return append_repository_instructions(BASE, observation, KeptRouteText(masker, route=_ROUTE))


def _observed(repo: Path, text: str) -> InstructionObservation:
    _guidance(repo, "AGENTS.md", text)
    return discover_repository_instructions(repo)


# --- repository guidance: the renderer ---------------------------------------------------------------------------


def test_guidance_is_masked_whole_before_the_cut_and_the_escape(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    repo, _source = _repo(tmp_path)
    deep = repo / "a" / "b" / "c" / "d"
    for directory in ("", "a/", "a/b/", "a/b/c/", "a/b/c/d/"):
        _guidance(repo, f"{directory}AGENTS.md", VALUE * 400)
    observation = discover_repository_instructions(deep)

    plain = _instruction_frames(append_repository_instructions(BASE, observation))
    with caplog.at_level(logging.WARNING):
        prompt = _append(_real_masker(tmp_path, github=VALUE), observation)

    frames = _instruction_frames(prompt)
    assert len(plain) == len(frames) == 5
    assert {"prefix", "complete"} >= {frame["delivery"] for frame in frames}
    assert "prefix" in {frame["delivery"] for frame in frames}, "premise: the byte bound cut a source"
    for frame in plain:
        assert frame["content"] == (VALUE * 400)[: len(frame["content"])]
    for frame in frames:
        assert frame["content"] == (PLACEHOLDER * 400)[: len(frame["content"])]
    _clean(prompt)
    assert "R5\\u003cx8" not in prompt, "the renderer's own spelling of the value"
    assert _logged(caplog, _ROUTE) == [f"AD-1337: route={_ROUTE} masked names=['github']"]


def test_a_path_in_the_guidance_is_masked(tmp_path: Path) -> None:
    repo, _source = _repo(tmp_path)
    _guidance(repo, f"{DIR_VALUE}/AGENTS.md", "plain rules")
    observation = discover_repository_instructions(
        repo / DIR_VALUE, target_paths=[str(tmp_path / "elsewhere" / DIR_VALUE)],
    )
    assert DIR_VALUE in render_repository_instructions(observation)

    prompt = _append(_real_masker(tmp_path, path=DIR_VALUE), observation)

    assert DIR_VALUE not in prompt
    [frame] = _instruction_frames(prompt)
    assert frame["content"] == "plain rules"
    assert frame["scope"].endswith("<secret:path>") and "<secret:path>" in frame["source"]
    [notice] = [line for line in prompt.splitlines() if line.startswith("Scope notice ")]
    assert json.loads(notice.removeprefix("Scope notice "))["scope"].endswith("<secret:path>")


@pytest.mark.parametrize("known", [False, True], ids=["no-masker", "no-match"])
def test_guidance_without_a_known_value_is_unchanged(tmp_path: Path, known: bool) -> None:
    repo, _source = _repo(tmp_path)
    observation = _observed(repo, "Keep <tags> & quotes.\n" * 20)
    masker = _real_masker(tmp_path, github=VALUE) if known else None
    assert _append(masker, observation) == BASE + render_repository_instructions(observation)
    assert _append(masker, InstructionObservation()) == BASE


def test_a_failed_pass_withholds_the_guidance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    repo, _source = _repo(tmp_path)
    observation = _observed(repo, f"the key is {VALUE}")
    kept = KeptRouteText(_real_masker(tmp_path, github=VALUE), route=_ROUTE)
    with monkeypatch.context() as broken, caplog.at_level(logging.WARNING):
        broken.setattr(secret_masking, "masked_credential_values", _raise_values)
        assert append_repository_instructions(BASE, observation, kept) == BASE + INSTRUCTIONS_WITHHELD
        assert append_repository_instructions(BASE, InstructionObservation(), kept) == BASE
    assert _masking_errors(caplog) == 1
    assert [message for message in _logged(caplog, _ROUTE) if "failed" in message] == _logged(caplog, _ROUTE)
    assert len(_logged(caplog, _ROUTE)) == 1
    _clean(caplog.text)

    [frame] = _instruction_frames(append_repository_instructions(BASE, observation, kept))
    assert frame["content"] == f"the key is {PLACEHOLDER}", "the failed answer was not kept"


def test_the_masker_says_when_its_known_values_change(tmp_path: Path) -> None:
    registry = SecretRegistry()
    masker = _masker(_store(tmp_path / "store", {"github": VALUE}), registry=registry)
    first = masker.values_revision()
    masker.mask_text(f"the key is {VALUE}")
    assert masker.values_revision() is first

    handle = registry.register("run:key", RUN_VALUE)
    second = masker.values_revision()
    assert second is not first and masker.values_revision() is second

    handle.release()
    assert masker.values_revision() is not second


# --- repository guidance: the two callers ------------------------------------------------------------------------


def _counted(masker: SecretMasker, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Every text the masker is asked to mask from now on."""
    seen: list[str] = []
    real = masker.mask_text

    def count(text: str) -> Any:
        seen.append(text)
        return real(text)

    monkeypatch.setattr(masker, "mask_text", count)
    return seen


async def _guided_run(tool: Any, masker: SecretMasker, observation: InstructionObservation) -> list[str]:
    """The guidance that each of four model requests carried: three tool turns, then the answer."""
    registry, definition = _registered(tool)
    llm = _FakeLLM([*(_turn(_call_id=f"call-{index}") for index in range(3)), _done()])
    loop = AgenticLoop(
        llm_client=llm, tool_executor=ToolExecutor(registry=registry, secret_masker=masker), max_iterations=6,
        structured_tool_messages=True,
    )
    loop.secret_masker = masker
    result = await loop.run(
        system_prompt=BASE, user_message="fixture task", tools=[definition],
        context={"agent_id": "fixture-agent"}, repository_instructions=observation,
    )
    assert result.stopped_reason == "complete" and len(llm.requests) == 4
    frames = [_instruction_frames(request.system_prompt) for request in llm.requests]
    return [frame["content"] for [frame] in frames]


async def test_unchanged_guidance_is_masked_once_in_a_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Counts passes over the guidance text only: one in four requests. The run's other texts have their own passes."""
    repo, _source = _repo(tmp_path)
    observation = _observed(repo, f"GUIDE {VALUE}")
    masker = _real_masker(tmp_path, github=VALUE)
    seen = _counted(masker, monkeypatch)

    shown = await _guided_run(_RawTool(ToolResult(output="ok")), masker, observation)

    assert shown == [f"GUIDE {PLACEHOLDER}"] * 4
    assert len([text for text in seen if "GUIDE" in text]) == 1


class _HandsOver(_RawTool):
    """A tool whose first call registers a value for the run, as a session that is handed one does."""

    def __init__(self, registry: SecretRegistry) -> None:
        super().__init__(ToolResult(output="ok"))
        self._registry = registry

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        if not self.calls:
            self._registry.register("run:key", RUN_VALUE)
        return await super().invoke(params, context)


async def test_a_value_that_becomes_known_is_masked_from_the_next_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Counts passes over the guidance text only: a second one when the known values change."""
    repo, _source = _repo(tmp_path)
    observation = _observed(repo, f"GUIDE {RUN_VALUE}")
    registry = SecretRegistry()
    masker = _masker(_store(tmp_path / "store", {"github": VALUE}), registry=registry)
    seen = _counted(masker, monkeypatch)

    shown = await _guided_run(_HandsOver(registry), masker, observation)

    assert shown == [f"GUIDE {RUN_VALUE}", *["GUIDE <secret:run:key>"] * 3]
    assert len([text for text in seen if "GUIDE" in text]) == 2


@pytest.mark.parametrize("masked", [True, False], ids=["masked", "no-masker"])
async def test_the_copilot_session_gets_masked_guidance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, masked: bool,
) -> None:
    from probos.cognitive import copilot_adapter as sdk

    repo, _source = _repo(tmp_path)
    _guidance(repo, "AGENTS.md", f"the key is {VALUE}")
    runtime = _runtime(tmp_path)
    runtime.secret_masker = _real_masker(tmp_path / "masker", github=VALUE) if masked else None
    configs: list[dict[str, Any]] = []

    class _Session:
        async def send_and_wait(self, prompt: dict[str, str], *, timeout: float) -> None:
            return None

        async def get_messages(self) -> list[Any]:
            return []

        async def disconnect(self) -> None:
            return None

    class _Client:
        def __init__(self, options: dict[str, Any]) -> None:
            return None

        async def start(self) -> None:
            return None

        async def create_session(self, config: dict[str, Any]) -> _Session:
            configs.append(config)
            return _Session()

        async def stop(self) -> None:
            return None

    monkeypatch.setattr(sdk, "_SDK_AVAILABLE", True)
    monkeypatch.setattr(sdk, "CopilotClient", _Client, raising=False)
    monkeypatch.setattr(sdk, "PermissionHandler", SimpleNamespace(approve_all=object()), raising=False)
    monkeypatch.setattr(sdk, "SessionEventType", SimpleNamespace(ASSISTANT_MESSAGE="assistant"), raising=False)
    monkeypatch.setattr(sdk, "Tool", lambda **kwargs: SimpleNamespace(**kwargs), raising=False)
    adapter = sdk.CopilotBuilderAdapter(cwd=str(repo), runtime=runtime)
    await adapter.start()
    try:
        await adapter.execute(
            BuildSpec(title="Fixture", description="No change.", target_files=["src/widget.py"]),
            {"src/widget.py": "alpha\nbeta\n"},
        )
    finally:
        await adapter.stop()

    [config] = configs
    prompt = config["system_message"]["content"]
    assert [frame["content"] for frame in _instruction_frames(prompt)] == [
        f"the key is {PLACEHOLDER if masked else VALUE}",
    ]
    if masked:
        _clean(prompt)


# --- a delegation's evidence -------------------------------------------------------------------------------------


def _evidence(claim: str) -> DelegationEvidence:
    collector = DelegationEvidenceCollector(agent_id="delegate-1", thread_id="t")
    collector.observe_publication(_publication(claim=FindingClaim(title="Finding", claim=claim, basis="read")))
    return collector.finish(status="completed")


def _delegated(evidence: DelegationEvidence) -> DelegatedToolCallResult:
    return DelegatedToolCallResult(id="call-1", output="answer", evidence=evidence)


@pytest.mark.parametrize("structured", [True, False], ids=["structured", "flat"])
async def test_a_findings_text_is_masked_in_both_message_shapes(
    tmp_path: Path, structured: bool, caplog: pytest.LogCaptureFixture,
) -> None:
    evidence = _evidence(f"the key is {VALUE}")
    registry, definition = _registered(_RawTool(DelegatedToolResult(output="answer", evidence=evidence)))
    masker = _real_masker(tmp_path, github=VALUE)
    llm = _FakeLLM([_turn(), _done()])
    loop = AgenticLoop(
        llm_client=llm, tool_executor=ToolExecutor(registry=registry, secret_masker=masker), max_iterations=3,
        structured_tool_messages=structured,
    )
    loop.secret_masker = masker

    with caplog.at_level(logging.WARNING):
        await loop.run(
            system_prompt=BASE, user_message="fixture task", tools=[definition], context={"agent_id": "fixture-agent"},
        )

    shown = _last_result(llm.requests[1])
    _clean(shown)
    first, rest = shown.split("\n", 1)
    [claim] = json.loads(first)["evidence"]["claims"]
    assert claim["core"]["claim"] == f"the key is {PLACEHOLDER}"
    assert claim["claim_id"] == evidence.claims[0].claim_id
    assert rest == "answer"
    assert _logged(caplog, "delegation_evidence") == [
        "AD-1337: route=delegation_evidence masked names=['github']",
    ]


@pytest.mark.parametrize("known", [False, True], ids=["no-masker", "no-match"])
def test_evidence_without_a_known_value_is_unchanged(tmp_path: Path, known: bool) -> None:
    evidence = _evidence("the reading is <40> & rising")
    masker = _real_masker(tmp_path, github=VALUE) if known else None
    for max_chars in (0, 6000):
        shown = format_tool_result_content(_delegated(evidence), max_chars=max_chars, masker=masker)
        assert shown == evidence_frame(evidence) + "answer"


def test_a_masked_frame_that_no_longer_fits_becomes_the_marker(tmp_path: Path) -> None:
    value, name = "abcd1234", "n" * 64  # the placeholder is nine times as long
    evidence = _evidence(" ".join([value] * 20))
    frame = evidence_frame(evidence)
    max_chars = 2 * len(frame) + 2
    masker = _real_masker(tmp_path, **{name: value})

    plain = format_tool_result_content(_delegated(evidence), max_chars=max_chars)
    shown = format_tool_result_content(_delegated(evidence), max_chars=max_chars, masker=masker)

    assert plain == frame + "answer", "premise: the frame fits half of the bound"
    assert shown == MESSAGE_OMISSION_MARKER + "\nanswer"


def test_a_failed_pass_withholds_the_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    masker = _real_masker(tmp_path, github=VALUE)
    monkeypatch.setattr(secret_masking, "masked_credential_values", _raise_values)
    with caplog.at_level(logging.WARNING):
        shown = format_tool_result_content(_delegated(_evidence(f"the key is {VALUE}")), masker=masker)
    assert shown == f"{MASKING_FAILED_TEXT}\nanswer"
    assert _masking_errors(caplog) == 1 and len(_logged(caplog, "delegation_evidence")) == 1
    _clean(caplog.text)


async def test_a_withheld_delivery_shows_masked_evidence(tmp_path: Path) -> None:
    masker = _real_masker(tmp_path, github=VALUE)
    delivered = with_result_delivery(
        _delegated(_evidence(f"the key is {VALUE}")), ResultDelivery("workspace", f"a frame that holds {VALUE}"),
    )
    held = await RenderMask(masker).final(
        delivered, emit_fn=None, tool_name="fixture_result", strict=False, correlation=None,
    )
    shown = format_tool_result_content(held, masker=masker)
    assert f"the key is {PLACEHOLDER}" in shown and shown.endswith(f"\n{MASKING_FAILED_TEXT}")
    _clean(shown)


# --- read_page ---------------------------------------------------------------------------------------------------

_LEAD = "x" * 7995  # the first section ends five characters into the value
_TAIL = " tail" * 10
_PAGE = f"<html><body><p>{_LEAD}{html.escape(VALUE)}{_TAIL}</p></body></html>"


@pytest.mark.parametrize("masked", [True, False], ids=["masked", "no-masker"])
async def test_a_page_is_masked_before_its_section_is_cut(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, masked: bool, caplog: pytest.LogCaptureFixture,
) -> None:
    assert html_to_text(_PAGE) == _LEAD + VALUE + _TAIL, "premise: the page's text holds the value"
    agent = _reader(PageReaderAgent, monkeypatch, FetchOutcome(body=_PAGE, status_code=200))
    agent._runtime.secret_masker = _real_masker(tmp_path, github=VALUE) if masked else None
    word = PLACEHOLDER if masked else VALUE

    with caplog.at_level(logging.WARNING):
        first, first_result = await _read(agent, url="https://s6.example/page")
        later, later_result = await _read(agent, url="https://s6.example/page", offset=8000)

    total = len(_LEAD + word + _TAIL)
    assert first_result["success"] and later_result["success"]
    assert first["fetched_content"].startswith(f"{_LEAD}{word[:5]}\n\n[Note: this is one section")
    assert later["fetched_content"].startswith(f"{word[5:]}{_TAIL}\n\n[Note: this is one section")
    assert f"characters 0 to 8000 of {total} " in first_result["result"]
    assert f"characters 8000 to {total} of {total} " in later_result["result"]
    prompts = "\n".join(agent._llm_client.prompts)
    assert _LEAD in prompts and _TAIL in prompts
    if masked:
        _clean(prompts)
    assert len(_logged(caplog, "read_page")) == (2 if masked else 0)


async def test_a_failed_pass_makes_no_reader_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    agent = _reader(PageReaderAgent, monkeypatch, FetchOutcome(body=_PAGE, status_code=200))
    agent._runtime.secret_masker = _real_masker(tmp_path, github=VALUE)
    monkeypatch.setattr(secret_masking, "masked_credential_values", _raise_values)
    with caplog.at_level(logging.WARNING):
        _obs, result = await _read(agent, url="https://s6.example/page")
    assert result == {
        "success": False, "error": "no page was read: the page text was withheld because secret masking failed",
    }
    assert agent._llm_client.prompts == []
    assert _masking_errors(caplog) == 1 and len(_logged(caplog, "read_page")) == 1


# --- ward_room_lookup --------------------------------------------------------------------------------------------


class _WardRoom:
    def __init__(self, result: LookupResult) -> None:
        self._result = result

    async def lookup_record(self, requester_id: str, ref: str) -> LookupResult:
        return self._result


def _match(kind: str, *, title: str = "Coolant audit", body: str = "The audit.", post: str = "") -> LookupMatch:
    posts = (LookupPost(f"{REF}-0000-4000-8000-00000000000a", FORGE, "Forge", post, 0.0),) if post else ()
    return LookupMatch(
        LookupCandidate(
            kind=kind, source=SOURCE_LIVE, thread_id=f"{REF}-0000-4000-8000-00000000000b", channel_id="c1", title=title,
            author_id=FORGE, author_callsign="Forge", body=body, created_at=0.0, posts=posts,
            participants=frozenset({FORGE}), post_count=len(posts),
            matched_post_id=posts[0].post_id if kind == KIND_POST else "",
        ),
        "engineering",
    )


def _found(match: LookupMatch) -> LookupResult:
    return LookupResult(LOOKUP_FOUND, REF, (match,))


def _ship(result: LookupResult, masker: SecretMasker | None) -> SimpleNamespace:
    return SimpleNamespace(ward_room=_WardRoom(result), secret_masker=masker)


async def _looked_up(result: LookupResult, masker: SecretMasker | None, offset: int = 0) -> dict[str, Any]:
    return await _query_ward_room_lookup(
        _ship(result, masker), _SPEC,
        {"_agent_id": FORGE, "ward_room_lookup_ref": REF, "ward_room_lookup_offset": offset},
    )


_LONG = "x" * 3995 + VALUE + "y" * 60  # the first section ends five characters into the value
_LATER = f"{PLACEHOLDER[5:]}{'y' * 60}"


@pytest.mark.parametrize(
    ("match", "offset", "expected"),
    [
        (_match(KIND_POST, post=_LONG), 0, f"of 4070 of this post. More|{'x' * 3995}{PLACEHOLDER[:5]}"),
        (_match(KIND_POST, post=_LONG), 4000, f"4000 to 4070 of 4070 of this post|{_LATER}"),
        (_match(KIND_THREAD, body=_LONG), 0, f"of 4070 of this thread's|{'x' * 3995}{PLACEHOLDER[:5]}"),
        (_match(KIND_THREAD, post="x" * 390 + VALUE + "y" * 60), 0, f"1 replies:|{'x' * 390}{PLACEHOLDER[:7]}..."),
    ],
    ids=["post", "post-later", "opening", "reply"],
)
async def test_a_looked_up_record_is_masked_before_it_is_cut(
    tmp_path: Path, match: LookupMatch, offset: int, expected: str, caplog: pytest.LogCaptureFixture,
) -> None:
    runtime = _ship(_found(match), _real_masker(tmp_path, github=VALUE))
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, QueryHandler(runtime))
    triage = [SubTaskResult(
        sub_task_type=SubTaskType.ANALYZE, name="analyze-thread", success=True,
        result={
            "intended_actions": ["ward_room_reply", "ward_room_lookup"], "ward_room_lookup_ref": REF,
            "ward_room_lookup_offset": offset,
        },
    )]
    observation = {**_observation("live-thread"), "_agent_id": FORGE}

    with caplog.at_level(logging.WARNING):
        await _agent(executor)._maybe_dispatch_ward_room_lookup(triage, observation)

    assert observation["_ward_room_lookup_outcome"] == LOOKUP_FOUND
    prompt = _build_user_prompt(observation, triage)  # what COMPOSE sends its model
    for part in expected.split("|"):
        assert part in prompt
    _clean(prompt)
    assert _logged(caplog, "ward_room_lookup") == ["AD-1337: route=ward_room_lookup masked names=['github']"]


async def test_the_titles_of_an_ambiguous_lookup_are_masked(tmp_path: Path) -> None:
    match = _match(KIND_THREAD, title="t" * 70 + VALUE)
    answer = await _looked_up(
        LookupResult(LOOKUP_AMBIGUOUS, REF, (match, match)), _real_masker(tmp_path, github=VALUE),
    )
    assert answer["ward_room_lookup"].count(f"{'t' * 70}{PLACEHOLDER[:7]}...") == 2
    _clean(answer["ward_room_lookup"])


@pytest.mark.parametrize(
    ("value", "asked", "expected"),
    [
        (VALUE, "x" * 30 + VALUE, f"'{'x' * 30}{PLACEHOLDER[:7]}...' is not a Ward Room id"),
        (HEX_VALUE, HEX_VALUE, f"with id {PLACEHOLDER} that you can see"),
        (HEX_VALUE, HEX_VALUE.upper(), f"with id {PLACEHOLDER} that you can see"),
    ],
    ids=["cut", "well-formed", "other-case"],
)
async def test_the_asked_reference_is_masked_in_the_answer(
    tmp_path: Path, value: str, asked: str, expected: str,
) -> None:
    """The real Ward Room checks, cuts and looks up the reference as asked; the answer repeats it masked.

    "With id" is the answer for a well-formed reference, so that one was looked up as it was, not as a placeholder.
    """
    started = WardRoomService(db_path=str(tmp_path / "wr.db"))
    await started.start()
    try:
        answer = await _query_ward_room_lookup(
            SimpleNamespace(ward_room=started, secret_masker=_real_masker(tmp_path, github=value)), _SPEC,
            {"_agent_id": FORGE, "ward_room_lookup_ref": asked},
        )
    finally:
        await started.stop()
    prompt = _build_user_prompt({"_ward_room_lookup_context": answer["ward_room_lookup"]}, [])  # COMPOSE's
    assert expected in prompt
    assert value[:5] not in prompt


async def test_an_author_id_is_masked_before_it_is_shortened(tmp_path: Path) -> None:
    match = _match(KIND_THREAD, post="The reply.")
    record = match.candidate
    posts = tuple(replace(post, author_id=VALUE, author_callsign="") for post in record.posts)
    match = replace(match, candidate=replace(record, author_id=VALUE, author_callsign="", posts=posts))
    text = (await _looked_up(_found(match), _real_masker(tmp_path, github=VALUE)))["ward_room_lookup"]
    assert f"Opened by {PLACEHOLDER[:8]} at " in text
    assert f"- [{REF}] {PLACEHOLDER[:8]} at " in text
    _clean(text)


async def test_a_lookup_without_a_masker_is_unchanged() -> None:
    result = _found(_match(KIND_POST, post=_LONG))
    for offset in (0, 4000):
        assert await _looked_up(result, None, offset) == {
            "ward_room_lookup": render_lookup(result, offset), "ward_room_lookup_outcome": LOOKUP_FOUND,
        }


@pytest.mark.parametrize(
    "result",
    [_found(_match(KIND_POST, post=_LONG)), LookupResult(LOOKUP_INVALID_REF, VALUE)],
    ids=["record", "reference"],
)
async def test_a_failed_pass_makes_the_lookup_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, result: LookupResult,
) -> None:
    masker = _real_masker(tmp_path, github=VALUE)
    monkeypatch.setattr(secret_masking, "masked_credential_values", _raise_values)
    with caplog.at_level(logging.WARNING):
        answer = await _looked_up(result, masker)
    assert answer == {"ward_room_lookup": UNAVAILABLE, "ward_room_lookup_outcome": "unavailable"}
    assert _masking_errors(caplog) == 1 and len(_logged(caplog, "ward_room_lookup")) == 1
