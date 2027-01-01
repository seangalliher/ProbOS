"""AD-1446 (#2359): the Captain finds Ward Room replies and threads by a text, to erase them by their ids.

AD-1445's rig: a real ``WardRoomService`` over SQLite and its archive files in ``tmp_path``, asked through the real app's
route. Archive copies are written by the prune's own code, or by hand where a line must be wrong. The last tests hold the
three gaps of AD-1445 that this change repairs, and that a count of the statistics from before an erase or a requested
retention pass is not kept after it, however that ended. Does not prove: how long a search takes on a large archive, or
that no tool of an agent can reach the route while no token is configured (the contract's section 2.9 says which can).
"""

from __future__ import annotations

import asyncio
import importlib
import json
import os
import re
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import probos
from probos.cognitive.episode_archive import EpisodeArchiveIntegrityError
from tests.test_ad1340_s2a_lookup_route import _memory
from tests.test_ad1445_ward_room_erase import (
    EARLIER_MONTH,
    FIRST,
    FORGE,
    KEPT,
    MONTH,
    OTHER_ID,
    SECOND,
    THREAD_ID,
    TITLE,
    TOKEN,
    _archive,
    _archive_copy,
    _ask,
    _line,
    _reply,
    _rows,
    _run,
    _ship,
    _thread,
)

FINDER = "/api/security/forget/ward-room/find"
NOVEMBER = "ward_room_archive_2026-11.jsonl"


def _finder() -> Any:
    """The new module, looked up inside each test, so that a missing one is that test's own failure."""
    return importlib.import_module("probos.ward_room.find")


async def _find(ward_room: Any, tmp_path: Path, text: str) -> dict[str, Any]:
    answer = await _ask(ward_room, tmp_path, {"text": text}, path=FINDER)
    assert answer.status_code == 200, answer.text
    return dict(answer.json())


def _write(tmp_path: Path, **months: bytes) -> None:
    """Archive files by month, for example ``m2026_12=...``."""
    _archive(tmp_path).mkdir(parents=True, exist_ok=True)
    for month, content in months.items():
        (_archive(tmp_path) / f"ward_room_archive_{month[1:].replace('_', '-')}.jsonl").write_bytes(content)


def _record(**more: Any) -> bytes:
    """One archive line with the shape of a record; ``more`` puts a wrong value in."""
    whole = {"thread_id": OTHER_ID, "channel_id": "c", "title": "t", "body": KEPT, "posts": []}
    return (json.dumps({**whole, **more}) + "\n").encode()


# -- What is found, and where ---------------------------------------------------------------------------------------------


async def test_a_reply_is_found_by_its_text_and_is_gone_once_its_id_is_erased(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        reply, kept = await _reply(ward_room, thread.id, FIRST), await _reply(ward_room, thread.id, KEPT)
        await ward_room.edit_post(reply.id, FORGE, SECOND)
        for name in (EARLIER_MONTH, MONTH):
            await _archive_copy(ward_room, _archive(tmp_path) / name)
        channel = await ward_room.get_channel_by_department("engineering")

        now = await _find(ward_room, tmp_path, "SPARE  coil was MOVED")
        earlier = await _find(ward_room, tmp_path, "hidden behind panel")

        record = {
            "kind": "post", "id": reply.id, "thread_id": thread.id, "channel": channel.name, "author": "Forge",
            "written_at": reply.created_at, "found_in": ["text"], "places": ["live", MONTH, EARLIER_MONTH],
            "excerpt": SECOND,
        }
        assert now["records"] == [record]
        assert earlier["records"] == [{**record, "found_in": ["earlier text"], "excerpt": FIRST}]
        for answer in (now, earlier):
            assert (answer["found"], answer["listed"], answer["archive_files"]) == (1, 1, 2)
            assert (answer["complete"], answer["not_read"]) == (True, {"count": 0, "first": []})
            assert "Nothing was erased" in " ".join(answer["notes"])

        erased = await _ask(ward_room, tmp_path, {f"{record['kind']}_id": record["id"]})

        assert erased.status_code == 200, erased.text
        for text in ("spare coil", "hidden behind panel"):
            again = await _find(ward_room, tmp_path, text)
            assert (again["records"], again["found"], again["complete"]) == ([], 0, True)
        assert [one["id"] for one in (await _find(ward_room, tmp_path, "93 percent"))["records"]] == [kept.id]


async def test_a_thread_is_found_by_its_title_and_its_opening_text_live_and_pruned(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        live = await _find(ward_room, tmp_path, "ARMOURY")
        await _run(ward_room, "UPDATE threads SET last_activity = 1000.0")
        await ward_room.prune_old_threads(archive_path=str(_archive(tmp_path) / MONTH))
        assert await _rows(ward_room, "SELECT id FROM threads") == [], "premise: pruned"

        pruned = await _find(ward_room, tmp_path, "ARMOURY")

        assert live["found"] == pruned["found"] == 1
        record = live["records"][0]
        assert (record["kind"], record["id"], record["thread_id"]) == ("thread", thread.id, thread.id)
        assert (record["found_in"], record["places"], record["excerpt"]) == (["title", "text"], ["live"], TITLE)
        assert pruned["records"] == [{**record, "places": [MONTH]}]


async def test_a_text_is_one_phrase_and_no_pattern(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        bolt = await _reply(ward_room, thread.id, "Bolt\n  twelve holds.")
        relay = await _reply(ward_room, thread.id, "Relay (4) is at 93.5 percent.")
        await _reply(ward_room, thread.id, "Relay 4 is at 9345 units.")
        for text, wanted in (("Bolt twelve", [bolt.id]), ("(4) is at", [relay.id]), ("93.5", [relay.id]), ("Relay percent", [])):
            answer = await _find(ward_room, tmp_path, text)
            assert [one["id"] for one in answer["records"]] == wanted, text


async def test_the_oldest_of_thirteen_archive_files_is_read(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        _write(tmp_path, m2024_12=_line(THREAD_ID, FIRST), **{f"m2025_{month:02d}": _line(OTHER_ID) for month in range(1, 13)})
        answer = await _find(ward_room, tmp_path, "spare coil")
        assert [(one["id"], one["places"]) for one in answer["records"]] == [
            (THREAD_ID, ["ward_room_archive_2024-12.jsonl"]),
        ]
        assert (answer["archive_files"], answer["complete"]) == (13, True)


# -- The answer has a length, and says so -----------------------------------------------------------------------------------


async def test_the_list_is_cut_and_the_number_is_not(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_finder(), "MAX_RECORDS_LISTED", 2)
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        replies = [await _reply(ward_room, thread.id, f"Crate {number} holds a flux valve.") for number in range(3)]
        for number, reply in enumerate(replies):
            await _run(ward_room, "UPDATE posts SET created_at = ? WHERE id = ?", 1000.0 + number, reply.id)
        await _archive_copy(ward_room, _archive(tmp_path) / MONTH)

        answer = await _find(ward_room, tmp_path, "flux valve")

        assert (answer["found"], answer["listed"], answer["complete"]) == (3, 2, True)
        assert [(one["id"], one["places"]) for one in answer["records"]] == [
            (reply.id, ["live", MONTH]) for reply in (replies[2], replies[1])
        ], "the newest first, and every place of a listed record"


async def test_an_excerpt_is_short_and_shows_where_it_is_cut(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        body = "a" * 100 + " panel nine " + "b" * 500
        await _reply(ward_room, (await _thread(ward_room)).id, body)
        answer = await _find(ward_room, tmp_path, "panel nine")
        assert [one["excerpt"] for one in answer["records"]] == ["..." + body[61:261] + "..."]


# -- What cannot be read is said --------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(b'{"thread_id": "aaaa\n', id="cut-short"),
        pytest.param(_record(thread_id=""), id="an-empty-thread-id"),
        pytest.param(_record(posts=[{"id": "p"}]), id="a-reply-without-a-text"),
        pytest.param(_record(posts=[{"id": "p", "body": "b", "earlier_bodies": {"body": FIRST}}]), id="earlier-texts-in-no-list"),
    ],
)
async def test_a_line_that_cannot_be_read_is_named_and_the_next_one_is_searched(tmp_path: Path, line: bytes) -> None:
    async with _ship(tmp_path) as ward_room:
        _write(tmp_path, m2026_12=line + _line(THREAD_ID, FIRST))
        answer = await _find(ward_room, tmp_path, "spare coil")
        assert [one["id"] for one in answer["records"]] == [THREAD_ID]
        assert (answer["complete"], answer["not_read"]) == (False, {"count": 1, "first": [f"{MONTH} line 1"]})


@pytest.mark.parametrize(
    ("case", "place"),
    [
        pytest.param("file", NOVEMBER, id="a-file-that-does-not-open"),
        pytest.param("directory", "ward_room_archive_unknown", id="no-archive-directory"),
    ],
)
async def test_an_archive_that_cannot_be_read_does_not_look_clean(tmp_path: Path, case: str, place: str) -> None:
    async with _ship(tmp_path) as ward_room:
        reply = await _reply(ward_room, (await _thread(ward_room)).id, FIRST)
        if case == "file":
            (_archive(tmp_path) / NOVEMBER).mkdir(parents=True)  # a directory of that name: opening it fails
        else:
            ward_room._archive_dir = None
        answer = await _find(ward_room, tmp_path, "spare coil")
        assert [(one["id"], one["places"]) for one in answer["records"]] == [(reply.id, ["live"])]
        assert (answer["complete"], answer["not_read"]) == (False, {"count": 1, "first": [place]})


async def test_the_list_of_unread_places_is_cut_and_their_number_is_not(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        _write(tmp_path, m2026_12=b"[]\n" * 25)
        answer = await _find(ward_room, tmp_path, "spare coil")
        assert answer["not_read"] == {"count": 25, "first": [f"{MONTH} line {number}" for number in range(1, 21)]}


async def test_a_line_that_was_edited_by_hand_does_not_break_the_answer(tmp_path: Path) -> None:
    """A time that is no number and half of a surrogate pair: JSON can hold both, and an answer cannot."""
    async with _ship(tmp_path) as ward_room:
        _write(tmp_path, m2026_12=_record(title="panel nine \ud800", created_at=float("nan")))
        answer = await _find(ward_room, tmp_path, "panel nine")
        assert [(one["excerpt"], one["written_at"]) for one in answer["records"]] == [("panel nine ?", None)]
        report = await ward_room.find_records_by_text("panel nine")  # the framework can turn such a time into null itself
        assert [one.written_at for one in report.records] == [None]


# -- A read, and a quiet one ------------------------------------------------------------------------------------------------


class _Watched:
    """The real factory. For each connection it gave, it notes at the end whether SQLite refused writes on it."""

    def __init__(self, real: Any) -> None:
        self._real = real
        self.query_only: list[int] = []

    async def connect(self, db_path: str) -> Any:
        db = await self._real.connect(db_path)
        ends = db.close

        async def notes_and_ends() -> None:
            async with db.execute("PRAGMA query_only") as cursor:
                self.query_only.append((await cursor.fetchone())[0])
            await ends()

        db.close = notes_and_ends
        return db


async def _state(ward_room: Any, tmp_path: Path) -> tuple[Any, ...]:
    """The bytes of the Ward Room's files (the -shm file is an index of the log) and SQLite's two counters of changes."""
    files = {
        path.name: path.read_bytes()
        for path in (tmp_path / "room").rglob("*")
        if path.is_file() and not path.name.endswith("-shm")
    }
    return files, await _rows(ward_room, "PRAGMA data_version"), ward_room._db.total_changes


async def test_a_search_changes_nothing(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        await _reply(ward_room, (await _thread(ward_room)).id, FIRST)
        await _archive_copy(ward_room, _archive(tmp_path) / MONTH)
        watched = ward_room._connection_factory = _Watched(ward_room._connection_factory)
        before = await _state(ward_room, tmp_path)
        assert {"wr.db", "wr.db-wal", MONTH} <= set(before[0]), "premise: the files are there"

        answer = await _find(ward_room, tmp_path, "spare coil")

        assert answer["records"][0]["places"] == ["live", MONTH], "premise: both were read"
        assert await _state(ward_room, tmp_path) == before
        assert watched.query_only == [1]


async def test_no_text_reaches_the_log(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    async with _ship(tmp_path) as ward_room:
        reply = await _reply(ward_room, (await _thread(ward_room)).id, FIRST)
        await ward_room.edit_post(reply.id, FORGE, SECOND)
        await _archive_copy(ward_room, _archive(tmp_path) / EARLIER_MONTH)
        _write(tmp_path, m2026_12=b'{"thread_id": "' + FIRST.encode() + b"\n")
        caplog.set_level("DEBUG")
        caplog.clear()

        answer = await _find(ward_room, tmp_path, "hidden behind panel nine")
        refused = await _ask(ward_room, tmp_path, {"text": "hidden behind panel nine", "more": 1}, path=FINDER)

        assert (answer["found"], answer["complete"], refused.status_code) == (1, False, 422), "premise: found, and one line not read"
        assert "1 record(s) found, 1 listed; 2 archive file(s), 1 place(s) not read" in caplog.text
        for text in ("panel nine", "locker twelve", "spare coil"):
            assert text not in caplog.text, text


# -- What the route takes, and from whom ------------------------------------------------------------------------------------


@pytest.mark.parametrize(("text", "found"), [pytest.param("nin", 1, id="shortest"), pytest.param("x" * 120, 0, id="longest")])
async def test_the_shortest_and_the_longest_text_are_taken(tmp_path: Path, text: str, found: int) -> None:
    async with _ship(tmp_path) as ward_room:
        await _reply(ward_room, (await _thread(ward_room)).id, FIRST)
        assert (await _find(ward_room, tmp_path, text))["found"] == found


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"text": "ni"}, id="too-short"),
        pytest.param({"text": " n  i "}, id="too-short-without-its-spaces"),
        pytest.param({"text": "    "}, id="blank"),
        pytest.param({"text": "x" * 121}, id="too-long"),
        pytest.param({"text": ["panel nine"]}, id="a-list"),
        pytest.param({"text": "panel nine", "erase": True}, id="a-field-beside-it"),
        pytest.param({}, id="none"),
    ],
)
async def test_another_body_is_refused(tmp_path: Path, body: dict[str, Any]) -> None:
    async with _ship(tmp_path) as ward_room:
        answer = await _ask(ward_room, tmp_path, body, path=FINDER)
        assert answer.status_code == 422, answer.text


async def test_a_second_text_under_the_same_name_is_refused(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        twice = b'{"text": "panel nine", "text": "locker twelve"}'
        as_json = {"Content-Type": "application/json"}
        answer = await _ask(ward_room, tmp_path, None, path=FINDER, content=twice, headers=as_json)
        assert answer.status_code == 422, answer.text
        assert answer.json()["detail"] == "repeated_member_in_body"


async def test_a_configured_token_guards_the_finder(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room:
        answers = [
            (await _ask(ward_room, tmp_path, {"text": "panel nine"}, path=FINDER, token=TOKEN, headers=headers)).status_code
            for headers in (None, {"Authorization": "Bearer wrong"}, {"Authorization": f"Bearer {TOKEN}"})
        ]
    assert answers == [401, 401, 200]


@pytest.mark.parametrize("case", ["none", "stopped"])
async def test_a_ward_room_that_is_not_open_says_so(tmp_path: Path, case: str) -> None:
    async with _ship(tmp_path) as ward_room:
        pass
    answer = await _ask(None if case == "none" else ward_room, tmp_path, {"text": "panel nine"}, path=FINDER)
    assert answer.status_code == 503, answer.text
    assert answer.json()["detail"] == "ward_room_unavailable"


async def test_nothing_but_the_route_calls_the_finder(tmp_path: Path) -> None:
    """The names of the finder in the whole package, so a tool that gains one is seen here. The crew's lookup takes ids."""
    root = Path(probos.__file__).parent
    names = re.compile(r"find_records_by_text|find_in_ward_room|ward_room\.find\b|ward-room/find")
    holding = {
        path.relative_to(root).as_posix() for path in root.rglob("*.py") if names.search(path.read_text(encoding="utf-8"))
    }
    assert holding == {"routers/security.py", "ward_room/find.py", "ward_room/service.py"}
    async with _ship(tmp_path) as ward_room:
        await _reply(ward_room, (await _thread(ward_room)).id, FIRST)
        looked = await ward_room.lookup_record(FORGE, "spare coil")
        assert (looked.outcome, looked.matches) == ("invalid_ref", ())


# -- The three gaps that AD-1445 recorded -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(_record(thread_id=""), id="thread"),
        pytest.param(_record(channel_id=""), id="channel"),
        pytest.param(_record(posts=[{"id": "", "body": "b"}]), id="reply"),
    ],
)
async def test_an_archive_line_with_an_empty_id_refuses_an_erase(tmp_path: Path, line: bytes) -> None:
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        _write(tmp_path, m2026_12=line)
        answer = await _ask(ward_room, tmp_path, {"thread_id": thread.id})
        assert answer.status_code == 409, answer.text
        assert answer.json()["detail"]["where"] == f"{MONTH} line 1"
        assert await _rows(ward_room, "SELECT id FROM threads") == [(thread.id,)]


async def test_an_episode_that_cannot_be_made_again_is_logged_without_its_value(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    class Archive:
        """One archived row whose time is a sentence."""

        async def iter_records(self, *, page_size: int) -> Any:
            yield SimpleNamespace(episode_id="ep-000", document="d", metadata={"timestamp": FIRST})

    async with _memory(tmp_path / "memory", "archive") as rig:
        with monkeypatch.context() as patch:
            patch.setattr(rig.em, "_archive_or_none", Archive)
            with pytest.raises(EpisodeArchiveIntegrityError):
                _ = [episode async for episode in rig.em.iter_archived_episodes()]
    assert "ep-000" in caplog.text and "ValueError" in caplog.text, "premise: the row was met and is named"
    assert FIRST not in caplog.text


async def test_a_failed_count_does_not_hide_a_finished_erase(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async def fails() -> dict[str, Any]:
        raise RuntimeError("the statistics cannot be read")

    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        assert (await ward_room.get_stats())["total_threads"] == 1, "premise: a count is made, and kept"
        with monkeypatch.context() as patch:
            patch.setattr(ward_room, "_build_stats", fails)
            answer = await _ask(ward_room, tmp_path, {"thread_id": thread.id})
        assert answer.status_code == 200, answer.text
        assert (await ward_room.get_stats())["total_threads"] == 0, "the next reader counts again"


def _hold_a_count(ward_room: Any, monkeypatch: pytest.MonkeyPatch) -> tuple[threading.Event, threading.Event]:
    """Hold the next count where it asks for the file's size, after its last SELECT. Gives ``(counted, go_on)``.

    A hold that is not ended by ``go_on`` in time fails that count, and with it the test that awaits it.
    """
    counted, go_on, size_of = threading.Event(), threading.Event(), os.path.getsize

    def holds_the_first_count(path: Any) -> int:
        if path == ward_room.db_path and not counted.is_set():
            counted.set()
            assert go_on.wait(30), "premise: the count was held until it was let go"
        return size_of(path)

    monkeypatch.setattr(os.path, "getsize", holds_the_first_count)
    return counted, go_on


@pytest.mark.parametrize(
    ("counting", "meanwhile"),
    [
        pytest.param("get_stats", "erase", id="a-reader-and-an-erase"),
        pytest.param("get_stats", "erase-in-part", id="a-reader-and-an-erase-in-part"),
        pytest.param("get_stats", "pass", id="a-reader-and-a-pass"),
        pytest.param("prune_old_threads", "erase", id="a-pass-and-an-erase"),
        pytest.param("run_prune", "erase", id="a-completed-pass-and-an-erase"),
    ],
)
async def test_a_count_from_before_an_erase_or_a_pass_is_not_kept_after_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, counting: str, meanwhile: str,
) -> None:
    """``counting`` has asked its last SELECT and is held at the file's size, by events, until ``meanwhile`` has ended."""

    def refuses(*_args: Any) -> None:
        raise OSError("the disk went away")

    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room)
        if meanwhile == "erase-in-part":
            await _archive_copy(ward_room, _archive(tmp_path) / MONTH)
            monkeypatch.setattr("probos.ward_room.erase.rewrite_archive", refuses)
        elif meanwhile == "pass":
            await _run(ward_room, "UPDATE threads SET last_activity = 1000.0")
        counted, go_on = _hold_a_count(ward_room, monkeypatch)
        count = asyncio.create_task(getattr(ward_room, counting)())
        try:
            assert await asyncio.to_thread(counted.wait, 30), "premise: the count was made, and is held"
            if meanwhile == "pass":
                assert (await ward_room.run_prune(approve_up_to=1))["threads_pruned"] == 1, "premise: a row went"
            else:
                answer = await _ask(ward_room, tmp_path, {"thread_id": thread.id})
                wanted = 503 if meanwhile == "erase-in-part" else 200
                assert answer.status_code == wanted, f"premise: the live row went: {answer.text}"
        finally:
            go_on.set()
            held = await count
        if counting == "get_stats":
            assert held["total_threads"] == 1, "premise: it was counted before the row went"

        assert (await ward_room.get_stats())["total_threads"] == 0, "the older count was kept"


@pytest.mark.parametrize("ending", ["cancelled", "failed"])
@pytest.mark.parametrize("retention", ["prune_old_threads", "run_prune"])
async def test_a_pass_that_deleted_and_then_broke_off_leaves_no_count(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, retention: str, ending: str,
) -> None:
    """One of two threads goes, then the pass is cancelled or cannot write its second batch.

    Before the pass one count is kept, and an older one is held, by events, until the pass has ended.
    """
    asked: dict[str, dict[str, Any]] = {
        "prune_old_threads": {"archive_path": str(_archive(tmp_path) / MONTH)},
        "run_prune": {"approve_up_to": 2},
    }
    raised = {"cancelled": asyncio.CancelledError, "failed": OSError}
    writing, may_write = threading.Event(), threading.Event()
    written: list[str] = []

    async with _ship(tmp_path) as ward_room:
        write = ward_room._threads._write_archive_sync

        def writes_one_batch(path: str, records: list[dict[str, Any]]) -> None:
            written.append(path)
            if len(written) == 2:
                raise OSError("the disk went away")
            writing.set()
            assert may_write.wait(30), "premise: the first write was held until it was let go"
            write(path, records)

        await _thread(ward_room)
        await _thread(ward_room, "The relay", KEPT)
        await _run(ward_room, "UPDATE threads SET last_activity = 1000.0")
        monkeypatch.setattr("probos.ward_room.threads.PRUNE_BATCH_THREADS", 1)
        monkeypatch.setattr(ward_room._threads, "_write_archive_sync", writes_one_batch)
        counted, go_on = _hold_a_count(ward_room, monkeypatch)
        older = asyncio.create_task(ward_room.get_stats())
        try:
            assert await asyncio.to_thread(counted.wait, 30), "premise: a count was made, and is held"
            assert (await ward_room.get_stats())["total_threads"] == 2, "premise: a second count was made"
            assert ward_room._last_stats is not None, "premise: and is kept"
            work = asyncio.create_task(getattr(ward_room, retention)(**asked[retention]))
            try:
                assert await asyncio.to_thread(writing.wait, 30), "premise: the first batch is being written"
                if ending == "cancelled":
                    work.cancel()  # the pass ends the batch at work first
            finally:
                may_write.set()
                [ended] = await asyncio.gather(work, return_exceptions=True)
            assert type(ended) is raised[ending], f"the pass must raise what stopped it: {ended!r}"
            assert len(await _rows(ward_room, "SELECT id FROM threads")) == 1, "premise: one thread went"
            assert ward_room._last_stats is None, "the count from before the pass stayed"
        finally:
            go_on.set()
            held = await older
        assert held["total_threads"] == 2, "premise: it was counted before the pass"

        assert (await ward_room.get_stats())["total_threads"] == 1, "the older count was kept"
