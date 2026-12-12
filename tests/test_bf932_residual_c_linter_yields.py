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
