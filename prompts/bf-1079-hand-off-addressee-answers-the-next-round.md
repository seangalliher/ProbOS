# BF-1079: a member handed the turn in the round it also spoke in answers the next round of the group chat (#2143 F1)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15

**Number:** BF-1079 (allocated on #2143 in the wave 5 plan comment, 2026-12-15 07:35Z: BF-1078 = K1/K2/K10, BF-1079 = F1, BF-1080 = D2/D5/K8/K9). `prompts/bf-1079*` and `tests/test_bf1079*` match nothing on this base (section 11, A1).

**Base:** `a5d62fd2aed1` (main `798d32bf` plus wave 3, BF-1072 to BF-1074, plus wave 4, BF-1075 to BF-1077, as drafted). Revision 3 re-verified it on `2c8c44492` (main plus wave 3 plus slices A and B of wave 4, BF-1075 and BF-1076; wave 4's slice C, BF-1077, left the stack at its round-three brake on 2026-12-15): every file section 6 touches or reads (`thread_fanout.py`, `crew_profile.py`, `callsign_grammar.py`, `agent_onboarding.py` and the four test files of the rig and of P-T57-1) is byte-identical to the drafting base's, so the base line and every SEARCH stand. `git diff --stat 798d32bf HEAD` over the files of section 6: `thread_fanout.py` +4/-2 (BF-1074's two log lines at `:250-260`, far from the pairs below) and `test_bf1057_s2b_handoff_parsers.py` +2/-1 (BF-1074's F10 comment, which P-T57-1 edits again: if wave 3 changes in review, re-anchor P-T57-1 only). Siblings: BF-1078 edits `cognitive/cognitive_agent.py` and its tests, BF-1080 `fault_report.py` and its tests. No file of section 6 is shared with them; they share only `PROGRESS.md` and `DECISIONS.md` (append-only tracker commits).

**Status:** ready to build (Revision 1, 2026-12-15, after review round 1: section 16). **Dependencies:** none. **Review risk:** medium (shared conversation behaviour, ordinary reach). **Estimated tests:** one new file, `tests/test_bf1079_same_round_addressee.py`, 8 functions / 11 cases (6 red at base, 5 green); one comment edited in `tests/test_bf1057_s2b_handoff_parsers.py` (no case changes).

**Shared contract changed:** the turn-taking rule of every group chat cascade, read by both callers of `group_chat_fanout`: the Captain's POST (`routers/threads.py:594`) and AD-970's agent kickoff (`proactive.py:4810`). No API shape, persisted schema, event payload, config field or standing-orders text changes; the return shape (`{"agent_id", "callsign", "text"}` list) is unchanged, and an exempt round persists and writes episodes exactly as any cascade round does (`_fan_one_round`, `thread_fanout.py:547-553`).

## 1. Problem

`group_chat_fanout` (`src/probos/routers/thread_fanout.py:1539-1823`) runs AD-935's cascade. Each round:

- builds `spoke_ids` from the last round's replies (`:1744`) and, with next-speaker selection on, `addressed` from those same replies (`:1759-1766`; a speaker never addresses itself, `:1765`);
- in discussion mode excludes `spoke_ids` from the next round's pool (`_exclude = broadcast_spoke if broadcast_mode else spoke_ids`, `:1793`; the pool `:565`);
- past `max_agent_rounds`, continues only when AD-961's `_answerable` finds an addressed participant **not in `spoke_ids`** (`:1780-1784`).

A round's replies are dispatched in parallel (`asyncio.gather`, `:1065-1068`), so a member addressed by a reply of the round it also spoke in has not read the hand-off. The exclusion then drops that member, although AD-951's rule 1a hard-includes an addressed member (`_assemble_speaker_signals`, `:286-289`) and promises it the next turn. AD-951's own safety note (`DECISIONS.md:7071`) assumed "the addressed peer did NOT speak in the round that addressed them": true with one speaker per round, false in an advisory room of 2-4 (AD-956: `_speakers_override = 0`, `:1664-1665`) or when the Captain @-names two members (both hard-included in round 0).

The item's four measured scenarios, re-derived on this tree by reading the code (section 5 pins each; the base column is what the tests see at base):

| Scenario (tracked values) | Base | Head |
|---|---|---|
| S1 four crew, all answer round 0, Tucker hands off to O'Brien | round 1 pool empty, 4 replies, end | O'Brien alone answers round 1; round 2 offers the other three |
| S2 four crew, O'Brien declined round 0 | O'Brien answers round 1 | unchanged (he did not speak, so he is not exempted: there is nothing to exempt) |
| S3 five crew, Captain `@O'Brien @Tucker`, Tucker hands off to O'Brien | round 1 excludes both, Bones; round 2 Number One | O'Brien answers round 1 (an addressed member fills the cap of one), round 2 Bones |
| S4 broadcast, five crew | every member once; a member handed the turn after speaking is not asked again | unchanged |

## 2. Solution

In discussion mode, subtract from the next round's exclusion every participant a reply of the last round addressed; leave broadcast mode's cumulative exclusion alone. AD-961's `_answerable` becomes "an address to a participant", because every addressed participant is now in the next pool. Build `_callsign_to_agent` whenever next-speaker selection is on (it is now read by the exemption too, also with `max_address_extensions: 0`), with the base's own read, `_resolve_callsigns(runtime, agent_ids)` at the cascade's start, after round 0, once per cascade. Not from `_roster_callsigns` (`:1586`): that is a snapshot taken before round 0 awaits, and a callsign can change while it does (D3). Correct the cascade's comment (`:1694-1697`), which says an agent never reacts to its own message: a same-round addressee's trigger holds the hand-off and its own reply of that round.

**What "same-round addressee" means in the code.** `addressed` is computed only from `last` (`:1761`), and `spoke_ids` is exactly the agent ids of `last` (`:1744`). In discussion mode the exclusion is `spoke_ids` and nothing else, so an addressed participant is excluded if and only if it spoke in the round of the hand-off. Subtracting every addressed participant therefore removes exactly the same-round addressees (an addressee outside `spoke_ids` was eligible already). The round of the hand-off is always `last`; no round index is stored.

**A member who already answered a hand-off.** Round N's hand-off to O'Brien is answered in round N+1; `addressed` for round N+2 is rebuilt from round N+1's replies only, so the old hand-off is gone. If a reply of round N+1 addresses O'Brien again, that is a new hand-off he has not read (he spoke in parallel) and he is exempted once more, inside the round cap and extension budget. Within one round the pool holds each participant once (`candidate_pool`, `:565`; `speaking_order` comes from one signal per candidate, `:586-594`), so a member addressed by several replies is dispatched once and answers once (BF-636's retry fires only on an empty reply, `:847`).

**Bound.** Exempt rounds are ordinary rounds: `rounds_done` counts them (`:1820`), and past the cap each needs an extension (`addr_ext_used < max_addr_ext`, `:1785`). Broadcast mode keeps `len(broadcast_spoke) >= len(agent_ids)` (`:1777`).

Heavier designs rejected (the wave 5 plan's decision, comment 7727581141; not reopened): (b) the same exemption in broadcast mode (breaks AD-963a's finite every-member-once bound); (c) keep the exclusion; (d) exempt every addressee (a ping-pong stopped only by the round cap). Also rejected here: storing per-member "last read" round indexes (adds state for a fact `spoke_ids` already gives), and widening or changing AD-956's advisory rule (ratified, `chat_facilitator.py:180`; not needed). Rejected in Revision 1: building the map from `_roster_callsigns` to save a registry pass (a snapshot read before round 0 awaits; a rename during round 0 then stops an address from counting: D3, T8).

## 3. Decisions

- D1. Discussion mode only; broadcast unchanged.
- D2. `_answerable = any(cs in _callsign_to_agent for cs in addressed)`; a false vocative ("Agreed,", "Well,") matches no participant and never extends, as before.
- D3. The map is built once per cascade, after round 0, at the base's place and with the base's call, `_resolve_callsigns(runtime, agent_ids)`, under `if next_speaker_sel:` (so `max_address_extensions: 0` builds it for the exemption). Both readers, the exemption (P-TF-2's subtraction) and AD-961's `_answerable`, read this one map; it is built before the `while` loop, so the registry is read once per cascade, not per round. Rejected (Revision 1, review round 1 F1): the map from `_roster_callsigns`. That dict is read at `:1586`, before round 0 awaits (`:1676-1691`), and onboarding's naming ceremony awaits and then renames in the real registry (`agent_onboarding.py:336-341`, `CallsignRegistry.set_callsign`, `crew_profile.py:793-800`, which also drops the old name from the reverse map); with the snapshot an address to the new name stops counting and the exchange ends at the cap where the base extended (T8). Cost: one registry pass over `agent_ids` per cascade, which the base already made whenever `max_addr_ext > 0`; with next-speaker selection on and `max_address_extensions: 0` it is one pass the base did not make, the price of the exemption there. With next-speaker selection off nothing is read, as at the base. No test counts `_resolve_callsigns` (section 11, A2).
- D4. Tests mirror the tracked values rather than call `load_config("config/system.yaml")` (the architect standing order on operator-customized worktrees); probe 4 compares the mirror with the tracked file.

## 4. Consumers (by enumeration; section 11 shows the commands)

Behaviour changes only when `agent_reactivity_enabled` and `agent_next_speaker_selection_enabled` are both truthy **and** a reply addresses a member of its own round. Every test file below runs the cascade or reads the changed lines:

| Test file | Why it is a consumer | Outcome |
|---|---|---|
| `test_bf1079_same_round_addressee.py` (new) | the pins | 6 red / 5 green at base, 11 green at head |
| `test_ad951_next_speaker_selection.py` | next-speaker on (`:218`, `:270`, `:295`); its rig is imported by the new file | unchanged: rooms with cap 1, one speaker per round, so no addressee ever spoke in the addressing round (read `:203-303`) |
| `test_ad961_cascade_extend.py` | `_answerable` and the extension budget (`:105-243`) | unchanged: two-member rooms, one speaker per round; `Agreed,` (`:230`) still matches no participant |
| `test_bf1057_s2b_handoff_parsers.py` | next-speaker on (`:279`, `:341`); P-T57-1 edits its comment `:312-317` | unchanged: round 0 hard-includes only Tucker (`@Tucker kick us off`), round 1 the addressee |
| `test_bf1057_s2a_captain_entry_points.py` | `_registry()` (`:223-230`) is imported by the new file | unchanged |
| `test_bf636_empty_result_thinning.py` | next-speaker on (`:213`, `:246`) | unchanged: two members, cap 1 |
| `test_bf790_fanout_denial_not_retried.py` | next-speaker on (`:130`) | unchanged: two members, cap 1 |
| `test_ad933_group_chat_escalation.py` | next-speaker on at `:1772` (two members, cap 1); `:650-704` spies on `_fan_one_round` and reads `kwargs["exclude_ids"]` (the keyword stays); `:313`, `:744`, `:829` pin the file location by `inspect.getfile` | unchanged |
| `test_ad935_group_reactivity.py`, `test_ad963a_broadcast_terminator.py`, `test_ad963b_broadcast_weight_tilt.py`, `test_ad1378_s0_entry_points.py` | reactivity on, next-speaker off (`addressed` stays empty, so the subtraction is empty and `_answerable` is never true: as before) | unchanged |
| `test_ad956_scale_aware_facilitation.py`, `test_ad915_turn_taking_facilitator.py`, `test_ad914_group_chat_fanout.py`, `test_ad967_room_roster.py`, `test_ad970_agent_kickoff.py` | the advisory override, the facilitator pool, round 0, the roster (`_roster_callsigns` keeps its readers; the map is read from the registry after round 0, as at the base), the kickoff caller | unchanged |
| `test_bf1074_fanout_log_level_announce_name_queue_order.py` | wave 3's edits of the same file (`:250-260`) | unchanged |
| `test_ad1378_s0_turn_provenance.py::test_only_the_captains_round_zero_passes_captain_turn` | AST scan of `thread_fanout.py`: exactly two `_fan_one_round` calls, only round 0 passes `captain_turn` (`:339-354`) | unchanged: still two calls, the cascade call is edited only above its `exclude_ids=` line |

Source-text scans that name `thread_fanout.py` and do not read the edited lines: `test_ad1248_slice_b.py:261-267` (docstrings of `_fan_one_round`, `_send_one`, `_dispatch_intent`), `test_ad1156_plan_mode_learning.py:946` (`_fan_one_round`), `test_ad1346_admission_service.py:648-681` and `test_bf791_bf792_bypass_egress.py:348` (file lists of call censuses; no call is added), `test_bf868_erasure_declared_fields.py:279`, `test_ad978_group_perception.py:6`, `test_storage_gate_owner_scope.py:155` (docstrings), `tests/fixtures/ad1343_seam_registry.py` (seams inside `_fan_one_round._send_one_impl`). Not in the focused command.

No doc, config file or standing order states the rule in text (section 11, A5).

## 5. Tests

**Rig.** `tests/test_ad951_next_speaker_selection.py::_build_env` (real `ChatThreadStore`, real `IntentBus`, scripted `direct_message` handlers that return `scripted[n]`, repeating the last entry, `:72-103`) with `runtime.callsign_registry = _registry()` (the real `CallsignRegistry` over the default crew, `test_bf1057_s2a...py:223-230`), as `test_bf1057_s2b...py:250-257` does. `[NO_RESPONSE]` is a decline: dropped before the reply list (`thread_fanout.py:992`, `:1072`) and never persisted. `_tracked()` mirrors `config/system.yaml:2493-2545` (`agent_reactivity_enabled`, `max_agent_rounds: 2`, `max_speakers_per_turn: 1`, `agent_next_speaker_selection_enabled`, `weight_exploration: 0.15`, `broadcast_terminator_enabled`, `scale_aware_facilitation_enabled`, `facilitation_gate_threshold: 5`, `force_facilitation_min: 0`); `max_address_extensions` (model default 1, `experience.py:531`) and `turn_mode_policy_enabled` (default False, `:574`) are not set in the file.

**Premises, checked by reading the code they drive:**

1. A room of four is advisory and of five gating under the tracked values (`facilitation_mode`, `chat_facilitator.py:188-193`); advisory sets the cap to 0, so every candidate is dispatched (`facilitate`, `:368-371`); gating with one addressed member leaves `max(0, 1 - 1) = 0` others.
2. Ranking ties are broken by `order_index` (`rank`, `:329-330`), the index in `candidate_pool`, which keeps participant order (`thread_fanout.py:565`, `:274`). With `ontology=None` department relevance is 0 for the scripted texts (no agent-type word appears in them), trust is 0.5 for all (no `trust_network`), so a member who has never spoken (recency 9999, `:290`) outranks one who has, and among never-spoken members the earlier participant wins.
3. The scripts address only through `X. Name, your read?` and `X. What do you think, Name?`, both read whole by `extract_handoff_callsign` with the roster (`crew_profile.py:1013-1047`; pinned by `test_bf1057_s2b...py:267-282`); the other scripted texts hold no comma or colon, so none reads as a vocative.
4. Convergence never fires: it needs four recent agent messages with a mean Jaccard of 0.6 (`is_converged`, `chat_facilitator.py:333-352`); the scripted texts share almost no words.
5. `classify_broadcast` is true for "what do you all think" and false for "Coolant status?" and "@O'Brien @Tucker status?" (`_BROADCAST_CUE_RE`, `thread_fanout.py:141-145`); with the policy off it alone decides broadcast mode (`:1729-1732`).
6. Replies return in `speaking_order` (`:1065-1072`).
7. (T8) `CallsignRegistry.set_callsign("operations_officer", "Miles")` sets `_type_to_callsign` and the reverse map and pops `"o'brien"` from it (`crew_profile.py:793-800`), so `get_callsign`, which `_resolve_callsigns` (`thread_fanout.py:379-397`) and the per-round hard-include (`:276-288`) call, returns `Miles` from then on, while `_roster_callsigns` (`:1586`) keeps `O'Brien`. "Miles" is no default crew callsign (`config/standing_orders/crew_profiles/*.yaml`). The hand-off parser at `:1764` gets the pre-round-0 roster as its vocabulary, but `address_pattern` falls back to the bare word where no known name fits (`callsign_grammar.py:84-89`), so case 3 of `extract_handoff_callsign` (`crew_profile.py:1066-1070`) reads `..., Miles?` as `miles` at base and head alike. `IntentBus.subscribe` replaces an agent's handler (`mesh/intent.py:473`), so the test swaps O'Brien's for one that renames and then delegates to `_make_scripted_handler` (`test_ad951...py:72-82`).

| Test | Base (fails with) | Head |
|---|---|---|
| T1 `test_a_member_addressed_in_the_round_it_spoke_answers_the_next_round[extension-budget-1]` (S1) | red: `assert [] == ['obrien1']` | green |
| T1 `[extension-budget-0]` | red: same | green (the exemption is a normal round; needs the map under `max_address_extensions: 0`) |
| T2 `test_a_member_who_declined_round_0_answers_the_handoff_as_before` (S2) | green | green |
| T3 `test_in_a_gated_room_the_captains_named_member_answers_a_handoff_from_the_other` (S3) | red: `assert ['bones1', 'one1'] == ['obrien1', 'bones1']` | green |
| T4 `test_a_broadcast_turn_keeps_every_member_once[handoff-in-the-addressees-round]` (S4, same-round addressee) | green | green |
| T4 `[handoff-a-round-later]` (S4 as measured in the item) | green | green |
| T5 `test_a_member_addressed_by_two_handoffs_answers_once` | red: `assert [] == ['obrien1']` | green |
| T6 `test_two_members_who_hand_off_to_each_other_in_one_round_each_answer_once` | red: `assert [] == ['obrien1', 'tucker1']` | green |
| T7 `test_a_same_round_handoff_in_the_last_round_uses_the_extension[one-extension]` (AD-961) | red: `assert [] == ['one1']` | green |
| T7 `[no-extension]` | green | green |
| T8 `test_a_callsign_changed_during_round_0_still_earns_the_extension` (Revision 1, review round 1 F1) | green (the base reads the map after round 0) | green; red at the candidate as reviewed (map from `_roster_callsigns`): `assert [] == ['obrien1']` |

**T8's trace** (four crew, advisory; `max_agent_rounds: 1`, one extension). Round 0: Tucker and O'Brien answer, Bones and Number One decline; O'Brien's handler renames him to Miles. Round 1, the last normal round, excludes Tucker and O'Brien (no address in round 0): Bones hands off "What do you think, Miles?", Number One declines. Past the cap, `addressed = {"miles"}`; the map read after round 0 holds `miles -> obrien1`, who did not speak in round 1, so the extension runs at base and head: O'Brien answers, Tucker and Number One decline, and the next boundary finds no address and ends. With the snapshot the map holds `o'brien`, not `miles`, so the exchange ends after round 1.

**Red-first count:** new file 11 cases: 6 red (T1 x2, T3, T5, T6, T7[one-extension]), 5 green (T2, T4 x2, T7[no-extension], T8). T8 is the discriminator against the candidate as reviewed, not against the base: red there, green at base and after Revision 1. Edited existing file: 0 cases changed (comment only).

**What it proves:** the four scenarios through the real facilitator, round loop and persistence; the bound (T7 with budget 0, T6, T1's dispatch counts); broadcast unchanged with a same-round addressee (T4 first case); the map is read after round 0, not before it (T8, through the real `CallsignRegistry`). **What it does not prove:** how often live crew address a member of their own round (no LLM runs); behaviour under an operator's local `config/system.yaml` (mirrored values, probe 4).

## 6. Implementation

### Section 1: `src/probos/routers/thread_fanout.py`

**P-TF-1** (`:1711-1719`, the callsign map)

SEARCH:
```python
        # AD-961: lower-cased callsign -> agent_id, so the extension decision can
        # tell a REAL directed address (to a participant who can answer) from a
        # false vocative opener ("Agreed," / "Well,") that extract_directed_callsign
        # also matches. Built once; Tier-2 empty => no extension ever fires.
        _callsign_to_agent: dict[str, str] = {}
        if max_addr_ext > 0:
            for _aid, _cs in _resolve_callsigns(runtime, agent_ids).items():
                if _cs:
                    _callsign_to_agent[_cs.lower()] = _aid
```

REPLACE:
```python
        # AD-961: lower-cased callsign -> agent_id, so the extension decision can
        # tell a REAL directed address (to a participant who can answer) from a
        # false vocative opener ("Agreed," / "Well,") that extract_directed_callsign
        # also matches. Built once; Tier-2 empty => no extension ever fires.
        # BF-1079 (#2143 F1): the same-round exemption below reads it too, so it is built whenever next-speaker
        # selection is on (max_address_extensions: 0 included). Read here, after round 0, not taken from the roster
        # read before it: round 0 awaits, and a callsign can change meanwhile (onboarding's naming ceremony).
        _callsign_to_agent: dict[str, str] = {}
        if next_speaker_sel:
            for _aid, _cs in _resolve_callsigns(runtime, agent_ids).items():
                if _cs:
                    _callsign_to_agent[_cs.lower()] = _aid
```

**P-TF-2** (`:1767-1798`, the exclusion moves above the budget gate and gains the exemption; `_answerable` follows it; the em dashes are in the file)

SEARCH:
```python
            # AD-961: budget gate. Within the normal cap, always continue (AD-935
            # byte-identical). PAST the cap, continue ONLY for an address to a
            # REAL participant who hasn't just spoken (a peer who can take the
            # turn) — never a false vocative opener — and only while extension
            # budget remains. Each such round consumes one extension.
            # AD-963a: broadcast mode round-robins every crew participant once,
            # bounded by the participant count (naturally finite) — it bypasses
            # the discussion cap + the AD-961 address-extension budget. Discussion
            # mode is unchanged.
            if broadcast_mode:
                if len(broadcast_spoke) >= len(agent_ids):
                    break  # every crew participant has spoken once
            elif rounds_done >= max_rounds:
                _answerable = any(
                    _callsign_to_agent.get(cs) is not None
                    and _callsign_to_agent.get(cs) not in spoke_ids
                    for cs in addressed
                )
                if not (_answerable and addr_ext_used < max_addr_ext):
                    break
                addr_ext_used += 1
            trigger = "\n".join(
                f"{r['callsign'] or r['agent_id']}: {r['text']}" for r in last
            )
            # AD-963a: exclude EVERY prior speaker in broadcast (round-robin, once
            # each); discussion excludes only the last round's speakers.
            _exclude = broadcast_spoke if broadcast_mode else spoke_ids
            try:
                nxt = await _fan_one_round(
                    runtime, store, thread_id,
                    trigger_body=trigger, trigger_speaker="", candidate_ids=agent_ids,
                    exclude_ids=_exclude,
```

REPLACE:
```python
            # AD-963a: exclude EVERY prior speaker in broadcast (round-robin, once
            # each); discussion excludes only the last round's speakers.
            # BF-1079 (#2143 F1): less every participant a reply of that round addressed. A round's replies are
            # dispatched in parallel, so a speaker addressed in its own round has not read the hand-off, and
            # AD-951's rule 1a gives it the next turn. The pool holds each member once, so an addressed member
            # answers once however many replies address it. Broadcast mode keeps every member once.
            if broadcast_mode:
                _exclude = broadcast_spoke
            else:
                _exclude = spoke_ids - {_callsign_to_agent[cs] for cs in addressed if cs in _callsign_to_agent}
            # AD-961: budget gate. Within the normal cap, always continue (AD-935
            # byte-identical). PAST the cap, continue ONLY for an address to a
            # REAL participant (a peer who can take the turn: BF-1079 keeps every
            # addressed participant out of ``_exclude``) — never a false vocative
            # opener — and only while extension budget remains. Each such round
            # consumes one extension.
            # AD-963a: broadcast mode round-robins every crew participant once,
            # bounded by the participant count (naturally finite) — it bypasses
            # the discussion cap + the AD-961 address-extension budget. Discussion
            # mode is unchanged.
            if broadcast_mode:
                if len(broadcast_spoke) >= len(agent_ids):
                    break  # every crew participant has spoken once
            elif rounds_done >= max_rounds:
                _answerable = any(cs in _callsign_to_agent for cs in addressed)
                if not (_answerable and addr_ext_used < max_addr_ext):
                    break
                addr_ext_used += 1
            trigger = "\n".join(
                f"{r['callsign'] or r['agent_id']}: {r['text']}" for r in last
            )
            try:
                nxt = await _fan_one_round(
                    runtime, store, thread_id,
                    trigger_body=trigger, trigger_speaker="", candidate_ids=agent_ids,
                    exclude_ids=_exclude,
```

**P-TF-3** (`:1694-1697`, the cascade's comment; Revision 1, review round 1 F2; the em dash is in the file)

SEARCH:
```python
    # AD-935: bounded synchronous agent-to-agent cascade. Each extra round fans
    # the PREVIOUS round's new agent messages to the OTHER crew (excluding that
    # round's speakers — an agent never reacts to its own message), gated by the
    # AD-915 convergence gate, [NO_RESPONSE] declines, and the round cap. The
```

REPLACE:
```python
    # AD-935: bounded synchronous agent-to-agent cascade. Each extra round fans
    # the PREVIOUS round's new agent messages to the crew. Discussion mode
    # excludes that round's speakers except (BF-1079, #2143 F1) each participant
    # a reply of that round addressed: it has not read the hand-off, so it
    # answers it and sees its own reply of that round in the same trigger.
    # Broadcast mode excludes every member who has spoken (AD-963a). Rounds are
    # gated by the AD-915 convergence gate, [NO_RESPONSE] declines, and the
    # round cap. The
```

Notes for the Builder: P-TF-1 keeps the base's call; `_resolve_callsigns` keeps its three callers (`:615`, `:1586`, `:1717`). Do not build the map from `_roster_callsigns` (D3, M8). `cs` in the set comprehension is local to it. P-TF-3 is text only (4 lines become 8); the next line of the file, `# cap is the hard backstop; ...`, and the rest of the comment are unchanged. In broadcast mode `_exclude` is the same object as before (`broadcast_spoke`, unmodified between the old and new position).

### Section 2: `tests/test_bf1057_s2b_handoff_parsers.py`

**P-T57-1** (`:314-317`, the comment above `_GATED_ROOM`; no code changes)

SEARCH:
```python
# gated by max_speakers_per_turn: 1 (AD-956). A room of 2-4 is advisory there: every member may answer in
# round 0, and when every member answered round 0, the next round, which excludes the last round's speakers,
# has no one left for a hand-off; a member who declined stays eligible (#2143 F1).
# That is pre-existing and not pinned here (contract section 15, F4).
```

REPLACE:
```python
# gated by max_speakers_per_turn: 1 (AD-956). A room of 2-4 is advisory there: every member may answer in
# round 0. The next round excludes the last round's speakers except a member a reply of that round addressed
# (BF-1079, #2143 F1); a member who declined stays eligible. tests/test_bf1079_same_round_addressee.py pins
# both, in rooms of four and of five.
```

### Section 3: `tests/test_bf1079_same_round_addressee.py` (new file, full)

```python
"""BF-1079 (#2143 F1): a member handed the turn in the round it also spoke in answers the next round.

Contract: prompts/bf-1079-hand-off-addressee-answers-the-next-round.md. A cascade round's replies are dispatched in
parallel, so a member addressed by a reply of the round it also spoke in has not read the hand-off. In discussion mode
that member stays eligible for the next round; broadcast mode keeps every member once (AD-963a). The cases run
group_chat_fanout over test_ad951's environment (real ChatThreadStore, real IntentBus, scripted agents) with the real
CallsignRegistry over the default crew, under the turn-taking values of the tracked config/system.yaml, mirrored.
No LLM runs and no test waits on the clock.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from probos.cognitive.chat_facilitator import facilitation_mode
from probos.config import GroupChatConfig
from probos.routers.thread_fanout import classify_broadcast, group_chat_fanout
from probos.types import IntentMessage, IntentResult
from tests.test_ad951_next_speaker_selection import _build_env, _make_scripted_handler
from tests.test_bf1057_s2a_captain_entry_points import _registry

_ROOM = {
    "tucker1": "training_officer", "bones1": "diagnostician", "obrien1": "operations_officer", "one1": "architect",
}
_GATED_ROOM = {**_ROOM, "troi1": "counselor"}
_DECLINE = "[NO_RESPONSE]"
_TO_OBRIEN = "The coolant drifted overnight. O'Brien, your read?"
_DISCUSSION = "Coolant status?"
_QUIET_FIVE = {
    "tucker1": [_TO_OBRIEN],
    "bones1": ["Crew vitals look steady."],
    "obrien1": ["Valves checked twice already.", "Pressure holds at nominal."],
    "one1": ["Plan stands as briefed."],
    "troi1": ["Morale holds."],
}


def _tracked(**overrides: Any) -> GroupChatConfig:
    """The group_chat turn-taking values of the tracked config/system.yaml (:2493-2545), mirrored rather than read so
    an operator's local file cannot move them. max_address_extensions and turn_mode_policy_enabled are not set there
    and keep their model defaults (1 and False). ``overrides`` replace single values."""
    values: dict[str, Any] = {
        "agent_reactivity_enabled": True, "max_agent_rounds": 2, "max_speakers_per_turn": 1,
        "agent_next_speaker_selection_enabled": True, "weight_exploration": 0.15,
        "broadcast_terminator_enabled": True, "scale_aware_facilitation_enabled": True,
        "facilitation_gate_threshold": 5, "force_facilitation_min": 0,
    }
    values.update(overrides)
    return GroupChatConfig(**values)


async def _fan(
    tmp_path: Path, gc: GroupChatConfig, scripts: dict[str, list[str]], agents: dict[str, str], body: str,
) -> tuple[list[str], list[str], Counter[str]]:
    """One Captain turn: the reply agent ids and texts in order, and how often each agent was dispatched."""
    store, runtime, dispatched = _build_env(tmp_path, agents=agents, callsigns={}, scripts=scripts, gc=gc)
    runtime.callsign_registry = _registry()
    thread = store.create_thread(title="room", participants=list(agents))
    captain = store.append_message(thread.id, author_id="captain", role="captain", body=body)
    replies = await group_chat_fanout(runtime, thread.id, captain_body=body, captain_msg=captain)
    return (
        [reply["agent_id"] for reply in replies],
        [reply["text"] for reply in replies],
        Counter(entry["agent_id"] for entry in dispatched),
    )


@pytest.mark.parametrize("extensions", [1, 0], ids=["extension-budget-1", "extension-budget-0"])
async def test_a_member_addressed_in_the_round_it_spoke_answers_the_next_round(tmp_path: Path, extensions: int) -> None:
    """Item F1, four crew who all answered round 0. Tucker's round-0 reply hands off to O'Brien, who spoke in round 0
    too. Before this change round 1 excluded all four and the exchange ended after four replies. Now O'Brien alone is
    eligible and answers round 1 once; round 2 offers the other three, who decline. The exemption is a normal round,
    so the extension budget does not matter."""
    assert facilitation_mode(len(_ROOM), threshold=5) == "advisory"  # premise: every member may answer round 0
    assert not classify_broadcast(_DISCUSSION)  # premise: a discussion turn
    scripts = {
        "tucker1": [_TO_OBRIEN, _DECLINE],
        "bones1": ["Crew vitals look steady.", _DECLINE],
        "obrien1": ["Valves checked twice already.", "Pressure holds at nominal."],
        "one1": ["Plan stands as briefed.", _DECLINE],
    }
    gc = _tracked(max_address_extensions=extensions)
    ids, texts, calls = await _fan(tmp_path, gc, scripts, _ROOM, _DISCUSSION)
    assert sorted(ids[:4]) == sorted(_ROOM)
    assert ids[4:] == ["obrien1"]
    assert texts[4] == "Pressure holds at nominal."
    assert calls == {"tucker1": 2, "bones1": 2, "obrien1": 2, "one1": 2}


async def test_a_member_who_declined_round_0_answers_the_handoff_as_before(tmp_path: Path) -> None:
    """Item F1, a room of four where O'Brien declined round 0. He did not speak, so he was eligible before this change
    and still is: there is no one to exempt."""
    scripts = {
        "tucker1": [_TO_OBRIEN, _DECLINE],
        "bones1": ["Crew vitals look steady.", _DECLINE],
        "obrien1": [_DECLINE, "Pressure holds at nominal."],
        "one1": ["Plan stands as briefed.", _DECLINE],
    }
    ids, texts, _ = await _fan(tmp_path, _tracked(), scripts, _ROOM, _DISCUSSION)
    assert ids == ["tucker1", "bones1", "one1", "obrien1"]
    assert texts[3] == "Pressure holds at nominal."


async def test_in_a_gated_room_the_captains_named_member_answers_a_handoff_from_the_other(tmp_path: Path) -> None:
    """Item F1, a room of five (gated: one speaker who is not addressed). The Captain's @O'Brien @Tucker brings both
    into round 0 and Tucker hands off to O'Brien. Before this change round 1 excluded both, so Bones answered and then
    Number One. Now O'Brien answers round 1 (an addressed member fills the cap of one, so no one else joins it) and
    Bones answers round 2."""
    assert facilitation_mode(len(_GATED_ROOM), threshold=5) == "gating"  # premise
    assert not classify_broadcast("@O'Brien @Tucker status?")  # premise: a discussion turn
    ids, _, calls = await _fan(tmp_path, _tracked(), _QUIET_FIVE, _GATED_ROOM, "@O'Brien @Tucker status?")
    assert sorted(ids[:2]) == ["obrien1", "tucker1"]
    assert ids[2:] == ["obrien1", "bones1"]
    assert calls["obrien1"] == 2


@pytest.mark.parametrize(("body", "expected"), [
    ("@O'Brien @Tucker what do you all think about the coolant?", ["tucker1", "obrien1", "bones1", "one1", "troi1"]),
    ("@O'Brien what do you all think about the coolant?", ["obrien1", "tucker1", "bones1", "one1", "troi1"]),
], ids=["handoff-in-the-addressees-round", "handoff-a-round-later"])
async def test_a_broadcast_turn_keeps_every_member_once(tmp_path: Path, body: str, expected: list[str]) -> None:
    """Item F1, a broadcast turn (AD-963a) in a gated room of five: each member answers once, and O'Brien, handed the
    turn after he spoke, is not asked again, whether Tucker's hand-off came in O'Brien's own round (first case) or a
    round later (the case the item measured)."""
    assert classify_broadcast(body)  # premise: turn_mode_policy_enabled is off, so this cue decides broadcast mode
    ids, _, _ = await _fan(tmp_path, _tracked(), _QUIET_FIVE, _GATED_ROOM, body)
    assert ids == expected


async def test_a_member_addressed_by_two_handoffs_answers_once(tmp_path: Path) -> None:
    """Tucker and Bones both hand off to O'Brien in round 0, where all four answered. His callsign is in the addressed
    set once and he is in the pool once, so round 1 dispatches him once and he answers once."""
    scripts = {
        "tucker1": [_TO_OBRIEN, _DECLINE],
        "bones1": ["Crew vitals look steady. What do you think, O'Brien?", _DECLINE],
        "obrien1": ["Valves checked twice already.", "Pressure holds at nominal."],
        "one1": ["Plan stands as briefed.", _DECLINE],
    }
    ids, _, calls = await _fan(tmp_path, _tracked(), scripts, _ROOM, _DISCUSSION)
    assert ids[4:] == ["obrien1"]
    assert calls["obrien1"] == 2


async def test_two_members_who_hand_off_to_each_other_in_one_round_each_answer_once(tmp_path: Path) -> None:
    """Tucker hands off to O'Brien and O'Brien to Tucker in round 0. Both were addressed in their own round, so round 1
    holds exactly the two of them; round 2 offers Bones and Number One, who decline, and the exchange ends."""
    scripts = {
        "tucker1": [_TO_OBRIEN, "Loop A is the one to watch."],
        "bones1": ["Crew vitals look steady.", _DECLINE],
        "obrien1": ["Valves checked twice already. Tucker, your read?", "Pressure holds at nominal."],
        "one1": ["Plan stands as briefed.", _DECLINE],
    }
    ids, _, calls = await _fan(tmp_path, _tracked(), scripts, _ROOM, _DISCUSSION)
    assert sorted(ids[4:]) == ["obrien1", "tucker1"]
    assert calls == {"tucker1": 2, "bones1": 2, "obrien1": 2, "one1": 2}


@pytest.mark.parametrize(("extensions", "tail", "tail_texts"), [
    (1, ["one1"], ["Loop B is the priority."]),
    (0, [], []),
], ids=["one-extension", "no-extension"])
async def test_a_same_round_handoff_in_the_last_round_uses_the_extension(
    tmp_path: Path, extensions: int, tail: list[str], tail_texts: list[str],
) -> None:
    """AD-961 with one normal cascade round. Round 0: Tucker and O'Brien answer, Bones and Number One decline. Round 1,
    the last normal round: Bones and Number One answer, and Bones hands off to Number One. Before this change Number
    One had spoken in that round, so no address was answerable and the exchange ended. Now the one extension round
    runs: Number One answers it, and Tucker and O'Brien, offered it too in an advisory room, decline. With no
    extension budget the exchange ends at the cap as before."""
    scripts = {
        "tucker1": ["Loop reads warm.", _DECLINE],
        "bones1": [_DECLINE, "Crew vitals look steady. What do you think, Number One?"],
        "obrien1": ["Valves checked twice already.", _DECLINE],
        "one1": [_DECLINE, "Plan stands as briefed.", "Loop B is the priority."],
    }
    gc = _tracked(max_agent_rounds=1, max_address_extensions=extensions)
    ids, texts, _ = await _fan(tmp_path, gc, scripts, _ROOM, _DISCUSSION)
    assert ids[:4] == ["tucker1", "obrien1", "bones1", "one1"]
    assert ids[4:] == tail
    assert texts[4:] == tail_texts


async def test_a_callsign_changed_during_round_0_still_earns_the_extension(tmp_path: Path) -> None:
    """Review round 1 F1: the callsign map is read after round 0, as before this change, not taken from the roster read
    before it. Round 0 awaits, and onboarding's naming ceremony renames a member in the registry meanwhile; here
    O'Brien's round-0 handler renames him to Miles. Round 1, the last normal round: Bones hands off to Miles. Miles did
    not speak in round 1, so the one extension round runs and he answers it. A map built from the pre-round-0 roster
    holds O'Brien, not Miles, and the exchange would end at the cap."""
    scripts = {
        "tucker1": ["Loop reads warm.", _DECLINE],
        "bones1": [_DECLINE, "Crew vitals look steady. What do you think, Miles?"],
        "obrien1": ["Valves checked twice already.", "Pressure holds at nominal."],
        "one1": [_DECLINE],
    }
    store, runtime, dispatched = _build_env(
        tmp_path, agents=_ROOM, callsigns={}, scripts=scripts, gc=_tracked(max_agent_rounds=1),
    )
    callsigns = _registry()
    runtime.callsign_registry = callsigns
    scripted = _make_scripted_handler("obrien1", scripts["obrien1"], dispatched)

    async def _named_during_round_0(intent: IntentMessage) -> IntentResult:
        callsigns.set_callsign("operations_officer", "Miles")  # what the naming ceremony does; idempotent
        return await scripted(intent)

    runtime.intent_bus.subscribe("obrien1", _named_during_round_0, intent_names=["direct_message"])
    thread = store.create_thread(title="room", participants=list(_ROOM))
    captain = store.append_message(thread.id, author_id="captain", role="captain", body=_DISCUSSION)
    replies = await group_chat_fanout(runtime, thread.id, captain_body=_DISCUSSION, captain_msg=captain)
    ids = [reply["agent_id"] for reply in replies]
    assert callsigns.get_callsign("operations_officer") == "Miles"  # premise: the rename took
    assert callsigns.resolve("O'Brien") is None  # premise: set_callsign dropped the old name
    assert sorted(ids[:2]) == ["obrien1", "tucker1"]
    assert ids[2:3] == ["bones1"]
    assert ids[3:] == ["obrien1"]
    assert replies[3]["text"] == "Pressure holds at nominal."
```

## 7. Mutation table (to execute; not run)

| # | Mutant (on the overlay of section 6) | Killers |
|---|---|---|
| M1 | P-TF-1: guard back to `if max_addr_ext > 0:` | T1[extension-budget-0] (`[] == ['obrien1']`: the map is empty, nothing is exempted) |
| M2 | P-TF-2: option (b), `_exclude = broadcast_spoke - {addressed participants}` in broadcast mode | T4[handoff-in-the-addressees-round] (O'Brien answers round 1 again: six replies, `['tucker1', 'obrien1', 'obrien1', ...]`) |
| M3 | P-TF-2: discussion back to `_exclude = spoke_ids` | T1 x2, T5 (`[] == ['obrien1']`), T3 (`['bones1', 'one1'] == ...`), T6, T7[one-extension] |
| M4 | P-TF-2: `_answerable` back to "participant not in `spoke_ids`" | T7[one-extension] (`[] == ['one1']`) |
| M5 | P-TF-2: discussion excludes nobody (`_exclude = set()`) | T1 (round 2 dispatches O'Brien again: `['obrien1', 'obrien1'] == ['obrien1']`), T6 (dispatch counts 3) |
| M6 | P-TF-2: drop `if cs in _callsign_to_agent` from the comprehension | `test_ad951...py::test_non_participant_handoff_is_ignored` ("Picard," gives `picard`: KeyError out of `group_chat_fanout`), `test_ad961...py::test_no_address_in_last_round_does_not_extend` ("Agreed," gives `agreed`) |
| M7 | P-TF-2: `_answerable = True` | `test_ad961...py::test_no_address_in_last_round_does_not_extend` (an extension runs: three replies, not two) |
| M8 | P-TF-1: map from `_roster_callsigns.items()` (the pre-round-0 snapshot; the candidate as reviewed) | T8 (`[] == ['obrien1']`: the map holds `o'brien`, not `miles`, so the address is not answerable). Not equivalent (Revision 1): the snapshot is read before round 0 awaits |

**Totals:** 8 to kill, 0 equivalent. Killers are predictions from the code read. One campaign of record on the overlay of section 6 against base `a5d62fd2aed1`, recording the sha256 of `thread_fanout.py`, the new test file and `test_bf1057_s2b...py`; rerun only the mutants whose file differs. Test set: the new file, `test_ad951_next_speaker_selection.py`, `test_ad961_cascade_extend.py`, `test_ad963a_broadcast_terminator.py`, `test_bf1057_s2b_handoff_parsers.py`.

## 8. What This Does NOT Change

- Broadcast mode (AD-963a), its cumulative `broadcast_spoke` and its stop rule.
- AD-956's advisory widening, `facilitation_mode`, the facilitator's ranking, cap and convergence gate (`chat_facilitator.py`).
- Round 0, AD-970's opener exclusion, `extract_handoff_callsign` and the callsign grammar, BF-636's retry.
- `max_agent_rounds`, `max_address_extensions` and their defaults; no config field, event type, store, API or HXI file.
- `_fan_one_round`'s signature and the number of its call sites (two).

## 9. Acceptance Criteria

1. Section 6 applies to base `a5d62fd2aed1`: every SEARCH once. After the build `git status` shows only the three files of section 6 (plus this prompt and the trackers in their own commits).
2. Red-first (the new file on the base `src`): 11 cases, 6 red with the messages of section 5, 5 green (T8 among them). Discriminator (optional, Revision 1): T8 on the candidate as reviewed (`9c4d8e7e9..2588b7b9c`, map from `_roster_callsigns`) is red with `assert [] == ['obrien1']`. `test_bf1057_s2b_handoff_parsers.py` with P-T57-1: its base count, all green.
3. The focused command passes at `-n 0`.
4. The campaign kills M1-M8 (M8 by T8).
5. `uvx ruff check src/probos/routers/thread_fanout.py tests/test_bf1079_same_round_addressee.py tests/test_bf1057_s2b_handoff_parsers.py` is clean.
6. `python -P scripts/check_architecture_principles.py --check` and `python -P scripts/check_store_registry.py --check` report nothing new. Spans: `thread_fanout.py` holds no class (`^class ` matches nothing), so no SRP trigger can move; the new test file defines no class. For the record, `group_chat_fanout` spans `:1539-1823` = 285 lines at base and 296 at head (+3 by P-TF-1, 9 lines to 12; +4 by P-TF-2, 32 to 36; +4 by P-TF-3, 4 to 8). No import, `create_task` or database call is added.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Focused command** (18 files and 1 node id, the node id last):

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1079_same_round_addressee.py tests/test_bf1057_s2b_handoff_parsers.py tests/test_bf1057_s2a_captain_entry_points.py tests/test_ad951_next_speaker_selection.py tests/test_ad961_cascade_extend.py tests/test_ad935_group_reactivity.py tests/test_ad963a_broadcast_terminator.py tests/test_ad963b_broadcast_weight_tilt.py tests/test_ad956_scale_aware_facilitation.py tests/test_ad915_turn_taking_facilitator.py tests/test_ad914_group_chat_fanout.py tests/test_ad967_room_roster.py tests/test_ad970_agent_kickoff.py tests/test_bf636_empty_result_thinning.py tests/test_bf790_fanout_denial_not_retried.py tests/test_ad933_group_chat_escalation.py tests/test_ad1378_s0_entry_points.py tests/test_bf1074_fanout_log_level_announce_name_queue_order.py "tests/test_ad1378_s0_turn_provenance.py::test_only_the_captains_round_zero_passes_captain_turn" -q -n 0
```

Expected: 11 cases in the new file, all green; every other entry at its base count, all green.

## 10. Verified Against Codebase (2026-12-15, `a5d62fd2aed1`)

Grep tool (shown as `grep -n`), Read tool and Bash:

```
git rev-parse HEAD                                   a5d62fd2aed109d8dec848d3a1d678d196d69495
git diff --stat 798d32bf HEAD -- thread_fanout.py test_bf1057_s2b... test_bf1057_s2a... chat_facilitator.py test_ad951...
  thread_fanout.py +4/-2, test_bf1057_s2a... -12, test_bf1057_s2b... +2/-1 (wave 3, BF-1074)
git log --oneline -3 -- tests/test_bf1057_s2b_handoff_parsers.py src/probos/routers/thread_fanout.py
  3d7b2370d #2143: the fan-out logs a lost hard-include set at WARNING, ...

grep -n "_exclude|spoke_ids|broadcast_spoke|_answerable|max_addr_ext|addressed|def group_chat_fanout|def _fan_one_round|exclude_ids" src/probos/routers/thread_fanout.py
  525: async def _fan_one_round(     533: exclude_ids: set[str],     565: candidate_pool = [a for a in candidate_ids if a not in exclude_ids]
  1539: async def group_chat_fanout(  1710: max_addr_ext = int(getattr(cfg, "max_address_extensions", 1)) if next_speaker_sel else 0
  1716: if max_addr_ext > 0:          1744: spoke_ids = {r["agent_id"] for r in last if r.get("agent_id")}
  1759: addressed: set[str] = set()   1777: if len(broadcast_spoke) >= len(agent_ids):
  1780: _answerable = any(            1793: _exclude = broadcast_spoke if broadcast_mode else spoke_ids
  1798: exclude_ids=_exclude,         1819: broadcast_spoke |= {...}
Read thread_fanout.py:1539-1823 (group_chat_fanout whole), :222-309 (_assemble_speaker_signals; mentioned = cl in addressed_callsigns :286-289),
  :525-653 (_fan_one_round; pool :565, facilitator :581-594), :836-848 (BF-636 retry only on empty), :1060-1079 (gather, declines dropped :1072),
  :379-397 (_resolve_callsigns), :141-162 (_BROADCAST_CUE_RE, classify_broadcast), :183-190 (crew_agent_participants)
  1586: _roster_callsigns = _resolve_callsigns(runtime, agent_ids)
  1705: next_speaker_sel = getattr(cfg, "agent_next_speaker_selection_enabled", False)
Read src/probos/cognitive/chat_facilitator.py:167-193 (facilitation_mode), :285-331 (rank, tiebreak :330), :333-352 (is_converged), :354-371 (facilitate)
grep -n "class GroupChatConfig|max_address_extensions" src/probos
  config_models/experience.py:443 class GroupChatConfig   :531 max_address_extensions: int = 1
grep -n "^    (weight_exploration|force_facilitation_min|facilitation_gate_threshold|...)" experience.py
  :451 max_speakers_per_turn: int = 0  :473 weight_exploration  :561 broadcast_terminator_enabled  :574 turn_mode_policy_enabled  :590-592
Read config/system.yaml:2485-2552 (group_chat: 2493 agent_reactivity_enabled: true, 2494 max_agent_rounds: 2, 2503 max_speakers_per_turn: 1,
  2509 agent_next_speaker_selection_enabled: true, 2517 weight_exploration: 0.15, 2537 broadcast_terminator_enabled: true, 2543-2545)
grep -n "def load_config" src/probos/config.py      4187: def load_config(path: str | Path) -> SystemConfig:
grep -n "def extract_handoff_callsign" src/probos/crew_profile.py   1013 (docstring :1014-1047: cases 1-4, known names whole)
Read tests/test_ad951_next_speaker_selection.py:1-106 (_build_env :85-103, scripted handler :72-82), :200-305
Read tests/test_bf1057_s2b_handoff_parsers.py:1-40, :236-360 (_room :250-257, comment :312-317, _tracked_facilitation :321-327)
grep -n "^def _registry" tests/test_bf1057_s2a_captain_entry_points.py   223 (premises :227-229)
Read tests/test_ad961_cascade_extend.py:1-254; tests/test_bf636_empty_result_thinning.py:195-260; tests/test_bf790_fanout_denial_not_retried.py:110-158
Read tests/test_ad933_group_chat_escalation.py:645-704 (spy reads kwargs["exclude_ids"]), :1755-1794, :305-318
Read tests/test_ad1378_s0_turn_provenance.py:336-354 (two _fan_one_round calls)
grep -n "group_chat_fanout|_fan_one_round\(" src                  routers/threads.py:573,594; proactive.py:4809-4810; memory_security.py:67 (a source tag)
grep -n "^class " src/probos/routers/thread_fanout.py             (no match)
grep -n "SRP_MAX_BODY_LINES|SRP_MAX_DIRECT_METHODS" scripts/check_architecture_principles.py   187: 500   188: 15

Revision 1 (2026-12-15, on 2d4fcbc65; `git diff --stat a5d62fd2aed1 HEAD` over thread_fanout.py, crew_profile.py,
callsign_grammar.py and the three test files of the rig: empty):
grep -n "_roster_callsigns|_resolve_callsigns\(|_callsign_to_agent|never reacts" src/probos/routers/thread_fanout.py
  615: _callsign_by_agent = _resolve_callsigns(runtime, candidate_pool)    1586: _roster_callsigns = _resolve_callsigns(runtime, agent_ids)
  1638-1639, 1675: round-0 reads of _roster_callsigns (before round 0)    1696: round's speakers — an agent never reacts to its own message
  1717: for _aid, _cs in _resolve_callsigns(runtime, agent_ids).items():  1764: extract_handoff_callsign(..., known_callsigns=_roster_callsigns.values())
Read thread_fanout.py:1688-1767 (round 0 ends :1691; comment :1694-1702; map :1711-1719; loop :1743)
Read crew_profile.py:701-800   793: def set_callsign  798: self._callsign_to_type.pop(old.lower(), None)  775: def get_callsign
Read agent_onboarding.py:332-345   336: chosen_callsign = await self.run_naming_ceremony(agent)   341: self._callsign_registry.set_callsign(...)
Read crew_profile.py:1013-1083 (case 3 :1066-1070); callsign_grammar.py:70-89 (word fallback :84-89)
grep -n "def subscribe" -A16 src/probos/mesh/intent.py   473: self._subscribers[agent_id] = handler
grep -n "^callsign:" config/standing_orders/crew_profiles   16 profiles; no "Miles"
Read tests/test_ad951_next_speaker_selection.py:23-103 (imports :35 IntentMessage, IntentResult; _make_scripted_handler :72)
```

## 11. Absence Verified (2026-12-15)

| # | Claim | Run (pattern, paths) | Found | Why the pattern could fail | Holds |
|---|---|---|---|---|---|
| A1 | No BF-1079 prompt or test exists | Glob `prompts/bf-107*.md`; the wave 5 plan's enumeration (comment 7727581141) | BF-1070 to BF-1077 only | a file named for BF-1079 would match the glob | yes |
| A2 | No test reads the changed locals or patches `_resolve_callsigns` | Grep `_resolve_callsigns\|_callsign_to_agent\|spoke_ids\|broadcast_spoke\|_answerable\|_exclude\b\|addr_ext_used` over the repo, `prompts/` excluded | `thread_fanout.py` only, plus `DECISIONS.md`, `PROGRESS.md`, `issue-2143-body.md`; `tests/test_ad1195_durable_event_seam.py` and `substrate/durable_events.py` hit only `not_answerable` (another feature) | a source scan or monkeypatch must spell the literal name | yes |
| A3 | Next-speaker selection is on in only six test files | Grep `agent_next_speaker_selection_enabled` over the repo, `prompts/` excluded | tests: ad933 (`:682` False, `:1772` True), ad951, ad961, bf1057_s2b, bf636, bf790; ad1270e2c (`:152`, a config model dump, False) | any test enabling it by keyword, dict or attribute names the field | yes; each True site read: every round has one speaker or two members, so no addressee spoke in the addressing round |
| A4 | No group fan-out test builds its config from a mock (a mock's attributes are truthy, which would turn on next-speaker selection) | Grep `group_chat\s*=\s*(MagicMock\|Mock)\|runtime\.config\s*=\s*(MagicMock\|Mock)\(\|config=(MagicMock\|Mock)\(` over `tests/` | 23 files, none among the 55 files that name `group_chat_fanout` or `thread_fanout` | a mock built by these three spellings matches; **limit:** a mock assembled in a helper under another spelling would not | yes, within the limit (probe 5) |
| A5 | No doc, config comment or standing order states the exclusion rule in a form this changes | Grep `(exclud\w* (the )?(last\|prior\|previous) round\|round's (own )?speakers\|max_address_extensions)` over `docs/`, `config/`, `src/` | `thread_fanout.py`, `experience.py:531`, `config-reference.md:930` and `config-facade-baseline.yaml` (tables without text), `roadmap.md:662` (tracker history), `config/system.yaml:2499` (BF-614's comment, still true: the round's speakers are excluded, less the addressees) | the rule is described with these words where described | yes |
| A7 (Revision 1) | After Revision 1 this slice adds no read of `_roster_callsigns` | Grep `_roster_callsigns` in `thread_fanout.py` on 2d4fcbc65; section 6's REPLACE blocks | base: `:1586` (the read), `:1587`, `:1638-1639`, `:1675` (round 0, before its await), `:1764` (BF-1057 slice 2b's parser vocabulary, unchanged); section 6 adds none | a read must spell the name | yes; `:1764` is the pre-existing snapshot read inside the cascade (blind spot 6, follow-up F3) |
| A6 | No other `src` caller of `group_chat_fanout` | Grep `group_chat_fanout\|_fan_one_round\(` over `src/` | `routers/threads.py:594`, `proactive.py:4810` (callers); `memory_security.py:67` (a string tag); docstrings | a call must spell the name; **limit:** a `getattr` or alias call would not match (probe 5) | yes |

## 12. Check again at build time (probes for the orchestrator)

1. `python -P scripts/check_architecture_principles.py --check`: nothing new. Asserts no SRP, layer, database or task finding moved; a failure means an import or call was added that section 6 does not show.
2. `python -P scripts/check_store_registry.py --check`: nothing new. No store is touched; a failure means the tree differs from this base.
3. Red-first: the new file against the base `src` gives 6 failed / 5 passed with the messages of section 5 (T8 passes at base; it is red only at the candidate as reviewed). A different red set means a premise of section 5 is wrong (most likely premise 2, the tiebreak): stop and send the output to the Architect.
4. Mirror check: `python -c "from probos.config import load_config; g = load_config('config/system.yaml').group_chat; print(g.agent_reactivity_enabled, g.max_agent_rounds, g.max_speakers_per_turn, g.agent_next_speaker_selection_enabled, g.weight_exploration, g.broadcast_terminator_enabled, g.scale_aware_facilitation_enabled, g.facilitation_gate_threshold, g.force_facilitation_min, g.max_address_extensions, g.turn_mode_policy_enabled)"` in a clean checkout prints `True 2 1 True 0.15 True True 5 0 1 False`. Another output means the tracked file moved and `_tracked()` is stale.
5. AST census (the bridge could not run Python): every `ast.Call` in `src/` whose callee name is `group_chat_fanout` or `_fan_one_round`, following imports and module-level aliases, gives exactly `threads.py:594`, `proactive.py:4810`, `thread_fanout.py:1676` and the cascade call; and every test module that assigns a `Mock`/`MagicMock` to anything named `group_chat` or `config` and also calls `group_chat_fanout` (expected: none). A hit outside these lists is a consumer this contract did not see.
6. Optional live-shape probe: run S1 and S3 of section 5 with `load_config('config/system.yaml').group_chat` in place of `_tracked()` (the way the slice 2b reviewers measured); the results must equal the head column.

## 13. Prior Art and Blind Spots

**Internal.** AD-951 (rule 1a, `DECISIONS.md:7069-7073`; its composition note at `:7071` is the premise this slice corrects), BF-619 (end-of-turn hand-offs), AD-961 (extension budget), AD-963a (broadcast), AD-956 (advisory rooms), BF-1057 slice 2b (whole callsigns). AD-951 cites conversation analysis's turn-allocation rule 1a ("current speaker selects next"); the rule assumes the selected speaker heard the selection, which a parallel round breaks.

**External** (one search; most of this is ProbOS-specific plumbing). AutoGen 0.2/AG2 `GroupChat` and AutoGen 0.4 `SelectorGroupChat`/`RoundRobinGroupChat` pick one speaker per turn, so an addressee has always read the message that selects it; AG2's `allow_repeat_speaker` can be a list of agents that may speak twice running ([AG2 GroupChat](https://docs.ag2.ai/docs/api-reference/autogen/GroupChat), [AutoGen 0.2 groupchat](https://microsoft.github.io/autogen/0.2/docs/reference/agentchat/groupchat), [autogen_agentchat.teams](https://microsoft.github.io/autogen/dev/reference/python/autogen_agentchat/autogen_agentchat.teams.html)). Adapted: a targeted repeat (only the addressed member) rather than a general allow-repeat flag; ProbOS needs it because its rounds are parallel. Reference-project row (`docs/research/reference-projects.md:46`, AutoGen, last reviewed 2026-11-02, interval 180 days, not overdue on 2026-12-15): suggested addition for the orchestrator, "BF-1079 (#2143) Prior Art, `prompts/bf-1079-hand-off-addressee-answers-the-next-round.md` (speaker selection is one per turn; AG2's `allow_repeat_speaker` list; nothing to absorb)"; this draft edits no other file.

**Blind spots:**
1. Two participants with one callsign: the map keeps the last (`_callsign_to_agent[_cs.lower()] = _aid`), so only that one is exempted; the hard-include matches both by callsign. The same ambiguity predates this slice; the default crew has unique callsigns. Recorded.
2. A same-round addressee whose round reply already covered the point is asked again: one more dispatch; it may decline (`[NO_RESPONSE]`), which ends nothing else.
3. AD-970's kickoff path (`proactive.py:4810`) gets the same rule; its round 0 excludes the opener, which is not a same-round speaker.
4. An exempt answer is hard-included past the convergence gate, like any addressed member (AD-951).
5. More persisted messages and episodes per turn (one per exempt answer); no schema change.
6. (Revision 1, corrected in Revision 2) A callsign that changes during a cascade. The map is read once per cascade, after round 0, as at the base, so a rename during round 0 counts (T8); a rename during a later round does not reach the map until the next turn, as at the base. The hand-off parser's vocabulary at `:1764` is the pre-round-0 roster (BF-1057 slice 2b, unchanged here): a callsign renamed to one plain word is still read by the word fallback, but a name that the fallback does not match as one word, a hyphenated one (the naming policy accepts `Miles-Edward`) or a multi-word one, gives `None`: the address is not recognised and the exchange ends at the cap, at base and head alike (the reviewer's probe). Recorded as follow-up F3.

## 14. Rollout

**Commits** (explicit paths; never `git add -A`):
1. `#2143: the build prompt of wave 5 slice 2: the hand-off addressee answers the next round (Refs #2143)` (this file).
2. `#2143: a member handed the turn in the round it also spoke in answers the next round of the group chat (Refs #2143)` (`src/probos/routers/thread_fanout.py`, `tests/test_bf1079_same_round_addressee.py`, `tests/test_bf1057_s2b_handoff_parsers.py`).
3. `#2143: the tracker entries of wave 5 slice 2 (Refs #2143)`.

PROGRESS.md entry:
```
**BF-1079 (2026-12-15), #2143 F1 -- a member handed the turn in the round it also spoke in answers the next round of the group chat.**
- **Cause.** Each cascade round of `group_chat_fanout` (`routers/thread_fanout.py`) excluded every speaker of the previous round before the facilitator ran. A round's replies are dispatched in parallel, so when a reply handed the turn to a member who spoke in that same round (any advisory room of 2-4, or two members the Captain @-named in one turn), that member had not read the hand-off and was still left out, and AD-961's extension did not count the address as answerable. AD-951's rule 1a promises the addressee the next turn.
- **Change.** In discussion mode the next round excludes the last round's speakers less every participant a reply of that round addressed, and past the round cap AD-961 counts an address to any participant as answerable. The callsign map is built whenever next-speaker selection is on, read from the registry once per cascade after the first round, as before, so a member renamed during that round to a one-word callsign is still recognised by the new name. Broadcast mode keeps every member once; `max_agent_rounds` and `max_address_extensions` bound the exchange as before. Contract `prompts/bf-1079-hand-off-addressee-answers-the-next-round.md`.
- **The Captain sees.** In a room of four where everyone answered and one member handed the turn to another, that member now answers once in the next round instead of the exchange ending. In a room of five where the Captain @-named two members and one handed off to the other, the addressed member answers the next round, ahead of the next unnamed member. A member who declined round 0 answers as before; a broadcast turn is unchanged.
- **Recorded, not done.** Two members with one callsign (the map keeps the last; the default crew has none); whether a same-round addressee whose reply already covered the point should be asked again (it may decline); a callsign renamed during round 0 to a hyphenated or multi-word name is not recognised as a hand-off target, because the hand-off parser's vocabulary is the roster taken before that round (BF-1057 slice 2b; the same at the base).
- Tests `tests/test_bf1079_same_round_addressee.py` (8 functions, 11 cases, new); one comment in `tests/test_bf1057_s2b_handoff_parsers.py`.
```

DECISIONS.md entry:
```
### BF-1079 -- a member addressed in the round it spoke in stays eligible for the next round (2026-12-15, #2143 F1)
- **The rule.** In a discussion-mode cascade round of the group chat, the candidate pool excludes the previous round's speakers except each participant that a reply of that round addressed (AD-951 rule 1a, read by BF-619 and BF-1057). Because the discussion exclusion holds only the previous round's speakers, this exempts exactly the members addressed in the round they spoke in. Such a member is dispatched once in the next round and hard-included as addressed; however many replies address it, it answers once. Past `max_agent_rounds`, AD-961 spends an extension on an address to any participant, since every addressed participant is now eligible. Broadcast mode (AD-963a) keeps its cumulative exclusion, so every member still answers once. `max_agent_rounds` and `max_address_extensions` still bound the exchange. The callsign map both readers use is read from the registry once per cascade, after the first round, as before, not taken from the roster read before that round: the round awaits, and a callsign can change meanwhile (the naming ceremony).
- **Why.** A round's replies are dispatched in parallel, so a member addressed by a reply of its own round has not read the hand-off. AD-951's note that the exclusion never cancels the hard-include assumed the addressee did not speak in the addressing round; that holds with one speaker per round and fails in an advisory room of 2-4 (AD-956) or when the Captain @-names two members.
- **Rejected** (the wave 5 plan, #2143). The same exemption in broadcast mode (it breaks AD-963a's finite every-member-once bound); keeping the exclusion; exempting every addressee (a ping-pong stopped only by the round cap); storing a per-member read position (state that the previous round's speaker set already gives). AD-956's advisory widening is unchanged.
```

Public text check: the two entries and the three subjects are ASCII, hold none of the barred words in any form, carry no angle-bracket placeholder, and no subject carries an `AD-` or `BF-` token.

**The PR:** for example `#2143 wave 5 slice 2: the hand-off addressee answers the next round` (no `BF-` token). Body: `Refs #2143`, the shared behaviour and its two callers (header), what it proves (section 5), the focused result, the red-first count, the campaign record, the gate receipt.

## 15. Follow-ups (recorded, not filed)

- **F1 (P4).** Two participants with one callsign: decide whether the map should keep every agent id per callsign (blind spot 1). Needs a crew with duplicate callsigns, which the default crew never has.
- **F2 (P4).** Measure, in the live log after merge, how often an exempt answer is a decline (blind spot 2); if most are, consider exempting only a member whose reply came before the hand-off in speaking order (not knowable today: a round's replies are concurrent).
- **F3 (P4, Revision 1, corrected in Revision 2).** The hand-off parser's vocabulary at `thread_fanout.py:1764` is the pre-round-0 roster (BF-1057 slice 2b): a callsign renamed during round 0 to a name that the word fallback does not match as one word (a hyphenated name such as `Miles-Edward`, which the naming policy accepts, or a multi-word one) is not recognised as a hand-off target (`None`; the exchange ends at the cap), at the base and at the head alike (blind spot 6). Decide whether the cascade should read the vocabulary from the same post-round-0 read as the map. Predates this slice; not needed for its findings.

## 16. Revision 1 (2026-12-15, after review round 1, `gpt-6.1-sol`, verdict Not Ready)

Re-verified on 2d4fcbc65 (wave 4 v4); every file section 6 touches or reads is byte-identical to `a5d62fd2aed1`, so the base line and every SEARCH stand.

| Finding | Decision | Changed |
|---|---|---|
| F1 (P2): the map from `_roster_callsigns` is a snapshot read at `:1586`, before round 0 awaits; a rename during round 0 (onboarding, `agent_onboarding.py:336-341`) stops an address to the new name from counting, so the exchange ends at the cap where the base extended | Accepted, the reviewer's repair: keep `if next_speaker_sel:`, read the map with `_resolve_callsigns(runtime, agent_ids)` at the base's place, after round 0, once per cascade. The exemption (P-TF-2's subtraction) and `_answerable` read this one map. D3 and M8 were wrong across an await | Header (counts); 2 (Solution); 3 (D3 rewritten: reason, lines, cost); 4 (new-file row, roster row); 5 (premise 7, T8 row and trace, red-first count, what it proves); 6 (P-TF-1 REPLACE, Builder notes, T8 and its imports in the new file); 7 (M8 a real mutant, killed by T8; totals 8 to kill, 0 equivalent); 9 (acceptance 2, 4, 6, expected count); 10 (Revision 1 evidence); 11 (A7); 12 (probe 3); 13 (blind spot 6); 14 (PROGRESS change and tests lines, DECISIONS rule); 15 (F3) |
| F2 (P3): the cascade's comment (`:1694-1697`) says the previous round's speakers are excluded and an agent never reacts to its own message | Accepted: P-TF-3 rewrites the four lines (to eight) for the discussion-mode rule with its same-round-addressee exception and broadcast's cumulative rule; "never" dropped | 6 (P-TF-3); 9 (span 285 to 296) |
| P4 duplicate-callsign follow-up | Kept as recorded (F1 of section 15) | none |

**Re-check in round 2** (whole candidate: a shared behaviour). T8 in both directions: red on the candidate as reviewed (`92c4e177c`, map from `_roster_callsigns`) with `assert [] == ['obrien1']`; green on the base `src` (the base reads the map after round 0); green after the repair. M8 (map from `_roster_callsigns.items()` on the overlay) killed by T8 alone. P-TF-3 applies once to the base and its text matches P-TF-2's behaviour. Unchanged from v1 and not to be re-derived: S1-S4, T1-T7 and their red-first messages, M1-M7 and their killers (no anchor moved: M1's guard line is the same `if next_speaker_sel:`), the consumer census, the public text of the trackers apart from the two sentences named above.


## 17. Revision 2 (2026-12-15, by the orchestrator, after review round 2: the record corrected; no code, test or design change)

1. **F1 (P3).** The limitation recorded for a callsign renamed during round 0 was narrower than the real one. The reviewer showed that the naming policy accepts hyphenated names (`Miles-Edward`) and that the stale hand-off vocabulary then gives `None`, as it does for a multi-word name (not the last word, as blind spot 6 said). Blind spot 6 and follow-up F3 now describe the word fallback's limit (a name that is not one plain word is not recognised; base and head alike), and the PROGRESS entry no longer says without qualification that a renamed member is recognised: it says a one-word rename is, and records the hyphenated or multi-word case under Recorded, not done. No parser change.
2. **F2 (P3).** The prompt commit's message still said that the callsign map is built from the roster the fan-out already holds and that the prompt carries the measured results; the tracker commit's message said that PROGRESS records the rename limitation, which it did not. The messages now say that the map is read from the registry after round 0 and that the measured results are pending (a later revision adds them), and PROGRESS records the limitation.

The reviewer confirmed the rest by execution in round 2: the rename probe (base 4, head 4, round 1's candidate 3 rounds), the cascade-map call counts (selection off 0 and 0, selection on with budget 0 zero and one, positive budget one and one; never per round), T8's setup and its predictions, the scenarios S1-S4 and the bounds, seven paired broadcast artifacts byte-identical, both production callers with real episodic memory, the span 285 to 296 lines, and the static checks.

**Unchanged:** every block of section 6, every test, the mutation table and the acceptance criteria.

## 18. Revision 3 (2026-12-15, by the orchestrator, after the round-three brake of BF-1077 and the build measurements: the base moves and the build results are measured; no code, test or design change)

1. **Base.** Wave 4's slice C (BF-1077) left the stack at its round-three brake (comment 7731736552 on #2143), so this slice no longer sits on it. The header now says that the base was re-verified on `2c8c44492ecabe7346bb760dcbaf230c4fc62127` (main `798d32bf` plus wave 3 plus slices A and B of wave 4): every file section 6 touches or reads (`thread_fanout.py`, `crew_profile.py`, `callsign_grammar.py`, `agent_onboarding.py` and the four test files) is byte-identical to the drafting base's (`git diff --stat a5d62fd2 2c8c44492` over them is empty), so the base line and every SEARCH stand. Section 11's A1 and the section 14 subjects are as drafted (this slice keeps its place in the plan's wave 5).
2. **The oracle** applies section 6 to `2c8c44492` as 5 edits in 3 files, one of them the new test file; every SEARCH occurs once.
3. **Red-first** (the new file on the base `src`): 6 failed, 5 passed of 11, as the header predicts. The six failing cases are exactly the ones the section 5 table names (T1 with both extension budgets, T3, T5, T6, T7 `[one-extension]`); the five that pass are T2, T4 (both cases), T7 `[no-extension]` and T8. `tests/test_bf1057_s2b_handoff_parsers.py` with this slice's comment edit laid on the base `src`: 73 passed. All 11 cases pass at the head.
4. **The campaign** (control: 112 cases over the five files of the test set, 0 failed): all 8 mutants are killed and every named killer failed. Cases failed per mutant: M1 1, M2 2, M3 6, M4 1, M5 7, M6 2, M7 9, M8 1 (M8, the map built from `_roster_callsigns`, is killed by T8 alone).
5. **The focused command** (19 entries: 18 files and 1 node id, last, run as one command) passes at `-n 0`: 394 passed in 25 s.
6. **Size.** `src` +26 -15 in one file (`thread_fanout.py`); tests +223 -3 in two files (the new file +220; the comment edit in `test_bf1057_s2b_handoff_parsers.py` +3 -3). The architecture check prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13` and the store registry check `declarations=29, store modules=75, undeclared=46, baselined=46`.

**The next review (round 3, a delta review) re-checks:** that the code and test files of the stack equal the oracle's emit on `2c8c44492` and that the change commit is patch-identical to round 2's; the header's base statement; the numbers of items 2 to 6 against the lab logs; and that the three commit messages say what the stack holds (the prompt commit now says that the prompt carries the measured results as revisions).
