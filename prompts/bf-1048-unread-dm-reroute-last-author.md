# BF-1048 (#2119): a BF-082 unread-DM notice is from the unread post's author, not the thread's

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-09 -- read-only consult (b1048), to be saved by the orchestrator
**Status:** Ready to build from main `690250a6`. Re-check the anchors in section 12 at build time.
**Revised by:** orchestrator (Copilot), 2026-12-09 22:13Z, before review round 1: section 5's new-file heading reads as the oracle expects; section 6 also applies byte for byte at `d9ef9caf` (the build base, after the merges that followed `690250a6`; the oracle applied every edit and block there); prose made as narrow as what a probe or a search of the base shows: the stub count (5, not 6), the Captain-reply case (the agent's Captain DM channel, which is what C3 probed), "for an hour" (until the next hourly reset) and the bound on notices (two threads per check, not per hour); no design change.
**Number:** BF-1048 (#2119), already allocated. This contract allocates no number.
**Dependencies:** AD-1393 S1 (#1973, PR #2120, merged `690250a6`). BF-1036 slice 2 touches none of these files (section 12).
**Estimated tests:** 8 new functions in `tests/test_bf1048_unread_dm_reroute_last_author.py`; 5 row stubs updated in 2 existing files (2 in `tests/test_unread_dms.py`, 3 in `tests/test_combo_c_ad575c_dm_self_ref.py`).

---

## 1. Problem

`get_unread_dms` decides "unread" by the last post's author (`src/probos/ward_room/messages.py:948`, `COALESCE(lp.author_id, t.author_id) != ?`). It returns only the thread's author (`:930`, `:959-960`). The BF-082 reroute (`src/probos/proactive.py:1263-1359`) treats that as the author of the notice at five places:
- the Captain check (`:1294-1295`);
- the BF-257 partner (`:1300-1302`);
- the log line (`:1307`);
- the pair key (`:1320`);
- the event's `author_id` and `author_callsign` (`:1327-1328`).

`route_event` (`ward_room_router.py:456-458`) treats an author other than `captain` as an agent, and `find_targets_for_agent`'s DM branch excludes the author (`:1073-1086`).

So when the unread agent A opened the thread itself:
- **A peer replied last:** the peer is told about its own post, labelled as A's, and A gets nothing.
- **The Captain replied last, in A's Captain DM channel** (`dm-captain-<id>`, named for A alone; the probe's C3): nobody is told.

In both cases:
- the thread is deduplicated until the next hourly reset, at most an hour away (`:1314`, reset `:1268-1271`);
- A's BF-257 budget is charged (`:1318`) under the self-pair `A:A` (`:1320`);
- a Captain reply loses the BF-257 exemption.

The receiving agent's prompt is mislabelled too: "private direct message conversation with @A" (`cognitive_agent.py:4244-4246`), "A posted the above." (`:11478-11484`), and Captain priority is lost (`:4736`).

The probe of 2026-12-09 (#2119) found: C1 notified A (the control); C2 notified Forge with `author_id` A; C3 dispatched no intent.

## 2. Solution

1. `get_unread_dms` also returns `last_author_id = COALESCE(lp.author_id, t.author_id)` and `last_author_callsign = COALESCE(lp.author_callsign, t.author_callsign)`, as `row[8]` and `row[9]`. Both posts columns are `NOT NULL` (`models.py:129`, `:137`), so each falls back to the thread only when the thread has no post, exactly as the WHERE clause does. `author_id` keeps meaning the thread's author.
2. The reroute binds `unread_author_id` and `unread_author_callsign` once per row, after its dedup check, and reads them at all five places. `title`, `body`, `post_id` and `self_referenced` are unchanged.

Heavier designs rejected:
- **Redefine `author_id`:** it changes what the `unread_dms` query op means (`sub_tasks/query.py:141`).
- **Route as `ward_room_post_created`:** the reply would nest under the post, which S1b kept out (`proactive.py:1332-1333`).
- **An identity-based Captain check:** a change to BF-257, outside this repair.

## 3. Decisions

- **D1.** A reroute notice is from the author of the post that makes the thread unread: the thread's last post, or the thread when it has no post.
- **D2.** Strict reads (`dm["last_author_id"]`). The only producer is `MessageStore.get_unread_dms` (`WardRoomService` delegates to it, `service.py:541-543`). A default would silently restore the defect for any row that lacks the keys.
- **D3.** Everything the router does follows from the author:
  - a Captain reply is a Captain event (120 s, Captain priority, the BF-257 exemption, the round reset), as its real-time event is;
  - a silent agent is reminded about hourly per thread, at most two threads per check;
  - AD-614 and BF-164 bound an agent that keeps posting, not a silent one.
- **D4. Unchanged:** the BF-257 callsign-based Captain check, the AD-575c body check, the hourly dedup, `limit=2`, and the router.

## 4. Consumers

| Consumer | file:line at base | After |
|---|---|---|
| BF-082 reroute | `proactive.py:1283-1347` | reads the two new keys |
| `unread_dms` query op | `cognitive/sub_tasks/query.py:128-142`, `:467` | `author_id` is still the thread's; two more keys |
| Router author, targeting and TTL | `ward_room_router.py:456-472`, `:517-529`, `:702`, `:759-770`, `:1037-1046`, `:1073-1086` | unchanged code; receives the true author |
| Agent prompt and priority | `cognitive_agent.py:4244-4246`, `:4736`, `:6289`, `:6456`, `:6470`, `:11478-11484` | unchanged code; sees the true author |
| AD-1393 cycle record | `cycle_cause.py:112-123`, `:143`; `journal.py:187-204` | `trigger_author_id` is the unread post's author |
| Stubbed rows | `tests/test_unread_dms.py:152-162`, `:194-204`; `tests/test_combo_c_ad575c_dm_self_ref.py:52-59`, `:74-81`, `:94-101` | gain the two keys (section 6, parts 3 and 4) |
| Source scans | `tests/test_bf257_dm_receive_rate_limiter.py:158-207` | still hold: the new comment says `BF-1048`, not `BF-257`, and no `continue` is added before `_notified_dm_threads.add` |

## 5. Tests

`tests/test_bf1048_unread_dm_reroute_last_author.py`, with the real Ward Room, router and `_check_unread_dms`, the AD-628i `_crew` harness, and a fresh Ward Room per test.

| # | Test | Asserts | Crosses |
|---|---|---|---|
| T1 | `test_a_peer_reply_in_a_thread_the_agent_opened_notifies_the_agent_from_the_peer` | one intent, to Tucker; `author_id` Forge, `author_callsign` "Forge", `is_captain` False, `trigger_post_id` the reply, TTL 30; `classify_cause` gives priority/crew_dm with `trigger_author_id` Forge | **end to end** |
| T2 | `test_a_captain_reply_in_a_thread_the_agent_opened_notifies_the_agent_as_from_the_captain` | one intent, to Tucker; `author_id` "captain", "Captain", `is_captain` True, TTL 120; priority/captain | **end to end** |
| T3 | `test_a_thread_with_no_reply_is_still_from_the_peer_who_opened_it` | the row's `last_author_id` and callsign are the opener's and `last_post_id` is ""; one intent to Tucker from O'Brien, `trigger_post_id` "" | **end to end** |
| T4 | `test_the_unread_row_keeps_the_threads_author_and_adds_the_last_posts` | Tucker's row: thread author Tucker, last author Forge, `last_post_id` the reply; Forge's unread list is empty | store |
| T5 | `test_a_captain_reply_is_routed_when_the_agents_dm_budget_is_spent` | premise: the spent budget throttles a non-Captain row; the Captain reply is still routed | reroute and router |
| T6 | `test_a_peer_reply_charges_the_agent_and_the_real_pair` | the pair counts hold only the key `sorted(Tucker, Forge)`; Tucker is charged once | reroute |
| T7 | `test_a_peer_reply_over_the_pair_budget_is_held_back_and_the_log_names_the_peer` | no intent; the thread is not deduplicated; the log names `@Forge` with `pair_budget` | reroute |
| T8 | `test_a_silent_agent_is_told_of_a_captain_reply_again_only_after_the_hourly_reset` | one intent, then none, then one after the hourly reset | reroute and router |

**Focused check.**
```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1048_unread_dm_reroute_last_author.py tests/test_unread_dms.py tests/test_combo_c_ad575c_dm_self_ref.py tests/test_bf257_dm_receive_rate_limiter.py tests/test_bf156_dm_delivery.py tests/test_bf164_stale_unread_dm.py tests/test_ward_room_dms.py tests/test_ad1393_s1b_cycle_posts.py tests/test_ad1393_s1a_cycle_causes.py tests/test_ad632b_query_handler.py tests/test_ad1229_message_receipts_e2e.py tests/test_bf903_ward_room_scope.py tests/test_proactive.py tests/test_ad1343_stop_crossing.py tests/test_ad1346_admission_shadow_routing.py tests/test_ad636_llm_priority_scheduling.py tests/test_ad628i_drill_due_checker.py tests/test_ad614_dm_conversation_termination.py tests/test_bf163_dm_send_flood.py tests/test_ad1343_seam_registry.py tests/test_ad1346_admission_store_census.py tests/test_ad1270f_shutdown_grace.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1256_store_registry.py -q -n 0
```

How the set was built:
- a search of `tests/` for `get_unread_dms|_check_unread_dms` (19 files);
- the tests that read `proactive.py` or `ward_room/messages.py` source and touch DMs or stores (`test_ad614`, `test_bf163`, `test_ad1346_admission_store_census`, `test_ad1343_seam_registry`);
- `test_ad1393_s1a` (`classify_cause`) and `test_ad628i` (the harness);
- the three census and architecture checks. The new module does not import the `runtime` fixture of `tests/fixtures/experience_shell.py`; `test_ad1270f_shutdown_grace.py` confirms its census.

Limit: other readers of `proactive.py` source (`test_ad1025b`, `test_ad1355`, `test_ad590`, `test_ad591`, `test_bf791_bf792`, `test_bf874`, `test_bf925_event_log_window`, `test_bf949`, `test_combo_a_ad576b`) are left to the broad gate.

## 6. Implementation

### Section 1: `src/probos/ward_room/messages.py`

**P-MS-1** (docstring)

SEARCH:
```python
        AD-614 and the agent can never respond, so they aren't actionable.
        """
```
REPLACE:
```python
        AD-614 and the agent can never respond, so they aren't actionable.

        BF-1048 (#2119): ``author_id`` and ``author_callsign`` are the
        thread's author; ``last_author_id`` and ``last_author_callsign`` are
        the unread post's (the thread's last post, or the thread when it has
        none), the author the WHERE clause tests.
        """
```

**P-MS-2** (SELECT)

SEARCH:
```python
            "SELECT t.id, t.channel_id, t.author_id, t.author_callsign, "
            "       t.title, t.body, t.created_at, lp.id "
            "FROM threads t "
```
REPLACE:
```python
            "SELECT t.id, t.channel_id, t.author_id, t.author_callsign, "
            "       t.title, t.body, t.created_at, lp.id, "
            # BF-1048 (#2119): the unread post's author, the one the WHERE clause below tests. posts.author_id and
            # posts.author_callsign are NOT NULL, so each falls back to the thread only when the thread has no post.
            "       COALESCE(lp.author_id, t.author_id), COALESCE(lp.author_callsign, t.author_callsign) "
            "FROM threads t "
```

**P-MS-3** (row)

SEARCH:
```python
                    # AD-1393 S1b (#1973): the unread post (the thread's last), "" when the thread has no post yet
                    "last_post_id": row[7] or "",
                })
```
REPLACE:
```python
                    # AD-1393 S1b (#1973): the unread post (the thread's last), "" when the thread has no post yet
                    "last_post_id": row[7] or "",
                    # BF-1048 (#2119): who wrote that post (the thread's author when it has none)
                    "last_author_id": row[8],
                    "last_author_callsign": row[9],
                })
```

### Section 2: `src/probos/proactive.py`

**P-PR-1** (bind once, after the dedup check)

SEARCH:
```python
                tid = dm["thread_id"]
                if tid in self._notified_dm_threads:
                    continue
```
REPLACE:
```python
                tid = dm["thread_id"]
                if tid in self._notified_dm_threads:
                    continue

                # BF-1048 (#2119): the notice is from the unread post's author (the thread's last post, or the thread
                # when it has none). dm["author_id"] is the thread's author, which is this agent when it opened the
                # thread itself.
                unread_author_id = dm["last_author_id"]
                unread_author_callsign = dm["last_author_callsign"]
```

**P-PR-2** (Captain check)

SEARCH:
```python
                # this check should switch to identity-based.
                author_callsign = (dm.get("author_callsign") or "").strip().lower()
                if author_callsign != "captain":
```
REPLACE:
```python
                # this check should switch to identity-based.
                author_callsign = (unread_author_callsign or "").strip().lower()
                if author_callsign != "captain":
```

**P-PR-3** (budget partner)

SEARCH:
```python
                        reason = self._dm_response_budget_exceeded(
                            agent.id, dm["author_id"], wr_config,
                        )
```
REPLACE:
```python
                        reason = self._dm_response_budget_exceeded(
                            agent.id, unread_author_id, wr_config,
                        )
```

**P-PR-4** (log line)

SEARCH:
```python
                                getattr(agent, 'callsign', agent.agent_type),
                                dm.get("author_callsign", dm["author_id"]),
                                reason,
```
REPLACE:
```python
                                getattr(agent, 'callsign', agent.agent_type),
                                unread_author_callsign or unread_author_id,
                                reason,
```

**P-PR-5** (pair key)

SEARCH:
```python
                # Canonical pair key -- A->B and B->A share the same counter.
                pair_key = ":".join(sorted([agent.id, dm["author_id"]]))
                self._dm_pair_counts.setdefault(pair_key, []).append(now)
```
REPLACE:
```python
                # Canonical pair key -- A->B and B->A share the same counter.
                pair_key = ":".join(sorted([agent.id, unread_author_id]))
                self._dm_pair_counts.setdefault(pair_key, []).append(now)
```

**P-PR-6** (event author)

SEARCH:
```python
                    "channel_id": dm["channel_id"],
                    "author_id": dm["author_id"],
                    "author_callsign": dm["author_callsign"],
```
REPLACE:
```python
                    "channel_id": dm["channel_id"],
                    "author_id": unread_author_id,
                    "author_callsign": unread_author_callsign,
```

### Section 3: `tests/test_unread_dms.py`

**P-TU-1**

SEARCH:
```python
                "thread_id": "t-001",
                "channel_id": "ch-dm",
                "author_id": "agent-aaa",
                "author_callsign": "Bones",
```
REPLACE:
```python
                "thread_id": "t-001",
                "channel_id": "ch-dm",
                "author_id": "agent-aaa",
                "author_callsign": "Bones",
                "last_author_id": "agent-aaa",  # BF-1048: no reply, so the thread's author
                "last_author_callsign": "Bones",
```

**P-TU-2**

SEARCH:
```python
                "thread_id": "t-001",  # already notified
                "channel_id": "ch-dm",
                "author_id": "agent-aaa",
                "author_callsign": "Bones",
```
REPLACE:
```python
                "thread_id": "t-001",  # already notified
                "channel_id": "ch-dm",
                "author_id": "agent-aaa",
                "author_callsign": "Bones",
                "last_author_id": "agent-aaa",  # BF-1048: no reply, so the thread's author
                "last_author_callsign": "Bones",
```

### Section 4: `tests/test_combo_c_ad575c_dm_self_ref.py`

**P-TC-1**

SEARCH:
```python
        "thread_id": "t-1",
        "channel_id": "ch-dm",
        "author_id": "captain",
        "author_callsign": "Captain",
```
REPLACE:
```python
        "thread_id": "t-1",
        "channel_id": "ch-dm",
        "author_id": "captain",
        "author_callsign": "Captain",
        "last_author_id": "captain",  # BF-1048: no reply, so the thread's author
        "last_author_callsign": "Captain",
```

**P-TC-2**

SEARCH:
```python
        "thread_id": "t-2",
        "channel_id": "ch-dm",
        "author_id": "captain",
        "author_callsign": "Captain",
```
REPLACE:
```python
        "thread_id": "t-2",
        "channel_id": "ch-dm",
        "author_id": "captain",
        "author_callsign": "Captain",
        "last_author_id": "captain",  # BF-1048: no reply, so the thread's author
        "last_author_callsign": "Captain",
```

**P-TC-3**

SEARCH:
```python
        "thread_id": "t-3",
        "channel_id": "ch-dm",
        "author_id": "captain",
        "author_callsign": "Captain",
```
REPLACE:
```python
        "thread_id": "t-3",
        "channel_id": "ch-dm",
        "author_id": "captain",
        "author_callsign": "Captain",
        "last_author_id": "captain",  # BF-1048: no reply, so the thread's author
        "last_author_callsign": "Captain",
```

### Section 5: the new test file

CREATE: `tests/test_bf1048_unread_dm_reroute_last_author.py`
```python
"""BF-1048 (#2119): a BF-082 unread-DM notice is from the unread post's author, not the thread's.

The real Ward Room, Ward Room router and ``ProactiveCognitiveLoop._check_unread_dms``, with the AD-628i crew harness
(Tucker is the agent whose unread DMs are checked; O'Brien and Forge are peers) and a fresh Ward Room per test. T1, T2
and T3 cross the seam end to end: the Ward Room's unread query, the reroute, the router's targeting and the intent bus;
T1 and T2 also read the dispatched intent as AD-1393's cycle record does (``classify_cause``).
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.cycle_cause import classify_cause
from probos.config import SystemConfig
from probos.proactive import ProactiveCognitiveLoop
from tests.test_ad628i_drill_due_checker import _crew


def _tucker(crew: SimpleNamespace) -> SimpleNamespace:
    """Tucker as the proactive loop sees an agent."""
    return SimpleNamespace(id=crew.tucker.id, agent_type=crew.tucker.agent_type, callsign="Tucker")


async def _reroute(crew: SimpleNamespace, loop: ProactiveCognitiveLoop) -> list[Any]:
    """Run Tucker's unread-DM check once; return the intents the real router dispatched."""
    crew.sent.clear()
    rt = SimpleNamespace(config=SystemConfig(), ward_room=crew.ward_room, ward_room_router=crew.router)
    await loop._check_unread_dms(_tucker(crew), rt)
    return list(crew.sent)


async def _peer_replied(crew: SimpleNamespace) -> tuple[Any, Any]:
    """Tucker opened a DM thread to Forge, and Forge replied last."""
    channel = await crew.ward_room.get_or_create_dm_channel(crew.tucker.id, crew.forge.id, "Tucker", "Forge")
    thread = await crew.ward_room.create_thread(
        channel_id=channel.id, author_id=crew.tucker.id, title="[DM to @Forge]", body="Can you check the relays?",
        author_callsign="Tucker",
    )
    post = await crew.ward_room.create_post(
        thread_id=thread.id, author_id=crew.forge.id, body="Relays checked.", author_callsign="Forge",
    )
    return thread, post


async def _captain_replied(crew: SimpleNamespace) -> tuple[Any, Any]:
    """Tucker opened a thread in its Captain DM channel, named as AD-485's writer names it; the Captain replied last."""
    channel = await crew.ward_room.create_channel(
        name=f"dm-captain-{crew.tucker.id[:8]}", channel_type="dm", created_by=crew.tucker.id,
        description="DM: Tucker -> Captain",
    )
    thread = await crew.ward_room.create_thread(
        channel_id=channel.id, author_id=crew.tucker.id, title="[DM to Captain from @Tucker]",
        body="The drill schedule is ready.", author_callsign="Tucker",
    )
    post = await crew.ward_room.create_post(
        thread_id=thread.id, author_id="captain", body="Send it over.", author_callsign="Captain",
    )
    return thread, post


async def test_a_peer_reply_in_a_thread_the_agent_opened_notifies_the_agent_from_the_peer(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    try:
        thread, post = await _peer_replied(crew)
        sent = await _reroute(crew, ProactiveCognitiveLoop())
    finally:
        await crew.ward_room.stop()
    assert [intent.target_agent_id for intent in sent] == [crew.tucker.id]
    params = sent[0].params
    assert (params["thread_id"], params["author_id"], params["author_callsign"]) == (thread.id, crew.forge.id, "Forge")
    assert (params["is_captain"], params["is_dm_channel"], params["trigger_post_id"]) == (False, True, post.id)
    assert sent[0].ttl_seconds == 30.0
    cause = classify_cause(sent[0])
    assert (cause.cause, cause.sub_kind, cause.trigger_post_id, cause.trigger_author_id) == (
        "priority", "crew_dm", post.id, crew.forge.id,
    )


async def test_a_captain_reply_in_a_thread_the_agent_opened_notifies_the_agent_as_from_the_captain(
    tmp_path: Path,
) -> None:
    crew = await _crew(tmp_path)
    try:
        thread, post = await _captain_replied(crew)
        sent = await _reroute(crew, ProactiveCognitiveLoop())
    finally:
        await crew.ward_room.stop()
    assert [intent.target_agent_id for intent in sent] == [crew.tucker.id]
    params = sent[0].params
    assert (params["thread_id"], params["author_id"], params["author_callsign"]) == (thread.id, "captain", "Captain")
    assert (params["is_captain"], params["trigger_post_id"]) == (True, post.id)
    assert sent[0].ttl_seconds == 120.0
    cause = classify_cause(sent[0])
    assert (cause.cause, cause.sub_kind, cause.trigger_author_id) == ("priority", "captain", "captain")


async def test_a_thread_with_no_reply_is_still_from_the_peer_who_opened_it(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    try:
        channel = await crew.ward_room.get_or_create_dm_channel(crew.tucker.id, crew.obrien.id, "Tucker", "O'Brien")
        thread = await crew.ward_room.create_thread(
            channel_id=channel.id, author_id=crew.obrien.id, title="[DM to @Tucker]", body="Drill at 0900?",
            author_callsign="O'Brien",
        )
        [row] = await crew.ward_room.get_unread_dms(crew.tucker.id, limit=10)
        sent = await _reroute(crew, ProactiveCognitiveLoop())
    finally:
        await crew.ward_room.stop()
    assert (row["author_id"], row["last_author_id"], row["last_author_callsign"], row["last_post_id"]) == (
        crew.obrien.id, crew.obrien.id, "O'Brien", "",
    )
    assert [intent.target_agent_id for intent in sent] == [crew.tucker.id]
    params = sent[0].params
    assert (
        params["thread_id"], params["author_id"], params["author_callsign"], params["is_captain"],
        params["trigger_post_id"],
    ) == (thread.id, crew.obrien.id, "O'Brien", False, "")


async def test_the_unread_row_keeps_the_threads_author_and_adds_the_last_posts(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    try:
        thread, post = await _peer_replied(crew)
        rows_tucker = await crew.ward_room.get_unread_dms(crew.tucker.id, limit=10)
        rows_forge = await crew.ward_room.get_unread_dms(crew.forge.id, limit=10)
    finally:
        await crew.ward_room.stop()
    assert [
        (r["thread_id"], r["author_id"], r["author_callsign"], r["last_author_id"], r["last_author_callsign"],
         r["last_post_id"])
        for r in rows_tucker
    ] == [(thread.id, crew.tucker.id, "Tucker", crew.forge.id, "Forge", post.id)]
    assert rows_forge == []


async def test_a_captain_reply_is_routed_when_the_agents_dm_budget_is_spent(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    loop = ProactiveCognitiveLoop()
    config = SystemConfig().ward_room
    loop._dm_response_counts[crew.tucker.id] = [time.monotonic()] * config.dm_response_budget
    # premise: this budget holds back a reply that is not the Captain's
    assert (loop._dm_response_budget_exceeded(crew.tucker.id, crew.forge.id, config) or "").startswith("agent_budget")
    try:
        await _captain_replied(crew)
        sent = await _reroute(crew, loop)
    finally:
        await crew.ward_room.stop()
    assert [(intent.target_agent_id, intent.params["is_captain"]) for intent in sent] == [(crew.tucker.id, True)]


async def test_a_peer_reply_charges_the_agent_and_the_real_pair(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    loop = ProactiveCognitiveLoop()
    try:
        await _peer_replied(crew)
        sent = await _reroute(crew, loop)
    finally:
        await crew.ward_room.stop()
    assert len(sent) == 1
    assert list(loop._dm_pair_counts) == [":".join(sorted([crew.tucker.id, crew.forge.id]))]
    assert len(loop._dm_response_counts[crew.tucker.id]) == 1


async def test_a_peer_reply_over_the_pair_budget_is_held_back_and_the_log_names_the_peer(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.proactive")
    crew = await _crew(tmp_path)
    loop = ProactiveCognitiveLoop()
    pair_budget = SystemConfig().ward_room.dm_pair_exchange_budget
    try:
        thread, _ = await _peer_replied(crew)
        loop._dm_pair_counts[":".join(sorted([crew.tucker.id, crew.forge.id]))] = [time.monotonic()] * pair_budget
        sent = await _reroute(crew, loop)
    finally:
        await crew.ward_room.stop()
    assert sent == []
    assert thread.id not in loop._notified_dm_threads  # retried once the window passes, as BF-257 intends
    messages = [record.getMessage() for record in caplog.records if record.name == "probos.proactive"]
    assert any("BF-257: Tucker DM response to @Forge throttled (pair_budget" in m for m in messages), messages


async def test_a_silent_agent_is_told_of_a_captain_reply_again_only_after_the_hourly_reset(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    loop = ProactiveCognitiveLoop()
    try:
        thread, _ = await _captain_replied(crew)
        first = await _reroute(crew, loop)
        again = await _reroute(crew, loop)
        loop._notified_dm_threads_reset = time.monotonic() - 3601  # an hour has passed
        after_reset = await _reroute(crew, loop)
    finally:
        await crew.ward_room.stop()
    assert [(intent.target_agent_id, intent.params["is_captain"]) for intent in first] == [(crew.tucker.id, True)]
    assert again == []
    assert [(intent.target_agent_id, intent.params["thread_id"]) for intent in after_reset] == [
        (crew.tucker.id, thread.id),
    ]
```

### Section 6: `PROGRESS.md`

**P-1** (directly under the title line, which occurs once)

SEARCH:
```markdown
# ProbOS Progress
```
REPLACE:
```markdown
# ProbOS Progress

**BF-1048 (2026-12-09), #2119 -- a BF-082 unread-DM notice is from the unread post's author: an agent that opened a DM thread is told of the reply (not the peer), and a Captain reply reaches it as the Captain's.**
- **Cause.** `get_unread_dms` tested the last post's author but returned only the thread's, and the BF-082 reroute used that as the notice's author. When the unread agent had opened the thread itself, a peer's last reply went to the peer about its own post, labelled as the agent's, and a Captain's last reply in its Captain DM channel reached no one. Either way the agent's BF-257 budget was charged under the self-pair and the thread was not retried until the next hourly reset (at most an hour). Probe of 2026-12-09 (C1 to C3 on #2119).
- **Change.** `get_unread_dms` also returns `last_author_id` and `last_author_callsign` (the last post's author, or the thread's when it has no post); `author_id` still means the thread's author. The reroute reads the new keys for the Captain exemption, the BF-257 partner, its log line, the pair key and the notice's author.
- **The crew sees.** A Captain reply in a thread an agent opened reaches it as a Captain notice (120 s, Captain priority, BF-257 exempt, the round counter reset). While the agent stays silent and the thread is one of its two newest unread, the notice comes again after each hourly reset, as for a Captain-opened thread. A peer's reply reaches the agent, not the peer.
- **Baseline break (AD-1393, #1973).** From this merge, rerouted `crew_dm` cycles move from the peer to the agent, and Captain replies in agent-opened threads add `priority/captain` cycles. Before it, a rerouted notice's `trigger_author_id` is the thread's author; take the trigger post's author from `cycle_posts`.
- Tests `tests/test_bf1048_unread_dm_reroute_last_author.py` (8). Contract `prompts/bf-1048-unread-dm-reroute-last-author.md`.
```

### Section 7: `DECISIONS.md`

**D-1** (directly under the Era V heading; the SEARCH is the ASCII part of the heading line, which occurs once)

SEARCH:
```markdown
Civilization (Phases 31-36)
```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1048 -- an unread-DM notice is from the unread post's author (2026-12-09, #2119)

- **Who the notice is from.** The author of the post that makes the thread unread (the thread's last post, or the thread when it has none), which is the author `get_unread_dms`'s WHERE clause already tested, and what AD-574 designed the reroute to catch. New keys `last_author_id` and `last_author_callsign` sit beside `last_post_id`; `author_id` keeps meaning the thread's author for the `unread_dms` query op. Rejected: redefining `author_id` (changes the query op's meaning); routing as `ward_room_post_created` (the reply would nest under the post).
- **What follows from the router.** A Captain reply is a Captain event (120 s TTL, Captain priority, the BF-257 exemption, the round counter reset), as the real-time event of the same post already is. A silent agent is reminded about hourly per thread (the BF-082 dedup), at most two threads per check; AD-614 and BF-164 bound an agent that keeps posting, not a silent one.
- **Kept.** The BF-257 Captain check stays callsign-based. AD-575c's `self_referenced` still reads the thread body; no reader carries it past the router (#2116 Part AF).
- **Baseline.** This merge is a break in AD-1393's attention-budget baseline (#1973).
```

After P-1 and D-1, regenerate the AD/BF ledger pair with `scripts/gen_ad_ledger.py` (not a block).

## 7. Mutation table

Each mutant is applied to the post-build source alone, then the new file is run.

| # | Mutant | Killed by |
|---|---|---|
| M1 | P-MS-2: `COALESCE(lp.author_id, t.author_id)` replaced by `t.author_id` (the defect) | T1, T2, T4 |
| M2 | P-MS-2: `COALESCE(lp.author_id, t.author_id)` replaced by `lp.author_id` | T3 |
| M3 | P-MS-2: `COALESCE(lp.author_callsign, t.author_callsign)` replaced by `t.author_callsign` | T1, T2, T4, T5 |
| M4 | P-MS-2: `COALESCE(lp.author_callsign, t.author_callsign)` replaced by `lp.author_callsign` | T3 |
| M5 | P-MS-3: `row[8]` and `row[9]` swapped | T1, T4 |
| M6 | P-PR-2: Captain check reads `dm.get("author_callsign")` | T5 |
| M7 | P-PR-3: budget partner `dm["author_id"]` | T7 |
| M8 | P-PR-4: log reads `dm.get("author_callsign", dm["author_id"])` | T7 |
| M9 | P-PR-5: pair key uses `dm["author_id"]` | T6 |
| M10 | P-PR-6: event `author_id` = `dm["author_id"]` | T1, T2 |
| M11 | P-PR-6: event `author_callsign` = `dm["author_callsign"]` | T1, T2 |
| M12 | P-PR-1: `unread_author_callsign = dm["author_callsign"]` (the callsign binding) | T1, T2, T5 |

## 8. What This Does NOT Change

- The router, the intent bus, BF-257's windows and budgets, the hourly dedup, `limit=2`, AD-614, BF-164, AD-623.
- `author_id`, `author_callsign`, `title`, `body` and `last_post_id` of the row; the `unread_dms` query op's code.
- AD-575c's `self_referenced` (thread body); the real-time `ward_room_post_created` path; DM channel naming.
- No schema change (SELECT only), no setting, no new dependency (licence posture unchanged).
- Architecture: no new class, method, connection, task or cross-layer import. `ProactiveCognitiveLoop` and `MessageStore` are baselined with triggers `lines` and `methods` already (`architecture-baseline.yaml:870-873`, `:1010-1013`). Only identity and triggers are compared (`check_architecture_principles.py:256-259`). Lines added to existing methods change no trigger. No method is added (the limit is 15, `:188`).

## 9. Acceptance Criteria

1. Section 6 applies byte for byte at `690250a6`, and every `.py` file parses.
2. The focused check (section 5) passes, including T1 to T8.
3. M1 to M12 are each killed by the test named in section 7.
4. One broad gate with a receipt (the orchestrator's).
5. After the merge, the live check in section 12 holds.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Properties for the Diff Reviewer:**
1. All five reads of the author inside `_check_unread_dms` use `unread_author_id` and `unread_author_callsign`. No `dm["author_id"]` or `dm.get("author_callsign"...)` read remains in that function.
2. The binding comes after the dedup `continue`. In `_check_unread_dms`, the first `BF-257` still precedes a `continue` that precedes `_notified_dm_threads.add` (`test_bf257:189-207`).
3. `get_unread_dms` keeps `author_id` and `author_callsign` as the thread's. The new columns use exactly the expression the WHERE clause tests.
4. The reads are strict: there is no default that would restore the thread author.
5. No test asserts behaviour that is the defect. The stub updates only add keys.
6. The new test module does not import `tests/fixtures/experience_shell.py`.

**PR body:**
```
Refs #2119

BF-1048: the BF-082 unread-DM reroute now names the author of the post that made the thread unread (new get_unread_dms keys last_author_id and last_author_callsign; author_id still means the thread's author). An agent that opened a DM thread is now told of a peer's reply (instead of the peer being told about its own post) and of a Captain reply (as a Captain notice: 120 s, Captain priority, BF-257 exempt), and the BF-257 budget charges the real pair. A silent agent is reminded about hourly per thread, as for a Captain-opened thread. This merge is a break in AD-1393's attention-budget baseline (#1973).
```

**Tracking:** `PROGRESS.md` (P-1), `DECISIONS.md` (D-1), and the AD/BF ledger pair regenerated.

## 10. Verified Against Codebase (2026-12-09, base `690250a6`; line numbers are the base's)

- `src/probos/ward_room/messages.py`:
  - `get_unread_dms` `:904`; docstring 905-914 (AD-574 907-909, BF-164 911-913).
  - exchange filter 919-927; SELECT 929-951 (`lp.id` `:931`, last-post join 940-944, archived `:947`, WHERE `:948`, ORDER `:950`).
  - row 956-966 (`author_id` `:959`, `author_callsign` `:960`, `last_post_id` `:965`).
- `src/probos/ward_room/models.py`: threads `author_id` NOT NULL `:109`, `author_callsign` NOT NULL DEFAULT '' `:120`; posts `:129`, `:137`. Search `ALTER TABLE (posts|threads)`: only threads columns are added (`service.py:118`, `:122`, `:127`).
- `src/probos/ward_room/service.py:541-543` (delegates `get_unread_dms`); `create_channel` `:308-312`; `create_thread` `:424`; `create_post` `:481`.
- `src/probos/ward_room/channels.py`: `dm_channel_name` 21-30; `captain_dm_channel_name` 33-35; `create_channel` 183-216 (credibility default 0.5 `:206`).
- `src/probos/proactive.py`:
  - `logger` `:70`; dedup and budget state 790, 794-796; `_run_cycle` call 1187-1191.
  - `_check_unread_dms` `:1263`: hourly reset 1268-1271, `limit=2` 1276-1278, dedup 1283-1286.
  - BF-257 comment 1288-1293, check 1294-1295, partner 1300-1302, log 1304-1309, `continue` `:1312`, add `:1314`, charge `:1318`, pair 1319-1321.
  - event 1324-1331, S1b `post_id` 1332-1335, AD-575c 1336-1344, `route_event` 1345-1347, BF-082 log 1349-1354, `except` 1355-1359.
  - `_dm_response_budget_exceeded` 1361-1389.
  - AD-485 Captain DM writer 5093-5121; AD-453 crew DM writer 5158-5170.
- `src/probos/ward_room_router.py`:
  - `route_event` `:425`; stopping `:438`; author 456-458; Captain reset 462-472; depth cap 504-514; targeting 517-529; AD-623 541-565; context 570-602.
  - BF-173 615-622; BF-188 624-629, 640-654; `trigger_post_id` 687-690; direct target 694-697; stop and shadow 699-706; AD-614 708-726.
  - params 751-771 (`author_id` `:759`, `author_callsign` `:760`, `is_captain` `:762`, TTL `:770`); BF-815 807-812; round increment 833-834.
  - `find_targets` DM 1037-1046; `find_targets_for_agent` `:1050`, DM 1073-1086.
- `src/probos/cognitive/cycle_cause.py` 112-123, 143; `src/probos/cognitive/journal.py` 187-204 (`cycle_causes`), 215-223 (`cycle_posts`).
- `src/probos/cognitive/cognitive_agent.py` 4241-4246, 4733-4736, 6289, 6456, 6470, 11478-11484.
- `src/probos/cognitive/sub_tasks/query.py` 128-142, 467.
- `src/probos/routers/wardroom.py` 339-345; `ui/src/components/wardroom/WardRoomThreadDetail.tsx` 97-105, 171-174.
- Config: `src/probos/config_models/crew.py` 324-330; `config/system.yaml` 911-917, 1031-1032; `src/probos/startup/communication.py:512`, `:721` (`ward_room.db`, `cognitive_journal.db`).
- AD-574 design: `prompts/archive/ad-574-dm-reply-agent-notification.md:23`, `:29`, `:154-163`.
- Tests read:
  - `test_unread_dms.py` 135-211; `test_combo_c_ad575c_dm_self_ref.py` 1-111; `test_bf257_dm_receive_rate_limiter.py` 1-40, 150-208; `test_bf164_stale_unread_dm.py` 58-92.
  - `test_ward_room_dms.py` 299-387; `test_ad1393_s1b_cycle_posts.py` 1-60, 475-520; `test_ad628i_drill_due_checker.py` 143-233; `test_ad1270f_shutdown_grace.py:887-951`.
- Architecture: `scripts/check_architecture_principles.py` `:188`, 256-259, 560-569; `docs/development/architecture-baseline.yaml` 870-873, 1010-1013, 1019-1022, 1037-1040.
- Trackers: `PROGRESS.md:1`; `DECISIONS.md:11`; each anchor counted once (searches `# ProbOS Progress` and `Civilization \(Phases 31-36\)`).
- Every SEARCH in section 6 was counted once in its file at base (search of the distinctive line of each block, src: one hit each).

## 11. Absence Verified (2026-12-09)

- **A1. CLAIM:** none of the new names exists.
  - RUN: ripgrep `unread_author_id|unread_author_callsign|last_author_id|last_author_callsign` over the repository; glob `tests/test_bf1048*`, `prompts/bf-1048*`.
  - FOUND: only `prompts/issue-2119.md`; no file matches the globs.
  - HOLDS: yes.
- **A2. CLAIM:** `get_unread_dms` has one producer and two callers.
  - RUN: ripgrep `get_unread_dms|_check_unread_dms` over `src`.
  - FOUND: `messages.py:904` (producer), `service.py:541-543` (delegate), `proactive.py:1276`, `query.py:141`.
  - HOLDS: yes.
- **A3. CLAIM:** nothing reads `self_referenced`.
  - RUN: ripgrep `self_referenced` over `src/probos`.
  - FOUND: `proactive.py:1344` (write only).
  - HOLDS: yes.
- **A4. CLAIM:** the BF-257 counters and the dedup set are written only by the reroute.
  - RUN: ripgrep `_dm_pair_counts|_dm_response_counts|_notified_dm_threads` over `src`.
  - FOUND: `proactive.py` only (790-796, 1269-1321, 1376-1387).
  - HOLDS: yes.
- **A5. CLAIM:** no chain requests the `unread_dms` op.
  - RUN: ripgrep `unread_dms` over `config` and `src`.
  - FOUND: `config`: none. `src`: the reroute, the producer and the op registry (`query.py:128-142`, `:467`).
  - HOLDS: yes.
- **A6. CLAIM:** the stubbed rows that reach the reroute's reads are the four in section 4.
  - RUN: ripgrep `get_unread_dms|_check_unread_dms` over `tests`.
  - FOUND: stubs at `test_unread_dms.py:152` (reaches the reads), `:194` (stops at dedup), `test_combo_c:13` (three rows, reach the reads) and `test_ad632b:69` (query op only). The rest are real stores, monkeypatches or source scans.
  - HOLDS: yes.
- **A7. CLAIM:** no test pins the old read text.
  - RUN: ripgrep `dm\[|dm\.get\(|pair_key` over `tests`.
  - FOUND: `test_bf257:120-125` (its own pair keys), plus unrelated files.
  - HOLDS: yes.
- **A8. CLAIM:** no listed reference project covers this.
  - RUN: ripgrep `-i unread|read receipt|chat|messag` over `docs/research/reference-projects.md`.
  - FOUND: none.
  - HOLDS: yes.
- **Not run (bridge limits):** the architecture script, the AD ceiling (no allocation), and any live database query.

## 12. Check again at build time

- **Anchors.**
  - `messages.py`: 911-914, 930-932, 964-966.
  - `proactive.py`: 1284-1286, 1293-1295, 1300-1302, 1306-1308, 1319-1321, 1326-1328.
  - `test_unread_dms.py`: 154-157, 196-199.
  - `test_combo_c`: 53-56, 75-78, 95-98.
  - If BF-1036 slice 2 lands first and touches any of these files, re-anchor. Its files are the skill-correction validator and approval, none of these.
- **Tracker anchors:** each occurs once. Keep each file's own line endings.
- **Live check (the Captain, after the merge; data under `%LOCALAPPDATA%\ProbOS\data`, never `d:\ProbOS\data`):**
  1. **Before deploy, list the stuck threads.** Run this read-only (`sqlite3 -readonly ward_room.db`):
     ```sql
     SELECT t.id, c.name, t.author_callsign AS opened_by, lp.author_callsign AS last_by,
            datetime(lp.created_at,'unixepoch')
     FROM threads t JOIN channels c ON c.id = t.channel_id
     JOIN posts lp ON lp.rowid = (SELECT p3.rowid FROM posts p3 WHERE p3.thread_id = t.id AND p3.deleted = 0
                                  ORDER BY p3.created_at DESC, p3.rowid DESC LIMIT 1)
     WHERE c.channel_type = 'dm' AND (t.archived = 0 OR t.archived IS NULL) AND t.author_id != 'captain'
       AND lp.author_id != t.author_id;
     ```
     Each row is a thread its opener should be told about. Rows that are old, or not among the opener's two newest unread threads, wait their turn (the `limit=2` rule). Archive any the Captain does not want answered.
  2. **Before deploy, count the misroutes** in `cognitive_journal.db` (read-only):
     ```sql
     SELECT c.agent_id, c.trigger_thread_id, datetime(c.started_at,'unixepoch')
     FROM cycle_causes c JOIN cycle_posts p ON p.post_id = c.trigger_post_id
     WHERE c.sub_kind = 'crew_dm' AND p.author_id = c.agent_id;
     ```
     These are agents told about their own post.
  3. **Deploy and restart.** Within the first proactive interval (120 s, staggered):
     - `probos.log` shows `BF-082: <A> has N unread DMs, notified` for the openers from step 1;
     - the Ward Room shows A's reply in those threads;
     - `cycle_causes` gains rows for A with `trigger_thread_id` set to the thread, and `priority/captain` (with `trigger_author_id` `captain`) for Captain replies, or `priority/crew_dm` with the peer for peer replies.
  4. **New case.** In the Ward Room, open a thread whose title starts `[DM to Captain from @...]` and reply as the Captain. If the agent answers in real time, the reroute is not needed. To exercise the reroute itself, reply while the agent is under a Captain stop (AD-1343), then lift the stop: the next cycle tells the agent "The Captain posted the above."
  5. **After deploy,** the query in step 2 returns no row dated after the merge.
  6. **If A is still not told:**
     - No BF-082 line for A: A is not eligible, the thread is not among A's two newest, A has 15 or more posts in the thread (BF-164), or the thread is archived.
     - A BF-082 line but no cycle row: look for `AD-623: DM thread ... converged`, `BF-815: ward room dispatch to ... was not admitted`, `BF-257: ... throttled` (peer only), a stop notice, or a BF-173 round cap (DEBUG).
     - The next attempt comes after the next hourly reset, within an hour.

## 13. Prior Art and Blind Spots

- **Internal, absorbed:**
  - AD-574 (archive `:23`, `:29`; its design SQL already carried `last_author`, `:154-163`).
  - BF-082, BF-164, BF-257, and AD-1393 S1b (`last_post_id`).
- **External:** none searched. This is ProbOS plumbing with no outside analogue. `reference-projects.md` was checked on 2026-12-09: no relevant project, none overdue examined, no rows to update.
- **Blind spots** (residual; this repair does not change them):
  - A Captain post with an empty callsign (API, `wardroom.py:339-345`) misses the BF-257 exemption, while the router treats it as the Captain's.
  - A Captain reply in an agent-to-agent DM notifies both participants, as its real-time event did, and the thread-keyed dedup lets the first check claim it.
  - Burst at the first boot: at most two notices per agent in its first check, possibly about old replies.
  - The reroute charges the budget and deduplicates even when the router drops the notice (AD-623, BF-173, a stop): BF-082's own design.
- **Considered, deferred:** an age limit for reroute notices; an identity-based Captain check.
- **#2116 Part AF (proposed text):** "AD-575c's `self_referenced` is written by the BF-082 reroute (`proactive.py:1344`) and read by nothing: `_route_to_agents` builds the notice's params from a fixed key list (`ward_room_router.py:753-765`) that does not carry it. Decide: carry it to the notice and test the unread post's body, or remove it and its three tests (`tests/test_combo_c_ad575c_dm_self_ref.py`)."
