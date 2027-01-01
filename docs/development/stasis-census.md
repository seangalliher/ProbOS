# Stasis census: the readers that age a memory, and whether a stasis may age it

**Owner:** AD-1375 (#1932), slice S1, built from #2116 Part B. **Base:** main `9730e673`, 2026-12-10. Line numbers drift: search by the expression.

AD-1375's decision item 1 asks for a census of every service whose correctness depends on state held only in memory or on wall-clock elapsed time; item 2 asks whether one vessel-active clock serves every stasis-aware consumer. This document answers item 2, and the elapsed-time half of item 1 for memory ages: the age of an episode, a working-memory entry, a conclusion, a memory schedule or a crew member's own life. The in-memory half of item 1 (dictionaries, monotonic timestamps, schedules and counters: must persist or may reset) is AD-1375's next slice, S2. Rows outside the memory theme carry class S2 here and are listed only so the search below stays complete.

## Classes

- **A**: on the vessel clock. The age leaves out each recorded stasis (`VesselClock.to_active`); a wall form left on the line is its fallback without a clock.
- **W**: wall time is correct: a label of when something happened, a calendar age, or freshness against a world that changes while the vessel is stopped. BF-1018 keeps display on wall time.
- **R**: in-run only: every timestamp it compares is taken in the current run, so no stasis lies between them.
- **F**: must be stasis-aware and is not yet; the note names the slice or the follow-up.
- **S2**: outside the memory theme; AD-1375 S2 classifies it.

## The search

Three patterns, run over every `*.py` file under `src/probos`, one line at a time; a line counts once when any of them matches. `tests/test_ad1375_s1a_conclusions_and_census.py` runs them and fails when, in any file, the number of matching lines differs from the number of rows in the next table.

    (?:time\.time\(\)|\b_?now\b)\s*-\s*(?:float\()?[\w.]*?(?:timestamp|_ts|birth\w*|created_at)\b
    \.age_seconds\(\)
    \b(?:next_due|next_review_at)\s*<=?\s*_?now\b

Limit: the first pattern sees a subtraction from `time.time()`, `now` or `_now` of a name ending in `timestamp`, `_ts`, `birth...` or `created_at`. An age taken another way (`when - ts`, a cutoff comparison, two stored times against each other) is outside it; the readers other searches found are in the last table but one. A new reader of that kind is caught only by review.

## Wall-time readers (the tripwire table)

| File | Expression | Reader | Class | Note |
|---|---|---|---|---|
| `src/probos/cognitive/agent_working_memory.py` | `time.time() - self.timestamp` | `WorkingMemoryEntry.age_seconds` (#2116 B8) | W | The "(N ago)" label of an entry. |
| `src/probos/cognitive/agent_working_memory.py` | `entry.age_seconds()` | `NamedBuffer.render`, the entry label | W | Display. |
| `src/probos/cognitive/agent_working_memory.py` | `entry.age_seconds()` | `render_context`, the recent actions label | W | Display. |
| `src/probos/cognitive/agent_working_memory.py` | `entry.age_seconds()` | `render_context`, the recent reasoning label | W | Display. |
| `src/probos/cognitive/agent_working_memory.py` | `entry.age_seconds()` | `render_context`, the recent conversations label | W | Display. |
| `src/probos/cognitive/agent_working_memory.py` | `entry.age_seconds()` | `render_context`, the recent observations label | W | Display. |
| `src/probos/cognitive/agent_working_memory.py` | `time.time() - conclusion.timestamp` | `render_conclusions`, the conclusion label (#2116 B1) | W | Display; which conclusions are shown is decided on the clock (next table). |
| `src/probos/cognitive/agent_working_memory.py` | `now - timestamp if clock is None` | `from_dict`, the AD-573 keep-or-drop age | A | BF-1018; wall time only without a clock. |
| `src/probos/cognitive/attention.py` | `now - created_ts` | not classified here | S2 | |
| `src/probos/cognitive/cognitive_agent.py` | `now - created_at` | an observation's TTL | S2 | |
| `src/probos/cognitive/cognitive_agent.py` | `now - birth_dt` | the temporal context's birth age and BF-102's newcomer note (#2116 B7) | W | A calendar age, read beside the stasis record. |
| `src/probos/cognitive/cognitive_agent.py` | `_now - _ts` | AD-1030 `_salience_rank_memories`, recency of recalled memories | F | Default off (`attention.salience_scoring`); #2116 B10. |
| `src/probos/cognitive/cognitive_agent.py` | `_e.age_seconds()` | AD-1030 `_salience_score_wm_bid`, working-memory recency | F | Default off; #2116 B10. |
| `src/probos/cognitive/cognitive_agent.py` | `time.time() - ep.timestamp` | the age label of a recalled memory | W | Display. |
| `src/probos/cognitive/crew_executor.py` | `time.time() - float(timestamp)` | `_format_consult_age` | W | Display. |
| `src/probos/cognitive/dm/pacing_scheduler.py` | `now - last_ts` | not classified here (first of two) | S2 | |
| `src/probos/cognitive/dm/pacing_scheduler.py` | `now - last_ts` | not classified here (second of two) | S2 | |
| `src/probos/cognitive/emergent_detector.py` | `now - agent_duty_ts` | not classified here (first of three) | S2 | |
| `src/probos/cognitive/emergent_detector.py` | `now - agent_duty_ts` | not classified here (second of three) | S2 | |
| `src/probos/cognitive/emergent_detector.py` | `now - agent_duty_ts` | not classified here (third of three) | S2 | |
| `src/probos/cognitive/insights.py` | `now - req.created_at` | a pending capability request's age | S2 | |
| `src/probos/cognitive/insights.py` | `now - req.created_at` | a pending skill request's age | S2 | |
| `src/probos/cognitive/introspective_telemetry.py` | `now - birth` | the telemetry "Age" line | W | A calendar age. |
| `src/probos/cognitive/memory_metabolism.py` | `entry.age_seconds()` | AD-670 `forget`, a debug log line | W | Display. |
| `src/probos/cognitive/memory_transparency.py` | `time.time() - timestamp` | AD-678 provenance age and its one-hour STALE tag | W | Display. |
| `src/probos/cognitive/oracle_service.py` | `time.time() - timestamp` | `_format_age` | W | Display. |
| `src/probos/cognitive/orientation.py` | `time.time() - birth_ts` | `build_orientation`, the agent's age (#2116 B7) | W | `proactive.py` overwrites it for the only reader, `render_proactive_orientation`. |
| `src/probos/cognitive/own_trace.py` | `now - row.created_at` | `_reply_lines`, the "N ago" label of a traced reply (AD-1421) | W | Display; a stored reply survives a restart, so a stop may lie between the two times. Which replies are shown goes by row order, not by age. |
| `src/probos/cognitive/peer_observation_monitor.py` | `now - o.timestamp` | not classified here | S2 | |
| `src/probos/cognitive/peer_observation_monitor.py` | `now - obs.timestamp` | not classified here | S2 | |
| `src/probos/cognitive/provenance.py` | `time.time() - self.content_timestamp` | BF-950 content age and its STALE marker | W | Freshness against a world that changes during a stasis. |
| `src/probos/cognitive/reconsolidation.py` | `next_review_at <= now` | AD-574 `get_due_reviews` (#2116 B5) | R | The schedule is in memory only, filled by stores of this run (`schedule_review`'s one caller is in `episodic.py`). |
| `src/probos/cognitive/salience_filter.py` | `entry.age_seconds()` | AD-668 recency, scored when an entry is recorded | R | The background stream is not frozen (`to_dict` keeps its count only). |
| `src/probos/cognitive/self_improvement/evolution_store.py` | `(now - timestamp)` | the docstring of AD-482d lesson recall | F | Low; the code reads `when - ts` (last table but one); #2116 B11. |
| `src/probos/cognitive/self_telemetry_domains.py` | `(now - timestamp)` | the wellness assessment's age | W | Display. |
| `src/probos/consensus/trust.py` | `now - state.first_timestamp` | not classified here | S2 | |
| `src/probos/governance/decision_queue.py` | `time.time() - self.created_at` | not classified here | S2 | |
| `src/probos/governance/decision_queue.py` | `time.time() - self._pause_timestamp` | not classified here | S2 | |
| `src/probos/mesh/signal.py` | `now - intent.created_at` | not classified here | S2 | |
| `src/probos/proactive.py` | `time.time() - _birth` | the AD-567g orientation window (#2116 B7) | W | A calendar age. |
| `src/probos/proactive.py` | `time.time() - ep.timestamp` | the age label of a recalled memory | W | Display. |
| `src/probos/proactive.py` | `now - ep.timestamp` | the age of a recalled memory in its context entry | W | Display. |
| `src/probos/proactive.py` | `time.time() - _created_ts` | the notebook repetition window | S2 | A Ship's Records age. |
| `src/probos/routers/agents.py` | `now - row.created_at` | `_visual_ask_still_counts`, the ten-minute age of the Captain's question in a live call (BF-1028) | W | Freshness against a scene that changes during a stasis; a call's stored start survives a restart, so a stop may lie between the two times. |
| `src/probos/tools/browser/session.py` | `time.time() - self._created_at` | not classified here | S2 | |
| `src/probos/watch_rotation.py` | `time.time() - self._orders.created_at` | not classified here | S2 | |

## On the vessel clock

| File | Reader | Since |
|---|---|---|
| `src/probos/substrate/vessel_clock.py` | `active_age`, the conversion the AD-1375 readers use | AD-1375 S1a |
| `src/probos/cognitive/agent_working_memory.py` | `get_active_conclusions`, the 30-minute window (#2116 B1) | AD-1375 S1a |
| `src/probos/cognitive/activation_tracker.py` | activation age, access-log age and the Step 12 cutoff | BF-1018 |
| `src/probos/cognitive/drift_detector.py` | the crew-wide drift check's age | BF-1019 |
| `src/probos/cognitive/drill_calendar.py` | a drill's due time | AD-628i S1 |
| `src/probos/cognitive/drill_due_checker.py` | `due_active_time` and the miss rule | AD-628i S2 |
| `src/probos/tools/drill_query_tool.py` | `_miss_lines` | AD-628i S3 |
| `src/probos/cognitive/episodic.py` | recency of `recall_weighted`, `recall_by_anchor_scored` and AD-873 `_composite_recall_score`; AD-873 `sweep_episode_decay` strength age (#2116 B3, B4) | AD-1375 S1b |
| `src/probos/cognitive/retrieval_practice.py` | `_schedule_due`, the AD-541c interval from the last practice (#2116 B6) | AD-1375 S1b |
| `src/probos/cognitive/memory_metabolism.py` | AD-670 `decay` (#2116 B2) | AD-1375 S1c |
| `src/probos/skill_decay.py` | `idle_report`, the idle days that would lower a skill level; a shadow report, no level is written | AD-1379 S2 |
| `src/probos/substrate/event_log.py` | `prune`, the age limit of events (`retention_cutoff`) | BF-1180 |
| `src/probos/cognitive/journal.py` | `prune`, the age limit of all seven tables it prunes | BF-1180 |
| `src/probos/ward_room/threads.py` | `_select_pruneable`, the age limit of threads; the interval between passes stays calendar time | BF-1180 |
| `src/probos/cognitive/context_ages.py` | `item_age`, how long the ship ran since an item of the review prompt was made, said beside its wall-clock age when recorded stops overlap that age by a second or more | AD-1453 |

## Found by other searches (not in the tripwire)

Searches: `half_life|recency_weight\s*=|exp\(-.*age|decay.*time\.time|time\.time\(\).*decay` and `agent_age_seconds|_birth_timestamp` over `src/probos`; `now = time\.time\(\)|time\.time\(\) -` over `src/probos/cognitive/episodic.py`.

| File | Expression | Reader | Class | Note |
|---|---|---|---|---|
| `src/probos/cognitive/memory_metabolism.py` | `abs(first.timestamp - second.timestamp) > 300` | AD-670 `audit`, entries written within 300 s of each other | W | Two entries either side of a stasis describe different moments. |
| `src/probos/cognitive/self_improvement/evolution_store.py` | `when - ts`, `when - lesson.timestamp` | AD-482d lesson ranking, 30-day half-life | F | Low; #2116 B11. |
| `src/probos/cognitive/episodic.py` | `time.time() - 3600`, `SIMILARITY_WINDOW_MINUTES` | BF-039 rate limit and duplicate window of `store` | W | Flood controls over real time. |
| `src/probos/skill_decay.py` | `active_age(None, record.last_exercised, now)` | `idle_report`, the wall figure stored beside the active one | W | It shows what counting a stasis would have changed, and lowers nothing. |
| `src/probos/skill_framework.py` | `now - record.last_exercised` | `AgentSkillService.check_decay` | F | It has no caller in `src` and must not get one as it is: it also lowers a level again for the same idle time (AD-1379 S1, section 1), and it divides by a decay period of 0. |

## One clock (decision item 2)

Every A reader converts through `VesselClock.to_active` on the runtime's one instance (`runtime.vessel_clock`); every F reader can use `active_age`. No reader needs a second definition. The clock's recorded limits are BF-1018's: stases before its ledger are not in it, and a host suspend counts as active time.

## Follow-ups (text on #2116 Part B; no new issue)

- B10: AD-1030 salience recency reads wall time (two readers, default off); convert before AD-1030 is turned on.
- B11: AD-482d lesson recall decays on wall time (low).
- B12: `reconsolidation.py`'s module docstring says the schedule is rebuilt on restart; nothing rebuilds it.
- AD-1375 S2 (on #1932): the service-state half of decision item 1, for every S2 row and the in-memory state the search above cannot see.
