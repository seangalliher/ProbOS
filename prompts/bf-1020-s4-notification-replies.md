# BF-1020 S4 (#1931 slice 4 of 4): the Ward Room notification's thread context counts the replies it leaves out, and reads replies made to a post

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-08
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-08 -- the log line says what the context holds, not that anyone was notified; a test stores a real reply between `get_thread`'s count and its list; the mention claim is narrowed to the Training Officer's path (the round-1 review's R1 to R3)
**Revised by:** the orchestrator, 2026-12-08 -- the focused set is S2's 50 files plus this slice's 19; section 4's firewall row and section 9 name S2's D9; the `threads.py` line cites in D4 are at the build tree (`a4438b5f`)
**Revised by:** the orchestrator, 2026-12-08 -- the live check no longer says a crew reply shows that the notification went out: the proactive loop stores a crew reply to a thread without it (the round-2 review's finding)
**Revised by:** the orchestrator, 2026-12-09 -- the focused set is S2's 51 files plus this slice's 19 (70 files): S2's block H1 adds `tests/test_ad1324_srp_layout.py`, which pins the architecture baseline's hash (nothing else in this contract changes)
**Status:** ready to build, after BF-1020 S2 on the same tree (one broad gate for both). **Base:** main `29328ad3` with S2's section 6 applied. **Dependencies:** BF-1020 S1 (merged, `c87236d0`: `ward_room/cut_notice.py`); BF-1020 S2 (`prompts/bf-1020-s2-whole-post-lookup.md`: its tracker entries are the anchors' neighbours). **Estimated tests:** 10 new functions, 17 cases, in `tests/test_bf1020_s4_notification_replies.py`; no existing test changes.
**Allocates:** no AD or BF number (BF-1020 is #1931).

## 1. Problem

The context a crew member is notified with for a Ward Room post (`ward_room_router.py:536-556`) has two silent gaps:

- It shows the thread's last 5 replies (`:548-549`) and says nothing of the replies before them.
- It reads only the top level of `get_thread`'s post tree. `get_thread` puts a reply made to a post under that post's `children` (`ward_room/threads.py:763-775`), and the HXI's reply button sends a `parent_id` (`ui/src/components/wardroom/WardRoomPostItem.tsx:19-27`, `routers/wardroom.py:358`). Such a reply never reaches the context, even when it is the Captain's post that set off the notification.

The context reaches the thread-analysis ANALYZE (`analyze.py:80`, `:158`), COMPOSE (`compose.py:412-414`), EVALUATE (`evaluate.py:196`, `:281`, `:335`) and the one-shot reply path (`cognitive_agent.py:11427-11428`).

## 2. Solution

- **`ward_room_router.py`.**
  - New module-level `_replies_in_order(posts)` walks `get_thread`'s whole tree and returns every reply, oldest first, sorted by `created_at`.
  - The context shows the last `_CONTEXT_REPLIES` (5) of those replies, each line formatted as before.
  - When replies come before them, one line from `earlier_replies_notice` goes before the replies shown.
  - The total is the store's `total_post_count` when it is an int at or above the replies listed (it counts past the 100 posts `get_thread` lists; a reply stored between the count and the list makes it lower), else the replies listed.
  - The router logs `BF-1020 S4: notification context for thread <id8> prepared with the last <shown> of <total> replies` when it adds the line, while the context is built and before BF-201's cap and the recipient checks.
- **`ward_room/cut_notice.py`.**
  - `earlier_replies_notice(shown, total)` returns `[replies: the last 5 of 17 are shown; 12 earlier replies are not shown here.]` (`1 earlier reply is` for one).
  - It returns "" when no reply comes before the ones shown.
  - Counts are written with `{:,}`, as S1 writes them. The line names no id and no reader.

Heavier designs not taken:
- A reader line naming the thread id in thread analysis: see D2.
- An index of the earlier replies' ids: it invites endorsing replies the agent has not read.
- More replies shown: the context is still silent past the new limit.

## 3. Decisions

- **D1 Count only.** The line states the replies shown, the total and the number before them. It holds no id, no `thread` and no reader name, so slice 1's D7 conditions do not arise.
- **D2 No reader named.**
  - The context reaches the one-shot path, EVALUATE and REFLECT, which offer no lookup.
  - `ward_room_lookup` of a thread lists only its last 12 replies (`lookup.py` `MAX_POSTS_SHOWN = 12`), so for a thread of more than 17 replies it cannot show every reply the line counts.
  - The thread id is not in the context. A reader line would have to add it, and a reply quoting `thread <hex>` is flagged by the content firewall (`content_firewall.py:25-27`, `:258-269`; S1 F2).
  - The chain's QUERY step already gives ANALYZE and COMPOSE the thread as `get_thread` returns it, up to its 100 latest posts (`query.py:41-57`, `analyze.py:84-92`, `compose.py:456`), when all four QUERY operations succeed (`query.py:569`).
- **D3 Every reply, in the order written.**
  - `_replies_in_order` walks top-level posts and then their `children`, depth first. A stable sort by `_reply_time` (`created_at` when it is an int or float, else 0.0) puts the replies in order; replies with the same time keep the walk's order.
  - A `posts` or `children` value that is not a list or tuple adds no replies.
  - The walk follows `proactive.repeats_own_reply` (`proactive.py:288-291`) and `_distinct_post_authors` (`:719-729`).
- **D4 Total.**
  - `total_post_count` (`threads.py:753-757`, all posts of the thread) when `type(stored) is int` and it is at or above the replies listed, else the replies listed. `get_thread` counts and then lists on separate awaits of one connection (`threads.py:753-765`), so a reply stored between the two is listed but not counted. The replies listed are then the better count (I5: the store counts 6, lists 7, and the line says 5 of 7).
  - `earlier_replies_notice` gives "" when `total <= shown`, when `shown < 1`, or when either count is not an int (a bool is not one). Through `get_thread` (`post_limit=100`), a thread with replies always lists at least one.
- **D5 Placement.** The line follows the opening post and comes before the replies shown, where the gap is. It starts with `[` and holds none of the markers `_extract_thread_metadata` reads (`- `, `Reply from`, `posted:`, an em dash), so the one-shot path's thread cue is unchanged (U4).
- **D6 Mention and peer previews.**
  - A `mention` intent is set aside by `CognitiveAgent.handle_intent` before any model call (`cognitive_agent.py:8306-8309`, `:8360-8383`), so its `body_preview` (`threads.py:536`, `messages.py:280`) reaches no prompt.
  - The peer-similarity `body_preview` (`threads.py:55`, `:75`) is read by no code.
  - Neither gets a notice. I4 holds the first point for the Training Officer: a mention of `@Tucker` reaches the real TrainingAgent and starts no cognition. A crew class or skill that later handles `mention` is not caught by I4.
- **D7 Live evidence.** The router logs `BF-1020 S4: notification context for thread <id8> prepared with the last <shown> of <total> replies` once per routed post event whose context carries the line (not once per agent). It is written before BF-201's cap (`ward_room_router.py:673-679`) and the recipient checks, so it says what the context holds, not that anyone received it.
- **D8 Registry and architecture.**
  - No class, method, database access or task is added; the two helpers are module-level.
  - `WardRoomRouter` is already baselined for size by lines, with no magnitude (`docs/development/architecture-baseline.yaml:1035-1038`).
  - Declarations 29, store modules 75, undeclared 46 and baselined 46 all stay +0. srp-size 93, layer-import 0, db-connect 30 and unowned-task 13 all stay +0.
  - The router imports `ward_room.cut_notice` at use, as S2's renderer does. Neither `ward_room_router` nor `ward_room` is in `LAYER_MAP` (`tests/test_layer_boundaries.py:16-27`).

## 4. Consumers

| Consumer | Effect |
|---|---|
| Thread-analysis and DM-comprehension ANALYZE (`analyze.py:80`, `:158`, `:481`) | Print the context as given: they get the line and the nested replies |
| COMPOSE `## Content` (`compose.py:412-414`) and BF-922 `composer_world_text` (`:577-595`) | The same; the line holds no id, so grounding is unchanged |
| EVALUATE `original` (`evaluate.py:196`, `:281`, `:335`, `:450`) | The same |
| One-shot `_build_user_message` (`cognitive_agent.py:11427-11428`) | "Conversation so far:" prints the context |
| `_extract_thread_metadata` (`:8691-8719`), `_detect_self_in_content` (`:8721-8735`) | Unchanged results (U4; the line holds no callsign) |
| Content firewall for a reply | Reads its own context: the last 5 bodies (`messages.py:195-207`) and, from S2's D9, the ids the author's own found lookups returned. Not this context, so the `[id8]` marks shown here are not grounded there, at base or after this slice |
| `notice_intent` (`drill_due_checker.py:329-356`), held equal by `test_ad628i_drill_due_checker.py:536-551` | A thread with no replies gives `Thread: {title}\n{body}`, byte-identical |
| Router tests that route events (8 files, section 8) | Posts are empty, absent or mocks: the context is byte-identical (a mock `posts` gives no replies and a mock total is not an int) |
| `test_ad629_reply_gate.py:18-50` | Copies the old loop and calls nothing changed; passes unchanged |
| Source scans `test_bf156_dm_delivery.py:56-70`, `test_bf157_mention_response.py:13-47` | Their strings (`"was_mentioned"`, `mentioned_agent_ids`, `is_direct_target`, the `channel_type` tests) are in lines this slice does not change |

## 5. Tests

10 functions, 17 cases, in `tests/test_bf1020_s4_notification_replies.py`:

| Test | Cases | What it runs |
|---|---|---|
| `test_the_line_counts_the_replies_before_the_last_shown` | 3 | (5,17), (5,6) singular, (5,1,234,567) with `{:,}` |
| `test_no_line_when_no_reply_comes_before_or_a_count_is_not_an_int` | 6 | (5,5), (5,3), (0,4), (5,"17"), (5,None), (True,9) |
| `test_the_line_cites_no_id_and_names_no_thread` | 1 | BF-922's `cited_ids` and `shown_hex_runs` are empty; no `thread`, no `ward_room_lookup` |
| `test_the_line_leaves_the_thread_cue_of_the_one_shot_path_unchanged` | 1 | `_extract_thread_metadata` with and without the line |
| `test_replies_are_read_from_the_whole_tree_oldest_first` | 1 | Dict and object trees, untimed posts, non-list values |
| `test_a_long_thread_is_notified_with_its_last_replies_after_a_line_that_counts_the_rest` | 1 | Real store and router: 7 crew replies plus a nested Captain reply. The context lines are exact; then the log line; then the real ANALYZE and COMPOSE builders print it |
| `test_a_thread_of_five_replies_or_fewer_is_notified_whole_with_no_line` | 1 | 4 crew replies plus a nested Captain reply: no line, and the nested reply is last |
| `test_a_thread_longer_than_the_store_lists_counts_every_reply` | 1 | 103 crew replies plus the Captain's: `get_thread` lists 100, and the line says 5 of 104 |
| `test_a_mention_preview_is_carried_to_no_prompt` | 1 | Real store, real Dispatcher, real TrainingAgent: the `mention` intent carries `body[:200]` and `handle_intent` returns None with no cognition |
| `test_a_reply_stored_between_the_count_and_the_list_is_counted_from_the_list` | 1 | Real store and router. ThreadManager's connection stores one real reply between `get_thread`'s COUNT and its posts SELECT: the store counts 6 and lists 7, and the line says 5 of 7 |

Each router test runs `WardRoomService` on `tmp_path` and the real `WardRoomRouter.route_event` for the Captain's recorded post event. messages.py's `time.time()` steps one second per call (`_Ticks`), so replies have distinct times. No LLM runs and no test sleeps.

## 6. Implementation

### Section 1: `src/probos/ward_room_router.py`

**R1**

SEARCH:
```
logger = logging.getLogger(__name__)


class WardRoomRouter:
    """Routes Ward Room events to crew agents via intents."""
```
REPLACE:
```
logger = logging.getLogger(__name__)

#: BF-1020 S4 (#1931): the notification thread context shows this many of a thread's latest replies.
_CONTEXT_REPLIES = 5


def _reply_time(post: Any) -> float:
    """BF-1020 S4: a reply's ``created_at`` when it is an int or a float (a bool is neither), else 0.0."""
    value = post.get("created_at") if isinstance(post, dict) else getattr(post, "created_at", None)
    return float(value) if type(value) in (int, float) else 0.0


def _replies_in_order(posts: object) -> list[Any]:
    """BF-1020 S4 (#1931): every reply in ``get_thread``'s post tree, oldest first.

    ``get_thread`` lists a reply made to a post under that post's ``children``, not at the top level, so the top
    level alone leaves such replies out (the HXI's reply button sends a ``parent_id``). The walk takes each
    top-level post and then its children, depth first; a stable sort by ``_reply_time`` then puts the replies in
    the order they were written, and replies with the same time keep the walk's order. A ``posts`` value that is
    not a list or tuple holds no replies, and a ``children`` value that is not one adds none.
    """
    if not isinstance(posts, (list, tuple)):
        return []
    walked: list[Any] = []
    stack = list(reversed(posts))
    while stack:
        post = stack.pop()
        walked.append(post)
        children = post.get("children") if isinstance(post, dict) else getattr(post, "children", None)
        if isinstance(children, (list, tuple)):
            stack.extend(reversed(children))
    return sorted(walked, key=_reply_time)


class WardRoomRouter:
    """Routes Ward Room events to crew agents via intents."""
```

**R2**

SEARCH:
```
                thread_context = f"Thread: {title}\n{body}"
                # Include recent posts (last 5) for context
                recent_posts = posts[-5:] if len(posts) > 5 else posts
                for p in recent_posts:
```
REPLACE:
```
                thread_context = f"Thread: {title}\n{body}"
                # BF-1020 S4 (#1931): every reply, a reply made to a post included, oldest first. The last
                # _CONTEXT_REPLIES are shown, after one line that counts the replies before them.
                from probos.ward_room.cut_notice import earlier_replies_notice  # at use, as cognitive_agent.py imports it

                replies = _replies_in_order(posts)
                recent_posts = replies[-_CONTEXT_REPLIES:]
                stored = thread_detail.get("total_post_count")
                total = stored if type(stored) is int and stored >= len(replies) else len(replies)
                notice = earlier_replies_notice(len(recent_posts), total)
                if notice:
                    thread_context += "\n" + notice
                    # Logged while the context is built, before BF-201's cap and the recipient checks: it says what
                    # the context holds, not that anyone received it.
                    logger.info(
                        "BF-1020 S4: notification context for thread %s prepared with the last %d of %d replies",
                        thread_id[:8], len(recent_posts), total,
                    )
                for p in recent_posts:
```

### Section 2: `src/probos/ward_room/cut_notice.py`

**K1**

SEARCH:
```
The proactive context (``proactive.py``) shows each Ward Room channel item up to :data:`ACTIVITY_SHOWN_CHARS`
characters, and each of the agent's own recent posts up to :data:`SELF_POST_PREVIEW_CHARS` characters as a preview.
An item shown shorter than its whole text carries one notice: the characters shown and the whole length.
```
REPLACE:
```
The proactive context (``proactive.py``) shows each Ward Room channel item up to :data:`ACTIVITY_SHOWN_CHARS`
characters, and each of the agent's own recent posts up to :data:`SELF_POST_PREVIEW_CHARS` characters as a preview.
An item shown shorter than its whole text carries one notice: the characters shown and the whole length.

BF-1020 S4: the notification thread context (``ward_room_router.py``) shows a thread's last replies after one line
that counts the replies before them (:func:`earlier_replies_notice`). That line also names no id and no reader: the
context reaches the one-shot reply path, which offers no lookup, and ``ward_room_lookup`` lists only a thread's
last replies.
```

**K2**

SEARCH:
```
def _mark(item: Mapping[str, Any]) -> str:
    """``"[<id8>] "`` for the item's ``post_id``, or its ``id`` when it has no ``post_id`` key; else "".

```
REPLACE:
```
#: BF-1020 S4: the line before the replies the notification thread context shows, when earlier replies are left out.
_EARLIER_REPLIES = "[replies: the last {shown} of {total} are shown; {earlier} earlier {noun} not shown here.]"


def _mark(item: Mapping[str, Any]) -> str:
    """``"[<id8>] "`` for the item's ``post_id``, or its ``id`` when it has no ``post_id`` key; else "".

```

**K3**

SEARCH:
```
    ``total`` is the post's length. "" when the preview is the whole post or ``total`` is not an int of 0 or more.
    """
    counts = _counts(shown, total)
    return _PREVIEW_CUT.format(counts=counts) if counts else ""
```
REPLACE:
```
    ``total`` is the post's length. "" when the preview is the whole post or ``total`` is not an int of 0 or more.
    """
    counts = _counts(shown, total)
    return _PREVIEW_CUT.format(counts=counts) if counts else ""


def earlier_replies_notice(shown: int, total: int) -> str:
    """BF-1020 S4 (#1931): the line before the last ``shown`` of a thread's ``total`` replies in the notification context.

    "" when no reply comes before them: ``total`` at or below ``shown``, ``shown`` below 1, or either count not an
    int (a bool is not one). The counts are written with ``{:,}``, as the S1 notice writes them, so the line holds no
    run of more than three digits; it names no id and no reader.
    """
    if type(shown) is not int or type(total) is not int or shown < 1 or total <= shown:
        return ""
    earlier = total - shown
    noun = "reply is" if earlier == 1 else "replies are"
    return _EARLIER_REPLIES.format(shown=f"{shown:,}", total=f"{total:,}", earlier=f"{earlier:,}", noun=noun)
```

### Section 3: new tests

CREATE: `tests/test_bf1020_s4_notification_replies.py`

```python
"""BF-1020 S4 (#1931): the Ward Room notification's thread context counts the replies it leaves out.

The router tests run a real WardRoomService on tmp_path and the real WardRoomRouter, built as
tests/test_ad628i_drill_due_checker.py builds them: the intent bus records each intent it is given, and the two crew
members are stand-ins the router only addresses. messages.py's clock steps one second per call, so replies have
distinct times. The mention test runs the real Ward Room, the real Dispatcher and a real TrainingAgent. No LLM runs
and no test waits on the clock.
"""

from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

import probos.ward_room.messages as messages_module
from probos.activation.dispatcher import Dispatcher
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.output_grounding import cited_ids, shown_hex_runs
from probos.cognitive.sub_tasks.analyze import _build_thread_analysis_prompt
from probos.cognitive.sub_tasks.compose import composer_world_text
from probos.cognitive.training_officer import TrainingAgent
from probos.config import SystemConfig
from probos.config_models.crew import WardRoomConfig
from probos.crew_profile import CallsignRegistry
from probos.types import DispatchAdmission
from probos.ward_room.cut_notice import earlier_replies_notice
from probos.ward_room.service import WardRoomService
from probos.ward_room_router import WardRoomRouter, _replies_in_order

TITLE = "Coolant readings"
OPENING = "Post each loop's reading below."
_STARTED: list[Any] = []


@pytest.fixture(autouse=True)
async def _stop_started_services() -> AsyncIterator[None]:
    """A failed assertion skips the rest of a test, and an open connection keeps the interpreter from exiting."""
    yield
    while _STARTED:
        await _STARTED.pop().stop()


class _Ticks:
    """The ``time`` module as messages.py sees it, except that ``time()`` steps one second per call."""

    def __init__(self) -> None:
        self._now = 1_765_000_000.0

    def time(self) -> float:
        self._now += 1.0
        return self._now

    def __getattr__(self, name: str) -> Any:
        return getattr(time, name)


class _Queue:
    """The one cognitive-queue call the Dispatcher makes for an agent: it keeps each intent."""

    def __init__(self) -> None:
        self.intents: list[Any] = []

    def enqueue(self, intent: Any, priority: Any) -> bool:
        self.intents.append(intent)
        return True


def _registry(agents: list[Any]) -> Any:
    registry = MagicMock()
    registry.all.return_value = agents
    registry.get_by_pool.side_effect = lambda pool: [a for a in agents if a.agent_type == pool]
    registry.get.side_effect = lambda agent_id: next((a for a in agents if a.id == agent_id), None)
    return registry


async def _crew(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, max_thread_posts: int = 50) -> SimpleNamespace:
    """The real Ward Room and router; Tucker and O'Brien are subscribed to Tucker's department channel.

    The router sends a Captain's post in that channel to both. ``max_thread_posts`` is BF-201's cap on the posts a
    thread may hold before the router stops sending (50 by default).
    """
    monkeypatch.setattr(messages_module, "time", _Ticks())
    events: list[tuple[str, dict[str, Any]]] = []
    ward_room = WardRoomService(
        db_path=str(tmp_path / "ward_room.db"),
        emit_event=lambda event_type, data: events.append((getattr(event_type, "value", event_type), dict(data))),
    )
    await ward_room.start()
    _STARTED.append(ward_room)
    tucker = SimpleNamespace(
        id="tucker-0000000000000", agent_type="training_officer", is_alive=True, handle_intent=AsyncMock(),
    )
    obrien = SimpleNamespace(
        id="obrien-0000000000000", agent_type="operations_officer", is_alive=True, handle_intent=AsyncMock(),
    )
    registry = _registry([tucker, obrien])
    callsigns = CallsignRegistry()
    callsigns.load_from_profiles()
    callsigns.bind_registry(registry)
    sent: list[Any] = []

    async def dispatch_async(intent: Any, **kwargs: Any) -> DispatchAdmission:
        sent.append(intent)
        return DispatchAdmission(True, route="queue")

    bus = MagicMock()
    bus.dispatch_async = dispatch_async
    trust = MagicMock()
    trust.get_score.return_value = 0.95
    router = WardRoomRouter(
        ward_room=ward_room, registry=registry, intent_bus=bus, trust_network=trust, ontology=None,
        callsign_registry=callsigns, episodic_memory=None, event_emitter=MagicMock(), event_log=AsyncMock(),
        config=SystemConfig(ward_room=WardRoomConfig(max_thread_posts=max_thread_posts)), notify_fn=None,
    )
    channel = await ward_room.get_channel_by_department(callsigns.resolve("Tucker")["department"])
    assert channel is not None  # made by WardRoomService.start
    for agent in (tucker, obrien):
        await ward_room.subscribe(agent.id, channel.id)
    await router.populate_membership_cache()
    return SimpleNamespace(
        ward_room=ward_room, router=router, sent=sent, events=events, tucker=tucker, obrien=obrien, channel=channel,
    )


async def _replies(crew: SimpleNamespace, thread_id: str, count: int) -> list[Any]:
    """``count`` top-level replies, by O'Brien and Tucker in turn, each naming its own loop."""
    posts = []
    for n in range(1, count + 1):
        author, callsign = (crew.obrien, "O'Brien") if n % 2 else (crew.tucker, "Tucker")
        posts.append(await crew.ward_room.create_post(
            thread_id, author.id, f"Loop {n} reads {40 + n} C.", author_callsign=callsign,
        ))
    return posts


async def _notice_to_tucker(crew: SimpleNamespace) -> Any:
    """Route the last post event through the real router, as the runtime's event path does; return Tucker's intent."""
    data = [d for event_type, d in crew.events if event_type == "ward_room_post_created"][-1]
    await crew.router.route_event("ward_room_post_created", data)
    return {intent.target_agent_id: intent for intent in crew.sent}[crew.tucker.id]


def _line(post: Any) -> str:
    return f"[{post.id[:8]}] {post.author_callsign}: {post.body}"


@pytest.mark.parametrize(("shown", "total", "line"), [
    (5, 17, "[replies: the last 5 of 17 are shown; 12 earlier replies are not shown here.]"),
    (5, 6, "[replies: the last 5 of 6 are shown; 1 earlier reply is not shown here.]"),
    (5, 1_234_567, "[replies: the last 5 of 1,234,567 are shown; 1,234,562 earlier replies are not shown here.]"),
])
def test_the_line_counts_the_replies_before_the_last_shown(shown: int, total: int, line: str) -> None:
    assert earlier_replies_notice(shown, total) == line


@pytest.mark.parametrize(("shown", "total"), [(5, 5), (5, 3), (0, 4), (5, "17"), (5, None), (True, 9)])
def test_no_line_when_no_reply_comes_before_or_a_count_is_not_an_int(shown: Any, total: Any) -> None:
    assert earlier_replies_notice(shown, total) == ""


def test_the_line_cites_no_id_and_names_no_thread() -> None:
    line = earlier_replies_notice(5, 999_999_999)
    assert (cited_ids(line), shown_hex_runs(line)) == ((), ())
    assert "thread" not in line and "ward_room_lookup" not in line


def test_the_line_leaves_the_thread_cue_of_the_one_shot_path_unchanged() -> None:
    plain = "Thread: Coolant readings\nReply from Forge: loop 4 is high\n[aa000001] Forge: loop 4 is high"
    with_line = plain.replace("\nReply", "\n" + earlier_replies_notice(5, 17) + "\nReply")
    assert CognitiveAgent._extract_thread_metadata(with_line) == CognitiveAgent._extract_thread_metadata(plain) != ""


def test_replies_are_read_from_the_whole_tree_oldest_first() -> None:
    tree = [
        {"id": "a", "created_at": 1.0, "children": [{"id": "c", "created_at": 3.0, "children": []}]},
        {"id": "b", "created_at": 2.0, "children": []},
    ]
    assert [post["id"] for post in _replies_in_order(tree)] == ["a", "b", "c"]
    untimed = [{"id": "x", "children": [{"id": "y"}]}, {"id": "z"}]
    assert [post["id"] for post in _replies_in_order(untimed)] == ["x", "y", "z"]
    objects = [SimpleNamespace(id="o", created_at=5.0, children=[SimpleNamespace(id="p", created_at=4.0)])]
    assert [post.id for post in _replies_in_order(objects)] == ["p", "o"]
    assert _replies_in_order(MagicMock()) == [] and _replies_in_order(None) == []


async def test_a_long_thread_is_notified_with_its_last_replies_after_a_line_that_counts_the_rest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.ward_room_router")
    crew = await _crew(tmp_path, monkeypatch)
    thread = await crew.ward_room.create_thread(crew.channel.id, "captain", TITLE, OPENING, author_callsign="Captain")
    replies = await _replies(crew, thread.id, 7)
    captain = await crew.ward_room.create_post(
        thread.id, "captain", "Loop 2 again, please.", parent_id=replies[1].id, author_callsign="Captain",
    )

    intent = await _notice_to_tucker(crew)

    notice = "[replies: the last 5 of 8 are shown; 3 earlier replies are not shown here.]"
    assert intent.context.split("\n") == [
        f"Thread: {TITLE}", OPENING, notice, *(_line(post) for post in [*replies[3:], captain]),
    ]
    assert f"BF-1020 S4: notification context for thread {thread.id[:8]} prepared with the last 5 of 8 replies" in caplog.text
    context = {"context": intent.context, "params": intent.params}
    _, analysis = _build_thread_analysis_prompt(context, [], "Tucker", "Operations")
    assert f"## Thread Content\n\n{intent.context}\n\n" in analysis
    assert f"## Content\n\n{intent.context}" in composer_world_text(context, [])


async def test_a_thread_of_five_replies_or_fewer_is_notified_whole_with_no_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    crew = await _crew(tmp_path, monkeypatch)
    thread = await crew.ward_room.create_thread(crew.channel.id, "captain", TITLE, OPENING, author_callsign="Captain")
    replies = await _replies(crew, thread.id, 4)
    captain = await crew.ward_room.create_post(
        thread.id, "captain", "Loop 1 again, please.", parent_id=replies[0].id, author_callsign="Captain",
    )

    intent = await _notice_to_tucker(crew)

    assert intent.context.split("\n") == [f"Thread: {TITLE}", OPENING, *(_line(post) for post in [*replies, captain])]


async def test_a_thread_longer_than_the_store_lists_counts_every_reply(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """get_thread lists a thread's latest 100 posts; the line counts every reply from total_post_count."""
    crew = await _crew(tmp_path, monkeypatch, max_thread_posts=500)
    thread = await crew.ward_room.create_thread(crew.channel.id, "captain", TITLE, OPENING, author_callsign="Captain")
    replies = await _replies(crew, thread.id, 103)
    captain = await crew.ward_room.create_post(
        thread.id, "captain", "Which loop is still above 140 C?", author_callsign="Captain",
    )

    intent = await _notice_to_tucker(crew)

    lines = intent.context.split("\n")
    assert lines[2] == "[replies: the last 5 of 104 are shown; 99 earlier replies are not shown here.]"
    assert lines[3:] == [_line(post) for post in [*replies[-4:], captain]]


async def test_a_mention_preview_is_carried_to_no_prompt(tmp_path: Path) -> None:
    officer = TrainingAgent(pool="training_officer", llm_client=MagicMock(), runtime=None)
    lifecycle = AsyncMock()
    officer._run_cognitive_lifecycle = lifecycle  # records whether cognition would start
    tucker = SimpleNamespace(
        id=officer.id, agent_type="training_officer", is_alive=True, handle_intent=officer.handle_intent,
    )
    registry = _registry([tucker])
    callsigns = CallsignRegistry()
    callsigns.load_from_profiles()
    callsigns.bind_registry(registry)
    queue = _Queue()
    dispatcher = Dispatcher(
        registry=registry, ontology=None, get_queue=lambda agent_id: queue if agent_id == officer.id else None,
    )
    ward_room = WardRoomService(db_path=str(tmp_path / "ward_room.db"))
    await ward_room.start()
    _STARTED.append(ward_room)
    ward_room.attach_dispatcher(dispatcher, callsigns)
    channel = await ward_room.get_channel_by_department(callsigns.resolve("Tucker")["department"])
    body = "@Tucker read the whole report. " + "Loop data follows. " * 40

    await ward_room.create_thread(channel.id, "captain", "Long report", body, author_callsign="Captain")

    [intent] = queue.intents
    assert (intent.intent, intent.params["body_preview"]) == ("mention", body[:200])  # premise: the cut text rides in params
    assert await officer.handle_intent(intent) is None
    lifecycle.assert_not_awaited()


class _AfterReply:
    """The posts SELECT's cursor, opened only after one real reply is stored."""

    def __init__(self, store_reply: Any, open_cursor: Any) -> None:
        self._store_reply = store_reply
        self._open_cursor = open_cursor
        self._cursor: Any = None

    async def __aenter__(self) -> Any:
        await self._store_reply()
        self._cursor = self._open_cursor()
        return await self._cursor.__aenter__()

    async def __aexit__(self, *exc: Any) -> Any:
        return await self._cursor.__aexit__(*exc)


class _ReplyBeforeTheList:
    """ThreadManager's connection, except that one real reply is stored before its first posts SELECT runs.

    get_thread counts a thread's posts and then lists them on separate awaits of one connection; the reply goes in
    between, as one committed by another task would. It is stored through WardRoomService.create_post, whose
    MessageStore holds the real connection, and the stand-in is disarmed before it, so it fires once.
    """

    def __init__(self, real: Any, store_reply: Any) -> None:
        self._real = real
        self._store_reply = store_reply
        self.armed = True

    def __getattr__(self, name: str) -> Any:
        return getattr(self._real, name)

    def execute(self, sql: str, *args: Any) -> Any:
        if self.armed and sql.startswith("SELECT id, thread_id, parent_id"):
            self.armed = False
            return _AfterReply(self._store_reply, lambda: self._real.execute(sql, *args))
        return self._real.execute(sql, *args)


async def test_a_reply_stored_between_the_count_and_the_list_is_counted_from_the_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    crew = await _crew(tmp_path, monkeypatch)
    thread = await crew.ward_room.create_thread(crew.channel.id, "captain", TITLE, OPENING, author_callsign="Captain")
    replies = await _replies(crew, thread.id, 5)
    captain = await crew.ward_room.create_post(thread.id, "captain", "Loop 3 again, please.", author_callsign="Captain")
    data = [d for event_type, d in crew.events if event_type == "ward_room_post_created"][-1]
    late: list[Any] = []

    async def store_reply() -> None:
        late.append(await crew.ward_room.create_post(
            thread.id, crew.obrien.id, "Loop 3 reads 44 C.", author_callsign="O'Brien",
        ))

    threads = crew.ward_room._threads
    monkeypatch.setattr(threads, "_db", _ReplyBeforeTheList(threads._db, store_reply))
    details: list[dict[str, Any]] = []
    get_thread = crew.ward_room.get_thread

    async def recording_get_thread(*args: Any, **kwargs: Any) -> Any:
        details.append(await get_thread(*args, **kwargs))
        return details[-1]

    monkeypatch.setattr(crew.ward_room, "get_thread", recording_get_thread)

    await crew.router.route_event("ward_room_post_created", data)

    stored, listed = details[0]["total_post_count"], len(_replies_in_order(details[0]["posts"]))
    assert (stored, listed, len(late)) == (6, 7, 1), "premise: one get_thread counted 6 posts and listed 7"
    intent = {i.target_agent_id: i for i in crew.sent}[crew.tucker.id]
    notice = "[replies: the last 5 of 7 are shown; 2 earlier replies are not shown here.]"
    assert intent.context.split("\n") == [
        f"Thread: {TITLE}", OPENING, notice, *(_line(post) for post in [*replies[2:], captain, *late]),
    ]
```

### Section 4: trackers

**P-T1** (`PROGRESS.md`; the new entry goes directly under the title, above S2's)

SEARCH:
```
# ProbOS Progress
```
REPLACE:
```
# ProbOS Progress

**BF-1020 S4 (2026-12-08), #1931 slice 4 of 4 -- the Ward Room notification's thread context counts the replies it leaves out, and shows replies made to a post.**
- **The change.** `ward_room_router.py`: the context a crew member is notified with reads every reply in `get_thread`'s post tree, oldest first, a reply made to a post (the HXI's reply button makes one) included; at base such a reply never reached the context, even when it was the Captain's post that set off the notification. It shows the last 5 replies as before and, when replies come before them, one line ahead of them: `[replies: the last 5 of 17 are shown; 12 earlier replies are not shown here.]`. The total is the store's `total_post_count`, so a thread longer than the 100 posts `get_thread` lists is counted whole. The line comes from `cut_notice.earlier_replies_notice` and names no id and no reader; the router logs `BF-1020 S4: notification context for thread <id8> prepared with the last 5 of <n> replies` when it builds such a context (before BF-201's cap and the recipient checks).
- **Not in this change.** The mention payload's `body_preview` and the peer-similarity `body_preview` reach no prompt (a `mention` intent is set aside by `handle_intent` before any model call; a test holds this for the Training Officer), so they get no notice. BF-201's thread cap still counts top-level posts only, reported for its own BF. Slice 3 (episodes and recall). Guard `tests/test_bf1020_s4_notification_replies.py`. Contract `prompts/bf-1020-s4-notification-replies.md`.
```

**P-T2** (`DECISIONS.md`; the new entry goes directly under the Era V heading, above S2's)

SEARCH:
```
Civilization (Phases 31-36)
```
REPLACE:
```
Civilization (Phases 31-36)

### BF-1020 S4 -- the Ward Room notification's thread context counts the replies it leaves out and reads replies made to a post (2026-12-08, #1931)

- *Scope.* `ward_room_router.py` (`route_event`'s thread context; `_replies_in_order`, `_reply_time`, `_CONTEXT_REPLIES`), `ward_room/cut_notice.py` (`earlier_replies_notice`); new `tests/test_bf1020_s4_notification_replies.py`. Contract `prompts/bf-1020-s4-notification-replies.md`.
- *Count, not reader.* The line states how many replies come before the last 5 and names no id and no reader. The context reaches the one-shot reply path, EVALUATE and REFLECT, which offer no lookup; `ward_room_lookup` of a thread lists only its last 12 replies, so for a thread of more than 17 replies it cannot show all the replies the line counts; and the chain's QUERY step already gives ANALYZE and COMPOSE the thread as `get_thread` returns it (up to its 100 latest posts). Rejected: a reader line in thread analysis naming the thread id (a reply quoting `thread <id>` is flagged by the content firewall, and the line would promise more than the lookup shows); an index of the earlier replies' ids (it invites endorsing replies the agent has not read).
- *Every reply.* The router read only `get_thread`'s top level, so a reply made to a post never reached the context. It now walks the whole tree and sorts by `created_at`, as `proactive.repeats_own_reply` and `_distinct_post_authors` walk it.
- *Total.* `total_post_count` when it is an int at or above the replies listed, else the replies listed.
- *Mention preview.* No notice: a `mention` intent is set aside by `CognitiveAgent.handle_intent` before any model call (no crew class handled it and no skill declared it when this was built), so `body_preview` reaches no prompt. A test holds this for the Training Officer's mention path only; a change that adds `mention` to another crew class's handled intents, or to a skill, is not caught by it.
```

The ledger pair is regenerated afterwards by `scripts/gen_ad_ledger.py` (not a block).

## 7. Mutation table

| # | Mutation | Killed by |
|---|---|---|
| M1 | `_replies_in_order` returns the top-level posts only | U5; I1; I2 |
| M2 | `sorted(...)` removed (walk order) | U5; I1 (the nested Captain reply falls behind reply 2) |
| M3 | `_reply_time` returns 0.0 always | U5; I1 |
| M4 | `_reply_time` reads only dicts (no `getattr`) | U5 (object tree) |
| M5 | `children` read only from dicts | U5 (object tree) |
| M6 | `_CONTEXT_REPLIES = 6` | I1; I3 |
| M7 | the line is not added (`if notice:` body removed) | I1; I3 |
| M8 | the line is added after the replies | I1; I3 |
| M9 | `total = len(replies)` (stored count ignored) | I3 |
| M10 | `len(replies)` passed as `shown` | I1 |
| M11 | log call removed | I1 (caplog) |
| M12 | `total <= shown` changed to `total < shown` | U2 (5,5); I2 |
| M13 | `shown < 1` removed | U2 (0,4) |
| M14 | the int checks removed | U2 ("17" and None raise; True gives a line) |
| M15 | the singular branch removed | U1 (5,6) |
| M16 | `{:,}` dropped | U1 (1,234,567) |
| M17 | `_EARLIER_REPLIES` names "this thread" | U3 |
| M18 | the `posts` list check removed | U5 (`None`) |
| M19 | `"mention"` added to `TrainingAgent._handled_intents` | I4 |
| M20 | `stored >= len(replies)` dropped (`total = stored if type(stored) is int else len(replies)`) | I5 |

U1 to U5 are the unit tests and I1 to I5 the integration tests, each in section 5's order.

Not killed, and recorded:
- `(list, tuple)` narrowed to `list`. The store gives lists.

## 8. Focused command and gate

How the set was built:
- S2's 51 files, because this slice is built on S2's tree.
- The new file.
- Every test file that calls `route_event` or `route_event_coalesced` (8).
- Every test file that names `ward_room_router.py` by path and is not already in the set (5 of 7; `test_bf922_output_grounding.py` and `test_ad1346_admission_service.py` are in S2's set).
- The 4 test files that scan the router through `tests/fixtures/ad1343_seam_registry.py`.
- `test_ad626_skill_activation.py`, the one caller of `_extract_thread_metadata`.

70 files. Limit: the other test files that import the router only to build it for bridge alerts, stops or DMs, and never route a post with replies, are left to the broad gate.

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1020_s4_notification_replies.py tests/test_bf1020_s2_whole_post_lookup.py tests/test_ad1347_s4_ward_room_lookup.py tests/test_ad1347_s4_chain_lookup.py tests/test_bf1020_s1_cut_notices.py tests/test_bf922_output_grounding.py tests/test_ad1270_boot_camp_trust.py tests/test_ad1346_admission_store_writes.py tests/test_trigger_learning.py tests/test_issue1419_failed_start_rollback.py tests/test_bf934_s1_decision_routing.py tests/test_bf934_s3_intended_actions_ledger.py tests/test_bf907_trust_identity.py tests/test_bf901_s2_journal_token_provenance.py tests/test_bf688_chain_priority_inheritance.py tests/test_bf213_proactive_action_vocabulary.py tests/test_bf186_compose_standing_orders.py tests/test_bf189_chain_memory_context.py tests/test_ad696_agentic_oracle_retrieval.py tests/test_ad653_dynamic_register.py tests/test_ad646b_chain_parity.py tests/test_ad649_communication_context.py tests/test_ad650_analytical_depth.py tests/test_ad644_phase3_situation_awareness.py tests/test_ad645_composition_briefs.py tests/test_ad646_cognitive_baseline.py tests/test_ad643a_intent_routing.py tests/test_ad644_phase1_duty_context.py tests/test_ad644_phase2_innate_faculties.py tests/test_ad635f_clinical_proactive_context.py tests/test_ad632b_query_handler.py tests/test_ad632c_analyze_handler.py tests/test_ad462f_memory_refs.py tests/test_ad1258_self_knowledge.py tests/test_ad1260_wellness_domain.py tests/test_layer_boundaries.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1346_admission_service.py tests/test_ad1346_admission_store_census.py tests/test_ad1358_s2_a2_repairs.py tests/test_ad1358_s2_lookup_claim.py tests/test_ad529_contagion_firewall.py tests/test_ad615_wardroom_db_hardening.py tests/test_ad630_leadership_feedback.py tests/test_architect_agent.py tests/test_bf1021_content_firewall_ids.py tests/test_bf921_counselor_event_delivery.py tests/test_bf934_s2_secondary_gates.py tests/test_bf953_read_floor_spellings.py tests/test_social_verification.py tests/test_ward_room_identity_keys.py tests/test_ad1324_srp_layout.py tests/test_ad616_router_hot_path.py tests/test_ad628i_drill_due_checker.py tests/test_ad623_dm_convergence.py tests/test_ad637c_wardroom_nats.py tests/test_bf190_bf191_route_evaluate.py tests/test_bf236_dispatch_dedup_gate.py tests/test_bf602_ward_room_shutdown_quiesce.py tests/test_ward_room_agents.py tests/test_ad1036_exogenous_mention.py tests/test_ad1195_eventlog_pair_freeze.py tests/test_ad625_comm_discipline.py tests/test_bf156_dm_delivery.py tests/test_bf157_mention_response.py tests/test_ad1343_seam_registry.py tests/test_ad1343_stop_seam_inventory.py tests/test_ad1346_admission_ticket_issue.py tests/test_ad1337_render_seam.py tests/test_ad626_skill_activation.py -q -n 0
```

Then:
1. Regenerate the ledger pair with `scripts/gen_ad_ledger.py`.
2. Once S2 and S4 are each reviewed and committed, run the single broad gate for both: `scripts/run_test_gate.py --label bf1020-s2-s4 --receipt logs/gates/bf1020-s2-s4.receipt.json`.

## 9. What This Does NOT Change

- Targets, cooldowns, rounds, BF-201's cap (it still counts `thread_detail["posts"]`, the top level), intent params, TTL and dispatch. Only `context` changes.
- The reply line format `[id8] callsign: body` (AD-629), the `Thread: {title}\n{body}` head, and `notice_intent`.
- `get_thread`, the store, the content firewall and its context (S2 D9 adds the lookup's ids; this slice adds nothing), and BF-922's gate.
- The S1 notice texts, S2's `READER_LINE`, `ward_room_lookup` and the ANALYZE prompts.
- Mention and peer-similarity payloads, episodes and recall (slice 3), and the AD-454 evidence collector's thread excerpt (a classifier prompt labelled "most recent posts").

## 10. Acceptance Criteria

- Every block in section 6 applies, and each SEARCH occurs exactly once on `29328ad3` with S2's section 6 applied.
- The focused command passes.
- The architecture and registry counts match D8.
- Diff Reviewer properties:
  - P1: for a thread whose replies (all levels) number 5 or fewer, the context is the head and one line per reply, as base formats them. A thread with no replies gives exactly `Thread: {title}\n{body}`. The only new text is the one count line, and only when the total exceeds the replies shown.
  - P2: `_replies_in_order` returns every post of the tree once, oldest first by `created_at`, and returns `[]` for a `posts` value that is not a list or tuple; a `children` value that is not one adds nothing. It never raises on those values.
  - P3: the total is `total_post_count` only when `type(...) is int` and it is at or above the replies listed. The line's three numbers are the shown count, the total, and their difference.
  - P4: the line holds no run of six or more hex characters, no `thread` and no reader name. The S1 texts and S2's `READER_LINE` are byte-identical.
  - P5: no class, method, database access or task is added. No test calls an LLM, reads live data or sleeps, the clock shim replaces `messages.time`, and the connection stand-in replaces `ThreadManager._db`, only inside a test, through `monkeypatch`.
  - P6: no existing test file changes.
- PR body:

```
BF-1020 S4 (#1931 slice 4 of 4): the notification thread context counts the replies it leaves out

- ward_room_router.py: the context a crew member is notified with reads every reply in get_thread's tree, oldest first, so a reply made to a post (the HXI reply button) reaches it; at base it never did.
- It shows the last 5 replies as before, after one line when replies come before them: [replies: the last 5 of 17 are shown; 12 earlier replies are not shown here.] The total is the store's total_post_count. The line names no id and no reader; the router logs each context it builds with the line.
- ward_room/cut_notice.py: earlier_replies_notice.
- The mention body_preview reaches no prompt today (handle_intent sets a mention intent aside); a test holds this for the Training Officer.
- Tests: tests/test_bf1020_s4_notification_replies.py (10 functions, 17 cases; real WardRoomService, router, Dispatcher and TrainingAgent; no LLM).

Refs #1931
```

- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 11. Verified Against Codebase (2026-12-08, `29328ad3`)

```
Read ward_room_router.py:33-39     logger; class WardRoomRouter (R1 anchor)
Read ward_room_router.py:394-430   route_event; :426 is_captain; :429 thread_id
Read ward_room_router.py:443-451   get_thread for post events; :536-556 context (R2 anchor :547-550)
Read ward_room_router.py:629-635   BF-201 cap len(thread_detail["posts"]); :701-716 IntentMessage(context=thread_context)
Read ward_room_router.py:917-976   find_targets: department channel, subscribed crew
Read threads.py:715-775            get_thread: post_limit 100, total_post_count, DESC LIMIT, children nesting, roots only
Read threads.py:753-765 (main a4438b5f)   get_thread counts (:753-757), then lists (:760-765), on separate awaits of one connection (R2, I5)
Read threads.py:517-540            mention TaskEvent payload body_preview body[:200]; messages.py:247-254, :280 the same
Read ward_room_pipeline.py:386-392 crew replies take parent_id only from params post_id; cognitive_agent.py:7695; router params hold none
Read ui/src/components/wardroom/WardRoomPostItem.tsx:19-27   HXI reply sends parent_id; routers/wardroom.py:358 passes it
Read proactive.py:288-291, :719-729   tree walks over children
Read cognitive_agent.py:6106-6140  notification chain: QUERY thread_metadata, ANALYZE thread_analysis, COMPOSE, EVALUATE, REFLECT
Read analyze.py:55-60, :80, :84-92, :158, :190-194   builder signature; Thread Content; Prior Data; lookup offered
Read query.py:41-57, :533-569      thread_metadata is the get_thread dict; success only when no operation errs
Read compose.py:404-414, :456, :577-595   ## Content; Prior Data; composer_world_text
Read cognitive_agent.py:8276-8383  handle_intent; is_direct list :8306-8309; set-aside :8360-8383
Read cognitive_agent.py:8691-8735  _extract_thread_metadata (static) markers; _detect_self_in_content
Read cognitive_agent.py:11219-11228, :11418, :11427-11428   one-shot notification text
Read activation/dispatcher.py:54-66, :70-143, :234-267   Dispatcher ctor; enqueue; params = payload; agent_id target via registry.get
Read drill_due_checker.py:329-356; tests/test_ad628i_drill_due_checker.py:143-233, :477-551
Read content_firewall.py:25-27, :244-269; messages.py:195-207 (firewall context = last 5 bodies)
Read cut_notice.py:1-105 (K1 :3-5, K2 :37-41, K3 :61-64)
Read crew_profile.py:743-770 CallsignRegistry.resolve via get_by_pool
Grep "max_thread_posts" src/probos/config_models -> crew.py:316; config.py:3981 ward_room: WardRoomConfig
Grep "ward_room_router" docs/development/architecture-baseline.yaml -> :1036 srp-size, triggers: lines
Read tests/test_layer_boundaries.py:16-27 (no ward_room, no ward_room_router)
Read tests/test_bf157_mention_response.py:9-47; tests/test_bf156_dm_delivery.py:51-70 (scanned strings untouched)
Live log (read-only) probos.log..probos.log.3: 148 "AD-1347: Ward Room lookup by"; 281 intended_actions with ward_room_lookup
```

## 12. Absence Verified (2026-12-08)

```
AV1 CLAIM: the mention body_preview reaches no prompt
    RUN:   Grep "body_preview" (repo, logs excluded)
    FOUND: src threads.py:30,55,75,536, messages.py:280 (producers); prompts/ plans only; ui/ and docs/ none
    RUN:   Grep '"mention"' src/probos -> attention_faculty.py:77, chat_facilitator.py:298, cognitive_agent.py:3193, threads.py:530, messages.py:274, working_memory.py:143
    RUN:   Grep 'name="mention"' src/probos -> none; Grep "\bmention\b" config -> no file under config/skills
    HOLDS: yes at 29328ad3, by this enumeration: the intent is set aside at cognitive_agent.py:8360-8383. I4 holds it for TrainingAgent only.
AV2 CLAIM: nothing parses the router's context lines beyond _extract_thread_metadata and _detect_self_in_content
    RUN:   Grep 'observation.get("context"' src/probos -> cognitive_agent.py:9509, :11224, :11767; scout.py:547
    RUN:   Grep 'get("context"' src/probos/cognitive/sub_tasks -> analyze.py:80,263,481; evaluate.py:196,281,335,450; compose.py:412 (all print or quote it whole)
    HOLDS: yes
AV3 CLAIM: no new name exists at base
    RUN:   Grep "_CONTEXT_REPLIES|_replies_in_order|_reply_time|earlier_replies_notice|_EARLIER_REPLIES|test_bf1020_s4|\[replies: " (repo, logs excluded)
    FOUND: tests/test_ad1156_plan_mode_reply_tags.py:295 (_reply_time_read, another name)
    HOLDS: yes
AV4 CLAIM: test census by path and by text
    RUN:   Grep tests "ward_room_router\.py|cut_notice\.py"
    FOUND: 8 files: fixtures/ad1343_seam_registry.py (seam keys in _route_to_agents, untouched; its 4 users are in the focused set), test_ad1036 and test_bf922 (docstrings), test_ad1195 (post_bridge_alert scan), test_ad1346_admission_service (admission importers), test_ad625 (comment), test_bf156 and test_bf157 (source scans whose strings are untouched); all kept
    RUN:   Grep tests "ward_room\.cut_notice" -> test_bf1020_s1_cut_notices.py (kept; no __all__, __doc__ or source scan)
    RUN:   Grep tests "route_event\(|route_event_coalesced\(" -> 8 files; their posts are [] (test_ward_room_agents, test_ad623), absent or mocks (test_bf236, test_ad637c, test_bf190, test_bf602, test_ad616), or a thread with no replies (test_ad628i); all kept
    RUN:   Grep tests "intent\.context|\.context\b" in router-importing files -> test_ad628i:502, :549 only (no replies: unchanged)
    RUN:   Grep tests "_extract_thread_metadata" -> test_ad626_skill_activation.py (kept)
    RUN:   Grep tests "last 5|\[-5:\]|recent_posts|_id_prefix" -> test_ad629_reply_gate.py:40-47 copies the old loop and calls nothing changed (kept out; passes unchanged); other hits name other code
    HOLDS: yes; no existing test pins the text this slice changes
AV5 CLAIM: no src code sets a post's deleted flag (the router prints stored bodies of such posts)
    RUN:   Grep "deleted_by\s*=|SET.*deleted|deleted=True" src/probos -> messages.py:523 (read), router responses only
    HOLDS: yes (out of scope; recorded)
```

## 13. Check again at build time (and the live check, the Captain's)

At build time:
- Apply S2's section 6 first. The oracle re-checks every SEARCH on that tree.
- P-T1 and P-T2 anchor on the lines S2's tracker blocks also anchor on (`# ProbOS Progress`; `Civilization (Phases 31-36)`). S2's REPLACE keeps each of them once. These blocks keep them as well and put the S4 entry directly under each, above S2's. No other block touches a line S2 changed.
- The queue items ahead change `ward_room/threads.py`, `ward_room/messages.py`, the Bridge alert state file, the shutdown path and the gate scripts.
  - This slice changes none of them.
  - `route_event`'s BF-602 shutdown check (`ward_room_router.py:404-408`) and the router's Bridge alert methods are outside R1 and R2.
  - I4 relies on the mention dispatch after `create_thread`'s commit (`threads.py:517-540`). If the store guard moves that step, re-read it.
- Re-run `git log 29328ad3..HEAD -- src/probos/ward_room_router.py src/probos/ward_room/cut_notice.py src/probos/ward_room/threads.py src/probos/ward_room/messages.py PROGRESS.md DECISIONS.md`. Re-anchor any block whose lines are listed.

Live check (Captain, after deploy and restart):
1. Pick a Discuss thread in a department channel with at least 6 replies. Reply through the HXI's reply button under an earlier post, so the reply is nested.
2. `%LOCALAPPDATA%\ProbOS\data\logs\probos.log` should show `BF-1020 S4: notification context for thread <id8> prepared with the last 5 of <n> replies`, with `n` counting the nested reply. The line shows the context was built. It does not show that a crew member was notified, because BF-201's cap and the recipient checks come after it.
3. Crew replies that answer the nested reply are expected. They are not proof on their own: the chain's QUERY data held nested replies at base too.

## 14. Prior Art and Blind Spots

Internal:
- BF-1020 S1 (`cut_notice.py`, D7): the bracketed count form and "not shown here". Adopted.
- BF-1020 S2's `READER_LINE`: a reader is named only where the read can deliver. This slice names none (D2).
- BF-1015 S2: the cut-notice convention behind S1.
- `proactive.repeats_own_reply` and `_distinct_post_authors`: the tree walk. Adopted.
- AD-629: the `[id8]` reply marks, kept as they are.

External: not searched. This is a bug-fix slice of ProbOS routing plumbing, not a new capability; the review in Prompt Drafting Standards applies to capability and design ADs. Reference projects (judged 2026-12-08): none examined, for the same reason. No row updates.

Blind spots:
- B1: BF-201's cap counts top-level posts only (`ward_room_router.py:632`), so a thread with nested replies routes past `max_thread_posts`. This is a separate defect with its own BF.
- B2: The count includes posts flagged deleted (`total_post_count` counts every row). No src code sets the flag today (AV5).
- B3: The chain's Prior Data prints up to 100 posts as a Python dict. Its size is not this slice's concern.
- B4: A Captain's nested reply now reaches crew in the notification context, which changes what crew answer. That is the intent.
- B5: I3 writes 104 posts to sqlite, the slowest test in the file.
