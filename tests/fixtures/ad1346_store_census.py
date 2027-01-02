"""AD-1346 M3e4a (#1604): the census of #1604 property 1's store-write class: its SQL write statements.

``sql_write_scan`` parses one module and reports each SQL write statement in it: a ``str`` constant that is not a
docstring, or an f-string read with each placeholder as ``_``, whose text ``SQL_WRITE`` matches at its start after
leading whitespace. A point is (enclosing scope, line), scoped as the egress scan scopes one. ``sql_write_files`` runs
the scan over every ``src`` module. ``STORE_WRITE_SCOPES`` (AD-1346 M3e4b, D229) gives each (file, enclosing scope)
that holds a point in the Ward Room's ``messages.py`` and ``threads.py``, in ``cognitive/episodic.py`` and, from
AD-1346 M3e4d1 (D284), in ``cognitive/clinical_notes_store.py`` and ``skill_request.py`` and, from AD-1346 M3e4d2
(D291), in ``persistent_tasks.py`` and, from AD-1346 M3e4d3 (D298), in ``threads/__init__.py`` and, from AD-1346
M3e4d4 (D306), in ``assignment.py`` and, from AD-1346 M3e4d5 (D313), in ``ward_room/channels.py`` and, from AD-1346
M3e4d6 (D320), in ``capability_request.py`` and, from AD-1346 M3e4d7 (D327), in ``artifacts/__init__.py`` a
``StoreCheck`` or a ``System`` and, from AD-1346 M3e4d8 (D334), in ``workforce.py`` a ``StoreCheck``, a ``System`` or
a ``Pending`` that a later part of M3e4d classifies; ``STORE_WRITE_FILES`` gives each other file that holds a point
one coverage, a ``Pending``, ``System`` or ``OutsideRuntime`` of ``tests/fixtures/ad1346_effect_census.py``. A row of
``STORE_WRITE_FILES`` is a file and carries no count (D220). ``AGENT_ATTRIBUTED_SCOPES`` (AD-1346 M3e4c, D240)
gives, for each file whose row is ``Pending("M3e4d")``, a scope whose SQL write statement records a row D239 makes
agent-attributed, and the name in that scope of the id the row records as its author, creator or requester; from
AD-1346 M3e4d8 (D334) no file's row is, and the table is empty.

Among what the scan cannot see: a statement whose text starts in a part that is not a constant (a name, a call, a
placeholder), SQL not in upper case, a string inside an f-string's placeholder, and the other store-write primitives,
among them a ChromaDB write, a file write and a JetStream publish (register R111).
``tests/test_ad1346_admission_store_census.py`` checks the rows against the code.
"""

from __future__ import annotations

import ast
import functools
import re
from dataclasses import dataclass
from typing import Final

from tests.fixtures.ad1346_effect_census import SHIP, OutsideRuntime, Pending, System, src_sources

#: AD-1346 M3e4a (D219): the starts of a SQL write statement, in upper case.
SQL_WRITE_STARTS: Final = (
    r"INSERT\s+(?:OR\s+[A-Z]+\s+)?INTO",
    r"REPLACE\s+INTO",
    r"UPDATE\s+\w+\s+SET",
    r"DELETE\s+FROM",
)
#: Matched at the start of a string's text, after leading whitespace.
SQL_WRITE: Final = re.compile(r"\s*(?:" + "|".join(SQL_WRITE_STARTS) + r")(?:\s|$)")

#: AD-1346 M3e4d8 (D334): the coverage of a scope of a scoped file that a later part of M3e4d classifies.
_SCOPE_PENDING: Final = Pending("M3e4d", "a write scope of a scoped file that a later part of M3e4d classifies (register R160)")


def _docstrings(tree: ast.Module) -> set[int]:
    """The ids of the docstring constants of the module and of each class and function in it."""
    found: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                found.add(id(first.value))
    return found


class _SqlWriteScan(ast.NodeVisitor):
    def __init__(self, docstrings: set[int]) -> None:
        self.docstrings = docstrings
        self.scope: list[str] = []
        self.points: list[tuple[str, int]] = []

    def _enter(self, node: ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self.scope.append(node.name)
        self.generic_visit(node)
        self.scope.pop()

    visit_ClassDef = visit_FunctionDef = visit_AsyncFunctionDef = _enter

    def _point(self, node: ast.expr, text: str) -> None:
        if SQL_WRITE.match(text):
            self.points.append((".".join(self.scope) or "<module>", node.lineno))

    def visit_Constant(self, node: ast.Constant) -> None:
        if isinstance(node.value, str) and id(node) not in self.docstrings:
            self._point(node, node.value)

    def visit_JoinedStr(self, node: ast.JoinedStr) -> None:
        # The placeholders are not visited: a string inside one is not a point.
        self._point(node, "".join(part.value if isinstance(part, ast.Constant) else "_" for part in node.values))


def sql_write_scan(source: str, filename: str = "<sql>") -> list[tuple[str, int]]:
    """(scope, line) of each SQL write statement in one module's source (AD-1346 M3e4a, D219)."""
    tree = ast.parse(source, filename=filename)
    scan = _SqlWriteScan(_docstrings(tree))
    scan.visit(tree)
    return scan.points


@functools.lru_cache(maxsize=1)
def sql_write_points() -> tuple[tuple[str, str, int], ...]:
    """(file, scope, line) of each SQL write statement in ``src``."""
    return tuple((rel, *point) for rel, source in src_sources().items() for point in sql_write_scan(source, rel))


def sql_write_files() -> frozenset[str]:
    """The ``src`` files that hold a SQL write statement."""
    return frozenset(path for path, _scope, _line in sql_write_points())


#: AD-1346 M3e4c (D239, D240): each file whose row is ``Pending("M3e4d")`` -> (a scope whose SQL write statement
#: records a row D239 makes agent-attributed, the name in that scope of the id the row records as its author, creator
#: or requester).
AGENT_ATTRIBUTED_SCOPES: Final[dict[str, tuple[str, str]]] = {}  # AD-1346 M3e4d8 (D334): workforce.py, its last file, is split by scope

#: AD-1346 M3e4a (D220, D221): each other ``src`` file that holds a SQL write statement -> its coverage (AD-1346 M3e4b,
#: D229: the files of ``STORE_WRITE_SCOPES`` are not rows here).
STORE_WRITE_FILES: Final[dict[str, Pending | System | OutsideRuntime]] = {
    # System (AD-1346 M3e4c, D239): each reason names what the file records.
    "src/probos/cognitive/belief_shadow_store.py": System(SHIP, "the belief revision shadow ledger: each change a revision hook would make (AD-1426)"),
    "src/probos/cognitive/clinical_audit_store.py": System(SHIP, "the clinical audit log"),
    "src/probos/cognitive/counselor.py": System(SHIP, "cognitive profiles and assessments, keyed by the agent assessed (D239)"),
    "src/probos/cognitive/deliberation_shadow_store.py": System(SHIP, "the deliberation shadow: how each group chat fan-out spread and converged (AD-1428)"),
    "src/probos/cognitive/drill_calendar_store.py": System(SHIP, "the drill calendar's change record: each drill scheduled, executed or marked missed (AD-628i)"),
    "src/probos/cognitive/elastic_team_store.py": System(SHIP, "elastic team specs, worker slots, attempts and their outcomes"),
    "src/probos/cognitive/journal.py": System(SHIP, "the cognitive journal: model-call metrics, chain traces, causal templates, optimisation records"),
    "src/probos/cognitive/participant_index.py": System(SHIP, "the episode participant index"),
    "src/probos/cognitive/procedure_challenges.py": System(SHIP, "procedure challenges, comparisons and cycles"),
    "src/probos/cognitive/procedure_store.py": System(SHIP, "procedures, the agents they came from, their lineage, promotion decisions and counters (D239)"),
    "src/probos/cognitive/self_distillation/prober.py": System(SHIP, "ontology probe results, keyed by the agent probed (D239)"),
    "src/probos/cognitive/standing_interest_store.py": System(SHIP, "standing interests: a holder's kind, subject and expiry (D239)"),
    "src/probos/cognitive/workflow_cron.py": System(SHIP, "workflow cron triggers and their firing times"),
    "src/probos/cognitive/working_memory_store.py": System(SHIP, "working-memory snapshots, keyed by agent: copies (D218)"),
    "src/probos/crew_profile.py": System(SHIP, "crew profiles"),
    "src/probos/directive_store.py": System(SHIP, "directives, whose issuer is recorded as a type, not an agent id (D239)"),
    "src/probos/fault_issue_filings.py": System(SHIP, "the issue filings of fault reports"),
    "src/probos/fault_report.py": System(SHIP, "tool fault reports: a tool's error, the run it was seen in and its resolution"),
    "src/probos/holodeck/scenarios.py": System(SHIP, "scenario gap links"),
    "src/probos/holodeck/team_simulations.py": System(SHIP, "team simulation records and debriefs"),
    "src/probos/routers/scheduled_tasks.py": System(SHIP, "a scheduled task's agent hint"),
    "src/probos/task_sessions/__init__.py": System(SHIP, "task sessions and their runs"),
    # System (D221).
    "src/probos/acm.py": System(SHIP, "lifecycle and commissioning records"),
    "src/probos/crew_model_records.py": System(SHIP, "the models each crew member was found with at a start (AD-1450)"),
    "src/probos/admission/store.py": System(SHIP, "admission_shadow.db; the admission service's own record is not checked (D218)"),
    "src/probos/agent_stop.py": System(SHIP, "the Captain's stop orders; the stop service's own record is not checked (D218)"),
    "src/probos/approval_authority.py": System(SHIP, "approval authority records"),
    "src/probos/clearance_grants.py": System(SHIP, "clearance grants"),
    "src/probos/cognitive/activation_tracker.py": System(SHIP, "memory activation records"),
    "src/probos/cognitive/circuit_breaker_history_store.py": System(SHIP, "circuit breaker history"),
    "src/probos/cognitive/episode_archive.py": System(SHIP, "copies of episodes leaving live memory (D218)"),
    "src/probos/cognitive/eviction_audit.py": System(SHIP, "the episode eviction audit"),
    "src/probos/cognitive/intent_grants.py": System(SHIP, "intent grants"),
    "src/probos/cognitive/profile_qualification_store.py": System(SHIP, "profile qualification records"),
    "src/probos/cognitive/qualification.py": System(SHIP, "qualification records"),
    "src/probos/cognitive/repair_evidence_store.py": System(SHIP, "repair evidence"),
    "src/probos/cognitive/retrieval_practice.py": System(SHIP, "retrieval practice schedules"),
    "src/probos/cognitive/schema_versions.py": System(SHIP, "schema versions"),
    "src/probos/cognitive/skill_catalog.py": System(SHIP, "the skill catalog"),
    "src/probos/cognitive/skill_grants.py": System(SHIP, "skill grants"),
    "src/probos/consensus/trust.py": System(SHIP, "trust records"),
    "src/probos/continue_extension_permits.py": System(SHIP, "continue-extension permits"),
    "src/probos/decision_pre_clearance.py": System(SHIP, "decision pre-clearances"),
    "src/probos/economic_calibration.py": System(SHIP, "economic calibration records"),
    "src/probos/execution/authority.py": System(SHIP, "the execution authority's records"),
    "src/probos/execution/command_approvals.py": System(SHIP, "command approvals"),
    "src/probos/federation/hebbian_map.py": System(SHIP, "federation Hebbian weights"),
    "src/probos/federation_envelope_store.py": System(SHIP, "federation envelopes"),
    "src/probos/identity.py": System(SHIP, "identity records"),
    "src/probos/identity_key_binding.py": System(SHIP, "identity key bindings"),
    "src/probos/identity_transfer_marks.py": System(SHIP, "identity transfer marks"),
    "src/probos/integrations/mcp_bridge/department_grants.py": System(SHIP, "MCP department grants"),
    "src/probos/integrations/mcp_bridge/risk.py": System(SHIP, "MCP risk records"),
    "src/probos/integrations/mcp_bridge/store.py": System(SHIP, "the MCP bridge store"),
    "src/probos/knowledge/archive_ledger.py": System(SHIP, "the archive ledger"),
    "src/probos/knowledge/archive_store.py": System(SHIP, "promoted copies, with their author's provenance (D218)"),
    "src/probos/knowledge/edges.py": System(SHIP, "knowledge edges"),
    "src/probos/knowledge/rejection_cache.py": System(SHIP, "dream rejections"),
    "src/probos/knowledge/semantic_store.py": System(SHIP, "the Captain's work layer, with copied episode text (D218)"),
    "src/probos/mesh/routing.py": System(SHIP, "routing records"),
    "src/probos/perception/wm_store.py": System(SHIP, "the perception store"),
    "src/probos/security/audit.py": System(SHIP, "the audit log"),
    "src/probos/security/audit_log.py": System(SHIP, "the assistant audit log"),
    "src/probos/security/pairing/store.py": System(SHIP, "pairings"),
    "src/probos/service_profile.py": System(SHIP, "service profiles"),
    "src/probos/skill_framework.py": System(SHIP, "skill records"),
    "src/probos/substrate/event_log.py": System(SHIP, "the event log"),
    "src/probos/substrate/vessel_clock.py": System(SHIP, "the stasis ledger and the vessel's last-alive mark (BF-1018)"),
    "src/probos/tools/action_approvals.py": System(SHIP, "action approvals"),
    "src/probos/tools/permissions.py": System(SHIP, "tool permissions"),
    "src/probos/tools/work_permits.py": System(SHIP, "work permits"),
    "src/probos/ward_room/erase.py": System(SHIP, "the marker of the Captain's erase in the Ward Room (AD-1445)"),
    # The operator's command line (D167).
    "src/probos/__main__.py": OutsideRuntime("probos reset's eviction audit row"),
}


@dataclass(frozen=True)
class StoreCheck:
    """AD-1346 M3e4b (D229, D230): a scope whose SQL write statements the function ``check``, a (file, qualified
    name) pair, checks with ``check_at``, presenting ``presented``. ``via`` is the attribute of ``check``'s class
    through which ``check`` calls the scope, or empty when ``check`` is the scope or, from AD-1346 M3e4d6 (D321), when
    the scope is a module-level function of ``check``'s file that ``check`` calls."""

    check: tuple[str, str]
    presented: str
    via: str = ""


_WARD_ROOM: Final = "src/probos/ward_room/service.py"
_MESSAGES: Final = "src/probos/ward_room/messages.py"
_THREADS: Final = "src/probos/ward_room/threads.py"
_EPISODIC: Final = "src/probos/cognitive/episodic.py"
_NOTES: Final = "src/probos/cognitive/clinical_notes_store.py"
_SKILLS: Final = "src/probos/skill_request.py"
_TASKS: Final = "src/probos/persistent_tasks.py"
_CHATS: Final = "src/probos/threads/__init__.py"
_ASSIGNMENTS: Final = "src/probos/assignment.py"
_CHANNELS: Final = "src/probos/ward_room/channels.py"
_REQUESTS: Final = "src/probos/capability_request.py"
_ARTIFACTS: Final = "src/probos/artifacts/__init__.py"
_WORKFORCE: Final = "src/probos/workforce.py"
#: AD-1346 M3e4d8 (D334): the write scopes of workforce.py that a later part of M3e4d classifies; each is a row of
#: _SCOPE_PENDING (register R160 orders them).
_WORKFORCE_PENDING: Final = (
    "WorkItemStore._finish_owned_store_write",
    "WorkItemStore._admit_legacy_execution",
    "WorkItemStore._write_owned_journal",
    "WorkItemStore.compare_and_set_owned_finalization",
    "WorkItemStore._migrate_owned_steps_history",
    "WorkItemStore.capture_owned_steps_repair_observation",
    "WorkItemStore.claim_owned_steps_proposal",
    "WorkItemStore.publish_owned_steps_proposal",
    "WorkItemStore.fail_owned_steps_proposal",
    "WorkItemStore._apply_owned_replan",
    "WorkItemStore.apply_owned_steps_proposal",
    "WorkItemStore._seed_owned_steps",
    "WorkItemStore.start_owned_legacy_parent",
    "WorkItemStore._compare_and_set_owned_step_core",
    "WorkItemStore._mutate_owned_child",
    "WorkItemStore.update_work_item",
)

#: AD-1346 M3e4b (D229), M3e4d1 (D284), M3e4d2 (D291), M3e4d3 (D298), M3e4d4 (D306), M3e4d5 (D313), M3e4d6 (D320),
#: M3e4d7 (D327), M3e4d8 (D334), M3e4d9 (D341), M3e4d10 (D346), M3e4d11 (D351) and M3e4d12 (D356): each (file,
#: enclosing scope) of these twelve files that holds a SQL write statement -> its coverage.
STORE_WRITE_SCOPES: Final[dict[tuple[str, str], StoreCheck | System | Pending]] = {
    # Agent-attributed (D218): the Ward Room's four content-write entries and the episodic store check them (D231, D232).
    (_MESSAGES, "MessageStore.create_post"): StoreCheck((_WARD_ROOM, "WardRoomService.create_post"), "author_id", "_messages"),
    (_MESSAGES, "MessageStore.edit_post"): StoreCheck((_WARD_ROOM, "WardRoomService.edit_post"), "author_id", "_messages"),
    (_MESSAGES, "MessageStore.endorse"): StoreCheck((_WARD_ROOM, "WardRoomService.endorse"), "voter_id", "_messages"),
    (_THREADS, "ThreadManager.create_thread"): StoreCheck((_WARD_ROOM, "WardRoomService.create_thread"), "author_id", "_threads"),
    (_EPISODIC, "EpisodicMemory.store"): StoreCheck((_EPISODIC, "EpisodicMemory.store"), "_sole_agent_id(episode)"),
    # System (D218): the Ward Room's and the memory's own records about agents, and copies.
    (_MESSAGES, "MessageStore.set_restriction"): System(SHIP, "posting restrictions"),
    (_MESSAGES, "MessageStore.remove_restriction"): System(SHIP, "posting restrictions"),
    (_MESSAGES, "MessageStore._update_credibility"): System(SHIP, "the credibility an endorsement moves"),
    (_MESSAGES, "MessageStore.subscribe"): System(SHIP, "channel memberships"),
    (_MESSAGES, "MessageStore.unsubscribe"): System(SHIP, "channel memberships"),
    (_MESSAGES, "MessageStore.update_last_seen"): System(SHIP, "a member's last-seen time"),
    (_THREADS, "ThreadManager.update_thread"): System(SHIP, "thread settings: locked, pinned, mode, responder cap"),
    (_THREADS, "ThreadManager.archive_dm_messages"): System(SHIP, "DM thread archival"),
    (_THREADS, "ThreadManager._prune_batch"): System(SHIP, "the retention prune, one batch of threads (BF-1180)"),
    (_THREADS, "ThreadManager._record_prune_completed"): System(SHIP, "the time of the last retention prune (BF-1180)"),
    (_EPISODIC, "_delete_fts_rows"): System(SHIP, "keyword-index rows deleted by _erase_fts_file and _cleanup_sidecars"),
    (_EPISODIC, "EpisodicMemory._reconcile_fts_index"): System(SHIP, "the keyword index's start-up reconciliation"),
    (_EPISODIC, "EpisodicMemory.seed"): System(SHIP, "the bulk seed of warm boot and the memory probes"),
    (_EPISODIC, "EpisodicMemory._write_restore_sidecars"): System(SHIP, "an episode restore_from_archive copies back (D218)"),
    # AD-1346 M3e4d1 (D284). Agent-attributed (D239): a note's body with author_agent_id, a filing's justification with
    # agent_id and a decision's reason with decided_by; each check is its scope (D285).
    (_NOTES, "ClinicalNotesStore.write_note"): StoreCheck((_NOTES, "ClinicalNotesStore.write_note"), "author_agent_id"),
    (_SKILLS, "SkillRequestStore.file_request"): StoreCheck((_SKILLS, "SkillRequestStore.file_request"), "agent_id"),
    (_SKILLS, "SkillRequestStore.decide"): StoreCheck((_SKILLS, "SkillRequestStore.decide"), "decided_by"),
    # System (D239): a skill request's state, with no text.
    (_SKILLS, "SkillRequestStore.begin_training"): System(SHIP, "a skill request's status and linked_simulation_id"),
    (_SKILLS, "SkillRequestStore.complete_for_simulation"): System(SHIP, "a skill request's status and post_metric"),
    # AD-1346 M3e4d2 (D291). Agent-attributed (D239): a task's intent_text with created_by; the check is its scope (D292).
    (_TASKS, "PersistentTaskStore.create_task"): StoreCheck((_TASKS, "PersistentTaskStore.create_task"), "created_by"),
    # System (D239): a scheduled task's state; these statements do not write created_by.
    (_TASKS, "PersistentTaskStore.cancel_task"): System(SHIP, "a scheduled task's status and enabled"),
    (_TASKS, "PersistentTaskStore.trigger_webhook"): System(SHIP, "a scheduled task's next_run_at"),
    (_TASKS, "PersistentTaskStore._fire_task"): System(SHIP, "a scheduled task's status, last_result, last_run_at, run_count, next_run_at and enabled"),
    # AD-1346 M3e4d3 (D298). Agent-attributed (D239): a thread's title with the created_by_agent of its metadata, which
    # AgentGroupChatService.create_group_chat sets to the creating agent, and a message's body with author_id; each
    # check is its scope (D299).
    (_CHATS, "ChatThreadStore.create_thread"): StoreCheck((_CHATS, "ChatThreadStore.create_thread"), "meta.get('created_by_agent')"),
    (_CHATS, "ChatThreadStore.append_message_once"): StoreCheck((_CHATS, "ChatThreadStore.append_message_once"), "author_id"),
    # System (D239, D218): each reason names what its scope's statements write.
    (_CHATS, "ChatThreadStore.update_thread"): System(SHIP, "a thread's title, pinned, archived, personality_override, workspace_root, project_id or task_id"),
    (_CHATS, "ChatThreadStore.set_personality_override"): System(SHIP, "a thread's personality_override"),
    (_CHATS, "ChatThreadStore.set_title"): System(SHIP, "a thread's title, and with lock its metadata's title_locked"),
    (_CHATS, "ChatThreadStore.set_meeting_active"): System(SHIP, "a thread's metadata's meeting_active"),
    (_CHATS, "ChatThreadStore.claim_invitations"): System(SHIP, "a thread's metadata's invitations, a number (AD-1460)"),
    (_CHATS, "ChatThreadStore.set_agent_mode"): System(SHIP, "a thread's agent-mode record: mode, revision, changed_at, changed_by, previous and agent_id, no text (D239)"),
    (_CHATS, "ChatThreadStore.add_participant"): System(SHIP, "a thread's participants and last_active_at"),
    (_CHATS, "ChatThreadStore.add_crew_session_participants"): System(SHIP, "a thread's participants and last_active_at"),
    (_CHATS, "ChatThreadStore.compare_and_set_task_link"): System(SHIP, "a thread's task_id"),
    (_CHATS, "ChatThreadStore.create_crew_session_thread"): System(SHIP, "a CrewSession room built from the provisioning marker its parent work item records (D218)"),
    (_CHATS, "ChatThreadStore.delete_untouched_crew_session_thread"): System(SHIP, "the deletion of an untouched CrewSession room"),
    (_CHATS, "ChatThreadStore.remove_participant"): System(SHIP, "a thread's participants and last_active_at"),
    (_CHATS, "ChatThreadStore.delete_thread"): System(SHIP, "the deletion of a thread and its messages"),
    (_CHATS, "ChatThreadStore.purge_thread"): System(SHIP, "a tombstone of a thread's title, participants and last_active_at, and the deletion of the thread and its messages"),
    (_CHATS, "ChatThreadStore.create_default_for_agent"): System(SHIP, "an agent's default thread, whose participants are the agent"),
    (_CHATS, "ChatThreadStore.get_or_create_default_for_agent"): System(SHIP, "an agent's default thread, whose participants are the agent"),
    (_CHATS, "ChatThreadStore.get_or_create_system_thread"): System(SHIP, "a fixed-id system thread"),
    (_CHATS, "ProjectStore.create_project"): System(SHIP, "a project's name, description and pinned_attachment_ids; projects have no author column (D239)"),
    (_CHATS, "ProjectStore.update_project"): System(SHIP, "a project's name, description or archived"),
    (_CHATS, "ProjectStore.delete_project"): System(SHIP, "the deletion of a project, with its threads and their messages or with its threads' project_id"),
    (_CHATS, "ProjectStore.pin_attachment"): System(SHIP, "a project's pinned_attachment_ids"),
    (_CHATS, "ProjectStore.unpin_attachment"): System(SHIP, "a project's pinned_attachment_ids"),
    (_CHATS, "ProjectStore.touch"): System(SHIP, "a project's last_active_at"),
    # AD-1346 M3e4d4 (D306). Agent-attributed (D239): an assignment's name and mission with created_by, which the
    # assignments route passes from its request, and its member rows; the check is its scope (D307).
    (_ASSIGNMENTS, "AssignmentService.create_assignment"): StoreCheck((_ASSIGNMENTS, "AssignmentService.create_assignment"), "created_by"),
    # System (D239): a member row names the agent it is about; the other two write an assignment's status.
    (_ASSIGNMENTS, "AssignmentService.add_member"): System(SHIP, "an assignment's member row, which names the agent it is about (D239)"),
    (_ASSIGNMENTS, "AssignmentService.remove_member"): System(SHIP, "the deletion of an assignment's member row"),
    (_ASSIGNMENTS, "AssignmentService.complete_assignment"): System(SHIP, "an assignment's status and completed_at"),
    (_ASSIGNMENTS, "AssignmentService.dissolve_assignment"): System(SHIP, "an assignment's status and completed_at, when it is dissolved"),
    # AD-1346 M3e4d5 (D313). Agent-attributed (D239): a channel's name and description with created_by, and a DM
    # channel's name and description with agent_a_id as its created_by; each check is its scope (D314).
    (_CHANNELS, "ChannelManager.create_channel"): StoreCheck((_CHANNELS, "ChannelManager.create_channel"), "created_by"),
    (_CHANNELS, "ChannelManager.get_or_create_dm_channel"): StoreCheck((_CHANNELS, "ChannelManager.get_or_create_dm_channel"), "agent_a_id"),
    # System (D239): the default channels, with created_by 'system', and a channel's archived flag.
    (_CHANNELS, "ChannelManager._ensure_default_channels"): System(SHIP, "the default channels, with created_by 'system'"),
    (_CHANNELS, "ChannelManager.archive_channel"): System(SHIP, "a channel's archived flag"),
    # AD-1346 M3e4d6 (D320). Agent-attributed (D239): a filing's rationale with agent_id, and a decision's reason with
    # decided_by, written by decide or, for a filing with a ladder record, by _decide_ladder_row, which decide calls;
    # decide's one check comes before both (D321).
    (_REQUESTS, "CapabilityRequestStore.file_request"): StoreCheck((_REQUESTS, "CapabilityRequestStore.file_request"), "agent_id"),
    (_REQUESTS, "CapabilityRequestStore.decide"): StoreCheck((_REQUESTS, "CapabilityRequestStore.decide"), "decided_by"),
    (_REQUESTS, "_decide_ladder_row"): StoreCheck((_REQUESTS, "CapabilityRequestStore.decide"), "decided_by"),
    # System (D239): each takes only a request id.
    (_REQUESTS, "CapabilityRequestStore.mark_fulfilled"): System(SHIP, "a request's status, fulfilled"),
    (_REQUESTS, "CapabilityRequestStore.require_build_consensus"): System(SHIP, "a pending build's payload, with requires_consensus set"),
    # AD-1346 M3e4d7 (D327). Agent-attributed (D239): a work product's version, its name, content hash and MIME type,
    # with created_by, written by add_version, and a chain's first version with created_by, written by
    # reconcile_exact_version; each check is its scope (D328).
    (_ARTIFACTS, "ArtifactStore.add_version"): StoreCheck((_ARTIFACTS, "ArtifactStore.add_version"), "created_by"),
    (_ARTIFACTS, "ArtifactStore.reconcile_exact_version"): StoreCheck((_ARTIFACTS, "ArtifactStore.reconcile_exact_version"), "created_by"),
    # System (D239): it takes only an artifact id.
    (_ARTIFACTS, "ArtifactStore.delete"): System(SHIP, "the deletion of an artifact's row"),
    # AD-1346 M3e4d8 (D334). Agent-attributed (D239): a work item's title and description with created_by, which
    # _insert_work_item takes from the item create_work_item or a crew session's parent reservation hands it; the check
    # is its scope (D335).
    (_WORKFORCE, "WorkItemStore._insert_work_item"): StoreCheck((_WORKFORCE, "WorkItemStore._insert_work_item"), "item.created_by"),
    # System (D239): an outbox table with no author column.
    (_WORKFORCE, "_insert_crew_trust_effects"): System(SHIP, "a crew session's trust outcomes in crew_trust_outbox, which has no author column"),
    (_WORKFORCE, "_insert_crew_session_delivery"): System(SHIP, "a crew session's delivery record in crew_delivery_outbox, which has no author column"),
    # AD-1346 M3e4d9 (D341). System (D239, D218): a work item's lifecycle, its agent-work watchers and notice claims, its
    # assignment, and its bookings with their timestamps and journal; each reason names what its scope's statements
    # write (register R162).
    (_WORKFORCE, "WorkItemStore.transition_work_item"): System(SHIP, "a work item's status and updated_at and, with a metadata patch that changes it, its metadata: a ship's service's record, the agent work runner's with a copy of its executor's answer under the executor's callsign or slot id (D218)"),
    (_WORKFORCE, "WorkItemStore.delete_work_item"): System(SHIP, "the deletion of a work item, its bookings with their timestamps and journals, and its resource requirements"),
    (_WORKFORCE, "WorkItemStore.add_work_watcher"): System(SHIP, "an agent-work watcher row, which names the agent it is about (D239)"),
    (_WORKFORCE, "WorkItemStore.claim_work_notice"): System(SHIP, "a notice claim: work_item_id, recipient, kind and claimed_at, no text (D239)"),
    (_WORKFORCE, "WorkItemStore._assign_work_item"): System(SHIP, "a booking, its work item's assigned_to, status and updated_at, and a requirement's fulfilled; resource_id and assigned_to name the resource they are about (D239)"),
    (_WORKFORCE, "WorkItemStore.unassign_work_item"): System(SHIP, "a work item's cleared assigned_to, status and updated_at; it does not write its reason"),
    (_WORKFORCE, "WorkItemStore.start_booking"): System(SHIP, "a booking's status and actual_start, and its work item's status and updated_at"),
    (_WORKFORCE, "WorkItemStore.pause_booking"): System(SHIP, "a booking's status"),
    (_WORKFORCE, "WorkItemStore.resume_booking"): System(SHIP, "a booking's status"),
    (_WORKFORCE, "WorkItemStore.complete_booking"): System(SHIP, "a booking's status, actual_end and total_tokens_consumed, and its work item's actual_tokens and updated_at"),
    (_WORKFORCE, "WorkItemStore._cancel_booking"): System(SHIP, "a booking's status"),
    (_WORKFORCE, "WorkItemStore._generate_journal"): System(SHIP, "a booking's journal segments, derived from its timestamps; booking_journals has no author column"),
    (_WORKFORCE, "WorkItemStore._record_timestamp"): System(SHIP, "a booking's status change with its time and source; booking_timestamps has no author column, and source includes caller-supplied text (D239)"),
    # AD-1346 M3e4d10 (D346). System (D239, D218): the four outbox marks take only a row's identity and write its
    # delivered and delivered_at; a promoted report's pending row holds a copy of an agent's report (D218) or one of
    # the ship's own status notices (D239), which the delivery service replays through
    # ChatThreadStore.append_message_once (register R163).
    (_WORKFORCE, "WorkItemStore.mark_crew_session_delivery_delivered"): System(SHIP, "a crew session delivery's delivered and delivered_at in crew_delivery_outbox, which has no author column"),
    (_WORKFORCE, "WorkItemStore.enqueue_promoted_report"): System(SHIP, "a promoted report's pending row in promoted_report_outbox, with its agent_id and body: a copy of an agent's report (D218) or one of the ship's own status notices (D239), replayed through ChatThreadStore.append_message_once"),
    (_WORKFORCE, "WorkItemStore.mark_promoted_report_delivered"): System(SHIP, "a pending report's delivered = 1 and delivered_at; it takes only a message_id"),
    (_WORKFORCE, "WorkItemStore.mark_promoted_report_undeliverable"): System(SHIP, "a pending report's delivered = 2 and delivered_at; it takes only a message_id"),
    (_WORKFORCE, "WorkItemStore.mark_crew_trust_outcome_delivered"): System(SHIP, "a trust outcome's delivered and delivered_at in crew_trust_outbox, which has no author column"),
    # AD-1346 M3e4d11 (D351). System (D239, D218): no statement of these six scopes writes created_by and none takes an
    # author id; a confirmation has no text, and each patch or record a production caller passes is one a ship's
    # service composes, some with copies of agents' text under their ids (register R164). update_work_item stays
    # pending: set_steps and update_step can pass it an agent's plan or rejection note with the agent's id (R165).
    (_WORKFORCE, "WorkItemStore.compare_and_set_work_item_assignment"): System(SHIP, "a child's assigned_to, metadata and updated_at, written only when the row still has the caller's expected parent, status, assignee, dependencies and metadata; assigned_to names the agent it is about (D239), and no src module calls it"),
    (_WORKFORCE, "WorkItemStore.confirm_value_context"): System(SHIP, "a pending value declaration's confirmed_by, confirmation_kind and confirmed_at in its provenance, and updated_at: a confirmation, with no text (D239)"),
    (_WORKFORCE, "WorkItemStore.merge_work_item_metadata"): System(SHIP, "a work item's merged metadata and updated_at, with its status and actual_tokens when they change; each production caller's patch is a ship's service's record, the crew executor's with its assignee's id and a summary of its output (D218)"),
    (_WORKFORCE, "WorkItemStore.compare_and_set_work_item_verification"): System(SHIP, "a child's verification record, merged metadata, actual_tokens and updated_at; the crew finalizer composes the record, with the producer's id, its result summaries and the verdicts' critiques (D218)"),
    (_WORKFORCE, "WorkItemStore.publish_work_item_metadata_with_child_barrier"): System(SHIP, "a CrewSession's metadata, its contract, synthesis and recovery records, with status and updated_at; CrewSessionService composes them, the contract with its last_result_summary (D218)"),
    (_WORKFORCE, "WorkItemStore.transition_crew_session_terminal_with_trust"): System(SHIP, "a failed CrewSession's contract in its metadata, with status and updated_at; CrewSessionService composes the contract (D218)"),
    # AD-1346 M3e4d12 (D356). System (D239, D218): four scopes clear, fail or delete a CrewSession parent's
    # provisioning marker or write its recovery record, and take no author id.
    # install_child_plan_with_parent_metadata takes each child's created_by from its caller; its production callers
    # pass the session's facilitator, the agent the children are about, for children the ship's decomposer derives
    # from the session's goal. As with create_crew_session_thread's room (D298), the parent's creation is the
    # checked write (D335). The owned-steps writes these scopes call are rows of their own, still pending (R166).
    (_WORKFORCE, "WorkItemStore.clear_crew_session_provisioning"): System(SHIP, "a CrewSession parent's metadata with its crew_provisioning marker removed, and updated_at; it adds no text (D239)"),
    (_WORKFORCE, "WorkItemStore.delete_untouched_crew_session_provisioning"): System(SHIP, "the deletion of an untouched draft CrewSession parent that has no child, booking or changed requirement, and of its resource requirement"),
    (_WORKFORCE, "WorkItemStore.fail_crew_session_provisioning"): System(SHIP, "a draft CrewSession parent's metadata, with its provisioning marker set to phase failed and a last_error_code that _CREW_PROVISIONING_ERROR_RE limits to a lower-case code, and updated_at; the marker's other fields are those the row holds (D218)"),
    (_WORKFORCE, "WorkItemStore.install_child_plan_with_parent_metadata"): System(SHIP, "a CrewSession's child work items and their resource requirements, from a plan the ship's decomposer derives from the session's goal, with created_by the session's facilitator, the agent they are about (D239, D218, D298); and the parent's recovery record in its metadata, with updated_at"),
    (_WORKFORCE, "WorkItemStore.adopt_child_plan_with_parent_metadata"): System(SHIP, "a parent's metadata, with the recovery record CrewSessionService composes for its existing children, and updated_at; expected_assigned_to is a predicate, not written"),
    # Pending (D334): a later part of M3e4d classifies each.
    **{(_WORKFORCE, scope): _SCOPE_PENDING for scope in _WORKFORCE_PENDING},
}


def store_write_check_functions() -> set[tuple[str, str]]:
    """AD-1346 M3e4b: (file, function) of each store-write check."""
    return {cover.check for cover in STORE_WRITE_SCOPES.values() if isinstance(cover, StoreCheck)}
