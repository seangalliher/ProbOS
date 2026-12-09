# BF-1048 (#2119): a BF-082 unread-DM notice is from the unread post's author, not the thread's

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-09 -- read-only consult (b1048), to be saved by the orchestrator
**Status:** Ready to build from main `690250a6`. Re-check the anchors in section 12 at build time.
**Revised by:** orchestrator (Copilot), 2026-12-09 22:13Z, before review round 1: section 5's new-file heading reads as the oracle expects; section 6 also applies byte for byte at `d9ef9caf` (the build base, after the merges that followed `690250a6`; the oracle applied every edit and block there); prose made as narrow as what a probe or a search of the base shows: the stub count (5, not 6), the Captain-reply case (the agent's Captain DM channel, which is what C3 probed), "for an hour" (until the next hourly reset) and the bound on notices (two threads per check, not per hour); no design change.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-09 -- amendment for BF-1048 review round 1: F1 (the stop/lift live check) and F2 (no one-hour deadline) fixed in the prose; S (a System notice as the last post of a DM thread) fixed in code, the last-post join skips author `system` (P-MS-4); E (a Captain post with no callsign) fixed in code, the BF-257 exemption also accepts the author id `captain` (P-PR-2); tests T9 to T13 and mutants M13 to M15 added; the follow-ups go to #2116 Part AF.
**Revised by:** orchestrator (Copilot), 2026-12-09 -- sweep of that amendment before review round 2, no design change: PROGRESS.md, DECISIONS.md and section 8 say what the base did and what the last-post join now skips (the first wording, that a System notice "could hide the reply", was loose); property 8 names only what the added id branch exempts; AF4 is probed, not read (the real router, `route_event` called directly: one intent to the first participant, from System, TTL 30); the anchors of section 10 and A11 are the repaired candidate's; the test module's docstring says T11 has no reply.
**Revised by:** orchestrator (Copilot), 2026-12-09 -- repair of review round 2 (F3), no design change: the router's System notices are not "once per thread and cap or stop" (its in-memory notice set is empty at each start and is cleared when a cap notice leaves it holding more than 500 keys), so section 1 says that; the sentence on T5 says it is no mutant's named killer; the line of the `self_referenced` write in AF1 is `proactive.py:1352`.
**Number:** BF-1048 (#2119), already allocated. This contract allocates no number.
**Dependencies:** AD-1393 S1 (#1973, PR #2120, merged `690250a6`). BF-1036 slice 2 touches none of these files (section 12).
**Estimated tests:** 13 new functions in `tests/test_bf1048_unread_dm_reroute_last_author.py`; 5 row stubs updated in 2 existing files (2 in `tests/test_unread_dms.py`, 3 in `tests/test_combo_c_ad575c_dm_self_ref.py`).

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
- the thread is deduplicated until the reroute's dedup set is next cleared, at the first unread-DM check (of any agent) more than 3600 s after the previous clear, with no delivery deadline (`:1314`, reset `:1268-1271`; the clock starts when the loop is constructed, `:794`);
- A's BF-257 budget is charged (`:1318`) under the self-pair `A:A` (`:1320`);
- a Captain reply loses the BF-257 exemption.

The receiving agent's prompt is mislabelled too: "private direct message conversation with @A" (`cognitive_agent.py:4244-4246`), "A posted the above." (`:11478-11484`), and Captain priority is lost (`:4736`).

The probe of 2026-12-09 (#2119) found: C1 notified A (the control); C2 notified Forge with `author_id` A; C3 dispatched no intent.

Found in review round 1 (probes of 2026-12-09, `prompts/probe-b1048-*.py`):
- **S. A System notice as the last post.** The router posts System notices into DM threads in normal operation (author_id `system`, callsign "System"): BF-200 cap notices (`ward_room_router.py:304-309`) and AD-1343 stop notices (`:324-329`). The router remembers each notice's key (thread, and cap or stop) in an in-memory set (`:130`) that is empty at each start and is cleared when a cap notice leaves it holding more than 500 keys (`:274-275`), so a thread can hold more than one notice of a kind. `get_unread_dms` took such a notice as the unread post for each participant (BF-164 aside). On the base the notice then came from the thread's author; with this slice's first build it came from the System (TTL 30, not a Captain event), so a Captain reply followed by a stop notice reached the agent as a System notice, and in an agent-to-agent thread the router's DM targeting picked the first participant in registry order. The codebase already treats these posts as no reply (`tools/message_receipts_tool.py:69`, `:296`).
- **E. A Captain post with no callsign.** BF-257's exemption reads the callsign; the router reads the id (`ward_room_router.py:457`). An API client's Captain post can have an empty callsign (`routers/wardroom.py:339-345`). Once the notice's callsign is the post's, such a reply was throttled where the base, reading a Captain-opened thread's callsign, exempted it.

## 2. Solution

1. `get_unread_dms` also returns `last_author_id = COALESCE(lp.author_id, t.author_id)` and `last_author_callsign = COALESCE(lp.author_callsign, t.author_callsign)`, as `row[8]` and `row[9]`. Both posts columns are `NOT NULL` (`models.py:129`, `:137`), so each falls back to the thread only when the last-post join takes no post, exactly as the WHERE clause does. `author_id` keeps meaning the thread's author.
2. The last-post join skips posts by author `system` (P-MS-4). The WHERE clause, the ORDER BY, `last_post_id` and both new columns read that join, so a System notice neither makes a thread unread, nor orders it, nor names the notice's author: the post before it does, or the thread when no other post is left.
3. The reroute binds `unread_author_id` and `unread_author_callsign` once per row, after its dedup check, and reads them at all five places. `title`, `body`, `post_id` and `self_referenced` are unchanged.
4. BF-257's Captain exemption keeps its callsign test and also accepts `unread_author_id == "captain"`, the router's own test of the Captain (`ward_room_router.py:457`).

Heavier designs rejected:
- **Redefine `author_id`:** it changes what the `unread_dms` query op means (`sub_tasks/query.py:141`).
- **Route as `ward_room_post_created`:** the reply would nest under the post, which S1b kept out (`proactive.py:1332-1333`).
- **An identity-only Captain check** (dropping the callsign test): a change to BF-257, outside this repair. The repair only adds the id the router already uses.
- **For S, take the thread's author when the unread post is the System's:** it restores the base only where the thread's author is the Captain; a Captain reply in an agent-opened thread would still be hidden behind the notice.
- **For S, skip System posts in the reroute:** the row cannot recover the post before the notice; only the store can pick it.

## 3. Decisions

- **D1.** A reroute notice is from the author of the post that makes the thread unread: the thread's last post that is not a System notice (author `system`), or the thread when it has no such post. A System notice is not a turn of the conversation (as `tools/message_receipts_tool.py:69` already holds).
- **D2.** Strict reads (`dm["last_author_id"]`). The only producer is `MessageStore.get_unread_dms` (`WardRoomService` delegates to it, `service.py:541-543`). A default would silently restore the defect for any row that lacks the keys.
- **D3.** Everything the router does follows from the author:
  - a Captain reply is a Captain event (120 s, Captain priority, the BF-257 exemption, the round reset), as its real-time event is;
  - a silent agent is offered a thread at most once between two clears of the reroute's dedup set (a clear happens at the first check more than 3600 s after the previous one; there is no deadline), and at most two threads per check;
  - AD-614 and BF-164 bound an agent that keeps posting, not a silent one.
- **D4. Unchanged:** the BF-257 callsign test (the repair adds the router's id test beside it), the AD-575c body check, the BF-082 dedup and its reset, `limit=2`, and the router.

## 4. Consumers

| Consumer | file:line at base | After |
|---|---|---|
| BF-082 reroute | `proactive.py:1283-1347` | reads the two new keys |
| `unread_dms` query op | `cognitive/sub_tasks/query.py:128-142`, `:467` | `author_id` is still the thread's; two more keys; a System notice no longer makes a thread unread or sets `last_post_id` |
| Router author, targeting and TTL | `ward_room_router.py:456-472`, `:517-529`, `:702`, `:759-770`, `:1037-1046`, `:1073-1086` | unchanged code; receives the true author |
| Agent prompt and priority | `cognitive_agent.py:4244-4246`, `:4736`, `:6289`, `:6456`, `:6470`, `:11478-11484` | unchanged code; sees the true author |
| AD-1393 cycle record | `cycle_cause.py:112-123`, `:143`; `journal.py:187-204` | `trigger_author_id` is the unread post's author; the trigger post is not a System notice |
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
| T8 | `test_a_silent_agent_is_told_of_a_captain_reply_again_only_after_the_hourly_reset` | one intent, then none, then one once the reset clock is more than 3600 s old | reroute and router |
| T9 | `test_a_system_notice_after_a_captain_reply_leaves_the_notice_from_the_captain` | the router's BF-200 notice follows the Captain reply in Tucker's Captain DM thread; one intent, to Tucker; `author_id` "captain", "Captain", `is_captain` True, `trigger_post_id` the reply, TTL 120 | **end to end** |
| T10 | `test_a_system_notice_after_a_peer_reply_is_unread_only_for_the_agent_the_peer_answered` | Tucker's row: last author Forge, `last_post_id` the reply; Forge's list is empty; one intent, to Tucker from Forge, the reply as trigger | **end to end** |
| T11 | `test_a_captain_thread_whose_only_post_is_a_system_notice_is_from_the_captain` | the row's last author is "captain", "Captain", `last_post_id` ""; one intent to Tucker, `is_captain` True, `trigger_post_id` "", TTL 120 | **end to end** |
| T12 | `test_a_captain_reply_without_a_callsign_is_routed_when_the_agents_dm_budget_is_spent` | premise: the spent budget throttles without the exemption; one intent to Tucker, `is_captain` True, the reply as trigger, TTL 120 | reroute and router |
| T13 | `test_a_peer_reply_in_a_thread_the_captain_opened_is_held_by_the_agents_dm_budget` | no intent; the thread is not deduplicated; the log names `@Forge` with `agent_budget` | reroute |

**Focused check.**
```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1048_unread_dm_reroute_last_author.py tests/test_unread_dms.py tests/test_combo_c_ad575c_dm_self_ref.py tests/test_bf257_dm_receive_rate_limiter.py tests/test_bf156_dm_delivery.py tests/test_bf164_stale_unread_dm.py tests/test_ward_room_dms.py tests/test_ad1393_s1b_cycle_posts.py tests/test_ad1393_s1a_cycle_causes.py tests/test_ad632b_query_handler.py tests/test_ad1229_message_receipts_e2e.py tests/test_bf903_ward_room_scope.py tests/test_proactive.py tests/test_ad1343_stop_crossing.py tests/test_ad1346_admission_shadow_routing.py tests/test_ad636_llm_priority_scheduling.py tests/test_ad628i_drill_due_checker.py tests/test_ad614_dm_conversation_termination.py tests/test_bf163_dm_send_flood.py tests/test_ad1343_seam_registry.py tests/test_ad1346_admission_store_census.py tests/test_ad1270f_shutdown_grace.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1256_store_registry.py -q -n 0
```

How the set was built:
- a search of `tests/` for `get_unread_dms|_check_unread_dms` (15 files at the base: 14 test modules and the fixture `tests/fixtures/ad1343_seam_registry.py`, whose census `test_ad1343_seam_registry.py` runs; with the new module, 16);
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
        the unread post's: the thread's last post that is not a System notice
        (author_id 'system'), or the thread when it has no such post. That is
        the author the WHERE clause tests, so a System notice neither makes a
        thread unread nor names its author.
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
            # posts.author_callsign are NOT NULL, so each falls back to the thread only when the last-post join below
            # takes no post (the thread has none, or only deleted posts and System notices).
            "       COALESCE(lp.author_id, t.author_id), COALESCE(lp.author_callsign, t.author_callsign) "
            "FROM threads t "
```

**P-MS-4** (the last-post join skips System notices; in the file it sits between P-MS-2 and P-MS-3)

SEARCH:
```python
            "LEFT JOIN posts lp ON lp.rowid = ("
            "    SELECT p3.rowid FROM posts p3"
            "    WHERE p3.thread_id = t.id AND p3.deleted = 0"
            "    ORDER BY p3.created_at DESC, p3.rowid DESC LIMIT 1"
            ") "
```
REPLACE:
```python
            "LEFT JOIN posts lp ON lp.rowid = ("
            "    SELECT p3.rowid FROM posts p3"
            "    WHERE p3.thread_id = t.id AND p3.deleted = 0"
            # BF-1048 (#2119): a System notice (author_id 'system', as the router's BF-200 cap and AD-1343 stop notices
            # and AD-1347's work posts are) is not a turn of the conversation. It does not make the thread unread or
            # name the notice's author; the WHERE clause, the ORDER BY, last_post_id and both author columns follow this.
            "      AND p3.author_id != 'system'"
            "    ORDER BY p3.created_at DESC, p3.rowid DESC LIMIT 1"
            ") "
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
                    # AD-1393 S1b (#1973): the unread post (the thread's last, BF-1048: not a System notice), "" when the
                    # thread has no such post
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

                # BF-1048 (#2119): the notice is from the unread post's author (the thread's last post that is not a
                # System notice, or the thread when it has none). dm["author_id"] is the thread's author, which is this
                # agent when it opened the thread itself.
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
                # BF-1048 (#2119): or by the author id the router treats as the Captain's (ward_room_router.py
                # route_event), so a Captain post with no callsign, as an API client can post, is exempt as well.
                author_callsign = (unread_author_callsign or "").strip().lower()
                if author_callsign != "captain" and unread_author_id != "captain":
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
T1 and T2 also read the dispatched intent as AD-1393's cycle record does (``classify_cause``). T9 to T11 add the
router's own System notice, written by its BF-200 writer, as the thread's last post (T11: a thread with no other
post) and cross the seam end to end as well.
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


async def _captain_replied(crew: SimpleNamespace, captain_callsign: str = "Captain") -> tuple[Any, Any]:
    """Tucker opened a thread in its Captain DM channel, named as AD-485's writer names it; the Captain replied last.

    ``captain_callsign`` is the reply's callsign; "" is a Captain post from an API client that names none.
    """
    channel = await crew.ward_room.create_channel(
        name=f"dm-captain-{crew.tucker.id[:8]}", channel_type="dm", created_by=crew.tucker.id,
        description="DM: Tucker -> Captain",
    )
    thread = await crew.ward_room.create_thread(
        channel_id=channel.id, author_id=crew.tucker.id, title="[DM to Captain from @Tucker]",
        body="The drill schedule is ready.", author_callsign="Tucker",
    )
    post = await crew.ward_room.create_post(
        thread_id=thread.id, author_id="captain", body="Send it over.", author_callsign=captain_callsign,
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


async def _system_notice(crew: SimpleNamespace, thread_id: str) -> None:
    """The router's own BF-200 notice in the thread (author ``system``), written by the router's writer."""
    await crew.router._post_cap_notification(thread_id, "", "dm_convergence")
    assert await crew.ward_room.count_posts_by_author(thread_id, "system") == 1  # premise: the notice was written


async def test_a_system_notice_after_a_captain_reply_leaves_the_notice_from_the_captain(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    try:
        thread, post = await _captain_replied(crew)
        await _system_notice(crew, thread.id)
        sent = await _reroute(crew, ProactiveCognitiveLoop())
    finally:
        await crew.ward_room.stop()
    assert [intent.target_agent_id for intent in sent] == [crew.tucker.id]
    params = sent[0].params
    assert (params["author_id"], params["author_callsign"], params["is_captain"], params["trigger_post_id"]) == (
        "captain", "Captain", True, post.id,
    )
    assert sent[0].ttl_seconds == 120.0


async def test_a_system_notice_after_a_peer_reply_is_unread_only_for_the_agent_the_peer_answered(
    tmp_path: Path,
) -> None:
    crew = await _crew(tmp_path)
    try:
        thread, post = await _peer_replied(crew)
        await _system_notice(crew, thread.id)
        rows_tucker = await crew.ward_room.get_unread_dms(crew.tucker.id, limit=10)
        rows_forge = await crew.ward_room.get_unread_dms(crew.forge.id, limit=10)
        sent = await _reroute(crew, ProactiveCognitiveLoop())
    finally:
        await crew.ward_room.stop()
    assert [
        (r["thread_id"], r["last_author_id"], r["last_author_callsign"], r["last_post_id"]) for r in rows_tucker
    ] == [(thread.id, crew.forge.id, "Forge", post.id)]
    assert rows_forge == []
    assert [
        (intent.target_agent_id, intent.params["author_id"], intent.params["trigger_post_id"]) for intent in sent
    ] == [(crew.tucker.id, crew.forge.id, post.id)]


async def test_a_captain_thread_whose_only_post_is_a_system_notice_is_from_the_captain(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    try:
        channel = await crew.ward_room.create_channel(
            name=f"dm-captain-{crew.tucker.id[:8]}", channel_type="dm", created_by=crew.tucker.id,
            description="DM: Tucker -> Captain",
        )
        thread = await crew.ward_room.create_thread(
            channel_id=channel.id, author_id="captain", title="[DM from Captain]", body="Report when ready.",
            author_callsign="Captain",
        )
        await _system_notice(crew, thread.id)
        [row] = await crew.ward_room.get_unread_dms(crew.tucker.id, limit=10)
        sent = await _reroute(crew, ProactiveCognitiveLoop())
    finally:
        await crew.ward_room.stop()
    assert (row["last_author_id"], row["last_author_callsign"], row["last_post_id"]) == ("captain", "Captain", "")
    assert [
        (intent.target_agent_id, intent.params["is_captain"], intent.params["trigger_post_id"]) for intent in sent
    ] == [(crew.tucker.id, True, "")]
    assert sent[0].ttl_seconds == 120.0


async def test_a_captain_reply_without_a_callsign_is_routed_when_the_agents_dm_budget_is_spent(
    tmp_path: Path,
) -> None:
    crew = await _crew(tmp_path)
    loop = ProactiveCognitiveLoop()
    config = SystemConfig().ward_room
    loop._dm_response_counts[crew.tucker.id] = [time.monotonic()] * config.dm_response_budget
    # premise: without the Captain exemption this budget holds the reply back
    assert (loop._dm_response_budget_exceeded(crew.tucker.id, "captain", config) or "").startswith("agent_budget")
    try:
        _, post = await _captain_replied(crew, captain_callsign="")
        sent = await _reroute(crew, loop)
    finally:
        await crew.ward_room.stop()
    assert [
        (intent.target_agent_id, intent.params["is_captain"], intent.params["trigger_post_id"]) for intent in sent
    ] == [(crew.tucker.id, True, post.id)]
    assert sent[0].ttl_seconds == 120.0


async def test_a_peer_reply_in_a_thread_the_captain_opened_is_held_by_the_agents_dm_budget(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.proactive")
    crew = await _crew(tmp_path)
    loop = ProactiveCognitiveLoop()
    config = SystemConfig().ward_room
    loop._dm_response_counts[crew.tucker.id] = [time.monotonic()] * config.dm_response_budget
    try:
        channel = await crew.ward_room.get_or_create_dm_channel(crew.tucker.id, crew.forge.id, "Tucker", "Forge")
        thread = await crew.ward_room.create_thread(
            channel_id=channel.id, author_id="captain", title="[DM]", body="Compare your relay notes.",
            author_callsign="Captain",
        )
        await crew.ward_room.create_post(
            thread_id=thread.id, author_id=crew.forge.id, body="Notes attached.", author_callsign="Forge",
        )
        sent = await _reroute(crew, loop)
    finally:
        await crew.ward_room.stop()
    assert sent == []
    assert thread.id not in loop._notified_dm_threads
    messages = [record.getMessage() for record in caplog.records if record.name == "probos.proactive"]
    assert any("BF-257: Tucker DM response to @Forge throttled (agent_budget" in m for m in messages), messages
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
- **Cause.** `get_unread_dms` tested the last post's author but returned only the thread's, and the BF-082 reroute used that as the notice's author. When the unread agent had opened the thread itself, a peer's last reply went to the peer about its own post, labelled as the agent's, and a Captain's last reply in its Captain DM channel reached no one. Either way the agent's BF-257 budget was charged under the self-pair and the thread was not offered again until the reroute's dedup set was next cleared (at the first unread-DM check more than 3600 s after the previous clear; there is no deadline). A System notice (author `system`: the router's cap and stop notices) after a reply counted as the unread post too: it made the thread unread for the reply's own author and was the trigger post of the notice. Probes of 2026-12-09 (C1 to C3 on #2119; the System-notice probes of review round 1).
- **Change.** `get_unread_dms` also returns `last_author_id` and `last_author_callsign` (the author of the last post that is not a System notice, or the thread's when it has none); `author_id` still means the thread's author. The reroute reads the new keys for the Captain exemption, the BF-257 partner, its log line, the pair key and the notice's author. The last-post join skips posts by author `system`, so a System notice neither makes a DM thread unread nor names the notice's author. The BF-257 Captain exemption also accepts the author id `captain`, as the router does, so a Captain post with no callsign stays exempt.
- **The crew sees.** A Captain reply in a thread an agent opened reaches it as a Captain notice (120 s, Captain priority, BF-257 exempt, the round counter reset). While the agent stays silent and the thread is one of its two newest unread, the notice comes again at its first check after each clear of the reroute's dedup set (the first check more than 3600 s after the previous clear; no deadline), as for a Captain-opened thread. A peer's reply reaches the agent, not the peer. A cap or stop notice after a reply no longer hides it: once a stop is lifted, the agent is told of the reply, from its author, on the same terms.
- **Baseline break (AD-1393, #1973).** From this merge, rerouted `crew_dm` cycles move from the peer to the agent, Captain replies in agent-opened threads add `priority/captain` cycles, and a rerouted cycle's trigger post is no longer a System notice. Before it, a rerouted notice's `trigger_author_id` is the thread's author; take the trigger post's author from `cycle_posts`.
- Tests `tests/test_bf1048_unread_dm_reroute_last_author.py` (13). Contract `prompts/bf-1048-unread-dm-reroute-last-author.md`.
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

- **Who the notice is from.** The author of the post that makes the thread unread (the thread's last post that is not a System notice, or the thread when it has none): the author `get_unread_dms`'s WHERE clause tests, and what AD-574 designed the reroute to catch. A System notice (author `system`: the router's BF-200 cap and AD-1343 stop notices) is not that post: the last-post join skips it, so it neither makes a thread unread nor names the notice's author (as `message_receipts_tool.py:69` already treats it); mapping a System-last row to the thread's author was rejected (it restores the base only for Captain-opened threads). New keys `last_author_id` and `last_author_callsign` sit beside `last_post_id`; `author_id` keeps meaning the thread's author for the `unread_dms` query op. Rejected: redefining `author_id` (changes the query op's meaning); routing as `ward_room_post_created` (the reply would nest under the post).
- **What follows from the router.** A Captain reply is a Captain event (120 s TTL, Captain priority, the BF-257 exemption, the round counter reset), as the real-time event of the same post already is. A silent agent is offered a thread at most once between two clears of the BF-082 dedup set (each clear at the first check more than 3600 s after the previous one; no deadline), at most two threads per check; AD-614 and BF-164 bound an agent that keeps posting, not a silent one.
- **Kept.** The BF-257 Captain check keeps its callsign test and also accepts the author id `captain`, the router's own test, so a Captain post with no callsign stays exempt; an identity-only check remains a BF-257 change. AD-575c's `self_referenced` still reads the thread body; no reader carries it past the router (#2116 Part AF).
- **Baseline.** This merge is a break in AD-1393's attention-budget baseline (#1973).
```

After P-1 and D-1, regenerate the AD/BF ledger pair with `scripts/gen_ad_ledger.py` (not a block).

## 7. Mutation table

Each mutant is applied to the post-build source alone, then the new file is run.

| # | Mutant | Killed by |
|---|---|---|
| M1 | P-MS-2: `COALESCE(lp.author_id, t.author_id)` replaced by `t.author_id` (the defect) | T1, T2, T4 |
| M2 | P-MS-2: `COALESCE(lp.author_id, t.author_id)` replaced by `lp.author_id` | T3 |
| M3 | P-MS-2: `COALESCE(lp.author_callsign, t.author_callsign)` replaced by `t.author_callsign` | T1, T2, T4, T13 |
| M4 | P-MS-2: `COALESCE(lp.author_callsign, t.author_callsign)` replaced by `lp.author_callsign` | T3 |
| M5 | P-MS-3: `row[8]` and `row[9]` swapped | T1, T4 |
| M6 | P-PR-2: Captain check reads `dm.get("author_callsign")` | T13 |
| M7 | P-PR-3: budget partner `dm["author_id"]` | T7 |
| M8 | P-PR-4: log reads `dm.get("author_callsign", dm["author_id"])` | T7 |
| M9 | P-PR-5: pair key uses `dm["author_id"]` | T6 |
| M10 | P-PR-6: event `author_id` = `dm["author_id"]` | T1, T2 |
| M11 | P-PR-6: event `author_callsign` = `dm["author_callsign"]` | T1, T2 |
| M12 | P-PR-1: `unread_author_callsign = dm["author_callsign"]` (the callsign binding) | T1, T2, T13 |
| M13 | P-MS-4: the line `"      AND p3.author_id != 'system'"` replaced by `""` (System notices count again) | T9, T10, T11 |
| M14 | P-PR-2: `if author_callsign != "captain" and unread_author_id != "captain":` replaced by `if author_callsign != "captain":` (callsign only) | T12 |
| M15 | P-PR-2: the same line with `and` replaced by `or` | T12 |

T5 is the named killer of no mutant after the repair (the id exemption now covers what it killed in M3, M6 and M12); it stays as the guard of the Captain exemption.

## 8. What This Does NOT Change

- The router, the intent bus, BF-257's windows and budgets, the BF-082 dedup and its reset, `limit=2`, AD-614, BF-164, AD-623.
- `author_id`, `author_callsign`, `title` and `body` of the row; the `unread_dms` query op's code. Changed by this repair, for every caller of `get_unread_dms`: a System notice no longer counts when the method picks the last post, so it neither makes a DM thread unread, nor orders it, nor sets `last_post_id`.
- AD-575c's `self_referenced` (thread body); the real-time `ward_room_post_created` path; DM channel naming.
- No schema change (SELECT only), no setting, no new dependency (licence posture unchanged).
- Architecture: no new class, method, connection, task or cross-layer import. `ProactiveCognitiveLoop` and `MessageStore` are baselined with triggers `lines` and `methods` already (`architecture-baseline.yaml:870-873`, `:1010-1013`). Only identity and triggers are compared (`check_architecture_principles.py:256-259`). Lines added to existing methods change no trigger. No method is added (the limit is 15, `:188`).

## 9. Acceptance Criteria

1. Section 6 applies byte for byte at `690250a6`, and every `.py` file parses.
2. The focused check (section 5) passes, including T1 to T13.
3. M1 to M15 are each killed by the test named in section 7.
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
7. The System predicate is in the last-post subquery only; `last_post_id`, both new columns, the WHERE clause and the ORDER BY all read `lp`; BF-164's filter (the agent's own posts) is unchanged.
8. The BF-257 exemption is the callsign test or `unread_author_id == "captain"` (the router's test, `ward_room_router.py:457`); the id branch it adds exempts only a post whose author id is `captain`, which the router already treats as the Captain's (the callsign branch is BF-257's own and unchanged), and T13 holds a peer's reply in a Captain-opened thread to the budget.

**PR body:**
```
Refs #2119

BF-1048: the BF-082 unread-DM reroute now names the author of the post that made the thread unread (new get_unread_dms keys last_author_id and last_author_callsign; author_id still means the thread's author). A System notice (the router's cap and stop notices, author system) is not that post: it neither makes a DM thread unread nor names the notice's author. An agent that opened a DM thread is now told of a peer's reply (instead of the peer being told about its own post) and of a Captain reply (as a Captain notice: 120 s, Captain priority, BF-257 exempt, also when the reply has no callsign), and the BF-257 budget charges the real pair. A silent agent is offered a thread again only after the reroute's dedup set is next cleared (the first check more than 3600 s after the previous clear), as for a Captain-opened thread. This merge is a break in AD-1393's attention-budget baseline (#1973).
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
- Review round 1 (2026-12-09; numbering of the repaired candidate for `messages.py` and `proactive.py`, which this slice changes; other files equal the base):
  - `ward_room_router.py`: `_post_cap_notification` 261-311 (`create_post` author "system", callsign "System", 304-309; callers 513, 562, 680, 723, of which 562 and 723 act on DM threads); `_post_stop_notice` 313-334 (324-329; caller 705); `is_captain`, `is_agent_post` 456-458.
  - `agent_work_runner.py`: `SHIP_COMPUTER_ID` `:84`; `_post` 800-827 (`create_post` in the origin thread 806-808).
  - `tools/message_receipts_tool.py:69` (`SYSTEM_AUTHOR_IDS`), `:296`.
  - `ward_room/threads.py`: `check_dm_convergence` 88-139 (query 101-104, pair test `:120`); `count_posts_by_author` 286-295; `service.py:365-367`.
  - `ward_room/messages.py` (candidate): emit `:279`; `get_unread_counts` 887-902; `get_unread_dms` docstring 915-920, SELECT comment 939-941, last-post join 951-959 (the System predicate `:957`), row 971-985.
  - `proactive.py` (candidate): reset clock `:794`; stopped agents skipped 1167-1172; reset 1268-1271; binding 1288-1292; Captain check 1300-1303; `continue` 1320, add 1322.
  - `startup/communication.py` 471-509 (every Ward Room event goes to the router); `cognitive_agent.py` 4244, 11481-11484.
  - Tests: `test_bf257_dm_receive_rate_limiter.py` 158-207 (the scans; the new proactive comments contain neither `BF-257` nor `continue`); `test_ad628i_drill_due_checker.py` 161-225 (`_crew`).
  - P-MS-4's SEARCH counted once at `d9ef9caf` (`git show d9ef9caf:src/probos/ward_room/messages.py`, `grep -c` of its first and third lines: 1 and 1).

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
- **A6. CLAIM:** the stubbed rows that reach the reroute's reads are four: P-TU-1's (section 3) and the three of section 4; P-TU-2's stops at the dedup check.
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
- **A9. CLAIM:** the literal writers of `system`-authored posts that can land in a DM thread are the router's two notice writers and AD-1347's `_post`; no literal writer creates a `system`-authored thread in a DM channel.
  - RUN: ripgrep `author_id="system"` and `author_id=SHIP_COMPUTER_ID` over `src/probos`.
  - FOUND: `create_post`: `ward_room_router.py:306`, `:326`, `agent_work_runner.py:807` (origin thread). `create_thread`: `agent_onboarding.py:509`, `startup/crew_start.py:64`, `startup/finalize.py:6741`, `:6852`, `startup/shutdown.py:1170`, `experience/commands/commands_autonomous.py:51`, `:110` (All Hands), `agent_work_runner.py:792`, `:821`, `cognitive/drill_due_checker.py:399` (department channels).
  - HOLDS: yes, for literal writers; a writer passing "system" through a variable would not be found by this search.
- **A10. CLAIM:** no existing test builds a System post and reads unread DM rows.
  - RUN: ripgrep `author_id="system"|author_id='system'` over `tests` (3 files) and `author_callsign="System"|"System"\)|_cap_notices_posted` over `tests` (4 files); compared with the 16 files of `get_unread_dms|_check_unread_dms`.
  - FOUND: no file in both.
  - HOLDS: yes.
- **A11. CLAIM:** no other comparison with "captain" in `proactive.py` is affected.
  - RUN: ripgrep `!= "captain"|== "captain"` over `src/probos/proactive.py`.
  - FOUND: `:1303` (the exemption), `:5102` (AD-485 writer, unrelated).
  - HOLDS: yes.
- **Not run (bridge limits):** the architecture script, the AD ceiling (no allocation), any live database query, the round-1 probes (read, not run) and any test.

## 12. Check again at build time

- **Anchors.**
  - `messages.py`: 911-914, 930-932, 940-944, 964-966.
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
                                  AND p3.author_id != 'system' ORDER BY p3.created_at DESC, p3.rowid DESC LIMIT 1)
     WHERE c.channel_type = 'dm' AND (t.archived = 0 OR t.archived IS NULL) AND t.author_id != 'captain'
       AND lp.author_id != t.author_id;
     ```
     Each row is a thread its opener should be told about. A row is offered only while it is among the opener's two newest unread threads (the `limit=2` rule) and the opener has fewer than 15 posts in it (BF-164). Archive any the Captain does not want answered.
  2. **Before deploy, count the misroutes** in `cognitive_journal.db` (read-only):
     ```sql
     SELECT c.agent_id, c.trigger_thread_id, datetime(c.started_at,'unixepoch')
     FROM cycle_causes c JOIN cycle_posts p ON p.post_id = c.trigger_post_id
     WHERE c.sub_kind = 'crew_dm' AND p.author_id = c.agent_id;
     ```
     These are agents told about their own post.
  3. **Deploy and restart.** At each opener's first proactive check after the restart (the interval is 120 s, staggered across agents; the loop's own work can delay a check, so there is no fixed deadline):
     - `probos.log` shows `BF-082: <A> has N unread DMs, notified` for the openers from step 1 whose threads are offered (step 1's rule);
     - the Ward Room shows A's reply in those threads;
     - `cycle_causes` gains rows for A with `trigger_thread_id` set to the thread, and `priority/captain` (with `trigger_author_id` `captain`) for Captain replies, or `priority/crew_dm` with the peer for peer replies.
  4. **New case.** In the Ward Room, open a thread whose title starts `[DM to Captain from @...]` (the agent opened it; its last post is the agent's) and reply as the Captain. If the agent answers in real time, the reroute is not needed. To exercise the reroute itself, stop the agent (AD-1343) first, then reply: the router holds back the real-time notice and posts its own System stop notice in the thread, which becomes the last post. A stopped agent gets no unread-DM check (`proactive.py:1167-1172`), so nothing claims the thread during the stop. Lift the stop. At the agent's next proactive check the reroute skips the System notice (BF-1048), and the agent's cycle is told "The Captain posted the above."; its `cycle_causes` row is `priority/captain` with `trigger_author_id` `captain` and `trigger_post_id` the Captain's reply, not the notice. If the reroute already notified this thread since its dedup set was last cleared, the notice waits for the next clear.
  5. **After deploy,** the query in step 2 returns no row dated after the merge.
  6. **If A is still not told:**
     - The thread is not counted in A's BF-082 line: A is not eligible (stopped, not alive or not crew), the thread is not among A's two newest unread, A has 15 or more posts in the thread (BF-164), the thread's last post that is not a System notice is A's own, the thread is archived, the reroute already notified it since the dedup set was last cleared, or `BF-257: ... throttled` (peer replies only).
     - A BF-082 line but no cycle row: look for `AD-623: DM thread ... converged`, `BF-815: ward room dispatch to ... was not admitted`, an AD-614 exchange cap, a stop notice, or a BF-173 round cap (DEBUG).
     - A routed thread is offered again only after the reroute's dedup set is next cleared: at the first unread-DM check, of any agent, more than 3600 s after the previous clear (the clock starts when the loop is constructed; a restart starts with an empty set). There is no delivery deadline.

## 13. Prior Art and Blind Spots

- **Internal, absorbed:**
  - AD-574 (archive `:23`, `:29`; its design SQL already carried `last_author`, `:154-163`).
  - BF-082, BF-164, BF-257, and AD-1393 S1b (`last_post_id`).
- **External:** none searched. This is ProbOS plumbing with no outside analogue. `reference-projects.md` was checked on 2026-12-09: no relevant project, none overdue examined, no rows to update.
- **Blind spots:**
  - Fixed in review round 1 (S): a System notice after a reply was taken as the unread post and named the notice's author (P-MS-4). Left on main (AF4): the real-time event of a System notice is routed as an agent post (`ward_room_router.py:456-458`, DM targeting 1073-1086; probed on 2026-12-09 with the real router, `route_event` called directly: one intent, to the first participant in registry order, from System, TTL 30), and AD-623's window counts System and deleted posts (`threads.py:101-104`, by reading).
  - Fixed in review round 1 (E): a Captain post with no callsign (API, `wardroom.py:339-345`) is BF-257 exempt by its id. Left (AF2): the notice carries the empty callsign, so the DM prompt line names "@the other crew member" (`cognitive_agent.py:4244`), as the post's real-time event does.
  - A Captain reply in an agent-to-agent DM notifies both participants, as its real-time event did, and the thread-keyed dedup lets the first check claim it; so one check's two unread rows can make up to four intents (not filed: it is the real-time behaviour).
  - Burst after every restart: the dedup set starts empty (`proactive.py:790`), so each agent's first check offers up to two unread threads, however old (AF6).
  - The reroute charges the budget and deduplicates even when the router drops the notice (AD-623, BF-173, BF-815, AD-614, a stop): BF-082's own design (AF3).
  - An AD-1347 work post in a DM thread (`agent_work_runner.py:806-808`) no longer makes the thread unread; before, its notice went to the thread's non-opener (base) or the first participant in registry order (first build), not reliably to the requester.
- **Considered, deferred:** an age limit for reroute notices; an identity-only Captain check.
- **#2116 Part AF (proposed text):**
  - AF1 (P4): "AD-575c's `self_referenced` is written by the BF-082 reroute (`proactive.py:1352` after BF-1048) and read by nothing: `_route_to_agents` builds the notice's params from a fixed key list (`ward_room_router.py:751-771`) that does not carry it. Decide: carry it to the notice and test the unread post's body, or remove it and its three tests (`tests/test_combo_c_ad575c_dm_self_ref.py`)."
  - AF2 (P4): "A Captain post made through the API without a callsign is stored with an empty callsign (`routers/wardroom.py:339-345` resolves none for `captain`); its notices name '@the other crew member' (`cognitive_agent.py:4244`). Resolve 'Captain' for author `captain` there."
  - AF3 (P3): "The BF-082 reroute deduplicates the thread and charges BF-257 before the router decides (drops: AD-623, a stop, BF-815, BF-173, AD-614). Have `route_event` report a dispatch, and charge and deduplicate only then, or record this as BF-082's design."
  - AF4 (P3): "A System post's own `ward_room_post_created` event is routed as an agent post: probed with the real router (`route_event` called directly), it dispatches one intent to the first participant in registry order, from System, TTL 30 (`ward_room_router.py:456-458`; DM targeting 1073-1086; every post emits, `messages.py:279`). Skip post events by author `system` in DM channels. AD-623's window (`threads.py:101-104`, by reading) also counts System and deleted posts: filter `deleted = 0 AND author_id != 'system'`."
  - AF6 (P4): "After every restart the BF-082 dedup set is empty (`proactive.py:790`), so each agent's first check offers up to two unread DM threads, however old. Consider an age limit for reroute notices."
