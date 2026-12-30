"""Knowledge store, search, anomalies, and scout commands for ProbOSShell."""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from rich.console import Console

if TYPE_CHECKING:
    from probos.runtime import ProbOSRuntime

logger = logging.getLogger(__name__)


async def cmd_knowledge(runtime: ProbOSRuntime, console: Console, args: str) -> None:
    """Handle /knowledge command."""
    from probos.experience.knowledge_panel import render_knowledge_panel, render_knowledge_history

    ks = getattr(runtime, "_knowledge_store", None)
    if ks is None:
        console.print("[dim]Knowledge store is not enabled.[/dim]")
        return

    if args == "history":
        commits = await ks.recent_commits(20)
        console.print(render_knowledge_history(commits))
    else:
        counts = ks.artifact_counts()
        commit_count = await ks.commit_count()
        meta = await ks.meta_info()
        schema_version = meta.get("schema_version") if meta else None
        console.print(render_knowledge_panel(
            str(ks.repo_path), counts, commit_count, schema_version,
        ))


async def cmd_rollback(runtime: ProbOSRuntime, console: Console, args: str) -> None:
    """Handle /rollback command."""
    from probos.experience.knowledge_panel import render_rollback_result

    ks = getattr(runtime, "_knowledge_store", None)
    if ks is None:
        console.print("[dim]Knowledge store is not enabled.[/dim]")
        return

    parts = args.split(maxsplit=1)
    if len(parts) < 2:
        console.print("[yellow]Usage: /rollback <artifact_type> <identifier>[/yellow]")
        console.print("[dim]Example: /rollback trust snapshot[/dim]")
        return

    artifact_type, identifier = parts[0], parts[1]
    success = await ks.rollback_artifact(artifact_type, identifier)
    console.print(render_rollback_result(artifact_type, identifier, success))


async def _ship_memories(runtime: Any, query: str, *, k: int) -> list[dict[str, Any]]:
    """BF-1169 (#2313): the crew's episodes that match, for ``/search``; the read ``/recall`` makes.

    The Oracle gives a query that names no agent nobody's memories. This command shows the ship's knowledge, not one
    crew member's, so it asks the episodic store itself. Each text is masked whole (AD-1337) before the panel cuts it;
    when masking fails, no memory is shown. A recall that fails leaves the command's other results in place.
    """
    from probos.security.secret_masking import RouteTextMask, secret_masker_of

    memory = getattr(runtime, "episodic_memory", None)
    if memory is None:
        return []
    try:
        episodes = await memory.recall(query, k=k)
    except Exception:
        logger.warning("BF-1169: /search could not recall episodes; showing the other results only", exc_info=True)
        return []
    mask = RouteTextMask(secret_masker_of(runtime), route="search_command")
    rows = [
        {
            "type": "episode",
            "id": episode.id,
            "document": mask(episode.user_input or ""),
            "score": 0.5,  # recall gives an order, not a score; the Oracle's old row said the same
            "metadata": {"timestamp": episode.timestamp},
        }
        for episode in episodes
    ]
    return rows if mask.settle() else []


async def cmd_search(runtime: ProbOSRuntime, console: Console, args: str) -> None:
    """Handle /search command."""
    from probos.experience import panels

    layer = getattr(runtime, "_semantic_layer", None)
    if layer is None:
        console.print("[yellow]Semantic knowledge layer not available[/yellow]")
        return

    # Parse optional --type filter
    query = args.strip()
    types: list[str] | None = None
    if query.startswith("--type "):
        parts = query.split(maxsplit=2)
        if len(parts) >= 3:
            types = [t.strip() for t in parts[1].split(",") if t.strip()]
            query = parts[2]
        else:
            console.print("[yellow]Usage: /search [--type agents,skills] <query>[/yellow]")
            return

    if not query:
        console.print("[yellow]Usage: /search [--type agents,skills] <query>[/yellow]")
        return

    # AD-686: Query via Oracle Tier 5 when available; fall back to direct
    # layer for legacy paths. Stats panel still reads `layer.stats()` —
    # stats migration is deferred (no Oracle equivalent in v1).
    # BF-675: Tier 5 no longer carries episodes (they bypassed the AD-607e
    # sovereign-shard filter). DD-4 then asked the Oracle for the
    # episodic tier explicitly to keep /search output unchanged — with no
    # `agent_id`. BF-1169: such a query now gets nobody's memories, so the
    # episodes come from `_ship_memories`. The request still names both tiers:
    # the Oracle caps its answer at ten rows for each tier named, and graph
    # facts fill the rest. The joined list is cut at the same twenty.
    oracle = getattr(runtime, "oracle", None) or getattr(runtime, "_oracle_service", None)
    if oracle is not None:
        oracle_results = await oracle.query(
            query, k_per_tier=10, tiers=["semantic", "episodic"],
        )
        results = [
            {
                "type": r.metadata.get("type", "semantic"),
                "id": r.metadata.get("id", ""),
                "document": r.content,
                "score": r.score,
                "metadata": {k_: v for k_, v in r.metadata.items() if k_ not in ("id", "type")},
            }
            for r in oracle_results
        ]
        memories = await _ship_memories(runtime, query, k=10)
        results = sorted([*memories, *results], key=lambda row: row["score"], reverse=True)[:20]
    else:
        results = await layer.search(query, types=types, limit=10)
    stats = layer.stats()
    console.print(panels.render_search_panel(query, results, stats))


async def cmd_anomalies(runtime: ProbOSRuntime, console: Console, args: str) -> None:
    """Handle /anomalies command."""
    from probos.experience import panels

    detector = getattr(runtime, "_emergent_detector", None)
    if detector is None:
        console.print("[yellow]Emergent detection not available[/yellow]")
        return
    patterns = detector.analyze()
    summary = detector.summary()
    pattern_dicts = [
        {
            "pattern_type": p.pattern_type,
            "description": p.description,
            "confidence": p.confidence,
            "severity": p.severity,
        }
        for p in patterns
    ]
    console.print(panels.render_anomalies_panel(summary, pattern_dicts))


async def cmd_scout(runtime: ProbOSRuntime, console: Console, args: str) -> None:
    """Handle /scout command."""
    from probos.types import IntentMessage

    intent_name = "scout_report" if args.strip() == "report" else "scout_search"
    pool = runtime.pools.get("scout")
    if not pool or not pool.healthy_agents:
        console.print("[yellow]Scout agent not available[/yellow]")
        return
    agent_id = pool.healthy_agents[0]
    agent = pool.registry.get(agent_id)
    if not agent:
        console.print("[yellow]Scout agent not found in registry[/yellow]")
        return
    console.print(f"[dim]Running scout {intent_name}...[/dim]")
    try:
        result = await agent.handle_intent(IntentMessage(
            intent=intent_name,
            params={},
            context=args or "scout for new projects",
        ))
        output = result.result if result else "No output"
        # BF-935 A2: what the Scout returns, and what fails, prints as text: a bracket in a summary is not a Rich tag
        console.print(output, markup=False)
    except Exception as e:
        console.print(f"Scout error: {e}", style="red", markup=False)
