"""AD-1437 (#2315): a crew member looks up a record of any channel that is not a DM.

A real ``WardRoomService`` over SQLite in ``tmp_path``, asked through the chain's own QUERY step, and a real
``RecordsStore`` for the record above a reader's clearance. No model runs.
Does not prove: listing or searching a channel (#2318), or how a chain decides to look a record up.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.sub_task import SubTaskSpec, SubTaskType
from probos.cognitive.sub_tasks.query import _query_ward_room_lookup
from probos.config_models.crew import WardRoomConfig
from probos.config_models.knowledge import RecordsConfig
from probos.knowledge.records_store import RecordsStore
from probos.ward_room.lookup import LOOKUP_FOUND, LOOKUP_NOT_FOUND
from probos.ward_room.service import WardRoomService

FORGE = "forge-1"  # Engineering
LAFORGE = "laforge-1"  # Engineering
CHAPEL = "chapel-1"  # Medical
WORF = "worf-1"  # the ship-wide channel only
GUEST = "guest-1"  # a member of one DM and of nothing else
_SPEC = SubTaskSpec(sub_task_type=SubTaskType.QUERY, name="lookup", context_keys=("ward_room_lookup",))


@asynccontextmanager
async def _ship(tmp_path: Path, events: list[Any] | None = None) -> AsyncIterator[Any]:
    """A started Ward Room with its crew subscribed; ``events`` collects what it emits."""
    heard = events if events is not None else []
    ward_room = WardRoomService(
        db_path=str(tmp_path / "wr.db"), emit_event=lambda *args, **kwargs: heard.append(args),
    )
    await ward_room.start()
    try:
        engineering = await ward_room.get_channel_by_department("engineering")
        medical = await ward_room.get_channel_by_department("medical")
        all_hands = next(channel for channel in await ward_room.list_channels() if channel.name == "All Hands")
        for agent_id, channel in ((FORGE, engineering), (LAFORGE, engineering), (CHAPEL, medical), (WORF, all_hands)):
            await ward_room.subscribe(agent_id, channel.id)
        yield ward_room
    finally:
        await ward_room.stop()


async def _read(ward_room: Any, reader: str, ref: str) -> tuple[str, str]:
    """What the chain's lookup step answers ``reader``: the outcome and the text."""
    answer = await _query_ward_room_lookup(
        SimpleNamespace(ward_room=ward_room), _SPEC, {"ward_room_lookup_ref": ref, "_agent_id": reader},
    )
    return answer["ward_room_lookup_outcome"], answer["ward_room_lookup"]


async def _engineering_thread(ward_room: Any, body: str = "Relay 4 is at 93 percent.") -> str:
    """The first 8 characters of the id of a new Engineering thread by FORGE."""
    engineering = await ward_room.get_channel_by_department("engineering")
    thread = await ward_room.create_thread(engineering.id, FORGE, "Plasma relay", body, author_callsign="Forge")
    return thread.id[:8]


async def test_a_crew_member_outside_a_department_reads_its_record_live_and_archived(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        archive = tmp_path / "ward_room_archive"
        await ward_room.start_prune_loop(WardRoomConfig(prune_interval_seconds=3600.0), archive)
        await ward_room.stop_prune_loop()
        ref = await _engineering_thread(ward_room)

        for stage in ("live", "archived"):
            if stage == "archived":
                await ward_room.prune_old_threads(
                    retention_days=-1, retention_days_endorsed=-1,
                    archive_path=str(archive / "ward_room_archive_2026-10.jsonl"),
                )
            for reader in (CHAPEL, WORF):
                outcome, text = await _read(ward_room, reader, ref)
                assert outcome == LOOKUP_FOUND, (stage, reader)
                assert "Relay 4 is at 93 percent." in text and "#Engineering" in text


async def test_any_crew_member_reads_a_custom_channels_record(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        channel = await ward_room.create_channel("Warp theory", "custom", FORGE)
        thread = await ward_room.create_thread(channel.id, FORGE, "Field notes", "Open notes.", author_callsign="Forge")

        outcome, text = await _read(ward_room, CHAPEL, thread.id[:8])

    assert outcome == LOOKUP_FOUND and "Open notes." in text


async def test_a_direct_message_stays_shut_to_everyone_but_its_two_members(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        channel = await ward_room.get_or_create_dm_channel(FORGE, LAFORGE, "Forge", "LaForge")
        thread = await ward_room.create_thread(channel.id, FORGE, "[DM]", "Between us.", author_callsign="Forge")
        ref = thread.id[:8]

        for reader in (FORGE, LAFORGE):
            assert (await _read(ward_room, reader, ref))[0] == LOOKUP_FOUND, reader
        for reader in (CHAPEL, WORF, GUEST, "captain"):
            outcome, text = await _read(ward_room, reader, ref)
            assert outcome == LOOKUP_NOT_FOUND and "Between us." not in text, reader


@pytest.mark.parametrize("reader", ["stranger-1", "captain", GUEST])
async def test_an_id_that_is_in_no_open_channel_reads_none(tmp_path: Path, reader: str) -> None:
    async with _ship(tmp_path) as ward_room:
        await ward_room.get_or_create_dm_channel(GUEST, FORGE, "Guest", "Forge")
        ref = await _engineering_thread(ward_room)

        outcome, text = await _read(ward_room, reader, ref)

    assert outcome == LOOKUP_NOT_FOUND and "Relay 4" not in text


async def test_a_record_above_the_readers_clearance_stays_shut_when_a_thread_names_it(tmp_path: Path) -> None:
    store = RecordsStore(RecordsConfig(repo_path=str(tmp_path / "records"), auto_commit=False))
    await store.initialize()
    await store.write_entry(
        author=FORGE, path="reports/core-margin.md", content="Margin 4 percent.", message="report",
        classification="department", department="engineering",
    )
    await store.write_entry(
        author=FORGE, path="notebooks/forge/doubts.md", content="I doubt it.", message="note", classification="private",
    )
    async with _ship(tmp_path) as ward_room:
        ref = await _engineering_thread(ward_room, "See reports/core-margin.md and notebooks/forge/doubts.md.")

        outcome, text = await _read(ward_room, CHAPEL, ref)

    assert outcome == LOOKUP_FOUND and "reports/core-margin.md" in text
    assert "Margin 4 percent." not in text and "I doubt it." not in text
    assert await store.read_entry("reports/core-margin.md", CHAPEL, "medical") is None
    assert await store.read_entry("reports/core-margin.md", LAFORGE, "engineering") is not None
    assert await store.read_entry("notebooks/forge/doubts.md", CHAPEL, "medical") is None
    assert await store.read_entry("notebooks/forge/doubts.md", LAFORGE, "engineering") is None


async def test_a_lookup_sends_no_live_notice_and_makes_nobody_a_member(tmp_path: Path) -> None:
    events: list[Any] = []
    async with _ship(tmp_path, events) as ward_room:
        ref = await _engineering_thread(ward_room)
        members = await ward_room.get_all_channel_members()
        unread = await ward_room.get_unread_counts(CHAPEL)
        sent = len(events)
        assert sent > 0, "premise: a new thread is announced"

        outcome, _text = await _read(ward_room, CHAPEL, ref)

        assert outcome == LOOKUP_FOUND
        assert len(events) == sent
        assert await ward_room.get_all_channel_members() == members
        assert await ward_room.get_unread_counts(CHAPEL) == unread
