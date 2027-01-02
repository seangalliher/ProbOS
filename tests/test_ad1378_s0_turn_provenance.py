"""AD-1378 S0 (M5 r2a): ``play_synth_phrase`` is offered and plays only in a turn the Captain's own words started.

The marker ``CAPTAIN_CONVERSATION_AGENT`` holds the addressed agent's id and is set by six entry points around their
``intent_bus.send(...)`` call alone. These tests cover the marker itself (T7), the agent binding (T4), the work-item veto
(T5), the census of its call sites (T6) and the four withheld context keys (T8). The route end to end is milestone r2b.
"""

from __future__ import annotations

import ast
import asyncio
from pathlib import Path
from typing import Any

import pytest

from probos.execution.turn_provenance import CAPTAIN_CONVERSATION_AGENT, CAPTAIN_UTTERANCE_PARAM, captain_conversation
from probos.mesh.pre_intent_auth import IntentAuthorizationDenied
from probos.routers.threads import delete_thread
from probos.threads import COMPUTER_THREAD_ID, MAIN_CHAT_THREAD_ID
from probos.tools.registry import ToolRegistry
from probos.tools.synth_phrase_tool import SYNTH_TOOL_ID, SYNTH_WITHHELD_CONTEXT_KEYS
from tests.test_ad1378_s0_e2e import (  # noqa: F401  (``_spawns`` is an autouse fixture, ``workers`` a fixture)
    ScriptedLLM,
    TWO_NOTES,
    Vessel,
    _spawns,
    counselor,
    work_item,
)
from tests.test_ad1378_s0_synth_tool import (  # noqa: F401  (``rig`` is a fixture)
    HANG_GUARD_S,
    Rig,
    _offer,
    music_config,
    rig,
    workers,
)

SRC = Path(__file__).resolve().parents[1] / "src" / "probos"
REFUSED = "not_in_conversation"
# The contract's literal keys: removing one from the constant must fail a test here.
WITHHELD_KEYS = ("_crew_session_id", "_crew_work_item_id", "_delegation_depth", "_dispatched_work_item_id")


def _value(key: str) -> Any:
    return 1 if key == "_delegation_depth" else "child-1"


# --------------------------------------------------------------------------- #
# T7: the marker
# --------------------------------------------------------------------------- #
def test_the_marker_is_set_inside_and_reset_after_return() -> None:
    assert CAPTAIN_CONVERSATION_AGENT.get() is None
    with captain_conversation("ezri-1"):
        assert CAPTAIN_CONVERSATION_AGENT.get() == "ezri-1"
    assert CAPTAIN_CONVERSATION_AGENT.get() is None


def test_nested_markers_restore_the_outer_one() -> None:
    with captain_conversation("outer"):
        with captain_conversation("inner"):
            assert CAPTAIN_CONVERSATION_AGENT.get() == "inner"
        assert CAPTAIN_CONVERSATION_AGENT.get() == "outer"
    assert CAPTAIN_CONVERSATION_AGENT.get() is None


@pytest.mark.parametrize("error", [RuntimeError("boom"), IntentAuthorizationDenied("direct_message", "policy", "test")])
def test_the_marker_is_reset_after_a_raise_and_the_error_propagates(error: Exception) -> None:
    with pytest.raises(type(error)) as raised:
        with captain_conversation("ezri-1"):
            assert CAPTAIN_CONVERSATION_AGENT.get() == "ezri-1"
            raise error
    assert raised.value is error
    assert CAPTAIN_CONVERSATION_AGENT.get() is None


async def test_the_marker_is_reset_after_cancellation() -> None:
    started, seen = asyncio.Event(), []

    async def run() -> None:
        try:
            with captain_conversation("ezri-1"):
                started.set()
                await asyncio.Event().wait()
        finally:
            seen.append(CAPTAIN_CONVERSATION_AGENT.get())

    task = asyncio.create_task(run())
    await asyncio.wait_for(started.wait(), timeout=HANG_GUARD_S)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, timeout=HANG_GUARD_S)
    assert seen == [None]
    assert CAPTAIN_CONVERSATION_AGENT.get() is None


@pytest.mark.parametrize("agent_id", [None, "", 0, 7, b"ezri", ["ezri"], True])
def test_only_a_non_empty_string_sets_the_marker(agent_id: Any) -> None:
    with captain_conversation("outer"):
        with captain_conversation(agent_id):
            assert CAPTAIN_CONVERSATION_AGENT.get() == "outer"  # nothing replaced it
    with captain_conversation(agent_id):
        assert CAPTAIN_CONVERSATION_AGENT.get() is None


# --------------------------------------------------------------------------- #
# T4: the marker names one agent
# --------------------------------------------------------------------------- #
async def _two_agent_rig(tmp_path: Path) -> tuple[Rig, str, str, str]:
    rig = await Rig.build(tmp_path, config=music_config(allowlist=("counselor", "security_officer")))
    worf = rig.ids["security_officer"]
    worf_thread = rig.threads.get_or_create_default_for_agent(worf, "Worf").id
    return rig, rig.agent_id, worf, worf_thread


async def test_the_offer_needs_the_marker_and_it_names_one_agent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rig, ezri, worf, _ = await _two_agent_rig(tmp_path)
    assert SYNTH_TOOL_ID in await _offer(monkeypatch, rig.runtime, ezri), "premise: a marked Captain turn is offered it"
    assert SYNTH_TOOL_ID in await _offer(monkeypatch, rig.runtime, worf), "premise: the other agent is allowlisted too"
    assert SYNTH_TOOL_ID not in await _offer(monkeypatch, rig.runtime, ezri, captain=False)  # no marker
    with captain_conversation(ezri):  # an inline send from Ezri's turn to Worf runs Worf's turn under Ezri's marker
        assert SYNTH_TOOL_ID not in await _offer(monkeypatch, rig.runtime, worf, captain=False)
        assert SYNTH_TOOL_ID in await _offer(monkeypatch, rig.runtime, ezri, captain=False)


async def test_a_direct_invoke_as_another_agent_is_refused_before_the_host(tmp_path: Path) -> None:
    rig, ezri, worf, worf_thread = await _two_agent_rig(tmp_path)
    context = {"agent_id": worf, "thread_id": worf_thread}
    played = await rig.invoke(context=context)  # marked as Worf
    assert played.output["status"] == "played", "premise: the same call as Worf, marked as Worf, plays"
    rig.client.calls.clear()
    rig.records.calls.clear()
    with captain_conversation(ezri):
        refused = await rig.invoke(context=context, captain=False)
    assert refused.output["reason"] == REFUSED and refused.error is None
    unmarked = await rig.invoke(context=context, captain=False)
    assert unmarked.output["reason"] == REFUSED
    assert rig.client.calls == [] and rig.records.calls == []


async def test_a_marker_naming_no_agent_never_matches_a_context_without_one(rig: Rig) -> None:
    for context in ({"thread_id": rig.thread_id}, {"agent_id": "", "thread_id": rig.thread_id}, {"agent_id": None}):
        with captain_conversation("ezri-1"):
            result = await rig.invoke(context=context, captain=False)
        assert result.output["reason"] in {REFUSED, "not_enabled"}
        assert result.output["status"] == "not_played"
    assert rig.client.calls == []


async def test_an_unmarked_invoke_is_refused_before_the_thread_is_read(rig: Rig) -> None:
    reads: list[str] = []
    real = rig.threads

    class _Spy:
        def get_thread(self, thread_id: str) -> Any:
            reads.append(thread_id)
            return real.get_thread(thread_id)

    rig.runtime.chat_thread_store = _Spy()
    assert (await rig.invoke(captain=False)).output["reason"] == REFUSED
    assert reads == [], "the marker is checked before the thread"
    assert (await rig.invoke()).output["status"] == "played" and reads == [rig.thread_id]


# --------------------------------------------------------------------------- #
# T5: the work-item veto
# --------------------------------------------------------------------------- #
async def test_a_work_item_run_under_a_captain_marker_is_not_offered_the_tool(tmp_path: Path, workers: Any) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    vessel.runtime.config.dm_agentic.enabled = True
    control = ScriptedLLM("Ready.")
    await vessel.turn(control)
    assert SYNTH_TOOL_ID in control.offered(), "premise: a Captain turn on the same vessel is offered the tool"
    llm = ScriptedLLM(TWO_NOTES, "The assignment is acknowledged.")
    with captain_conversation(vessel.agent_id):
        result = await counselor(vessel, llm).handle_intent(work_item(vessel.agent_id))
    assert result is not None and len(llm.requests) == 2, "premise: the scripted call was answered, then the run finished"
    assert SYNTH_TOOL_ID not in llm.offered()
    assert vessel.recorded_plays() == []
    assert CAPTAIN_CONVERSATION_AGENT.get() is None


# --------------------------------------------------------------------------- #
# T8: the four literal withheld keys, at the offer and at the invoke
# --------------------------------------------------------------------------- #
def test_the_withheld_context_keys_are_the_contracts_four() -> None:
    assert set(WITHHELD_KEYS) == SYNTH_WITHHELD_CONTEXT_KEYS


@pytest.mark.parametrize("key", WITHHELD_KEYS)
async def test_a_withheld_key_refuses_the_offer_and_the_invoke_under_the_marker(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, key: str
) -> None:
    assert SYNTH_TOOL_ID in await _offer(monkeypatch, rig.runtime, rig.agent_id), "premise: the marked run is offered it"
    rig.runtime.tool_registry = type(rig.runtime.tool_registry)()
    assert SYNTH_TOOL_ID not in await _offer(monkeypatch, rig.runtime, rig.agent_id, extra_context={key: _value(key)})
    refused = await rig.invoke(context=rig.context(**{key: _value(key)}))
    assert refused.output["reason"] == REFUSED
    assert rig.client.calls == [] and rig.records.calls == []
    assert (await rig.invoke()).output["status"] == "played"  # without the key the same marked call plays


# --------------------------------------------------------------------------- #
# T6: the census of the marker's setters and call sites
# --------------------------------------------------------------------------- #
EXPECTED_SITES = {
    ("routers/agents.py", "_agent_chat_impl"),  # the body ``agent_chat`` delegates to
    ("routers/chat.py", "_send_one"),
    ("routers/chat.py", "chat"),
    ("routers/thread_fanout.py", "_dispatch_intent"),
    ("startup/finalize.py", "_dispatch"),
    ("experience/commands/session.py", "handle_message"),
}
MODULE = "execution/turn_provenance.py"


class _Census(ast.NodeVisitor):
    def __init__(self, path: str) -> None:
        self.path, self.scope = path, []
        self.sites: list[tuple[str, str]] = []
        self.problems: list[str] = []
        self.setters: list[str] = []

    def _function(self, node: ast.AST) -> None:
        self.scope.append(node.name)  # type: ignore[attr-defined]
        self.generic_visit(node)
        self.scope.pop()

    visit_FunctionDef = visit_AsyncFunctionDef = _function

    def _with(self, node: ast.With | ast.AsyncWith) -> None:
        for item in node.items:
            call = item.context_expr
            if isinstance(call, ast.Call) and _name(call.func) == "captain_conversation":
                site = (self.path, self.scope[-1] if self.scope else "<module>")
                self.sites.append(site)
                if not _is_one_awaited_send(node.body):
                    self.problems.append(f"{site}: the with body is not exactly one awaited intent_bus.send(...)")
        self.generic_visit(node)

    visit_With = visit_AsyncWith = _with

    def visit_Call(self, node: ast.Call) -> None:
        if _name(node.func) == "captain_conversation" and not self._is_with_item(node):
            self.problems.append(f"{self.path}: captain_conversation(...) is called outside a with statement (line {node.lineno})")
        if isinstance(node.func, ast.Attribute) and node.func.attr == "set" and "CAPTAIN_CONVERSATION_AGENT" in ast.unparse(node.func.value):
            self.setters.append(f"{self.path}:{node.lineno}")
        self.generic_visit(node)

    def _is_with_item(self, call: ast.Call) -> bool:
        return call in self._with_calls

    _with_calls: set[ast.Call]


def _name(func: ast.expr) -> str:
    return func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else ""


def _is_one_awaited_send(body: list[ast.stmt]) -> bool:
    if len(body) != 1:
        return False
    value = getattr(body[0], "value", None)
    if not isinstance(body[0], (ast.Assign, ast.Expr)) or not isinstance(value, ast.Await):
        return False
    call = value.value
    return isinstance(call, ast.Call) and ast.unparse(call.func) == "runtime.intent_bus.send"


def census(sources: dict[str, str]) -> tuple[set[tuple[str, str]], list[str], list[str]]:
    """(the with-sites keyed by file and enclosing function, the problems, the setters) over ``{relative path: source}``."""
    sites: set[tuple[str, str]] = set()
    problems: list[str] = []
    setters: list[str] = []
    for path, text in sorted(sources.items()):
        tree = ast.parse(text)
        visitor = _Census(path)
        visitor._with_calls = {
            item.context_expr
            for node in ast.walk(tree)
            if isinstance(node, (ast.With, ast.AsyncWith))
            for item in node.items
            if isinstance(item.context_expr, ast.Call)
        }
        visitor.visit(tree)
        sites.update(visitor.sites)
        problems.extend(visitor.problems)
        setters.extend(visitor.setters)
    return sites, problems, setters


def _source_files() -> dict[str, str]:
    return {p.relative_to(SRC).as_posix(): p.read_text(encoding="utf-8") for p in SRC.rglob("*.py")}


def _assert_census(sources: dict[str, str]) -> None:
    sites, problems, setters = census({p: t for p, t in sources.items() if p != MODULE})
    assert not problems, problems
    assert not setters, f"CAPTAIN_CONVERSATION_AGENT.set( appears outside {MODULE}: {setters}"
    extra, missing = sorted(sites - EXPECTED_SITES), sorted(EXPECTED_SITES - sites)
    assert not extra, f"captain_conversation( is called at a site the Captain-conversation design does not name: {extra}"
    assert not missing, f"an entry point no longer sets the marker: {missing}"


def test_exactly_the_six_entry_points_set_the_marker_around_a_send() -> None:
    sources = _source_files()
    own_setters = census({MODULE: sources[MODULE]})[2]
    assert len(own_setters) == 1, "premise: the census sees the module's own one setter"
    assert not census({MODULE: sources[MODULE]})[0]
    _assert_census(sources)


def test_the_census_names_a_seventh_site_a_stray_setter_and_a_wrapped_reply_pipeline() -> None:
    sources = _source_files()
    seventh = (
        "async def pacing_followup(runtime, intent):\n"
        "    with captain_conversation(intent.target_agent_id):\n"
        "        return await runtime.intent_bus.send(intent)\n"
    )
    with pytest.raises(AssertionError, match=r"pacing_followup"):
        _assert_census({**sources, "cognitive/dm/pacing_scheduler.py": seventh})
    stray = "def f():\n    CAPTAIN_CONVERSATION_AGENT.set('x')\n"
    with pytest.raises(AssertionError, match=r"outside"):
        _assert_census({**sources, "routers/stray.py": stray})
    widened = (
        "async def agent_chat(runtime, intent):\n"
        "    with captain_conversation('a'):\n"
        "        result = await runtime.intent_bus.send(intent)\n"
        "        await pipeline.run(result)\n"
    )
    with pytest.raises(AssertionError, match=r"not exactly one awaited"):
        _assert_census({**sources, "routers/agents.py": widened})
    outside = "def f():\n    captain_conversation('a')\n"
    with pytest.raises(AssertionError, match=r"outside a with"):
        _assert_census({**sources, "routers/stray.py": outside})


def test_only_the_captains_round_zero_passes_captain_turn() -> None:
    """The cascade, the AD-970 kickoff (which passes an ``opener_id``) and the AD-1460 invitation round never mark.
    Behaviour is milestone r2b's."""
    tree = ast.parse((SRC / "routers" / "thread_fanout.py").read_text(encoding="utf-8"))
    calls = [
        (_name(n.func), {k.arg: ast.unparse(k.value) for k in n.keywords})
        for n in ast.walk(tree)
        if isinstance(n, ast.Call) and _name(n.func) in ("_fan_one_round", "_invite_quiet_voices")
    ]
    assert sorted(name for name, _ in calls) == ["_fan_one_round"] * 3 + ["_invite_quiet_voices"], (
        "premise: round 0, the cascade round and the AD-1460 invitation round, which one caller starts"
    )
    marked = [(name, kw.get("trigger_body"), kw["captain_turn"]) for name, kw in calls if "captain_turn" in kw]
    assert marked == [("_fan_one_round", "captain_body", "opener_id is None")]
    # A ** argument could carry the mark unseen: only the invitation round has one, and its caller is read above.
    assert [kw[None] for _, kw in calls if None in kw] == ["round_args"]
    function = next(
        n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef) and n.name == "_fan_one_round"
    )
    parameter = next(a for a in function.args.kwonlyargs if a.arg == "captain_turn")
    default = function.args.kw_defaults[function.args.kwonlyargs.index(parameter)]
    assert ast.unparse(default) == "False"


# --------------------------------------------------------------------------- #
# r3 F3: the offer and the invoke both need a thread the agent is in
# --------------------------------------------------------------------------- #
class _Unreadable:
    def get_thread(self, _thread_id: str) -> Any:
        raise OSError("database is locked")


async def _thread_for(rig: Rig, case: str) -> str:
    """The thread id a case offers and invokes with. ``deleted`` goes through the real thread-deletion route function."""
    if case == "missing":
        return "no-such-thread"
    if case == "empty id":
        return ""
    if case == "deleted":
        doomed = rig.threads.create_thread(title="gone", participants=[rig.agent_id]).id
        assert rig.threads.get_thread(doomed) is not None, "premise: the thread existed"
        assert await delete_thread(doomed, runtime=rig.runtime) == {"deleted": True, "thread_id": doomed}
        assert rig.threads.get_thread(doomed) is None
        return doomed
    if case == "another agent's":
        return rig.threads.create_thread(title="Worf", participants=[rig.ids["security_officer"]]).id
    if case == "computer":
        return rig.threads.get_or_create_system_thread(COMPUTER_THREAD_ID, title="Ship's Computer").id
    if case == "empty roster":
        return rig.threads.create_thread(title="nobody", participants=[]).id
    assert case == "unreadable"
    rig.runtime.chat_thread_store = _Unreadable()
    return rig.thread_id


@pytest.mark.parametrize("case", ["missing", "deleted", "empty id", "another agent's", "computer", "empty roster", "unreadable"])
async def test_a_thread_the_agent_is_not_in_is_not_offered_the_tool_and_refuses_the_invoke(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    assert SYNTH_TOOL_ID in await _offer(monkeypatch, rig.runtime, rig.agent_id, thread_id=rig.thread_id), "premise: her own thread offers it"
    rig.runtime.tool_registry = ToolRegistry()
    thread_id = await _thread_for(rig, case)
    assert SYNTH_TOOL_ID not in await _offer(monkeypatch, rig.runtime, rig.agent_id, thread_id=thread_id)
    assert rig.runtime.tool_registry.get(SYNTH_TOOL_ID) is None  # not even registered: the offer block did not arm
    refused = await rig.invoke(context=rig.context(thread_id=thread_id))
    assert refused.output["reason"] == REFUSED and refused.error is None
    assert rig.client.calls == [] and rig.records.calls == []
    rig.runtime.chat_thread_store = rig.threads
    assert (await rig.invoke()).output["status"] == "played"  # the same marked call on her own thread plays


async def test_the_main_chat_is_offered_the_tool_and_the_invoke_plays(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    main = rig.threads.get_or_create_system_thread(MAIN_CHAT_THREAD_ID, title="Main Chat").id
    assert rig.threads.get_thread(main).participants == [], "premise: nobody is named in the main chat"
    assert SYNTH_TOOL_ID in await _offer(monkeypatch, rig.runtime, rig.agent_id, thread_id=main)
    played = await rig.invoke(context=rig.context(thread_id=main))
    assert played.output["status"] == "played"
    assert rig.records.calls[0][1][2] == MAIN_CHAT_THREAD_ID


async def test_the_offers_thread_read_is_the_last_check_so_a_refusal_before_it_costs_no_read(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    ezri, worf = rig.agent_id, rig.ids["security_officer"]
    reads: list[str] = []
    permissions: list[str] = []
    real = rig.threads

    class _Spy:
        def get_thread(self, thread_id: str) -> Any:
            reads.append(thread_id)
            return real.get_thread(thread_id)

        def get_or_create_default_for_agent(self, agent_id: str, callsign: str) -> Any:
            return real.get_or_create_default_for_agent(agent_id, callsign)

    class _Registry(ToolRegistry):
        def check_permission(self, agent_id: str, tool_id: str, *args: Any, **kwargs: Any) -> bool:
            permissions.append(tool_id)
            return super().check_permission(agent_id, tool_id, *args, **kwargs)

    rig.runtime.chat_thread_store = _Spy()
    rig.runtime.tool_registry = _Registry()
    assert SYNTH_TOOL_ID in await _offer(monkeypatch, rig.runtime, ezri, thread_id=rig.thread_id)
    assert reads == [rig.thread_id] and permissions.count(SYNTH_TOOL_ID) == 1, "premise: a good thread costs one read and one permission check"
    reads.clear()
    permissions.clear()
    assert SYNTH_TOOL_ID not in await _offer(monkeypatch, rig.runtime, ezri, captain=False, thread_id=rig.thread_id)  # no marker
    assert SYNTH_TOOL_ID not in await _offer(monkeypatch, rig.runtime, ezri, thread_id=rig.thread_id, extra_context={"_crew_session_id": "x"})
    assert SYNTH_TOOL_ID not in await _offer(monkeypatch, rig.runtime, worf, thread_id=rig.thread_id)  # not on the allowlist
    assert reads == [], "the thread is read only once everything cheaper has passed"
    assert SYNTH_TOOL_ID not in await _offer(monkeypatch, rig.runtime, ezri, thread_id="no-such-thread")
    assert reads == ["no-such-thread"] and permissions.count(SYNTH_TOOL_ID) == 0, "a refused thread costs no permission check"


# --------------------------------------------------------------------------- #
# r3 F1: nothing but the route sets the replay's note, and only the replay reads it
# --------------------------------------------------------------------------- #
def test_only_the_route_sets_the_utterance_param_and_only_the_replay_reads_it() -> None:
    assert CAPTAIN_UTTERANCE_PARAM == "captain_utterance"
    found: dict[str, list[str]] = {}
    for path, text in _source_files().items():
        if path == MODULE:
            assert "captain_utterance" in text
            continue
        assert "captain_utterance" not in text.replace("_captain_utterance", ""), f"{path} spells the key out instead of importing it"
        tree = ast.parse(text)
        parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id == "CAPTAIN_UTTERANCE_PARAM":
                parent = parents[node]
                if isinstance(parent, ast.alias):
                    continue
                if isinstance(parent, ast.Subscript) and isinstance(parent.ctx, ast.Store):
                    kind = "set"
                elif isinstance(parent, ast.Call) and _name(parent.func) == "get" and parent.args[0] is node:
                    kind = "read"
                else:
                    kind = f"other:{type(parent).__name__}"
                found.setdefault(path, []).append(kind)
    assert found == {"routers/agents.py": ["set"], "startup/finalize.py": ["read"]}, found
