# AD-1302 S1 (#1355): the currency of borrowed Ship's Records claims in an agent's working context, observed at the tool sink in shadow

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-02
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-02 (fresh-read review: the config field's three frozen consumers, four test specs that could not kill their mutants, two unenrolled populations, the I11 carrier census; see §15)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-28 (full re-verification against `main` `1d9ba205`: every anchor, SEARCH block, test pin, census and absence re-run; four SEARCH blocks re-cut for BF-969, BF-932 and AD-1357; three more frozen consumers named (the facade field count, the AD-1152 default-config pop, the ToolRegistry SRP row); BF-932's `entry_fingerprint` and AD-1357's `sources_out` decided as not reused; see §15)
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-23 (re-anchored on `main` `4feda6493`; section 9 in Q-block form with the whole test file; the switch is now off by default and classified; the log line carries no path and no exception text; a timestamp comparison corrected; POSIX cases; section 17 lists every change)
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-23 (review round 1, findings R1 to R4: a claim is held once a model request carried its entry; the claim keeps its retrieval's reader; one check's work is bounded; a failing cleanup is contained; section 18)
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-23 (review round 2, finding F1: a read that fails is charged to the check's budget; section 19)

**Status:** ready to build. **Tier HIGH:** it adds one statement to `ToolRegistry.check_and_invoke`, the one tool sink, one `with` to `CognitiveAgent.handle_intent`, the intent entry, and one statement to each transport of the model gateway. It is slice 1 of AD-1302 and does not complete #1355. The authored part of each commit body ends with `Refs #1355.`; only the repository's standing attribution trailer follows it.
**Base:** main `4feda6493`, tree `2aa04b26c`, read in this draft worktree. Nothing in this contract was executed while revising it: no pytest, no python except `scripts/ad_ceiling.py`. Every SEARCH anchors on text, not on a line number. BF-1117 (#2238) may merge first: it edits `runtime.py` in the phase 3 block (`:3035-3069`) and the same tracker tops, and moves no anchor here.
**Number:** no new AD or BF (`scripts/ad_ceiling.py`, 2026-12-23: highest AD-1433).
**Kind:** one item, three commits (contract, change, trackers): one review, one gate, one PR.
**Estimated size:** product 1 new file (about 330 lines) and 9 edited files (about 190 added lines).
**Estimated tests:** 20 new nodes in `tests/test_ad1302_s1_claim_currency.py` (T1 to T20; T15 runs on POSIX only, so Windows shows 19 passed, 1 skipped). Three frozen tests change by one entry each.
**Text:** all new text is ASCII. No added prose line of the product, test, tracker, commit or PR text holds the three banned stems (`fix`, `clos`, `resolv`); tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:137-143` matches. Identifiers that exist already (`_resolve_records_reader`) are exempt.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 0. Premise: what is present on this tree

| # | Fact | Evidence |
|---|---|---|
| P1 | `compute_claim_id` hashes `(title, claim, basis)`: it identifies content, so a corrected finding has a different id. | `src/probos/knowledge/claims.py:23-31` (unchanged since `1d9ba205`) |
| P2 | `publish_finding` writes each finding to `notebooks/<callsign>/<slug>-<claim_id[:8]>.md`. A corrected finding lands at a **new path** and nothing links it to the old one. | `src/probos/tools/publish_finding_tool.py:659`, `:693` (unchanged) |
| P3 | A rewrite of the **same path** through `write_entry` increments `revision`. The first write has no key, which means revision 1. | `src/probos/knowledge/records_store.py:837-849` |
| P4 | ProbOS already names a record's stable identity `record:{path}@{revision}`. | `src/probos/knowledge/provo.py:126-137` (unchanged) |
| P5 | `RecordsStore.publish` rewrites `status` and `updated`, not `revision`. | `records_store.py:1707-1731` |
| P6 | AD-550 deduplication suppresses a write whose word similarity to a recent entry is 0.8 or higher. | `records_store.py:1156` |
| P7 | Borrowed Records text reaches an agent through `OracleService.query_formatted` (the passive recall and the AD-696 lookup) and through the `oracle_query` tool (`query_with_provenance`, `_render`). Each Records result's metadata carries `path` and `frontmatter`. | `cognitive_agent.py:12400`; `cognitive/sub_tasks/query.py:274`; `oracle_query_tool.py:207-236`, `:336-339`, `:397`; `oracle_service.py:1190-1194`, `:1247-1253` |
| P8 | A semantic hit's frontmatter comes from the index sidecar, which can lag the disk. Since BF-1015 S2 each semantic hit is also read once from disk as the reader, for access and length only; the row's text and frontmatter are still the index's. | `oracle_service.py:277-321`, `:1231-1253`; `semantic.py:447` |
| P9 | AD-1346 holds a work ticket at three entries and checks it in shadow at the tool sink. Test I10 pins the last statement of `handle_intent` as a `Try` whose `finally` is exactly `<hold>.end()`. | `cognitive_agent.py:8478-8482`; `tools/registry.py:399-400`; `tests/test_ad1346_admission_ticket_issue.py:551-578` |
| P10 | `required` defaults to `READ` and almost no caller passes it, so the sink cannot tell a consequential call from a read. | `tools/registry.py:370` |
| P11 | AD-1357's `sources_out` carries `(source_tier, path)` of each rendered result: no revision, no `updated`. | `oracle_service.py:827-835`, `:887-888` |
| P12 | BF-932's `entry_fingerprint(path)` is async, has no classification gate, and raises what `_safe_path` and the read raise. | `records_store.py:1573-1586` |
| P13 | A frontmatter that does not load reads as `{}`; an unknown classification reads as private; an empty author is nobody. | `records_store.py:337-351`, `:115-135`, `:204-225` |
| P14 | **New since the last revision.** `read_record` (BF-1015 S1, #1904) renders one Records entry whole, by path, for the calling agent. | `src/probos/tools/read_record_tool.py:224-253` |
| P15 | **New since the last revision.** `ToolRegistry` spans lines 85 to 584: exactly 500, the SRP limit. | `tools/registry.py:85`, `:584`; `scripts/check_architecture_principles.py:187`, `:566` |

## 1. Problem

AD-1302 plans reassessment for **stored** derivations. Nothing covers a claim already assembled into an active agent's context. An agent reads a crewmate's Records entry at revision 1 and the author then corrects it to revision 2. Mid-task the agent still holds revision 1 and can act on it. Nothing records which revisions entered the context (AV2), so nothing can notice. Asking the model to check again does not work: in arXiv 2608.25553 agents checked provenance in about one episode in five and made stale-consistent decisions in 74.7% to 77.3% of superseded episodes. The check has to be infrastructure (the LLM Independence principle).

## 2. Solution overview

1. **Ledger.** While the switch is on, `handle_intent` holds a per-intent `ContextClaimLedger` in a context variable for the duration of the intent's work.
2. **Offer at render.** Where the Oracle turns a Records result into text, the renderer offers the ledger that entry's exact text with `(path, revision, updated, reader, via)`. The reader is the one the retrieval used. An offer is not yet a claim.
3. **Hold at the model gateway.** When a model endpoint accepts a request made inside the intent, the ledger looks for each offered text in the messages that were posted. An entry that stands there whole becomes a held claim. One the assembler dropped, or a bound cut, does not.
4. **Check at the tool sink, in shadow.** `check_and_invoke` asks a `ClaimCurrencyMonitor` to compare each held revision with the store's current revision **on disk, for the same reader**, within a fixed budget of work. The monitor counts each disposition and logs the first finding of each claim that is not fresh. **Nothing is refused, no text changes, no event is emitted, no episode is touched.**
5. **Population census.** A test freezes the Oracle consumers in `src` and says which are enrolled.

S1 measures how often an agent reaches an effect point holding a claim that has since changed. That figure decides whether the later slices are worth building.

## 3. Decisions

- **D1 (identity).** The Records path plus the store's revision (P4). `claim_id` is rejected (P1), and so is a byte digest (D6). A correction at a **new path** (P2) is not linked by S1 and is reported unknown (section 11); S2 owns the authorized link.
- **D2 (the carrier).** The ledger has its own `ContextVar`, `CURRENT_CLAIM_LEDGER`, holding one **mutable** object: tasks created inside the scope copy the context and share it. It is not keyed on the AD-1346 ticket, which is None when its issue is refused or its switch is off. Rejected: setting the variable at the first offer, which would persist in the agent's long-lived task and carry one intent's claims into the next. **No new or changed `src` file may contain the text `CURRENT_TICKET`** (`tests/test_ad1346_admission_ticket_issue.py:581-592`), **and `claim_currency.py` may not contain `admission_service` or import `probos.admission`** (`tests/test_ad1346_admission_service.py:645-662`).
- **D3 (the scope's place).** `with claim_ledger_scope(<the runtime's monitor>):` inside `handle_intent`'s existing `try` body, around the one `return await`. I10 still holds (P9). Only the intent entry is enrolled; proactive thinks, direct messages and Ward Room notices all pass it.
- **D3a (cleanup; finding R4, repaired now).** `end()` runs in its own `try` inside the scope's `finally`, an `Exception` from it is logged by type, and the variable is put back in a nested `finally`. Nothing in the code raises there today, so the finding is injected-only and could have been a follow-up. It is repaired because this revision changes `end()`, the repair adds no behaviour, and a later change to `end()` would otherwise reach the intent's result. T16; CC-29.
- **D4 (offering).** `claim_currency.offer_claims(items, *, via)` takes `(tier, metadata, reader, text)` for each rendered entry. Only `tier == "records"` with a reader is offered. Both renderers pass a generator, so without a ledger nothing is computed, and an exception while it runs stays inside `offer_claims`. The tool gets each entry's text from `_render` itself (`entries_out`), because rendering an entry twice can give two ages. The output of both renderers is byte-identical with and without a scope (T6, T7). `sources_out` is not reused (P11).
- **D4a (the reader; finding R3).** `OracleService.query` has the pair Tier 2 retrieved with; while a ledger is held it puts that pair on each Records result as `OracleResult.records_reader`, and `ProvenanceEnvelope.records_reader` carries it to the tool. No renderer asks for the reader again, so an identity update between the two moments changes nothing and the older resolver's exception text gets no new route to a log. Both fields default to None and are outside `repr` and equality. Rejected: a key in `metadata` (some consumers project it, so an agent could see it), an extra argument to `query` (about 30 doubles have a narrower signature).
- **D4b (what "shown" means; finding R2).** An entry is shown when its whole rendered text stands in the messages of a request that a model endpoint accepted during the intent. The statement is `mark_shown(messages)`, after the endpoint's answer parsed, in `_call_openai` and `_call_ollama_native`: the lists actually posted. SK8 (`tests/test_ad1346_admission_ticket_sinks.py:532-542`) pins that every real model call passes one of the two. So one seam covers the prompt assembler (an Oracle section is kept or dropped whole), the chain's analyze and compose steps, the agentic loop with its output bound, and any later assembler.
  - **Kept in part:** the entries that stand whole are held, a cut one is not. The figure can miss a claim that way and cannot invent one. `not_shown` counts, at each tool call, the offers no request has carried whole, so a figure that is low for this reason shows it. Text changed on the way (a masked secret, a summary) and a replayed cached answer count the same way.
  - **Any model of the intent counts,** a summarizer's request included.
  - **Rejected:** a commit in each assembler (`cognitive_agent.py` twice, `sub_tasks/analyze.py`, `sub_tasks/compose.py`, the loop: the next assembler would be missed); calling the figure "offered" and deferring the rest (the finding has ordinary reach, and the figure decides whether S2 and S3 are built); matching the path or the first words (a path can stand in other text, and a cut entry would count).
- **D5 (what counts as known).** The shown revision is known only when `frontmatter` is a non-empty dict with a non-empty `updated`; it is then `frontmatter.get("revision", 1)` when that is an int (not a bool) from 1 to 2^31-1. Anything else is held with `revision=None` and counts as `unknown_identity`, so an empty index sidecar is not read as revision 1.
- **D5a (comparing `updated`; corrected in this revision).** The index sidecar writes a YAML timestamp with `json.dumps(..., default=str)` (`semantic.py:447`), that is `str(value)`, with a space. The earlier contract used `isoformat()`, with a `T`, so every record whose `updated` YAML loads as a timestamp would have counted `changed_same_revision` on the semantic path. `record_updated_text` now uses `str(value)`; T5 and CC-17 pin it.
- **D6 (the current revision).** New synchronous `RecordsStore.current_revision(path, *, reader_id, reader_department, scope="ship", budget=None)`. It reads the file, never the index (P8), and applies `record_is_readable` for the retrieval's reader, at the scope Tier 2 uses. A record the reader may no longer read answers `withheld` with no revision. It never raises. `entry_fingerprint` is not reused (P12): async, ungated, raising, and a digest taken at the read would hash the disk, not what was shown.
- **D6a (the bound; finding R1).** One sink check shares one `RevisionBudget`: characters of file read, characters of frontmatter and YAML events. The event stream is read first and stops at the budget; the load runs only for what it admitted. Parse time follows events: the reviewer's 300-item list cost about 14.5 ms a record against about 1.1 ms for the bench's plain one, on this host. A refused record, and every claim after the budget is spent, is `unchecked`: counted, never guessed. A YAML merge key (`<<`) is refused, because what it expands to is not bounded by its events; `write_entry` writes none. The three figures were chosen from those two measurements by arithmetic, not measured; section 7 measures them. Claims are taken in the order shown, so a large first record can leave the later ones unchecked.
  - **A failed read (round 2, F1).** A read that raises once the file is open (bytes that are not UTF-8, an I/O error, an error at close) does not say how much it read, so it spends all the file text the check had left. The failing claim is `unknown`, as before; the later ones are `unchecked`. This overcharges on purpose: one such record hides the claims after it in that check, and `unchecked` shows it. A refused `open` read nothing and spends nothing; the claim cap bounds how many there are.
  - **Rejected for it:** reading bytes and decoding afterwards (an exact charge for a decoding error, but none for an I/O error, and the budget's unit changes); charging a refused `open` too (one locked file would hide claims whose check costs no more than usual).
  - **Rejected:** a time limit between claims (one record can pass it alone, and the same claims would be checked on one host and not on another); a line scan for the needed keys, or libyaml (a second reading of a frontmatter, which BF-940 and BF-970 removed); moving the parse off the loop (the tool could change the record before the check reads it, and it needs a queue and a shutdown); a lower claim cap alone (one record is enough to pass the limit).
- **D7 (dispositions).** `fresh`; `stale` (the disk's revision is higher: the only correction signal); `regressed` (lower); `changed_same_revision` (same revision, different `updated`, as after `publish`); `missing` (no file, or under `_archived/`); `withheld`; `unknown` (unreadable, malformed, traversal); `unknown_identity` (D5). At the sink also `no_ledger`, `empty_ledger`, `not_shown` (D4b) and `unchecked` (claims past the per-sink cap of 16 or the budget of D6a). `unchecked` and `not_shown` are not findings and log nothing.
- **D8 (the sink).** `currency_at(monitor, *, effect, tool_id, agent_id)` is one statement in `check_and_invoke`, after the stop refusal and the tool-existence check and before the permission check. It calls only an exact `ClaimCurrencyMonitor`, returns None, awaits nothing and lets no `Exception` out.
- **D8a (its cost).** Off, the statement is one attribute read, one call and one type comparison. On, it adds a ContextVar read and a locked count, and at most 16 file reads **on the event loop**, within D6a's budget. Nothing is awaited, so the stop-first order and I10 stand as they were. A model call made while offers wait also searches its messages for them, once, after the endpoint answered. The Tier stays HIGH for its place, not its cost. Section 7 gives `bench.py` and the limits the orchestrator measures at C1.
- **D9 (observability, and AD-1337; changed in this revision).** An in-memory tally of `(effect, disposition)` and a `failures` count, plus one INFO line, marked `AD-1302 S1 claim currency`, the first time a ledger finds a claim not fresh. **No line or counter carries text an agent or a peer wrote.** A path holds words the author chose (a slug of its title or topic), so the line names the record by `record=<first 12 hex of the sha256 of its path>`; an operator with the store can match it. An exception is named by its type only, because its text can hold a record's content. The line also holds the agent id, a registered tool id, two integers and two constants. S1 persists nothing and emits no `EventType`.
- **D10 (the switch; changed in this revision: OFF by default).** `RecordsConfig.claim_currency_shadow_enabled: bool = False`. The November text chose on, by analogy with AD-1346's shadow. What changed: every observing slice merged since is off by default and is a classified `research-treatment` whose start the Captain decides (`cognitive_journal.crew_attention_shadow`, `group_chat.deliberation_metrics_enabled`, `belief_revision.enabled`: `docs/development/config-profiles.yaml:758-812`), and this one adds unmeasured file reads on the event loop at every tool call. The profile check refuses a new default-False boolean that is neither classified nor frozen (`scripts/check_config_profiles.py:718-725`), so Q-28 adds the row, kind `research-treatment`, no profile. No profile can arm it into `supported`.
- **D10a (off does nothing).** Off, the runtime builds no monitor, `claim_ledger_scope` holds no ledger, and the retrieval, the renderers and the gateway each stop at one ContextVar read. The earlier contract still recorded in memory while off; with off as the default that would be work nobody reads.
- **D11 (memory).** S1 has no write path to episodic memory, notebooks or Records. The agent's memory of having read revision N is never rewritten. T13 checks it by source scan.
- **D12 (Captain).** No Captain decision is needed to build it: it weakens no control, changes no authority or approval rule, and is off. The Captain chose the slice on 2026-11-02 (#1355). **Turning it on for the live ship is the Captain's**, as for the other shadow measurements.
- **D13 (`read_record`, P14).** Not enrolled in S1; declared unknown. The tool's own description sends an agent to it from an `oracle_query` entry, which S1 holds at the same identity, so what is missed is a path that came from somewhere else (a message, a notebook list) or a revision that moved between the two calls. Enrolling it needs a third product seam in another file. It is the first follow-up (section 11).
- **D14 (OS calls and POSIX).** `current_revision` makes three: `Path.resolve`, `Path.is_file` and `Path.open` with a bounded read. What differs by platform:

| Call | Raised on POSIX only | Basis | Covered by |
|---|---|---|---|
| `is_file` | `OSError(ENAMETOOLONG)` for a name past 255 bytes; Windows may answer absent | BF-1015 S1's Linux CI repair (`read_record_tool.py:26-28`, `e2be2b690`) | T4 stand-in; T15 real |
| `resolve` | `RuntimeError` for a link loop on the Python versions that raise it: neither `OSError` nor `ValueError` | pathlib's documented non-strict behaviour, which changed between versions | T4 stand-in; T15 real |
| `open`, `read` | nothing by class: `PermissionError` and `UnicodeDecodeError` exist on both | Python's exception classes, by reading | T4, T20 (stand-ins; real bytes) |

  `except Exception` covers all of them, and CC-15 proves a narrower clause is caught. A fourth case is not an OS call: a file name that is not UTF-8 reaches Python as a lone surrogate, which `str.encode("utf-8")` refuses on every platform, so the digest encodes with `backslashreplace` (T10).

Heavier designs rejected, one line each:
- **A per-call classification of consequential tools:** the sink cannot tell them apart today (P10); it is the enforcement slice's work.
- **A masker injected into the monitor:** a second path to AD-1337's masker for one log line that needs no free text.
- **A stored ledger or table:** a count and a log line answer S1's question.
- **A `runtime` try/except around the monitor's constructor:** the constructor stores two references and cannot raise.

## 4. Captain boundary, licence posture, consumers

- **Captain boundary.** Inside the Delegated AD Execution envelope (D12). Shadow only; off by default. A later switch from observing to telling the agent, and then to refusing, is not in this slice.
- **Licence posture.** No new dependency; no change to `pyproject.toml` or `uv.lock`. Nothing crosses the OSS/commercial boundary.

| # | Changed | Consumer | Accepts because |
|---|---|---|---|
| 1 | `handle_intent` try body | I10 (`test_ad1346_admission_ticket_issue.py:551-578`); I8, which patches `_handle_admitted_intent` (`:480-522`); AD-1343's order test (`test_ad1343_stop_seam_inventory.py:110-118`) | the `with` sits inside `body`; the hold is read once; the last statement is the same `Try` |
| 2 | `check_and_invoke` gains one statement | AD-1343 `:119-123`; AD-1346's sink census and SK7 (`test_ad1346_admission_ticket_sinks.py`, unchanged since `1d9ba205`) | the callee is `currency_at`, which no census names; it sits after the not-found return, not beside `check_at` |
| 3 | `ToolRegistry` 500 -> 506 lines | `scripts/check_architecture_principles.py --check` (gate preflight, `scripts/run_test_gate.py:1347`) | Q-17 adds the `lines` trigger to its reviewed row. Any added line crosses the limit (P15) |
| 4 | `RecordsConfig` gains a field | `EXPECTED_DUMPS` (Q-24); `field_definitions` (Q-25); the default-config golden's `pop` rule (Q-26); the facade baseline and the config reference (regenerated); the profile manifest (Q-27, Q-28) | each changes by exactly the entry named. `EXPECTED_BOUND_COUNTS` does not: a bool has no bound |
| 5 | `query_formatted`, `oracle_query` | every reader of their text; `sources_out` (`tests/test_ad1357_context_manifest.py`) | no byte changes (T6, T7); the `sources_out` lines are untouched |
| 6 | Oracle test doubles | about 30 test files that build `OracleQueryTool` | the Oracle gets no new method and no new argument; a result without `records_reader` gives None and is not offered |
| 7 | new imports of `probos.knowledge` | `tests/test_layer_boundaries.py:45-57` | `cognitive` may import `knowledge` (the model gateway's module now does too); `tools` is not a mapped layer and already imports it (`oracle_query_tool.py:48`) |
| 8 | import order | `probos.tools.registry` now imports `probos.knowledge` at module level | no module in that chain imports `tools.registry` at module level (AV9) |
| 9 | `OracleResult`, `ProvenanceEnvelope` gain a last field with a default | their constructors (keyword or shorter positional calls); equality, `repr` | the field is last, defaults to None, and is outside both; no code calls `fields` or `asdict` on either (AV10) |
| 10 | `_call_openai`, `_call_ollama_native` gain one statement | SK7 and SK8; the wire-shape tests of F1 | no request, response or call site changes; the statement returns None and lets no `Exception` out |

## 5. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions, except this contract in C0. If `config/system.yaml` carries local edits, do not stage it and do not add the field to it. Subjects carry no `AD-` or `BF-` token. Every pytest run from the build worktree root first sets `$env:PYTHONPATH = (Resolve-Path .\src).Path` and uses `d:/ProbOS/.venv/Scripts/python.exe` (`PY` below).

0. **C0, the contract.** Subject: `Build prompt for the currency of borrowed Records claims, re-anchored (#1355)`. Path: this file. Its rewrite deletes more than 200 lines; that is expected.
1. **C1, the change.** Apply Q-1 to Q-39. The config field, the architecture row, the reference row, the profile census and the facade counts change exactly as in the first candidate. Then the two generated files, which cannot be SEARCH/REPLACE blocks because they hold computed hashes; no Builder is needed:
   - `PY scripts/check_config_facade.py --update-baseline`. The diff of `docs/development/config-facade-baseline.yaml` must be exactly: one field line `- {default: 'False', name: claim_currency_shadow_enabled}` after `semantic_index_enabled` (`:3124`); `canonical_dump_leaves` 1923 -> 1924; `field_definitions` 1925 -> 1926; `canonical_dump_sha256`; the `schema_sha256` of `RecordsConfig` and of `SystemConfig` (the shape of `f5abd907c`).
   - `PY scripts/gen_config_reference.py`. The diff of `docs/development/config-reference.md` must be one added table row after `semantic_index_enabled` (`:678`).
   Run F1 and F2 and the measurement (section 7). Subject: `Count, in shadow and off by default, the Records claims an agent holds that have since changed (#1355)`. Paths (18): `src/probos/config_models/knowledge.py`, `src/probos/knowledge/records_store.py`, `src/probos/knowledge/claim_currency.py`, `src/probos/cognitive/oracle_service.py`, `src/probos/cognitive/provenance.py`, `src/probos/cognitive/llm_client.py`, `src/probos/cognitive/cognitive_agent.py`, `src/probos/tools/oracle_query_tool.py`, `src/probos/tools/registry.py`, `src/probos/runtime.py`, `docs/development/architecture-baseline.yaml`, `docs/development/config-profiles.yaml`, `docs/development/config-facade-baseline.yaml`, `docs/development/config-reference.md`, `tests/test_ad1270e2f_knowledge_models.py`, `tests/test_ad1270e1_config_facade.py`, `tests/test_ad1152_agentic_correlation.py`, `tests/test_ad1302_s1_claim_currency.py`; no other file.
2. **Mutants (section 6)** in a detached scratch worktree of C1 at `G:\probos-scratch\ad1302s1\mut`, removed afterwards.
3. **C2, the trackers.** Apply Q-K1 to Q-K3 (replace `YYYY-MM-DD` with the commit date); `PY scripts/gen_ad_ledger.py`, then `--check`; run F3. Subject: `Trackers: the currency of borrowed Records claims, slice 1 (#1355)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/roadmap.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
4. Diff Reviewer (section 8), the gate (section 7), the PR (section 10).

**May not:** refuse, delay or reorder a tool call; change a byte any agent reads; emit an event; write an episode, a notebook or a record; put a path or an exception's text in a log line of this slice; run `check_architecture_principles.py --update-baseline`; edit `tests/fixtures/ad1152_agentic_off_golden.json` or `config/system.yaml`; add a dependency.

**Hard stops (to the Architect):**
- A SEARCH does not match exactly once. (Exception: if another field merged first, Q-25's and Q-27's counts take the current value plus one; report it.)
- Either generated diff holds anything else.
- `check_architecture_principles.py --check` fails after Q-17.
- An import cycle at collection. The change to propose then: import `RecordsStore` in `claim_currency.py` under `TYPE_CHECKING`.
- A mutant cell differs from section 6, a focused test is red, or a limit of the measurement is passed.
- "Access is denied (os error 5)" before a command starts (standing rule 2).

## 6. Tests and mutation table

### 6.1 Tests (`tests/test_ad1302_s1_claim_currency.py`, Q-29)

A real `RecordsStore` on `tmp_path`, a real `OracleService` on its keyword path, the real model gateway over an in-process HTTP transport, and for T11 and T12 a booted runtime. No double stands in for the store, the Oracle, the gateway or the registry in a crossing.

| Id | Node | Claim |
|---|---|---|
| T1 | `test_a_scope_holds_a_fresh_ledger_and_puts_the_outer_one_back` | nested, raising and monitor-less scopes; nothing is held outside one |
| T2 | `test_a_child_task_shares_the_ledger_and_a_late_one_adds_nothing` | the context copy shares the object; a task that outlives the scope adds nothing, and an offer made in time is not held after it |
| T3 | `test_what_is_held_and_with_which_revision` | D5; the tier and reader filters; one claim per path, revision and reader; both caps of 64; the last offer of one text stands |
| T4 | `test_current_revision_reads_the_disk_for_one_reader_and_never_raises` | D6, D14's stand-ins |
| T5 | `test_each_disposition` | D7, a real `publish`, D5a |
| T6 | `test_query_formatted_offers_what_it_rendered_and_changes_no_byte` | D4; agrees with `sources_out`; a failing offer or mark changes nothing and logs no text |
| T7 | `test_oracle_query_offers_what_it_rendered_and_changes_no_byte` | the entries the tool rendered are offered, no other, and held once shown |
| T8 | `test_the_monitor_counts_no_ledger_an_empty_one_and_its_cap` | no file read without a claim; 16 of 20 checked |
| T9 | `test_no_exception_and_no_text_of_one_leaves_the_check` | D8, D9 |
| T10 | `test_one_finding_is_counted_each_time_and_logged_once_without_its_path` | D9; a surrogate path |
| T11 | `test_a_correction_after_the_read_is_counted_at_the_tool_sink` | **the crossing:** intent entry -> real Oracle render -> real gateway request -> real correction -> real sink; control, stale and withheld runs; the tool answers the same |
| T12 | `test_off_by_default_builds_nothing_and_the_tool_answers_the_same` | D10, D10a |
| T13 | `test_the_statements_sit_where_the_contract_puts_them` | D3, D8, D11, by AST |
| T14 | `test_the_oracle_consumers_are_the_declared_ones` | the 13-hit census of section 11 |
| T15 | `test_a_name_posix_refuses_and_a_link_loop_are_answers` | D14's real cases; POSIX only |
| T16 | `test_a_failing_end_replaces_no_outcome_and_the_outer_ledger_comes_back` | D3a (R4) |
| T17 | `test_a_claim_keeps_the_reader_it_was_retrieved_for` | D4a (R3), through both renderers; the identity is asked once |
| T18 | `test_only_an_entry_a_model_request_carried_whole_is_held` | D4b (R2): the real assembler drops the section, then keeps it; the loop's bound; both transports; a refused request |
| T19 | `test_the_work_of_one_check_is_bounded_for_any_frontmatter` | D6a (R1): each of the three figures, a merge key, a broken block, and one sink check over the reviewer's records |
| T20 | `test_a_failed_read_spends_the_budget_and_a_refused_open_does_not` | D6a (round 2, F1): a read, a close and a decoding that fail, each followed by one more claim; a refused open |

### 6.2 Mutants (scratch worktree of C1; each alone, then reverted)

Each is a literal replacement that must match exactly once in its file (the script asserts the count before writing). Command: `PY -m pytest tests/test_ad1302_s1_claim_currency.py -q -n 0`, with the scratch tree's own `PYTHONPATH`. Red counts are for Windows, where T15 is skipped.

| Mutant | File (`src/probos/`) | Old | New | Expected red |
|---|---|---|---|---|
| CC-1 | `knowledge/claim_currency.py` | `if current.revision > ref.revision:` | `if current.revision >= ref.revision:` | T5, T8, T11, T17, T19, T20: 6 |
| CC-2 | same | `if ref.revision is None:` | `if False:` | T5: 1 |
| CC-3 | `knowledge/records_store.py` | `if not may_read:` | `if False:` | T4, T11: 2 |
| CC-4 | `knowledge/claim_currency.py` | `if tier != "records" or type(metadata) is not dict:` | `if type(metadata) is not dict:` | T3: 1 |
| CC-7 | `knowledge/claim_currency.py` | `CURRENT_CLAIM_LEDGER.reset(token)` | `pass` | T1, T9, T11, T16: 4 |
| CC-8 | `cognitive/cognitive_agent.py` | `with claim_ledger_scope(getattr(getattr(self, "_runtime", None), "claim_currency", None)):` | `with claim_ledger_scope(None):` | T11: 1 |
| CC-9 | `tools/registry.py` | `currency_at(self._claim_currency, effect=SEAM_TOOL` | `currency_at(None, effect=SEAM_TOOL` | T11: 1 |
| CC-10 | `knowledge/claim_currency.py` | `if type(monitor) is ClaimCurrencyMonitor:` | `if monitor is not None:` | T9: 1 |
| CC-11 | same | `except Exception as exc:  # the tool call goes on` | `except KeyError as exc:` | T9: 1 |
| CC-12 | same | `if len(self._refs) >= MAX_LEDGER_REFS:` | `if False:` | T3: 1 |
| CC-13 | same | `if key in self._reported:` | `if False:` | T10: 1 |
| CC-14 | `runtime.py` | `if self.config.records.claim_currency_shadow_enabled is True and` | `if True and` | T12: 1 |
| CC-15 | `knowledge/records_store.py` | `except Exception:  # AD-1302 S1: an answer, never raised to the sink` | `except (ValueError, OSError):` | T4: 1 |
| CC-16 | `runtime.py` | `self.tool_registry.set_claim_currency(self.claim_currency)` | `self.tool_registry.set_claim_currency(None)` | T11: 1 |
| CC-17 | `knowledge/records_store.py` | `return str(value)  # as the index sidecar writes it` | `return value.isoformat()` | T5: 1 |
| CC-18 | `knowledge/claim_currency.py` | `_record_label(ref.path)` | `ref.path` | T10: 1 |
| CC-19 | same | `return type(exc).__name__` | `return str(exc)` | T6, T9, T16: 3 |
| CC-20 | `config_models/knowledge.py` | `claim_currency_shadow_enabled: bool = Field(default=False,` | `claim_currency_shadow_enabled: bool = Field(default=True,` | T12: 1 |
| CC-21 | `knowledge/claim_currency.py` | `refs[:MAX_CHECKS_PER_SINK]` | `refs` | T8: 1 |
| CC-22 | same | `if self._ended or key in self._refs:` | `if key in self._refs:` | T2: 1 |
| CC-23 | same | `found = [text for text in self._offered if any(text in sent for sent in texts)]` | `found = list(self._offered)` | T18: 1 |
| CC-24 | `cognitive/llm_client.py` | `mark_shown(messages)  # AD-1302 S1: the history this endpoint took` | `pass` | T11, T18: 2 |
| CC-25 | same | `mark_shown(messages)  # AD-1302 S1: the history Ollama took` | `pass` | T18: 1 |
| CC-26 | `knowledge/claim_currency.py` | `if text not in self._offered and len(self._offered) >= MAX_LEDGER_REFS:` | `if False:` | T3: 1 |
| CC-27 | `cognitive/oracle_service.py` | `replace(r, records_reader=(reader_id, reader_department))` | `replace(r, records_reader=(reader_id, ""))` | T17: 1 |
| CC-28 | `cognitive/provenance.py` | `records_reader=getattr(result, "records_reader", None),` | `records_reader=None,` | T7, T17, T18: 3 |
| CC-29 | `knowledge/claim_currency.py` | `except Exception as exc:  # the unit's own outcome stands` | `except KeyError as exc:` | T16: 1 |
| CC-30 | `knowledge/records_store.py` | `self.events -= 1` | `pass` | T19: 1 |
| CC-31 | same | `self.block_chars -= len(block or "")` | `pass` | T19: 1 |
| CC-32 | same | `self.file_chars -= len(raw)` | `pass` | T19: 1 |
| CC-33 | `knowledge/claim_currency.py` | `budget=budget,` | `budget=None,` | T19, T20: 2 |
| CC-34 | `knowledge/records_store.py` | `if self.events < 0 or getattr(event, "value", None) == "<<":` | `if self.events < 0:` | T19: 1 |
| CC-35 | `knowledge/claim_currency.py` | `self._offered[text] = ref` | `self._offered.setdefault(text, ref)` | T3: 1 |
| CC-36 | same | `if waiting:` | `if False:` | T18: 1 |
| CC-37 | same | `self._offered.clear()` | `pass` | T2: 1 |
| CC-38 | `knowledge/records_store.py` | `allowed, budget.file_chars = budget.file_chars, 0` | `allowed = budget.file_chars` | T20: 1 |
| CC-39 | same | `raw = handle.read(allowed + 1)` | `raw = handle.read(allowed + 1); budget.file_chars = allowed` | T20: 1 |

All other cells green. 37 rows: 20 of the first candidate's 22 stay (CC-1, CC-7, CC-11 and CC-19 with a new count or a new literal), CC-23 to CC-39 are new. CC-38 is the candidate round 2 reviewed; CC-39 gives the text back before the file is closed. CC-5 and CC-6 are retired: each entry is now paired with its own text, so offering a result that was not rendered has no text to offer. T13 and T14 pin source text and have no mutant; T15 runs on POSIX only, where CC-15 may turn it red too.

**Campaign of record:** record the C1 tree id, the sha256 of the ten product files and of the new test file, and this table's results. A Builder whose files match does not repeat it; otherwise rerun only the mutants of the file that differs, and all of them if `claim_currency.py` or the test file differs.

## 7. Focused commands, measurement, gate

One process at a time on a quiet host. No duration was measured; if one command passes 10 minutes, split it by file.

- **F1 (C1):** `PY -m pytest tests/test_ad1302_s1_claim_currency.py tests/test_ad1346_admission_ticket_issue.py tests/test_ad1346_admission_ticket_sinks.py tests/test_ad1346_admission_shadow_seams.py tests/test_ad1346_admission_service.py tests/test_ad1343_stop_seam_inventory.py tests/test_ad1139_oracle_query_tool.py tests/test_bf1015_s1_read_record.py tests/test_bf1015_s2_cut_notices.py tests/test_bf679_oracle_records_reader_identity.py tests/test_bf950_oracle_result_age.py tests/test_ad1294_read_provenance_rendering.py tests/test_ad696_agentic_oracle_retrieval.py tests/test_ad1341_s2_inherited_label.py tests/test_ad1357_context_manifest.py tests/test_records_store.py tests/test_layer_boundaries.py tests/test_ad677_context_provenance.py tests/test_llm_client.py tests/test_per_tier_llm.py tests/test_ad1146_multiturn_messages.py tests/test_ad731_attachment_ref_wire_format.py tests/test_ad734_wire_shape_contract.py tests/test_ad835_tier_adaptation.py tests/test_bf901_s1_token_accounting.py tests/test_ad1346_admission_file_write_census.py -q -n 0`. The new file on Windows: 19 passed, 1 skipped.
- **F2 (C1):** `PY -m pytest tests/test_ad1270e2f_knowledge_models.py tests/test_ad1270e1_config_facade.py tests/test_config_reference_current.py tests/test_ad1185_config_profiles.py tests/test_ad1152_agentic_correlation.py tests/test_ad1270b_architecture_fitness.py -q -n 0`, then `PY scripts/check_config_profiles.py --check` (its line should read `default-OFF flags=240`; another number is reported, not a stop, because the manifest's census is not read by any check) and `PY scripts/check_architecture_principles.py --check`.
- **F3 (C2):** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.
- `git diff --check` before each commit.

**Measurement (C1, once).** Save as `G:\probos-scratch\ad1302s1\bench.py`, run `PY G:\probos-scratch\ad1302s1\bench.py` from the build worktree root, and put its output in the PR.

```python
import asyncio
import statistics
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from probos.config import RecordsConfig
from probos.knowledge.claim_currency import (
    ClaimCurrencyMonitor,
    claim_ledger_scope,
    currency_at,
    mark_shown,
    offer_claims,
)
from probos.knowledge.records_store import RecordsStore


def measure(label: str, call: Callable[[], None], rounds: int) -> None:
    samples = []
    for _ in range(rounds):
        started = time.perf_counter_ns()
        call()
        samples.append(time.perf_counter_ns() - started)
    samples.sort()
    print(f"{label}: median {statistics.median(samples) / 1000:.2f} us, p99 {samples[int(rounds * 0.99)] / 1000:.2f} us")


def check(monitor: object) -> Callable[[], None]:
    return lambda: currency_at(monitor, effect="tool", tool_id="bench", agent_id="bench")


async def main() -> None:
    with tempfile.TemporaryDirectory() as root:
        store = RecordsStore(RecordsConfig(repo_path=root, auto_commit=False))
        await store.initialize()

        async def items(name: str, extra: dict | None) -> list:
            made = []
            for n in range(16):
                path = await store.write_entry(
                    "bench", f"reports/{name}-{n}.md", "word " * 400, "bench", extra_frontmatter=extra,
                )
                entry = await store.read_entry(path, "captain")
                metadata = {"path": path, "frontmatter": entry["frontmatter"]}
                made.append(("records", metadata, ("bench", ""), f"entry {path} end"))
            return made

        def by_hand(name: str, block: str, body: str) -> tuple:
            path = f"reports/{name}.md"
            text = f"---\nauthor: bench\nupdated: u\n{block}\n---\n\n{body}\n"
            (Path(root) / path).write_text(text, encoding="utf-8")
            return "records", {"path": path, "frontmatter": {"updated": "u"}}, ("bench", ""), f"entry {path} end"

        plain = await items("plain", None)
        many = await items("many", {"observations": [f"entry-{i:03d}" for i in range(300)]})
        short = ", ".join("a" * 500)
        near = by_hand("near", f'list: [{short}]\nnote: "{"a b " * 3000}"', "word " * 20_000)
        deep = by_hand("deep", f"list: [{short}, {short}, {short}]", "word")
        monitor = ClaimCurrencyMonitor(store)
        history = [{"role": "user", "content": "[ship's records] entry of the ship " * 12_000}]
        measure("switch off", check(None), 20_000)
        measure("on, no ledger", check(monitor), 20_000)
        measure("gateway, no ledger", lambda: mark_shown(history), 20_000)
        for label, claims in (
            ("8 plain claims", plain[:8]), ("16 plain claims", plain), ("16 claims with a 300-item list", many),
            ("a record near the whole budget, then 15 plain", [near, *plain[:15]]),
            ("a record past the budget, then 15 plain", [deep, *plain[:15]]),
        ):
            with claim_ledger_scope(monitor) as ledger:
                offer_claims(claims, via="bench")
                mark_shown([{"role": "user", "content": "\n".join(claim[3] for claim in claims)}])
                assert len(ledger.entries()) == len(claims)
                measure(f"on, {label}", check(monitor), 300)
        with claim_ledger_scope(monitor) as ledger:
            offer_claims(
                [
                    ("records", {"path": f"reports/{n}.md"}, ("bench", ""), f"[ship's records] entry {n} " + "x" * 1000)
                    for n in range(64)
                ],
                via="bench",
            )
            measure("gateway, 64 waiting entries, a 420,000-character request", lambda: mark_shown(history), 300)
            assert ledger.waiting == 64
        print("tally", monitor.tally())


asyncio.run(main())
```

**Limits.** A `switch off` or `no ledger` median above 5 us, or any other line's p99 above 100 ms: stop and bring the figures to the Architect. Neither limit rests on a measured need. The first is a design choice for what every tool call and every model call pays. The second is a design choice too: a tenth of `system.loop_stall_warn_seconds` (1.0 s), which is itself a diagnostic threshold and not a responsiveness budget. The `near` record is built to cost close to the most one check can: it holds most of the events and most of the frontmatter characters, and its load runs. If only that line passes 100 ms, the change to propose is a smaller budget, not a higher limit.

**Gate (main session):** one full canonical broad gate, `PY scripts/run_test_gate.py --label ad1302-s1 --receipt logs/gates/ad1302-s1.receipt.json`, at the count **Gate workers** sets, after `--preflight-only` against the committed candidate. **Selected gate status** reads "not in effect" (`.github/agents/orchestrator.agent.md:181`); **Broad-gate currency** applies (`:176`).

## 8. Review brief (GPT Diff Reviewer, round 3: the delta)

The delta, against the tree round 2 reviewed (`fd0a4cc641449d90ad7866dba0a79fd8d911d99c`): it changes no public signature, return shape, schema, config field or event, no test another component relies on, and adds only what F1 asked for.

"Item #1355, slice 1 of AD-1302, round 3, the delta. Round 2 found F1: a read that raised was not charged, so each later claim of the same check had the whole file allowance again. Now `RecordsStore.current_revision` takes the file allowance to zero before it reads and gives it back once the file is read and closed; `admits` then charges the text as before. Verify: (1) no exit of `current_revision` after the file is open leaves its read uncharged: a decoding error, an I/O error, an error at close, a parse or load that raises after an admitted read; (2) a refused `open` spends nothing and stays bounded by the claim cap; (3) a read that succeeds is charged exactly as before, and a call without a budget answers as before; (4) the failing claim is `unknown`, the later ones are `unchecked`, and nothing is raised to the sink. Trace it through its consumers: `ClaimCurrencyMonitor.check`, `classify` and the tally, `currency_at` in `check_and_invoke`, and T4, T19 and T20, which pin the budget. The item's properties, out-of-scope list and standing rules are those of the round 2 brief below."

The round 2 brief (the whole candidate), kept for its properties:

"Item #1355, slice 1 of AD-1302, off by default, round 2 over the whole candidate. Round 1 found R1 (the sink's synchronous work had no bound), R2 (entries dropped before the model were counted), R3 (the reader was looked up a second time) and R4 (a failing cleanup replaced the intent's result). While records.claim_currency_shadow_enabled is on, handle_intent holds a per-intent ledger; the two Oracle renderers offer it each Ship's Records entry they rendered, with the reader of its retrieval; the model gateway's two transports turn an offer into a held claim when the whole entry stands in the messages an endpoint accepted; and check_and_invoke counts how many held claims have since changed on disk, within one budget. Verify these properties. (a) Every agent-visible output (query_formatted, the oracle_query result, any tool result) and every request posted to a model is byte-identical with the monitor on, off and absent, and sources_out is unchanged. (b) No Exception from the ledger, the monitor or the store reaches check_and_invoke, query_formatted, the tool, the gateway or handle_intent; nothing is refused, delayed by an await, emitted or stored. (c) A claim is held only for a Records entry whose whole rendered text was in a request an endpoint accepted during that intent, and only for the reader its retrieval used; no renderer looks the reader up; `withheld` carries no revision. An entry cut in part, masked or summarised is `not_shown`: a declared undercount. (d) The ledger is put back on the return, raise and cancel paths of handle_intent and when its own cleanup raises, so no intent's claims are visible to the next on the same task. (e) With the switch off no monitor is built, no ledger is held, and nothing is offered or searched for. (f) No log line or counter of this slice carries a record's path, its content or an exception's text. (g) I10 of AD-1346 and the stop-first order of AD-1343 hold at both statements, and SK7 and SK8 hold at the gateway. (h) current_revision answers for every path, on Windows and on POSIX: a name past 255 bytes, a link loop, a name that is not UTF-8, unreadable bytes. (i) The frozen files change by exactly the entries the contract names. (j) For any frontmatter the store's reader accepts, one sink check reads and parses no more than its budget allows, a broken or refused block is charged for what it used, a read that fails once the file is open spends the file text that was left, and what is left out is `unchecked`. Consumers: every caller of check_and_invoke, of handle_intent and of the gateway; every constructor and reader of OracleResult and ProvenanceEnvelope; the Oracle's test doubles; the five config censuses; the architecture baseline. Out of scope: the population section 11 declares unknown (read_record among it), corrections at a new path, any notice to the agent, any refusal. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

## 9. Implementation

### Q-1: `src/probos/config_models/knowledge.py` (base `:355-357`, `RecordsConfig`)

SEARCH:
```python
    # Tier 2 from it. Default-OFF — when False, Tier 2 uses the keyword path.
    semantic_index_enabled: bool = False
```
REPLACE:
```python
    # Tier 2 from it. Default-OFF — when False, Tier 2 uses the keyword path.
    semantic_index_enabled: bool = False
    claim_currency_shadow_enabled: bool = Field(default=False, description=(
        "AD-1302 S1: at each tool call, compare the revisions of the Ship's Records entries the Oracle showed the "
        "agent during its current intent with the store's current ones, and count and log the ones that have changed. "
        "Nothing is refused and no agent sees it. Off (the default) builds nothing and records nothing."
    ))
```

### Q-2: `src/probos/knowledge/records_store.py` (base `:13-14`, imports)

SEARCH:
```python
from datetime import datetime, timezone
from pathlib import Path
```
REPLACE:
```python
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
```

### Q-3: `src/probos/knowledge/records_store.py` (base `:225-228`, after `record_is_readable`)

SEARCH:
```python
def _jaccard_similarity(text_a: str, text_b: str) -> float:
    """Word-level Jaccard similarity between two texts."""
```
REPLACE:
```python
#: AD-1302 S1: the states of ``RecordsStore.current_revision``.
REVISION_PRESENT = "present"
REVISION_MISSING = "missing"
REVISION_WITHHELD = "withheld"
REVISION_UNREADABLE = "unreadable"
REVISION_OVER_BUDGET = "over_budget"
_MAX_RECORD_REVISION = 2**31 - 1  # the bound probos.knowledge.provo applies


@dataclass(frozen=True, slots=True)
class RecordRevision:
    """AD-1302 S1: a record's current revision for one reader. Only ``present`` carries a revision and a time."""

    state: str
    revision: int | None = None
    updated: str = ""


@dataclass(slots=True)
class RevisionBudget:
    """AD-1302 S1: what a run of ``current_revision`` calls may still read and parse on its caller's thread.

    ``file_chars`` bounds the text read, ``block_chars`` the frontmatter, and ``events`` its YAML events, which the time of
    a parse follows. What was spent stays spent, so the whole run is bounded and not only each record.
    """

    file_chars: int = 250_000
    block_chars: int = 16_000
    events: int = 600

    @property
    def spent(self) -> bool:
        """Whether nothing more may be read."""
        return min(self.file_chars, self.block_chars, self.events) <= 0

    def admits(self, raw: str) -> bool:
        """Charge ``raw`` and say whether its frontmatter may be loaded.

        The event stream is read lazily and stops at the budget. A merge key (``<<``) is refused: what it expands to is
        not bounded by its events.
        """
        block, _ = split_frontmatter(raw)
        self.file_chars -= len(raw)
        self.block_chars -= len(block or "")
        if min(self.file_chars, self.block_chars) < 0:
            return False
        try:
            for event in yaml.parse(block or "", Loader=yaml.SafeLoader):
                self.events -= 1
                if self.events < 0 or getattr(event, "value", None) == "<<":
                    return False
        except yaml.YAMLError:
            return True  # the load meets the same refusal and reads it as such
        return True


def parse_record_revision(frontmatter: dict[str, Any]) -> int | None:
    """AD-1302 S1: the store's revision rule: absent means 1; a bool, a non-int or an out-of-range value is unknown."""
    value = frontmatter.get("revision", 1)
    if type(value) is not int or not 1 <= value <= _MAX_RECORD_REVISION:
        return None
    return value


def record_updated_text(value: Any) -> str:
    """AD-1302 S1: ``updated`` as text. A timestamp YAML loaded gives what the semantic index's sidecar holds for it
    (``json.dumps(..., default=str)``), so the two readings of one record compare equal. "" for anything else."""
    if type(value) is str:
        return value
    if isinstance(value, date):
        return str(value)  # as the index sidecar writes it
    return ""


def _jaccard_similarity(text_a: str, text_b: str) -> float:
    """Word-level Jaccard similarity between two texts."""
```

### Q-4: `src/probos/knowledge/records_store.py` (base `:1586-1588`, after `entry_fingerprint`)

SEARCH:
```python
        return hashlib.sha256(file_path.read_bytes()).hexdigest()

    async def list_entries(
```
REPLACE:
```python
        return hashlib.sha256(file_path.read_bytes()).hexdigest()

    def current_revision(
        self, path: str, *, reader_id: str, reader_department: str = "", scope: str = "ship",
        budget: RevisionBudget | None = None,
    ) -> RecordRevision:
        """AD-1302 S1: the revision on disk of the record at ``path``, for this reader.

        Synchronous: it does only the local file read ``read_entry`` does, so the tool sink awaits nothing. It reads the
        file, never the semantic index, whose sidecar can lag. It applies :func:`record_is_readable`, so a record
        reclassified past this reader is ``withheld`` with no revision. It never raises: a path outside the store, a
        file that cannot be read and a frontmatter that does not load are ``unreadable``. ``budget`` is shared by the
        calls of one check (None: one record's own); a record it does not admit is ``over_budget``. A read that fails
        once the file is open spends all the file text the budget had left.
        """
        if type(path) is not str or not path:
            return RecordRevision(REVISION_UNREADABLE)
        if path.startswith("_archived/"):
            return RecordRevision(REVISION_MISSING)
        budget = RevisionBudget() if budget is None else budget
        if budget.spent:
            return RecordRevision(REVISION_OVER_BUDGET)
        try:
            file_path = self._safe_path(path)
            if not file_path.is_file():
                return RecordRevision(REVISION_MISSING)
            with file_path.open(encoding="utf-8") as handle:
                allowed, budget.file_chars = budget.file_chars, 0  # a read that fails does not say how much it read
                raw = handle.read(allowed + 1)
            budget.file_chars = allowed
            if not budget.admits(raw):
                return RecordRevision(REVISION_OVER_BUDGET)
            frontmatter, _ = self._parse_document(raw)
        except Exception:  # AD-1302 S1: an answer, never raised to the sink
            return RecordRevision(REVISION_UNREADABLE)
        if type(frontmatter) is not dict or not frontmatter:
            return RecordRevision(REVISION_UNREADABLE)
        may_read = record_is_readable(
            frontmatter, scope=scope, reader_id=reader_id, reader_department=reader_department,
        )
        if not may_read:
            return RecordRevision(REVISION_WITHHELD)
        return RecordRevision(
            REVISION_PRESENT, parse_record_revision(frontmatter), record_updated_text(frontmatter.get("updated")),
        )

    async def list_entries(
```

### Q-5: `src/probos/knowledge/claim_currency.py` (new file)

```python
"""AD-1302 S1 (#1355): the currency of borrowed Ship's Records claims in an agent's working context, in shadow.

The Oracle's renderers offer the ledger each Ship's Records entry they turn into text: the text itself, the record's
stable identity (its path and the store revision, ``record:{path}@{revision}``, as ``probos.knowledge.provo`` names it)
and the reader it was retrieved for. An offer becomes a held claim when a model endpoint accepts a request whose messages
carry that whole text; an entry dropped or cut on the way stays an offer. At the tool sink the monitor compares each held
revision with the store's current one on disk for that reader. It counts and logs, and changes nothing: no call is
refused, no text changes, no event goes out and no memory is touched. The agent's memory of having read a revision is
never rewritten.

``records.claim_currency_shadow_enabled`` decides it. Off (the default), the runtime builds no monitor, so no ledger is
held and nothing is offered, held or counted.

The ledger is a mutable object in ``CURRENT_CLAIM_LEDGER``. Tasks created inside ``claim_ledger_scope`` copy the context
and so share the object: a claim held in a child task is seen at the parent's sink.

A path holds words its author chose, and an exception's text can hold a record's content, so no log line carries either:
a record is named by a digest of its path, an exception by its type.
"""

from __future__ import annotations

import hashlib
import logging
import threading
from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any, Final

from probos.knowledge.records_store import (
    REVISION_MISSING,
    REVISION_OVER_BUDGET,
    REVISION_PRESENT,
    REVISION_UNREADABLE,
    REVISION_WITHHELD,
    RecordRevision,
    RecordsStore,
    RevisionBudget,
    parse_record_revision,
    record_updated_text,
)

logger = logging.getLogger(__name__)

MAX_LEDGER_REFS: Final = 64
MAX_CHECKS_PER_SINK: Final = 16

VIA_QUERY_FORMATTED: Final = "oracle.query_formatted"
VIA_ORACLE_QUERY_TOOL: Final = "oracle_query_tool"

FRESH: Final = "fresh"
STALE: Final = "stale"
REGRESSED: Final = "regressed"
CHANGED_SAME_REVISION: Final = "changed_same_revision"
MISSING: Final = "missing"
WITHHELD: Final = "withheld"
UNKNOWN: Final = "unknown"
UNKNOWN_IDENTITY: Final = "unknown_identity"
NO_LEDGER: Final = "no_ledger"
EMPTY_LEDGER: Final = "empty_ledger"
NOT_SHOWN: Final = "not_shown"
UNCHECKED: Final = "unchecked"

_NOT_READ: Final = RecordRevision(REVISION_UNREADABLE)


@dataclass(frozen=True, slots=True)
class ClaimRef:
    """One Records claim as it was shown: its identity (path, revision), its time, the reader, and the renderer."""

    path: str
    revision: int | None
    updated: str
    reader_id: str
    reader_department: str
    via: str


def _claim_key(ref: ClaimRef) -> tuple[str, int | None, str, str]:
    return ref.path, ref.revision, ref.reader_id, ref.reader_department


class ContextClaimLedger:
    """The claims one intent's context was shown, one for each (path, revision, reader), and the entries rendered for it
    that no model request has carried whole yet. Both are bounded."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._offered: dict[str, ClaimRef] = {}
        self._refs: dict[tuple[str, int | None, str, str], ClaimRef] = {}
        self._reported: set[tuple[str, int | None, str]] = set()
        self._dropped = 0
        self._ended = False

    def offer(self, text: str, ref: ClaimRef) -> bool:
        """Keep ``ref`` until a model request carries ``text``, its whole entry; the last ``ref`` of one text stands.
        False when ended, already held or over the cap (counted in ``dropped``)."""
        key = _claim_key(ref)
        with self._lock:
            if self._ended or key in self._refs:
                return False
            if text not in self._offered and len(self._offered) >= MAX_LEDGER_REFS:
                self._dropped += 1
                return False
            self._offered[text] = ref
            return True

    def show(self, texts: Sequence[str]) -> int:
        """Hold each offered claim whose whole entry stands in one of ``texts``; returns how many were added."""
        added = 0
        with self._lock:
            found = [text for text in self._offered if any(text in sent for sent in texts)]
            for text in found:
                ref = self._offered.pop(text)
                key = _claim_key(ref)
                if key in self._refs:
                    continue
                if len(self._refs) >= MAX_LEDGER_REFS:
                    self._dropped += 1
                    continue
                self._refs[key] = ref
                added += 1
        return added

    def entries(self) -> tuple[ClaimRef, ...]:
        """The claims held, in the order they were shown."""
        with self._lock:
            return tuple(self._refs.values())

    def first_report(self, ref: ClaimRef, disposition: str) -> bool:
        """True the first time this ledger reports ``disposition`` for this claim, so one finding logs once."""
        key = (ref.path, ref.revision, disposition)
        with self._lock:
            if key in self._reported:
                return False
            self._reported.add(key)
            return True

    def end(self) -> None:
        """Hold nothing more: the unit of work is over."""
        with self._lock:
            self._ended = True
            self._offered.clear()

    @property
    def waiting(self) -> int:
        """How many offered entries no model request has carried whole."""
        return len(self._offered)

    @property
    def dropped(self) -> int:
        """How many offers and claims the caps turned away."""
        return self._dropped


#: Created at module level, as the ``contextvars`` documentation asks.
CURRENT_CLAIM_LEDGER: Final[ContextVar[ContextClaimLedger | None]] = ContextVar("probos_claim_ledger", default=None)


def _error_name(exc: Exception) -> str:
    """An exception as a log line names it: by its type, because its text can hold a record's content."""
    return type(exc).__name__


def offer_claims(items: Iterable[tuple[object, object, object, str]], *, via: str) -> int:
    """Offer the current ledger each rendered ``(source_tier, metadata, reader, text)`` of tier ``records``; returns how
    many it took. ``reader`` is the retrieval's ``(reader_id, reader_department)`` and ``text`` the whole entry.

    A revision is known only when the result's frontmatter is a non-empty dict with a usable ``updated``: an empty index
    sidecar would otherwise read as revision 1. A result with no usable path or no reader is not offered. Without a
    ledger ``items`` is not iterated. Never raises: the renderer's text stands.
    """
    ledger = CURRENT_CLAIM_LEDGER.get()
    if ledger is None:
        return 0
    offered = 0
    try:
        for tier, metadata, reader, text in items:
            if tier != "records" or type(metadata) is not dict:
                continue
            path = metadata.get("path")
            if type(path) is not str or not path or type(reader) is not tuple or not text.strip():
                continue
            reader_id, reader_department = reader
            frontmatter = metadata.get("frontmatter")
            updated = record_updated_text(frontmatter.get("updated")) if type(frontmatter) is dict else ""
            offered += ledger.offer(text.strip(), ClaimRef(
                path=path, revision=parse_record_revision(frontmatter) if updated else None, updated=updated,
                reader_id=reader_id, reader_department=reader_department, via=via,
            ))
    except Exception as exc:  # the renderer's text stands
        logger.debug("AD-1302 S1: offering rendered records raised %s; the rest are not counted", _error_name(exc))
    return offered


def _message_texts(messages: Iterable[Mapping[str, Any]]) -> list[str]:
    """The text a model request's messages carry: each string content, and each text block of a list content."""
    texts: list[str] = []
    for message in messages:
        content = message.get("content")
        if type(content) is str:
            texts.append(content)
        elif isinstance(content, list):
            texts.extend(
                block["text"] for block in content if isinstance(block, dict) and type(block.get("text")) is str
            )
    return texts


def mark_shown(messages: Iterable[Mapping[str, Any]]) -> None:
    """Hold the offered claims that ``messages``, the history a model endpoint accepted, carries whole. It searches only
    while an offer waits. Never raises: the model's answer stands."""
    ledger = CURRENT_CLAIM_LEDGER.get()
    if ledger is None or not ledger.waiting:
        return
    try:
        ledger.show(_message_texts(messages))
    except Exception as exc:  # the model's answer stands
        logger.debug("AD-1302 S1: marking shown records raised %s; these are not counted", _error_name(exc))


def classify(ref: ClaimRef, current: RecordRevision) -> str:
    """The disposition of one held claim against the store's current revision for its reader."""
    if ref.revision is None:
        return UNKNOWN_IDENTITY
    if current.state == REVISION_OVER_BUDGET:
        return UNCHECKED
    if current.state == REVISION_MISSING:
        return MISSING
    if current.state == REVISION_WITHHELD:
        return WITHHELD
    if current.state != REVISION_PRESENT or current.revision is None:
        return UNKNOWN
    if current.revision > ref.revision:
        return STALE
    if current.revision < ref.revision:
        return REGRESSED
    return FRESH if current.updated == ref.updated else CHANGED_SAME_REVISION


def _record_label(path: str) -> str:
    """A record's name in a log line. ``backslashreplace``: a POSIX file name that is not UTF-8 holds surrogates."""
    return hashlib.sha256(path.encode("utf-8", "backslashreplace")).hexdigest()[:12]


class ClaimCurrencyMonitor:
    """Ship's Computer observer: at an effect point, the currency of the claims the caller's context holds."""

    def __init__(self, records: RecordsStore) -> None:
        self._records = records
        self._lock = threading.Lock()
        self._tally: dict[tuple[str, str], int] = {}
        self._failures = 0

    def check(self, *, effect: str, tool_id: str, agent_id: str) -> None:
        """Count each held claim's disposition and log the first finding of each that is not fresh; refuse nothing.

        It reads ``CURRENT_CLAIM_LEDGER`` in the caller's context and awaits nothing. One ``RevisionBudget`` bounds what
        the whole check reads and parses; a claim past it, or past ``MAX_CHECKS_PER_SINK``, is ``unchecked``. No
        ``Exception`` leaves it: one is counted in ``failures`` and logged by type, at WARNING the first time and at
        DEBUG after.
        """
        try:
            ledger = CURRENT_CLAIM_LEDGER.get()
            if ledger is None:
                self._count(effect, NO_LEDGER)
                return
            refs, waiting = ledger.entries(), ledger.waiting
            if waiting:
                self._count(effect, NOT_SHOWN, waiting)
            if not refs:
                if not waiting:
                    self._count(effect, EMPTY_LEDGER)
                return
            budget = RevisionBudget()
            for ref in refs[:MAX_CHECKS_PER_SINK]:
                current = _NOT_READ if ref.revision is None else self._records.current_revision(
                    ref.path, reader_id=ref.reader_id, reader_department=ref.reader_department, budget=budget,
                )
                disposition = classify(ref, current)
                self._count(effect, disposition)
                if disposition not in (FRESH, UNCHECKED) and ledger.first_report(ref, disposition):
                    logger.info(
                        "AD-1302 S1 claim currency (shadow; nothing refused): agent=%s tool=%s record=%s "
                        "shown_revision=%s current_revision=%s disposition=%s via=%s",
                        agent_id, tool_id, _record_label(ref.path), ref.revision, current.revision, disposition, ref.via,
                    )
            if len(refs) > MAX_CHECKS_PER_SINK:
                self._count(effect, UNCHECKED, len(refs) - MAX_CHECKS_PER_SINK)
        except Exception as exc:  # the tool call goes on
            with self._lock:
                self._failures += 1
                first = self._failures == 1
            logger.log(
                logging.WARNING if first else logging.DEBUG,
                "AD-1302 S1: a claim currency check raised %s; the tool call goes on and this check is not counted",
                _error_name(exc),
            )

    def _count(self, effect: str, disposition: str, n: int = 1) -> None:
        with self._lock:
            key = (effect, disposition)
            self._tally[key] = self._tally.get(key, 0) + n

    def tally(self) -> dict[tuple[str, str], int]:
        """Counts by (effect, disposition) since this monitor was built; a copy."""
        with self._lock:
            return dict(self._tally)

    @property
    def failures(self) -> int:
        """How many checks raised."""
        return self._failures


@contextmanager
def claim_ledger_scope(monitor: object) -> Iterator[ContextClaimLedger | None]:
    """Hold a fresh ledger for one unit of work, and on every exit end it and put back what the variable held before.

    Without the runtime's monitor (the switch is off) there is nothing to read a ledger, so none is held: yields None.
    An ``Exception`` from the ledger's own ending is logged by type and replaces nothing.
    """
    if type(monitor) is not ClaimCurrencyMonitor:
        yield None
        return
    ledger = ContextClaimLedger()
    token = CURRENT_CLAIM_LEDGER.set(ledger)
    try:
        yield ledger
    finally:
        try:
            ledger.end()
        except Exception as exc:  # the unit's own outcome stands
            logger.debug("AD-1302 S1: ending a claim ledger raised %s; the outer one is put back", _error_name(exc))
        finally:
            CURRENT_CLAIM_LEDGER.reset(token)


def currency_at(monitor: object, *, effect: str, tool_id: str, agent_id: object) -> None:
    """The claim currency check of one effect point, in shadow: ``check`` for an exact monitor, else nothing."""
    if type(monitor) is ClaimCurrencyMonitor:
        monitor.check(effect=effect, tool_id=tool_id, agent_id=agent_id if type(agent_id) is str else "")
```

### Q-6: `src/probos/cognitive/oracle_service.py` (base `:22`, import)

SEARCH:
```python
from probos.knowledge.archive_store import LABEL_THIS_CREW, inheritance_label  # AD-1341 S2
```
REPLACE:
```python
from probos.knowledge import claim_currency  # AD-1302 S1
from probos.knowledge.archive_store import LABEL_THIS_CREW, inheritance_label  # AD-1341 S2
```

### Q-7: `src/probos/cognitive/oracle_service.py` (base `:844-845`, `query_formatted`)

SEARCH:
```python
        lines = ["=== ORACLE QUERY RESULTS ==="]
        char_count = len(lines[0])
```
REPLACE:
```python
        lines = ["=== ORACLE QUERY RESULTS ==="]
        char_count = len(lines[0])
        rendered: list[tuple[OracleResult, str]] = []  # AD-1302 S1: each result shown here, with its line
```

### Q-8: `src/probos/cognitive/oracle_service.py` (base `:885-891`, the end of `query_formatted`)

SEARCH:
```python
            lines.append(line)
            char_count += len(line) + 1
            if sources_out is not None:
                sources_out.append((r.source_tier, str(r.metadata.get("path") or "")))

        lines.append("=== END ORACLE RESULTS ===")
        return "\n".join(lines)
```
REPLACE:
```python
            lines.append(line)
            rendered.append((r, line))
            char_count += len(line) + 1
            if sources_out is not None:
                sources_out.append((r.source_tier, str(r.metadata.get("path") or "")))

        # AD-1302 S1: a generator, so nothing is computed without a claim ledger; it never raises here.
        claim_currency.offer_claims(
            ((r.source_tier, r.metadata, r.records_reader, line) for r, line in rendered),
            via=claim_currency.VIA_QUERY_FORMATTED,
        )
        lines.append("=== END ORACLE RESULTS ===")
        return "\n".join(lines)
```

### Q-9: `src/probos/tools/oracle_query_tool.py` (base `:48`, import)

SEARCH:
```python
from probos.knowledge.records_store import CONTENT_CHARS_KEY, snippet_cut_text
```
REPLACE:
```python
from probos.knowledge.claim_currency import VIA_ORACLE_QUERY_TOOL, offer_claims  # AD-1302 S1
from probos.knowledge.records_store import CONTENT_CHARS_KEY, snippet_cut_text
```

### Q-10: `src/probos/tools/oracle_query_tool.py` (base `:339`, `invoke`)

SEARCH:
```python
        text, rendered = _render(envelopes, record_reader=record_reader)
```
REPLACE:
```python
        entries: list[str] = []
        text, rendered = _render(envelopes, record_reader=record_reader, entries_out=entries)
        # AD-1302 S1: each rendered entry with its own text. A generator, so nothing is computed without a claim ledger.
        offer_claims(
            ((e.tag.source_tier, e.tag.metadata, e.records_reader, entry) for e, entry in zip(envelopes, entries)),
            via=VIA_ORACLE_QUERY_TOOL,
        )
```

### Q-11: `src/probos/tools/oracle_query_tool.py` (base `:207-208`, `_render`)

SEARCH:
```python
def _render(envelopes: list[Any], *, record_reader: bool = False) -> tuple[str, int]:
    """Render the framed, provenance-tagged payload. Returns (text, rendered).
```
REPLACE:
```python
def _render(
    envelopes: list[Any], *, record_reader: bool = False, entries_out: list[str] | None = None,
) -> tuple[str, int]:
    """Render the framed, provenance-tagged payload. Returns (text, rendered).

    AD-1302 S1: when ``entries_out`` is a list, each rendered entry's exact text is appended to it, in order. The
    payload is the same either way.
```

### Q-12: `src/probos/tools/registry.py` (base `:18-19`, import)

SEARCH:
```python
from probos.events import EventType
from probos.tools.protocol import (
```
REPLACE:
```python
from probos.events import EventType
from probos.knowledge.claim_currency import currency_at  # AD-1302 S1
from probos.tools.protocol import (
```

### Q-13: `src/probos/tools/registry.py` (base `:33-37`, the `TYPE_CHECKING` block)

SEARCH:
```python
        GovernedEffectBrokerProtocol,
    )

logger = logging.getLogger(__name__)
```
REPLACE:
```python
        GovernedEffectBrokerProtocol,
    )
    from probos.knowledge.claim_currency import ClaimCurrencyMonitor

logger = logging.getLogger(__name__)
```

### Q-14: `src/probos/tools/registry.py` (base `:109`, the attribute)

SEARCH:
```python
    _admission: "AdmissionService | None" = None  # AD-1346 M3c (set_admission): None shadows nothing
```
REPLACE:
```python
    _admission: "AdmissionService | None" = None  # AD-1346 M3c (set_admission): None shadows nothing
    _claim_currency: "ClaimCurrencyMonitor | None" = None  # AD-1302 S1 (set_claim_currency): None checks nothing
```

### Q-15: `src/probos/tools/registry.py` (base `:145-147`, the setter)

SEARCH:
```python
        self._admission = service

    def arm_effect_broker(
```
REPLACE:
```python
        self._admission = service

    def set_claim_currency(self, monitor: "ClaimCurrencyMonitor | None") -> None:
        """AD-1302 S1: late-bind the claim currency monitor check_and_invoke reports to, in shadow; it blocks nothing."""
        self._claim_currency = monitor

    def arm_effect_broker(
```

### Q-16: `src/probos/tools/registry.py` (base `:417-420`, the sink)

SEARCH:
```python
            return ToolResult(error=f"Tool '{tool_id}' not found")

        # Permission check
```
REPLACE:
```python
            return ToolResult(error=f"Tool '{tool_id}' not found")
        currency_at(self._claim_currency, effect=SEAM_TOOL, tool_id=tool_id, agent_id=agent_id)  # AD-1302 S1: shadow; it blocks nothing

        # Permission check
```

### Q-17: `docs/development/architecture-baseline.yaml` (base `:994-996`)

SEARCH:
```yaml
  key: probos.tools.registry::ToolRegistry
  triggers:
  - methods
```
REPLACE:
```yaml
  key: probos.tools.registry::ToolRegistry
  triggers:
  - lines
  - methods
```

### Q-18: `src/probos/cognitive/cognitive_agent.py` (base `:24`, import)

SEARCH:
```python
from probos.admission.seam import hold_at, shadow_at  # AD-1346 M3c; hold_at: AD-1346 M3d2
```
REPLACE:
```python
from probos.admission.seam import hold_at, shadow_at  # AD-1346 M3c; hold_at: AD-1346 M3d2
from probos.knowledge.claim_currency import claim_ledger_scope  # AD-1302 S1
```

### Q-19: `src/probos/cognitive/cognitive_agent.py` (base `:8479-8482`, `handle_intent`)

SEARCH:
```python
        try:
            return await self._handle_admitted_intent(intent)
        finally:
```
REPLACE:
```python
        try:
            # AD-1302 S1: the Records claims this intent's context is shown, for the tool sink; None holds no ledger.
            with claim_ledger_scope(getattr(getattr(self, "_runtime", None), "claim_currency", None)):
                return await self._handle_admitted_intent(intent)
        finally:
```

### Q-20: `src/probos/runtime.py` (base `:213-214`, the `TYPE_CHECKING` block)

SEARCH:
```python
    from probos.infrastructure.backup import BackupResult, BackupService
    from probos.knowledge.records_store import RecordsStore
```
REPLACE:
```python
    from probos.infrastructure.backup import BackupResult, BackupService
    from probos.knowledge.claim_currency import ClaimCurrencyMonitor  # AD-1302 S1
    from probos.knowledge.records_store import RecordsStore
```

### Q-21: `src/probos/runtime.py` (base `:556`, the class-level declaration)

SEARCH:
```python
    admission_service: AdmissionService | None  # AD-1346 M3a: set in start() after identity_service; set to None in shutdown
```
REPLACE:
```python
    admission_service: AdmissionService | None  # AD-1346 M3a: set in start() after identity_service; set to None in shutdown
    claim_currency: ClaimCurrencyMonitor | None  # AD-1302 S1: set in start() while records.claim_currency_shadow_enabled is on
```

### Q-22: `src/probos/runtime.py` (base `:1273`, `__init__`)

SEARCH:
```python
        self.admission_service: AdmissionService | None = None  # AD-1346 M3a: set after identity_service in start()
```
REPLACE:
```python
        self.admission_service: AdmissionService | None = None  # AD-1346 M3a: set after identity_service in start()
        self.claim_currency: ClaimCurrencyMonitor | None = None  # AD-1302 S1: set in start() while its switch is on
```

### Q-23: `src/probos/runtime.py` (base `:3522-3525`, `start()`)

SEARCH:
```python
        self.tool_registry = comm.tool_registry
        if self.tool_registry is not None:  # AD-1343: every tool path ends in check_and_invoke
            self.tool_registry.set_stop_gate(self.agent_stops)
```
REPLACE:
```python
        self.tool_registry = comm.tool_registry
        # AD-1302 S1: the claim currency monitor over the Records store, while its switch is on (off by default). Set on
        # every start, so a second start with the switch off keeps no earlier monitor.
        self.claim_currency = None
        if self.config.records.claim_currency_shadow_enabled is True and self._records_store is not None:
            from probos.knowledge.claim_currency import ClaimCurrencyMonitor

            self.claim_currency = ClaimCurrencyMonitor(self._records_store)
        if self.tool_registry is not None:  # AD-1343: every tool path ends in check_and_invoke
            self.tool_registry.set_claim_currency(self.claim_currency)  # AD-1302 S1: in shadow; None checks nothing
            self.tool_registry.set_stop_gate(self.agent_stops)
```

### Q-24: `tests/test_ad1270e2f_knowledge_models.py` (base `:239-240`, `EXPECTED_DUMPS["RecordsConfig"]`)

SEARCH:
```python
                         'semantic_index_enabled': False,
                         # BF-957 appended three fields after the move; the move changed none.
```
REPLACE:
```python
                         'semantic_index_enabled': False,
                         # AD-1302 S1 (#1355) added this field after the move.
                         'claim_currency_shadow_enabled': False,
                         # BF-957 appended three fields after the move; the move changed none.
```

### Q-25: `tests/test_ad1270e1_config_facade.py` (base `:1606-1607`, the field count)

SEARCH:
```python
    # AD-1428 S3 (#2076) adds GroupChatConfig.independent_convergence (1924 -> 1925).
    assert counts["field_definitions"] == 1925  # AD-1428 S3 (#2076): 1924 -> 1925; AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1428 S3 (#2076) adds GroupChatConfig.independent_convergence (1924 -> 1925).
    # AD-1302 S1 (#1355) adds RecordsConfig.claim_currency_shadow_enabled (1925 -> 1926).
    assert counts["field_definitions"] == 1926  # AD-1302 S1 (#1355): 1925 -> 1926; AD-1206 intentionally adds github_repository.
```

### Q-26: `tests/test_ad1152_agentic_correlation.py` (base `:435-437`, the default-config golden's `pop` rule)

SEARCH:
```python
    # by default, and this observation runs no group chat fan-out.
    assert config["group_chat"].pop("independent_convergence") == "off"
```
REPLACE:
```python
    # by default, and this observation runs no group chat fan-out.
    assert config["group_chat"].pop("independent_convergence") == "off"
    # AD-1302 S1 (#1355) adds the claim currency switch to the Records section after this capture. It is off by default,
    # and it is read in ProbOSRuntime.start, which this observation never calls.
    assert config["records"].pop("claim_currency_shadow_enabled") is False
```

### Q-27: `docs/development/config-profiles.yaml` (base `:15-25`, the census)

SEARCH:
```yaml
  measured_at_commit: AD-1428 S4 (issue 2076) adds qualification.hidden_profile_probe_enabled, default-False and
    not armed by config/system.yaml, to the counts of AD-1374 S1 (issue 1929) and AD-1428 S1 (issue 2076); every
    other count is unchanged (that entry measured 458, 238, 220, 86 and 152)
  instrument: scripts/check_config_profiles.py default_false_flags() -- walks the nested Pydantic
    model tree from SystemConfig, each model type visited once per path, cycle-guarded. Armed
    counts compare against config/system.yaml loaded through load_config.
  boolean_fields_reachable: 459
  default_false: 239
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 153
```
REPLACE:
```yaml
  measured_at_commit: AD-1302 S1 (issue 1355) adds records.claim_currency_shadow_enabled, default-False and not
    armed by config/system.yaml, to the counts of AD-1428 S4 (issue 2076); every other count is unchanged (that
    entry measured 459, 239, 220, 86 and 153)
  instrument: scripts/check_config_profiles.py default_false_flags() -- walks the nested Pydantic
    model tree from SystemConfig, each model type visited once per path, cycle-guarded. Armed
    counts compare against config/system.yaml loaded through load_config.
  boolean_fields_reachable: 460
  default_false: 240
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 154
```

### Q-28: `docs/development/config-profiles.yaml` (base `:812-813`, the flag's row, last of `flags:`)

SEARCH:
```yaml
  conflicts_with: []
ci_divergences:
```
REPLACE:
```yaml
  conflicts_with: []
- path: records.claim_currency_shadow_enabled
  kind: research-treatment
  profiles: []
  evidence_to_promote: tests/test_ad1302_s1_claim_currency.py::test_a_correction_after_the_read_is_counted_at_the_tool_sink
    -- armed, an agent that was shown a Ship's Records entry through the Oracle, and calls a tool after its author
    corrected it, is counted once as stale at the tool sink, and the tool's answer equals the control run's;
    tests/test_ad1302_s1_claim_currency.py::test_off_by_default_builds_nothing_and_the_tool_answers_the_same
    -- OFF, no monitor is built, no ledger is held and the same call gives the same answer. Arming it starts a
    measurement no agent sees, for issue 1355, and adds up to 16 small file reads to a tool call, so no profile arms
    it; supported cannot (research-treatment). The Captain decides when the measurement starts.
  external_dependency: null
  requires: []
  conflicts_with: []
ci_divergences:
```

### Q-29: `tests/test_ad1302_s1_claim_currency.py` (new file)

```python
"""AD-1302 S1 (#1355): the currency of borrowed Ship's Records claims in an agent's context, observed in shadow.

A real ``RecordsStore`` and a real ``OracleService`` on its keyword path; T11 and T12 boot a real runtime and cross the
whole chain: intent entry, Oracle render, a model request, a correction by the author, the tool sink. The model gateway is
the real one; only its HTTP transport is in process.
"""

from __future__ import annotations

import ast
import asyncio
import errno
import io
import json
import logging
import re
import sys
from collections import Counter
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from probos.agent_stop import SEAM_TOOL
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.llm_client import MockLLMClient, OpenAICompatibleClient
from probos.cognitive.oracle_service import OracleResult, OracleService
from probos.cognitive.swe_harness.agentic_loop import truncate_tool_output
from probos.config import RecordsConfig, SystemConfig
from probos.knowledge import claim_currency
from probos.knowledge.claim_currency import (
    CHANGED_SAME_REVISION,
    CURRENT_CLAIM_LEDGER,
    EMPTY_LEDGER,
    FRESH,
    MAX_CHECKS_PER_SINK,
    MAX_LEDGER_REFS,
    MISSING,
    NO_LEDGER,
    NOT_SHOWN,
    REGRESSED,
    STALE,
    UNCHECKED,
    UNKNOWN,
    UNKNOWN_IDENTITY,
    VIA_ORACLE_QUERY_TOOL,
    VIA_QUERY_FORMATTED,
    WITHHELD,
    ClaimCurrencyMonitor,
    ClaimRef,
    ContextClaimLedger,
    claim_ledger_scope,
    classify,
    currency_at,
    mark_shown,
    offer_claims,
)
from probos.knowledge.records_store import (
    REVISION_MISSING,
    REVISION_OVER_BUDGET,
    REVISION_PRESENT,
    REVISION_UNREADABLE,
    REVISION_WITHHELD,
    RecordRevision,
    RecordsStore,
    RevisionBudget,
)
from probos.runtime import ProbOSRuntime
from probos.tools.oracle_query_tool import OracleQueryTool
from probos.tools.protocol import ToolResult, ToolType
from probos.types import IntentMessage, LLMRequest
from tests.fixtures.ad1343_seam_census import function
from tests.test_ad1346_admission_ticket_issue import _certified_crew, _config

AUTHOR = "Zephyr"
READER = "reader-1302"
VALUE = "SECRET-TEST-VALUE-1302"
TOOL_ID = "ad1302_s1_probe"
MARK = "AD-1302 S1 claim currency"
_SRC = Path(claim_currency.__file__).resolve().parents[1]

#: Every Oracle query call in ``src/probos``, by file. Enrolled: ``query_formatted`` in ``cognitive_agent.py`` and
#: ``sub_tasks/query.py``, and the ``oracle_query`` tool through ``provenance.py``. Every other one is declared unknown
#: in section 11 of the contract. A new one is either enrolled or added there.
_ORACLE_CONSUMERS = {
    "agents/introspect.py": 1,
    "agents/utility/organizer_agents.py": 1,
    "cognitive/cognitive_agent.py": 2,
    "cognitive/crew_executor.py": 1,
    "cognitive/dm_targeted_lookup.py": 1,
    "cognitive/provenance.py": 2,
    "cognitive/sub_tasks/query.py": 2,
    "experience/commands/commands_knowledge.py": 1,
    "routers/system.py": 1,
    "tools/oracle_query_tool.py": 1,
}
_ORACLE_CALL = re.compile(r"oracle\w*\.(query|query_formatted|query_refs)\(|query_with_provenance\(")


@pytest.fixture
async def store(tmp_path: Path) -> RecordsStore:
    records = RecordsStore(RecordsConfig(repo_path=str(tmp_path / "ship-records"), auto_commit=False))
    await records.initialize()
    return records


@pytest.fixture
def monitor(store: RecordsStore) -> ClaimCurrencyMonitor:
    return ClaimCurrencyMonitor(store)


class _Gateway(OpenAICompatibleClient):
    """The real model gateway; only its HTTP transport is in process, and answers with ``status``."""

    def __init__(self) -> None:
        self.status = 200
        self.posted: list[dict[str, Any]] = []
        super().__init__()

    def _build_client(self, tier: str) -> httpx.AsyncClient:
        def answer(request: httpx.Request) -> httpx.Response:
            self.posted.append(json.loads(request.content))
            message = {"role": "assistant", "content": "ok"}  # both transports' shapes
            return httpx.Response(self.status, json={"choices": [{"message": message}], "message": message})

        return httpx.AsyncClient(base_url="http://gateway.test/", transport=httpx.MockTransport(answer))


@pytest.fixture
async def gateway() -> AsyncIterator[_Gateway]:
    client = _Gateway()
    yield client
    await client.close()


async def _write(store: RecordsStore, path: str, content: str = "text", **kwargs: Any) -> str:
    return await store.write_entry(AUTHOR, path, content, "test", **kwargs)


async def _shown(store: RecordsStore, path: str) -> tuple[str, dict[str, Any]]:
    """The record as the Oracle's keyword path would hand it over now."""
    entry = await store.read_entry(path, "captain")
    assert entry is not None
    return "records", {"path": path, "frontmatter": entry["frontmatter"]}


def _item(path: object, frontmatter: object = None, tier: str = "records") -> tuple[str, dict[str, Any]]:
    return tier, {"path": path, "frontmatter": {"updated": "u"} if frontmatter is None else frontmatter}


def _said(text: str) -> list[dict[str, Any]]:
    return [{"role": "user", "content": text}]


def _note(*items: tuple[object, object], reader: str = READER) -> int:
    """Offer each item as a rendered entry, then show them all in one model request; how many claims were added."""
    ledger = CURRENT_CLAIM_LEDGER.get()
    before = len(ledger.entries()) if ledger is not None else 0
    entries = [(tier, metadata, (reader, ""), f"entry {n} of {metadata!r}") for n, (tier, metadata) in enumerate(items)]
    offer_claims(entries, via=VIA_QUERY_FORMATTED)
    mark_shown(_said("\n".join(entry[3] for entry in entries)))
    return len(ledger.entries()) - before if ledger is not None else 0


def _ref(path: str = "reports/a.md", revision: int | None = 1, updated: str = "u") -> ClaimRef:
    return ClaimRef(path, revision, updated, READER, "", VIA_QUERY_FORMATTED)


def _check(monitor: object) -> None:
    currency_at(monitor, effect=SEAM_TOOL, tool_id=TOOL_ID, agent_id=READER)


def _marked(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [record.getMessage() for record in caplog.records if MARK in record.getMessage()]


# -- the ledger ----------------------------------------------------------------------------------------------------------


async def test_a_scope_holds_a_fresh_ledger_and_puts_the_outer_one_back(monitor: ClaimCurrencyMonitor) -> None:
    """T1."""
    assert _note(_item("reports/a.md")) == 0
    with claim_ledger_scope(monitor) as outer:
        assert outer is not None and CURRENT_CLAIM_LEDGER.get() is outer
        assert _note(_item("reports/a.md")) == 1
        with pytest.raises(LookupError):
            with claim_ledger_scope(monitor) as inner:
                assert inner is not None and inner is not outer
                assert CURRENT_CLAIM_LEDGER.get() is inner and inner.entries() == ()
                raise LookupError
        assert CURRENT_CLAIM_LEDGER.get() is outer
        assert _note(_item("reports/b.md")) == 1
    assert CURRENT_CLAIM_LEDGER.get() is None
    for other in (None, SimpleNamespace(check=print)):
        with claim_ledger_scope(other) as none:
            assert none is None and CURRENT_CLAIM_LEDGER.get() is None


async def test_a_child_task_shares_the_ledger_and_a_late_one_adds_nothing(monitor: ClaimCurrencyMonitor) -> None:
    """T2."""
    release = asyncio.Event()

    async def child() -> int:
        return _note(_item("reports/child.md"))

    async def late() -> int:
        await release.wait()
        return _note(_item("reports/late.md"))

    with claim_ledger_scope(monitor) as ledger:
        assert ledger is not None
        assert await asyncio.create_task(child()) == 1
        assert [ref.path for ref in ledger.entries()] == ["reports/child.md"]
        assert ledger.offer("an entry in time", _ref("reports/in-time.md"))
        outliving = asyncio.create_task(late())
    release.set()
    assert await outliving == 0
    assert ledger.show(["an entry in time"]) == 0
    assert [ref.path for ref in ledger.entries()] == ["reports/child.md"]


async def test_what_is_held_and_with_which_revision(monitor: ClaimCurrencyMonitor) -> None:
    """T3."""
    for frontmatter, expected in (
        ({"updated": "u"}, 1), ({"updated": "u", "revision": 3}, 3), ({"updated": "u", "revision": 2**31 - 1}, 2**31 - 1),
        ({"updated": "u", "revision": True}, None), ({"updated": "u", "revision": 0}, None),
        ({"updated": "u", "revision": -1}, None), ({"updated": "u", "revision": "2"}, None),
        ({"updated": "u", "revision": 2**31}, None),
        ({}, None), ({"revision": 3}, None), ({"updated": "", "revision": 3}, None), ("not a mapping", None),
    ):
        with claim_ledger_scope(monitor) as ledger:
            assert ledger is not None and _note(_item("reports/a.md", frontmatter)) == 1
            assert [ref.revision for ref in ledger.entries()] == [expected], frontmatter

    with claim_ledger_scope(monitor) as ledger:
        assert ledger is not None
        assert _note(
            _item("reports/a.md", tier="archive"), _item("reports/a.md", tier="semantic"),
            _item(""), _item(7), ("records", "not a mapping"),
        ) == 0
        tier, metadata = _item("reports/a.md")
        assert offer_claims([(tier, metadata, None, "no reader"), (tier, metadata, (READER, ""), " ")], via="x") == 0
        assert _note(_item("reports/a.md"), _item("reports/a.md")) == 1
        assert _note(_item("reports/a.md"), reader="another-reader") == 1
        assert len(ledger.entries()) == 2 and ledger.dropped == 0

    with claim_ledger_scope(monitor) as ledger:  # one text offered twice: the last reading of the record stands
        assert ledger is not None
        assert ledger.offer("one entry", _ref(revision=1)) and ledger.offer("one entry", _ref(revision=2))
        assert ledger.show(["before one entry after"]) == 1
        assert [ref.revision for ref in ledger.entries()] == [2]

    with claim_ledger_scope(monitor) as ledger:  # the cap on offers, then the cap on claims
        assert ledger is not None
        texts = [f"entry {n}." for n in range(MAX_LEDGER_REFS + 6)]
        taken = [ledger.offer(text, _ref(f"reports/{text}")) for text in texts]
        assert taken == [True] * MAX_LEDGER_REFS + [False] * 6
        assert ledger.waiting == MAX_LEDGER_REFS and ledger.dropped == 6
        assert ledger.show(texts) == MAX_LEDGER_REFS and ledger.waiting == 0
        assert _note(_item("reports/one-more.md")) == 0
        assert len(ledger.entries()) == MAX_LEDGER_REFS and ledger.dropped == 7


# -- the store's answer ----------------------------------------------------------------------------------------------------


async def test_current_revision_reads_the_disk_for_one_reader_and_never_raises(
    store: RecordsStore, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T4."""
    def state(path: Any, reader: str = READER, department: str = "") -> str:
        return store.current_revision(path, reader_id=reader, reader_department=department).state

    path = await _write(store, "reports/a.md")
    first = store.current_revision(path, reader_id=READER)
    assert (first.state, first.revision) == (REVISION_PRESENT, 1) and first.updated
    await _write(store, path)
    assert store.current_revision(path, reader_id=READER).revision == 2

    archived = store.repo_path / "_archived" / "x.md"
    archived.write_text("---\nauthor: Zephyr\nupdated: u\n---\n\nold\n", encoding="utf-8")
    assert state("_archived/x.md") == state("reports/none.md") == state("reports") == REVISION_MISSING
    for name, data in (
        ("broken.md", b"---\nauthor: [never ended\n---\n\ntext\n"), ("plain.md", b"no frontmatter\n"),
        ("bytes.md", b"---\nauthor: \xff\xfe\n---\n\ntext\n"),
    ):
        (store.repo_path / "reports" / name).write_bytes(data)
        assert state(f"reports/{name}") == REVISION_UNREADABLE, name
    for refused in ("../x.md", "", 7, None):
        assert state(refused) == REVISION_UNREADABLE, refused
    for odd in ("reports/a\0b.md", f"reports/{'x' * 300}.md"):  # the platforms differ; neither raises
        assert state(odd) in {REVISION_MISSING, REVISION_UNREADABLE}, odd[:12]

    def raising(error: Exception) -> Callable[..., Any]:
        def refuse(*_: Any, **__: Any) -> Any:
            raise error

        return refuse

    # Stand-ins for what only POSIX raises here (T15 has the real ones), and for a read the OS refuses.
    for target, name, error in (
        (Path, "is_file", OSError(errno.ENAMETOOLONG, "File name too long")),
        (store, "_safe_path", RuntimeError("Symlink loop")),
        (Path, "open", PermissionError(errno.EACCES, "denied")),
    ):
        with monkeypatch.context() as patch:
            patch.setattr(target, name, raising(error))
            assert state(path) == REVISION_UNREADABLE, name

    await _write(store, path, classification="private")
    assert store.current_revision(path, reader_id=READER) == RecordRevision(REVISION_WITHHELD)
    assert state(path, AUTHOR) == state(path, "captain") == REVISION_PRESENT
    await _write(store, path, classification="department", department="medical")
    assert state(path) == REVISION_WITHHELD and state(path, department="medical") == REVISION_PRESENT


async def test_each_disposition(store: RecordsStore, monitor: ClaimCurrencyMonitor) -> None:
    """T5."""
    noted = _ref(revision=2)
    for ref, current, expected in (
        (noted, RecordRevision(REVISION_PRESENT, 2, "u"), FRESH),
        (noted, RecordRevision(REVISION_PRESENT, 3, "v"), STALE),
        (noted, RecordRevision(REVISION_PRESENT, 1, "v"), REGRESSED),
        (noted, RecordRevision(REVISION_PRESENT, 2, "v"), CHANGED_SAME_REVISION),
        (noted, RecordRevision(REVISION_MISSING), MISSING),
        (noted, RecordRevision(REVISION_WITHHELD), WITHHELD),
        (noted, RecordRevision(REVISION_UNREADABLE), UNKNOWN),
        (noted, RecordRevision(REVISION_PRESENT, None, "u"), UNKNOWN),
        (_ref(revision=None), RecordRevision(REVISION_PRESENT, 1, "u"), UNKNOWN_IDENTITY),
    ):
        assert classify(ref, current) == expected, expected

    path = await _write(store, "reports/draft.md")
    # An old time, by hand: a coarse clock could give a write and the publish below the same one.
    (store.repo_path / path).write_text(
        '---\nauthor: Zephyr\nstatus: draft\nupdated: "2026-01-01T00:00:00+00:00"\n---\n\ntext\n', encoding="utf-8",
    )
    # An unquoted timestamp: YAML loads a datetime, and the semantic index's sidecar holds its str().
    dated = store.repo_path / "reports" / "dated.md"
    dated.write_text("---\nauthor: Zephyr\nupdated: 2026-01-02T03:04:05+00:00\n---\n\ntext\n", encoding="utf-8")
    _, metadata = await _shown(store, "reports/dated.md")
    assert type(metadata["frontmatter"]["updated"]) is datetime  # premise
    sidecar = json.loads(json.dumps(metadata["frontmatter"], default=str))
    with claim_ledger_scope(monitor) as ledger:
        assert ledger is not None
        assert _note(await _shown(store, path), _item("reports/dated.md", sidecar)) == 2
        await store.publish(path, AUTHOR)
        assert [
            classify(ref, store.current_revision(ref.path, reader_id=ref.reader_id)) for ref in ledger.entries()
        ] == [CHANGED_SAME_REVISION, FRESH]


# -- the two renderers -----------------------------------------------------------------------------------------------------


def _reader_of(agent_id: str) -> tuple[str, str]:
    return agent_id, ""


async def test_query_formatted_offers_what_it_rendered_and_changes_no_byte(
    store: RecordsStore, monitor: ClaimCurrencyMonitor, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """T6."""
    for name in ("one", "two"):
        await _write(store, f"reports/{name}.md", "zirconquartz reading")
    oracle = OracleService(records_store=store, reader_identity_resolver=_reader_of)

    async def ask(max_chars: int, sources: list[tuple[str, str]] | None = None) -> str:
        return await oracle.query_formatted(
            "zirconquartz", agent_id=READER, tiers=["records"], max_chars=max_chars, sources_out=sources,
        )

    lines = (await ask(4000)).split("\n")
    assert len(lines) == 4  # premise: the header, two results, the footer
    room_for_one = len(lines[0]) + len(lines[1]) + 1
    outside = await ask(room_for_one)
    sources: list[tuple[str, str]] = []
    with claim_ledger_scope(monitor) as ledger:
        assert ledger is not None
        assert await ask(room_for_one, sources) == outside
        assert ledger.entries() == () and ledger.waiting == 1  # rendered, and no model has been shown it yet
        mark_shown(_said(f"before\n{outside}\nafter"))
        [ref] = ledger.entries()
        assert ref.path in outside and (ref.revision, ref.reader_id, ref.via) == (1, READER, VIA_QUERY_FORMATTED)
        assert sources == [("records", ref.path)]

    def refuse(*_: Any, **__: Any) -> int:
        raise RuntimeError(VALUE)

    caplog.set_level(logging.DEBUG)
    for step in ("offer", "show"):
        with monkeypatch.context() as patch, claim_ledger_scope(monitor) as ledger:
            assert ledger is not None
            patch.setattr(ContextClaimLedger, step, refuse)
            assert await ask(room_for_one) == outside
            mark_shown(_said(outside))
            assert ledger.entries() == ()
    assert "offering rendered records raised RuntimeError" in caplog.text
    assert "marking shown records raised RuntimeError" in caplog.text and VALUE not in caplog.text


class _TenHits(OracleService):
    """The real Oracle with a canned answer: a real one returns at most three records to the tool."""

    async def query(self, query_text: str = "", **_: Any) -> list[OracleResult]:
        return [
            OracleResult(
                "records", f"text {n}", 0.5, {"path": f"reports/{n}.md", "frontmatter": {"updated": "u"}}, "[r]",
                records_reader=(READER, ""),
            )
            for n in range(10)
        ]


async def test_oracle_query_offers_what_it_rendered_and_changes_no_byte(monitor: ClaimCurrencyMonitor) -> None:
    """T7."""
    async def ask() -> tuple[Any, Any]:
        result = await OracleQueryTool(oracle=_TenHits()).invoke({"query": "q", "kind": "records"}, {"agent_id": READER})
        return result.output, result.metadata

    outside = await ask()
    rendered = outside[1]["returned_count"]
    assert 0 < rendered < outside[1]["candidate_count"] == 10  # premise: the renderer left some out
    with claim_ledger_scope(monitor) as ledger:
        assert ledger is not None
        assert await ask() == outside
        assert ledger.entries() == () and ledger.waiting == rendered
        mark_shown(_said(outside[0]))
        assert [ref.path for ref in ledger.entries()] == [f"reports/{n}.md" for n in range(rendered)]
        assert {(ref.reader_id, ref.via) for ref in ledger.entries()} == {(READER, VIA_ORACLE_QUERY_TOOL)}
        assert ledger.waiting == 0


# -- the monitor -----------------------------------------------------------------------------------------------------------


async def test_the_monitor_counts_no_ledger_an_empty_one_and_its_cap(
    store: RecordsStore, monitor: ClaimCurrencyMonitor, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T8."""
    asked: list[str] = []

    def answer(path: str, **_: Any) -> RecordRevision:
        asked.append(path)
        return RecordRevision(REVISION_PRESENT, 1, "u")

    monkeypatch.setattr(store, "current_revision", answer)
    _check(monitor)
    with claim_ledger_scope(monitor):
        _check(monitor)
        assert asked == []
        assert _note(*[_item(f"reports/{n}.md") for n in range(20)]) == 20
        _check(monitor)
    assert asked == [f"reports/{n}.md" for n in range(MAX_CHECKS_PER_SINK)]
    assert monitor.tally() == {
        (SEAM_TOOL, NO_LEDGER): 1, (SEAM_TOOL, EMPTY_LEDGER): 1,
        (SEAM_TOOL, FRESH): MAX_CHECKS_PER_SINK, (SEAM_TOOL, UNCHECKED): 20 - MAX_CHECKS_PER_SINK,
    }
    assert monitor.failures == 0


async def test_no_exception_and_no_text_of_one_leaves_the_check(
    store: RecordsStore, monitor: ClaimCurrencyMonitor, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """T9."""
    def refuse(path: str, **_: Any) -> RecordRevision:
        raise ValueError(VALUE)

    called: list[str] = []
    caplog.set_level(logging.DEBUG)
    monkeypatch.setattr(store, "current_revision", refuse)
    with claim_ledger_scope(monitor):
        _note(_item("reports/a.md"))
        _check(monitor)
        _check(monitor)
        _check(None)
        _check(SimpleNamespace(check=lambda **_: called.append("check")))
    assert monitor.failures == 2 and monitor.tally() == {} and called == []
    raised = [record for record in caplog.records if "a claim currency check raised ValueError" in record.getMessage()]
    assert [record.levelno for record in raised] == [logging.WARNING, logging.DEBUG]
    assert VALUE not in caplog.text
    currency_at(monitor, effect=SEAM_TOOL, tool_id=TOOL_ID, agent_id=7)
    assert monitor.tally() == {(SEAM_TOOL, NO_LEDGER): 1}


async def test_one_finding_is_counted_each_time_and_logged_once_without_its_path(
    store: RecordsStore, monitor: ClaimCurrencyMonitor, caplog: pytest.LogCaptureFixture,
) -> None:
    """T10."""
    caplog.set_level(logging.INFO)
    path = await _write(store, f"reports/{VALUE}.md")
    with claim_ledger_scope(monitor):
        assert _note(await _shown(store, path)) == 1
        await _write(store, path)
        for _ in range(3):
            _check(monitor)
        assert monitor.tally() == {(SEAM_TOOL, STALE): 3}
        [line] = _marked(caplog)
        assert re.search(r"record=[0-9a-f]{12} shown_revision=1 current_revision=2 disposition=stale", line)
        assert VALUE not in line and "reports/" not in line
    with claim_ledger_scope(monitor):  # a POSIX file name that is not UTF-8, as Python hands it over
        assert _note(_item("reports/caf\udce9.md")) == 1
        _check(monitor)
    assert monitor.tally()[(SEAM_TOOL, MISSING)] == 1 and monitor.failures == 0
    assert len(_marked(caplog)) == 2


# -- the crossing ----------------------------------------------------------------------------------------------------------


class _ProbeTool:
    """A read tool that always answers the same."""

    tool_id = TOOL_ID
    name = "Probe"
    tool_type = ToolType.INFRA_SERVICE
    description = "AD-1302 S1 test tool"
    input_schema: dict[str, Any] = {"type": "object", "properties": {}}
    output_schema: dict[str, Any] = {"type": "string"}

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        return ToolResult(output="probed", metadata={"probe": 1})


async def _boot(tmp_path: Path, *, enabled: bool | None) -> tuple[ProbOSRuntime, CognitiveAgent]:
    config = _config()
    config.records.auto_commit = False
    if enabled is not None:
        config.records.claim_currency_shadow_enabled = enabled
    runtime = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient())
    await runtime.start()
    assert runtime.tool_registry is not None and runtime.records_store is not None and runtime.oracle is not None
    runtime.tool_registry.register(_ProbeTool())
    return runtime, _certified_crew(runtime)


async def _intent(
    runtime: ProbOSRuntime, crew: CognitiveAgent, gateway: _Gateway, monkeypatch: pytest.MonkeyPatch, word: str,
    change: Callable[[str], Awaitable[Any]] | None,
) -> tuple[tuple[Any, Any, Any], Any]:
    """One real intent of ``crew``: a model request shows it a record holding ``word``, ``change`` runs, and it calls the
    tool. Returns the tool's answer and the ledger held during the work."""
    path = await _write(runtime.records_store, f"reports/{word}.md", f"{word} reading")
    seen: dict[str, Any] = {}

    async def work(intent: IntentMessage) -> None:
        text = await runtime.oracle.query_formatted(word, agent_id=crew.id, tiers=["records"])
        assert (await gateway.complete(LLMRequest(prompt=text))).error is None
        assert path in json.dumps(gateway.posted[-1])  # premise: the model was shown the record
        if change is not None:
            await change(path)
        seen["result"] = await runtime.tool_registry.check_and_invoke(crew.id, TOOL_ID, {})
        seen["ledger"] = CURRENT_CLAIM_LEDGER.get()

    monkeypatch.setattr(crew, "_handle_admitted_intent", work)
    assert await crew.handle_intent(IntentMessage(intent="ad1302_s1_probe", target_agent_id=crew.id)) is None
    assert CURRENT_CLAIM_LEDGER.get() is None
    result = seen["result"]
    return (result.output, result.error, result.metadata), seen["ledger"]


async def test_a_correction_after_the_read_is_counted_at_the_tool_sink(
    tmp_path: Path, gateway: _Gateway, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """T11: intent entry, real Oracle render, real model gateway, real correction by the author, real tool sink."""
    caplog.set_level(logging.INFO, logger=claim_currency.__name__)
    runtime, crew = await _boot(tmp_path, enabled=True)
    try:
        records, monitor = runtime.records_store, runtime.claim_currency
        assert type(monitor) is ClaimCurrencyMonitor

        async def correct(path: str) -> None:
            await _write(records, path, "corrected")

        async def withdraw(path: str) -> None:
            await _write(records, path, "corrected", classification="private")

        async def counted(word: str, change: Callable[[str], Awaitable[Any]] | None) -> tuple[Any, dict[str, int]]:
            before = Counter(monitor.tally())
            answer, ledger = await _intent(runtime, crew, gateway, monkeypatch, word, change)
            assert ledger is not None
            delta = Counter(monitor.tally()) - before
            # Another agent's tool call, if one ran meanwhile, holds no ledger of ours.
            return answer, {disposition: n for (_, disposition), n in delta.items() if disposition != NO_LEDGER}

        control, fresh = await counted("zirconalpha", None)
        assert control == ("probed", None, {"probe": 1}) and fresh == {FRESH: 1} and _marked(caplog) == []
        answer, stale = await counted("zirconbravo", correct)
        assert stale == {STALE: 1} and answer == control
        [line] = _marked(caplog)
        assert f"agent={crew.id} tool={TOOL_ID} " in line and "disposition=stale" in line
        answer, withheld = await counted("zirconcharlie", withdraw)
        assert withheld == {WITHHELD: 1} and answer == control
        assert "current_revision=None disposition=withheld" in _marked(caplog)[-1]
        assert monitor.failures == 0
    finally:
        await runtime.stop()


async def test_off_by_default_builds_nothing_and_the_tool_answers_the_same(
    tmp_path: Path, gateway: _Gateway, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T12."""
    assert SystemConfig().records.claim_currency_shadow_enabled is False
    runtime, crew = await _boot(tmp_path, enabled=None)
    try:
        assert runtime.claim_currency is None

        async def correct(path: str) -> None:
            await _write(runtime.records_store, path, "corrected")

        answer, ledger = await _intent(runtime, crew, gateway, monkeypatch, "zircondelta", correct)
        assert answer == ("probed", None, {"probe": 1}) and ledger is None
    finally:
        await runtime.stop()


# -- what the reviews found ------------------------------------------------------------------------------------------------


async def test_a_failing_end_replaces_no_outcome_and_the_outer_ledger_comes_back(
    monitor: ClaimCurrencyMonitor, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """T16."""
    def refuse(self: ContextClaimLedger) -> None:
        raise RuntimeError(VALUE)

    caplog.set_level(logging.DEBUG)
    monkeypatch.setattr(ContextClaimLedger, "end", refuse)
    with claim_ledger_scope(monitor) as ledger:
        assert CURRENT_CLAIM_LEDGER.get() is ledger
    assert CURRENT_CLAIM_LEDGER.get() is None
    with pytest.raises(LookupError):
        with claim_ledger_scope(monitor):
            raise LookupError
    assert CURRENT_CLAIM_LEDGER.get() is None
    assert caplog.text.count("ending a claim ledger raised RuntimeError") == 2 and VALUE not in caplog.text


async def test_a_claim_keeps_the_reader_it_was_retrieved_for(
    store: RecordsStore, monitor: ClaimCurrencyMonitor, caplog: pytest.LogCaptureFixture,
) -> None:
    """T17: through both renderers; the identity is asked for once, so a later change or failure of it is not seen."""
    caplog.set_level(logging.DEBUG)
    path = await _write(store, "reports/own.md", "zirconfoxtrot reading", classification="private")
    asked: list[str] = []

    def identify(agent_id: str) -> tuple[str, str]:
        asked.append(agent_id)
        if len(asked) > 1:
            raise RuntimeError(VALUE)
        return AUTHOR, "medical"

    oracle = OracleService(records_store=store, reader_identity_resolver=identify)

    async def passive() -> str:
        return await oracle.query_formatted("zirconfoxtrot", agent_id=READER, tiers=["records"])

    async def by_tool() -> str:
        call = {"query": "zirconfoxtrot", "kind": "records"}
        return (await OracleQueryTool(oracle=oracle).invoke(call, {"agent_id": READER})).output

    for render in (passive, by_tool):
        asked.clear()
        with claim_ledger_scope(monitor) as ledger:
            assert ledger is not None
            text = await render()
            assert path in text  # premise: the author may read its private record
            mark_shown(_said(text))
            assert [(ref.path, ref.reader_id, ref.reader_department) for ref in ledger.entries()] == [
                (path, AUTHOR, "medical"),
            ]
            assert asked == [READER]
            _check(monitor)
    assert monitor.tally() == {(SEAM_TOOL, FRESH): 2} and VALUE not in caplog.text


async def test_only_an_entry_a_model_request_carried_whole_is_held(
    store: RecordsStore, monitor: ClaimCurrencyMonitor, gateway: _Gateway,
) -> None:
    """T18."""
    for n in range(3):
        await _write(store, f"reports/shown-{n}.md", "zirconecho " + "reference " * 100)
    oracle = OracleService(records_store=store, reader_identity_resolver=_reader_of)
    agent = CognitiveAgent(agent_id=READER, instructions="Answer from the reference material.")

    async def prompt(attention: dict[str, Any]) -> str:
        """The real assembler's direct message prompt, under an attention budget or none."""
        config = SystemConfig.model_validate({"memory": {"attention": attention}})
        agent._runtime = SimpleNamespace(config=config, claim_currency=monitor)
        recalled = await oracle.query_formatted("zirconecho", agent_id=READER, tiers=["records"])
        assert recalled.count("reports/shown-") == 3  # premise
        return await agent._build_user_message({
            "intent": "direct_message", "params": {"text": "Please explain the current report. " * 100},
            "_oracle_context": recalled,
        })

    async def consult() -> str:
        call = {"query": "zirconecho", "kind": "records"}
        return (await OracleQueryTool(oracle=oracle).invoke(call, {"agent_id": READER})).output

    with claim_ledger_scope(monitor) as ledger:  # the assembler drops the section, then keeps it
        assert ledger is not None
        dropped = await prompt({"enabled": True, "token_budget": 1000})
        assert "reports/shown-" not in dropped  # premise
        await gateway.complete(LLMRequest(prompt=dropped))
        assert ledger.entries() == () and ledger.waiting == 3
        _check(monitor)
        assert monitor.tally() == {(SEAM_TOOL, NOT_SHOWN): 3}
        await gateway.complete(LLMRequest(prompt=await prompt({"enabled": False})))
        assert len(ledger.entries()) == 3 and ledger.waiting == 0

    with claim_ledger_scope(monitor) as ledger:  # the agentic loop's bound cuts the result, then lets it through
        assert ledger is not None
        output = await consult()
        cut = truncate_tool_output(output, max_chars=64)
        await gateway.complete(LLMRequest(prompt="", messages=[{"role": "tool", "tool_call_id": "t", "content": cut}]))
        assert ledger.entries() == () and ledger.waiting == 3
        blocks = [{"role": "user", "content": [{"type": "text", "text": output}]}]
        await gateway.complete(LLMRequest(prompt="", messages=blocks))
        assert len(ledger.entries()) == 3

    with claim_ledger_scope(monitor) as ledger:  # the other transport
        assert ledger is not None
        output = await consult()
        async with gateway._build_client("standard") as client:
            await gateway._call_ollama_native(LLMRequest(prompt=output), "m", client)
        assert len(ledger.entries()) == 3

    with claim_ledger_scope(monitor) as ledger:  # sent, and not accepted
        assert ledger is not None
        output, sent = await consult(), len(gateway.posted)
        gateway.status = 503
        refused = await gateway.complete(LLMRequest(prompt="", messages=_said(output)))
        assert refused.error and len(gateway.posted) > sent  # premise
        assert ledger.entries() == () and ledger.waiting == 3


async def test_the_work_of_one_check_is_bounded_for_any_frontmatter(
    store: RecordsStore, monitor: ClaimCurrencyMonitor, monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """T19."""
    caplog.set_level(logging.INFO)

    def by_hand(name: str, block: str, body: str = "text") -> str:
        text = f"---\nauthor: Zephyr\nupdated: u\n{block}\n---\n\n{body}\n"
        (store.repo_path / "reports" / f"{name}.md").write_text(text, encoding="utf-8")
        return f"reports/{name}.md"

    def state(path: str, budget: RevisionBudget | None = None) -> str:
        return store.current_revision(path, reader_id=READER, budget=budget).state

    plain = by_hand("plain", "topic: a")
    for path, small in (
        (by_hand("events", "list: [" + ", ".join("a" * 40) + "]"), RevisionBudget(events=30)),
        (by_hand("chars", "note: " + "a" * 500), RevisionBudget(block_chars=300)),
        (by_hand("file", "topic: a", "b" * 500), RevisionBudget(file_chars=300)),
    ):
        assert state(path) == REVISION_PRESENT, path  # premise: one record's own budget is enough
        assert state(plain, small) == REVISION_PRESENT and not small.spent, path  # premise
        assert state(path, small) == REVISION_OVER_BUDGET, path
        assert small.spent and state(plain, small) == REVISION_OVER_BUDGET, path  # what was spent stays spent
    assert state(by_hand("merge", "base: &a {x: 1}\nuse: {<<: *a}")) == REVISION_OVER_BUDGET
    used = RevisionBudget()
    assert state(by_hand("broken", "list: [a, b, c"), used) == REVISION_UNREADABLE
    assert used.events < RevisionBudget().events  # a refused block is charged too

    # Review round 1's records: written through the store, a list of 300 in the frontmatter of each.
    extra = {"observations": [f"entry-{i:03d}" for i in range(300)]}
    items = []
    for n in range(MAX_CHECKS_PER_SINK):
        items.append(await _shown(store, await _write(store, f"reports/work-{n}.md", extra_frontmatter=extra)))
    parsed: list[str] = []
    parse = store._parse_document

    def counted(raw: str) -> tuple[dict, str]:
        parsed.append(raw)
        return parse(raw)

    monkeypatch.setattr(store, "_parse_document", counted)
    with claim_ledger_scope(monitor):
        assert _note(*items) == MAX_CHECKS_PER_SINK
        _check(monitor)
    assert 0 < len(parsed) < MAX_CHECKS_PER_SINK
    assert monitor.tally() == {
        (SEAM_TOOL, FRESH): len(parsed), (SEAM_TOOL, UNCHECKED): MAX_CHECKS_PER_SINK - len(parsed),
    }
    assert monitor.failures == 0 and _marked(caplog) == []


async def test_a_failed_read_spends_the_budget_and_a_refused_open_does_not(
    store: RecordsStore, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T20."""
    paths = [await _write(store, f"reports/{name}.md") for name in ("first", "torn", "last")]
    items = [await _shown(store, path) for path in paths]
    torn = store.repo_path / paths[1]
    real_open = Path.open

    def checked() -> dict[tuple[str, str], int]:
        """The tally of one sink check over the three claims, in the order written."""
        monitor = ClaimCurrencyMonitor(store)
        with claim_ledger_scope(monitor):
            assert _note(*items) == len(items)
            _check(monitor)
        assert monitor.failures == 0
        return monitor.tally()

    def failing(step: str) -> Callable[..., Any]:
        """``Path.open`` with the torn record's file failing at ``step``, as a disk or a network share can."""
        class Torn(io.StringIO):
            def read(self, size: int | None = -1, /) -> str:
                if step == "read":
                    raise OSError(errno.EIO, "stand-in")
                return super().read(size)

            def __exit__(self, *exc: Any) -> None:
                super().__exit__(*exc)
                if step == "exit":
                    raise OSError(errno.EIO, "stand-in")

        def opened(path: Path, *args: Any, **kwargs: Any) -> Any:
            if path.name != torn.name:
                return real_open(path, *args, **kwargs)
            if step == "open":
                raise PermissionError(errno.EACCES, "stand-in")
            return Torn("---\nauthor: Zephyr\nupdated: u\n---\n\ntext\n")

        return opened

    assert checked() == {(SEAM_TOOL, FRESH): 3}  # premise
    stopped = {(SEAM_TOOL, FRESH): 1, (SEAM_TOOL, UNKNOWN): 1, (SEAM_TOOL, UNCHECKED): 1}
    for step, expected in (
        ("open", {(SEAM_TOOL, FRESH): 2, (SEAM_TOOL, UNKNOWN): 1}),  # nothing was read, so nothing is spent
        ("read", stopped),
        ("exit", stopped),
    ):
        with monkeypatch.context() as patch:
            patch.setattr(Path, "open", failing(step))
            assert checked() == expected, step

    # Review round 2's case, with real bytes: a good frontmatter and a body that is not UTF-8.
    torn.write_bytes(torn.read_bytes() + b"\x93")
    budget = RevisionBudget()
    states = [store.current_revision(path, reader_id=READER, budget=budget).state for path in paths]
    assert states == [REVISION_PRESENT, REVISION_UNREADABLE, REVISION_OVER_BUDGET] and budget.spent
    assert checked() == stopped


# -- the source ------------------------------------------------------------------------------------------------------------


def test_the_statements_sit_where_the_contract_puts_them() -> None:
    """T13."""
    tree = ast.parse((_SRC / "knowledge" / "claim_currency.py").read_text(encoding="utf-8"))
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    names |= {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names |= {alias.name for alias in node.names}
            assert not (getattr(node, "module", None) or "").startswith("probos.cognitive")
    assert [name for name in sorted(names) if re.search("episodic|write_entry|write_notebook|emit", name)] == []

    sink = function("src/probos/tools/registry.py", "ToolRegistry.check_and_invoke").body
    [index] = [
        i for i, node in enumerate(sink)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and ast.unparse(node.value.func) == "currency_at"
    ]
    before = sink[index - 1]
    assert isinstance(before, ast.If) and ast.unparse(before.test) == "self._tools.get(tool_id) is None"
    assert "resolve_permission" in ast.unparse(sink[index + 1])

    last = function("src/probos/cognitive/cognitive_agent.py", "CognitiveAgent.handle_intent").body[-1]
    assert isinstance(last, ast.Try) and len(last.body) == 1 and isinstance(last.body[0], ast.With)
    assert ast.unparse(last.body[0].items[0]).startswith("claim_ledger_scope(")


def test_the_oracle_consumers_are_the_declared_ones() -> None:
    """T14."""
    found: dict[str, int] = {}
    for path in sorted(_SRC.rglob("*.py")):
        hits = len(_ORACLE_CALL.findall(path.read_text(encoding="utf-8")))
        if hits:
            found[path.relative_to(_SRC).as_posix()] = hits
    assert found == _ORACLE_CONSUMERS, "a new Oracle consumer is enrolled in the claim ledger or declared unknown"


@pytest.mark.skipif(sys.platform == "win32", reason="only POSIX raises for a name past 255 bytes; links need privilege on Windows")
async def test_a_name_posix_refuses_and_a_link_loop_are_answers(store: RecordsStore, monitor: ClaimCurrencyMonitor) -> None:
    """T15: the real cases behind T4's stand-ins."""
    long_name = "x" * 300 + ".md"
    with pytest.raises(OSError) as refused:
        (store.repo_path / "reports" / long_name).stat()
    assert refused.value.errno == errno.ENAMETOOLONG  # premise
    (store.repo_path / "reports" / "loop.md").symlink_to("loop.md")
    paths = [f"reports/{long_name}", "reports/loop.md"]
    for path in paths:
        assert store.current_revision(path, reader_id=READER).state in {REVISION_MISSING, REVISION_UNREADABLE}, path[:12]
    with claim_ledger_scope(monitor):
        assert _note(*[_item(path) for path in paths]) == 2
        _check(monitor)
    assert monitor.failures == 0 and sum(monitor.tally().values()) == 2
```

### Q-30: `src/probos/cognitive/oracle_service.py` (base `:18-19`, imports)

SEARCH:
```python
from dataclasses import dataclass
from typing import Any, Callable
```
REPLACE:
```python
from dataclasses import dataclass, field, replace
from typing import Any, Callable
```

### Q-31: `src/probos/cognitive/oracle_service.py` (base `:53`, `OracleResult`)

SEARCH:
```python
    match_reason: str = ""
```
REPLACE:
```python
    match_reason: str = ""
    # AD-1302 S1: the (reader_id, reader_department) a records result was retrieved for, while a claim ledger is held.
    records_reader: tuple[str, str] | None = field(default=None, repr=False, compare=False)
```

### Q-32: `src/probos/cognitive/oracle_service.py` (base `:741-743`, `query`, Tier 2)

SEARCH:
```python
                    reader_id=reader_id, reader_department=reader_department,
                )
                all_results.extend(tier_results)
```
REPLACE:
```python
                    reader_id=reader_id, reader_department=reader_department,
                )
                if claim_currency.CURRENT_CLAIM_LEDGER.get() is not None:
                    # AD-1302 S1: each result keeps the reader it was retrieved for, so no renderer looks it up again.
                    tier_results = [
                        replace(r, records_reader=(reader_id, reader_department)) for r in tier_results
                    ]
                all_results.extend(tier_results)
```

### Q-33: `src/probos/tools/oracle_query_tool.py` (base `:223`, `_render`)

SEARCH:
```python
        candidate = f"{out}\n{_cap_entry(_entry_text(envelope, record_reader=record_reader))}\n"
```
REPLACE:
```python
        entry = _cap_entry(_entry_text(envelope, record_reader=record_reader))
        candidate = f"{out}\n{entry}\n"
```

### Q-34: `src/probos/tools/oracle_query_tool.py` (base `:230-231`, `_render`)

SEARCH:
```python
        out = candidate
        rendered += 1
```
REPLACE:
```python
        out = candidate
        rendered += 1
        if entries_out is not None:
            entries_out.append(entry)
```

### Q-35: `src/probos/cognitive/provenance.py` (base `:195-197`, `ProvenanceEnvelope`)

SEARCH:
```python
    tag: ProvenanceTag

    def render(self) -> str:
```
REPLACE:
```python
    tag: ProvenanceTag
    #: AD-1302 S1: the reader a records result was retrieved for, while a claim ledger is held. Not rendered.
    records_reader: tuple[str, str] | None = field(default=None, repr=False, compare=False)

    def render(self) -> str:
```

### Q-36: `src/probos/cognitive/provenance.py` (base `:217-219`, `from_oracle_result`)

SEARCH:
```python
                content_timestamp=entry_write_time(result.source_tier, result.metadata),
            ),
        )
```
REPLACE:
```python
                content_timestamp=entry_write_time(result.source_tier, result.metadata),
            ),
            records_reader=getattr(result, "records_reader", None),  # AD-1302 S1; a test double may have none
        )
```

### Q-37: `src/probos/cognitive/llm_client.py` (base `:27`, import)

SEARCH:
```python
from probos.admission.taxonomy import SEAM_MODEL_CALL
```
REPLACE:
```python
from probos.admission.taxonomy import SEAM_MODEL_CALL
from probos.knowledge.claim_currency import mark_shown  # AD-1302 S1
```

### Q-38: `src/probos/cognitive/llm_client.py` (base `:2387`, `_call_openai`)

SEARCH:
```python
        logger.debug("LLM response (openai): model=%s; parsing completion", model)
```
REPLACE:
```python
        mark_shown(messages)  # AD-1302 S1: the history this endpoint took
        logger.debug("LLM response (openai): model=%s; parsing completion", model)
```

### Q-39: `src/probos/cognitive/llm_client.py` (base `:2498`, `_call_ollama_native`)

SEARCH:
```python
        logger.debug("LLM response (ollama): model=%s; parsing completion", model)
```
REPLACE:
```python
        mark_shown(messages)  # AD-1302 S1: the history Ollama took
        logger.debug("LLM response (ollama): model=%s; parsing completion", model)
```

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1355 (YYYY-MM-DD), AD-1302 slice 1 -- the ship can count how often an agent calls a tool while holding a Ship's Records claim that has since changed, in shadow and off by default.**
- **Gap.** An agent reads a crewmate's record, the author corrects it, and the agent still acts on the old text. Nothing recorded which revision an agent was shown, so nothing could notice.
- **Change.** While `records.claim_currency_shadow_enabled` is on, `handle_intent` holds a ledger for each intent. `OracleService.query_formatted` and the `oracle_query` tool offer it each Ship's Records entry they render (path, revision and the reader it was retrieved for). The model gateway holds an offered claim once a request a model endpoint accepted carried the whole entry. `ToolRegistry.check_and_invoke` compares the held revisions with the store's on disk for that reader, within a budget that bounds the work of one check. It counts `fresh`, `stale`, `regressed`, `changed_same_revision`, `missing`, `withheld`, `unknown`, `not_shown` and `unchecked`, and logs the first finding of each claim (`AD-1302 S1 claim currency` in `probos.log`; the record is named by a digest, never by its path). Nothing is refused, no agent sees anything, no event goes out and nothing is stored. New module `probos.knowledge.claim_currency` and new method `RecordsStore.current_revision`. 20 tests in `tests/test_ad1302_s1_claim_currency.py` (one runs on POSIX only). Contract `prompts/ad-1302-s1-context-claim-currency.md`.
- **Not counted as held, and said so.** An entry dropped, cut or masked on its way to the model (counted as `not_shown`). A correction published at a new path (every `publish_finding` correction), one that deduplication suppresses, records read outside the Oracle (`read_record` and the notebook reads among them), consultations and standalone runs, a correction session's own tools, the archive, and effects that are not tool calls (Ward Room posts and replies).
- **The Captain sees.** Nothing until the switch is turned on, which is the Captain's decision and takes a restart.

```

### Q-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; the entry goes above whatever `### ` heading is first; commit C2)

SEARCH (the ASCII tail of the heading at `:11`; it occurs once, and the heading itself does not change):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1355 -- AD-1302 slice 1: whether a borrowed claim is current is checked by the ship at the point of use (YYYY-MM-DD, #1355)
- **The rule.** A claim an agent was shown is identified by its record's path and store revision, for the reader it was retrieved for, and the ship compares it with the disk when the agent calls a tool. The model is not asked to check: in published trials agents looked at provenance in about one episode in five.
- **What "shown" means.** A request that a model endpoint accepted carried the record's whole rendered entry. Rendering alone is not enough: a prompt budget or a tool-result bound can drop the entry afterwards. An entry that arrives in part counts as not shown, so the figure can be low and is not inflated by text the model never had.
- **The check has a budget.** It runs on the event loop at each tool call, so what one check may read and parse is bounded for any frontmatter, and what is left out is counted as unchecked.
- **Shadow, and off by default.** It counts and logs. As the other measurements of this kind, it is a classified research treatment, and the Captain decides when it runs. Off, nothing is built and nothing is recorded.
- **Not the claim id, not a digest.** A finding's id changes with every correction, and a digest taken at the read would hash the disk, not what the agent was shown. The path and revision are the identity provenance already uses.
- **A withheld record gives no revision.** If the record was reclassified past the reader, the count says withheld and nothing more.
- **Logs carry no words an author chose.** A record is named by a digest of its path, an exception by its type.
- **What it does not settle.** A correction at a new path has no link to what it corrects; an authorized link is slice 2. Telling the agent, and refusing a call, are later slices; the last is the Captain's.
- **Reversal.** Revert the change; nothing is persisted.

```

### Q-K3: `docs/development/roadmap.md` (base `:473`, the AD-1302 row; commit C2)

SEARCH:
```markdown
| Local contract first; AD-1303 owns the federation crossing |
```
REPLACE:
```markdown
| Local contract first; AD-1303 owns the federation crossing; slice 1 (claims in an agent's context, counted in shadow, off by default) is built |
```

## 10. PR body paragraph

> **AD-1302 slice 1 (#1355): the currency of borrowed Ship's Records claims, counted in shadow.** An agent can be shown a crewmate's record, the author can correct it, and the agent still acts on the old text; nothing recorded which revision it was shown. While `records.claim_currency_shadow_enabled` is on, each intent holds a ledger: the Oracle's two renderers offer it each Records entry they render (path, revision and the retrieval's reader), the model gateway holds an entry once a request an endpoint accepted carried it whole, and every tool call compares the held ones with the store on disk, within a work budget, and counts what has changed. Nothing is refused, no agent sees anything, nothing is stored, and no log line carries a path or an exception's text. The switch is off by default and classified as a research treatment: off, no monitor is built and no ledger is held. `ToolRegistry` passes the 500-line review trigger (500 to 506), so its reviewed baseline row gains `lines`. 20 tests, one on POSIX only, including the whole crossing on a booted runtime; 37 mutants each detected. Measured cost of the sink and gateway statements: `<the output of bench.py>`. No dependency changes. This is one slice; the issue stays as it is. Refs #1355.

## 11. What this does not change, and the enrolled population

**Enrolled:** the intent entry (`handle_intent`) x the `query_formatted` and `oracle_query` renderers x the Records tier x the model gateway (both transports of `OpenAICompatibleClient`) x the tool sink.

**Oracle consumer census (T14; 13 hits on `4feda6493`, the same per-file counts as on `1d9ba205`):** `cognitive_agent.py` 2 (`:12400` enrolled; `:12432` the graph-only call, which shows no record), `sub_tasks/query.py` 2 (`:274` enrolled; `:346` `query_refs`, unknown), `tools/oracle_query_tool.py` 1 (`:397`, enrolled), `provenance.py` 2 (`:222`, `:233`: the tool's path), and unknown or not an agent's context: `agents/introspect.py:846`, `organizer_agents.py:200`, `crew_executor.py:1812`, `dm_targeted_lookup.py:214`, `commands_knowledge.py:91` (the Captain's shell), `routers/system.py:747` (API).

**Unknown, not counted:**
- **Records reads outside the Oracle:** `read_record` (`tools/read_record_tool.py:314`, D13), the proactive notebook reads and search (`proactive.py:2980`, `:3037`, `:3064`, `:4103`), the diagnostic context (`diagnostic_context.py:414`), the DM lookup's search, the game history (`recreation/history.py:198`) and the violin practice record (`skills/violin/practice_record.py:547`, `:580`).
- **A correction session's projected registry** (`crew_verifier.py:465`): it receives `set_admission` (`:1254`), not `set_claim_currency`. Its source-backed tools go through the ship's registry (`:600`) and are counted there.
- **Tool calls outside an intent** count `no_ledger`: the visible measure of that gap.
- **Effects that are not tool calls**, the archive tier, corrections at a new path and corrections deduplication suppresses.

**Counted, and not as held (undercounts of what a model read):**
- `not_shown`: an entry a prompt budget or a tool-result bound dropped, one cut, masked or rewritten on the way so that its whole text is not in the request, one a summary replaced, and one whose only request failed or was answered from the gateway's cache. After a failed attempt, a fallback attempt that an endpoint accepts holds the entry.
- `unchecked`: a held claim past the check cap or the work budget.
- `MockLLMClient` posts nothing, so under it every offer stays `not_shown`.

**Not changed:** AD-1302's stored-derivation reassessment; AD-550; the content or rendering of any context; tool permission and refusal; AD-1346's service, tickets and censuses; `EventType`; episodic memory; federation (AD-1303: with it off or on, only this ship's own store is read); `config/system.yaml`; `entry_fingerprint`; AD-1337's maskers.

**Follow-ups, in order (each its own slice of #1355):**
1. **Enrol `read_record`:** offer the entry it renders, with its canonical path, its revision and the reader it used. The gateway needs no change. One product file.
2. **S2, authorized supersession:** a `supersedes: <path>` link written by the original author or the Captain, validated, that bypasses AD-550 against its target.
3. **S3, a notice to the agent** in the tool result. It builds only after the shadow figures show a rate worth it, and the orchestrator reports it to the Captain before the live crew sees it.
4. **Enforcement** through AD-1346's admission decision. It needs a consequential-tool classification (P10). **Captain.**

## 12. Tracking

`PROGRESS.md` (Q-K1), `DECISIONS.md` (Q-K2), the roadmap row (Q-K3); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. Both entries start with `#1355`, so `scripts/gen_ad_ledger.py` reads neither as an entry head. The planning entry `### AD-1302 (2026-09-07)` (`DECISIONS.md:13887`) is not edited. After the merge the orchestrator comments on #1355 with the slice, its population and the measurement, and asks the Captain when to turn it on; the issue stays as it is.

## 13. Acceptance criteria

- [ ] Q-1 to Q-39 applied, each SEARCH matched once; both generated diffs hold exactly what section 5 names.
- [ ] The new file collects 20 nodes: 19 passed and 1 skipped on Windows, 20 passed on Linux CI. F1 and F2 green; both `--check` scripts pass.
- [ ] The crossing (T11): intent entry -> real Oracle render -> real gateway request -> real correction -> real tool sink -> `stale` counted once and logged once, with the tool's answer unchanged.
- [ ] Every row of section 6.2 gives its expected red set; the campaign recorded.
- [ ] The measurement's output recorded, within both limits.
- [ ] `git diff` of `architecture-baseline.yaml` is one added line; no other file under `src/`, `scripts/`, `tests/` or `config/` changed.
- [ ] F3 green; `DECISIONS.md` after C2 is the base with one entry inserted.
- [ ] The one full canonical broad gate is green on the reviewed tree.
- [ ] All added text ASCII; the text rules of the header hold.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Engineering principles checklist.** Single responsibility: the store answers what is on disk and the budget bounds it, the ledger holds what was shown, the monitor compares. Dependency inversion: the monitor takes the store, the registry takes the monitor, neither sees the runtime. Demeter: no private attribute is read across a module. DRY: `record_is_readable`, `split_frontmatter` and `_parse_document` are reused, not copied; the reader is carried, not looked up again. Exceptions: log-and-degrade at each observing seam, by type, first at WARNING at the sink; `current_revision` turns a failed read into a counted answer. Configuration: one Pydantic field, off, described, classified. Tests: happy, failure, boundary (caps, revision range, empty), order-independent, no shared mutable state; the tests patch `_handle_admitted_intent` and `_safe_path`, as `test_ad1346_admission_ticket_issue.py:480` does, and import two helpers of that file.

**Counts for the build script:** 42 `Q-` headings in document order (Q-1 to Q-39, Q-K1 to Q-K3): 40 SEARCH/REPLACE blocks and 2 new files (Q-5, Q-29). Blocks per file: `config_models/knowledge.py` 1, `records_store.py` 3, `oracle_service.py` 6, `oracle_query_tool.py` 5, `provenance.py` 2, `llm_client.py` 3, `tools/registry.py` 5, `cognitive_agent.py` 2, `runtime.py` 4, `architecture-baseline.yaml` 1, `config-profiles.yaml` 2, the three existing test files 1 each, `PROGRESS.md` 1, `DECISIONS.md` 1, `roadmap.md` 1. Generated by script: 2 files in C1, 2 in C2. Paths per commit: C0 1; C1 18; C2 5. Placeholders: the date in C2 (2). Test functions 20; mutants 37; commits 3; scripts outside the repository 1 (`bench.py`).

## 14. Verified Against Codebase (2026-12-23; main `4feda6493`, tree `2aa04b26c`, this worktree)

```
git log --oneline 1d9ba205..HEAD -- <path>                      what moved, by file
  config_models/knowledge.py     two BF comments and BeliefRevisionConfig; RecordsConfig's fields unchanged
  records_store.py               BF-1015 S2 snippet constants, AD-1426 preview_confidence_change, BF-1092; no anchor text changed
  oracle_service.py              BF-1015 S2 (#1904): _semantic_hit_body, the cut notice in query_formatted; Q-8's lines unchanged
  oracle_query_tool.py           BF-1015 S1/S2: path line, cut notice, _render(record_reader=...): Q-10 re-cut
  tools/registry.py              88c0fffe5 (#2143, BF-1066): two comment lines: the class is 500 lines, was 498
  cognitive_agent.py             28 commits; handle_intent's end unchanged (:8478-8482)
  runtime.py                     24 commits; Q-20 to Q-23 re-cut on their current neighbours
  claims.py, provo.py, publish_finding_tool.py, provenance.py, context_manifest.py, crew_verifier.py, admission/   no change (git diff --stat)
  tests                          EXPECTED_DUMPS unchanged for RecordsConfig; field_definitions 1878 -> 1925; ad1152 many pops added;
                                 ad1346 issue/sinks/service/seams and ad1343 inventory: no commit in the range

src/probos/config_models/knowledge.py:319,355-360   RecordsConfig; semantic_index_enabled; Field imported at :12 (Q-1)
src/probos/knowledge/records_store.py:13-14         imports; no dataclasses import (Q-2)
records_store.py:153-228                            record_is_readable; _jaccard_similarity follows (Q-3)
records_store.py:826-849,885                        write_entry: no revision key at first, existing_rev + 1 after; the write is synchronous
records_store.py:1573-1588                          entry_fingerprint, list_entries (Q-4)
records_store.py:1707-1731                          publish: status and updated only
records_store.py:1914-1938                          _parse_document (async-free), _safe_path raises ValueError
src/probos/knowledge/semantic.py:447                json.dumps(frontmatter or {}, default=str)  (D5a)
src/probos/cognitive/oracle_service.py:22           import (Q-6); :843-891 query_formatted's end (Q-7, Q-8); :560-617 the reader rule
oracle_service.py:42-53,444-460                     OracleResult's fields in order; the constructor's keywords
src/probos/tools/oracle_query_tool.py:48,336-348,430   Q-9, Q-10, Q-11; :73 _MAX_RESULTS 8; :81 _K_PER_TIER 3
src/probos/tools/registry.py:16-19,31-39,108-109,143-147,417-420,584   Q-12 to Q-16; the class's last line
src/probos/cognitive/cognitive_agent.py:24,8458-8484   Q-18, Q-19
src/probos/runtime.py:160,213-215,556,1273,2257-2259,3119,3168,3522-3525   Q-20 to Q-23; the public records_store and oracle
docs/development/architecture-baseline.yaml:994-1000   the ToolRegistry row, triggers [methods] (Q-17)
docs/development/config-profiles.yaml:14-25,758-813    the census; three research-treatment rows; the last row before ci_divergences
docs/development/config-facade-baseline.yaml:50-56,3124   1923, 1925, the digest, the field's neighbour
docs/development/config-reference.md:678            the row's neighbour
scripts/check_config_profiles.py:148-174,718-725    default_false_flags; an unclassified new flag fails
scripts/run_test_gate.py:1328-1347                  the preflight runs the five checks
tests/test_ad1270e2f_knowledge_models.py:212-243,477   Q-24; the bound count is untouched
tests/test_ad1270e1_config_facade.py:1606-1607      Q-25
tests/test_ad1152_agentic_correlation.py:362-368,430-437   Q-26; the pop rule
tests/test_ad1346_admission_ticket_issue.py:182-208,551-592   _config, _certified_crew; I10; I11
tests/test_ad1343_stop_seam_inventory.py:110-123    the order at both sinks
tests/test_layer_boundaries.py:45-57,92             cognitive may import knowledge
git show f5abd907c                                  AD-1393 S3a: the shape of a default-off shadow flag's five config edits
DECISIONS.md:11,13887; PROGRESS.md:1; roadmap.md:473   tracker anchors
.github/agents/orchestrator.agent.md:176,181,196    Broad-gate currency; Selected gate status: not in effect; Gate workers
gh issue view 1355                                  three comments: the Captain's decision (2026-11-02), the re-verification, the claim (2026-12-23)

Added in review round 1's revision (HEAD 4feda6493):
src/probos/cognitive/oracle_service.py:18-19,41-53,733-745,844-891   Q-30 to Q-32; the reader is looked up once, in Tier 2
src/probos/cognitive/provenance.py:186-219          ProvenanceEnvelope and its one builder (Q-35, Q-36)
src/probos/cognitive/llm_client.py:23-27,1462-1495,1693-1720,1840-1844,1997-2017   imports; complete; the attempt; the cache takes no `messages` request
llm_client.py:2321-2333,2383-2387,2470-2498         the messages each transport posts, and the reply it accepts (Q-38, Q-39)
src/probos/tools/oracle_query_tool.py:207-236       _render: the capped entry and the loop's break (Q-11, Q-33, Q-34)
src/probos/utils/frontmatter.py:26-56,90-106        split_frontmatter; the load reads the events, then loads with SafeLoader
records_store.py:17,21,337-351                      yaml and split_frontmatter are imported; _load_document
cognitive_agent.py:11313-11328,11446-11457,11623-11635   the oracle section in both prompts; the budget that drops it
src/probos/cognitive/swe_harness/agentic_loop.py:212-233   truncate_tool_output
tests/test_ad1346_admission_ticket_sinks.py:510-542   SK7, SK8: the gateway's admission check stays first in complete
```

## 15. Absence Verified (2026-12-23)

```
AV1  CLAIM: no S1 name exists in the tree outside this file
     RUN:   grep -rnE "claim_currency|ClaimCurrency|claim_ledger|ContextClaimLedger|current_revision|RecordRevision|parse_record_revision|record_updated_text|note_shown|test_ad1302" src tests scripts docs PROGRESS.md DECISIONS.md
            and, for this revision, grep -rnE "offer_claims|mark_shown|RevisionBudget|records_reader\b|entries_out|over_budget|not_shown" src tests scripts
     FOUND: none; the second finds only longer or unrelated names (`_resolve_records_reader`, `over_budget_threshold`, test names)
     HOLDS: yes
AV2  CLAIM: nothing records which Records revisions an agent was shown
     RUN:   git diff 1d9ba205 HEAD on oracle_service.py and oracle_query_tool.py; git diff --stat on context_manifest.py and provenance.py
     FOUND: BF-1015 adds a path line and a body length, no revision; the other two are unchanged
     HOLDS: yes
AV3  CLAIM: the 13 Oracle call sites are all of them
     RUN:   Grep "oracle\w*\.(query|query_formatted|query_refs)\(|query_with_provenance\(" over src/probos/**/*.py
     FOUND: the 13 lines of section 11
     HOLDS: for that pattern; T14 freezes it. A call through another variable name is not seen
AV4  CLAIM: no frozen method hash covers a method this slice edits
     RUN:   grep -rnE "\"(ToolRegistry|CognitiveAgent|OracleService|OracleQueryTool|RecordsStore|ProbOSRuntime)\"" tests scripts
     FOUND: name lookups only (codebase index, census helpers); no hash table
     HOLDS: yes
AV5  CLAIM: no source-scan test pins an edited line
     RUN:   grep -rnE "getsource\((ToolRegistry|CognitiveAgent|OracleService|...)" tests; grep for the edited files' names in tests and scripts
     FOUND: scans of ProbOSRuntime.start (ad521, ad566d, ad566e, ad722b_5a, ad731a_1c, bf908, issue1419) and of other CognitiveAgent methods;
            ad590 scans oracle_service.py for composite_score_floor; the seam and effect censuses name callees this slice does not add
     HOLDS: as far as read (the start() scans were found by name, not each opened); the broad gate is the backstop
AV6  CLAIM: AD-1337 has no log filter that would mask a path
     RUN:   Grep "logging\.Filter|addFilter" in security/secret_masking.py; grep for its importers in src
     FOUND: none; the importers mask tool results, route text and MCP replies
     HOLDS: yes, hence D9
AV7  CLAIM: there is no written general rule "new behaviour is default off"
     RUN:   Grep "default[- ]off|off by default" in .github; Grep "default" in engineering-principles.md
     FOUND: none; the rule is the practice of every shadow flag since November plus the profile check
     HOLDS: yes; D10 rests on those two, not on a quoted rule
AV8  CLAIM: every Records read outside the Oracle that can feed an agent is named in section 11
     RUN:   grep -rnE "\.read_entry\(|records\w*\.search\(|_store\.search\(" src/probos
     FOUND: section 11's list, plus dreaming, archive promotion, backlinks, the retraction rule, gaps and the routers, which render nothing into an agent's context
     HOLDS: by their module, not traced one by one
AV9  CLAIM: tools.registry -> knowledge.claim_currency adds no import cycle
     RUN:   grep of the top-level imports of knowledge/__init__, backfill, edges, edge_classification, rejection_cache, store, records_store,
            cognitive/__init__ (empty), provenance, execution/__init__, isolation, workspace, admission.seam, admission.service, mesh.routing; and of every importer of tools.registry
     FOUND: tools.registry is imported at module level by agentic_dispatch, crew_verifier and skill_tool_resolver only; none is in the chain
     HOLDS: as far as read (config.py's model modules and identity_service were not followed); F1's collection proves it, and a cycle is a hard stop
AV10 CLAIM: a new defaulted field on OracleResult or ProvenanceEnvelope changes no serialised shape
     RUN:   Grep for "asdict|fields(" near both names, and for "ProvenanceEnvelope(" and "OracleResult(", over src and tests
     FOUND: no asdict or fields call on either; the constructors pass fields by position up to `provenance` or by keyword
     HOLDS: for those patterns; the new fields are last, compare=False and repr=False
AV11 CLAIM: every model request of the ship's client passes one of the two marked transports
     RUN:   Grep "BaseLLMClient)|OpenAICompatibleClient)" over src/probos; Grep "chat/completions|api/chat" in llm_client.py
     FOUND: OpenAICompatibleClient and MockLLMClient; the two posts of Q-38 and Q-39, and the two of the connectivity probe (:1349, :1363),
            which carries no agent's context
     HOLDS: yes; a tool that calls a model by its own route is not seen
AV12 CLAIM: llm_client -> knowledge.claim_currency adds no import cycle
     RUN:   Grep "^(from|import) .*llm_client" over src/probos
     FOUND: __main__, the decomposer, tier_policy, verifier_independence, provider_setup and runtime; none is in the chain of AV9
     HOLDS: as far as read; F1's collection proves it, and a cycle is a hard stop
```

**Not verified (no execution while revising):** that the nodes pass and the mutants give section 6's cells; the two generated diffs; the census counts of Q-27 (taken from the last entry plus one); the cost of the sink and of the gateway's search with the budget of D6a, whose figures come from arithmetic on round 1's measurements; the installed Python version (the read was denied), so whether `is_file` and `resolve` raise on it is stated by class in D14 and both answers are accepted; whether the vessel runs with `semantic_index_enabled` on; the earlier contract's external sources, which were not fetched again.

## 16. Prior Art and Blind Spots

**Internal.** P4's identity is adopted. The honest population as a test census follows `effect_coverage_report`. The default-off, classified shadow follows AD-1393 S3a (`f5abd907c`) and AD-1428 S1. BF-1015 S1's Linux CI repair (`e2be2b690`) is the source of T15. BF-950's `is_stale` measures the **age** of content, not its currency; not reused. `docs/research/reference-projects.md` checked against 2026-12-23: nothing on this subject is overdue.

**External (from 2026-11-02; not fetched again, since no design decision depends on newer work).**
- arXiv [2608.25553](https://arxiv.org/pdf/2608.25553): agents checked provenance in about one episode in five; the authors ask for supersession signals separate from relevance. **Absorbed:** the rationale.
- arXiv [2607.23929](https://arxiv.org/pdf/2607.23929) MemTX (abstract): gates irreversible tool calls on in-flight belief. **Adapted:** the effect-point check, in shadow first.
- arXiv [2605.06527](https://arxiv.org/html/2605.06527) STALE: the best model scores about 55.2%. **Absorbed** as rationale.
- arXiv [2606.24535](https://arxiv.org/pdf/2606.24535) Governed Shared Memory (summaries): a near-duplicate gate rejected contradictory writes before the detector saw them: B1.
- arXiv [2609.02127](https://arxiv.org/pdf/2609.02127) (summary): supersession keeps the historical trace. **Absorbed:** D11.
- Atomix, arXiv [2602.14849](https://arxiv.org/pdf/2602.14849) (summary): effects held until they settle. **Considered, deferred** to AD-1301.

**Blind spots.**
- **B1.** AD-550 suppresses a small correction within 72 hours, so it makes no revision and S1 cannot see it. S2 owns it.
- **B2.** `publish_finding` corrections land at a new path (P2).
- **B3.** Index lag: a result served at an older revision checks `stale` with no write after the read. That is right: the context holds old text.
- **B4.** A revision can regress (`write_entry`'s exception path, `records_store.py:859-860`); counted apart, never as `stale`.
- **B5.** Two concurrent `write_entry` calls can both write N+1. S1 inherits it.
- **B6.** The most common effect, a Ward Room post or a reply, is not a tool call. The enforcement slice must name it.
- **B7.** A record narrowed after it was shown is `withheld`; no revision is given.
- **B8.** The count is an upper bound on harm: a stale claim may not have influenced the call, and after a second read the older claim stays. S3's notice must not tell an agent to re-read what it has re-read. It is also an undercount of reads (section 11). Report both with the figure.
- **B9.** The reads run on the event loop, within D6a's budget per tool call; none with no held claim, none when off. The budget bounds text and YAML events, not time: a slow disk is not bounded. If a check holds the loop past `system.loop_stall_warn_seconds`, the sampler (`runtime.py:3998-4006`) names `current_revision`; the remedy is a smaller budget.
- **B11.** A high `unchecked` or `not_shown` share means the figure says little about that population. Report both shares with the `stale` count.
- **B10.** Off by default, S1 is inert until the Captain turns it on. Section 12 makes that question a step of the item.

## 17. Changes in the 2026-12-23 revision

The two earlier `Revised by` lines cite the section 15 of their own revisions; that text is in git history (`git log -- prompts/ad-1302-s1-context-claim-currency.md`).

1. **Form:** section 7's Builder steps are Q-1 to Q-29 with the whole test file; the two generated config files are script steps. No Builder is needed.
2. **D10, D10a:** the switch is off by default, classified, and off holds no ledger (was: on, and the ledger recorded while off).
3. **D9:** no path, no exception text in any log line (was: the path in the INFO line and `exc_info` tracebacks).
4. **D5a:** `str(value)` for a loaded timestamp (was `isoformat()`, which would have miscounted on the semantic path).
5. **D13:** `read_record`, new since November, declared unknown and made the first follow-up.
6. **D14, T15:** POSIX-only raises, with stand-ins and real cases.
7. **Smaller:** the ledger no longer keeps the author or a clock time (nothing read them); the monitor's constructor check and the runtime's try/except around it are gone (neither could act); the measurement has a script and two limits.
8. **Mutants:** 14 rows kept, 8 added. Tests: T1 to T14 kept, T15 added.

This list describes the first candidate; section 18 says what review round 1 changed since.

## 18. Changes in review round 1's revision (2026-12-23)

Round 1 (`review-ad1302s1-r1.report.md`, candidate tree `ef1a78d7302149924d6722c865a75a06a47e7c11`) was NOT READY. All four findings are repaired in the candidate; none is deferred.

1. **R1 (P2, ordinary), D6a:** one `RevisionBudget` bounds what a sink check reads and parses; the rest is `unchecked`. D8a stands: nothing is awaited. Q-3, Q-4, Q-5; T19; CC-30 to CC-34.
2. **R2 (P2, ordinary), D4b:** a renderer offers, and the model gateway holds what an accepted request carried whole; the rest is `not_shown`. Q-5, Q-7 to Q-11, Q-33, Q-34, Q-37 to Q-39; T6, T7, T11, T18; CC-23 to CC-26, CC-28, CC-35 to CC-37.
3. **R3 (P2, ordinary), D4a:** the reader travels with the result; no renderer looks it up. Q-8, Q-10, Q-30 to Q-32, Q-35, Q-36; T17; CC-27, CC-28.
4. **R4 (P2, injected only, not a regression), D3a:** repaired now, since the convergence rule allows it to wait but the function changes anyway and the repair is one nested `try`. Q-5; T16; CC-29.
5. **Unchanged:** the config field, the architecture baseline row, the two facade counts, the reference row and the profile census.

## 19. Changes in review round 2's revision (2026-12-23)

Round 2 (`review-ad1302s1-r2.report.md`, candidate tree `fd0a4cc641449d90ad7866dba0a79fd8d911d99c`) held R2, R3 and R4 repaired and R1 repaired in part. Its one finding is repaired here.

1. **F1 (P2, ordinary, not a regression), D6a:** a read that failed was not charged, so the check's budget did not bound the claims after it. Now a read that fails once the file is open spends the file text that was left. Q-4, Q-29; T20; CC-38, CC-39; CC-1 and CC-33 gain T20.
2. **The other exits of `current_revision`, by reading:** before the open (a refused path, `resolve`, `is_file`, `open` itself) nothing is read, and the claim cap bounds them. After an admitted read, the text and the block are charged before the first YAML event and each event as it is read, so a parse or a load that raises, `ValueError` included, was charged already.
3. **Unchanged:** the list of section 18's item 5, the measurement and its limits.
