# BF-1007 (#1875): a full dream's convergence reports are named by the second, so two found in one second share one file

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-07 -- read-only consult (bf1007), saved by the orchestrator
**Status:** Ready to apply from main `8ee7bf45` (tree `8ab6d3d8`). Re-verify the anchors in "Check again at build time".
**Number:** BF-1007 (#1875), already allocated. This item allocates none.
**Dependencies:** none.
**Estimated tests:** 4 new test functions in the new file `tests/test_bf1007_convergence_report_names.py`. No existing test changes.

---

## 1. Problem

Step 7g of `DreamingEngine.dream_cycle` (AD-551, `src/probos/cognitive/dreaming.py`) names each convergence report by the UTC second alone:

- `ts_slug = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%d-%H%M%S")` (:1209), `report_path = f"reports/convergence/convergence-{ts_slug}.md"` (:1210), once per component inside the component loop.
- `write_entry(author="system", path=report_path, ..., classification="ship", tags=["convergence", "ad-551"])` (:1220-1227). The same `report_path` goes into `conv_data` (:1235), which is appended to `DreamReport.convergence_reports` (:1243) and passed to `self._emit_event_fn("convergence_detected", conv_data)` (:1248).
- `RecordsStore.write_entry` rewrites an existing file in place and stamps `revision` = old + 1 (`records_store.py:836-849`). So when one dream finds two components within one second, the second report replaces the first. One convergence's record is lost, and both components' `report_path` name the second one's file.

The issue's probe reproduced this on a real `RecordsStore`: two components, both paths `convergence-20261128-053234.md`, one file, second group's words only.

On the vessel the event half is not emitted. `DreamingEngine` is never given `_emit_event_fn` (Absence A5). The lost file is the live defect.

## 2. Solution

Each name ends with a hyphen and eight hex digits of a fresh `uuid4()`, drawn once per component: `reports/convergence/convergence-<%Y%m%d-%H%M%S>-<8 hex>.md`. This is the shape AD-554's real-time report already writes in the same directory (`proactive.py:4048-4051`). `uuid4` is imported at module level so a test can replace `dreaming.uuid4`. The rest of the step is unchanged.

Heavier designs rejected:
- A per-dream component number: two dreams in one second both write `-1`.
- A content digest: two dreams in one second over unchanged notes write one name again. It also adds a third name shape.
- A finer clock, or `uuid7`: a finer clock narrows the window but does not remove it, and `uuid7` needs Python 3.14 (CI runs 3.12).
- An injected tag callable on the `DreamingEngine` constructor: the design does not need a new constructor argument.
- `write_entry` refusing to replace a file: it rewrites in place by design (AD-550), and every revision path depends on that.

## 3. Decisions

- **D1. Name.** `f"reports/convergence/convergence-{ts_slug}-{uuid4().hex[:8]}.md"`. `uuid4().hex[:8]` equals AD-554's `str(_uuid4())[:8]`: both are the UUID's first eight hex digits. The time still leads, so sorting by name sorts by second.
- **D2. Scope of uniqueness.** Across dreams as well as within one. A component number would hold only within one dream.
- **D3. Seam.** The module name `dreaming.uuid4` (`from uuid import uuid4` at the top of the module). There is no helper function and no constructor argument. The local `import datetime as _dt` (:1208) stays because :1267 uses `_dt`.
- **D4. One component's record.** Body, author, message, classification and tags are byte-identical to the base. `report_path` is the single value written and the single value in `conv_data`.
- **D5. Existing reports** on the vessel keep their names. Nothing is migrated, because no reader parses the name (section 4).
- **D6. The test freezes the clock** by replacing `datetime.datetime` on the `datetime` module, which is the name Step 7g reads (:1208-1209). The replacement is held only inside a `monkeypatch.context()` around `dream_cycle()`. That is what makes the regression test fail every time on the base, not only when both components land in one second.

## 4. Readers of the name and of `report_path`

| Reader | What it uses | Effect of the new end of the name |
|---|---|---|
| `archive_promotion.py:92-93` (promotion criterion) | `path.startswith("reports/convergence/")` and author `system` | none |
| `archive_promotion.py:129-137` (`_title_for`) | the topic, else the file name without `.md` | a new report's archive title includes the 8 hex digits (the dream writes no `topic`); it is a label only |
| `backlinks.py:375`, `:380`, `:420` (AD-562 graph) | label = file name; hub test = `convergence-reports/` (a different directory) | the label includes the 8 hex digits; the hub test never matched this directory (Blind spot 2) |
| `bridge_alerts.py:729-734` (`check_convergence`) | `topic`, `agents`, `departments` | none |
| `dreaming.py:3065-3079` (AD-599 reflections) | `agents`, `topic`, `coherence`, `departments`, `independence` | none |
| `dream_adapter.py:256-262` | passes `convergence_reports` to the bridge alert | none |
| `dreaming.py:3225` (`dream_complete` payload) | the count only | none |
| `CONVERGENCE_DETECTED` subscribers in `src/`, the HXI (`ui/`) | none exist (A2, A3) | none |
| Tests holding old-shape paths (list below) | reader-side literal paths | none; old names remain valid |

Old-shape literals, all on the reader side, none changed: `tests/test_ad1341_s1_promotion.py:65`, `:384`; `tests/test_ad1341_s1_archive_store.py:67-68`, `:425`; `tests/test_ad1341_s1_reset_and_erase.py:51`; `tests/test_ad1341_s2_inherited_label.py:75`; `tests/test_ad1341_s3_veto_store.py:33`; `tests/test_ad1341_s6_records_snapshot.py:56`; and their contracts `prompts/ad-1341-s1-archive-provenance-promotion.md:1222-1223`, `:1571`, `:2060`, `:2379`, `:3876`; `prompts/ad-1341-s2-inherited-label.md:864`; `prompts/ad-1341-s3-governance-queue.md:758`; `prompts/ad-1341-s6-records-snapshot-nature-and-clean-slate.md:1625`.

## 5. Operation order

The contract is emit-complete; no Builder runs. In order:
1. Apply section 6.
2. Run the focused command (section 10).
3. Regenerate the AD/BF ledger pair with `scripts/gen_ad_ledger.py`.
4. Make one commit: the source, the test, the two trackers, the ledger pair and this prompt.

## 6. Implementation

### Section 1: `src/probos/cognitive/dreaming.py`

**P-DR-1** (`src/probos/cognitive/dreaming.py`; the module imports)

SEARCH:
```
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from probos.cognitive.contradiction_detector import detect_contradictions
```
REPLACE:
```
from collections.abc import Callable
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from probos.cognitive.contradiction_detector import detect_contradictions
```

**P-DR-2** (`src/probos/cognitive/dreaming.py`; Step 7g's report name)

SEARCH:
```
                            import datetime as _dt
                            ts_slug = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%d-%H%M%S")
                            report_path = f"reports/convergence/convergence-{ts_slug}.md"
```
REPLACE:
```
                            import datetime as _dt
                            ts_slug = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%d-%H%M%S")
                            # BF-1007 (#1875): the second alone repeats when one dream finds two components in it, or
                            # two dreams run in it, and write_entry then rewrites the first report in place. Eight hex
                            # digits of a fresh uuid4 end each name, as AD-554's report name does (proactive.py).
                            report_path = f"reports/convergence/convergence-{ts_slug}-{uuid4().hex[:8]}.md"
```

### Section 2: the tests

CREATE: `tests/test_bf1007_convergence_report_names.py`
```python
"""BF-1007 (#1875): each convergence report of a full dream is written under its own name.

Step 7g of ``DreamingEngine.dream_cycle`` (AD-551) names a convergence report by the UTC second, a hyphen and eight hex
digits of a fresh ``uuid4``. Two components found in one second, by one dream or by two, are two files, and each
``convergence_detected`` payload names the file written for its own component.

Each test runs a real ``RecordsStore`` over ``tmp_path`` (``auto_commit`` off, so no git runs) through the AD-551 test
engine. The clock is frozen by replacing the ``datetime`` module's ``datetime`` attribute, the name Step 7g reads the
clock through, inside a ``monkeypatch.context()`` around the dream alone. The tag source is
``probos.cognitive.dreaming.uuid4``; ``raising=False`` lets the same tests run on the base, which has no such name.
"""

from __future__ import annotations

import datetime
import re
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml

from probos.cognitive import dreaming
from probos.knowledge.records_store import RecordsStore
from tests.test_ad551_notebook_consolidation import _make_engine

_FROZEN = datetime.datetime(2026, 12, 7, 12, 0, 0, 500000, tzinfo=datetime.timezone.utc)
_STEM = "reports/convergence/convergence-20261207-120000"
_AGENTS = (("alpha", "medical"), ("beta", "medical"), ("gamma", "science"))
# Two topic groups with no word in common; each note adds one word of its own (Jaccard 9/11 within a group, 0 across).
_GROUPS = {
    "coolant": "coolant pressure drifts above nominal during sustained warp burns",
    "sensor": "sensor array calibration lags after every shield harmonic retune",
}


class _FrozenDatetime(datetime.datetime):
    """``datetime.datetime`` whose ``now`` returns ``_FROZEN``, so every report of a dream is named in one second."""

    @classmethod
    def now(cls, tz: datetime.tzinfo | None = None) -> datetime.datetime:  # type: ignore[override]
        return _FROZEN.astimezone(tz) if tz is not None else _FROZEN.replace(tzinfo=None)


def _note(agent: str, group: str) -> str:
    return f"{_GROUPS[group]} {agent}-{group}"


def _store(root: Path) -> RecordsStore:
    return RecordsStore(SimpleNamespace(repo_path=str(root), auto_commit=False))


async def _seed(store: RecordsStore, groups: tuple[str, ...]) -> None:
    """One note per agent and group, at ``notebooks/<agent>/<group>.md``, with the agent's department."""
    for agent, department in _AGENTS:
        for group in groups:
            await store.write_entry(
                author=agent, path=f"notebooks/{agent}/{group}.md", content=_note(agent, group),
                message="BF-1007 seed", department=department,
            )


def _tags(monkeypatch: pytest.MonkeyPatch, *heads: str) -> list[str]:
    """Replace ``dreaming.uuid4`` with a source that hands out one UUID per head, in order, each starting with that
    head. The returned list grows by each head handed out; a call past the last head raises IndexError."""
    queue = [uuid.UUID(f"{head}-0000-4000-8000-000000000000") for head in heads]
    handed: list[str] = []

    def fake_uuid4() -> uuid.UUID:
        made = queue.pop(0)
        handed.append(made.hex[:8])
        return made

    monkeypatch.setattr(dreaming, "uuid4", fake_uuid4, raising=False)
    return handed


async def _dream(store: RecordsStore, monkeypatch: pytest.MonkeyPatch) -> tuple[Any, list[dict[str, Any]]]:
    """One full dream over ``store`` with the clock frozen: the report and each ``convergence_detected`` payload."""
    engine = _make_engine(records_store=store)
    emitted: list[tuple[Any, ...]] = []
    engine._emit_event_fn = lambda *args, **kwargs: emitted.append(args)
    with monkeypatch.context() as patch:
        patch.setattr(datetime, "datetime", _FrozenDatetime)
        report = await engine.dream_cycle()
    return report, [args[1] for args in emitted if args and args[0] == "convergence_detected"]


def _reports(root: Path) -> dict[str, tuple[dict[str, Any], str]]:
    """Each file under ``reports/convergence``, by records path: its frontmatter and its body."""
    found: dict[str, tuple[dict[str, Any], str]] = {}
    for file in sorted((root / "reports" / "convergence").glob("*.md")):
        text = file.read_text(encoding="utf-8")
        assert text.startswith("---\n")
        head, body = text[len("---\n"):].split("\n---\n\n", 1)
        found[f"reports/convergence/{file.name}"] = (yaml.safe_load(head), body)
    return found


@pytest.mark.asyncio
async def test_two_convergences_found_in_one_second_write_two_reports_and_each_payload_names_its_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two disjoint topic groups across three agents: one dream finds two components and names both in one second.
    On the base both payloads name ``convergence-20261207-120000.md`` and one file holds one group's words."""
    store = _store(tmp_path)
    await _seed(store, ("coolant", "sensor"))
    handed = _tags(monkeypatch, "aaaaaaaa", "bbbbbbbb")

    report, events = await _dream(store, monkeypatch)

    assert report.convergence_reports_generated == 2 and len(events) == 2  # premise: two components in one dream
    paths = [event["report_path"] for event in events]
    assert sorted(paths) == [f"{_STEM}-aaaaaaaa.md", f"{_STEM}-bbbbbbbb.md"]
    assert handed == ["aaaaaaaa", "bbbbbbbb"]
    assert sorted(entry["report_path"] for entry in report.convergence_reports) == sorted(paths)
    reports = _reports(tmp_path)
    assert sorted(reports) == sorted(paths)
    for event in events:
        frontmatter, body = reports[event["report_path"]]
        group = "coolant" if "coolant" in body else "sensor"
        other = "sensor" if group == "coolant" else "coolant"
        assert other not in body
        assert set(event["topic"].split("-")) <= set(_GROUPS[group].split())
        assert "revision" not in frontmatter  # written once: no later write replaced it
    assert {"coolant" in reports[path][1] for path in paths} == {True, False}


@pytest.mark.asyncio
async def test_a_single_convergence_writes_its_body_classification_and_tags_under_a_tagged_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One component: the body, author, classification and tags are what the base writes; the payload and the dream
    report name the one file written. Only the last assertion, the name, differs from the base."""
    store = _store(tmp_path)
    await _seed(store, ("coolant",))
    _tags(monkeypatch, "cccccccc")

    report, events = await _dream(store, monkeypatch)

    assert report.convergence_reports_generated == 1 and len(events) == 1
    event = events[0]
    assert report.convergence_reports[0]["report_path"] == event["report_path"]
    reports = _reports(tmp_path)
    assert list(reports) == [event["report_path"]]
    frontmatter, body = reports[event["report_path"]]
    assert frontmatter["author"] == "system"
    assert frontmatter["classification"] == "ship"
    assert frontmatter["tags"] == ["convergence", "ad-551"]
    assert "revision" not in frontmatter
    assert body.startswith(
        "## Convergence Report\n\n**Agents:** alpha, beta, gamma\n\n**Departments:** medical, science\n\n"
        f"**Coherence:** {event['coherence']:.3f}\n\n## Contributing Perspectives\n"
    )
    for agent, department in _AGENTS:
        assert f"\n### {agent} ({department})\n\n{_note(agent, 'coolant')}\n" in body
    assert body.endswith(f"## Convergent Finding\n\n{' '.join(sorted(_GROUPS['coolant'].split()))}\n")
    assert event["report_path"] == f"{_STEM}-cccccccc.md"


@pytest.mark.asyncio
async def test_a_report_name_ends_in_eight_hex_digits_of_a_real_uuid4(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The tag source is not replaced: the name is the frozen second, a hyphen, eight lowercase hex digits and .md."""
    store = _store(tmp_path)
    await _seed(store, ("sensor",))

    _, events = await _dream(store, monkeypatch)

    assert len(events) == 1
    assert re.fullmatch(r"reports/convergence/convergence-20261207-120000-[0-9a-f]{8}\.md", events[0]["report_path"])
    assert list(_reports(tmp_path)) == [events[0]["report_path"]]


@pytest.mark.asyncio
async def test_two_dreams_in_one_second_write_two_reports(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Two dreams over the same notes, both named in the frozen second: the second report does not replace the
    first. A per-dream component number would repeat here; a uuid4 tag does not."""
    store = _store(tmp_path)
    await _seed(store, ("coolant",))
    _tags(monkeypatch, "dddddddd", "eeeeeeee")

    _, first = await _dream(store, monkeypatch)
    _, second = await _dream(store, monkeypatch)

    assert len(first) == 1 and len(second) == 1
    paths = [first[0]["report_path"], second[0]["report_path"]]
    assert paths == [f"{_STEM}-dddddddd.md", f"{_STEM}-eeeeeeee.md"]
    reports = _reports(tmp_path)
    assert sorted(reports) == paths
    assert all("revision" not in frontmatter for frontmatter, _ in reports.values())
```

### Section 3: trackers

**P-T1** (`PROGRESS.md`). The new entry goes directly under the title, above the newest entry. `# ProbOS Progress` occurs once (`PROGRESS.md:1`).

SEARCH:
```
# ProbOS Progress
```
REPLACE:
```
# ProbOS Progress

**BF-1007 (2026-12-07), #1875 -- each convergence report of a full dream gets its own name: eight hex digits of a fresh uuid4 end it, so two components found in one second no longer share one file.**
- **The change.** Step 7g of `DreamingEngine.dream_cycle` (AD-551, `cognitive/dreaming.py`) names a report `reports/convergence/convergence-<UTC second>-<8 hex>.md`, the shape AD-554's real-time report already has. Before, the name ended at the second: a second component found in that second was written over the first report in place (revision 2), and the record of the first convergence was lost.
- **Unchanged.** Each report's body, author `system`, classification `ship` and tags `convergence`, `ad-551`; the keys of its `convergence_reports` entry and event payload; the promotion criterion, which matches `reports/convergence/` and the author `system`. Reports already on the vessel keep their names; no reader parses the name.
- **Tests.** `tests/test_bf1007_convergence_report_names.py`, on a real RecordsStore with the clock frozen to one second: two components of one dream, and two dreams, each write two files, and each payload names its own file; one component writes the same body and frontmatter as before.
- **Found, not in this change.** `DreamingEngine` is never given `_emit_event_fn` (only the dream scheduler is), so a full dream's `convergence_detected` event is not emitted on the vessel; left for its own issue. Contract `prompts/bf-1007-convergence-report-names.md`.
```

**P-T2** (`DECISIONS.md`). Directly under the Era V heading, above the newest entry. The SEARCH is the ASCII part of the heading line (`DECISIONS.md:11`), which occurs once.

SEARCH:
```
Civilization (Phases 31-36)
```
REPLACE:
```
Civilization (Phases 31-36)

### BF-1007 -- a dream's convergence report names end in a uuid4 tag (2026-12-07, #1875)

- *Scope.* `src/probos/cognitive/dreaming.py` (Step 7g's report name; the module import `from uuid import uuid4`) and `tests/test_bf1007_convergence_report_names.py`. Contract `prompts/bf-1007-convergence-report-names.md`.
- *Name.* `convergence-<%Y%m%d-%H%M%S>-<uuid4().hex[:8]>.md`, the AD-554 shape (`proactive.py:4048-4051`). Unique across dreams as well as within one; the time still leads, so a sort by name is a sort by second.
- *Seam.* The tag source is the module name `dreaming.uuid4`, which a test replaces; no constructor argument and no helper.
- *Rejected.* A per-dream component number (repeats when two dreams run in one second); a content digest (two dreams over unchanged notes in one second write one name again); a finer clock or uuid7 (narrows the window without removing it; uuid7 needs Python 3.14); `write_entry` refusing to replace a file (it rewrites in place by design, AD-550).
- *Reversal.* Revert the commit; reports written meanwhile keep their tagged names, which every reader accepts.
```

## 7. Tests

| # | Test | Result on the base source |
|---|---|---|
| T1 | `test_two_convergences_found_in_one_second_write_two_reports_and_each_payload_names_its_own` | premise passes (2 generated, 2 payloads); FAILS at `sorted(paths) == [...]`: both payloads name `convergence-20261207-120000.md` |
| T2 | `test_a_single_convergence_writes_its_body_classification_and_tags_under_a_tagged_name` | every body and frontmatter assertion passes; FAILS at the last assertion, the name |
| T3 | `test_a_report_name_ends_in_eight_hex_digits_of_a_real_uuid4` | FAILS at `re.fullmatch` (no tag) |
| T4 | `test_two_dreams_in_one_second_write_two_reports` | FAILS at `paths == [...]`; one file, at revision 2 |
| E1 | `tests/test_ad551_notebook_consolidation.py` (existing; `test_convergence_report_written_to_reports` checks `startswith("reports/convergence/")`) | passes; must still pass |
| E2 | `tests/test_bf932_d1_dream_yields.py` (existing; convergence payload keys, not the path) | passes; must still pass |

All four new tests are deterministic. The clock and the tag source are both controlled, and no test waits on time.

## 8. Mutation table

Apply each mutant to the post-build source alone and run the focused command.

| # | Mutant | Killed by |
|---|---|---|
| M1 | The name ends at the second (the base line) | T1, T2, T3, T4 |
| M2 | One tag per dream: `uuid4()` drawn once before the component loop | T1 (both names `-aaaaaaaa`; `handed == ["aaaaaaaa"]`; one file) |
| M3 | A per-dream component number in place of the tag (`-{convergence_reports_generated}`) | T4 (both dreams `-0`; one file); T1, T2, T3 (names) |
| M4 | `.hex[:4]` in place of `.hex[:8]` | T3; T1, T2 (names) |
| M5 | `conv_data["report_path"]` built from a second `uuid4()` call (the payload names a file not written) | T1 (IndexError on the third head; premise fails); T2 (IndexError, premise fails); T3 (`list(_reports) == [path]`) |
| M6 | The name's preceding part changed to `reports/convergence/dream-convergence-` | T1, T2, T3 |
| M7 | The second dropped from the name (`convergence-<tag>.md`) | T1, T2, T3 |
| M8 | `tags=["convergence"]`, or `classification="department"` | T2 |
| M9 | The `**Agents:**` line dropped from `report_content` | T2 |

## 9. What This Does NOT Change

- `report_content`, the `write_entry` arguments other than `path`, the `conv_data` keys, the AD-567d enrichment, the AD-583 independence step and the event call. Every line of Step 7g other than :1210 is untouched.
- `proactive.py`'s AD-554 report name (it already has a tag; its `datetime.utcnow()` stays).
- `RecordsStore.write_entry` (it still rewrites in place), `archive_promotion.py`, `backlinks.py`, the HXI.
- Reports already written. Nothing is renamed or migrated.
- How `DreamingEngine` gets `_emit_event_fn` (Blind spot 1).
- Registry counts stay `declarations=28, store modules=75, undeclared=47, baselined=47`. Architecture counts stay `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`: no class gains a method, `uuid` is the standard library, and there is no database connect and no task.

## 10. Gate

- **Focused command (after section 6):** `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1007_convergence_report_names.py tests/test_ad551_notebook_consolidation.py tests/test_bf932_d1_dream_yields.py tests/test_bf1002_full_dream_complete_event.py tests/test_dreaming.py tests/test_ad1341_s1_promotion.py -q -n 0`.
  - How the set was built: the files that call `dream_cycle(` and also name `notebook_convergence`, `convergence_detected` or `convergence_reports` (ripgrep over `tests/`): ad551, bf932_d1, bf1002 and dreaming. Added to those: the promotion criterion's test (the one reader of the directory) and the new file.
  - Limit: 24 test files call `dream_cycle(`. The other 20 are left to the broad gate.
- **Broad gate:** the orchestrator's, once, with a receipt.
- **Live check:** none. No reader on the vessel depends on the old name shape (section 4).

## 11. Review properties (for the Diff Reviewer)

- The new name is the base name before `.md`, then `-`, then `uuid4().hex[:8]`, then `.md`. `uuid4()` is called once per component, inside the component branch.
- `report_path` is the one value passed to `write_entry(path=...)` and stored in `conv_data["report_path"]`. Nothing reassigns it between those two uses.
- `report_content`, `author`, `message`, `classification`, `tags` and the event call are byte-identical to the base. `import datetime as _dt` remains, because :1267 uses it.
- The test's clock replacement is held only inside `monkeypatch.context()` around `dream_cycle()`. The tag replacement is undone when the test ends. No test waits on time.
- The changed files are only `dreaming.py`, the new test file, `PROGRESS.md`, `DECISIONS.md`, the ledger pair and this prompt.

## 12. PR body

BF-1007 (#1875): each convergence report of a full dream gets its own name

**What was true.** Step 7g of a full dream (AD-551) named each convergence report by the UTC second alone (`dreaming.py:1209-1210`). When one dream found two convergence components within one second, both got one path. The second `write_entry` rewrote the first report in place (revision 2), so one convergence's record was lost. Both components' `report_path`, in `DreamReport.convergence_reports` and in the `convergence_detected` payload, named the second one's file. On the vessel the payload is not emitted: `DreamingEngine` is never given `_emit_event_fn` (only the scheduler is, `startup/dreaming.py:211`). The lost report is the live defect; the payload half shows only where a test sets the function.

**The change.** Each name now ends with a hyphen and eight hex digits of a fresh `uuid4()`, drawn once per component. This is the shape AD-554's real-time report already writes in the same directory (`proactive.py:4048-4051`). The promotion criterion matches `reports/convergence/` and the author `system` (`archive_promotion.py:92-93`). No reader in `src/` or `ui/` parses the name or reads a dream's `report_path`. Reports already written keep their names.

**Tests.** `tests/test_bf1007_convergence_report_names.py` runs on a real RecordsStore with the clock frozen to one second and the tag source controlled. Two components of one dream, and two dreams, each write two files, and each payload names its own file. One component writes the same body, author, classification and tags as before. Three of the four tests fail on the base; T2 fails there only at the name.

**Not in this change.** Giving `DreamingEngine` its event function (that would start the Counselor's AD-583 wrong-convergence path), and the AD-562 graph's `convergence-reports/` hub test. Each is left for its own issue.

**Gate.** The receipt is linked by the orchestrator.

The orchestrator adds the GitHub keyword line for #1875 when it opens the PR. The keyword is one of the words this contract does not use.

## 13. Tracking

- `PROGRESS.md` (P-T1).
- `DECISIONS.md` (P-T2).
- The AD/BF ledger pair, regenerated by `scripts/gen_ad_ledger.py` after P-T1 and P-T2.
- `docs/development/roadmap.md`: no row; its bug tracker holds no recent BF rows (as recorded by the BF-1018 contract).

## 14. Acceptance Criteria

1. Sections 1 to 3 are applied as written.
2. The focused command passes. T1 to T4 pass, and so do E1 and E2.
3. M1 to M9 are each killed by the tests named in section 8.
4. Two components of one cycle write two reports, and their two payloads carry two different `report_path` values (T1). The name still starts with `reports/convergence/convergence-` (T1 to T4).
5. A single component's body, classification and tags are unchanged (T2).
6. One broad gate with a receipt.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Verified Against Codebase (2026-12-07, main `8ee7bf45`)

- `src/probos/cognitive/dreaming.py`:
  - imports :8-17 (`from typing import TYPE_CHECKING, Any` :15; no `uuid` anywhere in the file)
  - Step 7g :947-1299: listing :955-962, intra-agent clusters :971-1099, departments :1107-1119, gates :1121-1123, components :1160-1177, name :1208-1210, write :1219-1229, `conv_data` :1230-1236, enrichment :1238-1242, append :1243-1244, event :1246-1250, `_dt` reused :1267
  - reflections :3065-3079; `dream_complete` count :3225
  - `class DreamingEngine` :103; `class DreamScheduler` :3229, `_emit_event_fn` :3258
- `src/probos/proactive.py:4048-4051`: `uid = str(_uuid4())[:8]`, `report_path = f"reports/convergence/convergence-{ts_slug}-{uid}.md"`.
- `decisions-era-4-evolution.md:2320`: AD-554 "Report path with UUID suffix ... avoids collision if two convergences in same second".
- `src/probos/knowledge/archive_promotion.py`: :74, :92-93 (`startswith("reports/convergence/")`, author `system`), :129-137 (`_title_for`).
- `src/probos/knowledge/backlinks.py`: :375, :380, :420.
- `src/probos/bridge_alerts.py:723-734`; `src/probos/dream_adapter.py:256-262`; `src/probos/types.py:938-939`.
- `src/probos/events.py:207`, :974-980; `src/probos/event_persistence.py:119` (`GRANDFATHERED`), :209; `src/probos/cognitive/counselor.py:729`, :732.
- `src/probos/knowledge/records_store.py`: `write_entry` :751-766, update-in-place and revision :836-849, `auto_commit` gate :888-890, `from datetime import datetime, timezone` :13.
- `src/probos/config_models/cognition.py:110-115` (thresholds 0.6 / 0.5; min entries 2; min agents 3; min departments 2); `src/probos/cognitive/similarity.py:17-19` (`text_to_words` = lowercase split).
- `src/probos/startup/dreaming.py:176-211` (engine built without an event function; scheduler given one at :211).
- `tests/test_ad551_notebook_consolidation.py:48-84` (`_make_engine`), :361-388, :416-438; `tests/test_bf932_d1_dream_yields.py:27` (imports `_make_engine`), :325, :445 (real `RecordsStore(SimpleNamespace(repo_path=..., auto_commit=False))`).
- `pyproject.toml:181` `asyncio_mode = "auto"`.
- `git ls-files --eol`: `PROGRESS.md`, `DECISIONS.md`, `dreaming.py` are `i/lf`.

## 16. Absence Verified (2026-12-07)

- **A1. CLAIM:** no reader takes `report_path` from a dream's convergence data.
  - RUN: ripgrep `report_path` over `src/probos`; readers of `convergence_reports`.
  - FOUND:
    - `report_path` hits: events.py:980 (the AD-554 typed event), proactive.py:3541-3555 and :4051-4097 (AD-554), dreaming.py:1210, :1222, :1235, scout.py:287-297 (its own file).
    - `convergence_reports` readers: bridge_alerts.py:729-734 (topic, agents, departments), dreaming.py:3065-3079 (agents, topic, coherence, departments, independence), dream_adapter.py:260 (passes the list on). dreaming.py:3225 holds the count only.
  - HOLDS: yes.
- **A2. CLAIM:** nothing in `src/` subscribes to `CONVERGENCE_DETECTED`.
  - RUN: ripgrep `CONVERGENCE_DETECTED|convergence_detected` over `src/probos`.
  - FOUND:
    - events.py:207, :974; event_persistence.py:209 (a name list).
    - counselor.py:729, :732 subscribe to the `WRONG_` and `DM_` events only; ward_room_router.py:522 is `dm_`.
    - proactive.py:3539, records_store.py:1317/:1443 and bridge_alerts.py:756/:785 are a result key of the AD-554 scan; bridge_alerts.py:740 is an alert type.
  - HOLDS: yes.
- **A3. CLAIM:** no HXI code reads `report_path` or `convergence_detected`.
  - RUN: ripgrep `report_path|convergence_detected` over `ui/` (excluding node_modules).
  - FOUND: none.
  - HOLDS: yes.
- **A4. CLAIM:** no reader parses a convergence report name.
  - RUN: ripgrep `\d{8}|[0-9]{8}|strptime(` over `src/probos`; ripgrep `reports/convergence|convergence-reports` over `src/probos`.
  - FOUND:
    - The digit patterns are in backup.py, recordings.py, workspace_results.py, lessons.py, violin, nature.py and episodic_backup.py; none is a convergence name.
    - The directory readers are archive_promotion.py:92 (`startswith`) and backlinks.py:375/:420 (`convergence-reports/`, another directory).
  - HOLDS: yes.
- **A5. CLAIM:** `DreamingEngine` is never given `_emit_event_fn`.
  - RUN: ripgrep `_emit_event_fn` in dreaming.py; ripgrep `_emit_event_fn\s*=` and `engine\._emit_event_fn` over `src/probos`.
  - FOUND:
    - dreaming.py:1246, :1281, :2886 (engine reads, each behind `hasattr`); :3258 onwards (`DreamScheduler`).
    - The assignments are startup/dreaming.py:211 (the scheduler), finalize.py:238, :240, :3984 (other objects), and constructor stores in other classes. None targets the engine.
  - HOLDS: yes.
- **A6. CLAIM:** among Ship's Records report writers, only dreaming.py:1209 names by the bare second.
  - RUN: ripgrep `%Y%m%d-%H%M%S|%Y%m%d_%H%M%S|%Y%m%dT%H%M%S` over `src/probos`.
  - FOUND:
    - dreaming.py:1209; proactive.py:4049 (tagged).
    - backup.py:186, :507 (backup names; `_SNAPSHOT_DIR_RE` :71 accepts a `-\d{6}` end); provider_setup.py:909 (counter loop :911-912).
    - records_snapshot.py:56 and :143 (one zip per timeline, `{started}_{ended}`, not a report); after_action.py:438 (a field value).
    - recordings.py:257, violin and nature.py (hex ends).
  - HOLDS: yes.
- **A7. CLAIM:** no test or source scan pins the dream's name line.
  - RUN: ripgrep `ts_slug|convergence-\{` over `tests/`.
  - FOUND: none. The source scans of dreaming.py (test_ad551:489, test_ad593, test_ad1340_s1:612-638, test_bf165:89, test_bf941:239, the AD-1346 census) assert other lines.
  - HOLDS: yes.

## 17. Check again at build time

- `dreaming.py`: the P-DR-1 and P-DR-2 SEARCH texts each occur once, and `uuid4` occurs nowhere in the file before the change.
- `PROGRESS.md`: `# ProbOS Progress` occurs once. `DECISIONS.md`: `Civilization (Phases 31-36)` occurs once. If the oracle matches whole lines only, use the full heading line `DECISIONS.md:11`, which holds a non-ASCII dash.
- The tracker dates read 2026-12-07. If the tracker commit has another UTC date, change both dates in this contract before the oracle run.
- `tests/test_bf1007_convergence_report_names.py` does not exist.
- `_make_engine` is still in `tests/test_ad551_notebook_consolidation.py`.

## 18. Prior Art and Blind Spots (date used: 2026-12-07)

- **Internal.** AD-554 (`proactive.py:4048-4051`; `decisions-era-4-evolution.md:2320`) avoided the same collision for its own report. Absorbed: the same tag and the same shape.
- **Python `uuid`** (https://docs.python.org/3/library/uuid.html): `uuid7()` (RFC 9562, time-ordered) was added in 3.14. Rejected: CI runs 3.12, and the name already leads with the time.
- **No further external search.** This is ProbOS-specific naming plumbing. `docs/research/reference-projects.md` has no relevant row, so no overdue row was examined and no row changes.
- **Blind spot 1 (considered, deferred; recommend its own issue).** `DreamingEngine` is never given `_emit_event_fn` (A5). The engine's three emissions (`convergence_detected`, `wrong_convergence_detected`, `retrieval_practice_concern`) are inert on the vessel. Wiring the function would start the Counselor's AD-583 wrong-convergence path, so it needs its own design.
- **Blind spot 2 (considered, deferred; recommend its own issue).** The AD-562 graph's hub test matches `convergence-reports/` (`backlinks.py:375`, `:420`). Reports are written under `reports/convergence/`, so no real report is a hub.
- **Blind spot 3 (considered, deferred).** When `write_entry` raises (:1228-1229), `conv_data` still carries the path that was not written. No reader takes the path (A1).
- **Blind spot 4 (considered, deferred).** A new report's archive title and graph label include the tag, because the dream writes no `topic` (`archive_promotion.py:137`). Passing `topic=` would change what a single component writes, which #1875 rules out.
