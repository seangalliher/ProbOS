"""Real-time execution display — spinners, live progress, debug output.

The ``ExecutionRenderer`` orchestrates the cognitive pipeline stages itself
(working memory assembly, decompose, execute, record results) so it can
insert different Rich display modes (spinner vs Live) between stages.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any, TYPE_CHECKING

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from probos.cognitive.decomposer import is_capability_gap
from probos.cognitive.strategy import StrategyOption, StrategyRecommender
from probos.events import EventType
from probos.experience.panels import render_dag_result
from probos.types import TaskDAG, TaskNode

if TYPE_CHECKING:
    from probos.runtime import ProbOSRuntime

logger = logging.getLogger(__name__)

# Status icons
_ICON_PENDING = "[dim]\u2022[/dim]"        # dimmed bullet
_ICON_RUNNING = "[bold blue]\u25b6[/bold blue]"  # play triangle
_ICON_DONE = "[green]\u2713[/green]"        # check
_ICON_FAIL = "[red]\u2717[/red]"            # cross


class ExecutionRenderer:
    """Real-time visual feedback during NL -> DAG -> execution pipeline."""

    def __init__(
        self,
        console: Console,
        runtime: ProbOSRuntime,
        debug: bool = False,
    ) -> None:
        self.console = console
        self.runtime = runtime
        self.debug = debug
        self._current_dag: TaskDAG | None = None
        self._node_statuses: dict[str, str] = {}
        self._status = None

        # Wire pre-user hook so Tier 3 escalation stops Live before prompting
        if hasattr(runtime, 'escalation_manager') and runtime.escalation_manager:
            runtime.escalation_manager.set_pre_user_hook(self._stop_live_for_user)

    def _stop_live_for_user(self) -> None:
        """Stop the spinner so the user can interact with the escalation prompt."""
        if self._status is not None:
            self._status.stop()
            self._status = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def process_with_feedback(self, text: str) -> dict[str, Any]:
        """Process NL input with real-time visual feedback.

        Returns the same dict as ``runtime.process_natural_language()``.
        """
        self.console.print(f"\n[bold]> {text}[/bold]")
        t_start = time.monotonic()

        # Snapshot previous execution for introspection (AD-34 duplication)
        self.runtime._previous_execution = self.runtime._last_execution

        # Update attention focus with current request
        self.runtime.attention.update_focus(intent=text, context=text)

        # Phase 1: Decompose with spinner
        with self.console.status(
            "[bold blue]Decomposing intent...[/bold blue]",
            spinner="dots",
        ):
            context = self.runtime.working_memory.assemble(
                registry=self.runtime.registry,
                trust_network=self.runtime.trust_network,
                hebbian_router=self.runtime.hebbian_router,
                capability_list=self._get_capability_list(),
            )
            # Recall similar past episodes if episodic memory is available
            similar_episodes = None
            if self.runtime.episodic_memory:
                try:
                    similar_episodes = await self.runtime.episodic_memory.recall(text, k=3)
                except Exception as e:
                    logger.warning("Episode recall failed: %s", e)

            # Sync pre-warm intents from dreaming engine to decomposer
            if self.runtime.dream_scheduler and self.runtime.dream_scheduler.last_dream_report:
                self.runtime.decomposer.pre_warm_intents = (
                    self.runtime.dream_scheduler.engine.pre_warm_intents
                )

            dag = await self.runtime.decomposer.decompose(
                text, context=context, similar_episodes=similar_episodes or None,
            )

        if self.debug:
            raw = self.runtime.decomposer.last_raw_response
            tier = self.runtime.decomposer.last_tier or "?"
            model = self.runtime.decomposer.last_model or "?"
            self.console.print(Panel(
                raw or "[dim]<empty>[/dim]",
                title=f"DEBUG: Raw LLM Response  [bold]{tier}[/bold] / {model}",
                style="dim",
            ))

        if not dag.nodes:
            # If the decomposer returned a genuine conversational response
            # (greeting, help text, etc.), show it and skip self-mod.
            # But if the response indicates a *capability gap* ("I don't
            # have X"), still let self-mod try to create the agent.
            is_gap = dag.capability_gap or (dag.response and is_capability_gap(dag.response))
            if dag.response and not is_gap:
                self.console.print(f"[cyan]{dag.response}[/cyan]")
                return self._empty_result(text, dag)

            # Show the capability-gap response before self-mod kicks in
            if dag.response:
                self.console.print(f"[dim]{dag.response}[/dim]")

            # Self-modification: try to design an agent for this unhandled intent
            if self.runtime.self_mod_pipeline:
                with self.console.status(
                    "[bold yellow]Analyzing unhandled request...[/bold yellow]",
                    spinner="dots",
                ):
                    intent_meta = await self.runtime._extract_unhandled_intent(text)
                if intent_meta:
                    # Check if this intent already exists (LLM extracted
                    # an existing capability the decomposer didn't route to)
                    existing_names = {
                        d.name for d in self.runtime._collect_intent_descriptors()
                    }
                    if intent_meta["name"] in existing_names:
                        actual = intent_meta.get(
                            "actual_values", intent_meta.get("parameters", {})
                        )
                        dag = TaskDAG(
                            nodes=[TaskNode(
                                id="t1",
                                intent=intent_meta["name"],
                                params=actual,
                                use_consensus=intent_meta.get(
                                    "requires_consensus", False
                                ),
                            )],
                            source_text=text,
                            reflect=True,
                        )
                        intent_meta = None  # skip self-mod flow below

                if intent_meta:
                    # AD-1194: under the unified ladder the gap is filed -- or joins its
                    # pending card -- BEFORE the proposal is shown, so the answer below
                    # is the Captain's decision on a recorded request that carries the
                    # ladder's discovery evidence. A-2: what is shown, and designed, is
                    # the design that request records; a sighting that joined an
                    # earlier card shows that card's design, not its own.
                    from probos.cognitive import nl_gap_triage
                    from probos.cognitive.capability_triage import unified_ladder_enabled

                    ladder_request = None
                    ladder_on = unified_ladder_enabled(getattr(self.runtime, "config", None))
                    if ladder_on:
                        ladder_request = await nl_gap_triage.file_nl_gap(
                            self.runtime, intent_meta,
                        )
                    shown = (
                        nl_gap_triage.recorded_design(ladder_request)
                        if ladder_request is not None else {
                            "intent_name": intent_meta["name"],
                            "intent_description": intent_meta["description"],
                            "parameters": intent_meta.get("parameters", {}),
                        }
                    )

                    # Phase A: Strategy proposal
                    recommender = StrategyRecommender(
                        intent_descriptors=self.runtime._collect_intent_descriptors(),
                        llm_equipped_types=self.runtime._get_llm_equipped_types()
                        if hasattr(self.runtime, "_get_llm_equipped_types")
                        else set(),
                        agent_classes=self.runtime._get_agent_classes()
                        if hasattr(self.runtime, "_get_agent_classes")
                        else None,
                    )
                    proposal = recommender.propose(
                        intent_name=shown["intent_name"],
                        intent_description=shown["intent_description"],
                        parameters=shown["parameters"],
                    )
                    # AD-1194 A-3: under the ladder the gap is a build request, and every
                    # surface fulfils one by designing a new agent with the consensus
                    # requirement its committed approval records. A skill is attached to an
                    # existing agent by ``handle_add_skill`` and carries no consensus
                    # requirement -- and a sighting that requires consensus can arrive after
                    # the decision, filing a new request (R13) -- so under the ladder the
                    # shell offers no skill. The recommender always proposes a new agent.
                    # BF-877 (R11): with the ladder off a skill still drops a consensus
                    # requirement the gap carries, so such a gap is offered no skill.
                    consensus_gap = bool(intent_meta.get("requires_consensus", False))
                    skill_withdrawn = (ladder_on or consensus_gap) and any(
                        opt.strategy == "add_skill" for opt in proposal.options
                    )
                    if skill_withdrawn:
                        proposal.options = [
                            opt for opt in proposal.options if opt.strategy != "add_skill"
                        ]

                    # Display strategy options
                    self.console.print(
                        "\n[yellow bold]\U0001f527 Self-Modification Proposal:[/yellow bold]"
                    )
                    self.console.print(
                        f"  [bold]Unhandled intent:[/bold] [cyan]{shown['intent_name']}[/cyan]"
                    )
                    self.console.print(
                        f"  [bold]Purpose:[/bold] {shown['intent_description']}"
                    )
                    self.console.print()
                    if skill_withdrawn and not ladder_on:
                        self.console.print(
                            "  [dim]A skill is not offered: this intent requires consensus, "
                            "which a skill does not carry, so it is designed as a new "
                            "agent.[/dim]"
                        )
                    elif skill_withdrawn:
                        self.console.print(
                            "  [dim]A skill is not offered: an approved build request is "
                            "designed as a new agent, with any consensus requirement it "
                            "records.[/dim]"
                        )

                    if len(proposal.options) == 1:
                        # Single option — simpler prompt
                        opt = proposal.options[0]
                        self.console.print(
                            f"  [bold]Strategy:[/bold] {opt.label} "
                            f"(confidence: {opt.confidence})"
                        )
                        self.console.print(f"  [dim]{opt.reason}[/dim]")
                        prompt_text = "  Approve? [y/n]: "
                    else:
                        # Multiple options — numbered menu
                        for i, opt in enumerate(proposal.options, 1):
                            star = "\u2605 " if opt.is_recommended else "  "
                            self.console.print(
                                f"  [{i}] {star}{opt.label}  "
                                f"(confidence: {opt.confidence})"
                            )
                            if opt.target_agent_type and opt.target_agent_type != "skill_agent":
                                self.console.print(
                                    f"      Target: {opt.target_agent_type} (domain match)"
                                )
                            elif opt.target_agent_type:
                                self.console.print(
                                    f"      Target: {opt.target_agent_type} (has LLM access)"
                                )
                            self.console.print(f"      [dim]{opt.reason}[/dim]")
                        prompt_text = f"  Choose strategy [1-{len(proposal.options)}] or [n] to cancel: "

                    try:
                        resp = await asyncio.get_running_loop().run_in_executor(
                            None, lambda: input(prompt_text).strip().lower()
                        )
                    except (EOFError, KeyboardInterrupt, OSError):
                        resp = "n"

                    # Determine chosen strategy
                    chosen_option: StrategyOption | None = None
                    if len(proposal.options) == 1:
                        if resp in ("y", "yes"):
                            chosen_option = proposal.options[0]
                    elif resp.isdigit():
                        idx = int(resp) - 1
                        if 0 <= idx < len(proposal.options):
                            chosen_option = proposal.options[idx]

                    approved_request = None
                    if chosen_option is not None and ladder_request is not None:
                        approved_request = await nl_gap_triage.decide_nl_gap(
                            self.runtime, ladder_request, approve=True,
                            reason="Captain approved at the shell prompt",
                        )

                    if chosen_option is None:
                        self.console.print("[dim]Self-modification rejected by user.[/dim]")
                        if ladder_request is not None:
                            await nl_gap_triage.decide_nl_gap(
                                self.runtime, ladder_request, approve=False,
                                reason="Captain declined at the shell prompt",
                            )
                    elif ladder_on and approved_request is None:
                        # AD-1194 A-1: under the ladder a design follows a recorded
                        # approval, and this one could not be recorded.
                        self.console.print(
                            "[yellow]Not designed: the gap's build request could not be "
                            "recorded as approved.[/yellow]"
                        )
                    else:
                        # A-2: design what the approval committed -- the recorded design
                        # and its consensus requirement, never weaker than the sighting's.
                        design = (
                            nl_gap_triage.recorded_design(approved_request)
                            if approved_request is not None else dict(shown)
                        )
                        requires_consensus = design.pop("requires_consensus", False) or intent_meta.get(
                            "requires_consensus", False
                        )
                        # Phase B: Execute chosen strategy
                        # BF-877: the Captain's choice at this prompt is the approval, so the design
                        # is pre-approved rather than the pipeline's callback being switched off.
                        if chosen_option.strategy == "add_skill" and hasattr(
                            self.runtime.self_mod_pipeline, "handle_add_skill"
                        ):
                            self._status = self.console.status(
                                "[bold yellow]Designing skill...[/bold yellow]",
                                spinner="dots",
                            )
                            self._status.start()
                            try:
                                record = await self.runtime.self_mod_pipeline.handle_add_skill(
                                    intent_name=design["intent_name"],
                                    intent_description=design["intent_description"],
                                    parameters=design["parameters"],
                                    target_agent_type=chosen_option.target_agent_type or "skill_agent",
                                )
                            finally:
                                if self._status is not None:
                                    self._status.stop()
                                    self._status = None
                        else:
                            self._status = self.console.status(
                                "[bold yellow]Designing agent...[/bold yellow]",
                                spinner="dots",
                            )
                            self._status.start()
                            try:
                                record = await self.runtime.self_mod_pipeline.handle_unhandled_intent(
                                    **design, requires_consensus=requires_consensus, pre_approved=True,
                                )
                            finally:
                                if self._status is not None:
                                    self._status.stop()
                                    self._status = None

                        if record and record.status == "active":
                            if approved_request is not None:
                                await nl_gap_triage.fulfil_nl_gap(self.runtime, approved_request)
                            strategy_label = "Skill" if chosen_option.strategy == "add_skill" else "Agent"
                            self.console.print(
                                f"  [green bold]\u2713 {strategy_label} '{record.agent_type}' "
                                f"designed and registered[/green bold]"
                            )
                            # Phase C: Execute directly with the new intent
                            actual = intent_meta.get("actual_values", intent_meta.get("parameters", {}))
                            dag = TaskDAG(
                                nodes=[TaskNode(
                                    id="t1",
                                    intent=intent_meta["name"],
                                    params=actual,
                                    use_consensus=requires_consensus,
                                )],
                                source_text=text,
                                reflect=True,
                            )
                        elif record:
                            self.console.print(
                                f"  [yellow]\u2717 Design failed: "
                                f"{record.status.replace('_', ' ')}[/yellow]"
                            )
                        else:
                            self.console.print(
                                "  [yellow]\u2717 Agent design failed.[/yellow]"
                            )

        if not dag.nodes:
            self.console.print("[yellow]No actionable intents recognized.[/yellow]")
            return self._empty_result(text, dag)

        if self.debug:
            # Show DAG plan only in debug mode (Live table shows same info)
            self._render_dag_plan(dag)

        if self.debug:
            self._render_debug_dag(dag)

        # Phase 2: Execute with Live display
        self._current_dag = dag
        self._node_statuses = {n.id: "pending" for n in dag.nodes}

        # Record intents in working memory
        for node in dag.nodes:
            self.runtime.working_memory.record_intent(node.intent, node.params)

        node_count = len(dag.nodes)
        self._status = self.console.status(
            f"[bold blue]Executing {node_count} task(s)...[/bold blue]",
            spinner="dots",
        )
        self._status.start()
        try:
            execution_result = await self.runtime.dag_executor.execute(
                dag, on_event=self._on_execution_event
            )
        finally:
            if self._status is not None:
                self._status.stop()
                self._status = None
        # Print final table with completed statuses
        self.console.print(self._build_progress_table())

        # Record results in working memory
        for node in dag.nodes:
            node_result = execution_result["results"].get(node.id, {})
            success = node.status == "completed"
            self.runtime.working_memory.record_result(
                intent=node.intent,
                success=success,
                result_count=1,
                detail=str(node_result)[:200],
            )

        execution_result["input"] = text

        # Force reflect for intents whose descriptors say requires_reflect
        # (the LLM often ignores the reflect rule).  This covers both
        # built-in agents (run_command, introspect, etc.) and designed ones.
        if not dag.reflect and dag.nodes:
            reflect_intents: set[str] = set()
            # Built-in intent descriptors
            for desc in self.runtime._collect_intent_descriptors():
                if desc.requires_reflect:
                    reflect_intents.add(desc.name)
            # Designed agent intents
            if self.runtime.self_mod_pipeline:
                for r in self.runtime.self_mod_pipeline._records:
                    if r.status == "active":
                        reflect_intents.add(r.intent_name)
            if any(n.intent in reflect_intents for n in dag.nodes):
                dag.reflect = True

        # Phase 3: Reflect (if requested by the decomposer)
        if dag.reflect and dag.nodes:
            with self.console.status(
                "[bold blue]Reflecting on results...[/bold blue]",
                spinner="dots",
            ):
                try:
                    reflect_timeout = self.runtime.config.cognitive.decomposition_timeout_seconds
                    reflection = await asyncio.wait_for(
                        self.runtime.decomposer.reflect(
                            text, execution_result
                        ),
                        timeout=reflect_timeout,
                    )
                    execution_result["reflection"] = reflection
                except Exception:
                    logger.debug("Renderer fallback", exc_info=True)
                    execution_result["reflection"] = (
                        "(Reflection unavailable — results shown above)"
                    )

        # Store episode in episodic memory (fire-and-forget)
        if self.runtime.episodic_memory and dag.nodes:
            try:
                t_end = time.monotonic()
                # AD-1360 S2b (#1828): the shell request's own id (the cycle's when one reached it), bound while the
                # episode is built; the dream adapter's builder and the inline episode read it.
                from probos.cycle_trace import current_cycle_id, entry_scope
                with entry_scope(getattr(self.runtime, "cycle_registry", None), kind="nl_request"):
                    if self.runtime.dream_adapter:
                        self.runtime.dream_adapter._last_shapley_values = getattr(self.runtime, '_last_shapley_values', {})
                        episode = self.runtime.dream_adapter.build_episode(
                            text, execution_result, t_start, t_end,
                        )
                    else:
                        from probos.types import AnchorFrame, Episode
                        episode = Episode(
                            timestamp=time.time(),
                            user_input=text,
                            dag_summary={},
                            outcomes=[],
                            agent_ids=[],
                            duration_ms=(t_end - t_start) * 1000,
                            source="direct",
                            correlation_id=current_cycle_id(),
                            anchors=AnchorFrame(channel="dag", trigger_type="dag_execution"),
                        )
                await self.runtime.episodic_memory.store(episode)
            except Exception as e:
                logger.warning("Episode storage failed: %s: %s", type(e).__name__, e)

        # Store successful workflows in cache
        if self.runtime.workflow_cache and dag.nodes:
            all_success = all(n.status == "completed" for n in dag.nodes)
            if all_success:
                self.runtime.workflow_cache.store(text, dag)

        # Phase 4: Show results
        self.console.print(render_dag_result(execution_result, debug=self.debug))

        if self.debug:
            self._render_debug_results(execution_result)

        # Store execution result for introspection (AD-34 duplication)
        self.runtime._last_execution = execution_result
        # BF-1036: and the request it ran, which /correct shows the correction detector and
        # retries; the runtime's own path sets both (ProbOSRuntime.process_natural_language).
        self.runtime._last_execution_text = text

        return execution_result

    # ------------------------------------------------------------------
    # Event callback
    # ------------------------------------------------------------------

    async def _on_execution_event(
        self, event: str, data: dict[str, Any]
    ) -> None:
        """Handle execution events and update the Live display."""
        node = data.get("node")
        if not node:
            return

        if event == EventType.NODE_START:
            self._node_statuses[node.id] = "running"
        elif event == EventType.NODE_COMPLETE:
            self._node_statuses[node.id] = "completed"
        elif event == EventType.NODE_FAILED:
            self._node_statuses[node.id] = "failed"
        elif event == EventType.ESCALATION_START:
            self._node_statuses[node.id] = "escalating"
        elif event == EventType.ESCALATION_RESOLVED:
            self._node_statuses[node.id] = "completed"
        elif event == EventType.ESCALATION_EXHAUSTED:
            self._node_statuses[node.id] = "failed"
        elif event == "scale_up":
            pass  # Logged by scaler; no node status change needed
        elif event == "scale_down":
            pass  # Logged by scaler; no node status change needed
        elif event == "federation_forward":
            pass  # Logged by bridge; no node status change needed
        elif event == "federation_receive":
            pass  # Logged by bridge; no node status change needed
        elif event == "self_mod_design":
            pass  # Logged by pipeline
        elif event == "self_mod_success":
            pass  # Logged by pipeline
        elif event == "self_mod_failure":
            pass  # Logged by pipeline



    # ------------------------------------------------------------------
    # Display builders
    # ------------------------------------------------------------------

    def _build_progress_table(self) -> Table:
        """Build a progress table showing each DAG node's status."""
        node_count = len(self._current_dag.nodes) if self._current_dag else 0
        table = Table(show_header=True, show_lines=False, title=f"Executing {node_count} task(s)")
        table.add_column("Node", width=6)
        table.add_column("Intent")
        table.add_column("Params", max_width=40)
        table.add_column("Status")
        table.add_column("Dependencies")

        if self._current_dag is None:
            return table

        for node in self._current_dag.nodes:
            status = self._node_statuses.get(node.id, "pending")
            if status == "pending":
                icon = _ICON_PENDING
                label = "[dim]pending[/dim]"
            elif status == "running":
                icon = _ICON_RUNNING
                label = "[bold blue]running[/bold blue]"
            elif status == "escalating":
                icon = _ICON_RUNNING
                label = "[bold yellow]escalating[/bold yellow]"
            elif status == "completed":
                icon = _ICON_DONE
                label = "[green]done[/green]"
            else:
                icon = _ICON_FAIL
                label = "[red]FAILED[/red]"

            params_str = " ".join(f"{k}={v}" for k, v in node.params.items()) if node.params else "-"
            deps = ", ".join(node.depends_on) if node.depends_on else "-"
            table.add_row(node.id, node.intent, f"[dim]{params_str}[/dim]", f"{icon} {label}", deps)

        return table

    def _render_dag_plan(self, dag: TaskDAG) -> None:
        """Print the DAG structure before execution."""
        self.console.print(f"  [bold]Plan: {len(dag.nodes)} task(s)[/bold]")
        for node in dag.nodes:
            params_str = " ".join(f"{k}={v}" for k, v in node.params.items())
            consensus = " [yellow](consensus)[/yellow]" if node.use_consensus else ""
            deps = f" [dim]depends: {', '.join(node.depends_on)}[/dim]" if node.depends_on else ""
            self.console.print(f"    {node.id}: {node.intent} ({params_str}){consensus}{deps}")

    def _render_final_results(self, result: dict[str, Any]) -> None:
        """Print the final summary after DAG execution."""
        self.console.print(render_dag_result(result, debug=False))

    def _render_debug_dag(self, dag: TaskDAG) -> None:
        """Debug mode: print raw TaskDAG as formatted JSON."""
        dag_data = {
            "id": dag.id,
            "source_text": dag.source_text,
            "nodes": [
                {
                    "id": n.id,
                    "intent": n.intent,
                    "params": n.params,
                    "depends_on": n.depends_on,
                    "use_consensus": n.use_consensus,
                }
                for n in dag.nodes
            ],
        }
        self.console.print(Panel(
            json.dumps(dag_data, indent=2, default=str),
            title="DEBUG: TaskDAG",
            style="dim",
        ))

    def _render_debug_results(self, result: dict[str, Any]) -> None:
        """Debug mode: print individual agent responses and details."""
        lines: list[str] = []
        dag = result.get("dag")
        results = result.get("results", {})

        if dag and hasattr(dag, "nodes"):
            for node in dag.nodes:
                lines.append(f"[bold]Node {node.id}: {node.intent}[/bold]")

                node_res = results.get(node.id, {})
                if isinstance(node_res, dict):
                    # Show individual agent results
                    if "results" in node_res:
                        for ir in node_res["results"]:
                            if hasattr(ir, "agent_id"):
                                lines.append(
                                    f"  Agent {ir.agent_id[:8]}: "
                                    f"success={ir.success} "
                                    f"confidence={ir.confidence:.2f}"
                                )
                                if ir.result:
                                    preview = str(ir.result)[:120]
                                    lines.append(f"    result: {preview}")

                    # Show consensus details
                    if "consensus" in node_res:
                        c = node_res["consensus"]
                        if hasattr(c, "outcome"):
                            lines.append(
                                f"  Consensus: {c.outcome.value} "
                                f"(approval={c.approval_ratio:.2f})"
                            )
                    if "verifications" in node_res:
                        for v in node_res["verifications"]:
                            if hasattr(v, "verifier_id"):
                                lines.append(
                                    f"  Verification: "
                                    f"{v.verifier_id[:8]} -> {v.target_agent_id[:8]} "
                                    f"verified={v.verified}"
                                )
                else:
                    lines.append(f"  {str(node_res)[:200]}")

                lines.append("")

        if lines:
            self.console.print(Panel(
                "\n".join(lines),
                title="DEBUG: Agent Responses",
                style="dim",
            ))

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _get_capability_list(self) -> list[str]:
        """Extract capability strings from the runtime's capability registry."""
        if hasattr(self.runtime.capability_registry, "_capabilities"):
            return [
                cap.can
                for caps in self.runtime.capability_registry._capabilities.values()
                for cap in caps
            ]
        return []

    def _empty_result(self, text: str, dag: TaskDAG) -> dict[str, Any]:
        """Build an empty result dict for no-intent cases."""
        return {
            "input": text,
            "dag": dag,
            "results": {},
            "complete": True,
            "node_count": 0,
            "completed_count": 0,
            "failed_count": 0,
            "response": dag.response,
        }
