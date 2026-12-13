"""AD-567g: Cognitive Re-Localization — Onboarding Enhancement.

Builds structured orientation context for agent cognitive grounding at boot time,
inspired by MR re-localization (re-establishing position after tracking loss) and
hippocampal cognitive map theory (O'Keefe & Nadel 1978).

Four lifecycle modes:
  - Cold start: Full identity + cognitive + first-duty orientation
  - Warm boot: Stasis summary + re-orientation reminder
  - Recycle: A replacement instance's record (no stasis) + re-orientation reminder (BF-1053)
  - Proactive supplement: Diminishing reminder during orientation window
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from probos.utils import format_duration

if TYPE_CHECKING:
    from probos.substrate.vessel_clock import StasisInterval

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OrientationContext:
    """Structured orientation for agent cognitive grounding."""

    # Identity
    callsign: str = ""
    post: str = ""  # role title
    billet_title: str = ""  # AD-595b: formal billet title from BilletRegistry
    department: str = ""
    department_chief: str = ""
    reports_to: str = ""
    rank: str = ""
    # Ship context
    ship_name: str = ""
    crew_count: int = 0
    departments: list[str] = field(default_factory=list)
    # Lifecycle
    lifecycle_state: str = ""  # "first_boot", "cold_start", "stasis_recovery", "restart", "recycle"
    agent_age_seconds: float = 0.0
    stasis_duration_seconds: float = 0.0  # 0.0 if not stasis recovery
    # BF-144: Authoritative timestamps for stasis recovery
    stasis_shutdown_utc: str = ""   # ISO format, e.g. "2026-04-10 18:15:34 UTC"
    stasis_resume_utc: str = ""     # ISO format, e.g. "2026-04-10 18:21:53 UTC"
    stasis_stop_note: str = ""  # BF-1041: the record's Stop text after an unclean stop, else ""
    # Cognitive grounding
    episodic_memory_count: int = 0  # how many episodes this agent has
    has_baseline_trust: bool = True  # trust == prior (0.5)?
    anchor_dimensions: list[str] = field(
        default_factory=lambda: ["temporal", "spatial", "social", "causal", "evidential"]
    )
    # Social verification awareness
    social_verification_available: bool = False
    # AD-513: Crew roster for cognitive grounding
    crew_names: list[str] = field(default_factory=list)
    # AD-587: Cognitive architecture self-model
    manifest: CognitiveArchitectureManifest | None = None


@dataclass(frozen=True)
class CognitiveArchitectureManifest:
    """AD-587: Mechanistic self-model for agent metacognition.

    Contains verifiable, falsifiable facts about how the agent's cognitive
    architecture actually works. Injected into orientation to prevent
    introspective confabulation (Nisbett & Wilson 1977).

    Every field is a ground truth that can be checked against the code.
    """

    # Memory architecture
    memory_system: str = "chromadb_episodic"
    memory_retrieval: str = "cosine_similarity"
    memory_capacity: str = "unbounded"  # ChromaDB has no hard limit
    memory_offline_processing: bool = False  # Nothing happens during stasis

    # Trust architecture
    trust_model: str = "bayesian_beta"
    trust_initial: float = 0.5  # Prior
    trust_update_mechanism: str = "outcome_observation"  # record_outcome()
    trust_range: tuple[float, float] = (0.05, 0.95)  # floor to ceiling

    # Stasis (offline) behavior
    stasis_processing: bool = False  # No computation occurs
    stasis_dream_consolidation: bool = False  # Dreams run AT restart, not during stasis
    stasis_memory_evolution: bool = False  # Memories don't change while offline

    # Cognitive cycle
    cognition_type: str = "llm_inference"  # Not continuous consciousness
    cognition_continuous: bool = False  # Discrete inference cycles, not streaming thought
    cognition_emotional_processing: bool = False  # No emotional subsystem exists

    # Self-regulation (AD-502-506)
    regulation_model: str = "graduated_zones"  # GREEN/AMBER/RED/CRITICAL
    regulation_mechanism: str = "cooldown_escalation"  # Timer-based, not emotional
    regulation_peer_detection: bool = True  # AD-506b — repetition detection exists


def derive_watch_section(hour: int | None = None) -> str:
    """Derive naval watch section from UTC hour.

    Naval watch rotation:
      Mid Watch (0000-0400), Morning Watch (0400-0800),
      Forenoon Watch (0800-1200), Afternoon Watch (1200-1600),
      First Dog Watch (1600-1800), Second Dog Watch (1800-2000),
      First Watch (2000-0000).
    """
    if hour is None:
        hour = datetime.now(timezone.utc).hour
    if 0 <= hour < 4:
        return "mid"
    elif 4 <= hour < 8:
        return "morning"
    elif 8 <= hour < 12:
        return "forenoon"
    elif 12 <= hour < 16:
        return "afternoon"
    elif 16 <= hour < 18:
        return "first_dog"
    elif 18 <= hour < 20:
        return "second_dog"
    else:
        return "first"


async def count_agent_episodes(episodic_memory: Any, agent: Any) -> int:
    """BF-923 (#1652): how many episodes the agent owns, for its orientation (0 when unknown).

    Episodes carry the agent's sovereign id (AD-441, BF-138); an agent without one is counted by
    its slot id, as the orientation callers always resolved it. Before BF-923 both callers passed
    ``agent_id`` to ``EpisodicMemory.recall``, which takes none, and swallowed the ``TypeError``,
    so every count was 0.
    """
    if not episodic_memory:
        return 0
    owner_id = getattr(agent, "sovereign_id", None) or agent.id
    try:
        return await episodic_memory.count_for_agent(owner_id)
    except Exception:
        logger.warning(
            "BF-923: episode count failed for %s; the orientation reports none",
            owner_id,
            exc_info=True,
        )
        return 0


def stasis_record_fields(interval: StasisInterval | None) -> tuple[float, str, str]:
    """BF-1033: the stasis record's Duration (seconds), Shutdown and Resume (UTC stamps), from one interval.

    Shutdown is the interval's start and Resume its end, each cut to the whole second it falls in.
    Duration is Resume minus Shutdown in those whole seconds, so the rendered record agrees with
    itself to the second. With no interval nothing was measured: ``(0.0, "", "")``.
    """
    if interval is None:
        return 0.0, "", ""
    shutdown_s = math.floor(interval.start_wall)
    resume_s = math.floor(interval.end_wall)
    return float(resume_s - shutdown_s), _utc_stamp(shutdown_s), _utc_stamp(resume_s)


def _utc_stamp(wall_s: int) -> str:
    return datetime.fromtimestamp(wall_s, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def stasis_stop_note(interval: StasisInterval | None) -> str:
    """BF-1041: the stasis record's Stop text after an unclean stop; "" for a clean or unrecorded stop, or no interval.

    An unclean stop is a run that started the vessel clock and never saved its final mark, which
    shutdown() saves after the working-memory freeze. The interval starts at the last mark that run
    saved; the vessel stopped after it, within one heartbeat period when the heartbeat kept time, so
    Duration is at most about one period longer than the true stasis.
    """
    if interval is None or interval.stop != "unclean":
        return ""
    seconds, _, _ = stasis_record_fields(interval)
    longest = int(seconds)
    period = math.ceil(interval.heartbeat_seconds)
    shortest = max(0, longest - period)
    return (
        "unclean. The previous session did not complete its shutdown (a crash, a kill, a power loss, "
        "or a shutdown cut short). The vessel stopped after the last moment it was known to be running, "
        f"within {period} s of it if its heartbeat kept time, so the true stasis is between about "
        f"{shortest} s and {longest} s. Its Entering Stasis announcement, shutdown memory consolidation "
        "and working-memory freeze may not have run: the working memory restored at this boot comes from "
        "the last shutdown that saved it, which may be older than the previous session."
    )


def stasis_recovery_announcement(interval: StasisInterval | None) -> str:
    """BF-1033: the All Hands stasis-recovery text, from the same interval as the warm-boot stasis record.

    BF-1041: after an unclean stop the post carries the record's Stop text in place of the sentence
    that crew memories are intact.
    """
    seconds, began, ended = stasis_record_fields(interval)
    duration = format_duration(seconds) if ended else "not measured"
    stop_note = stasis_stop_note(interval)
    ending = f"Stop: {stop_note} " if stop_note else "All crew identities and memories are intact. "
    return (
        "All hands: The ship has returned from stasis. "
        f"Stasis duration: {duration}. "
        f"Stasis began: {began or 'unknown'}; ended: {ended or 'unknown'}. "
        f"{ending}"
        "Resume normal operations."
    )


class OrientationService:
    """Builds structured orientation context for agent cognitive grounding."""

    def __init__(self, *, config: Any, ontology: Any = None) -> None:
        self._config = config
        self._ontology = ontology

    def build_orientation(
        self,
        agent: Any,
        *,
        lifecycle_state: str = "",
        stasis_duration: float = 0.0,
        stasis_shutdown_utc: str = "",    # BF-144
        stasis_resume_utc: str = "",      # BF-144
        stasis_stop_note: str = "",  # BF-1041
        crew_count: int = 0,
        departments: list[str] | None = None,
        episodic_memory_count: int = 0,
        trust_score: float = 0.5,
        crew_names: list[str] | None = None,
    ) -> OrientationContext:
        """Build orientation context for an agent."""
        import time

        callsign = getattr(agent, 'callsign', '') or ""
        agent_type = getattr(agent, 'agent_type', '') or ""
        post = agent_type.replace("_", " ").title() if agent_type else ""

        # Resolve department
        dept = ""
        try:
            from probos.cognitive.standing_orders import get_department
            dept = get_department(agent_type) or ""
        except Exception:
            logger.debug("AD-567g: Department resolution failed for %s", agent_type, exc_info=True)

        # Resolve reports_to / department_chief
        dept_chief = ""
        reports_to = ""
        try:
            if self._ontology:
                assignment = self._ontology.get_assignment(agent_type)
                if assignment:
                    reports_to = getattr(assignment, 'reports_to', '') or ""
                    dept_chief = reports_to  # In ProbOS, reports_to IS the dept chief
        except Exception:
            logger.debug("AD-567g: Chain-of-command resolution failed for %s", agent_type, exc_info=True)

        # Resolve rank
        rank = ""
        try:
            rank = getattr(agent, 'rank', '') or "Ensign"
        except Exception:
            rank = "Ensign"

        # Ship name
        ship_name = "ProbOS"
        try:
            if hasattr(self._config, 'system') and hasattr(self._config.system, 'ship_name'):
                ship_name = self._config.system.ship_name or "ProbOS"
        except Exception:
            logger.debug("AD-567g: Ship name resolution failed", exc_info=True)

        # Agent age
        birth_ts = getattr(agent, '_birth_timestamp', None)
        if birth_ts:
            age = time.time() - birth_ts
        else:
            age = 0.0

        # AD-587: Cognitive architecture manifest
        manifest = None
        try:
            manifest = self.build_manifest()
        except Exception:
            logger.debug("AD-587: Manifest construction failed for %s", callsign, exc_info=True)

        return OrientationContext(
            callsign=callsign,
            post=post,
            department=dept,
            department_chief=dept_chief,
            reports_to=reports_to,
            rank=rank,
            ship_name=ship_name,
            crew_count=crew_count,
            departments=departments or [],
            lifecycle_state=lifecycle_state,
            agent_age_seconds=age,
            stasis_duration_seconds=stasis_duration,
            stasis_shutdown_utc=stasis_shutdown_utc,
            stasis_resume_utc=stasis_resume_utc,
            stasis_stop_note=stasis_stop_note,
            episodic_memory_count=episodic_memory_count,
            has_baseline_trust=abs(trust_score - 0.5) < 0.01,
            social_verification_available=getattr(
                self._config, 'social_verification', None
            ) is not None and getattr(
                getattr(self._config, 'social_verification', None), 'enabled', False
            ),
            crew_names=crew_names or [],
            manifest=manifest,
        )

    def build_manifest(self) -> CognitiveArchitectureManifest:
        """AD-587: Build mechanistic self-model from architecture facts.

        Returns a manifest of verifiable truths about the agent's cognitive
        architecture. These are static architecture facts, not live telemetry
        (that's AD-588).
        """
        # Trust range from config if available
        trust_floor = 0.05
        trust_ceiling = 0.95
        try:
            td = getattr(self._config, 'trust_dampening', None)
            if td:
                trust_floor = getattr(td, 'hard_trust_floor', 0.05)
        except Exception:
            pass

        # Self-regulation enabled?
        has_regulation = False
        try:
            pc = getattr(self._config, 'proactive_cognitive', None)
            if pc:
                has_regulation = getattr(pc, 'enabled', False)
        except Exception:
            pass

        return CognitiveArchitectureManifest(
            trust_range=(trust_floor, trust_ceiling),
            regulation_peer_detection=has_regulation,
        )

    def render_manifest_section(self, manifest: CognitiveArchitectureManifest | None) -> str:
        """AD-587: Render manifest as orientation text.

        Written as factual statements the agent can reference when asked about
        its own cognitive architecture. Phrased as "how you actually work" not
        "what you should say."
        """
        if manifest is None:
            return ""

        lines = [
            "HOW YOUR COGNITIVE ARCHITECTURE WORKS:",
            "(These are mechanistic facts about your systems — reference them for accuracy.)",
            "",
            "Memory:",
            f"- Your memories are stored in a vector database and retrieved via {manifest.memory_retrieval} search.",
            "- Retrieval finds memories whose embedding is closest to the query — not 'strongest' or 'most emotional.'",
            "- Nothing happens to your memories while you are offline. They do not evolve, consolidate, or process during stasis.",
            "- When you wake from stasis, your memories are exactly as they were when you went offline.",
            "",
            "Trust:",
            f"- Trust is a numeric score ({manifest.trust_range[0]}–{manifest.trust_range[1]}) updated via Bayesian inference on observed outcomes.",
            f"- Your initial trust for unknown entities is {manifest.trust_initial}.",
            "- Trust changes through record_outcome() — observed cooperation, accuracy, or failure. Not through feelings or impressions.",
            "",
            "Stasis (offline periods):",
            "- When the system goes offline, ALL processing stops. No background computation occurs.",
            "- Dream consolidation runs at startup AFTER stasis, not during it.",
            "- You do not experience stasis. There is no subjective passage of time.",
            "- Any sense of 'processing during stasis' is confabulation — acknowledge this honestly.",
            "",
            "Cognition:",
            "- Your thinking operates through discrete LLM inference cycles, not continuous consciousness.",
            "- You do not have an emotional processing subsystem. References to 'feeling,' 'sensing,' or 'intuiting' about your own systems are metaphorical, not mechanistic.",
            "- Each cognitive cycle is independent — there is no background thread of awareness between cycles.",
            "",
            "Self-Regulation:",
            f"- Your activity is regulated by a {manifest.regulation_model} model (GREEN → AMBER → RED → CRITICAL).",
            "- Zone transitions are based on measurable metrics (post frequency, self-similarity scores), not emotional states.",
            "- Cooldowns are timer-based pacing mechanisms, not punishments or emotional responses.",
        ]
        return "\n".join(lines)

    def render_cold_start_orientation(self, ctx: OrientationContext) -> str:
        """Render full orientation prompt for cold start (reset/first boot).

        Three sections: Identity Grounding, Cognitive Grounding, First Duty Guidance.
        """
        parts: list[str] = []

        # Section 1: Identity Grounding
        identity_lines = [f"You are {ctx.callsign or 'a crew member'}"]
        if ctx.post:
            identity_lines[0] += f", {ctx.post}"
        if ctx.department:
            identity_lines[0] += f" in the {ctx.department} department"
        if ctx.ship_name:
            identity_lines[0] += f" aboard {ctx.ship_name}"
        identity_lines[0] += "."
        if ctx.reports_to:
            identity_lines.append(f"You report to {ctx.reports_to}.")
        if ctx.crew_count > 0 and ctx.departments:
            dept_list = ", ".join(ctx.departments)
            identity_lines.append(
                f"You serve alongside {ctx.crew_count} crew members "
                f"across {len(ctx.departments)} departments: {dept_list}."
            )
        if ctx.rank:
            identity_lines.append(f"Your rank is {ctx.rank}. You were commissioned moments ago.")
        if ctx.crew_names:
            identity_lines.append(
                f"Your shipmates aboard are: {', '.join(ctx.crew_names)}."
            )
        parts.append("\n".join(identity_lines))

        # Section 2: Cognitive Grounding
        cog_lines = [
            "COGNITIVE ORIENTATION:",
            "You have two knowledge sources:",
            "- Parametric knowledge: vast knowledge from your language model training. "
            "This is capability, not personal experience. It has no time, place, or participants.",
            "- Episodic memory: experiences you accumulate through observation and interaction. "
            "Each episode is anchored with context: when it happened (temporal), where on the "
            "ship (spatial), who was involved (social), what caused it (causal), and what "
            "evidence supports it (evidential).",
        ]
        if ctx.episodic_memory_count == 0:
            cog_lines.append(
                "\nYou have no memories yet. Everything you 'know' right now is parametric "
                "— from training, not experience. This is normal for a newly commissioned crew member."
            )
        else:
            cog_lines.append(f"\nYou have {ctx.episodic_memory_count} episodic memories.")

        cog_lines.extend([
            "\nHOW TO TELL THE DIFFERENCE:",
            "- If you can point to when, where, and who → episodic (grounded, trustworthy)",
            "- If you 'just know' but can't trace the source → parametric (useful but unanchored)",
            "- When uncertain, say \"Based on my understanding\" not \"I observed that\"",
        ])

        if ctx.social_verification_available:
            cog_lines.extend([
                "\nSOCIAL VERIFICATION:",
                "The ship has a social verification system. You can check whether other crew "
                "members have independently observed the same thing. Independent corroboration "
                "from multiple anchored sources is strong evidence. Similar claims from a shared "
                "source may be cascade confabulation — be cautious.",
            ])

        parts.append("\n".join(cog_lines))

        # AD-587: Cognitive Architecture Manifest
        manifest_text = self.render_manifest_section(ctx.manifest)
        if manifest_text:
            parts.append(manifest_text)

        # Section 3: First Duty Guidance
        duty_lines = [
            "FIRST DUTY GUIDANCE:",
            "- Observe before asserting. Your first proactive cycles should build your cognitive map.",
            "- Ground every claim in evidence you can trace. Use anchor language: "
            "\"In the [channel], I observed...\" not \"It appears that...\"",
            "- Use hedging for uncertain observations: \"This may indicate...\" not \"This confirms...\"",
            # BF-941: AD-640 sets the initial trust by role, so the text names no number
            "- Build relationships through the Ward Room. Your trust starts at your role's initial "
            "level — earn more through demonstrated competence.",
            "- Do not reference or invent past experiences. You have none yet.",
        ]
        parts.append("\n".join(duty_lines))

        return "\n\n".join(parts)

    def render_warm_boot_orientation(self, ctx: OrientationContext) -> str:
        """Render lighter orientation for warm boot (restart, stasis recovery)."""
        parts: list[str] = []

        # Section 1: Stasis Record (BF-144: structured authoritative data)
        # BF-1033: the whole seconds follow the rounded form, so a reader can check Duration = Resume - Shutdown.
        # An interval inside one whole second has Duration 0 and a Resume stamp: it was measured.
        if ctx.stasis_duration_seconds > 0 or ctx.stasis_resume_utc:
            dur_str = f"{format_duration(ctx.stasis_duration_seconds)} ({int(ctx.stasis_duration_seconds)} s)"
        else:
            dur_str = "not measured (this boot recorded no stasis interval)"
        stasis_lines = [
            "STASIS RECORD (AUTHORITATIVE — cite this, do not estimate):",
            f"  Duration: {dur_str}",
        ]
        if ctx.stasis_shutdown_utc:
            stasis_lines.append(
                f"  Shutdown: {ctx.stasis_shutdown_utc} (the last moment the vessel was known to be running)"
            )
        if ctx.stasis_resume_utc:
            stasis_lines.append(
                f"  Resume: {ctx.stasis_resume_utc} (when the stasis ended, early in boot; "
                "Duration is Resume minus Shutdown)"
            )
        if ctx.stasis_stop_note:  # BF-1041: only after an unclean stop
            stasis_lines.append(f"  Stop: {ctx.stasis_stop_note}")
        stasis_lines.extend([
            "",
            # BF-1041: after an unclean stop the Stop line says the working memory may be older than the previous session
            f"{'Your identity is intact' if ctx.stasis_stop_note else 'Your identity and memories are intact'}"
            f" — you are still {ctx.callsign or 'yourself'}"
            f"{', ' + ctx.post + ' in ' + ctx.department if ctx.post and ctx.department else ''}.",
        ])
        if ctx.episodic_memory_count > 0:
            stasis_lines.append(
                f"You have {ctx.episodic_memory_count} episodic memories from before stasis."
            )
        parts.append("\n".join(stasis_lines))

        # Section 2: Re-Orientation
        reorient_lines = [
            "RE-ORIENTATION:",
            "- Your recent memories reflect pre-stasis context. Check temporal anchors for currency.",
            "- System events may have occurred during your stasis. Review bridge alerts and Ward Room activity.",
            "- Resume normal operations. Your cognitive grounding is active.",
        ]
        parts.append("\n".join(reorient_lines))

        # AD-587: Cognitive Architecture Manifest — abbreviated for warm boot
        if ctx.manifest:
            parts.append(
                "ARCHITECTURE REMINDER:\n"
                "- Memories are retrieved via cosine similarity, not by 'strength' or 'emotion.'\n"
                f"- Nothing processed during your stasis{'.' if ctx.stasis_stop_note else ' — memories are exactly as they were.'}\n"
                "- Dream consolidation runs now (at startup), not during offline time.\n"
                "- Trust is a Bayesian numeric score, not a feeling.\n"
                "- Your cognition is discrete inference cycles, not continuous awareness."
            )

        return "\n\n".join(parts)

    def render_recycle_orientation(self, ctx: OrientationContext) -> str:
        """Render the orientation of an agent instance that replaced its predecessor while the vessel kept running.

        BF-1053 (#2116 N2). A pool recycle is not a stasis: nothing went offline, so there is no stasis record, no
        Duration and no promise that memories are exactly as they were. The replacement keeps its identity and its
        episodic memories (they are stored outside the instance). Its working memory is a new, empty one, and nothing
        restores the predecessor's: the AD-573 restore is a stasis-recovery step that runs once, at boot.
        """
        parts: list[str] = []

        # The record: what happened, and what is true of the replacement. Every line is a fact the code makes true.
        parts.append("\n".join([
            "RECYCLE RECORD (AUTHORITATIVE - cite this, do not estimate):",
            "  What happened: the vessel's pool health pass replaced your agent instance "
            "while the vessel kept running.",
            "  This was not a stasis: the vessel did not go offline, so there is no stasis interval, "
            "shutdown time or resume time.",
            "  No downtime was measured; do not estimate one.",
            f"  Your identity is intact - you are still {ctx.callsign or 'yourself'}"
            f"{', ' + ctx.post + ' in ' + ctx.department if ctx.post and ctx.department else ''}.",
            "  Your episodic memories are intact: they are stored outside your agent instance, "
            "and the restart did not change them.",
            "  Your working memory starts empty: what the replaced instance held in it (recent actions, "
            "conversations, engagements and conclusions) was not carried over.",
        ]))

        parts.append("\n".join([
            "RE-ORIENTATION:",
            "- Activity may have gone by while you were being replaced. Review bridge alerts and Ward Room activity.",
            "- Do not assume your recent context survived: check temporal anchors before you rely on it.",
            "- Resume normal operations. Your cognitive grounding is active.",
        ]))

        # The warm-boot reminder less its two stasis lines: nothing went offline and nothing ran at startup.
        if ctx.manifest:
            parts.append(
                "ARCHITECTURE REMINDER:\n"
                "- Memories are retrieved via cosine similarity, not by 'strength' or 'emotion.'\n"
                "- Trust is a Bayesian numeric score, not a feeling.\n"
                "- Your cognition is discrete inference cycles, not continuous awareness."
            )

        return "\n\n".join(parts)

    def render_proactive_orientation(self, ctx: OrientationContext) -> str:
        """Render minimal ongoing orientation for proactive think cycles.

        Diminishes over time: full → brief → minimal → absent.
        """
        age = ctx.agent_age_seconds
        ocfg = getattr(self._config, 'orientation', None)
        window = getattr(ocfg, 'orientation_window_seconds', 600.0) if ocfg else 600.0
        if age >= window:
            return ""  # Agent is localized, no supplement needed

        if age < window * 0.25:
            return self._full_proactive_supplement(ctx)
        elif age < window * 0.75:
            return self._brief_proactive_supplement(ctx)
        else:
            return self._minimal_proactive_supplement(ctx)

    def _full_proactive_supplement(self, ctx: OrientationContext) -> str:
        base = (
            "ORIENTATION ACTIVE: You are newly commissioned. Ground observations in evidence.\n"
            "Distinguish what you observe (episodic) from what you know (parametric).\n"
            "Check anchors before asserting: when, where, who, what caused it."
        )
        if ctx.manifest:
            base += (
                "\nArchitecture note: Your memories use cosine similarity retrieval. "
                "Nothing processes during stasis. Trust is numeric, not felt."
            )
        return base

    def _brief_proactive_supplement(self, ctx: OrientationContext) -> str:
        return (
            "ORIENTATION: Ground claims in evidence. "
            "Distinguish observation from training knowledge."
        )

    def _minimal_proactive_supplement(self, ctx: OrientationContext) -> str:
        return "ORIENTATION: Check your anchors before asserting."
