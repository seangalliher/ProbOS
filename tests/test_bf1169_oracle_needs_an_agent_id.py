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
