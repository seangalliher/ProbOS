"""BF-1139 (#1754): ``read_record`` and ``recall_artifact`` mask their whole text before they cut a section of it.

The executor masks what a tool returns. When the tool had cut first, a known value across a section's edge reached the
model in two halves, and a placeholder longer than its value made the loop drop text between two stated offsets.

- T1 to T4 drive the real agentic loop with a scripted model that follows each stated offset to the end.
- T5 to T11, T15 and T17 call the real tools, most of them through a real registry, masker and executor.
- T12 is the helper, T13 a real boot, T14 and T16 the producer seam alone, T18 its check of the labels.

Every value is made up, every store is under ``tmp_path`` and nothing reaches the network.
"""

from __future__ import annotations

import ast
import inspect
import json
import re
import threading
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any, NamedTuple

import pytest

from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor
from probos.cognitive.llm_client import LLMResponse, MockLLMClient
from probos.cognitive.swe_harness.result_offload import DeliveryContext, prepare_result
from probos.cognitive.swe_harness.tool_call import (
    TextBlock,
    ToolCallRequest,
    ToolUseBlock,
    capture_tool_result,
    result_delivery,
)
from probos.config import AgenticLoopConfig, SystemConfig
from probos.credential_store import CredentialStore
from probos.runtime import ProbOSRuntime
from probos.security.secret_masking import (
    MASKING_FAILED_TEXT,
    EnvSecretSource,
    MaskOutcome,
    SecretMasker,
    SecretRegistry,
    secret_masker_of,
)
from probos.startup import communication as startup_communication
from probos.tools.executor import ToolExecutor, wire_secret_masked_event
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolResult, ToolType
from probos.tools.read_record_tool import PAST_END
from probos.tools.recall_artifact_tool import RecallArtifactTool
from probos.tools.registry import ToolRegistry
from tests import test_ad1240_tool_result_delivery as delivery_tests
from tests.test_ad1139_oracle_query_tool import _agentic_runtime
from tests.test_ad1226_recall_artifact import _seed
from tests.test_bf949_notebook_reader_identity import _store
from tests.test_bf1015_s1_read_record import _agents, _ontology

READER = "agent-ezri"
CONTEXT = {"agent_id": READER, "thread_id": ""}
RECORD_PATH = "notebooks/Ezri/probe.md"
TOOLS = ("read_record", "recall_artifact")

TOKEN = "Zq7kP9xW2mV5rT8nL3cB6yH1dF4gJ0sA" + "uE5wQ7zK"  # 40 characters, longer than its placeholder
LABEL = "env:SERVICE_TOKEN"
PLACEHOLDER = f"<secret:{LABEL}>"
SHORT = "reviewpw"  # 8 characters, shorter than its placeholder
WIDE = chr(0x1F9ED)  # one character, four bytes in UTF-8

_HEADER = re.compile(r"\[read_record: characters (\d+) to (\d+) of (\d+) of the record at ")


# -- the harness ---------------------------------------------------------------------------------------------------


class _Page(NamedTuple):
    text: str
    start: int
    total: int
    next_offset: int | None


def _page(tool_id: str, shown: Any) -> _Page:
    """What one answer says, from a tool's output or from the message the model was sent."""
    if tool_id == "read_record":
        found = _HEADER.search(shown)
        assert found is not None, shown[:300]
        start, end, total = (int(group) for group in found.groups())
        return _Page(shown.partition("\n\n")[2], start, total, end if end < total else None)
    page = shown if isinstance(shown, dict) else ast.literal_eval(shown[shown.index("{"): shown.rindex("}") + 1])
    return _Page(page["text"], page["offset"], page["total_chars"], page["next_offset"])


def _masker(tmp_path: Path, values: dict[str, str], **options: Any) -> SecretMasker:
    return SecretMasker(
        credential_store=CredentialStore(store_path=tmp_path / "secrets.json"), registry=SecretRegistry(),
        env_source=EnvSecretSource(values), **options,
    )


def _no_values() -> tuple[tuple[str, str], ...]:
    """A source of known values that cannot be read, so every pass fails."""
    raise RuntimeError("the values cannot be read")


def _register_reader(registry: ToolRegistry, runtime: Any, store: Any) -> None:
    """The production registration. A registration that takes no lookup gets none, so that a tree without the repair
    fails on what the model is shown and not on the call."""
    register = startup_communication._register_read_record_tool
    options: dict[str, Any] = {}
    if "secret_masker_fn" in inspect.signature(register).parameters:
        options["secret_masker_fn"] = lambda: secret_masker_of(runtime)
    register(
        tool_registry=registry, enabled=True, records_store=store, registry=_agents(), ontology=_ontology(), **options,
    )


async def _source(
    tool_id: str, tmp_path: Path, text: str,
) -> tuple[dict[str, Any], dict[str, Any], Callable[[ToolRegistry, Any], None]]:
    """``text`` stored where the tool reads it: what the runtime then holds, the call's arguments, the registration."""
    if tool_id == "read_record":
        store = await _store(tmp_path)
        await store.write_notebook("Ezri", "probe", text, department="medical")
        entry = await store.read_entry(RECORD_PATH, "Ezri", "medical")
        assert entry is not None and entry["content"] == text  # premise: stored unchanged
        return {}, {"path": RECORD_PATH}, lambda registry, runtime: _register_reader(registry, runtime, store)
    seeded, content_hash = await _seed(tmp_path, text, owner=READER)
    stored = await seeded.attachment_store.read(content_hash)
    assert bytes(stored).decode("utf-8") == text  # premise: stored unchanged
    holds = {
        "attachment_store": seeded.attachment_store,
        "artifact_store": seeded.artifact_store,
        "episodic_memory": seeded.episodic_memory,
    }
    return holds, {"ref": content_hash[:12]}, lambda registry, runtime: registry.register(
        RecallArtifactTool(runtime=runtime), provider="AD-1226", tags=["recall_artifact", "artifacts"],
    )


class _FollowTheOffsets:
    """A scripted model that calls one tool and then follows each offset it is told, to the end."""

    def __init__(self, tool_id: str, args: dict[str, Any]) -> None:
        self._tool_id = tool_id
        self._args = args
        self.calls = 0
        self.pages: list[_Page] = []

    async def complete(self, request: Any, **_kwargs: object) -> LLMResponse:
        self.calls += 1
        args = dict(self._args)
        if self.calls > 1:
            shown = [message["content"] for message in request.messages if message.get("role") == "tool"]
            assert len(shown) == self.calls - 1
            page = _page(self._tool_id, shown[-1])
            self.pages.append(page)
            if page.next_offset is None:
                return LLMResponse(content="read it all", tokens_used=1, content_blocks=[TextBlock(text="read it all")])
            args["offset"] = page.next_offset
        call = ToolCallRequest(name=self._tool_id, arguments=args, id=f"call-{self.calls}")
        return LLMResponse(content="", tokens_used=1, content_blocks=[ToolUseBlock(tool_call=call)])


async def _follow(tool_id: str, tmp_path: Path, text: str, masker: SecretMasker) -> list[_Page]:
    """The pages the model was shown by a real run that reads ``text`` to its end."""
    holds, args, register = await _source(tool_id, tmp_path, text)
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        registry = ToolRegistry()
        registry.set_permission_store(permissions)
        runtime = _agentic_runtime(tool_registry=registry, permission_store=permissions)
        runtime.config.agentic_loop = AgenticLoopConfig(structured_tool_messages=True, tool_result_max_chars=6000)
        if holds:
            vars(runtime).update(holds)
            runtime.config.memory = SystemConfig().memory
            runtime.config.memory.recall_outcome_refs_enabled = True
        register(registry, runtime)
        runtime.secret_masker = masker  # after the registration, as at startup
        llm = _FollowTheOffsets(tool_id, args)
        outcome = await WorkItemAgenticExecutor(llm_client=llm).run(
            agent_id=READER, instructions="Read the text as data.", task_text="Read your probe note.", runtime=runtime,
            department="medical", rank="ensign", max_iterations=8, tier="standard",
        )
    finally:
        await permissions.stop()
    assert outcome.stopped_reason == "complete", outcome
    return llm.pages


class _Case:
    """One registered tool behind a real executor, and the SECRET_MASKED payloads of its calls."""

    def __init__(self, tool_id: str, args: dict[str, Any], runtime: Any, registry: ToolRegistry) -> None:
        self.tool_id = tool_id
        self.args = args
        self.runtime = runtime
        self.tool: Any = registry.get_tool(tool_id)
        assert self.tool is not None  # premise: registered
        self.events: list[dict[str, Any]] = []
        self._executor = ToolExecutor(registry=registry, secret_masker=runtime.secret_masker)
        wire_secret_masked_event(self._executor, emit_fn=lambda _event, payload: self.events.append(payload))

    async def call(self, offset: int = 0) -> ToolResult:
        return await self._executor.invoke(
            READER, self.tool_id, {**self.args, "offset": offset},
            agent_department="medical", agent_rank="ensign", context=dict(CONTEXT),
        )

    async def call_directly(self) -> ToolResult:
        return await self.tool.invoke(dict(self.args), dict(CONTEXT))


async def _case(tool_id: str, tmp_path: Path, text: str, masker: SecretMasker | None) -> _Case:
    holds, args, register = await _source(tool_id, tmp_path, text)
    runtime = SimpleNamespace(secret_masker=None, registry=None, **holds)
    registry = ToolRegistry()
    register(registry, runtime)
    runtime.secret_masker = masker  # after the registration, as at startup
    return _Case(tool_id, args, runtime, registry)


# -- T1 to T4: the real loop ---------------------------------------------------------------------------------------


async def _assert_no_half_is_shown(tool_id: str, tmp_path: Path) -> None:
    text = "a" * 3980 + TOKEN + " and a tail of ordinary words" * 10
    masker = _masker(tmp_path, {"SERVICE_TOKEN": TOKEN})
    expected = masker.mask_text(text).text
    assert TOKEN not in expected  # premise: the masker knows the token

    pages = await _follow(tool_id, tmp_path, text, masker)

    joined = "".join(page.text for page in pages)
    assert len(pages) == 2
    assert TOKEN[:20] not in joined and TOKEN[20:] not in joined, "a half of the known value reached the model"
    assert joined == expected


async def test_read_record_never_shows_half_of_a_known_value(tmp_path: Path) -> None:
    """T1"""
    await _assert_no_half_is_shown("read_record", tmp_path)


async def test_recall_artifact_never_shows_half_of_a_known_value(tmp_path: Path) -> None:
    """T2"""
    await _assert_no_half_is_shown("recall_artifact", tmp_path)


async def _assert_the_pages_join(tool_id: str, tmp_path: Path) -> None:
    # The first 4,000 stored characters hold every value: masked after the cut they are 9,250, over the loop's 6,000
    # and below the 12,288 bytes at which a result is offloaded to a workspace this runtime does not have.
    text = ((SHORT + " ") * 250 + "tail-word " * 600).rstrip()
    masker = _masker(tmp_path, {"SERVICE_PASSWORD": SHORT})
    expected = masker.mask_text(text).text
    assert len(expected) > len(text) + 5_000  # premise: the placeholder is much longer than the value

    pages = await _follow(tool_id, tmp_path, text, masker)

    assert "".join(page.text for page in pages) == expected, "text between two stated offsets was lost"
    assert [page.start for page in pages] == list(range(0, len(expected), 4_000))
    assert {page.total for page in pages} == {len(expected)}


async def test_read_record_sections_join_to_the_whole_masked_text(tmp_path: Path) -> None:
    """T3"""
    await _assert_the_pages_join("read_record", tmp_path)


async def test_recall_artifact_pages_join_to_the_whole_masked_text(tmp_path: Path) -> None:
    """T4"""
    await _assert_the_pages_join("recall_artifact", tmp_path)


# -- T5 to T11: the tools ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("tool_id", TOOLS)
async def test_no_offset_shows_a_piece_of_a_known_value(tool_id: str, tmp_path: Path) -> None:
    """T5: the model chooses the offset, so it can start anywhere inside the value."""
    text = ("plain " * 20)[:100] + TOKEN + " and the end of the note"
    case = await _case(tool_id, tmp_path, text, _masker(tmp_path, {"SERVICE_TOKEN": TOKEN}))
    pieces = [TOKEN[index:index + 8] for index in range(len(TOKEN) - 7)]
    for offset in range(100, 140, 3):
        result = await case.call(offset)
        assert result.error is None
        assert not [piece for piece in pieces if piece in repr(result.output)], f"offset {offset}"


@pytest.mark.parametrize("tool_id", TOOLS)
async def test_a_text_that_does_not_settle_is_withheld_and_audited(tool_id: str, tmp_path: Path) -> None:
    """T6: the first pass builds a second known value out of the first one's placeholder."""
    text = f"start pre{TOKEN} end"
    masker = _masker(tmp_path, {"SERVICE_TOKEN": TOKEN, "SERVICE_PASSWORD": f"pre{PLACEHOLDER}"})
    once = masker.mask_text(text)
    assert not once.failed and masker.mask_text(once.text).text != once.text  # premise: not settled
    case = await _case(tool_id, tmp_path, text, masker)

    result = await case.call()

    assert (result.output, result.error) == (None, MASKING_FAILED_TEXT)
    assert [(event["names"], event["failed"]) for event in case.events] == [([], True)]


@pytest.mark.parametrize("tool_id", TOOLS)
async def test_a_failed_pass_withholds_the_text_in_the_tool_itself(tool_id: str, tmp_path: Path) -> None:
    """T7: called without the executor, whose own pass would withhold the text as well."""
    case = await _case(tool_id, tmp_path, "ordinary words", _masker(tmp_path, {}, config_values=_no_values))

    result = await case.call_directly()

    assert (result.output, result.error) == (None, MASKING_FAILED_TEXT)
    assert "ordinary words" not in repr(result)


@pytest.mark.parametrize("tool_id", TOOLS)
async def test_the_audit_event_still_names_what_was_masked(tool_id: str, tmp_path: Path) -> None:
    """T8"""
    case = await _case(tool_id, tmp_path, f"key {TOKEN} end", _masker(tmp_path, {"SERVICE_TOKEN": TOKEN}))

    result = await case.call()

    assert result.error is None and PLACEHOLDER in repr(result.output) and TOKEN not in repr(result)
    assert [(event["names"], event["failed"]) for event in case.events] == [([LABEL], False)]


@pytest.mark.parametrize("tool_id", TOOLS)
async def test_totals_and_the_end_refer_to_the_masked_text(tool_id: str, tmp_path: Path) -> None:
    """T9"""
    text = f"{TOKEN} is the key of the service"
    masker = _masker(tmp_path, {"SERVICE_TOKEN": TOKEN})
    masked = masker.mask_text(text).text
    assert len(masked) < len(text)  # premise: an offset can lie between the two lengths
    case = await _case(tool_id, tmp_path, text, masker)

    first = await case.call()
    past = await case.call(len(masked))

    assert _page(tool_id, first.output) == _Page(masked, 0, len(masked), None)
    if tool_id == "read_record":
        assert first.metadata == {"start": 0, "end": len(masked), "total": len(masked)}
        assert past.error == PAST_END.format(offset=len(masked), path=RECORD_PATH, total=len(masked))
    else:
        assert _page(tool_id, past.output) == _Page("", len(masked), len(masked), None)
    assert [(event["names"], event["failed"]) for event in case.events] == [([LABEL], False)] * 2  # one per call


@pytest.mark.parametrize("armed", [False, True], ids=["no_masker", "nothing_known"])
@pytest.mark.parametrize("tool_id", TOOLS)
async def test_a_text_without_a_known_value_is_as_before(tool_id: str, armed: bool, tmp_path: Path) -> None:
    """T10"""
    text = ("ordinary words " * 300).rstrip()
    masker = _masker(tmp_path, {"SERVICE_TOKEN": TOKEN}) if armed else None
    case = await _case(tool_id, tmp_path, text, masker)

    first = _page(tool_id, (await case.call()).output)
    second = _page(tool_id, (await case.call(4_000)).output)

    assert first == _Page(text[:4_000], 0, len(text), 4_000)
    assert second == _Page(text[4_000:], 4_000, len(text), None)
    assert case.events == []


@pytest.mark.parametrize("tool_id", TOOLS)
async def test_the_masker_is_looked_up_at_each_call(tool_id: str, tmp_path: Path) -> None:
    """T11: the runtime builds its masker after the tool is registered."""
    case = await _case(tool_id, tmp_path, f"key {TOKEN} end", None)

    before = await case.call_directly()
    case.runtime.secret_masker = _masker(tmp_path, {"SERVICE_TOKEN": TOKEN})
    after = await case.call_directly()

    assert TOKEN in repr(before.output)  # premise: without a masker nothing is masked
    assert TOKEN not in repr(after.output) and PLACEHOLDER in repr(after.output)


@pytest.mark.parametrize("known", [True, False], ids=["known", "plain"])
@pytest.mark.parametrize("tool_id", TOOLS)
async def test_a_section_over_the_byte_threshold_is_stored_whole(tool_id: str, known: bool, tmp_path: Path) -> None:
    """T15: a section of four-byte characters is over AD-1240's 12,288 bytes. The model then gets a pointer, and the
    file it names holds the whole section with its next offset, for a text with a known value as for one without."""
    long_value = TOKEN * 28
    text = long_value + WIDE * 4_000 if known else WIDE * 4_100
    masker = _masker(tmp_path, {"SERVICE_TOKEN": long_value})
    expected = masker.mask_text(text).text
    assert (expected != text) is known and len(expected) > 4_000  # premise: masked or not, and more than one section
    case = await _case(tool_id, tmp_path, text, masker)
    captured = capture_tool_result("call", await case.call(), 1.0, max_chars=6_000)
    owned = tmp_path / "vessel"
    owned.mkdir()
    runtime, _, context = delivery_tests._environment(owned)

    async with delivery_tests._started(runtime):
        run = delivery_tests._new_run(runtime, context)
        delivery = result_delivery(await prepare_result(captured, DeliveryContext(run, 4)))
        assert delivery is not None and delivery.status == "workspace"
        lines = Path(delivery.reference.path).read_bytes().splitlines()

    stored = "".join(json.loads(line) for line in lines)  # AD-1240 stores a text as JSON strings, one per line
    assert _page(tool_id, stored) == _Page(expected[:4_000], 0, len(expected), 4_000)


@pytest.mark.parametrize("tool_id", TOOLS)
async def test_labels_that_only_together_make_a_known_value_pass(tool_id: str, tmp_path: Path) -> None:
    """T17: each label is checked by itself. Here ten ways to write the two labels as one text are known values too."""
    secrets = {"github": "first-made-up-value-81374629", "discord": "second-made-up-value-94617283"}
    orders = (tuple(secrets), tuple(reversed(secrets)))  # both, because a frozenset has no fixed order
    spliced = [mark.join(order) for order in orders for mark in ("\n", "", " ", ",", "\x00")]
    known = (*secrets.items(), *((f"spliced_{index}", value) for index, value in enumerate(spliced)))
    masker = _masker(tmp_path, {}, config_values=lambda: known)
    text = f"{secrets['github']} and {secrets['discord']} stand in one note"
    whole = masker.mask_text(text)
    assert not whole.failed and whole.names == frozenset(secrets)  # premise: the masker itself made both labels
    assert masker.mask_text(whole.text).text == whole.text  # premise: settled
    assert not any(masker.mask_text(label).names for label in whole.names)  # premise: no label alone holds a value
    assert all(masker.mask_text(value).names for value in spliced)  # premise: each splice is a known value
    case = await _case(tool_id, tmp_path, text, masker)

    result = await case.call()

    assert result.error is None and not [value for value in secrets.values() if value in repr(result)]
    assert "<secret:github>" in repr(result.output) and "<secret:discord>" in repr(result.output)
    assert [(event["names"], event["failed"]) for event in case.events] == [(["discord", "github"], False)]


# -- T12 to T14, T16 and T18: the helper, the wiring, the producer seam --------------------------------------------


async def test_both_passes_run_in_a_worker_thread(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T12"""
    from probos.security.secret_masking import mask_before_cut

    masker = _masker(tmp_path, {"SERVICE_TOKEN": TOKEN})
    original = masker.mask_text
    threads: list[int] = []

    def recording(text: str) -> MaskOutcome:
        threads.append(threading.get_ident())
        return original(text)

    monkeypatch.setattr(masker, "mask_text", recording)

    assert await mask_before_cut(masker, f"key {TOKEN}") == MaskOutcome(f"key {PLACEHOLDER}", frozenset({LABEL}), False)
    assert len(threads) == 2 and threading.get_ident() not in threads
    plain = "nothing known here"
    assert (await mask_before_cut(masker, plain)).text is plain
    assert await mask_before_cut(None, TOKEN) == MaskOutcome(TOKEN, frozenset(), False)


async def test_a_started_runtime_hands_read_record_its_own_masker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T13: a real boot. The lookup answers None while the tool is registered and the runtime's masker afterwards."""
    received: list[tuple[Any, Any]] = []
    delegate = startup_communication._register_read_record_tool

    def recording(**kwargs: Any) -> None:
        lookup = kwargs.get("secret_masker_fn")
        received.append((lookup, lookup() if callable(lookup) else "no lookup"))
        delegate(**kwargs)

    monkeypatch.setattr(startup_communication, "_register_read_record_tool", recording)
    runtime = ProbOSRuntime(config=SystemConfig(), data_dir=tmp_path / "data", llm_client=MockLLMClient())
    await runtime.start()
    try:
        [(lookup, early)] = received
        assert callable(lookup), "read_record was registered without the runtime's masker"
        assert early is None
        assert isinstance(runtime.secret_masker, SecretMasker) and lookup() is runtime.secret_masker
    finally:
        await runtime.stop()


async def _seam_answer(tmp_path: Path, fields: dict[str, Any]) -> tuple[ToolResult, list[dict[str, Any]]]:
    """What a real executor makes of a tool's ``PreMaskedResult(**fields)`` over an unmasked output, and its events."""
    from probos.security.secret_masking import PreMaskedResult

    class _Reader:
        tool_id = name = "paged_probe"
        tool_type = ToolType.DETERMINISTIC_FUNCTION
        description = "BF-1139 probe"
        input_schema: dict[str, Any] = {"type": "object", "properties": {}}
        output_schema: dict[str, Any] = {"type": "string"}

        async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
            return PreMaskedResult(output=f"key {TOKEN}", **fields)

    registry = ToolRegistry()
    registry.register(_Reader())
    executor = ToolExecutor(registry=registry, secret_masker=_masker(tmp_path, {"SERVICE_TOKEN": TOKEN}))
    events: list[dict[str, Any]] = []
    assert wire_secret_masked_event(executor, emit_fn=lambda _event, payload: events.append(payload)) is True
    return await executor.invoke(READER, "paged_probe", {}), events


async def test_the_executor_adds_the_tools_labels_to_its_own(tmp_path: Path) -> None:
    """T14"""
    result, events = await _seam_answer(tmp_path, {"masked_names": frozenset({"env:OTHER_TOKEN"})})

    assert (result.output, result.error) == (f"key {PLACEHOLDER}", None)
    assert [(event["names"], event["failed"]) for event in events] == [(["env:OTHER_TOKEN", LABEL], False)]


@pytest.mark.parametrize(
    "fields",
    [
        {"masked_names": frozenset({TOKEN})},
        {"masked_names": frozenset({"env:OTHER_TOKEN\nmore"})},
        {"masked_names": frozenset({"x" * 65})},
        {"masked_names": ["env:OTHER_TOKEN"]},
        {"masking_failed": "yes"},
    ],
    ids=["known_value", "line_end", "too_long", "not_a_set", "flag_is_no_bool"],
)
async def test_malformed_masking_fields_withhold_the_output(fields: dict[str, Any], tmp_path: Path) -> None:
    """T16: the event is stored, so it names only what the executor masked itself."""
    result, events = await _seam_answer(tmp_path, fields)

    assert (result.output, result.error) == (None, MASKING_FAILED_TEXT)
    assert [(event["names"], event["failed"]) for event in events] == [([LABEL], True)]


def test_a_label_check_that_cannot_read_the_values_gives_no_labels(tmp_path: Path) -> None:
    """T18: the values can become unreadable after the executor's own pass. None withholds the output (T16)."""
    from probos.security.secret_masking import PreMaskedResult, carried_labels

    masker = _masker(tmp_path, {}, config_values=_no_values)

    assert carried_labels(masker, PreMaskedResult(masked_names=frozenset({LABEL}))) is None
