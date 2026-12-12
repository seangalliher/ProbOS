# #1876 BF-932 residuals C, D, DOC: AD-563's pair pass and Step 7g's searches give the event loop a turn; Step 7g keeps no document

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-12 -- read-only consult, to be saved by the orchestrator as `prompts/bf932-residuals-c-d-doc.md`
**Revised by:** orchestrator (main lane), 2026-12-12 -- where the inert-inconsistency-pass finding is recorded only (#2116 Part AK, under the filing policy and the wave's discovery budget, not an issue of its own: sections 2, 8, 13 and 14); no block, claim or count changed. Revised again by the orchestrator after review rounds 1 and 2 (F1, F2, R2-F1): section 1 and the emitted docstring of block P-KL-3 state the per-pair search count as 4 for each keyword pair the detector examines (it stops at the first contradiction, so at most 20 with the default five), and section 2 no longer compares the cost of a search step with a Jaccard pair; no other block changed.
**Status:** Ready to build from main `1b72c856` after this lane's BF-1006 residuals (R2-5, R2-6, R2-7, R2-9) merge. None of their files is among these six; re-check the anchors (section 12).
**Number:** none. These are residual rows of BF-932 (#1670) (`prompts/bf-932-reply-never-waits.md:92-93`, `:3391`), recorded on #1876. Every code comment cites BF-932 and #1876. Nothing is allocated.
**Dependencies:** none.
**Estimated tests:** 5 new test functions (8 cases); 2 comment edits in an existing test file.
**Scope:** one PR, two commits, one review, one canonical full gate. Two files under `src/` change. No behaviour any consumer reads changes; only when the loop gets a turn and what Step 7g holds.
**Line endings:** `git ls-files --eol` shows `i/lf w/crlf` for `src/probos/cognitive/dreaming.py`, `src/probos/knowledge/knowledge_linter.py` and `tests/test_bf932_d1_dream_yields.py`. The blocks are LF; match after normalising. New files are LF. All new text is ASCII.

## 1. Problem

- **C.** `KnowledgeLinter._check_inconsistencies` (`knowledge_linter.py:76-101`) compares every pair within a topic with 4 regex searches for each keyword pair it examines (it stops at the first contradiction, so at most 20 with the default five, `:153-176`), and has no await. Its caller `lint_all` (`:52`, `:63`) is dream Step 10 (`dreaming.py:1553-1555`). The reviewer's 512 notes on one topic made 130,816 pair calls in 3.344 s with no turn.
- **D.** Step 7g's two breadth-first searches use `queue.pop(0)` with duplicates and no turn (`dreaming.py:1020-1028`, `:1166-1174`). Each convergence tokenises its members again (`:1206`), although `member_words` (`:1183`) holds the same sets.
- **DOC.** The per-agent load stores `"_doc": doc` (`:988`). Its only textual reader (`:1261`) reads cross-agent entries (`:1135-1137`), which never hold the key, so the fallback is always `{}`. The key keeps each document's dict and frontmatter alive while the agent's `loaded` list lives.

## 2. Solution

1. **C.** `_check_inconsistencies` becomes `async`; `lint_all` awaits it. One `LoopYield(_LINT_PAIRS_PER_YIELD)` per call (2000, the budget of Step 7g's pair loops) is checked before each pair: `await asyncio.sleep(0)` when due.
2. **D.** Both searches use `collections.deque` with `popleft()`, and check `pair_pacer.due()` at the head of each loop step. Shared words are `set.intersection(*member_words)`.
3. **DOC.** Drop `"_doc"` from the load. `:1261` reads `ce.get("frontmatter", {})`.

Rejected, heavier designs:
- **Extract one async `_connected_components` helper** for both searches. That is a refactor of a baselined class, and this residual does not need it.
- **A separate search budget constant.** A search step is one unit of the existing pair budget (D2). A step's cost depends on the node's degree, so the budget counts steps and claims no equal cost; one constant keeps the number of settings unchanged.
- **Pace `_suggest_cross_references`** (`knowledge_linter.py:126-151`). It does one dict lookup per pair and stops at 20 suggestions. Considered, deferred.
- **Fix the inert inconsistency pass** (Q1 finding). It changes lint results and needs a reader-identity decision. Recorded as Part AK of the follow-up #2116.

## 3. Decisions

- **D1.** One pacer per `_check_inconsistencies` call, spanning all topics, as Step 7g shares one `pair_pacer` across agents.
- **D2.** Search steps count on Step 7g's existing `pair_pacer`. The turn sits before `popleft()`, so each popped entry, duplicates included, is one unit.
- **D3.** DOC also rewrites `:1261`, so no code names the dropped key. The two forms are equivalent (section 11), so that rewrite has no mutant.
- **D4.** D and DOC share one commit (both edit `dreaming.py`). C is its own commit.
- **D5.** No tracker blocks. #1876's lines are ticked after the merge (section 14).

## 4. Consumers

- `KnowledgeLinter.lint_all`:
  - the only production caller is `DreamingEngine.dream_cycle` (`dreaming.py:1555`), wired by `startup/dreaming.py:102-108`, `:217-218`;
  - tests: `tests/test_ad563_knowledge_linting.py`.
- `_check_inconsistencies`: `lint_all:63` only (section 11).
- Step 7g, `DreamingEngine.dream_cycle`:
  - output read by the `DreamReport` fields;
  - the `convergence_detected` event (`:1252`);
  - `write_entry` (`:1067`, `:1224`);
  - tests: `test_bf932_d1_dream_yields.py`, `test_ad551_notebook_consolidation.py`, `test_bf1007_convergence_report_names.py`, `test_ad583_wrong_convergence.py`, `test_dreaming.py`, `test_bf1002_full_dream_complete_event.py`.

## 5. Tests

| # | Name | File | Asserts | Boundary |
|---|---|---|---|---|
| T-C | `test_c_the_same_topic_pair_pass_gives_a_turn_every_2000_pairs_and_reports_as_the_base` [`1953-pairs`, `2016-pairs`, `two-topics-2070-pairs`, `130816-pairs`] | `tests/test_bf932_residual_c_linter_yields.py` | Exact ticker turns 0, 1, 1, 65. Issues equal an independent oracle in the base's order. `total_entries_scanned` matches | A real `KnowledgeLinter`, 512 notes on one topic; about 2-4 s, no time bound |
| T-D1 | `test_d_each_step_of_the_per_agent_search_gives_a_turn_and_the_output_is_the_bases` | `tests/test_bf932_residual_d_doc_step_7g.py` | 16 turns (base 12); consolidation, archive and live note as at the base | A real `RecordsStore` (`_consolidate_on_disk`) |
| T-D2 | `test_d_a_convergence_keeps_the_bases_breadth_first_order_and_tokenises_each_note_once` | same | 24 turns (base 20). Report headings and `source_anchors` in breadth-first order (alpha, gamma, delta, beta). Shared summary `coolant`. Coherence equals the sum in that order. 4 tokenisations (base 8) | A real `dream_cycle` with the AD-551 mocks |
| T-D3 | `test_d_a_per_agent_cluster_merges_its_members_in_the_bases_breadth_first_order` | same | Primary `n-0`; observations in order n-2, n-3, n-1 | Same |
| T-DOC | `test_doc_the_per_agent_load_keeps_no_document_once_the_pass_moves_on` | same | At the first cross-agent read, at most 1 per-agent document is alive (base 3) | Same; weak references, CPython refcounting |

**Focused check** (`-n 0`):
```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf932_residual_c_linter_yields.py tests/test_ad563_knowledge_linting.py -q -n 0
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf932_residual_d_doc_step_7g.py tests/test_bf932_d1_dream_yields.py tests/test_ad551_notebook_consolidation.py tests/test_bf1007_convergence_report_names.py tests/test_ad583_wrong_convergence.py tests/test_bf1002_full_dream_complete_event.py tests/test_dreaming.py -q -n 0
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1346_admission_file_write_census.py tests/test_ad1326_config.py tests/test_ad1340_s1_eviction.py tests/test_ad593_pruning_acceleration.py tests/test_bf165_stasis_cluster.py tests/test_bf941_cold_start_detector.py tests/test_layer_boundaries.py tests/test_ad1248_slice_c_one_shape.py tests/test_bf1030_process_timing_marker.py -q -n 0
d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check
```
The third line covers the source scans that read a changed file (section 11); none can fail on this change.

## 6. Implementation

### Section 1 (commit 1): `src/probos/knowledge/knowledge_linter.py`

**P-KL-1** (`src/probos/knowledge/knowledge_linter.py`)

SEARCH:
```python
import logging
import re
from dataclasses import dataclass, field
from typing import Any

from probos.config import LintConfig

logger = logging.getLogger(__name__)
```
REPLACE:
```python
import asyncio
import logging
import re
from dataclasses import dataclass, field
from typing import Any

from probos.config import LintConfig
from probos.utils.loop_yield import LoopYield  # BF-932 (#1670), #1876 C

logger = logging.getLogger(__name__)

# #1876 C, a residual row of BF-932 (#1670): the same-topic pair pass gives the event loop a turn every this many pairs
# (a count, not a time), the budget of dream Step 7g's pair loops (cognitive/dreaming.py _STEP_7G_PAIRS_PER_YIELD).
_LINT_PAIRS_PER_YIELD = 2000
```

**P-KL-2** (`src/probos/knowledge/knowledge_linter.py`)

SEARCH:
```python
        inconsistencies = self._check_inconsistencies(entries)
```
REPLACE:
```python
        inconsistencies = await self._check_inconsistencies(entries)
```

**P-KL-3** (`src/probos/knowledge/knowledge_linter.py`)

SEARCH:
```python
    def _check_inconsistencies(self, entries: list[dict]) -> list[LintIssue]:
        """Detect contradictory keyword pairs on the same topic."""
```
REPLACE:
```python
    async def _check_inconsistencies(self, entries: list[dict]) -> list[LintIssue]:
        """Detect contradictory keyword pairs on the same topic.

        #1876 C (BF-932): each pair runs 4 regex searches for each keyword pair it examines (at most 20 with the
        default five, since it stops at the first contradiction) without an await, so a large topic held the event loop
        for the whole pass. One counter for the whole call gives the loop a turn every ``_LINT_PAIRS_PER_YIELD`` pairs;
        the pairs, their order and the issues are unchanged. ``entries`` and the topic groups are this call's own.
        """
```

**P-KL-4** (`src/probos/knowledge/knowledge_linter.py`)

SEARCH:
```python
        issues: list[LintIssue] = []
        for topic, topic_entries in by_topic.items():
            if len(topic_entries) < 2:
                continue
            for index, left in enumerate(topic_entries):
                left_content = str(left.get("content", "")).lower()
                for right in topic_entries[index + 1:]:
                    right_content = str(right.get("content", "")).lower()
```
REPLACE:
```python
        issues: list[LintIssue] = []
        pacer = LoopYield(_LINT_PAIRS_PER_YIELD)
        for topic, topic_entries in by_topic.items():
            if len(topic_entries) < 2:
                continue
            for index, left in enumerate(topic_entries):
                left_content = str(left.get("content", "")).lower()
                for right in topic_entries[index + 1:]:
                    if pacer.due():
                        await asyncio.sleep(0)  # #1876 C (BF-932): give the event loop a turn
                    right_content = str(right.get("content", "")).lower()
```

### Section 2 (commit 1): `tests/test_bf932_residual_c_linter_yields.py`

**P-T-1**: CREATE: `tests/test_bf932_residual_c_linter_yields.py`
```python
"""#1876 C, a residual row of BF-932 (#1670): AD-563's same-topic pair pass gives the event loop a turn.

A ticker task counts the turns the event loop gives other tasks while one ``lint_all`` of a real ``KnowledgeLinter``
runs. The store's ``list_entries`` returns without suspending, so every counted turn is one the pair pass gave; at the
base it gave none. The issues are compared with the base's, pair by pair, in the base's order. No assertion bounds a
duration.
"""

from __future__ import annotations

import pytest

from probos.config import LintConfig
from probos.knowledge.knowledge_linter import KnowledgeLinter
from tests.test_bf932_d1_dream_yields import _Ticker

# The contract's budget, written out: a test that read it from the module could not catch a changed budget.
_PAIRS_PER_TURN = 2000
_RISE = "Trust increased after the drill."
_FALL = "Trust decreased after the drill."


class _Store:
    """``list_entries`` returns without suspending, so it gives the loop no turn of its own."""

    def __init__(self, entries: list[dict]) -> None:
        self._entries = entries

    async def list_entries(self, prefix: str) -> list[dict]:
        assert prefix == "notebooks"
        return self._entries


def _entries(topics: int, per_topic: int) -> list[dict]:
    """``per_topic`` notes of each topic, one author; even notes say "increased", odd notes "decreased"."""
    return [
        {
            "path": f"notebooks/t{topic}-{k:03d}.md",
            "frontmatter": {"topic": f"t{topic}", "author": "Chapel", "department": "Medical"},
            "content": _RISE if k % 2 == 0 else _FALL,
        }
        for topic in range(topics)
        for k in range(per_topic)
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("topics", "per_topic", "turns"),
    [(1, 63, 0), (1, 64, 1), (2, 46, 1), (1, 512, 65)],
    ids=["1953-pairs", "2016-pairs", "two-topics-2070-pairs", "130816-pairs"],
)
async def test_c_the_same_topic_pair_pass_gives_a_turn_every_2000_pairs_and_reports_as_the_base(
    topics: int, per_topic: int, turns: int,
) -> None:
    """One counter for the whole pass: two topics of 1,035 pairs give one turn between them. The 512-note case is the
    Diff Reviewer's stress fixture (130,816 pair calls)."""
    pairs = topics * (per_topic * (per_topic - 1) // 2)
    assert turns == pairs // _PAIRS_PER_TURN  # premise: the expected count is the written-out budget's
    linter = KnowledgeLinter(_Store(_entries(topics, per_topic)), LintConfig(min_coverage_per_department=0))
    async with _Ticker() as ticker:
        before = ticker.turns
        report = await linter.lint_all()
        given = ticker.turns - before
    assert given == turns
    expected = [
        (
            f"Topic 't{topic}' has contradictory terms 'increased' and 'decreased'",
            [f"notebooks/t{topic}-{i:03d}.md", f"notebooks/t{topic}-{j:03d}.md"],
        )
        for topic in range(topics)
        for i in range(per_topic)
        for j in range(i + 1, per_topic)
        if (j - i) % 2 == 1
    ]
    assert [(issue.description, issue.affected_paths) for issue in report.inconsistencies] == expected
    assert report.total_entries_scanned == topics * per_topic
```

Commit 1 subject: `Give the event loop a turn in AD-563's same-topic pair pass (#1876 C, BF-932)`. Body ends `Refs #1876.`

### Section 3 (commit 2): `src/probos/cognitive/dreaming.py`

**P-DR-1** (`src/probos/cognitive/dreaming.py`)

SEARCH:
```python
import time
from collections import Counter
from collections.abc import Callable
```
REPLACE:
```python
import time
from collections import Counter, deque
from collections.abc import Callable
```

**P-DR-2** (`src/probos/cognitive/dreaming.py`)

SEARCH:
```python
                            if doc and fp is not None:
                                loaded.append({**ent, "_content": doc.get("content", ""), "_doc": doc, "_fp": fp})
```
REPLACE:
```python
                            if doc and fp is not None:
                                # #1876 DOC (BF-932): no "_doc"; nothing read it, and it kept each document alive.
                                loaded.append({**ent, "_content": doc.get("content", ""), "_fp": fp})
```

**P-DR-3** (`src/probos/cognitive/dreaming.py`)

SEARCH:
```python
                        if not adj[start]:
                            continue
                        queue = [start]
                        component: list[int] = []
                        while queue:
                            node = queue.pop(0)
```
REPLACE:
```python
                        if not adj[start]:
                            continue
                        # #1876 D (BF-932): a deque pops from the front in O(1) (list.pop(0) moved every queued entry)
                        # and in the same order; each step of the search counts on the pair budget.
                        queue = deque([start])
                        component: list[int] = []
                        while queue:
                            if pair_pacer.due():
                                await asyncio.sleep(0)  # #1876 D (BF-932): give the event loop a turn
                            node = queue.popleft()
```

**P-DR-4** (`src/probos/cognitive/dreaming.py`)

SEARCH:
```python
                        if start in cross_visited or not cross_adj[start]:
                            continue
                        queue = [start]
                        component: list[int] = []
                        while queue:
                            node = queue.pop(0)
```
REPLACE:
```python
                        if start in cross_visited or not cross_adj[start]:
                            continue
                        queue = deque([start])  # #1876 D (BF-932): as in the per-agent search
                        component: list[int] = []
                        while queue:
                            if pair_pacer.due():
                                await asyncio.sleep(0)  # #1876 D (BF-932): give the event loop a turn
                            node = queue.popleft()
```

**P-DR-5** (`src/probos/cognitive/dreaming.py`)

SEARCH:
```python
                            # Intersection content
                            word_sets = [text_to_words(ce["_content"]) for ce in cluster_entries]
                            shared_words = set.intersection(*word_sets) if word_sets else set()
```
REPLACE:
```python
                            # Intersection content. #1876 D (BF-932): the word sets built above, in the component's
                            # order (member_words), not one more tokenisation per member.
                            shared_words = set.intersection(*member_words) if member_words else set()
```

**P-DR-6** (`src/probos/cognitive/dreaming.py`)

SEARCH:
```python
                                for ce in cluster_entries:
                                    _fm = ce.get("frontmatter", ce.get("_doc", {}).get("frontmatter", {}))
```
REPLACE:
```python
                                for ce in cluster_entries:
                                    # #1876 DOC: a cross-agent entry never held "_doc", so the old fallback was {}
                                    _fm = ce.get("frontmatter", {})
```

### Section 4 (commit 2): `tests/test_bf932_residual_d_doc_step_7g.py`

**P-T-2**: CREATE: `tests/test_bf932_residual_d_doc_step_7g.py`
```python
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
```

### Section 5 (commit 2): `tests/test_bf932_d1_dream_yields.py`

**P-T1-1** (`tests/test_bf932_d1_dream_yields.py`)

SEARCH:
```python
    A turn is each ``sleep`` of Step 7g (both budgets set to 1, so each read, word set and pair gives one), the
    consolidation write's return (with auto_commit on, write_entry awaits git and the indexer after its file write)
    and each archive rename's ``git add -A``. At turn ``at_turn`` the target note is revised through the real
```
REPLACE:
```python
    A turn is each ``sleep`` of Step 7g (both budgets set to 1, so each read, word set, pair and step of a search gives
    one), the consolidation write's return (with auto_commit on, write_entry awaits git and the indexer after its file
    write) and each archive rename's ``git add -A``. At turn ``at_turn`` the target note is revised through the real
```

**P-T1-2** (`tests/test_bf932_d1_dream_yields.py`)

SEARCH:
```python
    # Turn 9 is the step's last before its write: 3 reads, 3 word sets, then the third pair's turn.
```
REPLACE:
```python
    # Turn 9 is the third pair's turn (3 reads, 3 word sets, 3 pairs); the search's 4 turns follow, then the check.
```

Commit 2 subject: `Step 7g: deque searches with a turn, reused word sets, no kept document (#1876 D, DOC, BF-932)`. Body ends `Refs #1876.`

## 7. Mutation table (to execute; not yet run: this consult was read-only)

| # | Mutant | Killed by |
|---|---|---|
| MC1 | The linter's `if pacer.due(): await asyncio.sleep(0)` removed | T-C[2016-pairs], [two-topics-2070-pairs], [130816-pairs] |
| MC2 | `_LINT_PAIRS_PER_YIELD = 1000` | T-C[1953-pairs] (1 vs 0), [2016-pairs] (2 vs 1) |
| MC3 | `_LINT_PAIRS_PER_YIELD = 4000` | T-C[2016-pairs], [130816-pairs] |
| MC4 | The pacer created inside the topic loop | T-C[two-topics-2070-pairs] (0 vs 1) |
| MD1 | The per-agent search's turn removed | T-D1 (12 vs 16) |
| MD2 | The cross-agent search's turn removed | T-D2 (20 vs 24) |
| MD3 | Cross-agent `popleft()` to `pop()` | T-D2 (headings, `source_anchors`) |
| MD4 | Per-agent `popleft()` to `pop()` | T-D3 (observations n-3, n-1, n-2) |
| MD5 | `word_sets = [text_to_words(...) ...]` restored | T-D2 (8 tokenisations vs 4) |
| MD6 | `set.intersection` to `set.union` | T-D2 (`coolant` summary) |
| MDOC1 | `"_doc": doc` restored at the load | T-DOC (3 alive vs at most 1) |

- **`:1261` revert:** an equivalent mutant (no entry holds `"_doc"`, section 11), so no test.
- **Campaign of record:** the Builder runs MC1-MDOC1 on an overlay of the six files on the build base and records each file's sha256. Rerun a mutant only if its file differs.

## 8. What This Does NOT Change

- The linter's results. `_check_coverage_gaps` and `_suggest_cross_references` are untouched (the latter considered, deferred).
- The fact that the inconsistency pass reads `content` that `list_entries` never supplies. Recorded as Part AK of #2116.
- Step 7g's budgets (`_STEP_7G_READS_PER_YIELD`, `_STEP_7G_PAIRS_PER_YIELD`), its fingerprint checks, writes, archive renames and report names.
- `LoopYield`, `RecordsStore`, `config`, and the architecture baseline.
- PROGRESS.md, DECISIONS.md and the roadmap (D5).

## 9. Acceptance Criteria

- T-C, T-D1, T-D2, T-D3 and T-DOC pass in the section 5 commands, and every existing test in those commands still passes.
- `check_architecture_principles.py --check` is green with no baseline change.
- Each mutant in section 7 is killed by the named test.
- One canonical full gate, with a receipt.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Properties for the Diff Reviewer**
1. Only the six files change. No new dependency (`collections` is stdlib; `LoopYield` already exists).
2. With no turn taken, every result is the base's:
   - the linter's issues, their order and their paths;
   - each component's order (deque `popleft` plus `extend` of the same set);
   - `shared_words` (`member_words[k]` is the set `text_to_words` returned for `cluster_entries[k]`);
   - `_fm`.
3. Each new `await` sits at the head of a loop body over that call's own locals. Nothing between a Step 7g fingerprint check and its write gains an await.
4. `_check_inconsistencies` has exactly one caller, which awaits it.
5. The per-agent loaded items keep `path`, `frontmatter`, `_content` and `_fp`: every key a later line reads (`:1035-1037`, `:1042-1047`, `:1056-1059`, `:1067-1072`, `:1079-1087`).
6. ASCII only; CRLF preserved in the working copies.

**PR body:** "#1876 BF-932 residuals C, D, DOC.
- C: AD-563's same-topic pair pass gives the event loop a turn every 2,000 pairs.
- D: Step 7g's two breadth-first searches pop from a deque and give a turn on the pair budget; a convergence's shared words reuse the word sets already built.
- DOC: Step 7g's per-agent load no longer keeps each document.

Results are unchanged; only when the loop gets a turn and what the step holds. Refs #1876."

## 10. Verified Against Codebase (2026-12-12, base `1b72c856`; line numbers are the base's)

```
git rev-parse HEAD -> 1b72c85665ebdd89be5b97cfe71869e877b9b006; git status --short -> clean
src/probos/knowledge/knowledge_linter.py 5-12 imports and logger; 45 class; 52 lint_all (async); 58 list_entries("notebooks");
  63 self._check_inconsistencies(entries); 76-77 def + docstring; 84-101 pair loop (89, 91 content reads); 126-151 cross refs
  (149 cap 20); 153-176 _detect_pair_inconsistency (161 keyword loop, 4 _contains_word calls); 178-179 _contains_word
src/probos/utils/loop_yield.py 12-29 LoopYield (due True on every every-th unit)
src/probos/config_models/operations.py 493-504 LintConfig (5 keyword pairs)
src/probos/cognitive/dreaming.py 10 import asyncio; 13 from collections import Counter; 20 similarity import; 59 LoopYield;
  68-69 _STEP_7G_READS_PER_YIELD = 16, _STEP_7G_PAIRS_PER_YIELD = 2000; 72-86 _reads_as_loaded; 954 7g gate; 969-970 pacers;
  977-990 per-agent load (988 "_doc"); 997-1011 word sets, pairs; 1013-1030 per-agent search (1020 queue = [start], 1023 pop(0));
  1032-1095 consolidate (1052-1065 stale check, 1074-1081 per-other check); 1126-1139 cross load (1135-1137 no "_doc");
  1144-1160 cross word sets, pairs; 1162-1174 cross search (1166, 1169); 1183 member_words; 1184-1191 coherence;
  1205-1207 word_sets, set.intersection; 1244 enrich_convergence_report; 1252 convergence_detected; 1260-1261 _fm fallback;
  1553-1555 lint_all call (Step 10); 3392 asyncio.sleep(1.0) in _monitor_loop
src/probos/cognitive/similarity.py 4-14 jaccard_similarity; 17-19 text_to_words
src/probos/cognitive/anchor_provenance.py 116-133 enrich_convergence_report (source_anchors in entry order)
src/probos/config_models/cognition.py 110-115 consolidation 0.6/min 2, convergence 0.5/3 agents/2 depts
src/probos/config_models/core.py 160-161 loop_stall_warn_seconds default 1.0
src/probos/knowledge/records_store.py 1514-1555 read_entry returns {"frontmatter","content","path"}; 1572 list_entries;
  1617 pacer; 1655 entry = {"path","frontmatter"}
src/probos/startup/dreaming.py 102-108 KnowledgeLinter(records_store=...); 217-218 set_knowledge_linter
tests/test_ad563_knowledge_linting.py 12-18 fake store; 21-37 _entry with "content"; 12 tests, all through lint_all
tests/test_bf932_d1_dream_yields.py 30-33 budgets; 43-63 _Ticker; 66-84 fixture; 123-141 turn test (140 words[2*notes-1]);
  279 _CONSOLIDATED_ALPHA; 285-296 _StepTurns; 312-358 _consolidate_on_disk (318 docstring; 348-350 patches);
  363-374 any-turn; 381-382 turn 9; 423-438 any-turn (self-containing frontmatter)
tests/test_ad551_notebook_consolidation.py 25-45 _make_records_store; 48-84 _make_engine; 87-94 _entry; 97-101 _read_result
docs/development/architecture-baseline.yaml 535-539 srp-size DreamingEngine (lines, methods)
scripts/check_architecture_principles.py 187-188 SRP thresholds 500/15; 558-584 srp-size (body_lines detail only, 579)
pyproject.toml 190 timeout = 180; 196 addopts -n 16 --dist=loadfile
git ls-files --eol: dreaming.py, knowledge_linter.py, test_bf932_d1_dream_yields.py, test_ad563_knowledge_linting.py i/lf w/crlf
```

## 11. Absence Verified (2026-12-12)

| Claim | Search run | Found | Holds |
|---|---|---|---|
| `"_doc"` has no reader beyond `:1261`, whose entries never hold it | `["']_doc["']` over the whole tree, `*.py` | `dreaming.py:988` (write), `:1261` (read on cross-agent items built at `:1135-1137`) | yes |
| `_check_inconsistencies` has one caller; no test calls or patches it | `_check_inconsistencies\|_detect_pair_inconsistency\|KnowledgeLinter\|lint_all\|knowledge_linter` over the whole tree, `*.py` | `knowledge_linter.py:63,76,92`; `dreaming.py:1555`; `startup/dreaming.py:102-105`; `test_ad563` (`lint_all` only) | yes |
| The only async `list_entries` is RecordsStore's, which carries no `content` | `def list_entries` in `src`; read `records_store.py:1655` | `records_store.py:1572`; `skill_catalog.py:339` (sync, unrelated) | yes |
| `deque` is unused in `dreaming.py` | `deque\|queue\b` in `dreaming.py` | `:1020-1028`, `:1166-1174`; `:2285-2312` (another method's local list) | yes |
| Only Step 7g sleeps in `dream_cycle` | `asyncio\.sleep` in `dreaming.py` | 7 Step 7g lines (`:979,1000,1006,1129,1147,1153,1188`); `:3392` (`_monitor_loop`) | yes |
| Only Step 7g reads Records in `dreaming.py`; `text_to_words` has 3 call sites | `read_entry\|list_entries`; `text_to_words` in `dreaming.py` | `:956,984,1131`; `:1001,1148,1206` | yes |
| `measure_7g_loop_hold` is not in the tree | `measure_7g_loop_hold`, whole tree, all files | none | yes |
| Source scans that read a changed file | `dreaming\.py\|knowledge_linter\.py\|getsource\((dreaming\|DreamingEngine\|KnowledgeLinter\|knowledge_linter)\|cognitive/dreaming` in `tests`; string literals naming `sleep(0`, `pop(0`, `popleft`, `deque`, `LoopYield`, `_check_inconsistencies`, `knowledge_linter`, `probos.knowledge`, `knowledge/` in `tests`; `sleep\|dreaming\|knowledge_linter` in `ad1343_seam_census.py` and `test_ad1343_stop_seam_inventory.py` | `test_ad551:489-493` (`self._records_store`, the `getattr` chain); `test_ad593:119-283` (prune names); `test_ad1326_config:218-226` (imports from `config_models.cognition`); `test_ad1340_s1_eviction:612-622` (reason literals); `test_bf165:89-103`; `test_bf941:239` (`create_thread`); `test_ad1346_admission_file_write_census:272` (`dream_cycle`, `rename`; `FILE_WRITE_METHODS` `fixtures/ad1346_file_write_census.py:39` holds no added name); `test_layer_boundaries:42` (utils importable everywhere); the literal hits are unrelated (records_store, archive and erasure censuses; `test_ad1378_s1_hearing_tool:853-856` mutates its own source) | none can fail on this change; all run in section 5 |
| No line-count ratchet; no baseline row for `KnowledgeLinter` | `body_lines\|grew\|growth\|ratchet` in the checker; `cognitive\.dreaming\|knowledge\.knowledge_linter` in the baseline | `:579` (detail only); baseline `:536` only | yes |
| New names are free | `test_c_the_same_topic\|test_d_each_search\|test_d_a_convergence_lists\|test_doc_the_per_agent\|_LINT_PAIRS_PER_YIELD\|bf932_residual` over the whole tree | none | yes |
| No ruff, black, mypy or line-length config | `line-length\|\[tool\.(ruff\|black\|mypy\|isort)` in `pyproject.toml` | none | yes |

## 12. Check again at build time

- Re-grep every SEARCH anchor in section 6 on the build base. Each must match once in the CRLF-normalised file, at its turn.
- Confirm the BF-1006 residuals PR edited none of the six files. If it did, re-anchor.
- If T-D2 or T-D3 fails on the base's order (`git stash`-free check: run the mutant MD3 or MD4 overlay), stop and report the observed order. Do not change the expected order to match.
- Record T-C[130816-pairs]'s wall time in the build report.

## 13. Prior Art and Blind Spots

- **External prior art:** skipped. This is ProbOS-specific loop pacing. `collections.deque` is the standard library's documented O(1) `popleft`. No reference-project review applies (checked 2026-12-12).
- **Blind spot 1: the inconsistency pass is inert on the vessel** (`knowledge_linter.py:89,91` against `records_store.py:1655`). Not fixed here; recorded as Part AK of #2116 (P3).
- **Blind spot 2:** `_suggest_cross_references` has the same quadratic shape for a single-author topic, at one dict lookup per pair. Considered, deferred.
- **Blind spot 3:** the DOC saving is small: one agent's document and frontmatter dicts; the content string is shared with `_content`.

## 14. Rollout

There is nothing to deploy beyond the next restart. At today's sizes the vessel shows no difference: C adds 0 turns at 348 pairs, searches are tiny, and no loop approaches the sampler's 1 s threshold. `measure_7g_loop_hold` is not in the tree. The evidence is section 5. The live check after a restart:
1. A dream completes.
2. The Step 10 and Step 7g lines appear as before.
3. No `BF-932: event loop blocked` warning names `knowledge_linter.py` or the Step 7g search lines.

This batch does not measure Step 7g's write phases (item L) and makes no claim about the vessel's loop holds.

**On #1876, after the merge** (tick each line, with this note):
- **C:** "Fixed in PR #<n> (`<merge>`). The pair pass gives a turn every 2,000 pairs, with one counter per call. Proved by exact turn counts on a real `KnowledgeLinter` (0, 1, 1 and 65 at 1,953, 2,016, 2x1,035 and 130,816 pairs) with issues identical to the base's. Does not prove anything on the vessel: 348 pairs give no turn, and the pass compares empty content there (recorded as Part AK of #2116)."
- **D:** "Fixed in PR #<n>. Both searches pop from a deque and give a turn on the pair budget; shared words reuse the built word sets. Proved by turn counts (16 vs 12, 24 vs 20) and by pinned breadth-first order in a convergence report and a per-agent merge. Not measured on live notes."
- **DOC:** "Fixed in PR #<n>. The per-agent load keeps no document; the `:1261` fallback was always `{}` because cross-agent entries never held `_doc`. Proved by weak references (at most 1 alive vs 3). The saving is small."
