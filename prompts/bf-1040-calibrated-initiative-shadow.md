# BF-1040 (#2064): AD-675's calibrate_initiative gets its caller on the chain status line, shadow-first, fed by the LLM link state

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-08 -- read-only consult (bf1040), saved by the orchestrator
**Revised by:** the orchestrator, 2026-12-08 -- mechanical re-anchoring of the configuration pins and counts at main `c0c0be83` (the merge of #2105, which added two configuration fields); no design change
**Revised by:** the orchestrator, 2026-12-08, after review round 1, on the Architect's decision (consult bf1040-r1) -- P-CA-5 corrects the `_build_cognitive_baseline` docstring (F2; its wording is the orchestrator's, set after enumerating the 13 CHAIN_BASELINE entries: two read context_parts, AD-1077's cold-start note and `_sensorium_agent_metrics`, so "No entry is built from context_parts" would also be false); T6 pins the cumulative `clamped` count with M18 (gap a); F1 and gaps b-d are recorded, not fixed
**Status:** Ready to build from main `c0c0be83`.
**Number:** BF-1040 (#2064), already allocated. This item allocates none.
**Dependencies:** none (builds on main `c0c0be83`).
**Estimated tests:** 1 new file, `tests/test_bf1040_initiative_calibration.py`: 15 test cases (10 functions; three are parametrized, with 2, 2 and 4 cases). Four existing test files change pins only: `test_ad674_graduated_initiative.py` (one stand-in config gains the field), `test_ad1270e2h_emergence_models.py` (one dump key), `test_ad1270e1_config_facade.py` (field count 1911 -> 1912), `test_ad1152_agentic_correlation.py` (one pop).

---

## 1. Problem

AD-675 shipped `calibrate_initiative(base_level, confidence)` (`src/probos/earned_agency.py:330-363`; one level lower below 0.4 confidence, two below 0.2) and `UncertaintyContext` (`:39-50`; `aggregate_confidence` is the minimum of `oracle_confidence`, `health_confidence`, `data_freshness`). Nothing in `src/` calls either (A1). Only `tests/test_ad675_uncertainty_calibrated_initiative.py` uses them.

- **The one caller of the initiative scale.** `resolve_initiative_level` (`earned_agency.py:270-327`, AD-674) has one production caller, `CognitiveAgent._sensorium_agent_metrics` (`src/probos/cognitive/cognitive_agent.py:9488-9525`). It writes `Your trust: T | Initiative: N | Agency: A | Rank: R` under the key `_agent_metrics` on the chain baseline path (`:1232-1237`).
- **What reads it.** The chain's analyze step (`cognitive/sub_tasks/analyze.py:111-113`, `:323-340`) and compose step (`cognitive/sub_tasks/compose.py:478-480`) put that text into the prompt. No code compares the level: the AD-357 gates take a rank (`earned_agency.py:366`, `:392`, `:401`; A2, A3).
- **So** the initiative an agent is shown never drops when the information behind its cycle is uncertain, which is what AD-675 decided (`DECISIONS.md:7667-7672`).

## 2. Solution

1. **Seam.** `_sensorium_agent_metrics` passes the AD-674 level through `calibrate_initiative` when `earned_agency.initiative_calibration` is `shadow` or `on`. At `off` (the default) it computes nothing more, and the line is byte-identical to the AD-674 line.
2. **Stand-in source.** The proactive loop's AD-576 LLM link state (`ProactiveCognitiveLoop._llm_status`, `proactive.py:797`, `:5218-5244`).
   - `_gather_context` writes it as `infrastructure_status.llm_status` while it is not `operational` (`proactive.py:2694-2706`).
   - The loop sends those context parts with the intent (`:1429-1432`), and `_build_cognitive_state` hands them to the sensorium as `observation["_context_parts"]` (`cognitive_agent.py:6490-6491`, `:10039-10041`).
   - `uncertainty_from_llm_status` maps `degraded` to `health_confidence` 0.3 (one level lower) and `offline` to 0.1 (two lower). Any other state gives 1.0.
   - `oracle_confidence` and `data_freshness` stay at 1.0: no measured source for them reaches the seam, and 1.0 leaves the minimum to the measured factor.
3. **Shadow log.** `calibrated_initiative_level` writes one INFO line (logger `probos.earned_agency`) with the AD-674 level, the calibrated level, the level shown, the confidence, the link state and the agent's running counts.
   - A line is written at the agent's first calibrated build, at every build whose calibrated level is lower, and at every 100th build.
   - The counts live in an `InitiativeCalibrationTally` on the agent.
4. **On.** The line shows the calibrated level and why: `Initiative: 2 (lowered from 3 while the communications array is degraded)`.

Heavier designs rejected:
- **A gate that reads the level:** turns a displayed number into a permission; outside AD-675's scope.
- **Calibration inside `resolve_initiative_level`:** couples the trust mapping to confidence for every future caller.
- **A counter behind an API route or HXI panel:** the log answers the issue's question; deferred.
- **Feeding recalled episodes' AD-871 confidence:** `recent_memories` does not carry it (`proactive.py:2193-2207`).

## 3. Decisions

- **D1. The seam is the status line.** It is the only production caller (A1). Every consumer is prompt text (A2). A clamp changes what the model reads, which is what AD-675's "assertiveness" decision asks for. No permission changes.
- **D2. The source is the AD-576 link state, as a stand-in.**
  - It is measured outside the agent, costs no call and no await, and AD-675's rationale names LLM stress (`DECISIONS.md:7671`).
  - It is ship-wide, not per agent. It reaches proactive chains only: a Ward Room chain carries no context parts and reads `operational`.
  - The values 0.3 and 0.1 are positions in AD-675's bands, not measured probabilities.
  - AD-1409 (#2013) replaces it once it calibrates confidence from outside the agent, as the #2012 design note (item 2) asks.
  - Rejected sources:
    - self-reported confidence: AD-1408 measured 73% predicted against 35% actual;
    - trust: already in the level;
    - `llm_client.get_health_status()`: it logs on each read while degraded (`llm_client.py:2582-2595`);
    - AD-444 `ConfidenceTracker`: it tracks one Records entry at a time, not one build.
- **D3. The setting is one string mode, `off` / `shadow` / `on`, default `off`.**
  - It lives in `EarnedAgencyConfig` (`config_models/emergence.py:184`), re-exported by `probos.config`.
  - The AD-1185 profile census walks bool fields only (`scripts/check_config_profiles.py:166`), so the manifest gets no row and its counts do not move.
  - Two booleans would need two rows, a `requires` link and a rule against "on without shadow".
  - Any value other than `shadow` or `on` computes nothing. That includes a test's `MagicMock` config.
- **D4. The log rule.**
  - First build: proves the path runs.
  - Every lowered build: each would-be or applied clamp is on the record (#2012, Watchman rule 4).
  - Every 100th build: the counts stay current.
  - `builds` and `clamped` are cumulative per agent since boot, so the latest line per agent answers "how often".
- **D5. `on` explains itself.** The model reads the lowered level together with the level it came from and the link state, so it does not have to invent a reason. This follows the Captain's trial-transparency rule: crew are told.
- **D6. A failing calibration shows the AD-674 level.** The calibration runs in its own `try`. On an exception the line keeps the AD-674 level and one WARNING is logged (log-and-degrade). The outer handler's fallback line, which drops trust and initiative, is not reached.
- **D7. Watchman rules (#2012).**
  - No agent can change the setting or the source: the setting is operator config, and the source is the loop's link state (rule 1).
  - Every lowered build is logged (rule 4).
  - Nothing is rewarded (rule 5).

## 4. What reads the change

| Consumer | Where | Effect |
|---|---|---|
| Chain analyze step | `cognitive/sub_tasks/analyze.py:111-113`, `:323-340` | At `on` during a degraded link: the lowered level and its reason. Otherwise byte-identical. Code unchanged. |
| Chain compose step | `cognitive/sub_tasks/compose.py:478-480` | Same. |
| Sensorium budget | `cognitive_agent.py:10063` `_track_sensorium_budget` | At `on` during a clamp the line is about 60 characters longer. |
| AD-357 gates | `earned_agency.py:366`, `:392`, `:401`; `proactive.py:1189`; `ward_room_router.py:949-978`, `:1052` | None: they take a rank. |
| Operator | `<data dir>/logs/probos.log` (`__main__.py:171-183`, INFO and above; `config/system.yaml:5` sets INFO) | New `BF-1040 initiative calibration:` lines at `shadow` and `on`. |

## 5. Builder

None. Section 6 is emit-complete: the oracle applies every block in order, and each SEARCH occurs exactly once at the base. After the blocks, the orchestrator runs the generated steps in section 9 (the facade baseline and the ledger pair).

## 6. Implementation

### Section 1: `src/probos/earned_agency.py`

**P-EA-1** (`src/probos/earned_agency.py`): the module logger.

SEARCH:
```
from __future__ import annotations
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Any
from probos.crew_profile import Rank


class AgencyLevel(str, Enum):
```
REPLACE:
```
from __future__ import annotations
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Any
from probos.crew_profile import Rank

logger = logging.getLogger(__name__)


class AgencyLevel(str, Enum):
```

**P-EA-2** (`src/probos/earned_agency.py`): the stand-in source, the tally and the calibrated level, after `calibrate_initiative`.

SEARCH:
```
    return InitiativeLevel(clamped)


def can_respond_ambient(
```
REPLACE:
```
    return InitiativeLevel(clamped)


#: BF-1040 (#2064): the stand-in confidence source until AD-1409 (#2013) yields a calibrated one. It is the
#: proactive loop's AD-576 LLM link state (``ProactiveCognitiveLoop._llm_status``) placed in AD-675's bands:
#: ``degraded`` lowers initiative one level and ``offline`` two. These are band positions, not measured probabilities.
LLM_LINK_CONFIDENCE: dict[str, float] = {"degraded": 0.3, "offline": 0.1}

#: BF-1040: one agent's calibrated builds write a shadow log line at every this-many builds, lowered or not.
INITIATIVE_CALIBRATION_HEARTBEAT_BUILDS = 100


def uncertainty_from_llm_status(llm_status: str) -> UncertaintyContext:
    """BF-1040 (#2064): AD-675's uncertainty for one chain build, from the proactive loop's LLM link state.

    ``health_confidence`` is ``LLM_LINK_CONFIDENCE[llm_status]``, or 1.0 for a state the map does not name
    (``operational`` among them). ``oracle_confidence`` and ``data_freshness`` stay at 1.0: no measured source
    for them reaches the sensorium, and at 1.0 they leave the aggregate (the minimum) to the measured factor.
    """
    return UncertaintyContext(health_confidence=LLM_LINK_CONFIDENCE.get(llm_status, 1.0))


@dataclass
class InitiativeCalibrationTally:
    """BF-1040 (#2064): one agent's counts of calibrated chain builds, read from the shadow log.

    ``builds`` counts every calibrated build and ``clamped`` the builds whose calibrated level is below the
    AD-674 level. It is held in memory on the agent; a restart starts both at zero.
    """

    builds: int = 0
    clamped: int = 0

    def record(self, base_level: InitiativeLevel, calibrated_level: InitiativeLevel) -> bool:
        """Count one build and return whether it writes a log line.

        It does at the agent's first build, at a build whose calibrated level differs from ``base_level``,
        and at every ``INITIATIVE_CALIBRATION_HEARTBEAT_BUILDS``-th build.
        """
        self.builds += 1
        if calibrated_level != base_level:
            self.clamped += 1
            return True
        return self.builds == 1 or self.builds % INITIATIVE_CALIBRATION_HEARTBEAT_BUILDS == 0


def calibrated_initiative_level(
    base_level: InitiativeLevel,
    *,
    mode: str,
    llm_status: str,
    tally: InitiativeCalibrationTally,
    agent_id: str,
) -> InitiativeLevel:
    """BF-1040 (#2064): the initiative level one chain build shows, and its shadow log line.

    ``calibrate_initiative`` (AD-675) runs on the aggregate confidence of ``uncertainty_from_llm_status``.
    With ``mode == "on"`` the calibrated level is returned; with any other mode ``base_level`` is.
    ``tally.record`` decides whether this build writes the INFO line that carries both levels.
    """
    uncertainty = uncertainty_from_llm_status(llm_status)
    confidence = uncertainty.aggregate_confidence
    calibrated = calibrate_initiative(base_level, confidence)
    shown = calibrated if mode == "on" else base_level
    if tally.record(base_level, calibrated):
        logger.info(
            "BF-1040 initiative calibration: agent=%s mode=%s base=%d calibrated=%d shown=%d "
            "confidence=%.2f llm_status=%s builds=%d clamped=%d",
            agent_id,
            mode,
            base_level.value,
            calibrated.value,
            shown.value,
            confidence,
            llm_status,
            tally.builds,
            tally.clamped,
        )
    return shown


def can_respond_ambient(
```

### Section 2: `src/probos/config_models/emergence.py`

**P-CFG-1** (`src/probos/config_models/emergence.py`): the setting, between `enabled` and the AD-674 thresholds.

SEARCH:
```
    enabled: bool = False
    # AD-674: Graduated initiative thresholds
```
REPLACE:
```
    enabled: bool = False
    # BF-1040 (#2064): AD-675 confidence-calibrated initiative on the chain sensorium's status line.
    initiative_calibration: Literal["off", "shadow", "on"] = Field(
        default="off",
        description="BF-1040: off computes nothing. shadow logs the AD-675 calibrated initiative level beside the "
        "AD-674 level and shows the AD-674 level; on shows the calibrated level. The confidence is the proactive "
        "loop's LLM link state: degraded lowers initiative one level, offline two",
    )
    # AD-674: Graduated initiative thresholds
```

### Section 3: `src/probos/cognitive/cognitive_agent.py`

**P-CA-1** (`src/probos/cognitive/cognitive_agent.py`): the tally's type for the class annotation.

SEARCH:
```
    from probos.cognitive.turn_promotion import PromotedTurnContinuations
    from probos.config import MemoryBudgetConfig
```
REPLACE:
```
    from probos.cognitive.turn_promotion import PromotedTurnContinuations
    from probos.config import MemoryBudgetConfig
    from probos.earned_agency import InitiativeCalibrationTally
```

**P-CA-2** (`src/probos/cognitive/cognitive_agent.py`): the observation reader, a module function before the class.

SEARCH:
```
class CognitiveAgent(BaseAgent):
    # AD-647b v1: agents that own a registered ProcessChainDefinition set
```
REPLACE:
```
def _proactive_llm_status(observation: Mapping[str, Any] | None) -> str:
    """BF-1040 (#2064): the proactive loop's AD-576 LLM link state carried by a chain observation.

    ``ProactiveCognitiveLoop._gather_context`` puts ``infrastructure_status`` (with ``llm_status``) in its context
    parts only while its link state is not ``"operational"``, and ``_build_cognitive_state`` passes those parts in
    as ``observation["_context_parts"]``. An observation without them (a Ward Room chain, or a proactive cycle on a
    healthy link) reads ``"operational"``, as does a part that is not a dict or a state that is not a str.
    """
    context_parts = observation.get("_context_parts") if observation else None
    if not isinstance(context_parts, dict):
        return "operational"
    infrastructure = context_parts.get("infrastructure_status")
    if not isinstance(infrastructure, dict):
        return "operational"
    status = infrastructure.get("llm_status")
    return status if isinstance(status, str) else "operational"


class CognitiveAgent(BaseAgent):
    # AD-647b v1: agents that own a registered ProcessChainDefinition set
```

**P-CA-3** (`src/probos/cognitive/cognitive_agent.py`): the per-agent tally, made at the agent's first calibrated build.

SEARCH:
```
    _task_context: Any = None
    _question_classifier: QuestionClassifier | None = None
    _retrieval_strategy_selector: RetrievalStrategySelector | None = None
```
REPLACE:
```
    _task_context: Any = None
    _question_classifier: QuestionClassifier | None = None
    _retrieval_strategy_selector: RetrievalStrategySelector | None = None
    # BF-1040 (#2064): this agent's shadow-log counts, made at its first calibrated build (earned_agency).
    _initiative_tally: InitiativeCalibrationTally | None = None
```

**P-CA-4** (`src/probos/cognitive/cognitive_agent.py`): the status line calibrates its initiative level.

SEARCH:
```
    def _sensorium_agent_metrics(self, observation: dict) -> str:
        """AD-723 extraction of baseline step 3: trust / initiative / agency / rank."""
        del observation
        try:
            rt = getattr(self, "_runtime", None)
            trust_val: float | str = 0.5
            rank_val = "ensign"
            agency_val = "ensign"
            initiative_val = 0
            if rt and hasattr(rt, "trust_network"):
                from probos.crew_profile import Rank
                from probos.earned_agency import agency_from_rank, resolve_initiative_level
                from probos.config import format_trust
                trust_val = rt.trust_network.get_score(self.id)
                rank_val = Rank.from_trust(trust_val).value
                agency_val = agency_from_rank(Rank.from_trust(trust_val)).value
                thresholds = (
                    rt.config.earned_agency.initiative_trust_thresholds
                    if rt is not None and getattr(rt, "config", None) is not None
                    else None
                )
                initiative_val = resolve_initiative_level(
                    Rank.from_trust(trust_val),
                    trust_val,
                    thresholds=thresholds,
                ).value
                trust_val = format_trust(trust_val)
            return (
                f"Your trust: {trust_val} | Initiative: {initiative_val} | "
```
REPLACE:
```
    def _sensorium_agent_metrics(self, observation: dict) -> str:
        """AD-723 extraction of baseline step 3: trust / initiative / agency / rank.

        BF-1040 (#2064): with ``earned_agency.initiative_calibration`` at ``shadow`` or ``on``, the AD-674 level
        also passes through AD-675's ``calibrate_initiative``, with the proactive loop's LLM link state
        (``_proactive_llm_status``) as its confidence source. ``shadow`` shows the AD-674 level and logs both;
        ``on`` shows the calibrated level and the level it was lowered from. At ``off`` (the default) neither
        is computed and the line is the AD-674 line.
        """
        try:
            rt = getattr(self, "_runtime", None)
            trust_val: float | str = 0.5
            rank_val = "ensign"
            agency_val = "ensign"
            initiative_text = "0"
            if rt and hasattr(rt, "trust_network"):
                from probos.crew_profile import Rank
                from probos.earned_agency import (
                    InitiativeCalibrationTally,
                    agency_from_rank,
                    calibrated_initiative_level,
                    resolve_initiative_level,
                )
                from probos.config import format_trust
                trust_val = rt.trust_network.get_score(self.id)
                rank_val = Rank.from_trust(trust_val).value
                agency_val = agency_from_rank(Rank.from_trust(trust_val)).value
                earned_agency = (
                    rt.config.earned_agency
                    if rt is not None and getattr(rt, "config", None) is not None
                    else None
                )
                base_level = resolve_initiative_level(
                    Rank.from_trust(trust_val),
                    trust_val,
                    thresholds=earned_agency.initiative_trust_thresholds if earned_agency is not None else None,
                )
                shown_level = base_level
                llm_status = "operational"
                mode = earned_agency.initiative_calibration if earned_agency is not None else "off"
                # BF-1040: only "shadow" and "on" calibrate; any other value (the default "off") computes nothing.
                if mode == "shadow" or mode == "on":
                    try:
                        llm_status = _proactive_llm_status(observation)
                        if self._initiative_tally is None:
                            self._initiative_tally = InitiativeCalibrationTally()
                        shown_level = calibrated_initiative_level(
                            base_level,
                            mode=mode,
                            llm_status=llm_status,
                            tally=self._initiative_tally,
                            agent_id=self.id,
                        )
                    except Exception:
                        shown_level = base_level
                        logger.warning(
                            "BF-1040: initiative calibration failed for %s; showing the AD-674 level",
                            self.id,
                            exc_info=True,
                        )
                initiative_text = str(shown_level.value)
                if shown_level != base_level:
                    initiative_text += (
                        f" (lowered from {base_level.value} while the communications array is {llm_status})"
                    )
                trust_val = format_trust(trust_val)
            return (
                f"Your trust: {trust_val} | Initiative: {initiative_text} | "
```

**P-CA-5** (`src/probos/cognitive/cognitive_agent.py`): the baseline docstring no longer claims it never reads the context parts (review round 1, F2).

SEARCH:
```
        Produces baseline self-knowledge from agent attributes and runtime
        services. Zero dependency on context_parts (which only proactive.py
        populates). Ward Room chains get temporal awareness, working memory,
        trust metrics, ontology, and confabulation guards.
```
REPLACE:
```
        Produces baseline self-knowledge from agent attributes and runtime
        services. Every entry builds without context_parts (which only
        proactive.py populates). Ward Room chains get temporal awareness,
        working memory, trust metrics, ontology, and confabulation guards.

        Two entries read context_parts when they are present: the cold-start
        note (AD-1077, ``system_note``) and ``_sensorium_agent_metrics``
        (BF-1040 (#2064), with ``earned_agency.initiative_calibration`` at
        ``shadow`` or ``on``: the proactive LLM link state, through
        ``_proactive_llm_status``, which reads ``operational`` without them).
```

### Section 4: tests

CREATE: `tests/test_bf1040_initiative_calibration.py`

```python
"""BF-1040 (#2064): AD-675's calibrate_initiative reaches the initiative level on the chain sensorium's status line.

Each agent is a real ``CognitiveAgent`` over a real ``TrustNetwork`` (Beta(8, 2): trust 0.8, rank commander, agency
autonomous, AD-674 initiative 3) and a real ``SystemConfig``. A low-confidence proactive cycle carries the context part
``ProactiveCognitiveLoop._gather_context`` writes while its AD-576 link state is not operational (``proactive.py``).
No model is called and no clock is read.
"""

from __future__ import annotations

import logging
from types import SimpleNamespace
from typing import NoReturn

import pytest
from pydantic import ValidationError

import probos.earned_agency as earned_agency
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.config import EarnedAgencyConfig, SystemConfig
from probos.consensus.trust import TrustNetwork
from probos.earned_agency import (
    INITIATIVE_CALIBRATION_HEARTBEAT_BUILDS,
    InitiativeCalibrationTally,
    InitiativeLevel,
    calibrate_initiative,
    uncertainty_from_llm_status,
)

_AGENT_ID = "bf1040-agent"
_LOG_NAME = "probos.earned_agency"
_AGENT_LOG_NAME = "probos.cognitive.cognitive_agent"
_MARK = "BF-1040 initiative calibration:"
_BASE_LINE = "Your trust: 0.8 | Initiative: 3 | Agency: autonomous | Rank: commander"


def _agent(mode: str | None = None) -> CognitiveAgent:
    """A crew agent at trust 0.8. ``mode`` sets ``earned_agency.initiative_calibration``; None keeps the default."""
    network = TrustNetwork()
    network.create_with_prior(_AGENT_ID, 8.0, 2.0)
    overrides: dict[str, object] = {} if mode is None else {"earned_agency": {"initiative_calibration": mode}}
    agent = CognitiveAgent(agent_id=_AGENT_ID, instructions="BF-1040 test agent.")
    agent._runtime = SimpleNamespace(trust_network=network, config=SystemConfig.model_validate(overrides))
    return agent


def _cycle_parts(llm_status: str) -> dict[str, object]:
    """The context parts of a proactive cycle whose LLM link state is ``llm_status`` (proactive.py, AD-576)."""
    return {
        "infrastructure_status": {
            "llm_status": llm_status,
            "consecutive_failures": 6,
            "message": "The ship's communications array (LLM backend) is currently " + llm_status + ".",
        },
    }


def _cycle(llm_status: str) -> dict[str, object]:
    """A chain observation as ``_build_cognitive_state`` hands it to the sensorium on that cycle."""
    return {"_context_parts": _cycle_parts(llm_status)}


def _lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        record.getMessage()
        for record in caplog.records
        if record.name == _LOG_NAME and record.getMessage().startswith(_MARK)
    ]


def _lowered_line(level: int, llm_status: str) -> str:
    return (
        f"Your trust: 0.8 | Initiative: {level} (lowered from 3 while the communications array is {llm_status}) | "
        "Agency: autonomous | Rank: commander"
    )


def test_default_off_shows_the_ad674_line_and_logs_nothing(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger=_LOG_NAME)
    agent = _agent()

    line = agent._sensorium_agent_metrics(_cycle("offline"))

    assert line == _BASE_LINE
    assert _lines(caplog) == []
    assert agent._initiative_tally is None


@pytest.mark.parametrize(
    ("llm_status", "calibrated", "confidence"),
    [("degraded", 2, "0.30"), ("offline", 1, "0.10")],
)
def test_shadow_shows_the_ad674_line_and_logs_the_level_it_would_show(
    caplog: pytest.LogCaptureFixture, llm_status: str, calibrated: int, confidence: str,
) -> None:
    caplog.set_level(logging.INFO, logger=_LOG_NAME)
    agent = _agent("shadow")

    line = agent._sensorium_agent_metrics(_cycle(llm_status))

    assert line == _BASE_LINE
    assert _lines(caplog) == [
        f"{_MARK} agent={_AGENT_ID} mode=shadow base=3 calibrated={calibrated} shown=3 "
        f"confidence={confidence} llm_status={llm_status} builds=1 clamped=1"
    ]


@pytest.mark.parametrize(
    ("llm_status", "calibrated", "confidence"),
    [("degraded", 2, "0.30"), ("offline", 1, "0.10")],
)
def test_on_shows_the_lowered_level_and_the_level_it_was_lowered_from(
    caplog: pytest.LogCaptureFixture, llm_status: str, calibrated: int, confidence: str,
) -> None:
    caplog.set_level(logging.INFO, logger=_LOG_NAME)
    agent = _agent("on")

    line = agent._sensorium_agent_metrics(_cycle(llm_status))

    assert line == _lowered_line(calibrated, llm_status)
    assert _lines(caplog) == [
        f"{_MARK} agent={_AGENT_ID} mode=on base=3 calibrated={calibrated} shown={calibrated} "
        f"confidence={confidence} llm_status={llm_status} builds=1 clamped=1"
    ]


def test_on_with_no_link_state_in_the_observation_shows_the_ad674_line(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger=_LOG_NAME)
    agent = _agent("on")

    line = agent._sensorium_agent_metrics({})

    assert line == _BASE_LINE
    assert _lines(caplog) == [
        f"{_MARK} agent={_AGENT_ID} mode=on base=3 calibrated=3 shown=3 "
        "confidence=1.00 llm_status=operational builds=1 clamped=0"
    ]


def test_a_degraded_proactive_cycle_lowers_the_status_the_chain_reads_and_a_healthy_cycle_restores_it(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch,
) -> None:
    caplog.set_level(logging.INFO, logger=_LOG_NAME)
    agent = _agent("on")
    monkeypatch.setattr(agent, "_build_temporal_context", lambda: "")

    degraded = agent._build_cognitive_state(_cycle_parts("degraded"), observation={})
    healthy = agent._build_cognitive_state({}, observation={})

    assert degraded["_agent_metrics"] == _lowered_line(2, "degraded")
    assert healthy["_agent_metrics"] == _BASE_LINE
    assert _lines(caplog) == [
        f"{_MARK} agent={_AGENT_ID} mode=on base=3 calibrated=2 shown=2 "
        "confidence=0.30 llm_status=degraded builds=1 clamped=1"
    ]


def test_the_tally_writes_a_line_at_the_first_build_every_lowered_build_and_every_hundredth_build() -> None:
    tally = InitiativeCalibrationTally()
    level = InitiativeLevel.PROACTIVE

    written = [tally.record(level, level) for _ in range(INITIATIVE_CALIBRATION_HEARTBEAT_BUILDS)]
    lowered = [tally.record(level, InitiativeLevel.CONTRIBUTORY) for _ in range(2)]

    assert INITIATIVE_CALIBRATION_HEARTBEAT_BUILDS == 100
    assert [index + 1 for index, wrote in enumerate(written) if wrote] == [1, 100]
    assert lowered == [True, True]
    assert (tally.builds, tally.clamped) == (102, 2)


@pytest.mark.parametrize("llm_status", ["operational", "recovering", "", "unknown"])
def test_a_link_state_other_than_degraded_or_offline_leaves_every_confidence_at_one(llm_status: str) -> None:
    uncertainty = uncertainty_from_llm_status(llm_status)

    assert (uncertainty.oracle_confidence, uncertainty.health_confidence, uncertainty.data_freshness) == (
        1.0, 1.0, 1.0,
    )
    assert calibrate_initiative(InitiativeLevel.PROACTIVE, uncertainty.aggregate_confidence) is InitiativeLevel.PROACTIVE


def test_degraded_lowers_one_level_and_offline_two_through_ad675() -> None:
    degraded = uncertainty_from_llm_status("degraded")
    offline = uncertainty_from_llm_status("offline")

    assert (degraded.oracle_confidence, degraded.health_confidence, degraded.data_freshness) == (1.0, 0.3, 1.0)
    assert (offline.oracle_confidence, offline.health_confidence, offline.data_freshness) == (1.0, 0.1, 1.0)
    assert calibrate_initiative(InitiativeLevel.PROACTIVE, degraded.aggregate_confidence) is (
        InitiativeLevel.CONTRIBUTORY
    )
    assert calibrate_initiative(InitiativeLevel.PROACTIVE, offline.aggregate_confidence) is InitiativeLevel.RESPONSIVE


def test_the_setting_defaults_off_and_refuses_a_value_it_does_not_name() -> None:
    assert EarnedAgencyConfig().initiative_calibration == "off"
    assert SystemConfig().earned_agency.initiative_calibration == "off"
    with pytest.raises(ValidationError):
        EarnedAgencyConfig(initiative_calibration="enabled")


def test_a_calibration_that_raises_shows_the_ad674_line(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _raise(llm_status: str) -> NoReturn:
        raise RuntimeError(f"BF-1040 stand-in failure for {llm_status}")

    monkeypatch.setattr(earned_agency, "uncertainty_from_llm_status", _raise)
    caplog.set_level(logging.WARNING, logger=_AGENT_LOG_NAME)
    agent = _agent("on")

    line = agent._sensorium_agent_metrics(_cycle("degraded"))

    assert line == _BASE_LINE
    assert f"BF-1040: initiative calibration failed for {_AGENT_ID}; showing the AD-674 level" in [
        record.getMessage() for record in caplog.records if record.name == _AGENT_LOG_NAME
    ]
```

**P-T674-1** (`tests/test_ad674_graduated_initiative.py`): the stand-in config carries every field the status line reads.

SEARCH:
```
    runtime.config = SimpleNamespace(
        earned_agency=SimpleNamespace(
            initiative_trust_thresholds={
```
REPLACE:
```
    runtime.config = SimpleNamespace(
        earned_agency=SimpleNamespace(
            initiative_calibration="off",  # BF-1040: the stand-in carries every field the status line reads
            initiative_trust_thresholds={
```

**P-T1152-1** (`tests/test_ad1152_agentic_correlation.py`): the new default is named; the golden digest stays.

SEARCH:
```
    assert config["bridge_alerts"].pop("divergence_standing_period") == 86400.0
```
REPLACE:
```
    assert config["bridge_alerts"].pop("divergence_standing_period") == 86400.0
    # BF-1040 (#2064) adds the initiative calibration mode after this capture. It is "off" by default, and while off the
    # chain sensorium computes and logs nothing new; this agentic-loop observation builds no chain sensorium.
    assert config["earned_agency"].pop("initiative_calibration") == "off"
```

**P-TE1-1** (`tests/test_ad1270e1_config_facade.py`): the field count.

SEARCH:
```
    assert counts["field_definitions"] == 1911  # BF-1019 (#1930): 1909 -> 1911; AD-1206 intentionally adds github_repository.
```
REPLACE:
```
    # BF-1040 (#2064) adds EarnedAgencyConfig.initiative_calibration (1911 -> 1912).
    assert counts["field_definitions"] == 1912  # BF-1040 (#2064): 1911 -> 1912; AD-1206 intentionally adds github_repository.
```

**P-TE2H-1** (`tests/test_ad1270e2h_emergence_models.py`): the EarnedAgencyConfig dump.

SEARCH:
```
    'EarnedAgencyConfig': {   'enabled': False,
                              'initiative_trust_thresholds': {   'responsive': 0.3,
```
REPLACE:
```
    'EarnedAgencyConfig': {   'enabled': False,
                              # BF-1040 (#2064): added after the move.
                              'initiative_calibration': 'off',
                              'initiative_trust_thresholds': {   'responsive': 0.3,
```

### Section 5: configuration document

**P-DOC-1** (`docs/development/config-reference.md`): the generated row, in field order before the thresholds row. The SEARCH is ASCII; the REPLACE carries the generator's U+2014 in the Bounds column (`scripts/gen_config_reference.py:173`).

SEARCH:
```
| `initiative_trust_thresholds` | `dict[str, float]` |
```
REPLACE:
```
| `initiative_calibration` | `Literal['off', 'shadow', 'on']` | `'off'` | — | BF-1040: off computes nothing. shadow logs the AD-675 calibrated initiative level beside the AD-674 level and shows the AD-674 level; on shows the calibrated level. The confidence is the proactive loop's LLM link state: degraded lowers initiative one level, offline two |
| `initiative_trust_thresholds` | `dict[str, float]` |
```

### Section 6: trackers

**P-TR-1** (`PROGRESS.md`): directly under the title line (`PROGRESS.md:1`, once).

SEARCH:
```
# ProbOS Progress
```
REPLACE:
```
# ProbOS Progress

**BF-1040 (2026-12-08), #2064 -- AD-675's `calibrate_initiative` gets its caller: the initiative level on the chain status line, behind `earned_agency.initiative_calibration` (default `off`), shadow-first.**
- **Seam.** `CognitiveAgent._sensorium_agent_metrics`, the one production caller of `resolve_initiative_level`, writes the `Initiative: N` that the chain's analyze and compose steps show the model. No gate reads the level (the AD-357 gates take a rank), so the calibration changes what the model reads, not what code permits.
- **Source (stand-in).** The proactive loop's AD-576 LLM link state, which `_gather_context` already passes to the chain: `degraded` gives `health_confidence` 0.3 (one level lower), `offline` 0.1 (two lower); any other state, and any chain without it (a Ward Room chain), 1.0. `oracle_confidence` and `data_freshness` stay 1.0: no measured source reaches the seam. AD-1409 (#2013) replaces the source once it calibrates confidence outside the agent.
- **Setting.** `off` computes nothing and the line is the AD-674 line. `shadow` shows the AD-674 level and logs `BF-1040 initiative calibration: agent=... mode=... base=... calibrated=... shown=... confidence=... llm_status=... builds=... clamped=...` (logger `probos.earned_agency`, INFO) at an agent's first calibrated build, at each build whose calibrated level is lower, and at every 100th build. `on` shows `Initiative: 2 (lowered from 3 while the communications array is degraded)` and logs the same way. A calibration that raises shows the AD-674 level and logs one warning.
- **Not in this change.** No config file arms it: the Captain sets `shadow` for the live check and decides on `on` after reading the log. The AD-1185 profile manifest is unchanged (the mode is a string; the census walks booleans). Guard: `tests/test_bf1040_initiative_calibration.py`. Contract `prompts/bf-1040-calibrated-initiative-shadow.md`.
```

**P-TR-2** (`DECISIONS.md`): directly under the Era V heading. The SEARCH is the ASCII part of the heading (`DECISIONS.md:11`, once).

SEARCH:
```
Civilization (Phases 31-36)
```
REPLACE:
```
Civilization (Phases 31-36)

### BF-1040 -- AD-675's calibrate_initiative runs on the chain status line, shadow-first, fed by the LLM link state (2026-12-08, #2064)

- **Seam.** The status line `Your trust | Initiative | Agency | Rank` is the only production caller of `resolve_initiative_level`, and its readers are prompt text. Calibration therefore changes what the model reads, as AD-675's decision on assertiveness asks. Rejected: a gate that reads the level (a permission change outside AD-675); calibration inside `resolve_initiative_level` (it couples the trust mapping to confidence for every future caller).
- **Source.** A stand-in: the proactive loop's AD-576 LLM link state, measured outside the agent and already in the chain observation; AD-675's rationale names LLM stress. `degraded` 0.3 and `offline` 0.1 are positions in AD-675's bands, not probabilities. It is ship-wide and reaches proactive chains only. Rejected: self-reported confidence (AD-1408: 73% predicted against 35% actual); trust (already in the level); `get_health_status()` (it logs on each read while degraded); AD-444's tracker (per Records entry). Deferred: recalled episodes' AD-871 confidence. AD-1409 (#2013) replaces the source.
- **Setting.** `earned_agency.initiative_calibration`: `off` (default), `shadow`, `on`; one string, not two booleans, so no "on without a log" state exists. Any other value computes nothing.
- **Record.** One INFO line at an agent's first calibrated build, at each lowered build and at every 100th, with cumulative `builds` and `clamped`; every lowered build is on the record (#2012, Watchman rule 4). `on` tells the model the level it was lowered from and why.
- **Reversal.** Set `off`, or revert the commit.
```

## 7. Tests

The new file fails to import on the base source (`calibrated_initiative_level`, `InitiativeCalibrationTally`, `uncertainty_from_llm_status`, `INITIATIVE_CALIBRATION_HEARTBEAT_BUILDS` and the setting do not exist), so every case fails there.

| # | Test | Runs | Pins |
|---|---|---|---|
| T1 | `test_default_off_shows_the_ad674_line_and_logs_nothing` | real `_sensorium_agent_metrics`, default config, offline cycle | the line is byte-identical to the AD-674 line; no log line; no tally |
| T2 | `test_shadow_shows_the_ad674_line_and_logs_the_level_it_would_show[degraded, offline]` | shadow | line unchanged; one line with base 3 and calibrated 2 or 1 |
| T3 | `test_on_shows_the_lowered_level_and_the_level_it_was_lowered_from[degraded, offline]` | on | the lowered line with its reason; the log line shows the lowered level |
| T4 | `test_on_with_no_link_state_in_the_observation_shows_the_ad674_line` | on, empty observation (a Ward Room chain) | no clamp; the first-build line with `confidence=1.00` |
| T5 | `test_a_degraded_proactive_cycle_lowers_the_status_the_chain_reads_and_a_healthy_cycle_restores_it` | real `_build_cognitive_state` with the proactive loop's context parts | the issue's acceptance: low confidence through the real path; the tally persists across builds; a healthy cycle writes no line |
| T6 | `test_the_tally_writes_a_line_at_the_first_build_every_lowered_build_and_every_hundredth_build` | `InitiativeCalibrationTally` | lines at builds 1 and 100 and at each of two lowered builds; cumulative counts `(102, 2)` (the Captain's decision reads `clamped=`) |
| T7 | `test_a_link_state_other_than_degraded_or_offline_leaves_every_confidence_at_one[operational, recovering, "", unknown]` | `uncertainty_from_llm_status` | all three factors 1.0; no clamp |
| T8 | `test_degraded_lowers_one_level_and_offline_two_through_ad675` | the mapping through `calibrate_initiative` | 0.3 and 0.1 in `health_confidence`; the other two factors 1.0 |
| T9 | `test_the_setting_defaults_off_and_refuses_a_value_it_does_not_name` | `EarnedAgencyConfig`, `SystemConfig` | default `off`; `enabled` is refused |
| T10 | `test_a_calibration_that_raises_shows_the_ad674_line` | the source raises | the AD-674 line, not the outer fallback; one warning |

Total: 10 functions, 15 cases.

Existing files that must pass:
- E1: `tests/test_ad674_graduated_initiative.py` (stand-in edited);
- E2: `tests/test_ad675_uncertainty_calibrated_initiative.py`;
- E3: `tests/test_ad723_sensorium_dispatch.py` and `tests/fixtures/sensorium_snapshots/chain_baseline.txt`: the snapshot's `Initiative: 3` line is unchanged, because a `MagicMock` config computes nothing;
- E4: `tests/test_bf907_trust_identity.py`;
- E5: `tests/test_ad1270e2h_emergence_models.py`, `tests/test_ad1270e1_config_facade.py`, `tests/test_ad1152_agentic_correlation.py`, `tests/test_config_reference_current.py`, `tests/test_ad1185_config_profiles.py`.

## 8. Mutation table

Each mutant is applied alone to the post-build source, and the focused check is run.

| # | Mutant | Killed by |
|---|---|---|
| M1 | agent: `if mode == "shadow" or mode == "on":` -> `if True:` | T1 |
| M2 | agent: delete `mode == "shadow" or` | T2 |
| M3 | `shown = calibrated if mode == "on" else base_level` -> `shown = calibrated` | T2 |
| M4 | the same line -> `shown = base_level` | T3, T5 |
| M5 | `LLM_LINK_CONFIDENCE` `"degraded": 0.3` -> `0.4` | T2[degraded], T3[degraded], T5, T8 |
| M6 | `"offline": 0.1` -> `0.2` | T2[offline], T3[offline], T8 |
| M7 | `.get(llm_status, 1.0)` -> `.get(llm_status, 0.3)` | T4, T7 |
| M8 | `record`: delete `self.builds == 1 or` | T4, T6 |
| M9 | `record`: delete `or self.builds % INITIATIVE_CALIBRATION_HEARTBEAT_BUILDS == 0` | T6 |
| M10 | `record`: `if calibrated_level != base_level:` -> `if False:` | T2, T6 |
| M11 | `_proactive_llm_status` returns `"operational"` at its first line | T2, T3, T5 |
| M12 | `_proactive_llm_status` reads `observation.get("infrastructure_status")` in place of the context parts | T2, T3, T5 |
| M13 | delete the first `isinstance(context_parts, dict)` guard (an empty observation raises inside the calibration) | T4 |
| M14 | agent: remove the inner `try`/`except` (the exception reaches the outer fallback line) | T10 |
| M15 | agent: delete the `if shown_level != base_level:` block (no reason text) | T3, T5 |
| M16 | `logger.info` -> `logger.debug` in `calibrated_initiative_level` | T2, T3, T4 |
| M17 | field default `"off"` -> `"shadow"` | T1, T9 |
| M18 | `record`: `self.clamped += 1` -> `self.clamped = 1` (the count stops being cumulative) | T6 |

## 9. Focused check and process facts

**Focused check:**
`d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1040_initiative_calibration.py tests/test_ad674_graduated_initiative.py tests/test_ad675_uncertainty_calibrated_initiative.py tests/test_earned_agency.py tests/test_ad723_sensorium_dispatch.py tests/test_ad666_sensorium.py tests/test_ad646_cognitive_baseline.py tests/test_ad646b_chain_parity.py tests/test_ad644_phase1_duty_context.py tests/test_ad644_phase2_innate_faculties.py tests/test_ad648_post_capability_profiles.py tests/test_bf213_proactive_action_vocabulary.py tests/test_bf1002_full_dream_complete_event.py tests/test_bf907_trust_identity.py tests/test_ad1270e2h_emergence_models.py tests/test_ad1270e1_config_facade.py tests/test_ad1185_config_profiles.py tests/test_config_reference_current.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1152_agentic_correlation.py -q -n 0`

**How the set was built:**
- A Grep over `tests/` for `_build_cognitive_baseline|_build_cognitive_state|_sensorium_agent_metrics|calibrate_initiative|UncertaintyContext|resolve_initiative_level|EarnedAgencyConfig|_agent_metrics"` gives 13 test files and one capture script.
- `tests/test_earned_agency.py` (imports the module) is added.
- The checkers' own tests are added: a Grep for `gen_config_reference|check_config_facade|check_architecture_principles` gives `test_config_reference_current.py`, `test_ad1270e1_config_facade.py` and `test_ad1270b_architecture_fitness.py`, plus `test_ad1185_config_profiles.py` and `test_ad1152_agentic_correlation.py`.
- **Limit:** other modules that import `probos.earned_agency` only for `RecallTier`, `AgencyLevel` or the gates are not in the set. The broad gate covers them.

**What else pins the default configuration:**
- A Grep over `tests/` for `SystemConfig\(\)\.model_dump|default_config_sha256|field_definitions` gives 14 files.
- A Grep for `EarnedAgencyConfig|earned_agency` over `tests/` shows that only `test_ad1270e2h_emergence_models.py` (dump, bound count 0, mutable-field list), `test_ad1270e1_config_facade.py` (count) and `test_ad1152_agentic_correlation.py` (digest) pin this section.
- The bound count stays 0: a Literal has no Ge/Gt/Le/Lt.
- The mutable-field list is unchanged: a str default.
- The round-trip test skips Literal fields (`test_ad1270e2h_emergence_models.py:370-371`) and perturbs `enabled`.

**Generated after the blocks (not blocks):**
- **G-1:** `d:/ProbOS/.venv/Scripts/python.exe scripts/check_config_facade.py --update-baseline`. The diff of `docs/development/config-facade-baseline.yaml` must hold exactly:
  - `canonical_dump_leaves` 1910 -> 1911;
  - `field_definitions` 1911 -> 1912;
  - `canonical_dump_sha256` changes;
  - `EarnedAgencyConfig.schema_sha256` changes, and its `fields` gain `- {default: '''off''', name: initiative_calibration}` between `enabled` and `initiative_trust_thresholds`;
  - `SystemConfig.schema_sha256` changes.
  - Nothing else moves (`own_models` 232, `owned` 301, `public_names` 314).
- **G-2:** `scripts/gen_ad_ledger.py` regenerates the AD/BF ledger pair after P-TR-1 and P-TR-2.
- **Check:** `scripts/gen_config_reference.py --check` reports the reference current after P-DOC-1. If the generator's row differs, the generator wins and P-DOC-1 is amended to its bytes.

**Expected counts after the change:**
- **Registry:** unchanged at `declarations=29, store modules=75, undeclared=46, baselined=46` (the values at main `c0c0be83`). No store is added; the tally is in memory.
- **Architecture:** unchanged at `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`.
  - `CognitiveAgent` stays one `srp-size` row (`docs/development/architecture-baseline.yaml:423-431`, triggers lines and methods): no method is added, and `_proactive_llm_status` is a module function.
  - `InitiativeCalibrationTally` has one method.
  - `earned_agency.py` imports only `logging` more.
  - No `src/` connection or task is added.
- **Profile manifest:** unchanged; the census stays 451/231/220/86/145 (main `c0c0be83`), and `scripts/check_config_profiles.py --check` passes unchanged.

## 10. Review properties

- With `initiative_calibration` at `off`, or any value other than `shadow` or `on`, `_sensorium_agent_metrics` returns the same string as on the base for the same runtime and observation. It writes no `BF-1040` line and leaves `_initiative_tally` unset.
- With `shadow`, the line equals the AD-674 line.
- With `on`, the line differs only when the calibrated level is lower. It then reads `Initiative: <calibrated> (lowered from <base> while the communications array is <llm_status>)`.
- The confidence is 0.3 when the observation's `_context_parts.infrastructure_status.llm_status` is `degraded` and 0.1 when it is `offline`. It is 1.0 otherwise, including any observation without that path. `oracle_confidence` and `data_freshness` are always 1.0.
- A `BF-1040 initiative calibration:` INFO line is written when the agent's calibrated build count is 1, when the calibrated level differs from the AD-674 level, or when the count is a multiple of 100. Each line carries both levels, the level shown, the confidence, the link state, and the cumulative `builds` and `clamped` counts.
- An exception inside the calibration leaves the AD-674 level on the line and logs one WARNING. The rest of the line (trust, agency, rank) is unchanged.
- `calibrate_initiative`, `UncertaintyContext`, `resolve_initiative_level`, the AD-357 gates, `proactive.py`, `config/system.yaml` and `config-profiles.yaml` are unchanged.
- The new tests use a real `TrustNetwork` (no database), a real `SystemConfig`, no model and no clock.

## 11. PR body

```
BF-1040 (#2064): AD-675's calibrate_initiative gets its caller on the chain status line, shadow-first

What is true after this change:
- earned_agency.initiative_calibration (off | shadow | on, default off) decides whether the initiative level on the chain sensorium's status line passes through AD-675's calibrate_initiative. At off the line is byte-identical to today's.
- The confidence is a stand-in until AD-1409 (#2013): the proactive loop's AD-576 LLM link state. degraded lowers initiative one level, offline two; any other state, and a chain without the state (Ward Room), lowers nothing. Oracle confidence and data freshness stay 1.0 (no measured source at the seam).
- shadow shows the AD-674 level and logs "BF-1040 initiative calibration: ..." (logger probos.earned_agency, INFO) at each agent's first calibrated build, at every build whose level would be lower, and every 100th build, with cumulative builds and clamped counts. on shows "Initiative: 2 (lowered from 3 while the communications array is degraded)".
- No gate reads the level; the AD-357 gates take a rank. No config file arms the setting.

Tests: tests/test_bf1040_initiative_calibration.py (10 functions, 15 cases; a degraded proactive cycle through _build_cognitive_state lowers the status line). Pins moved: the EarnedAgencyConfig dump, the facade field count (1912), the AD-1152 default-off pops, one AD-674 stand-in config.

Live check after the Captain's restart: section 12 of prompts/bf-1040-calibrated-initiative-shadow.md.

Refs #2064 (the orchestrator ends the issue by hand after the live check).
```

## 12. Live check (after the merge and the Captain's restart)

1. **Arm shadow.** In the config the vessel loads (`config/system.yaml`, section `earned_agency`), the Captain adds `initiative_calibration: shadow`.
   - Before the restart, the Captain tells the crew in the Ward Room that a shadow trial is recording how their shown initiative would change while the communications link is degraded, and that nothing they see changes. This is the #2012 rule for shadow experiments.
   - Then restart.
2. **The path runs.** After the first proactive cycles, search `<data dir>\logs\probos.log` (on the Captain's machine `%LOCALAPPDATA%\ProbOS\data\logs\probos.log`, and its rotations `.1` to `.5`) for `BF-1040 initiative calibration:`.
   - Expect one line per crew agent with `mode=shadow` and `builds=1`.
   - No line at all means the setting is not armed or no chain build ran.
3. **A stretch.** Leave it armed for at least 24 hours of proactive cycles. A real link degradation shows as `LLM tier ... degraded` or `unreachable` lines from `probos.cognitive.llm_client`.
4. **Read the record.**
   - A would-be clamp is a line whose `calibrated=` is below its `base=`, with `llm_status=degraded` or `llm_status=offline` (search those two strings).
   - For each agent, the latest line's `builds=` and `clamped=` give how many calibrated builds ran and how many would have shown a lower level.
   - `shown=` equals `base=` on every shadow line.
5. **The Captain's decision, recorded on #2064 with the counts:**
   - Clamps appear only during measured link degradation: setting `on` lowers shown initiative only then.
   - Zero clamps: `on` changes nothing until a degradation occurs, and the Captain may leave `shadow` until AD-1409 supplies a per-agent source.
   - In either case, `on` is a config change by the Captain, not a code change.

## 13. What This Does NOT Change

- **The gates:** `can_respond_ambient`, `can_think_proactively`, `can_perform_action` (rank-based), and every caller of them.
- **The producer:** `proactive.py` (AD-576 state machine and `_gather_context`), `llm_client.py`.
- **AD-674 and AD-675 functions:** `resolve_initiative_level`, `calibrate_initiative`, `UncertaintyContext` are unchanged; only new callers and helpers are added.
- **One-shot paths:** DM and Ward Room one-shot prompts do not carry `_agent_metrics` (`cognitive_agent.py:1235`, chain baseline only).
- **Config files:** `config/system.yaml` (nothing armed) and `docs/development/config-profiles.yaml` (no row; census unchanged).
- **Out of scope:** the HXI, the content firewall, the drift check, the stasis record, the Ward Room, episode tagging and trust.

## 14. Tracking

- `PROGRESS.md` (P-TR-1) and `DECISIONS.md` (P-TR-2); the AD/BF ledger pair regenerated after them (G-2).
- No roadmap row: recent BF contracts (BF-1018, BF-1021) carry these two entries only.

## 15. Acceptance Criteria

1. Section 6 is applied as written; the oracle's files match it byte for byte. G-1's diff is exactly the one in section 9.
2. The focused check (section 9) passes; the new file fails on the base source.
3. M1-M18 are each killed by the tests named in section 8.
4. Registry, architecture and profile counts equal those in section 9.
5. One broad gate with a receipt (the orchestrator's).
6. The live check (section 12) is recorded on #2064.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 16. Verified Against Codebase (2026-12-08, main `e4d29590`; the configuration pins and counts re-anchored at main `c0c0be83` by the orchestrator, who ran the oracle there)

- `src/probos/earned_agency.py`:
  - :3-8 imports, no logger;
  - :19-36 `InitiativeLevel` (int enum, 0-4);
  - :39-50 `UncertaintyContext`, all three factors default 1.0, `aggregate_confidence` is their `min`;
  - :270-327 `resolve_initiative_level` (non-dict thresholds tolerated at :300);
  - :330-363 `calibrate_initiative` (`>= 0.4` unchanged; `< 0.2` two down; else one down; floor 0);
  - :366 `can_respond_ambient(rank: Rank, ...)`, :392 `can_think_proactively(rank: Rank)`, :401 `can_perform_action(rank: Rank, action: str)`.
- `src/probos/cognitive/cognitive_agent.py`:
  - :3 `from __future__ import annotations`; :16 `Mapping`; :21 `Any`;
  - :61-70 `TYPE_CHECKING` block ending `from probos.config import MemoryBudgetConfig`; :72 `logger`;
  - :1132-1133 class line and its first comment; :1157-1159 class-level annotations;
  - :1232-1237 `_sensorium_agent_metrics` entry (CHAIN_BASELINE, `_agent_metrics`);
  - :6489-6492 the single `_build_cognitive_state` call with `_params.get("context_parts", {})`;
  - :9488-9525 `_sensorium_agent_metrics` (`del observation`, the thresholds read, the line, the fallback);
  - :9904-9913 the infrastructure situation reader of the same part;
  - :10024-10061 `_build_cognitive_state` (`obs = {**obs, "_context_parts": context_parts}`; per-method `except` at :10051-10059).
- `src/probos/proactive.py`:
  - :797 `_llm_status` initial `"operational"`; :1389 `_gather_context`; :1429-1432 `context_parts` in the intent;
  - :1908 `_gather_context` def; :2193-2210 recalled memory keys; :2694-2706 `infrastructure_status` only while not operational;
  - :5218-5244 states `operational`, `degraded`, `offline`.
- `src/probos/config_models/emergence.py`: :8-12 imports `Literal` and `Field`; :184-192 `EarnedAgencyConfig`. `src/probos/config.py`: :3989 `earned_agency: EarnedAgencyConfig`; :219-221 rank thresholds; :311-313 `format_trust`.
- `src/probos/crew_profile.py:32-49` `Rank` values and `from_trust`. `src/probos/consensus/trust.py`: :97-99 score `alpha / (alpha + beta)`; :250-288 `TrustNetwork()` needs no database; :358-370 `create_with_prior`; :1017-1022 `get_score`.
- `src/probos/cognitive/llm_client.py:2553-2595` `get_health_status` logs while degraded or unreachable.
- `src/probos/cognitive/sub_tasks/analyze.py:111-113`, `:323-340`; `src/probos/cognitive/sub_tasks/compose.py:478-480`.
- `src/probos/__main__.py:152-183`: root level from `system.log_level`, file handler INFO to `<data dir>/logs/probos.log`. `config/system.yaml`: :5 `log_level: INFO`; :1005-1010 `earned_agency`.
- `src/probos/runtime.py:242-256` `_platform_data_dir`.
- `scripts/gen_config_reference.py`: :75-80 type name; :109-124 default; :127-138 bounds; :162-173 the row.
- `scripts/check_config_profiles.py:148-171` (bool-only walk). `scripts/check_architecture_principles.py:557-577` (one srp finding per class).
- `docs/development/config-reference.md:1108-1115`; `docs/development/config-facade-baseline.yaml:48-56`, `:1724-1731`; `docs/development/config-profiles.yaml:22-26` census 451/231/220/86/145 at main `c0c0be83`, `:849` `earned_agency.enabled` frozen; `docs/development/architecture-baseline.yaml:423-431`.
- `tests/test_ad1152_agentic_correlation.py:381-383`; `tests/test_ad1270e1_config_facade.py:1593-1594`; `tests/test_ad1270e2h_emergence_models.py:130`, `:209-212`, `:323-332`, `:370-371`; `tests/test_ad674_graduated_initiative.py:79-112`; `tests/test_bf907_trust_identity.py:181-191`; `tests/test_ad723_sensorium_dispatch.py:54`, `:398-417`.
- `DECISIONS.md:7667-7672` AD-675 decision and rationale; `DECISIONS.md:11` the Era V heading (`Civilization (Phases 31-36)` once); `PROGRESS.md:1` `# ProbOS Progress` (once).
- #2064 and #2012 (body, the Watchman rule, the design note item 2) read with `gh issue view`.
- **Watchman rules (#2012):**
  - Rule 1: the setting is operator config, and the source is the proactive loop's measured state; no agent writes either.
  - Rule 4: every lowered build writes a line.
  - Rule 5: nothing counts or rewards a report.

## 17. Absence Verified (2026-12-08)

- **A1. CLAIM:** nothing in `src/` calls `calibrate_initiative` or builds `UncertaintyContext`, and `resolve_initiative_level` has one production caller.
  - RUN: Grep `calibrate_initiative|UncertaintyContext|resolve_initiative_level|InitiativeLevel` over `src/`.
  - FOUND: `earned_agency.py` (definitions, :348 docstring); `cognitive_agent.py:9499` import, `:9509` call.
  - HOLDS: yes.
- **A2. CLAIM:** the status line's readers are prompt text.
  - RUN: Grep `_agent_metrics` over `src/`.
  - FOUND: `cognitive_agent.py:1232`, `:1236`, `:9488`; `analyze.py:111`, `:325`; `compose.py:478`. `counselor.py`'s `_gather_agent_metrics` is a different name.
  - HOLDS: yes.
- **A3. CLAIM:** no gate compares an initiative level.
  - RUN: Grep `from probos.earned_agency import|earned_agency\.` over `src/`, and read the gate signatures.
  - FOUND: the gates take `Rank` (`earned_agency.py:366`, `:392`, `:401`); callers `proactive.py:1189`, `ward_room_router.py:949-978`, `:1052`; no other `InitiativeLevel` user (A1).
  - HOLDS: yes.
- **A4. CLAIM:** `infrastructure_status` has one producer.
  - RUN: Grep `infrastructure_status` over `src/probos`.
  - FOUND: producer `proactive.py:2696`; readers `cognitive_agent.py:1364`, `:9906`, `:11443`; `analyze.py:273` and `compose.py:550` read the rendered `_infrastructure_status`.
  - HOLDS: yes.
- **A5. CLAIM:** recalled memories in the proactive context carry no AD-871 confidence.
  - RUN: read `proactive.py:2191-2210`.
  - FOUND: keys `input`, `reflection`, `source`, `verified`, `age`, `anchor_*`.
  - HOLDS: yes.
- **A6. CLAIM:** only one test stand-in config lacks the new field and reaches the status line.
  - RUN: Grep `earned_agency\s*=` over `tests/`.
  - FOUND: `test_ad674_graduated_initiative.py:82` (a real `EarnedAgencyConfig`), `:97` (a `SimpleNamespace`, edited by P-T674-1). `MagicMock` configs (`test_ad723_sensorium_dispatch.py:54`, the snapshot capture script) give a mode that equals neither string.
  - HOLDS: yes.
- **A7. CLAIM:** the profile census does not count a Literal field.
  - RUN: read `scripts/check_config_profiles.py:148-171`.
  - FOUND: `elif annotation is bool:` at :166.
  - HOLDS: yes.
- **A8. CLAIM:** no logger in `src/` or `tests/conftest.py` stops propagation (caplog sees `probos.earned_agency`).
  - RUN: Grep `propagate\s*=\s*False`.
  - FOUND: none.
  - HOLDS: yes.
- **A9. CLAIM:** `_build_cognitive_state` has one caller.
  - RUN: Grep `_build_cognitive_state\(` over `src/probos`.
  - FOUND: `cognitive_agent.py:6491` (and the def at :10024).
  - HOLDS: yes.
- **A10. CLAIM:** no extension sensorium entry writes `_agent_metrics`.
  - RUN: Grep `output_key=` in `cognitive_agent.py`.
  - FOUND: `_agent_metrics` only at :1236.
  - HOLDS: yes.

## 18. Check again at build time

- Each SEARCH occurs exactly once at the base the build starts from. If main has moved past `c0c0be83`, rerun the uniqueness check for every block.
- `scripts/gen_config_reference.py --check` after the oracle (P-DOC-1 bytes); G-1's diff as stated in section 9; `scripts/check_config_profiles.py --check` unchanged; the architecture and registry counts.
- `tests/test_ad1270e1_config_facade.py:1595` still reads 1911 at main `c0c0be83` (#2105 moved it from 1909). If another change has moved it, the new count is that value plus one.
- The proactive producer still writes `infrastructure_status.llm_status` (`proactive.py:2694-2706`).

## 19. Prior Art and Blind Spots

- **Internal: AD-675** (`DECISIONS.md:7667-7672`). Its rationale names LLM stress as the case for tentativeness. Absorbed: the stand-in source.
- **Internal: #2012 design note, item 2.** It asks for AD-1409's calibrated value, not self-report. Absorbed: AD-1409 is the named upgrade, and self-report is rejected.
- **Internal: `docs/research/consciousness-indicator-audit.md:24`, `:36`, `:58`.** It found this missing caller ("built but unread"). This change gives the function its caller.
- **Internal: AD-444 `ConfidenceTracker`** (`knowledge/records_store.py:721`, `cognitive/dreaming.py:1538-1541`). It tracks one Records entry at a time, not one build. Rejected as the source.
- **External: adjustable autonomy.** Scerri, Pynadath and Tambe ([JAIR 2003](https://www.cs.cmu.edu/~pscerri/papers/JAIR-AA.pdf)) treat communication failure as a reason to vary an agent's autonomy, and Northwestern's [dynamic allocation of autonomy](https://robotics.northwestern.edu/research/topics/dynamic-allocation-of-autonomy/dynamic-allocation-of-autonomy.html) shifts autonomy under degraded channels. Absorbed: the link state as the first input. No standard algorithm exists, so the bands are AD-675's own.
- **External: shadow evaluation** ([Arize glossary](https://arize.com/glossary/shadow-testing-llms-agents/), practitioner guides). The candidate is logged beside the live decision, the policy version is recorded with each record, and promotion follows review. Absorbed: each line carries `mode=`.
- **`docs/research/reference-projects.md`** (date used 2026-12-08): no row covers confidence-gated autonomy. Overdue rows (AG-UI: never; MCP Apps; Hermes Agent; AgentSkills.io) are not relevant: considered, deferred.
- **Blind spots:**
  - The source is ship-wide: every agent drops together, and an agent on a healthy tier is lowered too. AD-1409 makes it per agent.
  - Ward Room chains never see the link state, so they are never lowered. Reading the loop's state through a runtime accessor is a later slice.
  - `_llm_status` has hysteresis (degraded after 3 failures, back to operational only at 0), so a lowered level outlasts the failures somewhat.
  - The 100-build interval and the bands are not tunable. Making them settings waits for a measured need.
  - The tally resets on restart. The log, not the tally, is the record.

## 20. Later slices

**S2 (enable):** after the Captain reads the shadow record, he sets `on` in the vessel's config. This is a configuration decision with no code; the record and the decision go on #2064.

**S3 (source upgrade, after AD-1409 #2013):** replace `uncertainty_from_llm_status` with the AD-1409 per-agent calibrated confidence (feeding `oracle_confidence` or a new named factor), keeping the link state as the health factor. The log line gains the factor that set the minimum.

**S4 (coverage):** give Ward Room chains the link state through a runtime accessor on the proactive loop, so a chain outside the proactive cycle is lowered too. It also adds an operator-readable counter (an API field beside the agent's trust) if the log proves too coarse.
