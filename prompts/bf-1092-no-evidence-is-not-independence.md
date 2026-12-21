# BF-1092 (#2207): no evidence is not independence: fewer than two episodes give an unknown anchor independence, and the cascade check reports it as its own level instead of "none"

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21: for main 6acc425 and the block format of the applying tool (the blocks as Q-1 to Q-13 and Q-K1 in section 9, commits C0 to C2, the mutants as exact triples, F1 with a reader census); then, after review round 1, the claims about the persistence of the two events and about the call count and the readers of Step 9's field were corrected in the places that made them (sections 2, 3, 8, 10, 15 and 16).
**Status:** ready to build. Nothing in this contract was executed: no pytest, no probe, no mutation campaign. The executed oracle and the mutation campaign run later in separate calls; a count that differs is a hard stop to the Architect. **Owning issue:** #2207 (BF-1092). Commit bodies end with `Refs #2207.`; the orchestrator decides the issue's state after the merge (section 3, decision 2 records a second path that this slice does not change).
**Base:** main `6acc425239f0575ea377fc5ac1208a1d3571de3a` (holds #2209's merge), read in `G:\tmp\main-read-6acc42523`. All twelve SEARCH anchors (Q-1 to Q-12) and Q-K1's occur exactly once there, at the lines section 9 names. The orchestrator reports `git diff --name-only 88898e751 origin/main` over the contract's source and test files empty.
**Number:** BF-1092, given by the task and by #2207's title. No AD.
**Kind:** a behaviour slice with no setting. The alert thresholds, the event rule and every public signature other than `compute_anchor_independence`'s return type are unchanged.
**License posture:** no new dependency.
**Estimated size:** about 45 production lines in 11 SEARCH and REPLACE blocks across 4 files; 1 changed test; 1 new test file of about 260 lines; 1 tracker block.
**Estimated tests:** 11 new functions, 19 collected, in one new file; 1 existing test renamed and changed (`tests/test_social_verification.py`); none removed.
**Text:** all new text is ASCII. No added prose line (comment, docstring, log text, tracker, commit or PR text, this contract) holds the three banned stems.

## 1. Problem

| Item | Evidence (origin/main) | Consequence |
|---|---|---|
| The function reads "no pair" as "independent" | `cognitive/social_verification.py:224-225`: `if len(episodes) < 2: return 1.0` | no evidence is scored as full independence |
| The cascade check calls it without a guard | `:673-677` (the call on `matched_episodes`), `:681-682` (`independence >= 0.5` gives `"none"`), `:695-696` (detail "Peer posts have independent anchoring"), `:725` (only medium and high emit) | when the recall raises (`:625-628`, `:629-634`), finds nothing, or finds too few of these authors' episodes, any number of echoing peers reads as "none" with a detail that claims independent anchoring |
| The Bridge hears only medium and high | `bridge_alerts.py:1156-1157` | the echo is silent exactly when the evidence source fails |
| Reach | `ward_room/messages.py:326`, `ward_room/threads.py:644` call `_check_cascade_risk`; `ward_room/threads.py:198-213` delegates to `ward_room/_helpers.py:70-81` | every Ward Room post with peer matches |
| The reproduction | #2207's body (executed by the orchestrator on 2026-12-20; three runs, all `none 1.0`) | not re-run in this call |

The other callers, each traced in this call, are in section 3's table.

## 2. Solution

`compute_anchor_independence` returns `None`, read as "unknown", for fewer than two episodes. Its return type becomes `float | None`. Each caller states what `None` means for it:

- **The cascade check** reports `risk_level="unknown"` with `anchor_independence_score=None` and a detail that says independence was not assessed. `"unknown"` is not medium or high, so it emits no event and the Bridge raises no alert: the report is honest and nothing else changes.
- **The four other callers keep their observable behaviour**: the corroboration check credits nothing; the Ship's Records convergence scan keeps its not-assessed defaults; the echo analyzer reports no echo for a source alone; the anchor metric skips the thread.

Rejected, each in one line:
- **Return 0.0.** It would read "no evidence" as "proven dependent": three echoing peers with a failed recall would score `"high"` (`social_verification.py:685-686`), emit `CASCADE_CONFABULATION_DETECTED` (to the bus, with no events.db row: the name is in `GRANDFATHERED`, `event_persistence.py:192`; the Counselor acts on it, `counselor.py:729`, `:1096-1097`) and raise a Bridge ALERT (`bridge_alerts.py:1169`). One Ship's Records match would read as not independent and escalate a wrong convergence (`bridge_alerts.py:809-835`; `proactive.py:3583`). A new false alarm in place of the old false all-clear.
- **A separate flag or a second function** (a float score plus `independence_known`, or `anchor_independence_or_unknown` beside the old function). Two homes for one rule, and every caller that reads only the number still reads a value for an unknown. It also adds a public name the slice does not need.
- **Logging or alerting the unknown state.** An unknown is absence of evidence, not evidence of an echo. A Bridge advisory for it would add alert volume on every recall failure, and the task keeps the thresholds. Considered, deferred (section 12).

## 3. Decisions

### Decision 1: the representation of "unknown"

| Option | Correctness | Safety | Compatibility | Reversibility | Validation cost | Rank |
|---|---|---|---|---|---|---|
| **A. `None`, with every caller handling it explicitly** | exact: the function says what it knows | no new alert; each caller's outcome pinned | return type widens; seven production calls: five edited, each pinned; two in `dreaming.py` unchanged | one revert | 11 tests | **1 (chosen)** |
| B. 0.0 | turns the false all-clear into a false alarm | new ALERTs, Counselor DMs, new cascade events | type unchanged | one revert | the alert chains would need new pins | 3 |
| C. float plus a separate flag | honest only for readers of the flag | as A | new field on two frozen results | revert two shapes | as A plus the shape tests | 2 |

What I checked: every call site of the function (Absence Verified, A1), every reader of each result field it feeds (A2 to A6), and that nothing on main already changed it (A7).

**Callers.**

| Caller | Today with fewer than two episodes | New | Pinned by |
|---|---|---|---|
| `SocialVerificationService.check_cascade_risk` (`social_verification.py:673`) | 1.0 -> `"none"`, detail "Peer posts have independent anchoring" | `None` -> `"unknown"`, score `None`, detail "anchor independence not assessed"; no event; Bridge returns `[]` (`bridge_alerts.py:1156`) | T2 (8 cases), T3 control, T4 seam through `ThreadManager` and `MessageStore` |
| `SocialVerificationService.check_corroboration` (`:421`) | reports `anchor_independence_score=1.0`; score term (`:491`) and `cascade_risk` (`:498-501`) already need two qualified episodes | reports 0.0 (nothing credited, the value the score's own term already uses there); score, `is_corroborated`, `cascade_risk`, `independent_anchor_count` unchanged; the `CORROBORATION_VERIFIED` payload (`:569-576`) carries 0.0 | T5, T6 |
| `RecordsStore.check_cross_agent_convergence` (`knowledge/records_store.py:1496-1498`) | one match: 1.0, `convergence_is_independent=True` | the result keeps its defaults (`:1335-1336`: score 0.0, `True`), the pair the scan already returns when nothing is assessed; no escalation, as today | T7; T8 control (two same-thread matches still escalate) |
| `ThreadEchoAnalyzer.analyze` (`ward_room/thread_echo.py:151`) | reached with one episode only when `echo_min_chain_length` (`config_models/knowledge.py:483`, no lower bound) lets a source alone through: echo detected with 1.0 | no echo (nothing echoed); with the default it is never reached | T9; T10 control |
| `BehavioralMetricsEngine._compute_anchor_grounded_emergence` (`cognitive/behavioral_metrics.py:642`) | reached with one episode only when `anchor_independence_min_episodes` (`config_models/emergence.py:372`, no lower bound) admits it: counted as grounded | skipped, as a thread below the minimum is (`:639-640`); no failure warning | T11 |
| `dreaming.py` Step 7g (`cognitive/dreaming.py:1298`) | never reached with fewer than two entries (A5) | no change; no code edit | A5 |
| `dreaming.py` Step 9 (`:1524-1529`) | one sampled episode: `provenance_independence = 1.0` | `None`, the field's own "not computed" value (`cognitive/emergence_metrics.py:67`: `float \| None = None`); no code edit. No code interprets the field; `EmergenceSnapshot.to_dict()` (`asdict`, `emergence_metrics.py:69-71`) serializes it, and two HTTP consumers return that dict: `GET /api/emergence` (`routers/system.py:676-685`, the latest snapshot) and `GET /api/emergence/history` (`:688-702`, from the in-memory deque of 100, `emergence_metrics.py:357`). For a one-episode sample they now return `provenance_independence: null` instead of 1.0; null is already what they return when the sample is empty or the computation raises (`dreaming.py:1527-1531`). No code under `ui/src` requests either endpoint (A6) | T1 (the function), A6; the HTTP output is not pinned by a test |

**The cascade level and the Bridge.** `"unknown"` is classified before every other level, so no other branch reads a `None`. It is only reported: the result carries it, `_helpers.py:80` passes it to `BridgeAlertService.check_cascade_risk`, which returns `[]` for anything but medium and high (`bridge_alerts.py:1156-1157`, unchanged), and the service emits nothing (`social_verification.py:725`, unchanged). This is the smallest honest repair of the report: the result stops claiming independence, and no threshold moves.

**Shared contracts touched.**
- `compute_anchor_independence(...) -> float | None` (public function; seven production calls, all in section 3's table: five edited, two in `dreaming.py` unchanged; A1).
- `CascadeRiskResult.anchor_independence_score: float | None` and `risk_level`'s new value `"unknown"` (frozen dataclass; one producer, one production reader: `_helpers.py:80` into `BridgeAlertService.check_cascade_risk`). The result is not stored. The only part of it the service emits is the `CASCADE_CONFABULATION_DETECTED` event, emitted for medium and high only, and it has no events.db row either: the name is in `GRANDFATHERED` (`event_persistence.py:192`), not in `DECLARATIONS` (`:47-103`), so `is_routed` (`:477-479`) is false and the durable router does not write it. The event reaches live subscribers (the Counselor); per the round 1 review, a JetStream transport copy may be kept conditionally (not read in this repair).
- `CorroborationResult.anchor_independence_score`: type unchanged; the value for fewer than two qualified episodes moves from 1.0 to 0.0. Readers: the `CORROBORATION_VERIFIED` payload (`social_verification.py:569-576`), emitted to the bus with no events.db row (the name is in `GRANDFATHERED`, `event_persistence.py:211`, so the durable router does not write it); no reader of that field in `src/` (A2).
- `check_cross_agent_convergence`'s dict: keys and types unchanged; for one match `convergence_independence_score` moves from 1.0 to 0.0. Its readers read it only when `convergence_is_independent` is false (A3), which stays `True` here.
- `ThreadEchoResult`: unchanged shape; `echo_detected` is false for a source alone (non-default configuration only).
- Not touched: `CascadeConfabulationEvent` and `CorroborationVerifiedEvent` (`events.py:634-656`), every alert threshold, the event rule, every config field.

### Decision 2: the second path (comment `7891369860`), the elapsed-time rule without anchors

| Option | Cost to the notebook consumers | Correctness gain | Rank |
|---|---|---|---|
| **A. Record it with its reach in `_pair_independent`'s docstring; no code change** | none | none now; the limit is stated where the rule lives | **1 (chosen)** |
| B. Require at least one anchor field on each side before the time rule may certify | Ship's Records notebook frontmatter carries no thread, channel or duty-cycle field (A4), so every notebook pair scores 0.0: Step 7g emits `wrong_convergence_detected` for every convergence report (`dreaming.py:1306-1323`; the Counselor then messages each agent, as `tests/test_issue2116_g1_dream_events.py:101-124` shows) and the records scan escalates every convergence (`records_store.py:1498`, `bridge_alerts.py:809-835`) | removes false independence for unanchored pairs | 3 |
| C. A caller-declared mode (a new keyword on the function: the time rule only where the caller says its entries carry no anchors by design) | none for the notebook callers (they declare it) | removes it for the cascade and corroboration checks | 2 |

Reason for A: B is a new alarm on every notebook convergence, which BF-920 rejected for the same reason (`prompts/bf-920-cross-agent-verification-echoes-and-alerts.md:42`). C is a second public-signature change plus a behaviour change for Ward Room pairs whose anchor frames name no thread, channel or duty cycle; deciding it needs evidence on what anchor frames the Ward Room episodes carry in the live store, which this slice does not gather and cannot pin with a test here. It is not part of #2207's smallest repair. Recommendation to the orchestrator: file C as its own BF, citing this decision.

### Decision 3: slicing

One slice. The one-episode path is the whole of #2207's smallest repair: 11 source blocks, each pinned. The pair path (decision 2) adds no block, so there is no second contract.

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token; every body ends with `Refs #2207.`. Commit and tracker text hold none of the status words `scripts/gen_ad_ledger.py:126-132` matches (whole word, any case), and no added prose line holds the three banned stems.

0. **C0, the contract.** Subject: `Build prompt for an unknown anchor independence when fewer than two episodes match (#2207)`. Path: `prompts/bf-1092-no-evidence-is-not-independence.md`.
1. **C1, the code and its tests** (one commit: the renamed test inverts with the source line). Apply Q-1 to Q-13 in that order. Run F1 and F2 (section 7). Subject: `Fewer than two episodes give an unknown anchor independence, and the cascade check reports "unknown" (#2207)`. Body: the function returns None for fewer than two episodes; the cascade check reports "unknown", emits nothing and the Bridge raises nothing; the four other callers keep their observable behaviour; one test renamed, eleven new tests. Paths (6): `src/probos/cognitive/social_verification.py`, `src/probos/knowledge/records_store.py`, `src/probos/ward_room/thread_echo.py`, `src/probos/cognitive/behavioral_metrics.py`, `tests/test_social_verification.py`, `tests/test_bf1092_no_evidence_is_not_independence.py`. The eleven source blocks touch four source files (Q-1 to Q-8 share `social_verification.py`), so C1 stages six paths, not seven.
2. **C2, the trackers.** Apply Q-K1 (the build script fills `YYYY-MM-DD` from `--date`), regenerate the ledger pair with `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `--check`; run F3. Subject: `Trackers: an unknown anchor independence for fewer than two episodes (#2207)`. Paths (3): `PROGRESS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`. No `DECISIONS.md` entry (section 13).
3. **One Diff Reviewer round** over C1 and C2 (section 8), then the gate (section 7), then the PR (section 10).

**Hard stops (to the Architect):** a SEARCH that does not match exactly once after normalising line endings; a collected count in the new file other than 19; a mutant marked killed in section 6 that survives; any F1 test red outside the changed nodes.

## 5. Application: may and may not

- **May:** edit the source files and the one test file named in section 9, add the new test file (Q-13), add the tracker block (Q-K1).
- **May not:** change `bridge_alerts.py`, `events.py`, `_helpers.py`, `dreaming.py`, `proactive.py`, `counselor.py` or any config model; change `_time_separated`, `_are_independently_anchored` or `_pair_independent`'s code (Q-3 changes its docstring only); add a setting, event type, alert or log line; read or write `%LOCALAPPDATA%\ProbOS\data`; run the broad gate (the main session does, section 7).

## 6. Mutation table (run on the C1 tree; each mutant alone, then reverted)

All **not executed**; one campaign, by the executed-oracle call or the Builder, on the frozen candidate. A run the campaign stops at its own timeout is not a kill. **Campaign of record:** record the C1 tree id and the sha256 of the four mutated source files with the results; a later Builder whose files match does not repeat it.

| Label | Block | Mutation | Killed by |
|---|---|---|---|
| M1 | Q-5 | `return None` becomes `return 1.0` | T1, T2, Q-12's renamed test |
| M2 | Q-5 | `< 2` becomes `< 3` | T1 (two-episode control), T3 |
| M3 | Q-5 | `return None` becomes `return 0.0` | T1, T2 (1 peer gives "low", 3 give "high") |
| M4 | Q-7 | the `if independence is None` branch removed (`None >= 0.5` raises) | T2, T4 |
| M5 | Q-7 | `risk_level = "unknown"` becomes `"none"` | T2, T4 |
| M6 | Q-8 | the unknown detail becomes the "none" detail (ASCII hyphen in place of the dash) | T2 |
| M7 | the emit rule (`social_verification.py:725`) | `("medium", "high")` becomes `("medium", "high", "unknown")` | T2, T4 |
| M8 | Q-6 | `independence = 0.0` becomes `independence = 1.0` | T5, T6 |
| M9 | Q-6 | the mapping removed (the result carries None) | T5, T6 |
| M10 | Q-9 | the guard removed (`None >= threshold` raises; the scan's `except` writes 0.0 and False) | T7 |
| M11 | Q-9 | `is not None` becomes `is None` | T7 (the score line writes None, the comparison raises, the scan's `except` writes 0.0 and False), T8 (the pair's 0.0 is skipped, so the defaults 0.0 and True stand) |
| M12 | Q-10 | the `scored is None` return removed (`independence = None`, echo detected) | T9 |
| M13 | Q-10 | the condition becomes `scored is not None` | T9, T10 |
| M14 | Q-11 | the guard removed (`None > 0.3` raises: a counted failure and its warning) | T11 |
| M15 | Q-11 | `continue` becomes `independence = 1.0` (the old reading) | T11 |

15 of 15 expected killed; no accepted survivor. Not mutated: Q-1 to Q-4 (comments, docstrings and the annotation; mypy and review are the arbiter), Q-12 (a test), Q-13 (the new tests), Q-K1.

**The exact triples** (path, old, new), LF text; each `old` occurs exactly once in the candidate's file (each mutant is one pair):

```python
SV = "src/probos/cognitive/social_verification.py"
RS = "src/probos/knowledge/records_store.py"
TE = "src/probos/ward_room/thread_echo.py"
BM = "src/probos/cognitive/behavioral_metrics.py"
MUTANTS = [
    ("M1", SV, "    if len(episodes) < 2:\n        return None\n",
     "    if len(episodes) < 2:\n        return 1.0\n"),
    ("M2", SV, "    if len(episodes) < 2:\n",
     "    if len(episodes) < 3:\n"),
    ("M3", SV, "    if len(episodes) < 2:\n        return None\n",
     "    if len(episodes) < 2:\n        return 0.0\n"),
    ("M4", SV,
     '        if independence is None:\n'
     '            risk_level = "unknown"\n'
     '        elif independence >= 0.5 or prop_count == 0:\n',
     '        if independence >= 0.5 or prop_count == 0:\n'),
    ("M5", SV, '            risk_level = "unknown"\n',
     '            risk_level = "none"\n'),
    ("M6", SV,
     '                f"{prop_count} peer(s) echoing; anchor independence not assessed: "\n'
     '                f"{len(matched_episodes)} matching episode(s) found, too few to form a pair."\n',
     '                "Peer posts have independent anchoring - corroboration, not cascade."\n'),
    ("M7", SV, '        if risk_level in ("medium", "high") and self._emit_event:\n',
     '        if risk_level in ("medium", "high", "unknown") and self._emit_event:\n'),
    ("M8", SV, "            independence = 0.0\n",
     "            independence = 1.0\n"),
    ("M9", SV,
     "        if independence is None:\n"
     "            # BF-1092 (#2207): too few qualified episodes to form a pair, so nothing is credited. The\n"
     "            # score's independence term and cascade_risk below already require two qualified episodes.\n"
     "            independence = 0.0\n",
     "        # M9: the mapping removed\n"),
    ("M10", RS,
     '                    if independence_score is not None:\n'
     '                        result["convergence_independence_score"] = independence_score\n'
     '                        result["convergence_is_independent"] = independence_score >= independence_threshold\n',
     '                    result["convergence_independence_score"] = independence_score\n'
     '                    result["convergence_is_independent"] = independence_score >= independence_threshold\n'),
    ("M11", RS, "                    if independence_score is not None:\n",
     "                    if independence_score is None:\n"),
    ("M12", TE,
     "            scored = compute_anchor_independence(episodes)\n"
     "            if scored is None:\n"
     "                # BF-1092 (#2207): the source alone, no echoing author (reachable only when\n"
     "                # echo_min_chain_length lets such a chain through): nothing echoed, so no echo.\n"
     "                return ThreadEchoResult(echo_detected=False, thread_id=thread_id)\n",
     "            scored = compute_anchor_independence(episodes)\n"),
    ("M13", TE, "            if scored is None:\n",
     "            if scored is not None:\n"),
    ("M14", BM,
     "                independence = compute_anchor_independence(all_episodes)\n"
     "                if independence is None:\n"
     "                    # BF-1092 (#2207): too few episodes to score, skipped like a thread below the minimum\n"
     "                    # above (reachable only when anchor_independence_min_episodes admits a single episode).\n"
     "                    continue\n",
     "                independence = compute_anchor_independence(all_episodes)\n"),
    ("M15", BM,
     "                    continue\n"
     "                independence_scores.append(independence)\n",
     "                    independence = 1.0\n"
     "                independence_scores.append(independence)\n"),
]
```

Uniqueness, read on 6acc425 plus the REPLACE text: `if len(episodes) < 2:` occurs once in `social_verification.py` (`:224`); `if risk_level in ("medium", "high")` once (`:725`); `independence = 0.0` and `if independence is None:` do not occur in the four files on main, so each exists only where Q-6, Q-7 and Q-11 add it (M4 and M9 differ by their second line); M15's two-line anchor is unique because the `continue` at `behavioral_metrics.py:640` is followed by a blank line.

## 7. Focused commands, checks, gate

Single-process windows, from the worktree root:

- **F1 (C1), the slice and its neighbours (11 files):** `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1092_no_evidence_is_not_independence.py tests/test_social_verification.py tests/test_bf920_cross_agent_verification.py tests/test_ward_room_identity_keys.py tests/test_ad583_wrong_convergence.py tests/test_behavioral_metrics.py tests/test_ad1426_s4_corroboration_tool.py tests/test_bf921_counselor_event_delivery.py tests/test_ad583g_source_tracing.py tests/test_issue2116_g1_dream_events.py tests/test_emergence_metrics.py -q -n 0`. Expected: all pass. `test_bf920_cross_agent_verification.py::test_cascade_source_is_the_earliest_real_poster` recalls nothing (`:215`), so its result's level becomes "unknown"; it asserts only `source_agent` (`:217-218`), which this slice does not change.
- **F2 (C1), architecture:** `d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check` (no new row).
- **F3 (C2):** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check`, then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.
- `git diff --check` before each commit.

**Why these: the reader census** (enumerated 2026-12-21 on 6acc425): Grep `compute_anchor_independence|check_cascade_risk|check_corroboration|CascadeRiskResult|CorroborationResult|_pair_independent` (single-line regex) in `tests/` and `scripts/`. `scripts/`: 0 files. `tests/`: 8 files.
- **In F1 (7 of the 8):** `test_social_verification.py` (57 hits: the function, both checks, both results; holds Q-12), `test_bf920_cross_agent_verification.py` (11: the function and `_pair_independent` rules, the cascade source), `test_ad583_wrong_convergence.py` (7: the function on notebook episodes and the records scan), `test_ward_room_identity_keys.py` (3: the cascade check by agent id), `test_ad1426_s4_corroboration_tool.py` (5: constructs `CorroborationResult`, whose type is unchanged), `test_behavioral_metrics.py` (1: patches the function in the anchor-metric harness Q-11 changes), `test_bf921_counselor_event_delivery.py` (1: the cascade check end to end into the Counselor, the consumer section 8 names; its cases recall two or more episodes, so they are unchanged).
- **Gate only (1 of the 8):** `test_bf923_episodic_recall_callers.py` (`:453`, `:478` patch the function to return 0.6, so the changed early return is unreachable there).
- **In F1 but not found by the six names (3):** `test_ad583g_source_tracing.py` (`ThreadEchoAnalyzer` with `min_chain_length`, Q-10's caller), `test_issue2116_g1_dream_events.py` (the records scan and Step 7g into the Counselor), `test_emergence_metrics.py` (Step 9's snapshot field). These were chosen by the callers in section 3's table, not by an enumeration; other tests that reach a caller without naming the six identifiers run only in the gate, where a red is a gate failure.

**Gate (main session):** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1092 --receipt logs/gates/bf-1092.receipt.json`, at the count **Gate workers** sets. It may ride one gate with up to two other coupled items if they are READY before that gate starts.

## 8. Review brief (one round over C1 and C2, `git diff --cached`)

"Makes `compute_anchor_independence` return None for fewer than two episodes. Verify: the cascade check classifies None as `"unknown"` before every other level, so no other branch formats or compares a None; `"unknown"` emits no event and `BridgeAlertService.check_cascade_risk` returns `[]` for it (both rules unchanged); the corroboration check maps None to 0.0 before any use, and its score, `is_corroborated`, `cascade_risk` and `independent_anchor_count` are unchanged; the records scan writes nothing for None, so its defaults (0.0, True) stand; the echo analyzer returns no echo for None; the anchor metric skips the thread for None; with every default configuration, only the cascade check, the corroboration report, the records scan's single-match score and Step 9's one-sample value change; no threshold, event shape or setting changes; F1 is the 11 files section 7 names; tracker and commit text hold none of gen_ad_ledger.py's status words." Consumers: `BridgeAlertService.check_cascade_risk` and `check_wrong_convergence`, the Counselor (it must receive no new event), `proactive.py:3583`, the `CORROBORATION_VERIFIED` event payload (bus only; no events.db row), `GET /api/emergence` and `GET /api/emergence/history` (Step 9's field, null for a one-episode sample).

## 9. Implementation

Label map (the draft's labels, kept for the review history; every cross-reference in this contract uses the Q label):

| Q label | Draft label | File | Base lines (6acc425) |
|---|---|---|---|
| Q-1 | SV-1 | `src/probos/cognitive/social_verification.py` | `:34-36` |
| Q-2 | SV-2 | same | `:48-50` |
| Q-3 | SV-3 | same | `:158-162` |
| Q-4 | SV-4 | same | `:209-214` |
| Q-5 | SV-5 | same | `:224-227` |
| Q-6 | SV-6 | same | `:421-426` |
| Q-7 | SV-7 | same | `:678-682` |
| Q-8 | SV-8 | same | `:694-696` |
| Q-9 | RS-1 | `src/probos/knowledge/records_store.py` | `:1496-1499` |
| Q-10 | TE-1 | `src/probos/ward_room/thread_echo.py` | `:151-156` |
| Q-11 | BM-1 | `src/probos/cognitive/behavioral_metrics.py` | `:642-644` |
| Q-12 | TS-1 | `tests/test_social_verification.py` | `:976-981` |
| Q-13 | NF-1 | `tests/test_bf1092_no_evidence_is_not_independence.py` | new file |
| Q-K1 | TK-1 | `PROGRESS.md` | `:1-2` |

### Q-1: `src/probos/cognitive/social_verification.py` (base `:34-36`, `CorroborationResult`; commit C1)

SEARCH:
```python
    total_matching_episodes: int  # Total matching episodes across agents
    anchor_independence_score: float  # 0.0–1.0: ratio of independent vs dependent
    corroboration_score: float  # 0.0–1.0: composite score
```
REPLACE:
```python
    total_matching_episodes: int  # Total matching episodes across agents
    anchor_independence_score: float  # 0.0–1.0: ratio of independent vs dependent
    # BF-1092 (#2207): 0.0 when too few episodes qualify to form a pair: nothing is credited.
    corroboration_score: float  # 0.0–1.0: composite score
```

### Q-2: `src/probos/cognitive/social_verification.py` (base `:48-50`, `CascadeRiskResult`; commit C1)

SEARCH:
```python
    risk_level: str  # "none", "low", "medium", "high"
    propagation_count: int  # How many agents have posted similar content
    anchor_independence_score: float  # Do the similar posts have independent evidence?
```
REPLACE:
```python
    # "none", "low", "medium", "high", or "unknown" (BF-1092, #2207): too few episodes matched to
    # form a pair, so independence was not assessed. Only "medium" and "high" emit or alert.
    risk_level: str
    propagation_count: int  # How many agents have posted similar content
    # Do the similar posts have independent evidence? None when risk_level is "unknown".
    anchor_independence_score: float | None
```

### Q-3: `src/probos/cognitive/social_verification.py` (base `:158-162`, `_pair_independent`'s docstring; the code is unchanged; commit C1)

SEARCH:
```python
    are: the elapsed-time rule applies only to pairs in different threads,
    or without thread anchors. Before BF-920 both callers OR-ed
    ``_time_separated`` onto ``_are_independently_anchored``, so a
    same-thread echo spaced over minutes scored as fully independent.
    """
```
REPLACE:
```python
    are: the elapsed-time rule applies only to pairs in different threads,
    or without thread anchors. Before BF-920 both callers OR-ed
    ``_time_separated`` onto ``_are_independently_anchored``, so a
    same-thread echo spaced over minutes scored as fully independent.

    Known limit (BF-1092, #2207): the elapsed-time rule needs no anchor, so
    two episodes with no anchor frame, or with frames that name no thread,
    channel or duty cycle, count as independent once they are further apart
    than ``_time_separated``'s threshold. Ship's Records notebook entries
    carry none of those fields, so the AD-583 convergence checks over them
    (``dreaming.py`` Step 7g and ``RecordsStore.check_cross_agent_convergence``)
    rest on this rule alone; requiring an anchor here would score every such
    convergence 0.0 and escalate it.
    """
```

### Q-4: `src/probos/cognitive/social_verification.py` (base `:209-214`, the function's return type and docstring; commit C1)

SEARCH:
```python
    version_independence_weight: float = 0.0,
) -> float:
    """Compute anchor independence score for a set of episodes.

    Returns 0.0-1.0: weighted ratio of independently anchored episode pairs
    to total episode pairs (AD-662).
```
REPLACE:
```python
    version_independence_weight: float = 0.0,
) -> float | None:
    """Compute anchor independence score for a set of episodes.

    Returns 0.0-1.0: weighted ratio of independently anchored episode pairs
    to total episode pairs (AD-662).

    BF-1092 (#2207): returns None, unknown, for fewer than two episodes: with
    no pair there is no evidence either way. Each caller states what None
    means for it, and none reads it as independent.
```

### Q-5: `src/probos/cognitive/social_verification.py` (base `:224-227`, the early return; commit C1)

SEARCH:
```python
    if len(episodes) < 2:
        return 1.0

    total_weight = 0.0
```
REPLACE:
```python
    if len(episodes) < 2:
        return None

    total_weight = 0.0
```

### Q-6: `src/probos/cognitive/social_verification.py` (base `:421-426`, `check_corroboration`; commit C1)

SEARCH:
```python
        independence = compute_anchor_independence(
            qualified,
            anomaly_discount=self._config.anomaly_window_discount,
            version_independence_weight=version_independence_weight,
        )
        provenance_result = (
```
REPLACE:
```python
        independence = compute_anchor_independence(
            qualified,
            anomaly_discount=self._config.anomaly_window_discount,
            version_independence_weight=version_independence_weight,
        )
        if independence is None:
            # BF-1092 (#2207): too few qualified episodes to form a pair, so nothing is credited. The
            # score's independence term and cascade_risk below already require two qualified episodes.
            independence = 0.0
        provenance_result = (
```

### Q-7: `src/probos/cognitive/social_verification.py` (base `:678-682`, `check_cascade_risk`'s classification; commit C1)

SEARCH:
```python
        prop_count = len(affected_agents)

        # Classify risk level
        if independence >= 0.5 or prop_count == 0:
            risk_level = "none"
```
REPLACE:
```python
        prop_count = len(affected_agents)

        # Classify risk level. BF-1092 (#2207): too few matched episodes to form a pair (the recall
        # failed, found nothing, or found too few of these authors' episodes), so independence is
        # unknown: its own level, never "none". It is not medium or high, so it emits and alerts nothing.
        if independence is None:
            risk_level = "unknown"
        elif independence >= 0.5 or prop_count == 0:
            risk_level = "none"
```

### Q-8: `src/probos/cognitive/social_verification.py` (base `:694-696`, `check_cascade_risk`'s detail; commit C1)

SEARCH:
```python
        # Detail message
        if risk_level == "none":
            detail = "Peer posts have independent anchoring — corroboration, not cascade."
```
REPLACE:
```python
        # Detail message
        if risk_level == "unknown":
            detail = (
                f"{prop_count} peer(s) echoing; anchor independence not assessed: "
                f"{len(matched_episodes)} matching episode(s) found, too few to form a pair."
            )
        elif risk_level == "none":
            detail = "Peer posts have independent anchoring — corroboration, not cascade."
```

### Q-9: `src/probos/knowledge/records_store.py` (base `:1496-1499`, the convergence scan; commit C1)

SEARCH:
```python
                    independence_score = compute_anchor_independence(episodes)
                    result["convergence_independence_score"] = independence_score
                    result["convergence_is_independent"] = independence_score >= independence_threshold
                except Exception:
```
REPLACE:
```python
                    independence_score = compute_anchor_independence(episodes)
                    # BF-1092 (#2207): one match leaves no pair to score (the anchor's own entry is not in
                    # the list). The result keeps its not-assessed defaults, as when no convergence is
                    # found, so a single match is neither scored nor escalated.
                    if independence_score is not None:
                        result["convergence_independence_score"] = independence_score
                        result["convergence_is_independent"] = independence_score >= independence_threshold
                except Exception:
```

### Q-10: `src/probos/ward_room/thread_echo.py` (base `:151-156`, the echo analyzer; commit C1)

SEARCH:
```python
            independence = compute_anchor_independence(episodes)
        except Exception:
            logger.debug("AD-583g: Independence scoring failed", exc_info=True)

        return ThreadEchoResult(
            echo_detected=True,
```
REPLACE:
```python
            scored = compute_anchor_independence(episodes)
            if scored is None:
                # BF-1092 (#2207): the source alone, no echoing author (reachable only when
                # echo_min_chain_length lets such a chain through): nothing echoed, so no echo.
                return ThreadEchoResult(echo_detected=False, thread_id=thread_id)
            independence = scored
        except Exception:
            logger.debug("AD-583g: Independence scoring failed", exc_info=True)

        return ThreadEchoResult(
            echo_detected=True,
```

### Q-11: `src/probos/cognitive/behavioral_metrics.py` (base `:642-644`, the anchor metric; commit C1)

SEARCH:
```python
                independence = compute_anchor_independence(all_episodes)
                independence_scores.append(independence)
                analyzed += 1
```
REPLACE:
```python
                independence = compute_anchor_independence(all_episodes)
                if independence is None:
                    # BF-1092 (#2207): too few episodes to score, skipped like a thread below the minimum
                    # above (reachable only when anchor_independence_min_episodes admits a single episode).
                    continue
                independence_scores.append(independence)
                analyzed += 1
```

### Q-12: `tests/test_social_verification.py` (base `:976-981`, the test that pinned the trivial case; commit C1)

SEARCH:
```python
    def test_provenance_single_episode_returns_trivial(self) -> None:
        """Zero or one episode is trivially independent and has an empty report."""
        episode = self._provenance_episode(1, origin="origin-a", version="v1")

        assert compute_anchor_independence([]) == 1.0
        assert compute_anchor_independence([episode]) == 1.0
```
REPLACE:
```python
    def test_provenance_single_episode_is_unknown(self) -> None:
        """Zero or one episode has no pair: independence is unknown (None), and the report is empty.

        BF-1092 (#2207): this test pinned 1.0, "trivially independent", which let the cascade check
        read no evidence as independent anchoring.
        """
        episode = self._provenance_episode(1, origin="origin-a", version="v1")

        assert compute_anchor_independence([]) is None
        assert compute_anchor_independence([episode]) is None
```

### Q-13: `tests/test_bf1092_no_evidence_is_not_independence.py` (new file; commit C1)

```python
"""BF-1092 (#2207): no evidence is not independence.

compute_anchor_independence returns None, unknown, for fewer than two episodes. The cascade check
reports that as its own risk level, "unknown", which emits no event and raises no Bridge alert; it
never reads as "none" with "independent anchoring". The other callers keep what they did: the
corroboration check credits nothing, the Ship's Records convergence scan keeps its not-assessed
defaults, the echo analyzer reports no echo for a source alone, and the anchor metric skips the
thread.

Production objects: SocialVerificationService, ThreadManager and MessageStore (the Ward Room call
sites), BridgeAlertService, RecordsStore, ThreadEchoAnalyzer and BehavioralMetricsEngine. Doubles:
the episodic store, the Ward Room router and the thread post source.
"""

from __future__ import annotations

import logging
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, create_autospec

import pytest

from probos.bridge_alerts import BridgeAlertService
from probos.cognitive.anchor_quality import compute_anchor_confidence
from probos.cognitive.behavioral_metrics import BehavioralMetricsEngine
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.social_verification import SocialVerificationService, compute_anchor_independence
from probos.config import BehavioralMetricsConfig, SocialVerificationConfig
from probos.knowledge.records_store import RecordsStore
from probos.types import AnchorFrame, Episode
from probos.ward_room.messages import MessageStore
from probos.ward_room.thread_echo import ThreadEchoAnalyzer
from probos.ward_room.threads import ThreadManager

CASCADE = "cascade_confabulation_detected"
VERIFIED = "corroboration_verified"
_SHARED = "warp core plasma temperature elevated to critical levels"


class _Memory:
    """Episodic store double: recall answers the given episodes, or raises the given exception."""

    def __init__(self, answer: list[Episode] | Exception) -> None:
        self._answer = answer

    async def recall(self, text: str, k: int = 3) -> list[Episode]:
        if isinstance(self._answer, Exception):
            raise self._answer
        return list(self._answer)


class _Recorder:
    """One emitter shared by the service and the store, as the runtime is."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    def __call__(self, event_type: Any, data: dict) -> None:
        self.calls.append((getattr(event_type, "value", event_type), data))

    def count(self, name: str) -> int:
        return sum(1 for event_type, _ in self.calls if event_type == name)


class _SeenBridge(BridgeAlertService):
    """The real Bridge alert service, recording each cascade result it is given and what it returned."""

    def __init__(self) -> None:
        super().__init__(clock=lambda: 1000.0)
        self.seen: list[dict[str, Any]] = []
        self.returned: list[list[Any]] = []

    def check_cascade_risk(self, cascade_result: dict) -> list[Any]:
        self.seen.append(cascade_result)
        alerts = super().check_cascade_risk(cascade_result)
        self.returned.append(alerts)
        return alerts


class _Posts:
    """ThreadManagerProtocol double: returns copies (the analyzer adds keys)."""

    def __init__(self, posts: list[dict]) -> None:
        self._posts = posts

    async def get_thread_posts_temporal(self, thread_id: str) -> list[dict]:
        return [dict(p) for p in self._posts]


def _peers(n: int) -> list[dict[str, Any]]:
    return [{"author_id": f"peer-{i}", "author_callsign": f"Peer{i}", "timestamp": 100.0 + i} for i in range(n)]


async def _note(store: RecordsStore, callsign: str, department: str, *, thread_id: str = "") -> None:
    """One notebook entry with the shared text, written by the production writer (it stamps `updated` now)."""
    await store.write_entry(
        author=callsign, path=f"notebooks/{callsign}/plasma-temp.md", content=_SHARED,
        message="BF-1092 seed", department=department,
        extra_frontmatter={"thread_id": thread_id} if thread_id else None,
    )


# --- the function -------------------------------------------------------------------------------


def test_fewer_than_two_episodes_is_unknown() -> None:
    """T1: no pair is unknown; a second episode gives a score again."""
    first = Episode(id="ep-1", agent_ids=["peer-0"], timestamp=100.0)
    second = Episode(id="ep-2", agent_ids=["peer-1"], timestamp=130.0)
    assert compute_anchor_independence([]) is None
    assert compute_anchor_independence([first]) is None
    assert compute_anchor_independence([first, second]) == 0.0  # control: a pair, no anchors, not time-separated


# --- the cascade check --------------------------------------------------------------------------


_NOT_TWO = {
    "recall-raises": RuntimeError("recall backend down"),
    "recall-empty": [],
    "only-other-owners": [Episode(id="ep-z", agent_ids=["someone-else"], timestamp=100.0)],
    "one-matched": [Episode(id="ep-p", agent_ids=["peer-0"], timestamp=100.0)],
}


@pytest.mark.asyncio
@pytest.mark.parametrize("peer_count", [1, 3])
@pytest.mark.parametrize("answer", list(_NOT_TWO), ids=list(_NOT_TWO))
async def test_cascade_without_two_matched_episodes_reports_unknown(answer: str, peer_count: int) -> None:
    """T2: whatever left fewer than two matched episodes, the level is unknown, never none."""
    emit = MagicMock()
    svc = SocialVerificationService(_Memory(_NOT_TWO[answer]), SocialVerificationConfig(), emit_event_fn=emit)
    result = await svc.check_cascade_risk(
        "author-0", "Author0", "the same unsupported claim", "ch-1", peer_matches=_peers(peer_count),
    )
    assert result is not None
    assert result.propagation_count == peer_count  # premise: every peer counted
    assert result.risk_level == "unknown"
    assert result.anchor_independence_score is None
    assert "not assessed" in result.detail
    assert "independent anchoring" not in result.detail
    emit.assert_not_called()


@pytest.mark.asyncio
async def test_cascade_second_matched_episode_scores_again() -> None:
    """T3 control: the peer's and the author's episodes form a pair, so the levels apply as before."""
    episodes = [
        Episode(id="ep-p", agent_ids=["peer-0"], timestamp=100.0),
        Episode(id="ep-a", agent_ids=["author-0"], timestamp=105.0),
    ]
    svc = SocialVerificationService(_Memory(episodes), SocialVerificationConfig())
    result = await svc.check_cascade_risk("author-0", "Author0", "claim", "ch-1", peer_matches=_peers(1))
    assert result is not None
    assert result.anchor_independence_score == 0.0
    assert result.risk_level == "low"


@pytest.mark.asyncio
@pytest.mark.parametrize("store_cls", [ThreadManager, MessageStore])
async def test_unknown_reaches_the_bridge_as_unknown_and_alerts_nothing(store_cls: type) -> None:
    """T4 seam: Ward Room store -> helper -> service -> Bridge. The Bridge is given "unknown" and returns no alert."""
    recorder = _Recorder()
    router = SimpleNamespace(deliver_bridge_alert=AsyncMock())
    bridge = _SeenBridge()
    store = store_cls(db=None, emit_fn=recorder)
    store.set_social_verification(SocialVerificationService(
        _Memory(RuntimeError("recall backend down")), SocialVerificationConfig(), emit_event_fn=recorder,
    ))
    store.set_echo_services(bridge_alerts=bridge, ward_room_router=router)
    await store._check_cascade_risk(_peers(3), "author-0", "Author0", "the same unsupported claim", "ch-1")
    assert len(bridge.seen) == 1  # premise: the check ran and reached the Bridge
    assert bridge.seen[0]["risk_level"] == "unknown"
    assert bridge.seen[0]["anchor_independence_score"] is None
    assert bridge.returned == [[]]
    router.deliver_bridge_alert.assert_not_awaited()
    assert recorder.count(CASCADE) == 0


# --- the corroboration check --------------------------------------------------------------------


@pytest.mark.asyncio
async def test_corroboration_one_qualified_episode_credits_nothing() -> None:
    """T5: one qualified episode reports 0.0 independence; score, verdict and cascade flag are as before."""
    anchors = AnchorFrame(
        duty_cycle_id="dc-1", channel="ward_room", channel_id="ch-1", department="science",
        participants=["agent-b"], trigger_agent="agent-b", trigger_type="observation",
    )
    episode = Episode(id="ep-b", agent_ids=["agent-b"], anchors=anchors, timestamp=100.0)
    cfg = SocialVerificationConfig(corroboration_threshold=0.01)
    emit = MagicMock()
    result = await SocialVerificationService(_Memory([episode]), cfg, emit_event_fn=emit).check_corroboration(
        "agent-a", "test claim",
    )
    assert result.total_matching_episodes == 1  # premise: the episode passed the confidence gate
    assert result.anchor_independence_score == 0.0
    expected = min(0.5 * min(1 / cfg.corroboration_max_agents, 1.0) + 0.2 * compute_anchor_confidence(anchors), 1.0)
    assert result.corroboration_score == pytest.approx(expected)
    assert result.is_corroborated is True
    assert result.cascade_risk is False
    assert result.independent_anchor_count == 0
    payloads = [call.args[1] for call in emit.call_args_list if call.args[0] == VERIFIED]
    assert len(payloads) == 1 and payloads[0]["anchor_independence_score"] == 0.0


@pytest.mark.asyncio
async def test_corroboration_no_qualified_episode_credits_nothing() -> None:
    """T6: no qualified episode reports 0.0 independence and a 0.0 score."""
    result = await SocialVerificationService(_Memory([]), SocialVerificationConfig()).check_corroboration(
        "agent-a", "test claim",
    )
    assert result.total_matching_episodes == 0
    assert result.anchor_independence_score == 0.0
    assert result.corroboration_score == 0.0


# --- the Ship's Records convergence scan --------------------------------------------------------


@pytest.mark.asyncio
async def test_records_one_match_keeps_the_not_assessed_defaults(tmp_path: Path) -> None:
    """T7: one converging entry gives no pair; the scan keeps its defaults and nothing escalates."""
    store = RecordsStore(SimpleNamespace(repo_path=str(tmp_path), auto_commit=False))
    await _note(store, "laforge", "engineering")
    result = await store.check_cross_agent_convergence(
        anchor_callsign="chapel", anchor_department="medical", anchor_topic_slug="plasma-temp",
        anchor_content=_SHARED,
    )
    assert result["convergence_detected"] is True  # premise
    assert len(result["convergence_matches"]) == 1  # premise: one match, so no pair
    assert result["convergence_independence_score"] == 0.0
    assert result["convergence_is_independent"] is True
    assert BridgeAlertService(clock=lambda: 1000.0).check_wrong_convergence(result) == []


@pytest.mark.asyncio
async def test_records_two_same_thread_matches_still_escalate(tmp_path: Path) -> None:
    """T8 control: two matches form a pair; a same-thread pair scores 0.0 and escalates as before."""
    store = RecordsStore(SimpleNamespace(repo_path=str(tmp_path), auto_commit=False))
    await _note(store, "laforge", "engineering", thread_id="thread-abc")
    await _note(store, "kira", "science", thread_id="thread-abc")
    result = await store.check_cross_agent_convergence(
        anchor_callsign="chapel", anchor_department="medical", anchor_topic_slug="plasma-temp",
        anchor_content=_SHARED,
    )
    assert result["convergence_detected"] is True  # premise
    assert len(result["convergence_matches"]) == 2  # premise
    assert result["convergence_independence_score"] == 0.0
    assert result["convergence_is_independent"] is False
    alerts = BridgeAlertService(clock=lambda: 1000.0).check_wrong_convergence(result)
    assert [a.alert_type for a in alerts] == ["wrong_convergence_detected"]


# --- the echo analyzer --------------------------------------------------------------------------


def _post(pid: str, author: str, body: str, ts: float) -> dict[str, Any]:
    return {
        "id": pid, "thread_id": "thread-1", "author_id": author, "author_callsign": author.title(),
        "body": body, "created_at": ts,
    }


@pytest.mark.asyncio
async def test_echo_of_the_source_alone_is_not_an_echo() -> None:
    """T9: a chain length that admits the source alone scores no pair; nothing echoed, so no echo."""
    posts = [_post("p1", "alice", "the game state is broken and stale", 1000.0)]
    result = await ThreadEchoAnalyzer(_Posts(posts), min_chain_length=1).analyze("thread-1")
    assert result.echo_detected is False


@pytest.mark.asyncio
async def test_echo_with_one_echoer_still_scores() -> None:
    """T10 control: one echoing author forms a pair; a same-thread pair is an echo with 0.0 independence."""
    posts = [
        _post("p1", "alice", "the game state is broken and stale", 1000.0),
        _post("p2", "bob", "I agree the game state is broken stale", 1120.0),
    ]
    result = await ThreadEchoAnalyzer(_Posts(posts), min_chain_length=1).analyze("thread-1")
    assert result.echo_detected is True
    assert result.chain_length == 2  # premise: bob's post joined the chain
    assert result.anchor_independence_score == 0.0


# --- the anchor metric --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_anchor_metric_skips_a_single_episode_without_a_failure(caplog: pytest.LogCaptureFixture) -> None:
    """T11: a minimum that admits one episode skips the thread; it is neither grounded nor a failure."""
    engine = BehavioralMetricsEngine(BehavioralMetricsConfig(anchor_independence_min_episodes=1))
    threads = [{
        "thread_id": "t1", "posts": [], "unique_authors": {"a1", "a2"},
        "channel_id": "ch-1", "channel_name": "science", "title": "Analysis",
    }]
    episode = Episode(id="ep-a1", agent_ids=["a1"], timestamp=100.0)
    memory = create_autospec(EpisodicMemory, instance=True)
    memory.recent_for_agent.side_effect = lambda agent_id, k: [episode] if agent_id == "a1" else []
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.behavioral_metrics"):
        result = await engine._compute_anchor_grounded_emergence(threads, memory)
    assert memory.recent_for_agent.await_count == 2  # premise: both authors were read
    assert result == {"grounded_rate": 0.0, "independence_score": 0.0, "analyzed_threads": 0}
    assert not [r for r in caplog.records if "BF-923" in r.getMessage()]
```

Collected: T1 1, T2 8 (4 answers x 2 peer counts), T3 1, T4 2, T5 to T11 one each: 19. The def line of T11 holds pytest's log-capture type annotation, a code line, which the application tool lists as a warning, not a failure.

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1092 (YYYY-MM-DD), #2207 -- no evidence is not independence: fewer than two episodes give an unknown anchor independence, and the cascade check reports "unknown" instead of "none".**
- **Cause.** `compute_anchor_independence` scored fewer than two episodes as 1.0, so when the cascade check's recall failed or found too few of the echoing authors' episodes, any number of echoing peers read as risk "none" with a detail claiming independent anchoring (#2207).
- **Change.** The function returns None (unknown) there. The cascade check reports `risk_level` "unknown" with no score and says independence was not assessed; it emits no event and the Bridge raises no alert, as for "none". The corroboration check reports 0.0 (nothing credited); the Ship's Records convergence scan keeps its not-assessed defaults for a single match; the echo analyzer reports no echo for a source alone; the anchor metric skips the thread. Contract `prompts/bf-1092-no-evidence-is-not-independence.md`.
- **The Captain sees.** No change in alerts. A cascade result no longer claims independent anchoring when the check found no evidence.
- **Not here.** The elapsed-time rule still counts two unanchored episodes as independent once they are far enough apart (contract section 3, decision 2; stated in `_pair_independent`'s docstring); a visible signal for the unknown level.

```

## 10. PR body paragraph

> **BF-1092 (#2207): no evidence is not independence.** `compute_anchor_independence` scored fewer than two episodes as 1.0, so when the cascade check's recall failed, found nothing, or found too few of the echoing authors' episodes, any number of echoing peers read as risk "none" with a detail claiming independent anchoring. The function now returns None (unknown) for fewer than two episodes. The cascade check reports `risk_level` "unknown" with no score and a detail saying independence was not assessed; like "none", it emits no event and the Bridge raises no alert. The four other callers keep their observable behaviour: the corroboration check reports 0.0 (nothing credited), the Ship's Records convergence scan keeps its not-assessed defaults for a single match, the echo analyzer reports no echo for a source alone, and the anchor metric skips the thread. The dream cycle's provenance sample of one episode now reads null in `GET /api/emergence` and `GET /api/emergence/history`, the value those endpoints already return when nothing is sampled. One test that pinned 1.0 is renamed and inverted; eleven new tests (19 collected) cover the function, the cascade check through the Ward Room stores to the Bridge, and each other caller. The elapsed-time rule for unanchored pairs is recorded in `_pair_independent`'s docstring and left as it is. No threshold, event shape, setting or config field changes. Refs #2207.

## 11. Shared files, stacking and merge

- **The AD-1428 work (S1 to S4, S3b):** merged before this base (the orchestrator reports #2212 and #2213). This slice's source and test files are unchanged since the draft's base (the orchestrator's `git diff --name-only 88898e751 origin/main` is empty over them; every SEARCH anchor matches at the draft's lines on 6acc425). The merged `DECISIONS.md:31` entry says "its result for fewer than two episodes is #2207's subject", which stays true after this slice, so no note is needed there.
- **`PROGRESS.md`:** other items insert at the top under the same anchor (the title and its blank line; BF-1093's entry is first on 6acc425). The anchor holds whichever entry is first, so Q-K1 applies unchanged; the BF-1092 entry lands on top.
- **The ledger pair:** regenerate after any merge, never hand-merge.
- **Stacking.** Apply on main `6acc425` or later. A SEARCH that fails is a hard stop and the Architect re-anchors that block.

## 12. What this does not change

- The elapsed-time rule (`_time_separated`, `_pair_independent`'s code): recorded, not changed (decision 2).
- Every alert threshold, the event rule, `CascadeConfabulationEvent`, `CorroborationVerifiedEvent`, every config field, `bridge_alerts.py`, `_helpers.py`, `dreaming.py`, `proactive.py`, `counselor.py`.
- **Considered, deferred:**
  - A visible signal for the unknown level (a counter, or a Bridge advisory when many peers echo with no evidence). It would add alert volume, and it is a separate decision.
  - Duplicate entries in `matched_episodes`. An episode owned by two matched authors is appended once for each (`social_verification.py:646-647`, `:662`), so one episode can form a "pair" with itself. That direction is a false alarm, not a false all-clear.
  - Author-only evidence. Two or more of the author's own episodes with none of the peers' still score a pair, so the level can be "none" with no peer evidence. A rule on distinct owners would change the classification for cases that do have evidence.
  - The records scan's `convergence_is_independent=True` for a single match: the name claims independence while its consumers read it as "do not escalate". A third key would change the dict's shape.
  - Lower bounds on `echo_min_chain_length` and `anchor_independence_min_episodes`. Validation would change two config contracts; Q-10 and Q-11 make values below two harmless instead.

## 13. Tracking

`PROGRESS.md` (Q-K1); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. The builder writes the merge date for `YYYY-MM-DD`. No roadmap row: the Bug Tracker table lists only bugs filed and deliberately left (`docs/development/roadmap.md:1139`). No DECISIONS.md entry: no architectural choice beyond this BF.

## 14. Acceptance criteria

- [ ] T1 to T11 pass at `-n 0` (19 collected); Q-12's renamed test passes; F1, F2 and F3 green; `gen_ad_ledger.py --check` current; the gate green.
- [ ] M1 to M15 are killed (section 6); results recorded with the C1 tree id and the mutated files' sha256.
- [ ] `compute_anchor_independence` returns None for zero and one episode and a float for two or more (T1, Q-12).
- [ ] With fewer than two matched episodes the cascade check reports "unknown", a None score and "not assessed", for a failing recall, an empty recall, a recall of other owners' episodes and one matched episode, with one peer and with three (T2); it emits nothing and the Bridge returns no alert through the Ward Room path (T4).
- [ ] Two matched episodes classify as before (T3; the existing level tests in `tests/test_social_verification.py:250-328`).
- [ ] The corroboration, records, echo and anchor-metric callers keep their observable behaviour (T5 to T11).
- [ ] No threshold, event shape, setting or log line added or changed; only the six C1 paths and the three C2 paths staged.
- [ ] No added prose line holds the three banned stems; commit subjects carry no `AD-` or `BF-` token; tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:126-132` matches.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 14 `Q-` headings (Q-1 to Q-13, Q-K1): 13 SEARCH/REPLACE blocks (Q-1 to Q-12, Q-K1) and 1 new file (Q-13). Staged paths: C1 6 (`src/probos/cognitive/social_verification.py`, `src/probos/knowledge/records_store.py`, `src/probos/ward_room/thread_echo.py`, `src/probos/cognitive/behavioral_metrics.py`, `tests/test_social_verification.py`, `tests/test_bf1092_no_evidence_is_not_independence.py`); C2 3 (`PROGRESS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`). Tests: 11 new functions (19 collected), 1 renamed (`test_provenance_single_episode_returns_trivial` to `test_provenance_single_episode_is_unknown`), none removed. Mutants: 15, 15 expected killed.

## 15. Verified Against Codebase (2026-12-20; re-checked 2026-12-21 where listed first)

**Re-checked 2026-12-21** on main `6acc425239f0575ea377fc5ac1208a1d3571de3a` as read in `G:\tmp\main-read-6acc42523` (the commit id is the task's; no git command ran in this call):

```
src/probos/cognitive/social_verification.py
  :35, :48, :50, :158-162, :206-228 (:210 -> float; :224-225 return 1.0), :264-268 (the other
  version_independence_weight line, followed by -> ProvenanceValidationResult, so Q-4's SEARCH is unique),
  :421-426, :673-696, :714-736 (:725 the emit rule, once; :729-732 emit inside try)
src/probos/knowledge/records_store.py:1490-1503   (:1496-1498 the call and writes; :1499-1502 except writes 0.0, False)
src/probos/ward_room/thread_echo.py:145-164       (:151 the call; :155-163 the result)
src/probos/cognitive/behavioral_metrics.py:636-647 (:639-640 min skip; :642 call; :646 > 0.3)
tests/test_social_verification.py:974-983          (the trivial-case test)
tests/test_bf921_counselor_event_delivery.py:220-244, :270-303 (one episode per id, same thread; "low" read via check_cascade_risk)
tests/test_bf923_episodic_recall_callers.py:453, :478 (patch the function to 0.6)
scripts/gen_ad_ledger.py:124-132                   (the status patterns)
PROGRESS.md:1-3                                    (title, blank, BF-1093's entry first)
DECISIONS.md:31                                    ("its result for fewer than two episodes is #2207's subject")
Glob: tests/test_bf1092*.py absent; test_ad583g_source_tracing.py, test_issue2116_g1_dream_events.py,
      test_emergence_metrics.py, test_ad1184_ad_ledger.py, test_standing_orders_layout.py,
      docs/development/ad-ledger-snapshot.json, docs/development/open-ads-report.md present
```

**Read 2026-12-20** on origin/main `56a086f07c926b209b76a911ed716eeb11dfa44e` (in `D:\ProbOS-worktrees\s2`); not re-checked in the revision except where the list above repeats a line:

```
src/probos/cognitive/social_verification.py
  :26-41    CorroborationResult; :35 anchor_independence_score: float
  :44-54    CascadeRiskResult; :48 risk_level comment; :50 anchor_independence_score: float
  :107-111  _same_thread
  :114-146  _are_independently_anchored (None anchors -> False)
  :149-151  _time_separated(ep_a, ep_b, threshold: float = 60.0)
  :154-167  _pair_independent: same thread -> False, else anchors or time
  :206-251  compute_anchor_independence; :210 -> float; :224-225 if len(episodes) < 2: return 1.0
  :421-425  check_corroboration's call; :462 len(qualified) >= 2 count guard
  :489-494  score: 0.3 * (independence if len(qualified) >= 2 else 0.0)
  :498-501  cascade_risk: len(qualified) >= 2 and independence < threshold
  :554      anchor_independence_score=independence; :569-576 CORROBORATION_VERIFIED payload
  :603-604  no peer matches or cascade off -> None
  :625-634  both recalls in try, debug log, continue with what was recalled
  :646-647, :662  _owned_by per peer and for the author, appended to matched_episodes
  :673-677  check_cascade_risk's call; :678 prop_count
  :681-690  classification; :695-696 "Peer posts have independent anchoring" detail
  :714-722  CascadeRiskResult(...); :725-734 emit on medium/high only
src/probos/bridge_alerts.py
  :804-836  check_wrong_convergence; :809 convergence_is_independent default True; :815 score read after
  :838-844  check_ward_room_echo; :842 default 1.0; :843 >= 0.3 -> []
  :1154-1183 check_cascade_risk; :1156 not medium/high -> []; :1169 high -> ALERT
src/probos/ward_room/_helpers.py:67-83   service call :70-77; Bridge :78-81; except :82-83
src/probos/ward_room/threads.py:170-172, :183-196, :198-213 (late binding, delegation); :644 call
src/probos/ward_room/messages.py:115 _check_cascade_risk; :326 call
src/probos/cognitive/behavioral_metrics.py:584-676  :639-640 min-episodes skip; :642 call; :646 > 0.3; :649-656 failures; :658-663 BF-923 warning; :672-676 result dict
src/probos/config_models/emergence.py:372  anchor_independence_min_episodes: int = 3
src/probos/config_models/knowledge.py:405-421 SocialVerificationConfig (:410 0.4, :411 5, :414 cascade_enabled True); :483 echo_min_chain_length: int = 3
src/probos/ward_room/thread_echo.py:37-44 ThreadEchoResult (:44 default 1.0); :62-71 ctor; :101, :125 chain guards; :131-164 scoring and result
src/probos/knowledge/records_store.py:1309-1343 signature and defaults (:1335 0.0, :1336 True); :1416-1417 convergence matches; :1434-1441 agents/departments guard; :1479-1502 scoring and except
src/probos/knowledge/records_store.py:59-70 reserved frontmatter keys (no thread_id); :752-766 write_entry signature (extra_frontmatter keyword); :825-877 frontmatter keys; :876-877 extra_frontmatter merged
tests/test_issue2116_g1_dream_events.py:90-98 RecordsStore(SimpleNamespace(repo_path=..., auto_commit=False)) and write_entry seeding
src/probos/cognitive/dreaming.py:1174-1200 adjacency and components; :1278-1325 Step 7g scoring; :1522-1531 Step 9
src/probos/cognitive/emergence_metrics.py:67  provenance_independence: float | None = None
src/probos/events.py:634-656  CascadeConfabulationEvent, CorroborationVerifiedEvent
src/probos/cognitive/counselor.py:729, :1096-1097, :1560  cascade event subscription and handler
src/probos/event_persistence.py:192 CASCADE_CONFABULATION_DETECTED; :211 CORROBORATION_VERIFIED (both inside GRANDFATHERED, :119;
  DECLARATIONS :47-103 names neither; is_routed :477-479 and durable_record_key :482-486 give False and None for both: no events.db row)
src/probos/cognitive/emergence_metrics.py:69-71 to_dict returns asdict(self); :357 snapshots kept in a deque(maxlen=100), in memory
src/probos/routers/system.py:33 APIRouter mounted under "/api"; :676-685 GET /emergence returns latest_snapshot.to_dict(); :688-702 GET /emergence/history
src/probos/proactive.py:3583 not convergence_is_independent; :3592, :3604 score reads
src/probos/startup/finalize.py:6534-6536 ThreadEchoAnalyzer(min_chain_length=src_cfg.echo_min_chain_length)
src/probos/cognitive/episodic.py:482-493  slot id returned unchanged without a registry
tests/test_social_verification.py:15-27 imports; :250-328 level tests (two or more episodes); :896-912; :976-984 the trivial-case test
tests/test_bf920_cross_agent_verification.py:23-37 imports; :112-120; :211-218 (recall [] , asserts source_agent); :224-261 store harness
tests/test_ward_room_identity_keys.py:407-424 (two episodes, 1.0)
tests/test_ad583_wrong_convergence.py:26-74 helpers; :167-179 defaults pinned (0.0, True)
tests/test_ad583g_source_tracing.py:52-64 ThreadEchoAnalyzer(min_chain_length=...)
tests/test_behavioral_metrics.py:22, :30-31 imports; :567-603 harness
tests/test_issue2116_g1_dream_events.py:101-124 wrong convergence reaches the Counselor
prompts/bf-920-cross-agent-verification-echoes-and-alerts.md:42 the time rule kept for notebook entries
gh issue view 1793: body, "it reports no cascade whenever fewer than two episodes match, whatever the peers said"
docs/development/roadmap.md:1139 the Bug Tracker's table header: bugs filed and deliberately left
```

## 16. Absence Verified (2026-12-20; A1 in part, A11 and the uniqueness notes of section 6 re-run 2026-12-21 on 6acc425)

```
A1 CLAIM: the function has exactly seven production calls outside its definition: five edited by this slice, dreaming.py's two unchanged
   RUN:   Grep "compute_anchor_independence|_pair_independent|_time_separated" in src/
   FOUND: behavioral_metrics.py:642; dreaming.py:1298, :1528 (alias _cai583, imported :1524); records_store.py:1496;
          thread_echo.py:151; social_verification.py:421, :673 (and :248, :479 for _pair_independent)
   HOLDS: yes: seven calls, five callers in the table plus dreaming's two
   RE-RUN 2026-12-21: Grep "compute_anchor_independence\(" in src/ (6acc425): behavioral_metrics.py:642, records_store.py:1496,
          thread_echo.py:151, dreaming.py:1298, social_verification.py:206 (def), :421, :673; the same lines. The alias
          (dreaming.py:1524-1528) and the _pair_independent/_time_separated part were not re-run.
   RE-RUN 2026-12-21 (review round 1 repair): Grep "compute_anchor_independence\(" in src/ gives the six lines above (plus the def :206
          and three comment or docstring mentions, behavioral_metrics.py:592, social_verification.py:176, :276); Grep "compute_anchor_independence as|import
          .*compute_anchor_independence|_cai583\(" in src/ gives imports behavioral_metrics.py:600, records_store.py:1468,
          dreaming.py:1280, the one alias dreaming.py:1524 and its call :1528. Seven calls; the _pair_independent part not re-run.

A2 CLAIM: nothing in src/ reads CorroborationResult.anchor_independence_score or CascadeRiskResult beyond the paths named
   RUN:   Grep "anchor_independence_score|risk_level|CascadeRiskResult|convergence_is_independent" in src/ (excluding social_verification.py);
          Grep "anchor_independence|independent_anchor_count" in tools/
   FOUND: bridge_alerts.py:809, :842, :1156, :1159, :1163; behavioral_metrics.py:67, :259 (its own snapshot);
          behavioral_probes.py:263 (that snapshot); chain_optimizer.py, journal.py (an unrelated risk_level); events.py:638, :643, :656;
          counselor.py:1566-1576 (event handler); records_store.py:1336, :1498, :1502; proactive.py:3583; _helpers.py:123 (echo);
          thread_echo.py:44, :163; tools/corroboration_tool.py:11, :69, :85 (independent_anchor_count only)
   HOLDS: yes

A3 CLAIM: convergence_independence_score is read only when convergence_is_independent is false
   RUN:   Grep "convergence_independence_score" in src/
   FOUND: bridge_alerts.py:815 (after the :809 return); proactive.py:3592, :3604 (inside the :3583 branch); records_store.py:1335, :1497, :1501
   HOLDS: yes

A4 CLAIM: no writer puts a thread, channel or duty-cycle field into notebook frontmatter
   RUN:   Grep "\"duty_cycle_id\"|'duty_cycle_id'" in src/; Grep "frontmatter_fields|extra_frontmatter|envelope_fields|envelope=" in src/;
          Grep -c "thread_id|channel_id|duty_cycle" in tools/publish_finding_tool.py
   FOUND: memory_security.py:172 only (not frontmatter); extra_frontmatter callers after_action.py:381 and stand_down.py:337
          (each under one key), publish_finding_tool.py:700 (0 matches of the three names in that file);
          write_entry's own keys records_store.py:827-871
   HOLDS: yes for src/; the readers are dreaming.py:1286-1288 and records_store.py:1483-1485

A5 CLAIM: Step 7g never passes fewer than two entries
   RUN:   Read dreaming.py:1169-1200
   FOUND: :1174-1175 same-agent pairs skipped; :1178-1180 adjacency only on a cross-agent match; :1184 a node with no adjacency starts no component
   HOLDS: yes: every component holds a node and at least one neighbour

A6 CLAIM: no code interprets EmergenceSnapshot.provenance_independence; its consumers are the two HTTP endpoints that serialize
          the whole snapshot, and no UI code requests them
   RUN:   (2026-12-20) Grep "provenance_independence" in src/; (2026-12-21, review round 1 repair) Grep "provenance_independence|
          provenanceIndependence" in src/ and ui/src; Grep "/emergence|emergence_metrics|synergy|coordination_balance" in ui/
          (node_modules excluded); Grep "snap\w*\.to_dict\(|asdict\(snap" and "latest_snapshot|engine\.snapshots" in src/
   FOUND: emergence_metrics.py:67 (definition), :69-71 (to_dict = asdict); dreaming.py:1522 (comment), :1529 (the write);
          to_dict of this snapshot returned by routers/system.py:685 (GET /api/emergence) and :701 (GET /api/emergence/history);
          the other to_dict and latest_snapshot hits are other engines' snapshots or name no such field; ui/: 0 matches
   HOLDS: yes. The ui/ search ran on this worktree's HEAD 862ea38, which differs from 6acc425 under ui/src only in 16 audio
          and voice files. The reviewer executed one sample through FastAPI: HTTP 200 with provenance_independence: null.

A7 CLAIM: nothing on main already changed this
   RUN:   git log --all --oneline -i -E --grep "BF-1092|#2207|anchor.independence" -n 20;
          git show origin/main:src/probos/cognitive/social_verification.py | grep -n -E "if len\(episodes\) < 2|return 1.0|..."
   FOUND: 20fdb2717, dac298566, e24ad153b, 4018ada8e, bd535a798, b9b4306b9 (none is BF-1092); :224, :225 return 1.0; :681
   HOLDS: yes (2026-12-20). 2026-12-21: the git log was not re-run; on 6acc425 social_verification.py:224-225 still reads
          `if len(episodes) < 2: return 1.0` (Read), and tests/test_bf1092*.py is absent (Glob).

A8 CLAIM: no existing test asserts "none" for fewer than two matched episodes, or reads the corroboration score's 1.0
   RUN:   Grep "risk_level.{0,6}\"none\"|independent anchoring|corroboration, not cascade" in tests/;
          Grep "anchor_independence_score ==|convergence_is_independent...|provenance_independence ==" in tests/
   FOUND: test_social_verification.py:272, :912 (two episodes each); score assertions in test_social_verification.py:159, :231, :370,
          :394, :878, :893, :911, test_bf920:186, :193, test_ward_room_identity_keys.py:424, test_ad583g:243 (all two or more,
          or a constructed result); test_ad583_wrong_convergence.py:96-243 (two notes, or none); :641 (direct assignment)
   HOLDS: yes; the one test that pins the trivial case is Q-12's

A9 CLAIM: no source-scan test reads the changed lines
   RUN:   Grep "len\(episodes\) < 2|getsource\(...|social_verification\.py\"\)\.read_text|thread_echo\.py\"\)\.read_text" in tests/
   FOUND: none; the AD-1346 census files (ad1346_effect_census.py, ad1346_file_write_census.py) name records_store.py by function (_git_sync, write_entry), not by line
   HOLDS: yes (2026-12-20; not re-run)

A10 CLAIM: no other change since the draft's base edits the files this slice edits
   RUN:   (2026-12-20) Grep of block headings and names in prompts/ad-142[78]-*.md; (2026-12-21) the orchestrator's
          `git diff --name-only 88898e751 origin/main` over the contract's files, and every SEARCH anchor read on 6acc425
   FOUND: the orchestrator reports the diff empty; all twelve anchors occur once at the draft's lines
   HOLDS: yes, on the orchestrator's diff plus the anchor reads (the diff itself was not run in this call)

A11 CLAIM: the test and script readers of the changed names are the 8 test files section 7 lists, and no script reads them
   RUN:   Grep "compute_anchor_independence|check_cascade_risk|check_corroboration|CascadeRiskResult|CorroborationResult|_pair_independent"
          in tests/ and in scripts/ (6acc425, count mode)
   FOUND: scripts/: 0; tests/: test_social_verification.py 57, test_bf920_cross_agent_verification.py 11, test_ad583_wrong_convergence.py 7,
          test_ad1426_s4_corroboration_tool.py 5, test_ward_room_identity_keys.py 3, test_bf923_episodic_recall_callers.py 2,
          test_behavioral_metrics.py 1, test_bf921_counselor_event_delivery.py 1 (87 hits, 8 files)
   HOLDS: yes for these six names; a test reaching a caller under another name is not covered by this search (section 7)
```

Evidence I could not gather: no shell command ran in the revision call (an `ls` was denied), so the base id `6acc425` and the empty diff rest on the orchestrator's statement plus the anchor reads above. In the draft call, `git -C D:/ProbOS-worktrees/s2 rev-parse` was denied, so the s2 tree's identity with that day's main rested on the task's statement plus A7's `git show origin/main:` line check.

## 17. Prior Art and Blind Spots (date used: 2026-12-20)

- **Prior art:** skipped as a bug repair to ProbOS-specific plumbing (the standing order applies the external review to new capability and design work). The principle is the standard one of three-valued reporting: an unknown is its own value, not a default of either verdict. Internally, AD-583's own records scan already returns a not-assessed pair (0.0, True) when nothing is scored (`records_store.py:1335-1336`), and `EmergenceSnapshot.provenance_independence` already uses None for "not computed"; this slice reuses both instead of inventing a third convention.
- **Blind spots:** section 12's deferred list (duplicate entries, author-only evidence, the single-match name, the config lower bounds, the unknown signal) and decision 2's pair path.

## 18. Inconsistencies found (not edited here)

1. #2207's body places `knowledge/records_store.py:1496-1498` under "not defective on the paths read", yet one match gives `convergence_is_independent = True` there, the same reading at the scan. Its consumers do not escalate it, so the effect is benign; Q-9 keeps that behaviour and only stops scoring it 1.0.
2. The guards #2207 counts on, `anchor_independence_min_episodes` and `echo_min_chain_length`, are plain ints with no lower bound (`config_models/emergence.py:372`, `config_models/knowledge.py:483`): "guarded" holds only for values of two or more.
3. `CascadeConfabulationEvent.risk_level`'s comment lists "low" (`events.py:638`), but only medium and high are emitted (`social_verification.py:725`).
4. `ThreadEchoResult.anchor_independence_score` defaults to 1.0 (`thread_echo.py:44`) and `check_ward_room_echo` reads a missing score as 1.0 (`bridge_alerts.py:842`): a no-echo result carries 1.0. It is read only when `echo_detected` is true (`:840`), so this slice leaves it.
5. `tests/test_bf921_counselor_event_delivery.py:221-223`, `_SameThreadEpisodes`'s docstring, says one episode alone scores 1.0. After this slice it scores None. The test asserts nothing on it (its cases hold two or more episodes), and the file is outside the six C1 paths, so it is left; a later edit of that file may update the sentence.

## Engineering principles checklist

- [x] Single responsibility: the rule "too few episodes, unknown" has one home (Q-5 and Q-4's docstring); each caller states its own meaning once.
- [x] Open for extension, and Liskov: no subclass or protocol changes; the return type widens and every call site handles the new value explicitly (none relies on an exception).
- [x] Interface segregation and dependency inversion: no new dependency; no constructor changes.
- [x] Law of Demeter: no new cross-module private access in production; the tests call the stores' `_check_cascade_risk` and the engine's `_compute_anchor_grounded_emergence` as their existing tests do.
- [x] DRY: no new helper; the existing not-assessed values are reused.
- [x] Exception tiers: no new `except`; no `None` reaches a comparison inside an existing `except`.
- [x] Configuration: no new field.
- [x] Types: `float | None` annotated on the function and on `CascadeRiskResult.anchor_independence_score`.
- [x] Tests: happy path, unknown path and boundary (zero, one, two) for the function and each caller; one seam test across Ward Room store, service and Bridge; order-independent (each test builds its own objects; T7 and T8 write only under `tmp_path`).
- [x] Cloud-ready: no new database access.
