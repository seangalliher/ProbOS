# BF-1026 slice 2 -- in a live call, camera frames and proactive notices reach the member in the call

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 (v1.2, after the consult r2consult)
**Status:** v1.2, ready for the rebuild and review round 2 (what changed: section 15, Revision 1 and Revision 2). Item 2 of a batch of two; the other is slice 3 of BF-1028 (#1963), `prompts/bf-1028-s3-a-failing-vision-model-is-reported-to-the-bridge.md`, which holds the batch's commit order.
**Issue:** #1960, three of its four listed tests: "a 1:1 call agent with a stale binding still gets frames", "no proactive notice goes to an agent outside the call", and "a describe timeout uses a recent observation" (that behaviour is on main; the test is new). The fourth, a grant mid-session, is on main with its test. The issue ends when this slice merges.
**Dependencies:** BF-1026 slice 1 and BF-1086 (merged). No code of the other item.
**Base:** `G:\tmp\bld-gateb-base` = `origin/main` + AD-1379 slice 2 + BF-1145 + Gate A. Line numbers are readings of that tree; in C1 of the batch `consumer.py` is longer, and the SEARCH texts are the anchors. Gate B's four files are not touched.
**Number:** BF-1026, already in use. No new number.
**Size:** one product file (5 blocks), one new test file with 22 nodes. No setting, event type, wire field, stored format or UI file.
**Text:** ASCII. Three stems and the ledger's status words stay out of prose, tracker and commit text; identifiers inside code (`pytest.LogCaptureFixture`) are the declared exception.

**Captain's standing rules (2026-12-22):** never pipe long inline Python through PowerShell; save a `.py` file and run it. "Access is denied (os error 5)" before a command starts is reported as a possible Defender block, not reworded.

## 1. Problem

In a 1:1 video call with Ezri the camera frames went to Reed, and Reed was told that the camera had come on. Slice 1 made a grant take effect at once. What is left: `VisionConsumer._process` decides who gets a frame from the observers and the uploader's camera binding, and does not know that a call is running. A binding of another member to the active camera keeps the frame from the member in the call, and a notice goes to each observer who got the frame.

## 2. Decisions

### 2.1 How the consumer learns who is in the call

A call is a chat thread whose `metadata.meeting_active` is true (`is_live_call`, AD-1436), and its members are the thread's `participants`. The frame carries the camera's session id, which names no thread. So the consumer reads the live-call threads from `runtime.chat_thread_store`, after the describe, at most once for a described frame and only when the frame's delivery or its notice can depend on the answer (section 15). `GET /api/crew/presence` derives "in a meeting" from the same two fields.

| Rank | Option | Verdict |
|---|---|---|
| **1** | Read the store at delivery; the members of all live calls together | **chosen**: no new state, nothing to keep in step; the member in the call is found also when an older call was never ended |
| 2 | Only the live call that was used last | Start does not touch `last_active_at`, so at the first frame an older call can win over the one that just began |
| 3 | The HXI sends the thread id with each frame | a wire field and a UI change; the Captain's and the HXI lane's |
| 4 | The call routes push the members into the consumer | a second copy of the call's state, lost at a restart |

The read runs in a worker thread, as `ChatThreadStore` asks of async callers. It stands before the observation is built, so the order of rows in a member's memory is still the order of their times. `list_threads` returns up to 100 threads that are not archived, pinned and last used first; a live call outside them is not seen. The frame waits at most one second for the answer. A read that fails or takes longer counts as no call, with a WARNING.

### 2.2 The delivery rule

| Rank | Option | Verdict |
|---|---|---|
| **1** | **Add the members in the call to the uploader's binding.** The observer check and each member's own source binding stay | **chosen**: the member in the call gets the frame "whatever a stale device binding says"; each other observer gets what he got |
| 2 | Only the members in the call get frames | a call that was never ended would take the camera from the rest of the crew |
| 3 | Drop the uploader's binding during a call | hands the frame to observers it kept out |
| 4 | Also deliver to a member in the call who has no vision grant | goes around the Captain's grant and slice 1's revoke |

Where it does not apply, so that it widens no more than the issue asks:

| Frame | Rule |
|---|---|
| an explicit share (AD-744: forced and bound) | as today, for frame and notice: the Captain named the member |
| a bound frame whose sources are not exactly the camera | the uploader's binding holds |
| a member who is no observer, or whose own source binding refuses the source | gets nothing |

### 2.3 A forced describe without a binding

`force_describe_current_frame` builds its message without the uploader's binding, because the latest-frame cache does not keep it.

| Rank | Option | Verdict |
|---|---|---|
| **1** | **Delivery as today**; a notice follows 2.4 | **chosen** |
| 2 | Keep the binding with the cached frame | takes sight from a group: a round describes once for the whole room (AD-978), and members who are not bound to the camera see it through that describe |
| 3 | Only the members in the call | a call that was never ended would blind each other member in his own direct messages |
| 4 | Only the member spoken to | the consumer is not told who that is; a change in two routes |

Neighbour 3 of slice 1 said "with a notice". By reading, its two callers in `src` give no session id, and without one no notice is sent (section 9), so their frame does not ask who is in a call. A frame that the upload route forces without a binding has a session id and follows 2.4.

### 2.4 Who gets a notice

| Rank | Option | Verdict |
|---|---|---|
| **1** | **Both: a member who got the frame, and, while a call runs, only one in it** | **chosen**: the issue's test, and slice 1's rule stays |
| 2 | The frame alone (today) | Reed is told about the Captain's camera during Ezri's call |
| 3 | The call alone | tells a member about a frame he did not get |

When no member in the call got the frame, no notice is sent.

**What a call that was never ended costs, stated.** Nothing clears `meeting_active` at a restart. Until someone ends it, notices go only to the members in calls, and an observer among them also gets camera frames bound to others. The ship reads that thread as a live call elsewhere too (presence, the spoken-reply guidance). Frames of the other observers are not affected. How many such threads the vessel has is a question for live data (section 7).

## 3. Operation order and commits

C0, C1, C3 and the gate are in the other contract's section 3.

| Step | What |
|---|---|
| F0-B | write R-2's file only, on C1: 13 failed, 9 passed |
| C2 | **this item**: R-1, R-2. Subject: `perception: in a live call, frames and notices reach the member in it`. Body ends `Refs #1960.` |

**May not:** add a setting or a wire field, touch `ui/`, the routes, the observer module, the grant, or `shared_observation_admits`.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; F0-B other than 13 failed and 9 passed; an existing test that needs a change.

## 4. Tests

New file `tests/test_bf1026_s2_frames_and_notices_follow_the_call.py`: 15 functions, 22 nodes; 13 red on the base, 9 green by design: 5 controls (D3's two nodes, D6, D9 without a session and D13) and D15's four, which test behaviour that is on main. It uses slice 1's ship (real routes, registries, consumer and observer) and a real `ChatThreadStore` whose calls are started and ended with `set_meeting_active`. D15 alone runs the real `agent_chat` over the BF-932 harness. By reading, not run.

| Node | Proves | Base |
|---|---|---|
| D1 | **the issue's test**: the camera is bound to Reed; Ezri, in the call, gets the frame, owns the episode and alone is told | red |
| D2 | **the issue's test**: an unbound frame reaches each observer as before, and only Ezri is told | red |
| D3 (2) | after the call ended, or with its thread archived: the binding alone decides | green |
| D4 | a member in the call without vision gets nothing, and nobody else is told | red |
| D5 | vision revoked before the call: the call does not bring it back | red |
| D6 | an explicit share during a call goes to its member, frame and notice | green |
| D7 (2) | a bound screen frame, alone or fused with the camera, stays with its binding | red (the notice) |
| D8 | the member's own source binding still holds | red (the notice) |
| D9 (2) | a forced describe without a binding: each observer gets it; with a session id only Ezri is told, without one nobody | red, green |
| D10 | the thread store fails: as without a call, with a WARNING | red (the log) |
| D11 (2) | a group call, and two calls at once: each member in them | red |
| D12 | **the whole chain**: the upload route, the consumer, and what Ezri's prompt would show | red |
| D13 | a forced describe without a binding and a session id is delivered without reading the thread store | green |
| D14 | the read hangs: the frame is delivered before it ends, as without a call, with a WARNING | red (the log) |
| D15 (4) | **the issue's test**: a direct message whose describe never returns is sent with the last scene when that is 30 s old, and with "Camera not active" when it is 130 s old; each with the scene put before the text, and with it handed over for the agent's bid (the vessel's setting) | green |

**Existing tests that pin what changes: none found.** `test_ad742c_per_agent_camera.py:178-191` reads the source for `bound_agent_ids`, `fan_out_targets` and `anchor_agent_ids = list(fan_out_targets)`; all three stay. `test_bf1026_ambient_vision_live.py`, `test_ad746_*` and `test_bf1086_*` run on a `MagicMock` runtime, or one without a thread store; iterating a `MagicMock` gives nothing, so there is no call. `test_ad978`, `test_ad986a_987` and `test_bf932_s1` have a thread store and start no call: Grep `set_meeting_active\(|meeting_active=True|"meeting_active": True` in `tests` finds `test_ad1156_plan_execute_mode`, `test_ad1436_call_guidance`, `test_ad920_meeting_active`, `test_ad930_presence` and `test_bf1028_s2_*` only. PB2 runs the ones that could meet the consumer.

**The 35 tests that scan the source tree**, those that could trip:

| Test | What I read |
|---|---|
| `test_ad1375_s1a_conclusions_and_census` | no new line reads a clock or subtracts a time (`:28-32`); no row. Probe: `files\audit\census_wall_age_probe.py <worktree>` |
| `test_layer_boundaries` | `perception` does not occur in it; the consumer already imports from `probos.cognitive` inside functions (`consumer.py:1126, 1137`), and the new import is made the same way |
| `test_ad1270b_architecture_fitness` | `VisionConsumer` is listed for lines and methods; the one row for `perception/consumer.py` in the baseline is that one |
| `test_ad1256_store_registry`, `test_ad1346_admission_store_*` | a read through the existing store; no store is made and nothing is written |
| `test_bf925_guard_names` | `chat_thread_store` is set in `runtime.py:807` |
| `test_ad1360_s2b_direct_producer_guard` | `Episode(` stays in `_anchor_episode` |

Run all 35 once, on C2.

## 5. Mutation table (scratch worktree of C2; each mutant alone, then reverted)

`C` = `src/probos/perception/consumer.py`. `G` = `src/probos/routers/agents.py`. Counts are red nodes of the new test file.

| # | File | Old | New | Red |
|---|---|---|---|---|
| T1 | C | `admitted = _bound \| call_members` | `admitted = _bound` | 4: D1, D11 (2), D12 |
| T2 | C | `if call_members is not None and sources_list == ["camera"]:` | `if call_members is not None:` | 2: D7 |
| T3 | C | `if call_members is not None and agent_id not in call_members:` | `if False:` | 11: D1, D2, D4, D5, D7 (2), D8, D9 with a session, D11 (2), D12 |
| T4 | C | `if (_bound is not None and not is_forced) or (_bound is None and session_id):` | `if _bound is not None or session_id:` | 1: D6 |
| T5 | C | `if (_bound is not None and not is_forced) or (_bound is None and session_id):` | `if not is_forced:` | 1: D9 with a session |
| T6 | C | `for thread in store.list_threads() if is_live_call(thread)` | `for thread in store.list_threads()` | 1: D3 ended |
| T7 | C | `store.list_threads()` | `store.list_threads(include_archived=True)` | 1: D3 archived |
| T8 | C | `if calls else None` | `if True else None` | 2: D3 |
| T9 | C | `except Exception:  # BF-1026 S2: as without a call` | `except ValueError:` | 2: D10, D14 |
| T10 | C | `aid for aid in self._observer_agent_ids if aid in admitted` | `aid for aid in admitted` | 1: D5 |
| T11 (control) | C | `# BF-1026 S2: whatever the camera binding says` | `# BF-1026 S2: as well` | 0 |
| T12 | C | `if (_bound is not None and not is_forced) or (_bound is None and session_id):` | `if (_bound is not None and not is_forced) or _bound is None:` | 1: D13 |
| T13 | C | `return await asyncio.wait_for(asyncio.to_thread(self._call_member_ids), timeout=_CALL_READ_LIMIT_S)` | `return await asyncio.to_thread(self._call_member_ids)` | 1: D14 |
| T14 | G | `freshness_s=getattr(_perception_cfg, "prompt_freshness_seconds", None),` | `freshness_s=1.0,` | 2: D15 recent, both ways |

In T1 the backslash before the bar is the table's escape; the text in the file is `_bound | call_members`. Under T13 the node ends after 10 s, when its double gives up. T14 is in a file that this item does not change; its Old text stands once there (`agents.py:3667`).

## 6. Generated and baseline files; focused commands

None from the product change. With C3: the ledger pair.

Focused, `-n 0`: the new file and the F1-A list of the other contract's section 7, `test_bf1026_ambient_vision_live.py` and `test_ad1436_call_guidance.py` included; then the 35 of `g1-tests.txt`, once, on C2.

## 7. Premises to run first (plain scripts on the built candidate, scratch folder)

| # | Ask | Expected |
|---|---|---|
| PB1 | a real `ChatThreadStore`: a thread with two participants, `set_meeting_active(True)`, `list_threads()`, `is_live_call`; then archived; then ended | the thread and its two ids; then not listed; then no live call |
| PB2 | `test_ad978_*`, `test_ad986a_987_*`, `test_bf932_s1_*`, `test_bf1028_s2_*` and `test_ad1436_*` on C2 | pass unchanged |
| PB3 | `test_dm_camera_hook_deadline.py` on C2: the forced describe of a DM has a deadline, and its frame asks for no call | pass unchanged |
| PB4 | D12's upload with the stand-in validation | 200, and the consumer is called once |
| PB5 | round 1's `force_call_read.py` on C2, unchanged; then a copy whose `CANDIDATE` is set to False | the first stops at its own premise "membership read never started"; the copy passes with the base's figures: "A mug.", 1 row, 0 reads |
| PB6 | the same exclusive lock on a real store, an ambient frame bound to one observer | the row is there after about 1 s, with one WARNING that ends in `TimeoutError`, and none later when the read itself fails |

PB3 is the one to run first.

**Not run, on the Captain's list:** I would have asked a copy of the live thread store how many threads that are not archived have `meeting_active` true, and when each was last used. More than the current call would mean the cost of 2.4 is present today.

## 8. Implementation

### R-1: `src/probos/perception/consumer.py` (five blocks, base `:51`, `:829`, `:847-849`, `:891`, `:1360`)

SEARCH:
```python
def parse_bound_agent_ids(raw: Any) -> frozenset[str] | None:
```
REPLACE:
```python
#: BF-1026 S2 (#1960): the longest a described frame waits to learn who is in a live call, in seconds.
_CALL_READ_LIMIT_S = 1.0


def parse_bound_agent_ids(raw: Any) -> frozenset[str] | None:
```

SEARCH:
```python
        _bound = parse_bound_agent_ids(msg.params.get("bound_agent_ids"))
```
REPLACE:
```python
        _bound = parse_bound_agent_ids(msg.params.get("bound_agent_ids"))
        # BF-1026 S2 (#1960): who is in a live call. Asked for an ambient bound frame (delivery and notice) and for an
        # unbound one with a session id (notice). Not asked for an explicit share (AD-744: forced and bound), nor for an
        # unbound frame without a session id, which no notice follows.
        call_members: frozenset[str] | None = None
        if (_bound is not None and not is_forced) or (_bound is None and session_id):
            call_members = await self._live_call_members()
```

SEARCH:
```python
            fan_out_targets = [
                aid for aid in self._observer_agent_ids if aid in _bound
            ]
```
REPLACE:
```python
            admitted = _bound
            if call_members is not None and sources_list == ["camera"]:
                admitted = _bound | call_members  # BF-1026 S2: whatever the camera binding says
            fan_out_targets = [
                aid for aid in self._observer_agent_ids if aid in admitted
            ]
```

SEARCH:
```python
            for agent_id in fan_out_targets:  # BF-1026 (#1960): only the members this frame was delivered to
```
REPLACE:
```python
            for agent_id in fan_out_targets:  # BF-1026 (#1960): only the members this frame was delivered to
                if call_members is not None and agent_id not in call_members:
                    continue  # BF-1026 S2: and, while a call runs, only those in it
```

SEARCH:
```python
    def _filter_by_bound_sources(
```
REPLACE:
```python
    async def _live_call_members(self) -> frozenset[str] | None:
        """BF-1026 S2 (#1960): the members in a live call, or None: no call, a failed read, or a late one.

        A failed or late read is logged at WARNING. A late one goes on in its worker thread, and its result is not used.
        """
        try:
            return await asyncio.wait_for(asyncio.to_thread(self._call_member_ids), timeout=_CALL_READ_LIMIT_S)
        except Exception:  # BF-1026 S2: as without a call
            logger.warning(
                "BF-1026: the live calls could not be read within %.1fs; this frame is handled as if none ran",
                _CALL_READ_LIMIT_S, exc_info=True,
            )
            return None

    def _call_member_ids(self) -> frozenset[str] | None:
        """BF-1026 S2: the participants of the threads in a live call (``is_live_call``), or None without one.

        Reads what ``ChatThreadStore.list_threads`` returns by default. Synchronous: it runs in a worker thread.
        """
        store = getattr(self._runtime, "chat_thread_store", None)
        if store is None:
            return None
        from probos.cognitive.live_call import is_live_call

        calls = [thread for thread in store.list_threads() if is_live_call(thread)]
        return frozenset(aid for thread in calls for aid in thread.participants) if calls else None

    def _filter_by_bound_sources(
```

### R-2: `tests/test_bf1026_s2_frames_and_notices_follow_the_call.py` (new file)

```python
"""BF-1026 slice 2 (#1960): in a live call, camera frames and proactive notices reach the member in the call.

The ship is slice 1's: real routes, registries, consumer, observer and working memories. The thread store is real, and a
call is started and ended the way the threads route does it. The model, the bus and the episode store are stand-ins.
The last test runs the real direct-message route over the BF-932 timing harness.
"""
from __future__ import annotations

import asyncio
import logging
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import FastAPI

from probos.config import PerceptionConfig
from probos.perception import consumer as consumer_module
from probos.perception.consumer import get_or_create_working_memory, reset_working_memories_for_tests
from probos.perception.working_memory import VisionObservation
from probos.routers import perception as perception_router
from probos.routers.agents import agent_chat
from probos.threads import ChatThreadStore
from probos.types import IntentMessage
from tests.test_ad733a_vision_consumer import _make_jpeg, _store_frame
from tests.test_bf1026_ambient_vision_live import (
    EVERYONE,
    EZRI,
    REED,
    TWIN,
    WORF,
    _change,
    _owners,
    _seen,
    _ship,
    _told,
)
from tests.test_bf932_reply_path_timing import _CREW_PATCH, _req, _runtime, drain_scene_refreshes
from tests.test_bf932_s1_scene_refresh_background import _StuckConsumer

SESSION = "session-1"


def _call(ship: SimpleNamespace, tmp_path: Path, *members: str) -> str:
    """The Captain starts a call with ``members``. Returns the thread's id."""
    if not isinstance(ship.runtime.chat_thread_store, ChatThreadStore):
        ship.runtime.chat_thread_store = ChatThreadStore(tmp_path / "threads.db")
    store = ship.runtime.chat_thread_store
    thread = store.create_thread(title="a call", participants=list(members))
    store.set_meeting_active(thread.id, True)
    return thread.id


async def _send(ship: SimpleNamespace, *bound: str, **params: Any) -> None:
    """One frame reaches the consumer, bound to ``bound`` when any member is named."""
    message: dict[str, Any] = {
        "attachment_ref": await _store_frame(ship.runtime, _make_jpeg()), "session_id": SESSION, **params,
    }
    if bound:
        message["bound_agent_ids"] = list(bound)
    await ship.consumer._handle(IntentMessage(intent="vision_observation", params=message))


async def test_the_member_in_the_call_gets_a_frame_bound_to_another(tmp_path: Path) -> None:
    """D1: the issue's stale binding."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        _call(ship, tmp_path, EZRI)
        await _send(ship, REED)

        assert _seen(*EVERYONE) == [1, 0, 1, 0]
        assert _owners(ship) == [REED, EZRI]
        assert _told(ship) == [EZRI]


async def test_an_unbound_frame_in_a_call_tells_only_the_member_in_it(tmp_path: Path) -> None:
    """D2: the other observers get the frame as before."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        _call(ship, tmp_path, EZRI)
        await _send(ship)

        assert _seen(*EVERYONE) == [1, 1, 1, 0]
        assert _told(ship) == [EZRI]


@pytest.mark.parametrize("how", ["ended", "archived"])
async def test_without_a_running_call_the_binding_decides(tmp_path: Path, how: str) -> None:
    """D3: the control."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        thread_id = _call(ship, tmp_path, EZRI)
        if how == "ended":
            ship.runtime.chat_thread_store.set_meeting_active(thread_id, False)
        else:
            ship.runtime.chat_thread_store.update_thread(thread_id, archived=True)
        await _send(ship, REED)

        assert _seen(*EVERYONE) == [0, 0, 1, 0]
        assert _told(ship) == [REED]


async def test_a_member_without_vision_gets_nothing_from_a_call(tmp_path: Path) -> None:
    """D4: the call is no grant, and nobody outside it is told instead."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        _call(ship, tmp_path, WORF)
        await _send(ship)

        assert _seen(*EVERYONE) == [1, 1, 1, 0]
        assert _told(ship) == []


async def test_a_call_does_not_undo_a_revoke(tmp_path: Path) -> None:
    """D5."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        assert await _change(ship, "set", False) == 200
        _call(ship, tmp_path, EZRI)
        await _send(ship, REED)

        assert _seen(*EVERYONE) == [0, 0, 1, 0]
        assert _told(ship) == []


async def test_an_explicit_share_during_a_call_goes_to_its_member(tmp_path: Path) -> None:
    """D6: the control. Forced and bound is AD-744's explicit share."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        _call(ship, tmp_path, EZRI)
        await _send(ship, REED, force=True)

        assert _seen(*EVERYONE) == [0, 0, 1, 0]
        assert _told(ship) == [REED]


@pytest.mark.parametrize("sources", [["screen"], ["camera", "screen"]], ids=["screen", "fused"])
async def test_a_bound_screen_stays_with_its_binding(tmp_path: Path, sources: list[str]) -> None:
    """D7: a call overrides a camera binding only."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        _call(ship, tmp_path, EZRI)
        await _send(ship, REED, sources=sources)

        assert _seen(*EVERYONE) == [0, 0, 1, 0]
        assert _told(ship) == []


async def test_the_members_own_source_binding_still_holds(tmp_path: Path) -> None:
    """D8: Ezri's profile takes the screen only."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        eyes = SimpleNamespace(perception=SimpleNamespace(bound_sources=["screen"]))
        ship.runtime.profile_store = SimpleNamespace(get=lambda agent_id: eyes if agent_id == EZRI else None)
        _call(ship, tmp_path, EZRI)
        await _send(ship, REED)

        assert _seen(*EVERYONE) == [0, 0, 1, 0]
        assert _told(ship) == []


@pytest.mark.parametrize(("session_id", "told"), [(SESSION, [EZRI]), (None, [])], ids=["session", "no_session"])
async def test_a_forced_describe_without_a_binding(tmp_path: Path, session_id: str | None, told: list[str]) -> None:
    """D9: each observer gets it, as before. The DM route and the group round give no session id."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        _call(ship, tmp_path, EZRI)
        sha = await _store_frame(ship.runtime, _make_jpeg())
        ship.consumer.record_uploaded_frame(sha, SESSION, time.time())

        assert await ship.consumer.force_describe_current_frame(session_id, timeout_s=30.0) == "A glass of water."

        assert _seen(*EVERYONE) == [1, 1, 1, 0]
        assert _told(ship) == told


async def test_a_thread_store_that_fails_counts_as_no_call(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """D10."""
    def _fail() -> list[Any]:
        raise RuntimeError("the thread store cannot be read")

    async with _ship(tmp_path, counselor_sees=True) as ship:
        ship.runtime.chat_thread_store = SimpleNamespace(list_threads=_fail)
        with caplog.at_level(logging.WARNING, logger="probos.perception.consumer"):
            await _send(ship, REED)

        assert _seen(*EVERYONE) == [0, 0, 1, 0]
        assert _told(ship) == [REED]
        [line] = [record for record in caplog.records if "BF-1026" in record.getMessage()]
        assert line.levelno == logging.WARNING


@pytest.mark.parametrize("calls", [[(REED, EZRI)], [(REED,), (EZRI,)]], ids=["a_group", "two_calls"])
async def test_each_member_in_a_call_gets_the_frame_and_the_notice(
    tmp_path: Path, calls: list[tuple[str, ...]],
) -> None:
    """D11: the camera is bound to the second counselor, who is in no call."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        for members in calls:
            _call(ship, tmp_path, *members)
        await _send(ship, TWIN)

        assert _seen(*EVERYONE) == [1, 1, 1, 0]
        assert _told(ship) == [REED, EZRI]


async def test_from_the_upload_to_what_the_member_is_shown(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """D12: the HXI uploads a frame bound to Reed while Ezri is in the call."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        _call(ship, tmp_path, EZRI)
        sha = await _store_frame(ship.runtime, _make_jpeg())

        async def _stored(*_args: Any, **_options: Any) -> tuple[bool, dict[str, Any]]:
            return True, {"attachment_id": sha}

        monkeypatch.setattr(perception_router, "_validate_and_store_attachment", _stored)
        monkeypatch.setattr(perception_router, "_check_rate", lambda *_args, **_options: True)
        ship.runtime.config.perception.camera.enabled = True
        ship.runtime.intent_bus.broadcast = AsyncMock(side_effect=ship.consumer._handle)
        app = FastAPI()
        app.include_router(perception_router.router)
        app.dependency_overrides[perception_router.get_runtime] = lambda: ship.runtime
        app.dependency_overrides[perception_router.require_crew_scope] = lambda: None
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://vessel.test",
        ) as client:
            answer = await client.post(
                "/api/perception/camera/frame",
                files={"file": ("frame.jpg", _make_jpeg(), "image/jpeg")},
                data={"session_id": SESSION, "agent_ids": REED},
            )

        assert answer.status_code == 200
        assert "A glass of water." in get_or_create_working_memory(EZRI).render_for_prompt()
        assert _told(ship) == [EZRI]


async def test_a_forced_describe_that_tells_nobody_reads_no_thread(tmp_path: Path) -> None:
    """D13: the control. What the DM refresh and a group round send: no binding and no session id."""
    reads: list[str] = []

    def _read() -> list[Any]:
        reads.append("read")
        return []

    async with _ship(tmp_path, counselor_sees=True) as ship:
        ship.runtime.chat_thread_store = SimpleNamespace(list_threads=_read)
        sha = await _store_frame(ship.runtime, _make_jpeg())
        ship.consumer.record_uploaded_frame(sha, SESSION, time.time())

        assert await ship.consumer.force_describe_current_frame(timeout_s=30.0) == "A glass of water."

        assert _seen(*EVERYONE) == [1, 1, 1, 0]
        assert reads == []


async def test_a_read_that_hangs_does_not_cost_the_frame(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D14: the read ends only when the test lets it, after the frame was delivered."""
    release = threading.Event()

    def _hang() -> list[Any]:
        release.wait(10.0)
        return []

    monkeypatch.setattr(consumer_module, "_CALL_READ_LIMIT_S", 0.05, raising=False)  # absent on the base
    async with _ship(tmp_path, counselor_sees=True) as ship:
        ship.runtime.chat_thread_store = SimpleNamespace(list_threads=_hang)
        try:
            with caplog.at_level(logging.WARNING, logger="probos.perception.consumer"):
                await _send(ship, REED)
        finally:
            release.set()

        assert _seen(*EVERYONE) == [0, 0, 1, 0]
        assert _told(ship) == [REED]
        [line] = [record for record in caplog.records if "BF-1026" in record.getMessage()]
        assert line.exc_info is not None and line.exc_info[0] is TimeoutError


@pytest.mark.parametrize("bid", [False, True], ids=["prepended", "bid"])
@pytest.mark.parametrize(("age_s", "shown"), [(30.0, True), (130.0, False)], ids=["recent", "old"])
async def test_a_describe_that_never_returns_leaves_a_recent_scene(age_s: float, shown: bool, bid: bool) -> None:
    """D15: the issue's describe timeout. The old scene is the control: past the freshness window it is not shown.

    ``bid`` is ``camera_scene_bid_enabled``: off, the scene stands before the text; on, it goes beside it.
    """
    reset_working_memories_for_tests()
    sent: list[dict[str, Any]] = []

    async def _keep(intent: IntentMessage) -> None:
        sent.append(dict(intent.params))

    runtime = _runtime([], forward=_keep)
    runtime.config.perception.prompt_freshness_seconds = PerceptionConfig().prompt_freshness_seconds
    runtime.config.memory = SimpleNamespace(attention=SimpleNamespace(camera_scene_bid_enabled=bid))
    consumer = _StuckConsumer()
    runtime.vision_consumer = consumer
    get_or_create_working_memory("test-id").append(VisionObservation(
        timestamp=time.time() - age_s, attachment_ref="0" * 64, description="A red mug.", novelty_score=0.5,
    ))
    try:
        with _CREW_PATCH:
            await asyncio.wait_for(agent_chat("test-id", _req("What do you see?"), runtime), 10.0)
        await asyncio.wait_for(consumer.entered.wait(), 10.0)  # the describe did start
        assert not consumer.release.is_set()  # and it was still running when the message went out
    finally:
        consumer.release.set()
        await drain_scene_refreshes()
        reset_working_memories_for_tests()

    scene = sent[0]["_visual_scene"] if bid else sent[0]["text"]
    assert ("A red mug." in scene) is shown
    assert ("Camera not active" in scene) is not shown
```

### R-K1: `PROGRESS.md` (base `:1-2`; the entry goes above whatever entry is first; commit C3, after P-K1)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1960 (YYYY-MM-DD), BF-1026 slice 2 -- in a live call, camera frames and proactive notices reach the member in the call.**
- **Why.** In a video call with Ezri the camera was bound to another member, so the frames passed her by, and Reed was told that the camera had come on.
- **Change.** While a call runs, a camera frame also goes to the members in it who have ambient vision, whatever the camera binding says. A proactive notice goes only to members in the call who got the frame. The other observers get the frames they got before. When the calls cannot be read within a second, the frame is handled as without a call.
- **As before.** An explicit share, a screen frame, a member's own source binding and the vision grant. A forced describe still goes to each observer whose source binding admits it.
- **On main for #1960.** A grant or a revoke works at once (slice 1), the two rules above, and a reply that does not wait for a slow describe but uses the last description, up to 120 seconds old. Each of the four cases the issue lists has a test.
- **Contract.** `prompts/bf-1026-s2-frames-and-notices-follow-the-call.md`. Tests: `tests/test_bf1026_ambient_vision_live.py` (the grant) and `tests/test_bf1026_s2_frames_and_notices_follow_the_call.py` (the other three).

```

### R-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; commit C3, after P-K2)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1960 -- BF-1026 slice 2: a call adds its members to a camera binding, and keeps notices inside it (YYYY-MM-DD, #1960)
- **The rule.** Frames are added, notices are narrowed. A thread marked as a live call names its members; the consumer reads it when a described frame's delivery or notice can depend on it, waits at most a second, and keeps no copy. A read that fails or is late counts as no call.
- **A call is no grant.** A member without ambient vision gets nothing from it, and an explicit share stays with the member the Captain named.
- **A forced describe keeps its reach.** A group round describes once for the whole room; holding that frame to a camera binding would take sight from the members beside the bound one.
- **Accepted.** A call that was never ended keeps notices to its members until it is ended.
- **Rejected.** Frames only for the call, the thread id on each upload, and a copy of the call's state in the consumer.

```

## 9. Verified Against Codebase (2026-12-27, `G:\tmp\bld-gateb-base`)

| Claim | Evidence |
|---|---|
| Delivery is observers and binding, then the source binding | `perception/consumer.py:829, 846-861, 1360-1383` |
| Notices follow the frame, and need a session id | `consumer.py:887-898` |
| The forced describe's message has no binding; its session id is the caller's or empty | `consumer.py:1050-1060` |
| Its callers give no session id | `consumer.py:176`, started from `routers/agents.py:3635`; `routers/thread_fanout.py:443` |
| A call is `meeting_active`; what a Start and an End write | `cognitive/live_call.py:59-62`; `threads/__init__.py:488-544`, which does not write `last_active_at` |
| Presence reads the same two fields | `routers/crew.py:200-210` |
| `list_threads`: not archived, 100, pinned and last used first | `threads/__init__.py:365-390` |
| Async callers should use a worker thread | `threads/__init__.py:265-266` |
| The HXI marks the call before it starts the camera | `ProfileChatTab.tsx:1576-1581` |
| The HXI names the members bound to the active camera, or nobody | `useCameraStream.ts:101-117, 176-179` |
| Forced and bound is an explicit share | `routers/perception.py:169-181, 265-271` |
| A group round describes once for all | `thread_fanout.py:406-450` |
| The shared copy checks the uploader's binding | `consumer.py:94-106`; `thread_fanout.py:513-521` |
| A DM shows the member's own memory | `routers/agents.py:3662-3668` |
| A DM starts the describe without waiting, then renders what the memory holds within the freshness window, 120 s by default | `routers/agents.py:3635, 3666-3668`; `config.py:2326`; `perception/working_memory.py:129-139` |
| The scene stands before the text, or goes beside it as `_visual_scene` when the bid is on, as it is in the vessel's `config/system.yaml` | `routers/agents.py:3669-3733, 3765-3766`; `config/system.yaml:129` |
| The BF-932 harness gives each sent intent to `forward`, and sets no freshness window | `tests/test_bf932_reply_path_timing.py:92-125` |
| A grant and a revoke change the observers | `routers/agents.py:1082-1084` |
| `runtime.chat_thread_store` | `runtime.py:807` |
| The store's connection has no timeout of its own, so SQLite's default of 5 s applies | `threads/__init__.py:287-291` |
| A forced describe ends at 4 s by default; a broadcast at its message's 60 s | `consumer.py` `force_describe_current_frame`; `mesh/intent.py:1370, 1467, 1492-1494`; `types.py:65` |
| With source fusion a single frame is forwarded from a timer task without a deadline, a fused one inside the broadcast | `perception/aggregator.py:118, 145, 175`; on by default, `config.py:2409` |

**Read only, not run:** each test outcome and mutant count; that the files of PB2 pass unchanged.

## 10. Absence Verified (2026-12-27)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Nothing in `perception/` reads a call today | Grep `meeting_active\|meeting_started_after` and `call_active\|in_call\|live_call\|is_live_call` in `src/probos/**/*.py` | `cognitive/live_call.py`, `cognitive_agent.py`, `routers/{agents,chat,crew,threads,thread_fanout}.py`, `startup/finalize.py`, `threads/__init__.py` | yes |
| No third caller of a forced describe in `src` | Grep `force_describe_current_frame\|refresh_scene_in_background` in `src/probos/**/*.py` | `consumer.py:176`, `agents.py:3633-3635`, `thread_fanout.py:443`; the rest are the definitions, docstrings and a comment in `config.py` | yes |
| Nothing clears `meeting_active` at a start | the first grep: the one writer is `set_meeting_active`, called from `routers/threads.py:383` | no call under `startup/` | yes |
| The ambient screen stream sends no `agent_ids` | Grep `agent_ids` in `ui/src/hooks/useScreenStream.ts` | none; `useScreenShare.ts:101` sends it | yes |

## 11. Prior Art and Blind Spots

- **Internal:** AD-742c (the uploader's binding), AD-744 (the explicit share), AD-746 and BF-1085 (the source binding), BF-1086 (the shared copy), BF-617 and AD-978 (one camera, one room), AD-1436 (the call mark), AD-930 (presence).
- **External:** none searched: routing between the ship's own parts, with no outside analogue. `docs/research/reference-projects.md` was not examined.
- **Blind spots looked at:** a call that was never ended (2.4); a member in the call without vision (D4, D5); an explicit share to someone else during a call (D6); a camera that was on before the call: its scene introduction is already spent, so the member then gets a notice only at a large change.
- **Considered, later:** the shared frame for a member without the grant in a 1:1 call, as a group has it (BF-617): it touches the grant and is the Captain's; ending old calls at a start; showing a binding that delivers to nobody (HXI: it goes to #2034, not to #1960).

## 12. Acceptance criteria

- [ ] The issue's three tests that main lacks: D1, D2 and D15.
- [ ] 22 nodes pass; 13 were red before the change; each mutant of section 5 has the stated count.
- [ ] Without a live call, and for the frames of the other observers, delivery is what it was (D2, D3, D9).
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 4 `R-` headings (R-1, R-2, R-K1, R-K2): 7 SEARCH/REPLACE blocks (consumer 5, PROGRESS 1, DECISIONS 1) and 1 new file. Paths in C2: 2. Placeholders: the date, twice. Mutants 13 (T1 to T10: 4, 2, 11, 1, 1, 1, 1, 2, 2, 1; T12 to T14: 1, 1, 2), controls 1 (T11). T14 is in `routers/agents.py`, which is not a path of C2.

## 13. PR paragraph, tracking, what this does not change

> **#1960, BF-1026 slice 2.** In a live call, a camera frame also reaches the members in the call who have ambient vision, even when the camera is bound to someone else, and a proactive notice goes only to members in the call who got the frame. The other observers get the frames they got before. An explicit share, a screen frame, a member's own source binding and the vision grant are unchanged. While a call that was never ended stays marked as live, notices stay with its members. A new test also covers what main does already: a reply does not wait for a slow describe and uses the last description, up to 120 seconds old. With this slice each of the four cases that #1960 lists has a test, and the issue ends at the merge. Refs #1960.

**Tracking.** R-K1, R-K2 and the ledger pair. **#1960 ends when this slice merges**, with the ending comment of the consult r2consult (Question 4b). Before that comment: the HXI part (a binding whose device is absent, or that delivers to nobody) is recorded on #2034, and neighbours 1, 2 and 4 of slice 1 on #1754. No work on #1960 is left after the merge.

**Live check for the Captain,** after a restart onto the merged build: bind the camera to Reed, start a video call with Ezri, change the scene and ask her what she sees; Reed should say nothing about the camera. The issue does not wait for this check. It is reopened if she does not see the scene, if Reed speaks of it, or if a grant needs a restart.

**Not changed:** the grant and its routes, `shared_observation_admits`, the group render, the forced describe's message, the observer's budget and dwell, the HXI.

## 14. Review brief (GPT Diff Reviewer)

Verify these properties of C2. (1) While a thread is marked as a live call, an observer among its participants gets an ambient camera frame bound to other members, unless his own source binding refuses the camera. (2) An observer outside the call gets the frames he got on the base. (3) While a call runs, a notice goes only to a member who is in it and got the frame; without a call, notices are those of the base. (4) The call gives nothing to a member who is no observer. (5) An explicit share (forced and bound) behaves as on the base, and a bound frame whose sources are not exactly the camera is delivered as on the base. (6) A forced describe without a binding is delivered as on the base, and without a session id it does not read the thread store. (7) A thread store that is absent, fails, hangs or has no live call gives the base's delivery and notices, apart from a wait of at most one second and the WARNING of a failed or late read. (8) The new await adds no state in which two frames mix their members. Section 2.4 states the cost of a call that was never ended, 2.1 the limit of 100 threads, and 15 what a stuck store still costs; report them only if the code does more or less than they say.

## 15. Revision 1 (v1.1, 2026-12-27, after review round 1)

Round 1 gave this item one finding, F1 (P2). It is repaired. No text of this contract made the claim of F3; the texts checked are listed below.

### Who needs the call lookup

`call_members` is used at two places in `_process`: the widening of a camera binding, and the notice filter. Nothing else reads it (Grep `call_members|_call_member_ids` in the candidate's `consumer.py`: `:844, 846, 865, 866, 912, 1409`).

| Frame | Widening | Notice filter | Asked in v1 | Asked in v1.1 |
|---|---|---|---|---|
| forced, bound (explicit share) | no | no (2.2) | no | no |
| forced, unbound, no session id: the DM refresh and the group round | no | no notice without a session id | **yes** | **no** |
| forced, unbound, with a session id: the operator's preview | no | yes | yes | yes |
| ambient, bound, camera | yes | with a session id | yes | yes |
| ambient, bound, screen or fused | no | with a session id | yes | yes |
| ambient, unbound, with a session id | no | yes | yes | yes |
| ambient, unbound, no session id | no | no | yes | **no** |

So the condition of the review is right as it stands: unbound **and** without a session id. "Forced" alone would lose the filter for the operator's preview (T5). Two rows still ask without a use, and are left: a bound screen frame without a session id, which no sender in `src` builds, and a frame on a ship without a proactive observer. A longer condition for them buys nothing that the limit below does not give.

### Can a stuck store still cost a frame that needs the answer

| Path | Deadline | With the skip alone | With skip and limit |
|---|---|---|---|
| ambient, single source, source fusion on (the default) | none: a timer task | late by up to about 5 s, SQLite's own wait | late by at most 1 s |
| ambient, fused or with source fusion off; the operator's preview with fusion off | the broadcast's 60 s, against 30 s for the describe and 30 s for the identity check | up to 5 s more against it | up to 1 s more |
| `force_describe_current_frame` with a session id | the caller's, 4 s by default | **lost: F1 again** | lost only when less than 1 s is left; no caller in `src` gives a session id |
| forced and bound | the broadcast's | does not ask | does not ask |

**Both, then.** The skip alone leaves F1 standing on the public method with a session id, and leaves 5 s of delay on ordinary frames; the limit alone would still spend a second of each DM's four. Rejected: asking after the delivery for the frames that need only the notice (two call sites, the forced describe with a session id is still lost, and a bound frame still waits); a cache of the last answer (a copy of the call's state, rejected in 2.1); a shorter SQLite timeout on the store (changes each other caller).

**One second**: well above a healthy read of at most 100 rows, and a quarter of the forced describe's default deadline. A constant, not a setting.

**What remains.** A frame that asks can be late by up to one second. While the store is stuck, a member in the call misses a camera frame bound to others, and a notice can go to an observer outside the call: the rule of a failed read. A late read holds its worker thread until SQLite gives up. A describe that ends within the last second before a deadline can still be lost.

**The WARNING.** Now one place writes it, in the coroutine that goes on to deliver: "BF-1026: the live calls could not be read within 1.0s; this frame is handled as if none ran", with the exception. When the frame's own task was cancelled at a deadline, nothing is written. A read that fails after its limit is not logged a second time.

### Texts checked for a claim beyond the code

R-1's five blocks (the comment at the condition, both docstrings and the WARNING are new; the two comments at the widening and the filter are kept), R-2's docstrings, R-K1 and R-K2 ("at each described frame" was too much and is changed), the PR paragraph (kept), and sections 2.1, 2.3 and 14 (6) and (7) (changed). None says which frame is described next or what the baseline is.

### Blocks and counts

R-1: a new first block for the constant, anchored on `def parse_bound_agent_ids(`, a line of the base that the other item does not touch; the second and the last block changed; the widening and the filter unchanged. R-2: D13, D14 and two imports. R-K1, R-K2.

Consumer blocks 4 to 5, blocks in all 6 to 7. Nodes 16 to 18, functions 12 to 14, red on the base 12 to 13, controls 4 to 5. Mutants 10 to 12: T12 and T13 are new, T4 and T5 have a new Old text (T4 also a new mutant text, so that it is red for D6 alone), and T9 goes from 1 to 2. T1 to T3, T6 to T8 and T10 were read against D13 and D14 and keep their counts.

The counts are readings, not runs. The least certain is T9: the `TimeoutError` then leaves `_process`, `_handle` drops the frame, and D14 is red at its first assertion.

### Revision 2 (v1.2, 2026-12-27, after the consult r2consult)

No product block, SEARCH text, commit, subject or path changed. The counts above under "Blocks and counts" are those of v1.1.

- **D15, four nodes**, for the issue's "a describe timeout uses a recent observation". Main behaves so; no test covered the whole path. All four are green on the base, so F0-B goes from 13 failed and 5 passed to 13 failed and 9 passed.
- **Why the bid setting is a parameter.** The harness has no `memory` section, so there the scene stands before the text. The vessel's `config/system.yaml:129` turns the bid on, and the scene then goes beside the text as `_visual_scene`. A test of the text alone would not cover what the vessel runs.
- **What D15 adds to the harness.** The freshness window, from `PerceptionConfig`: without it the harness never treats a scene as old, and the old nodes would fail. The sent parameters are copied at the send. The message names something visual, so the bid's follow-through does not read the stand-in thread store.
- **T14**, in `routers/agents.py`: 2 red, D15 recent. The old nodes stay green under it, because they show no scene either way. T1 to T13 change the consumer only, which D15 replaces with a double: their counts stay.
- **Counts.** Functions 14 to 15, nodes 18 to 22, red on the base 13 as before, green 5 to 9, mutants 12 to 13, controls among the mutants 1 as before.
- **Prose.** #1960 ends when this slice merges: the header, R-K1, sections 11, 12 and 13. R-K2 said nothing of what stays and is unchanged.
