# BF-1169: an Oracle query without an agent id returns no one's memories

**Drafted by:** `claude-architect` (Opus 5.6), 2026-12-30; revised after the round 1 review of the candidate
**Status:** I ran no test and imported nothing: every line number and every expected result below comes from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2313 (epic #2310). **This is its first slice: it meets the first two "Done when" lines; the third (masking in every result) needs a second slice, so #2313 stays open (2.3).**
**Dependencies:** none. May ship in one batch with BF-1170 (#2314) and AD-1437 (#2315); no source or test file is shared. **Base:** commit `5b10cd0a26bf289d68df5bd47e90a23cb0b39359`, tree `83841b07e64d5f436ce621e67325c7904cc89742`. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** BF-1169, given by the orchestrator.
**Kind:** four source files (one a docstring only), one new test file, four existing test files. **Size:** 11 edit blocks in `src/`, 5 in the tests, 2 tracker blocks, 1 new file of 8 test functions (13 cases).

Design: holds: every caller that names no agent asks only for shared tiers, except `GET /oracle` and the Captain's `/search` (2.1); `/recall` already reads the ship's episodes at the same door, so `/search` can use that read and the Oracle needs no exception.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

Tier 1 of the Oracle holds each crew member's own memories. When a query names no agent, the Oracle does not leave that tier out: it searches the memories of the whole crew. `GET /oracle` leaves the id empty unless the caller gives one.

## 2. Decisions

### 2.1 Is it a defect, and how far does it reach

Yes. The code holds **two** ways to other agents' memories; in the vessel as it is wired, the first is the one that runs.

| Path without an id | Where | Runs in the vessel |
|---|---|---|
| **The whole store:** `em.recall(query_text, k=k)`, not limited to one agent | `cognitive/oracle_service.py:1128-1140` | yes, for each such query |
| **Other agents' shards:** AD-600 picks up to `k` "experts" and reads each one's memories. It is asked only when no id is given | `cognitive/oracle_service.py:731-752`; the directory is on in `config/system.yaml:2323-2324` and passed in at `startup/cognitive_services.py:807` | **no: the directory is empty**, so it names no expert and the query falls to the whole store |

**Why the directory is empty.** Its one writer in `src/` is the dream cycle (`cognitive/dreaming.py:640`), which files each profile under the engine's own `_agent_id`. The one engine that `src/` builds (`startup/dreaming.py:180-211`) is given no `agent_id`, so that is `""` (`cognitive/dreaming.py:128`, `:174`), and `update_profile` returns at once for an empty id (`cognitive/expertise_directory.py:55-56`). Nothing loads profiles from disk. The search is in section 14. AD-600's own tests fill the directory by hand, which is why they pass.

**The issue's "Verify first" list:**

| Question | Answer |
|---|---|
| Which callers name no agent | `agents/introspect.py:846` and `agents/utility/organizer_agents.py:201` ask for the semantic tier only. `experience/commands/commands_knowledge.py:91` (`/search`) asks for semantic **and** episodic. `routers/system.py:747` (`GET /oracle`) takes what the request says. The rest give an id: `cognitive/cognitive_agent.py:12564`, `:12596`, `cognitive/sub_tasks/query.py:276`, `:348`, `cognitive/dm_targeted_lookup.py:214`. `cognitive/crew_executor.py:1812` and `tools/oracle_query_tool.py:415` (through `cognitive/provenance.py:236`) name their tiers from `SIGMA_TIERS`, which leaves Tier 1 out |
| Does a crew path reach it | Not by design. The two chain operations in `query.py` take the id from the chain's context; if that were ever empty, a crew member would have read everyone's memories. The repair ends that too |
| What protects `GET /oracle` | Nothing on the route (`routers/system.py:33`, `:734`): it does not use the crew-scope dependency that other routes use. Anyone who reaches the port can also give any agent's id. This contract does not change that (2.3) |
| Does the HXI use the route | No: `/oracle` does not occur under `ui/src` |
| Is `permissive` (#1057, DD-3) the same path | No. That early return (`oracle_service.py:1051`) is reached only when a caller gives both a policy and its own id (`:849`), and no caller in `src/` gives either |

**A legitimate use depends on the defect: the Captain's `/search`.** BF-675 (DD-4) made it ask for the episodic tier without an id, on purpose, so that the Captain keeps seeing the crew's episodes. A repair in the Oracle alone would cut that. It need not: `/recall`, at the same door, already reads `runtime.episodic_memory.recall(...)` (`commands_memory.py:54-63`), and that object is the one the Oracle holds (`runtime.py:3110`).

### 2.2 The repair

Ranked by correctness, safety, compatibility, fit, reversibility and cost:

1. **Chosen: the Oracle answers Tier 1 only for a named agent; `/search` reads the ship's episodes itself, with the call `/recall` makes.** Both paths end at their source. No door opens wider: one command table serves both (`experience/shell.py`), so whoever can type `/search` can type `/recall` today. #2322 later puts one verified check on both.
2. Keep a ship-wide read inside the Oracle behind an explicit argument. Compatible, but it is a door without a lock: any caller could pass it, and #2322, which would check who asks, is not built.
3. End `/search`'s episodes. Safest, but it takes back BF-675's recorded decision and cuts the Captain's use with nothing in its place.
4. Treat a missing id as the Captain. The issue rules it out: a name is not proof.

**Which memories `/search` reads (review round 1, F1).** The two reads differ in what they admit: the whole-store recall drops a hit below `relevance_threshold` (0.7, `episodic.py:3773`) unless the keyword search brings it back; the per-agent recall admits from 0.25 (`episodic.py:4884`). Had AD-600's routing ever named an expert, `/search` would have shown those weaker hits, and this change would take them away. It could not (2.1): as the vessel is wired, `/search` shows the whole-store recall. Ranked:

1. **Chosen: the whole-store recall, ten rows.** It admits the same memories as today, by the same call with the same arguments. T-1 holds that the rows are the store's recall.
2. Move AD-600's routing into the command. It would carry over a path that has shown nothing, and new code would depend on an empty directory. The Captain would see no difference until someone filled the directory; then a search that names an expert's topic would drop the memories of all other crew members.
3. A Captain's method on the store that admits from 0.25. The Captain would see more and weaker hits. That is a new behavior, and no one asked for it here.
4. Give the dream engine its id first. That repairs AD-600, not this defect, and it would open the second path before this change shut it.

**Consequences, each deliberate:**

- **AD-600's routing goes.** It was asked only for a query without an id, and only to open other agents' shards. The constructor argument goes with it; one that is taken and not read would mislead. The directory is still built and handed to the dream cycle, and stays empty as before; Q-4 takes the claim that the Oracle uses it out of its docstring. Whoever fills it should use it for "who knows about this", which needs names, not memories. **For the epic's register:** AD-600's directory has not learned anything, for want of an agent id.
- **A store that cannot search by agent gives nothing.** The old code used the whole store for such a store even when an id was given. The real `EpisodicMemory` can (`episodic.py:5015`), so only test doubles meet this (`MockEpisodicMemory` among them); it is logged as a warning.
- **`/search` masks the memories it shows.** The command did not mask before. The new read goes through AD-1337's masker, whole text first, before the panel cuts it. If masking fails, no memory is shown. The rows' type now reads "episode" in the panel; it read "semantic" before, because the Oracle's row carried no type.
- **`/search` keeps its length (review round 1, F2).** The Oracle caps its answer at `k_per_tier` rows for each tier **named** in the request (`oracle_service.py:846`), and graph enrichment (`:838`) fills whatever the tiers leave empty. So `/search` still names two tiers, though the second now gives it nothing, and cuts the joined list at the same twenty. A budget argument on the Oracle was rejected: a public parameter for one caller.
- **Graph facts start from shared rows only.** The Oracle adds graph facts for words in its five best rows. A memory is no longer among those rows, so facts found through a memory's words are not added, and a shared row that a memory had pushed out of the five may bring its own. The same holds for `GET /oracle` without an id.

**What `/search` shows, before and after:**

| | Before | After |
|---|---|---|
| Crew memories | up to 10, the store's recall | the same call, the same up to 10 |
| All rows | at most 20 | at most 20 |
| A memory's type | "semantic" | "episode" |
| A stored secret in a memory | shown | masked; if masking fails, no memory is shown |
| Graph facts | from the five best rows, memories included | from the five best shared rows |

No setting is added.

### 2.3 Out of scope, recorded

- **"Passwords and keys are masked in every result" (the issue's third line) does not hold after this slice.** `oracle_service.py` masks nothing. Results that reach a crew member through a tool are masked by the tool executor (AD-1337), and the Ward Room lookup masks its own; the chain's context reads, the direct-message lookup and `GET /oracle` do not. A pass inside the Oracle is the right place, but it cannot be dropped in: the executor stores a `SECRET_MASKED` event from what it finds, and it would find nothing. The labels must travel with the result, as `PreMaskedResult` does (`security/secret_masking.py:315`), and each text must be masked before any cut. **Second slice of #2313, to be drafted after this one merges.**
- **`GET /oracle` still trusts the id it is given.** #2322 owns the proof of who asks; it should cover this route, `/recall` and `/search`.
- **The same class outside the Oracle, not touched:** `agents/introspect.py:625` (an agent path) and the planner's recalls (`runtime.py:6112`, `:6546`, `experience/renderer.py:99`) read episodes with no agent. For the epic's register.
- `/search --type ...` parses its filter and never hands it to the Oracle. Pre-existing.

### 2.4 Consumers and tests

Tests that hold the old behavior, and change: `test_ad600_transactive_memory.py:146-169` (both leaks, as features), `test_ad988_retrieval_reason.py:200-208` (a store that cannot search by agent), `test_bf675_oracle_tier5_sovereignty.py:274-289` (`/search` gets its episodes from the Oracle). In `test_ad686_oracle_semantic_tier.py:258-260` only the comment changes: `/search` still asks for two tiers, for another reason. BF-675's promise, that the Captain still sees episodes through `/search`, stays asserted.

Tests that stay: `test_memory_architecture.py:119-201` gives an id wherever it expects an episode; `test_ad1302_s1_claim_currency.py:89-101` counts Oracle calls per file, and `commands_knowledge.py` keeps one; `test_ad590_composite_score_floor.py:290-299` reads the keywords of the recall call, which do not change.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, Q-1 to Q-4 and T-1 to T-5, subject `BF-1169: an Oracle query without an agent id returns no one's memories (#2313)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json` (shared with the batch). Bodies end `Refs #2313.`

No generated document changes.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a T-1 case that differs from section 5; an existing test outside T-2 to T-5 that needs a change to pass; any other file under `src/`.

### Q-1: `src/probos/cognitive/oracle_service.py` (five blocks, base `:458`, `:472`, `:705`, `:731-752`, `:1086-1142`)

SEARCH:
```python
        expertise_directory: Any = None,
        semantic_layer: Any = None,  # AD-686 (Tier 5)
```
REPLACE:
```python
        semantic_layer: Any = None,  # AD-686 (Tier 5)
```

SEARCH:
```python
        self._expertise_directory = expertise_directory
        self._semantic_layer = semantic_layer  # AD-686 (Tier 5)
```
REPLACE:
```python
        self._semantic_layer = semantic_layer  # AD-686 (Tier 5)
```

SEARCH:
```python
            agent_id: Optional agent ID for agent-scoped recall.
```
REPLACE:
```python
            agent_id: The agent whose own memories Tier 1 searches. Without one,
                Tier 1 returns nothing (BF-1169); the shared tiers still answer.
```

SEARCH:
```python
                target_agent_ids: list[str] | None = None
                if self._expertise_directory and query_text and not agent_id:
                    try:
                        expert_matches = self._expertise_directory.query_experts(
                            query_text, top_k=k_per_tier
                        )
                        if expert_matches:
                            target_agent_ids = [match.agent_id for match in expert_matches]
                            logger.debug(
                                "AD-600: Expertise routing selected %d shards for query '%s'",
                                len(target_agent_ids),
                                query_text[:50],
                            )
                    except Exception:
                        logger.warning(
                            "AD-600: Expertise routing failed for episodic tier; falling back to full scan",
                            exc_info=True,
                        )
                tier_results = await self._query_episodic(
                    query_text, agent_id=agent_id, intent_type=intent_type,
                    k=k_per_tier, target_agent_ids=target_agent_ids,
                )
```
REPLACE:
```python
                tier_results = await self._query_episodic(
                    query_text, agent_id=agent_id, intent_type=intent_type,
                    k=k_per_tier,
                )
```

SEARCH:
```python
        k: int,
        target_agent_ids: list[str] | None = None,
    ) -> list[OracleResult]:
        em = self._episodic_memory
        results: list[OracleResult] = []

        agent_scopes = [agent_id] if agent_id else (target_agent_ids or [])
        if agent_scopes and hasattr(em, "recall_weighted"):
            for scoped_agent_id in agent_scopes:
                scored = await em.recall_weighted(
                    scoped_agent_id, query_text,
                    trust_network=self._trust_network,
                    hebbian_router=self._hebbian_router,
                    intent_type=intent_type,
                    k=k,
                    context_budget=999999,
                )
                for rs in scored:
                    ep = rs.episode
                    # AD-988: project the dominant recall signal only when the
                    # gate is ON; OFF (default) keeps match_reason="" so the
                    # OracleResult is byte-identical to pre-AD-988.
                    reason = (
                        dominant_match_reason(rs)
                        if self._match_reason_enabled
                        else ""
                    )
                    results.append(OracleResult(
                        source_tier="episodic",
                        content=ep.user_input or "",
                        score=rs.composite_score,
                        metadata={
                            "episode_id": getattr(ep, "id", ""),
                            "timestamp": getattr(ep, "timestamp", 0),
                            "agent_ids": getattr(ep, "agent_ids", []),
                            "source": getattr(ep, "source", ""),
                            "agent_scope": scoped_agent_id,
                        },
                        provenance="[episodic memory]",
                        match_reason=reason,
                    ))
            results.sort(key=lambda result: result.score, reverse=True)
        elif hasattr(em, "recall"):
            episodes = await em.recall(query_text, k=k)
            for ep in episodes:
                results.append(OracleResult(
                    source_tier="episodic",
                    content=getattr(ep, "user_input", "") or "",
                    score=0.5,  # No scoring available without recall_weighted
                    metadata={
                        "episode_id": getattr(ep, "id", ""),
                        "timestamp": getattr(ep, "timestamp", 0),
                    },
                    provenance="[episodic memory]",
                ))

        return results[:k]
```
REPLACE:
```python
        k: int,
    ) -> list[OracleResult]:
        """Tier 1: the memories of ``agent_id`` and of no one else.

        BF-1169 (#2313): memories are private to their agent (AD-397), so a query
        that names nobody gets none, and neither does a store that cannot search
        by agent. There is no ship-wide read here.
        """
        if not agent_id:
            logger.debug("BF-1169: Oracle query without an agent id; no episodic results")
            return []
        em = self._episodic_memory
        if not hasattr(em, "recall_weighted"):
            logger.warning(
                "BF-1169: the episodic store %s cannot search by agent; no episodic results",
                type(em).__name__,
            )
            return []

        results: list[OracleResult] = []
        scored = await em.recall_weighted(
            agent_id, query_text,
            trust_network=self._trust_network,
            hebbian_router=self._hebbian_router,
            intent_type=intent_type,
            k=k,
            context_budget=999999,
        )
        for rs in scored:
            ep = rs.episode
            # AD-988: project the dominant recall signal only when the
            # gate is ON; OFF (default) keeps match_reason="" so the
            # OracleResult is byte-identical to pre-AD-988.
            reason = (
                dominant_match_reason(rs)
                if self._match_reason_enabled
                else ""
            )
            results.append(OracleResult(
                source_tier="episodic",
                content=ep.user_input or "",
                score=rs.composite_score,
                metadata={
                    "episode_id": getattr(ep, "id", ""),
                    "timestamp": getattr(ep, "timestamp", 0),
                    "agent_ids": getattr(ep, "agent_ids", []),
                    "source": getattr(ep, "source", ""),
                    "agent_scope": agent_id,
                },
                provenance="[episodic memory]",
                match_reason=reason,
            ))
        results.sort(key=lambda result: result.score, reverse=True)
        return results[:k]
```

### Q-2: `src/probos/startup/cognitive_services.py` (one block, base `:807-808`)

SEARCH:
```python
            expertise_directory=expertise_directory,
            # AD-988: default-OFF retrieval-reason transparency gate.
```
REPLACE:
```python
            # AD-988: default-OFF retrieval-reason transparency gate.
```

### Q-3: `src/probos/experience/commands/commands_knowledge.py` (four blocks, base `:57`, `:86`, `:88`, `:102-105`)

Line `:87` holds a non-ASCII dash, so the comment is edited around it; the text reads on across the lines. The Oracle call at `:91-93` does not change.

SEARCH:
```python
async def cmd_search(runtime: ProbOSRuntime, console: Console, args: str) -> None:
```
REPLACE:
```python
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
```

SEARCH:
```python
    # sovereign-shard filter). The Captain is not shard-scoped, so request the
```
REPLACE:
```python
    # sovereign-shard filter). DD-4 then asked the Oracle for the
```

SEARCH:
```python
    # `agent_id` the Oracle takes the same global recall path as before.
```
REPLACE:
```python
    # `agent_id`. BF-1169: such a query now gets nobody's memories, so the
    # episodes come from `_ship_memories`. The request still names both tiers:
    # the Oracle caps its answer at ten rows for each tier named, and graph
    # facts fill the rest. The joined list is cut at the same twenty.
```

SEARCH:
```python
            for r in oracle_results
        ]
    else:
        results = await layer.search(query, types=types, limit=10)
```
REPLACE:
```python
            for r in oracle_results
        ]
        memories = await _ship_memories(runtime, query, k=10)
        results = sorted([*memories, *results], key=lambda row: row["score"], reverse=True)[:20]
    else:
        results = await layer.search(query, types=types, limit=10)
```

### Q-4: `src/probos/cognitive/expertise_directory.py` (one block, the module docstring, base `:4-5`)

SEARCH:
```python
Built from dream-cycle clustering. Used by OracleService to narrow
queries to top-k relevant agent shards instead of scanning all agents.
```
REPLACE:
```python
Written by the dream cycle. It has no reader since BF-1169 (#2313): it may
name who knows about a topic, but it may not open that agent's memories.
```

### T-1: new file `tests/test_bf1169_oracle_needs_an_agent_id.py`

```python
"""BF-1169 (#2313): an Oracle query that names no agent returns no one's memories.

The Oracle cases use a real ``EpisodicMemory`` and a real ``OracleService``; an episode is stored and queried with the
same text, which clears the store's relevance threshold (BF-675's method). The ``/search`` cases call the command and
read the rows it hands the panel.
Does not prove: that every Oracle result is masked (the second slice of #2313), or who is asking (#2322).
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.oracle_service import OracleService
from probos.credential_store import CredentialStore
from probos.experience import panels
from probos.experience.commands.commands_knowledge import cmd_search
from probos.knowledge.edges import KnowledgeEdge, KnowledgeEntityType, KnowledgeRelationType
from probos.routers.system import oracle_query
from probos.security.secret_masking import EnvSecretSource, SecretMasker, SecretRegistry
from probos.types import Episode

EPISODE_TEXT = "The Captain approved the database migration on Tuesday afternoon."
OWNER = "agent-b"
OTHER = "agent-a"
TOKEN = "tok-Q7f2Lx9Pz4Wm8Rk3"


class _Layer:
    """A semantic layer with shared documents (one by default): the Oracle's Tier 5 and the command's statistics."""

    def __init__(self, *documents: str) -> None:
        self._documents = documents or ("a shared skill",)

    async def search(
        self, query: str, types: list[str] | None = None, limit: int = 10, *, include_episodes: bool = True,
    ) -> list[dict[str, Any]]:
        return [
            {"type": "skill", "id": f"s{n}", "document": text, "score": 0.4, "metadata": {}}
            for n, text in enumerate(self._documents[:limit])
        ]

    def stats(self) -> dict[str, int]:
        return {"skills": len(self._documents)}


class _Graph:
    """A knowledge graph that has as many facts as it is asked for about every word."""

    async def find_edges(self, *, source_id: str, limit: int) -> list[KnowledgeEdge]:
        return [
            KnowledgeEdge(
                source_type=KnowledgeEntityType.AGENT, source_id=source_id,
                relation=KnowledgeRelationType.MEMBER_OF,
                target_type=KnowledgeEntityType.AGENT, target_id=f"{source_id}-{n}", id=f"{source_id}-{n}",
            )
            for n in range(limit)
        ]


class _Memory:
    """An episodic store that answers ``recall`` with one text, ``count`` times (up to ``k``), or raises."""

    def __init__(self, text: str = "", *, count: int = 1, fails: bool = False) -> None:
        self._text = text
        self._count = count
        self._fails = fails

    async def recall(self, query: str, k: int = 5) -> list[Episode]:
        if self._fails:
            raise RuntimeError("the store is away")
        return [Episode(id=f"ep-{n}", user_input=self._text) for n in range(min(k, self._count))]


@asynccontextmanager
async def _memory_of_owner(tmp_path: Path) -> AsyncIterator[EpisodicMemory]:
    """A started store that holds one episode, owned by OWNER alone."""
    memory = EpisodicMemory(db_path=str(tmp_path / "episodes.db"))
    await memory.start()
    try:
        await memory.store(Episode(user_input=EPISODE_TEXT, agent_ids=[OWNER]))
        yield memory
    finally:
        await memory.stop()


async def _search_rows(monkeypatch: pytest.MonkeyPatch, runtime: Any, query: str) -> list[dict[str, Any]]:
    """The rows ``/search`` hands its panel."""
    shown: list[list[dict[str, Any]]] = []

    def _capture(asked: str, results: list[dict[str, Any]], stats: dict[str, int]) -> str:
        shown.append(results)
        return "panel"

    monkeypatch.setattr(panels, "render_search_panel", _capture)
    await cmd_search(runtime, MagicMock(), query)
    assert len(shown) == 1
    return shown[0]


def _runtime(memory: Any, layer: _Layer | None = None, graph: _Graph | None = None, **more: Any) -> Any:
    layer = layer or _Layer()
    oracle = OracleService(episodic_memory=memory, semantic_layer=layer, knowledge_graph=graph)
    return SimpleNamespace(
        oracle=oracle, _oracle_service=oracle, _semantic_layer=layer, episodic_memory=memory, **more,
    )


@pytest.mark.parametrize("method", ["query", "query_formatted", "query_refs"])
async def test_a_query_without_an_agent_id_returns_no_memory(tmp_path: Path, method: str) -> None:
    async with _memory_of_owner(tmp_path) as memory:
        oracle = OracleService(episodic_memory=memory)
        assert await getattr(oracle, method)(EPISODE_TEXT, agent_id=OWNER, tiers=["episodic"]), "premise: it is found"

        assert not await getattr(oracle, method)(EPISODE_TEXT, tiers=["episodic"])


async def test_the_oracle_route_without_an_agent_id_returns_no_memory(tmp_path: Path) -> None:
    async with _memory_of_owner(tmp_path) as memory:
        answer = await oracle_query(q=EPISODE_TEXT, agent_id="", k=3, tiers="", runtime=_runtime(memory))

    assert answer["status"] == "ok"
    assert [result["source_tier"] for result in answer["results"]] == ["semantic"]


async def test_a_query_with_an_agent_id_returns_that_agents_memories_only(tmp_path: Path) -> None:
    async with _memory_of_owner(tmp_path) as memory:
        oracle = OracleService(episodic_memory=memory)
        own = await oracle.query(EPISODE_TEXT, agent_id=OWNER, tiers=["episodic"])
        others = await oracle.query(EPISODE_TEXT, agent_id=OTHER, tiers=["episodic"])

    assert [result.content for result in own] == [EPISODE_TEXT]
    assert own[0].metadata["agent_scope"] == OWNER and own[0].metadata["agent_ids"] == [OWNER]
    assert others == []


async def test_the_shared_tiers_answer_a_query_without_an_agent_id(tmp_path: Path) -> None:
    async with _memory_of_owner(tmp_path) as memory:
        results = await _runtime(memory).oracle.query(EPISODE_TEXT, tiers=["episodic", "semantic"])

    assert [result.content for result in results if result.source_tier == "semantic"] == ["a shared skill"]


async def test_search_still_shows_the_crews_memories(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The memories are those that the store's own recall admits, whoever they belong to, in its order."""
    async with _memory_of_owner(tmp_path) as memory:
        await memory.store(Episode(user_input="The garden on deck nine needs more water.", agent_ids=[OTHER]))
        recalled = [episode.user_input for episode in await memory.recall(EPISODE_TEXT, k=10)]
        rows = await _search_rows(monkeypatch, _runtime(memory), EPISODE_TEXT)

    assert EPISODE_TEXT in recalled, "premise: it is found"
    assert [row["document"] for row in rows] == [*recalled, "a shared skill"]


@pytest.mark.parametrize(
    ("memories", "graph", "rows"),
    [
        pytest.param(0, None, 10, id="shared"),
        pytest.param(10, None, 20, id="memories"),
        pytest.param(0, _Graph(), 20, id="graph"),
        pytest.param(10, _Graph(), 20, id="memories_graph"),
    ],
)
async def test_search_shows_as_many_rows_as_before(
    monkeypatch: pytest.MonkeyPatch, memories: int, graph: _Graph | None, rows: int,
) -> None:
    """Twenty rows at most, and graph facts fill what the memories leave empty."""
    layer = _Layer(*(f"lesson{n}" for n in range(10)))
    runtime = _runtime(_Memory("a memory", count=memories), layer, graph)

    assert len(await _search_rows(monkeypatch, runtime, "lesson")) == rows


async def test_search_masks_a_stored_secret_in_a_memory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "secrets.json"
    path.write_text(json.dumps({"db": TOKEN}), encoding="utf-8")
    masker = SecretMasker(
        credential_store=CredentialStore(store_path=path), registry=SecretRegistry(), env_source=EnvSecretSource({}),
    )
    runtime = _runtime(_Memory(f"The key is {TOKEN}, keep it."), secret_masker=masker)

    rows = await _search_rows(monkeypatch, runtime, "key")

    assert [row["document"] for row in rows] == ["The key is <secret:db>, keep it.", "a shared skill"]


async def test_search_shows_its_other_rows_when_the_recall_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    rows = await _search_rows(monkeypatch, _runtime(_Memory(fails=True)), "key")

    assert [row["document"] for row in rows] == ["a shared skill"]
```

### T-2: `tests/test_ad686_oracle_semantic_tier.py` (one block, the comment, base `:258-259`)

SEARCH:
```python
    # BF-675 (DD-4): Tier 5 no longer carries episodes, so /search requests the
    # episodic tier explicitly to keep the Captain's results unchanged.
```
REPLACE:
```python
    # BF-1169 (#2313): the Oracle gives a query without an agent id no episodes, and
    # /search reads them itself. It still names both tiers: that sets the Oracle's cap.
```

### T-3: `tests/test_bf675_oracle_tier5_sovereignty.py` (two blocks, base `:274-279`, `:289`)

SEARCH:
```python
    oracle = SimpleNamespace(query=AsyncMock(return_value=[
        OracleResult(
            source_tier="episodic", content=EPISODE_TEXT, score=0.8,
            metadata={"episode_id": "ep1", "agent_ids": [AGENT_B]},
            provenance="[episodic memory]",
        ),
```
REPLACE:
```python
    oracle = SimpleNamespace(query=AsyncMock(return_value=[
```

SEARCH:
```python
        oracle=oracle, _oracle_service=oracle, _semantic_layer=layer,
```
REPLACE:
```python
        oracle=oracle, _oracle_service=oracle, _semantic_layer=layer,
        # BF-1169 (#2313): the episodes come from the store itself, as for /recall.
        episodic_memory=SimpleNamespace(recall=AsyncMock(
            return_value=[Episode(id="ep1", user_input=EPISODE_TEXT, agent_ids=[AGENT_B])],
        )),
```

### T-4: `tests/test_ad600_transactive_memory.py` (one block, base `:147-169`)

SEARCH:
```python
async def test_oracle_uses_expertise(directory: ExpertiseDirectory) -> None:
    memory = _FakeEpisodicMemory()
    directory.update_profile("expert-a", ["plasma diagnostics"], 0.9)
    directory.update_profile("expert-b", ["botany"], 0.9)
    oracle = OracleService(episodic_memory=memory, expertise_directory=directory)

    results = await oracle.query("plasma", tiers=["episodic"], k_per_tier=1)

    assert memory.weighted_calls == ["expert-a"]
    assert memory.recall_calls == []
    assert results[0].metadata["agent_scope"] == "expert-a"


@pytest.mark.asyncio
async def test_oracle_fallback_full_scan() -> None:
    memory = _FakeEpisodicMemory()
    oracle = OracleService(episodic_memory=memory)

    results = await oracle.query("plasma", tiers=["episodic"], k_per_tier=1)

    assert memory.weighted_calls == []
    assert memory.recall_calls == ["plasma"]
    assert results[0].content == "global memory plasma"
```
REPLACE:
```python
async def test_oracle_without_an_agent_id_reads_no_shard(directory: ExpertiseDirectory) -> None:
    """BF-1169 (#2313): no expert's shard and no ship-wide recall; the Oracle takes no directory to pick one with."""
    memory = _FakeEpisodicMemory()
    with pytest.raises(TypeError):
        OracleService(episodic_memory=memory, expertise_directory=directory)
    oracle = OracleService(episodic_memory=memory)

    results = await oracle.query("plasma", tiers=["episodic"], k_per_tier=1)

    assert results == []
    assert memory.weighted_calls == []
    assert memory.recall_calls == []


@pytest.mark.asyncio
async def test_oracle_with_an_agent_id_reads_that_shard_only() -> None:
    memory = _FakeEpisodicMemory()
    oracle = OracleService(episodic_memory=memory)

    results = await oracle.query("plasma", agent_id="agent-a", tiers=["episodic"], k_per_tier=1)

    assert memory.weighted_calls == ["agent-a"]
    assert memory.recall_calls == []
    assert results[0].metadata["agent_scope"] == "agent-a"
```

### T-5: `tests/test_ad988_retrieval_reason.py` (one block, base `:200-208`)

SEARCH:
```python
def test_episodic_unscored_fallback_has_no_reason_even_when_enabled():
    # The recall() fallback site has no RecallScore; match_reason stays "".
    svc = OracleService(
        episodic_memory=_FakeUnscoredMemory(episodes=[Episode(id="e", user_input="hi")]),
        match_reason_enabled=True,
    )
    results = asyncio.run(svc.query("q", agent_id="alice", tiers=["episodic"]))
    assert len(results) == 1
    assert results[0].match_reason == ""
```
REPLACE:
```python
def test_a_store_that_cannot_search_by_agent_gives_no_episode():
    # BF-1169 (#2313): recall() searches everyone's memories, so it never stands in for alice's.
    svc = OracleService(
        episodic_memory=_FakeUnscoredMemory(episodes=[Episode(id="e", user_input="hi")]),
        match_reason_enabled=True,
    )
    assert asyncio.run(svc.query("q", agent_id="alice", tiers=["episodic"])) == []
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (base `:1-2`; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1169 (YYYY-MM-DD), #2313 slice 1 -- an Oracle query without an agent id returns no one's memories.**
- **Why.** A query that named no agent searched the whole crew's memories. `GET /oracle` sends no id unless it is given one.
- **Change.** Tier 1 answers only for a named agent; the shared tiers are searched as before.
- **What the Captain's `/search` shows.** The same crew memories, up to ten: it now reads the store itself, by the call the Oracle made for it. Still at most twenty rows. New: a memory is labelled "episode", stored secrets in it are masked, and graph facts are added for the words of shared rows, not of memories.
- **Reach.** No crew path asks for private memories without an id by design. AD-600's routing to "experts" is removed; its directory was empty in the vessel (the dream engine is built without an agent id), so it had not changed any result.
- **Open on #2313.** Masking of every Oracle result (second slice). Proof of who asks is #2322.
- **Shown by.** `tests/test_bf1169_oracle_needs_an_agent_id.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1169 -- memories answer only to a named agent (YYYY-MM-DD, #2313)

**Decision.** The Oracle's Tier 1 returns nothing for a query that names no agent, and nothing from a store that cannot search by agent. A ship-wide read of episodes is not an Oracle query: the Captain's commands make it themselves.

**Supersedes.** AD-600's routing of an anonymous query to experts' shards. "Who knows about this" may name a crew member; it may not open their memories. The routing had not run in the vessel: its directory was empty.

**Rejected.** The same routing inside `/search` (it would rest on that empty directory; the Captain's search keeps the whole-store recall it had); a ship-wide argument on the Oracle (a door without a lock until #2322); ending the episodes in `/search` (BF-675 DD-4 keeps them for the Captain); an empty id read as the Captain (a name is not proof).

```

**Ledger, after the batch's tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. The probe and the readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_bf1169_oracle_needs_an_agent_id.py -n 0 -q -rf` | 5 failed, 8 passed (section 5) |
| R2 | C1 | the same | 13 passed |
| R3 | C1 | section 6, each mutant alone | the Red column |
| R4 | C1 | G1 and G2 of section 7 | all pass |

T-1 uses nothing that this change adds, so F0 needs no block of Q-1 to Q-4. In R1 the three `query` cases must fail on their **second** assertion; a failure on the premise line means that the store did not find its own text, and says nothing about the defect. If a red case passes on F0: stop, and bring the output to the Architect.

## 5. Tests

| T-1 case | On F0 |
|---|---|
| `test_a_query_without_an_agent_id_returns_no_memory` (3: `query`, `query_formatted`, `query_refs`) | **red** |
| `test_the_oracle_route_without_an_agent_id_returns_no_memory` | **red** |
| `test_a_query_with_an_agent_id_returns_that_agents_memories_only` | green |
| `test_the_shared_tiers_answer_a_query_without_an_agent_id` | green |
| `test_search_still_shows_the_crews_memories` | green |
| `test_search_shows_as_many_rows_as_before` (4: `shared`, `memories`, `graph`, `memories_graph`) | green |
| `test_search_masks_a_stored_secret_in_a_memory` | **red** |
| `test_search_shows_its_other_rows_when_the_recall_fails` | green |

Eight functions, 13 cases: 5 red, 8 green. T-4 replaces two tests with two, T-5 one with one; T-2 and T-3 keep their tests.

**Traced by reading.** BF-675's test finds an episode by its own text for the owner, and none for another agent (`tests/test_bf675_oracle_tier5_sovereignty.py:105-132`). On F0 `/search` gets the episodes from the Oracle's ship-wide read at score 0.5 and the shared row at 0.4, so the order in `test_search_still_shows_the_crews_memories` is the same on both trees. The rig gives the Oracle no directory, which on F0 takes the same branch as the vessel's empty one: the ship-wide read. So the masking case fails there on the raw token.

**The row counts.** Each of the five best rows brings five graph facts, because their words differ (`lesson0`, `lesson1`, ...). F0: `graph` has 10 shared rows and 25 facts, cut at 20; `memories_graph` has 10 memories, 10 shared rows and 5 facts (the memories share one word), cut at 20. C1: `graph` is the same; `memories_graph` has 10 memories and the Oracle's 20, cut at 20. A request for one tier would show 10 rows in `graph`.

**The rigs.** The route function is called directly; its `Depends` default is replaced by the argument. The masker is built as `tests/test_ad1337_secret_masking.py:76-96` builds it.

**The clock.** Nothing waits and nothing polls. The store is stopped in a `finally`.

**Not covered here:** the warning's text; a masking pass that fails (AD-1337's own tests hold `settle`); which graph facts are shown (only how many rows); that the directory is empty in the vessel (section 14 shows it; a test would hold AD-600's defect as a contract).

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after the blocks. Each mutant runs T-1's file and `test_ad600_transactive_memory`, `test_ad988_retrieval_reason`, `test_ad686_oracle_semantic_tier`, `test_bf675_oracle_tier5_sovereignty`.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/cognitive/oracle_service.py` | `if not agent_id:` | `if False:` | `test_oracle_without_an_agent_id_reads_no_shard` |
| M2 | `src/probos/cognitive/oracle_service.py` | `logger.debug("BF-1169: Oracle query without an agent id; no episodic results")` | `return [OracleResult(source_tier="episodic", content=ep.user_input, score=0.5, metadata={}, provenance="") for ep in await self._episodic_memory.recall(query_text, k=k)]` | `test_a_query_without_an_agent_id_returns_no_memory` (`query`, `query_formatted`, `query_refs`), `test_the_oracle_route_without_an_agent_id_returns_no_memory`, `test_search_still_shows_the_crews_memories`, `test_search_masks_a_stored_secret_in_a_memory`, `test_oracle_without_an_agent_id_reads_no_shard` |
| M3 | `src/probos/cognitive/oracle_service.py` | `if not hasattr(em, "recall_weighted"):` | `if not hasattr(em, "recall_weighted"):<NL>            return [OracleResult(source_tier="episodic", content=ep.user_input, score=0.5, metadata={}, provenance="") for ep in await em.recall(query_text, k=k)]` | `test_a_store_that_cannot_search_by_agent_gives_no_episode` |
| M4 | `src/probos/experience/commands/commands_knowledge.py` | `query, k_per_tier=10, tiers=["semantic", "episodic"],` | `query, k_per_tier=10, tiers=["semantic"],` | `test_search_shows_as_many_rows_as_before` (`graph`), `test_cmd_search_uses_oracle_and_keeps_stats_panel`, `test_cmd_search_still_surfaces_episodes_for_captain` |
| M5 | `src/probos/experience/commands/commands_knowledge.py` | `sorted([*memories, *results],` | `sorted([*results],` | `test_search_still_shows_the_crews_memories`, `test_search_shows_as_many_rows_as_before` (`memories`), `test_search_masks_a_stored_secret_in_a_memory`, `test_cmd_search_still_surfaces_episodes_for_captain` |
| M6 | `src/probos/experience/commands/commands_knowledge.py` | `mask(episode.user_input or "")` | `(episode.user_input or "")` | `test_search_masks_a_stored_secret_in_a_memory` |
| M7 | `src/probos/experience/commands/commands_knowledge.py` | `except Exception:` | `except KeyError:` | `test_search_shows_its_other_rows_when_the_recall_fails` |
| M8 | `src/probos/experience/commands/commands_knowledge.py` | `reverse=True)[:20]` | `reverse=True)` | `test_search_shows_as_many_rows_as_before` (`memories_graph`) |
| M9 | `src/probos/experience/commands/commands_knowledge.py` | `episodes = await memory.recall(query, k=k)` | `episodes = await memory.recall(query, k=3)` | `test_search_shows_as_many_rows_as_before` (`memories`) |
| control | `src/probos/experience/commands/commands_knowledge.py` | `recall gives an order, not a score;` | `recall gives an order, not a score:` | `none` |

Nine mutants and the control; none is slow. `<NL>` in M3's New stands for a line break. Under M1 the cases of T-1 stay green: the real store finds nothing for an empty id, and `_Memory` cannot search by agent.

**Campaign of record:** one run, with C1's tree id and the sha256 of the two mutated source files and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 the Oracle and its callers | `test_bf1169_oracle_needs_an_agent_id`, `test_ad600_transactive_memory`, `test_ad988_retrieval_reason`, `test_ad686_oracle_semantic_tier`, `test_ad686b_oracle_write_semantic`, `test_bf675_oracle_tier5_sovereignty`, `test_bf679_oracle_records_reader_identity`, `test_memory_architecture`, `test_ad462f_memory_refs`, `test_ad590_composite_score_floor`, `test_ad607_memory_security`, `test_ad688_oracle_graph_integration`, `test_ad695_ship_health_oracle`, `test_ad1139_oracle_query_tool`, `test_ad1400_sa_the_oracle_reads_the_eventlog`, `test_ad725_dm_targeted_lookup`, `test_commands_knowledge`, `test_experience_commands` |
| G2 censuses and wiring | `test_ad1302_s1_claim_currency`, `test_ad1341_s1_promotion`, `test_ad1360_s2b_entry_chains`, `test_ad1343_seam_registry`, `test_ad1270b_architecture_fitness`, `test_layer_boundaries` |
| G3 ledger (C2) | `test_ad1184_ad_ledger` |

**Census: what names the source files.** `test_ad1302_s1_claim_currency.py:97` (one Oracle call in `commands_knowledge.py`: still one); `tests/fixtures/ad1343_seam_registry.py:175` (`cmd_scout` in the same file: untouched); `test_ad1341_s1_promotion.py:404` and `test_ad1360_s2b_entry_chains.py:364` read `cognitive_services.py`. None should move; if one wants a change, stop. `experience` may import `probos.security`: it is not one of the mapped layers (`tests/test_layer_boundaries.py:16-27`, `:156-169`). Tests that read every file under `src/probos` were not opened one by one; the broad gate runs them.

**Repository checks:** `compileall`; `scripts/check_architecture_principles.py --check`; `scripts/check_seam_contracts.py --check`; `gen_ad_ledger.py --check` (C2). No configuration field changes.

**Reviewer's checklist (properties to verify).** (a) No path in `oracle_service.py` calls `recall(` any more. (b) A query with an id gives the same results as on the base: compare the loop's body, which only moved out by one level. (c) `/search` admits memories by the same store call as `/recall`, with the same threshold; it asks for ten, as before, where `/recall` asks for three. (d) No text claims that every Oracle result is masked. (e) `/search` shows at most twenty rows, and the Oracle call it makes is the base's.

## 8. Pull request paragraph

> **An Oracle query without an agent id returns no one's memories (BF-1169, first slice of #2313).** The Oracle's first tier holds each crew member's own memories. A query that named no agent searched all of them, and `GET /oracle` sends no id unless it is given one. That tier now answers only for a named agent; the shared tiers are searched as before. The Captain's `/search` shows the same crew memories, up to ten, because it now makes the store call that the Oracle made for it; it still shows at most twenty rows. Its memories are now labelled "episode" and stored secrets in them are masked, and graph facts are added for the words of shared rows only. AD-600's routing to the shards of "experts" is removed; its directory was empty in the vessel, so it had not changed any result. Still open on the issue: masking of every Oracle result, which needs its labels to travel with the result. Refs #2313.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

**For #2313:**

> First slice merged by pull request [number], merge commit [commit] (BF-1169). **Done:** a query with no agent id returns no private memories; a query with one is unchanged; both have tests. **Found on the way:** the code held a second path, AD-600's reading of "experts'" shards. It had not run in the vessel, because its directory is empty: the dream engine that should fill it is built without an agent id. That path is removed; the empty directory is noted for the epic. **The answers to "Verify first":** no crew path asks for private memories without an id by design (two chain steps take it from their context, and an empty one now gets no memories); the HXI does not call `GET /oracle`, and nothing on that route checks who asks; the `permissive` return of #1057 is another path, and no caller reaches it. **Your `/search`:** the same crew memories, up to ten, and at most twenty rows, as before. New: memories are labelled "episode", stored secrets in them are masked, and graph facts come from the words of shared rows, not of memories. **Open here:** "passwords and keys are masked in every result" is the second slice. Who may ask, for `GET /oracle`, `/recall` and `/search`, is #2322.

The first two "Done when" lines are ticked; the third stays. **#2313 stays open.** The Reality Stream epic's checklist line `- [ ] #2313` is ticked by the orchestrator only after the slice that ends the issue.

## 10. Acceptance criteria

- [ ] **Issue line 1:** a query with no agent id returns no Tier 1 results, with a test (T-1, T-4).
- [ ] **Issue line 2:** a query with an agent id is unchanged, with a test (T-1, T-4, and the untouched tests of G1).
- [ ] **Issue line 3 is not met by this slice** and is said to be open wherever this change is described. Only the memories that `/search` shows are masked here.
- [ ] R1 to R4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows ten paths, and four under `src/`.
- [ ] The repository checks of section 7 and G3 pass.
- [ ] No text from section 8, no comment of section 9 and no tracker block of 3.1 holds a stem the request names.
- [ ] One full broad gate on the merged tree of the batch, then the pull request.
- [ ] #2313 is still open after the merge.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** stage 1: 16 SEARCH/REPLACE blocks (Q-1 five, Q-2 one, Q-3 four, Q-4 one, T-2 one, T-3 two, T-4 one, T-5 one) and one new file (T-1) beside this contract; labels Q-1 to Q-4 and T-1 to T-5. The trackers: 2 blocks (Q-GK1, Q-GK2), so 18 in all; date placeholders 2 in the tracker blocks. T-1 8 functions, 13 cases (5 red, 8 green); mutants 9 (M1 to M9), control 1, slow 0.

**What the Captain would notice:** `/search` shows the same crew memories as before, now labelled "episode" and with stored secrets masked. A graph fact that came from the words of a memory is gone, and one from a shared row may stand in its place. A request to `GET /oracle` that names no crew member returns shared knowledge only.

## 11. What this does not change

Queries that name an agent (with a store that can search by agent), how the six shared tiers are searched, the Oracle's cap and its graph enrichment, `/recall`, the access policy of AD-607e, the protection of `GET /oracle`, the code of AD-600's directory and the dream step that should fill it, the `oracle_query` tool, and any setting.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-30, tree `83841b07e64d5f436ce621e67325c7904cc89742`)

| Claim | Evidence |
|---|---|
| Both ways to other agents' memories | `cognitive/oracle_service.py:731-752`, `:1092-1140` |
| The route's empty default, and no check on it | `routers/system.py:734-747` |
| `/search` asks for two tiers with no id; `/recall` reads the store | `commands_knowledge.py:91-93`; `commands_memory.py:54-63` |
| The Oracle's store is the runtime's | `runtime.py:3101-3110`; `cognitive_services.py:800-801` |
| Who else holds the directory | `cognitive/dreaming.py:632-640` writes; `runtime.py:3189`, `:3375` pass it on; `cognitive_services.py:881` returns it |
| The two thresholds | `episodic.py:3773` and `:4879-4884`; `config/system.yaml:122-123` |
| The Oracle's cap, and enrichment whatever the tiers | `cognitive/oracle_service.py:838`, `:846`, `:1649`; the graph is attached at `runtime.py:3595` |
| The masker's helpers | `security/secret_masking.py:221-228`, `:336-376` |
| The panel knows the type "episode" | `experience/panels.py:1163` |
| The four tests that hold the old behavior | section 2.4's lines |

## 14. Absence Verified (2026-12-30, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| No other caller asks Tier 1 without an id | Grep of every Oracle query call in `src/probos` | the callers of 2.1 | yes, except an empty id in the chain's context, which the repair covers |
| The interface does not call the route | Grep `/oracle` in `ui` | nothing | yes |
| The Oracle masks nothing | Grep `redact\|mask\|secret\|credential` in `oracle_service.py` | nothing | yes |
| The vessel's directory holds no profile | Grep `update_profile\|build_from_clusters` in `src/probos`; Grep `DreamingEngine\(` in `src/probos`; Grep `engine\._agent_id` in all Python files | the directory's own file and `dreaming.py:640`; one construction, `startup/dreaming.py:180-211`, with no `agent_id`; only tests set it from outside | yes, by reading; no live data was read |
| Nothing else asks the directory | Grep `query_experts` in `src/probos` | on the base the Oracle's one call; after Q-1 its definition only | yes |
| Nothing else passes a directory to the Oracle | Grep `expertise_directory\|OracleService\(` in `src/probos` and `tests` | one construction in `src`; one test (T-4) | yes |
| No test calls `_query_episodic` | Grep `_query_episodic` in `tests`, `scripts` | one test whose name contains the words | yes |

## 15. Prior Art and Blind Spots

No outside search: this is an access rule inside this repository, and the epic's proposal (first comment of #2310) holds the research. AD-397 made memories sovereign; BF-675 repaired the same leak in Tier 5 and named this path as "the same global recall"; BF-679 did the like for records.

- **A result that is right and is lost.** Asked of `/search`: the episodes would have vanished with a repair in the Oracle alone, with no error. T-1 and T-3 hold them.
- **AD-600 is left without a reader.** Better than a reader that opens private memories. Considered, deferred: give the dream engine an agent id, and answer "who knows about this" with a name.
- **A count.** The cap follows the number of tiers named, not of tiers that answer, so asking for less would have shortened the list with no error. T-1 holds the counts with and without a graph.
