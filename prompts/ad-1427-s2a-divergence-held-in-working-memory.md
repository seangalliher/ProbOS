# AD-1427 S2a (#2075): when two crew members' notebook entries on one topic diverge, each holds the conflict in working memory and is shown it

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18 (review round 1: the stored key narrowed, one test added; section 18, Revision: review round 1; review round 2: the key-length condition added to every stored-key sentence; section 18, Revision: review round 2)

**Status:** revised after review rounds 1 and 2; **Oracle of the revision: pending** (section 18, "Revision: review round 1" lists the commands, "Revision: review round 2" adds none). **Oracle: executed 2026-12-18** for the drafted text (section 18): B1 red, 49 new cases green, focused set green apart from the three artifact tests the regenerators clear, P1 to P5 measured, M1 to M28 all killed. Revision notes O1 to O4 (section 18) record each correction. What the oracle could not run (the regenerators, the preflight, the ledger after Section 8) is listed in section 18 for the orchestrator. **Owning issue:** #2075 (AD-1427), a slice of epic #2073 (AD-1425). The PR refers to it with `Refs #2075`. **Dependencies:** AD-1427 S1 (`prompts/ad-1427-s1-held-conflicts-working-memory.md`), built first in the same batch: this slice imports S1's `cognitive/open_conflicts.py` and S1's `AgentWorkingMemory.show_held_conflicts`. It does not need BF-1043 slice 2 (#2072): it uses `MemorySource.SHIP_RECORDS`, which the base already has (`types.py:521`). **Base:** BF-1043 slice 2's head `dfa27abda58f652cf16c91d31736d29d0f9d7275` (the tree main will have), plus S1 applied. **Size:** new module about 190 lines, edits about 75 lines in seven source, config and test files, new test file about 470 lines (19 functions, 50 cases). About 700 in all, above the 600-line guide: section 3, "Size". No new AD or BF number: AD-1427 is allocated (#2075).

---

## 0. What the design consult decided, cited and not re-decided

From the slicing comment 7832751423 on #2075 and S1's sections 0 and 1:

- S2 (about 550 lines, as estimated there) adds a crew tool to hold or settle an entry, a runtime opener for each agent of an AD-554 divergence, the retraction rule (shadow or enforce, `belief_revision.retraction_rule`) and a settlement log that carries the source.
- A conflict id hashes the agent, the topic and the sorted source ids of both claims. "Unchanged" means the same id and the same claim values. A conflict the runtime holds carries the AD-554 divergence key (S1 section 0) when that key fits S1's field (at most `MAX_DIVERGENCE_KEY_CHARS`, 512 characters; a longer key is left off the entry, C5d): the key of the scan that added, renewed or changed it, since S1's unchanged hold keeps the stored key (review round 1, section 1).
- S1 R1: the flag `belief_revision.open_conflicts_enabled` arrives "with the first code that creates an entry". S2 sets `show_held_conflicts` in two places, each proven on the real path: when an agent is wired, and after the stasis restore.
- S1 R3: states are `held` and `settled`. "Open" appears in code identifiers and in the flag's name only (section 4 says where the flag is named in public text).
- No EventType is added, so there is no Section 0 of event types.

**Refinements this contract makes, each with its evidence (the Architect's, inside the envelope):**

- **R1. S2 is cut in two; this contract is S2a.** The census puts the whole of S2 at about 1,100 lines. A crew tool touches seven files (`tools/corroboration_tool.py` is 249 lines; registration `runtime.py:3785-3789`; `agent_mode.py:81`; `agentic_dispatch.py:158`, `:3715-3726`, `:3847`; `effect_tiers.py:32-38`). The retraction rule needs a source classifier and a settlement log. So:
  - **S2a (this contract):** the runtime holder from an AD-554 divergence, the flag, the two switch sites, and `bridge_alerts.divergence_dedup_key`, which the holder and `check_divergence` share. It stands alone: acceptance line 1 of #2075 through the real notebook path, and the per-scan report (with the alert's key) S3's alert hold reads.
  - **S2b (named, not drafted):** the crew tool (hold, list, settle), the retraction rule (`belief_revision.retraction_rule`: off, shadow, enforce), the settlement log, and the Captain's direct-message decision. Acceptance line 2 is S2b's. Its interface needs from S2a are in section 1.
  - Why the tool goes with the rule, not with the holder: a tool that holds an entry with no settle action is half a tool, and a settle action without the rule is the failure #2075 exists to prevent.
- **R2. The holder finds agents through the agent registry, not through `CallsignRegistry`.** `CallsignRegistry`'s lookup method (`crew_profile.py:755`) has a name that holds a substring the build's public-text scan rejects (rule b). The holder reads `AgentRegistry.all()` once per call and matches each agent's `callsign` (`agent.py:39`), which `wire_agent` sets (`agent_onboarding.py:207-210`). The notebook directory of an entry is the author's callsign at write time (`proactive.py:3350`, `:3495-3497`). A callsign that names more than one live agent is counted as unmatched rather than guessed at.
- **R3. The restore site is a helper after the AD-573 restore, not a line inside its loop.** The helper `_apply_held_conflicts_switch` sets every registered agent's switch from the flag, and is called once in `finalize_startup` right after the restore block (`finalize.py:6807-6845`) and before `_start_working_memory_cognition` (`:6851`). It is testable by itself with real objects, and its order is pinned by an AST scan, the precedent at `test_ad1270_working_memory_cognition.py:862-869`. No test drives the restore block itself (Absence A4).
- **R4. S2b must not plan to write its would-refuse rows into the belief shadow ledger as it stands.** `belief_shadow_event.trigger_kind` has a CHECK that admits three triggers (`belief_shadow_store.py:48-50`), and `start()` refuses any schema version but 1 (`:35`, `:171-177`). A fourth trigger needs a version-2 file (a table rebuild, which an older build then refuses), or another home. The Architect's recommendation for S2b: one log for settlements and for shadow verdicts, in the hash-chained `EventLog` (`event_log.py:624-636`, `log(category, event, agent_id, ..., data=...)`). S2b's contract decides.

## 1. Interface (named first): what S3, S4 and S2b call, so their contracts need no change to S2a

| Caller (later slice) | Call | Returns | Errors |
|---|---|---|---|
| S3 alert hold (to match an alert to its entries) | `probos.bridge_alerts.divergence_dedup_key(divergence_data: Mapping[str, Any]) -> str` | the key `check_divergence` gives the alert, e.g. `"divergence:Bones:Reyes:warp-core"` | none for a mapping; the base's behaviour for odd values (a non-str topic is formatted with `f"{}"`) |
| S3 alert hold (was the pair unchanged this time?) **S3 matches an alert here** | `report = holder.hold_from_divergence(conv_result, anchor_path=..., anchor_holder=...)`; `report.divergence_key`, `report.unchanged` | `HeldReport(divergence_key, outcomes, skipped, unmatched, refused, past_limit)`; `divergence_key` is this scan's key, `divergence_dedup_key(conv_result)`, the key `check_divergence` gives this scan's alert, at full length; `unchanged` is True when at least one side was held and every outcome of this scan is `HoldOutcome.UNCHANGED` | catches `Exception`; returns `HeldReport()` |
| S3 (the call site) | `ProactiveCognitiveLoop._divergence_conflicts`, set by `set_divergence_conflicts`; None while the flag is off | the holder or None | |
| S3, S4 (the entries) | `entry.own.source_ids == (own path,)`, `entry.other.source_ids == (other path,)`, `entry.own.source_label == "ship_records"`; `entry.divergence_key` | S1's `OpenConflict` fields. The two source ids name the pair and do not depend on which agents a scan found. `divergence_key` is the key of the scan that added, renewed or changed the entry's claims (S1's `hold`; None when that key was over 512 characters); a later scan that holds the entry unchanged leaves it as it is, and that scan's key can differ when its participant set differs. It is not the key of the latest scan | |
| S2b tool and rule | `apply_held_conflicts_switch(agent, config) -> bool`; `build_divergence_conflicts(config.belief_revision, registry=...)` | S2b adds its own flag reads beside these | |

S3 changes the call site in `proactive.py` to keep the report and pass it on; S2a discards the return value. **What S3 matches on (review round 1).** S3 decides an alert from the report of the scan that raised it: `report.divergence_key` equals the alert's `dedup_key` by construction (the same call on the same `conv_result`), and `report.unchanged` says whether this scan's pairs were all held already. S3 does not look an alert up by `entry.divergence_key`: one entry can belong to scans with different participant sets (Bones' scan that finds Ezri and Reyes, a later one that finds only Reyes, Reyes' own scan anchored on Reyes), so no single stored key can be "the current alert's", and refreshing it on every unchanged hold would make it follow whichever scan ran last. A later slice that must find entries from an alert without a report matches the pair by the two source ids. S2a needs nothing from S1 that S1 does not give: it calls `HeldConflicts.hold`, `ConflictClaim`, `HoldOutcome`, `MAX_DIVERGENCE_KEY_CHARS` and the `show_held_conflicts` attribute (S1's section 1 table). **No S1 amendment.**

## 2. Problem

After S1 an agent's working memory can hold a belief conflict, but nothing in the vessel creates one and nothing sets the switch that shows it (S1 section 3, "Switch off"). The AD-554 notebook path already detects the situation #2075 is about: two crew members in different departments write low-similarity entries under one topic slug (`records_store.py:1419-1426`), and the scan returns the agents, the topic and each matched entry's Ship's Records path (`:1515-1522`). Today that produces a typed event and a bridge alert (`proactive.py:3612-3627`), and the agents themselves are told nothing in their own working memory. #1909 (BF-1017) measured the alert repeating; S3 removes its cause by holding the alert while the agents hold the conflict, and that needs each scan's holds reported under the alert's key.

## 3. Solution (the decision; its conditions are stated here and in the module docstring only)

- **The holder.** New module `cognitive/divergence_conflicts.py`. `DivergenceConflicts.hold_from_divergence` runs on the proactive notebook path right after the AD-1426 shadow recorder and before the typed event and the alert check (`proactive.py:3608-3627`). For each divergent pair it calls S1's `HeldConflicts.hold` in the working memory of both agents of the pair. Each agent's own claim is its own notebook entry and the other claim the other agent's: value `"notebook entry of <callsign>"`, label `ship_records`, the entry's path as its one source id. `settles_by` is `"checking both entries' sources"`. The report carries this scan's alert key at full length; the holder passes it to `hold` only when it has at most `MAX_DIVERGENCE_KEY_CHARS` characters and leaves it off otherwise (C5d). S1 stores a passed key on an entry it adds or renews, or whose claims it changes, and an unchanged hold keeps the stored key (section 1, "What S3 matches on").
- **Its conditions** (pairs, agents, claims, outcomes, failure) are stated once, in the module docstring of `divergence_conflicts.py`. Trackers and PR text point to it.
- **The key.** `bridge_alerts.divergence_dedup_key` is the formula `check_divergence` used inline (`bridge_alerts.py:888-892`), moved into a module function that both call. The output is the base's for every input (C4 pins the base's literals).
- **The flag.** `belief_revision.open_conflicts_enabled: bool = False`. Off, `build_divergence_conflicts` returns None and the notebook branch skips the call; `apply_held_conflicts_switch` sets `show_held_conflicts` to False, the value S1's constructor and `from_dict` already give.
- **The switch sites.** `AgentOnboardingService.wire_agent` calls `apply_held_conflicts_switch(agent, self._config)` right after it sets the callsign. `runtime.create_pool` wires each agent after `pool.start()` (`runtime.py:2762-2768`), and a pool wires a recycled replacement through `on_agent_spawned` (`runtime.py:2724-2742`). `_apply_held_conflicts_switch` runs after the AD-573 restore (R3).
- **Bounds.** At most `MAX_PAIRS = 32` pairs of one scan are used, so at most 64 `hold` calls. The registry is read once per call. Each `hold` is a dict lookup and a SHA-256, plus a scan of at most 20 entries when the store is at its limit (S1, `open_conflicts.py:335-340`). The holder is synchronous: no `await`, so no other coroutine runs between its holds.
- **Failure.** The holder catches `Exception`, logs a warning and returns an empty report, so the event and the alert check still run (C6). It has no `await`, so no cancellation can arrive inside it.
- **Before the setter.** `finalize_startup` attaches the holder and then starts the loop (`finalize.py:4775-4776`). A divergence detected before the attach (or with the flag off) finds the attribute None and holds nothing (C9 pins the order).
- **Persisted data.** S2a adds no stored format. Entries are S1 records in the AD-573 working-memory blob, and their key is S1's `divergence_key` field. No migration. A key longer than S1's 512-character field limit is left off the entry rather than refusing the hold (C5d).
- **Size.** About 700 lines, 440 of them the test file. The test file carries two harnesses that cannot be imported from other test files: the AD-1426 notebook seam (`test_ad1426_s1_belief_shadow.py:285-335`) and the AD-1273 pool and onboarding harness (`test_ad1273_agent_rehydration.py:48-160`). Where to cut if it must be smaller: drop the bound test at 4x (about 25 lines). Not recommended (rule g).

**Rejected:**
- The crew tool and the retraction rule in this slice (R1).
- `CallsignRegistry` lookups (R2).
- A line in the restore loop (R3).
- Holding only the anchor's side: the matched agent wrote the other half of the conflict and is equally a holder.
- Values that include the entry's content digest or `updated` time: every rewrite would be `UPDATED`, and S3 would raise the alert again for a pair the agents already hold.
- Refusing the hold when the key is too long: the agent would lose the entry over a provenance field.
- Refreshing the stored key on an unchanged hold (review round 1, option A): an S1 change and a fourth S1 review round for a field that cannot name every scan an entry belongs to; S3 reads the report instead.
- A pair key independent of the participant set (option C): the alert's key names every agent of the detection (BF-1017 D2), so a second key would not match the alert; the two source ids already name the pair.
- A class-level default for `_divergence_conflicts` (as `dreaming.py:113` has): the AD-1426 attribute read in the same branch has none (`proactive.py:807`, `:3608`), and the proactive test files pass with it.

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every commit body ends with `Refs #2075.`. Subjects follow `#2075: <text> (Refs #2075)` and carry no `AD-` or `BF-` token.

1. **Contract.** Text: `Build prompt for divergences held in working memory`. Path: `prompts/ad-1427-s2a-divergence-held-in-working-memory.md`.
2. **Apply** section 6, Sections 1 to 7, then run section 7's commands.
3. **Review** (section 10).
4. **Commits.**
   - **Code.** Text: `A notebook divergence is held in both agents' working memory while its flag is on`. Paths (12):
     - `src/probos/cognitive/divergence_conflicts.py` (new)
     - `src/probos/bridge_alerts.py`
     - `src/probos/proactive.py`
     - `src/probos/agent_onboarding.py`
     - `src/probos/startup/finalize.py`
     - `src/probos/config_models/knowledge.py`
     - `docs/development/config-profiles.yaml`
     - `docs/development/config-reference.md` (regenerated: `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_config_reference.py`)
     - `docs/development/config-facade-baseline.yaml` (regenerated: `d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_config_facade.py --update-baseline`)
     - `tests/test_ad1427_s2a_divergence_conflicts.py` (new)
     - `tests/test_ad1270e1_config_facade.py`
     - `tests/test_ad1152_agentic_correlation.py`
   - **Trackers.** Text: `Trackers: divergences held in working memory`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` (the last two regenerated by `scripts/gen_ad_ledger.py` after Section 8, then `--check`).
5. **Gate** (section 9), then the PR (section 11).

Commit, tracker and PR text must not contain the substrings fix, clos or resolv in any case, nor any status word `scripts/gen_ad_ledger.py:126-132` matches (retired, abandoned, withdrawn, superseded, deferred, postponed, closed, shipped, staged, landed, open), in any case, as a word. **The flag's name may appear** in the PROGRESS entry's "The Captain sees" line, the PR body and the profile row: `open_conflicts_enabled` holds no word boundary after "open" (`_` is a word character), so the ledger's `\bOPEN\b` (`gen_ad_ledger.py:131`) does not match it. New source and test text avoids the three substrings (the oracle greps both new files, section 18). The test file uses no `pytest.fixture` decorator and no `LogCaptureFixture` annotation (`caplog: Any`).

## 5. Application: may and may not

- **May:** apply the blocks of section 6; run the two regenerators named in section 4, the focused command, the preflight, the mutation reruns of section 7 if a file differs, `gen_ad_ledger.py` (then `--check`), `git diff --check`.
- **May not:** edit `config/system.yaml`, `src/probos/cognitive/open_conflicts.py`, `src/probos/cognitive/agent_working_memory.py`, `cognitive_agent.py`, `runtime.py`, `belief_shadow.py`, `belief_shadow_store.py`, `records_store.py`, `crew_profile.py`, `ui/`, or any file not in section 4. Do not read or write `%LOCALAPPDATA%\ProbOS\data`. Do not arm the flag anywhere. Do not run the broad gate except as section 9 says.
- **Hard stops (to the Architect):**
  - a SEARCH that does not match exactly once;
  - a focused test red outside the new file;
  - a red preflight check that its regenerator does not clear;
  - a census in `config-profiles.yaml` that `check_config_profiles.py --check` measures differently from section 6, Section 6 (report the measured numbers; they replace the predicted ones);
  - a new file other than its fenced block;
  - a mutant marked killed below that survives.

## 6. Implementation

### Section 1: the holder (`src/probos/cognitive/divergence_conflicts.py`, new file, full text)

```python
"""AD-1427 S2a (#2075): an AD-554 notebook divergence held as a belief conflict in both agents' working memory.

When the proactive notebook path detects a divergence (``RecordsStore.check_cross_agent_convergence``), it calls
``DivergenceConflicts.hold_from_divergence`` before the divergence alert is checked. For each divergent pair that
calls ``HeldConflicts.hold`` (AD-1427 S1) in the working memory of each agent of the pair. It judges no source and
settles nothing; AD-1427 S2b adds the crew tool and the retraction rule. ``apply_held_conflicts_switch`` sets an
agent's ``AgentWorkingMemory.show_held_conflicts`` from ``belief_revision.open_conflicts_enabled``: the agent
onboarding service calls it when it wires an agent, and startup calls it again after the AD-573 stasis restore.

The conditions, stated here once:

- **Pairs.** Each item of ``divergence_matches`` pairs the anchor entry with a matched entry. A pair is used when the
  anchor's path and holder and the match's ``path`` and ``callsign`` are strings that are not empty after stripping,
  the two paths differ and the two callsigns differ (casefolded). Any other item is counted as skipped. The first
  ``MAX_PAIRS`` usable pairs of a call are used; the later ones are counted as past the limit.
- **Agents.** A callsign names an agent when exactly one agent in the registry is alive, has that callsign (stripped,
  casefolded) and has an ``AgentWorkingMemory`` as its ``working_memory``. The registry is read once per call. A
  side whose callsign names no such agent, or more than one, is counted as unmatched; the other side is still held.
- **Claims.** Each agent's ``own`` claim is its own entry and ``other`` the other agent's: the value
  ``"notebook entry of <callsign>"``, the label ``ship_records`` and the entry's Ship's Records path as its one
  source id. The topic is ``divergence_topic`` and ``settles_by`` is ``SETTLES_BY``. The divergence key is
  ``bridge_alerts.divergence_dedup_key`` of the scan, the key ``check_divergence`` gives this scan's alert; the
  report carries it. It is passed to ``hold`` when it has at most ``MAX_DIVERGENCE_KEY_CHARS`` characters and left
  off otherwise. ``hold`` stores a passed key on an entry it adds or renews, or whose claims it changes; an
  unchanged hold keeps the entry's stored key. So an entry's key names the scan that last added, renewed or
  changed it, which need not be the latest scan: a later scan can find other agents and so have another key.
- **Outcomes.** The report lists ``hold``'s outcome for each side held, in call order. A ``ValueError`` from building
  a claim or from ``hold`` (a topic that is not a non-empty string, a path longer than S1's source-id limit) stores
  nothing for that side and is counted as refused.
- **Failure.** ``hold_from_divergence`` catches ``Exception``: it logs a warning and returns an empty report. The
  sides held before the exception stay held.
"""

from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from probos.bridge_alerts import divergence_dedup_key
from probos.cognitive.agent_working_memory import AgentWorkingMemory
from probos.cognitive.open_conflicts import MAX_DIVERGENCE_KEY_CHARS, ConflictClaim, HoldOutcome
from probos.types import MemorySource

if TYPE_CHECKING:
    from probos.config import BeliefRevisionConfig, SystemConfig
    from probos.substrate.registry import AgentRegistry

logger = logging.getLogger(__name__)

MAX_PAIRS = 32
SETTLES_BY = "checking both entries' sources"
_VALUE = "notebook entry of {}"


@dataclass(frozen=True)
class HeldReport:
    """What one ``hold_from_divergence`` call did (the module docstring's conditions)."""

    divergence_key: str = ""
    outcomes: tuple[tuple[str, HoldOutcome], ...] = ()
    skipped: int = 0
    unmatched: int = 0
    refused: int = 0
    past_limit: int = 0

    @property
    def unchanged(self) -> bool:
        """True when at least one side was held and every side's outcome is ``HoldOutcome.UNCHANGED``."""
        return bool(self.outcomes) and all(outcome is HoldOutcome.UNCHANGED for _, outcome in self.outcomes)


def _named(value: object) -> str | None:
    """``value`` stripped, when it is a str that is not empty after stripping; None otherwise."""
    if not isinstance(value, str):
        return None
    return value.strip() or None


def _claim(callsign: str, path: str) -> ConflictClaim:
    return ConflictClaim(_VALUE.format(callsign), MemorySource.SHIP_RECORDS.value, (path,))


def apply_held_conflicts_switch(agent: object, config: SystemConfig) -> bool:
    """Set ``agent.working_memory.show_held_conflicts`` to ``config.belief_revision.open_conflicts_enabled is True``.

    Returns True when it set the switch. Returns False, reading nothing from ``config``, when the agent's
    ``working_memory`` is not an ``AgentWorkingMemory`` (agents are duck-typed where it is called).
    """
    memory = getattr(agent, "working_memory", None)
    if not isinstance(memory, AgentWorkingMemory):
        return False
    memory.show_held_conflicts = config.belief_revision.open_conflicts_enabled is True
    return True


class DivergenceConflicts:
    """Holds AD-554 divergences as belief conflicts in agents' working memory (the module docstring's conditions)."""

    def __init__(self, *, registry: AgentRegistry) -> None:
        self._registry = registry

    def _agents_by_callsign(self) -> dict[str, tuple[str, AgentWorkingMemory] | None]:
        """Casefolded callsign -> (agent id, working memory); None for a callsign more than one such agent has."""
        found: dict[str, tuple[str, AgentWorkingMemory] | None] = {}
        for agent in self._registry.all():
            memory = getattr(agent, "working_memory", None)
            callsign = _named(getattr(agent, "callsign", None))
            if callsign is None or not isinstance(memory, AgentWorkingMemory) or agent.is_alive is not True:
                continue
            key = callsign.casefold()
            found[key] = None if key in found else (agent.id, memory)
        return found

    def hold_from_divergence(
        self, conv_result: Mapping[str, Any], *, anchor_path: str, anchor_holder: str,
    ) -> HeldReport:
        """Hold the conflict of each divergent pair of one AD-554 scan in both agents' working memory.

        ``conv_result`` is ``RecordsStore.check_cross_agent_convergence``'s result; ``anchor_path`` is the path
        ``write_notebook`` returned for the new entry and ``anchor_holder`` its author's callsign. Returns an empty
        report when the scan reports no divergence.
        """
        try:
            if not conv_result.get("divergence_detected"):
                return HeldReport()
            key = divergence_dedup_key(conv_result)
            stored_key = key if len(key) <= MAX_DIVERGENCE_KEY_CHARS else None
            topic = conv_result.get("divergence_topic")
            anchor, author = _named(anchor_path), _named(anchor_holder)
            agents = self._agents_by_callsign()
            outcomes: list[tuple[str, HoldOutcome]] = []
            skipped = unmatched = refused = past_limit = pairs = 0
            for match in conv_result.get("divergence_matches") or ():
                path = _named(match.get("path")) if isinstance(match, Mapping) else None
                peer = _named(match.get("callsign")) if isinstance(match, Mapping) else None
                if (
                    anchor is None or author is None or path is None or peer is None
                    or path == anchor or peer.casefold() == author.casefold()
                ):
                    skipped += 1
                    continue
                if pairs >= MAX_PAIRS:
                    past_limit += 1
                    continue
                pairs += 1
                for holder, own_path, other, other_path in ((author, anchor, peer, path), (peer, path, author, anchor)):
                    found = agents.get(holder.casefold())
                    if found is None:
                        unmatched += 1
                        continue
                    agent_id, memory = found
                    try:
                        result = memory.held_conflicts.hold(
                            agent_id, topic, _claim(holder, own_path), _claim(other, other_path),
                            settles_by=SETTLES_BY, divergence_key=stored_key,
                        )
                    except ValueError:
                        refused += 1
                        continue
                    outcomes.append((agent_id, result.outcome))
            report = HeldReport(key, tuple(outcomes), skipped, unmatched, refused, past_limit)
            if refused or past_limit or not all(outcome is HoldOutcome.UNCHANGED for _, outcome in outcomes):
                counts = Counter(outcome.value for _, outcome in outcomes)
                logger.info(
                    "AD-1427: divergence %s held in working memory (%s); %d skipped, %d unmatched, %d refused, "
                    "%d past the limit of %d pairs",
                    key[:200], ", ".join(f"{name} {count}" for name, count in sorted(counts.items())) or "none",
                    skipped, unmatched, refused, past_limit, MAX_PAIRS,
                )
            return report
        except Exception:
            logger.warning(
                "AD-1427: the divergence on %s was not held in working memory", str(anchor_path)[:256], exc_info=True,
            )
            return HeldReport()


def build_divergence_conflicts(
    config: BeliefRevisionConfig, *, registry: AgentRegistry,
) -> DivergenceConflicts | None:
    """AD-1427 S2a: the proactive loop's holder; None, building nothing, unless ``config.open_conflicts_enabled is True``."""
    if config.open_conflicts_enabled is not True:
        return None
    logger.info("AD-1427: AD-554 divergences are held in the working memory of the agents of each divergent pair")
    return DivergenceConflicts(registry=registry)
```

### Section 2: the shared key (`src/probos/bridge_alerts.py`, 3 blocks)

**P-B1** (imports, `:14-18`). SEARCH:

```python
import uuid
from dataclasses import dataclass, field
```

REPLACE:

```python
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
```

**P-B2** (a module function after `_score_text`, `:54-61`). SEARCH:

```python
def _score_text(value: Any) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{value:.2f}"
    return "?"


@dataclass
class _DivergenceStanding:
```

REPLACE:

```python
def _score_text(value: Any) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{value:.2f}"
    return "?"


def divergence_dedup_key(divergence_data: Mapping[str, Any]) -> str:
    """AD-1427 S2a (#2075): the dedup key ``check_divergence`` gives an AD-554 divergence (BF-124, BF-1017 D2).

    ``divergence:<agents>:<topic>``: the distinct agents, sorted and joined by ":", when the scan's agent list has
    two or more items, else "unknown"; the topic as given, or "unknown" when the scan has no topic key. The
    working-memory holder reports under it, and passes it to each hold when it has at most S1's
    ``MAX_DIVERGENCE_KEY_CHARS`` characters (``cognitive/divergence_conflicts.py``).
    """
    topic = divergence_data.get("divergence_topic", "unknown")
    agents = divergence_data.get("divergence_agents", [])
    _agents = ":".join(sorted(set(agents))) if len(agents) >= 2 else "unknown"
    return f"divergence:{_agents}:{topic}"


@dataclass
class _DivergenceStanding:
```

**P-B3** (`check_divergence`, `:888-892`). SEARCH:

```python
        # BF-124: Agent-pair-aware dedup — same pair + same topic suppressed,
        # but new topics for the same pair or new pairs on same topic still fire
        # BF-1017 (#1909, D2): the key names every agent of the detection. For two agents it is BF-124's key.
        _agents = ":".join(sorted(set(agents))) if len(agents) >= 2 else "unknown"
        key = f"divergence:{_agents}:{topic}"
```

REPLACE:

```python
        # BF-124: Agent-pair-aware dedup — same pair + same topic suppressed,
        # but new topics for the same pair or new pairs on same topic still fire
        # BF-1017 (#1909, D2): the key names every agent of the detection. For two agents it is BF-124's key.
        # AD-1427 S2a (#2075): divergence_dedup_key holds the formula; the working-memory holder calls it too.
        key = divergence_dedup_key(divergence_data)
```

`topic` and `agents` stay assigned at `:884-885`: the alert's `detail` reads both (`:899-903`).

### Section 3: the notebook path (`src/probos/proactive.py`, 4 blocks)

**P-P1** (`:65-67`). SEARCH:

```python
if TYPE_CHECKING:
    from probos.cognitive.belief_shadow import BeliefShadowRecorder
    from probos.cognitive.novelty_gate import NoveltyGate
```

REPLACE:

```python
if TYPE_CHECKING:
    from probos.cognitive.belief_shadow import BeliefShadowRecorder
    from probos.cognitive.divergence_conflicts import DivergenceConflicts
    from probos.cognitive.novelty_gate import NoveltyGate
```

**P-P2** (`:807-808`). SEARCH:

```python
        self._belief_shadow: "BeliefShadowRecorder | None" = None  # AD-1426: set_belief_shadow()
        self._llm_failure_count: int = 0  # BF-069: consecutive proactive failures
```

REPLACE:

```python
        self._belief_shadow: "BeliefShadowRecorder | None" = None  # AD-1426: set_belief_shadow()
        self._divergence_conflicts: "DivergenceConflicts | None" = None  # AD-1427 S2a: set_divergence_conflicts()
        self._llm_failure_count: int = 0  # BF-069: consecutive proactive failures
```

**P-P3** (`:835-839`). SEARCH:

```python
    def set_belief_shadow(self, recorder: "BeliefShadowRecorder | None") -> None:
        """AD-1426: attach the belief-revision shadow recorder (None detaches). Public setter (LoD)."""
        self._belief_shadow = recorder

```

REPLACE:

```python
    def set_belief_shadow(self, recorder: "BeliefShadowRecorder | None") -> None:
        """AD-1426: attach the belief-revision shadow recorder (None detaches). Public setter (LoD)."""
        self._belief_shadow = recorder

    def set_divergence_conflicts(self, holder: "DivergenceConflicts | None") -> None:
        """AD-1427 S2a: attach the holder of AD-554 divergences in working memory (None detaches). Public setter (LoD)."""
        self._divergence_conflicts = holder

```

**P-P4** (`:3608-3612`). SEARCH:

```python
                            if self._belief_shadow is not None:
                                await self._belief_shadow.record_divergence(
                                    conv_result, anchor_path=_notebook_path, anchor_holder=callsign,
                                )
                            # 1. Emit typed event
```

REPLACE:

```python
                            if self._belief_shadow is not None:
                                await self._belief_shadow.record_divergence(
                                    conv_result, anchor_path=_notebook_path, anchor_holder=callsign,
                                )
                            # AD-1427 S2a (#2075): hold the conflict in both agents' working memory before the alert
                            # below is checked. It catches Exception; None (the flag off) leaves this branch as before.
                            if self._divergence_conflicts is not None:
                                self._divergence_conflicts.hold_from_divergence(
                                    conv_result, anchor_path=_notebook_path, anchor_holder=callsign,
                                )
                            # 1. Emit typed event
```

### Section 4: the wire site (`src/probos/agent_onboarding.py`, 1 block)

**P-O1** (`:207-212`). SEARCH:

```python
        # Set callsign from registry (AD-397)
        callsign = self._callsign_registry.get_callsign(agent.agent_type)
        if callsign:
            agent.callsign = callsign

        # Register capabilities
```

REPLACE:

```python
        # Set callsign from registry (AD-397)
        callsign = self._callsign_registry.get_callsign(agent.agent_type)
        if callsign:
            agent.callsign = callsign

        # AD-1427 S2a (#2075): the held-conflict switch from belief_revision.open_conflicts_enabled (an agent whose
        # working_memory is not an AgentWorkingMemory is left as it is; apply_held_conflicts_switch's docstring).
        from probos.cognitive.divergence_conflicts import apply_held_conflicts_switch

        apply_held_conflicts_switch(agent, self._config)

        # Register capabilities
```

### Section 5: startup (`src/probos/startup/finalize.py`, 3 blocks)

**P-F1** (a helper before `_start_working_memory_cognition`, `:1215`). SEARCH:

```python
async def _start_working_memory_cognition(*, runtime: Any, config: "SystemConfig") -> None:
```

REPLACE:

```python
def _apply_held_conflicts_switch(*, runtime: Any, config: "SystemConfig") -> int:
    """AD-1427 S2a (#2075): set each registered agent's held-conflict switch from ``belief_revision.open_conflicts_enabled``.

    Called after the AD-573 restore, which replaces each restored agent's working memory with one that ``from_dict``
    builds with the switch false (``wire_agent`` had set it on the memory replaced). Returns the number of working
    memories it set (``apply_held_conflicts_switch``). Log-and-degrade: an ``Exception`` is logged as a warning and
    the call returns 0; memories set before it keep their value.
    """
    from probos.cognitive.divergence_conflicts import apply_held_conflicts_switch

    try:
        return sum(1 for agent in runtime.registry.all() if apply_held_conflicts_switch(agent, config))
    except Exception:
        logger.warning("AD-1427: the held-conflict switch was not set after the stasis restore", exc_info=True)
        return 0


async def _start_working_memory_cognition(*, runtime: Any, config: "SystemConfig") -> None:
```

**P-F2** (the holder, `:4773-4776`). SEARCH:

```python
        # AD-1426: the belief-revision shadow recorder; None while belief_revision.enabled is off. Read with a
        # default because finalize_startup also runs against test runtimes that are not ProbOSRuntime (as at :4702).
        proactive_loop.set_belief_shadow(getattr(runtime, "belief_shadow", None))
        await proactive_loop.start()
```

REPLACE:

```python
        # AD-1426: the belief-revision shadow recorder; None while belief_revision.enabled is off. Read with a
        # default because finalize_startup also runs against test runtimes that are not ProbOSRuntime (as at :4702).
        proactive_loop.set_belief_shadow(getattr(runtime, "belief_shadow", None))
        # AD-1427 S2a (#2075): the holder of AD-554 divergences in working memory, attached before the loop starts;
        # None while belief_revision.open_conflicts_enabled is off.
        from probos.cognitive.divergence_conflicts import build_divergence_conflicts

        proactive_loop.set_divergence_conflicts(
            build_divergence_conflicts(config.belief_revision, registry=runtime.registry)
        )
        await proactive_loop.start()
```

**P-F3** (after the AD-573 restore, `:6842-6847`). SEARCH:

```python
            if restored:
                logger.info("AD-573: Restored working memory for %d agents", restored)
        except Exception:
            logger.debug("AD-573: Working memory restore failed", exc_info=True)

    # AD-1270 (#1324): AD-668/AD-670 for crew working memory, default off. After the
```

REPLACE:

```python
            if restored:
                logger.info("AD-573: Restored working memory for %d agents", restored)
        except Exception:
            logger.debug("AD-573: Working memory restore failed", exc_info=True)

    # AD-1427 S2a (#2075): after the AD-573 restore above, which replaces each restored agent's working memory.
    _apply_held_conflicts_switch(runtime=runtime, config=config)

    # AD-1270 (#1324): AD-668/AD-670 for crew working memory, default off. After the
```

### Section 6: config, the profile row and the two pinned tests

**P-C1** (`src/probos/config_models/knowledge.py:440-445`). SEARCH:

```python
    shadow_retention_days: int = Field(
        default=90,
        ge=1,
        description="AD-1426: days a shadow record is kept; each write deletes the records older than this.",
    )
```

REPLACE:

```python
    shadow_retention_days: int = Field(
        default=90,
        ge=1,
        description="AD-1426: days a shadow record is kept; each write deletes the records older than this.",
    )
    open_conflicts_enabled: bool = Field(
        default=False,
        description=(
            "AD-1427 S2a (#2075): when an AD-554 notebook divergence is detected, hold it as a belief conflict in "
            "the working memory of the agents of each divergent pair, with both entries' Ship's Records paths as "
            "the sources, and show each agent its held conflicts in its working-memory context. Off (the default) "
            "holds no new conflict and shows none; conflicts already stored are kept. The conditions are in the "
            "module docstring of probos/cognitive/divergence_conflicts.py."
        ),
    )
```

**P-C2** (`docs/development/config-profiles.yaml:15-25`; the counts were measured in the oracle by probe P5, section 18: 455, 235, 220, 86, 149, equal to the REPLACE below. `check_config_profiles.py --check` reads no census key: only `test_ad1185_config_profiles.py:864-866` compares one of them, `default_false`). SEARCH:

```yaml
  measured_at_commit: AD-1393 S3a (issue 1973) adds cognitive_journal.crew_attention_shadow, default-False and not
    armed by config/system.yaml, to the counts of AD-1426 S1 (issue 2074); every other count is unchanged (the base
    measured 453, 233, 220, 86 and 147)
```

REPLACE:

```yaml
  measured_at_commit: AD-1427 S2a (issue 2075) adds belief_revision.open_conflicts_enabled, default-False and not
    armed by config/system.yaml, to the counts of AD-1393 S3a (issue 1973); every other count is unchanged (the base
    measured 454, 234, 220, 86 and 148)
```

SEARCH:

```yaml
  boolean_fields_reachable: 454
  default_false: 234
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 148
```

REPLACE:

```yaml
  boolean_fields_reachable: 455
  default_false: 235
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 149
```

**P-C3** (the profile row, after the last flag row, `:746-751`). SEARCH:

```yaml
    week starts.
  external_dependency: null
  requires: []
  conflicts_with: []
ci_divergences:
```

REPLACE:

```yaml
    week starts.
  external_dependency: null
  requires: []
  conflicts_with: []
- path: belief_revision.open_conflicts_enabled
  kind: research-treatment
  profiles: []
  evidence_to_promote: tests/test_ad1427_s2a_divergence_conflicts.py::test_armed_the_notebook_seam_holds_the_pair_for_both_agents_before_the_alert_check_and_each_is_shown_it
    -- armed, a real AD-554 scan behind the proactive notebook path holds the divergent pair in both agents' working
    memory before the alert check, and the agent's working-memory render shows it;
    tests/test_ad1427_s2a_divergence_conflicts.py::test_off_the_same_seam_holds_nothing_and_emits_and_checks_what_armed_does
    -- OFF, nothing is held and the path emits and checks what it does armed;
    tests/test_ad1427_s2a_divergence_conflicts.py::test_after_the_stasis_restore_the_switch_is_set_from_the_flag
    -- the working memories the stasis restore builds take the flag's value. Arming it changes what crew members are
    shown each cycle, and no path in AD-1427 S2a settles an entry (the crew tool and the retraction rule are S2b),
    so no profile arms it; supported cannot (research-treatment). The Captain decides when it is armed.
  external_dependency: null
  requires: []
  conflicts_with: []
ci_divergences:
```

**P-C4** (`tests/test_ad1270e1_config_facade.py:1600-1601`). SEARCH:

```python
    # AD-1393 S3a (#1973) adds CognitiveJournalConfig.crew_attention_shadow (1916 -> 1917).
    assert counts["field_definitions"] == 1917  # AD-1393 S3a (#1973): 1916 -> 1917; AD-1206 intentionally adds github_repository.
```

REPLACE:

```python
    # AD-1393 S3a (#1973) adds CognitiveJournalConfig.crew_attention_shadow (1916 -> 1917).
    # AD-1427 S2a (#2075) adds BeliefRevisionConfig.open_conflicts_enabled (1917 -> 1918).
    assert counts["field_definitions"] == 1918  # AD-1427 S2a (#2075): 1917 -> 1918; AD-1206 intentionally adds github_repository.
```

**P-C5** (`tests/test_ad1152_agentic_correlation.py:378-380`). SEARCH:

```python
    # AD-1426 S1 (#2074): the belief_revision section was added after this capture too. It is default off, and while off
    # no shadow recorder is built and no ledger file is created; this agentic-loop observation records nothing.
    assert config.pop("belief_revision") == {"enabled": False, "shadow_retention_days": 90}
```

REPLACE:

```python
    # AD-1426 S1 (#2074): the belief_revision section was added after this capture too. It is default off, and while off
    # no shadow recorder is built and no ledger file is created; this agentic-loop observation records nothing.
    # AD-1427 S2a (#2075) adds open_conflicts_enabled, default off: no holder is built and no switch is set true.
    assert config.pop("belief_revision") == {"enabled": False, "shadow_retention_days": 90, "open_conflicts_enabled": False}
```

Then regenerate the reference and the facade baseline (section 4's two commands). Before the regeneration the oracle's facade check reported exactly six differences, each one the regeneration records (Revision note O2): `canonical_dump_leaves` 1915 -> 1916, `field_definitions` 1917 -> 1918 (`config-facade-baseline.yaml:51`), the field `BeliefRevisionConfig.open_conflicts_enabled` added (`:822-830`), and new schema digests for `BeliefRevisionConfig` and `SystemConfig` and a new canonical-dump digest. No test pins `canonical_dump_leaves` or any of the three digests (Grep under `tests/`: one comment at `test_ad1270e1_config_facade.py:1563`; the digests occur only in the baseline).

### Section 7: the tests (`tests/test_ad1427_s2a_divergence_conflicts.py`, new file, full text)

```python
"""AD-1427 S2a (#2075): an AD-554 notebook divergence held as a belief conflict in both agents' working memory.

Armed (``belief_revision.open_conflicts_enabled``), the proactive notebook path holds the conflict in the working
memory of both agents of each divergent pair before the divergence alert is checked, and each agent is shown it. Off
(the default) nothing is held, and the notebook path, the onboarding wire and the restore give what they gave before.
"""

from __future__ import annotations

import ast
import logging
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import yaml
from pydantic import ValidationError

from probos.agent_onboarding import AgentOnboardingService
from probos.bridge_alerts import BridgeAlertService, divergence_dedup_key
from probos.cognitive import divergence_conflicts as dc
from probos.cognitive import open_conflicts as oc
from probos.cognitive.agent_working_memory import AgentWorkingMemory
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.divergence_conflicts import (
    DivergenceConflicts,
    HeldReport,
    apply_held_conflicts_switch,
    build_divergence_conflicts,
)
from probos.cognitive.open_conflicts import ConflictClaim, HoldOutcome, conflict_id
from probos.config import BeliefRevisionConfig, PoolConfig, SystemConfig
from probos.consensus.trust import TrustNetwork
from probos.knowledge.records_store import RecordsStore
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.runtime import ProbOSRuntime
from probos.startup import finalize as finalize_module
from probos.substrate.agent import BaseAgent
from probos.substrate.pool import ResourcePool
from probos.substrate.registry import AgentRegistry
from probos.substrate.spawner import AgentSpawner
from probos.types import AgentState

_SRC = Path(__file__).absolute().parents[1] / "src" / "probos"  # absolute(): the public-text scan rejects the other method's name
_ANCHOR = "notebooks/Bones/warp-core.md"
_PEER = "notebooks/Reyes/warp-core.md"
_EZRI = "notebooks/Ezri/warp-core.md"
_NOTE = "Observation.\n[NOTEBOOK warp-core]injector alignment drifted three percent overnight tolerance exceeded[/NOTEBOOK]"
_KEY = "divergence:Bones:Reyes:warp-core"
_OUT = object()  # a key left out of a match


def _config(armed: bool) -> SystemConfig:
    return SystemConfig(belief_revision=BeliefRevisionConfig(open_conflicts_enabled=armed))


def _crew(agent_id: str, callsign: str, *, alive: bool = True, memory: Any = None) -> SimpleNamespace:
    return SimpleNamespace(
        id=agent_id, callsign=callsign, agent_type="crew", pool="crew", is_alive=alive,
        working_memory=AgentWorkingMemory(show_held_conflicts=True) if memory is None else memory,
    )


async def _registry(*agents: Any) -> AgentRegistry:
    registry = AgentRegistry()
    for agent in agents:
        await registry.register(agent)
    return registry


def _divergence(*matches: Any, topic: Any = "warp-core", agents: tuple[str, ...] = ("Bones", "Reyes")) -> dict[str, Any]:
    return {"divergence_detected": True, "divergence_topic": topic, "divergence_agents": list(agents), "divergence_matches": list(matches)}


def _match(path: Any = _PEER, callsign: Any = "Reyes") -> dict[str, Any]:
    return {k: v for k, v in {"path": path, "callsign": callsign, "similarity": 0.1}.items() if v is not _OUT}


def _held(*crew: SimpleNamespace) -> list[int]:
    return [len(member.working_memory.held_conflicts) for member in crew]


# --- the notebook seam: the AD-1426 S1 harness (test_ad1426_s1_belief_shadow.py:285-335) ---------------------------


def _seed_peer(root: Path) -> None:
    folder = root / "notebooks" / "Reyes"
    folder.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat()
    front = {"author": "Reyes", "department": "engineering", "topic": "warp-core", "updated": now, "created": now,
             "classification": "department", "status": "draft"}
    body = "plasma conduit coolant flow nominal readings steady"
    (folder / "warp-core.md").write_text(f"---\n{yaml.dump(front, sort_keys=False)}---\n\n{body}", encoding="utf-8")


class _AlertCheck:
    """Stands in for ``BridgeAlertService`` at the seam: keeps each scan and what each memory held when it was checked."""

    def __init__(self, memories: list[AgentWorkingMemory]) -> None:
        self._memories = memories
        self.calls: list[dict[str, Any]] = []
        self.held_at_check: list[list[int]] = []

    def check_divergence(self, divergence_data: dict[str, Any]) -> list[Any]:
        self.calls.append(divergence_data)
        self.held_at_check.append([len(memory.held_conflicts) for memory in self._memories])
        return []

    def record_divergence_post(self, alert: Any, thread_id: str | None) -> None:
        raise AssertionError("this stand-in raises no alert, so no post is reported")


class _BrokenRegistry:
    def all(self) -> list[Any]:
        raise RuntimeError("AD-1427 test: the registry read failed")


def _seam_runtime(records: RecordsStore, alerts: _AlertCheck) -> Any:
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
    rt.trust_network = TrustNetwork()
    rt.ward_room_router = MagicMock()
    rt.ward_room_router.extract_endorsements = MagicMock(return_value=(None, []))
    rt.bridge_alerts = alerts
    return rt


def _author() -> Any:
    agent = MagicMock(spec=BaseAgent)
    agent.id = "bones-id"
    agent.callsign = "Bones"
    agent.agent_type = "medical"
    return agent


async def _run_seam(root: Path, *, armed: bool, broken: bool = False) -> tuple[Any, _AlertCheck, list[SimpleNamespace]]:
    from probos.proactive import ProactiveCognitiveLoop

    cfg = MagicMock()
    cfg.repo_path = str(root / "records")
    cfg.auto_commit = False
    (root / "records" / "notebooks").mkdir(parents=True, exist_ok=True)
    records = RecordsStore(cfg)
    _seed_peer(root / "records")
    crew = [_crew("bones-id", "Bones"), _crew("reyes-id", "Reyes")]
    alerts = _AlertCheck([member.working_memory for member in crew])
    rt = _seam_runtime(records, alerts)
    loop = ProactiveCognitiveLoop(interval=60)
    loop.set_runtime(rt)
    if broken:
        loop.set_divergence_conflicts(DivergenceConflicts(registry=_BrokenRegistry()))  # type: ignore[arg-type]
    else:
        loop.set_divergence_conflicts(build_divergence_conflicts(_config(armed).belief_revision, registry=await _registry(*crew)))
    await loop._extract_and_execute_actions(_author(), _NOTE)
    return rt, alerts, crew


def _emitted(rt: Any) -> list[tuple[Any, ...]]:
    out = []
    for call in rt.emit_event.call_args_list:
        event = call.args[0] if call.args else None
        out.append((type(event).__name__, tuple(getattr(event, "agents", ()) or ()), getattr(event, "topic", None), getattr(event, "similarity", None)))
    return out


def _scan(call: dict[str, Any]) -> tuple[Any, ...]:
    return (tuple(call["divergence_agents"]), call["divergence_topic"], tuple(m["path"] for m in call["divergence_matches"]))


async def test_armed_the_notebook_seam_holds_the_pair_for_both_agents_before_the_alert_check_and_each_is_shown_it(
    tmp_path: Path,
) -> None:
    rt, alerts, (bones, reyes) = await _run_seam(tmp_path, armed=True)
    assert alerts.held_at_check == [[1, 1]]  # both held when check_divergence ran: S3's hold reads them there
    [mine] = bones.working_memory.held_conflicts.held()
    [theirs] = reyes.working_memory.held_conflicts.held()
    assert mine.conflict_id == conflict_id("bones-id", "warp-core", (_ANCHOR,), (_PEER,))
    assert theirs.conflict_id == conflict_id("reyes-id", "warp-core", (_PEER,), (_ANCHOR,))
    assert mine.own == ConflictClaim("notebook entry of Bones", "ship_records", (_ANCHOR,))
    assert mine.other == ConflictClaim("notebook entry of Reyes", "ship_records", (_PEER,))
    assert (theirs.own, theirs.other) == (mine.other, mine.own)
    assert mine.divergence_key == theirs.divergence_key == _KEY == divergence_dedup_key(alerts.calls[0])
    assert mine.settles_by == theirs.settles_by == dc.SETTLES_BY
    assert ("DivergenceDetectedEvent", ("Bones", "Reyes"), "warp-core") in [e[:3] for e in _emitted(rt)]
    shown = CognitiveAgent._sensorium_working_memory(SimpleNamespace(_working_memory=bones.working_memory), {})
    assert oc.HEADER in shown
    assert (
        f'[{mine.conflict_id}] warp-core: yours "notebook entry of Bones" (ship_records, 1 src) vs '
        f'"notebook entry of Reyes" (ship_records, 1 src); settles by: checking both entries\' sources (held '
    ) in shown


async def test_off_the_same_seam_holds_nothing_and_emits_and_checks_what_armed_does(tmp_path: Path) -> None:
    armed_rt, armed_alerts, _ = await _run_seam(tmp_path / "armed", armed=True)
    off_rt, off_alerts, crew = await _run_seam(tmp_path / "off", armed=False)
    assert _held(*crew) == [0, 0]
    assert off_alerts.held_at_check == [[0, 0]]
    assert _emitted(off_rt) == _emitted(armed_rt) != []
    assert [_scan(call) for call in off_alerts.calls] == [_scan(call) for call in armed_alerts.calls] != []


async def test_a_holder_that_fails_inside_leaves_the_event_and_the_alert_check_as_when_off(tmp_path: Path, caplog: Any) -> None:
    off_rt, off_alerts, _ = await _run_seam(tmp_path / "off", armed=False)
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.divergence_conflicts"):
        broken_rt, broken_alerts, crew = await _run_seam(tmp_path / "broken", armed=True, broken=True)
    assert "was not held in working memory" in caplog.text
    assert _held(*crew) == [0, 0]
    assert _emitted(broken_rt) == _emitted(off_rt) != []
    assert len(broken_alerts.calls) == len(off_alerts.calls) == 1


async def test_the_same_scan_again_is_unchanged_for_both_agents_and_the_report_says_so(tmp_path: Path) -> None:
    _, alerts, crew = await _run_seam(tmp_path, armed=True)
    holder = DivergenceConflicts(registry=await _registry(*crew))
    report = holder.hold_from_divergence(alerts.calls[0], anchor_path=_ANCHOR, anchor_holder="Bones")
    assert report.outcomes == (("bones-id", HoldOutcome.UNCHANGED), ("reyes-id", HoldOutcome.UNCHANGED))
    assert report.unchanged is True and report.divergence_key == _KEY
    assert (report.skipped, report.unmatched, report.refused, report.past_limit) == (0, 0, 0, 0)
    assert _held(*crew) == [1, 1]
    assert HeldReport().unchanged is False  # nothing held is not "unchanged"


async def test_a_later_scan_with_fewer_peers_reports_its_own_key_and_an_unchanged_entry_keeps_the_key_that_added_it() -> None:
    """Review round 1: S3 reads each scan's report; an entry's key is the key of the scan that added or renewed it."""
    bones, ezri, reyes = _crew("bones-id", "Bones"), _crew("ezri-id", "Ezri"), _crew("reyes-id", "Reyes")
    holder = DivergenceConflicts(registry=await _registry(bones, ezri, reyes))
    wide = "divergence:Bones:Ezri:Reyes:warp-core"
    first = holder.hold_from_divergence(
        _divergence(_match(path=_EZRI, callsign="Ezri"), _match(), agents=("Bones", "Ezri", "Reyes")),
        anchor_path=_ANCHOR, anchor_holder="Bones",
    )
    assert first.divergence_key == wide
    assert [outcome for _, outcome in first.outcomes] == [HoldOutcome.ADDED] * 4
    # Ezri's entry now agrees with Bones: the next scan finds Reyes only, and its alert has the two-agent key.
    second = holder.hold_from_divergence(_divergence(_match()), anchor_path=_ANCHOR, anchor_holder="Bones")
    assert second.divergence_key == _KEY != wide
    assert second.outcomes == (("bones-id", HoldOutcome.UNCHANGED), ("reyes-id", HoldOutcome.UNCHANGED))
    assert second.unchanged is True  # what S3 reads for this scan's alert
    [theirs] = reyes.working_memory.held_conflicts.held()
    assert theirs.divergence_key == wide  # S1's unchanged hold keeps the stored key
    assert [entry.divergence_key for entry in bones.working_memory.held_conflicts.held()] == [wide, wide]
    assert _held(bones, ezri, reyes) == [2, 1, 1]  # this slice lets go of no pair: settling is slice 2b's
    reyes.working_memory.held_conflicts.settle(theirs.conflict_id, kept="own")
    third = holder.hold_from_divergence(_divergence(_match()), anchor_path=_ANCHOR, anchor_holder="Bones")
    assert third.outcomes == (("bones-id", HoldOutcome.UNCHANGED), ("reyes-id", HoldOutcome.RENEWED))
    assert third.unchanged is False
    [renewed] = reyes.working_memory.held_conflicts.held()
    assert renewed.conflict_id == theirs.conflict_id and renewed.divergence_key == _KEY  # renewed: this scan's key


# --- the shared key: the base's formula (bridge_alerts.py:884-892) ----------------------------------------------------


@pytest.mark.parametrize(("data", "expected"), [
    ({"divergence_topic": "warp-core", "divergence_agents": ["Reyes", "Bones"]}, "divergence:Bones:Reyes:warp-core"),
    ({"divergence_topic": "warp-core", "divergence_agents": ["Reyes", "Bones", "Reyes", "Ezri"]}, "divergence:Bones:Ezri:Reyes:warp-core"),
    ({"divergence_topic": "warp-core", "divergence_agents": ["Bones"]}, "divergence:unknown:warp-core"),
    ({"divergence_topic": "warp-core", "divergence_agents": ["Bones", "Bones"]}, "divergence:Bones:warp-core"),
    ({"divergence_agents": ["Bones", "Reyes"]}, "divergence:Bones:Reyes:unknown"),
    ({"divergence_topic": "", "divergence_agents": []}, "divergence:unknown:"),
], ids=["two", "four-with-a-repeat", "one", "one-twice", "no-topic-key", "empty-topic-no-agents"])
def test_the_key_is_the_key_check_divergence_gives_the_alert(data: dict[str, Any], expected: str) -> None:
    assert divergence_dedup_key(data) == expected
    [alert] = BridgeAlertService().check_divergence({"divergence_detected": True, **data})
    assert alert.dedup_key == expected


# --- inputs (rule e) ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("scan", [
    {"divergence_detected": False, "divergence_topic": "warp-core", "divergence_matches": [_match()]},
    {"divergence_topic": "warp-core", "divergence_matches": [_match()]},
    None,
    ["divergence_detected"],
    {"divergence_detected": True, "divergence_topic": "warp-core", "divergence_matches": 5},
], ids=["not-detected", "no-flag", "none", "a-list", "matches-not-iterable"])
async def test_no_divergence_or_an_unreadable_scan_gives_an_empty_report_and_holds_nothing(scan: Any) -> None:
    crew = [_crew("bones-id", "Bones"), _crew("reyes-id", "Reyes")]
    holder = DivergenceConflicts(registry=await _registry(*crew))
    assert holder.hold_from_divergence(scan, anchor_path=_ANCHOR, anchor_holder="Bones") == HeldReport()
    assert _held(*crew) == [0, 0]


@pytest.mark.parametrize("match", [
    None, _PEER, 7, _match(path=_OUT), _match(path=""), _match(path="   "), _match(path=3), _match(path=_ANCHOR),
    _match(path=f"  {_ANCHOR} "), _match(callsign=""), _match(callsign=None), _match(callsign=" bones "),
], ids=[
    "none", "a-str", "an-int", "no-path", "empty-path", "blank-path", "int-path", "the-anchor-path",
    "the-anchor-path-padded", "empty-callsign", "none-callsign", "the-anchor-holder",
])
async def test_a_match_that_is_not_a_usable_pair_is_skipped_and_holds_nothing(match: Any) -> None:
    crew = [_crew("bones-id", "Bones"), _crew("reyes-id", "Reyes")]
    holder = DivergenceConflicts(registry=await _registry(*crew))
    report = holder.hold_from_divergence(_divergence(match), anchor_path=_ANCHOR, anchor_holder="Bones")
    assert (report.outcomes, report.skipped, report.unmatched, report.refused, report.past_limit) == ((), 1, 0, 0, 0)
    assert _held(*crew) == [0, 0]


@pytest.mark.parametrize(("anchor_path", "anchor_holder"), [
    ("", "Bones"), (None, "Bones"), (_ANCHOR, "  "), (_ANCHOR, 5),
], ids=["empty-path", "none-path", "blank-holder", "int-holder"])
async def test_an_unusable_anchor_skips_every_pair(anchor_path: Any, anchor_holder: Any) -> None:
    crew = [_crew("bones-id", "Bones"), _crew("reyes-id", "Reyes")]
    holder = DivergenceConflicts(registry=await _registry(*crew))
    report = holder.hold_from_divergence(
        _divergence(_match(), _match(path="notebooks/Reyes/other.md")), anchor_path=anchor_path, anchor_holder=anchor_holder,
    )
    assert (report.outcomes, report.skipped) == ((), 2)
    assert _held(*crew) == [0, 0]


@pytest.mark.parametrize("peer_side", ["absent", "not-alive", "no-working-memory", "two-agents"])
async def test_a_side_whose_callsign_names_no_single_live_agent_with_working_memory_is_unmatched(peer_side: str) -> None:
    bones = _crew("bones-id", "Bones")
    others = {
        "absent": [],
        "not-alive": [_crew("reyes-id", "Reyes", alive=False)],
        "no-working-memory": [_crew("reyes-id", "Reyes", memory=SimpleNamespace(held_conflicts=None))],
        "two-agents": [_crew("reyes-id", "Reyes"), _crew("reyes-2", " REYES ")],
    }[peer_side]
    holder = DivergenceConflicts(registry=await _registry(bones, *others))
    report = holder.hold_from_divergence(_divergence(_match()), anchor_path=_ANCHOR, anchor_holder="Bones")
    assert report.outcomes == (("bones-id", HoldOutcome.ADDED),)
    assert (report.unmatched, report.skipped, report.refused) == (1, 0, 0)
    assert all(len(o.working_memory.held_conflicts) == 0 for o in others if isinstance(o.working_memory, AgentWorkingMemory))


@pytest.mark.parametrize(("topic", "path"), [
    (None, _PEER), ("", _PEER), ("   ", _PEER), (7, _PEER), ("warp-core", "notebooks/Reyes/" + "x" * 300 + ".md"),
], ids=["topic-none", "topic-empty", "topic-blank", "topic-int", "path-too-long"])
async def test_a_side_whose_hold_raises_value_error_is_refused_and_stores_nothing(topic: Any, path: str) -> None:
    crew = [_crew("bones-id", "Bones"), _crew("reyes-id", "Reyes")]
    holder = DivergenceConflicts(registry=await _registry(*crew))
    report = holder.hold_from_divergence(_divergence(_match(path=path), topic=topic), anchor_path=_ANCHOR, anchor_holder="Bones")
    assert (report.outcomes, report.refused, report.skipped, report.unmatched) == ((), 2, 0, 0)
    assert _held(*crew) == [0, 0]


async def test_a_key_longer_than_the_stored_limit_is_left_off_and_the_topic_is_cut_to_the_stored_limit() -> None:
    bones, reyes = _crew("bones-id", "Bones"), _crew("reyes-id", "Reyes")
    holder = DivergenceConflicts(registry=await _registry(bones, reyes))
    topic = "t" * 600
    report = holder.hold_from_divergence(_divergence(_match(), topic=topic), anchor_path=_ANCHOR, anchor_holder="Bones")
    assert report.divergence_key == f"divergence:Bones:Reyes:{topic}"
    assert len(report.divergence_key) > oc.MAX_DIVERGENCE_KEY_CHARS
    assert [outcome for _, outcome in report.outcomes] == [HoldOutcome.ADDED, HoldOutcome.ADDED]
    [entry] = bones.working_memory.held_conflicts.held()
    assert entry.divergence_key is None and entry.topic == "t" * oc.MAX_TOPIC_CHARS


async def test_a_repeated_match_is_unchanged_and_a_full_store_reports_full_without_raising() -> None:
    bones, reyes = _crew("bones-id", "Bones"), _crew("reyes-id", "Reyes")
    for index in range(oc.MAX_ENTRIES):
        reyes.working_memory.held_conflicts.hold("reyes-id", f"topic {index}", ConflictClaim("a"), ConflictClaim("b"))
    holder = DivergenceConflicts(registry=await _registry(bones, reyes))
    report = holder.hold_from_divergence(_divergence(_match(), _match()), anchor_path=_ANCHOR, anchor_holder="Bones")
    assert report.outcomes == (
        ("bones-id", HoldOutcome.ADDED), ("reyes-id", HoldOutcome.FULL),
        ("bones-id", HoldOutcome.UNCHANGED), ("reyes-id", HoldOutcome.FULL),
    )
    assert _held(bones, reyes) == [1, oc.MAX_ENTRIES]


# --- bounds (rules f and g): 240 agents and 40 matches, four times the sizes expected -------------------------------


async def test_at_four_times_the_expected_size_one_registry_read_and_two_holds_per_pair_up_to_the_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    crew = [_crew(f"id-{index}", f"Crew{index}") for index in range(240)]
    registry = await _registry(*crew)
    reads: list[int] = []
    holds: list[int] = []
    read_all = registry.all
    original_hold = oc.HeldConflicts.hold

    def counting_all() -> list[Any]:
        reads.append(1)
        return read_all()

    def counting_hold(self: Any, *args: Any, **kwargs: Any) -> Any:
        holds.append(1)
        return original_hold(self, *args, **kwargs)

    monkeypatch.setattr(registry, "all", counting_all)
    monkeypatch.setattr(oc.HeldConflicts, "hold", counting_hold)
    matches = [_match(path=f"notebooks/Crew{index}/warp-core.md", callsign=f"Crew{index}") for index in range(1, 41)]
    report = DivergenceConflicts(registry=registry).hold_from_divergence(
        _divergence(*matches, agents=tuple(f"Crew{index}" for index in range(41))),
        anchor_path="notebooks/Crew0/warp-core.md", anchor_holder="Crew0",
    )
    assert len(reads) == 1
    assert len(holds) == 2 * dc.MAX_PAIRS == 64
    assert report.past_limit == 40 - dc.MAX_PAIRS
    assert len(crew[0].working_memory.held_conflicts) == oc.MAX_ENTRIES  # the anchor's store fills at its limit
    assert sum(outcome is HoldOutcome.FULL for _, outcome in report.outcomes) == dc.MAX_PAIRS - oc.MAX_ENTRIES


# --- the switch: the wire site, the restore site and the startup order ----------------------------------------------


class _MindedScout(BaseAgent):
    """A crew agent whose working memory is built as ``cognitive_agent.py:1571`` builds it, with no config."""

    agent_type = "scout"

    def __init__(self, pool: str = "default", **kwargs: Any) -> None:
        super().__init__(pool, **kwargs)
        self._working_memory = AgentWorkingMemory()

    @property
    def working_memory(self) -> AgentWorkingMemory:
        return self._working_memory

    async def perceive(self, intent: Any) -> dict[str, Any]:
        return {}

    async def decide(self, observation: Any) -> dict[str, Any]:
        return {}

    async def act(self, decision: Any) -> dict[str, Any]:
        return {"success": True}

    async def report(self, result: Any) -> Any:
        return result

    async def handle_intent(self, intent: Any) -> None:
        return None


def _pool(config: SystemConfig) -> tuple[ResourcePool, AgentOnboardingService, AgentRegistry]:
    """The AD-1273 harness (test_ad1273_agent_rehydration.py:103-160): a real pool, spawner and onboarding service."""
    config.onboarding.enabled = False
    config.onboarding.naming_ceremony = False
    config.orientation.enabled = False
    registry = AgentRegistry()
    spawner = AgentSpawner(registry)
    spawner.register_template("scout", _MindedScout)
    trust = MagicMock()
    trust.get_score.return_value = 0.5
    callsigns = MagicMock()
    callsigns.get_callsign.return_value = ""
    onboarding = AgentOnboardingService(
        callsign_registry=callsigns, capability_registry=MagicMock(), gossip=MagicMock(),
        intent_bus=IntentBus(SignalManager()), trust_network=trust, event_log=MagicMock(log=AsyncMock()),
        identity_registry=None, ontology=None, event_emitter=MagicMock(), config=config, llm_client=None,
        registry=registry, ward_room=None, acm=None,
    )
    pool = ResourcePool(
        name="scouts", agent_type="scout", spawner=spawner, registry=registry,
        config=PoolConfig(default_pool_size=1, min_pool_size=1, max_pool_size=4), target_size=1,
        on_agent_spawned=onboarding.wire_agent, on_agent_removing=onboarding.unwire_agent,
    )
    return pool, onboarding, registry


@pytest.mark.parametrize("armed", [True, False])
async def test_wire_agent_sets_the_switch_at_boot_and_on_the_recycled_replacement(armed: bool) -> None:
    pool, onboarding, registry = _pool(_config(armed))
    await pool.start()
    try:
        [agent] = registry.get_by_pool("scouts")
        assert agent.working_memory.show_held_conflicts is False  # built with no config
        await onboarding.wire_agent(agent)  # the boot path: create_pool wires after pool.start (runtime.py:2762-2768)
        assert agent.working_memory.show_held_conflicts is armed
        agent.state = AgentState.DEGRADED
        await pool.check_health()  # the recycle path wires the replacement through on_agent_spawned
        replacement = registry.get(agent.id)
        assert replacement is not None and replacement is not agent
        assert replacement.working_memory is not agent.working_memory
        assert replacement.working_memory.show_held_conflicts is armed
    finally:
        await pool.stop()


def test_the_switch_reads_no_config_for_an_agent_without_working_memory_and_arms_only_on_true() -> None:
    no_config: Any = SimpleNamespace()  # reading belief_revision from it raises AttributeError
    assert apply_held_conflicts_switch(MagicMock(), no_config) is False
    assert apply_held_conflicts_switch(SimpleNamespace(), no_config) is False
    agent = SimpleNamespace(working_memory=AgentWorkingMemory())
    assert apply_held_conflicts_switch(agent, MagicMock()) is True  # its flag is a MagicMock: truthy, not True
    assert agent.working_memory.show_held_conflicts is False
    assert apply_held_conflicts_switch(agent, _config(True)) is True
    assert agent.working_memory.show_held_conflicts is True


async def test_after_the_stasis_restore_the_switch_is_set_from_the_flag(caplog: Any) -> None:
    old = AgentWorkingMemory(show_held_conflicts=True)
    old.held_conflicts.hold("bones-id", "warp-core", ConflictClaim("x", source_ids=(_ANCHOR,)), ConflictClaim("y", source_ids=(_PEER,)))
    restored = AgentWorkingMemory.from_dict(old.to_dict(), stale_threshold_seconds=86400.0)
    assert restored.show_held_conflicts is False and len(restored.held_conflicts) == 1  # from_dict builds it off
    plain = SimpleNamespace(id="plain", callsign="", agent_type="plain", pool="plain", is_alive=True)  # no working memory
    runtime = SimpleNamespace(registry=await _registry(_crew("bones-id", "Bones", memory=restored), plain))
    assert finalize_module._apply_held_conflicts_switch(runtime=runtime, config=_config(True)) == 1
    assert restored.show_held_conflicts is True
    assert finalize_module._apply_held_conflicts_switch(runtime=runtime, config=_config(False)) == 1
    assert restored.show_held_conflicts is False
    with caplog.at_level(logging.WARNING, logger="probos.startup.finalize"):
        assert finalize_module._apply_held_conflicts_switch(runtime=SimpleNamespace(), config=_config(True)) == 0
    assert "the held-conflict switch was not set" in caplog.text


def _calls_in_finalize_startup() -> list[tuple[int, str, str]]:
    """``(line, owner name, callee name)`` for every call inside ``finalize_startup``, parsed from bytes."""
    tree = ast.parse((_SRC / "startup" / "finalize.py").read_bytes())
    target = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "finalize_startup")
    calls: list[tuple[int, str, str]] = []
    for node in ast.walk(target):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Attribute):
                calls.append((node.lineno, func.value.id if isinstance(func.value, ast.Name) else "", func.attr))
            elif isinstance(func, ast.Name):
                calls.append((node.lineno, "", func.id))
    return sorted(calls)


def test_startup_sets_the_switch_after_the_restore_and_attaches_the_holder_before_the_loop_starts() -> None:
    """Source scan of production source (a shared contract), parsed from bytes."""
    calls = _calls_in_finalize_startup()
    switches = [line for line, _, name in calls if name == "_apply_held_conflicts_switch"]
    restores = [line for line, _, name in calls if name == "from_dict"]
    cognition = [line for line, _, name in calls if name == "_start_working_memory_cognition"]
    attaches = [line for line, _, name in calls if name == "set_divergence_conflicts"]
    starts = [line for line, owner, name in calls if (owner, name) == ("proactive_loop", "start")]
    assert (len(switches), len(cognition), len(attaches), len(starts)) == (1, 1, 1, 1) and restores
    assert max(restores) < switches[0] < cognition[0]
    assert attaches[0] < starts[0]


def test_the_flag_is_off_by_default_builds_nothing_off_and_refuses_a_non_boolean() -> None:
    assert SystemConfig().belief_revision.open_conflicts_enabled is False
    assert build_divergence_conflicts(BeliefRevisionConfig(), registry=AgentRegistry()) is None
    armed = build_divergence_conflicts(BeliefRevisionConfig(open_conflicts_enabled=True), registry=AgentRegistry())
    assert isinstance(armed, DivergenceConflicts)
    with pytest.raises(ValidationError):
        BeliefRevisionConfig(open_conflicts_enabled="maybe")
```

### Section 8: trackers (P-T1, P-T2)

These anchor exactly as S1's do (S1 section 6, Section 4): each SEARCH is the heading and its blank line, and each REPLACE keeps it, so S2a's entry lands above S1's whichever was applied first, and neither disturbs the other. S1 is applied first in this batch.

**P-T1** (`PROGRESS.md`, after line 1 and its blank line; entries other slices put there stay below this one). SEARCH:

```markdown
# ProbOS Progress

```

REPLACE (substitute `YYYY-MM-DD`):

```markdown
# ProbOS Progress

**AD-1427 S2a (YYYY-MM-DD), #2075 -- when two crew members' notebook entries on one topic diverge, each holds the conflict in working memory and is shown it, behind a flag that is off.**
- **Change.** New module `cognitive/divergence_conflicts.py`: after an AD-554 divergence on the proactive notebook path, and before its bridge alert is checked, `DivergenceConflicts` holds the conflict (S1's `HeldConflicts.hold`) in the working memory of both agents of each divergent pair. Each claim is a notebook entry with its Ship's Records path as the source. Each call reports its outcomes under the scan's alert key, which `bridge_alerts.divergence_dedup_key` now computes for `check_divergence` and the holder alike. The report carries the full key; the holds receive it only when it has at most 512 characters, an entry stores a received key when the hold adds, renews or changes it, and a later unchanged hold keeps the entry's key. The onboarding service sets each agent's held-conflict switch from the flag when it wires the agent, and startup sets it again after the stasis restore. Conditions: the module docstring of `cognitive/divergence_conflicts.py`. Contract `prompts/ad-1427-s2a-divergence-held-in-working-memory.md`.
- **The Captain sees.** Nothing while `belief_revision.open_conflicts_enabled` is false (the default). Armed, a crew member's working-memory context shows "Held belief conflicts" after a divergence on one of its entries, and the vessel log has an `AD-1427` line for each divergence that adds or changes an entry. Nothing in this slice settles an entry: the crew tool and the retraction rule are slice 2b.
- Tests `tests/test_ad1427_s2a_divergence_conflicts.py` (19 functions, 50 cases, new); pins updated in `tests/test_ad1270e1_config_facade.py` (field definitions 1917 to 1918) and `tests/test_ad1152_agentic_correlation.py` (the section's new field).

```

**P-T2** (`DECISIONS.md`, at the head of Era V; entries other slices put there stay below this one). SEARCH:

```markdown
## Era V — Civilization (Phases 31-36)

```

REPLACE (substitute `YYYY-MM-DD`; the heading line keeps the base's em dash):

```markdown
## Era V — Civilization (Phases 31-36)

### AD-1427 S2a -- an AD-554 divergence is held in both agents' working memory (YYYY-MM-DD, #2075)
- **The rule.** For each divergent pair, each agent holds its own notebook entry against the other's, both sourced by their Ship's Records paths. Each call reports under the scan's full alert key; the holds receive the key only when it has at most 512 characters, an entry stores a received key when the hold adds, renews or changes it, and an unchanged hold keeps the entry's key. A callsign names the agent when exactly one live agent with a working memory has it. The holder judges no source and settles nothing. Conditions: the module docstring of `cognitive/divergence_conflicts.py`.
- **Why.** Acceptance line 1 of #2075 through the real notebook path, and the per-scan report slice 3's alert hold reads, before the retraction rule exists. A scan can find fewer or other agents than the scan that added an entry, so slice 3 matches an alert by that scan's report, not by a stored key.
- **Rejected.** Refreshing an entry's key on each unchanged hold (a change to slice 1 for a field that cannot name every scan an entry belongs to); the crew tool and the retraction rule in this slice (with them the slice is about 1,100 lines; they are slice 2b, with the settlement log); `CallsignRegistry` lookups (its lookup method's name holds a substring the build's text scan rejects; a scan of the registry's live agents by callsign stands in); values that carry the entry's content or time (every rewrite would read as changed).

```

## 7. Checks and mutation table

**Focused command** (after applying, and on the frozen candidate as the consolidated focused check; executed in the oracle, section 18, O3: 2,017 collected, about 8.3 minutes at `-n 0`; before the two regenerators exactly three tests are red, named in section 18):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1427_s2a_divergence_conflicts.py tests/test_ad1427_s1_held_conflicts.py tests/test_ad1426_s1_belief_shadow.py tests/test_ad1426_s2_episode_contradictions.py tests/test_ad1426_s3_observable_mismatch.py tests/test_ad1426_s4_corroboration_tool.py tests/test_ad554_realtime_convergence.py tests/test_bf1017_divergence_standing.py tests/test_bf1017_alert_persistence.py tests/test_bf1017_thread_ownership.py tests/test_issue2089_divergence_report.py tests/test_emergent_detector.py tests/test_ad576_llm_unavailability.py tests/test_proactive.py tests/test_ad1251_watch_orders_removed.py tests/test_ad1273_agent_rehydration.py tests/test_ad1343_agent_stop_verify.py tests/test_ad1347_s1_agent_work.py tests/test_ad1347_s3_execution.py tests/test_ad423c_onboarding.py tests/test_ad490_agent_wiring_security_logs.py tests/test_ad513_phase2_manifest.py tests/test_ad640_tiered_trust.py tests/test_ad866_dept_verifier.py tests/test_ad865_crew_delegation.py tests/test_bf1053_recycled_agent_orientation.py tests/test_bf1069_standing_read_and_skill_loaded.py tests/test_cognitive_skill_596b.py tests/test_consensus_integration.py tests/test_issue1419_failed_start_rollback.py tests/test_new_crew_auto_welcome.py tests/test_ontology.py tests/test_onboarding.py tests/test_ontology_skills.py tests/test_orientation.py tests/test_identity_persistence.py tests/test_ad595b_naming_billet.py tests/test_ad1270_working_memory_cognition.py tests/test_ad1270a_startup_receipts.py tests/test_finalize.py tests/test_bf127_crew_only_wm_persistence.py tests/test_ad641d_deliberation.py tests/test_bf235_stale_identity_cache.py tests/test_bf908_crew_scope_token.py tests/test_ad1375_s1c_metabolism.py tests/test_ad1270e1_config_facade.py tests/test_ad1185_config_profiles.py tests/test_config_reference_current.py tests/test_ad1270e2f_knowledge_models.py tests/test_ad1152_agentic_correlation.py tests/test_layer_boundaries.py tests/test_ad1375_s1a_conclusions_and_census.py tests/test_ad1184_ad_ledger.py -q -n 0 -p no:randomly
```

**How the set is built** (rules h, i and l):
- the new file, and S1's file (the consumer of `hold`);
- every test file that constructs `BeliefRevisionConfig` (the four AD-1426 files) or pins its dump (`test_ad1152_agentic_correlation.py:380`, updated by P-C5);
- every test file that calls `check_divergence` or drives the divergence branch (7 files: `test_issue2089_divergence_report.py`, `test_emergent_detector.py`, the three BF-1017 files, `test_ad576_llm_unavailability.py`, `test_ad554_realtime_convergence.py`), and `test_proactive.py` (P-P1 to P-P4);
- every test file that calls `wire_agent` (21 files, Grep `wire_agent\(` under `tests/`) and the two other files that construct `AgentOnboardingService` (`test_identity_persistence.py`, `test_ad595b_naming_billet.py`);
- every test file that calls `finalize_startup` or `_start_working_memory_cognition` (7 files), plus `test_finalize.py` and `test_bf127_crew_only_wm_persistence.py` (the restore's crew rule);
- the config gates: `test_ad1270e1_config_facade.py` (its `field_definitions` pin, P-C4), `test_ad1185_config_profiles.py`, `test_config_reference_current.py`, `test_ad1270e2f_knowledge_models.py` (its `MOVED_MODELS` list does not hold `BeliefRevisionConfig`, per AD-1426 S1's census);
- the layer test (`cognitive` may import `substrate`; a top-level module such as `bridge_alerts` is "core", `test_layer_boundaries.py:141-169`), the stasis census (the new lines compute no wall age: no `time.time() -` and no `.age_seconds()`, `test_ad1375_s1a_conclusions_and_census.py:28-32`) and the ledger test.

**Rule (l): literals added or whose meaning changes, each grepped in `tests/` and `src/`:**

| Literal | Hits before this slice | Disposition |
|---|---|---|
| `open_conflicts_enabled` | none (A1) | new; `test_ad1152_agentic_correlation.py:380` pins the section's dump and is updated (P-C5) |
| a config field count | `test_ad1270e1_config_facade.py:1601` (`field_definitions == 1917`), the only hit for `1917` under `tests/` | updated to 1918 (P-C4) |
| model and name counts | `test_ad1270e1_config_facade.py:1539-1542`, `:1608-1609`, `:1851` | unchanged: no new model or public name |
| default-false boolean census | `config-profiles.yaml:21-25`, read by `check_config_profiles.py` | updated (P-C2), with a row (P-C3) |
| the divergence key text | `test_bf1017_divergence_standing.py`, `test_bf1017_alert_persistence.py` (3 each, Grep `"divergence:`) | unchanged: P-B3 keeps the output; both files are in the command |
| the key's source lines | no test scans `_agents = ":".join` or `divergence:{` (Grep, A2) | no source-scan pin to update |
| `divergence_dedup_key`, `DivergenceConflicts`, `apply_held_conflicts_switch`, `build_divergence_conflicts`, `set_divergence_conflicts`, `_apply_held_conflicts_switch` | none (A1) | new |
| `finalize_startup`'s call census | `test_ad1270a_startup_receipts.py:364-399` counts calls whose name starts with `_wire_`, and `begin_activation_receipts`, `record_activation` and four receipt calls; `test_ad1270_working_memory_cognition.py:862-869` counts `_start_working_memory_cognition` | unchanged: the new names do not start with `_wire_`, and the receipt calls and `_start_working_memory_cognition` keep their counts |
| `ProactiveCognitiveLoop` methods | `architecture-baseline.yaml:862-866` already records `lines` and `methods` | no new row |
| `AgentOnboardingService` size | `architecture-baseline.yaml:273-280` records `lines` only; P-O1 adds no method | no new trigger (the methods trigger is 15 direct methods, `check_architecture_principles.py:188`; the class gains none) |

**Census tests that could change their count (rule i):** no test counts modules under `src` (S1's census, section 7 there). The dormant-class check is report-only and run by no gate (`check_dormant_classes.py:3-6`); `DivergenceConflicts` is built by `build_divergence_conflicts`, which `finalize.py` calls, so it is live. The config-readers check is report-only (`check_config_readers.py:3-6`); the flag is read in `divergence_conflicts.py`.

**Preflight:** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label ad-1427-s2a`, after the regenerators. What this slice changes:

| Check | Expected (not run by the oracle: the bridge denies the preflight; the orchestrator runs it after the regenerators) |
|---|---|
| import origin | unchanged |
| config reference | changes: regenerated with the new field |
| config profiles | changes: P-C2 census and P-C3 row; `check_config_profiles.py:233` requires the `evidence_to_promote` P-C3 gives |
| config facade | changes: baseline regenerated (`field_definitions` 1918, one field row); its count test updated (P-C4) |
| AD ledger | green after `gen_ad_ledger.py` (Section 8 adds two entries) |
| seam contracts | unchanged: nothing under `docs/development/seams` names `check_divergence`, `wire_agent`, `finalize_startup`, `set_belief_shadow`, `_extract_and_execute_actions` or `BeliefRevisionConfig` (A5) |
| architecture fitness | no new row (table above); no `connect`, no `create_task` |
| store registry | unchanged: no new store; entries live in S1's key of the `working_memory` blob |
| compile | green |

**B1, red on base** (the new test file against the tree with S1 applied and this slice not): executed; collection fails with `ImportError: cannot import name 'divergence_dedup_key' from 'probos.bridge_alerts'` (the test file's line 23, the first import this slice adds; Revision note O1).

**Mutation table** (executed in the oracle on 2026-12-18 with S1 and this slice applied: the campaign of record, section 18). Each mutant replaces the anchor text in place and is restored before the next. K1: `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1427_s2a_divergence_conflicts.py -q -n 0 -p no:randomly --tb=no -rf --timeout=60` (O4 adds the 60-second bound). The last column was the drafting call's prediction; every mutant was killed, and the executed killers are in section 18, table O-M (each prediction is among them).

| # | File | Anchor (unique) | Mutant | Property | Killed by (predicted; executed in section 18) |
|---|---|---|---|---|---|
| M1 | divergence_conflicts.py | `if pairs >= MAX_PAIRS:` | `if False:` | the pair limit | bound (80 holds) |
| M2 | divergence_conflicts.py | `or path == anchor or peer.casefold() == author.casefold()` | drop `path == anchor or ` | the anchor's own entry is no pair | skipped[the-anchor-path], [the-anchor-path-padded] |
| M3 | same line | `peer.casefold() == author.casefold()` | `peer == author` | the anchor holder casefolded | skipped[the-anchor-holder] |
| M4 | divergence_conflicts.py | `found[key] = None if key in found else (agent.id, memory)` | `found[key] = (agent.id, memory)` | an ambiguous callsign is unmatched | unmatched[two-agents] |
| M5 | divergence_conflicts.py | `or agent.is_alive is not True:` | drop it | a dead agent holds nothing | unmatched[not-alive] |
| M6 | divergence_conflicts.py | `or not isinstance(memory, AgentWorkingMemory)` (in `_agents_by_callsign`) | drop it | an agent needs a working memory | unmatched[no-working-memory] |
| M7 | divergence_conflicts.py | `except ValueError:` + `refused += 1` | re-raise | a refused side does not stop the call | refused (5 cases) |
| M8 | divergence_conflicts.py | `stored_key = key if len(key) <= MAX_DIVERGENCE_KEY_CHARS else None` | `stored_key = key` | a long key is left off, not refused | long-key test |
| M9 | divergence_conflicts.py | `, (peer, path, author, anchor))` | `,)` (anchor side only) | both agents hold | armed seam, unchanged test, later-scan test (R1, Oracle: pending) |
| M10 | divergence_conflicts.py | `_claim(holder, own_path), _claim(other, other_path),` | swapped | own is the agent's own entry | armed seam |
| M11 | divergence_conflicts.py | `settles_by=SETTLES_BY, divergence_key=stored_key,` | `divergence_key=None` | an entry the call adds or renews stores this scan's key when it fits (at most 512 characters) | armed seam, later-scan test (R1, Oracle: pending) |
| M12 | divergence_conflicts.py | `if not conv_result.get("divergence_detected"):` + `return HeldReport()` | drop both lines | no divergence holds nothing | empty-report[not-detected], [no-flag] |
| M13 | divergence_conflicts.py | `return bool(self.outcomes) and all(` | `return all(` | nothing held is not unchanged | unchanged test |
| M29 (R1) | divergence_conflicts.py | `key = divergence_dedup_key(conv_result)` | `key = "divergence:Bones:Ezri:Reyes:warp-core"` | the report carries this scan's key | armed seam, unchanged test, long-key test, later-scan test (Oracle: pending) |
| M14 | divergence_conflicts.py | `memory.show_held_conflicts = config.belief_revision.open_conflicts_enabled is True` | `= bool(config.belief_revision.open_conflicts_enabled)` | only True arms | switch test (MagicMock config) |
| M15 | divergence_conflicts.py | `if not isinstance(memory, AgentWorkingMemory):` + `return False` (in `apply_held_conflicts_switch`) | drop both lines | no config read without a working memory | switch test |
| M16 | agent_onboarding.py | `apply_held_conflicts_switch(agent, self._config)` | `pass` | **the wire site** | wire test [True] |
| M17 | finalize.py | `_apply_held_conflicts_switch(runtime=runtime, config=config)` (the call) | delete | **the restore site** | startup-order test |
| M18 | finalize.py | `return sum(1 for agent in runtime.registry.all() if apply_held_conflicts_switch(agent, config))` | `return 0` | the helper sets each memory | restore test |
| M19 | finalize.py | `proactive_loop.set_divergence_conflicts(` block | delete the call | the holder is attached | startup-order test |
| M20 | proactive.py | the P-P4 `if self._divergence_conflicts is not None:` block | delete | **the notebook path holds** | armed seam |
| M21 | proactive.py | the P-P4 block | moved after `await self._emit_divergence_bridge_alert(conv_result)` | **held before the alert check** | armed seam (`held_at_check`) |
| M22 | divergence_conflicts.py | `if config.open_conflicts_enabled is not True:` + `return None` | drop both lines | **off builds nothing** | off seam, flag test |
| M23 | bridge_alerts.py | `if len(agents) >= 2 else "unknown"` | `if len(set(agents)) >= 2 else "unknown"` | the base's key for a repeated agent | key[one-twice] |
| M24 | bridge_alerts.py | `topic = divergence_data.get("divergence_topic", "unknown")` | `... .get("divergence_topic") or "unknown"` | the base's key for an empty topic | key[empty-topic-no-agents] |
| M25 | divergence_conflicts.py | `except Exception:` (in `hold_from_divergence`) | `except ZeroDivisionError:` | a failure stays inside | failing-holder seam, empty-report[none] |
| M26 | finalize.py | `except Exception:` (in `_apply_held_conflicts_switch`) | `except ZeroDivisionError:` | log-and-degrade | restore test |
| M27 | knowledge.py | `open_conflicts_enabled: bool = Field(` + `default=False,` | `default=True,` | **off by default** | flag test |
| M28 | divergence_conflicts.py | `found = agents.get(holder.casefold())` | `found = agents.get(holder)` | callsigns match casefolded | armed seam |

Not in the table, with the reason:
- that an unchanged hold keeps the stored key (R1): the line is S1's (`open_conflicts.py:326-327` in the batch tree), outside this slice's files; the later-scan test pins S2a's reliance on it, and S1's own table owns its mutants;
- the `isinstance(match, Mapping)` tests: skipped[none], [a-str] and [an-int] reach them, and without them `None.get` raises `AttributeError`, which M25's handler turns into an empty report, so the skipped count assertion fails anyway;
- the log line: no property rests on its text.

**Operation counts (rule f).** The bound test counts `AgentRegistry.all` calls (1) and `HeldConflicts.hold` calls (64 for 40 usable pairs, `MAX_PAIRS` 32) at 240 agents.

## 8. Phases (the orchestrator; checkpoint after each)

1. **Preconditions.** S1 is applied and its focused command green. `git rev-parse HEAD`; `git diff --stat HEAD` shows only S1's files, this contract and any batch-mate's files. A Glob for `src/probos/cognitive/divergence_conflicts.py` and `tests/test_ad1427_s2a*` returns nothing. A Grep for `open_conflicts_enabled|divergence_dedup_key|DivergenceConflicts|apply_held_conflicts_switch` in `src`, `tests` and `docs/development` returns nothing (A1).
2. **Apply** Sections 1 to 7. Checkpoint: `pytest --collect-only -q tests/test_ad1427_s2a_divergence_conflicts.py` lists 50.
3. **Regenerate** the config reference and the facade baseline (section 4).
4. **Focused command and preflight** (section 7).
5. **Mutation campaign** only for a source file that differs from its block (section 7).
6. **Trackers.** Substitute `YYYY-MM-DD` in P-T1 and P-T2. Run `gen_ad_ledger.py`, then `--check`, then `git diff --check`.
7. **Stage** the section 4 paths by name. Checkpoint: `git diff --cached --stat` lists exactly 16 files (12 code, config, docs and test, 4 trackers), none with more than 200 deletions.

## 9. Gate (main session only)

1. Merge main into the branch first. Then regenerate the ledger pair (`gen_ad_ledger.py`, then `--check`).
2. Run the focused command on the frozen candidate (with S1's, as one consolidated check for the batch).
3. Run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label <batch label>` and repair each cheap failure. Then make the commits locally.
4. Read **Selected gate status** in `.github/agents/orchestrator.agent.md`. While it does not read `in effect from ...`, run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label <batch label> --receipt logs/gates/<batch label>.receipt.json`, once for the batch.
5. Before the merge into main, run `d:/ProbOS/.venv/Scripts/python.exe scripts/nightly_status.py --check-merge`. Exit 3 means the PR waits.

Any change after the gate invalidates it.

## 10. Review (`git diff --cached`)

Brief the Diff Reviewer with properties to verify:
- With the flag false (the default): `build_divergence_conflicts` returns None; the notebook branch makes no call; `wire_agent` and the restore helper set `show_held_conflicts` to False, the value S1's constructor and `from_dict` give; `check_divergence` gives the base's key for every input.
- The holder runs before `_emit_divergence_bridge_alert` in the divergence branch and after the AD-1426 recorder.
- `hold_from_divergence` catches `Exception` and has no `await`; a failure leaves the typed event and the alert check in place.
- `apply_held_conflicts_switch` reads no config for an agent whose `working_memory` is not an `AgentWorkingMemory`, and arms only on `is True` (a `MagicMock` config, used by several onboarding tests, gives False).
- `_apply_held_conflicts_switch` is called once in `finalize_startup`, after every `from_dict` call and before `_start_working_memory_cognition`; the holder is attached before `proactive_loop.start()`.
- The report's `divergence_key` is this scan's `divergence_dedup_key(conv_result)` at full length; `hold` is given the key only when it has at most `MAX_DIVERGENCE_KEY_CHARS` characters, an entry stores a given key only when `hold` adds, renews or changes it, and no text claims an entry or a hold always carries the key, and no text claims the stored key is the latest scan's (review round 1).
- No call of `CallsignRegistry`'s lookup method (R2). No new store, no trust, confidence, event-bus or episodic call.
- Every condition stated in a docstring, comment, config description, tracker or the PR text is the check the code makes (rules a and m). No "never", "only" or "cannot" without a cited line.
- The consumers that must accept the change: S1's `HeldConflicts.hold` and render (`open_conflicts.py:295-381`); `check_divergence` and its BF-1017 records (`bridge_alerts.py:878-935`); `_extract_and_execute_actions` and its public wrapper used by the Ward Room post pipeline (`proactive.py:3082-3090`, `ward_room_pipeline.py:293`); `runtime.create_pool` and the pool's recycle path (`runtime.py:2724-2768`); `finalize_startup`'s receipt census (`test_ad1270a_startup_receipts.py:364-399`); the config gates.

## 11. PR body

> AD-1427 S2a (`Refs #2075`). When the proactive notebook path detects an AD-554 divergence, and before its bridge alert is checked, the new `cognitive/divergence_conflicts.py` holds the conflict in the working memory of both agents of each divergent pair (S1's `HeldConflicts.hold`). Each claim is a notebook entry with its Ship's Records path as the source. Each call reports its outcomes under the scan's alert key, which `bridge_alerts.divergence_dedup_key` now computes for `check_divergence` and the holder alike, with the base's output. The report carries the full key; the holds receive it only when it has at most 512 characters, an entry stores a received key when the hold adds, renews or changes it, and a later unchanged hold keeps the entry's key (slice 3 reads each scan's report). New flag `belief_revision.open_conflicts_enabled`, default false. The onboarding service sets each agent's held-conflict switch from it when it wires the agent, and startup sets it again after the stasis restore. The conditions are in the module docstring. With the flag false nothing is held and the notebook path emits and checks what it does armed; a failure inside the holder is logged and leaves the event and the alert check in place. This slice judges no source and settles nothing: the crew tool, the retraction rule and the settlement log are slice 2b. Tests: `tests/test_ad1427_s2a_divergence_conflicts.py` (19 functions, 50 cases); pins updated in `test_ad1270e1_config_facade.py` and `test_ad1152_agentic_correlation.py`; config reference, facade baseline and profile manifest regenerated or extended. Review: <rounds and outcome>. Gate: `<batch label>`, <full | selected, <n> targets | full fall-back: <reasons>>; receipt `logs/gates/<batch label>.receipt.json`. **The Captain sees nothing after the merge until he arms the flag.**

## 12. What this does not change

- S1's files: `open_conflicts.py`, `agent_working_memory.py` and S1's tests.
- The belief shadow ledger and every AD-1426 path; `belief_shadow_store.py`'s schema (R4).
- `records_store.py`'s scan; `CallsignRegistry`.
- The crew tools and their registration (S2b): `tools/`, `agent_mode.py`, `agentic_dispatch.py`, `effect_tiers.py`, `runtime.py`.
- `check_divergence`'s decisions: cooldown, standing records, in-flight records (S3 adds the hold).
- `config/system.yaml`, `ui/`, `types.py`.

## 13. Tracking

- `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2), the ledger pair (regenerated, not edited by hand).
- `docs/development/roadmap.md`: no row (no BF).
- #2075: after the merge the orchestrator records on the slicing comment that S2 is cut into S2a and S2b (R1) and ticks S2a. Acceptance line 1 now also crosses the real notebook path (the armed seam test). Line 2 waits for S2b, line 3 for S3, and line 4 for the Captain's decision on moving it to #1123.

## 14. Acceptance criteria

- The 50 new cases pass and every focused file stays green.
- **Review round 1:** a later scan with fewer peers reports its own key and `unchanged`, the unchanged entry keeps the key of the scan that added it, and a renewed entry takes the current scan's key (keys of at most 512 characters; later-scan test; M9, M11, M29 killed: Oracle: pending).
- **#2075 acceptance line 1, through the real path:** a real AD-554 scan behind the proactive notebook path holds the pair in both agents' working memory before the alert check, and the agent's working-memory render shows the entry (armed seam test; M9, M10, M20, M21 killed).
- **Rule k:** off, nothing is held and the path emits and checks what it does armed (off seam test; M22 killed); the key is the base's (C4; M23, M24 killed); the switch is False off (wire and restore tests).
- **Rule d:** the wire site at boot and on a recycled replacement, through a real pool, spawner and onboarding service (M16 killed); the restore site after `from_dict` and before the cognition start, and the holder attached before the loop starts (M17, M19 killed).
- **Rule e:** every input row of section 7's tests (M2 to M8, M12 killed).
- **Rules f and g:** one registry read and 64 holds at 240 agents and 40 matches (M1 killed).
- The preflight is green after the two regenerators.
- M1 to M29 KILLED.
- No file outside section 4 changed.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Verified Against Codebase (2026-12-18, `dfa27abda`; S1's files read in the oracle tree `G:\tmp\arch-oracle-2075s2`)

```
git log --oneline -1
  dfa27abda #2072: Trackers amended: the provenance check keeps the label unknown (Refs #2072)

Grep "def check_divergence|divergence_topic|divergence_agents" src/probos/bridge_alerts.py
  878:    def check_divergence(self, divergence_data: dict) -> list[BridgeAlert]:
  884:        topic = divergence_data.get("divergence_topic", "unknown")
  885:        agents = divergence_data.get("divergence_agents", [])
  891:        _agents = ":".join(sorted(set(agents))) if len(agents) >= 2 else "unknown"
  892:        key = f"divergence:{_agents}:{topic}"
  899-903: detail reads agents, departments, topic and similarity
Grep "^import|^from" src/probos/bridge_alerts.py
  14-22: logging, time, uuid, dataclasses, enum, pathlib, typing (TYPE_CHECKING, Any, Callable), bridge_alert_state
Read bridge_alerts.py:54-61 -> _score_text, then @dataclass class _DivergenceStanding
Read bridge_alerts.py:143-155 -> BridgeAlertService.__init__: every argument has a default

Grep "check_cross_agent_convergence|divergence_matches" src/probos/knowledge/records_store.py
  1328-1343: result keys (divergence_detected/agents/departments/topic/similarity/matches)
  1405-1413: match_info: callsign, department, topic_slug, similarity, path ("notebooks/<callsign>/<file>"), content, frontmatter
  1419-1426: divergence = same topic slug, similarity below the threshold, another department
  1515-1522: divergence_agents sorted (anchor + matches); divergence_topic = anchor slug; matches without "content"

Read src/probos/proactive.py
  65-66:   if TYPE_CHECKING: from probos.cognitive.belief_shadow import BeliefShadowRecorder
  807:     self._belief_shadow: "BeliefShadowRecorder | None" = None  # AD-1426: set_belief_shadow()
  835-837: def set_belief_shadow(...)
  3350:    callsign = getattr(agent, 'callsign', '') or agent.agent_type  # BF-218
  3495-3497: _notebook_path = await self._runtime._records_store.write_notebook(callsign=callsign, ...)
  3525-3529: conv_result = await ...check_cross_agent_convergence(anchor_callsign=callsign, ...)
  3604-3612: if conv_result.get("divergence_detected"): ... record_divergence(...) ... # 1. Emit typed event
  3627:    await self._emit_divergence_bridge_alert(conv_result)
  3641-3642: except Exception: logger.debug("AD-554: Cross-agent scan failed ...")
  3082-3090: extract_and_execute_actions (public wrapper); ward_room_pipeline.py:293 calls it
  4138-4163: _emit_divergence_bridge_alert -> rt.bridge_alerts.check_divergence(conv_result)

Read src/probos/cognitive/belief_shadow.py:101-130 (record_divergence: anchor_path, anchor_holder; the pattern followed)
Read src/probos/cognitive/belief_shadow_store.py
  35:    SCHEMA_VERSION = 1
  48-50: trigger_kind TEXT NOT NULL CHECK (trigger_kind IN ('ad554_divergence', 'ad583f_observable_mismatch', 'ad403_episode_contradiction'))
  171-177: start() refuses a version not in (0, SCHEMA_VERSION)
Read src/probos/substrate/event_log.py:624-636 (EventLog.log(category, event, agent_id, ..., data=...); for S2b)

Read src/probos/startup/finalize.py
  1215:  async def _start_working_memory_cognition(*, runtime: Any, config: "SystemConfig") -> None:
  4513:  async def finalize_startup(
  4773-4776: set_belief_shadow(getattr(runtime, "belief_shadow", None)); await proactive_loop.start()
  6807-6845: AD-573 restore: from_dict(...) at 6826; agent._working_memory = restored_wm at 6840
  6851:  await _start_working_memory_cognition(runtime=runtime, config=config)
Grep "proactive_loop\.start\(|\.from_dict\(|_start_working_memory_cognition\(" finalize.py
  4776, 6826, 6851 (one each inside finalize_startup); 1215 is the definition
Grep "runtime\.registry" finalize.py -> 4834, 4847 and 30 more unguarded reads

Read src/probos/agent_onboarding.py
  43-71:   __init__(..., config: SystemConfig, ...); self._config = config
  183:     async def wire_agent(self, agent: Any) -> None:
  203:     _is_replacement = getattr(agent, "is_replacement", False) is True   (duck-typed agents)
  207-210: callsign = self._callsign_registry.get_callsign(agent.agent_type); agent.callsign = callsign
  241, 449, 511, 567: local imports from probos.cognitive
Read src/probos/runtime.py
  2724-2742: on_agent_spawned = self.onboarding.wire_agent (wrapped by born_at_prior when a trust prior is set)
  2762-2768: await pool.start(); for agent in registry.get_by_pool(name): await on_agent_spawned(agent)
  2947-2964: onboarding service built before the agent fleet, config=self.config
Read src/probos/cognitive/cognitive_agent.py:1570-1571 (AgentWorkingMemory() with no config), :1909-1912 (working_memory property)
Read src/probos/substrate/registry.py:29-74 (register async; get; get_by_pool; all cached)
Grep src/probos/substrate/agent.py -> 39: callsign: str = ""; 113-114: is_alive -> state in (ACTIVE, DEGRADED); 46: __init__(self, pool="default", **kwargs)
Read src/probos/crew_profile.py:755-778 (CallsignRegistry's lookup method; not called, R2)
Read src/probos/types.py:517-524 (MemorySource; SHIP_RECORDS = "ship_records" at 521)

Read src/probos/config_models/knowledge.py:424-444 (BeliefRevisionConfig: enabled, shadow_retention_days)
Read docs/development/config-profiles.yaml:15-25 (census 454/234/220/86/148), 719-751 (belief_revision.enabled row; crew_attention_shadow row; ci_divergences)
Read tests/test_ad1270e1_config_facade.py:1599-1601 (field_definitions == 1917)
Read tests/test_ad1152_agentic_correlation.py:378-380 (belief_revision dump pinned)
Grep docs/development config-* -> config-facade-baseline.yaml:51 field_definitions: 1917; :822-830 BeliefRevisionConfig; config-reference.md:734
Read tests/test_ad1270a_startup_receipts.py:364-399 (_wire_ calls after begin_activation_receipts; receipt counts)
Read tests/test_ad1270_working_memory_cognition.py:131-145, 862-869 (AST order precedent)
Read tests/test_ad1426_s1_belief_shadow.py:1-90, 282-370 (the notebook seam harness)
Read tests/test_ad1273_agent_rehydration.py:48-160 (the pool and onboarding harness)
Read docs/development/architecture-baseline.yaml:12-31, 273-280, 348-352, 862-866
Read tests/test_layer_boundaries.py:35-57, 141-169
Grep scripts/check_architecture_principles.py -> 187-188: SRP_MAX_BODY_LINES = 500, SRP_MAX_DIRECT_METHODS = 15
Read scripts/check_dormant_classes.py:1-38, scripts/check_config_readers.py:1-24 (both report-only)
Grep scripts/gen_ad_ledger.py -> 113 token regex; 126-132 status patterns (131: \bOPEN\b)

S1, in the oracle tree (G:\tmp\arch-oracle-2075s2):
  open_conflicts.py:47 MAX_ENTRIES = 20; :50 MAX_TOPIC_CHARS = 200; :57 MAX_DIVERGENCE_KEY_CHARS = 512; :65 HEADER
  open_conflicts.py:78-83 HoldOutcome (added, unchanged, updated, renewed, full)
  open_conflicts.py:149-157 conflict_id; :160-180 ConflictClaim(value, source_label="unknown", source_ids=())
  open_conflicts.py:295-342 hold(agent_id, topic, own, other, *, settles_by="", divergence_key=None) -> HoldResult; ValueError on bad input
  open_conflicts.py:259-267 _render_line format; :366-381 render
  agent_working_memory.py:319-325 show_held_conflicts keyword and attribute; :382-384 held_conflicts property; :1026-1032 from_dict(data, *, stale_threshold_seconds, clock)

Review round 1 (2026-12-18), S1 as committed in the batch tree D:\ProbOS-worktrees\ad1427 (S1 after its round-1 repair):
  open_conflicts.py:302-311 hold(..., settles_by="", divergence_key=None)
  open_conflicts.py:325-327 held entry, same own and other values -> return HoldResult(HoldOutcome.UNCHANGED, existing)  (key not touched)
  open_conflicts.py:328-333 UPDATED: divergence_key=key or existing.divergence_key
  open_conflicts.py:334-341 RENEWED (a settled id): a new OpenConflict with divergence_key=key and a new opened_at
  open_conflicts.py:351-371 settle(conflict_id, *, kept: ClaimSide | str, source_ids=()) -> the settled entry or None
  open_conflicts.py:295-299 held(): HELD entries, oldest opened_at first
  The orchestrator's probe probe_s2a_key.py (session c0314129): K1 -> added, K1; same claims with K2 -> unchanged, stored K1
```

## 16. Absence Verified (2026-12-18 at `dfa27abda`)

```
A1 CLAIM: none of the new names exists yet
   RUN:   Grep "open_conflicts_enabled|divergence_dedup_key|DivergenceConflicts|apply_held_conflicts_switch|divergence_conflicts" (repo, excluding prompts/)
   FOUND: no matches
   HOLDS: yes

A2 CLAIM: no test scans the source lines P-B3 replaces
   RUN:   Grep "_agents = |divergence:\{|sorted\(set\(agents\)\)" tests/
   FOUND: only unrelated `self._agents = ...` assignments in test doubles (no hit on the formula or the f-string)
   HOLDS: yes

A3 CLAIM: the only test that pins the config field count is test_ad1270e1_config_facade.py:1601,
          and the only test that pins the belief_revision dump is test_ad1152_agentic_correlation.py:380
   RUN:   Grep "1917|field_definitions" tests/ ; Grep "shadow_retention_days" tests/*.py
   FOUND: test_ad1270e1_config_facade.py:1600-1601 (plus three thread ids in a JSON test data file); test_ad1152_agentic_correlation.py:380
   HOLDS: yes

A4 CLAIM: no test drives the AD-573 restore block of finalize_startup
   RUN:   Grep "Restored working memory|AD-573: Restore|_restore_working_memory" tests/
   FOUND: no files
   HOLDS: yes (hence R3: a helper tested directly, plus an AST order test)

A5 CLAIM: no seam catalog entry names a function this slice edits
   RUN:   Grep "check_divergence|wire_agent|extract_and_execute_actions|set_belief_shadow|finalize_startup|BeliefRevisionConfig" docs/development/seams
   FOUND: no matches
   HOLDS: yes

A6 CLAIM: wire_agent's production callers are the pool spawn hook and create_pool's boot loop
   RUN:   Grep "wire_agent\(" src/probos
   FOUND: agent_onboarding.py:183 (definition), :619 (unwire_agent), ontology/service.py:168 and ontology/departments.py:91
          (a different, department wire_agent), runtime.py:2740 (born_at_prior); runtime.py:2725 passes the bound method as on_agent_spawned
   HOLDS: yes

A7 CLAIM: an agent's working memory is assigned at construction and by the AD-573 restore, nowhere else
   RUN:   Grep "\._working_memory = |AgentWorkingMemory\(|AgentWorkingMemory\.from_dict\(" src/probos
   FOUND: cognitive_agent.py:1571, finalize.py:6826, finalize.py:6840; dream_adapter.py:115 stores a reference on the dream adapter, not on an agent
   HOLDS: yes

A8 CLAIM: the divergence branch is reached through _extract_and_execute_actions only
   RUN:   Grep "_extract_and_execute_actions\(" src/probos ; Grep "extract_and_execute_actions" src/probos
   FOUND: proactive.py:1641 (the think loop), :3090 (the public wrapper), :3236 (definition); ward_room_pipeline.py:293 (the wrapper)
   HOLDS: yes

A9 CLAIM: no test builds ProactiveCognitiveLoop with __new__ and reaches the divergence branch
   RUN:   Grep "ProactiveCognitiveLoop\.__new__" tests/ (15 files) ; Grep "_belief_shadow\b|set_belief_shadow" tests/
   FOUND: 15 files use __new__; none sets _belief_shadow, which the same branch reads without a class default (proactive.py:807, :3608)
   HOLDS: yes, executed in the oracle (section 18, item b): test_proactive.py and test_cognitive_skill_596b.py are in the focused command
          (green); the other 13 (test_ad1156_plan_mode_side_effects, test_ad625_comm_discipline, test_ad636_llm_priority_scheduling,
          test_ad654d_internal_emitters, test_bf1020_s1_cut_notices, test_bf1020_s2_whole_post_lookup, test_bf198_router_proactive_dedup,
          test_bf211_proactive_loop_resilience, test_bf237_pipeline_post_budget, test_combo_c_ad575c_dm_self_ref, test_counselor_therapeutic,
          test_graduated_zones, test_proactive_quality) ran with S1 and S2a applied: 410 passed. Their only "divergence" hits are the avatar
          divergence of test_ad1156 (probos.avatars.divergence_detector), a different path
```

## 17. Prior Art and Blind Spots (date used: 2026-12-18)

- **Internal.** `docs/research/crew-belief-consistency.md` §11 rank 2 is the source of #2075's design; S1's section 17 applied it to the entry. For S2a: the research doc's "the agent knows it is already handling the conflict" (the BF-239 pattern) needs an entry created by the system the moment the system knows; the AD-554 scan is that moment. AD-1426 S1 (`belief_shadow.py:101-130`) is the pattern followed: a hook in the same branch, both directions of each pair, log-and-degrade.
- **External.** Not searched: S2a is ProbOS plumbing (a hook from an existing detector into an existing store). S1's review covered the outside analogues (ATMS nogoods, Mem0's update path). `docs/research/reference-projects.md` was not consulted for overdue rows, as no external search was made; considered, deferred to S2b, whose retraction rule has outside analogues (belief revision, provenance-gated updates).
- **Blind spots named:**
  1. An agent that renamed itself after writing an entry: the entry's directory carries the old callsign, which names no agent, so that side is unmatched (counted, logged).
  2. Two live agents sharing a callsign (non-crew pools of one type): both are unmatched rather than one chosen.
  3. Without S2b no agent can settle an entry, so an armed vessel accumulates entries to S1's limit of 20 per agent; past it a new divergence returns `FULL` for that agent. The profile row says no profile arms the flag; the Captain arms it for a trial.
  4. The values are constant per pair, so "unchanged" holds while the pair is held, even if the entries are rewritten. This is the intended input to S3; a rewrite that changes the agents' positions is S4's settlement question.
  5. A key over 512 characters (many agents, a long slug) leaves the entry without a key; the report still carries the full key, which is what S3 matches (section 1).
  8. (Review round 1.) The participant set changes between scans: a peer that rewrites its entry to agree drops out of the next scan, whose alert key names fewer agents. The pairs still found are held unchanged and keep their first key (none, when that key was over 512 characters); the dropped pair stays held until S2b settles it. S3 matches on the scan's report, and the later-scan test pins all three facts.
  6. A callsign is a directory name in the records repository; it reaches the prompt through the value, which the render cuts to 32 characters (S1).
  7. The holder runs synchronously on the event loop: at most 64 holds per scan, measured by count (rule f); its time at 4x is probe P4.

## 18. Oracle: executed 2026-12-18 (the commands as drafted, then the results and Revision notes)

Oracle tree `G:\tmp\arch-oracle-2075s2` (detached at `dfa27abda`, S1 applied), probe directory `G:\tmp\arch-probe-2075s2`. Interpreter and options as S1's oracle: `d:/ProbOS/.venv/Scripts/pytest.exe <targets> -o pythonpath=G:/tmp/arch-oracle-2075s2/src -o addopts= -n 0 -p no:cacheprovider --rootdir G:/tmp/arch-oracle-2075s2 -q`, one process at a time. Not before the host's test lock is free.

1. **B1.** Write Section 7's test file into the oracle tree before applying anything else; run it. Expected: a collection error naming `probos.cognitive.divergence_conflicts`.
2. **Application.** Write Section 1's file. Apply every SEARCH/REPLACE of Sections 2 to 6 with an exact-match edit that refuses a SEARCH found zero times or more than once. Grep both new files for `fix|clos|resolv` (case-insensitive): expected none. Also Grep the description in P-C1, the profile row in P-C3 and Section 8's text.
3. **New tests.** Run the new file: expected 49 passed. Record the time.
4. **Focused command** (section 7, without `test_ad1184_ad_ledger.py` and the config-reference, facade and profile gates, which need the regenerators that only the orchestrator can run): record passed, failed and time. Any red outside the new file is a hard stop for a Revision note.
5. **Probes** (write each as `G:\tmp\arch-probe-2075s2\test_probe_*.py`, printing values; run with the options above):
   - **P1, the agent's cost.** Render the armed seam's entry for Bones: the section's characters and `len // 4` tokens, the line's length, and the same for 3 entries with 14-character callsigns and a 64-character topic (S1's render bound is 240 characters a line).
   - **P2, the opener's cases.** For one scan: the report when the peer's working memory is absent (unmatched), full (`FULL`), already holds the pair (`UNCHANGED`), holds the pair settled (`RENEWED`), and holds the pair with different values (`UPDATED`, by holding first with other values through S1).
   - **P3, the stored size.** `len(json.dumps(wm.to_dict()))` for a memory with 0, 1 and 20 divergence entries (the size of one settlement-log row is S2b's).
   - **P4, the time at 4x.** `time.perf_counter` over 100 calls of the bound test's scan (240 agents, 40 matches): median and maximum per call.
   - **P5, the census counts.** If the bridge then allows it, `python -P scripts/check_config_profiles.py --check` after P-C2; otherwise the orchestrator's preflight measures it and a Revision note replaces P-C2's predicted counts.
6. **Mutation campaign.** M1 to M28 of section 7, each applied alone with K1 and restored before the next; after the last restore, rerun K1 (49 passed). Mark it the campaign of record with the base tree and, if the bridge allows hashing, each file's sha256; otherwise text equality with the fenced blocks, as S1's oracle did.
7. **Write back.** Replace each *(not executed)* mark with the measured result, or add a Revision note (dated, numbered) for anything that changed; set the Status line.

### Results (oracle tree `G:\tmp\arch-oracle-2075s2` at `dfa27abda` + S1, one pytest process at a time, `-n 0`, the interpreter and options above)

**Application.** Section 1's file and Section 7's file written from their fenced blocks. All 15 SEARCH/REPLACE blocks of Sections 2 to 6 applied with an exact-match edit that refuses a SEARCH found zero times or more than once: each matched exactly once. Section 8's two anchors (`PROGRESS.md:1-2`, `DECISIONS.md:11-12`) each occur once; the trackers were not applied in the oracle (as S1's oracle did not: dates are the Builder's). Grep `fix|clos|resolv` (case-insensitive) over both new files: no match; over P-C1, P-C3 and Section 8: no match. Section 8 and the PR body hold no ledger status word as a word.

| Item | Result |
|---|---|
| B1 | red: `ImportError: cannot import name 'divergence_dedup_key' from 'probos.bridge_alerts'` at collection (O1) |
| New tests | 49 passed, 5.0 s (1.6-1.9 s on each later K1 run) |
| Focused command, part A (22 files: the new file, S1, AD-1426 x4, the divergence-branch files, `test_proactive.py`, `test_ad1251`, the config gates, `test_ad1152`, layers, stasis census) | 1,094 passed, 3 failed, 138 s. The three: `test_ad1270e1_config_facade.py::test_committed_baseline_records_the_measured_surface` (`assert 1917 == 1918` at `:1602`), `::test_check_is_green_on_the_committed_baseline` (the six differences of O2), `test_config_reference_current.py::test_the_reference_matches_the_models` (STALE). All three read an artifact the regenerators write |
| Focused command, part B (30 files: every `wire_agent`, `AgentOnboardingService` and `finalize_startup` test file) | 886 passed, 1 skipped (the static `@pytest.mark.skip` at `test_ad641d_deliberation.py:251`), 355 s. The process printed this summary and then did not exit; it was stopped at the tool's limit about 20 minutes later (O3) |
| `test_ad1184_ad_ledger.py` (Section 8 not applied) | 33 passed, 1.8 s |
| P1, the agent's cost | one entry: section 278 characters, 69 tokens (`len // 4`); lines 62 (header), 188 (the entry), 26. Three entries, 14-character callsigns, 64-character topics: 779 characters, 194 tokens, each entry line 229 characters (S1's bound 240) |
| P2, the outcomes of one scan | peer absent: Bones `added`, `unmatched` 1. Peer full: Bones `added`, Reyes `full`. Again: both `unchanged`, `report.unchanged` True. Reyes settled its entry first: Bones `unchanged`, Reyes `renewed`. Reyes held the pair with other values first: Bones `added`, Reyes `updated` |
| P3, the stored size | `len(json.dumps(wm.to_dict()))`: 503 with no entry, 1,042 with 1, 10,936 with 20 (about 520 characters an entry) |
| P4, the time at 4x | 240 agents, 40 matches, 64 holds a call: first 0.77 ms, median 0.61 ms, max 1.01 ms over 100 calls |
| P5, the census | 455 reachable, 235 default false, 220 default true, 86 armed by `config/system.yaml`, 149 never armed; the new flag is among the default-false paths. Equal to P-C2 |
| Item (a), the recycled replacement | executed: `test_wire_agent_sets_the_switch_at_boot_and_on_the_recycled_replacement[True]` and `[False]` pass through a real `ResourcePool.check_health` recycle, whose replacement is wired by `_notify_agent_spawned` -> `on_agent_spawned` (`pool.py:85-88`); `runtime.create_pool` passes `onboarding.wire_agent` (or `born_at_prior`, which awaits it) as that hook (`runtime.py:2724-2752`). M16 removes the wire call and `[True]` fails |
| Item (b), the 15 `__new__` files | executed: 2 in the focused command (green), the other 13 run in the oracle: 410 passed, 10.5 s (A9 names them) |
| Item (c), the census counts | P5 above; `test_ad1185_config_profiles.py` green in part A (`checker.main(["--check"]) == 0` at `:841`, `default_false` 235 at `:866`, and the P-C3 row's `evidence_to_promote` node ids resolve) |

**Table O-M: the mutation campaign of record** (K1 after each mutant; every mutant restored before the next; after the last restore K1 gave 49 passed, and a Grep found no mutant text left in the five edited source files). The bridge denies hashing, so the record is text equality: each file was produced by applying this contract's blocks, and each mutant was restored by the inverse exact-match edit. If a Builder's file differs from its block, rerun the rows of that file.

| # | Killed | Killing tests (executed) |
|---|---|---|
| M1 | yes | bound |
| M2 | yes | skipped[the-anchor-path], [the-anchor-path-padded] |
| M3 | yes | skipped[the-anchor-holder] |
| M4 | yes | unmatched[two-agents] |
| M5 | yes | unmatched[not-alive] |
| M6 | yes | unmatched[no-working-memory] |
| M7 | yes | refused (all 5 cases) |
| M8 | yes | long-key test |
| M9 | yes | 14: armed seam, unchanged test, unmatched (4), refused (5), long-key, repeated-match, bound |
| M10 | yes | armed seam |
| M11 | yes | armed seam |
| M12 | yes | empty-report[not-detected], [no-flag] |
| M13 | yes | unchanged test |
| M14 | yes | switch test |
| M15 | yes | switch test, restore test |
| M16 | yes | wire test [True] |
| M17 | yes | startup-order test |
| M18 | yes | restore test |
| M19 | yes | startup-order test |
| M20 | yes | armed seam, failing-holder seam, unchanged test |
| M21 | yes | armed seam |
| M22 | yes | off seam, flag test |
| M23 | yes | key[one-twice] |
| M24 | yes | key[empty-topic-no-agents] |
| M25 | yes | failing-holder seam, empty-report[none], [a-list], [matches-not-iterable] |
| M26 | yes | restore test |
| M27 | yes | flag test |
| M28 | yes | the same 14 as M9 |

**Rule (l), re-grepped in the oracle with S1 and S2a applied** (`tests/` and `src/`):

| Literal or meaning | Hits | Disposition |
|---|---|---|
| `open_conflicts_enabled`, `divergence_dedup_key`, `set_divergence_conflicts`, `_divergence_conflicts`, `apply_held_conflicts_switch`, `build_divergence_conflicts`, `DivergenceConflicts`, `HeldReport`, `SETTLES_BY`, `MAX_PAIRS`, `notebook entry of` | only this slice's files and the two pinned tests (P-C4, P-C5); `open_conflicts.py`'s hits are S1's own `MAX_SETTLES_BY_CHARS` and `_RENDER_SETTLES_BY` | none to update |
| `show_held_conflicts` (now set by `wire_agent` and after the restore) | S1's test file (7) and the new file | S1's tests build memories directly and call neither site: green in part A |
| `field_definitions` 1917 | `test_ad1270e1_config_facade.py:1601` | P-C4 |
| `canonical_dump_leaves`, the three facade digests | no test pin; the baseline only | the facade regenerator |
| the `belief_revision` dump | `test_ad1152_agentic_correlation.py:380` | P-C5 |
| the divergence key text and `dedup_key ==` | the two BF-1017 files (3 each, green); `test_ad1270_night_orders_delivery.py`, `test_ad695_ship_health_oracle.py` pin other services' keys | unchanged output |
| callers: `finalize_startup(`, `_start_working_memory_cognition(`, `AgentOnboardingService(`, `wire_agent(` | 29 test files | all 29 in part B or part A |
| callers: `check_divergence(`, `_emit_divergence_bridge_alert`, `BeliefRevisionConfig(`, `belief_revision` | 13 test files | all 13 in part A |

**What each artifact test reports, before and after the orchestrator's steps:**
- `test_ad1270e1_config_facade.py::test_committed_baseline_records_the_measured_surface`: red before the facade regenerator (the baseline still says 1917, P-C4 pins 1918); green after it.
- `test_ad1270e1_config_facade.py::test_check_is_green_on_the_committed_baseline`: red before it with exactly the six differences of O2; green after it. Any other difference is a defect.
- `test_config_reference_current.py::test_the_reference_matches_the_models`: STALE before `gen_config_reference.py`; green after it.
- `test_ad1185_config_profiles.py`: green before and after (P-C2 and P-C3 are hand edits; no regenerator touches them).
- `test_ad1184_ad_ledger.py`: green with Section 8 not applied (measured). After Section 8 and before `gen_ad_ledger.py`, `test_check_passes_against_the_committed_report` may be red because the snapshot is stale: that is not a defect. It must be green after `gen_ad_ledger.py`.

### Revision notes (2026-12-18, the oracle)

- **O1 (B1's message).** The drafting call predicted a collection error naming `probos.cognitive.divergence_conflicts`. The executed error names `divergence_dedup_key` in `probos.bridge_alerts`, because the test file imports `bridge_alerts` (line 23) before `divergence_conflicts` (line 24). B1's text in section 7 now states the executed message. No block changed.
- **O2 (the facade's differences).** Section 6 named two baseline changes (`field_definitions`, one field row). The executed check names six: also `canonical_dump_leaves` 1915 -> 1916, the `BeliefRevisionConfig` and `SystemConfig` schema digests, and the canonical-dump digest. The regenerator records all six, and no test pins any of the four added ones. Section 6's sentence now lists the six. No block changed.
- **O3 (the focused command's run).** The tool's 10-minute limit split the run into two processes (parts A and B, 52 files together), then `test_ad1184_ad_ledger.py`: the same file set as the fenced command, so the fence is unchanged. Part B printed its summary at 355 s and the process then did not exit; it was stopped about 20 minutes later. This is not attributed to this slice: none of its lines starts a thread, task or process (the holder and both switch sites are synchronous calls), and the oracle did not run part B on the base tree. **The orchestrator runs the fenced command with a bound (20 minutes) and reads its summary line. If the process stays after the summary, it compares the same files on the tree without S2a before calling it a defect.**
- **O4 (K1's bound).** K1 now carries `--timeout=60`, the 60-second bound the oracle ran every mutant with. No test outcome depends on it.

**S1 amendment: none.** S2a used `HeldConflicts.hold`, `settle` (probe P2 only), `held`, `render` through `_sensorium_working_memory`, `to_dict` and `from_dict`, and `MAX_ENTRIES`, `MAX_TOPIC_CHARS` and `MAX_DIVERGENCE_KEY_CHARS` as S1 gives them; S1's test file is green with S2a applied.

**Oracle tree's final state:** S1 and S2a applied, each S2a file equal to this contract's blocks, trackers not applied. S3 anchors on `bridge_alerts.py` as left there (`divergence_dedup_key` at `:61-71`, the call at `:905-906`).

**The orchestrator runs afterwards** (the bridge denies them to the Architect): the two regenerators (section 4), then the fenced focused command (bound 20 minutes; green expected throughout); `run_test_gate.py --preflight-only`; `gen_ad_ledger.py` and `--check` after Section 8, then `tests/test_ad1184_ad_ledger.py`; `git diff --check`; the broad gate for the batch.

**Batch order with S1.** S2a imports S1's module and attribute, so S1 is built and reviewed first. They share no code file; S2a's SEARCH blocks anchor on files S1 does not change. Both insert under the same two tracker anchors (`# ProbOS Progress` + blank line; the Era V heading + blank line); each REPLACE keeps the anchor, so S2a's entries land above S1's. Regenerate the ledger pair once, after both.

### Revision: review round 1 (2026-12-18, decided by the Architect)

**Finding (P2, `gpt-6.1-sol`, by execution; confirmed by the orchestrator's probe on S1's API).** `hold_from_divergence` passes this scan's key to S1's `hold`, but S1 returns early for an unchanged entry (`open_conflicts.py:325-327`), so the entry keeps the key of the scan that first held it. With real notebook writes: Bones' scan finds Ezri and Reyes (key `divergence:Bones:Ezri:Reyes:warp-core`); Ezri rewrites to agree; the next scan finds only Reyes (key `divergence:Bones:Reyes:warp-core`), the outcomes are `unchanged`, and Reyes' entry still stores the first key. The drafted text said the entry "carries the alert's key", which is false for that entry.

**Decision: B, narrow the text and keep S1.** S3 matches an alert on the report of the scan that raised it (`report.divergence_key` is the alert's `dedup_key` by construction, `report.unchanged` covers that scan's pairs), not on a stored key: one entry belongs to scans with different participant sets, so no stored key can be "the current alert's", and refreshing it (option A) would make it follow the last scan, at the cost of an S1 change and a fourth S1 round. Option C (a pair key) would not equal the alert's key, which names every agent of the detection (BF-1017 D2); the entry's two source ids already name the pair. No code line of S2a changes; the module docstring and the text change, and one test is added.

**Changed lines:**
- Header: `Revised by` line; Status; size (19 functions, 50 cases, about 470 test lines).
- Section 0, S1's decision bullet: the stored key is the key of the scan that added, renewed or changed the entry.
- R1 (S2a bullet): "the per-scan report (with the alert's key) S3's alert hold reads".
- Section 1: the S3 report row names `report.divergence_key` and says S3 matches there; the entries row says what `entry.divergence_key` is and is not; a new paragraph, "What S3 matches on".
- Section 2, last sentence; section 3, the holder bullet; section 3, Rejected: the long-key line ("a provenance field"), and two new lines (options A and C).
- Section 6, Section 1: the module docstring's "Claims" bullet (docstring only; every code line is unchanged).
- Section 6, Section 2, P-B2: the last sentence of `divergence_dedup_key`'s docstring ("passes it to each hold and reports under it"; it said "stores it on each conflict it holds"). Docstring only.
- Section 6, Section 7: constant `_EZRI`; new test `test_a_later_scan_with_fewer_peers_reports_its_own_key_and_an_unchanged_entry_keeps_the_key_that_added_it`.
- Section 8: P-T1 "Change" and test counts; P-T2 "The rule", "Why", "Rejected".
- Section 7 mutation table: M9 and M11 killers add the new test, M11's property is narrowed; new M29; "Not in the table" names S1's unchanged branch.
- Sections 8 (phases, 50), 10 (a new review property), 11 (PR text and counts), 14 (50 cases, a new line, M1 to M29), 15 (the batch tree's S1 lines), 17 (blind spot 5 narrowed, blind spot 8 added).

**Oracle: pending** (a later call, when the host's test lock is free; the oracle tree `G:\tmp\arch-oracle-2075s2` holds S1 as of the S2a oracle, whose `hold`, `settle` and `held` behave as the batch tree's lines above). Options as above: `-o pythonpath=G:/tmp/arch-oracle-2075s2/src -o addopts= -n 0 -p no:cacheprovider --rootdir G:/tmp/arch-oracle-2075s2 -q`.
1. Write Section 1's and Section 7's revised blocks into the oracle tree. Run the forbidden-substring scan of section 4 over both files: no hit expected.
2. `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1427_s2a_divergence_conflicts.py --collect-only -q`: 50.
3. `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1427_s2a_divergence_conflicts.py tests/test_ad1427_s1_held_conflicts.py <options>`: all green (50 new).
4. Mutants, each alone with K1 and restored: M9, M11 and M29 (the new test must be among the killers of each), and M13 (the new test's `third.unchanged is False`). No other row needs a rerun: in source only two docstrings changed (`divergence_conflicts.py`'s module docstring, `divergence_dedup_key`'s in P-B2), so every mutant anchor and the code around it are as in table O-M. Re-apply P-B2 to `bridge_alerts.py` in the oracle tree (or edit the one docstring line) and run `tests/test_bf1017_divergence_standing.py tests/test_bf1017_alert_persistence.py` once: green expected.
5. In the build tree, the same file set at `-n 0` with the batch's S1 (the repaired one): the new file and S1's file green.
6. Write back the counts and each killer; mark this note executed.

### Revision: review round 2 (2026-12-18, text only)

**Findings (`gpt-6.1-sol`, by execution).** (1) P3: the key sentences left out the length condition. A real scan with a 682-character key gave the report and the alert the full key, and all 64 `hold` calls `divergence_key=None` (C5d), so "passes it to each hold" and "an entry stores the key" were wider than the code. (2) P3, a regression of round 1: oracle step 1 above repeated the three substrings the public-text scan rejects; it now names the forbidden-substring scan of section 4.

**Changed lines:** header `Revised by` and Status; section 0, S1's decision bullet; section 3, the holder bullet; P-B2, the last sentence of `divergence_dedup_key`'s docstring (now "reports under it, and passes it to each hold when it has at most S1's `MAX_DIVERGENCE_KEY_CHARS` characters"; docstring only); P-T1 "Change"; P-T2 "The rule"; section 7, M11's property; section 10, the key property; section 11, the PR text; section 14, the round-1 line; section 17, blind spot 8; oracle step 1 above. The module docstring of `divergence_conflicts.py` (Section 1) already stated the condition and is unchanged; so are Section 7's test file and every code line.

**Oracle: pending, additions for this revision.** In the build tree only the one P-B2 docstring sentence of `bridge_alerts.py` differs from the round-1 text, so the oracle repeats only the contract's K1 command and the round-1 mutants M9, M11, M29 and M13 (step 4 above), and runs the two BF-1017 files once with the new P-B2. No new test: no behaviour changes, and the long-key test already pins that a key over the limit reaches the report and not the entry (C5d, M8).
