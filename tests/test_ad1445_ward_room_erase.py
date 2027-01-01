"""AD-1445 (#2359): the Captain erases one Ward Room reply or thread by its id, live and in every archive file.

A real ``WardRoomService`` over SQLite and its archive files, both in ``tmp_path``, asked through the real app's route
(S2a's client). Archive copies are written by the prune's own code. Three tests have a real episodic memory, and one of
them a real knowledge store. A stand-in refuses to replace a file that is open where the system itself would not (not
Windows). Does not prove: that no byte of a text is left on the disk itself, or anything about the stores that the answer
lists as not covered.
"""

from __future__ import annotations

import dataclasses
import importlib
import json
import os
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, BinaryIO

import httpx
import pytest

from probos.config import KnowledgeConfig
from probos.config_models.crew import WardRoomConfig
from probos.knowledge.store import KnowledgeStore
from probos.maintenance.rebuild_episodic import rebuild_from_wardroom
from probos.types import AnchorFrame, EpisodeStoreOutcome
from probos.ward_room.lookup import MAX_LINE_BYTES, render_lookup
from probos.ward_room.service import WardRoomService
from tests.test_ad1340_s2a_lookup_route import _client, _episode, _memory, _post, _runtime

ROUTE = "/api/security/forget/ward-room"
FORGET = "/api/security/forget"
FORGE = "forge-1"
LAFORGE = "laforge-1"
TITLE = "The armoury key"
OPENING = "Who keeps the key of the armoury?"
FIRST = "The spare coil is hidden behind panel nine."
SECOND = "The spare coil was moved to locker twelve."
KEPT = "Relay 4 is at 93 percent of its rated load."
MONTH = "ward_room_archive_2026-12.jsonl"
EARLIER_MONTH = "ward_room_archive_2026-10.jsonl"
NO_SUCH_ID = "00000000-0000-4000-8000-000000000000"
THREAD_ID = "aaaaaaaa-0000-4000-8000-000000000001"
OTHER_ID = "bbbbbbbb-0000-4000-8000-000000000002"
TOKEN = "ad1445-test-token"
UNSEEN = "Source: one was given, but no post or record you can see matches it."


def _erase() -> Any:
    """The new module, looked up inside each test, so that a missing one is that test's own failure."""
    return importlib.import_module("probos.ward_room.erase")


@asynccontextmanager
async def _ship(tmp_path: Path) -> AsyncIterator[Any]:
    """A started Ward Room that knows its archive directory. ``room`` holds its database and its archive, nothing else."""
    room = tmp_path / "room"
    room.mkdir()
    ward_room = WardRoomService(db_path=str(room / "wr.db"), emit_event=lambda *_args, **_kwargs: None)
    await ward_room.start()
    try:
        await ward_room.start_prune_loop(WardRoomConfig(enabled=True), room / "archive")
        await ward_room.stop_prune_loop()
        channel = await ward_room.get_channel_by_department("engineering")
        await ward_room.subscribe(FORGE, channel.id)
        yield ward_room
    finally:
        await ward_room.stop()


async def _thread(ward_room: Any, title: str = TITLE, body: str = OPENING) -> Any:
    channel = await ward_room.get_channel_by_department("engineering")
    return await ward_room.create_thread(channel.id, FORGE, title, body, author_callsign="Forge")


async def _reply(ward_room: Any, thread_id: str, body: str, **more: Any) -> Any:
    return await ward_room.create_post(thread_id, FORGE, body, author_callsign="Forge", **more)


async def _rows(ward_room: Any, sql: str, *params: Any) -> list[tuple[Any, ...]]:
    async with ward_room._db.execute(sql, params) as cursor:
        return [tuple(row) async for row in cursor]


async def _run(ward_room: Any, sql: str, *params: Any) -> None:
    await ward_room._db.execute(sql, params)
    await ward_room._db.commit()


def _archive(tmp_path: Path) -> Path:
    return tmp_path / "room" / "archive"


async def _archive_copy(ward_room: Any, path: Path, times: int = 1) -> None:
    """What the prune writes of every thread, without its delete: the state that a delete which failed leaves behind."""
    await _run(ward_room, "UPDATE threads SET last_activity = 1000.0")
    threads = ward_room._threads
    selection = await threads._select_pruneable(7, 30, 0)
    records, _ = await threads._archive_records(selection.ids, selection)
    assert records, "premise: there is something to archive"
    for _ in range(times):
        threads._write_archive_sync(str(path), records)


def _holding(tmp_path: Path, *texts: str) -> list[str]:
    """The names of the Ward Room's files whose bytes hold one of ``texts``. The -shm file is an index and holds none."""
    return sorted(
        path.name
        for path in (tmp_path / "room").rglob("*")
        if path.is_file() and not path.name.endswith("-shm") and any(text.encode() in path.read_bytes() for text in texts)
    )


async def _look(ward_room: Any, ref: str) -> str:
    return render_lookup(await ward_room.lookup_record(FORGE, ref))


async def _rebuilt(tmp_path: Path) -> str:
    """What ``probos rebuild-episodic`` would store as episodes, as one text."""
    stored: list[str] = []

    async def keep(kwargs: dict[str, Any]) -> None:
        stored.append(kwargs["user_input"])

    report = await rebuild_from_wardroom(
        wardroom_db=tmp_path / "room" / "wr.db", store_episode=keep, progress_every=0,
    )
    assert report.errors == []
    return "\n".join(stored)


async def _markers(ward_room: Any) -> list[tuple[Any, ...]]:
    return await _rows(
        ward_room, "SELECT target_id, target_type, action, reason, moderator_id, channel_id FROM mod_actions",
    )


async def _ask(
    ward_room: Any, tmp_path: Path, body: Any, *, path: str = ROUTE, memory: Any = None, token: str = "",
    headers: dict[str, str] | None = None, copies: KnowledgeStore | None = None, content: bytes | None = None,
) -> httpx.Response:
    """The Captain's request, through the real app. ``content`` is sent as it is, in place of ``body``."""
    runtime = _runtime(tmp_path, memory, token=token)
    runtime.ward_room = ward_room
    runtime._knowledge_store = copies
    async with _client(runtime) as client:
        return await _post(client, path, body, headers=headers, content=content)


def _line(thread_id: str, text: str = KEPT) -> bytes:
    """One archive line in the prune's shape."""
    return (json.dumps({"thread_id": thread_id, "channel_id": "c", "title": "t", "body": text, "posts": []}) + "\n").encode()


# -- Nothing of it is left ----------------------------------------------------------------------------------------------


async def test_an_erased_reply_is_gone_from_every_store_and_does_not_come_back(tmp_path: Path) -> None:
    async with _memory(tmp_path / "memory", "archive") as rig, _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply, _kept = await _reply(ward_room, thread.id, FIRST), await _reply(ward_room, thread.id, KEPT)
        await ward_room.edit_post(reply.id, FORGE, SECOND)
        await _archive_copy(ward_room, _archive(tmp_path) / EARLIER_MONTH, times=2)
        await _archive_copy(ward_room, _archive(tmp_path) / MONTH)
        anchors = (
            AnchorFrame(participants=["worf"], thread_id=thread.id, source_origin_id=f"wr-post:{reply.id}"),
            AnchorFrame(participants=["worf"], thread_id=thread.id),
            AnchorFrame(participants=["worf"]),
        )
        for number, anchor in enumerate(anchors):
            stored = await rig.em.store(dataclasses.replace(_episode(number), anchors=anchor))
            assert stored is EpisodeStoreOutcome.STORED
        for text in (FIRST, SECOND):
            held = _holding(tmp_path, text)
            assert {MONTH, EARLIER_MONTH} < set(held), "premise: the database and both files hold it"
        assert SECOND in await _rebuilt(tmp_path), "premise: a rebuild brings it back"

        answer = await _ask(ward_room, tmp_path, {"post_id": reply.id}, memory=rig.em)

        assert answer.status_code == 200, answer.text
        body = answer.json()
        assert (body["kind"], body["id"]) == ("post", reply.id)
        assert body["live"] == {"threads": 0, "posts": 1, "earlier_texts": 1, "votes": 0}
        assert body["archive"] == {"files": 2, "records": 3}
        assert {label: sorted(ids) for label, ids in body["episodes"].items()} == {
            "naming_the_post": ["ep-000"], "naming_the_thread": ["ep-000", "ep-001"],
        }
        told = " ".join(body["not_covered"])
        assert all(word in told for word in ("Episodes", "Quotes", "Backups", "journal", "chat transcripts", "disk"))
        assert _holding(tmp_path, FIRST, SECOND) == []
        assert {MONTH, EARLIER_MONTH} < set(_holding(tmp_path, KEPT)), "the reply beside it stays"
        rebuilt = await _rebuilt(tmp_path)
        assert KEPT in rebuilt and FIRST not in rebuilt and SECOND not in rebuilt
        assert "[deleted: erased by the Captain]" in await _look(ward_room, reply.id)
        await _run(ward_room, "DELETE FROM threads")
        archived = await _look(ward_room, reply.id)
        assert "the Ward Room archive" in archived and "[deleted: erased by the Captain]" in archived
        assert await _markers(ward_room) == [
            (reply.id, "post", "erase", "erased by the Captain", "captain", thread.channel_id),
        ]


async def test_an_erased_thread_takes_its_replies_and_every_copy(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread, other = await _thread(ward_room), await _thread(ward_room, "The relay", KEPT)
        reply, _second = await _reply(ward_room, thread.id, FIRST), await _reply(ward_room, thread.id, "Noted.")
        await ward_room.edit_post(reply.id, FORGE, SECOND)
        await ward_room.endorse(reply.id, "post", LAFORGE, "up")
        paths = [_archive(tmp_path) / name for name in (EARLIER_MONTH, MONTH)]
        await _archive_copy(ward_room, paths[0], times=2)
        await _archive_copy(ward_room, paths[1])
        others = [
            [line for line in path.read_bytes().splitlines(keepends=True) if other.id.encode() in line] for path in paths
        ]
        assert [len(lines) for lines in others] == [2, 1], "premise: the other thread is in both files"

        answer = await _ask(ward_room, tmp_path, {"thread_id": thread.id})

        assert answer.status_code == 200, answer.text
        assert answer.json()["live"] == {"threads": 1, "posts": 2, "earlier_texts": 1, "votes": 1}
        assert answer.json()["archive"] == {"files": 2, "records": 3}
        assert _holding(tmp_path, TITLE, OPENING, FIRST, SECOND) == []
        assert [path.read_bytes() for path in paths] == [b"".join(lines) for lines in others], "its lines stay as they were"
        assert await _rows(ward_room, "SELECT id FROM threads") == [(other.id,)]
        for table in ("posts", "post_earlier_bodies", "endorsements"):
            assert await _rows(ward_room, f"SELECT * FROM {table}") == [], table
        for ref in (thread.id, reply.id):
            assert (await ward_room.lookup_record(FORGE, ref)).outcome == "not_found"
        assert KEPT in await _rebuilt(tmp_path) and OPENING not in await _rebuilt(tmp_path)
        assert [row[:2] for row in await _markers(ward_room)] == [(thread.id, "thread")]


@pytest.mark.parametrize("kind", ["post", "thread"])
async def test_a_record_that_only_the_archive_holds_is_erased(tmp_path: Path, kind: str) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply = await _reply(ward_room, thread.id, FIRST)
        await _run(ward_room, "UPDATE threads SET last_activity = 1000.0")
        await ward_room.prune_old_threads(archive_path=str(_archive(tmp_path) / MONTH))
        assert await _rows(ward_room, "SELECT id FROM posts UNION ALL SELECT id FROM threads") == [], "premise: pruned"
        target = {"post": reply.id, "thread": thread.id}[kind]

        answer = await _ask(ward_room, tmp_path, {f"{kind}_id": target})

        assert answer.status_code == 200, answer.text
        assert set(answer.json()["live"].values()) == {0}
        assert answer.json()["archive"] == {"files": 1, "records": 1}
        assert _holding(tmp_path, FIRST) == []
        assert (_holding(tmp_path, OPENING) == [MONTH]) == (kind == "post"), "a reply's thread stays in the file"
        assert [(row[0], row[1], row[5]) for row in await _markers(ward_room)] == [(target, kind, thread.channel_id)]


@pytest.mark.parametrize("case", ["the-thirteenth-file", "a-line-over-the-lookups-limit"])
async def test_every_archive_file_and_line_is_read(tmp_path: Path, case: str) -> None:
    async with _ship(tmp_path) as ward_room:
        reply = await _reply(ward_room, (await _thread(ward_room)).id, FIRST)
        path = _archive(tmp_path) / "ward_room_archive_2024-12.jsonl"
        await _archive_copy(ward_room, path)
        await _run(ward_room, "DELETE FROM threads")
        if case == "the-thirteenth-file":
            for month in range(1, 13):
                (_archive(tmp_path) / f"ward_room_archive_2025-{month:02d}.jsonl").write_bytes(_line(OTHER_ID))
        else:
            path.write_text(
                json.dumps({**json.loads(path.read_bytes()), "title": "x" * MAX_LINE_BYTES}) + "\n",
                encoding="ascii", newline="\n",
            )
        missed = await ward_room.lookup_record(FORGE, reply.id)
        assert (missed.outcome, missed.complete) == ("not_found", False), "premise: the lookup stops before it"

        answer = await _ask(ward_room, tmp_path, {"post_id": reply.id})

        assert answer.status_code == 200, answer.text
        assert answer.json()["archive"] == {"files": 1, "records": 1}
        assert _holding(tmp_path, FIRST) == []


@pytest.mark.parametrize("kind", ["post", "thread"])
async def test_a_source_that_was_erased_shows_no_text(tmp_path: Path, kind: str) -> None:
    """A thread that is gone reads as a source nobody sees; a deleted reply reads as AD-1443 shows any deleted reply."""
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply = await _reply(ward_room, thread.id, FIRST)
        source, text = (reply, FIRST) if kind == "post" else (thread, OPENING)
        elsewhere = await _thread(ward_room, "The relay", "Is it safe?")
        citing = await _reply(ward_room, elsewhere.id, "As I read it.", origin_ref=f"post:{source.id}")
        assert f"Source text: {text}" in await _look(ward_room, citing.id), "premise: the source is shown"

        answer = await _ask(ward_room, tmp_path, {f"{kind}_id": source.id})

        assert answer.status_code == 200, answer.text
        shown = await _look(ward_room, citing.id)
        assert text not in shown and "As I read it." in shown
        assert ("Source text: [deleted]" if kind == "post" else UNSEEN) in shown.split("\n")


# -- A failure, and the same request again --------------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["post", "thread"])
async def test_a_failure_in_the_archive_step_is_finished_by_the_same_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str,
) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply = await _reply(ward_room, thread.id, FIRST)
        for name in (EARLIER_MONTH, MONTH):
            await _archive_copy(ward_room, _archive(tmp_path) / name)
        request = {f"{kind}_id": {"post": reply.id, "thread": thread.id}[kind]}
        real, drafts = os.replace, []

        def fails_on_the_second_file(source: Any, target: Any) -> None:
            if str(source).endswith(".erasing"):
                drafts.append(str(source))
                if len(drafts) == 2:
                    raise OSError("the disk went away")
            real(source, target)

        with monkeypatch.context() as patch:
            patch.setattr(os, "replace", fails_on_the_second_file)
            failed = await _ask(ward_room, tmp_path, request)

        assert failed.status_code == 503, failed.text
        assert failed.json()["detail"] == {
            "error": "ward_room_archive_not_rewritten", "erased": "in part", "next": "send the same request again",
        }
        assert await _rows(ward_room, "SELECT id FROM posts WHERE body = ?", FIRST) == [], "the live text went first"
        assert {EARLIER_MONTH, MONTH} & set(_holding(tmp_path, FIRST)) == {MONTH}, "one file is left"

        done = await _ask(ward_room, tmp_path, request)

        assert done.status_code == 200, done.text
        assert set(done.json()["live"].values()) == {0}
        assert done.json()["archive"] == {"files": 1, "records": 1}
        assert _holding(tmp_path, FIRST) == []
        assert len(await _markers(ward_room)) == 2, "one marker for each request"


async def test_a_log_that_a_reader_holds_is_said_and_the_same_request_empties_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The thread's row is gone after the first request and no file names it, so only the marker still knows the id."""
    monkeypatch.setattr(_erase(), "LOG_WAIT_MS", 0)
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reader = sqlite3.connect(str(tmp_path / "room" / "wr.db"))
        try:
            reader.execute("BEGIN")
            assert reader.execute("SELECT body FROM threads").fetchall() == [(OPENING,)], "premise: it reads the old state"
            held = await _ask(ward_room, tmp_path, {"thread_id": thread.id})
        finally:
            reader.close()
        assert held.status_code == 503, held.text
        assert held.json()["detail"]["error"] == "ward_room_log_not_emptied"
        assert await _rows(ward_room, "SELECT id FROM threads") == []

        done = await _ask(ward_room, tmp_path, {"thread_id": thread.id})

        assert done.status_code == 200, done.text
        assert _holding(tmp_path, OPENING) == []


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(b'{"thread_id": "aaaa', id="cut-short"),
        pytest.param(b"[]\n", id="not-a-record"),
        pytest.param(b'{"thread_id": "t", "channel_id": "c", "posts": [{"body": "b"}]}\n', id="a-reply-without-an-id"),
    ],
)
async def test_a_line_that_is_no_record_refuses_the_request_and_nothing_changes(tmp_path: Path, line: bytes) -> None:
    async with _ship(tmp_path) as ward_room:
        reply = await _reply(ward_room, (await _thread(ward_room)).id, FIRST)
        await _archive_copy(ward_room, _archive(tmp_path) / EARLIER_MONTH)
        (_archive(tmp_path) / "ward_room_archive_2026-11.jsonl").write_bytes(_line(OTHER_ID) + line)
        before = {path.name: path.read_bytes() for path in _archive(tmp_path).iterdir()}

        answer = await _ask(ward_room, tmp_path, {"post_id": reply.id})

        assert answer.status_code == 409, answer.text
        detail = answer.json()["detail"]
        assert (detail["error"], detail["where"], detail["erased"]) == (
            "ward_room_archive_unreadable", "ward_room_archive_2026-11.jsonl line 2", "nothing",
        )
        assert {path.name: path.read_bytes() for path in _archive(tmp_path).iterdir()} == before
        assert await _rows(ward_room, "SELECT body, deleted FROM posts") == [(FIRST, 0)]
        assert await _markers(ward_room) == []


@pytest.mark.parametrize(
    ("case", "error"),
    [
        pytest.param("directory", "ward_room_archive_unknown", id="no-archive-directory"),
        pytest.param("pragma", "ward_room_secure_delete_off", id="secure-delete-off"),
    ],
)
async def test_it_refuses_what_it_could_not_finish(tmp_path: Path, case: str, error: str) -> None:
    async with _ship(tmp_path) as ward_room:
        reply = await _reply(ward_room, (await _thread(ward_room)).id, FIRST)
        if case == "directory":
            ward_room._threads._archive_dir = None
        else:
            await _run(ward_room, "PRAGMA secure_delete=OFF")
        answer = await _ask(ward_room, tmp_path, {"post_id": reply.id})
        assert answer.status_code == 409, answer.text
        assert answer.json()["detail"]["error"] == error
        assert await _rows(ward_room, "SELECT body, deleted FROM posts") == [(FIRST, 0)]
        assert await _markers(ward_room) == []


# -- A file that a lookup holds open --------------------------------------------------------------------------------------


def _held_open(path: Path, monkeypatch: pytest.MonkeyPatch) -> BinaryIO:
    """A reader's open file. Windows itself refuses to replace it; elsewhere a stand-in refuses in the same way."""
    handle = open(path, "rb")
    if os.name != "nt":
        real = os.replace

        def refuses(source: Any, target: Any) -> None:
            if not handle.closed:
                raise PermissionError(13, "a reader has the file open", str(target))
            real(source, target)

        monkeypatch.setattr(os, "replace", refuses)
    return handle


def test_a_file_that_a_reader_holds_is_replaced_once_it_is_let_go(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    erase = _erase()
    path = tmp_path / MONTH
    path.write_bytes(_line(THREAD_ID, FIRST) + _line(OTHER_ID))
    handle, waits = _held_open(path, monkeypatch), []

    def lets_go(seconds: float) -> None:
        waits.append(seconds)
        handle.close()

    erase.rewrite_archive(path, "thread", THREAD_ID, pause=lets_go)
    assert waits == [erase.REPLACE_WAITS[0]]
    assert path.read_bytes() == _line(OTHER_ID)


def test_a_file_that_stays_held_is_left_whole_after_a_bounded_wait(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    erase = _erase()
    path = tmp_path / MONTH
    path.write_bytes(_line(THREAD_ID, FIRST))
    handle, waits = _held_open(path, monkeypatch), []
    try:
        with pytest.raises(PermissionError):
            erase.rewrite_archive(path, "thread", THREAD_ID, pause=waits.append)
    finally:
        handle.close()
    assert waits == list(erase.REPLACE_WAITS)
    assert path.read_bytes() == _line(THREAD_ID, FIRST)
    assert [one.name for one in tmp_path.iterdir()] == [MONTH], "no draft is left"


# -- One statement, one lock ----------------------------------------------------------------------------------------------


async def test_the_marker_and_the_erase_are_one_statement(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply = await _reply(ward_room, thread.id, FIRST, origin_ref=f"post:{thread.id}")
        await ward_room.edit_post(reply.id, FORGE, SECOND)
        mark = "INSERT INTO mod_actions VALUES (?, 'c', ?, 'post', ?, 'erased by the Captain', 'captain', 1.0)"
        state = (
            "SELECT body, origin_ref, deleted, deleted_by, delete_reason, "
            "(SELECT COUNT(*) FROM post_earlier_bodies) FROM posts"
        )
        as_it_was = [(SECOND, f"post:{thread.id}", 0, "", "", 1)]
        await _run(ward_room, mark, "m-1", reply.id, "lock")
        assert await _rows(ward_room, state) == as_it_was, "another action erases nothing"

        await ward_room._db.execute(mark, ("m-2", reply.id, "erase"))

        assert await _rows(ward_room, state) == [("", None, 1, "captain", "erased by the Captain", 0)]
        other = sqlite3.connect(str(tmp_path / "room" / "wr.db"))
        try:
            assert other.execute(state).fetchall() == as_it_was, "nobody else sees half of it"
            assert other.execute("SELECT id FROM mod_actions").fetchall() == [("m-1",)]
        finally:
            other.close()
        await ward_room._db.rollback()
        assert await _rows(ward_room, state) == as_it_was


async def test_an_erase_holds_the_lock_of_the_prune(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _erase()
    held: list[bool] = []
    async with _ship(tmp_path) as ward_room:

        async def notes_the_lock(*_args: Any) -> None:
            held.append(ward_room._threads._prune_lock.locked())

        monkeypatch.setattr(importlib.import_module("probos.ward_room.threads"), "erase_from_ward_room", notes_the_lock)
        assert await ward_room.erase_record("post", NO_SUCH_ID) is None
    assert held == [True]


# -- What the route takes, and from whom ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"post_id": NO_SUCH_ID[:8]}, id="the-start-of-an-id"),
        pytest.param({"thread_id": THREAD_ID.upper()}, id="upper-case"),
        pytest.param({"post_id": NO_SUCH_ID + "\n"}, id="a-line-break-after-it"),
        pytest.param({"post_id": [NO_SUCH_ID]}, id="a-list"),
        pytest.param({"post_id": NO_SUCH_ID, "text": "coil"}, id="a-text-beside-it"),
        pytest.param({"post_id": NO_SUCH_ID, "thread_id": THREAD_ID}, id="both"),
        pytest.param({}, id="none"),
    ],
)
async def test_only_one_whole_id_is_taken(tmp_path: Path, body: dict[str, Any]) -> None:
    async with _ship(tmp_path) as ward_room:
        answer = await _ask(ward_room, tmp_path, body)
        assert answer.status_code == 422, answer.text


@pytest.mark.parametrize(
    ("kind", "again"),
    [
        pytest.param("post", "post_id", id="the-same-name"),
        pytest.param("thread", "thread\\u005fid", id="the-name-with-an-escape"),
    ],
)
async def test_a_second_id_under_the_same_name_is_refused(tmp_path: Path, kind: str, again: str) -> None:
    """Sent as raw text, because a dict cannot hold one name twice."""
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply = await _reply(ward_room, thread.id, FIRST)
        target = {"post": reply.id, "thread": thread.id}[kind]
        twice = f'{{"{kind}_id": "{NO_SUCH_ID}", "{again}": "{target}"}}'
        assert json.loads(twice) == {f"{kind}_id": target}, "premise: a parser keeps the last one and says nothing"
        as_json = {"Content-Type": "application/json"}

        refused = await _ask(ward_room, tmp_path, None, content=twice.encode(), headers=as_json)

        assert refused.status_code == 422, refused.text
        assert refused.json()["detail"] == "repeated_member_in_body"
        assert await _rows(ward_room, "SELECT body, deleted FROM posts") == [(FIRST, 0)]
        assert await _markers(ward_room) == []
        once = json.dumps({f"{kind}_id": target}).encode()
        taken = await _ask(ward_room, tmp_path, None, content=once, headers=as_json)
        assert taken.status_code == 200, taken.text


async def test_an_unknown_id_and_an_opening_posts_id_as_a_reply_are_not_found(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        for body in ({"post_id": NO_SUCH_ID}, {"thread_id": NO_SUCH_ID}, {"post_id": thread.id}):
            answer = await _ask(ward_room, tmp_path, body)
            assert answer.status_code == 404, answer.text
            assert "give that as thread_id" in answer.json()["detail"]
        assert await _rows(ward_room, "SELECT body FROM threads") == [(OPENING,)]
        assert await _markers(ward_room) == []


@pytest.mark.parametrize(
    ("path", "body", "status"),
    [
        pytest.param(FORGET, {"episode_id": "ep-000"}, 200, id="forget"),
        pytest.param(ROUTE, {"thread_id": NO_SUCH_ID}, 404, id="ward-room"),
    ],
)
async def test_a_configured_token_guards_both_routes(
    tmp_path: Path, path: str, body: dict[str, Any], status: int,
) -> None:
    async with _ship(tmp_path) as ward_room:
        answers = [
            (await _ask(ward_room, tmp_path, body, path=path, token=TOKEN, headers=headers)).status_code
            for headers in (None, {"Authorization": "Bearer wrong"}, {"Authorization": f"Bearer {TOKEN}"})
        ]
    assert answers == [401, 401, status]


async def test_an_episode_read_that_fails_is_said(tmp_path: Path) -> None:
    """The memory here has no read of its live episodes, so the list cannot be made."""
    async with _ship(tmp_path) as ward_room:
        reply = await _reply(ward_room, (await _thread(ward_room)).id, FIRST)
        answer = await _ask(ward_room, tmp_path, {"post_id": reply.id}, memory=object())
        assert answer.status_code == 200, answer.text
        assert answer.json()["episodes"] is None
        assert answer.json()["live"]["posts"] == 1, "the erase itself is done"


async def test_without_an_episodic_memory_the_list_is_missing_and_not_empty(tmp_path: Path) -> None:
    """The knowledge store can hold a copy that names the record, and what the memory held is not known."""
    copies = KnowledgeStore(KnowledgeConfig(enabled=True, repo_path=str(tmp_path / "knowledge"), auto_commit=False))
    await copies.initialize()
    async with _memory(tmp_path / "memory", "archive") as rig, _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        await copies.store_episode(dataclasses.replace(_episode(0), user_input=f"Read again: {thread.id}"))

        without = await _ask(ward_room, tmp_path, {"thread_id": thread.id}, copies=copies)
        having = await _ask(ward_room, tmp_path, {"thread_id": thread.id}, copies=copies, memory=rig.em)

        assert [answer.status_code for answer in (without, having)] == [200, 200], without.text
        assert without.json()["episodes"] is None
        assert having.json()["episodes"] == {"naming_the_thread": ["ep-000"]}, "with a memory, the copy is read and listed"


async def test_a_reply_asked_again_after_its_thread_says_that_the_threads_list_is_missing(tmp_path: Path) -> None:
    """Both are erased, so only the reply's marker is left, and it does not hold the thread's id."""
    async with _memory(tmp_path / "memory", "archive") as rig, _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply = await _reply(ward_room, thread.id, FIRST)
        anchors = (
            AnchorFrame(participants=["worf"], thread_id=thread.id, source_origin_id=f"wr-post:{reply.id}"),
            AnchorFrame(participants=["worf"], thread_id=thread.id),
        )
        for number, anchor in enumerate(anchors):
            stored = await rig.em.store(dataclasses.replace(_episode(number), anchors=anchor))
            assert stored is EpisodeStoreOutcome.STORED

        answers = [
            await _ask(ward_room, tmp_path, body, memory=rig.em)
            for body in ({"post_id": reply.id}, {"thread_id": thread.id}, {"post_id": reply.id})
        ]

        assert [answer.status_code for answer in answers] == [200, 200, 200], answers[-1].text
        first, second, again = (answer.json()["episodes"] for answer in answers)
        assert sorted(first["naming_the_thread"]) == ["ep-000", "ep-001"]
        assert sorted(second["naming_the_thread"]) == ["ep-000", "ep-001"], "the thread's own answer has the list"
        assert again == {"naming_the_thread": None, "naming_the_post": ["ep-000"]}


@pytest.mark.parametrize("case", ["none", "stopped"])
async def test_a_ward_room_that_is_not_open_says_so(tmp_path: Path, case: str) -> None:
    async with _ship(tmp_path) as ward_room:
        pass
    answer = await _ask(None if case == "none" else ward_room, tmp_path, {"post_id": NO_SUCH_ID})
    assert answer.status_code == 503, answer.text
    assert answer.json()["detail"] == "ward_room_unavailable"
