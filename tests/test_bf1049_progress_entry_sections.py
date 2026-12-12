"""BF-1049 (#2127): a design request reaches the entries of PROGRESS.md that it describes.

``CodebaseIndex.read_doc_sections`` built a document's sections from its ``##`` and ``###`` lines and scored each
section's heading against the request's words with a substring test. PROGRESS.md records every change as one bold
line at column 0 under a handful of era headings, so no entry was a section, and a short word of a natural-language
request ("a", "by", "in") matched every heading and returned a tail section in place of the entries. An entry's bold
headline is short and a request says what the entry holds, so an entry log is scored on each section's text as well.

Real here: ``CodebaseIndex.build()`` over a temporary project whose ``PROGRESS.md`` has the real file's shape (a
title, bold entry lines newest first with bullets under each, then era headings with tables), the real
``read_doc_sections`` and ``query``, ``ArchitectAgent.perceive`` over that index, and the repository's own
``PROGRESS.md`` copied into a temporary project. Faked: the agent's runtime and LLM client, as in
``tests/test_architect_agent.py``. Nothing is faked between the document and the text the reader returns, and no
test builds a list of sections by hand.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos.cognitive.architect import ArchitectAgent
from probos.cognitive.codebase_index import CodebaseIndex
from probos.cognitive.llm_client import BaseLLMClient
from probos.runtime import ProbOSRuntime
from probos.types import IntentMessage

_REPO_PROGRESS = Path(__file__).resolve().parent.parent / "PROGRESS.md"

# The issue's 23-word request; ArchitectAgent.perceive() hands the reader ``feature.lower().split()``.
_REQUEST = (
    "a searchable crew roster that finds a collaborator by name, post, department, rank and open work, "
    "and shows availability unknown instead of offline"
)

# A PROGRESS.md-shaped document with invented numbers: a title, bold entry lines newest first (each with bullets
# under it and a blank line after it), then era headings with tables. As in the real file, the newest entry's
# headline is short and its bullets say what it did, and an older entry's headline shares more of the request's
# words than the newest entry's does.
_NEWEST = "BF-9003 (2026-12-12), #9003 -- find a collaborator, and tell unknown from none; UI only."
_MIDDLE = (
    "AD-9002 S1 (2026-12-10), #9002 -- after a stasis a restored conclusion stays visible; "
    "recall recency does not shrink."
)
_OLDER = "AD-9001 (2026-12-09), #9001 -- the crew roster report finds each post and name once."
_OLDEST = "AD-9000 (2026-12-08), #9000 -- the crew list is sorted by callsign."
_ARCHIVED = "Recent eras (archived):"
_COMMERCIAL = "Era VI -- Commercial Bridge (Waves 105-128, May 2026)"
_LANDED = "What landed (this era)"
_NET_NEW = "Net new tests this era:"
_OPEN = "What's open (forcing-function deferrals)"
_CLOSING = "Era VI -- Closing Notes"

_E1 = [
    f"**{_NEWEST}**",
    "- **A crew roster that can be searched and does not guess.** The Crew roster has a labelled search over name, "
    "post, department, rank and open work. A failed crew-list read now says so, with Retry, instead of waiting for "
    'ever. A crew member with no presence reading shows "Availability unknown", never "Offline".',
    "- **Shared pieces.** One wording for loading, empty and failed reads, from AD-9002 S1.",
    "- Tests `tests/test_bf9003_roster.py` (4).",
    "",
]
_E2 = [
    f"**{_MIDDLE}**",
    "- **Readers.** An age is counted in vessel-active time.",
    "- **Kept on wall time.** Every age label.",
    "",
]
_E3 = [
    f"**{_OLDER}**",
    "- **Change.** One report.",
    "- Tests `tests/test_ad9001_report.py` (2).",
    "",
]
_E4 = [
    f"**{_OLDEST}**",
    "- **Change.** One sort key.",
    "",
]
_ARCHIVE = [f"**{_ARCHIVED}**", "- [Era I -- Genesis](progress-era-1-genesis.md)", "", "----", ""]
_COMMERCIAL_SECTION = [f"## {_COMMERCIAL}", ""]
_LANDED_SECTION = [
    f"### {_LANDED}",
    "",
    "| Wave | AD/BF | Summary |",
    "|------|-------|---------|",
    "| 105 | AD-641g v1 | pipeline foundation |",
    "",
]
_NET_NEW_SECTION = [f"**{_NET_NEW}** about 145.", ""]
_OPEN_SECTION = [
    f"### {_OPEN}",
    "",
    "| AD | Forcing function |",
    "|----|------------------|",
    "| AD-574c-ii | DM conversation convergence |",
    "",
]
_CLOSING_SECTION = [f"## {_CLOSING}", "", "- **Commercial overlay seam is live.** The registry state is exposed."]
_PROGRESS = (
    ["# ProbOS Progress", ""]
    + _E1 + _E2 + _E3 + _E4 + _ARCHIVE
    + _COMMERCIAL_SECTION + _LANDED_SECTION + _NET_NEW_SECTION + _OPEN_SECTION + _CLOSING_SECTION
)

# A heading document whose sections hold bold field labels, as DECISIONS.md and the roadmap do.
_MEDICAL = [
    "## AD-1: Medical Team",
    "",
    "**Date:** 2026-01-01",
    "**Decision.** The medical team reads vitals from the sensors.",
    "",
]
_SECURITY = ["## AD-2: Security Team", "", "**Date:** 2026-01-02", "**Decision.** The security team handles threats."]
_DECISIONS = ["# Architecture Decisions", ""] + _MEDICAL + _SECURITY

# Shapes of line that are and are not entries.
_SHAPES = [
    "# Log",
    "",
    "**AD-1 (2026-01-01) -- a real entry with *emphasis* inside.** A body on the same line.",
    "- **Cause.** a bullet label",
    "  **Indented bold.** text",
    "** spaced marker**",
    "***bold italic***",
    "**no closing marker on this line",
    "text with **bold** in the middle",
    "**AD-2 (2026-01-02) -- the last entry.**",
]

_CREW_STRUCTURE = ["## Crew Structure", "", "The crew is organised in departments.", ""]
_ROADMAP = ["# Roadmap", ""] + _CREW_STRUCTURE + ["## Build Phases", "", "Phase 31 -- Security Team."]


def _text(lines: list[str]) -> str:
    return "\n".join(lines) + "\n"


def _line(lines: list[str], raw: str) -> int:
    """The 1-indexed number of the line ``raw`` in ``lines``."""
    return lines.index(raw) + 1


def _project(tmp_path: Path, documents: dict[str, str]) -> CodebaseIndex:
    """A project root holding the given documents, indexed by the real ``build()``."""
    source_root = tmp_path / "src" / "probos"
    source_root.mkdir(parents=True)
    (source_root / "__init__.py").write_text('"""Init."""\n', encoding="utf-8")
    for rel, text in documents.items():
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    index = CodebaseIndex(source_root=source_root)
    index.build()
    return index


def _read(index: CodebaseIndex, document: str, words: list[str], max_lines: int = 50) -> list[str]:
    """The lines ``read_doc_sections`` returns for ``words`` from the project's ``document``."""
    return index.read_doc_sections(f"docs:{document}", words, max_lines=max_lines).splitlines()


def test_a_bold_entry_line_of_progress_md_is_a_section_named_by_its_lead_in(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})

    meta = index._file_tree["docs:PROGRESS.md"]

    assert meta["docstring"] == "ProbOS Progress"
    assert meta["entry_log"] is True
    assert [(s["name"], s["line"], s.get("entry", False)) for s in meta["sections"]] == [
        (_NEWEST, _line(_PROGRESS, f"**{_NEWEST}**"), True),
        (_MIDDLE, _line(_PROGRESS, f"**{_MIDDLE}**"), True),
        (_OLDER, _line(_PROGRESS, f"**{_OLDER}**"), True),
        (_OLDEST, _line(_PROGRESS, f"**{_OLDEST}**"), True),
        (_ARCHIVED, _line(_PROGRESS, f"**{_ARCHIVED}**"), True),
        (_COMMERCIAL, _line(_PROGRESS, f"## {_COMMERCIAL}"), False),
        (_LANDED, _line(_PROGRESS, f"### {_LANDED}"), False),
        (_NET_NEW, _line(_PROGRESS, f"**{_NET_NEW}** about 145."), True),
        (_OPEN, _line(_PROGRESS, f"### {_OPEN}"), False),
        (_CLOSING, _line(_PROGRESS, f"## {_CLOSING}"), False),
    ]


def test_only_a_bold_line_at_column_0_with_a_closing_marker_is_an_entry(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_SHAPES)})

    sections = index._file_tree["docs:PROGRESS.md"]["sections"]

    assert [(s["name"], s["line"]) for s in sections] == [
        ("AD-1 (2026-01-01) -- a real entry with *emphasis* inside.", 3),
        ("AD-2 (2026-01-02) -- the last entry.", 10),
    ]


def test_a_bold_label_in_another_document_is_not_a_section_and_its_sections_are_scored_on_their_names(
    tmp_path: Path,
) -> None:
    index = _project(tmp_path, {"DECISIONS.md": _text(_DECISIONS)})

    meta = index._file_tree["docs:DECISIONS.md"]

    assert [(s["name"], s["line"]) for s in meta["sections"]] == [("AD-1: Medical Team", 3), ("AD-2: Security Team", 8)]
    assert meta["classes"] == ["AD-1: Medical Team", "AD-2: Security Team"]
    assert _read(index, "DECISIONS.md", ["medical"]) == _MEDICAL
    # "vitals" is in the medical section's text and in no name: a heading document is scored on names alone.
    assert _read(index, "DECISIONS.md", ["vitals"]) == _DECISIONS


def test_the_entries_never_enter_the_names_that_query_ranks_documents_by(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})

    meta = index._file_tree["docs:PROGRESS.md"]
    paths = [f["path"] for f in index.query("roster")["matching_files"]]

    assert meta["classes"] == [_COMMERCIAL, _LANDED, _OPEN, _CLOSING]
    assert "docs:PROGRESS.md" not in paths


def test_a_long_request_that_describes_an_entry_reaches_it_through_its_text(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})

    lines = _read(index, "PROGRESS.md", _REQUEST.lower().split())

    # The newest entry's headline holds two of the request's sixteen meaningful words and its bullets fourteen (16
    # points); the older entry's headline holds five (10 points); the oldest entry and the one heading that holds
    # "open" hold one each (2 points). Short words name nothing.
    assert lines == _E1 + _E3 + _E4 + _OPEN_SECTION


def test_a_request_that_names_nothing_reads_the_newest_entries(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})

    for words in (["zzqqxx"], ["ad-9999"], [], ["a", "by", "in"], ["e"], ["the,", "(a)", "'of'"]):
        assert _read(index, "PROGRESS.md", words, max_lines=7) == _PROGRESS[:7], words


def test_a_request_in_words_about_an_older_entry_reaches_that_entry(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})

    assert _read(index, "PROGRESS.md", "after a stasis a restored conclusion stays visible".split()) == _E2


def test_a_word_in_an_entrys_text_but_not_its_headline_reaches_the_entry(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})

    assert _read(index, "PROGRESS.md", ["vessel-active"]) == _E2
    # The last section of the file: its text runs to the end of the file.
    assert _read(index, "PROGRESS.md", ["overlay"]) == _CLOSING_SECTION


def test_a_request_that_names_a_number_reaches_the_entry_headed_by_it_first(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})

    # The newest entry only mentions AD-9002 in a bullet: the entry headed by it comes first although it is older.
    assert _read(index, "PROGRESS.md", ["ad-9002"]) == _E2 + _E1
    assert _read(index, "PROGRESS.md", ["#9001"]) == _E3
    assert _read(index, "PROGRESS.md", ["ad-9002", "s1"]) == _E2 + _E1


def test_matches_come_back_best_first_then_newest_first_within_max_lines(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})
    words = ["crew", "callsign"]

    # The oldest entry holds both words in its headline and its text (4 points), the older entry one (2), the
    # newest one in its bullets (1).
    expected = _E4 + _E3 + _E1
    assert _read(index, "PROGRESS.md", words) == expected
    assert _read(index, "PROGRESS.md", words, max_lines=10) == expected[:10]


def test_a_request_word_is_matched_without_its_case_or_surrounding_punctuation(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})

    assert _read(index, "PROGRESS.md", ["(CALLSIGN)."]) == _E4
    assert _read(index, "PROGRESS.md", ["AD-9002,"]) == _E2 + _E1
    assert _read(index, "PROGRESS.md", ['"Stasis";']) == _E2


def test_a_stop_word_or_single_character_names_no_section_of_a_heading_document(tmp_path: Path) -> None:
    index = _project(tmp_path, {"DECISIONS.md": _text(_DECISIONS)})

    # Nothing meaningful is asked: the top of the document, not the sections whose names hold an "a" or a "me".
    assert _read(index, "DECISIONS.md", ["a", "by", "me"]) == _DECISIONS
    # One meaningful word and one short one: only the section the meaningful word names.
    assert _read(index, "DECISIONS.md", ["a", "medical"]) == _MEDICAL


def test_a_request_counts_each_distinct_word_once_and_at_most_32_of_them(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})
    filler = [f"zz{n}" for n in range(32)]

    def read(words: list[str]) -> list[str]:
        return _read(index, "PROGRESS.md", words, max_lines=len(_PROGRESS))

    # Forty repeats of one word are one word: "callsign" is the second distinct word, not the forty-first.
    assert read(["crew"] * 40 + ["callsign"]) == _E4 + _E3 + _E1
    # The 32nd distinct word still counts; the 33rd does not, so nothing matches and the document's top is read.
    assert read(filler[:31] + ["callsign"]) == _E4
    assert read(filler + ["callsign"]) == _PROGRESS


def test_the_repositorys_own_progress_md_is_read_entry_by_entry(tmp_path: Path) -> None:
    shutil.copyfile(_REPO_PROGRESS, tmp_path / "PROGRESS.md")
    index = _project(tmp_path, {})
    lines = (tmp_path / "PROGRESS.md").read_text(encoding="utf-8", errors="replace").splitlines()
    bold = [number for number, line in enumerate(lines, start=1) if line.startswith("**")]

    meta = index._file_tree["docs:PROGRESS.md"]
    entries = [s for s in meta["sections"] if s.get("entry")]

    assert len(bold) >= 1, "premise: PROGRESS.md has an entry line; if the entries moved, point this canary at them"
    assert [s["line"] for s in entries] == bold, (
        "PROGRESS.md has a line at column 0 starting with ** that is not indexed as an entry, or an entry that is not "
        "such a line: fix the line, or the rule in _ENTRY_LINE_RE (BF-1049)"
    )
    assert len(meta["classes"]) == len(meta["sections"]) - len(entries)
    newest = lines[bold[0] - 1]
    assert entries[0]["name"] == newest[2 : newest.index("**", 2)].strip()
    text = index.read_doc_sections("docs:PROGRESS.md", entries[0]["name"].lower().split(), max_lines=len(lines))
    # The newest entry holds every word of its own headline in its name, so it scores and is read (a headline of stop
    # words alone has no word that can name a section, and then the whole file is read); a budget of the file's own
    # line count cannot cut, because sections are disjoint line ranges. Which entry comes first is not asserted here:
    # T5, T9 and T10 pin the order on constructed documents.
    assert newest in text, "the newest entry is not among the lines read by its own headline's words (BF-1049)"


@pytest.mark.asyncio
async def test_a_design_request_reaches_the_entries_it_describes_through_perceive(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS), "docs/development/roadmap.md": _text(_ROADMAP)})
    runtime = MagicMock(spec=ProbOSRuntime)
    runtime.codebase_index = index
    llm = AsyncMock(spec=BaseLLMClient)
    llm.complete.return_value = MagicMock(content="")
    agent = ArchitectAgent(agent_id="test-arch-bf1049", llm_client=llm, runtime=runtime)

    observation = await agent.perceive(
        IntentMessage(intent="design_feature", params={"feature": _REQUEST, "phase": ""})
    )

    context = observation["codebase_context"]
    roadmap = context.split("## Roadmap Context\n", 1)[1].split("\n\n## Progress Context\n", 1)[0]
    progress = context.split("## Progress Context\n", 1)[1]
    assert roadmap.splitlines() == _CREW_STRUCTURE
    assert progress.splitlines() == _E1 + _E3 + _E4 + _OPEN_SECTION
