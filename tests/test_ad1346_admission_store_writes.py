"""AD-1346 M3e4b (#1604): the store-write checks of the Ward Room and the episodic store, in shadow; AD-1346 M3e4d1:
and of the clinical notes store and the skill request store; AD-1346 M3e4d2: and of the persistent task store;
AD-1346 M3e4d3: and of the chat thread store; AD-1346 M3e4d4: and of the assignment service; AD-1346 M3e4d5: and of
the Ward Room's channel manager; AD-1346 M3e4d6: and of the capability request store; AD-1346 M3e4d7: and of the
artifact store; AD-1346 M3e4d8: and of the work item store.

``WardRoomService.create_thread``, ``create_post``, ``edit_post`` and ``endorse`` call ``check_at`` with
``EFFECT_STORE_WRITE`` after BF-903's guard, presenting the entry's author or voter id; ``EpisodicMemory.store`` calls it
after its policy check, presenting the episode's one agent id or None. From AD-1346 M3e4d1
``ClinicalNotesStore.write_note``, ``SkillRequestStore.file_request`` and ``SkillRequestStore.decide`` call it as the
statement before their ``if self._db:``, presenting ``author_agent_id``, ``agent_id`` and ``decided_by``, and from
AD-1346 M3e4d2 ``PersistentTaskStore.create_task`` does, presenting ``created_by``. From AD-1346 M3e4d3
``ChatThreadStore.create_thread`` and ``ChatThreadStore.append_message_once`` call it as the statement before their
``with self._connect() as conn:``, presenting ``meta.get("created_by_agent")`` and ``author_id``. From AD-1346 M3e4d4
``AssignmentService.create_assignment`` calls it as the statement before the call that inserts the assignment's row,
presenting ``created_by``. From AD-1346 M3e4d5 ``ChannelManager.create_channel`` and
``ChannelManager.get_or_create_dm_channel`` call it as the statement before the call that inserts the channel's row,
presenting ``created_by`` and ``agent_a_id``. From AD-1346 M3e4d6 ``CapabilityRequestStore.file_request`` calls it as
the statement before its ``if self._db:``, presenting ``agent_id``, and ``CapabilityRequestStore.decide`` as the first
statement after its docstring, presenting ``decided_by``; that check comes before ``decide``'s own write and before
its call to ``_decide_ladder_row``, which writes the decision of a filing with a ladder record. From AD-1346 M3e4d7
``ArtifactStore.add_version`` and ``ArtifactStore.reconcile_exact_version`` call it as the statement before their
``with self._connect() as conn:``, presenting ``created_by``. From AD-1346 M3e4d8 ``WorkItemStore._insert_work_item``
calls it as the statement before its ``if self._db:``, presenting ``item.created_by``.
``ProbOSRuntime.start`` hands the service through ``set_admission`` to the runtime's Ward Room when it is a
``WardRoomService``, to its episodic store when it is an ``EpisodicMemory``, to its clinical notes store when it is a
``ClinicalNotesStore``, to its skill request store when it is a ``SkillRequestStore``, to its persistent task store
when it is a ``PersistentTaskStore``, to its chat thread store when it is a ``ChatThreadStore`` and to its assignment
service when it is an ``AssignmentService``. From AD-1346 M3e4d5 ``WardRoomService.set_admission`` hands it on to the
Ward Room's channel manager when ``start`` has built one. From AD-1346 M3e4d6 ``ProbOSRuntime.start`` passes it to
``init_communication`` as ``admission``, which builds the capability request store with it. From AD-1346 M3e4d7
``ProbOSRuntime.start`` hands it through ``set_admission`` to the runtime's artifact store when it is an
``ArtifactStore``. From AD-1346 M3e4d8 ``init_communication`` also builds the work item store with that ``admission``
when the workforce is on.
``tests/fixtures/ad1346_store_census.py`` lists the checks (``STORE_WRITE_SCOPES``).

- WM1  by AST: each ``StoreCheck`` row's check function holds one ``check_at`` call, a statement of its body, with
       ``self._admission``, ``EFFECT_STORE_WRITE`` and the row's presented id; in the Ward Room it is the statement after
       BF-903's guard and before the ``return`` that calls the row's scope through the row's attribute; where the row's
       check function is its scope, it is on a line before the scope's first SQL write statement; from AD-1346 M3e4d6,
       where the row's scope is a module-level function of the check function's file, the check function calls it once,
       on a line after the check, nothing else in that file names it and no other ``src`` file holds its name.
- WM2  by AST over ``src``: each ``<x>.<attribute>.<method>`` reference of the four Ward Room rows is in the row's check
       function; ``MessageStore`` and ``ThreadManager`` appear as ``ast.Name`` nodes only in ``ward_room/service.py``;
       the calls, assignments and returns that pass on a ``_messages`` or ``_threads`` read from ``self`` in that
       module, or from a name or attribute ending in ``ward_room`` elsewhere, are the two of ``_HAND_OFFS``; the modules
       of those two callees reference none of the four methods.
- WM3  #1604 property 1 at the Ward Room's and the episodic store's five checks: each counts ``ticket_missing`` outside a hold, ``ticket_live`` for the
       hold's agent or no presented id inside it, ``ticket_principal_mismatch`` for another agent inside it and
       ``ticket_revoked`` after a Captain's stop; a thread and a post that a Ward Room holding the episodic store also
       stores as episodes each count a second check, their episode's store.
- WM4  #1604 property 12 at those five checks: a Ward Room and an episodic store answer the same with the service and
       without it, with nothing carried, under a live ticket and after a Captain's stop.
- WM5  the production hand-off: after ``ProbOSRuntime.start`` with ``admission.shadow_enabled`` true and the Ward Room,
       skill requests, persistent tasks, the workforce and assignments on, the runtime's Ward Room, episodic store,
       clinical notes store, skill request store, persistent task store, chat thread store and assignment service, and
       from AD-1346 M3e4d5 the Ward Room's channel manager, from AD-1346 M3e4d6 the capability request store, from
       AD-1346 M3e4d7 the artifact store and from AD-1346 M3e4d8 the work item store, hold the runtime's service and
       their writes reach ``check_ticket`` with the presented ids; with it false and assignments off, the first six,
       the channel manager, the capability request store, the artifact store and the work item store hold None and the
       runtime has no assignment service.
- WM6  #1604 property 1 at the three AD-1346 M3e4d1 checks: three rounds of four writes (a note by each of two agents,
       a filing by the first and its decision by the second), outside a hold, inside the first agent's hold, and inside
       it after a Captain's stop, tally 4 ``ticket_missing``, 2 ``ticket_live``, 2 ``ticket_principal_mismatch`` and 4
       ``ticket_revoked``.
- WM7  #1604 property 12 at those three checks: two pairs of stores, one with the service and one without, answer the
       same three rounds the same.
- WM8  #1604 property 1 at the AD-1346 M3e4d2 check: three rounds of two task creations (one by each of two agents),
       outside a hold, inside the first agent's hold, and inside it after a Captain's stop, tally 2 ``ticket_missing``,
       1 ``ticket_live``, 1 ``ticket_principal_mismatch`` and 2 ``ticket_revoked``.
- WM9  #1604 property 12 at that check: two task stores, one with the service and one without, answer the same three
       rounds the same.
- WM10 #1604 property 1 at the two AD-1346 M3e4d3 checks: three rounds of a thread the first agent creates, a message
       by the second and a message by the first appended through ``asyncio.to_thread``, outside a hold, inside the first
       agent's hold, and inside it after a Captain's stop, tally 3 ``ticket_missing``, 2 ``ticket_live``, 1
       ``ticket_principal_mismatch`` and 3 ``ticket_revoked``, and the service counts 3 checks handed to its loop.
- WM11 #1604 property 12 at those two checks: two chat thread stores, one with the service and one without, answer
       the same three rounds the same.
- WM12 #1604 property 1 at the AD-1346 M3e4d4 check: three rounds of an assignment the first agent creates, one the
       second creates, and a second one by the first with the first's name, which ``create_assignment`` refuses before
       its check, outside a hold, inside the first agent's hold, and inside it after a Captain's stop, tally 2
       ``ticket_missing``, 1 ``ticket_live``, 1 ``ticket_principal_mismatch`` and 2 ``ticket_revoked``.
- WM13 #1604 property 12 at that check: two ``AssignmentService`` instances, one handed the admission service and one
       handed None, answer the same three rounds the same.
- WM14 #1604 property 1 at the two AD-1346 M3e4d5 checks: a Ward Room handed the service before and after its start
       runs three rounds of a channel the first agent creates, a DM channel the first agent opens with a peer, a channel
       the second agent creates, the same DM channel again, which ``get_or_create_dm_channel`` returns before its
       check, and a channel with the first's name, which ``create_channel`` refuses before its check, outside a hold,
       inside the first agent's hold, and inside it after a Captain's stop; they tally 3 ``ticket_missing``, 2
       ``ticket_live``, 1 ``ticket_principal_mismatch`` and 3 ``ticket_revoked``.
- WM15 #1604 property 12 at those two checks: two Ward Rooms, one handed the admission service and one handed None,
       answer the same three rounds the same.
- WM16 #1604 property 1 at the two AD-1346 M3e4d6 checks: three rounds of a filing by the first agent that the second
       decides, a filing with a ladder record by the second that the first decides through ``_decide_ladder_row``, and
       an install filing with an invalid payload, which ``file_request`` refuses before its check, outside a hold,
       inside the first agent's hold, and inside it after a Captain's stop; they tally 4 ``ticket_missing``, 2
       ``ticket_live``, 2 ``ticket_principal_mismatch`` and 4 ``ticket_revoked``.
- WM17 #1604 property 12 at those two checks: two capability request stores, one built with the admission service and
       one built with None, answer the same three rounds the same.
- WM18 #1604 property 1 at the two AD-1346 M3e4d7 checks: three rounds of a version the first agent adds, a second
       version of it the second agent adds through ``asyncio.to_thread``, a chain's first version the first agent
       reconciles through ``asyncio.to_thread``, the same reconcile again, which reuses that row and writes nothing,
       and a reconcile of that chain by the second agent, which raises after its check, outside a hold, inside the
       first agent's hold, and inside it after a Captain's stop; they tally 5 ``ticket_missing``, 3 ``ticket_live``, 2
       ``ticket_principal_mismatch`` and 5 ``ticket_revoked``, and the service counts 6 checks handed to its loop.
- WM19 #1604 property 12 at those two checks: two artifact stores, one handed the admission service and one handed
       None, answer the same three rounds the same and hand their callbacks the same nine committed versions.
- WM20 #1604 property 1 at the AD-1346 M3e4d8 check: three rounds of a work item the first agent creates, one the
       second creates, and a crew session item, which ``create_work_item`` refuses before its check, outside a hold,
       inside the first agent's hold, and inside it after a Captain's stop, tally 2 ``ticket_missing``, 1
       ``ticket_live``, 1 ``ticket_principal_mismatch`` and 2 ``ticket_revoked``.
- WM21 #1604 property 12 at that check: two work item stores, one built with the admission service and one built
       with None, answer the same three rounds the same.

WM3 and WM4 use a real ``WardRoomService`` and ``EpisodicMemory``, WM6 and WM7 a real ``ClinicalNotesStore`` and
``SkillRequestStore``, WM8 and WM9 a real ``PersistentTaskStore``, WM10 and WM11 a real ``ChatThreadStore`` with a
fixed clock, WM12 and WM13 a real ``AssignmentService`` with no Ward Room, WM14 and WM15 a real ``WardRoomService``,
WM16 and WM17 a real ``CapabilityRequestStore`` with no event callback and no trust network, WM18 and WM19 a real
``ArtifactStore`` with a fixed clock, and WM20 and WM21 a real ``WorkItemStore`` with no event callback, over
``tmp_path``, with a service built with the test's loop. WM5 boots a real
runtime under
``tmp_path`` and replaces ``AdmissionService.check_ticket``, as ``tests/test_ad1346_admission_egress_sinks.py``'s ES2
does.
"""

from __future__ import annotations

import ast
import asyncio
import dataclasses
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Final

import pytest
import pytest_asyncio

from probos.admission import AdmissionService
from probos.admission.taxonomy import EFFECT_STORE_WRITE
from probos.admission.tickets import TicketRegistry
from probos.agent_stop import AgentStopService
from probos.artifacts import ArtifactStore
from probos.assignment import AssignmentService
from probos.capability_request import TRIAGE_RECORD_VERSION, TRIAGE_RUNGS, CapabilityRequestStore
from probos.cognitive.clinical_notes_store import ClinicalNotesStore
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.llm_client import MockLLMClient
from probos.config import SystemConfig
from probos.crew_profile import CallsignRegistry
from probos.identity import AgentIdentityRegistry
from probos.identity_service import IdentityService
from probos.persistent_tasks import PersistentTaskStore
from probos.runtime import ProbOSRuntime
from probos.skill_request import SkillRequestStore
from probos.substrate.registry import AgentRegistry
from probos.threads import ChatThreadStore
from probos.types import Episode, EpisodeStoreOutcome
from probos.ward_room import WardRoomService
from probos.workforce import WorkItemStore
from tests.fixtures.ad1343_seam_census import calls, function
from tests.fixtures.ad1346_effect_census import references_outside, src_sources
from tests.fixtures.ad1346_store_census import STORE_WRITE_SCOPES, StoreCheck, sql_write_points

INSTANCE_ID = "ad1346-m3e4b-ship"
VESSEL_NAME = "Ad1346m3e4b"
AGENT_A = "ad1346-m3e4b-agent-a"
AGENT_B = "ad1346-m3e4b-agent-b"
_SERVICE: Final = "src/probos/ward_room/service.py"
_HOLDERS: Final = frozenset({"_messages", "_threads"})
#: (file, enclosing scope, callee, attribute) of the two calls that hand a Ward Room sub-store on (D230).
_HAND_OFFS: Final = {
    # AD-1440 (#2338): ``lookup_record`` and ``list_room`` share this one call.
    (_SERVICE, "WardRoomService._record_lookup", "WardRoomRecordLookup", "_messages"),
    ("src/probos/startup/finalize.py", "finalize_startup", "ThreadEchoAnalyzer", "_threads"),
}
#: The module that defines each callee of ``_HAND_OFFS``.
_CALLEE_MODULES: Final = {
    "WardRoomRecordLookup": "src/probos/ward_room/lookup.py",
    "ThreadEchoAnalyzer": "src/probos/ward_room/thread_echo.py",
}
#: The fields of an answer that a fresh store draws for itself (AD-1346 M3e4d1: and a skill request's ``decided_at``).
_DRAWN: Final = frozenset({"id", "thread_id", "channel_id", "created_at", "last_activity", "edited_at", "decided_at"})
#: AD-1346 M3e4d2: a one-shot task's ``execute_at``, 2100-01-01T00:00:00Z; ``_compute_next_run`` makes it the task's
#: ``next_run_at``.
_LATER: Final = 4_102_444_800.0


class _Clock:
    """A fixed clock: no test in this file moves it."""

    def __init__(self) -> None:
        self.now = 1_000.0

    def __call__(self) -> float:
        return self.now


@pytest_asyncio.fixture
async def identity_registry(tmp_path: Path) -> AsyncIterator[AgentIdentityRegistry]:
    reg = AgentIdentityRegistry(data_dir=tmp_path / "identity")
    try:
        await reg.start()
        await reg.start(instance_id=INSTANCE_ID, vessel_name=VESSEL_NAME, version="1")
        yield reg
    finally:
        await reg.stop()


@pytest.fixture
def identities(tmp_path: Path, identity_registry: AgentIdentityRegistry) -> IdentityService:
    profiles = tmp_path / "profiles"
    profiles.mkdir()
    (profiles / "surgeon.yaml").write_text("callsign: Meridian\n", encoding="utf-8")
    callsigns = CallsignRegistry()
    callsigns.load_from_profiles(str(profiles))
    callsigns.bind_registry(AgentRegistry())
    return IdentityService(identity_registry, callsigns)


@pytest_asyncio.fixture
async def stops(tmp_path: Path) -> AsyncIterator[AgentStopService]:
    record = AgentStopService(data_dir=tmp_path / "stops")
    await record.start()
    try:
        yield record
    finally:
        await record.stop()


@pytest.fixture
def tickets(stops: AgentStopService) -> TicketRegistry:
    return TicketRegistry(stops, max_depth=1, clock=_Clock())


def _shape(value: object) -> object:
    """An answer without the fields a fresh store draws for itself."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {key: item for key, item in dataclasses.asdict(value).items() if key not in _DRAWN}
    return value


async def _drive(room: WardRoomService, memory: EpisodicMemory, phase: int) -> list[object]:
    """One round of the five checked writes and two refused ones: 10 checks, presenting ``AGENT_A`` five times,
    ``AGENT_B`` three times and None twice. Returns each answer without the fields a fresh store draws."""
    channel = await room.get_channel_by_name("All Hands")
    assert channel is not None, "premise: the default channel"
    thread = await room.create_thread(channel.id, AGENT_A, f"ad1346 m3e4b title {phase}", f"alpha bravo {phase}")
    post = await room.create_post(thread.id, AGENT_A, f"charlie delta {phase}")
    edited = await room.edit_post(post.id, AGENT_A, f"echo foxtrot {phase}")
    vote = await room.endorse(post.id, "post", AGENT_B, "up")
    refused: list[str] = []
    try:
        await room.endorse(post.id, "post", AGENT_A, "up")
    except ValueError as exc:
        refused.append(str(exc))
    try:
        await room.edit_post(post.id, AGENT_B, f"golf hotel {phase}")
    except ValueError as exc:
        refused.append(str(exc))
    stored = [
        await memory.store(Episode(id=f"ad1346-m3e4b-{phase}-{key}", user_input=f"ad1346 m3e4b {word} {phase}", agent_ids=ids))
        for key, word, ids in (
            ("a", "kilo", [AGENT_A]), ("ba", "lima", [AGENT_B, AGENT_A]), ("b", "mike", [AGENT_B]), ("none", "november", []),
        )
    ]
    return [_shape(thread), _shape(post), _shape(edited), vote, refused, stored]


def _config(*, shadow_enabled: bool) -> SystemConfig:
    config = SystemConfig()
    config.admission.shadow_enabled = shadow_enabled
    config.ward_room.enabled = True  # WardRoomConfig.enabled is off by default
    config.skill_requests.enabled = True  # AD-1346 M3e4d1: SkillRequestConfig.enabled is off by default
    config.persistent_tasks.enabled = True  # AD-1346 M3e4d2: PersistentTasksConfig.enabled is off by default
    config.workforce.enabled = True  # AD-1346 M3e4d8: WorkforceConfig.enabled is off by default
    config.onboarding.naming_ceremony = False
    config.proactive_cognitive.enabled = False
    config.qa.enabled = False
    return config


def _scoped(tree: ast.Module) -> list[tuple[str, ast.AST]]:
    """Each node of one module with its enclosing class and function names, joined as the census joins a scope."""
    found: list[tuple[str, ast.AST]] = []

    def walk(node: ast.AST, scope: tuple[str, ...]) -> None:
        for child in ast.iter_child_nodes(node):
            found.append((".".join(scope) or "<module>", child))
            named = isinstance(child, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
            walk(child, (*scope, child.name) if named else scope)

    walk(tree, ())
    return found


def _holder(node: object, rel: str) -> str | None:
    """The attribute a node reads when it is ``self._messages`` or ``self._threads`` in the Ward Room service, or
    either read from a name or attribute ending in ``ward_room`` in another module; else None."""
    if not isinstance(node, ast.Attribute) or node.attr not in _HOLDERS:
        return None
    base = node.value
    name = base.id if isinstance(base, ast.Name) else base.attr if isinstance(base, ast.Attribute) else ""
    wanted = name == "self" if rel == _SERVICE else name.endswith("ward_room")
    return node.attr if wanted else None


def test_each_store_write_check_is_one_statement_in_its_place() -> None:
    """WM1 (D229, D231, D232; AD-1346 M3e4d1: D285; AD-1346 M3e4d2: D292; AD-1346 M3e4d3: D299; AD-1346 M3e4d4: D307;
    AD-1346 M3e4d5: D314; AD-1346 M3e4d6: D321; AD-1346 M3e4d7: D328; AD-1346 M3e4d8: D335; kills EV-2, EV-10, ED-1,
    ED-2, ED-3, ED-10, EY-1, EY-6, EU-1, EU-3, EU-8, EO-1, EO-7, ET-1, ET-2, ET-9, RQ-1, RQ-2, RQ-8, AV-1, AV-2, WF-1)."""
    lines: dict[tuple[str, str], list[int]] = {}
    for path, scope, line in sql_write_points():
        lines.setdefault((path, scope), []).append(line)
    checks = [(site, cover) for site, cover in STORE_WRITE_SCOPES.items() if isinstance(cover, StoreCheck)]
    assert len(checks) == 20, checks
    for (path, scope), cover in checks:
        fn = function(*cover.check)
        found = [node for node in ast.walk(fn) if calls("check_at")(node)]
        assert len(found) == 1, (cover.check, len(found))
        call = found[0]
        assert [ast.unparse(arg) for arg in call.args] == ["self._admission"], cover.check
        keywords = {keyword.arg: ast.unparse(keyword.value) for keyword in call.keywords}
        assert keywords == {"effect": "EFFECT_STORE_WRITE", "presented_id": cover.presented}, (cover.check, keywords)
        index = next((i for i, stmt in enumerate(fn.body) if isinstance(stmt, ast.Expr) and stmt.value is call), None)
        assert index is not None, (cover.check, "the check is a statement of the function's own body")
        if cover.via:
            guard, after = ast.unparse(fn.body[index - 1]), ast.unparse(fn.body[index + 1])
            assert index == 1 and "self._require_visitor" in guard, (cover.check, guard)
            assert after.startswith(f"return await self.{cover.via}.{scope.rsplit('.', 1)[1]}("), (cover.check, after)
        elif cover.check == (path, scope):
            assert call.lineno < min(lines[(path, scope)]), cover.check
        else:  # AD-1346 M3e4d6 (D321): a module-level scope of the check function's file, reached only through it
            assert cover.check[0] == path and "." not in scope, (cover.check, scope)
            reached = [node for node in ast.walk(fn) if calls(scope)(node)]
            assert len(reached) == 1 and call.lineno < reached[0].lineno, (cover.check, scope, len(reached))
            assert references_outside(ast.parse(src_sources()[path], filename=path), scope, (cover.check[1],), strings=True) == [], (cover.check, scope)
            assert [rel for rel, source in src_sources().items() if rel != path and scope in source] == [], scope


def test_the_ward_rooms_write_methods_are_reached_only_through_their_checks() -> None:
    """WM2 (D230; kills EV-11)."""
    rows = [(scope, cover) for (_path, scope), cover in STORE_WRITE_SCOPES.items() if isinstance(cover, StoreCheck) and cover.via]
    routes = {(cover.via, scope.rsplit(".", 1)[1]): cover.check for scope, cover in rows}
    owners = {scope.split(".", 1)[0] for scope, _cover in rows}
    assert len(routes) == 4 and owners == {"MessageStore", "ThreadManager"}, (sorted(routes), owners)
    chains: set[tuple[str, str, str, str]] = set()
    named: set[str] = set()
    handed: set[tuple[str, str, str, str]] = set()
    for rel, source in src_sources().items():
        if not any(word in source for word in (*_HOLDERS, *owners)):
            continue
        for scope, node in _scoped(ast.parse(source, filename=rel)):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Attribute) and (node.value.attr, node.attr) in routes:
                chains.add((rel, scope, node.value.attr, node.attr))
            if isinstance(node, ast.Name) and node.id in owners:
                named.add(rel)
            if isinstance(node, ast.Call):
                for value in (*node.args, *(keyword.value for keyword in node.keywords)):
                    holder = _holder(value, rel)
                    if holder is not None:
                        handed.add((rel, scope, ast.unparse(node.func), holder))
            if isinstance(node, (ast.Assign, ast.AnnAssign, ast.Return)):
                holder = _holder(node.value, rel)
                if holder is not None:
                    handed.add((rel, scope, "=", holder))
    assert chains == {(*check, via, method) for (via, method), check in routes.items()}, sorted(chains)
    assert named == {_SERVICE}, sorted(named)
    assert handed == _HAND_OFFS, sorted(handed)
    for callee, rel in _CALLEE_MODULES.items():
        tree = ast.parse(src_sources()[rel], filename=rel)
        assert any(isinstance(node, ast.ClassDef) and node.name == callee for node in tree.body), (rel, callee)
        assert [hit for _via, method in routes for hit in references_outside(tree, method, ())] == [], rel


async def test_each_check_counts_missing_live_mismatch_and_revoked_and_a_post_counts_its_episode(
    tmp_path: Path, identities: IdentityService, stops: AgentStopService, tickets: TicketRegistry,
) -> None:
    """WM3 (#1604 property 1 at the Ward Room's and the episodic store's five checks; D234; kills EV-1, EV-3, EV-4, EV-5, EV-6, EV-12)."""
    service = AdmissionService(identities, stops, tickets=tickets, loop=asyncio.get_running_loop())
    room = WardRoomService(db_path=str(tmp_path / "ward_room.db"))
    memory = EpisodicMemory(db_path=str(tmp_path / "episodic" / "episodes.db"))
    chained = WardRoomService(db_path=str(tmp_path / "chained.db"), episodic_memory=memory)
    for each in (room, memory, chained):
        await each.start()
        each.set_admission(service)
    try:
        await _drive(room, memory, 1)
        hold = service.hold(presented_id=AGENT_A, work_kind="agentic_run", seam="agentic_run", child=False)
        try:
            await _drive(room, memory, 2)
            await stops.issue_stop(AGENT_A, reason="ad1346-m3e4b: the Captain stops the held work")
            await _drive(room, memory, 3)
        finally:
            hold.end()
        assert tickets.tally() == {
            ("issue", "ticket_issued"): 1,
            ("store_write", "ticket_missing"): 10, ("store_write", "ticket_live"): 7,
            ("store_write", "ticket_principal_mismatch"): 3, ("store_write", "ticket_revoked"): 10,
        }
        channel = await chained.get_channel_by_name("All Hands")
        assert channel is not None, "premise: the default channel"
        thread = await chained.create_thread(channel.id, AGENT_A, "ad1346 m3e4b chained", "oscar papa")
        await chained.create_post(thread.id, AGENT_A, "quebec romeo")
        assert tickets.tally()[("store_write", "ticket_missing")] == 14, "a thread and a post each count their episode's store too"
        assert service.failures == 0
    finally:
        for each in (chained, memory, room):
            await each.stop()


async def test_with_and_without_the_service_the_checked_writes_answer_identically(
    tmp_path: Path, identities: IdentityService, stops: AgentStopService, tickets: TicketRegistry,
) -> None:
    """WM4 (#1604 property 12 at the Ward Room's and the episodic store's five checks)."""
    service = AdmissionService(identities, stops, tickets=tickets, loop=asyncio.get_running_loop())
    rooms = [WardRoomService(db_path=str(tmp_path / f"ward_room_{i}.db")) for i in (0, 1)]
    memories = [EpisodicMemory(db_path=str(tmp_path / f"episodic_{i}" / "episodes.db")) for i in (0, 1)]
    for room, memory, held in zip(rooms, memories, (service, None)):
        await room.start()
        await memory.start()
        room.set_admission(held)
        memory.set_admission(held)
    try:
        first = [await _drive(room, memory, 1) for room, memory in zip(rooms, memories)]
        hold = service.hold(presented_id=AGENT_A, work_kind="agentic_run", seam="agentic_run", child=False)
        try:
            second = [await _drive(room, memory, 2) for room, memory in zip(rooms, memories)]
            await stops.issue_stop(AGENT_A, reason="ad1346-m3e4b: the golden test's stop")
            third = [await _drive(room, memory, 3) for room, memory in zip(rooms, memories)]
        finally:
            hold.end()
    finally:
        for room, memory in zip(rooms, memories):
            await memory.stop()
            await room.stop()
    assert first[0] == first[1] and second[0] == second[1] and third[0] == third[1]
    assert first[0][4] == ["Cannot endorse own content", "Only the original author can edit"], "premise: both refusals"
    assert first[0][5][:3] == [EpisodeStoreOutcome.STORED] * 3, "premise: the episodes were stored"
    assert tickets.tally() == {
        ("issue", "ticket_issued"): 1,
        ("store_write", "ticket_missing"): 10, ("store_write", "ticket_live"): 7,
        ("store_write", "ticket_principal_mismatch"): 3, ("store_write", "ticket_revoked"): 10,
    }
    assert service.failures == 0


async def test_a_booted_runtime_hands_its_service_to_the_ward_room_and_the_episodic_store(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """WM5 (D233: the production hand-off; AD-1346 M3e4d1: D286; AD-1346 M3e4d2: D293; AD-1346 M3e4d3: D300; AD-1346
    M3e4d4: D308; AD-1346 M3e4d5: D315; AD-1346 M3e4d6: D322; AD-1346 M3e4d7: D329; AD-1346 M3e4d8: D336; kills EV-7,
    EV-8, ED-5, ED-6, EY-3, EU-5, EO-3, EO-5, RQ-6, RQ-7, AV-6, WF-4)."""
    memory = EpisodicMemory(db_path=str(tmp_path / "on" / "episodic" / "episodes.db"))
    config = _config(shadow_enabled=True)
    config.assignments.enabled = True  # AD-1346 M3e4d4: AssignmentConfig.enabled is off by default; the second runtime keeps it off
    runtime = ProbOSRuntime(
        config=config, data_dir=tmp_path / "on" / "data", llm_client=MockLLMClient(),
        episodic_memory=memory,
    )
    await asyncio.wait_for(runtime.start(), timeout=600)
    try:
        service = runtime.admission_service
        room = runtime.ward_room
        assert type(service) is AdmissionService and type(room) is WardRoomService, "premise: the boot built both"
        assert vars(room)["_admission"] is service and vars(memory)["_admission"] is service
        notes, skills = runtime.clinical_notes_store, runtime.skill_request_store
        assert type(notes) is ClinicalNotesStore and type(skills) is SkillRequestStore, "premise: the boot built both stores"
        assert vars(notes)["_admission"] is service and vars(skills)["_admission"] is service  # AD-1346 M3e4d1
        seen: list[tuple[bool, object]] = []

        def record(self: AdmissionService, *, effect: str, presented_id: object) -> None:
            if effect == EFFECT_STORE_WRITE:
                seen.append((self is service, presented_id))

        monkeypatch.setattr(AdmissionService, "check_ticket", record)
        channel = await room.get_channel_by_name("All Hands")
        assert channel is not None, "premise: the default channel"
        await room.create_thread(channel.id, AGENT_A, "ad1346 m3e4b boot", "sierra tango")
        await memory.store(Episode(id="ad1346-m3e4b-boot", user_input="ad1346 m3e4b uniform", agent_ids=[AGENT_B]))
        assert (True, AGENT_A) in seen and (True, AGENT_B) in seen and all(ours for ours, _id in seen), seen
        marks = [len(seen)]  # AD-1346 M3e4d1: the check each of the next three calls records first
        await notes.write_note(target_agent_id=AGENT_A, author_agent_id=AGENT_B, body="ad1346 m3e4d1 victor")
        marks.append(len(seen))
        filed = await skills.file_request(AGENT_A, "ad1346-m3e4d1-skill", justification="ad1346 m3e4d1 whiskey")
        marks.append(len(seen))
        await skills.decide(filed.id, True, reason="ad1346 m3e4d1 xray", decided_by=AGENT_B)
        assert [seen[mark] for mark in marks] == [(True, AGENT_B), (True, AGENT_A), (True, AGENT_B)], (marks, seen)
        tasks = runtime.persistent_task_store  # AD-1346 M3e4d2
        assert type(tasks) is PersistentTaskStore and vars(tasks)["_admission"] is service, "the boot built and handed it"
        task_mark = len(seen)
        await tasks.create_task("ad1346 m3e4d2 yankee", execute_at=_LATER, created_by=AGENT_A)
        assert seen[task_mark] == (True, AGENT_A), (task_mark, seen)
        chats = runtime.chat_thread_store  # AD-1346 M3e4d3
        assert type(chats) is ChatThreadStore and vars(chats)["_admission"] is service, "the runtime built and handed it"
        chat_marks = [len(seen)]
        chat = chats.create_thread(title="ad1346 m3e4d3 juliett", participants=[AGENT_A], metadata={"created_by_agent": AGENT_A})
        chat_marks.append(len(seen))
        chats.append_message(chat.id, author_id=AGENT_B, role="agent", body="ad1346 m3e4d3 kilo")
        assert [seen[mark] for mark in chat_marks] == [(True, AGENT_A), (True, AGENT_B)], (chat_marks, seen)
        assignments = runtime.assignment_service  # AD-1346 M3e4d4
        assert type(assignments) is AssignmentService and vars(assignments)["_admission"] is service, "the boot built and handed it"
        assignment_mark = len(seen)
        await assignments.create_assignment("ad1346 m3e4d4 oscar", "working_group", AGENT_A, [AGENT_A], mission="ad1346 m3e4d4 papa")
        assert (True, AGENT_A) in seen[assignment_mark:], (assignment_mark, seen)
        assert vars(room._channels)["_admission"] is service, "AD-1346 M3e4d5: the Ward Room handed it on to its channel manager"
        channel_marks = [len(seen)]
        await room.create_channel("ad1346 m3e4d5 golf", "custom", AGENT_B, description="ad1346 m3e4d5 hotel")
        channel_marks.append(len(seen))
        await room.get_or_create_dm_channel(AGENT_A, "peer9-ad1346-m3e4d5")
        assert [seen[mark] for mark in channel_marks] == [(True, AGENT_B), (True, AGENT_A)], (channel_marks, seen)
        requests = runtime.capability_request_store  # AD-1346 M3e4d6
        assert type(requests) is CapabilityRequestStore and vars(requests)["_admission"] is service, "the boot built it with the service"
        request_marks = [len(seen)]
        filed = await requests.file_request(AGENT_A, "grant", "ad1346-m3e4d6-hotel", rationale="ad1346 m3e4d6 india")
        request_marks.append(len(seen))
        await requests.decide(filed.id, False, reason="ad1346 m3e4d6 juliett", decided_by=AGENT_B)
        assert [seen[mark] for mark in request_marks] == [(True, AGENT_A), (True, AGENT_B)], (request_marks, seen)
        artifacts = runtime.artifact_store  # AD-1346 M3e4d7
        assert type(artifacts) is ArtifactStore and vars(artifacts)["_admission"] is service, "the runtime built and handed it"
        artifact_marks = [len(seen)]
        artifacts.add_version(
            thread_id="ad1346-m3e4d7-boot", name="ad1346 m3e4d7 kilo", content_hash="ad1346-m3e4d7-lima", mime="text/plain",
            size_bytes=1, created_by=AGENT_A,
        )
        artifact_marks.append(len(seen))
        artifacts.reconcile_exact_version(
            thread_id="ad1346-m3e4d7-boot", name="ad1346 m3e4d7 mike", content_hash="ad1346-m3e4d7-november",
            mime="text/plain", size_bytes=1, created_by=AGENT_B,
        )
        assert [seen[mark] for mark in artifact_marks] == [(True, AGENT_A), (True, AGENT_B)], (artifact_marks, seen)
        work = runtime.work_item_store  # AD-1346 M3e4d8
        assert type(work) is WorkItemStore and vars(work)["_admission"] is service, "the boot built it with the service"
        work_mark = len(seen)
        await work.create_work_item(title="ad1346 m3e4d8 oscar", created_by=AGENT_A)
        assert seen[work_mark] == (True, AGENT_A), (work_mark, seen)
    finally:
        await asyncio.wait_for(runtime.stop(), timeout=600)
    off_memory = EpisodicMemory(db_path=str(tmp_path / "off" / "episodic" / "episodes.db"))
    off = ProbOSRuntime(
        config=_config(shadow_enabled=False), data_dir=tmp_path / "off" / "data", llm_client=MockLLMClient(),
        episodic_memory=off_memory,
    )
    await asyncio.wait_for(off.start(), timeout=600)
    try:
        assert off.admission_service is None and type(off.ward_room) is WardRoomService, "premise: shadow off, Ward Room on"
        assert vars(off.ward_room)["_admission"] is None and vars(off_memory)["_admission"] is None
        off_notes, off_skills = off.clinical_notes_store, off.skill_request_store
        assert type(off_notes) is ClinicalNotesStore and type(off_skills) is SkillRequestStore, "premise: both stores built"
        assert vars(off_notes)["_admission"] is None and vars(off_skills)["_admission"] is None  # AD-1346 M3e4d1
        off_tasks = off.persistent_task_store  # AD-1346 M3e4d2
        assert type(off_tasks) is PersistentTaskStore and vars(off_tasks)["_admission"] is None, "built and handed None"
        off_chats = off.chat_thread_store  # AD-1346 M3e4d3
        assert type(off_chats) is ChatThreadStore and vars(off_chats)["_admission"] is None, "built and handed None"
        assert off.assignment_service is None, "premise: assignments off; the hand-off's isinstance passes over None"  # AD-1346 M3e4d4
        assert vars(off.ward_room._channels)["_admission"] is None, "AD-1346 M3e4d5: the Ward Room handed None on to its channel manager"
        off_requests = off.capability_request_store  # AD-1346 M3e4d6
        assert type(off_requests) is CapabilityRequestStore and vars(off_requests)["_admission"] is None, "built with None"
        off_artifacts = off.artifact_store  # AD-1346 M3e4d7
        assert type(off_artifacts) is ArtifactStore and vars(off_artifacts)["_admission"] is None, "built and handed None"
        off_work = off.work_item_store  # AD-1346 M3e4d8
        assert type(off_work) is WorkItemStore and vars(off_work)["_admission"] is None, "built with None"
    finally:
        await asyncio.wait_for(off.stop(), timeout=600)


async def _note_file_decide(notes: ClinicalNotesStore, skills: SkillRequestStore, phase: int) -> list[object]:
    """AD-1346 M3e4d1: one round of four checked writes: a note by ``AGENT_A`` and one by ``AGENT_B``, a filing by
    ``AGENT_A`` and its decision by ``AGENT_B``. Returns each answer without the fields a fresh store draws."""
    answers: list[object] = [
        _shape(await notes.write_note(target_agent_id=AGENT_B, author_agent_id=AGENT_A, body=f"ad1346 m3e4d1 alpha {phase}")),
        _shape(await notes.write_note(target_agent_id=AGENT_A, author_agent_id=AGENT_B, body=f"ad1346 m3e4d1 bravo {phase}")),
    ]
    filed = await skills.file_request(AGENT_A, f"ad1346-m3e4d1-skill-{phase}", justification=f"ad1346 m3e4d1 charlie {phase}")
    answers.append(_shape(filed))
    answers.append(_shape(await skills.decide(filed.id, True, reason=f"ad1346 m3e4d1 delta {phase}", decided_by=AGENT_B)))
    return answers


async def test_the_note_filing_and_decision_checks_count_missing_live_mismatch_and_revoked(
    tmp_path: Path, identities: IdentityService, stops: AgentStopService, tickets: TicketRegistry,
) -> None:
    """WM6 (#1604 property 1 at the three AD-1346 M3e4d1 checks; D285; kills ED-4, ED-7, ED-8)."""
    service = AdmissionService(identities, stops, tickets=tickets, loop=asyncio.get_running_loop())
    notes = ClinicalNotesStore(db_path=str(tmp_path / "clinical_notes.db"))
    skills = SkillRequestStore(db_path=str(tmp_path / "skill_requests.db"))
    await notes.start()
    await skills.start()
    notes.set_admission(service)
    skills.set_admission(service)
    try:
        await _note_file_decide(notes, skills, 1)
        hold = service.hold(presented_id=AGENT_A, work_kind="agentic_run", seam="agentic_run", child=False)
        try:
            await _note_file_decide(notes, skills, 2)
            await stops.issue_stop(AGENT_A, reason="ad1346-m3e4d1: the Captain stops the held work")
            await _note_file_decide(notes, skills, 3)
        finally:
            hold.end()
        assert tickets.tally() == {
            ("issue", "ticket_issued"): 1,
            ("store_write", "ticket_missing"): 4, ("store_write", "ticket_live"): 2,
            ("store_write", "ticket_principal_mismatch"): 2, ("store_write", "ticket_revoked"): 4,
        }
        assert service.failures == 0
    finally:
        await skills.stop()
        await notes.stop()


async def test_with_and_without_the_service_the_note_filing_and_decision_answer_identically(
    tmp_path: Path, identities: IdentityService, stops: AgentStopService, tickets: TicketRegistry,
) -> None:
    """WM7 (#1604 property 12 at the three AD-1346 M3e4d1 checks; D287)."""
    service = AdmissionService(identities, stops, tickets=tickets, loop=asyncio.get_running_loop())
    pairs = [
        (ClinicalNotesStore(db_path=str(tmp_path / f"clinical_notes_{i}.db")), SkillRequestStore(db_path=str(tmp_path / f"skill_requests_{i}.db")))
        for i in (0, 1)
    ]
    for (notes, skills), held in zip(pairs, (service, None)):
        await notes.start()
        await skills.start()
        notes.set_admission(held)
        skills.set_admission(held)
    try:
        first = [await _note_file_decide(notes, skills, 1) for notes, skills in pairs]
        hold = service.hold(presented_id=AGENT_A, work_kind="agentic_run", seam="agentic_run", child=False)
        try:
            second = [await _note_file_decide(notes, skills, 2) for notes, skills in pairs]
            await stops.issue_stop(AGENT_A, reason="ad1346-m3e4d1: the golden test's stop")
            third = [await _note_file_decide(notes, skills, 3) for notes, skills in pairs]
        finally:
            hold.end()
    finally:
        for notes, skills in pairs:
            await skills.stop()
            await notes.stop()
    assert first[0] == first[1] and second[0] == second[1] and third[0] == third[1]
    assert first[0][0]["author_agent_id"] == AGENT_A, "premise: the note was stored with its author"
    assert first[0][3]["status"] == "approved" and first[0][3]["decided_by"] == AGENT_B, "premise: the decision was stored"
    assert tickets.tally() == {
        ("issue", "ticket_issued"): 1,
        ("store_write", "ticket_missing"): 4, ("store_write", "ticket_live"): 2,
        ("store_write", "ticket_principal_mismatch"): 2, ("store_write", "ticket_revoked"): 4,
    }
    assert service.failures == 0


async def _create_two_tasks(store: PersistentTaskStore, phase: int) -> list[object]:
    """AD-1346 M3e4d2: one round of two checked writes: a task created by ``AGENT_A`` and one by ``AGENT_B``. Returns
    each answer without the fields a fresh store draws."""
    return [
        _shape(await store.create_task(f"ad1346 m3e4d2 echo {phase}", execute_at=_LATER, created_by=AGENT_A)),
        _shape(await store.create_task(f"ad1346 m3e4d2 foxtrot {phase}", execute_at=_LATER, created_by=AGENT_B)),
    ]


async def test_the_task_creation_check_counts_missing_live_mismatch_and_revoked(
    tmp_path: Path, identities: IdentityService, stops: AgentStopService, tickets: TicketRegistry,
) -> None:
    """WM8 (#1604 property 1 at the AD-1346 M3e4d2 check; D292; kills EY-2, EY-4)."""
    service = AdmissionService(identities, stops, tickets=tickets, loop=asyncio.get_running_loop())
    store = PersistentTaskStore(db_path=str(tmp_path / "scheduled_tasks.db"))
    await store.start()
    store.set_admission(service)
    try:
        await _create_two_tasks(store, 1)
        hold = service.hold(presented_id=AGENT_A, work_kind="agentic_run", seam="agentic_run", child=False)
        try:
            await _create_two_tasks(store, 2)
            await stops.issue_stop(AGENT_A, reason="ad1346-m3e4d2: the Captain stops the held work")
            await _create_two_tasks(store, 3)
        finally:
            hold.end()
        assert tickets.tally() == {
            ("issue", "ticket_issued"): 1,
            ("store_write", "ticket_missing"): 2, ("store_write", "ticket_live"): 1,
            ("store_write", "ticket_principal_mismatch"): 1, ("store_write", "ticket_revoked"): 2,
        }
        assert service.failures == 0
    finally:
        await store.stop()


async def test_with_and_without_the_service_the_task_creations_answer_identically(
    tmp_path: Path, identities: IdentityService, stops: AgentStopService, tickets: TicketRegistry,
) -> None:
    """WM9 (#1604 property 12 at the AD-1346 M3e4d2 check; D294)."""
    service = AdmissionService(identities, stops, tickets=tickets, loop=asyncio.get_running_loop())
    stores = [PersistentTaskStore(db_path=str(tmp_path / f"scheduled_tasks_{i}.db")) for i in (0, 1)]
    for store, held in zip(stores, (service, None)):
        await store.start()
        store.set_admission(held)
    try:
        first = [await _create_two_tasks(store, 1) for store in stores]
        hold = service.hold(presented_id=AGENT_A, work_kind="agentic_run", seam="agentic_run", child=False)
        try:
            second = [await _create_two_tasks(store, 2) for store in stores]
            await stops.issue_stop(AGENT_A, reason="ad1346-m3e4d2: the golden test's stop")
            third = [await _create_two_tasks(store, 3) for store in stores]
        finally:
            hold.end()
    finally:
        for store in stores:
            await store.stop()
    assert first[0] == first[1] and second[0] == second[1] and third[0] == third[1]
    assert first[0][0]["created_by"] == AGENT_A and first[0][0]["next_run_at"] == _LATER, "premise: the answer's creator and next run"
    assert tickets.tally() == {
        ("issue", "ticket_issued"): 1,
        ("store_write", "ticket_missing"): 2, ("store_write", "ticket_live"): 1,
        ("store_write", "ticket_principal_mismatch"): 1, ("store_write", "ticket_revoked"): 2,
    }
    assert service.failures == 0


async def _chat_round(store: ChatThreadStore, phase: int) -> list[object]:
    """AD-1346 M3e4d3: one round of three checked writes: a thread ``AGENT_A`` creates, a message by ``AGENT_B``, and a
    message by ``AGENT_A`` appended through ``asyncio.to_thread``. Returns each answer without the fields a fresh store
    draws."""
    thread = store.create_thread(
        title=f"ad1346 m3e4d3 golf {phase}", participants=[AGENT_A, AGENT_B], metadata={"created_by_agent": AGENT_A},
    )
    first = store.append_message(thread.id, author_id=AGENT_B, role="agent", body=f"ad1346 m3e4d3 hotel {phase}")
    second = await asyncio.to_thread(
        store.append_message, thread.id, author_id=AGENT_A, role="agent", body=f"ad1346 m3e4d3 india {phase}",
    )
    for _ in range(3):
        await asyncio.sleep(0)
    return [_shape(thread), _shape(first), _shape(second)]


async def test_the_thread_and_message_checks_count_missing_live_mismatch_and_revoked(
    tmp_path: Path, identities: IdentityService, stops: AgentStopService, tickets: TicketRegistry,
) -> None:
    """WM10 (#1604 property 1 at the two AD-1346 M3e4d3 checks; D299, D301; kills EU-2, EU-4, EU-6)."""
    service = AdmissionService(identities, stops, tickets=tickets, loop=asyncio.get_running_loop())
    store = ChatThreadStore(tmp_path / "chat_threads.db", clock=_Clock())
    store.set_admission(service)
    await _chat_round(store, 1)
    hold = service.hold(presented_id=AGENT_A, work_kind="agentic_run", seam="agentic_run", child=False)
    try:
        await _chat_round(store, 2)
        await stops.issue_stop(AGENT_A, reason="ad1346-m3e4d3: the Captain stops the held work")
        await _chat_round(store, 3)
    finally:
        hold.end()
    assert tickets.tally() == {
        ("issue", "ticket_issued"): 1,
        ("store_write", "ticket_missing"): 3, ("store_write", "ticket_live"): 2,
        ("store_write", "ticket_principal_mismatch"): 1, ("store_write", "ticket_revoked"): 3,
    }
    assert service.off_loop_checks() == {"store_write": 3}
    assert service.failures == 0


async def test_with_and_without_the_service_the_thread_and_message_writes_answer_identically(
    tmp_path: Path, identities: IdentityService, stops: AgentStopService, tickets: TicketRegistry,
) -> None:
    """WM11 (#1604 property 12 at the two AD-1346 M3e4d3 checks; D302)."""
    service = AdmissionService(identities, stops, tickets=tickets, loop=asyncio.get_running_loop())
    stores = [ChatThreadStore(tmp_path / f"chat_threads_{i}.db", clock=_Clock()) for i in (0, 1)]
    for store, held in zip(stores, (service, None)):
        store.set_admission(held)
    first = [await _chat_round(store, 1) for store in stores]
    hold = service.hold(presented_id=AGENT_A, work_kind="agentic_run", seam="agentic_run", child=False)
    try:
        second = [await _chat_round(store, 2) for store in stores]
        await stops.issue_stop(AGENT_A, reason="ad1346-m3e4d3: the golden test's stop")
        third = [await _chat_round(store, 3) for store in stores]
    finally:
        hold.end()
    assert first[0] == first[1] and second[0] == second[1] and third[0] == third[1]
    assert first[0][0]["metadata"] == {"created_by_agent": AGENT_A} and first[0][1]["author_id"] == AGENT_B, "premise: the answers' creator and author"
    assert tickets.tally() == {
        ("issue", "ticket_issued"): 1,
        ("store_write", "ticket_missing"): 3, ("store_write", "ticket_live"): 2,
        ("store_write", "ticket_principal_mismatch"): 1, ("store_write", "ticket_revoked"): 3,
    }
    assert service.off_loop_checks() == {"store_write": 3}
    assert service.failures == 0


async def _assignment_round(assignments: AssignmentService, phase: int) -> list[object]:
    """AD-1346 M3e4d4: one round of two checked creations, by ``AGENT_A`` and by ``AGENT_B``, and a third by ``AGENT_A``
    with the first's name, which ``create_assignment`` refuses before its check. Returns each answer without the fields
    a fresh service draws, and the refusal's text."""
    first = await assignments.create_assignment(
        f"ad1346 m3e4d4 quebec {phase}", "working_group", AGENT_A, [AGENT_A, AGENT_B], mission=f"ad1346 m3e4d4 romeo {phase}",
    )
    second = await assignments.create_assignment(
        f"ad1346 m3e4d4 sierra {phase}", "away_team", AGENT_B, [AGENT_B], mission=f"ad1346 m3e4d4 tango {phase}",
    )
    refused: list[str] = []
    try:
        await assignments.create_assignment(f"ad1346 m3e4d4 quebec {phase}", "working_group", AGENT_A, [AGENT_A])
    except ValueError as exc:
        refused.append(str(exc))
    return [_shape(first), _shape(second), refused]


async def test_the_assignment_creation_check_counts_missing_live_mismatch_and_revoked(
    tmp_path: Path, identities: IdentityService, stops: AgentStopService, tickets: TicketRegistry,
) -> None:
    """WM12 (#1604 property 1 at the AD-1346 M3e4d4 check; D307; kills EO-2, EO-4)."""
    service = AdmissionService(identities, stops, tickets=tickets, loop=asyncio.get_running_loop())
    assignments = AssignmentService(db_path=str(tmp_path / "assignments.db"))
    await assignments.start()
    assignments.set_admission(service)
    try:
        await _assignment_round(assignments, 1)
        hold = service.hold(presented_id=AGENT_A, work_kind="agentic_run", seam="agentic_run", child=False)
        try:
            await _assignment_round(assignments, 2)
            await stops.issue_stop(AGENT_A, reason="ad1346-m3e4d4: the Captain stops the held work")
            await _assignment_round(assignments, 3)
        finally:
            hold.end()
        assert tickets.tally() == {
            ("issue", "ticket_issued"): 1,
            ("store_write", "ticket_missing"): 2, ("store_write", "ticket_live"): 1,
            ("store_write", "ticket_principal_mismatch"): 1, ("store_write", "ticket_revoked"): 2,
        }
        assert service.failures == 0
    finally:
        await assignments.stop()


async def test_with_and_without_the_service_the_assignment_creations_answer_identically(
    tmp_path: Path, identities: IdentityService, stops: AgentStopService, tickets: TicketRegistry,
) -> None:
    """WM13 (#1604 property 12 at the AD-1346 M3e4d4 check; D309)."""
    service = AdmissionService(identities, stops, tickets=tickets, loop=asyncio.get_running_loop())
    services = [AssignmentService(db_path=str(tmp_path / f"assignments_{i}.db")) for i in (0, 1)]
    for assignments, held in zip(services, (service, None)):
        await assignments.start()
        assignments.set_admission(held)
    try:
        first = [await _assignment_round(assignments, 1) for assignments in services]
        hold = service.hold(presented_id=AGENT_A, work_kind="agentic_run", seam="agentic_run", child=False)
        try:
            second = [await _assignment_round(assignments, 2) for assignments in services]
            await stops.issue_stop(AGENT_A, reason="ad1346-m3e4d4: the golden test's stop")
            third = [await _assignment_round(assignments, 3) for assignments in services]
        finally:
            hold.end()
    finally:
        for assignments in services:
            await assignments.stop()
    assert first[0] == first[1] and second[0] == second[1] and third[0] == third[1]
    assert first[0][0]["created_by"] == AGENT_A and first[0][2] == ["Active assignment 'ad1346 m3e4d4 quebec 1' already exists"], "premise: the answer's creator and the refusal"
    assert tickets.tally() == {
        ("issue", "ticket_issued"): 1,
        ("store_write", "ticket_missing"): 2, ("store_write", "ticket_live"): 1,
        ("store_write", "ticket_principal_mismatch"): 1, ("store_write", "ticket_revoked"): 2,
    }
    assert service.failures == 0


async def _channel_round(room: WardRoomService, phase: int) -> list[object]:
    """AD-1346 M3e4d5: one round of three checked creations, a channel by ``AGENT_A``, a DM channel ``AGENT_A`` opens
    with a peer and a channel by ``AGENT_B``, then two calls that check nothing: the same DM channel again, which
    ``get_or_create_dm_channel`` returns before its check, and a channel with the first's name, which ``create_channel``
    refuses before its check. Returns each answer without the fields a fresh store draws, and the refusal's text."""
    peer = f"peer{phase}-ad1346-m3e4d5"
    first = await room.create_channel(f"ad1346 m3e4d5 alpha {phase}", "custom", AGENT_A, description=f"ad1346 m3e4d5 bravo {phase}")
    dm = await room.get_or_create_dm_channel(AGENT_A, peer, callsign_a="Alpha", callsign_b="Peer")
    second = await room.create_channel(f"ad1346 m3e4d5 charlie {phase}", "custom", AGENT_B, description=f"ad1346 m3e4d5 delta {phase}")
    again = await room.get_or_create_dm_channel(AGENT_A, peer, callsign_a="Alpha", callsign_b="Peer")
    refused: list[str] = []
    try:
        await room.create_channel(f"ad1346 m3e4d5 alpha {phase}", "custom", AGENT_A)
    except ValueError as exc:
        refused.append(str(exc))
    return [_shape(first), _shape(dm), _shape(second), _shape(again), refused]


async def test_the_channel_creation_checks_count_missing_live_mismatch_and_revoked(
    tmp_path: Path, identities: IdentityService, stops: AgentStopService, tickets: TicketRegistry,
) -> None:
    """WM14 (#1604 property 1 at the two AD-1346 M3e4d5 checks; D314, D315; kills ET-3, ET-4, ET-5, ET-6, ET-7)."""
    service = AdmissionService(identities, stops, tickets=tickets, loop=asyncio.get_running_loop())
    room = WardRoomService(db_path=str(tmp_path / "ward_room.db"))
    room.set_admission(service)  # before start: the Ward Room has no channel manager to hand it on to
    await room.start()
    room.set_admission(service)
    try:
        await _channel_round(room, 1)
        hold = service.hold(presented_id=AGENT_A, work_kind="agentic_run", seam="agentic_run", child=False)
        try:
            await _channel_round(room, 2)
            await stops.issue_stop(AGENT_A, reason="ad1346-m3e4d5: the Captain stops the held work")
            await _channel_round(room, 3)
        finally:
            hold.end()
        assert tickets.tally() == {
            ("issue", "ticket_issued"): 1,
            ("store_write", "ticket_missing"): 3, ("store_write", "ticket_live"): 2,
            ("store_write", "ticket_principal_mismatch"): 1, ("store_write", "ticket_revoked"): 3,
        }
        assert service.failures == 0
    finally:
        await room.stop()


async def test_with_and_without_the_service_the_channel_creations_answer_identically(
    tmp_path: Path, identities: IdentityService, stops: AgentStopService, tickets: TicketRegistry,
) -> None:
    """WM15 (#1604 property 12 at the two AD-1346 M3e4d5 checks; D316)."""
    service = AdmissionService(identities, stops, tickets=tickets, loop=asyncio.get_running_loop())
    rooms = [WardRoomService(db_path=str(tmp_path / f"channels_{i}.db")) for i in (0, 1)]
    for room, held in zip(rooms, (service, None)):
        await room.start()
        room.set_admission(held)
    try:
        first = [await _channel_round(room, 1) for room in rooms]
        hold = service.hold(presented_id=AGENT_A, work_kind="agentic_run", seam="agentic_run", child=False)
        try:
            second = [await _channel_round(room, 2) for room in rooms]
            await stops.issue_stop(AGENT_A, reason="ad1346-m3e4d5: the golden test's stop")
            third = [await _channel_round(room, 3) for room in rooms]
        finally:
            hold.end()
    finally:
        for room in rooms:
            await room.stop()
    assert first[0] == first[1] and second[0] == second[1] and third[0] == third[1]
    assert first[0][1]["created_by"] == AGENT_A and first[0][1] == first[0][3], "premise: the DM channel's creator, and the same channel again"
    assert first[0][4] == ["Channel 'ad1346 m3e4d5 alpha 1' already exists"], "premise: the refusal"
    assert tickets.tally() == {
        ("issue", "ticket_issued"): 1,
        ("store_write", "ticket_missing"): 3, ("store_write", "ticket_live"): 2,
        ("store_write", "ticket_principal_mismatch"): 1, ("store_write", "ticket_revoked"): 3,
    }
    assert service.failures == 0


#: AD-1346 M3e4d6: a ladder record ``validate_triage_record`` accepts, selecting the grant rung; ``decide`` decides a
#: filing that carries one through ``_decide_ladder_row``.
_REQUEST_LADDER: Final = {
    "version": TRIAGE_RECORD_VERSION, "gap_class": "tool", "selected": "grant",
    "rungs": [
        {"rung": rung, "outcome": "selected" if rung == "grant" else "not_run", "reason": "ad1346 m3e4d6", "candidates": []}
        for rung in TRIAGE_RUNGS
    ],
}


async def _capability_round(store: CapabilityRequestStore, phase: int) -> list[object]:
    """AD-1346 M3e4d6: one round of four checked writes, a filing by ``AGENT_A`` that ``AGENT_B`` decides and a filing
    with a ladder record by ``AGENT_B`` that ``AGENT_A`` decides, then an install filing with an invalid payload, which
    ``file_request`` refuses before its check. Returns each answer without the fields a fresh store draws, and the
    refusal's text."""
    filed = await store.file_request(AGENT_A, "grant", f"ad1346-m3e4d6-alpha-{phase}", rationale=f"ad1346 m3e4d6 bravo {phase}")
    decided = await store.decide(filed.id, True, reason=f"ad1346 m3e4d6 charlie {phase}", decided_by=AGENT_B)
    ladder = await store.file_request(
        AGENT_B, "grant", f"ad1346-m3e4d6-delta-{phase}", rationale=f"ad1346 m3e4d6 echo {phase}", triage=_REQUEST_LADDER,
    )
    settled = await store.decide(ladder.id, False, reason=f"ad1346 m3e4d6 foxtrot {phase}", decided_by=AGENT_A)
    refused: list[str] = []
    try:
        await store.file_request(AGENT_A, "install", f"ad1346-m3e4d6-golf-{phase}", payload={})
    except ValueError as exc:
        refused.append(str(exc))
    return [_shape(filed), _shape(decided), _shape(ladder), _shape(settled), refused]


async def test_the_capability_request_checks_count_missing_live_mismatch_and_revoked(
    tmp_path: Path, identities: IdentityService, stops: AgentStopService, tickets: TicketRegistry,
) -> None:
    """WM16 (#1604 property 1 at the two AD-1346 M3e4d6 checks; D321, D322; kills RQ-3, RQ-4, RQ-5)."""
    service = AdmissionService(identities, stops, tickets=tickets, loop=asyncio.get_running_loop())
    store = CapabilityRequestStore(db_path=str(tmp_path / "capability_requests.db"), admission=service)
    await store.start()
    try:
        await _capability_round(store, 1)
        hold = service.hold(presented_id=AGENT_A, work_kind="agentic_run", seam="agentic_run", child=False)
        try:
            await _capability_round(store, 2)
            await stops.issue_stop(AGENT_A, reason="ad1346-m3e4d6: the Captain stops the held work")
            await _capability_round(store, 3)
        finally:
            hold.end()
        assert tickets.tally() == {
            ("issue", "ticket_issued"): 1,
            ("store_write", "ticket_missing"): 4, ("store_write", "ticket_live"): 2,
            ("store_write", "ticket_principal_mismatch"): 2, ("store_write", "ticket_revoked"): 4,
        }
        assert service.failures == 0
    finally:
        await store.stop()


async def test_with_and_without_the_service_the_capability_requests_answer_identically(
    tmp_path: Path, identities: IdentityService, stops: AgentStopService, tickets: TicketRegistry,
) -> None:
    """WM17 (#1604 property 12 at the two AD-1346 M3e4d6 checks; D323)."""
    service = AdmissionService(identities, stops, tickets=tickets, loop=asyncio.get_running_loop())
    stores = [
        CapabilityRequestStore(db_path=str(tmp_path / f"capability_requests_{i}.db"), admission=held)
        for i, held in enumerate((service, None))
    ]
    for store in stores:
        await store.start()
    try:
        first = [await _capability_round(store, 1) for store in stores]
        hold = service.hold(presented_id=AGENT_A, work_kind="agentic_run", seam="agentic_run", child=False)
        try:
            second = [await _capability_round(store, 2) for store in stores]
            await stops.issue_stop(AGENT_A, reason="ad1346-m3e4d6: the golden test's stop")
            third = [await _capability_round(store, 3) for store in stores]
        finally:
            hold.end()
    finally:
        for store in stores:
            await store.stop()
    assert first[0] == first[1] and second[0] == second[1] and third[0] == third[1]
    assert first[0][2]["triage"] == _REQUEST_LADDER and first[0][3]["decided_by"] == AGENT_A, "premise: the ladder filing and its decision"
    assert first[0][4] == ["Invalid install request payload; request not filed"], "premise: the refusal"
    assert tickets.tally() == {
        ("issue", "ticket_issued"): 1,
        ("store_write", "ticket_missing"): 4, ("store_write", "ticket_live"): 2,
        ("store_write", "ticket_principal_mismatch"): 2, ("store_write", "ticket_revoked"): 4,
    }
    assert service.failures == 0


async def _artifact_store_round(store: ArtifactStore, phase: int) -> list[object]:
    """AD-1346 M3e4d7: one round of five checks, presenting ``AGENT_A``, ``AGENT_B``, ``AGENT_A``, ``AGENT_A`` and
    ``AGENT_B``: a version ``AGENT_A`` adds, a second version of it ``AGENT_B`` adds through ``asyncio.to_thread``, a
    chain's first version ``AGENT_A`` reconciles through ``asyncio.to_thread``, the same reconcile again, which reuses
    that row and writes nothing, and a reconcile of that chain by ``AGENT_B``, which raises after its check. Returns
    each answer without the fields a fresh store draws, and the refusal's text."""
    thread = f"ad1346-m3e4d7-thread-{phase}"

    def reconcile(created_by: str) -> object:
        return store.reconcile_exact_version(
            thread_id=thread, name="ad1346 m3e4d7 delta", content_hash=f"ad1346-m3e4d7-echo-{phase}", mime="text/plain",
            size_bytes=phase, created_by=created_by,
        )

    first = store.add_version(
        thread_id=thread, name="ad1346 m3e4d7 alpha", content_hash=f"ad1346-m3e4d7-bravo-{phase}", mime="text/plain",
        size_bytes=phase, created_by=AGENT_A,
    )
    second = await asyncio.to_thread(
        store.add_version, thread_id=thread, name="ad1346 m3e4d7 alpha", content_hash=f"ad1346-m3e4d7-charlie-{phase}",
        mime="text/plain", size_bytes=phase, created_by=AGENT_B,
    )
    created = await asyncio.to_thread(reconcile, AGENT_A)
    reused = reconcile(AGENT_A)
    refused: list[str] = []
    try:
        reconcile(AGENT_B)
    except ValueError as exc:
        refused.append(str(exc))
    for _ in range(3):
        await asyncio.sleep(0)
    return [_shape(first), _shape(second), _shape(created), _shape(reused), refused]


async def test_the_artifact_store_checks_count_missing_live_mismatch_and_revoked(
    tmp_path: Path, identities: IdentityService, stops: AgentStopService, tickets: TicketRegistry,
) -> None:
    """WM18 (#1604 property 1 at the two AD-1346 M3e4d7 checks; D328, D329; kills AV-3, AV-4, AV-5)."""
    service = AdmissionService(identities, stops, tickets=tickets, loop=asyncio.get_running_loop())
    store = ArtifactStore(tmp_path / "artifacts.db", clock=_Clock())
    store.set_admission(service)
    await _artifact_store_round(store, 1)
    hold = service.hold(presented_id=AGENT_A, work_kind="agentic_run", seam="agentic_run", child=False)
    try:
        await _artifact_store_round(store, 2)
        await stops.issue_stop(AGENT_A, reason="ad1346-m3e4d7: the Captain stops the held work")
        await _artifact_store_round(store, 3)
    finally:
        hold.end()
    assert tickets.tally() == {
        ("issue", "ticket_issued"): 1,
        ("store_write", "ticket_missing"): 5, ("store_write", "ticket_live"): 3,
        ("store_write", "ticket_principal_mismatch"): 2, ("store_write", "ticket_revoked"): 5,
    }
    assert service.off_loop_checks() == {"store_write": 6}
    assert service.failures == 0


async def test_with_and_without_the_service_the_artifact_store_versions_answer_identically(
    tmp_path: Path, identities: IdentityService, stops: AgentStopService, tickets: TicketRegistry,
) -> None:
    """WM19 (#1604 property 12 at the two AD-1346 M3e4d7 checks; D330; kills AV-7, AV-8)."""
    service = AdmissionService(identities, stops, tickets=tickets, loop=asyncio.get_running_loop())
    stores = [
        ArtifactStore(tmp_path / f"artifacts_{i}.db", clock=_Clock(), id_factory=(f"ad1346-m3e4d7-{n}" for n in range(99)).__next__)
        for i in (0, 1)
    ]
    committed: list[list[object]] = [[], []]
    for store, held, versions in zip(stores, (service, None), committed):
        store.set_admission(held)
        store.set_version_committed_callback(versions.append)
    first = [await _artifact_store_round(store, 1) for store in stores]
    hold = service.hold(presented_id=AGENT_A, work_kind="agentic_run", seam="agentic_run", child=False)
    try:
        second = [await _artifact_store_round(store, 2) for store in stores]
        await stops.issue_stop(AGENT_A, reason="ad1346-m3e4d7: the golden test's stop")
        third = [await _artifact_store_round(store, 3) for store in stores]
    finally:
        hold.end()
    assert first[0] == first[1] and second[0] == second[1] and third[0] == third[1]
    assert len(committed[0]) == 9 and [_shape(a) for a in committed[0]] == [_shape(a) for a in committed[1]], "each round commits two added versions and one reconciled first version"
    assert first[0][1]["version"] == 2 and first[0][1]["supersedes"] == "ad1346-m3e4d7-0", "premise: the second version supersedes the first"
    assert first[0][3] == first[0][2] and first[0][4] == ["artifact_exact_match_conflict"], "premise: the reuse and the refusal"
    assert tickets.tally() == {
        ("issue", "ticket_issued"): 1,
        ("store_write", "ticket_missing"): 5, ("store_write", "ticket_live"): 3,
        ("store_write", "ticket_principal_mismatch"): 2, ("store_write", "ticket_revoked"): 5,
    }
    assert service.off_loop_checks() == {"store_write": 6}
    assert service.failures == 0


async def _work_item_round(store: WorkItemStore, phase: int) -> list[object]:
    """AD-1346 M3e4d8: one round of two checks, presenting ``AGENT_A`` and ``AGENT_B``: a work item ``AGENT_A``
    creates, one ``AGENT_B`` creates, and a crew session item, which ``create_work_item`` refuses before its check.
    Returns each answer without the fields a fresh store draws, and the refusal's text."""
    first = await store.create_work_item(
        title=f"ad1346 m3e4d8 alpha {phase}", description="ad1346 m3e4d8 bravo", created_by=AGENT_A,
        created_at=1_000.0, updated_at=1_000.0,
    )
    second = await store.create_work_item(
        title=f"ad1346 m3e4d8 charlie {phase}", created_by=AGENT_B, created_at=1_000.0, updated_at=1_000.0,
    )
    refused: list[str] = []
    try:
        await store.create_work_item(title=f"ad1346 m3e4d8 delta {phase}", work_type="crew_session", created_by=AGENT_A)
    except ValueError as exc:
        refused.append(str(exc))
    return [_shape(first), _shape(second), refused]


async def test_the_work_item_creation_check_counts_missing_live_mismatch_and_revoked(
    tmp_path: Path, identities: IdentityService, stops: AgentStopService, tickets: TicketRegistry,
) -> None:
    """WM20 (#1604 property 1 at the AD-1346 M3e4d8 check; D335, D336; kills WF-2, WF-3)."""
    service = AdmissionService(identities, stops, tickets=tickets, loop=asyncio.get_running_loop())
    store = WorkItemStore(db_path=str(tmp_path / "workforce.db"), tick_interval=1_000.0, admission=service)
    await store.start()
    try:
        await _work_item_round(store, 1)
        hold = service.hold(presented_id=AGENT_A, work_kind="agentic_run", seam="agentic_run", child=False)
        try:
            await _work_item_round(store, 2)
            await stops.issue_stop(AGENT_A, reason="ad1346-m3e4d8: the Captain stops the held work")
            await _work_item_round(store, 3)
        finally:
            hold.end()
        assert tickets.tally() == {
            ("issue", "ticket_issued"): 1,
            ("store_write", "ticket_missing"): 2, ("store_write", "ticket_live"): 1,
            ("store_write", "ticket_principal_mismatch"): 1, ("store_write", "ticket_revoked"): 2,
        }
        assert service.failures == 0
    finally:
        await store.stop()


async def test_with_and_without_the_service_the_work_item_creations_answer_identically(
    tmp_path: Path, identities: IdentityService, stops: AgentStopService, tickets: TicketRegistry,
) -> None:
    """WM21 (#1604 property 12 at the AD-1346 M3e4d8 check; D337)."""
    service = AdmissionService(identities, stops, tickets=tickets, loop=asyncio.get_running_loop())
    stores = [
        WorkItemStore(db_path=str(tmp_path / f"workforce_{i}.db"), tick_interval=1_000.0, admission=held)
        for i, held in enumerate((service, None))
    ]
    for store in stores:
        await store.start()
    try:
        first = [await _work_item_round(store, 1) for store in stores]
        hold = service.hold(presented_id=AGENT_A, work_kind="agentic_run", seam="agentic_run", child=False)
        try:
            second = [await _work_item_round(store, 2) for store in stores]
            await stops.issue_stop(AGENT_A, reason="ad1346-m3e4d8: the golden test's stop")
            third = [await _work_item_round(store, 3) for store in stores]
        finally:
            hold.end()
    finally:
        for store in stores:
            await store.stop()
    assert first[0] == first[1] and second[0] == second[1] and third[0] == third[1]
    assert first[0][0]["created_by"] == AGENT_A and first[0][1]["created_by"] == AGENT_B, "premise: each item's creator"
    assert first[0][2] == ["crew_session_write_reserved"], "premise: the refusal"
    assert tickets.tally() == {
        ("issue", "ticket_issued"): 1,
        ("store_write", "ticket_missing"): 2, ("store_write", "ticket_live"): 1,
        ("store_write", "ticket_principal_mismatch"): 1, ("store_write", "ticket_revoked"): 2,
    }
    assert service.failures == 0
