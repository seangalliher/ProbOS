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

    @property
    def alert_hold_key(self) -> str | None:
        """AD-1427 S3 (#2075): the key under which ``BridgeAlertService.check_divergence`` may hold this scan's alert.

        ``divergence_key`` when it is a non-empty str, ``unchanged`` is True, and ``refused`` and ``past_limit`` both
        equal 0; None otherwise. Skipped items and unmatched sides do not count against it: the sides that were held
        decide. ``check_divergence``'s docstring gives what the alert check does with it.
        """
        if not isinstance(self.divergence_key, str) or not self.divergence_key:
            return None
        if self.refused != 0 or self.past_limit != 0 or not self.unchanged:
            return None
        return self.divergence_key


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
