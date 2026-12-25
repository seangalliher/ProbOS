"""BF-1018 (#1927), slice 3: seed() leaves an archived episode in the archive.

At every start warm boot offers the knowledge store's episode copies to ``EpisodicMemory.seed()``. Before this slice a
copy of an archived episode became live again, and the next dream pass archived it once more. Here a real memory with
a real archive, audit and sidecars runs on ``tmp_path`` (the rig of ``test_ad1340_s1_eviction.py``). Every test states
its premise first. No test sleeps: the held read is an event the test sets.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import sqlite3
from collections.abc import Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from probos.cognitive.episode_archive import ARCHIVE_FILENAME
from probos.cognitive.memory_probes import _cleanup_test_episodes, _seed_test_episodes
from probos.config import KnowledgeConfig, SystemConfig
from probos.knowledge.store import KnowledgeStore
from probos.types import EpisodeStoreOutcome
from probos.warm_boot import WarmBootService
from tests.test_ad1340_s1_eviction import (
    _archive_rows,
    _audit_rows,
    _episode,
    _ids,
    _memory,
    _raw,
    _Rig,
    _sidecar_counts,
)
from tests.test_ad1340_s1_restore_reset import _cancel_all, _ObservedLock

_LOGGER = "probos.cognitive.episodic"
_WARM_BOOT_LOGGER = "probos.warm_boot"
_DECAY = "activation_decay"
_UNREADABLE = "BF-1018: the episode archive could not be read; none of the 3 offered episode(s) was seeded"


def _live(rig: _Rig) -> set[str]:
    return set(_raw(rig.em, _ids(6))["ids"])


async def _store(rig: _Rig, *numbers: int) -> None:
    for i in numbers:
        assert await rig.em.store(_episode(i)) is EpisodeStoreOutcome.STORED
    assert {_episode(i).id for i in numbers} <= _live(rig)  # premise: live


async def _archive(rig: _Rig, *numbers: int) -> None:
    """Store these episodes, then let an eviction move them to the archive, as a dream pass does."""
    await _store(rig, *numbers)
    ids = [_episode(i).id for i in numbers]
    assert await rig.em.evict_by_ids(ids, reason=_DECAY) == len(ids)
    assert not set(ids) & _live(rig)  # premise: no longer live ...
    assert set(ids) <= {row["episode_id"] for row in _archive_rows(rig.root)}  # ... and in the archive


def _messages(caplog: pytest.LogCaptureFixture, logger: str, level: int) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == logger and r.levelno == level]


def _seed_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [line for line in _messages(caplog, _LOGGER, logging.INFO) if line.startswith("BF-1018: episode seed")]


def _change_archive_file(root: Path, sql: str) -> None:
    with contextlib.closing(sqlite3.connect(root / "chroma" / ARCHIVE_FILENAME, timeout=5)) as connection:
        connection.execute(sql)
        connection.commit()


async def _reached(event: asyncio.Event, task: asyncio.Task[Any]) -> bool:
    """Wait until ``event`` is set or ``task`` has ended, whichever comes first."""
    waiter = asyncio.create_task(event.wait())
    await asyncio.wait({waiter, task}, return_when=asyncio.FIRST_COMPLETED, timeout=10)
    waiter.cancel()
    return event.is_set()


async def test_only_an_episode_that_is_neither_live_nor_archived_is_seeded(tmp_path: Path) -> None:
    async with _memory(tmp_path, "archive") as rig:
        await _store(rig, 0)
        await _archive(rig, 1)
        live_record, archive_rows = _raw(rig.em, ["ep-000"]), _archive_rows(rig.root)

        assert await rig.em.seed([_episode(0), _episode(1), _episode(2)]) == 1

        assert _live(rig) == {"ep-000", "ep-002"}
        assert _raw(rig.em, ["ep-000"]) == live_record
        assert _archive_rows(rig.root) == archive_rows
        assert _sidecar_counts(rig.root, "ep-001") == {"fts": 0, "activation": 0, "participants": 0}
        added = _sidecar_counts(rig.root, "ep-002")
        assert added["fts"] == 1 and added["participants"] > 0


async def test_one_line_gives_the_counts_and_a_restored_episode_counts_as_live(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    async with _memory(tmp_path, "archive") as rig:
        await _store(rig, 0)
        await _archive(rig, 1, 2, 3)
        await rig.em.restore_from_archive("ep-003")
        assert "ep-003" in _live(rig)  # premise: live again ...
        assert "ep-003" in {row["episode_id"] for row in _archive_rows(rig.root)}  # ... and its archive row is kept
        caplog.set_level(logging.INFO, logger=_LOGGER)
        caplog.clear()

        await rig.em.seed([_episode(i) for i in range(5)])

        assert _seed_lines(caplog) == ["BF-1018: episode seed added 1, skipped 2 archived and 2 already live"]
        assert _live(rig) == {"ep-000", "ep-003", "ep-004"}


async def test_a_second_seed_of_the_same_list_adds_nothing(tmp_path: Path) -> None:
    async with _memory(tmp_path, "archive") as rig:
        await _archive(rig, 2)
        offered = [_episode(i) for i in range(3)]

        assert await rig.em.seed(offered) == 2
        assert await rig.em.seed(offered) == 0

        assert _live(rig) == {"ep-000", "ep-001"}
        assert _sidecar_counts(rig.root, "ep-000")["fts"] == 1


@pytest.mark.parametrize("failure", ["not-started", "read-raises"])
async def test_an_archive_that_cannot_be_read_seeds_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, failure: str,
) -> None:
    """Two real failures of the real archive: its start refuses a schema number it does not know, or its table is gone."""
    async with _memory(tmp_path, "archive") as rig:
        await _archive(rig, 0)
        await _store(rig, 1)
    if failure == "not-started":
        _change_archive_file(tmp_path, "PRAGMA user_version = 99")

    async with _memory(tmp_path, "archive") as rig:
        assert rig.em.archive_available is (failure == "read-raises")  # premise
        if failure == "read-raises":
            _change_archive_file(tmp_path, "DROP TABLE episode_archive")
        assert _live(rig) == {"ep-001"}  # premise
        caplog.set_level(logging.INFO, logger=_LOGGER)
        caplog.clear()

        assert await rig.em.seed([_episode(i) for i in range(3)]) == 0

        assert _live(rig) == {"ep-001"}
        assert _messages(caplog, _LOGGER, logging.WARNING) == [_UNREADABLE]
        assert _seed_lines(caplog) == []


async def test_delete_mode_without_an_archive_seeds_as_before(tmp_path: Path) -> None:
    """A known limit: delete mode keeps no record of what it removed, so a copy of it comes back."""
    async with _memory(tmp_path, "delete") as rig:
        await _store(rig, 0)
        offered = [_episode(0), _episode(1)]

        assert await rig.em.seed(offered) == 1
        assert await rig.em.evict_by_ids(["ep-001"], reason=_DECAY) == 1
        assert not (tmp_path / "chroma" / ARCHIVE_FILENAME).exists()  # premise: no archive
        assert await rig.em.seed(offered) == 1

        assert _live(rig) == {"ep-000", "ep-001"}


async def test_an_archive_from_an_earlier_mode_is_still_read_in_delete_mode(tmp_path: Path) -> None:
    async with _memory(tmp_path, "archive") as rig:
        await _archive(rig, 0)

    async with _memory(tmp_path, "delete") as rig:
        assert rig.em.archive_available  # premise: the file from archive mode is in use, for ERASE

        assert await rig.em.seed([_episode(0), _episode(1)]) == 1

        assert _live(rig) == {"ep-001"}


def _warm_boot(store: KnowledgeStore, episodic_memory: Any) -> WarmBootService:
    return WarmBootService(
        knowledge_store=store,
        trust_network=SimpleNamespace(),
        hebbian_router=SimpleNamespace(),
        episodic_memory=episodic_memory,
        workflow_cache=None,
        config=SystemConfig(),
        register_designed_agent_fn=AsyncMock(),
        create_designed_pool_fn=AsyncMock(),
        add_skill_to_agents_fn=AsyncMock(),
        qa_reports={},
        pools={},
    )


async def test_a_warm_boot_leaves_an_archived_episode_in_the_archive(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    """The live case, from end to end: one run archives an episode, and the next start is offered its copy."""
    store = KnowledgeStore(KnowledgeConfig(enabled=True, repo_path=str(tmp_path / "knowledge"), auto_commit=False))
    await store.initialize()
    for i in range(3):
        await store.store_episode(_episode(i))
    assert {episode.id for episode in await store.load_episodes()} == set(_ids(3))  # premise: a copy of each

    async with _memory(tmp_path, "archive") as rig:  # the run before
        await _archive(rig, 0)
        await _store(rig, 1)

    async with _memory(tmp_path, "archive") as rig:  # the next start
        audited = _audit_rows(rig.root)
        assert [row["episode_id"] for row in audited] == ["ep-000"]  # premise: archived once
        caplog.set_level(logging.INFO, logger=_WARM_BOOT_LOGGER)

        await _warm_boot(store, rig.em).restore()

        assert _live(rig) == {"ep-001", "ep-002"}
        assert "Warm boot restored: episodes(1)" in _messages(caplog, _WARM_BOOT_LOGGER, logging.INFO)
        assert await rig.em.evict_by_ids(["ep-000"], reason=_DECAY) == 0  # the next dream pass finds nothing to archive
        assert _audit_rows(rig.root) == audited


async def test_an_episode_archived_while_the_archive_is_read_stays_archived(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The lookup has answered "not archived" for a live episode, and an eviction of that episode starts. The eviction
    waits for the seed, so the seed still sees the episode live and leaves it alone."""
    async with _memory(tmp_path, "archive") as rig:
        em = rig.em
        await _store(rig, 0)
        lock = _ObservedLock()
        em._store_write_lock = lock  # test-only private access: the store write lock, observed
        archive = em._episode_archive  # test-only private access
        assert archive is not None  # premise
        read = archive.archived_keys
        answered, release = asyncio.Event(), asyncio.Event()

        async def _held(episode_ids: Sequence[str]) -> Any:
            keys = await read(episode_ids)
            answered.set()
            await release.wait()
            return keys

        monkeypatch.setattr(archive, "archived_keys", _held)
        seed: asyncio.Task[Any] = asyncio.create_task(em.seed([_episode(0)]))
        tasks = [seed]
        try:
            assert await _reached(answered, seed)
            evict: asyncio.Task[Any] = asyncio.create_task(em.evict_by_ids(["ep-000"], reason=_DECAY))
            tasks.append(evict)
            # The eviction meets the seed's lock. Were there none, it would run to its end here.
            await asyncio.wait({lock.contended, evict}, return_when=asyncio.FIRST_COMPLETED, timeout=10)
            release.set()
            assert await asyncio.wait_for(seed, timeout=10) == 0
            assert await asyncio.wait_for(evict, timeout=10) == 1
        finally:
            release.set()
            await _cancel_all(tasks)

        assert _live(rig) == set()
        assert [row["episode_id"] for row in _archive_rows(rig.root)] == ["ep-000"]


async def test_a_probe_seeds_its_constant_ids_again_after_its_cleanup(tmp_path: Path) -> None:
    """The other caller of seed(): a recall probe uses the same ids in every run and erases them afterwards."""
    async with _memory(tmp_path, "archive") as rig:
        for _ in range(2):
            ids = await _seed_test_episodes(rig.em, [_episode(0)])
            assert _live(rig) == {"ep-000"}
            assert await rig.em.evict_by_ids(ids, reason=_DECAY) == 1  # premise: archived while the probe ran
            await _cleanup_test_episodes(rig.em, ids)
            assert _archive_rows(rig.root) == []
