"""AD-1428 S3 (#2076): whether a converged group chat rests on independent evidence, read by rule.

The AD-915 gate (``ChatFacilitator.is_converged``) reads word overlap: when the recent agent messages of a room
overlap enough, only addressed members speak, and a round with no reply stops the chat. Agreement is not
corroboration: voices that agree because they read one another, or that rest on no evidence of their own, converge
as readily as voices that each observed the matter. At each converged reading of the gate in a group chat fan-out,
this module reads the evidence behind the messages the gate compared and says whether the convergence is
independent. No model reads a reply.

The conditions, stated here once:

- **Modes** (``group_chat.independent_convergence``). ``off`` (the default): nothing is built and the fan-out runs as
  before. ``shadow``: each converged reading is assessed and stored at the end of the fan-out; the gate's decision
  stands, so no reply, speaker, turn, ending, trust value or credit changes. ``enforce``: as shadow, and a reading
  that is not independent replaces the gate's order with the order the facilitator gives a room that has not
  converged (the addressed members first, then the others under the per-turn cap), so the chat ends by its other
  stops. Both modes need the deliberation shadow store (``group_chat.deliberation_metrics_enabled``): without it
  nothing is built and a WARNING says so at boot. With it, a fan-out with at least one converged reading attempts
  one recording batch after its rounds, its dispatch and its credit (a fan-out with none records nothing); a write the store does not complete (it raised, or a lock outlasted the deadline) returns
  False with a WARNING, the fan-out goes on, and that fan-out's readings are lost while the order enforce chose
  stands. A task room is never assessed, as AD-958 and the deliberation shadow skip it.
- **The window.** The agent messages among the last ``_CONVERGENCE_WINDOW`` messages the gate read, as stored, each
  with its author id and its metadata. ``round0`` is True for the first round of a fan-out, whose window ends before
  the message that opened it.
- **A reply's evidence.** The episode ids of the reply's context manifest (AD-1357, ``metadata["context_manifest"]
  ["recall"]["episodes"]``): the author's own episodes that recall put in the reply's memory section. It is the
  evidence the reply was given, not proof that it used it; a chat reply cites no source by rule. A reply without a
  manifest, whose recall ``ran`` is not True, or whose manifest was stored as a stub (it names ``unrecorded``), has
  no evidence, whatever episode entries it also holds. At most
  ``MAX_EPISODES_READ`` distinct ids of a window are looked up, in window order; ``episodes_capped`` says whether
  more were named.
- **A counted episode.** One ``EpisodicMemory.get_by_ids(..., for_evidence=True)`` call fetches the ids. An episode
  counts for its author when ``retraction_rule.episode_citation`` accepts it for the author's ids (the author id and
  the sovereign id the identity registry maps it to) with AD-1427's Captain allowance off: it is the author's,
  carries no message anchor, and its source label is one AD-1427 counts (``direct``, ``ship_records``,
  ``briefing``, ``reflection``). The allowance stays off whatever ``belief_revision.captain_counts_as_source`` says:
  an episode the runtime labelled as the Captain's words (trigger agent ``captain`` on the ``dm`` or ``feedback``
  channel) records what one person said, however many agents heard it, so it is no agent's own evidence. An episode
  with no source reads ``unknown`` (BF-1043, #2072) and never counts; nor does a secondhand one, one with another
  label, a Captain-labelled one, another agent's, one not found, or one the call did not return. An episode counted
  for one author is not counted again for a later one.
- **The evidence read.** The call is an evidence read, as AD-1427's is: AD-607's recall verdict applies, so an
  episode an ``enforce_*`` memory security setting drops reads as not found, and the memory layer reports each
  anomaly it finds as an event, as it does for every evidence read. The reports are not deduplicated, so an episode
  that another read reported can be reported again. The runtime publishes those events in its own tasks; this module
  starts none.
- **The three signals.** *Department*: the ontology department of the author's agent type, read as the facilitator
  reads it; an author whose department cannot be read has none. *Anchors*: an author is an anchored voice when at
  least one of its counted episodes has no ``source_origin_id`` (AD-662) or one that no counted episode of an
  earlier author in window order has. *Model family*: the families (``model_registry.model_family``) of the models
  behind the crew text tiers and the crew model profiles (AD-1351), read once at boot: ``single_family``,
  ``several_families``, or ``unknown`` (a tier
  with no model, a family not known, or no tier). No reply records the model that wrote it, so no reply can be given
  a family: this signal is recorded and never counts toward independence. While one family sits behind every tier
  there is no model diversity, and with several there is none a reply can be shown to have.
- **Independent** when the reading is ``measured`` and the anchored voices come from at least
  ``MIN_ANCHORED_DEPARTMENTS`` departments. Anything else is not independent: an ``unread`` reading, no counted
  episode, anchored voices in one department, departments not read.
- **States.** ``measured``: the lookup ran, or there was no id to look up. ``unread``: the episodic memory is not
  wired, the call raised or outlasted ``ASSESS_TIMEOUT_SECONDS``, or the assessment itself raised; each is logged as
  a WARNING. An unread reading still counts what it could read without the lookup.
- **The row** (``independence_shadow_event`` in ``deliberation_shadow.db``): ``IndependenceReading.params()`` after
  the wall time and the thread id; ``independent`` and ``continued`` (``continues_chat``) are stored as 0 or 1.

What the figures do not claim: that a reply used its evidence, or that the evidence supports what the replies agree
on (AD-1427's support reader is that reading); that the voices did not read one another (every message of a chat
shares its thread); that two departments make two independent minds; that a ChromaDB failure inside
``get_by_ids``, which returns no episode, differs from an episode not found. The lookup's body is one synchronous
ChromaDB call of at most ``MAX_EPISODES_READ`` ids on the event loop; the deadline bounds only an implementation
that awaits.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from probos.cognitive.context_manifest import CONTEXT_MANIFEST_METADATA_KEY
from probos.cognitive.model_registry import model_family
from probos.cognitive.retraction_rule import episode_citation
from probos.cognitive.verifier_independence import VerifierJudgePolicy

if TYPE_CHECKING:
    from probos.cognitive.deliberation_shadow_store import DeliberationShadowStore

logger = logging.getLogger(__name__)

MODES: Final = ("off", "shadow", "enforce")
ASSESSING_MODES: Final = ("shadow", "enforce")
STATES: Final = ("measured", "unread")
MODEL_STATES: Final = ("single_family", "several_families", "unknown")
MIN_ANCHORED_DEPARTMENTS: Final = 2
MAX_EPISODES_READ: Final = 128
ASSESS_TIMEOUT_SECONDS: Final = 2.0


@dataclass(frozen=True)
class IndependenceReading:
    """One converged reading of the gate; the module docstring states what each figure means."""

    mode: str
    state: str
    round0: bool
    window_replies: int
    voices: int
    departments: int
    episodes_asked: int
    episodes_capped: bool
    episodes_counted: int
    anchored_voices: int
    anchored_departments: int
    model_state: str
    model_families: int

    @property
    def independent(self) -> bool:
        """``measured``, with anchored voices from at least ``MIN_ANCHORED_DEPARTMENTS`` departments."""
        return self.state == "measured" and self.anchored_departments >= MIN_ANCHORED_DEPARTMENTS

    @property
    def continues_chat(self) -> bool:
        """In enforce, a reading that is not independent: the round dispatches as for a room that has not converged."""
        return self.mode == "enforce" and not self.independent

    def params(self) -> tuple[Any, ...]:
        """The reading as the store's insert takes it after the wall time and the thread id (booleans as 0 or 1)."""
        return (
            self.mode, self.state, int(self.round0), self.window_replies, self.voices, self.departments,
            self.episodes_asked, int(self.episodes_capped), self.episodes_counted, self.anchored_voices,
            self.anchored_departments, self.model_state, self.model_families, int(self.independent),
            int(self.continues_chat),
        )


@dataclass(frozen=True)
class WindowCounts:
    """What ``score_window`` counts over one window."""

    voices: int
    departments: int
    episodes_counted: int
    anchored_voices: int
    anchored_departments: int


def manifest_episode_ids(metadata: object) -> tuple[str, ...]:
    """The distinct non-empty ``str`` episode ids of a stored reply's context manifest, in order; () for any other
    shape: no manifest, a stub (``context_manifest.storable`` names ``unrecorded``), or recall whose ``ran`` is not
    True, whatever entries it also holds."""
    manifest = metadata.get(CONTEXT_MANIFEST_METADATA_KEY) if isinstance(metadata, dict) else None
    if not isinstance(manifest, dict) or "unrecorded" in manifest:
        return ()
    recall = manifest.get("recall")
    if not isinstance(recall, dict) or recall.get("ran") is not True:
        return ()
    episodes = recall.get("episodes")
    if not isinstance(episodes, list):
        return ()
    ids = (entry.get("id") for entry in episodes if isinstance(entry, dict))
    return tuple(dict.fromkeys(episode_id for episode_id in ids if type(episode_id) is str and episode_id))


def model_diversity(models: Iterable[object]) -> tuple[str, int]:
    """The model signal (module docstring): its state and the number of distinct known families."""
    listed = list(models)
    families = [model_family(model) if isinstance(model, str) else None for model in listed]
    known = {family for family in families if family is not None}
    if not listed or None in families:
        return "unknown", len(known)
    return ("single_family" if len(known) == 1 else "several_families"), len(known)


def _origin(episode: Any) -> str:
    origin = getattr(getattr(episode, "anchors", None), "source_origin_id", "")
    return origin if type(origin) is str else ""


def score_window(
    window: Sequence[tuple[str, tuple[str, ...]]],
    found: Mapping[str, Any] | None,
    *,
    department_of: Callable[[str], str],
    owner_ids: Callable[[str], frozenset[str]],
) -> WindowCounts:
    """The signals of the module docstring over ``window`` (author id and evidence ids per message, in window order)
    and ``found`` (episode id to episode; None when the lookup was not made)."""
    evidence: dict[str, list[str]] = {}
    for author, ids in window:
        evidence.setdefault(author, []).extend(ids)
    departments = {author: department_of(author) for author in evidence}
    seen_episodes: set[str] = set()
    seen_origins: set[str] = set()
    anchored: list[str] = []
    for author, ids in evidence.items():
        own = owner_ids(author)
        counted: list[Any] = []
        for episode_id in dict.fromkeys(ids):
            episode = found.get(episode_id) if found is not None else None
            if episode is None or episode_id in seen_episodes:
                continue
            # The Captain allowance stays off (module docstring, "A counted episode").
            if episode_citation(episode, own, captain_counts=False):
                counted.append(episode)
                seen_episodes.add(episode_id)
        origins = [_origin(episode) for episode in counted]
        if any(not origin or origin not in seen_origins for origin in origins):
            anchored.append(author)
        seen_origins.update(origin for origin in origins if origin)
    return WindowCounts(
        voices=len(evidence),
        departments=len({department for department in departments.values() if department}),
        episodes_counted=len(seen_episodes),
        anchored_voices=len(anchored),
        anchored_departments=len({departments[author] for author in anchored if departments[author]}),
    )


class IndependentConvergence:
    """Assesses each converged reading of a group chat fan-out and stores a fan-out's readings (module docstring)."""

    def __init__(
        self,
        *,
        mode: str,
        store: DeliberationShadowStore,
        episodic_memory: Any,
        department_of: Callable[[str], str],
        owner_ids: Callable[[str], frozenset[str]],
        model_state: str,
        model_families: int,
        timeout_seconds: float = ASSESS_TIMEOUT_SECONDS,
    ) -> None:
        if mode not in ASSESSING_MODES:
            raise ValueError(f"mode must be one of {', '.join(ASSESSING_MODES)}")
        self._mode = mode
        self._store = store
        self._memory = episodic_memory
        self._department_of = department_of
        self._owner_ids = owner_ids
        self._model_state = model_state
        self._model_families = model_families
        self._timeout = timeout_seconds

    @property
    def mode(self) -> str:
        return self._mode

    async def assess(self, window: Sequence[Any], *, round0: bool) -> IndependenceReading:
        """The reading of one converged gate over ``window`` (stored messages). Raises no ``Exception``; a
        cancellation propagates."""
        voices: list[tuple[str, tuple[str, ...]]] = []
        try:
            voices = [
                (str(getattr(message, "author_id", "")), manifest_episode_ids(getattr(message, "metadata", None)))
                for message in window
            ]
            ids = list(dict.fromkeys(episode_id for _, evidence in voices for episode_id in evidence))
            asked = ids[:MAX_EPISODES_READ]
            found, state = await self._lookup(asked)
            counts = score_window(voices, found, department_of=self._department_of, owner_ids=self._owner_ids)
            return self._reading(state, round0, len(voices), len(asked), len(ids) > MAX_EPISODES_READ, counts)
        except Exception:
            logger.warning(
                "AD-1428: a converged group chat reading could not be assessed; it reads unread and not independent",
                exc_info=True,
            )
            authors = len({author for author, _ in voices})
            return self._reading("unread", round0, len(voices), 0, False, WindowCounts(authors, 0, 0, 0, 0))

    async def _lookup(self, ids: list[str]) -> tuple[Mapping[str, Any] | None, str]:
        """The episodes by id and the state (module docstring, "States"). A cancellation propagates."""
        if not ids:
            return {}, "measured"
        if self._memory is None:
            logger.warning("AD-1428: no episodic memory is wired; a converged group chat reading is unread")
            return None, "unread"
        try:
            episodes = await asyncio.wait_for(self._memory.get_by_ids(ids, for_evidence=True), self._timeout)
        except Exception:
            logger.warning("AD-1428: the episode lookup for a converged group chat failed; it reads unread", exc_info=True)
            return None, "unread"
        return {getattr(episode, "id", None): episode for episode in episodes}, "measured"

    def _reading(
        self, state: str, round0: bool, replies: int, asked: int, capped: bool, counts: WindowCounts,
    ) -> IndependenceReading:
        return IndependenceReading(
            mode=self._mode, state=state, round0=round0, window_replies=replies, voices=counts.voices,
            departments=counts.departments, episodes_asked=asked, episodes_capped=capped,
            episodes_counted=counts.episodes_counted, anchored_voices=counts.anchored_voices,
            anchored_departments=counts.anchored_departments, model_state=self._model_state,
            model_families=self._model_families,
        )

    async def record(self, *, thread_id: str, readings: Sequence[IndependenceReading]) -> bool:
        """Store a fan-out's readings through the deliberation shadow store; raises no ``Exception``."""
        return await self._store.record_independence(thread_id=thread_id, readings=readings)


def build_independent_convergence(
    config: Any,
    *,
    store: DeliberationShadowStore | None,
    episodic_memory: Any,
    registry: Any,
    ontology: Any,
    identity_registry: Any,
) -> IndependentConvergence | None:
    """The runtime's assessor, or None: None while ``config.group_chat.independent_convergence`` is ``off``, and None
    with a WARNING while the deliberation shadow store is not running (module docstring, "Modes")."""
    mode = config.group_chat.independent_convergence
    if mode not in ASSESSING_MODES:
        return None
    if store is None:
        logger.warning(
            "AD-1428: group_chat.independent_convergence is %s but the deliberation shadow store is not running "
            "(group_chat.deliberation_metrics_enabled is off, or the store refused to start); nothing is assessed "
            "and no chat changes",
            mode,
        )
        return None

    def department_of(agent_id: str) -> str:
        try:
            agent = registry.get(agent_id) if registry is not None else None
            agent_type = getattr(agent, "agent_type", "") or ""
            department = ontology.get_agent_department(agent_type) if ontology is not None and agent_type else ""
        except Exception:
            logger.debug("AD-1428: the department of %s could not be read", agent_id, exc_info=True)
            return ""
        return department if type(department) is str else ""

    def owner_ids(agent_id: str) -> frozenset[str]:
        # BF-963's rule (social_verification._owner_keys): an episode of an agent is stored under its slot id or the
        # sovereign id the identity registry maps it to.
        if not agent_id:
            return frozenset()
        try:
            from probos.cognitive.episodic import resolve_sovereign_id_from_slot

            return frozenset({agent_id, resolve_sovereign_id_from_slot(agent_id, identity_registry)})
        except Exception:
            logger.debug("AD-1428: the sovereign id of %s could not be read", agent_id, exc_info=True)
            return frozenset({agent_id})

    model_state, families = model_diversity(VerifierJudgePolicy.from_config(config).crew_models)
    logger.info(
        "AD-1428: independent convergence runs in %s mode (model signal %s); enforce changes when a chat ends",
        mode, model_state,
    )
    return IndependentConvergence(
        mode=mode, store=store, episodic_memory=episodic_memory, department_of=department_of, owner_ids=owner_ids,
        model_state=model_state, model_families=families,
    )
