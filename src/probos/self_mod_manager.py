"""AD-515: Self-modification manager extracted from ProbOSRuntime.

Handles hot-reload of patched agents and skills, designed agent lifecycle,
and execution context formatting for the self-mod pipeline.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any

from probos.substrate.identity import generate_pool_ids

if TYPE_CHECKING:
    from probos.cognitive.decomposer import IntentDecomposer
    from probos.cognitive.feedback import FeedbackEngine
    from probos.cognitive.llm_client import BaseLLMClient
    from probos.cognitive.self_mod import SelfModificationPipeline
    from probos.config import SystemConfig
    from probos.consensus.trust import TrustNetwork
    from probos.knowledge.semantic import SemanticKnowledgeLayer
    from probos.knowledge.store import KnowledgeStore
    from probos.mesh.capability import CapabilityRegistry
    from probos.mesh.intent import IntentBus
    from probos.runtime import ProbOSRuntime
    from probos.substrate.pool import ResourcePool
    from probos.substrate.registry import AgentRegistry
    from probos.substrate.spawner import AgentSpawner

logger = logging.getLogger(__name__)


class SelfModManager:
    """Manages self-modification hot-reload and designed agent lifecycle."""

    def __init__(
        self,
        *,
        self_mod_pipeline: SelfModificationPipeline,
        knowledge_store: KnowledgeStore | None,
        trust_network: TrustNetwork,
        intent_bus: IntentBus,
        capability_registry: CapabilityRegistry,
        registry: AgentRegistry,
        pools: dict[str, ResourcePool],
        spawner: AgentSpawner,
        decomposer: IntentDecomposer,
        feedback_engine: FeedbackEngine | None,
        llm_client: BaseLLMClient | None,
        event_emitter: Callable,
        config: SystemConfig,
        semantic_layer: SemanticKnowledgeLayer | None,
        collect_intent_descriptors_fn: Callable,
        process_natural_language_fn: Callable[..., Awaitable],
        add_skill_to_agents_fn: Callable[..., Awaitable],
        register_agent_type_fn: Callable,
        unregister_agent_type_fn: Callable,
        create_pool_fn: Callable,
        runtime: ProbOSRuntime | None = None,
    ) -> None:
        self._self_mod_pipeline = self_mod_pipeline
        self._knowledge_store = knowledge_store
        self._trust_network = trust_network
        self._intent_bus = intent_bus
        self._capability_registry = capability_registry
        self._registry = registry
        self._pools = pools
        self._spawner = spawner
        self._decomposer = decomposer
        self._feedback_engine = feedback_engine
        self._llm_client = llm_client
        self._event_emitter = event_emitter
        self._config = config
        self._semantic_layer = semantic_layer
        self._collect_intent_descriptors_fn = collect_intent_descriptors_fn
        self._process_natural_language_fn = process_natural_language_fn
        self._add_skill_to_agents_fn = add_skill_to_agents_fn
        self._register_agent_type_fn = register_agent_type_fn
        self._unregister_agent_type_fn = unregister_agent_type_fn
        self._create_pool_fn = create_pool_fn
        self._runtime = runtime

        # These are set by runtime since they reference runtime state
        self._last_execution: dict[str, Any] | None = None
        self._last_execution_text: str | None = None
        # BF-1036: how many apply_correction retries are running; the runtime does not look
        # for a correction while any runs. A count, not a flag: two corrections' retries can
        # overlap, and the first to end must not lift the guard for the other (round 2).
        self._retrying_corrections = 0

    async def apply_correction(
        self,
        correction: Any,
        patch_result: Any,
        original_record: Any,
    ) -> Any:
        """Hot-reload a patched self-mod'd agent into the runtime."""
        from probos.cognitive.agent_patcher import CorrectionResult
        from probos.cognitive.self_mod import approval_refusal

        strategy = original_record.strategy
        agent_type = original_record.agent_type
        # BF-1036: the request to retry, read before the first await. Both callers set it just
        # before this call; another correction's caller can set it again while this one awaits
        # its attach or its store (round 2).
        original_text = self._last_execution_text

        try:
            if strategy == "skill":
                await self._apply_skill_correction(
                    correction, patch_result, original_record,
                )
            else:
                await self._apply_agent_correction(
                    correction, patch_result, original_record,
                )
        except Exception as exc:
            logger.warning("apply_correction failed: %s", exc)
            return CorrectionResult(
                success=False,
                agent_type=agent_type,
                strategy=strategy,
                changes_description=f"Hot-reload failed: {exc}",
            )

        # Update the record
        original_record.source_code = patch_result.patched_source
        original_record.status = "patched"

        # Refresh decomposer descriptors
        if self._decomposer:
            try:
                descriptors = self._collect_intent_descriptors_fn()
                self._decomposer.refresh_descriptors(descriptors)
            except Exception:
                logger.warning("Failed to refresh decomposer descriptors — self-modified agent may not be routable", exc_info=True)

        # Persist an agent to the knowledge store. A skill is not an agent: its attach already
        # stored it under skills/ and wrote its Oracle record (BF-1036).
        if strategy != "skill":
            if self._knowledge_store:
                try:
                    await self._knowledge_store.store_agent(
                        original_record, patch_result.patched_source,
                    )
                except Exception:
                    logger.warning("Failed to persist patched agent — may be lost on restart", exc_info=True)
            # AD-686b: route through Oracle write-path
            oracle = getattr(self._runtime, "oracle", None) or getattr(self._runtime, "_oracle_service", None)
            if oracle is not None:
                await oracle.write_semantic(
                    "agent",
                    agent_type=original_record.agent_type,
                    intent_name=original_record.intent_name,
                    description=original_record.intent_name,
                    strategy=original_record.strategy,
                    source_snippet=patch_result.patched_source[:200] if patch_result.patched_source else "",
                )

        # Auto-retry the original request
        retry_result = None
        retried = False
        if original_text:
            # BF-1036: the last statement before the try, so every exit (return, raise,
            # cancellation) lowers the count exactly once in the finally.
            self._retrying_corrections += 1
            try:
                retried = True
                retry_result = await self._process_natural_language_fn(
                    original_text, on_event=None,
                )
            except Exception as exc:
                retry_result = {"error": str(exc)}
            finally:
                self._retrying_corrections -= 1

        # Record correction feedback (AD-234)
        retry_success = bool(
            retried and retry_result and not retry_result.get("error")
            and approval_refusal(retry_result) is None  # BF-877: a retry refused for want of approval did not succeed
        )
        if self._feedback_engine:
            try:
                await self._feedback_engine.apply_correction_feedback(
                    original_text=original_text or "",
                    correction=correction,
                    patch_result=patch_result,
                    retry_success=retry_success,
                )
            except Exception:
                logger.debug("Feedback recording failed", exc_info=True)

        return CorrectionResult(
            success=True,
            agent_type=agent_type,
            strategy=strategy,
            changes_description=patch_result.changes_description,
            retried=retried,
            retry_result=retry_result,
        )

    async def _apply_agent_correction(
        self,
        correction: Any,
        patch_result: Any,
        record: Any,
    ) -> None:
        """Hot-swap a patched agent class into the runtime."""
        agent_type = record.agent_type
        pool_name = f"designed_{agent_type}"
        new_class = patch_result.agent_class

        if new_class is None:
            raise ValueError("PatchResult has no agent_class")

        # Register the new class template
        if self._spawner and hasattr(self._spawner, "_templates"):
            self._spawner._templates[agent_type] = new_class

        # Re-create pool agents with the new class
        pool = self._pools.get(pool_name)
        if pool:
            for agent in list(pool.healthy_agents):
                aid = agent.id if hasattr(agent, "id") else str(agent)
                try:
                    new_agent = new_class(
                        pool=pool_name,
                        llm_client=self._llm_client,
                    )
                    new_agent._id = aid  # preserve agent identity
                    self._registry.register(new_agent)
                    self._intent_bus.subscribe(
                        aid, new_agent.handle_intent,
                        intent_names=[d.name for d in getattr(new_agent, "intent_descriptors", [])] or None,
                        latency_class=new_agent.handler_latency_class,
                    )
                    if hasattr(new_agent, "capabilities") and new_agent.capabilities:
                        self._capability_registry.register(aid, new_agent.capabilities)
                except Exception as exc:
                    logger.warning("Failed to replace agent %s: %s", aid, exc)

    async def _apply_skill_correction(
        self,
        correction: Any,
        patch_result: Any,
        record: Any,
    ) -> None:
        """Attach a patched skill where the designed skill was attached (BF-1036).

        The skill keeps the descriptor the intent already has, so the decomposer keeps its
        description and params; with none found, the correction's explanation describes it.
        The attach is awaited: an exception from it reaches ``apply_correction``, which
        reports the failure and leaves the record as it was.
        """
        from probos.types import IntentDescriptor, Skill

        intent_name = correction.target_intent or record.intent_name
        handler = patch_result.handler

        if handler is None:
            raise ValueError("PatchResult has no handler")
        if self._add_skill_to_agents_fn is None:
            raise ValueError("no skill attach function is wired")

        descriptor = next(
            (d for d in self._collect_intent_descriptors_fn() if d.name == intent_name),
            None,
        )
        if descriptor is None:
            descriptor = IntentDescriptor(
                name=intent_name,
                description=correction.explanation or record.intent_name,
            )

        new_skill = Skill(
            name=intent_name,
            descriptor=descriptor,
            source_code=patch_result.patched_source,
            handler=handler,
            created_at=time.time(),
            origin="patched",
        )

        # The design attached the skill with target_agent_type=record.agent_type (cognitive/self_mod.py).
        await self._add_skill_to_agents_fn(new_skill, target_agent_type=record.agent_type)

    def find_designed_record(self, agent_type: str, intent_name: str = "") -> Any:
        """Find the most recent active or patched DesignedAgentRecord a correction names.

        An agent record is found by its agent type. A skill record is found by its intent
        (BF-1036): skills share the agent type they were attached to, and a correction names
        the intent it saw run, so a skill is never matched by agent type alone.
        """
        if not self._self_mod_pipeline:
            return None
        records = self._self_mod_pipeline._records
        # Search in reverse (most recent first)
        for record in reversed(records):
            if record.status not in ("active", "patched"):
                continue
            if record.strategy == "skill":
                if intent_name and record.intent_name == intent_name:
                    return record
            elif record.agent_type == agent_type:
                return record
        return None

    @property
    def retrying_correction(self) -> bool:
        """True while any ``apply_correction`` re-runs its corrected request (BF-1036)."""
        return self._retrying_corrections > 0

    def was_last_execution_successful(self, execution: dict[str, Any] | None = None) -> bool:
        """Check whether an execution had any failed nodes.

        *execution* is the one to judge; without it, the manager's own copy. BF-1036: that
        copy is synced only before a correction is applied, so the correction detector's two
        callers pass the execution they show the detector.
        """
        execution = self._last_execution if execution is None else execution
        if not execution:
            return False
        dag = execution.get("dag")
        if dag is None:
            return True  # No DAG info — assume success
        nodes = getattr(dag, "nodes", [])
        if not nodes:
            return True
        return all(
            getattr(n, "status", "completed") == "completed"
            for n in nodes
        )

    def format_execution_context(self) -> str:
        """Format last execution results as context for AgentDesigner (AD-235)."""
        if not self._last_execution:
            return ""

        parts: list[str] = []
        original_text = self._last_execution_text or ""
        if original_text:
            parts.append(f"Prior user request: {original_text!r}")

        dag = self._last_execution.get("dag")
        if dag is not None:
            nodes = getattr(dag, "nodes", [])
            for node in nodes:
                intent = getattr(node, "intent", "?")
                status = getattr(node, "status", "?")
                params = getattr(node, "params", {})
                result = getattr(node, "result", None)
                result_summary = ""
                if isinstance(result, dict):
                    for k in ("output", "result", "agent_id"):
                        v = result.get(k)
                        if v is not None:
                            val = str(v)
                            if len(val) > 200:
                                val = val[:200] + "..."
                            result_summary += f", {k}={val!r}"
                parts.append(
                    f"  [intent: {intent}, params: {params}, status: {status}{result_summary}]"
                )

        return "\n".join(parts) if parts else ""

    async def register_designed_agent(self, agent_class: type) -> None:
        """Register a self-designed agent class. Wraps register_agent_type()."""
        agent_type = getattr(agent_class, "agent_type", "unknown")
        self._register_agent_type_fn(agent_type, agent_class)

    async def unregister_designed_agent(self, agent_type: str) -> None:
        """Rollback registration of a self-designed agent type (AD-368)."""
        self._unregister_agent_type_fn(agent_type)

    async def create_designed_pool(self, agent_type: str, pool_name: str, size: int = 1) -> None:
        """Create a pool for a self-designed agent type, its members born probationary.

        BF-879: the pool carries the probationary prior, so a member it spawns later
        on a refill or a surge starts there too. Written after the pool is created it
        would be too late: AD-640 has by then given each member a record at the crew
        prior, and ``create_with_prior`` never overwrites one.
        """
        ids = generate_pool_ids(agent_type, pool_name, size)
        await self._create_pool_fn(
            pool_name, agent_type, target_size=size,
            agent_ids=ids, llm_client=self._llm_client, runtime=self._runtime,
            trust_prior=self._probationary_prior(),
        )

    async def set_probationary_trust(self, pool_name: str) -> None:
        """Give each member of a designed pool that has no trust record the probationary prior.

        BF-879: ``healthy_agents`` holds agent ids. A member that already has a record
        keeps it, because ``create_with_prior`` never overwrites one.
        """
        pool = self._pools.get(pool_name)
        if not pool:
            return
        alpha, beta = self._probationary_prior()
        for agent_id in pool.healthy_agents:
            self._trust_network.create_with_prior(agent_id, alpha=alpha, beta=beta)

    def _probationary_prior(self) -> tuple[float, float]:
        """The configured Beta(alpha, beta) prior a self-designed agent starts at."""
        return (
            self._config.self_mod.probationary_alpha,
            self._config.self_mod.probationary_beta,
        )
