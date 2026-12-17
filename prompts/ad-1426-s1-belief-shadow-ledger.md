# AD-1426 S1 (#2074): each AD-554 notebook divergence is written to a shadow ledger as the change `contradict_entry` would make, and nothing is applied

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-16
**Status:** ready to apply. **Owning issue:** #2074 (AD-1426), a slice of epic #2073 (AD-1425). The PR refers to it with `Refs #2074`; S2 to S4 remain, so the issue stays open after this PR (section 12).
**Base:** origin/main `6e55ff9fc2166ce22636b9b40603189726cec268` (2026-12-16, the merge of PR #2172). Every line anchor below is from that tree. The orchestrator re-verifies every SEARCH at the real base before applying.
**Number:** AD-1426, the Captain's allocation in the title of #2074. No other number. (`scripts/ad_ceiling.py` on this tree: ceiling AD-1431 from GitHub issue titles, next AD-1432; nothing is allocated here.)
**Kind and severity:** new capability, shadow-only. With the flag off (the default) the vessel is unchanged; armed, it writes rows and changes no confidence, recall weight or trust value.
**License posture:** no new dependency; SQLite through the existing `ConnectionFactory`; all code is ProbOS's own.
**Dependencies:** none unmerged.
**Estimated size:** about 390 production and data lines (two new modules about 285; edits about 105) and about 330 test lines in one new file, plus two regenerated documents (`docs/development/config-reference.md`, `docs/development/config-facade-baseline.yaml`) and the ledger pair. This is above the 600-line guide; section 3 says why the slice is not split.
**Estimated tests:** 16 collected in one new file; one census row and two counts in the AD-1346 store census (no new case there); none removed.
**Line endings:** every edited tracked file is `i/lf w/crlf` (`git ls-files --eol`, 15 files listed in section 16); match after normalising. All new text is ASCII.
**Scope:** S1 only: the flag, the store, the recorder, the AD-554 trigger, the confidence preview. One review round, one gate.

## Slices of #2074 (decided here)

| Slice | Content | Size (changed lines, estimated) | Depends on | Acceptance lines it meets |
|---|---|---|---|---|
| **S1 (this contract)** | `belief_revision` settings; `BeliefShadowStore` (`belief_shadow.db`); `BeliefShadowRecorder.record_divergence`; `ConfidenceTracker.preview_*` and `RecordsStore.preview_confidence_change`; the proactive notebook path records each AD-554 divergence; reset tier 2; declaration, census, profile row | ~390 code and data + ~330 tests | none | A1 for its surface; A2 for AD-554; A4 for AD-554 |
| **S2** | AD-403: `record_episode_contradictions` (one row per distinct `(older, newer)` pair, hook `episode.mark_contradicted`, holder = `Contradiction.agent_id`); the episode link: a new `EpisodicMemory.link_contradiction(older_id, newer_id) -> bool` that reads the older episode, applies `mark_contradicted` and writes only `contradicted_by_json` through `update_episode_metadata`; `DreamAdapter.on_contradictions` keeps its log line and returns the recorder's coroutine when a recorder is attached; `dreaming.py:526-530` awaits an awaitable result | ~170 code + ~280 tests | S1 | A1, A2 and A4 for AD-403; design point 3 (episode links) |
| **S3** | AD-583f: `record_observable_mismatch` called from `check_and_trace_echo` (`ward_room/_helpers.py:157-180`) through a late-bound recorder on the two Ward Room services that call it | ~120 code + ~220 tests | S1 | A1, A2 and A4 for AD-583f. After S3, A2 and A4 are met for all three triggers |
| **S4** | The corroboration tool (section 1, "S4") | ~230 code + ~300 tests | S1 | A1 for its surface; A3 |

Acceptance lines of #2074: **A1** flag off is byte-identical; **A2** shadow mode records every would-be change with its trigger and evidence ids; **A3** the agent tool returns corroboration status and holders, never content, with a test; **A4** no agent gains or loses trust for flagging a peer's contradiction, with a test. #2074 is complete only when S1 to S4 have merged. Design point 4 of #2074 (apply after a trial) is a separate, later AD behind its own flag (`belief_revision.apply_enabled` would require `enabled`); none of S1 to S4 builds it.

Order: S1, then S2 and S3 in either order, then S4 (S4 needs only S1 and may be built after it at any time). S2 to S4 are each their own contract, drafted against the tree S1 merges into; they are not written now because their SEARCH anchors move with S1.

## 1. Interface (named first)

**S1, built here.**

| Item | Value |
|---|---|
| Settings | `SystemConfig.belief_revision: BeliefRevisionConfig` (`config_models/knowledge.py`, re-exported by `probos.config` and `probos.config_models`): `enabled: bool = False`, `shadow_retention_days: int = 90` (`ge=1`) |
| Store owner | `probos.cognitive.belief_shadow_store.BeliefShadowStore` (new), file `belief_shadow.db` under the data directory, declared as `cognitive.belief-shadow` |
| Recorder | `probos.cognitive.belief_shadow.BeliefShadowRecorder` (new) and `build_belief_shadow(config, *, data_dir, records_store) -> BeliefShadowRecorder \| None` |
| Built at | `ProbOSRuntime.start` (`runtime.py:2834`), right after `self._social_verification = cog.social_verification` (`:3143`), as `self.belief_shadow` |
| Handed to | the proactive loop by `finalize_startup` (`startup/finalize.py:4741-4743`), before `proactive_loop.start()`, through the new `ProactiveCognitiveLoop.set_belief_shadow` |
| Stopped by | nothing: the store holds no connection between calls, so `shutdown()` gains no step and the rollback census (`tests/test_issue1419_failed_start_rollback.py`) no row |
| Reset | tier 2 removes `belief_shadow.db`; tier 1 keeps it |

| New member | Contract |
|---|---|
| `ConfidenceTracker.preview_confirm(entry_path) -> float`, `preview_contradict(entry_path) -> float` | What `confirm` / `contradict` would return; change nothing, create no entry. `confirm` and `contradict` now assign these values, so the two cannot drift |
| `ConfidenceTracker.would_auto_supersede(confidence) -> bool` | `enabled and confidence < auto_supersede_threshold`; `auto_supersede_check` now uses it |
| `RecordsStore.preview_confidence_change(entry_path, *, contradict) -> tuple[float, float, bool] \| None` | `(current, after one call, after < threshold)`; None without a tracker (the case in which `confirm_entry` and `contradict_entry` return None) |
| `BeliefShadowStore(*, db_path, retention_days, connection_factory=None, wall_fn=time.time)` | `start() -> bool`, `append(rows) -> int`, `read() -> list[BeliefShadowRow]`, `ready` |
| `BeliefShadowRecorder(*, store, records_store, wall_fn=time.time)` | `record_divergence(conv_result, *, anchor_path, anchor_holder) -> int`; raises no `Exception` |
| `ProactiveCognitiveLoop.set_belief_shadow(recorder \| None)` | Attaches the recorder; None (the constructor's value) leaves the loop as before |

**The shadow row** (`belief_shadow_event`, one per would-be change):

| Column | S1 value for an AD-554 divergence |
|---|---|
| `recorded_wall` | wall time of the recording |
| `trigger_kind` | `ad554_divergence` (the CHECK also admits `ad583f_observable_mismatch` and `ad403_episode_contradiction` for S2 and S3, so they need no migration) |
| `hook` | `records.contradict_entry` |
| `target_kind`, `target_id` | `record`, the notebook path whose confidence the hook would lower |
| `holder` | the callsign that authored that notebook (S2 will write the agent id of an episode) |
| `confidence_before`, `confidence_would_be`, `would_auto_supersede` | from `RecordsStore.preview_confidence_change(target, contradict=True)`; NULL when no tracker is bound |
| `evidence_ids` | JSON list: the other notebook's path |
| `detail` | JSON object: `topic`, `pair_similarity`. Never content |

A divergence names neither side as wrong, so each divergent pair gives two rows: the new notebook contradicted by the peer's, and the peer's by the new one. Each row's figures are one call's, on the tracker as it stands; the trial sums rows when it reads them.

**S2 to S4, named so S1 carries their inputs.**
- **S2** uses `TRIGGER_AD403_CONTRADICTION`, `BeliefShadowRow`, `BeliefShadowStore.append`, and `runtime.belief_shadow`. The pair identity is `Contradiction.id` = `contradiction:{older}:{newer}` (`cognitive/contradiction_detector.py:32-34`); one pair can yield several `Contradiction`s, one per shared `(intent, agent)` key (`:100-123`), so S2 writes one row and one link per distinct id. The older episode is the one contradicted (the detector's docstring, `:1-6`: contradictions indicate stale memories). The link is metadata-only (`update_episode_metadata`, `episodic.py:2494-2523`, no `documents=`, no re-embed); `contradicted_by` is not in `compute_episode_hash` (`episodic.py:1094-1105`). Recall does not read `contradicted_by` (section 17, A6), and the recall confidence weight reads `episode.confidence` (`episodic.py:3470-3472`), which S2 never writes; S2's test pins identical recall order and scores before and after a link. The link is written under the same flag because it is a link, not a weight.
- **S3** has one open design point, to be decided in its contract: an AD-583f mismatch concerns Ward Room posts (`ward_room/_helpers.py:143-170`), and neither AD-444 hook (Records paths) nor `mark_contradicted` (episode ids) takes a post id. If the post's own episode id is derivable (BF-963, `cognitive/social_verification.py:76-82`, `_owner_keys`), the hook is `episode.mark_contradicted` with the post episode as target; otherwise the row records hook `none`, target the post id and evidence the provider name. Either way S3 needs no schema change.
- **S4** is the corroboration tool: `tools/corroboration_tool.py`, modelled on `tools/drill_query_tool.py` (`TOOL_ID` `:36`, `register_drill_query_tool` `:365`), registered beside it in `ProbOSRuntime.start` (`runtime.py:3816-3818`) only while `belief_revision.enabled` is true, listed in `_GATED_TOOL_IDS` (`cognitive/agentic_dispatch.py:152-159`), offered like `drill_query` (`:3703-3712`, `:3833`), read-only in `cognitive/agent_mode.py:80` and `tools/effect_tiers.py:31-37`. Grant: the six crew departments, ensign upward, as `drill_query`. It calls `SocialVerificationService.check_corroboration` (`social_verification.py:337`; the service is built at `startup/cognitive_services.py:741-747` and held as `runtime._social_verification`, `runtime.py:3143`) once, and renders through a pure formatter extracted from `get_verification_context` (`:701-732`), which then calls it too. It returns `is_corroborated`, `corroboration_score`, `corroborating_agent_count`, `independent_anchor_count`, `cascade_risk`, the holders and their departments. A holder is a callsign: `matching_agents` holds `ep.agent_ids` values (`:405-407`), which are agent ids despite the field comment at `:39`, so S4 resolves each id to its callsign through the registry. Returning who holds corroboration and where is what AD-567f permits (`:317-325`, "agents learn WHETHER corroborating evidence exists and WHO has it, but never see other agents' episode content"; `SocialVerificationConfig.expose_episode_content` is False, `config_models/knowledge.py:421`). It never returns episode content, episode ids or `anchor_summary` (its `provenance_validation.ancestry_details` carries episode ids, `:66-69`, `:488`). Its test plants a sentinel string in peers' episode `user_input` and `reflection` and asserts that the serialised tool output holds neither the sentinel nor any episode id.

## 2. Problem

| Item | Evidence (main `6e55ff9f`) | Defect |
|---|---|---|
| The AD-444 hooks have no caller | `knowledge/records_store.py:936-946` (`confirm_entry`, `contradict_entry`); section 17, A1 | A detected contradiction never weights the belief |
| The tracker is in memory and only seeded | `startup/dreaming.py:96-100`, `:227-228`; `records_store.py:892-893` (`initialize_entry` on write); `knowledge/confidence_tracker.py:22-27` | Every tracked entry holds `default_confidence` (0.5) until a hook runs |
| AD-554 divergence reaches the Bridge only | `proactive.py:3594-3622`: event, Bridge alert, quality metric, log line | Neither notebook's confidence is touched |
| The one AD-554 producer | `proactive.py:3515` is the only call of `check_cross_agent_convergence` in `src` (section 17, A2) | One call site to instrument |
| What a divergence carries | `records_store.py:1393-1414` (each match: `callsign`, `department`, `topic_slug`, `similarity`, `path`, `content`, `frontmatter`), `:1503-1510` (`divergence_matches` with `content` removed, `frontmatter` kept) | The evidence ids exist: each match's `path`; the anchor's path is what `write_notebook` returns (`:1053`, `proactive.py:3485`, today discarded) |
| A penalty from a heuristic could lower a correct minority view | `docs/research/crew-belief-consistency.md` section 11, rank 1 ("Make it shadow-first") and section 3 ("five agents retracted correct figures") | So S1 records and applies nothing |

## 3. Solution

- **Flag.** `belief_revision.enabled`, default False. Off: `build_belief_shadow` returns None before it builds anything, the loop's recorder stays None, and the one new branch in the notebook path is skipped. No file is created.
- **Store.** `BeliefShadowStore` opens a connection through the `ConnectionFactory` for each call and closes it before returning.
  - `start()` reads `PRAGMA user_version` before any write; it refuses (False, logged) another version, or a version-0 file that already holds a schema object; it creates the schema and sets the version in one transaction.
  - `append()` inserts its rows and deletes rows older than `shadow_retention_days`, in one transaction. No UPDATE. It never raises.
- **Recorder.** `record_divergence` turns one scan result into rows (both directions per pair), reads the would-be figures through `RecordsStore.preview_confidence_change`, and appends them. It raises nothing.
- **Preview.** `ConfidenceTracker.preview_confirm`/`preview_contradict` compute the next value from `get_confidence` (which creates no entry); `confirm`/`contradict` assign those values, so the preview is the hook's own arithmetic.
- **Wiring.** The runtime builds the recorder after the records store is set (`runtime.py:3117`, `:3143`); `finalize_startup` hands it to the loop before the loop starts; the loop records first in the divergence branch, so a failure later in that branch (the Bridge alert) cannot drop the row. The recorder catches every `Exception`, so the branch's event, alert, metric and log line run as before.
- **Trust.** Nothing in this change calls a trust method. The recorder holds no trust network. Section 7 tests this statically and on the real path.

Why S1 is not split at the store (the 600-line guide): a store merged without its producer would arm a ledger nothing writes to, and its seam test (proactive path to stored row) needs both halves in one candidate. Production lines are about 390; the overage is test lines.

Heavier designs rejected:
- **An event-log category** (`substrate/event_log.py:624`, no schema change): the log's default retention is 7 days and its 100,000-row cap is shared with every event (`config_models/core.py:148`, `event_log.py:1337`), so trial rows would be pruned before a trial ends.
- **A table in `admission_shadow.db`** (`admission/storage_declarations.py:16-56`): another owner's file and lifecycle.
- **Subscribing to `DivergenceDetectedEvent`**: the event carries agents, departments, topic and similarity (`proactive.py:3598-3603`) but no paths, so no evidence ids; adding paths changes a wire contract.
- **A persistent connection with a writer task** (the AD-628i pattern): writes are rare and every caller is async, so the per-call connection removes the shutdown step and the rollback census row.
- **One cumulative row per entry**: the trial needs each event, including BF-1017's repeats (#1909); rows are summed when read.
- **`PRAGMA quick_check` at start**: optional trial data; a corrupt file fails its first write, which is logged.

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every commit body ends with `Refs #2074.`. Commit subjects carry no `AD-` or `BF-` token.

1. **Contract.** Subject: `Build prompt for the belief revision shadow ledger (#2074)`. Path: `prompts/ad-1426-s1-belief-shadow-ledger.md`.
2. **Apply** sections 6 and 7, then run section 8.
3. **One Diff Reviewer round** (section 11).
4. **Commits.**
   - **Code.** Subject: `Each notebook divergence is written to a shadow ledger as the confidence change it would make, and nothing is applied`. Paths (20):
     - `src/probos/config_models/knowledge.py`
     - `src/probos/config_models/__init__.py`
     - `src/probos/config.py`
     - `src/probos/knowledge/confidence_tracker.py`
     - `src/probos/knowledge/records_store.py`
     - `src/probos/cognitive/belief_shadow_store.py` (new)
     - `src/probos/cognitive/belief_shadow.py` (new)
     - `src/probos/cognitive/storage_declarations.py`
     - `src/probos/runtime.py`
     - `src/probos/startup/finalize.py`
     - `src/probos/proactive.py`
     - `src/probos/__main__.py`
     - `tests/test_ad1426_s1_belief_shadow.py` (new)
     - `tests/fixtures/ad1346_store_census.py`
     - `tests/test_ad1346_admission_store_census.py`
     - `tests/test_ad1152_agentic_correlation.py` (Revision 1: one `pop` line for the new default-off section)
     - `tests/test_ad1270e1_config_facade.py` (Revision 1: the pinned counts, set to the measured values)
     - `docs/development/config-profiles.yaml`
     - `docs/development/config-reference.md` (regenerated: `python -P scripts/gen_config_reference.py`)
     - `docs/development/config-facade-baseline.yaml` (regenerated: `python -P scripts/check_config_facade.py --update-baseline`)
   - **Trackers.** Subject: `Trackers: the belief revision shadow ledger (#2074)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`. The last two are regenerated by `scripts/gen_ad_ledger.py` after P-T1 and P-T2, then checked with `--check`.
5. **Gate** (section 10), then the PR (section 12).

Tracker and commit text must not contain the substrings fix, clos or resolv, nor any status word `scripts/gen_ad_ledger.py:126-132` matches (RETIRED, ABANDONED, WITHDRAWN, SUPERSEDED, DEFERRED, POSTPONED, CLOSED, SHIPPED, STAGED, LANDED, OPEN), in any case.

## 5. Application: may and may not

- **May:** apply the blocks of sections 6 and 7; run the focused command, the preflight checks, the two regenerations, the mutation campaign, `gen_ad_ledger.py` (then `--check`), `git diff --check`.
- **May not:** edit `config/system.yaml`, `dreaming.py`, `dream_adapter.py`, `ward_room/`, `social_verification.py`, `episodic.py`, `types.py`, `startup/shutdown.py`, `tools/`, or any file not in section 4; arm the flag in any tracked config; read or write `%LOCALAPPDATA%\ProbOS\data`; run the broad gate except as section 10 says.
- **Hard stops (to the Architect):**
  - a SEARCH that does not match exactly once after normalising;
  - a focused test red outside the new file;
  - a red preflight check (any new `srp-size`, `db-connect`, `unowned-task` or `layer-import` row; an undeclared store; a config-profile, config-reference or config-facade failure that its regeneration command does not clear);
  - `BeliefShadowStore` with more than 5 direct methods, `BeliefShadowRecorder` with more than 3, or `ConfidenceTracker` with more than 12;
  - a mutant marked killed below that survives;
  - the seam test (case 11) red for a reason outside the notebook path's divergence branch (for example the mocked runtime fails earlier in `_extract_and_execute_actions`): report the line, do not loosen the assertion.

## 6. Implementation

### Section 1: settings (P-C1 to P-C4)

**P-C1** `src/probos/config_models/knowledge.py` (insert before `SourceTracingConfig`, after `SocialVerificationConfig` ends at `:421`).

SEARCH:
```python
    # Privacy
    expose_episode_content: bool = False  # MUST stay False — privacy boundary


class SourceTracingConfig(BaseModel):
```
REPLACE:
```python
    # Privacy
    expose_episode_content: bool = False  # MUST stay False — privacy boundary


class BeliefRevisionConfig(BaseModel):
    """AD-1426 (#2074): wiring the contradiction and verification hooks that had no caller, shadow-first."""

    enabled: bool = Field(
        default=False,
        description=(
            "AD-1426: record in belief_shadow.db the confidence change each existing revision hook would make "
            "when a contradiction is detected (S1: an AD-554 notebook divergence), without applying it. Off (the "
            "default) builds nothing, creates no file and leaves every path as before. Nothing recorded changes "
            "a confidence, a recall weight or any agent's trust."
        ),
    )
    shadow_retention_days: int = Field(
        default=90,
        ge=1,
        description="AD-1426: days a shadow record is kept; each write deletes the records older than this.",
    )


class SourceTracingConfig(BaseModel):
```
(The SEARCH carries the em dash of `:421`; it is the only non-ASCII text in any block. If the oracle cannot match it, anchor on the two lines `class SourceTracingConfig(BaseModel):` and `    """AD-583g: Ward Room echo detection and source tracing."""` and insert the new class above them.)

**P-C2** `src/probos/config_models/__init__.py`, the knowledge import (`:102-104`) and `__all__` (`:219-221`).

SEARCH:
```python
from probos.config_models.knowledge import (
    ArchiveConfig,
    CausalReasoningConfig,
```
REPLACE:
```python
from probos.config_models.knowledge import (
    ArchiveConfig,
    BeliefRevisionConfig,
    CausalReasoningConfig,
```
SEARCH:
```python
    "BaselineVRMManifest",
    "BehavioralMetricsConfig",
    "BillConfig",
```
REPLACE:
```python
    "BaselineVRMManifest",
    "BehavioralMetricsConfig",
    "BeliefRevisionConfig",
    "BillConfig",
```

**P-C3** `src/probos/config.py`, the knowledge import (`:108-110`).

SEARCH:
```python
from probos.config_models.knowledge import (
    ArchiveConfig,
    CausalReasoningConfig,
```
REPLACE:
```python
from probos.config_models.knowledge import (
    ArchiveConfig,
    BeliefRevisionConfig,
    CausalReasoningConfig,
```

**P-C4** `src/probos/config.py`, `SystemConfig` (`:3960-3962`).

SEARCH:
```python
    confidence: ConfidenceConfig = ConfidenceConfig()  # AD-444
    lint: LintConfig = LintConfig()  # AD-563
    quality_trigger: QualityTriggerConfig = QualityTriggerConfig()  # AD-564
```
REPLACE:
```python
    confidence: ConfidenceConfig = ConfidenceConfig()  # AD-444
    belief_revision: BeliefRevisionConfig = BeliefRevisionConfig()  # AD-1426 (default OFF)
    lint: LintConfig = LintConfig()  # AD-563
    quality_trigger: QualityTriggerConfig = QualityTriggerConfig()  # AD-564
```

Then regenerate: `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_config_reference.py` and `d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_config_facade.py --update-baseline`.

### Section 2: the confidence preview (P-K1 to P-K4)

**P-K1** `src/probos/knowledge/confidence_tracker.py` (`:49-55`).

SEARCH:
```python
    def confirm(self, entry_path: str) -> float:
        """Confirm an entry, increasing confidence up to 1.0."""
        if not self._config.enabled:
            return self._config.default_confidence
        self.initialize_entry(entry_path)
        entry = self._entries[entry_path]
        entry.confidence = min(1.0, entry.confidence + self._config.confirm_delta)
```
REPLACE:
```python
    def preview_confirm(self, entry_path: str) -> float:
        """AD-1426: the confidence ``confirm(entry_path)`` would return. Changes nothing and creates no entry."""
        if not self._config.enabled:
            return self._config.default_confidence
        return min(1.0, self.get_confidence(entry_path) + self._config.confirm_delta)

    def preview_contradict(self, entry_path: str) -> float:
        """AD-1426: the confidence ``contradict(entry_path)`` would return. Changes nothing and creates no entry."""
        if not self._config.enabled:
            return self._config.default_confidence
        return max(0.0, self.get_confidence(entry_path) - self._config.contradict_delta)

    def would_auto_supersede(self, confidence: float) -> bool:
        """AD-1426: whether ``confidence`` is below the auto-supersede threshold (the rule of ``auto_supersede_check``)."""
        return self._config.enabled and confidence < self._config.auto_supersede_threshold

    def confirm(self, entry_path: str) -> float:
        """Confirm an entry, increasing confidence up to 1.0."""
        if not self._config.enabled:
            return self._config.default_confidence
        self.initialize_entry(entry_path)
        entry = self._entries[entry_path]
        entry.confidence = self.preview_confirm(entry_path)
```

**P-K2** same file (`:64-66`).

SEARCH:
```python
        self.initialize_entry(entry_path)
        entry = self._entries[entry_path]
        entry.confidence = max(0.0, entry.confidence - self._config.contradict_delta)
```
REPLACE:
```python
        self.initialize_entry(entry_path)
        entry = self._entries[entry_path]
        entry.confidence = self.preview_contradict(entry_path)
```

**P-K3** same file (`:73-75`).

SEARCH:
```python
        if not self._config.enabled:
            return False
        return self.get_confidence(entry_path) < self._config.auto_supersede_threshold
```
REPLACE:
```python
        if not self._config.enabled:
            return False
        return self.would_auto_supersede(self.get_confidence(entry_path))
```

Equivalence: after `initialize_entry`, `get_confidence(entry_path)` is `entry.confidence` (`:40-47`), so `confirm` and `contradict` store and return the values they did.

**P-K4** `src/probos/knowledge/records_store.py` (`:942-948`).

SEARCH:
```python
    async def contradict_entry(self, entry_path: str) -> float | None:
        """AD-444: Contradict an entry, decreasing its confidence score."""
        if self._confidence_tracker is not None:
            return self._confidence_tracker.contradict(entry_path)
        return None

    async def seed_manuals(self, source_dir: Path) -> int:
```
REPLACE:
```python
    async def contradict_entry(self, entry_path: str) -> float | None:
        """AD-444: Contradict an entry, decreasing its confidence score."""
        if self._confidence_tracker is not None:
            return self._confidence_tracker.contradict(entry_path)
        return None

    def preview_confidence_change(self, entry_path: str, *, contradict: bool) -> tuple[float, float, bool] | None:
        """AD-1426: what ``contradict_entry`` (``contradict=True``) or ``confirm_entry`` would do. Changes nothing.

        Returns ``(current confidence, confidence after one call, whether that is below the auto-supersede
        threshold)``, or None when no confidence tracker is bound, the case in which both hooks return None.
        """
        tracker = self._confidence_tracker
        if tracker is None:
            return None
        after = tracker.preview_contradict(entry_path) if contradict else tracker.preview_confirm(entry_path)
        return tracker.get_confidence(entry_path), after, tracker.would_auto_supersede(after)

    async def seed_manuals(self, source_dir: Path) -> int:
```

### Section 3: the store (new file, full text)

`src/probos/cognitive/belief_shadow_store.py`:

```python
"""AD-1426 (#2074): the belief-revision shadow ledger, an append-only store.

In shadow mode a detected contradiction is not applied. This store keeps, for each one, the change an existing
revision hook would have made (AD-444 ``RecordsStore.contradict_entry`` / ``confirm_entry``; AD-871
``mark_contradicted``), so a trial can show whether applying it would lower a correct minority view before
anything is applied (#2074, design point 4). One ``belief_shadow_event`` row per would-be change: when, the
trigger, the hook, the target and the agent holding it, the confidence before and after (NULL when no tracker
gives one), the evidence ids and a detail object of names and numbers. No column holds record or episode content.

The store holds no connection between calls: ``start()``, ``append()`` and ``read()`` each open one through the
``ConnectionFactory`` and close it before returning, so shutdown has nothing to stop. ``start()`` reads
``PRAGMA user_version`` before it writes anything and refuses (returns False, logged) a file of another version or
a version-0 file that already holds a schema object. ``append()`` inserts its rows and deletes the rows older than
the retention window in one transaction. Nothing updates a row.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from probos.protocols import ConnectionFactory, DatabaseConnection

logger = logging.getLogger(__name__)

BELIEF_SHADOW_DB = "belief_shadow.db"
"""The store file under the data directory. Reset tier 2 removes it; a soft reset keeps it."""

SCHEMA_VERSION = 1
"""``PRAGMA user_version`` of a file this code writes. ``start()`` takes 0 (a new, empty file) to it and refuses any other."""

TRIGGER_AD554_DIVERGENCE = "ad554_divergence"
TRIGGER_AD583F_MISMATCH = "ad583f_observable_mismatch"
TRIGGER_AD403_CONTRADICTION = "ad403_episode_contradiction"
TRIGGERS: tuple[str, ...] = (TRIGGER_AD554_DIVERGENCE, TRIGGER_AD583F_MISMATCH, TRIGGER_AD403_CONTRADICTION)
"""The three checks of #2074. S1 records the first; AD-1426 S2 and S3 add the others under this schema."""

_SCHEMA = """
CREATE TABLE IF NOT EXISTS belief_shadow_event (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    recorded_wall REAL NOT NULL,
    trigger_kind TEXT NOT NULL CHECK (
        trigger_kind IN ('ad554_divergence', 'ad583f_observable_mismatch', 'ad403_episode_contradiction')
    ),
    hook TEXT NOT NULL,
    target_kind TEXT NOT NULL,
    target_id TEXT NOT NULL,
    holder TEXT NOT NULL,
    confidence_before REAL,
    confidence_would_be REAL,
    would_auto_supersede INTEGER,
    evidence_ids TEXT NOT NULL,
    detail TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS belief_shadow_event_wall ON belief_shadow_event (recorded_wall);
"""

_INSERT = (
    "INSERT INTO belief_shadow_event (recorded_wall, trigger_kind, hook, target_kind, target_id, holder, "
    "confidence_before, confidence_would_be, would_auto_supersede, evidence_ids, detail) "
    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
_PRUNE = "DELETE FROM belief_shadow_event WHERE recorded_wall < ?"
_SELECT = (
    "SELECT recorded_wall, trigger_kind, hook, target_kind, target_id, holder, confidence_before, "
    "confidence_would_be, would_auto_supersede, evidence_ids, detail FROM belief_shadow_event ORDER BY seq"
)


@dataclass(frozen=True)
class BeliefShadowRow:
    """One would-be change, in ``_INSERT``'s column order.

    ``holder`` is the agent whose belief the hook would change: the author's callsign for a Ship's Records path, the
    agent id for an episode. ``evidence_ids`` are record paths, episode ids or Ward Room post ids. ``detail`` holds
    names and numbers (a topic, a similarity), never content.
    """

    recorded_wall: float
    trigger_kind: str
    hook: str
    target_kind: str
    target_id: str
    holder: str
    confidence_before: float | None
    confidence_would_be: float | None
    would_auto_supersede: bool | None
    evidence_ids: tuple[str, ...]
    detail: dict[str, Any] = field(default_factory=dict)

    def params(self) -> tuple[Any, ...]:
        """The row as ``_INSERT`` parameters: JSON for the two collections, 0 or 1 (or NULL) for the flag."""
        flag = None if self.would_auto_supersede is None else int(self.would_auto_supersede)
        return (
            self.recorded_wall, self.trigger_kind, self.hook, self.target_kind, self.target_id, self.holder,
            self.confidence_before, self.confidence_would_be, flag,
            json.dumps(list(self.evidence_ids)), json.dumps(self.detail, sort_keys=True),
        )


def _row(values: Sequence[Any]) -> BeliefShadowRow:
    flag = values[8]
    return BeliefShadowRow(
        *values[:8], None if flag is None else bool(flag), tuple(json.loads(values[9])), json.loads(values[10]),
    )


async def _scalar(db: DatabaseConnection, sql: str) -> Any:
    cursor = await db.execute(sql)
    row = await cursor.fetchone()
    return row[0] if row else None


async def _release(db: DatabaseConnection) -> None:
    try:
        await db.close()
    except Exception:
        logger.warning("AD-1426: a belief shadow store connection did not close cleanly", exc_info=True)


class BeliefShadowStore:
    """The shadow ledger's file (module docstring). Log-and-degrade: only ``read()`` may raise an ``Exception``."""

    def __init__(
        self,
        *,
        db_path: str,
        retention_days: int,
        connection_factory: ConnectionFactory | None = None,
        wall_fn: Callable[[], float] = time.time,
    ) -> None:
        if connection_factory is None:
            from probos.storage.sqlite_factory import default_factory

            connection_factory = default_factory
        self._db_path = db_path
        self._retention_seconds = float(retention_days) * 86400.0
        self._factory = connection_factory
        self._wall_fn = wall_fn
        self._ready = False

    @property
    def ready(self) -> bool:
        """True after a ``start()`` that returned True."""
        return self._ready

    async def start(self) -> bool:
        """Create the schema in a new file, or accept a file of ``SCHEMA_VERSION``.

        Returns False, logged as a warning and with nothing written, when the file cannot be opened, holds another
        ``PRAGMA user_version``, or is at version 0 but already holds a schema object (a file this store did not
        create). The schema and the version are written in one transaction.
        """
        try:
            db = await self._factory.connect(self._db_path)
        except Exception:
            logger.warning(
                "AD-1426: the belief shadow store %s could not be opened; nothing is recorded", self._db_path,
                exc_info=True,
            )
            return False
        try:
            version = await _scalar(db, "PRAGMA user_version")
            if version not in (0, SCHEMA_VERSION):
                logger.warning(
                    "AD-1426: %s has schema version %r and this code writes %d; it is left unwritten and "
                    "nothing is recorded",
                    self._db_path, version, SCHEMA_VERSION,
                )
                return False
            if version == 0:
                if await _scalar(db, "SELECT count(*) FROM sqlite_master"):
                    logger.warning(
                        "AD-1426: %s holds schema objects but no schema version; it is left unwritten and "
                        "nothing is recorded",
                        self._db_path,
                    )
                    return False
                await db.executescript(f"BEGIN;\n{_SCHEMA}\nPRAGMA user_version = {SCHEMA_VERSION};\nCOMMIT;\n")
        except Exception:
            logger.warning(
                "AD-1426: the belief shadow store %s could not be prepared; nothing is recorded", self._db_path,
                exc_info=True,
            )
            return False
        finally:
            await _release(db)
        self._ready = True
        return True

    async def append(self, rows: Sequence[BeliefShadowRow]) -> int:
        """Insert ``rows`` and delete the rows older than the retention window, in one transaction.

        Returns the number inserted: 0 for no rows, before a ``start()`` that returned True, or when the write
        raises (logged as a warning; nothing of the call is committed).
        """
        if not rows or not self._ready:
            return 0
        try:
            db = await self._factory.connect(self._db_path)
        except Exception:
            logger.warning(
                "AD-1426: %d belief shadow rows were not recorded: the store could not be opened", len(rows),
                exc_info=True,
            )
            return 0
        try:
            await db.executemany(_INSERT, [row.params() for row in rows])
            await db.execute(_PRUNE, (self._wall_fn() - self._retention_seconds,))
            await db.commit()
        except Exception:
            logger.warning("AD-1426: %d belief shadow rows were not recorded", len(rows), exc_info=True)
            return 0
        finally:
            await _release(db)
        return len(rows)

    async def read(self) -> list[BeliefShadowRow]:
        """Every stored row, oldest first; [] before a ``start()`` that returned True.

        Raises when the file cannot be read. Callers: the tests and the trial's report.
        """
        if not self._ready:
            return []
        db = await self._factory.connect(self._db_path)
        try:
            cursor = await db.execute(_SELECT)
            rows = await cursor.fetchall()
        finally:
            await db.close()
        return [_row(values) for values in rows]
```

### Section 4: the recorder (new file, full text)

`src/probos/cognitive/belief_shadow.py`:

```python
"""AD-1426 (#2074): the belief-revision shadow recorder.

When a check detects a contradiction, the recorder writes to the shadow ledger (``BeliefShadowStore``) the change
each existing revision hook would make, and applies nothing: no confidence, recall weight or trust value moves.
S1 records the AD-554 notebook divergence; AD-1426 S2 adds the AD-403 episode contradiction and S3 the AD-583f
observable-state mismatch, each as its own ``record_*`` method.

A divergence names neither side as wrong, so for each divergent pair the recorder writes both directions: the new
notebook contradicted by the peer's, and the peer's contradicted by the new one. Each row's figures are those of
one ``contradict_entry`` call on the tracker as it stands when the row is written; the recorder never sums rows.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

from probos.cognitive.belief_shadow_store import (
    BELIEF_SHADOW_DB,
    TRIGGER_AD554_DIVERGENCE,
    BeliefShadowRow,
    BeliefShadowStore,
)

if TYPE_CHECKING:
    from probos.config import BeliefRevisionConfig
    from probos.knowledge.records_store import RecordsStore

logger = logging.getLogger(__name__)

HOOK_CONTRADICT_ENTRY = "records.contradict_entry"
"""The AD-444 hook a divergence row would call (``RecordsStore.contradict_entry``)."""

TARGET_RECORD = "record"
"""``target_kind`` of a Ship's Records path."""


class BeliefShadowRecorder:
    """Writes would-be changes to the shadow ledger (module docstring). Holds no trust network; changes no confidence."""

    def __init__(
        self,
        *,
        store: BeliefShadowStore,
        records_store: RecordsStore | None,
        wall_fn: Callable[[], float] = time.time,
    ) -> None:
        self._store = store
        self._records = records_store
        self._wall_fn = wall_fn

    async def record_divergence(
        self, conv_result: Mapping[str, Any], *, anchor_path: str, anchor_holder: str,
    ) -> int:
        """Record what ``contradict_entry`` would do for each divergent pair of one AD-554 scan.

        ``conv_result`` is ``RecordsStore.check_cross_agent_convergence``'s result; ``anchor_path`` is the path
        ``write_notebook`` returned for the new entry and ``anchor_holder`` its author's callsign. A match whose
        ``path`` is not a non-empty string, or is the anchor's own path, is skipped. Returns the rows written: 0
        when the scan reports no divergence. Raises no ``Exception``: a failure is logged as a warning and gives 0.
        """
        if not conv_result.get("divergence_detected"):
            return 0
        try:
            now = self._wall_fn()
            topic = str(conv_result.get("divergence_topic") or "")
            rows: list[BeliefShadowRow] = []
            for match in conv_result.get("divergence_matches") or ():
                path = match.get("path")
                if not isinstance(path, str) or not path or path == anchor_path:
                    continue
                detail = {"topic": topic, "pair_similarity": float(match.get("similarity") or 0.0)}
                rows.append(self._contradict_row(now, anchor_path, anchor_holder, path, detail))
                rows.append(self._contradict_row(now, path, str(match.get("callsign") or ""), anchor_path, detail))
            return await self._store.append(rows)
        except Exception:
            logger.warning(
                "AD-1426: the divergence on %s was not recorded in the belief shadow ledger", anchor_path,
                exc_info=True,
            )
            return 0

    def _contradict_row(
        self, now: float, target: str, holder: str, evidence: str, detail: dict[str, Any],
    ) -> BeliefShadowRow:
        preview = None if self._records is None else self._records.preview_confidence_change(target, contradict=True)
        before, after, supersede = preview if preview is not None else (None, None, None)
        return BeliefShadowRow(
            recorded_wall=now,
            trigger_kind=TRIGGER_AD554_DIVERGENCE,
            hook=HOOK_CONTRADICT_ENTRY,
            target_kind=TARGET_RECORD,
            target_id=target,
            holder=holder,
            confidence_before=before,
            confidence_would_be=after,
            would_auto_supersede=supersede,
            evidence_ids=(evidence,),
            detail=dict(detail),
        )


async def build_belief_shadow(
    config: BeliefRevisionConfig, *, data_dir: Path, records_store: RecordsStore | None,
) -> BeliefShadowRecorder | None:
    """AD-1426: the runtime's recorder, or None.

    None, building nothing and creating no file, unless ``config.enabled is True``; None also when the store
    refuses to start (``BeliefShadowStore.start`` returns False and logs why), so nothing is recorded.
    """
    if config.enabled is not True:
        return None
    path = data_dir / BELIEF_SHADOW_DB
    store = BeliefShadowStore(db_path=str(path), retention_days=config.shadow_retention_days)
    if not await store.start():
        return None
    logger.info("AD-1426: the belief shadow ledger records at %s; nothing it records is applied", path)
    return BeliefShadowRecorder(store=store, records_store=records_store)
```

### Section 5: wiring (P-W1 to P-W6)

**P-W1** `src/probos/runtime.py` (`:3142-3144`, inside `start`, `:2834-3940`).

SEARCH:
```python
        self._activation_tracker = cog.activation_tracker  # AD-567d
        self._social_verification = cog.social_verification  # AD-567f
        self._orientation_service = cog.orientation_service  # AD-567g
```
REPLACE:
```python
        self._activation_tracker = cog.activation_tracker  # AD-567d
        self._social_verification = cog.social_verification  # AD-567f
        # AD-1426 (#2074): the belief-revision shadow ledger. belief_revision.enabled off (the default) builds
        # nothing and creates no file; finalize_startup hands this value to the proactive loop.
        from probos.cognitive.belief_shadow import build_belief_shadow
        self.belief_shadow = await build_belief_shadow(
            self.config.belief_revision, data_dir=self._data_dir, records_store=self._records_store,
        )
        self._orientation_service = cog.orientation_service  # AD-567g
```

**P-W2** `src/probos/startup/finalize.py` (`:4741-4743`).

SEARCH:
```python
        # AD-1228: attach standing interests before the loop starts (off: no side effect).
        await _wire_standing_interests(runtime=runtime, config=config, proactive_loop=proactive_loop)
        await proactive_loop.start()
```
REPLACE:
```python
        # AD-1228: attach standing interests before the loop starts (off: no side effect).
        await _wire_standing_interests(runtime=runtime, config=config, proactive_loop=proactive_loop)
        # AD-1426: the belief-revision shadow recorder; None while belief_revision.enabled is off. Read with a
        # default because finalize_startup also runs against test runtimes that are not ProbOSRuntime (as at :4702).
        proactive_loop.set_belief_shadow(getattr(runtime, "belief_shadow", None))
        await proactive_loop.start()
```

**P-W3** `src/probos/proactive.py`, the type import (`:64-66`).

SEARCH:
```python
if TYPE_CHECKING:
    from probos.cognitive.novelty_gate import NoveltyGate
    from probos.cognitive.standing_interests import StandingInterestService
```
REPLACE:
```python
if TYPE_CHECKING:
    from probos.cognitive.belief_shadow import BeliefShadowRecorder
    from probos.cognitive.novelty_gate import NoveltyGate
    from probos.cognitive.standing_interests import StandingInterestService
```

**P-W4** same file, the constructor (`:804`) and the setters (`:828-830`).

SEARCH:
```python
        self._standing_interests = None  # AD-1228: set_standing_interests()
```
REPLACE:
```python
        self._standing_interests = None  # AD-1228: set_standing_interests()
        self._belief_shadow: "BeliefShadowRecorder | None" = None  # AD-1426: set_belief_shadow()
```
SEARCH:
```python
    def set_standing_interests(self, service: "StandingInterestService | None") -> None:
        """AD-1228: attach the notice source (None detaches). Public setter (LoD)."""
        self._standing_interests = service
```
REPLACE:
```python
    def set_standing_interests(self, service: "StandingInterestService | None") -> None:
        """AD-1228: attach the notice source (None detaches). Public setter (LoD)."""
        self._standing_interests = service

    def set_belief_shadow(self, recorder: "BeliefShadowRecorder | None") -> None:
        """AD-1426: attach the belief-revision shadow recorder (None detaches). Public setter (LoD)."""
        self._belief_shadow = recorder
```

**P-W5** same file, the notebook write keeps the path it returns (`:3485`).

SEARCH:
```python
                await self._runtime._records_store.write_notebook(
                    callsign=callsign,
                    topic_slug=topic_slug,
                    content=notebook_content,
```
REPLACE:
```python
                _notebook_path = await self._runtime._records_store.write_notebook(
                    callsign=callsign,
                    topic_slug=topic_slug,
                    content=notebook_content,
```
(The other `write_notebook` call, `:4553`, is `records_store.write_notebook(` and does not match.)

**P-W6** same file, first in the divergence branch (`:3594-3597`).

SEARCH:
```python
                        if conv_result.get("divergence_detected"):
                            # 1. Emit typed event
                            if hasattr(self._runtime, 'emit_event'):
                                from probos.events import DivergenceDetectedEvent
```
REPLACE:
```python
                        if conv_result.get("divergence_detected"):
                            # AD-1426: record the change contradict_entry would make for each divergent pair, first,
                            # so a later failure in this branch cannot drop it. Nothing is applied; the recorder
                            # raises no Exception. No recorder (belief_revision.enabled off) leaves this branch as before.
                            if self._belief_shadow is not None:
                                await self._belief_shadow.record_divergence(
                                    conv_result, anchor_path=_notebook_path, anchor_holder=callsign,
                                )
                            # 1. Emit typed event
                            if hasattr(self._runtime, 'emit_event'):
                                from probos.events import DivergenceDetectedEvent
```

### Section 6: store declaration, reset, census, profile row (P-S1 to P-S6)

**P-S1** `src/probos/cognitive/storage_declarations.py` (end of the tuple, `:337-340`).

SEARCH:
```python
            "stop'), after the drift scheduler. BF-1019's drift_check_run is created at start when "
            "missing, so a file from before it gains the table on the next boot."
        ),
    ),
)
```
REPLACE:
```python
            "stop'), after the drift scheduler. BF-1019's drift_check_run is created at start when "
            "missing, so a file from before it gains the table on the next boot."
        ),
    ),
    StoreDeclaration(
        id="cognitive.belief-shadow",
        title="Belief revision shadow ledger: the change each revision hook would make, never applied (AD-1426)",
        owner_module="probos.cognitive.belief_shadow_store",
        owner_symbol="BeliefShadowStore",
        canonical_path="belief_shadow.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="probos.runtime.ProbOSRuntime.start",
        retention=StoreRetention.BOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "Append-only: one belief_shadow_event row per would-be change, and no UPDATE. Each append deletes "
            "the rows older than belief_revision.shadow_retention_days (default 90) in the same transaction. "
            "A divergent notebook pair gives two rows each time AD-554 reports it."
        ),
        notes=(
            "Built only while belief_revision.enabled is true, by build_belief_shadow in ProbOSRuntime.start. "
            "Opened through the ConnectionFactory for each call and closed before it returns, so shutdown has "
            "no step for it. Schema version in PRAGMA user_version; a file of another version, or a "
            "version-0 file holding schema objects, is never written. Reset tier 2 removes it; a soft reset "
            "keeps it."
        ),
    ),
)
```

**P-S2** `src/probos/__main__.py`, tier 2 (`:2892-2895`).

SEARCH:
```python
            # AD-628i: the drill calendar measures due times on that ledger, and its drills are the old crew's
            "drill_calendar.db",
            # AD-1340: archived episodes are nurture; a new crew must not inherit them
```
REPLACE:
```python
            # AD-628i: the drill calendar measures due times on that ledger, and its drills are the old crew's
            "drill_calendar.db",
            # AD-1426: the belief shadow ledger names the old crew's notebooks and holders
            "belief_shadow.db",
            # AD-1340: archived episodes are nurture; a new crew must not inherit them
```

**P-S3** same file, `_file_purpose` (`:2993-2995`).

SEARCH:
```python
        "vessel_clock.db": "Vessel clock stasis ledger",
        "drill_calendar.db": "Drill calendar change record",
        "scheduled_tasks.db": "Scheduled tasks",
```
REPLACE:
```python
        "vessel_clock.db": "Vessel clock stasis ledger",
        "drill_calendar.db": "Drill calendar change record",
        "belief_shadow.db": "Belief revision shadow ledger",
        "scheduled_tasks.db": "Scheduled tasks",
```

**P-S4** `tests/fixtures/ad1346_store_census.py` (`:114-115`).

SEARCH:
```python
    # System (AD-1346 M3e4c, D239): each reason names what the file records.
    "src/probos/cognitive/clinical_audit_store.py": System(SHIP, "the clinical audit log"),
```
REPLACE:
```python
    # System (AD-1346 M3e4c, D239): each reason names what the file records.
    "src/probos/cognitive/belief_shadow_store.py": System(SHIP, "the belief revision shadow ledger: each change a revision hook would make, never applied (AD-1426)"),
    "src/probos/cognitive/clinical_audit_store.py": System(SHIP, "the clinical audit log"),
```

**P-S5** `tests/test_ad1346_admission_store_census.py` (`:112-113`).

SEARCH:
```python
    assert kinds == {"System": 68, "OutsideRuntime": 1}, kinds  # BF-1018: substrate/vessel_clock.py; AD-628i: cognitive/drill_calendar_store.py
    assert len(found) == 81 and len(scoped) == 12, (len(found), sorted(scoped))
```
REPLACE:
```python
    assert kinds == {"System": 69, "OutsideRuntime": 1}, kinds  # BF-1018: substrate/vessel_clock.py; AD-628i: cognitive/drill_calendar_store.py; AD-1426: cognitive/belief_shadow_store.py
    assert len(found) == 82 and len(scoped) == 12, (len(found), sorted(scoped))
```

**P-S6** `docs/development/config-profiles.yaml`: the census (`:15-25`) and a flag row after the last one (`:706-718`, before `ci_divergences:` at `:719`).

SEARCH:
```yaml
  measured_at_commit: Issue 2116 item G1 adds dreaming.dream_events_enabled, default-False and not armed by
    config/system.yaml, to the counts of BF-1019 (issue 1930); every other count is unchanged (the base measured 451,
    231, 220, 86 and 145)
```
REPLACE:
```yaml
  measured_at_commit: AD-1426 S1 (issue 2074) adds belief_revision.enabled, default-False and not armed by
    config/system.yaml, to the counts of issue 2116 item G1; every other count is unchanged (the base measured 452,
    232, 220, 86 and 146)
```
SEARCH:
```yaml
  boolean_fields_reachable: 452
  default_false: 232
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 146
```
REPLACE:
```yaml
  boolean_fields_reachable: 453
  default_false: 233
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 147
```
SEARCH:
```yaml
    AD-583 DMs and AD-541d sessions for dream findings, so no profile arms it until the Captain enables it (issue 2116 G1).
  external_dependency: null
  requires: []
  conflicts_with: []
ci_divergences:
```
REPLACE:
```yaml
    AD-583 DMs and AD-541d sessions for dream findings, so no profile arms it until the Captain enables it (issue 2116 G1).
  external_dependency: null
  requires: []
  conflicts_with: []
- path: belief_revision.enabled
  kind: research-treatment
  profiles: []
  evidence_to_promote: tests/test_ad1426_s1_belief_shadow.py::test_the_notebook_seam_records_the_divergence_and_moves_no_trust_and_no_confidence
    -- armed, a real AD-554 scan behind the proactive notebook path writes both directions of the divergent pair to
    belief_shadow.db and no trust or confidence value moves;
    tests/test_ad1426_s1_belief_shadow.py::test_off_the_same_seam_writes_no_file_and_emits_what_armed_emits
    -- OFF, nothing is built, no file is created and the path emits what it emits armed. Arming it starts the shadow
    trial of issue 2074, so no profile arms it; supported cannot (research-treatment). The Captain decides when the
    trial starts.
  external_dependency: null
  requires: []
  conflicts_with: []
ci_divergences:
```

### Section 7: trackers (P-T1, P-T2)

**P-T1** `PROGRESS.md`: insert after line 2 (the blank line under `# ProbOS Progress`), above whatever entry is first at the real base:

```markdown
**AD-1426 S1 (YYYY-MM-DD), #2074 -- each AD-554 notebook divergence is written to a shadow ledger as the confidence change `contradict_entry` would make, and nothing is applied; S2 to S4 remain.**
- **Cause.** The AD-444 hooks `RecordsStore.confirm_entry` and `contradict_entry` had no caller, so a divergence between departments reached the Bridge and All Hands but never the confidence of either notebook (`docs/research/crew-belief-consistency.md` section 3, row 4; section 11, rank 1). A penalty from a text-similarity heuristic could lower a correct minority view, so #2074 asks for a shadow record first.
- **Change.** New `belief_revision` settings (`enabled`, default false; `shadow_retention_days`, default 90). Armed, `ProbOSRuntime.start` builds `BeliefShadowRecorder` over `BeliefShadowStore` (`belief_shadow.db`, declared as `cognitive.belief-shadow`, opened through the `ConnectionFactory` for each call). The proactive loop, given the recorder by `finalize_startup`, writes two rows for each divergent pair, one per direction: the trigger, the hook, the target path and its author, the confidence before and after one `contradict_entry` call (read through the new `RecordsStore.preview_confidence_change` and `ConfidenceTracker.preview_contradict`, whose arithmetic `contradict` now uses), whether that is below the auto-supersede threshold, the evidence path, the topic, the pair's similarity and the time. No content is stored. Reset tier 2 removes the file. Contract `prompts/ad-1426-s1-belief-shadow-ledger.md`.
- **The Captain sees.** Nothing while the flag is off (the default). Armed, the boot log names the ledger and `belief_shadow.db` gains rows as notebooks diverge; no confidence, recall or trust value changes.
- **Remaining on #2074.** S2: the AD-403 dream contradiction and its `contradicted_by` links; S3: the AD-583f observable-state mismatch; S4: the corroboration tool. Applying any change is a separate, flagged step after a trial.
- Tests `tests/test_ad1426_s1_belief_shadow.py` (16, new); one census row and two counts in the AD-1346 store census.
- Recorded, left for later: `belief_shadow.py:65` evaluates `.get` before the `try`; it cannot fail today because `proactive.py:3600` evaluates it first; move it inside the `try` when a second caller appears (S2).

```

**P-T2** `DECISIONS.md`: insert after `## Era V — Civilization (Phases 31-36)` and its blank line (`:11-12`), above the first `###` entry at the real base:

```markdown
### AD-1426 S1 -- a detected contradiction is recorded as the change a hook would make before any hook is applied (YYYY-MM-DD, #2074)
- **The rule.** While `belief_revision.enabled` is on, a contradiction check writes the change each existing revision hook would make to the shadow ledger and applies nothing; no confidence, recall weight or trust value moves. A divergence names neither side as wrong, so both directions of each pair are recorded. Off builds nothing and creates no file.
- **Why.** The hooks were built and never called (rows 4, 7 and 14a of the belief-consistency study). A heuristic penalty could lower a correct minority view, and the crew have held correct figures against a confident correction; a trial must show the effect before anything is applied. Watchman rule 5: no agent gains or loses trust for flagging a contradiction.
- **Rejected.** An event-log category (7-day default retention and a shared 100,000-row cap would prune trial rows); a table in the admission shadow store (another owner's file); subscribing to `DivergenceDetectedEvent` (it carries no paths, so no evidence ids); a persistent connection with a writer task (writes are rare; nothing to stop at shutdown); one cumulative row per entry (the trial needs each event; rows are summed when read).

```

(P-T2's SEARCH context carries the em dash of `DECISIONS.md:11`; insert after that line by position if the oracle cannot match it.)

## 7. Tests

New file `tests/test_ad1426_s1_belief_shadow.py`:

```python
"""AD-1426 S1 (#2074): the belief-revision shadow ledger and the AD-554 divergence trigger.

The recorder writes the change ``contradict_entry`` would make for each divergent notebook pair and applies
nothing. Off (the default) builds nothing and creates no file.
"""

from __future__ import annotations

import ast
import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import yaml

from probos.cognitive.belief_shadow import HOOK_CONTRADICT_ENTRY, BeliefShadowRecorder, build_belief_shadow
from probos.cognitive.belief_shadow_store import (
    BELIEF_SHADOW_DB,
    SCHEMA_VERSION,
    TRIGGER_AD554_DIVERGENCE,
    BeliefShadowRow,
    BeliefShadowStore,
)
from probos.config import BeliefRevisionConfig, ConfidenceConfig, SystemConfig
from probos.consensus.trust import TrustNetwork
from probos.knowledge.confidence_tracker import ConfidenceTracker
from probos.knowledge.records_store import RecordsStore
from probos.runtime import ProbOSRuntime
from probos.substrate.agent import BaseAgent

_COGNITIVE = Path(__file__).resolve().parents[1] / "src" / "probos" / "cognitive"
_ON = BeliefRevisionConfig(enabled=True)
_ANCHOR = "notebooks/Bones/warp-core.md"
_PEER = "notebooks/Reyes/warp-core.md"
_NOTE = "Observation.\n[NOTEBOOK warp-core]injector alignment drifted three percent overnight tolerance exceeded[/NOTEBOOK]"


def _records(root: Path, tracker: ConfidenceTracker | None = None) -> RecordsStore:
    cfg = MagicMock()
    cfg.repo_path = str(root)
    cfg.auto_commit = False
    (root / "notebooks").mkdir(parents=True, exist_ok=True)
    store = RecordsStore(cfg)
    if tracker is not None:
        store.set_confidence_tracker(tracker)
    return store


def _inspect(path: Path) -> tuple[int, list[str]]:
    db = sqlite3.connect(path)
    try:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        tables = sorted(r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'"))
    finally:
        db.close()
    return version, tables


def _a_row() -> BeliefShadowRow:
    return BeliefShadowRow(1.0, TRIGGER_AD554_DIVERGENCE, HOOK_CONTRADICT_ENTRY, "record", _ANCHOR, "Bones", None, None, None, (_PEER,))


def _divergence(*matches: dict[str, Any]) -> dict[str, Any]:
    return {"divergence_detected": True, "divergence_topic": "warp-core", "divergence_matches": list(matches)}


def _match(path: Any, callsign: str, similarity: float = 0.1) -> dict[str, Any]:
    # "content" and "frontmatter" stand for what the scan holds before it strips them; neither may be stored
    return {"path": path, "callsign": callsign, "similarity": similarity, "content": "SECRET-BODY", "frontmatter": {"k": "SECRET-FM"}}


async def _recorder(root: Path, records: RecordsStore | None, *, now: float = 1_000.0) -> tuple[BeliefShadowRecorder, BeliefShadowStore]:
    store = BeliefShadowStore(db_path=str(root / BELIEF_SHADOW_DB), retention_days=90, wall_fn=lambda: now)
    assert await store.start() is True
    return BeliefShadowRecorder(store=store, records_store=records, wall_fn=lambda: now), store


async def _stored(data_dir: Path) -> list[BeliefShadowRow]:
    reader = BeliefShadowStore(db_path=str(data_dir / BELIEF_SHADOW_DB), retention_days=90)
    assert await reader.start() is True  # a version-1 file: accepted, nothing written
    return await reader.read()


# --- the flag and the store -------------------------------------------------------------------------------------


async def test_off_is_the_default_and_builds_nothing(tmp_path: Path) -> None:
    assert SystemConfig().belief_revision.enabled is False
    assert await build_belief_shadow(BeliefRevisionConfig(), data_dir=tmp_path, records_store=None) is None
    assert list(tmp_path.iterdir()) == []


async def test_on_builds_a_recorder_over_a_new_version_1_file(tmp_path: Path) -> None:
    unstarted = BeliefShadowStore(db_path=str(tmp_path / "unstarted.db"), retention_days=90)
    assert await unstarted.append([_a_row()]) == 0
    assert await unstarted.read() == []
    assert not (tmp_path / "unstarted.db").exists()
    recorder = await build_belief_shadow(_ON, data_dir=tmp_path, records_store=None)
    assert isinstance(recorder, BeliefShadowRecorder)
    version, tables = _inspect(tmp_path / BELIEF_SHADOW_DB)
    assert version == SCHEMA_VERSION == 1
    assert "belief_shadow_event" in tables


async def test_a_file_of_another_version_is_refused_and_left_unwritten(tmp_path: Path) -> None:
    path = tmp_path / BELIEF_SHADOW_DB
    db = sqlite3.connect(path)
    db.execute("PRAGMA user_version = 7")
    db.commit()
    db.close()
    assert await build_belief_shadow(_ON, data_dir=tmp_path, records_store=None) is None
    assert _inspect(path) == (7, [])


async def test_a_versionless_file_holding_another_schema_is_refused(tmp_path: Path) -> None:
    path = tmp_path / BELIEF_SHADOW_DB
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE foreign_rows (x INTEGER)")
    db.commit()
    db.close()
    store = BeliefShadowStore(db_path=str(path), retention_days=90)
    assert await store.start() is False
    assert store.ready is False
    assert _inspect(path) == (0, ["foreign_rows"])


# --- the confidence preview -------------------------------------------------------------------------------------


def test_a_preview_is_the_next_change_and_changes_nothing() -> None:
    tracker = ConfidenceTracker(ConfidenceConfig())
    tracker.initialize_entry("notebooks/a.md")

    def snapshot() -> dict[str, tuple[float, int, int]]:
        return {k: (v.confidence, v.confirmations, v.contradictions) for k, v in tracker.get_all_entries().items()}

    before = snapshot()
    assert tracker.preview_contradict("notebooks/a.md") == pytest.approx(0.25)
    assert tracker.preview_confirm("notebooks/a.md") == pytest.approx(0.65)
    assert tracker.preview_contradict("notebooks/untracked.md") == pytest.approx(0.25)
    assert snapshot() == before  # no change, and no entry for the untracked path
    assert tracker.contradict("notebooks/a.md") == pytest.approx(0.25)
    assert tracker.preview_contradict("notebooks/a.md") == pytest.approx(0.0)
    assert tracker.contradict("notebooks/a.md") == pytest.approx(0.0)
    assert tracker.confirm("notebooks/a.md") == pytest.approx(0.15)
    off = ConfidenceTracker(ConfidenceConfig(enabled=False))
    assert off.preview_contradict("x") == off.preview_confirm("x") == 0.5
    assert off.would_auto_supersede(0.0) is False


async def test_the_records_preview_reads_the_bound_tracker_and_is_none_without_one(tmp_path: Path) -> None:
    assert _records(tmp_path / "bare").preview_confidence_change("notebooks/a.md", contradict=True) is None
    records = _records(tmp_path / "bound", ConfidenceTracker(ConfidenceConfig()))
    assert records.preview_confidence_change("notebooks/a.md", contradict=True) == (0.5, pytest.approx(0.25), False)
    assert records.preview_confidence_change("notebooks/a.md", contradict=False) == (0.5, pytest.approx(0.65), False)
    await records.contradict_entry("notebooks/a.md")
    assert records.preview_confidence_change("notebooks/a.md", contradict=True) == (pytest.approx(0.25), 0.0, True)


# --- the recorder -----------------------------------------------------------------------------------------------


async def test_a_divergence_records_both_directions_with_trigger_evidence_holder_and_time(tmp_path: Path) -> None:
    tracker = ConfidenceTracker(ConfidenceConfig())
    recorder, store = await _recorder(tmp_path, _records(tmp_path / "records", tracker))
    other = "notebooks/Keiko/warp-core.md"
    written = await recorder.record_divergence(
        _divergence(_match(_PEER, "Reyes", 0.1), _match(other, "Keiko", 0.2)), anchor_path=_ANCHOR, anchor_holder="Bones",
    )
    rows = await store.read()
    assert written == 4 == len(rows)
    assert {(r.target_id, r.holder, r.evidence_ids) for r in rows} == {
        (_ANCHOR, "Bones", (_PEER,)), (_PEER, "Reyes", (_ANCHOR,)), (_ANCHOR, "Bones", (other,)), (other, "Keiko", (_ANCHOR,)),
    }
    for r in rows:
        assert (r.recorded_wall, r.trigger_kind, r.hook, r.target_kind) == (1_000.0, TRIGGER_AD554_DIVERGENCE, HOOK_CONTRADICT_ENTRY, "record")
        assert (r.confidence_before, r.would_auto_supersede) == (0.5, False)
        assert r.confidence_would_be == pytest.approx(0.25)
        assert r.detail["topic"] == "warp-core"
    assert sorted(r.detail["pair_similarity"] for r in rows) == [0.1, 0.1, 0.2, 0.2]
    assert tracker.get_all_entries() == {}  # nothing applied: no entry created or changed
    raw = (tmp_path / BELIEF_SHADOW_DB).read_bytes()
    assert b"SECRET-BODY" not in raw and b"SECRET-FM" not in raw


async def test_no_divergence_and_unusable_matches_record_nothing(tmp_path: Path) -> None:
    recorder, store = await _recorder(tmp_path, None)
    not_flagged = {**_divergence(_match(_PEER, "Reyes")), "divergence_detected": False}
    assert await recorder.record_divergence(not_flagged, anchor_path=_ANCHOR, anchor_holder="Bones") == 0
    for unusable in (_match(_ANCHOR, "Bones"), _match("", "Nobody"), _match(None, "NoPath")):
        assert await recorder.record_divergence(_divergence(unusable), anchor_path=_ANCHOR, anchor_holder="Bones") == 0
    assert await store.read() == []
    # without a tracker the figures are unknown (NULL), not invented
    assert await recorder.record_divergence(_divergence(_match(_PEER, "Reyes")), anchor_path=_ANCHOR, anchor_holder="Bones") == 2
    assert {(r.confidence_before, r.confidence_would_be, r.would_auto_supersede) for r in await store.read()} == {(None, None, None)}


async def test_each_write_deletes_rows_older_than_the_window(tmp_path: Path) -> None:
    clock = {"now": 10 * 86400.0}
    store = BeliefShadowStore(db_path=str(tmp_path / BELIEF_SHADOW_DB), retention_days=1, wall_fn=lambda: clock["now"])
    assert await store.start()
    recorder = BeliefShadowRecorder(store=store, records_store=None, wall_fn=lambda: clock["now"])
    await recorder.record_divergence(_divergence(_match(_PEER, "Reyes")), anchor_path=_ANCHOR, anchor_holder="Bones")
    clock["now"] += 2 * 86400.0
    await recorder.record_divergence(_divergence(_match(_PEER, "Reyes")), anchor_path=_ANCHOR, anchor_holder="Bones")
    assert {r.recorded_wall for r in await store.read()} == {12 * 86400.0}


class _SwitchFactory:
    """A ConnectionFactory that refuses to connect once ``refuse`` is set."""

    def __init__(self) -> None:
        self.refuse = False

    async def connect(self, db_path: str) -> Any:
        if self.refuse:
            raise OSError("AD-1426 test: the disk is gone")
        from probos.storage.sqlite_factory import default_factory

        return await default_factory.connect(db_path)


async def test_a_failed_write_is_logged_and_reported_as_zero_never_raised(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    factory = _SwitchFactory()
    store = BeliefShadowStore(db_path=str(tmp_path / BELIEF_SHADOW_DB), retention_days=90, connection_factory=factory)
    assert await store.start()
    recorder = BeliefShadowRecorder(store=store, records_store=None)
    factory.refuse = True
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.belief_shadow_store"):
        assert await store.append([_a_row()]) == 0
        assert await recorder.record_divergence(_divergence(_match(_PEER, "Reyes")), anchor_path=_ANCHOR, anchor_holder="Bones") == 0
    assert "rows were not recorded: the store could not be opened" in caplog.text
    factory.refuse = False
    broken = MagicMock(spec=RecordsStore)
    broken.preview_confidence_change.side_effect = RuntimeError("AD-1426 test: the tracker broke")
    failing = BeliefShadowRecorder(store=store, records_store=broken)
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.belief_shadow"):
        assert await failing.record_divergence(_divergence(_match(_PEER, "Reyes")), anchor_path=_ANCHOR, anchor_holder="Bones") == 0
    assert "was not recorded in the belief shadow ledger" in caplog.text
    assert await store.read() == []


class _CloseRaises:
    def __init__(self, db: Any) -> None:
        self._db = db

    def __getattr__(self, name: str) -> Any:
        return getattr(self._db, name)

    async def close(self) -> None:
        await self._db.close()
        raise OSError("AD-1426 test: close failed")


class _CloseRaisesFactory:
    async def connect(self, db_path: str) -> Any:
        from probos.storage.sqlite_factory import default_factory

        return _CloseRaises(await default_factory.connect(db_path))


async def test_a_connection_that_fails_to_close_does_not_stop_start(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    store = BeliefShadowStore(db_path=str(tmp_path / BELIEF_SHADOW_DB), retention_days=90, connection_factory=_CloseRaisesFactory())
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.belief_shadow_store"):
        assert await store.start() is True
    assert store.ready and "did not close cleanly" in caplog.text


async def test_a_connection_that_fails_to_close_still_reports_the_committed_rows(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    store = BeliefShadowStore(db_path=str(tmp_path / BELIEF_SHADOW_DB), retention_days=90, wall_fn=lambda: 1.0, connection_factory=_CloseRaisesFactory())
    assert await store.start() is True
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.belief_shadow_store"):
        assert await store.append([_a_row()]) == 1
    assert "did not close cleanly" in caplog.text
    assert len(await _stored(tmp_path)) == 1


# --- the proactive notebook path (the seam) ---------------------------------------------------------------------


def _seed_peer(root: Path) -> None:
    folder = root / "notebooks" / "Reyes"
    folder.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat()
    front = {"author": "Reyes", "department": "engineering", "topic": "warp-core", "updated": now, "created": now,
             "classification": "department", "status": "draft"}
    body = "plasma conduit coolant flow nominal readings steady"
    (folder / "warp-core.md").write_text(f"---\n{yaml.dump(front, sort_keys=False)}---\n\n{body}", encoding="utf-8")


def _agent() -> Any:
    agent = MagicMock(spec=BaseAgent)
    agent.id = "bones-id"
    agent.callsign = "Bones"
    agent.agent_type = "medical"
    return agent


def _seam_runtime(records: RecordsStore, trust: TrustNetwork) -> Any:
    rt = MagicMock(spec=ProbOSRuntime)
    records.write_notebook = AsyncMock(return_value=_ANCHOR)  # type: ignore[method-assign]
    records.check_notebook_similarity = AsyncMock(return_value={  # type: ignore[method-assign]
        "action": "write", "reason": "no_existing_entry", "existing_path": None, "existing_content": None,
        "similarity": 0.0, "revision": 0, "created_iso": None, "updated_iso": None, "existing_metrics": {},
    })
    rt._records_store = records  # the real AD-554 scan runs over the seeded peer notebook
    rt.config = SystemConfig()
    rt.ontology = MagicMock()
    rt.ontology.get_agent_department = MagicMock(return_value="medical")
    rt.ward_room = MagicMock()
    rt.ward_room.get_endorsements_for = AsyncMock(return_value=[])
    rt.trust_network = trust
    rt.ward_room_router = MagicMock()
    rt.ward_room_router.extract_endorsements = MagicMock(return_value=(None, []))
    return rt


async def _run_seam(root: Path, *, armed: bool, trust: TrustNetwork) -> tuple[Any, BeliefShadowRecorder | None, ConfidenceTracker]:
    from probos.proactive import ProactiveCognitiveLoop

    tracker = ConfidenceTracker(ConfidenceConfig())
    records = _records(root / "records", tracker)
    _seed_peer(root / "records")
    (root / "data").mkdir()
    recorder = await build_belief_shadow(_ON if armed else BeliefRevisionConfig(), data_dir=root / "data", records_store=records)
    rt = _seam_runtime(records, trust)
    loop = ProactiveCognitiveLoop(interval=60)
    loop.set_runtime(rt)
    loop.set_belief_shadow(recorder)
    await loop._extract_and_execute_actions(_agent(), _NOTE)
    return rt, recorder, tracker


def _emitted(rt: Any) -> list[tuple[Any, ...]]:
    out = []
    for call in rt.emit_event.call_args_list:
        event = call.args[0] if call.args else None
        out.append((type(event).__name__, tuple(getattr(event, "agents", ()) or ()), getattr(event, "topic", None), getattr(event, "similarity", None)))
    return out


async def test_the_notebook_seam_records_the_divergence_and_moves_no_trust_and_no_confidence(tmp_path: Path) -> None:
    trust = TrustNetwork()
    for agent_id in ("bones-id", "reyes-id"):
        trust.create_with_prior(agent_id, 3.0, 2.0)
    raw_before, events_before = trust.raw_scores(), len(trust.get_recent_events())
    rt, recorder, tracker = await _run_seam(tmp_path, armed=True, trust=trust)
    assert recorder is not None
    assert ("DivergenceDetectedEvent", ("Bones", "Reyes"), "warp-core") in [e[:3] for e in _emitted(rt)]
    rows = await _stored(tmp_path / "data")
    assert {(r.target_id, r.holder, r.evidence_ids) for r in rows} == {(_ANCHOR, "Bones", (_PEER,)), (_PEER, "Reyes", (_ANCHOR,))}
    assert {(r.trigger_kind, r.confidence_before, r.would_auto_supersede) for r in rows} == {(TRIGGER_AD554_DIVERGENCE, 0.5, False)}
    assert trust.raw_scores() == raw_before  # Watchman rule 5
    assert len(trust.get_recent_events()) == events_before
    assert tracker.get_all_entries() == {}  # shadow: no confidence entry created or changed


async def test_off_the_same_seam_writes_no_file_and_emits_what_armed_emits(tmp_path: Path) -> None:
    armed_rt, _, _ = await _run_seam(tmp_path / "armed", armed=True, trust=TrustNetwork())
    off_rt, recorder, _ = await _run_seam(tmp_path / "off", armed=False, trust=TrustNetwork())
    assert recorder is None
    assert list((tmp_path / "off" / "data").iterdir()) == []
    assert _emitted(off_rt) == _emitted(armed_rt) != []
    keys = ("callsign", "topic_slug", "content", "department", "classification")  # metrics may hold per-run mock values
    written = [{k: rt._records_store.write_notebook.call_args.kwargs[k] for k in keys} for rt in (off_rt, armed_rt)]
    assert written[0] == written[1]


# --- trust neutrality and reset ---------------------------------------------------------------------------------


def test_the_new_modules_reach_no_trust_or_confidence_writer() -> None:
    writers = {"record_outcome", "record_outcome_once", "confirm_entry", "contradict_entry", "confirm", "contradict", "update_episode_metadata"}
    for name in ("belief_shadow.py", "belief_shadow_store.py"):
        tree = ast.parse((_COGNITIVE / name).read_text(encoding="utf-8"))
        modules = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        modules |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        assert not any(m.startswith("probos.consensus") for m in modules), name
        called = {n.func.attr for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
        assert not called & writers, (name, called & writers)


def test_recommissioning_removes_the_ledger_and_a_soft_reset_keeps_it() -> None:
    from probos.__main__ import RESET_TIERS, _file_purpose

    assert BELIEF_SHADOW_DB in RESET_TIERS[2]["files"]
    assert BELIEF_SHADOW_DB not in RESET_TIERS[1]["files"]
    assert _file_purpose(BELIEF_SHADOW_DB) == "Belief revision shadow ledger"
```

| # | Case | Proves | Acceptance |
|---|---|---|---|
| 1 | `test_off_is_the_default_and_builds_nothing` | default off; off builds nothing, no file | A1 |
| 2 | `test_on_builds_a_recorder_over_a_new_version_1_file` | armed: version 1 schema; an unstarted store writes nothing and creates no file | |
| 3 | `test_a_file_of_another_version_is_refused_and_left_unwritten` | version check before any write | |
| 4 | `test_a_versionless_file_holding_another_schema_is_refused` | foreign-file check | |
| 5 | `test_a_preview_is_the_next_change_and_changes_nothing` | preview equals the hook's next value, creates no entry; off returns default | |
| 6 | `test_the_records_preview_reads_the_bound_tracker_and_is_none_without_one` | records preview; supersede flag | |
| 7 | `test_a_divergence_records_both_directions_with_trigger_evidence_holder_and_time` | rows, figures, no content, nothing applied | A2 (AD-554) |
| 8 | `test_no_divergence_and_unusable_matches_record_nothing` | no false rows; NULL figures without a tracker | A2 |
| 9 | `test_each_write_deletes_rows_older_than_the_window` | retention | |
| 10 | `test_a_failed_write_is_logged_and_reported_as_zero_never_raised` | log-and-degrade at store and recorder | |
| 11 | `test_the_notebook_seam_records_the_divergence_and_moves_no_trust_and_no_confidence` | the seam: real scan through `_extract_and_execute_actions` to stored rows; trust and confidence unmoved | A2, A4 |
| 12 | `test_off_the_same_seam_writes_no_file_and_emits_what_armed_emits` | off at the seam: no file, same events and same write | A1 |
| 13 | `test_the_new_modules_reach_no_trust_or_confidence_writer` | no trust import, no writer call in the new modules | A4 |
| 14 | `test_recommissioning_removes_the_ledger_and_a_soft_reset_keeps_it` | reset tiers | |
| 15 | `test_a_connection_that_fails_to_close_does_not_stop_start` | a close failure is logged, not raised, in start | |
| 16 | `test_a_connection_that_fails_to_close_still_reports_the_committed_rows` | append counts the committed rows despite a failed close | |

## 8. Checks and mutation table

**Focused command** (after applying, and on the frozen candidate as the consolidated focused check):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1426_s1_belief_shadow.py tests/test_ad444_confidence_scoring.py tests/test_ad554_realtime_convergence.py tests/test_ad583_wrong_convergence.py tests/test_ad1157_notebook_classification.py tests/test_records_store.py tests/test_proactive.py tests/test_ad1346_admission_store_census.py tests/test_ad1256_store_registry.py tests/test_ad1265_backup_coverage.py tests/test_config_reference_current.py tests/test_ad1185_config_profiles.py tests/test_ad1270e1_config_facade.py tests/test_ad1270e2f_knowledge_models.py tests/test_reset_integration.py tests/test_ad1340_s1_restore_reset.py tests/test_bf902_fts_reconciliation.py tests/test_layer_boundaries.py tests/test_ad1184_ad_ledger.py tests/test_ad1270a_startup_receipts.py tests/test_new_crew_auto_welcome.py tests/test_ad641d_deliberation.py tests/test_bf235_stale_identity_cache.py tests/test_bf908_crew_scope_token.py tests/test_ad1152_agentic_correlation.py tests/test_issue1419_failed_start_rollback.py -q -n 0 -p no:randomly
```

**Measured duration.** `tests/fixtures/file_durations.json` (last written at `f74dbee1f`, 2026-10-02) lists 18 of the first 24 files: 198.8 s in sum, of which `test_ad1256_store_registry.py` is 112.8 s, `test_ad1185_config_profiles.py` 29.7 s, `test_records_store.py` 23.2 s, `test_ad1270e1_config_facade.py` 11.5 s and `test_ad1157_notebook_classification.py` 11.0 s. Six files are newer than that record and have no figure: the new file, `test_ad1346_admission_store_census.py`, `test_ad1340_s1_restore_reset.py`, `test_bf902_fts_reconciliation.py`, `test_ad1270a_startup_receipts.py`, `test_bf908_crew_scope_token.py`. Revision 1 adds two files to the command (`test_ad1152_agentic_correlation.py`, `test_issue1419_failed_start_rollback.py`), also without a figure. Record the measured total in the build report.

**How the set is built** (section 17, C1 to C7): every touched test file; the AD-444 and AD-554 tests; the files that drive `_extract_and_execute_actions` with a notebook block (`test_ad1157`, `test_records_store`, `test_proactive`); the census, registry, backup and config gates; the reset-tier files; the five files that call `finalize_startup(`; the layer and ledger tests. The other 14 files that call `_extract_and_execute_actions` (section 17, C3) construct the loop without `set_belief_shadow`, so the new branch is skipped for them; they go to the broad gate.

**Limit of this command.** `ProbOSRuntime.start` now calls `build_belief_shadow` on every boot; off, it returns before building anything. No text search lists every test that boots a real runtime; the broad gate is the complete check.

**Preflight checks:**

```
d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_store_registry.py --check
d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_architecture_principles.py --check
d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_config_reference.py --check
d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_config_profiles.py --check
d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_config_facade.py --check
```

- Store registry: one declaration and one store module more than the base; undeclared and baselined unchanged. The base line was not measured for this draft (no script but `ad_ceiling.py` may run under the bridge); record both lines in the build report.
- Architecture: no new row. `BeliefShadowStore` has 5 direct methods (`__init__`, `ready`, `start`, `append`, `read`), `BeliefShadowRecorder` 3, `ConfidenceTracker` 12 (9 at the base plus 3), against the limit of 15. No `create_task`. No direct `aiosqlite.connect`.
- Config profiles: the census counts of P-S6 are the checker's own measure; if it reports other numbers, the checker is right and the block is wrong: record the measured numbers and amend the block, not the checker.

**Collected cases:** new file 16; every other file unchanged.

**B1, red on base** (the test edits applied to the base source):

| Test | First failing line at the base |
|---|---|
| all 16 cases of `test_ad1426_s1_belief_shadow.py` | collection: the import of `probos.cognitive.belief_shadow` (`ModuleNotFoundError`) |
| `test_ad1346_admission_store_census.py::test_every_file_with_a_sql_write_statement_is_a_row_and_every_row_is_one` | `:110`: the new row names a file with no SQL write |

**Mutation table:** this is the campaign of record. Each mutant is a single-line anchor, replaced in place with a `.mutbak` sibling and restored in `finally`. K1: `pytest tests/test_ad1426_s1_belief_shadow.py -q -n 0 -p no:randomly`. K2: `pytest tests/test_ad444_confidence_scoring.py -q -n 0 -p no:randomly`. Run the unmutated baseline first. An anchor that is not found is INERT.

| # | File | Anchor (occurrence) | Mutant | Property | Killed by |
|---|---|---|---|---|---|
| M1 | confidence_tracker.py | `        return max(0.0, self.get_confidence(entry_path) - self._config.contradict_delta)` | `        return self.get_confidence(entry_path)` | preview is the hook's arithmetic | K1 case 5 |
| M2 | confidence_tracker.py | `        entry.confidence = self.preview_contradict(entry_path)` | `        entry.confidence = self.preview_confirm(entry_path)` | contradict lowers | K1 case 5; K2 |
| M3 | confidence_tracker.py | `        return min(1.0, self.get_confidence(entry_path) + self._config.confirm_delta)` | `        return self.get_confidence(entry_path)` | confirm preview | K1 case 5 |
| M4 | confidence_tracker.py | `        return self._config.enabled and confidence < self._config.auto_supersede_threshold` | `        return False` | supersede flag | K1 case 6 |
| M5 | records_store.py | `        if tracker is None:` | `        if False:` | None without a tracker | K1 case 6 |
| M6 | belief_shadow_store.py | `            if version not in (0, SCHEMA_VERSION):` | `            if False:` | version refused | K1 case 3 |
| M7 | belief_shadow_store.py | `                if await _scalar(db, "SELECT count(*) FROM sqlite_master"):` | `                if False:` | foreign file refused | K1 case 4 |
| M8 | belief_shadow_store.py | `        self._ready = True` | `        pass` | a started store writes | K1 case 7 |
| M9 | belief_shadow_store.py | `        if not rows or not self._ready:` | `        if not rows:` | an unstarted store creates no file | K1 case 2 |
| M10 | belief_shadow_store.py | `            await db.execute(_PRUNE, (self._wall_fn() - self._retention_seconds,))` | `            pass` | retention | K1 case 9 |
| M11 | belief_shadow_store.py | `            return 0` (2nd occurrence: the connect failure in `append`; the 1st is `append`'s guard, the 3rd its write failure) | `            raise` | a failed open is logged, not raised | K1 case 10 (the direct `store.append` call raises) |
| M12 | belief_shadow.py | `        if not conv_result.get("divergence_detected"):` | `        if False:` | no divergence, no row | K1 case 8 |
| M13 | belief_shadow.py | `                if not isinstance(path, str) or not path or path == anchor_path:` | `                if False:` | unusable match skipped | K1 case 8 (the anchor-self match writes 2) |
| M14 | belief_shadow.py | `                rows.append(self._contradict_row(now, path, str(match.get("callsign") or ""), anchor_path, detail))` | `                pass` | both directions | K1 cases 7, 11 |
| M15 | belief_shadow.py | `        before, after, supersede = preview if preview is not None else (None, None, None)` | `        before, after, supersede = (None, None, None)` | figures recorded | K1 cases 7, 11 |
| M16 | belief_shadow.py | `            evidence_ids=(evidence,),` | `            evidence_ids=(target,),` | evidence ids | K1 cases 7, 11 |
| M17 | belief_shadow.py | `            return 0` (2nd occurrence: the recorder's `except`) | `            raise` | the recorder raises nothing | K1 case 10 |
| M18 | belief_shadow.py | `    if config.enabled is not True:` | `    if False:` | off builds nothing | K1 cases 1, 12 |
| M19 | belief_shadow.py | `    if not await store.start():` | `    if False:` | a refused store gives None | K1 case 3 |
| M20 | proactive.py | `                            if self._belief_shadow is not None:` | `                            if False:` | the seam records | K1 case 11 |
| M21 | proactive.py | `                                    conv_result, anchor_path=_notebook_path, anchor_holder=callsign,` | `                                    conv_result, anchor_path="", anchor_holder=callsign,` | the anchor is the written path | K1 case 11 |
| M22 | __main__.py | `            "belief_shadow.db",` | `            "belief_shadow.db.unused",` | tier 2 removes it | K1 case 14 |
| M23 | runtime.py | `        self.belief_shadow = await build_belief_shadow(` | `        self.belief_shadow = None and build_belief_shadow(` | the runtime builds the recorder | **not unit-killed**: review + live check L1 |
| M24 | finalize.py | `        proactive_loop.set_belief_shadow(getattr(runtime, "belief_shadow", None))` | `        pass` | the loop receives it | **not unit-killed**: review + live check L2 |
| M25 | belief_shadow_store.py | `            await _release(db)` (1st occurrence: the `finally` of `start`) | `            await db.close()` | start raises nothing | K1 case 15 |
| M26 | belief_shadow_store.py | `            await _release(db)` (2nd occurrence: the `finally` of `append`) | `            await db.close()` | append raises nothing | K1 case 16 |

M11 and M17 count `return 0` lines (12 spaces) by occurrence: `belief_shadow_store.py` has three, all in `append`; `belief_shadow.py` has two (the no-divergence return, then the `except`). M25 and M26 count the `await _release(db)` lines (12 spaces) by occurrence: both are `finally` blocks, `start`'s first and `append`'s second. Record each mutant as KILLED, SURVIVED, INERT or INVALID, with the killing case.

Revision 2: round 1's campaign recorded M11 SURVIVED. Case 10 reached `append` only through the recorder, whose `except` hid the raise. That was a test gap, not a code defect; case 10 now calls the store directly.

## 9. Phases (the orchestrator; checkpoint after each)

1. **Preconditions.** `git rev-parse HEAD`; `git diff --stat HEAD` shows only this contract. Each SEARCH of section 6 matches exactly once. A Glob for `src/probos/cognitive/belief_shadow*.py` and `tests/test_ad1426*` returns nothing.
2. **Apply.** Checkpoints: the method counts of section 8; `pytest --collect-only -q tests/test_ad1426_s1_belief_shadow.py` lists 16; both regenerations run and their `--check` passes.
3. **Run the focused command and the preflight checks** (section 8).
4. **Mutation campaign** M1 to M22, M25 and M26. Restore every file and confirm with `git diff --stat` that the tree matches the end of step 2.
5. **Trackers.** Substitute `YYYY-MM-DD` in P-T1 and P-T2; run `gen_ad_ledger.py`, then `--check`, then `git diff --check`.
6. **Stage** the section 4 paths by name. Checkpoint: `git diff --cached --stat` lists exactly 22 files (18 code, data and generated; 4 trackers), none with more than 200 deletions.

## 10. Gate (main session only)

1. Merge main into the branch first, then regenerate the ledger pair (`gen_ad_ledger.py`, then `--check`) and, if main moved `config.py` or `config_models/`, rerun both config regenerations.
2. Run the focused command on the frozen candidate.
3. Run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label ad-1426-s1` and repair each cheap failure; then make both commits locally.
4. Read **Selected gate status** in `.github/agents/orchestrator.agent.md`. While it does not read `in effect from ...`, run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1426-s1 --receipt logs/gates/ad-1426-s1.receipt.json` without `--workers` (**Gate workers**).
5. Before the merge into main, run `d:/ProbOS/.venv/Scripts/python.exe scripts/nightly_status.py --check-merge`. Exit 3 means the PR waits.

Any change after the gate invalidates it.

## 11. Review (one round, `git diff --cached`)

Brief the Diff Reviewer with properties to verify:
- With `belief_revision.enabled` false, no new code path runs past one comparison: `build_belief_shadow` returns before constructing a store; `ProactiveCognitiveLoop._belief_shadow` stays None; the divergence branch's new block is skipped; `write_notebook`'s call and kwargs are unchanged (only its return value is now kept).
- `confirm`, `contradict` and `auto_supersede_check` return exactly what they returned at the base for every input, enabled or not; `preview_*` and `get_confidence` create no entry.
- `RecordsStore.preview_confidence_change` returns None exactly when `_confidence_tracker is None` and otherwise calls only `get_confidence`, `preview_*` and `would_auto_supersede`.
- `belief_shadow_store.py` writes nothing before the version and foreign-object checks pass; the schema and `user_version` are set in one transaction; it holds no UPDATE; every connection it opens is closed in `finally`; only `read()` may raise.
- `BeliefShadowRow` and the stored row hold no notebook or episode content: `detail` is built from `divergence_topic` and a match's `similarity` only; `content` and `frontmatter` of a match are never read.
- `record_divergence` raises no `Exception`, writes two rows per usable match (one per direction), and skips a match whose `path` is not a non-empty string or equals the anchor.
- The recorder call is the first statement of the divergence branch, so the event, Bridge alert, quality metric and log line still run after it, and a failure of the alert cannot drop the row.
- No new code calls a trust method, a confidence writer (`confirm`, `contradict`, `confirm_entry`, `contradict_entry`) or an episodic writer.
- The declaration's `owner_module` and `owner_symbol` resolve; the AD-1346 census row and counts match the one new SQL-write file; tier 2 lists `belief_shadow.db` and tier 1 does not.
- The `config-profiles.yaml` census numbers are those `check_config_profiles.py --check` measures; the regenerated reference and facade baseline differ from the base only by the new model and field.
- Every condition stated in a docstring or comment is the check the code makes (section 16, "Conditions").
- The consumers that must accept the change: the proactive notebook path (`proactive.py:3334-3625`) and the 17 test files that drive `_extract_and_execute_actions`; `finalize_startup` and the five test files that call it; the AD-444 tests; the store registry and the AD-1346 census; the config reference, profile and facade checks; S2 to S4 through section 1.

## 12. PR body

> AD-1426 S1 (`Refs #2074`; #2074 stays open for S2 to S4): adds `belief_revision.enabled` (default false). Armed, each AD-554 notebook divergence is written to a new append-only shadow ledger, `belief_shadow.db` (`BeliefShadowStore`, through the `ConnectionFactory`, declared as `cognitive.belief-shadow`), as the confidence change `contradict_entry` would make, in both directions per divergent pair, with the trigger, the target path and its author, the evidence path, the topic, the similarity and the time. Nothing is applied: no confidence, recall weight or trust value moves, and no content is stored. Off, nothing is built and no file is created. Tests: `tests/test_ad1426_s1_belief_shadow.py` (16). Review: <rounds and outcome>. Gate: `ad-1426-s1`, <full | selected, <n> targets | full fall-back: <reasons>>; receipt `logs/gates/ad-1426-s1.receipt.json`. **The flag stays off after the merge; arming it on the vessel starts the shadow trial and is the Captain's decision.** Live checks once armed and restarted: L1, the boot log shows `AD-1426: the belief shadow ledger records at` and the data directory holds `belief_shadow.db` with `PRAGMA user_version` 1; L2, after the next AD-554 divergence (`AD-554: Divergence detected!` in the log), `SELECT trigger_kind, target_id, holder, evidence_ids FROM belief_shadow_event` (read-only) shows two rows for it. Remaining on #2074: S2 (AD-403 and episode links), S3 (AD-583f), S4 (the corroboration tool). Recorded, left for later: `belief_shadow.py:65` evaluates `.get` before the `try`; it cannot fail today because `proactive.py:3600` evaluates it first; move it inside the `try` when a second caller appears (S2); the 26-file focused run's pytest process did not exit by itself after its summary (non-daemon aiosqlite worker threads left by another file of the set; the new file alone exits in 2.8 s).

## 13. What this does not change

- AD-444's thresholds and deltas (`ConfidenceConfig`, `config_models/operations.py:481-490`); no hook is called.
- `dreaming.py`, `dream_adapter.py`, `contradiction_detector.py` (S2); `ward_room/_helpers.py`, `observable_state.py` (S3); `social_verification.py`, `tools/` (S4); `episodic.py`, `types.py` (S2).
- Recall, its weights and `Episode.confidence`; trust; the Bridge alert and BF-1017's cooldown (#1909); the open-conflict state (AD-1427, #2075).
- `config/system.yaml` and every profile: nothing arms the flag.
- No apply step (design point 4 of #2074).

## 14. Tracking

- `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2), the ledger pair (regenerated).
- `docs/development/roadmap.md`: no row (no BF).
- Epic #2073: its checklist line for #2074 is ticked only when S4 merges.

## 15. Acceptance criteria

- The 16 new tests pass and every focused file stays green.
- Off: no file, no recorder, the seam emits what it emits armed (cases 1, 12). Armed: both directions of a real AD-554 divergence are stored with trigger, hook, target, holder, figures, evidence ids and time, and no trust or confidence value moves (cases 7, 11, 13).
- The five preflight checks are green with the counts of section 8.
- M1 to M22, M25 and M26 KILLED; M23 and M24 are covered by review and the live checks.
- No file outside section 4 changed.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 16. Verified Against Codebase (2026-12-16, origin/main `6e55ff9f`)

| Claim | Location |
|---|---|
| AD-444 hooks, tracker binding, initialise on write | `knowledge/records_store.py:709-721`, `:892-893`, `:932-934`, `:936-940`, `:942-946`, next method `:948` |
| Tracker arithmetic, enabled guard, no entry from `get_confidence` | `knowledge/confidence_tracker.py:22-27`, `:29-38`, `:40-47`, `:49-58`, `:60-69`, `:71-75` |
| Tracker defaults | `config_models/operations.py:481-490` (`default_confidence` 0.5, `confirm_delta` 0.15, `contradict_delta` 0.25, `auto_supersede_threshold` 0.1) |
| Tracker built and bound | `startup/dreaming.py:96-100`, `:218-219`, `:227-228`; dream step 10 only counts (`cognitive/dreaming.py:1550-1560`) |
| AD-554 scan and its result | `records_store.py:1297-1310`, `:1316-1331`, `:1346-1351` (skips self), `:1387-1414` (match keys incl. `path`, `content`, `frontmatter`), `:1503-1510` (`content` stripped from `divergence_matches`) |
| Notebook path, anchor path | `records_store.py:1014-1025`, `:1053` |
| Proactive notebook path | `proactive.py:3334-3348` (department), `:3485-3493` (write), `:3505-3526` (scan call), `:3594-3622` (divergence branch), `:3624-3625` (catch-all, debug), `:4121-4146` (alert) |
| Loop constructor and setters | `proactive.py:64-69`, `:771-818` (`:804`), `:824-830`, `:926-928`; `_extract_and_execute_actions` `:3226-3231` |
| finalize wiring | `startup/finalize.py:4488` (`finalize_startup`), `:4689-4695`, `:4702-4704` (`getattr` precedent), `:4741-4743` |
| Runtime insertion point | `runtime.py:673` (`_data_dir`), `:2834` (`start`; next method `:3941`), `:3117` (`_records_store`), `:3142-3144`; `config.belief_revision` read through `self.config` as at `:3128` |
| Config placement and exports | `config_models/knowledge.py:10` (`Field` imported), `:403-421`, `:424-425`; `config_models/__init__.py:102-126`, `:207-224`; `config.py:108-131`, `:3960-3962` |
| Config preflight phases | `scripts/run_test_gate.py:1225-1258` (config-reference, config-profiles, config-facade, store-registry, architecture-fitness); `scripts/check_config_profiles.py:9-14` (a new default-False flag needs a row); `scripts/check_config_facade.py:134-137` (`--update-baseline`); `scripts/gen_config_reference.py:7-14` |
| Profile manifest | `docs/development/config-profiles.yaml:14-25`, `:695-718` (`research-treatment` precedent `:695-705`), `:719` |
| Store template | `cognitive/drill_calendar_store.py:164-186` (version, foreign objects, one-transaction schema), `:252-255` (`_scalar`) |
| Connection factory | `storage/sqlite_factory.py:18-42`; `protocols.py:325-369` |
| Declarations | `cognitive/storage_declarations.py:1-15`, `:290-314` (`FEATURE_GATED`, `BOUNDED`/`UNBOUNDED` in use), `:315-340` |
| Reset tiers | `__main__.py:2874-2905` (tier 2 `:2883-2905`), `:2989-2998` |
| AD-1346 census | `tests/fixtures/ad1346_store_census.py:113-117`; `tests/test_ad1346_admission_store_census.py:106-113` |
| Trust API | `consensus/trust.py:250-258` (constructor defaults), `:358` (`create_with_prior`), `:372` (`record_outcome`), `:1037` (`get_recent_events`), `:1107-1120` (`raw_scores`) |
| Layering | `tests/test_layer_boundaries.py:49-51` (`cognitive` may import `knowledge`) |
| S2 inputs | `cognitive/contradiction_detector.py:1-6`, `:19-34`, `:100-123`; `dream_adapter.py:301-311`; `cognitive/dreaming.py:523-530`; `runtime.py:3308`; `types.py:691-721`, `:806-816`; `cognitive/episodic.py:1081-1107`, `:2494-2523`, `:3436-3477`, `:4498-4499`, `:4634-4643`, `:4712-4713` |
| S3 inputs | `ward_room/_helpers.py:86-183`; `cognitive/observable_state.py:21-28`; `social_verification.py:76-82` |
| S4 inputs | `cognitive/social_verification.py:26-41`, `:59-69`, `:317-335`, `:337-353`, `:398-421`, `:481-489`, `:701-732`; `config_models/knowledge.py:403-421`; `startup/cognitive_services.py:741-747`; `tools/drill_query_tool.py:36`, `:365`; `cognitive/agentic_dispatch.py:152-159`, `:3703-3712`; `cognitive/agent_mode.py:80`; `tools/effect_tiers.py:31-37`; `runtime.py:3816-3818` |
| Ledger status words | `scripts/gen_ad_ledger.py:126-132`, head window `:139` |
| Tracker anchors | `PROGRESS.md:1-3`; `DECISIONS.md:11-13` |
| Line endings | `git ls-files --eol`: `DECISIONS.md`, `PROGRESS.md`, `docs/development/config-profiles.yaml`, `src/probos/__main__.py`, `src/probos/cognitive/storage_declarations.py`, `src/probos/config.py`, `src/probos/config_models/knowledge.py`, `src/probos/knowledge/confidence_tracker.py`, `src/probos/knowledge/records_store.py`, `src/probos/proactive.py`, `src/probos/runtime.py`, `src/probos/startup/finalize.py`, `tests/fixtures/ad1346_store_census.py`, `tests/test_ad1346_admission_store_census.py`, `src/probos/config_models/__init__.py`: all `i/lf w/crlf` (15 files) |
| Issues | `gh issue view 2074`: open, no labels, no comments; `gh issue view 2073`: open, the #2074 line unticked |
| AD ceiling | `scripts/ad_ceiling.py`: ceiling AD-1431 (GitHub titles), next AD-1432; AD-1426 is the Captain's title allocation |

**Conditions, as the code checks them:**

| Statement | Check |
|---|---|
| off builds nothing | `config.enabled is not True` |
| a refused store gives no recorder | `not await store.start()` |
| `start()` refuses a version | `version not in (0, SCHEMA_VERSION)` |
| `start()` refuses a foreign file | `version == 0` and `SELECT count(*) FROM sqlite_master` is non-zero |
| `start()` writes the schema | `version == 0` and no schema object |
| `append()` writes nothing | `not rows or not self._ready` |
| `read()` returns [] | `not self._ready` |
| a row is past retention | `recorded_wall < wall_fn() - retention_days * 86400` |
| the recorder records | `conv_result.get("divergence_detected")` is truthy |
| a match is skipped | `not isinstance(path, str) or not path or path == anchor_path` |
| figures are NULL | `self._records is None` or `preview_confidence_change` returned None (`_confidence_tracker is None`) |
| would auto-supersede | `enabled and confidence < auto_supersede_threshold` |
| the loop records | `self._belief_shadow is not None`, inside `if conv_result.get("divergence_detected"):` |

## 17. Absence Verified and focused-set census (2026-12-16 at `6e55ff9f`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| A1 | No caller of the five hooks by name | Grep `confirm_entry\|contradict_entry\|mark_contradicted\|check_corroboration\|get_verification_context` in `src`, `config`, `scripts` | `src`: the definitions only (`records_store.py:936`, `:942`; `types.py:806`; `social_verification.py:337`, `:701`) plus `social_verification.py:712` (docstring) and `:715` (the one internal call). `config`: none (the `corroborat` hits are thresholds and standing-order prose). `scripts`: none. `tests`: 33 hits in 4 files (`test_ad444_confidence_scoring.py` 2, `test_ad871_provenance_envelope.py` 8, `test_bf920_cross_agent_verification.py` 2, `test_social_verification.py` 21) | yes, by name |
| A1b | No caller by a string literal of those names | Grep `["'](confirm\|contradict\|mark_contra\|check_corrob\|get_verif)` in `src` | 63 hits; none names a hook (they are `confirmed_*`, `confirmation_*`, `"confirm"` MCP tiers, `contradictions` report keys, `contradicted_by_json`, `"contradicts"` in `retroactive_evolver.py:209`) | yes, for literals |
| A1c | Callers by a computed name | Grep `getattr\([^)]*,\s*(name\|method\|attr\|fn_name\|method_name\|handler_name)\b` in `src/probos` | 54 sites in 29 files, **not read** | **not established**. S1 does not depend on it: S1 calls no hook. It bears only on the blind spot "every tracked entry holds 0.5" |
| A2 | One AD-554 producer | Grep `check_cross_agent_convergence` in `src` | `records_store.py:1297` (definition), `proactive.py:3515` (the call); `events.py:977` and `tools/publish_finding_tool.py:128` are comments | yes |
| A3 | Names are free | Glob `src/probos/cognitive/belief_shadow*`, `tests/test_ad1426*`, `prompts/ad-1426*` before this draft; Grep `belief_shadow\|belief_revision\|BeliefRevision` in `src` and `tests` | none | yes |
| A4 | The divergence branch moves no trust today | Read `proactive.py:3594-3622` | event, alert, quality metric, log; no trust call. The proactive trust calls are `:1542` and `:1792`, in `_think_for_agent` (`:1403`), not in `_extract_and_execute_actions` | yes |
| A5 | No existing loop has a recorder | `ProactiveCognitiveLoop.__init__` (`:771-818`) gains `_belief_shadow = None`; the only setter call is P-W2 | every test that builds the loop with `ProactiveCognitiveLoop(...)` skips the new branch | yes |
| A6 | Nothing reads `contradicted_by` but persistence (for S2) | Grep `contradicted_by\|verification_count` in `src` | `episodic.py:2219` (comment), `:4498-4499` (write), `:4634-4643`, `:4712-4713` (read); `types.py:720-721`, `:724`, `:808`, `:812`, `:815`; `runtime.py:5062` (an unrelated `verification_count` dict key) | yes, by name |
| A7 | No reset test pins tier 2 by count | Grep `RESET_TIERS\[2\]` in `tests` | membership only: `test_ad1340_s1_restore_reset.py:293`, `test_bf902_fts_reconciliation.py:291`, `test_reset_integration.py:229` | yes |

| # | Census search | Hits | In the command |
|---|---|---|---|
| C1 | the confidence hooks and tracker in `tests` | A1 test hits; `test_ad444_confidence_scoring.py` | yes |
| C2 | `check_cross_agent_convergence` in `tests` | `test_ad554_realtime_convergence.py`, `test_ad583_wrong_convergence.py`, `test_ad1157_notebook_classification.py`, `test_bf940_s4_unparsed_frontmatter.py`, `test_bf959_records_readers_containment.py` (all call the store directly) | the first three; the last two read frontmatter and containment only, broad gate |
| C3 | `_extract_and_execute_actions(` in `tests` | 73 hits in 17 files | the three that drive notebook blocks (`test_ad1157`, `test_records_store`, `test_proactive`); the other 14 build the loop without a recorder (A5), broad gate |
| C4 | `finalize_startup(` in `tests` | 13 hits in 5 files | all five |
| C5 | `RESET_TIERS` / `_file_purpose` in `tests` | A7; `_file_purpose` in `test_ad1340_s1_restore_reset.py`, `test_bf902_fts_reconciliation.py`, `test_bf1017_alert_persistence.py` | the first two and `test_reset_integration.py`; `test_bf1017_alert_persistence.py` pins tier 3 only (`:664`), broad gate |
| C6 | store census and registry | `test_ad1346_admission_store_census.py`, `test_ad1256_store_registry.py`, `test_ad1265_backup_coverage.py` | yes |
| C7 | config gates | `test_config_reference_current.py`, `test_ad1185_config_profiles.py`, `test_ad1270e1_config_facade.py`, `test_ad1270e2f_knowledge_models.py` (its `MOVED_MODELS` is a fixed list of 23, `:345-347`; a new model does not enter it) | yes |

## 18. Prior Art and Blind Spots (date used: 2026-12-16)

- **Internal.**
  - `docs/research/crew-belief-consistency.md` section 3 (rows 1, 4, 5, 7, 8, 14a) and section 11, rank 1 ("wire what exists", "shadow-first"): adopted as the design. Section 11, "What not to do": no reward for agreement, no majority vote, no deletion; S1 records both directions and applies nothing.
  - DECISIONS "Memory: optimize, never delete" (AD-1340): S2's link appends to `contradicted_by` and removes nothing.
  - `docs/research/reference-projects.md`: no listed project covers belief revision. The nearest, Letta (memory systems, interval 180 days), was last reviewed 2026-10-17 and is not overdue on 2026-12-16; no row was examined or edited.
- **External** (two searches).
  - **Shadow mode** (off / on / shadow: shadow does the work and logs the decision without acting; [nlathia](https://nlathia.github.io/2020/07/Shadow-mode-deployments.html); agent shadow mode where tools that would act are blocked, [DEV](https://dev.to/mukundakatta/run-your-agent-in-shadow-mode-before-you-trust-it-with-production-1aac)). Adopted: `enabled` now, a separate apply flag later.
  - Blind spot from the same sources: a shadow evaluation that fails silently drops events ([ezrules](https://ezrules.readthedocs.io/en/latest/user-guide/shadow-deployment/)). Adopted the opposite: each failed write is a warning.
  - Shadow logs hold real data and need retention and access rules decided first ([DEV](https://dev.to/tridaai/shadow-mode-before-go-live-3l01)). Adopted: a retention window, reset tier 2, no content stored.
  - **Temporal invalidation in agent memory.** Zep-style temporal edges and bi-temporal engines invalidate the older fact and link it to the newer one ([arXiv 2606.09900](https://arxiv.org/pdf/2606.09900), [LEDGER 2611.20927](https://arxiv.org/pdf/2611.20927)); invalidation should be non-destructive ([PACMI 2610.05732](https://arxiv.org/pdf/2610.05732)). Adopted for S2: older episode `contradicted_by` newer, nothing deleted. From search summaries, not read in full.
  - BeliefBank, ConCoRD, TMS and AGM are covered by the study's section 4.2; nothing new for S1.
- **Blind spots.**
  - **The figures are flat today.** No hook has a caller by name or literal (A1, A1b), so every tracked entry stays at 0.5 and every row reads 0.5 to 0.25. The information is in which entries, how often and whose; a trial computes cumulative effect by summing rows in order. A1c leaves a computed-name caller possible.
  - **The tracker is in memory.** A restart resets it to 0.5, so figures after a restart are not comparable with figures before; `recorded_wall` lets the trial split rows by boot.
  - **BF-1017 repeats** (#1909): each rewrite of a divergent notebook after the 300 s cooldown re-raises the divergence, and the ledger records each. Deliberate: the trial must see what naive wiring would do. If #1909's fix merges first, the rows follow it.
  - **Holder ids differ by kind**: a callsign for a record, an agent id for an episode (S2). A rename between rows splits one holder.
  - **Minority analysis needs the department.** Not stored; derivable from the notebook's frontmatter or the roster at analysis time. A department change since the row is not seen.
  - **Concurrency.** Two appends at once open two connections; SQLite serialises them with its busy wait. Writes are rare.
  - **Arming is a live decision.** It starts the trial; the PR says so, and nothing arms it.

## Revision 1, 2026-12-16 (after the phase A write and the Builder's two hard stops; the decisions are the Architect's, applied by the orchestrator)

- **Two test files outside section 4's list pin properties a new top-level config model moves; both are added** (the Builder found them; the orchestrator confirmed both against the files, and against the precedent of AD-1378 S2 L4a, commit `3dd1059aa`, whose new top-level `LessonsConfig` touched exactly these two test files). Section 4 item 4 now reads "Paths (20)" and lists them after `tests/test_ad1346_admission_store_census.py`; section 5's "may not" clause no longer covers them, because it is bounded by section 4.
  - `tests/test_ad1152_agentic_correlation.py`: its `_off_observation` pops every top-level config field added since the golden, asserting the default (`_DEFAULT_CONFIG_RULE`, `:53-60`: "An added field: pop it in _off_observation with its default asserted; the golden stays"). Insert after the `lessons` pop (`:374-377`) and before the `loop_stall_warn_seconds` pop (`:378`): two comment lines (the `belief_revision` section was added after this capture too; default off, no recorder is built and no ledger file is created, so this observation records nothing) and `assert config.pop("belief_revision") == {"enabled": False, "shadow_retention_days": 90}`. The golden stays as it is.
  - `tests/test_ad1270e1_config_facade.py`: regenerate first (`gen_config_reference.py`, `check_config_facade.py --update-baseline`), measure, then set each pin with a comment `AD-1426 S1 (#2074): BeliefRevisionConfig (old -> new)` and add a dated line to the comment blocks at `:1535` and `:1596`, as L4a did. **Expected movement; any other measurement is a hard stop:** `public_names` (`:1537`) 314 -> 315, `owned` (`:1538`) 301 -> 302, own_models (a comment only) 232 -> 233, `field_definitions` (`:1597`) 1913 -> 1916 (two fields plus `SystemConfig.belief_revision`), `len(baseline["names"])` (`:1603`) 314 -> 315, `len(baseline["models"])` (`:1604`) 233 -> 234, the check's stdout (`:1845`) `names=315`; `incidental` (13) and `aliased_fields` (1) are unchanged.
- **Section 8's focused command** adds `tests/test_ad1152_agentic_correlation.py` (which only the broad gate would have found) and `tests/test_issue1419_failed_start_rollback.py` (it calls `start()`, which P-W edits; its pins are structural, `:150-164`, and it is expected to pass). `tests/test_ad1270e1_config_facade.py` was already in the command.
- **The two edits are applied by the orchestrator in phase B**, not by a second Builder run: the facade numbers exist only after `--update-baseline`, which is the orchestrator's step.
- **The substring rule of section 4's last paragraph covers tracker and commit text only** (PROGRESS, DECISIONS, the ledger pair, commit subjects and bodies, the PR body), because that is where closing keywords and the ledger's status words act. Source files carry this contract's text verbatim: the Builder had reworded three docstring phrases of `belief_shadow_store.py` under a stricter brief, and the orchestrator restored them (`each open one through the ConnectionFactory`, `close it before returning`, `cannot be opened`); the three new files equal their blocks in sections 3, 4 and 7 line for line.
- **Readings the Architect accepted:** P-C1 matched its primary SEARCH (the fallback anchor was unused); `TRIGGER_AD583F_MISMATCH`, `TRIGGER_AD403_CONTRADICTION` and `TRIGGERS` are S2 and S3 vocabulary, unused in S1 by design; `ProbOSRuntime.belief_shadow` is assigned only in `start()`, as the interface table says, and `finalize` reads it with `getattr(..., None)` for the test runtimes that are not a `ProbOSRuntime`.
- The code of sections 3 to 6, the tests of the new file and the mutation table are unchanged.

## Revision 2, 2026-12-16 (after review round 1 and the round-1 mutation campaign; the decisions are the Architect's, applied by the orchestrator from the Architect's text)

- **The campaign recorded M11 SURVIVED, and review finding 2 named the same gap.** Case 10 reached `BeliefShadowStore.append` only through the recorder, whose `except` hid the raise of a connect failure, and the store's warning is logged before the `return 0` that M11 turns into `raise`. Case 10 now calls `store.append([_a_row()])` directly, before the recorder call, and checks the narrower message `rows were not recorded: the store could not be opened`, which only the connect-failure path writes. M11's killer is the direct call. A test gap, not a code defect.
- **Review finding 1 (P2, injected faults) is repaired:** a `db.close()` that raises in the `finally` of `start()` or `append()` would have escaped the store (through `build_belief_shadow` into `ProbOSRuntime.start`), against the class docstring and the section 11 property "only `read()` may raise". A module-level `_release(db)` logs a failed close as a warning and swallows it; `start()` and `append()` use it; `read()` keeps its own `close()` (it may raise). `append()` returns `len(rows)` when only the close fails (the commit has already landed). The class keeps 5 methods. Two cases are added after case 10 (15 and 16), each with a proxy connection whose `close()` closes the real connection first and then raises; two mutation rows (M25 for `start`, M26 for `append`) put `await db.close()` back. The file now holds 16 cases.
- **Review finding 3 (P3, injected faults) is recorded, not repaired:** `belief_shadow.py:65` evaluates `conv_result.get("divergence_detected")` before the `try`. It cannot fail today, because the only caller (`proactive.py:3600`) evaluates the same expression on the same dict first; moving it inside the `try` would renumber M12 and M17 for no gain. Move it when a second caller appears (S2). The tracker's remaining list and the PR body say so.
- **Review finding 4 (P4, procedure) is answered by a sentence:** commit subjects follow the repository form `#2074: <section 4 subject text> (Refs #2074)`; section 4's texts are the `<text>`. Commits 0 and 1 already do.
- **The pytest process of the 26-file focused run did not exit by itself after its summary** (py-spy: `threading._shutdown` waiting on four aiosqlite `_connection_worker_thread`s and two tqdm monitors, left by tests of another file of the set; the new file alone exits in 2.8 s). Recorded in the PR body, not attributed or repaired here; bisect only if the receipted broad gate stalls at worker exit.
- **The campaign is rerun in full after Revision 2** (M1 to M22, M25 and M26), because `belief_shadow_store.py` and case 10 changed.
