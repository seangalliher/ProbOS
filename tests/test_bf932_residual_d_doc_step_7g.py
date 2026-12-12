"""#1876 D and DOC, residual rows of BF-932 (#1670): dream Step 7g's searches, its shared words and its load.

D: each breadth-first search pops from a ``collections.deque`` (``list.pop(0)`` moved every queued entry) and gives the
event loop a turn on the pair budget; a convergence's shared words are taken from the word sets the step already
built. Every component keeps the base's order, so every report is the base's. DOC: the per-agent load keeps no
document; the one reader of ``"_doc"`` read cross-agent entries, which never held it. No assertion bounds a duration.
"""

from __future__ import annotations

import gc
import weakref
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import pytest

from probos.cognitive import dreaming
from probos.cognitive.similarity import jaccard_similarity, text_to_words
from tests.test_ad551_notebook_consolidation import _entry, _make_engine, _make_records_store, _read_result
from tests.test_bf932_d1_dream_yields import _CONSOLIDATED_ALPHA, _StepTurns, _consolidate_on_disk

# Over 0.5 and 0.6 (the convergence and per-agent thresholds) only alpha-gamma, alpha-delta and delta-beta: 3 of 5
# words each. Alpha-beta and gamma-delta share 2 of 6, gamma-beta 1 of 7.
_NOTES = (
    ("alpha", "medical", "reactor coolant pressure nominal"),
    ("beta", "science", "coolant nominal pump turbine"),
    ("gamma", "medical", "reactor coolant pressure valve"),
    ("delta", "science", "reactor coolant nominal pump"),
)
# Breadth-first from alpha (listed first): alpha, its neighbours gamma and delta, then delta's neighbour beta. A stack
# would give alpha, delta, beta, gamma; the listing order is alpha, beta, gamma, delta.
_BREADTH_FIRST = ["alpha", "gamma", "delta", "beta"]


@pytest.mark.asyncio
async def test_d_each_step_of_the_per_agent_search_gives_a_turn_and_the_output_is_the_bases(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Three similar notes of one agent in a real RecordsStore, both budgets set to 1. The base gave 12 turns: 3 reads,
    3 word sets, 3 pairs, the consolidation write and 2 archive renames. The search pops 4 entries (the start, its two
    neighbours, then the third again, which it skips), one turn each: 16."""
    seen = await _consolidate_on_disk(tmp_path, monkeypatch)
    assert seen["turns"] == 16
    assert seen["report"].notebook_consolidations == 1
    assert seen["archived"] == ["n-0.md", "n-1.md"]
    assert seen["live"] == {"n-2.md": _CONSOLIDATED_ALPHA}


@pytest.mark.asyncio
async def test_d_a_convergence_keeps_the_bases_breadth_first_order_and_tokenises_each_note_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One note per agent, so no per-agent pass runs; both budgets set to 1. The base gave 20 turns: 4 reads, 4 word
    sets, 6 pairs and 6 coherence pairs; the search pops 4 entries, one turn each: 24. The report lists the members
    breadth-first, its shared words are the notes' one common word, and each note is tokenised once (the base
    tokenised the four members again)."""
    entries = [_entry(f"notebooks/{agent}/n.md", author=agent, dept=dept) for agent, dept, _ in _NOTES]
    read_map = {f"notebooks/{agent}/n.md": _read_result(f"notebooks/{agent}/n.md", text) for agent, _, text in _NOTES}
    store = _make_records_store(entries, read_map)
    engine = _make_engine(records_store=store)
    events: list[tuple[str, dict]] = []
    engine._emit_event_fn = lambda event_type, data: events.append((event_type, data))
    state = {"turns": 0}
    tokenised: list[str] = []

    async def _on_turn() -> None:
        state["turns"] += 1

    def _words(text: str) -> set[str]:
        tokenised.append(text)
        return text_to_words(text)

    monkeypatch.setattr(dreaming, "_STEP_7G_READS_PER_YIELD", 1)
    monkeypatch.setattr(dreaming, "_STEP_7G_PAIRS_PER_YIELD", 1)
    monkeypatch.setattr(dreaming, "asyncio", _StepTurns(_on_turn))
    monkeypatch.setattr(dreaming, "text_to_words", _words)
    report = await engine.dream_cycle()

    assert report.convergence_reports_generated == 1
    assert state["turns"] == 24
    assert sorted(tokenised) == sorted(text for _, _, text in _NOTES)
    (content,) = [
        call.kwargs["content"]
        for call in store.write_entry.call_args_list
        if str(call.kwargs.get("path", "")).startswith("reports/convergence/")
    ]
    depts = {agent: dept for agent, dept, _ in _NOTES}
    assert [line for line in content.splitlines() if line.startswith("### ")] == [
        f"### {agent} ({depts[agent]})" for agent in _BREADTH_FIRST
    ]
    assert content.endswith("## Convergent Finding\n\ncoolant\n")
    (data,) = [data for event_type, data in events if event_type == "convergence_detected"]
    assert [anchor["agent"] for anchor in data["source_anchors"]] == _BREADTH_FIRST
    texts = {agent: text for agent, _, text in _NOTES}
    total, pairs = 0.0, 0
    for i, left in enumerate(_BREADTH_FIRST):
        for right in _BREADTH_FIRST[i + 1:]:
            total += jaccard_similarity(text_to_words(texts[left]), text_to_words(texts[right]))
            pairs += 1
    assert data["coherence"] == total / pairs  # the sum runs in the component's order, as at the base


@pytest.mark.asyncio
async def test_d_a_per_agent_cluster_merges_its_members_in_the_bases_breadth_first_order() -> None:
    """One agent, the four texts above as n-0 to n-3, one timestamp: the sort by time keeps the search's order, so the
    primary is n-0 and the others follow breadth-first (n-2, n-3, n-1); a stack would give n-3, n-1, n-2."""
    paths = [f"notebooks/alpha/n-{k}.md" for k in range(4)]
    texts = [text for _, _, text in _NOTES]
    entries = [_entry(path, author="alpha", dept="medical") for path in paths]
    read_map = {path: _read_result(path, text) for path, text in zip(paths, texts)}
    store = _make_records_store(entries, read_map)
    report = await _make_engine(records_store=store).dream_cycle()
    assert report.notebook_consolidations == 1
    (call,) = [
        call for call in store.write_entry.call_args_list
        if str(call.kwargs.get("message", "")).startswith("AD-551: Consolidated")
    ]
    assert call.kwargs["path"] == paths[0]
    observations = "\n\n---\n\n".join([texts[2], texts[3], texts[1]])
    assert call.kwargs["content"] == f"{texts[0]}\n\n## Consolidated Observations\n\n{observations}"


class _Doc(dict):
    """A read result a weak reference can follow (a plain dict cannot be weakly referenced)."""


@pytest.mark.asyncio
async def test_doc_the_per_agent_load_keeps_no_document_once_the_pass_moves_on() -> None:
    """Three agents in two departments, every note unique (no cluster). Each read returns a fresh document and the
    test keeps only a weak reference to the first read of each note. At the cross-agent pass's first read the
    per-agent pass is over: the base's last agent still held its 3 documents through ``"_doc"``; now at most one is
    alive, the one the step's ``doc`` variable last held. CPython frees a dict when its last reference goes."""
    plan = (("alpha", "medical", 2), ("beta", "science", 2), ("gamma", "science", 3))
    entries = [
        _entry(f"notebooks/{agent}/n-{k}.md", author=agent, dept=dept)
        for agent, dept, count in plan
        for k in range(count)
    ]
    store = _make_records_store(entries, {})
    first_reads: dict[str, Any] = {}
    alive_at_cross_pass: list[list[str]] = []

    async def _read(path: str, reader_id: str = "system", **_kw: Any) -> _Doc:
        if path in first_reads and not alive_at_cross_pass:
            gc.collect()
            alive_at_cross_pass.append(sorted(p for p, ref in first_reads.items() if ref() is not None))
        doc = _Doc(path=path, content=path, frontmatter={"author": path.split("/")[1]})
        first_reads.setdefault(path, weakref.ref(doc))
        return doc

    store.read_entry = AsyncMock(side_effect=_read)
    report = await _make_engine(records_store=store).dream_cycle()
    assert report.notebook_consolidations == 0
    assert len(alive_at_cross_pass) == 1  # premise: the cross-agent pass ran and read a note again
    assert len(alive_at_cross_pass[0]) <= 1
