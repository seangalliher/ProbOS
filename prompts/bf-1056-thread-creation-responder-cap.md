# BF-1056: a thread's `max_responders` holds for the notices its creation sends, not only from its first reply on (#2116 F2)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-13
**Revised by:** claude-architect (Claude Code, Opus 5.5), 2026-12-13
**Number:** BF-1056, allocated by the orchestrator (enumeration of 2026-12-13 10:08Z: `git log --all` subjects, issue titles in all states, `prompts/bf-*.md` in every worktree, the roadmap; BF-1055 is #2116 F1). Re-checked here: `git log --all -i --grep=BF-1056` returns nothing, and a Grep for `BF-1056` over this worktree found no file before this one.
**Status:** Ready to build **on top of BF-1055** (`prompts/bf-1055-mention-task-event.md`), as the second commit of the same branch. Every SEARCH block below is written against the post-F1 text (the orchestrator's F1 emit, `G:\tmp\b13-emit-v1\`) and also occurs exactly once in main's text, because F1 does not touch these lines.
**Base read:** main `232696b83994bae02c44bebce9d4757148e2e01e` (this worktree's `src/` and `tests/`); the post-F1 `threads.py` from the F1 emit.
**Dependencies:** BF-1055 (stacked: one gate, one PR for both).
**Estimated tests:** 8 new test functions, 11 collected (T6 is parametrised over two modes, T7 over three caps) (`tests/test_bf1056_thread_creation_responder_cap.py`). No existing test is edited, deleted or skipped.
**Scope:** one slice, one commit. Files: `src/probos/ward_room/threads.py` (one line), the new test file, `PROGRESS.md`, `DECISIONS.md` and the ledger the generator writes. No router, config, event type, route or `ui/` change.
**Line endings:** `git ls-files --eol` shows `i/lf w/crlf` for `threads.py`, `PROGRESS.md` and `DECISIONS.md`. The blocks are LF and ASCII; match after normalising line endings.
**Design verdict:** `Design: holds: the router's creation path already selects the cap from the event (ward_room_router.py:535; at the cap thread_detail is None for a creation, because cap selection reads the row only for posts, :476-482), so the producer is the half that misses the consumer's contract; the row-read alternative adds no read on the notifying path (F2-04) but edits the router, and its only gains are keyless envelopes (blind spot 6) and a cap changed by PATCH before delivery (blind spot 8).` The context block reads the row later (`:570-572`), after the cap, for context only. One key in the event closes it; the router is not touched.

---

## 1. Problem

The thread-created event (post-F1 `ward_room/threads.py:528-537`; main `:535-544`) carries `thread_id`, `channel_id`, `author_id`, `title`, `author_callsign`, `thread_mode`, `mentions` and `cycle_id`, and no `max_responders` (A1). The thread row holds it (`threads.py:496`, written at `:498-506`).

The router applies AD-424's cap at `ward_room_router.py:534-539`:

```
thread_max_responders = data.get("max_responders", 0)
if thread_detail and "thread" in thread_detail:
    thread_max_responders = thread_detail["thread"].get("max_responders", 0)
if thread_mode == "discuss" and thread_max_responders > 0:
    target_agent_ids = target_agent_ids[:thread_max_responders]
```

For `ward_room_thread_created`, `thread_detail` stays `None` at that point (`:476-482` loads it only for `ward_room_post_created`; the context block loads it later, at `:570-572`, after the cap and only for the notice's context), so the cap is 0 and the creation's target list is not cut. From the first reply on, the post event loads the thread row and the cap holds. That matches the item's probe (two notices with `max_responders=1`, the same two without it).

**Who this reaches.** AD-1347's `_announce` (`agent_work_runner.py:765-798`) writes `@<named member>` for each member first in the body (`:780`), then posts as the Ship's Computer with `max_responders=len(fresh)` (`:791-794`) and documents "routing held to the members named" (`:766-767`). The author is `system`, so the router takes the agent path (`:456-458`, `:524-529`). `find_targets_for_agent` lists the resolved @mentions first (`:1066-1071`), then every subscribed peer of a department channel (`:1088-1110`). Without the cap at creation, each subscribed peer who is not stopped and is off his per-agent cooldown (`:699-706`, `:728-732`) also gets a notice. The round and BF-236 gates (`:734-749`) cannot filter a creation's notice: both keep records per thread, and a new thread has none (A11; blind spot 5). The requester is among them when subscribed, because the author is `system`, not the requester.

**Why the existing tests did not see it.** `tests/test_ward_room_agents.py:839-859` (`test_discuss_responder_cap_applied`) hands the router a thread-created event that it builds itself, with `"max_responders": 2`. That proves the consumer. `tests/test_ad1347_s3_execution.py:346` proves the producer stores `notice.max_responders == 2`, with a `MagicMock(spec=WardRoomRouter)` (`:231`). No test crosses the seam from `create_thread` through the real router. That is half-chain evidence, which is why both halves passed.

**Item premises checked** (#2116 F2, read 2026-12-13):
- (a) The line numbers have moved: the cap is `ward_room_router.py:534-539`, not `:504-508`; the event is main `threads.py:535-544`, not `:503-512`; the post-only load is `:476-482`, not `:446-449`.
- (b) "Change: carry `max_responders` in the creation event (one key) **and read it in the router**". The second half is wrong. The router already reads it from the event (`:535`), and nothing else in the router reads the field (A2). So the change is the key alone.
- (c) "Check what it changes for AD-1347's notices". Answered in section 2 and blind spot 1.

## 2. Solution

Add `"max_responders": thread.max_responders` to the thread-created event. Nothing else changes in `src/`.

**The class this relies on.** **A thread creation that carries a cap** means `create_thread(..., max_responders=N)` with `N > 0` on a thread whose `thread_mode` is `discuss`. The router's rule caps no other mode (`:538`), at creation or on replies, and F2 does not change that rule. Its producers, enumerated in A3:

| Producer | What it sends | After F2 |
|---|---|---|
| AD-1347 `_announce` (`agent_work_runner.py:791-794`) | `len(fresh)` (at least 1, `:776-777`), mode `discuss` by default | The creation notifies at most the named members, when every named callsign resolves (blind spot 1). A resolved name is a direct target, which the cooldown, round and BF-236 gates do not filter (`:693-697`, `:729-744`); only a stop filters him, and then the thread gets a stop notice and no peer takes his slot (blind spot 5) |
| Captain API `POST /api/wardroom/channels/{id}/threads` (`routers/wardroom.py:277-290`; `CreateThreadRequest.thread_mode: str = "discuss"` with no validation at `api_models.py:216`, `max_responders` default 0 at `:217`) | whatever the caller sets, mode included | A `discuss` creation honours a cap > 0, as AD-424 designed (`decisions-era-4-evolution.md:730`, "Responder controls") (T5). A creation in any other routed mode (`action`, `memory_query`, any string but `inform`) with a cap routes uncapped, exactly as its replies do (T6) |

The other paths stay as they are, each for the reason shown:
- `social_memory.py:78` sends `max_responders=k` (default 3, `:59`) with `thread_mode="memory_query"` (`:77`): a non-discuss mode, so it stays uncapped at creation as on replies (T6 covers the mode through `create_thread`). `post_memory_query` has no caller in `src/` (A8); the Captain API reaches the same class (row above).
- `agent_onboarding.py:544`, `finalize.py:6753`, `shutdown.py:1175` and `crew_start.py:69` send `0`.
- Every other `create_thread` call omits it (default 0, `service.py:426`).
- The HXI sends no `max_responders` (A4).
- The BF-082 DM reroute builds its own DM envelope (`thread_id`, `channel_id`, `author_id`, `author_callsign`, `title`, `body`, optionally `post_id` and `self_referenced`; no `max_responders`, `mentions`, `thread_mode` or `cycle_id`) and calls `route_event` directly (`proactive.py:1332-1355`). Cap selection reads the event for a creation, so `data.get(..., 0)` still gives 0, as before. No F2 test models that envelope; T4 is the generic missing-key case.

**What AD-1347's notice costs after the change (an upper bound on notices):** at most one initial notice for each named member. A stopped member gets none, and the thread gets a stop notice instead (`:699-706`); a name that does not resolve gives its slot to a peer (blind spot 1). Before the change, each subscribed peer of that department channel who is neither named nor stopped and is off his cooldown also gets at most one. This contract does not claim whether a notice starts a turn; T2 shows that one does in its test setup.

**Heavier designs rejected (one line each):**
- Having the router select the cap from the thread row for creation events too (the row lookup moved before the cap at `:534`): no extra read on a creation that notifies, because the context block already reads the row (`:570-572`; the reviewer measured 1 `get_thread` call either way), but one extra read for a creation that returns at the DM-convergence gate (`:541-563`), an edit to the router's shared routing path for a value its creation path already reads from the event (`:535`), and its only gains are keyless envelopes (blind spot 6) and a cap changed by PATCH before delivery (blind spot 8). D1.
- Reordering the targets so named members come first: resolved @mentions already come first (`:1066-1071`, `:978-983`).
- Adding the field to `WardRoomThreadCreatedEvent` (`events.py:799-808`): nothing in `src/` builds that dataclass (A9). Its fields are `thread_id`, `channel_id`, `author_id`, `title`, `author_callsign`, `thread_mode`, `mentions`; the payload already carries `cycle_id`, which it lacks.
- Wiring `default_discuss_responder_cap`: D3.

## 3. Decisions

- **D1 (the rule).** A thread creation that carries a cap notifies at most that many agents when it is created, by the router rule its replies already follow (`ward_room_router.py:534-539`: targets in the router's order, resolved @mentions first, then cut to the cap). The thread-created event carries the thread's `max_responders` as it is at creation; the router is not changed, so cap selection for a creation stays on the event and a non-discuss mode stays uncapped.
- **D2.** The cap keeps the router's target order, and F2 changes neither the order nor the @mention grammar. A named member whose callsign does not resolve takes no slot by name, so the first subscribed peer in registry order takes the slot left open (blind spot 1). This is the decision the Captain could overrule, by asking for the grammar fix first.
- **D3.** A thread created with `max_responders=0` stays uncapped. `default_discuss_responder_cap` (`config_models/crew.py:317`) stays unread (A5, blind spot 2). Wiring it would cap every discuss thread, the Captain's HXI posts and every ambient department notice included. That is a behaviour change for all threads, not a fix for this defect.

The commit message, the PR text and both tracker entries point to D1-D3; they do not restate them. F1's D1-D3 (`prompts/bf-1055-mention-task-event.md`, section 3) are not restated here either.

## 4. Consumers

| Consumer | What it must accept | Evidence |
|---|---|---|
| `WardRoomRouter.route_event` | the key; it reads it at `:535` with default 0 | `ward_room_router.py:534-539` |
| Production event paths to the router | the whole payload, unfiltered | `startup/communication.py:471-509` (fallback: `route_event_coalesced(event_type, data)`; NATS: `payload = {"event_type": ..., **data}`), `startup/finalize.py:5947-5949` (strips only `event_type`) |
| HXI store | an extra key; it reads none of the payload | `ui/src/store/useStore.ts:4263-4268` |
| `cognitive/cycle_posts.py` | an extra key | `:92` branches on the event type; F2 adds no key it reads (the test in `tests/test_ad1393_s1b_cycle_posts.py:438-445` reads `post_id`/`thread_id`/`cycle_id` by name) |
| events.db | nothing: `WARD_ROOM_THREAD_CREATED` is in `GRANDFATHERED` (`event_persistence.py:119`, `:455`), and `is_routed` is true only for declared `DURABLE` members (`:477-479`), so the router writes no row for it. No schema exists to change. | |
| Tests that read the event | key reads by name; no test compares the payload as a whole (A6) | |

## 5. Tests

**New file `tests/test_bf1056_thread_creation_responder_cap.py`** (full code in section 6, P-T1). It follows F1's fixture pattern (`prompts/bf-1055-mention-task-event.md`, P-T1; `tests/test_ad628i_drill_due_checker.py:161-225`): the real `WardRoomService` on `tmp_path`, the real `WardRoomRouter`, the real `CallsignRegistry` and a real `AgentCognitiveQueue` per agent.

The test crew sits in the Engineering channel:
- Forge (`builder`) and LaForge (`engineering_officer`) are stand-ins with callsigns that resolve (`config/standing_orders/crew_profiles/builder.yaml:2`, `engineering_officer.yaml:2`).
- Tucker is a real `TrainingAgent` whose lifecycle records instead of thinking. He is subscribed to Engineering as a cross-department member, which `find_targets_for_agent` includes (`:1091`, `:1098`; AD-621). He is the subscribed peer an uncapped notice reaches.
- Earned agency is off in `SystemConfig()` (`config_models/emergence.py:186`), so no rank gate filters.
- `ward_room.default_discuss_responder_cap` is set to 1 (the model default is 3, `config_models/crew.py:317`), so that the unread default differs from the 3 recipients and from T1's cap 2. A wired default (D3 forbids it) then shows as 1 notice in T2, T4 and T7 (M7). At 3 it could not be told from "no cap" (review F2-01).

| Id | Test | Holds |
|---|---|---|
| T1 | `test_a_work_notice_capped_at_its_named_members_notifies_only_them` | **The seam.** D1, AD-1347's shape (Ship's Computer author, `@Forge @LaForge` first, cap 2): the real `create_thread` emits the key, the real router (through `route_event_coalesced`, the production entry) sends exactly two notices, both `was_mentioned=True`, to Forge and LaForge; Tucker's real queue stays empty |
| T2 | `test_the_same_notice_without_a_cap_also_wakes_the_subscribed_peer` | The control for T1, D3: cap 0 means three notices, Tucker's `was_mentioned=False`, and his notice starts his real cognition once (in this test setup) |
| T3 | `test_an_inform_thread_with_a_cap_notifies_nobody` | AD-424: an `inform` thread carrying a cap still notifies nobody |
| T4 | `test_a_created_event_without_the_key_is_routed_uncapped` | Legacy-envelope compatibility (D1, D3): a thread-created event without the key (one published before F2 and delivered after the restart, blind spot 6) routes uncapped, even when the stored thread has a cap, because cap selection for a creation reads the event, not the row. It is not the BF-082 reroute's DM envelope (section 2) and claims nothing about that path |
| T5 | `test_a_captain_thread_with_a_cap_notifies_that_many_at_creation` | The Captain API class: a Captain discuss thread with no @mention and cap 1 notifies one agent, the first in registry order |
| T6 | `test_a_routed_non_discuss_thread_with_a_cap_notifies_every_target` (parametrised: `action`, `memory_query`) | AD-424 caps only `discuss`, at creation as on replies: a Captain creation in either mode with cap 1 (the Captain API passes `thread_mode` unvalidated; `social_memory` sends `memory_query` with a cap) notifies all three targets |
| T7 | `test_a_captain_thread_whose_cap_cuts_nothing_notifies_every_target` (parametrised: caps `0`, `-1`, `7`) | The value is carried verbatim and a cap that cuts nothing notifies all three, on the ordinary unmentioned Captain shape (reviews F2-R2-01 and the value follow-up): the event carries exactly the stored cap and `mentions == []`, and all three are notified. `0`: D3 (T2 and T4 name two members, so without this case a fallback reading 0 as 1 for a thread naming no one, M13, passes). `-1`: the API accepts any `int` (`api_models.py:217`), `create_thread` stores it unchecked, and the router reads only `> 0` as a cap (`:538`), so a negative cap is no cap (blind spot 10). `7`: above the three targets, so `[:7]` cuts nothing; the only case whose cap exceeds the fixture's recipients, so a clamp or scale of the value (M15) is seen |
| T8 | `test_a_cap_below_the_named_members_notifies_only_the_first_named` | D1 and D2 when the cap is below the names: a Captain thread naming Forge and LaForge with cap 1 notifies Forge only (BF-016a keeps the resolved names in order, `:978-987`; the cap cuts to the first). Named members are not exempt from the cap (M14); the router's "bypass cooldown/caps" comment (`:693`) is about the per-target gates. `_announce` never sends this shape (its cap equals its names, `:780`, `:793`); the Captain API can |

**Input matrix** (which cell each test holds) is in section 7.

**Focused command** (Builder, after the slice; F1's files and F2's together, because the two ride one PR):

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1055_mention_task_event.py tests/test_ad654d_internal_emitters.py tests/test_bf925_silent_guards.py tests/test_bf1020_s4_notification_replies.py tests/test_ad628i_drill_due_checker.py tests/test_ad1393_s1b_cycle_posts.py tests/test_ad1036_exogenous_mention.py tests/test_bf1020_s3_episode_sources.py tests/test_bf1056_thread_creation_responder_cap.py tests/test_ward_room.py tests/test_ward_room_agents.py tests/test_ad1347_s3_execution.py tests/test_unread_dms.py -q -n 0
```

The first eight are F1's focused command (F1 section 5). The last four are F2's immediate consumers, which are not edited: the thread events (`test_ward_room.py:419-425`, `:736-751`), the router's cap from a hand-built event (`test_ward_room_agents.py:839-859`), AD-1347's notice (`test_ad1347_s3_execution.py:346`) and the DM reroute (`test_unread_dms.py`).

## 6. Implementation

### Section 1: `src/probos/ward_room/threads.py`

**P-TH-1** (post-F1 `:533-537`; main `:540-544`)

SEARCH:
```python
            "author_callsign": author_callsign,
            "thread_mode": thread_mode,
            "mentions": extract_mentions(body),
            "cycle_id": current_cycle_id(),  # AD-1393 S1b (#1973): the id bound where the thread is made; "" outside one
        })
```
REPLACE:
```python
            "author_callsign": author_callsign,
            "thread_mode": thread_mode,
            "max_responders": thread.max_responders,  # BF-1056 (#2116 F2): the creation's notices are capped (D1)
            "mentions": extract_mentions(body),
            "cycle_id": current_cycle_id(),  # AD-1393 S1b (#1973): the id bound where the thread is made; "" outside one
        })
```

Builder notes for P-TH-1:
- Use `thread.max_responders`. `_after_thread_commit` unpacks only `thread_mode` and the others named at post-F1 `:525-526`, so no `max_responders` local exists.
- Do not use F1's deleted `# AD-654d: Emit mention TaskEvent` lines as context.
- Do not edit `ward_room_router.py`.

### Section 2: `tests/test_bf1056_thread_creation_responder_cap.py` (new file, full) (P-T1)

```python
"""BF-1056 (#2116 F2): a thread creation that carries a cap notifies at most that many agents when it is created.

Contract: prompts/bf-1056-thread-creation-responder-cap.md (D1-D3). The real WardRoomService on tmp_path, the real
WardRoomRouter and the real CallsignRegistry, built as tests/test_bf1055_mention_task_event.py builds them. Forge and
LaForge (Engineering) are stand-ins whose callsigns resolve. Tucker is a real TrainingAgent whose cognitive lifecycle
records instead of thinking; he is subscribed to the Engineering channel as a cross-department member (AD-621), so he
is the subscribed peer an uncapped notice reaches. The intent bus stands in for IntentBus's queue arm
(``Priority.classify``, then ``queue.enqueue``) and puts each intent in a real AgentCognitiveQueue; the queues are not
started. No LLM runs and no test waits on the clock.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos.cognitive.queue import AgentCognitiveQueue
from probos.cognitive.training_officer import TrainingAgent
from probos.config import SystemConfig, WardRoomConfig
from probos.crew_profile import CallsignRegistry
from probos.types import DispatchAdmission, Priority
from probos.ward_room.service import WardRoomService
from probos.ward_room_router import WardRoomRouter

_THREAD_EVENT = "ward_room_thread_created"
# The shape of AgentWorkRunner._announce's body (agent_work_runner.py): the named members first, then the request.
_WORK_NOTICE = (
    '@Forge @LaForge Pulaski asks engineering for work with event_log_query: "Coolant log". Reason: audit. '
    "Work item wi-1. To take it, reply in this thread with [CLAIM_WORK wi-1]."
)
_STARTED: list[Any] = []


@pytest.fixture(autouse=True)
async def _stop_started_services() -> AsyncIterator[None]:
    """A failed assertion skips the rest of a test, and an open connection keeps the interpreter from exiting."""
    yield
    while _STARTED:
        await _STARTED.pop().stop()


async def _crew(tmp_path: Path) -> SimpleNamespace:
    """The real Ward Room, router and callsign registry; Forge, LaForge and Tucker subscribed to Engineering."""
    events: list[tuple[str, dict[str, Any]]] = []
    ward_room = WardRoomService(
        db_path=str(tmp_path / "ward_room.db"),
        emit_event=lambda event_type, data: events.append((getattr(event_type, "value", event_type), dict(data))),
    )
    await ward_room.start()
    _STARTED.append(ward_room)
    officer = TrainingAgent(pool="training_officer", llm_client=MagicMock(), runtime=None)
    lifecycle = AsyncMock(return_value=MagicMock(name="result"))
    officer._run_cognitive_lifecycle = lifecycle  # records that cognition would start
    forge = SimpleNamespace(id="forge-00000000000000", agent_type="builder", is_alive=True, handle_intent=AsyncMock())
    laforge = SimpleNamespace(
        id="laforge-000000000000", agent_type="engineering_officer", is_alive=True, handle_intent=AsyncMock(),
    )
    tucker = SimpleNamespace(
        id=officer.id, agent_type="training_officer", is_alive=True, handle_intent=officer.handle_intent,
    )
    agents = [forge, laforge, tucker]  # registry order: T5 relies on it
    registry = MagicMock()
    registry.all.return_value = agents
    registry.get_by_pool.side_effect = lambda pool: [a for a in agents if a.agent_type == pool]
    callsigns = CallsignRegistry()
    callsigns.load_from_profiles()
    callsigns.bind_registry(registry)
    queues = {a.id: AgentCognitiveQueue(agent_id=a.id, handler=a.handle_intent) for a in agents}
    sent: list[Any] = []

    async def dispatch_async(intent: Any, **kwargs: Any) -> DispatchAdmission:
        sent.append(intent)
        priority = Priority.classify(
            intent=intent.intent,
            is_captain=intent.params.get("is_captain", False),
            was_mentioned=intent.params.get("was_mentioned", False),
        )
        return DispatchAdmission(queues[intent.target_agent_id].enqueue(intent, priority), route="queue")

    bus = MagicMock()
    bus.dispatch_async = dispatch_async
    trust = MagicMock()
    trust.get_score.return_value = 0.95
    # D3: the configured default stays unread. It is 1, not the model default 3, so that it differs from the three
    # recipients and from T1's cap 2: a wired default then gives 1 notice in T2, T4 and T7. Do not set it back to 3.
    config = SystemConfig(ward_room=WardRoomConfig(default_discuss_responder_cap=1))
    router = WardRoomRouter(
        ward_room=ward_room, registry=registry, intent_bus=bus, trust_network=trust, ontology=None,
        callsign_registry=callsigns, episodic_memory=None, event_emitter=MagicMock(), event_log=AsyncMock(),
        config=config, notify_fn=None,
    )
    channel = await ward_room.get_channel_by_department("engineering")
    assert channel is not None  # made by WardRoomService.start
    for agent in agents:
        await ward_room.subscribe(agent.id, channel.id)
    await router.populate_membership_cache()
    return SimpleNamespace(
        ward_room=ward_room, router=router, events=events, sent=sent, queues=queues, lifecycle=lifecycle,
        officer=officer, forge=forge, laforge=laforge, tucker=tucker, channel=channel,
    )


async def _create(
    crew: SimpleNamespace, author_id: str, author_callsign: str, body: str, **kwargs: Any,
) -> dict[str, Any]:
    """Create one thread through the real service and return the thread-created event it emitted."""
    await crew.ward_room.create_thread(
        crew.channel.id, author_id, "[Work request] Coolant log", body, author_callsign=author_callsign, **kwargs,
    )
    [created] = [data for name, data in crew.events if name == _THREAD_EVENT]
    crew.events.clear()
    return created


def _notices(crew: SimpleNamespace) -> set[tuple[str, bool]]:
    assert {i.intent for i in crew.sent} <= {"ward_room_notification"}
    return {(i.target_agent_id, i.params["was_mentioned"]) for i in crew.sent}


def _pending(crew: SimpleNamespace) -> list[int]:
    return [crew.queues[a.id].pending_count() for a in (crew.forge, crew.laforge, crew.tucker)]


async def test_a_work_notice_capped_at_its_named_members_notifies_only_them(tmp_path: Path) -> None:
    """D1 across the seam: the real create_thread emits the cap, and the real router holds the creation to it."""
    crew = await _crew(tmp_path)
    created = await _create(crew, "system", "Ship's Computer", _WORK_NOTICE, max_responders=2)
    assert (created["max_responders"], created["thread_mode"], created["mentions"]) == (2, "discuss", ["Forge", "LaForge"])
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)  # the production entry; a creation routes at once
    assert len(crew.sent) == 2
    assert _notices(crew) == {(crew.forge.id, True), (crew.laforge.id, True)}
    assert _pending(crew) == [1, 1, 0]  # Tucker, the subscribed peer, is not notified


async def test_the_same_notice_without_a_cap_also_wakes_the_subscribed_peer(tmp_path: Path) -> None:
    """The control for T1 (D3: 0 is no cap): Tucker is notified too, and that notice starts his cognition."""
    crew = await _crew(tmp_path)
    created = await _create(crew, "system", "Ship's Computer", _WORK_NOTICE)
    assert created["max_responders"] == 0
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert len(crew.sent) == 3
    assert _notices(crew) == {(crew.forge.id, True), (crew.laforge.id, True), (crew.tucker.id, False)}
    assert _pending(crew) == [1, 1, 1]
    [to_tucker] = [i for i in crew.sent if i.target_agent_id == crew.tucker.id]
    await crew.officer.handle_intent(to_tucker)
    assert crew.lifecycle.await_count == 1  # the cognitive turn the cap in T1 saves


async def test_an_inform_thread_with_a_cap_notifies_nobody(tmp_path: Path) -> None:
    """AD-424: an inform thread notifies no agent; carrying the cap changes nothing."""
    crew = await _crew(tmp_path)
    created = await _create(crew, "system", "Ship's Computer", _WORK_NOTICE, thread_mode="inform", max_responders=2)
    assert (created["max_responders"], created["thread_mode"]) == (2, "inform")  # premise
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert crew.sent == []
    assert _pending(crew) == [0, 0, 0]


async def test_a_created_event_without_the_key_is_routed_uncapped(tmp_path: Path) -> None:
    """Legacy-envelope compatibility (D1): a thread-created event without max_responders, as one published before
    BF-1056 and delivered after the restart, is routed uncapped even for a stored thread with a cap, because cap
    selection reads the thread row only for post events. This is not the BF-082 reroute's event (proactive.py builds a
    DM envelope with a body and no mentions, thread_mode or cycle_id); no claim is made about that path here."""
    crew = await _crew(tmp_path)
    created = await _create(crew, "system", "Ship's Computer", _WORK_NOTICE, max_responders=2)
    del created["max_responders"]
    await crew.router.route_event(_THREAD_EVENT, created)
    assert len(crew.sent) == 3
    assert _notices(crew) == {(crew.forge.id, True), (crew.laforge.id, True), (crew.tucker.id, False)}


async def test_a_captain_thread_with_a_cap_notifies_that_many_at_creation(tmp_path: Path) -> None:
    """The Captain API class (AD-424): a discuss thread with no @mention and cap 1 notifies one agent, the first
    subscribed crew member in registry order."""
    crew = await _crew(tmp_path)
    created = await _create(crew, "captain", "Captain", "Coolant loop status, anyone?", max_responders=1)
    assert (created["max_responders"], created["mentions"]) == (1, [])  # premise
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert [(i.target_agent_id, i.params["was_mentioned"]) for i in crew.sent] == [(crew.forge.id, False)]
    assert _pending(crew) == [1, 0, 0]


@pytest.mark.parametrize("thread_mode", ["action", "memory_query"])
async def test_a_routed_non_discuss_thread_with_a_cap_notifies_every_target(tmp_path: Path, thread_mode: str) -> None:
    """AD-424 caps only discuss threads, at creation as on replies. The Captain API passes thread_mode unvalidated
    (CreateThreadRequest) and social_memory sends memory_query with a cap; such a creation with cap 1 notifies all."""
    crew = await _crew(tmp_path)
    created = await _create(
        crew, "captain", "Captain", "Coolant loop status, anyone?", thread_mode=thread_mode, max_responders=1,
    )
    assert (created["max_responders"], created["thread_mode"]) == (1, thread_mode)  # premise
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert len(crew.sent) == 3
    assert _notices(crew) == {(crew.forge.id, False), (crew.laforge.id, False), (crew.tucker.id, False)}
    assert _pending(crew) == [1, 1, 1]


@pytest.mark.parametrize("cap", [0, -1, 7])
async def test_a_captain_thread_whose_cap_cuts_nothing_notifies_every_target(tmp_path: Path, cap: int) -> None:
    """The event carries the stored cap verbatim, and a cap that cuts nothing notifies every target. 0 is no cap (D3;
    T2 and T4 name two members, so this is the unnamed case a fallback reading 0 as 1 would fail); -1 is no cap, since
    the router reads only a cap above 0; 7 is above the three targets, so a clamp of the value would show."""
    crew = await _crew(tmp_path)
    created = await _create(crew, "captain", "Captain", "Coolant loop status, anyone?", max_responders=cap)
    assert (created["max_responders"], created["thread_mode"], created["mentions"]) == (cap, "discuss", [])  # premise
    assert type(created["max_responders"]) is int  # premise: the value, not a look-alike (True == 1, 7.0 == 7)
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert len(crew.sent) == 3
    assert _notices(crew) == {(crew.forge.id, False), (crew.laforge.id, False), (crew.tucker.id, False)}
    assert _pending(crew) == [1, 1, 1]


async def test_a_cap_below_the_named_members_notifies_only_the_first_named(tmp_path: Path) -> None:
    """D1 and D2: the cap cuts named members too, in the router's order. A Captain thread naming Forge and LaForge
    with cap 1 notifies Forge only (BF-016a keeps the resolved names, in order; the cap keeps the first)."""
    crew = await _crew(tmp_path)
    created = await _create(
        crew, "captain", "Captain", "@Forge @LaForge coolant loop status? One of you is enough.", max_responders=1,
    )
    assert (created["max_responders"], created["mentions"]) == (1, ["Forge", "LaForge"])  # premise
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert [(i.target_agent_id, i.params["was_mentioned"]) for i in crew.sent] == [(crew.forge.id, True)]
    assert _pending(crew) == [1, 0, 0]
```

Builder notes for P-T1:
- The fixture does not bind a callsign registry to the Ward Room. F2 needs none (mention links are F1's D3), so the file does not depend on F1's `attach_callsign_registry` name.
- If T2's `handle_intent` does not reach the lifecycle, stop and report; do not loosen the assertion. `cognitive_agent.py:8334-8337` takes a targeted `ward_room_notification` as direct, and BF-239's gate (`:8352-8354`) skips only an agent already engaged with the thread, which a fresh agent is not.
- If T5's Captain notice reaches more than Forge, stop and report: `find_targets` with no @mention takes the subscribed agents in registry order (`:1009-1035`), then the cap cuts the list.
- If T6 notifies fewer than three, stop and report: the department branch of `find_targets` does not read `thread_mode` (`:1009-1035`; only the ship branch does, `:999`), and the cap applies to `discuss` only (`:538`).
- Keep the fixture's `default_discuss_responder_cap=1` and its comment (F2-01); M7 depends on it.
- Keep T7's body free of `@` (its premise asserts `mentions == []`); M13 depends on it. Keep its three caps: 0 (M3, M7, M11, M13), -1 (M16, M17), 7 (M15).
- If T7's `-1` case raises or notifies fewer than three, stop and report: `create_thread` stores the value unchecked (`ward_room/threads.py:434-512`; `WardRoomThread` is a plain dataclass, `models.py:25-37`), and the router caps only `> 0` (`:538`).
- If T8 notifies LaForge too, stop and report: with a resolved Captain @mention `find_targets` returns the resolved names in mention order (`:978-987`), and the cap keeps the first (`:538-539`).

## 7. Mutation table (to execute; not run)

Anchors are on the post-change files. The campaign runs the focused command's files. The ids are the tests in `tests/test_bf1056_thread_creation_responder_cap.py`.

| # | Mutant (anchor -> replacement) | Killed by |
|---|---|---|
| M1 | `threads.py`: `            "max_responders": thread.max_responders,  # BF-1056 (#2116 F2): the creation's notices are capped (D1)` -> `            "max_responders": 0,` | T1 `test_a_work_notice_capped_at_its_named_members_notifies_only_them`, T3 `test_an_inform_thread_with_a_cap_notifies_nobody` (premise), T5 `test_a_captain_thread_with_a_cap_notifies_that_many_at_creation`, T6 `test_a_routed_non_discuss_thread_with_a_cap_notifies_every_target` (premise, both modes), T8 `test_a_cap_below_the_named_members_notifies_only_the_first_named` (premise: 0, not 1) |
| M2 | `threads.py`: same anchor -> `            "max_responders_": thread.max_responders,` (key not read) | T1, T2, T3, T5, T6, T7, T8 (`KeyError` on each premise read), T4 (`KeyError` at its `del`) |
| M3 | `threads.py`: same anchor -> `            "max_responders": thread.max_responders or 1,` | T2 `test_the_same_notice_without_a_cap_also_wakes_the_subscribed_peer`, T7 `test_a_captain_thread_whose_cap_cuts_nothing_notifies_every_target` (case `0`; premise: 1, not 0; 0 must stay no cap, D3) |
| M4 | `ward_room_router.py` (unchanged code; shows the seam test bites; the routing of the F1-only tree, whose event has no key): `        thread_max_responders = data.get("max_responders", 0)` -> `        thread_max_responders = 0` | T1 (`assert len(crew.sent) == 2` fails with 3), T5, T8 |
| M5 | `ward_room_router.py` (unchanged code): same anchor -> `        thread_max_responders = data.get("max_responders", 2)` | T4 `test_a_created_event_without_the_key_is_routed_uncapped` |
| M6 | `ward_room_router.py` (unchanged code): `            target_agent_ids = target_agent_ids[:thread_max_responders]` -> `            target_agent_ids = target_agent_ids[-thread_max_responders:]` | T1 (keeps LaForge and Tucker), T5 (keeps Tucker), T8 (keeps LaForge) |
| M7 | `ward_room_router.py` (unchanged code; the default wired, D3): `        thread_max_responders = data.get("max_responders", 0)` -> `        thread_max_responders = data.get("max_responders", 0) or self._config.ward_room.default_discuss_responder_cap` | T2, T4, T7 (1 notice, not 3); needs the fixture's cap of 1 (F2-01) |
| M8 | `threads.py` (the key with another value): P-TH-1's anchor -> `            "max_responders": len(extract_mentions(body)),` | T2 (premise: 2, not 0), T5 (premise: 0, not 1), T6 (premise: 0, not 1), T8 (premise: 2, not 1) |
| M9 | `ward_room_router.py` (unchanged code; the cap applied to every routed mode; was SV1): `        if thread_mode == "discuss" and thread_max_responders > 0:` -> `        if thread_max_responders > 0:` | T6, both modes (1 notice, not 3) |
| M10 | `ward_room_router.py` (unchanged code; the cap selected from the row for creations too): `        if event_type == "ward_room_post_created":` -> `        if True:` | T4 (2 notices from the row's cap, not 3) |
| M11 | `ward_room_router.py` (unchanged code; 0 read as a cap): M9's anchor -> `        if thread_mode == "discuss" and thread_max_responders >= 0:` | T2, T4, T7 (0 notices) |
| M12 | `threads.py` (the key sent for discuss only): P-TH-1's anchor -> `            "max_responders": thread.max_responders if thread.thread_mode == "discuss" else 0,` | T3 (premise: 0, not 2), T6 (premise: 0, not 1) |
| M13 | `threads.py` (a mention-aware fallback: 0 read as 1 for a thread that names no one; review F2-R2-01): P-TH-1's anchor -> `            "max_responders": thread.max_responders or (0 if extract_mentions(body) else 1),` | T7 case `0` (premise: 1, not 0). By reading, every other case keeps its value (T2 and T4 name two members; T1, T3, T5, T6, T8 and T7's `-1` and `7` carry a non-zero cap) |
| M14 | `threads.py` (named members exempt from the cap): P-TH-1's anchor -> `            "max_responders": max(thread.max_responders, len(extract_mentions(body))) if thread.max_responders else 0,` | T8 (premise: 2, not 1), T7 case `-1` (premise: 0, not -1). By reading, every other case keeps its value (T1's cap equals its names; T2 and T7's `0` carry 0; T3, T5, T6 and T7's `7` carry a cap at least their names) |
| M15 | `threads.py` (the value clamped; value follow-up): P-TH-1's anchor -> `            "max_responders": min(thread.max_responders, 2),` | T7 case `7` (premise: 2, not 7; also 2 notices, not 3). Every other cap used is at most 2 |
| M16 | `threads.py` (the sign dropped): P-TH-1's anchor -> `            "max_responders": abs(thread.max_responders),` | T7 case `-1` (premise: 1, not -1; also 1 notice, not 3). Every other cap used is at least 0 |
| M17 | `ward_room_router.py` (unchanged code; any non-zero value read as a cap): M9's anchor -> `        if thread_mode == "discuss" and thread_max_responders:` | T7 case `-1` (`[:-1]` drops Tucker: 2 notices, not 3). Every other cap used is at least 0 |

Wider kills from T7's new cases, by reading: M1 also fails T7 `-1` and `7` (premise: 0); M8 also fails T7 `-1` and `7` (premise: 0, the number of names).

M10's anchor occurs once in `ward_room_router.py` (`:477`). M1-M3, M8 and M12-M16 share P-TH-1's anchor (`body` is in scope in `_after_thread_commit`: the line below it already calls `extract_mentions(body)`); M4, M5 and M7 share theirs; M9, M11 and M17 share M9's. Every mutant is applied alone.

**Input matrix of the creation's cap** (review F2-R2-01's class). Dimensions: author (Captain; the Ship's Computer; a crew agent), names (none; resolving; not resolving), cap (key missing; negative; 0; above 0 and at least the names; above 0 and below the names; above the number of targets), mode (`discuss`; `inform`; another routed mode), channel (department; ship; DM). The router's rule: the cap cuts the target list when the mode is `discuss` and the cap is above 0 (`:538-539`); the producer's key is `thread.max_responders`. The fixture is the Engineering department channel.

| Cell (author / names / cap / mode / channel) | Test | Wrong implementations it pins |
|---|---|---|
| C1 Ship's Computer / resolving / 2 = names / discuss / department | T1 | M1, M4, M6 |
| C2 Captain / resolving / 1 < names / discuss / department | T8 (new) | M14, M1, M4, M6, M8 |
| C3 Ship's Computer / resolving / 0 / discuss / department | T2 | M3, M7, M8, M11 |
| C4 Captain / none / 0 / discuss / department | T7 `0` (new) | M13, M3, M7, M11 |
| C5 Captain / none / 1 / discuss / department | T5 | M1, M4, M6, M8 |
| C6 Captain / none / 1 / `action`, `memory_query` / department | T6 | M9, M12, M1, M8 |
| C7 Ship's Computer / resolving / 2 / `inform` / department | T3 | M12, M1 (premises) |
| C8 Ship's Computer / resolving / key missing (stored 2) / discuss / department | T4 | M5, M7, M10, M11, M2 |
| C9 Captain / none / -1 (negative) / discuss / department | T7 `-1` (new) | M16, M17, M14, M1, M8 |
| C10 Captain / none / 7 > the 3 targets / discuss / department | T7 `7` (new) | M15, M1, M8 |

**The value dimension.** Before C9 and C10 every cap used was 0, 1 or 2 and the fixture has three recipients, so any transform of the value that maps 0, 1 and 2 to themselves (a clamp at 2 or above, an offset or scale applied only above 2) passed every case. C10 pins the value verbatim above the recipients; C9 pins the sign. T7's `type(...) is int` premise pins the type (see the value addendum in the round-2 Revision block). Not covered: a transform that is the identity on {-1, 0, 1, 2, 7} and differs elsewhere (for example a clamp at 7 or above); judged not plausible, since no producer has a reason to bound a cap the router already bounds by the target count.

**Cells not covered, each with its reason** (no case added):
- G1, a crew-agent author (not the Ship's Computer), any cell. The router takes the same path for every non-empty author that is not the Captain (`is_agent_post`, `:458`; `find_targets_for_agent`, `:524-529`), which C1, C3, C7 and C8 run; the key reads no author. A wrong implementation would have to branch on the author id in `_after_thread_commit`. Reachable (the Captain API takes any `author_id`, `api_models.py:212`); judged not plausible for a one-key change.
- G2, the Ship's Computer with a cap below its names. `_announce` never sends it (its cap is the number it names, `:780`, `:793`); the cut is the line C2 runs.
- G3, the Ship's Computer naming no one. `_announce` always names at least one member (`:776-780`). The mention-keyed producer mutants (M8, M13, M14) are killed in C2-C5.
- G4, names that do not resolve (`@O'Brien`, blind spot 1). The producer resolves nothing: the key is the stored cap, and the event's `mentions` is the raw `extract_mentions(body)` list. With a Captain author an unresolved name routes as C4 or C5 (BF-016a needs a resolved target, `:986`); with an agent author it adds no target (`:1069-1071`). A producer that resolved names to pick the cap would be new code with a registry dependency; judged not plausible.
- G5, a DM channel. A DM's targets are the one other participant plus resolved names (`:1037-1046`, `:1074-1086`), so a cap of 1 or more changes nothing unless a name adds a second target. Neither the cap line (`:538`) nor the key reads the channel type. A channel-keyed producer variant would survive; the fixture has no DM channel; judged not plausible.
- G6, a ship channel. A Captain thread there takes every crew agent in registry order (`:990-1007`) and is cut by the same line C5 runs; neither the cap line nor the key reads the channel. Not covered for the same reason as G5.
- G7, cap 0 with `inform` or another routed mode. No cap applies either way (`:493-494`, `:538`). Every mutant that caps a non-discuss mode is killed in C6; every one that reads 0 as a cap, in C3 or C4.
- G8, a target inside the cap that a per-target filter then drops (a stopped target; an unnamed target on cooldown). Moving the cap after the filters (`:692-749`) is not covered: no F2 test stops a target or puts an unnamed one on cooldown, and the router is not edited (D1, section 8). The current order is blind spot 5.
- G9, a cap changed by PATCH between creation and a delayed delivery (blind spot 8). The tests route in process, at once.

**Survivors by design:**
- SV1: retired. It is M9, killed by T6 (review F2-02: the Captain API reaches a routed non-discuss mode with a cap).
- SV2: the comment on P-TH-1's line.

**Not covered by any mutant, named so that no one reads the table as covering them:** G1-G9 above; the two that concern routing behaviour rather than an input cell are G8 (the cap before the per-target filters) and G9 (a PATCH before a delayed delivery).

## 8. What This Does NOT Change

- `ward_room_router.py`: targeting, order, the cap rule, AD-424's `inform` skip, the stop notice, cooldowns, rounds, and where cap selection reads from (the event for a creation, the row for a post).
- The cap's mode rule (`:538`): a routed thread in any mode but `discuss` (`action`, `memory_query`, any other string the Captain API accepts) stays uncapped at creation exactly as its replies do (T6).
- The notices for replies: they already read the cap from the thread row (`:536-537`).
- `agent_work_runner.py` and the @mention grammar (`ward_room/models.py:191`): D2, blind spot 1.
- `default_discuss_responder_cap`: D3, blind spot 2.
- `WardRoomThreadCreatedEvent` (`events.py:799-808`), `event_persistence.py`, the HXI, the API models (`thread_mode` stays an unvalidated `str`).
- F1's changes (`prompts/bf-1055-mention-task-event.md`).

## 9. Acceptance Criteria

1. The thread-created event carries `max_responders` (P-TH-1). `git diff` of the F2 commit touches under `src/` only that one line of `threads.py`.
2. The focused command (section 5) passes at `-n 0`, with the 8 new test functions (11 collected) present and none skipped.
3. Red-first evidence, two separate measurements; quote both in the PR:
   - (a) **The new file against the F1-only tree** (P-TH-1 reverted, nothing else): every case fails at the event key, before routing. T1, T2, T3, T5, T6 (both modes), T7 and T8 fail with `KeyError: 'max_responders'` at their premise read; T4 fails with the same `KeyError` at its `del`. Quote T1's failure. This shows that the tests read the key; it does not measure notices. Keep the premise assertions.
   - (b) **The over-notification, measured at the consumer:** the campaign's M4 row. With the router reading no cap from the event, which is how it routes on the F1-only tree (the key is absent and `data.get("max_responders", 0)` gives 0, `:535`), T1 fails at `assert len(crew.sent) == 2` with 3 (Tucker notified). Quote that failure. No separate probe and no test edit is needed.
4. `ruff check` on the new test file is clean.
5. The mutation table is executed: M1-M17 killed by the named tests, with SV2 the only survivor.
6. PROGRESS.md and DECISIONS.md carry the entries in section 14, above F1's, and `scripts/gen_ad_ledger.py --check` passes.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 10. Verified Against Codebase (2026-12-13, base `232696b83994bae02c44bebce9d4757148e2e01e`; post-F1 `threads.py` from `G:\tmp\b13-emit-v1\`)

```
Read post-F1 threads.py:427-537
  427-431: async def create_thread(... thread_mode: str = "discuss", max_responders: int = 0,
  496: thread_mode=thread_mode, max_responders=max_responders,
  521-526: async def _after_thread_commit(self, thread, peer_matches) ... author_callsign, thread_mode, channel_name = ...
  528-537: self._emit(EventType.WARD_ROOM_THREAD_CREATED, { "thread_id" ... "thread_mode": thread_mode,
           "mentions": extract_mentions(body), "cycle_id": current_cycle_id(), ... })
Grep 'extract_mentions\(|"cycle_id": current_cycle_id\(\)' post-F1 threads.py -> 535, 536 only (SEARCH unique)
Read post-F1 threads.py:583-598 -> 593: '"thread_mode": thread_mode,' at 24-space indent (not the SEARCH's 12)
Grep 'WARD_ROOM_THREAD_CREATED' src/probos -> events.py:68, :801; event_persistence.py:455; cycle_posts.py:38, :92;
  ward_room/threads.py:535 (main)
Read ward_room_router.py:453-539
  453: if event_type not in ("ward_room_thread_created", "ward_room_post_created"):
  456-458: author_id ...; is_captain = (author_id == "captain"); is_agent_post = not is_captain and author_id != ""
  476-482: thread_detail = None; if event_type == "ward_room_post_created": ... get_thread(thread_id)
  493-494: if thread_mode == "inform": return
  517-529: find_targets (Captain) / find_targets_for_agent
  534-539: thread_max_responders = data.get("max_responders", 0) ... target_agent_ids[:thread_max_responders]
Read ward_room_router.py:359-375 -> route_event_coalesced: a thread-created event routes at once (373-375)
Read ward_room_router.py:968-1048, 1050-1112 -> mentions first (978-983, 1066-1071); department subscribers in
  registry order (1009-1035, 1088-1110); 985-987 BF-016a Captain @mention => only those
Read ward_room_router.py:692-772 -> per-target stop (699-706), cooldown (728-732), round (734-736), BF-236 (744-749);
  761: "was_mentioned": agent_id in mentioned_agent_ids
Read agent_work_runner.py:765-798 -> 766-767 docstring "routing held to the members named (max_responders)";
  780 " ".join(f"@{self._callsign_of(slot)}" ...); 791-794 create_thread(... author_id=SHIP_COMPUTER_ID ...
  max_responders=len(fresh))
Read startup/finalize.py:3851-3854 -> callsign_of: callsign or slot_id
Read ward_room/models.py:191-196 -> _MENTION_PATTERN = re.compile(r'@(\w+)'); extract_mentions = findall
Grep '^(callsign|department):' config/standing_orders/crew_profiles -> builder "Forge"/engineering,
  engineering_officer "LaForge"/engineering, training_officer "Tucker"/operations,
  operations_officer "O'Brien"/operations, architect "Number One"/science
Read crew_utils.py:58-76 -> builder, engineering_officer, training_officer in _WARD_ROOM_CREW; ontology None => set
Read config_models/emergence.py:184-186 -> EarnedAgencyConfig.enabled: bool = False
Read crew_profile.py:707-770 -> load_from_profiles keys callsign.lower(); resolve via get_by_pool(agent_type)
Read cognitive/social_memory.py:52-83 -> thread_mode="memory_query", max_responders=k (k: int = 3)
Read routers/wardroom.py:21, 277-290 -> prefix "/api/wardroom"; max_responders=req.max_responders
Read api_models.py:211-217 -> CreateThreadRequest ... max_responders: int = 0
Read ward_room/service.py:424-433 -> create_thread(..., author_callsign="", thread_mode="discuss", max_responders=0)
Read proactive.py:1332-1355 -> event_data without max_responders; rt.ward_room_router.route_event(...)
Read startup/communication.py:471-509; Grep route_event_coalesced startup/ -> finalize.py:5947-5949
Read event_persistence.py:23-31, 104-123, 466-479 -> GRANDFATHERED (AD-1195 snapshot) holds WARD_ROOM_THREAD_CREATED
  (:455); is_routed = DECLARATIONS.get(name) is DURABLE and not owner-written
Read events.py:798-808 (re-read on main bdc031d8) -> WardRoomThreadCreatedEvent fields: thread_id, channel_id,
  author_id, title, author_callsign, thread_mode, mentions (808); no cycle_id, no max_responders
Read ui/src/store/useStore.ts:4263-4269 -> case 'ward_room_thread_created': refresh flags only
Read config.py:3597-3605 -> AgentWorkConfig "Default off" ... enabled: bool = False
Read cognitive_agent.py:8330-8370 -> is_direct for targeted ward_room_notification; BF-239 engagement gate
Read tests/test_ward_room_agents.py:839-859 -> hand-built event with "max_responders": 2 into route_event
Read tests/test_ad1347_s3_execution.py:231, 346 -> MagicMock(spec=WardRoomRouter); notice.max_responders == 2
Read tests/test_ad628i_drill_due_checker.py:161-233 -> the fixture pattern; get_channel_by_department
Read tests/test_ad1393_s1b_cycle_posts.py:438-445 -> reads post_id / thread_id / cycle_id by name
Read tests/test_ward_room.py:736-751 -> evt["data"]["thread_mode"] == "inform"
git ls-files --eol src/probos/ward_room/threads.py PROGRESS.md DECISIONS.md -> i/lf w/crlf (all three)

Revision 2026-12-13, re-read on main bdc031d8:
Read ward_room_router.py:470-579 -> 476-482 post-only row read; 488-494 mode, inform return; 517-529 targeting;
  534-539 cap (unchanged); 541-565 DM-convergence gate with return at 563; 570-572
  'if not thread_detail: thread_detail = await self._ward_room.get_thread(thread_id)' (context block, after the cap)
Grep 'event_type == "ward_room_post_created"' ward_room_router.py -> 477 only (M10 anchor unique)
Grep 'thread_mode' ward_room_router.py -> 488, 490, 493, 522, 538, 973, 999 (ship branch only), 1168, 1315
Read ward_room_router.py:968-1048 -> department branch (1009-1035) reads no thread_mode; DM branch 1037-1046
Read ward_room_router.py:687-690, 750-772 -> trigger_post_id = data.get("post_id") or ""; carried on each notice
Read ward_room/threads.py:528-544 -> P-TH-1 SEARCH lines 540-544; 532-533 unpack no max_responders local
Read ward_room/threads.py:707-722 -> update_thread allows locked, thread_mode, max_responders, pinned
Grep 'update_thread\(' src/probos -> routers/wardroom.py:318, :325 (Captain PATCH); service.py:435-436
Grep 'class CreateThreadRequest|thread_mode|max_responders' api_models.py -> 211, 216 'thread_mode: str =
  "discuss"' (no validator in the class), 217; UpdateThreadRequest 223-224
Read routers/wardroom.py:276-291 -> thread_mode=req.thread_mode, max_responders=req.max_responders
Grep 'class WardRoomConfig|default_discuss_responder_cap|model_config|frozen' config_models/crew.py -> 310, 317
  (int = 3); no model_config, so not frozen
Grep 'ward_room: |WardRoomConfig' config.py -> 156 (imported into probos.config), 3981
  'ward_room: WardRoomConfig = WardRoomConfig()'
Grep 'line-length|^select|extend-select' pyproject.toml -> nothing (ruff defaults; E501 not selected)
Read cognitive/journal.py:188-208 -> cycle_causes(cycle_id, agent_id, ..., intent, trigger_thread_id,
  trigger_post_id, ...)
Read cognitive/cycle_cause.py:106-144 -> ward_room_notification: thread_id, trigger_post_id, author kept
Read cognitive/cognitive_agent.py:7731-7752 -> the row is written when the lifecycle returns or raises
Grep 'cognitive_journal\.db' src/probos -> doctor/checks/token_accounting_check.py:38 JOURNAL_FILE
Grep '^# ProbOS Progress|^## Era V' -> PROGRESS.md:1, DECISIONS.md:11

Revision 2026-12-13 (review round 2), re-read on main bdc031d8:
Read ward_room_router.py:450-584 -> 456-458 is_agent_post for every non-empty author but the Captain; 463-472 a Captain
  post clears the thread's rounds and BF-236 records; 505-514 thread round limit (agent posts; a new thread is round 0)
Read ward_room_router.py:600-683 -> 607-608 cooldown: agent_cooldown_seconds for agent posts, else
  _WARD_ROOM_COOLDOWN_SECONDS (30, :72); 615-622 BF-173; 631-638 mentioned_agent_ids = resolved @mentions;
  675-681 BF-201 post cap
Read ward_room_router.py:684-793 -> 693-697 is_direct_target = resolved @mention or DM channel; 699-706 stop, stop
  notice only 'if is_direct_target'; 708-726 DM exchange limit; 728-732 cooldown, 734-736 round (also needs
  is_agent_post), 744-749 BF-236, each 'if not is_direct_target'; 761 was_mentioned; 788-790 dispatch_async
Read ward_room_router.py:964-1112 -> find_targets: 978-983 resolved mentions in order, 985-987 BF-016a, 990-1007
  ship, 1009-1035 department, 1037-1046 DM; find_targets_for_agent: 1066-1071 mentions, 1074-1086 DM, 1088-1110
  department
Read ward_room_router.py:201-214, 253-255 -> record_round_post / has_posted_in_round keyed (agent_id, thread_id);
  update_cooldown keyed by agent only
Read agent_work_runner.py:765-798 -> 766-767 docstring "with routing held to the members named (``max_responders``)"
  (nothing about turns); 776-777 'if not fresh: return 0'; 780 one '@' per fresh member; 793 max_responders=len(fresh)
Read api_models.py:211-217 -> CreateThreadRequest.author_id: str; routers/wardroom.py:284-290 author_id=req.author_id

Value follow-up 2026-12-13, re-read on main bdc031d8:
Read ward_room/threads.py:434-512 -> create_thread(..., max_responders: int = 0): channel, restriction, firewall and
  peer checks; no check of max_responders; WardRoomThread(... max_responders=max_responders); INSERT as given
Read ward_room/models.py:25-37 -> @dataclass WardRoomThread ... max_responders: int = 0 ("0 = unlimited, >0 = cap");
  :117 'max_responders INTEGER NOT NULL DEFAULT 0' (no CHECK)
Grep 'max_responders' ward_room/models.py -> 37, 117 only
Read ward_room_router.py:359-375 -> route_event_coalesced awaits route_event for a creation, no try
Grep 'async def route_event\(|^        try:|except Exception' ward_room_router.py -> route_event at 425; the first
  handler after it is 564 (the DM-convergence try, 543-565, after the cap) and 644 is a try/finally around
  _route_to_agents, so :535-539 run unguarded and a TypeError there reaches the caller
```

## 11. Absence Verified (2026-12-13)

```
A1 CLAIM: the thread-created event carries no max_responders before F2
   RUN:   Grep 'max_responders' post-F1 threads.py
   FOUND: 249, 262, 343, 364, 431, 496, 500, 505, 670, 683, 693, 712, 723, 870, 880; the dict key form
          '"max_responders":' only at 723 and 880 (get_thread / browse rows); none in 528-537
   HOLDS: yes

A2 CLAIM: nothing else in the router reads max_responders
   RUN:   Grep 'max_responders' src/probos/ward_room_router.py
   FOUND: 535, 537, 538, 539
   HOLDS: yes

A3 CLAIM: the producers of a thread creation that carries a cap are AD-1347 _announce and the Captain API
   RUN:   Grep 'max_responders' src/probos (keyword use)
   FOUND: agent_onboarding.py:544 (=0), agent_work_runner.py:793 (=len(fresh)), finalize.py:6753 (=0),
          shutdown.py:1175 (=0), crew_start.py:69 (=0), routers/wardroom.py:289 (=req.max_responders),
          cognitive/social_memory.py:78 (=k, mode memory_query), service.py:426/431 (forwarding), plus the
          model, router and threads.py lines
   RUN:   Grep (multiline) 'create_thread\(\s*[\w.]+,\s*[\w.]+,\s*[\w.]+,\s*[\w.]+,\s*[\w.]+,\s*[\w."]+,' src/probos
   FOUND: service.py:430-431 only (the forwarding call); no caller passes it positionally
   HOLDS: yes

A4 CLAIM: the HXI sends no max_responders
   RUN:   Grep 'max_responders' ui/src
   FOUND: store/types.ts:602 (the thread view type), two test fixtures
          (WardRoomPanel.lifecycle.ad1308s3a.test.tsx:23, WardRoomThreadList.multiAgent.test.tsx:36)
   HOLDS: yes, no request body carries it

A5 CLAIM: default_discuss_responder_cap is read nowhere
   RUN:   Grep 'default_discuss_responder_cap' over the worktree
   FOUND: config_models/crew.py:317 (definition), config/system.yaml:908, decisions-era-4-evolution.md:730,
          docs/development/config-reference.md:887, docs/development/config-facade-baseline.yaml:3880,
          prompts/archive (ad-416, ad-424), tests/test_ad1270e2g_crew_models.py:230 (model default pin)
   HOLDS: yes, no reader under src/

A6 CLAIM: no test compares the thread-created payload as a whole
   RUN:   Grep 'WARD_ROOM_THREAD_CREATED|ward_room_thread_created' tests/ -> 17 files; Grep '== \{' in the
          ward_room / ad1393 / issue1969 / ad1360_s2a / ad637c / ad654a / bf874 / bf237 / bf238 / ad616 /
          unread_dms / bf1009 tests
   FOUND: test_ad1393_s1b_cycle_posts.py:276, :366, :442, :470 (derived keys); test_ad637c_wardroom_nats.py:155
          (a hand-emitted dict, not create_thread's); test_ward_room.py:137 (thread ids); test_ward_room_dms.py:566
   HOLDS: yes

A7 CLAIM: the @mention grammar defect (blind spot 1) is not recorded on GitHub
   RUN:   gh search issues "MENTION_PATTERN"; "extract_mentions"; "O'Brien mention callsign apostrophe";
          "Number One mention"
   FOUND: [] ; #1895 and #1969 (neither about the grammar) ; [] ; []
   HOLDS: yes, as far as four independent searches show

A8 CLAIM: post_memory_query has no caller in src/
   RUN:   Grep 'post_memory_query\(' src/probos
   FOUND: social_memory.py:38 (docstring), :52 (definition)
   HOLDS: yes
   NOT CLAIMED (corrected after review F2-02): that no production path routes a non-discuss thread with a cap.
          The Captain API route does: POST /api/wardroom/channels/{id}/threads (routers/wardroom.py:277-290)
          passes req.thread_mode, an unvalidated str (api_models.py:216), and req.max_responders. Such a
          creation stays uncapped (`:538`); T6 holds it.

A9 CLAIM: nothing in src/ builds WardRoomThreadCreatedEvent
   RUN:   Grep 'WardRoomThreadCreatedEvent' *.py
   FOUND: events.py:799 (definition); tests/test_events.py:39, :212
   HOLDS: yes. Its fields (events.py:802-808): thread_id, channel_id, author_id, title, author_callsign,
          thread_mode, mentions; no cycle_id and no max_responders (corrected after review F2-05)

A10 CLAIM: config/system.yaml (repo copy) does not turn agent_work on
   RUN:   Grep 'agent_work' config/
   FOUND: nothing
   HOLDS: yes for the repo copy; the vessel's own configuration was not read

A11 CLAIM: at a creation, the round (Layer 3) and BF-236 gates cannot filter a target
   RUN:   Grep 'round_participants|record_round_post\(' src/probos
   FOUND: ward_room_router.py:114 (init), :466/:469 and :1391/:1394 (deletes), :613 (setdefault), :649/:661 (passed
          on), :735 (the read); record_round_post defined at :201, called only at ward_room_pipeline.py:417 (after an
          agent's post)
   RUN:   Grep '\.add\(agent_id\)|\.update\(' ward_room_router.py
   FOUND: nothing
   HOLDS: yes. BF-236's record is keyed (agent, thread) and written only after a post in that thread, so a new thread
          has none. Layer 3's set has no writer in src/ at all, so it is empty for every thread (pre-existing; blind
          spot 5)
```

## 12. Check again at build time

On the build head (F1 committed), re-open post-F1 `threads.py` P-TH-1, `ward_room_router.py:534-539`, `:1066-1110` and `agent_work_runner.py:791-794`. Re-run A2 (a new router reader would need a look) and A3 (a new producer of a thread creation that carries a cap belongs in section 2's table and the PR text). Check that `CreateThreadRequest.thread_mode` (`api_models.py:216`) is still unvalidated; if a validator now restricts it, T6's justification changes (the test still holds the router rule).

## 13. Prior Art and Blind Spots

**Internal prior work:**
- AD-424 (`decisions-era-4-evolution.md:730`): "`max_responders` field per thread ... Priority: @mentioned > department-match > highest rank. Prevents reply-all storms." **Adopted** for the creation notices, which it never reached. The rank order was never built (blind spot 3).
- AD-1347 S3 (`agent_work_runner.py:766-767`): "routing held to the members named". **Made true** as an upper bound on the creation's targets, for members whose callsigns resolve.
- `tests/test_ward_room_agents.py:839-859`: the router's half. **Kept**; T1 adds the seam.

**External prior art:** skipped. This is ProbOS-specific plumbing (one key missing from an event its consumer already reads), with no outside analogue worth a search. `docs/research/reference-projects.md` was not consulted, because the review is for design ADs, not bug fixes.

**Blind spots:**
1. **The @mention grammar drops callsigns with an apostrophe or a space (separate finding, not F2's scope; D2).**
   - `_MENTION_PATTERN = r'@(\w+)'` (`ward_room/models.py:191`) reads `@O'Brien` as `O` and `@Number One` as `Number`, and neither resolves (`crew_profile.py:753`). `_announce`'s `callsign_of` also falls back to the slot id (`finalize.py:3854`), whose `-` ends the match.
   - Effect under F2: an AD-1347 notice to Operations naming O'Brien, or to Science naming Number One, gives that member no slot by name. The slot left open goes to the first subscribed peer in registry order, who may or may not be him. Without F2 he was notified at creation anyway, as an unmentioned peer (subject to the stop and his cooldown, blind spot 5), beside every other peer.
   - The same grammar affects the Captain: `@O'Brien` in a Captain thread resolves no one, so BF-016a (`:985-987`) does not apply and the thread routes as a Captain thread that names no one (`:989-1046`).
   - Reach for the AD-1347 case: none while `agent_work` is off (A10; `config.py:3605`).
   - Not recorded on GitHub (A7). **Recommend a new #2116 item:** a mention grammar that matches the registry's callsigns (apostrophes, spaces), plus `_announce` naming no slot id.
2. **`default_discuss_responder_cap` (`config_models/crew.py:317`, `config/system.yaml:908`) is read nowhere (A5).** AD-424 meant it as the default cap for discuss threads. Separate finding, not F2's scope (D3). Recommend recording it on #2116 as an item for the Captain: wire it (which caps every discuss thread at 3, the HXI's included) or remove it.
3. AD-424's "highest rank" ordering inside the cap does not exist; after the named members, the router keeps registry order. Considered, deferred.
4. A duplicate @mention (`@Forge @Forge`) is appended twice (`:1068-1071`, `:980-983`, no membership check) and so takes two slots and two notices. This is pre-existing and not changed by F2. `_announce`'s `fresh` list holds distinct members (one `claim_work_notice` each, `:774`). Record with item 1.
5. **The cap cuts the target list before the per-target filters (`:692-749`), so a filtered target leaves its slot empty and no one takes it.** Which filter reaches which target (re-read 2026-12-13):
   - A resolved @mention, or a DM recipient, is a direct target (`:693-697`). Only a stop (`:699-706`; the thread then gets a stop notice) and, in a DM, the exchange limit (`:708-726`) filter him. The cooldown, round and BF-236 gates each read `if not is_direct_target` (`:729`, `:735`, `:744`).
   - Every other target (a department's subscribed peers; a Captain thread's registry-order targets) is filtered by a stop (no stop notice), his per-agent cooldown, measured from his own last Ward Room post in any thread (`:728-732`; set by `ward_room_pipeline.py:429` through `:253-255`; the window is 30 s when the event is a Captain post, `:72`, and `agent_cooldown_seconds` otherwise, `:607-608`), the round gate (agent-path posts only, `:735`) and BF-236 (`:744-749`).
   - At a creation the round and BF-236 gates find nothing (A11). So a creation's notices are filtered by the stop for every target and by the cooldown for unnamed targets.
   - This is unchanged and is already how replies behave. Layer 3's set has no writer in `src/` (A11): pre-existing, not F2's; recommend recording it with items 1 and 2.
6. A thread-created event published to JetStream before the restart and delivered after it has no key, so it is routed uncapped, as before (T4's shape). Only events published before the upgrade are affected.
7. A cap > 0 on a Captain thread with no @mention picks the first subscribed agents in registry order (T5), which is deterministic but arbitrary. That is AD-424's design minus the rank order (item 3).
8. `update_thread` can change `max_responders` and `thread_mode` after creation (`ward_room/threads.py:707-722`; the Captain's `PATCH`, `routers/wardroom.py:318-325`). The creation's notices use the values the event carried at creation; replies read the row as it is then. In process a creation routes at once (`route_event_coalesced`, `:373-375`); over JetStream a PATCH between creation and delivery is not seen by the creation's notices. The event's `thread_mode` already behaved this way. Considered, accepted (D1); not tested.
9. A routed non-discuss thread with a cap (`action`, `memory_query`, or any string the Captain API accepts) stays uncapped at creation and on replies, by AD-424's rule (`:538`), which F2 keeps (T6). Whether the API should validate `thread_mode` is not F2's question. Considered, deferred.
10. A negative cap. `CreateThreadRequest.max_responders` is any `int` (`api_models.py:217`, no validator), `create_thread` stores it unchecked (`ward_room/threads.py:434-512`; `WardRoomThread` is a plain dataclass, `models.py:25-37`), and the router reads only `> 0` as a cap (`:538`), so a negative cap is no cap, at creation (after F2, which carries it verbatim) as on replies. F2 keeps that (T7 `-1`). Whether the API should reject a negative cap is not F2's question. Considered, deferred.

## 14. Rollout

**Commits:** F2 is the second commit on the F1 branch: P-TH-1 and the new file in one commit, then the trackers (or the trackers in the same commit, as F1 does). Put each entry at the top of its log, above F1's (PROGRESS.md directly under `# ProbOS Progress`; DECISIONS.md directly under `## Era V` at `DECISIONS.md:11`). Then run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` and `... --check`, and commit what the generator writes. Stage explicit paths only.

PROGRESS.md entry:
```
**BF-1056 (2026-12-13), #2116 F2 -- a thread's `max_responders` now holds for the notices its creation sends.**
- **Cause.** The thread-created event carried no `max_responders`, and the router selects a new thread's cap from the event (cap selection reads the thread row only for posts), so a capped discuss thread's creation notices were not capped; the cap held only from its first reply on. AD-1347's work notices therefore also notified the department's subscribed peers (those not stopped and off cooldown) beside the members they named.
- **Change.** D1-D3 of `prompts/bf-1056-thread-creation-responder-cap.md`: one key in the event; no router change.
- **The Captain sees.** No change in the HXI, which sends no cap. A Captain API `discuss` thread with a cap, and an AD-1347 notice while `agent_work` is on, now notify at most that many agents when created. A thread in another routed mode stays uncapped, at creation as on replies (AD-424 caps only `discuss`).
- **Recorded, not done.** The @mention grammar drops callsigns with an apostrophe or a space (blind spot 1); `default_discuss_responder_cap` is read nowhere (blind spot 2); the router's round-participation set has no writer (blind spot 5).
- Tests `tests/test_bf1056_thread_creation_responder_cap.py` (8; 11 collected). Contract `prompts/bf-1056-thread-creation-responder-cap.md`.
```

DECISIONS.md entry:
```
### BF-1056 -- a thread creation that carries a cap is capped at its creation (2026-12-13, #2116 F2)

- **The rule.** D1 of `prompts/bf-1056-thread-creation-responder-cap.md`; the router's order and the @mention grammar are unchanged (D2); a thread created with 0 stays uncapped and `default_discuss_responder_cap` stays unread (D3).
- **Why.** AD-424's cap was meant to prevent reply-all storms, but it never reached the creation's notices, so AD-1347's notice also notified peers it did not name. The router already selects a creation's cap from the event, so the producer was the gap.
- **Rejected.** Having the router select a creation's cap from the thread row (no extra read on a creation that notifies, since the context block already reads the row, but a router edit for a value its creation path already reads from the event; its only gains are keyless pre-upgrade envelopes and a cap changed before a delayed delivery); wiring `default_discuss_responder_cap` (caps every discuss thread); fixing the @mention grammar here (a separate item).
```

**The PR (shared with BF-1055):** the orchestrator titles it for both, for example `#2116 F1+F2: the mention TaskEvent no agent acts on is removed; a thread's cap holds at creation`. The body has `Refs #2116`, each contract's "What the PR proves", the focused result, the mutation campaign record (both tables) and the gate receipt.

**What the PR proves (F2):** with the real Ward Room, router and queues, a Ship's Computer thread shaped like AD-1347's notice and capped at its two named members notifies exactly those two, and the subscribed peer is not notified (T1). The same thread uncapped also wakes the peer's real cognition (T2). An `inform` thread with a cap still notifies nobody (T3). A thread-created envelope without the key stays uncapped even when the stored thread has a cap (T4: legacy-envelope compatibility; it does not model the BF-082 reroute's DM envelope). A Captain `discuss` thread with a cap is capped at creation (T5). A Captain thread in `action` or `memory_query` mode with a cap notifies every target, as AD-424's discuss-only rule says (T6). A Captain discuss thread naming no one whose cap cuts nothing notifies every target, and its event carries the stored cap verbatim, as an `int` (T7: 0 stays no cap on the unnamed shape too; a negative cap is no cap; a cap of 7 above the three targets cuts nothing and is not clamped). A Captain thread naming two members with cap 1 notifies only the first named (T8: named members are not exempt from the cap). The fixture's unread `default_discuss_responder_cap` is 1, so a wired default would fail T2, T4 and T7 (D3). The over-notification itself is measured by the campaign's M4 row (acceptance 3b). **What it does not prove:** anything on the running vessel; how many turns the vessel saves (that depends on its `agent_work` setting and channel subscriptions, neither read); the BF-082 reroute; a cap changed between creation and a delayed delivery; the cap's order against the per-target filters (a stop; the cooldown of an unnamed target); the cells section 7 names as not covered (G1-G9).

**The Captain sees, after the next restart:**
- In the HXI: nothing changes. The HXI's thread form sends no `max_responders` (A4), so every HXI thread stays uncapped.
- Captain API threads: a `discuss` thread with a cap notifies at most that many agents at creation, not exactly that many: the cap cuts the target list before the per-target filters (blind spot 5), so a target inside the cap that is stopped, or that is not named and is on cooldown, leaves its slot empty. A thread in any other routed mode with a cap stays uncapped, at creation as on replies (T6).
- AD-1347 notices: while `agent_work` is off (the default, `config.py:3605`; the repo's `config/system.yaml` does not set it, A10), no notice is posted, so nothing changes. When it is on and every named callsign resolves (blind spot 1), a notice no longer reaches the members subscribed to that department's channel who are neither named nor stopped and are off cooldown, the requester included when subscribed: each of them gets no initial notice from it. The named members still get at most one initial notice each (section 2).

**Live check (optional; not verified here):**
1. Send `POST /api/wardroom/channels/<engineering channel id>/threads` with `{"author_id": "captain", "title": "BF-1056 check", "body": "Engineering, one of you: coolant loop status?", "max_responders": 1}` (mode `discuss` by default). Note the `id` in the response (the handler returns `vars(thread)`).
2. A few minutes later, on a copy of the vessel's `cognitive_journal.db`, run: `SELECT COUNT(DISTINCT agent_id) FROM cycle_causes WHERE trigger_thread_id = '<id>' AND trigger_post_id = '' AND intent = 'ward_room_notification';`. The creation's notices carry `trigger_post_id = ""` (the router sets `data.get("post_id") or ""`, `:690`, and the creation event has no `post_id`, A1); each reply's notices carry that reply's id, so they are excluded.
3. **Oracle (an upper bound):** the count is at most 1, the cap. 0 passes: the thread names no one, so the one target inside the cap is the first subscribed member in registry order, and he may be stopped or have posted in the Ward Room within the last 30 s (the cooldown window for a Captain post, `:72`, `:728-732`; the round and BF-236 gates cannot act at a creation, A11), or his notice may start no recorded cycle (step 4). The cap does not refill the slot (blind spot 5). 2 or more fails: more agents than the cap recorded a cycle traced to the creation, so more than the cap were notified; record it on #2116 with the thread id. Before F2 the same query could count every subscribed Engineering member who was not stopped and was off cooldown.
4. **What it cannot show:** a notice that left no recorded cycle, for whatever reason (a row is written only when the lifecycle returns or raises, `cognitive_agent.py:7731-7752`), so a pass is necessary for the cap, not proof of it; whether anyone replies, or how many reply later (each reply routes with the same cap, as before, and replies are not the routing measurement); anything when the vessel does not record cycle causes.

**What this contract must not claim about the vessel:** that `agent_work` is on or off there; any count of turns saved; that any HXI thread changes; anything about the live data directory (`%LOCALAPPDATA%\ProbOS\data`), which was not read.

## Revision (2026-12-13, review round 1: NOT READY, F2-01..F2-06)

Reviewer: gpt-6.1-sol on frozen `d4d46820` over F1's `cad79d9a`. The production seam held (Q1-Q4); the findings were test gaps and false claims. Re-read here on main `bdc031d8` (router, `threads.py`, `events.py` unchanged from the draft base at the quoted lines; section 10, "Revision" block). Nothing was executed in this revision: the new test and mutant outcomes below are by reading and need the campaign.

| Finding | What it was | What changed (each place once) |
|---|---|---|
| F2-01 (P2) | Fixture default cap 3 = 3 recipients, so a wired default (D3) passed all 5 tests | Fixture: `SystemConfig(ward_room=WardRoomConfig(default_discuss_responder_cap=1))` with a comment stating the premise; section 5 bullet; Builder note; mutant **M7** (killed by T2, T4). T1 (cap 2), T3 (inform), T5 (cap 1) do not read the default; T2 and T4 expect 3 and the production router reads no default, so all keep their expectations |
| F2-02 (P2) | SV1's "no production path" was false: the Captain API passes an unvalidated `thread_mode` | New **T6** (parametrised `action`, `memory_query`; Captain, cap 1, 3 notices); SV1 retired into **M9** (killed by T6); A8 corrected with a NOT CLAIMED line; section 2 table row and social-memory bullet; section 8 bullet; blind spot 9; section 14 PROGRESS "The Captain sees", "The Captain sees" list and "What the PR proves" |
| F2-03 (P3) | T4 claimed the BF-082 reroute's shape; that event is a DM envelope with other keys | T4 row and docstring now claim legacy-envelope compatibility only (blind spot 6) and say what BF-082's envelope is; section 2's BF-082 bullet lists its real keys and says no F2 test models it; "What the PR proves" lists the reroute as not proved. The BF-082 coverage claim is dropped |
| F2-04 (P3) | "One more read" was false: the context block already reads the row (`:570-572`) | Design verdict line, section 1, section 2's rejected design, T4 docstring, PROGRESS "Cause", DECISIONS "Why" and "Rejected" now say cap selection reads the row only for posts; the remaining reasons are a router edit for a value `:535` already reads from the event, an extra read only for a creation returning at the DM-convergence gate (`:541-563`, by reading, not measured), and gains limited to blind spots 6 and 8 |
| F2-05 (P3) | The dataclass inventory omitted `mentions` | Section 2, section 8 (`:799-808`), section 10 and A9 list `thread_id, channel_id, author_id, title, author_callsign, thread_mode, mentions`; it lacks `cycle_id` and `max_responders`. "Nothing builds the dataclass" (A9) stands |
| F2-06 (P3) | The live check promised a reply; a capped target on cooldown gives 0 notices | Live check rewritten: `cycle_causes` rows with the thread id and an empty `trigger_post_id`, oracle "at most the cap" (0 passes), and what it cannot show; "The Captain sees" now says "at most, not exactly" |

**D1 after the correction:** holds (see the Design verdict line in the header). D1's text now also says the event carries the cap as it is at creation; blind spot 8 (a PATCH before a delayed delivery) is new, considered and accepted.

**Plausible wrong implementations and their killers** (all in section 7 now, so the campaign executes them): the key 0 (M1); absent or misnamed (M2); `or 1` (M3); the number of mentions (M8, T2/T5/T6); sent for discuss only (M12, T3/T6); the router default wired (M7, T2/T4); the cap applied to every routed mode (M9, T6; `thread_mode != "inform"` is the same mutant for routed modes, since `inform` returns at `:493-494`); 0 read as a cap (M11, T2/T4); the cap selected from the row for creations (M10, T4); the order reversed (M6, T1/T5); the event read ignored (M4, T1/T5); a different missing-key default (M5, T4). Named as uncovered, not as killed: the cap moved after the per-target filters, and a cap changed before a delayed delivery (section 7).

**Sweep** (Grep over the prompt for `no production|nothing|only|never|every|no caller|no test|one more|lacks|all|always`): corrected "notifies the named members only" (section 2, now "at most", blind spot 5), "the whole channel is notified" (blind spot 1, now routes as an unnamed Captain thread), "This happens once, at the upgrade" (blind spot 6), "The router caps nothing else" (section 2, now "no other mode, at creation or on replies"), "Reordering ... they already come first" (now "resolved @mentions"). Checked and kept: A1, A2 (`max_responders` in the router only at 535-539), A3 ("every other `create_thread` call omits it": keyword grep plus `create_thread\([^)]*\*\*` finds only the protocol definition, `protocols.py:212`, no call), A4, A5, A6, A9, "Nothing else changes in `src/`", D3's counterfactual, the HXI "every HXI thread stays uncapped" (A4), the T2 Builder note on BF-239, `_after_thread_commit` has no `max_responders` local (`threads.py:532-533`).

**Numbers the chain reads:** tests 5 -> 6 functions, 7 collected (T6 parametrised); mutants M1-M6 -> M1-M12, survivors SV1+SV2 -> SV2 only (acceptance 5). Unchanged: the focused command, D1-D3, section numbers, the edit labels (P-TH-1, P-T1), the SEARCH/REPLACE block, the new file's full-text heading. The new file gains one import (`WardRoomConfig`), the fixture's `config` local and T6.

## Revision (2026-12-13, review round 2: NOT READY, F2-R2-01..F2-R2-04)

Reviewer: gpt-6.1-sol on frozen `f576628b` (delta of round 1). V1-V7 and V9 held. Re-read here on main `bdc031d8`: the router's per-target loop (`:684-793`), its pre-loop gates (`:450-683`), both target builders (`:964-1112`), `agent_work_runner.py:765-798`, `api_models.py:211-217` (section 10, "review round 2" block; A11). Nothing was executed in this revision: T7, T8, M13 and M14 outcomes are by reading and need the campaign.

| Finding | What it was | What changed (each place once) |
|---|---|---|
| F2-R2-01 (P2) | Both cap-0 cases name two members and every unnamed case carries cap 1, so a fallback reading 0 as 1 for an unnamed thread passed all seven cases (executed by the reviewer: stored 0, emitted 1, 1 notice) | New **T7** (Captain, no name, cap 0: emitted 0, `mentions == []`, 3 notices); mutant **M13** (that fallback at P-TH-1's anchor; killed by T7 only). The class: section 7's **input matrix** (author x names x cap x mode x channel). It found one more uncovered cell with a plausible wrong implementation, a cap below the names: "named members bypass the cap" is a natural reading of the router's "bypass cooldown/caps" comment (`:693`), and `max(cap, names) if cap else 0` passed every case. New **T8** (Captain naming Forge and LaForge, cap 1: Forge only) and **M14** (killed by T8 only). Existing killers widened where T7/T8 also kill (M1, M2 incl. T4's `del`, M3, M4, M6, M7, M8, M11). Nine cells named as not covered (G1-G9), each with its reason; the section 7 "Not covered" list now points to them |
| F2-R2-02 (P3) | Commit messages of d0/d1 said the router loads the row "only for posts" | The orchestrator's (not this file). This file's wording is already "cap selection reads the row only for posts" (header, sections 1-2, T4 docstring, PROGRESS, DECISIONS); unchanged |
| F2-R2-03 (P3) | Section 2 said a named member is filtered by cooldown or rounds, and that the notice costs exactly one turn per named member, "which `_announce` documents" | Section 2 table cell and cost paragraph; section 1 "Who this reaches"; blind spot 1 (unmentioned peer "subject to the stop and his cooldown"); blind spot 5 rewritten (which filter reaches which target; at a creation only the stop, and the cooldown for unnamed targets); G8; PROGRESS "Cause"; DECISIONS "Why"; "What the PR proves"; "The Captain sees" (both bullets); the live-check oracle. Now: a resolved name is filtered only by a stop (and a DM's exchange limit); the notice costs at most one initial notice and at most one turn per named member; `_announce` documents only "routing held to the members named" (`:766-767`) |
| F2-R2-04 (P3) | Acceptance 3 promised "3 notices, Tucker's queue 1" from the F1-only run; T1 fails there with `KeyError` at its premise | Acceptance 3 split: (a) the F1-only run, every case failing with `KeyError: 'max_responders'` (T4 at its `del`), which proves the tests read the key and measures nothing else; (b) the over-notification from the campaign's M4 row, which routes as the F1-only tree does (`data.get` gives 0), T1 failing at `assert len(crew.sent) == 2` with 3. No other place carried the "Tucker's queue 1" claim |

**New facts found while re-reading** (they changed the prose, not the design):
- At a creation the round (Layer 3) and BF-236 gates cannot filter anything: BF-236 records (agent, thread) only after a post (`ward_room_pipeline.py:417`), and Layer 3's set has no writer in `src/` at all (A11). The effective per-target filters at a creation are the stop (every target) and the cooldown (unnamed targets). Layer 3's missing writer is pre-existing; blind spot 5 recommends recording it with items 1 and 2.
- The cooldown is per agent across threads, set when the agent posts (`ward_room_pipeline.py:429`), with a 30 s window for a Captain post (`:72`) and `agent_cooldown_seconds` for any other author (`:607-608`); the live check's oracle now says so.
- A Captain post resets the thread's rounds and BF-236 records (`:463-472`); a Captain thread never meets the round gate (it needs `is_agent_post`, `:735`).

**Sweep** (Grep over the amended prompt for `round|cooldown|stop|turn|BF-236|every|only|never|no test|no caller|exactly|at most|nobody|woke|wake`, then each hit read). Corrected: line 30 "the creation notices go to every target" (now "the target list is not cut"); section 1 "passes the cooldown and round gates ... a notice and a cognitive turn"; section 2 cell and cost paragraph; blind spots 1 and 5; PROGRESS "notified every target at creation" and "woke"; DECISIONS "woke"; "The Captain sees" ("before the cooldown and round filters", "saves one cognitive turn"); the live-check oracle ("on cooldown, at a round limit", "passed the gates"); "What the PR proves" ("against cooldown and round filters"); section 13 "Made true" (now an upper bound); section 5's default-cap bullet and the fixture comment (T7 added beside T2 and T4). Checked and kept: T1 "exactly two notices" (the test asserts `len == 2`); T6 "all three targets" (the fixture's three); section 2 "exactly as its replies do" (the mode rule `:538` reads the row's mode on replies); section 8's list of unchanged router behaviour; D3 "every discuss thread"; blind spot 4's duplicate @mention (the loop has no de-duplication, `:692`); the T2 Builder note on BF-239; T2's test name (`wakes`: in the fixture the notice does start his lifecycle, asserted). Older Revision blocks are left as written (audit trail); this block supersedes their filter wording.

**Numbers the chain reads** (after the value addendum below): tests 6 -> 8 functions, 7 -> 11 collected (header, section 5, acceptance 2, PROGRESS); the focused command is unchanged (same file), so its case count rises by 4 (the orchestrator's 375 control becomes 379 if nothing else moved); `b13b` row: Functions 8, Collect 11. Mutants M1-M12 -> M1-M17 (acceptance 5); SV2 still the only survivor. The new file gains T7 (parametrised over three caps) and T8 at its end and one fixture comment edit; no new import, fixture or helper.

**Addendum (2026-12-13, about 12:42Z, the orchestrator's value follow-up, same session).** The matrix had no value dimension: every cap used was 0, 1 or 2 against three recipients, so a clamp such as `min(cap, 2)` passed all nine cases, and the sign was untested though the API accepts any `int`.
- **Change.** T7 is renamed `test_a_captain_thread_whose_cap_cuts_nothing_notifies_every_target` (it was not yet built) and parametrised over caps `0`, `-1` and `7`, each with the premise that the event carries exactly the stored cap and `mentions == []`, plus `type(created["max_responders"]) is int`, and all three notified. One function instead of a new T9 and a parametrised T5: the three caps share T7's shape (Captain, unnamed, nothing cut) and its assertions, and T5 stays as built. Section 5 row, the test, Builder notes, M3's row, the matrix (C9, C10 and a value paragraph), blind spot 10, "What the PR proves", section 10 (value block) and the totals are updated.
- **Negative cap: a cell with a case, not a gap.** `create_thread` stores the value unchecked (`ward_room/threads.py:434-512`; plain dataclass, `models.py:25-37`; no CHECK in the schema, `:117`), so -1 is emitted as -1 and the router's `> 0` (`:538`) treats it as no cap. Mutants **M16** (`abs(...)`, the sign dropped) and **M17** (router truthiness, `[:-1]` drops Tucker), both killed by T7 `-1` only. The clamp is **M15** (`min(..., 2)`), killed by T7 `7` only. T7's new cases also kill M1 and M8 (premise 0), and `-1` kills M14 (premise 0).
- **Type-changing variants considered** (by reading Python's semantics and the router; the router's `:535-539` run with no handler before 564, so a `TypeError` there reaches the test):
  - a string (`str(...)`): `"2" == 2` is false, so every case that reads the premise fails (T1-T3, T5-T8); in production `"2" > 0` would raise `TypeError` at `:538`. Killed.
  - a float (`float(...)`): `2.0 == 2` is true, so the tuple premises pass; T7's `type(...) is int` premise fails in all three cases, and `target_agent_ids[:2.0]` raises `TypeError` (slice indices must be integers) in T1, T5 and T8. Killed.
  - `None` (`... or None`): `None == 0` is false, so T2 and T7 `0` fail at the premise; in production `None > 0` raises `TypeError`. Killed.
  - a bool (`bool(...)`): `True == 1`, so T5, T6 and T8 premises pass and `[:True]` slices as `[:1]`; T1, T3 and T7 `-1`/`7` fail at the premise (True is not 2, -1 or 7), and T7's type premise fails in all three. Killed.
  - `int(...)`: the identity on an `int`; not a mutant.
  - `max(..., 0)`: equivalent at the router (a negative cap and 0 are both no cap), but T7 `-1` fails at the premise (0, not -1). D1 says the event carries the stored value verbatim, so the premise is the contract, not an over-specification.
- **Still not covered:** a transform that is the identity on {-1, 0, 1, 2, 7} and differs elsewhere (for example a clamp at 7 or above); judged not plausible (section 7, value paragraph).
- **Orchestrator corrections to this addendum's first version, no other change:** the matrix table had been split by the value paragraph, so rows C9 and C10 now follow C8 and the paragraph follows the table (no word changed); the time above read 12:50Z and the follow-up ran at 12:42Z (the request carried an estimate). Unchanged: D1-D3, `Design: holds`, section numbers, P-TH-1 and its SEARCH/REPLACE block, P-T1 and the new file's full-text heading.

## Revision (2026-12-13, review round 3: brake decision applied, prompt only)

- **Finding.** The round-2 wording bounded what a notice does after delivery, which this contract neither tests on the vessel nor needs: the rule is about notices.
- **Change.** Removed, not corrected: section 2's cost paragraph is now an upper bound on notices, with one disclaimer; section 1 "Who this reaches" lost "which may start a cognitive turn"; section 5's T2 row says "(in this test setup)"; "The Captain sees" AD-1347 bullet speaks of notices only (and is conditioned on every named callsign resolving, blind spot 1); the live-check oracle's step 3 points to step 4, which now names a notice that left no recorded cycle, for whatever reason. This block supersedes the turn wording of the F2-R2-03 row above; older blocks stay as written. `src/`, the test file (P-TH-1, P-T1) and the section 14 tracker entries are unchanged; 8 functions, 11 collected, M1-M17 and the focused command stand.
- **Sweep** (`turn|cycle|lifecycle|cognition|wake|woke|saves|spare|admit|queue|BF-239`, `return` ignored; then `exactly|at most|only|never|every|nothing|no one|nobody|spares|saved`). Remaining hits outside the older Revision blocks, by kind: (a) a named test in its setup: T1/T2 rows (`:98-99`), T2's and M3's test name (`:288`, `:397`), T2's docstring (`:289`), the T2 Builder note (`:381`), "What the PR proves" T1/T2 (`:727`); (b) disclaimers: section 2's last sentence (`:59`), "What the PR proves" does-not-prove (`:727`), live-check step 4 (`:738`), "must not claim" (`:740`), A-list "(nothing about turns)" (`:570`); (c) not a notice's effect: the fixture and code-block test bus, queues and recording lifecycle (`:88`, `:92`, `:153-274`), cycle-cause measurement in the live check and verification records (`:521`, `:551`, `:612`, `:651`, `:737`). One hit is in the frozen test file: P-T1's T2 comment "the cognitive turn the cap in T1 saves" (`:299`), left byte-identical by instruction. The second family's hits are all notice or routing counts.
