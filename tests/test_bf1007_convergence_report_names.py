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
